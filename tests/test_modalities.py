from io import BytesIO
from pathlib import Path
import tempfile
import unittest
from pypdf import PdfReader
from app.store import Store
from app.pdf_forms import generate

ROOT=Path(__file__).resolve().parents[1]


class ModalityTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.store=Store(Path(self.temp.name)/'club.sqlite3')
        self.store.save_settings({'club_name':'Clube de Teste','medical_club_name':'Clube de Teste'})
        self.pid=self.store.save_person({'name':'Piloto Fictício Multimodal','birth_date':'1990-05-20'})

    def tearDown(self):
        self.temp.cleanup()

    def test_multiple_modalities_persist_and_fill_all_selected_boxes(self):
        out=ROOT/'tmp'/'pdf-tests'
        out.mkdir(parents=True,exist_ok=True)
        for kind,prefix in [('LP','F03_LP_'),('LA','F05_LA_')]:
            aid=self.store.save_application({'person_id':self.pid,'kind':kind,'year':2027,
                'options':['renew'],'disciplines':['Paramotor','Parapente']})
            app=self.store.application(aid)
            self.assertEqual(app['disciplines'],['Parapente','Paramotor'])
            self.assertEqual(app['discipline'],'Parapente / Paramotor')
            raw=generate(ROOT,kind,app['snapshot'],app,app['organization'])
            (out/(kind+'-multi.pdf')).write_bytes(raw)
            fields=PdfReader(BytesIO(raw)).get_fields()
            for suffix in ['PP','PM']:
                self.assertEqual(fields[prefix+suffix]['/V'],'/Yes')
            for suffix in ['AD','PK']:
                self.assertEqual(fields[prefix+suffix]['/V'],'/Off')
        raw=generate(ROOT,'MED',app['snapshot'],app,app['organization'])
        (out/'MED-multi.pdf').write_bytes(raw)
        self.assertEqual(PdfReader(BytesIO(raw)).get_fields()['modalidade']['/V'],'Parapente / Paramotor')

    def test_multiple_defaults_and_legacy_single_values(self):
        self.store.save_settings({'default_disciplines':['Paramotor','Parapente']})
        aid=self.store.save_application({'person_id':self.pid,'kind':'LP','options':['renew']})
        self.assertEqual(self.store.application(aid)['disciplines'],['Parapente','Paramotor'])
        self.store.save_settings({'default_discipline':'Asa Delta'})
        self.assertEqual(self.store.settings()['default_disciplines'],['Asa Delta'])
        old=self.store.save_application({'person_id':self.pid,'kind':'LA','options':['renew'],'discipline':'Paramotor'})
        self.assertEqual(self.store.application(old)['disciplines'],['Paramotor'])

    def test_invalid_empty_or_duplicate_selections_are_rejected(self):
        for selected in [[],['Swimming'],['Parapente','Parapente'],None]:
            with self.assertRaises(ValueError):
                self.store.save_application({'person_id':self.pid,'kind':'LP','options':['renew'],'disciplines':selected})
            with self.assertRaises(ValueError):
                self.store.save_settings({'default_disciplines':selected})


if __name__=='__main__':
    unittest.main()
