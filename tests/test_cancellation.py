import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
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

    def test_method_correction_preserves_submitted_forms_and_federation_totals(self):
        self.store.batch({'ids':[self.aid],'name':'Lote','sent_date':'2026-11-29'})
        before=self.store.application(self.aid)
        batches=self.store.state()['batches']
        payment=before['payments'][0]
        self.store.correct_payment_method({'source':'license','payment_id':payment['id'],'expected_method':payment['method'],'method':'Transferência'})
        before['payments'][0]['method']='Transferência'
        self.assertEqual(self.store.application(self.aid),before)
        self.assertEqual(self.store.state()['batches'],batches)

    def test_delete_cancelled_process_frees_slot_and_removes_scans_payments(self):
        # A saved v1 process can be replaced by a new active-v2 preparation.
        with self.store.connect() as db:
            from app.form_packages import load_package
            data=json.loads(db.execute('SELECT data FROM applications WHERE id=?',(self.aid,)).fetchone()[0])
            old=load_package(package_id='fpvl/2027/v1')
            data.update(template_package=old['id'],template_fingerprint=old['fingerprint'])
            db.execute('UPDATE applications SET data=? WHERE id=?',(json.dumps(data),self.aid))
            files=[self.store.path.parent/'attachments'/r[0] for r in db.execute('SELECT storage_name FROM attachments WHERE application_id=?',(self.aid,))]
        self.store.club_fee_payment({'person_id':self.person,'year':2027,'fee':'20','amount':'20','paid_date':'2026-11-29','method':'Numerário'})
        self.store.save_gift({'person_id':self.person,'year':2027,'gift_name':'Presente','status':'delivered','delivered_date':'2026-11-29','collected_by':'Pessoa teste'})
        before=self.store.state()
        self.cancel();app=self.store.application(self.aid)
        result=self.store.delete_application({'id':app['id'],'version':app['version'],'confirm_delete':True})
        self.assertEqual(result,{'deleted_id':self.aid,'cleanup_pending':0})
        self.assertTrue(all(not path.exists() for path in files))
        with self.store.connect() as db:
            for table,column in [('applications','id'),('payments','application_id'),('attachments','application_id')]:
                self.assertEqual(db.execute(f'SELECT COUNT(*) FROM {table} WHERE {column}=?',(self.aid,)).fetchone()[0],0)
            audit=json.loads(db.execute("SELECT detail FROM audit WHERE action='delete' AND entity_id=?",(self.aid,)).fetchone()[0])
        self.assertEqual(len(audit['payments']),1)
        self.assertEqual(len(audit['attachments']),2)
        after=self.store.state()
        for key in ['people','gifts','club_fee_payments']:
            self.assertEqual(after[key],before[key])
        replacement=self.store.save_application(self.payload)
        self.assertGreater(replacement,self.aid)
        self.assertEqual(self.store.application(replacement)['template_package'],'fpvl/2027/v2')
        self.assertEqual(self.store.application(replacement)['payments'],[])

    def test_deletion_requires_cancellation_current_version_and_explicit_confirmation(self):
        before=self.store.application(self.aid)
        with self.assertRaisesRegex(ValueError,'Cancele'):
            self.store.delete_application({'id':self.aid,'version':before['version'],'confirm_delete':True})
        self.cancel();app=self.store.application(self.aid)
        for data in [{'id':self.aid,'version':app['version']-1,'confirm_delete':True},
                     {'id':self.aid,'version':app['version']},
                     {'id':self.aid,'version':app['version'],'confirm_delete':'true'}]:
            with self.assertRaises(ValueError):self.store.delete_application(data)
        self.assertEqual(self.store.application(self.aid),app)

    def test_submitted_cancelled_process_cannot_be_deleted(self):
        self.store.batch({'ids':[self.aid],'name':'Lote','sent_date':'2026-11-29'})
        self.cancel();app=self.store.application(self.aid);batch=self.store.state()['batches']
        with self.assertRaisesRegex(ValueError,'federação'):
            self.store.delete_application({'id':self.aid,'version':app['version'],'confirm_delete':True})
        self.assertEqual(self.store.application(self.aid),app)
        self.assertEqual(self.store.state()['batches'],batch)

    def test_failed_physical_cleanup_is_reported_after_record_deletion(self):
        self.cancel();app=self.store.application(self.aid)
        with patch.object(Path,'unlink',side_effect=PermissionError('file locked')):
            result=self.store.delete_application({'id':self.aid,'version':app['version'],'confirm_delete':True})
        self.assertEqual(result['cleanup_pending'],2)
        self.assertEqual(self.store.state()['applications'],[])
        with self.store.connect() as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM audit WHERE action='delete_cleanup_pending'").fetchone()[0],1)
