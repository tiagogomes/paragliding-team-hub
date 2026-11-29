"""Store reviewed scans as separate, versioned files for each annual application."""
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from uuid import uuid4
import re
import unicodedata
import warnings
from PIL import Image
from pypdf import PdfReader
from .store import now

MAX_BYTES = 20 * 1024 * 1024
CATEGORIES = {
    'signed_license': 'Ficha final assinada e carimbada',
    'medical': 'Atestado médico assinado', 'guardian': 'Autorização / Mod.06',
    'photo': 'Fotografia', 'payment': 'Comprovativo de pagamento', 'other': 'Outro documento',
}


def validate_scan(raw):
    if not raw or len(raw) > MAX_BYTES:
        raise ValueError('O ficheiro deve ter entre 1 byte e 20 MB.')
    if raw.startswith(b'%PDF-'):
        try:
            reader = PdfReader(BytesIO(raw))
            if reader.is_encrypted or not len(reader.pages):
                raise ValueError()
        except Exception:
            raise ValueError('PDF inválido, vazio ou protegido por palavra-passe.')
        return 'application/pdf', '.pdf'
    try:
        with warnings.catch_warnings():
            warnings.simplefilter('error', Image.DecompressionBombWarning)
            with Image.open(BytesIO(raw)) as im:
                fmt = im.format
                if fmt not in ('JPEG', 'PNG'):
                    raise ValueError()
                im.verify()
    except Exception:
        raise ValueError('Use um PDF, JPEG ou PNG válido (máximo 20 MB).')
    return ('image/jpeg', '.jpg') if fmt == 'JPEG' else ('image/png', '.png')


def storage_filename(app, category, suffix):
    unique = uuid4().hex
    if category not in ('signed_license', 'medical'):
        return unique + suffix
    person = app['snapshot']
    def safe_part(value):
        value = unicodedata.normalize('NFKD', str(value or '')).encode('ascii', 'ignore').decode()
        return re.sub(r'[^A-Za-z0-9_-]+', '_', value).strip('_-')[:80]
    identity = safe_part(person.get('license_number')) or safe_part(person.get('name')) or 'pilot'
    label = 'form' if category == 'signed_license' else 'exam'
    return f'{identity}_{label}_{app["year"]}_{unique}{suffix}'


def save_attachment(store, application_id, filename, category, raw):
    if category not in CATEGORIES:
        raise ValueError('Tipo de documento inválido.')
    mime, suffix = validate_scan(raw)
    filename = Path(str(filename).replace('\\', '/')).name
    filename = ''.join(c for c in filename if c.isprintable())[:200] or 'documento' + suffix
    directory = store.path.parent / 'attachments'
    directory.mkdir(parents=True, exist_ok=True)
    path = None
    created = False
    try:
        with store.connect() as db:
            app = store.application(application_id, db)
            if app.get('cancelled_at'):
                raise ValueError('Reabra o processo antes de anexar novos documentos.')
            storage_name = storage_filename(app, category, suffix)
            path = directory / storage_name
            with path.open('xb') as target:
                created = True
                target.write(raw)
            attachment_id = db.execute('''INSERT INTO attachments(application_id,original_name,storage_name,category,mime,size,sha256,uploaded_at,preparation_revision)
                VALUES(?,?,?,?,?,?,?,?,?)''', (application_id, filename, storage_name, category, mime, len(raw), sha256(raw).hexdigest(), now(), app.get('preparation_revision', 1))).lastrowid
            # The category is an administrator's explicit confirmation, not signature recognition.
            if category in ('signed_license', 'guardian', 'photo') and not app['batch']:
                import json
                data = json.loads(db.execute('SELECT data FROM applications WHERE id=?', (application_id,)).fetchone()[0])
                flag = {'signed_license': 'signed_form_received', 'guardian': 'guardian_received', 'photo': 'photo_received'}[category]
                data[flag] = True
                db.execute('UPDATE applications SET data=?,version=version+1 WHERE id=?', (json.dumps(data), application_id))
            store.audit(db, 'attach', 'application', application_id, {'attachment_id': attachment_id, 'category': category, 'sha256': sha256(raw).hexdigest()})
        return attachment_id
    except Exception:
        if created and path.exists():
            path.unlink()
        raise


def attachment(store, attachment_id):
    with store.connect() as db:
        row = db.execute('SELECT * FROM attachments WHERE id=?', (attachment_id,)).fetchone()
        if not row:
            raise ValueError('Documento não encontrado.')
        row = dict(row)
    path = store.path.parent / 'attachments' / row['storage_name']
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != row['sha256']:
        raise ValueError('O documento foi alterado fora da aplicação. Recupere a cópia original.')
    return row, raw
