from pathlib import Path
import tempfile
import unittest
from app.medical_dates import default_medical_expiry
from app.store import Store


class MedicalDateTests(unittest.TestCase):
    def test_six_calendar_months_clamp_month_end_and_handle_leap_years(self):
        cases={'2026-11-29':'2027-05-29','2026-08-31':'2027-02-28','2023-08-31':'2024-02-29',
               '2024-02-29':'2024-08-29','2026-10-31':'2027-04-30','2026-12-31':'2027-06-30'}
        for issued,expiry in cases.items():
            with self.subTest(issued=issued):self.assertEqual(default_medical_expiry(issued),expiry)
        for invalid in ['forms','2026-02-31','']:
            with self.assertRaises(ValueError):default_medical_expiry(invalid)

    def test_save_defaults_expiry_when_only_issue_date_is_supplied(self):
        with tempfile.TemporaryDirectory() as folder:
            store=Store(Path(folder)/'club.sqlite3');pid=store.save_person({'name':'Pessoa de teste'})
            aid=store.save_application({'person_id':pid,'kind':'LP','options':['renew'],'medical_date':'2026-08-31'})
            self.assertEqual(store.application(aid)['medical_expiry'],'2027-02-28')
            app=store.application(aid);app['medical_expiry']='';app['medical_date']='2023-08-31'
            store.save_application(app)
            self.assertEqual(store.application(aid)['medical_expiry'],'2024-02-29')

    def test_certificate_specific_expiry_and_saved_records_are_preserved(self):
        with tempfile.TemporaryDirectory() as folder:
            store=Store(Path(folder)/'club.sqlite3');pid=store.save_person({'name':'Pessoa de teste'})
            aid=store.save_application({'person_id':pid,'kind':'LP','options':['renew'],'medical_date':'2026-11-20','medical_expiry':'2027-03-01'})
            app=store.application(aid);app['medical_date']='2026-11-21';store.save_application(app)
            self.assertEqual(store.application(aid)['medical_expiry'],'2027-03-01')
            self.assertEqual(Store(store.path).application(aid)['medical_expiry'],'2027-03-01')

    def test_no_date_is_invented_without_an_issue_date(self):
        with tempfile.TemporaryDirectory() as folder:
            store=Store(Path(folder)/'club.sqlite3');pid=store.save_person({'name':'Pessoa de teste'})
            aid=store.save_application({'person_id':pid,'kind':'LP','options':['renew']})
            self.assertEqual(store.application(aid)['medical_expiry'],'')
