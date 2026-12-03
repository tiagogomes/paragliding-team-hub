import json
from pathlib import Path
import tempfile
import unittest

from app.store import Store, dates


class LegacyDateTests(unittest.TestCase):
    def test_calendar_dates_normalize_without_changing_their_meaning(self):
        for value in ('19/8/2020', '19-08-2020', '19.08.2020', ' 2020-08-19 '):
            data = {'document_expiry': value}
            dates(data, ['document_expiry'])
            self.assertEqual(data['document_expiry'], '2020-08-19')
        for value in ('31/2/2020', 'forms', '2020-13-19'):
            with self.assertRaisesRegex(ValueError, 'Data inválida em validade do documento'):
                dates({'document_expiry': value}, ['document_expiry'])

    def test_person_save_accepts_day_first_dates(self):
        with tempfile.TemporaryDirectory() as folder:
            store = Store(Path(folder) / 'test.sqlite3')
            pid = store.save_person({'name':'Pessoa teste', 'birth_date':'8/11/1984',
                                     'document_issued':'19/8/2015', 'document_expiry':'19/8/2020'})
            person = store.person(pid)
            self.assertEqual([person[k] for k in ('birth_date','document_issued','document_expiry')],
                             ['1984-11-08', '2015-08-19', '2020-08-19'])

    def test_renewal_normalizes_legacy_dates_outside_wizard_fields(self):
        with tempfile.TemporaryDirectory() as folder:
            store = Store(Path(folder) / 'test.sqlite3')
            pid = store.save_person({'name':'Pessoa teste', 'birth_date':'1984-11-08'})
            with store.connect() as db:
                person = json.loads(db.execute('SELECT data FROM people WHERE id=?', (pid,)).fetchone()[0])
                person['document_expiry'] = '19/8/2020'
                db.execute('UPDATE people SET data=? WHERE id=?', (json.dumps(person), pid))
            data = {'person_id':pid, 'year':2027, 'kind':'LP', 'options':['renew'], 'discipline':'Parapente',
                    'club_fee':'25', 'person_updates':{'nationality':'Portugal'}}
            aid = store.save_application(data)
            self.assertEqual(store.application(aid)['snapshot']['document_expiry'], '2020-08-19')
            self.assertEqual(store.person(pid)['document_expiry'], '2020-08-19')

    def test_invalid_legacy_date_rejects_renewal_without_partial_save(self):
        with tempfile.TemporaryDirectory() as folder:
            store = Store(Path(folder) / 'test.sqlite3')
            pid = store.save_person({'name':'Pessoa teste'})
            with store.connect() as db:
                person = json.loads(db.execute('SELECT data FROM people WHERE id=?', (pid,)).fetchone()[0])
                person['document_expiry'] = '31/2/2020'
                db.execute('UPDATE people SET data=? WHERE id=?', (json.dumps(person), pid))
            with self.assertRaisesRegex(ValueError, 'validade do documento'):
                store.save_application({'person_id':pid, 'year':2027, 'kind':'LP', 'options':['renew'],
                                        'discipline':'Parapente', 'person_updates':{'name':'Changed'}})
            self.assertEqual(store.person(pid)['name'], 'Pessoa teste')
            with store.connect() as db:
                self.assertEqual(db.execute('SELECT COUNT(*) FROM applications').fetchone()[0], 0)
