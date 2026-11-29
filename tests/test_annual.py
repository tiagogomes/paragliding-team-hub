import csv
import io
import json
from pathlib import Path
import tempfile
import unittest
import zipfile
from pypdf import PdfWriter
from app.annual import export_year, import_base
from app.attachments import save_attachment
from app.store import Store


class AnnualTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.store = Store(Path(self.temp.name) / 'source' / 'club.sqlite3')
        self.pid = self.store.save_person({'name':'Pessoa de teste', 'sex':'Masculino', 'nif':'001234567', 'notes':'=1+1'})
        self.aid = self.store.save_application({'person_id':self.pid, 'kind':'LP', 'options':['renew'], 'disciplines':['Parapente','Paramotor'], 'club_fee':'20'})
        self.store.payment({'application_id':self.aid,'amount':'5','paid_date':'2026-11-29','method':'Numerário'})
        self.store.club_fee_payment({'person_id':self.pid,'year':2027,'fee':'20','amount':'20','paid_date':'2026-11-29','method':'Transferência','reference':'Quota direta sintética'})
        self.store.save_gift({'person_id':self.pid,'year':2027,'gift_name':'Boné','variant':'M','status':'delivered','delivered_date':'2026-11-29','collected_by':'Pessoa de teste'})

    def tearDown(self):
        self.temp.cleanup()

    def archive(self, year=2027):
        out=io.BytesIO()
        export_year(self.store, year, out)
        return zipfile.ZipFile(io.BytesIO(out.getvalue()))

    def test_archive_exact_data_csv_and_scanned_documents(self):
        pdf=PdfWriter();pdf.add_blank_page(width=595,height=842)
        out=io.BytesIO();pdf.write(out)
        save_attachment(self.store,self.aid,'assinada.pdf','signed_license',out.getvalue())
        with self.archive() as bundle:
            base=json.loads(bundle.read('renewal-base.json'))
            record=json.loads(bundle.read('year-data.json'))
            self.assertEqual(base['people'][0]['nif'],'001234567')
            self.assertEqual(base['people'][0]['notes'],'=1+1')
            rows=list(csv.DictReader(io.StringIO(bundle.read('associados.csv').decode('utf-8-sig')),delimiter=';'))
            self.assertEqual(rows[0]['notes'],"'=1+1")
            self.assertEqual(record['applications'][0]['paid_cents'],500)
            self.assertEqual(record['gifts'][0]['status'],'delivered')
            self.assertEqual(record['club_fee_payments'][0]['amount_cents'],2000)
            self.assertIn('quotas-sem-licenca.csv',bundle.namelist())
            scan=record['documents'][0]
            self.assertEqual(bundle.read('documentos/'+scan['storage_name']),out.getvalue())
            self.assertIn('forms/fpvl/2027/v1/LP.pdf',bundle.namelist())
        with self.archive(2028) as bundle:
            record=json.loads(bundle.read('year-data.json'))
            self.assertEqual(record['applications'],[])
            self.assertEqual(record['gifts'],[])
            self.assertEqual(record['documents'],[])
            self.assertEqual(len(record['people']),1)

    def test_import_is_idempotent_preserves_corrections_and_resets_workflow(self):
        with self.archive() as bundle:
            base=json.loads(bundle.read('renewal-base.json'))
        target=Store(Path(self.temp.name)/'target'/'club.sqlite3')
        preview=import_base(target,base)
        self.assertEqual(target.state()['people'],[])
        import_base(target,base,True,preview['preview_token'])
        state=target.state()
        self.assertEqual(len(state['people']),1)
        self.assertEqual(state['applications'],[])
        self.assertEqual(state['gifts'],[])
        self.assertEqual(state['club_fee_payments'],[])
        self.assertFalse(any(e['eligible'] for e in state['gift_eligibility']))
        self.assertEqual(state['batches'],[])
        self.assertEqual(state['renewal_bases'][0]['options'],['renew'])
        self.assertEqual(state['renewal_bases'][0]['disciplines'],['Parapente','Paramotor'])
        person=state['people'][0];person['sex']='Feminino';target.save_person(person)
        preview=import_base(target,base)
        self.assertEqual(preview['preserved'],1)
        import_base(target,base,True,preview['preview_token'])
        self.assertEqual(target.state()['people'][0]['sex'],'Feminino')
        self.assertEqual(len(target.state()['renewal_bases']),1)

    def test_rejects_other_clubs_stale_previews_and_invalid_files_atomically(self):
        with self.archive() as bundle:
            base=json.loads(bundle.read('renewal-base.json'))
        other=Store(Path(self.temp.name)/'other'/'club.sqlite3')
        other.save_person({'name':'Outro clube'})
        with self.assertRaises(ValueError):import_base(other,base)
        preview=import_base(self.store,base)
        person=self.store.person(self.pid);person['sex']='Feminino';self.store.save_person(person)
        with self.assertRaises(ValueError):import_base(self.store,base,True,preview['preview_token'])
        for bad in [dict(base,source_year=2027.5),dict(base,people=[base['people'][0]]*2),dict(base,choices=[{'kind':'LP'}])]:
            with self.assertRaises(ValueError):import_base(self.store,bad)
        self.assertEqual(self.store.state()['renewal_bases'],[])
        self.assertEqual(self.store.person(self.pid)['sex'],'Feminino')

    def test_missing_or_modified_scan_cancels_export(self):
        pdf=PdfWriter();pdf.add_blank_page(width=595,height=842)
        out=io.BytesIO();pdf.write(out)
        save_attachment(self.store,self.aid,'assinada.pdf','signed_license',out.getvalue())
        path=next((self.store.path.parent/'attachments').iterdir())
        path.write_bytes(b'changed')
        with self.assertRaises(ValueError):self.archive()
