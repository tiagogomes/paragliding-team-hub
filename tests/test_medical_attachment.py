from io import BytesIO
from pathlib import Path
import tempfile
import unittest
from pypdf import PdfWriter
from app.attachments import save_attachment
from app.store import Store

PERSON={'name':'Pessoa de teste','birth_date':'1990-01-01','nationality':'Portuguesa','sex':'Masculino','address':'Rua teste','postal_code':'1000-001','city':'Lisboa','document_type':'Cartão Cidadão','document_number':'00000000','nif':'000000000','license_number':'1'}


class MedicalAttachmentTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.store=Store(Path(self.temp.name)/'club.sqlite3')
        self.store.save_settings({'club_name':'Clube de teste','school_name':'Escola de teste','school_license':'1','school_year':'2027'})
        self.pid=self.store.save_person(PERSON)
        out=BytesIO();pdf=PdfWriter();pdf.add_blank_page(width=595,height=842);pdf.write(out);self.scan=out.getvalue()

    def tearDown(self):self.temp.cleanup()

    def ready_application(self,kind='LP'):
        aid=self.store.save_application({'person_id':self.pid,'kind':kind,'options':['renew'],'club_fee':'20','medical_date':'2026-11-20','signed_form_received':True,'medical_received':True,'instructor':'Instrutor teste','instructor_license':'1'})
        total=self.store.application(aid)['total_cents']
        self.store.payment({'application_id':aid,'amount':str(total/100),'paid_date':'2026-11-28','method':'Numerário'})
        return aid

    def submit(self,aid):return self.store.batch({'ids':[aid],'name':'Lote teste','sent_date':'2026-11-28'})

    def test_dates_payment_and_flags_cannot_replace_final_medical_attachment_for_lp_or_la(self):
        for kind in ['LP','LA']:
            with self.subTest(kind=kind):
                aid=self.ready_application(kind)
                app=self.store.application(aid)
                self.assertEqual(app['medical_expiry'],'2027-05-20')
                self.assertFalse(app['medical_received'])
                self.assertIn('Exame médico final assinado por anexar',app['blockers'])
                with self.assertRaises(ValueError):self.submit(aid)
                save_attachment(self.store,aid,'medical.pdf','other',self.scan)
                with self.assertRaises(ValueError):self.submit(aid)
                save_attachment(self.store,aid,'medical-final.pdf','medical',self.scan)
                self.assertEqual(self.store.application(aid)['blockers'],[])
                self.assertTrue(self.submit(aid))
                self.assertFalse(self.store.application(aid)['photo_received'])

    def test_missing_or_modified_medical_file_prevents_submission_without_creating_a_batch(self):
        aid=self.ready_application()
        save_attachment(self.store,aid,'medical-final.pdf','medical',self.scan)
        path=next((self.store.path.parent/'attachments').iterdir())
        path.write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError,'exame médico final'):self.submit(aid)
        path.unlink()
        with self.assertRaisesRegex(ValueError,'exame médico final'):self.submit(aid)
        self.assertEqual(self.store.state()['batches'],[])
        self.assertIsNone(self.store.application(aid)['batch'])

    def test_medical_attachment_does_not_bypass_expiry_validation(self):
        aid=self.ready_application()
        save_attachment(self.store,aid,'medical-final.pdf','medical',self.scan)
        app=self.store.application(aid);app['medical_expiry']='2026-11-21';self.store.save_application(app)
        with self.assertRaises(ValueError):self.submit(aid)
        self.assertTrue(any('fora de validade' in b for b in self.store.application(aid)['blockers']))
