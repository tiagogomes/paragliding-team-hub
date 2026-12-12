import json
import argparse
from io import BytesIO
from pathlib import Path
import re
import sqlite3
import tempfile
from threading import Thread
import unittest
import zipfile
from pypdf import PdfWriter
from PIL import Image
from urllib.error import HTTPError
from urllib.request import Request, ProxyHandler, build_opener
from http.server import HTTPServer, BaseHTTPRequestHandler
from app.server import bind_address, make_handler
from app.store import Store


class HttpTests(unittest.TestCase):
    def test_bind_address_requires_specific_private_ipv4(self):
        for value in ['127.0.0.1', '192.168.1.10', '10.1.2.3', '172.16.0.5', '172.31.255.254']:
            self.assertEqual(bind_address(value), value)
        for value in ['0.0.0.0', '8.8.8.8', '172.32.0.1', '169.254.1.2', '::', '::1', 'example.com']:
            with self.assertRaises(argparse.ArgumentTypeError):
                bind_address(value)

    def test_explicit_lan_host_allowlist_and_request_token(self):
        with tempfile.TemporaryDirectory() as folder:
            store = Store(Path(folder) / 'test.sqlite3')
            server = HTTPServer(('127.0.0.1', 0), BaseHTTPRequestHandler)
            port = server.server_port
            server.RequestHandlerClass = make_handler(store, port, '192.168.1.10')
            thread = Thread(target=server.serve_forever, daemon=True)
            thread.start()
            opener = build_opener(ProxyHandler({}))
            root = f'http://127.0.0.1:{port}'
            lan_headers = {'Host': f'192.168.1.10:{port}'}
            try:
                with opener.open(Request(root, headers=lan_headers)) as response:
                    token = re.search('name="club-token" content="([^"]+)"', response.read().decode()).group(1)
                with self.assertRaises(HTTPError) as missing_token:
                    opener.open(Request(root + '/api/state', headers=lan_headers))
                self.assertEqual(missing_token.exception.code, 403)
                headers = {**lan_headers, 'X-Club-Token': token, 'Content-Type': 'application/json'}
                with opener.open(Request(root + '/api/people', data=b'{"name":"LAN test"}', headers=headers)) as response:
                    self.assertTrue(json.load(response)['ok'])
                with opener.open(Request(root + '/api/state', headers=headers)) as response:
                    self.assertEqual(len(json.load(response)['people']), 1)
                for host in [f'192.168.1.11:{port}', 'untrusted.example', '192.168.1.10:1']:
                    for path in ['/', '/api/state']:
                        with self.assertRaises(HTTPError) as denied:
                            opener.open(Request(root + path, headers={**headers, 'Host': host}))
                        self.assertEqual(denied.exception.code, 403)
                with self.assertRaises(HTTPError) as denied_post:
                    opener.open(Request(root+'/api/people', data=b'{"name":"Denied"}', headers={**headers, 'Host':'untrusted.example'}))
                self.assertEqual(denied_post.exception.code, 403)
                self.assertEqual(len(store.state()['people']), 1)
            finally:
                server.shutdown()
                thread.join()
                server.server_close()

    def test_local_session_api_and_consistent_backup(self):
        with tempfile.TemporaryDirectory() as folder:
            store = Store(Path(folder) / 'test.sqlite3')
            server = HTTPServer(('127.0.0.1', 0), BaseHTTPRequestHandler)
            port = server.server_port
            server.RequestHandlerClass = make_handler(store, port)
            thread = Thread(target=server.serve_forever, daemon=True)
            thread.start()
            opener = build_opener(ProxyHandler({}))
            root = f'http://127.0.0.1:{port}'
            try:
                with opener.open(root) as response:
                    html = response.read().decode()
                    self.assertIn("frame-ancestors 'none'", response.headers['Content-Security-Policy'])
                token = re.search('name="club-token" content="([^"]+)"', html).group(1)
                self.assertIn('/payments.js',html)
                with opener.open(root+'/payments.js') as response:
                    self.assertIn(b'function summarizePayments', response.read())
                with self.assertRaises(HTTPError) as denied:
                    opener.open(root + '/api/state')
                self.assertEqual(denied.exception.code, 403)
                headers = {'X-Club-Token': token, 'Content-Type': 'application/json'}
                with self.assertRaises(HTTPError) as missing_workbook:
                    opener.open(Request(root + '/api/import/preview', headers=headers))
                self.assertEqual(missing_workbook.exception.code, 400)
                with opener.open(Request(root + '/api/settings', data=json.dumps({'club_name':'Clube HTTP','accent_color':'#315599','default_club_fee_lp':'12'}).encode(), headers=headers)) as response:
                    self.assertTrue(json.load(response)['ok'])
                with opener.open(root + '/theme.css') as response:
                    self.assertIn(b'#315599', response.read())
                request = Request(root + '/api/people', data=json.dumps({'name': 'Pessoa de teste'}).encode(), headers=headers)
                with opener.open(request) as response:
                    self.assertTrue(json.load(response)['ok'])
                with self.assertRaises(HTTPError) as unpaid_gift:
                    opener.open(Request(root+'/api/gifts',data=json.dumps({'person_id':1,'year':2027,'gift_name':'Boné','status':'pending'}).encode(),headers=headers))
                self.assertEqual(unpaid_gift.exception.code,400)
                with opener.open(Request(root+'/api/club-fee-payments',data=json.dumps({'person_id':1,'year':2027,'fee':'20','amount':'20','paid_date':'2026-11-29','method':'Numerário'}).encode(),headers=headers)) as response:
                    self.assertTrue(json.load(response)['ok'])
                with opener.open(Request(root + '/api/state', headers=headers)) as response:
                    state = json.load(response)
                    self.assertEqual(len(state['people']), 1)
                    self.assertEqual(state['applications'], [])
                    self.assertEqual({p['year'] for p in state['form_packages']},{2027})
                    self.assertEqual(state['form_package']['id'],'fpvl/2027/v2')
                    self.assertTrue(state['gift_eligibility'][0]['eligible'])
                with opener.open(Request(root + '/api/backup', headers=headers)) as response:
                    backup = response.read()
                db = sqlite3.connect(':memory:')
                db.deserialize(backup)
                self.assertEqual(db.execute('SELECT COUNT(*) FROM people').fetchone()[0], 1)
                db.close()
                with self.assertRaises(HTTPError) as forged:
                    opener.open(Request(root + '/', headers={'Host': 'untrusted.example'}))
                self.assertEqual(forged.exception.code, 403)
                # Exercise multipart parsing and a backup that includes the stored scan.
                payload = {'person_id': 1, 'kind': 'LP', 'options': ['renew'], 'discipline': 'Parapente', 'club_fee': '25','home_delivery':True,'shipping_fee':'2.50'}
                with opener.open(Request(root + '/api/applications', data=json.dumps(payload).encode(), headers=headers)) as response:
                    aid = json.load(response)['id']
                app=store.application(aid)
                with opener.open(Request(root+'/api/payments',data=json.dumps({'application_id':aid,'amount':'10','paid_date':'2026-12-12','method':'Transferência'}).encode(),headers=headers)) as response:
                    self.assertTrue(json.load(response)['ok'])
                payment=store.application(aid)['payments'][-1]
                correction={'source':'license','payment_id':payment['id'],'expected_method':'Transferência','method':'Numerário'}
                with opener.open(Request(root+'/api/payments/method',data=json.dumps(correction).encode(),headers=headers)) as response:
                    self.assertEqual(json.load(response)['payment_id'],payment['id'])
                self.assertEqual(store.application(aid)['payments'][-1]['method'],'Numerário')
                with self.assertRaises(HTTPError) as stale_method:
                    opener.open(Request(root+'/api/payments/method',data=json.dumps(correction).encode(),headers=headers))
                self.assertEqual(stale_method.exception.code,400)
                # Incomplete drafts are saved, but direct PDF requests cannot bypass required fields.
                with self.assertRaises(HTTPError) as incomplete_pdf:
                    opener.open(Request(root+f'/api/pdf?id={aid}', headers=headers))
                self.assertEqual(incomplete_pdf.exception.code, 400)
                self.assertIn('campos obrigatórios', json.load(incomplete_pdf.exception)['error'])
                with store.connect() as db:
                    self.assertEqual(db.execute("SELECT COUNT(*) FROM audit WHERE action='generate_pdf'").fetchone()[0], 0)
                app['person_updates'] = {'name':'Pessoa de teste', 'birth_date':'1990-05-20',
                    'address':'Rua teste', 'postal_code':'1000-001', 'city':'Lisboa',
                    'document_number':'123', 'document_type':'Cartão Cidadão', 'nationality':'Portugal',
                    'sex':'Masculino', 'nif':'123456789', 'license_number':'12345'}
                store.save_application(app)
                self.assertEqual(store.application(aid)['form_blockers'], [])
                # Missing payment, medical dates and signed uploads do not prevent preparation.
                with opener.open(Request(root+f'/api/pdf?id={aid}', headers=headers)) as response:
                    self.assertEqual(response.headers['Content-Type'], 'application/pdf')
                    self.assertTrue(response.read().startswith(b'%PDF-'))
                self.assertEqual((app['federation_cents'],app['club_cents'],app['shipping_cents'],app['total_cents']),(22500,2500,250,25250))
                with opener.open(Request(root+'/api/export?year=2028',headers=headers)) as response:
                    self.assertEqual(len(response.read().decode('utf-8-sig').splitlines()),1)
                with opener.open(Request(root+'/api/export?year=2027',headers=headers)) as response:
                    exported=response.read().decode('utf-8-sig')
                    self.assertEqual(len(exported.splitlines()),2)
                    self.assertIn('Portes EUR',exported)
                    self.assertIn('225.00;25.00;2.50;Envio para casa',exported)
                pdf = PdfWriter()
                pdf.add_blank_page(width=595, height=842)
                buf = BytesIO()
                pdf.write(buf)
                scan = buf.getvalue()
                boundary = 'ClubTestBoundary'
                body = (f'--{boundary}\r\nContent-Disposition: form-data; name="application_id"\r\n\r\n{aid}\r\n'
                        f'--{boundary}\r\nContent-Disposition: form-data; name="category"\r\n\r\nsigned_license\r\n'
                        f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="signed.pdf"\r\nContent-Type: application/pdf\r\n\r\n').encode() + scan + f'\r\n--{boundary}--\r\n'.encode()
                upload_headers = {**headers, 'Content-Type': 'multipart/form-data; boundary=' + boundary}
                with opener.open(Request(root + '/api/attachments', data=body, headers=upload_headers)) as response:
                    attachment_id = json.load(response)['id']
                with opener.open(Request(root + f'/api/attachment?id={attachment_id}', headers=headers)) as response:
                    self.assertEqual(response.read(), scan)
                logo = BytesIO()
                Image.new('RGB',(30,10),'blue').save(logo,'PNG')
                logo_raw = logo.getvalue()
                logo_body = (f'--{boundary}\r\nContent-Disposition: form-data; name="slot"\r\n\r\nlogo\r\n'
                             f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="club.png"\r\nContent-Type: image/png\r\n\r\n').encode() + logo_raw + f'\r\n--{boundary}--\r\n'.encode()
                with opener.open(Request(root + '/api/club-logos', data=logo_body, headers=upload_headers)) as response:
                    logo_path = json.load(response)['path']
                with opener.open(root + logo_path) as response:
                    self.assertEqual(response.read(), logo_raw)
                with opener.open(Request(root + '/api/backup/full', headers=headers)) as response:
                    archive = zipfile.ZipFile(BytesIO(response.read()))
                self.assertIn('data/club.sqlite3', archive.namelist())
                scans = [n for n in archive.namelist() if n.startswith('data/attachments/')]
                self.assertEqual(len(scans), 1)
                self.assertEqual(archive.read(scans[0]), scan)
                self.assertEqual(archive.read('data' + logo_path), logo_raw)
                self.assertIn('forms/fpvl/2027/v1/LP.pdf',archive.namelist())
                self.assertIn('forms/ipdj/2022-12/v1/medical.pdf',archive.namelist())
                with opener.open(Request(root + '/api/annual/export?year=2027', headers=headers)) as response:
                    annual = zipfile.ZipFile(BytesIO(response.read()))
                self.assertEqual(annual.read('documentos/' + scans[0].rsplit('/',1)[1]), scan)
                base = json.loads(annual.read('renewal-base.json'))
                with opener.open(Request(root + '/api/annual-base/preview', data=json.dumps({'base':base}).encode(), headers=headers)) as response:
                    preview = json.load(response)
                self.assertEqual(preview['preserved'],1)
                with opener.open(Request(root + '/api/annual-base/commit', data=json.dumps({'base':base,'preview_token':preview['preview_token']}).encode(), headers=headers)) as response:
                    self.assertTrue(json.load(response)['ok'])
                with self.assertRaises(HTTPError) as denied_annual:
                    opener.open(root + '/api/annual/export?year=2027')
                self.assertEqual(denied_annual.exception.code,403)
                app = store.application(aid)
                cancel_payload = json.dumps({'id':aid,'version':app['version'],'reason':'Desistência de teste'}).encode()
                with opener.open(Request(root+'/api/applications/cancel',data=cancel_payload,headers=headers)) as response:
                    self.assertTrue(json.load(response)['ok'])
                with self.assertRaises(HTTPError) as cancelled_pdf:
                    opener.open(Request(root+f'/api/pdf?id={aid}',headers=headers))
                self.assertEqual(cancelled_pdf.exception.code,400)
                app = store.application(aid)
                with opener.open(Request(root+'/api/applications/reopen',data=json.dumps({'id':aid,'version':app['version']}).encode(),headers=headers)) as response:
                    self.assertTrue(json.load(response)['ok'])
                app=store.application(aid)
                with self.assertRaises(HTTPError) as active_delete:
                    opener.open(Request(root+'/api/applications/delete',data=json.dumps({'id':aid,'version':app['version'],'confirm_delete':True}).encode(),headers=headers))
                self.assertEqual(active_delete.exception.code,400)
                store.cancel_application({'id':aid,'version':app['version'],'reason':'Substituir preparação'})
                app=store.application(aid)
                with opener.open(Request(root+'/api/applications/delete',data=json.dumps({'id':aid,'version':app['version'],'confirm_delete':True}).encode(),headers=headers)) as response:
                    self.assertEqual(json.load(response)['deleted_id'],aid)
                self.assertEqual(store.state()['applications'],[])
            finally:
                server.shutdown()
                thread.join()
                server.server_close()


if __name__ == '__main__':
    unittest.main()
