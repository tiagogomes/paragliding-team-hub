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

PERSON={'name':'Pessoa teste','birth_date':'1990-01-01','nationality':'Portuguesa','sex':'Masculino','address':'Rua de teste','postal_code':'1000-001','city':'Lisboa','document_type':'Cartão Cidadão','document_number':'00000000','nif':'000000000','license_number':'1'}


class ShippingTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.store=Store(Path(self.temp.name)/'source/club.sqlite3')
        self.store.save_settings({'club_name':'Clube teste','default_club_fee_lp':'20','default_shipping_fee':'5'})
        self.pid=self.store.save_person(PERSON)

    def tearDown(self):
        self.temp.cleanup()

    def payload(self,**extra):
        return {'person_id':self.pid,'kind':'LP','options':['renew'],'medical_date':'2026-11-20','medical_expiry':'2099-12-31','signed_form_received':True,**extra}

    def test_shipping_is_opt_in_and_defaults_only_apply_when_requested(self):
        aid=self.store.save_application(self.payload())
        a=self.store.application(aid)
        self.assertFalse(a['home_delivery']);self.assertEqual(a['shipping_cents'],0)
        self.assertEqual(a['total_cents'],24500)
        a['home_delivery']=True;a.pop('shipping_fee')
        self.store.save_application(a)
        a=self.store.application(aid)
        self.assertEqual(a['shipping_cents'],500)
        self.assertEqual(a['total_cents'],25000)

    def test_per_pilot_override_and_free_shipping_preserve_federation_split(self):
        aid=self.store.save_application(self.payload(home_delivery=True,shipping_fee='7.25'))
        a=self.store.application(aid)
        self.assertEqual((a['federation_cents'],a['club_cents'],a['shipping_cents'],a['total_cents']),(22500,2000,725,25225))
        self.store.save_settings({'default_shipping_fee':'10'})
        self.assertEqual(self.store.application(aid)['shipping_cents'],725)
        a['shipping_fee']='0';self.store.save_application(a)
        self.assertTrue(self.store.application(aid)['home_delivery'])
        self.assertEqual(self.store.application(aid)['shipping_cents'],0)
        b=self.store.application(aid);b['home_delivery']=False;b['shipping_fee']='10';self.store.save_application(b)
        self.assertEqual(self.store.application(aid)['shipping_cents'],0)

    def test_federation_receives_neither_club_fee_nor_shipping_and_submitted_costs_freeze(self):
        aid=self.store.save_application(self.payload(home_delivery=True))
        out=io.BytesIO();pdf=PdfWriter();pdf.add_blank_page(width=595,height=842);pdf.write(out)
        save_attachment(self.store,aid,'exame-final.pdf','medical',out.getvalue())
        self.store.payment({'application_id':aid,'amount':'250','paid_date':'2026-11-28','method':'Numerário'})
        self.assertEqual(self.store.application(aid)['blockers'],[])
        bid=self.store.batch({'ids':[aid],'name':'Lote','sent_date':'2026-11-28'})
        self.assertEqual(self.store.state()['batches'][0]['expected_cents'],22500)
        self.store.federation_payment({'batch_id':bid,'amount':'225','paid_date':'2026-11-28'})
        self.assertEqual(self.store.state()['batches'][0]['balance_cents'],0)
        self.assertEqual(self.store.application(aid)['balance_cents'],0)
        a=self.store.application(aid);a.update({'shipping_fee':'1','submitted_date':''})
        with self.assertRaises(ValueError):self.store.save_application(a)
        self.assertEqual(self.store.application(aid)['shipping_cents'],500)

    def test_legacy_charge_snapshots_keep_their_values_and_need_no_shipping_migration(self):
        aid=self.store.save_application(self.payload())
        with self.store.connect() as db:
            raw=json.loads(db.execute('SELECT data FROM applications WHERE id=?',(aid,)).fetchone()[0])
            raw.pop('home_delivery');raw.pop('shipping_fee')
            for charge in raw['charges']:charge.pop('recipient')
            db.execute('UPDATE applications SET data=? WHERE id=?',(json.dumps(raw),aid))
        a=self.store.application(aid)
        self.assertFalse(a['home_delivery'])
        self.assertEqual((a['federation_cents'],a['club_cents'],a['shipping_cents']),(22500,2000,0))

    def test_shipping_edits_do_not_invalidate_unchanged_license_pdf(self):
        aid=self.store.save_application(self.payload())
        out=io.BytesIO();pdf=PdfWriter();pdf.add_blank_page(width=595,height=842);pdf.write(out)
        save_attachment(self.store,aid,'signed.pdf','signed_license',out.getvalue())
        a=self.store.application(aid);revision=a['preparation_revision'];a.update({'home_delivery':True,'shipping_fee':'6'})
        self.store.save_application(a)
        a=self.store.application(aid)
        self.assertEqual(a['preparation_revision'],revision)
        self.assertTrue(a['signed_form_received'])

    def test_invalid_shipping_values_are_rejected(self):
        for fee in ['-1','NaN','Infinity','1.001']:
            with self.assertRaises(ValueError):self.store.save_application(self.payload(home_delivery=True,shipping_fee=fee))
            with self.assertRaises(ValueError):self.store.save_settings({'default_shipping_fee':fee})
        with self.assertRaises(ValueError):self.store.save_application(self.payload(home_delivery='true'))

    def test_shipping_is_archived_but_not_rolled_forward(self):
        self.store.save_application(self.payload(home_delivery=True,shipping_fee='6.50'))
        out=io.BytesIO();export_year(self.store,2027,out)
        with zipfile.ZipFile(io.BytesIO(out.getvalue())) as bundle:
            record=json.loads(bundle.read('year-data.json'))
            self.assertEqual(record['applications'][0]['shipping_cents'],650)
            self.assertIn(b'shipping',bundle.read('topicos-e-quota.csv'))
            base=json.loads(bundle.read('renewal-base.json'))
        target=Store(Path(self.temp.name)/'target/club.sqlite3')
        preview=import_base(target,base);import_base(target,base,True,preview['preview_token'])
        self.assertEqual(target.state()['applications'],[])
        self.assertNotIn('shipping_fee',target.state()['renewal_bases'][0])
