"""Load immutable, explicitly validated federation form packages."""
import hashlib
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def form_path(root, relative):
    base = (Path(root) / 'forms').resolve()
    path = (base / relative).resolve()
    if not path.is_relative_to(base):
        raise ValueError('O caminho do modelo sai da pasta forms.')
    return path


def registry(root=ROOT):
    return json.loads(form_path(root, 'registry.json').read_text(encoding='utf-8'))


def load_package(year=None, package_id=None, root=ROOT, fingerprint=None):
    registered = registry(root)
    if year is not None and package_id is None:
        candidates = []
        for candidate in registered['packages']:
            if not re.fullmatch(r'[a-z0-9_-]+/\d{4}/v[1-9]\d*', candidate):
                raise ValueError('Identificação de formulários inválida.')
            manifest = json.loads(form_path(root, candidate + '/manifest.json').read_bytes())
            if manifest.get('year') == int(year) and manifest.get('status') == 'validated':
                candidates.append(candidate)
        if not candidates:
            raise ValueError('Não existe um conjunto validado de formulários e preços para o ano ' + str(year) + '.')
        package_id = registered['active_package'] if registered['active_package'] in candidates else max(candidates, key=lambda p:int(p.rsplit('/v',1)[1]))
    package_id = package_id or registered['active_package']
    if not re.fullmatch(r'[a-z0-9_-]+/\d{4}/v[1-9]\d*', package_id) or package_id not in registered['packages']:
        raise ValueError('Conjunto de formulários desconhecido: ' + str(package_id))
    raw = form_path(root, package_id + '/manifest.json').read_bytes()
    manifest = json.loads(raw)
    if manifest.get('id') != package_id or manifest.get('year') != int(package_id.split('/')[1]):
        raise ValueError('Identificação do conjunto de formulários inválida.')
    if manifest.get('status') != 'validated':
        raise ValueError('Este conjunto de formulários ainda não foi validado.')
    if year is not None and int(year) != manifest['year']:
        raise ValueError('Não existe um conjunto validado selecionado para o ano ' + str(year) + '.')
    parts = [raw]

    def checked(spec, key='file', hash_key='sha256'):
        path = form_path(root, spec[key])
        content = path.read_bytes()
        if sha(content) != spec[hash_key]:
            raise ValueError('Um ficheiro de formulários foi alterado: ' + spec[key] + '. Crie uma nova revisão em vez de substituir a anterior.')
        parts.append(content)
        return path, content

    _, fees_raw = checked(manifest['fees'])
    fees = json.loads(fees_raw)
    templates, mappings = {}, {}
    for kind in ('LP', 'LA', 'MED'):
        spec = manifest['templates'][kind]
        templates[kind], _ = checked(spec)
        _, mapping_raw = checked(spec, 'mapping', 'mapping_sha256')
        mappings[kind] = json.loads(mapping_raw)[kind]
    actual = sha(b'\x00'.join(parts))
    if fingerprint and fingerprint != actual:
        raise ValueError('A revisão dos formulários não corresponde à guardada neste processo.')
    return {**manifest, 'fingerprint': actual, 'catalog': fees, 'paths': templates, 'mappings': mappings}


def validated_packages(root=ROOT):
    packages = []
    for package_id in registry(root)['packages']:
        manifest = json.loads(form_path(root, package_id + '/manifest.json').read_bytes())
        if manifest.get('status') == 'validated':
            packages.append(load_package(package_id=package_id, root=root))
    return packages


def application_package(application, root=ROOT):
    return load_package(application.get('year'), application.get('template_package'), root,
                        application.get('template_fingerprint'))
