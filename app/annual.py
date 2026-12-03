"""Portable annual records and an intentionally limited next-season import."""
import csv
import hashlib
import io
import json
import re
import zipfile
from copy import deepcopy
from datetime import date, datetime
from pathlib import Path
from uuid import UUID
from .store import PERSON_FIELDS, dates, now, charge_recipient
from .disciplines import normalize_disciplines
from .date_display import date_column


def year_number(value):
    if isinstance(value, bool) or not re.fullmatch(r'\d{4}', str(value)) or not 2000 <= int(value) <= 2100:
        raise ValueError('Indique um ano entre 2000 e 2100.')
    return int(value)


def json_bytes(value):
    return json.dumps(value, ensure_ascii=False, indent=2).encode('utf-8')


def csv_bytes(rows, fields):
    out = io.StringIO(newline='')
    writer = csv.writer(out, delimiter=';')
    writer.writerow(fields)
    for row in rows:
        values = []
        for key in fields:
            value = date_column(key, row.get(key, ''))
            if isinstance(value, (list, dict)):
                value = json.dumps(value, ensure_ascii=False)
            # Spreadsheet software must not execute imported text as formulas.
            if isinstance(value, str) and value.lstrip().startswith(('=', '+', '-', '@')):
                value = "'" + value
            values.append(value)
        writer.writerow(values)
    return out.getvalue().encode('utf-8-sig')


def export_year(store, year, out):
    year = year_number(year)
    with store.connect() as db:
        db.execute('BEGIN')
        state = store.state(db)
        club_id = db.execute('SELECT club_id FROM archive_identity WHERE id=1').fetchone()[0]
        apps = [a for a in state['applications'] if a['year'] == year]
        batch_ids = {a['batch']['id'] for a in apps if a['batch']}
        batches = [b for b in state['batches'] if b['id'] in batch_ids]
        gifts = [g for g in state['gifts'] if g['year'] == year]
        club_fees = [p for p in state['club_fee_payments'] if p['year'] == year]
        choices = [{'external_id': a['person']['external_id'], 'kind': a['kind'],
                    'options': a['options'], 'disciplines': a['disciplines']} for a in apps if not a.get('cancelled_at')]
        base = {'format': 'club-manager-renewal-base', 'version': 1, 'club_id': club_id,
                'club_name': state['settings']['club_name'], 'source_year': year,
                'people': [{k: p.get(k, '') for k in ['external_id'] + PERSON_FIELDS} for p in state['people']],
                'choices': choices}
        app_ids = {a['id'] for a in apps}
        scans = [dict(r) for r in db.execute('SELECT * FROM attachments') if r['application_id'] in app_ids]
        record = {'format': 'club-manager-annual-record', 'version': 1, 'year': year, 'exported_at': now(),
                  'club_id': club_id, 'settings': state['settings'], 'people': state['people'],
                  'applications': apps, 'batches': batches, 'gifts': gifts, 'documents': scans,
                  'club_fee_payments': club_fees, 'gift_eligibility': [e for e in state['gift_eligibility'] if e['year']==year],
                  'gift_campaigns': [g for g in state['gift_campaigns'] if g['year'] == year]}
        with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as bundle:
            bundle.writestr('renewal-base.json', json_bytes(base))
            bundle.writestr('year-data.json', json_bytes(record))
            bundle.writestr('associados.csv', csv_bytes(state['people'], ['id', 'external_id'] + PERSON_FIELDS))
            app_fields = ['id','person_id','year','kind','disciplines','options','charges','club_fee','home_delivery','shipping_fee','federation_cents','club_cents','shipping_cents','total_cents',
                          'paid_cents','balance_cents','submitted_date','card_received_date','card_delivered_date','delivered_to','template_package','cancelled_at','cancellation_reason']
            bundle.writestr('processos.csv', csv_bytes(apps, app_fields))
            charges = [{**c, 'recipient':charge_recipient(c), 'application_id': a['id']} for a in apps for c in a['charges']]
            bundle.writestr('topicos-e-quota.csv', csv_bytes(charges, ['application_id','id','label','recipient','cents']))
            payments = [{**p, 'application_id': a['id']} for a in apps for p in a['payments']]
            bundle.writestr('pagamentos.csv', csv_bytes(payments, ['id','application_id','amount_cents','paid_date','method','reference','created_at']))
            bundle.writestr('ofertas.csv', csv_bytes(gifts, ['person_id','year','gift_name','variant','status','delivered_date','collected_by','notes']))
            bundle.writestr('quotas-sem-licenca.csv', csv_bytes(club_fees, ['id','person_id','year','fee_cents','amount_cents','paid_date','method','reference','created_at']))
            bundle.writestr('elegibilidade-ofertas.csv', csv_bytes([e for e in state['gift_eligibility'] if e['year']==year], ['person_id','year','eligible','source','fee_cents','paid_cents']))
            bundle.writestr('lotes.csv', csv_bytes(batches, ['id','name','sent_date','reference','expected_cents','paid_cents','balance_cents']))
            federation = [{**p, 'batch_id': b['id']} for b in batches for p in b['payments']]
            bundle.writestr('pagamentos-federacao.csv', csv_bytes(federation, ['id','batch_id','amount_cents','paid_date','reference','created_at']))
            bundle.writestr('documentos.csv', csv_bytes(scans, ['id','application_id','original_name','storage_name','category','size','sha256','uploaded_at','preparation_revision']))
            for scan in scans:
                path = store.path.parent / 'attachments' / scan['storage_name']
                raw = path.read_bytes()
                if hashlib.sha256(raw).hexdigest() != scan['sha256']:
                    raise ValueError('Um documento anexado foi alterado. Arquivo cancelado.')
                bundle.writestr('documentos/' + scan['storage_name'], raw)
            root = Path(__file__).resolve().parents[1]
            for path in (root / 'forms').rglob('*'):
                if path.is_file():
                    bundle.write(path, path.relative_to(root).as_posix())
            branding = store.path.parent / 'branding'
            if branding.exists():
                for path in branding.iterdir():
                    if path.is_file():
                        bundle.write(path, 'branding/' + path.name)
            bundle.writestr('LEIA-ME.txt', (
                f'Arquivo da época {year}\n\n'
                'CSV: abrir no Excel como UTF-8, separador ponto e vírgula; importar identificadores como texto para preservar zeros.\n'
                'Valores *_cents são cêntimos de euro. year-data.json preserva os dados exatos e relações.\n'
                'Os lotes e os seus pagamentos podem incluir processos de outras épocas: os totais são do lote completo.\n'
                'renewal-base.json: importar na aplicação para reutilizar associados e escolhas anteriores.\n'
                'Os CSV são relatórios; alterações feitas no Excel não são reimportadas.\n'
                'A importação mantém os associados existentes e nunca cria processos, pagamentos, entregas ou documentos confirmados.\n'
                'Escolha quem renova e confirme opções, preços, quota e modelos oficiais da nova época.\n'
                'Este arquivo não substitui a cópia de segurança completa para restaurar a instalação.\n'
            ).encode('utf-8'))


