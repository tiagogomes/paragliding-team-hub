import copy
from io import BytesIO
import json
from pathlib import Path
import tempfile
import unittest
from pypdf import PdfReader, PdfWriter
from app.attachments import save_attachment
from app.catalog import validate_options
from app.importer import inspect_workbook
from app.pdf_forms import generate, field_values
from app.store import Store, cents

ROOT = Path(__file__).resolve().parents[1]
PERSON = {'name': 'Piloto de Teste Árvore', 'birth_date': '1990-05-20', 'address': 'Rua do Voo, 12',
          'postal_code': '4700-001', 'city': 'Braga', 'nationality': 'Portuguesa', 'sex': 'Masculino',
          'document_type': 'Cartão Cidadão', 'document_number': '00000000', 'nif': '000000000',
          'education': 'Licenciatura', 'profession': 'Instrutor', 'mobile': '900000000',
          'email': 'teste@example.invalid', 'license_number': 'PRT 12345'}


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.store = Store(Path(self.temp.name) / 'test.sqlite3')
        self.store.save_settings({'club_name': 'Clube de Teste'})
        self.pid = self.store.save_person(PERSON)

    def tearDown(self):
        self.temp.cleanup()

    def application(self, kind='LP', options=None):
        return {'person_id': self.pid, 'kind': kind, 'year': 2027, 'options': options or ['renew'],
                'discipline': 'Parapente', 'club_fee': '25.00',
                'medical_date': '2026-11-20', 'medical_expiry': '2027-11-20',
                'signed_form_received': True, 'photo_received': True}

    def paid_application(self):
        aid = self.store.save_application(self.application())
        self.attach_medical(aid)
        self.store.payment({'application_id': aid, 'amount': '250', 'paid_date': '2026-11-28', 'method': 'Transferência', 'reference': 'TESTE'})
        return aid

    def attach_medical(self, aid):
        out=BytesIO();pdf=PdfWriter();pdf.add_blank_page(width=595,height=842);pdf.write(out)
        return save_attachment(self.store,aid,'exame-final.pdf','medical',out.getvalue())

    def test_prices_and_mutually_exclusive_options(self):
        self.assertEqual(sum(x['cents'] for x in validate_options('LP', ['renew', 'ranking', 'ippi'])), 22000)
        self.assertEqual(sum(x['cents'] for x in validate_options('LA', ['issue'])), 22500)
        self.assertEqual(sum(x['cents'] for x in validate_options('LA', ['renew'])), 17000)
        for kind, options in [('LP', ['issue', 'renew']), ('LP', ['issue', 'ranking']), ('LA', ['renew', 'quarter']), ('LP', ['renew', 'rc1', 'rc2']), ('LA', ['bad'])]:
            with self.assertRaises(ValueError):
                validate_options(kind, options)
        for bad in ['1.001', 'NaN', 'Infinity', '1000001']:
            with self.assertRaises(ValueError):
                cents(bad)

    def test_form_requirements_are_independent_of_submission_steps(self):
        data = self.application()
        data.update(medical_date='', medical_expiry='', signed_form_received=False, photo_received=False)
        aid = self.store.save_application(data)
        app = self.store.application(aid)
        self.assertEqual(app['form_blockers'], [])
        self.assertTrue(app['blockers'])
        for key in ['name', 'birth_date', 'address', 'postal_code', 'city', 'document_number', 'document_type', 'nationality', 'sex', 'nif', 'license_number']:
            incomplete = copy.deepcopy(app)
            incomplete['snapshot'][key] = ''
            self.assertTrue(self.store.form_blockers(incomplete), key)
        app['snapshot']['license_number'] = ''
        app['options'] = ['issue']
        self.assertEqual(self.store.form_blockers(app), [])
        app['organization']['club_name'] = ''
        self.assertIn('Nome do clube por preencher', self.store.form_blockers(app))

    def test_student_form_requires_instructor_and_school(self):
        aid = self.store.save_application(self.application('LA'))
        app = self.store.application(aid)
        self.assertIn('Instrutor e número de licença por preencher', app['form_blockers'])
        app.update(instructor='Instrutor teste', instructor_license='123')
        for key in ['school_name', 'school_license', 'school_year']:
            app['organization'][key] = 'Teste'
        self.assertEqual(self.store.form_blockers(app), [])
        for key in ['school_name', 'school_license', 'school_year']:
            incomplete = copy.deepcopy(app)
            incomplete['organization'][key] = ''
            self.assertTrue(self.store.form_blockers(incomplete), key)

    def test_partial_payment_refund_and_no_premature_submission(self):
        aid = self.store.save_application(self.application())
        self.store.payment({'application_id': aid, 'amount': '100', 'paid_date': '2026-11-28', 'method': 'Numerário'})
        self.assertEqual(self.store.application(aid)['balance_cents'], 15000)
        with self.assertRaises(ValueError):
            self.store.batch({'ids': [aid], 'name': 'Lote', 'sent_date': '2026-11-28'})
        self.store.payment({'application_id': aid, 'amount': '-20', 'paid_date': '2026-11-28', 'method': 'Numerário'})
        self.assertEqual(self.store.application(aid)['balance_cents'], 17000)

    def test_full_submission_card_lifecycle_and_frozen_snapshot(self):
        aid = self.paid_application()
        self.assertEqual(self.store.application(aid)['blockers'], [])
        self.store.batch({'ids': [aid], 'name': 'Lote 1', 'sent_date': '2026-11-28', 'reference': 'TESTE'})
        app = self.store.application(aid)
        with self.assertRaises(ValueError):
            self.store.save_application(app)
        with self.assertRaises(ValueError):
            self.store.card({'id': aid, 'card_delivered_date': '2026-12-01', 'delivered_to': 'Piloto'})
        with self.assertRaises(ValueError):
            self.store.card({'id': aid, 'card_received_date': '2026-11-27'})
        self.store.card({'id': aid, 'card_received_date': '2026-12-01', 'card_delivered_date': '2026-12-02', 'delivered_to': 'Piloto'})
        self.assertEqual(self.store.application(aid)['card_delivered_date'], '2026-12-02')
        self.store.save_person({'id': self.pid, **PERSON, 'name': 'Nome Atualizado'})
        self.assertEqual(self.store.application(aid)['snapshot']['name'], PERSON['name'])

    def test_snapshot_refresh_and_stale_version(self):
        aid = self.store.save_application(self.application())
        app = self.store.application(aid)
        self.store.save_person({'id': self.pid, **PERSON, 'name': 'Nome Atualizado'})
        self.store.save_application(app)
        self.assertEqual(self.store.application(aid)['snapshot']['name'], 'Nome Atualizado')
        with self.assertRaises(ValueError):
            self.store.save_application(app)

    def test_import_idempotency_and_preservation(self):
        source = {'file': 'test.xlsm', 'sha256': 'test', 'rows': [{'row': 3, 'data': PERSON}]}
        self.assertEqual(self.store.import_rows(source)['added'], 1)
        self.assertEqual(self.store.import_rows(source)['skipped'], 1)
        self.assertEqual(len(self.store.state()['people']), 2)
        self.assertEqual(self.store.state()['applications'], [])

    def test_photo_is_optional_for_pilot_and_student_submission(self):
        self.store.save_settings({'school_name':'Escola de teste','school_license':'1','school_year':'2027'})
        for kind in ['LP','LA']:
            payload=self.application(kind)
            payload.update({'photo_received':False,'instructor':'Instrutor teste','instructor_license':'1'})
            aid=self.store.save_application(payload)
            self.attach_medical(aid)
            total=self.store.application(aid)['total_cents']
            self.store.payment({'application_id':aid,'amount':str(total/100),'paid_date':'2026-11-28','method':'Transferência'})
            app=self.store.application(aid)
            self.assertFalse(app['photo_received'])
            self.assertEqual(app['blockers'],[])
            bid=self.store.batch({'ids':[aid],'name':'Lote '+kind,'sent_date':'2026-11-28'})
            self.assertEqual(self.store.application(aid)['batch']['id'],bid)

    def test_gender_refresh_updates_checklist_and_pdf_snapshot_without_changing_identity(self):
        self.store.save_person({'id':self.pid,**PERSON,'sex':''})
        aid=self.store.save_application(self.application())
        old=self.store.application(aid)
        self.store.save_person({'id':self.pid,**PERSON,'sex':'Masculino'})
        self.assertIn('Dados em falta: sex',self.store.application(aid)['blockers'])
        self.store.refresh_application_person({'id':aid,'version':old['version']})
        refreshed=self.store.application(aid)
        self.assertEqual(refreshed['snapshot']['sex'],'Masculino')
        self.assertNotIn('Dados em falta: sex',refreshed['blockers'])
        self.assertEqual(refreshed['person_id'],old['person_id'])
        self.assertGreater(refreshed['preparation_revision'],old['preparation_revision'])
        self.assertEqual(field_values('LP',refreshed['snapshot'],refreshed,refreshed['organization'])['F03_LP_SEXO'],'Masculino')
        with self.assertRaises(ValueError):self.store.refresh_application_person({'id':aid,'version':old['version']})
        self.store.payment({'application_id':aid,'amount':'250','paid_date':'2026-11-28','method':'Transferência'})
        self.attach_medical(aid)
        self.store.batch({'ids':[aid],'name':'Lote','sent_date':'2026-11-28'})
        sent=self.store.application(aid)
        self.store.save_person({'id':self.pid,**PERSON,'sex':'Feminino'})
        with self.assertRaises(ValueError):self.store.refresh_application_person({'id':aid,'version':sent['version']})
        self.assertEqual(self.store.application(aid)['snapshot']['sex'],'Masculino')

    def test_medical_and_guardian_blockers_independent_of_payment(self):
        aid = self.paid_application()
        app = self.store.application(aid)
        app['medical_expiry'] = '2026-01-01'
        self.assertTrue(any('validade' in x for x in self.store.blockers(app)))
        app['snapshot']['birth_date'] = '2012-01-01'
        self.assertTrue(any('Mod.06' in x for x in self.store.blockers(app)))

    def test_real_templates_with_synthetic_data(self):
        output = ROOT / 'tmp' / 'pdf-tests'
        output.mkdir(parents=True, exist_ok=True)
        for kind, options in [('LP', ['renew', 'ranking', 'ippi', 'ap']), ('LA', ['issue']), ('MED', ['renew'])]:
            app = self.application('LP' if kind == 'MED' else kind, options)
            app.update({'instructor': 'Instrutor de Teste', 'instructor_license': '12345', 'course_start': '2026-10-01'})
            settings = {'club_name': 'Clube de Montanha de Teste', 'medical_club_name': 'Clube de Teste', 'school_name': 'Escola de Teste', 'school_license': '123', 'school_year': '2027'}
            raw = generate(ROOT, kind, PERSON, app, settings)
            (output / (kind + '-synthetic.pdf')).write_bytes(raw)
            reader = PdfReader(BytesIO(raw))
            fields = reader.get_fields()
            expected = field_values(kind, PERSON, app, settings)
            for name, value in expected.items():
                self.assertEqual(str(fields[name].get('/V', '')), value)
            # Validate every updated page widget and its appearance, including repeated medical identification.
            for page in reader.pages:
                for ref in page.get('/Annots', []):
                    w = ref.get_object()
                    if w.get('/Subtype') != '/Widget':
                        continue
                    chain = w
                    parts = []
                    while chain:
                        if chain.get('/T'):
                            parts.insert(0, str(chain['/T']))
                        parent = chain.get('/Parent')
                        chain = parent.get_object() if parent else None
                    name = '.'.join(parts)
                    if name not in expected:
                        continue
                    effective = w.get('/V')
                    if effective is None and w.get('/Parent'):
                        effective = w['/Parent'].get('/V')
                    self.assertEqual(str(effective or ''), expected[name])
                    self.assertIn('/N', w.get('/AP', {}))
            if kind == 'LA':
                self.assertEqual(fields['F05_LA_SEXO']['/Opt'], ['Masculino', 'Feminino'])
            if kind == 'MED':
                self.assertEqual(len(reader.pages), 2)
                for key in ['medico', 'CÉDULA PROFISSIONAL N', '20Resultado do exame anterior']:
                    self.assertFalse(fields[key].get('/V'))

    def test_federation_payment_excludes_club_fee(self):
        aid = self.paid_application()
        bid = self.store.batch({'ids': [aid], 'name': 'Lote 1', 'sent_date': '2026-11-28'})
        batch = self.store.state()['batches'][0]
        self.assertEqual(batch['expected_cents'], 22500)
        self.store.federation_payment({'batch_id': bid, 'amount': '200', 'paid_date': '2026-11-28', 'reference': 'Transferência teste'})
        self.assertEqual(self.store.state()['batches'][0]['balance_cents'], 2500)
        self.assertEqual(self.store.application(aid)['balance_cents'], 0)


if __name__ == '__main__':
    unittest.main()
