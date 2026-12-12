import json
import sqlite3
from uuid import uuid4
from contextlib import contextmanager
from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from .catalog import validate_options
from .club_config import DEFAULTS, validate_settings
from .form_packages import load_package
from .disciplines import normalize_disciplines, application_disciplines
from .medical_dates import default_medical_expiry

PERSON_FIELDS = ['name', 'nickname', 'membership_number', 'membership_status', 'role', 'birth_date', 'nationality', 'sex', 'education', 'profession',
                 'address', 'postal_code', 'city', 'document_type', 'document_number', 'document_issued',
                 'document_expiry', 'nif', 'home_phone', 'work_phone', 'mobile', 'fax', 'email', 'level',
                 'license_number', 'tandem', 'instructor_status', 'endorsement1', 'endorsement2', 'endorsement3', 'notes']
APP_FIELDS = ['discipline', 'instructor', 'instructor_license', 'course_start', 'theory_exam', 'practical_exam',
              'discovery', 'medical_date', 'medical_expiry', 'medical_reference', 'signed_form_received',
              'photo_received', 'guardian_received', 'notes', 'submitted_date', 'card_received_date',
              'card_delivered_date', 'delivered_to']


def now():
    return datetime.now(timezone.utc).isoformat()


def cents(value):
    try:
        result = Decimal(str(value).replace(',', '.'))
        if not result.is_finite() or result != result.quantize(Decimal('.01')) or abs(result) > 1000000:
            raise ValueError('Valor monetário inválido.')
        return int(result * 100)
    except (InvalidOperation, TypeError):
        raise ValueError('Valor monetário inválido.')


def dates(data, keys):
    for key in keys:
        if data.get(key):
            value = str(data[key]).strip()
            try:
                normalized = date.fromisoformat(value).isoformat()
            except ValueError:
                normalized = None
                for fmt in ('%d/%m/%Y', '%d-%m-%Y', '%d.%m.%Y'):
                    try:
                        normalized = datetime.strptime(value, fmt).date().isoformat()
                        break
                    except ValueError:
                        pass
                if normalized is None:
                    label = {'birth_date':'data de nascimento', 'document_issued':'data de emissão do documento',
                             'document_expiry':'validade do documento'}.get(key, key)
                    raise ValueError(f'Data inválida em {label}: {value}. Use AAAA-MM-DD ou DD/MM/AAAA.') from None
            data[key] = normalized


def charge_recipient(charge):
    # Existing snapshots have no recipient field: classify their original IDs.
    return charge.get('recipient', {'club':'club','shipping':'shipping'}.get(charge['id'],'federation'))


