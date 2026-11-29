"""Canonical modality selections, with compatibility for older single selections."""
DISCIPLINES = ('Parapente', 'Paramotor', 'Asa Delta', 'Parakite')


def normalize_disciplines(value):
    if isinstance(value, str):
        value = value.split(' / ')
    if (not isinstance(value, list) or not value or
            any(not isinstance(v, str) or v not in DISCIPLINES for v in value) or
            len(value) != len(set(value))):
        raise ValueError('Selecione pelo menos uma modalidade válida, sem repetições.')
    return [v for v in DISCIPLINES if v in value]


def application_disciplines(application):
    return normalize_disciplines(application.get('disciplines', application.get('discipline', 'Parapente')))
