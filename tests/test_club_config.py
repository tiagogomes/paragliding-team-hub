from io import BytesIO
import json
from pathlib import Path
import tempfile
import unittest
from PIL import Image
from app.branding import save_logo, theme
from app.store import Store


class ClubConfigTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.store = Store(Path(self.temp.name) / 'club.sqlite3')

    def tearDown(self):
        self.temp.cleanup()

    def test_fresh_clubs_have_no_club_identity_or_records(self):
        s = self.store.settings()
        self.assertEqual(s['club_name'], '')
        self.assertEqual(s['logo'], '')
        self.assertEqual(s['import_workbook'], '')
        self.assertEqual(s['club_short_name'], '')
        self.assertEqual(self.store.state()['people'], [])

    def test_club_defaults_apply_to_new_applications_and_preserve_snapshots(self):
        self.store.save_settings({'club_name': 'Clube do Norte', 'club_short_name': 'Norte',
            'default_club_fee_lp': '30', 'default_club_fee_la': '15', 'default_discipline': 'Paramotor',
            'default_instructor': 'Instrutor Teste', 'default_instructor_license': '456'})
        pid = self.store.save_person({'name': 'Pessoa Teste'})
        aid = self.store.save_application({'person_id': pid, 'kind':'LP', 'options':['renew']})
        before = self.store.application(aid)
        self.assertEqual(before['club_fee'], '30')
        self.assertEqual(before['discipline'], 'Paramotor')
        self.assertEqual(before['organization']['club_name'], 'Clube do Norte')
        self.store.save_settings({'club_name':'Clube do Sul', 'default_club_fee_lp':'45'})
        self.assertEqual(self.store.application(aid)['organization'], before['organization'])
        self.assertEqual(self.store.application(aid)['total_cents'], 25500)
        self.assertEqual(self.store.settings()['default_club_fee_la'], '15.00')

    def test_invalid_profiles_cannot_inject_paths_or_css(self):
        for bad in [{'accent_color':'red; display:none'}, {'logo':'https://example.com/logo.png'},
                    {'logo':'/branding/../../file'}, {'default_club_fee_lp':'-1'},
                    {'import_workbook':'../private.xlsx'}, {'import_workbook':'C:\\private.xlsx'}]:
            with self.assertRaises(ValueError):
                self.store.save_settings(bad)

    def test_logo_upload_and_club_isolation(self):
        image = BytesIO()
        Image.new('RGB',(80,30),'blue').save(image,'PNG')
        path = save_logo(self.store,'logo',image.getvalue())
        self.assertEqual(self.store.settings()['logo'],path)
        self.assertEqual((self.store.path.parent / path.lstrip('/')).read_bytes(),image.getvalue())
        self.store.save_settings({'club_name':'Outro clube','accent_color':'#115599'})
        self.assertEqual(self.store.settings()['logo'],path)
        self.assertIn(b'#115599',theme(self.store.settings()))
        other=Store(Path(self.temp.name)/'other'/'club.sqlite3')
        self.assertEqual(other.settings()['logo'],'')

    def test_existing_installation_preserves_identity_on_upgrade(self):
        legacy={'club_name':'Clube de Montanha de Teste','school_name':'Escola existente'}
        with self.store.connect() as db:
            db.execute('UPDATE settings SET data=? WHERE id=1',(json.dumps(legacy),))
        upgraded=Store(self.store.path)
        self.assertEqual(upgraded.settings()['school_name'],'Escola existente')
        self.assertEqual(upgraded.settings()['logo'],'')
        self.assertEqual(upgraded.settings()['club_name'],legacy['club_name'])
        self.assertEqual(upgraded.settings()['club_short_name'],'')