class Store:
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as db:
            db.executescript('''
            CREATE TABLE IF NOT EXISTS people(id INTEGER PRIMARY KEY, data TEXT NOT NULL,
                source_key TEXT UNIQUE, created_at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS archive_identity(id INTEGER PRIMARY KEY CHECK(id=1), club_id TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS renewal_bases(person_id INTEGER NOT NULL REFERENCES people(id),
                source_year INTEGER NOT NULL, kind TEXT NOT NULL, data TEXT NOT NULL,
                PRIMARY KEY(person_id,source_year,kind));
            CREATE TABLE IF NOT EXISTS applications(id INTEGER PRIMARY KEY, person_id INTEGER NOT NULL REFERENCES people(id),
                year INTEGER NOT NULL, kind TEXT NOT NULL, data TEXT NOT NULL, snapshot TEXT NOT NULL,
                version INTEGER NOT NULL DEFAULT 1, UNIQUE(person_id,year,kind));
            CREATE TABLE IF NOT EXISTS payments(id INTEGER PRIMARY KEY, application_id INTEGER NOT NULL REFERENCES applications(id),
                amount_cents INTEGER NOT NULL, paid_date TEXT NOT NULL, method TEXT NOT NULL, reference TEXT NOT NULL,
                created_at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS batches(id INTEGER PRIMARY KEY, name TEXT NOT NULL, sent_date TEXT NOT NULL,
                reference TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS batch_members(application_id INTEGER PRIMARY KEY REFERENCES applications(id),
                batch_id INTEGER NOT NULL REFERENCES batches(id));
            CREATE TABLE IF NOT EXISTS federation_payments(id INTEGER PRIMARY KEY,
                batch_id INTEGER NOT NULL REFERENCES batches(id), amount_cents INTEGER NOT NULL,
                paid_date TEXT NOT NULL, reference TEXT NOT NULL, created_at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS attachments(id INTEGER PRIMARY KEY,
                application_id INTEGER NOT NULL REFERENCES applications(id), original_name TEXT NOT NULL,
                storage_name TEXT NOT NULL UNIQUE, category TEXT NOT NULL, mime TEXT NOT NULL,
                size INTEGER NOT NULL, sha256 TEXT NOT NULL, uploaded_at TEXT NOT NULL,
                preparation_revision INTEGER NOT NULL DEFAULT 1);
            CREATE TABLE IF NOT EXISTS settings(id INTEGER PRIMARY KEY CHECK(id=1), data TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY, occurred_at TEXT NOT NULL, action TEXT NOT NULL,
                entity TEXT NOT NULL, entity_id INTEGER, detail TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS gift_campaigns(year INTEGER PRIMARY KEY, gift_name TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS club_fee_payments(id INTEGER PRIMARY KEY,
                person_id INTEGER NOT NULL REFERENCES people(id), year INTEGER NOT NULL,
                fee_cents INTEGER NOT NULL, amount_cents INTEGER NOT NULL, paid_date TEXT NOT NULL,
                method TEXT NOT NULL, reference TEXT NOT NULL, created_at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS gifts(person_id INTEGER NOT NULL REFERENCES people(id), year INTEGER NOT NULL,
                gift_name TEXT NOT NULL, variant TEXT NOT NULL, status TEXT NOT NULL,
                delivered_date TEXT NOT NULL, collected_by TEXT NOT NULL, notes TEXT NOT NULL,
                version INTEGER NOT NULL DEFAULT 1, updated_at TEXT NOT NULL,
                PRIMARY KEY(person_id,year));
            ''')
            if 'external_id' not in {r[1] for r in db.execute('PRAGMA table_info(people)')}:
                db.execute('ALTER TABLE people ADD COLUMN external_id TEXT')
            for row in db.execute('SELECT id FROM people WHERE external_id IS NULL'):
                db.execute('UPDATE people SET external_id=? WHERE id=?',(str(uuid4()),row['id']))
            db.execute('CREATE UNIQUE INDEX IF NOT EXISTS people_external_id ON people(external_id)')
            db.execute('INSERT OR IGNORE INTO archive_identity VALUES(1,?)',(str(uuid4()),))
            if 'preparation_revision' not in {row[1] for row in db.execute('PRAGMA table_info(attachments)')}:
                db.execute('ALTER TABLE attachments ADD COLUMN preparation_revision INTEGER NOT NULL DEFAULT 1')
            previous_settings = db.execute('SELECT data FROM settings WHERE id=1').fetchone()
            if previous_settings:
                old = json.loads(previous_settings['data'])
                old.setdefault('default_disciplines', normalize_disciplines(old.get('default_discipline', 'Parapente')))
                db.execute('UPDATE settings SET data=? WHERE id=1', (json.dumps({**DEFAULTS, **old}),))
            else:
                db.execute('INSERT INTO settings VALUES(1,?)', (json.dumps(DEFAULTS),))
            # Bind legacy applications to their original supported form revision exactly once.
            for row in db.execute('SELECT id,year,data FROM applications'):
                data = json.loads(row['data'])
                if 'template_package' not in data:
                    package = load_package(row['year'], 'fpvl/2027/v1')
                    data.update({'template_package': package['id'], 'template_fingerprint': package['fingerprint']})
                    db.execute('UPDATE applications SET data=? WHERE id=?', (json.dumps(data), row['id']))

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path)
        db.row_factory = sqlite3.Row
        db.execute('PRAGMA foreign_keys=ON')
        try:
            with db:
                yield db
        finally:
            db.close()

    @staticmethod
    def audit(db, action, entity, entity_id, detail):
        db.execute('INSERT INTO audit(occurred_at,action,entity,entity_id,detail) VALUES(?,?,?,?,?)',
                   (now(), action, entity, entity_id, json.dumps(detail, ensure_ascii=False)))

    def person(self, person_id, db=None):
        if db is None:
            with self.connect() as db:
                return self.person(person_id, db)
        row = db.execute('SELECT * FROM people WHERE id=?', (person_id,)).fetchone()
        if not row:
            raise ValueError('Associado não encontrado.')
        return {'id': row['id'], 'external_id': row['external_id'], **json.loads(row['data'])}

    def save_person(self, data):
        clean = {key: str(data.get(key, '')).strip() for key in PERSON_FIELDS}
        if not clean['name']:
            raise ValueError('Indique o nome.')
        dates(clean, ['birth_date', 'document_issued', 'document_expiry'])
        if clean['sex'] not in ('', 'Masculino', 'Feminino'):
            raise ValueError('Sexo inválido para o modelo PDF.')
        with self.connect() as db:
            if data.get('id'):
                self.person(data['id'], db)
                db.execute('UPDATE people SET data=? WHERE id=?', (json.dumps(clean), data['id']))
                person_id = data['id']
            else:
                person_id = db.execute('INSERT INTO people(data,created_at,external_id) VALUES(?,?,?)', (json.dumps(clean), now(), str(uuid4()))).lastrowid
            self.audit(db, 'save', 'person', person_id, clean)
        return person_id

    def import_rows(self, source):
        added = skipped = 0
        with self.connect() as db:
            for entry in source['rows']:
                # Row provenance makes re-import idempotent; edited records are never overwritten.
                key = f'{source["file"]}:PILOTOS:{entry["row"]}'
                found = db.execute('SELECT id FROM people WHERE source_key=?', (key,)).fetchone()
                if found:
                    skipped += 1
                    continue
                clean = {k: entry['data'].get(k, '') for k in PERSON_FIELDS}
                db.execute('INSERT INTO people(data,source_key,created_at,external_id) VALUES(?,?,?,?)', (json.dumps(clean), key, now(), str(uuid4())))
                added += 1
            self.audit(db, 'import', 'workbook', None, {'sha256': source['sha256'], 'added': added, 'skipped': skipped})
        return {'added': added, 'skipped': skipped}

    def settings(self):
        with self.connect() as db:
            return {**DEFAULTS, **json.loads(db.execute('SELECT data FROM settings WHERE id=1').fetchone()[0])}

    def save_settings(self, data):
        clean = validate_settings(data, self.settings())
        with self.connect() as db:
            db.execute('UPDATE settings SET data=? WHERE id=1', (json.dumps(clean),))
            self.audit(db, 'save', 'settings', 1, clean)

    def application(self, application_id, db=None):
        if db is None:
            with self.connect() as db:
                return self.application(application_id, db)
        row = db.execute('SELECT * FROM applications WHERE id=?', (application_id,)).fetchone()
        if not row:
            raise ValueError('Processo não encontrado.')
        data = {**dict(row), **json.loads(row['data'])}
        data.pop('data')
        data['snapshot'] = json.loads(row['snapshot'])
        data.setdefault('preparation_revision', 1)
        data.setdefault('home_delivery',False)
        data.setdefault('shipping_fee','0.00')
        data['disciplines'] = application_disciplines(data)
        data['person'] = self.person(row['person_id'], db)
        data['payments'] = [dict(x) for x in db.execute('SELECT * FROM payments WHERE application_id=? ORDER BY id', (application_id,))]
        data['attachments'] = [dict(x) for x in db.execute('SELECT id,original_name,category,mime,size,sha256,uploaded_at,preparation_revision FROM attachments WHERE application_id=? ORDER BY id DESC', (application_id,))]
        current_signed = any(f['category']=='signed_license' and f['preparation_revision']==data['preparation_revision'] for f in data['attachments'])
        data['signed_form_received'] = bool(data.get('signed_form_received') or current_signed)
        data['medical_received'] = any(f['category']=='medical' for f in data['attachments'])
        batch = db.execute('SELECT b.* FROM batches b JOIN batch_members m ON m.batch_id=b.id WHERE m.application_id=?', (application_id,)).fetchone()
        data['batch'] = dict(batch) if batch else None
        data['total_cents'] = sum(x['cents'] for x in data['charges'])
        data['federation_cents'] = sum(x['cents'] for x in data['charges'] if charge_recipient(x)=='federation')
        data['club_cents'] = sum(x['cents'] for x in data['charges'] if charge_recipient(x)=='club')
        data['shipping_cents'] = sum(x['cents'] for x in data['charges'] if charge_recipient(x)=='shipping')
        data['paid_cents'] = sum(x['amount_cents'] for x in data['payments'])
        data['balance_cents'] = data['total_cents'] - data['paid_cents']
        data['form_blockers'] = self.form_blockers(data)
        data['blockers'] = self.blockers(data)
        return data

    @staticmethod
    def form_blockers(app):
        """Required license-form data, independent of payment and signed scans."""
        out = []
        p = app['snapshot']
        required = ['name', 'birth_date', 'address', 'postal_code', 'city', 'document_number', 'document_type', 'nationality', 'sex', 'nif']
        for field in required:
            if not p.get(field):
                out.append('Dados em falta: ' + field)
        if app['kind'] == 'LP' and 'renew' in app['options'] and not p.get('license_number'):
            out.append('Número de licença em falta')
        if app['kind'] == 'LA' and (not app.get('instructor') or not app.get('instructor_license')):
            out.append('Instrutor e número de licença por preencher')
        organization = app.get('organization', {})
        if app['kind'] == 'LA' and any(not organization.get(k) for k in ['school_name', 'school_license', 'school_year']):
            out.append('Dados da escola por preencher nas definições (volte a guardar o processo)')
        if app['kind'] == 'LP' and not organization.get('club_name'):
            out.append('Nome do clube por preencher')
        return out

    @staticmethod
    def blockers(app):
        if app.get('cancelled_at'):
            return ['Processo cancelado']
        out = Store.form_blockers(app)
        p = app['snapshot']
        if not any(f['category']=='medical' for f in app.get('attachments',[])):
            out.append('Exame médico final assinado por anexar')
        if not app.get('medical_date') or not app.get('medical_expiry'):
            out.append('Atestado médico anexado: confirme a data do exame e a validade' if app.get('medical_received') else 'Atestado médico por registar (data e validade)')
        elif app['medical_expiry'] < (app.get('submitted_date') or date.today().isoformat()):
            out.append('Atestado médico fora de validade na data de envio')
        elif app['medical_date'] > (app.get('submitted_date') or date.today().isoformat()):
            out.append('O exame médico é posterior à data de envio')
        if not app.get('signed_form_received'):
            older_signed = any(f['category']=='signed_license' and f['preparation_revision']!=app.get('preparation_revision',1) for f in app.get('attachments',[]))
            out.append('Ficha assinada da versão atual por receber: a ficha anexada é de uma preparação anterior' if older_signed else 'Ficha assinada por receber')
        if p.get('birth_date'):
            born = date.fromisoformat(p['birth_date'])
            on = date.fromisoformat(app.get('submitted_date') or date.today().isoformat())
            age = on.year - born.year - ((on.month, on.day) < (born.month, born.day))
            if age < 18 and not app.get('guardian_received'):
                out.append('Mod.06 / autorização do encarregado de educação por receber')
        if app['balance_cents'] > 0:
            out.append('Pagamento em falta')
        return out

    def save_application(self, data):
        data = dict(data)
        defaults = self.settings()
        if 'disciplines' not in data and 'discipline' not in data:
            data['disciplines'] = defaults['default_disciplines']
        selected_disciplines = application_disciplines(data)
        data['discipline'] = ' / '.join(selected_disciplines)
        data.setdefault('instructor', defaults['default_instructor'])
        data.setdefault('instructor_license', defaults['default_instructor_license'])
        kind = data.get('kind')
        existing = self.application(data['id']) if data.get('id') else None
        package_id = existing['template_package'] if existing else data.get('template_package')
        package = load_package(data.get('year'), package_id,
                               fingerprint=existing.get('template_fingerprint') if existing else None)
        year = package['year']
        if existing and data.get('template_package', package_id) != package_id:
            raise ValueError('Um processo existente deve manter a sua revisão de formulários.')
        items = validate_options(kind, data.get('options'), package['catalog'])
        clean = {key: data.get(key, '') for key in APP_FIELDS}
        for key in ['signed_form_received', 'photo_received', 'guardian_received']:
            clean[key] = data.get(key) is True
        for key in APP_FIELDS:
            if key not in ['signed_form_received', 'photo_received', 'guardian_received']:
                clean[key] = str(clean[key]).strip()
        clean['disciplines'] = selected_disciplines
        dates(clean, [x for x in APP_FIELDS if x.endswith('_date') or x.endswith('_expiry')] + ['course_start', 'theory_exam', 'practical_exam'])
        if clean['medical_date'] and not clean['medical_expiry']:
            clean['medical_expiry'] = default_medical_expiry(clean['medical_date'])
        if clean['medical_date'] and clean['medical_expiry'] and clean['medical_expiry'] < clean['medical_date']:
            raise ValueError('A validade do atestado é anterior à data do exame.')
        if clean['submitted_date']:
            raise ValueError('Registe o envio através de um lote para a federação.')
        if clean['card_received_date'] or clean['card_delivered_date'] or clean['delivered_to']:
            raise ValueError('Registe o cartão através da ação de receção/entrega depois do envio.')
        club = cents(data.get('club_fee', defaults['default_club_fee_' + kind.lower()]))
        if club < 0:
            raise ValueError('A quota não pode ser negativa.')
        home_delivery = data.get('home_delivery',existing.get('home_delivery',False) if existing else False)
        if not isinstance(home_delivery,bool):
            raise ValueError('Indique se pretende o envio do cartão para casa.')
        shipping_default = existing['shipping_fee'] if existing and existing.get('home_delivery') else defaults['default_shipping_fee']
        shipping = cents(data.get('shipping_fee',shipping_default))
        if shipping < 0:
            raise ValueError('Os portes não podem ser negativos.')
        if not home_delivery:
            shipping = 0
        clean.update({'options': data['options'], 'club_fee': str(Decimal(club) / 100), 'organization': self.settings(),
                      'home_delivery':home_delivery, 'shipping_fee':str(Decimal(shipping)/100),
                      'template_package': package['id'], 'template_fingerprint': package['fingerprint'],
                      'charges': [{**x, 'source': package['id'],'recipient':'federation'} for x in items]
                      + ([{'id': 'club', 'label': 'Quota do clube', 'cents': club, 'source': 'Administrator','recipient':'club'}] if club else [])
                      + ([{'id':'shipping','label':'Portes de envio do cartão para casa','cents':shipping,'source':'Administrator','recipient':'shipping'}] if shipping else [])})
        with self.connect() as db:
            person = self.person(int(data['person_id']), db)
            updates = data.get('person_updates')
            if updates is not None:
                if not isinstance(updates, dict) or any(k not in PERSON_FIELDS for k in updates):
                    raise ValueError('Campos de associado inválidos.')
                person = {**person, **{k: str(v).strip() for k, v in updates.items()}}
                if not person.get('name'):
                    raise ValueError('Indique o nome do associado.')
                if person.get('sex') not in ('', 'Masculino', 'Feminino'):
                    raise ValueError('Sexo inválido para o modelo PDF.')
            dates(person, ['birth_date', 'document_issued', 'document_expiry'])
            if data.get('id'):
                old = self.application(data['id'], db)
                if old.get('cancelled_at'):
                    raise ValueError('Reabra o processo cancelado antes de alterar a preparação.')
                if int(data.get('version', 0)) != old['version']:
                    raise ValueError('Este processo foi alterado. Atualize a página antes de guardar.')
                if old['kind'] != kind or old['person_id'] != person['id']:
                    raise ValueError('O associado e tipo de um processo existente não podem mudar.')
                if old['batch']:
                    # Submitted details and fee snapshots are immutable; card tracking is updated separately.
                    raise ValueError('Processo já enviado. Utilize a ação de receção/entrega do cartão.')
                from .pdf_forms import field_values
                old_values = field_values(kind, old['snapshot'], old, old.get('organization', {}))
                new_values = field_values(kind, person, {'kind': kind, 'year': year, **clean}, clean['organization'], package)
                changed = old_values != new_values
                clean['preparation_revision'] = old.get('preparation_revision', 1) + int(changed)
                if changed and any(f['category'] == 'signed_license' for f in old['attachments']):
                    clean['signed_form_received'] = False
                application_id = old['id']
                db.execute('UPDATE applications SET data=?,snapshot=?,version=version+1 WHERE id=?', (json.dumps(clean), json.dumps(person), application_id))
            else:
                clean['preparation_revision'] = 1
                previous = db.execute('SELECT id FROM applications WHERE person_id=? AND year=? AND kind=?', (person['id'], year, kind)).fetchone()
                if previous and self.application(previous['id'], db).get('cancelled_at'):
                    raise ValueError('Já existe um processo cancelado deste tipo e ano. Abra-o em Licenças para reabrir ou eliminar, se ainda não foi enviado à federação.')
                if clean.get('card_received_date') or clean.get('card_delivered_date'):
                    raise ValueError('Registe primeiro o envio à federação.')
                # Deleted IDs remain reserved by their audit history.
                application_id = db.execute('''INSERT INTO applications(id,person_id,year,kind,data,snapshot)
                    SELECT MAX(COALESCE((SELECT MAX(id) FROM applications),0),
                               COALESCE((SELECT MAX(entity_id) FROM audit WHERE entity='application'),0))+1,?,?,?,?,?''',
                                            (person['id'], year, kind, json.dumps(clean), json.dumps(person))).lastrowid
            if updates is not None:
                person_data = {k: person.get(k, '') for k in PERSON_FIELDS}
                db.execute('UPDATE people SET data=? WHERE id=?', (json.dumps(person_data), person['id']))
                self.audit(db, 'renewal_person_update', 'person', person['id'], updates)
            self.audit(db, 'save', 'application', application_id, clean)
        return application_id

    def refresh_application_person(self, data):
        app = self.application(int(data['id']))
        if int(data.get('version',0)) != app['version']:
            raise ValueError('Este processo foi alterado. Atualize a página antes de continuar.')
        if app['batch'] or app.get('cancelled_at'):
            raise ValueError('Só é possível atualizar os dados de uma preparação ativa ainda não enviada.')
        return self.save_application(app)

    def cancel_application(self, data, reopen=False):
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            app = self.application(int(data['id']), db)
            if int(data.get('version', 0)) != app['version']:
                raise ValueError('Este processo foi alterado. Atualize a página antes de continuar.')
            if app.get('card_delivered_date'):
                raise ValueError('Um processo com cartão entregue já está concluído.')
            reason = str(data.get('reason', '')).strip()
            if reopen:
                if not app.get('cancelled_at'):
                    raise ValueError('Este processo não está cancelado.')
            elif app.get('cancelled_at') or not reason or len(reason) > 2000:
                raise ValueError('Indique o motivo do cancelamento (até 2000 caracteres).')
            raw = json.loads(db.execute('SELECT data FROM applications WHERE id=?', (app['id'],)).fetchone()[0])
            raw.update({'cancelled_at': '' if reopen else now(), 'cancellation_reason': '' if reopen else reason})
            db.execute('UPDATE applications SET data=?,version=version+1 WHERE id=?', (json.dumps(raw), app['id']))
            self.audit(db, 'reopen' if reopen else 'cancel', 'application', app['id'],
                       {'reason': reason, 'previous_reason': app.get('cancellation_reason',''), 'batch_id': app['batch']['id'] if app['batch'] else None})
        return app['id']

    def delete_application(self, data):
        """Explicitly remove a cancelled, unsubmitted process and its documents."""
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            app = self.application(int(data['id']), db)
            if int(data.get('version', 0)) != app['version']:
                raise ValueError('Este processo foi alterado. Atualize a página antes de continuar.')
            if not app.get('cancelled_at'):
                raise ValueError('Cancele o processo antes de o eliminar.')
            if app['batch'] or app.get('submitted_date') or app.get('card_received_date') or app.get('card_delivered_date'):
                raise ValueError('Um processo enviado à federação não pode ser eliminado. O histórico do envio deve ser preservado.')
            if data.get('confirm_delete') is not True:
                raise ValueError('Confirme a eliminação definitiva do processo, pagamentos e anexos.')
            scans = [dict(row) for row in db.execute('SELECT * FROM attachments WHERE application_id=?', (app['id'],))]
            directory = (self.path.parent / 'attachments').resolve()
            paths = []
            for scan in scans:
                path = directory / scan['storage_name']
                if Path(scan['storage_name']).name != scan['storage_name'] or not path.resolve().is_relative_to(directory):
                    raise ValueError('Caminho de anexo inválido. A eliminação foi interrompida.')
                paths.append(path)
            self.audit(db, 'delete', 'application', app['id'], {
                'person_id':app['person_id'], 'year':app['year'], 'kind':app['kind'],
                'template_package':app['template_package'], 'cancellation_reason':app.get('cancellation_reason',''),
                'payments':app['payments'], 'attachments':scans, 'total_cents':app['total_cents']})
            db.execute('DELETE FROM attachments WHERE application_id=?', (app['id'],))
            db.execute('DELETE FROM payments WHERE application_id=?', (app['id'],))
            db.execute('DELETE FROM applications WHERE id=?', (app['id'],))
        pending = 0
        for path in paths:
            try:
                path.unlink(missing_ok=True)
            except OSError:
                pending += 1
        if pending:
            with self.connect() as db:
                self.audit(db, 'delete_cleanup_pending', 'application', app['id'], {'files':pending})
        return {'deleted_id':app['id'], 'cleanup_pending':pending}

    def payment(self, data):
        amount = cents(data.get('amount', '0'))
        if not amount:
            raise ValueError('Indique um valor diferente de zero. Use valor negativo para estorno.')
        dates(data, ['paid_date'])
        if not data.get('paid_date') or data.get('method') not in ['Transferência', 'Numerário', 'MB WAY', 'Outro']:
            raise ValueError('Indique a data e o método de pagamento.')
        with self.connect() as db:
            app = self.application(int(data['application_id']), db)
            if app.get('cancelled_at') and amount > 0:
                raise ValueError('Processo cancelado: apenas estornos podem ser registados. Reabra-o para receber pagamentos.')
            db.execute('INSERT INTO payments(application_id,amount_cents,paid_date,method,reference,created_at) VALUES(?,?,?,?,?,?)',
                       (app['id'], amount, data['paid_date'], data['method'], str(data.get('reference', '')), now()))
            self.audit(db, 'payment', 'application', app['id'], {'cents': amount, 'reference': data.get('reference', '')})

    def correct_payment_method(self, data):
        source = data.get('source')
        tables = {'license':'payments', 'quota':'club_fee_payments'}
        if source not in tables or data.get('method') not in ('Transferência', 'Numerário', 'MB WAY', 'Outro'):
            raise ValueError('Origem ou método de pagamento inválido.')
        payment_id = int(data['payment_id'])
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            row = db.execute(f'SELECT * FROM {tables[source]} WHERE id=?', (payment_id,)).fetchone()
            if not row:
                raise ValueError('Pagamento não encontrado. Atualize a página.')
            if data.get('expected_method') != row['method']:
                raise ValueError('O método deste pagamento foi alterado. Atualize a página antes de corrigir.')
            if source == 'license':
                app = self.application(row['application_id'], db)
                result = {'application_id':app['id'], 'person_id':app['person_id'], 'year':app['year']}
            else:
                result = {'person_id':row['person_id'], 'year':row['year']}
            if row['method'] != data['method']:
                db.execute(f'UPDATE {tables[source]} SET method=? WHERE id=?', (data['method'],payment_id))
                self.audit(db, 'correct_payment_method', 'application' if source == 'license' else 'person',
                           result.get('application_id', result['person_id']),
                           {'source':source, 'payment_id':payment_id, 'previous_method':row['method'],
                            'method':data['method'], 'amount_cents':row['amount_cents'], 'paid_date':row['paid_date']})
        return {'source':source, 'payment_id':payment_id, **result}

    def batch(self, data):
        ids = list(dict.fromkeys(int(x) for x in data.get('ids', [])))
        if not ids or not str(data.get('name', '')).strip() or not data.get('sent_date'):
            raise ValueError('Indique nome do lote, data e processos.')
        dates(data, ['sent_date'])
        with self.connect() as db:
            apps = [self.application(x, db) for x in ids]
            for app in apps:
                app['submitted_date'] = data['sent_date']
                if app['batch'] or self.blockers(app):
                    raise ValueError(f'Processo {app["id"]} já enviado ou com pendências. Reveja os dados e documentos.')
                from .attachments import attachment
                medical = next(f for f in app['attachments'] if f['category']=='medical')
                try:
                    attachment(self, medical['id'])
                except (OSError, ValueError):
                    raise ValueError(f'Processo {app["id"]}: o exame médico final anexado está em falta ou foi alterado. Volte a anexar o documento final.')
            batch_id = db.execute('INSERT INTO batches(name,sent_date,reference) VALUES(?,?,?)',
                                  (data['name'], data['sent_date'], str(data.get('reference', '')))).lastrowid
            for app in apps:
                raw = json.loads(db.execute('SELECT data FROM applications WHERE id=?', (app['id'],)).fetchone()[0])
                raw['submitted_date'] = data['sent_date']
                db.execute('UPDATE applications SET data=?,version=version+1 WHERE id=?', (json.dumps(raw), app['id']))
                db.execute('INSERT INTO batch_members VALUES(?,?)', (app['id'], batch_id))
            self.audit(db, 'submit', 'batch', batch_id, {'applications': ids, **data})
        return batch_id

    def card(self, data):
        received = data.get('card_received_date', '')
        delivered = data.get('card_delivered_date', '')
        dates(data, ['card_received_date', 'card_delivered_date'])
        with self.connect() as db:
            app = self.application(int(data['id']), db)
            if app.get('cancelled_at'):
                raise ValueError('Reabra o processo antes de registar o cartão.')
            if not app['batch']:
                raise ValueError('Registe primeiro o envio à federação.')
            if received and received < app['submitted_date']:
                raise ValueError('A receção não pode ser anterior ao envio.')
            if delivered and (not received or delivered < received or not str(data.get('delivered_to', '')).strip()):
                raise ValueError('A entrega exige receção anterior e identificação de quem recebeu.')
            raw = json.loads(db.execute('SELECT data FROM applications WHERE id=?', (app['id'],)).fetchone()[0])
            raw.update({k: str(data.get(k, '')).strip() for k in ['card_received_date', 'card_delivered_date', 'delivered_to']})
            db.execute('UPDATE applications SET data=?,version=version+1 WHERE id=?', (json.dumps(raw), app['id']))
            self.audit(db, 'card', 'application', app['id'], data)

    def federation_payment(self, data):
        amount = cents(data.get('amount', '0'))
        if not amount or not data.get('paid_date'):
            raise ValueError('Indique o valor e a data do pagamento à federação.')
        dates(data, ['paid_date'])
        with self.connect() as db:
            batch_id = int(data['batch_id'])
            if not db.execute('SELECT id FROM batches WHERE id=?', (batch_id,)).fetchone():
                raise ValueError('Lote não encontrado.')
            db.execute('INSERT INTO federation_payments(batch_id,amount_cents,paid_date,reference,created_at) VALUES(?,?,?,?,?)',
                       (batch_id, amount, data['paid_date'], str(data.get('reference', '')), now()))
            self.audit(db, 'federation_payment', 'batch', batch_id, data)

    def batch_summary(self, row, db):
        batch = dict(row)
        applications = [self.application(r[0], db) for r in db.execute('SELECT application_id FROM batch_members WHERE batch_id=?', (row['id'],))]
        batch['expected_cents'] = sum(a['federation_cents'] for a in applications)
        batch['payments'] = [dict(r) for r in db.execute('SELECT * FROM federation_payments WHERE batch_id=? ORDER BY id', (row['id'],))]
        batch['paid_cents'] = sum(p['amount_cents'] for p in batch['payments'])
        batch['balance_cents'] = batch['expected_cents'] - batch['paid_cents']
        return batch

    @staticmethod
    def gift_year(value):
        if isinstance(value, bool):
            raise ValueError('Ano da oferta inválido.')
        year = int(value)
        if str(year) != str(value) or not 2000 <= year <= 2100:
            raise ValueError('Indique um ano entre 2000 e 2100.')
        return year

    def save_gift_campaign(self, data):
        year = self.gift_year(data.get('year', ''))
        name = str(data.get('gift_name', '')).strip()
        if not name or len(name) > 200:
            raise ValueError('Indique o nome da oferta (até 200 caracteres).')
        with self.connect() as db:
            db.execute('INSERT INTO gift_campaigns(year,gift_name) VALUES(?,?) ON CONFLICT(year) DO UPDATE SET gift_name=excluded.gift_name', (year, name))
            self.audit(db, 'gift_campaign', 'gift_campaign', year, {'gift_name': name})

    def club_fee_payment(self, data):
        year = self.gift_year(data.get('year', ''))
        fee, amount = cents(data.get('fee', '0')), cents(data.get('amount', '0'))
        if fee <= 0 or not amount:
            raise ValueError('Indique uma quota anual positiva e um pagamento ou estorno diferente de zero.')
        dates(data, ['paid_date'])
        if not data.get('paid_date') or data.get('method') not in ['Transferência','Numerário','MB WAY','Outro']:
            raise ValueError('Indique a data e o método de pagamento.')
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            person_id = int(data['person_id'])
            self.person(person_id, db)
            previous = list(db.execute('SELECT * FROM club_fee_payments WHERE person_id=? AND year=?', (person_id, year)))
            if previous and previous[0]['fee_cents'] != fee:
                raise ValueError('Use a quota anual já registada para este associado e ano.')
            if sum(p['amount_cents'] for p in previous) + amount < 0:
                raise ValueError('O estorno não pode exceder os pagamentos de quota registados.')
            db.execute('INSERT INTO club_fee_payments(person_id,year,fee_cents,amount_cents,paid_date,method,reference,created_at) VALUES(?,?,?,?,?,?,?,?)',
                       (person_id,year,fee,amount,data['paid_date'],data['method'],str(data.get('reference','')).strip(),now()))
            self.audit(db,'club_fee_payment','person',person_id,{'year':year,'fee_cents':fee,'amount_cents':amount,'reference':data.get('reference','')})

    def gift_eligibility(self, person_id, year, db):
        candidates = []
        for row in db.execute('SELECT id,data FROM applications WHERE person_id=? AND year=? ORDER BY id', (person_id, year)):
            app = json.loads(row['data'])
            fee = cents(app.get('club_fee','0'))
            if app.get('cancelled_at') or fee <= 0:
                continue
            paid = db.execute('SELECT COALESCE(SUM(amount_cents),0) FROM payments WHERE application_id=?', (row['id'],)).fetchone()[0]
            candidates.append({'source':f'Processo #{row["id"]}', 'fee_cents':fee,'paid_cents':paid,'eligible':paid>=fee})
        direct = list(db.execute('SELECT * FROM club_fee_payments WHERE person_id=? AND year=? ORDER BY id', (person_id,year)))
        if direct:
            paid = sum(r['amount_cents'] for r in direct)
            candidates.append({'source':'Quota sem processo de licença','fee_cents':direct[0]['fee_cents'], 'paid_cents':paid,'eligible':paid>=direct[0]['fee_cents']})
        best = next((c for c in candidates if c['eligible']), candidates[0] if candidates else {'eligible':False,'source':'Quota por confirmar','fee_cents':0,'paid_cents':0})
        return {'person_id':person_id,'year':year,**best,'evidence':candidates}

    def gift_eligibilities(self, db):
        keys = db.execute('SELECT person_id,year FROM applications UNION SELECT person_id,year FROM club_fee_payments UNION SELECT person_id,year FROM gifts')
        return [self.gift_eligibility(r['person_id'],r['year'],db) for r in keys]

    def save_gift(self, data):
        year = self.gift_year(data.get('year', ''))
        person_id = int(data['person_id'])
        status = data.get('status')
        if status not in ('pending', 'delivered', 'declined', 'not_applicable'):
            raise ValueError('Estado da oferta inválido.')
        delivered_date = str(data.get('delivered_date', '')).strip()
        collected_by = str(data.get('collected_by', '')).strip()
        if status == 'delivered':
            delivery = {'delivered_date': delivered_date}
            dates(delivery, ['delivered_date'])
            delivered_date = delivery['delivered_date']
            if not delivered_date or not collected_by:
                raise ValueError('A entrega exige data e identificação de quem recebeu.')
        elif delivered_date or collected_by:
            raise ValueError('Data e destinatário só podem ser preenchidos no estado Entregue.')
        gift_name = str(data.get('gift_name', '')).strip()
        if not gift_name or len(gift_name) > 200:
            raise ValueError('Indique a oferta deste associado (até 200 caracteres).')
        variant = str(data.get('variant', '')).strip()
        notes = str(data.get('notes', '')).strip()
        if len(variant) > 200 or len(notes) > 4000 or len(collected_by) > 200:
            raise ValueError('O tamanho/variante, destinatário ou notas excedem o limite.')
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            self.person(person_id, db)
            eligibility = self.gift_eligibility(person_id, year, db)
            if status != 'not_applicable' and not eligibility['eligible']:
                raise ValueError('A oferta do clube exige pagamento líquido de pelo menos a quota anual positiva deste ano. Confirme o pagamento da quota primeiro.')
            previous = db.execute('SELECT version FROM gifts WHERE person_id=? AND year=?', (person_id, year)).fetchone()
            version = previous['version'] if previous else 0
            if int(data.get('version', 0)) != version:
                raise ValueError('Esta oferta foi alterada. Atualize a página antes de guardar.')
            db.execute('''INSERT INTO gifts(person_id,year,gift_name,variant,status,delivered_date,collected_by,notes,version,updated_at)
                VALUES(?,?,?,?,?,?,?,?,?,?) ON CONFLICT(person_id,year) DO UPDATE SET
                gift_name=excluded.gift_name,variant=excluded.variant,status=excluded.status,
                delivered_date=excluded.delivered_date,collected_by=excluded.collected_by,notes=excluded.notes,
                version=excluded.version,updated_at=excluded.updated_at''',
                (person_id, year, gift_name, variant, status, delivered_date, collected_by, notes, version + 1, now()))
            self.audit(db, 'gift_update', 'person', person_id, {'year': year, 'gift_name': gift_name, 'status': status,
                'variant': variant, 'delivered_date': delivered_date, 'collected_by': collected_by, 'notes': notes})

    def state(self, db=None):
        if db is None:
            with self.connect() as db:
                return self.state(db)
        return {
                'people': [self.person(r[0], db) for r in db.execute('SELECT id FROM people ORDER BY json_extract(data,\'$.name\')')],
                'applications': [self.application(r[0], db) for r in db.execute('SELECT id FROM applications ORDER BY id DESC')],
                'batches': [self.batch_summary(r, db) for r in db.execute('SELECT * FROM batches ORDER BY id DESC')],
                'settings': {**DEFAULTS, **json.loads(db.execute('SELECT data FROM settings WHERE id=1').fetchone()[0])},
                'gift_campaigns': [dict(r) for r in db.execute('SELECT * FROM gift_campaigns ORDER BY year DESC')],
                'club_fee_payments': [dict(r) for r in db.execute('SELECT * FROM club_fee_payments ORDER BY id')],
                'gift_eligibility': self.gift_eligibilities(db),
                'gifts': [dict(r) for r in db.execute('SELECT * FROM gifts ORDER BY year DESC,person_id')],
                'renewal_bases': [{'person_id':r['person_id'],'source_year':r['source_year'],'kind':r['kind'],**json.loads(r['data'])} for r in db.execute('SELECT * FROM renewal_bases ORDER BY source_year DESC')],
            }
