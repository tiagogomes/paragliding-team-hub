"""Browser interface with local-only default and explicit private-LAN binding."""
import argparse
import csv
from email.parser import BytesParser
from email.policy import default as email_policy
from functools import lru_cache
from http.server import BaseHTTPRequestHandler, HTTPServer
from io import StringIO
import json
from ipaddress import IPv4Address, IPv4Network
import re
from pathlib import Path
import secrets
import shutil
import sqlite3
import tempfile
import zipfile
from urllib.parse import parse_qs, urlparse
import webbrowser
from .attachments import attachment, save_attachment, MAX_BYTES
from .importer import inspect_workbook
from .pdf_forms import generate
from .store import Store
from .branding import save_logo, theme
from .form_packages import load_package, validated_packages
from .annual import export_year, import_base, year_number
from .date_display import portuguese_date

ROOT = Path(__file__).resolve().parents[1]


def bind_address(value):
    try:
        address = IPv4Address(value)
    except ValueError:
        raise argparse.ArgumentTypeError('Use 127.0.0.1 ou o IPv4 privado deste computador.')
    if str(address) != '127.0.0.1' and not any(address in IPv4Network(network) for network in
            ('10.0.0.0/8', '172.16.0.0/12', '192.168.0.0/16')):
        raise argparse.ArgumentTypeError('Use 127.0.0.1 ou um endereço IPv4 de rede privada.')
    return str(address)


