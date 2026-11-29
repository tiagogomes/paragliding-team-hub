from pathlib import Path
import tempfile
import unittest
from app.store import Store


class GiftTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.store = Store(Path(self.temp.name) / 'test.sqlite3')
        self.pid = self.store.save_person({'name': 'Associado sem licença'})
        for year in [2027,2028]:
            self.store.club_fee_payment({'person_id':self.pid,'year':year,'fee':'20','amount':'20','paid_date':'2026-11-28','method':'Numerário'})

    def tearDown(self):
        self.temp.cleanup()

    def gift(self, **extra):
        return {'person_id': self.pid, 'year': 2027, 'gift_name': 'T-shirt', 'variant': 'M',
                'status': 'delivered', 'delivered_date': '2026-11-28', 'collected_by': 'Pessoa de teste', **extra}

    def test_gifts_are_per_associate_year_and_independent_of_licenses(self):
        self.store.save_gift(self.gift())
        self.store.save_gift(self.gift(year=2028, status='pending', delivered_date='', collected_by=''))
        state = self.store.state()
        self.assertEqual(len(state['gifts']), 2)
        self.assertEqual(state['applications'], [])
        self.assertEqual(next(g for g in state['gifts'] if g['year']==2027)['status'], 'delivered')
        self.assertEqual(next(g for g in state['gifts'] if g['year']==2028)['status'], 'pending')

    def test_delivery_requires_date_and_collector_and_rejects_stale_edits(self):
        for extra in [{'delivered_date': ''}, {'collected_by': ''}, {'delivered_date': 'not-a-date'}, {'status': 'unknown'}, {'year': '2027.5'}]:
            with self.assertRaises(ValueError):
                self.store.save_gift(self.gift(**extra))
        self.store.save_gift(self.gift())
        with self.assertRaises(ValueError):
            self.store.save_gift(self.gift())
        self.store.save_gift(self.gift(version=1, status='pending', delivered_date='', collected_by=''))
        gifts = self.store.state()['gifts']
        self.assertEqual(len(gifts), 1)
        self.assertEqual(gifts[0]['version'], 2)
        self.assertEqual(gifts[0]['status'], 'pending')

    def test_campaign_renaming_preserves_delivery_item(self):
        self.store.save_gift_campaign({'year':2027,'gift_name':'T-shirt'})
        self.store.save_gift(self.gift())
        self.store.save_gift_campaign({'year':2027,'gift_name':'Boné'})
        state = self.store.state()
        self.assertEqual(state['gift_campaigns'][0]['gift_name'], 'Boné')
        self.assertEqual(state['gifts'][0]['gift_name'], 'T-shirt')

    def test_no_delivery_is_inferred_from_license_or_payment(self):
        self.store.save_application({'person_id': self.pid, 'kind':'LP', 'options':['renew'], 'discipline':'Parapente'})
        self.assertEqual(self.store.state()['gifts'], [])

    def eligibility(self, person_id, year=2027):
        with self.store.connect() as db:
            return self.store.gift_eligibility(person_id,year,db)

    def test_only_fee_payers_are_eligible_and_zero_fee_is_not_payment(self):
        pid=self.store.save_person({'name':'Quota por pagar'})
        gift={**self.gift(),'person_id':pid}
        for status in ['pending','delivered','declined']:
            with self.assertRaises(ValueError):
                self.store.save_gift({**gift,'status':status,'delivered_date':gift['delivered_date'] if status=='delivered' else '', 'collected_by':gift['collected_by'] if status=='delivered' else ''})
        self.store.save_gift({**gift,'status':'not_applicable','delivered_date':'','collected_by':''})
        aid=self.store.save_application({'person_id':pid,'kind':'LP','options':['renew'],'club_fee':'0'})
        self.store.payment({'application_id':aid,'amount':'225','paid_date':'2026-11-28','method':'Numerário'})
        self.assertFalse(self.eligibility(pid)['eligible'])
        self.assertFalse(self.eligibility(self.pid,2029)['eligible'])

    def test_partial_license_payment_at_club_fee_threshold_and_refunds(self):
        pid=self.store.save_person({'name':'Piloto com pagamento parcial'})
        aid=self.store.save_application({'person_id':pid,'kind':'LP','options':['renew'],'club_fee':'20'})
        def pay(amount):
            self.store.payment({'application_id':aid,'amount':amount,'paid_date':'2026-11-28','method':'Numerário'})
        pay('19.99');self.assertFalse(self.eligibility(pid)['eligible'])
        pay('.01');self.assertTrue(self.eligibility(pid)['eligible'])
        self.assertGreater(self.store.application(aid)['balance_cents'],0)
        self.store.save_gift({**self.gift(),'person_id':pid})
        pay('-1');self.assertFalse(self.eligibility(pid)['eligible'])
        self.assertEqual(next(g for g in self.store.state()['gifts'] if g['person_id']==pid)['status'],'delivered')
        with self.assertRaises(ValueError):self.store.save_gift({**self.gift(),'person_id':pid,'version':1})
        pay('1');self.assertTrue(self.eligibility(pid)['eligible'])
        a=self.store.application(aid)
        self.store.cancel_application({'id':aid,'version':a['version'],'reason':'Desistência'})
        self.assertFalse(self.eligibility(pid)['eligible'])

    def test_standalone_quota_partial_payments_refunds_and_validation(self):
        pid=self.store.save_person({'name':'Associado sem processo'})
        payment={'person_id':pid,'year':2027,'fee':'20','amount':'10','paid_date':'2026-11-28','method':'Numerário'}
        self.store.club_fee_payment(payment);self.assertFalse(self.eligibility(pid)['eligible'])
        self.store.club_fee_payment(payment);self.assertTrue(self.eligibility(pid)['eligible'])
        self.store.club_fee_payment({**payment,'amount':'-1'});self.assertFalse(self.eligibility(pid)['eligible'])
        self.assertEqual(self.store.state()['applications'],[])
        for extra in [{'fee':'0'},{'fee':'21'},{'amount':'-20'},{'amount':'0'},{'paid_date':''},{'method':'bad'}]:
            with self.assertRaises(ValueError):self.store.club_fee_payment({**payment,**extra})

    def test_lp_and_la_share_one_gift_record(self):
        for kind in ['LP','LA']:
            aid=self.store.save_application({'person_id':self.pid,'kind':kind,'options':['renew'],'club_fee':'20'})
            self.store.payment({'application_id':aid,'amount':'20','paid_date':'2026-11-28','method':'Numerário'})
        self.store.save_gift(self.gift())
        self.assertEqual(len(self.store.state()['gifts']),1)

    def test_quota_only_renewal_for_future_year_needs_no_license_documents_or_forms(self):
        person=self.store.save_person({'name':'Associado só quota'})
        self.store.club_fee_payment({'person_id':person,'year':2029,'fee':'20','amount':'20','paid_date':'2028-11-20','method':'Transferência'})
        self.store.save_gift({'person_id':person,'year':2029,'gift_name':'Boné','status':'pending'})
        state=self.store.state()
        self.assertTrue(self.eligibility(person,2029)['eligible'])
        self.assertEqual(state['applications'],[])
        self.assertEqual(state['batches'],[])
        with self.store.connect() as db:
            self.assertEqual(db.execute('SELECT COUNT(*) FROM attachments').fetchone()[0],0)
            self.assertEqual(db.execute('SELECT COUNT(*) FROM federation_payments').fetchone()[0],0)
