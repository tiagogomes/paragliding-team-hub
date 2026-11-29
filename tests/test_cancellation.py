import io
import json
from pathlib import Path
import tempfile
import unittest
import zipfile
from pypdf import PdfWriter
from app.attachments import save_attachment
from app.annual import export_year
from app.store import Store


class CancellationTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.store=Store(Path(self.temp.name)/'club.sqlite3')
        self.store.save_settings({'club_name':'Clube de teste'})
        self.person=self.store.save_person({'name':'Pessoa teste','birth_date':'1990-01-01','nationality':'Portuguesa','sex':'Masculino','address':'Rua teste','postal_code':'1000-001','city':'Lisboa','document_type':'Cartão Cidadão','document_number':'00000000','nif':'000000000','license_number':'1'})
        self.payload={'person_id':self.person,'kind':'LP','options':['renew'],'disciplines':['Parapente'],'club_fee':'20','medical_date':'2026-01-01','medical_expiry':'2099-12-31','signed_form_received':True,'photo_received':True}
        self.aid=self.store.save_application(self.payload)
        self.store.payment({'application_id':self.aid,'amount':str(self.store.application(self.aid)['total_cents']/100),'paid_date':'2026-11-29','method':'Numerário'})
        pdf=PdfWriter();pdf.add_blank_page(width=595,height=842)
        buf=io.BytesIO();pdf.write(buf);self.scan=buf.getvalue()
        save_attachment(self.store,self.aid,'assinado.pdf','signed_license',self.scan)
        save_attachment(self.store,self.aid,'exame-final.pdf','medical',self.scan)

    def tearDown(self):
        self.temp.cleanup()

    def cancel(self):
        a=self.store.application(self.aid)
        self.store.cancel_application({'id':a['id'],'version':a['version'],'reason':'Desistiu da renovação'})

    def test_cancel_preserves_records_blocks_work_and_allows_refunds_then_reopen(self):
        before=self.store.application(self.aid)
        self.cancel();a=self.store.application(self.aid)
        self.assertTrue(a['cancelled_at'])
        self.assertEqual(a['snapshot'],before['snapshot'])
        self.assertEqual(a['payments'],before['payments'])
        self.assertEqual(a['attachments'],before['attachments'])
        self.assertEqual(a['blockers'],['Processo cancelado'])
        for operation in [lambda:self.store.save_application({**self.payload,'id':a['id'],'version':a['version']}),
                          lambda:self.store.save_application(self.payload),
                          lambda:self.store.payment({'application_id':a['id'],'amount':'1','paid_date':'2026-11-29','method':'Numerário'}),
                          lambda:self.store.card({'id':a['id']}),
                          lambda:save_attachment(self.store,a['id'],'novo.pdf','other',self.scan),
                          lambda:self.store.batch({'ids':[a['id']],'name':'Lote','sent_date':'2026-11-29'})]:
            with self.assertRaises(ValueError):operation()
        self.store.payment({'application_id':a['id'],'amount':'-5','paid_date':'2026-11-29','method':'Numerário'})
        self.assertEqual(self.store.application(a['id'])['paid_cents'],before['paid_cents']-500)
        out=io.BytesIO();export_year(self.store,2027,out)
        with zipfile.ZipFile(io.BytesIO(out.getvalue())) as bundle:
            self.assertEqual(json.loads(bundle.read('renewal-base.json'))['choices'],[])
            self.assertTrue(json.loads(bundle.read('year-data.json'))['applications'][0]['cancelled_at'])
        self.store.cancel_application({'id':a['id'],'version':a['version']},reopen=True)
        self.assertFalse(self.store.application(a['id'])['cancelled_at'])
        with self.store.connect() as db:
            self.assertEqual([r[0] for r in db.execute("SELECT action FROM audit WHERE action IN ('cancel','reopen')")],['cancel','reopen'])

    def test_reason_and_version_required_and_delivered_process_cannot_cancel(self):
        a=self.store.application(self.aid)
        for data in [{'id':a['id'],'version':a['version'],'reason':''}, {'id':a['id'],'version':0,'reason':'Teste'}]:
            with self.assertRaises(ValueError):self.store.cancel_application(data)
        self.assertFalse(self.store.application(a['id']).get('cancelled_at'))
        self.store.batch({'ids':[a['id']],'name':'Lote','sent_date':'2026-11-29'})
        self.store.card({'id':a['id'],'card_received_date':'2026-11-29','card_delivered_date':'2026-11-29','delivered_to':'Pessoa teste'})
        with self.assertRaises(ValueError):self.cancel()

    def test_submitted_cancellation_keeps_federation_obligation_and_batch(self):
        bid=self.store.batch({'ids':[self.aid],'name':'Lote','sent_date':'2026-11-29'})
        before=self.store.state()['batches'][0]
        self.cancel()
        a=self.store.application(self.aid)
        self.assertEqual(a['batch']['id'],bid)
        self.assertEqual(a['submitted_date'],'2026-11-29')
        self.assertEqual(self.store.state()['batches'][0],before)
        with self.assertRaises(ValueError):self.store.cancel_application({'id':a['id'],'version':a['version']-1},True)
