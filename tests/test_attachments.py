from io import BytesIO
from pathlib import Path
import tempfile
import unittest
from PIL import Image
from pypdf import PdfWriter
from app.attachments import attachment, save_attachment, validate_scan
from app.store import Store


class AttachmentTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.store = Store(Path(self.temp.name) / 'test.sqlite3')
        pid = self.store.save_person({'name': 'Pessoa de teste'})
        self.aid = self.store.save_application({'person_id': pid, 'kind': 'LP', 'year': 2027,
                                               'options': ['renew'], 'discipline': 'Parapente', 'club_fee': '25'})

    def tearDown(self):
        self.temp.cleanup()

    def test_signed_scan_saved_per_process_without_overwrite(self):
        out = BytesIO()
        pdf = PdfWriter()
        pdf.add_blank_page(width=595, height=842)
        pdf.write(out)
        raw = out.getvalue()
        first = save_attachment(self.store, self.aid, '../assinada.pdf', 'signed_license', raw)
        second = save_attachment(self.store, self.aid, '../assinada.pdf', 'signed_license', raw)
        self.assertNotEqual(first, second)
        item, restored = attachment(self.store, first)
        self.assertEqual(item['original_name'], 'assinada.pdf')
        self.assertEqual(restored, raw)
        app = self.store.application(self.aid)
        self.assertEqual(len(app['attachments']), 2)
        self.assertTrue(app['signed_form_received'])
        pid = self.store.save_person({'name': 'Outra pessoa'})
        other = self.store.save_application({'person_id': pid, 'kind': 'LP', 'options': ['renew'], 'discipline': 'Parapente'})
        self.assertEqual(self.store.application(other)['attachments'], [])

    def test_image_content_validation_and_invalid_uploads(self):
        out = BytesIO()
        Image.new('RGB', (40, 40), 'white').save(out, 'PNG')
        self.assertEqual(validate_scan(out.getvalue()), ('image/png', '.png'))
        for bad in [b'', b'<script>not a scan</script>', b'%PDF-broken', b'\x89PNG\r\n\x1a\ninvalid']:
            with self.assertRaises(ValueError):
                validate_scan(bad)

    def test_renewal_person_updates_are_transactional(self):
        app = self.store.application(self.aid)
        app['person_updates'] = {'nationality': 'Portuguesa', 'sex': 'Feminino'}
        self.store.save_application(app)
        self.assertEqual(self.store.application(self.aid)['snapshot']['nationality'], 'Portuguesa')
        self.assertEqual(self.store.person(app['person_id'])['sex'], 'Feminino')

    def test_signed_form_becomes_outdated_after_pdf_data_changes(self):
        out = BytesIO()
        writer = PdfWriter()
        writer.add_blank_page(width=595, height=842)
        writer.write(out)
        save_attachment(self.store, self.aid, 'signed.pdf', 'signed_license', out.getvalue())
        app = self.store.application(self.aid)
        app['options'] = ['renew', 'ippi']
        self.store.save_application(app)
        updated = self.store.application(self.aid)
        self.assertFalse(updated['signed_form_received'])
        self.assertEqual(updated['preparation_revision'], 2)
        self.assertEqual(updated['attachments'][0]['preparation_revision'], 1)


if __name__ == '__main__':
    unittest.main()
