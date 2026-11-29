"""Fill verified template fields, preserving interactive PDFs and original files."""
from datetime import date
from io import BytesIO
import re
from pypdf import PdfReader, PdfWriter
from pypdf.generic import ArrayObject, TextStringObject, NameObject
from .form_packages import application_package
from .disciplines import application_disciplines


def repair_lp_fields(writer):
    """The supplied LP has 35 disconnected duplicate field objects.

    Bind the single visible widget for each exact field name into /Fields.
    Do not append duplicates with reattach_fields(). Fail for any ambiguous shape.
    """
    form = writer.root_object['/AcroForm']
    canonical = {str(ref.get_object().get('/T', '')): ref for ref in form['/Fields']}
    visible = {}
    for page in writer.pages:
        for ref in page.get('/Annots', []):
            obj = ref.get_object()
            if obj.get('/Subtype') != '/Widget' or not obj.get('/T'):
                continue
            name = str(obj['/T'])
            if name in visible or obj.get('/Parent'):
                raise ValueError('Estrutura LP ambígua: ' + name)
            visible[name] = ref
    if set(visible) != set(canonical):
        raise ValueError('Os campos visíveis LP não correspondem à árvore do formulário.')
    # Retain any metadata absent on the visible object, but keep widget geometry and appearances.
    for name, ref in visible.items():
        obj = ref.get_object()
        old = canonical[name].get_object()
        for key in ['/FT', '/Ff', '/Opt', '/DA', '/DV', '/MaxLen', '/Q', '/TU']:
            if key not in obj and key in old:
                obj[NameObject(key)] = old[key]
    form[NameObject('/Fields')] = ArrayObject(list(visible.values()))


def display_date(v):
    return date.fromisoformat(v).strftime('%d/%m/%Y') if v else ''


def field_values(kind, person, application, settings, package=None):
    package = package or application_package(application)
    selected_disciplines = application_disciplines(application)
    application = {**application, 'discipline': ' / '.join(selected_disciplines)}
    spec = package['mappings'][kind]
    postal = person.get('postal_code', '').split('-', 1)
    cp1, cp2 = (postal + [''])[:2]
    computed = {'cp1': cp1, 'cp2': cp2, 'birth_date': display_date(person.get('birth_date', '')),
        'license_number': '' if 'issue' in application['options'] else re.sub(r'^PRT\s*', '', person.get('license_number', ''), flags=re.I),
        'medical_club_name': settings.get('medical_club_name') or settings.get('club_name', '')}
    for key in ['course_start', 'theory_exam', 'practical_exam']:
        computed[key] = display_date(application.get(key, ''))
    scopes = {'person': person, 'application': application, 'club': settings, 'computed': computed}
    from .store import PERSON_FIELDS, APP_FIELDS
    from .club_config import DEFAULTS
    allowed = {'person': set(PERSON_FIELDS), 'application': set(APP_FIELDS) | {'year','kind','options'},
               'club': set(DEFAULTS), 'computed': set(computed)}
    values = {}
    for field, reference in spec['fields'].items():
        scope, key = reference.split('.', 1)
        if scope not in scopes or key not in allowed[scope]:
            raise ValueError('Origem de campo desconhecida: ' + reference)
        values[field] = scopes[scope].get(key, '')
    if kind != 'MED':
        for item in package['catalog'][kind]:
            values[item['field']] = item.get('on_value','/Yes') if item['id'] in application['options'] else item.get('off_value','/Off')
        modality = spec['discipline_fields']
        values.update({field: '/Off' for field in modality.values()})
        for discipline in selected_disciplines:
            values[modality[discipline]] = '/Yes'
    return values


def generate(root, kind, person, application, settings):
    package = application_package(application, root)
    reader = PdfReader(package['paths'][kind])
    writer = PdfWriter()
    writer.clone_document_from_reader(reader)
    spec = package['mappings'][kind]
    repairs = spec.get('repairs', [])
    if any(r not in ('bind_visible_lp_fields', 'correct_sex_choices') for r in repairs):
        raise ValueError('Reparação de modelo não suportada.')
    if 'bind_visible_lp_fields' in repairs:
        repair_lp_fields(writer)
    fields = writer.get_fields() or {}
    # This is a defect in the supplied LA template: /Opt contains ID document types.
    if 'correct_sex_choices' in repairs:
        for page in writer.pages:
            for ref in page.get('/Annots', []):
                widget = ref.get_object()
                if widget.get('/T') == spec['sex_field']:
                    widget[NameObject('/Opt')] = ArrayObject([TextStringObject('Masculino'), TextStringObject('Feminino')])
    values = field_values(kind, person, application, settings, package)
    missing = set(values) - set(fields)
    if missing:
        raise ValueError('Campos PDF em falta: ' + ', '.join(sorted(missing)))
    writer.update_page_form_field_values(None, values, auto_regenerate=False)
    out = BytesIO()
    writer.write(out)
    raw = out.getvalue()
    # A visible appearance alone is insufficient: verify the canonical field values too.
    check = PdfReader(BytesIO(raw)).get_fields() or {}
    for name, expected in values.items():
        if str(check[name].get('/V', '')) != str(expected):
            raise ValueError('Falha na verificação do campo: ' + name)
    return raw