def make_handler(store, port, host='127.0.0.1'):
    host = bind_address(host)
    allowed_hosts = {f'127.0.0.1:{port}', f'localhost:{port}', f'{host}:{port}'}
    token = secrets.token_urlsafe(32)

    @lru_cache(maxsize=1)
    def source(filename):
        if not filename:
            raise ValueError('Selecione o Excel deste clube nas definições e guarde antes de importar.')
        return inspect_workbook(ROOT / filename)

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format, *args):
            # Avoid logging associate identifiers or exported document URLs.
            pass

        def reply(self, raw, mime='application/json; charset=utf-8', status=200, filename=None):
            if not isinstance(raw, bytes):
                raw = json.dumps(raw, ensure_ascii=False).encode('utf-8')
            self.send_response(status)
            self.send_header('Content-Type', mime)
            self.send_header('Content-Length', str(len(raw)))
            self.send_header('Cache-Control', 'no-store')
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.send_header('Referrer-Policy', 'no-referrer')
            self.send_header('Content-Security-Policy', "default-src 'self'; script-src 'self'; style-src 'self'; frame-ancestors 'none'; object-src 'none'; base-uri 'none'")
            if filename:
                self.send_header('Content-Disposition', f'attachment; filename="{filename}"')
            self.end_headers()
            self.wfile.write(raw)

        def valid_host(self):
            return self.headers.get('Host') in allowed_hosts

        def authorized(self):
            return self.valid_host() and secrets.compare_digest(self.headers.get('X-Club-Token', ''), token)

        def full_backup(self):
            # Stream the archive from disk; do not hold all scanned files in memory.
            with tempfile.TemporaryFile() as out:
                with zipfile.ZipFile(out, 'w', compression=zipfile.ZIP_DEFLATED) as bundle:
                    backup = sqlite3.connect(':memory:')
                    try:
                        with store.connect() as db:
                            db.backup(backup)
                            scans = list(db.execute('SELECT storage_name FROM attachments'))
                        bundle.writestr('data/club.sqlite3', backup.serialize())
                    finally:
                        backup.close()
                    for scan in scans:
                        name = scan['storage_name']
                        bundle.write(store.path.parent / 'attachments' / name, 'data/attachments/' + name)
                    branding = store.path.parent / 'branding'
                    if branding.exists():
                        for path in branding.iterdir():
                            if path.is_file():
                                bundle.write(path, 'data/branding/' + path.name)
                    # Preserve archived originals/mappings as well as the active forms.
                    for path in (ROOT / 'forms').rglob('*'):
                        if path.is_file():
                            bundle.write(path, path.relative_to(ROOT).as_posix())
                length = out.tell()
                out.seek(0)
                self.send_response(200)
                self.send_header('Content-Type', 'application/zip')
                self.send_header('Content-Length', str(length))
                self.send_header('Content-Disposition', 'attachment; filename="club-backup-completo.zip"')
                self.send_header('Cache-Control', 'no-store')
                self.send_header('X-Content-Type-Options', 'nosniff')
                self.end_headers()
                shutil.copyfileobj(out, self.wfile)

        def do_GET(self):
            if not self.valid_host():
                return self.reply({'error': 'Host inválido.'}, status=403)
            parsed = urlparse(self.path)
            if parsed.path == '/theme.css':
                return self.reply(theme(store.settings()), 'text/css; charset=utf-8')
            if re.fullmatch(r'/branding/[a-f0-9]{32}\.(png|jpg)', parsed.path):
                path = store.path.parent / 'branding' / parsed.path.rsplit('/', 1)[1]
                if not path.is_file():
                    return self.reply({'error': 'Logótipo não encontrado.'}, status=404)
                return self.reply(path.read_bytes(), 'image/png' if path.suffix == '.png' else 'image/jpeg')
            if parsed.path in ['/', '/app.js', '/dates.js', '/seasons.js', '/quotas.js', '/payments.js', '/renewal.js', '/annual.js', '/gifts.js', '/club.js', '/style.css', '/brand.css']:
                name = 'index.html' if parsed.path == '/' else parsed.path[1:]
                raw = (ROOT / 'web' / name).read_bytes()
                if name == 'index.html':
                    raw = raw.replace(b'__TOKEN__', token.encode())
                mime = 'text/html' if name.endswith('.html') else 'text/css' if name.endswith('.css') else 'text/javascript'
                return self.reply(raw, mime + '; charset=utf-8')
            if not self.authorized():
                return self.reply({'error': 'Sessão inválida. Reabra a página local.'}, status=403)
            try:
                if parsed.path == '/api/annual/export':
                    year = year_number(parse_qs(parsed.query).get('year', [''])[0])
                    with tempfile.TemporaryFile() as out:
                        export_year(store, year, out)
                        length = out.tell()
                        out.seek(0)
                        self.send_response(200)
                        self.send_header('Content-Type', 'application/zip')
                        self.send_header('Content-Length', str(length))
                        self.send_header('Content-Disposition', f'attachment; filename="clube-epoca-{year}.zip"')
                        self.send_header('Cache-Control', 'no-store')
                        self.send_header('X-Content-Type-Options', 'nosniff')
                        self.end_headers()
                        shutil.copyfileobj(out, self.wfile)
                    return
                if parsed.path == '/api/state':
                    workbooks = sorted(p.name for p in ROOT.iterdir() if p.is_file() and p.suffix.lower() in ('.xlsx', '.xlsm') and not p.name.startswith('~$'))
                    active = load_package()
                    packages = validated_packages()
                    catalogs = {p['id']:p['catalog'] for p in packages}
                    return self.reply({**store.state(), 'workbooks': workbooks, 'catalog': active['catalog'], 'catalogs': catalogs,
                        'form_package': {k: active[k] for k in ['id','year','revision','federation']},
                        'form_packages': [{k:p[k] for k in ['id','year','revision','federation']} for p in packages],
                        'person_fields': __import__('app.store', fromlist=['PERSON_FIELDS']).PERSON_FIELDS})
                if parsed.path == '/api/import/preview':
                    data = source(store.settings()['import_workbook'])
                    return self.reply({k: v for k, v in data.items() if k != 'rows'})
                if parsed.path == '/api/pdf':
                    params = parse_qs(parsed.query)
                    application = store.application(int(params['id'][0]))
                    if application.get('cancelled_at'):
                        raise ValueError('Reabra o processo antes de gerar formulários.')
                    kind = params.get('kind', [application['kind']])[0]
                    if kind not in [application['kind'], 'MED']:
                        raise ValueError('Tipo de formulário inválido.')
                    if kind != 'MED' and application['form_blockers']:
                        raise ValueError('Preencha os campos obrigatórios antes de gerar a ficha: ' + '; '.join(application['form_blockers']))
                    raw = generate(ROOT, kind, application['snapshot'], application, application.get('organization', store.settings()))
                    with store.connect() as db:
                        store.audit(db, 'generate_pdf', 'application', application['id'], {'kind': kind})
                    return self.reply(raw, 'application/pdf', filename=f'{kind}-{application["year"]}-{application["id"]}.pdf')
                if parsed.path == '/api/attachment':
                    item, raw = attachment(store, int(parse_qs(parsed.query)['id'][0]))
                    # Use a generated ASCII name for the header. Original names remain in the UI.
                    suffix = {'application/pdf': '.pdf', 'image/jpeg': '.jpg', 'image/png': '.png'}[item['mime']]
                    return self.reply(raw, item['mime'], filename=f'documento-{item["id"]}{suffix}')
                if parsed.path == '/api/export':
                    year_param = parse_qs(parsed.query).get('year')
                    export_season = year_number(year_param[0]) if year_param else None
                    text = StringIO(newline='')
                    writer = csv.writer(text, delimiter=';')
                    writer.writerow(['Processo', 'Ano', 'Tipo', 'Nome', 'Total EUR', 'Pago EUR', 'Saldo EUR', 'Lote', 'Envio', 'Receção cartão', 'Entrega cartão', 'Entregue a', 'Cancelado em', 'Motivo cancelamento', 'FPVL EUR', 'Quota EUR', 'Portes EUR', 'Entrega do cartão'])
                    for a in store.state()['applications']:
                        if export_season is not None and a['year'] != export_season:
                            continue
                        row = [a['id'], a['year'], a['kind'], a['snapshot']['name'],
                               f'{a["total_cents"]/100:.2f}', f'{a["paid_cents"]/100:.2f}', f'{a["balance_cents"]/100:.2f}',
                               a['batch']['name'] if a['batch'] else '', portuguese_date(a.get('submitted_date', '')),
                               portuguese_date(a.get('card_received_date', '')), portuguese_date(a.get('card_delivered_date', '')), a.get('delivered_to', ''), portuguese_date(a.get('cancelled_at',''), timestamp=True), a.get('cancellation_reason',''),
                               f'{a["federation_cents"]/100:.2f}',f'{a["club_cents"]/100:.2f}',f'{a["shipping_cents"]/100:.2f}', 'Envio para casa' if a['home_delivery'] else 'Entrega pelo clube']
                        writer.writerow([("'" + str(v)) if isinstance(v, str) and v.lstrip().startswith(('=', '+', '-', '@')) else v for v in row])
                    return self.reply(b'\xef\xbb\xbf' + text.getvalue().encode('utf-8'), 'text/csv; charset=utf-8', filename='processos.csv')
                if parsed.path == '/api/backup':
                    backup = sqlite3.connect(':memory:')
                    with store.connect() as db:
                        db.backup(backup)
                    raw = backup.serialize()
                    backup.close()
                    return self.reply(raw, 'application/octet-stream', filename='club-backup.sqlite3')
                if parsed.path == '/api/backup/full':
                    return self.full_backup()
                self.reply({'error': 'Não encontrado.'}, status=404)
            except (ValueError, KeyError, sqlite3.IntegrityError) as e:
                self.reply({'error': str(e)}, status=400)
            except FileNotFoundError:
                self.reply({'error': 'Ficheiro de origem em falta na pasta do projeto.'}, status=400)

        def do_POST(self):
            if not self.authorized():
                return self.reply({'error': 'Sessão inválida. Reabra a página local.'}, status=403)
            try:
                size = int(self.headers.get('Content-Length', '0'))
                if urlparse(self.path).path in ['/api/attachments', '/api/club-logos']:
                    if not 0 < size <= MAX_BYTES + 65536:
                        raise ValueError('O ficheiro excede o limite de 20 MB.')
                    content_type = self.headers.get('Content-Type', '')
                    if not content_type.startswith('multipart/form-data;') or '\r' in content_type or '\n' in content_type:
                        raise ValueError('Formato de upload inválido.')
                    message = BytesParser(policy=email_policy).parsebytes(
                        ('Content-Type: ' + content_type + '\r\nMIME-Version: 1.0\r\n\r\n').encode() + self.rfile.read(size))
                    if not message.is_multipart():
                        raise ValueError('Upload inválido.')
                    parts = {}
                    for part in message.iter_parts():
                        name = part.get_param('name', header='content-disposition')
                        if name in parts:
                            raise ValueError('Campo de upload repetido.')
                        parts[name] = part
                    part = parts['file']
                    if urlparse(self.path).path == '/api/club-logos':
                        logo_path = save_logo(store, parts['slot'].get_content().strip(), part.get_payload(decode=True))
                        return self.reply({'ok': True, 'path': logo_path})
                    aid = int(parts['application_id'].get_content())
                    category = parts['category'].get_content().strip()
                    attachment_id = save_attachment(store, aid, part.get_filename() or 'documento', category, part.get_payload(decode=True))
                    return self.reply({'ok': True, 'id': attachment_id})
                path = urlparse(self.path).path
                limit = 10000000 if path in ['/api/annual-base/preview', '/api/annual-base/commit'] else 1000000
                if not 0 < size <= limit:
                    raise ValueError('Pedido vazio ou demasiado grande.')
                data = json.loads(self.rfile.read(size))
                if not isinstance(data, dict):
                    raise ValueError('Pedido inválido.')
                path = urlparse(self.path).path
                result = {}
                if path in ['/api/annual-base/preview', '/api/annual-base/commit']:
                    result = import_base(store, data.get('base'), commit=path.endswith('/commit'), preview_token=data.get('preview_token'))
                elif path == '/api/people':
                    result = {'id': store.save_person(data)}
                elif path in ['/api/applications/cancel', '/api/applications/reopen']:
                    result = {'id': store.cancel_application(data, reopen=path.endswith('/reopen'))}
                elif path == '/api/applications/delete':
                    result = store.delete_application(data)
                elif path == '/api/applications/refresh-person':
                    result = {'id':store.refresh_application_person(data)}
                elif path == '/api/applications':
                    result = {'id': store.save_application(data)}
                elif path == '/api/payments':
                    store.payment(data)
                elif path == '/api/payments/method':
                    result = store.correct_payment_method(data)
                elif path == '/api/federation-payments':
                    store.federation_payment(data)
                elif path == '/api/batches':
                    result = {'id': store.batch(data)}
                elif path == '/api/cards':
                    store.card(data)
                elif path == '/api/settings':
                    store.save_settings(data)
                elif path == '/api/gifts':
                    store.save_gift(data)
                elif path == '/api/club-fee-payments':
                    store.club_fee_payment(data)
                elif path == '/api/gift-campaigns':
                    store.save_gift_campaign(data)
                elif path == '/api/import/commit':
                    filename = store.settings()['import_workbook']
                    if not filename:
                        raise ValueError('Selecione e guarde o Excel deste clube antes de importar.')
                    current = inspect_workbook(ROOT / filename)
                    if current['sha256'] != data.get('sha256'):
                        source.cache_clear()
                        raise ValueError('O ficheiro mudou. Volte a pré-visualizar a importação.')
                    result = store.import_rows(current)
                else:
                    return self.reply({'error': 'Não encontrado.'}, status=404)
                self.reply({'ok': True, **result})
            except sqlite3.IntegrityError:
                self.reply({'error': 'Já existe um processo deste tipo para este associado e ano.'}, status=400)
            except (ValueError, KeyError, TypeError) as e:
                self.reply({'error': str(e)}, status=400)
            except FileNotFoundError:
                self.reply({'error': 'Ficheiro de origem em falta.'}, status=400)

    return Handler


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--port', type=int, default=8765)
    parser.add_argument('--host', type=bind_address, default='127.0.0.1',
                        help='127.0.0.1 por defeito; indique o IPv4 privado deste computador para acesso LAN.')
    parser.add_argument('--no-browser', action='store_true')
    instance_config = ROOT / 'data' / 'instance.json'
    configured_database = json.loads(instance_config.read_text(encoding='utf-8')).get('database', 'data/club.sqlite3') if instance_config.exists() else 'data/club.sqlite3'
    parser.add_argument('--database', type=Path, default=ROOT / configured_database)
    args = parser.parse_args()
    store = Store(args.database)
    server = HTTPServer((args.host, args.port), make_handler(store, args.port, args.host))
    url = f'http://{args.host}:{args.port}'
    print(f'Club Manager: {url}', flush=True)
    if args.host != '127.0.0.1':
        print('Modo LAN sem autenticação: limite a firewall aos computadores autorizados. '
              'Todos os clientes permitidos têm acesso completo. Atualize a página para ver alterações de outro operador.', flush=True)
    if not args.no_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == '__main__':
    main()