PERSON_DATE_LABELS = {'birth_date':'Data de nascimento','document_issued':'Data de emissão do documento','document_expiry':'Validade do documento'}


def validate_base(base, check_dates=True):
    if not isinstance(base, dict) or base.get('format') != 'club-manager-renewal-base' or base.get('version') != 1:
        raise ValueError('Ficheiro de base anual inválido ou versão não suportada.')
    try:
        UUID(base['club_id'])
    except (ValueError, TypeError, KeyError, AttributeError):
        raise ValueError('Identificação do clube inválida.')
    year_number(base.get('source_year'))
    people, choices = base.get('people'), base.get('choices')
    if not isinstance(people, list) or not isinstance(choices, list) or len(people) > 10000 or len(choices) > 20000:
        raise ValueError('Lista de associados ou escolhas inválida.')
    ids = set()
    for person in people:
        if not isinstance(person, dict):
            raise ValueError('Associado inválido.')
        try:
            key = str(UUID(person['external_id']))
        except (ValueError, TypeError, KeyError, AttributeError):
            raise ValueError('Identificação de associado inválida.')
        if key != person['external_id'] or key in ids:
            raise ValueError('Identificação de associado repetida ou inválida.')
        ids.add(key)
        if any(not isinstance(person.get(k, ''), str) or len(person.get(k, '')) > 20000 for k in PERSON_FIELDS):
            raise ValueError('Dados pessoais inválidos.')
        if not person.get('name', '').strip() or person.get('sex', '') not in ('', 'Masculino', 'Feminino'):
            raise ValueError('Nome ou sexo inválido.')
        if check_dates:
            dates(person, PERSON_DATE_LABELS)
    seen = set()
    for choice in choices:
        if not isinstance(choice, dict) or choice.get('external_id') not in ids or choice.get('kind') not in ('LP','LA'):
            raise ValueError('Escolha anual inválida.')
        key = (choice['external_id'], choice['kind'])
        if key in seen:
            raise ValueError('Escolha anual repetida.')
        seen.add(key)
        normalize_disciplines(choice.get('disciplines'))
        opts = choice.get('options')
        if not isinstance(opts, list) or len(opts) > 100 or any(not isinstance(o, str) or not re.fullmatch(r'[a-z0-9_]{1,80}', o) for o in opts):
            raise ValueError('Tópicos anuais inválidos.')


