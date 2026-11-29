"""Club-specific defaults. New databases start without another club's identity."""
import re
from .disciplines import normalize_disciplines
from pathlib import PurePosixPath

DEFAULTS = {
    'club_name': '', 'club_short_name': '', 'medical_club_name': '', 'club_nif': '',
    'club_address': '', 'club_postal_code': '', 'club_city': '', 'club_email': '', 'club_phone': '',
    'school_name': '', 'school_license': '', 'school_year': '2027',
    'default_discipline': 'Parapente', 'default_disciplines': ['Parapente'], 'default_instructor': '', 'default_instructor_license': '',
    'default_club_fee_lp': '0.00', 'default_club_fee_la': '0.00', 'default_shipping_fee': '0.00',
    'logo': '', 'header_logo': '', 'emblem': '', 'accent_color': '#334155', 'import_workbook': '',
}
LOGO_SLOTS = {'logo', 'header_logo', 'emblem'}


def valid_logo(path):
    return not path or bool(
        re.fullmatch(r'/branding/[a-f0-9]{32}\.(png|jpg)', path))


def validate_settings(data, current):
    from .store import cents
    clean = {**DEFAULTS, **current}
    for key in DEFAULTS:
        if key in data and key != 'default_disciplines':
            clean[key] = str(data[key]).strip()
    if any(len(str(v)) > 500 for v in clean.values()):
        raise ValueError('Os campos do clube não podem exceder 500 caracteres.')
    if not re.fullmatch(r'#[a-fA-F0-9]{6}', clean['accent_color']):
        raise ValueError('A cor deve usar o formato #RRGGBB.')
    selected = data.get('default_disciplines', data.get('default_discipline', current.get('default_disciplines', clean['default_discipline'])))
    clean['default_disciplines'] = normalize_disciplines(selected)
    clean['default_discipline'] = clean['default_disciplines'][0]
    for key in ['default_club_fee_lp', 'default_club_fee_la', 'default_shipping_fee']:
        amount = cents(clean[key])
        if amount < 0:
            raise ValueError('As quotas e os portes predefinidos não podem ser negativos.')
        clean[key] = f'{amount // 100}.{amount % 100:02d}'
    if any(not valid_logo(clean[key]) for key in LOGO_SLOTS):
        raise ValueError('Selecione um logótipo disponível ou carregue uma imagem.')
    workbook = clean['import_workbook']
    if workbook and (PurePosixPath(workbook).name != workbook or '\\' in workbook or not workbook.lower().endswith(('.xlsx', '.xlsm'))):
        raise ValueError('Selecione um ficheiro Excel na pasta do projeto.')
    return clean
