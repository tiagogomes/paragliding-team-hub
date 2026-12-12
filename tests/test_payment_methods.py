import json
from pathlib import Path
import tempfile
import unittest

from app.store import Store


class PaymentMethodTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.store=Store(Path(self.temp.name)/'test.sqlite3')
        self.person=self.store.save_person({'name':'Pessoa teste'})
        self.app=self.store.save_application({'person_id':self.person,'kind':'LP','year':2027,'options':['renew']})
        self.store.payment({'application_id':self.app,'amount':'253','paid_date':'2026-12-09','method':'Transferência','reference':'TESTE'})

    def tearDown(self):
        self.temp.cleanup()

    def test_license_and_cancelled_refund_only_change_method(self):
        before=self.store.application(self.app)
        row=before['payments'][0]
        self.store.correct_payment_method({'source':'license','payment_id':row['id'],'expected_method':'Transferência','method':'Numerário','amount':'999'})
        after=self.store.application(self.app)
        before['payments'][0]['method']='Numerário'
        self.assertEqual(after,before)
        self.store.cancel_application({'id':self.app,'version':after['version'],'reason':'Teste'})
        self.store.payment({'application_id':self.app,'amount':'-253','paid_date':'2026-12-12','method':'Outro'})
        refund=self.store.application(self.app)['payments'][-1]
        self.store.correct_payment_method({'source':'license','payment_id':refund['id'],'expected_method':'Outro','method':'Transferência'})
        current=self.store.application(self.app)
        self.assertEqual(current['payments'][-1],{**refund,'method':'Transferência'})
        self.assertEqual(current['balance_cents'],before['total_cents'])
        with self.store.connect() as db:
            audit=json.loads(db.execute("SELECT detail FROM audit WHERE action='correct_payment_method' ORDER BY id DESC").fetchone()[0])
        self.assertEqual(audit['previous_method'],'Outro')
        self.assertEqual(audit['method'],'Transferência')
        self.assertEqual(audit['amount_cents'],-25300)

    def test_quota_source_does_not_change_license_with_same_id(self):
        self.store.club_fee_payment({'person_id':self.person,'year':2027,'fee':'25','amount':'25','paid_date':'2026-12-12','method':'Transferência'})
        before=self.store.state()
        quota=before['club_fee_payments'][0]
        self.assertEqual(quota['id'],before['applications'][0]['payments'][0]['id'])
        result=self.store.correct_payment_method({'source':'quota','payment_id':quota['id'],'expected_method':'Transferência','method':'Numerário'})
        after=self.store.state()
        self.assertEqual(after['club_fee_payments'][0],{**quota,'method':'Numerário'})
        self.assertEqual(after['applications'],before['applications'])
        self.assertEqual(after['gift_eligibility'],before['gift_eligibility'])
        self.assertEqual(result['person_id'],self.person)

    def test_invalid_missing_stale_requests_and_unchanged_method(self):
        pid=self.store.application(self.app)['payments'][0]['id']
        for data in [dict(source='bad',payment_id=pid,expected_method='Transferência',method='Numerário'),
                     dict(source='license',payment_id=pid,expected_method='Transferência',method='BAD'),
                     dict(source='license',payment_id=999,expected_method='Transferência',method='Numerário'),
                     dict(source='license',payment_id=pid,method='Numerário'),
                     dict(source='license',payment_id=pid,expected_method='Outro',method='Numerário')]:
            with self.assertRaises(ValueError):self.store.correct_payment_method(data)
        self.store.correct_payment_method({'source':'license','payment_id':pid,'expected_method':'Transferência','method':'Transferência'})
        with self.store.connect() as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM audit WHERE action='correct_payment_method'").fetchone()[0],0)
        self.store.correct_payment_method({'source':'license','payment_id':pid,'expected_method':'Transferência','method':'Numerário'})
        with self.assertRaisesRegex(ValueError,'alterado'):
            self.store.correct_payment_method({'source':'license','payment_id':pid,'expected_method':'Transferência','method':'MB WAY'})