def prepare_base(base):
    """Keep legacy text for review instead of rejecting a whole associate register."""
    validate_base(base, check_dates=False)
    clean = deepcopy(base)
    warnings = []
    for index, person in enumerate(clean['people'], 1):
        for field, label in PERSON_DATE_LABELS.items():
            original = person.get(field, '')
            if not original:
                continue
            value = original.strip()
            normalized = None
            try:
                normalized = date.fromisoformat(value).isoformat()
            except ValueError:
                for fmt in ['%d/%m/%Y','%d-%m-%Y','%d.%m.%Y']:
                    try:
                        normalized = datetime.strptime(value, fmt).date().isoformat()
                        break
                    except ValueError:
                        pass
            if normalized == original:
                continue
            action = 'normalized' if normalized else 'left_blank'
            person[field] = normalized or ''
            if not normalized:
                note = f'Rever data importada — {label}: {original}'
                person['notes'] = (person.get('notes','').rstrip() + '\n' + note).strip()
                if len(person['notes']) > 20000:
                    raise ValueError(f'Associado #{index}: corrija {label} no ficheiro; não há espaço nas notas para preservar o valor original.')
            warnings.append({'person_index':index,'external_id':person['external_id'],'field':field,'label':label,
                             'value':original,'normalized':normalized or '', 'action':action})
    validate_base(clean)
    return clean, warnings


def import_base(store, base, commit=False, preview_token=None):
    original_base = base
    base, date_warnings = prepare_base(base)
    with store.connect() as db:
        db.execute('BEGIN IMMEDIATE' if commit else 'BEGIN')
        existing = {r['external_id']: r for r in db.execute('SELECT * FROM people')}
        club_id = db.execute('SELECT club_id FROM archive_identity WHERE id=1').fetchone()[0]
        if existing and club_id != base['club_id']:
            raise ValueError('Esta base pertence a outro clube. Use uma instalação vazia para esse clube.')
        # Never silently duplicate a person already present under another identity.
        nifs = {json.loads(r['data']).get('nif') for r in existing.values()} - {None, ''}
        for p in base['people']:
            if p['external_id'] not in existing and p.get('nif') in nifs:
                raise ValueError('Existe um NIF com outra identificação. Resolva a duplicação antes de importar.')
        current = [dict(r) for r in db.execute('SELECT * FROM people ORDER BY id')]
        previous = [dict(r) for r in db.execute('SELECT * FROM renewal_bases ORDER BY person_id,source_year,kind')]
        digest = hashlib.sha256(json_bytes([original_base, club_id, current, previous])).hexdigest()
        for warning in date_warnings:
            warning['existing_preserved'] = warning['external_id'] in existing
        result = {'added': sum(p['external_id'] not in existing for p in base['people']),
                  'preserved': sum(p['external_id'] in existing for p in base['people']),
                  'choices': len(base['choices']), 'source_year': int(base['source_year']), 'preview_token': digest,
                  'date_warnings':date_warnings}
        if not commit:
            return result
        if preview_token != digest:
            raise ValueError('A base mudou. Volte a pré-visualizar a importação.')
        if not existing:
            db.execute('UPDATE archive_identity SET club_id=? WHERE id=1', (base['club_id'],))
        for p in base['people']:
            if p['external_id'] not in existing:
                db.execute('INSERT INTO people(data,created_at,external_id) VALUES(?,?,?)',
                           (json.dumps({k:p.get(k,'') for k in PERSON_FIELDS}), now(), p['external_id']))
        ids = {r['external_id']: r['id'] for r in db.execute('SELECT id,external_id FROM people')}
        for c in base['choices']:
            clean = {'options': c['options'], 'disciplines': normalize_disciplines(c['disciplines'])}
            db.execute('INSERT OR IGNORE INTO renewal_bases VALUES(?,?,?,?)',
                       (ids[c['external_id']], int(base['source_year']), c['kind'], json.dumps(clean)))
        store.audit(db, 'import_annual_base', 'annual', int(base['source_year']), {k:v for k,v in result.items() if k not in ('preview_token','date_warnings')})
        return result
