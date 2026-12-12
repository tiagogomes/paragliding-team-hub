from io import BytesIO
from pathlib import Path
import tempfile
import unittest

from pypdf import PdfReader
from app.form_packages import ROOT, load_package
from app.pdf_forms import generate, field_values
from app.store import Store


class PilotV2Tests(unittest.TestCase):
    def test_new_process_uses_v2_prices_and_preserves_archived_process(self):
        with tempfile.TemporaryDirectory() as folder:
            store = Store(Path(folder) / 'test.sqlite3')
            first = store.save_person({'name':'Pessoa anterior'})
            second = store.save_person({'name':'Pessoa nova'})
            old_id = store.save_application({'person_id':first, 'kind':'LP', 'year':2027,
                'template_package':'fpvl/2027/v1', 'options':['renew'], 'club_fee':'25'})
            old = store.application(old_id)
            new_id = store.save_application({'person_id':second, 'kind':'LP', 'year':2027,
                'options':['renew','instructor_activation'], 'club_fee':'25'})
            current = store.application(new_id)
            self.assertEqual(current['template_package'], 'fpvl/2027/v2')
            self.assertEqual((current['federation_cents'], current['total_cents']), (32500, 35000))
            self.assertEqual(store.application(old_id), old)
            self.assertEqual(old['template_package'], 'fpvl/2027/v1')
            self.assertEqual(old['federation_cents'], 22500)
            self.assertEqual(load_package()['paths']['LA'], load_package(package_id='fpvl/2027/v1')['paths']['LA'])
            self.assertEqual(load_package()['paths']['MED'], load_package(package_id='fpvl/2027/v1')['paths']['MED'])

    def test_real_v2_fields_widgets_and_unselected_options_round_trip(self):
        package = load_package(package_id='fpvl/2027/v2')
        person = {'name':'João Gonçalves', 'sex':'Masculino', 'birth_date':'1984-11-08',
                  'license_number':'PRT 12345', 'document_type':'Cartão Cidadão'}
        organization = {'club_name':'Clube de teste'}
        for options in (['renew','ippi','instructor_activation'], ['issue']):
            app = {'kind':'LP', 'year':2027, 'options':options, 'disciplines':['Parapente','Paramotor'],
                   'template_package':package['id'], 'template_fingerprint':package['fingerprint']}
            reader = PdfReader(BytesIO(generate(ROOT, 'LP', person, app, organization)))
            fields = reader.get_fields()
            expected = field_values('LP', person, app, organization)
            self.assertEqual(str(fields['F03_LP_IPPI-CARTAO']['/V']), '/Yes' if 'ippi' in options else '/Off')
            self.assertEqual(str(fields['F03_LP_LINST']['/V']), '/Yes' if 'instructor_activation' in options else '/Off')
            self.assertEqual(str(fields['F03_LP_LP_num']['/V']), '' if 'issue' in options else '12345')
            checked = set()
            for page in reader.pages:
                for ref in page.get('/Annots', []):
                    widget = ref.get_object()
                    name = str(widget.get('/T',''))
                    if name not in expected:
                        continue
                    checked.add(name)
                    self.assertEqual(str(widget.get('/V','')), str(expected[name]))
                    self.assertEqual(str(fields[name].get('/V','')), str(expected[name]))
                    self.assertIsNotNone(widget.get('/AP',{}).get('/N'))
                    if widget.get('/FT') == '/Btn':
                        self.assertEqual(str(widget['/AS']), str(expected[name]))
            self.assertEqual(checked, set(expected))
            for blank in ['F03_LP_ass_clube', 'F03_LP_ass_piloto', 'F03_LP_data_ass_piloto', 'F04_LP_data_verific']:
                self.assertFalse(fields[blank].get('/V'))
