"""Option validation against the versioned federation fee catalog."""
from .form_packages import load_package

CATALOG = load_package()['catalog']


def validate_options(kind, options, catalog=None):
    catalog = catalog if catalog is not None else CATALOG
    if kind not in catalog or not isinstance(options, list):
        raise ValueError('Tipo de licença ou opções inválidos.')
    allowed = {x['id']: x for x in catalog[kind]}
    if len(set(options)) != len(options) or any(x not in allowed for x in options):
        raise ValueError('Opções desconhecidas ou repetidas.')
    if sum(bool(allowed[x].get('base')) for x in options) != 1:
        raise ValueError('Selecione exatamente uma opção de emissão/revalidação.')
    if 'ranking' in options and 'renew' not in options:
        raise ValueError('O desconto do campeonato exige revalidação.')
    if 'rc1' in options and 'rc2' in options:
        raise ValueError('Escolha apenas uma extensão geográfica de RC.')
    return [dict(allowed[x]) for x in options]
