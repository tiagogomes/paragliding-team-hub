from pathlib import Path
from uuid import uuid4
from .attachments import validate_scan
from .club_config import LOGO_SLOTS


def save_logo(store, slot, raw):
    if slot not in LOGO_SLOTS:
        raise ValueError('Posição de logótipo inválida.')
    if len(raw) > 5 * 1024 * 1024:
        raise ValueError('O logótipo não pode exceder 5 MB.')
    mime, suffix = validate_scan(raw)
    if mime not in ('image/png', 'image/jpeg'):
        raise ValueError('O logótipo deve ser PNG ou JPEG.')
    folder = store.path.parent / 'branding'
    folder.mkdir(parents=True, exist_ok=True)
    name = uuid4().hex + suffix
    path = folder / name
    try:
        path.write_bytes(raw)
        store.save_settings({slot: '/branding/' + name})
    except Exception:
        if path.exists():
            path.unlink()
        raise
    return '/branding/' + name


def theme(settings):
    # Settings validation guarantees a six-digit hex color, preventing CSS injection.
    color = settings['accent_color']
    return f''':root{{--accent:{color};--green:{color}}}
    .btn.primary{{background:var(--accent);border-color:var(--accent)}}
    .btn.primary:hover{{background:var(--accent);filter:brightness(.88)}}
    nav button.active,nav button:hover{{background:{color}12;color:var(--accent)}}
    nav button.active{{box-shadow:inset 3px 0 0 var(--accent)}}
    .eyebrow,a,.season{{color:var(--accent)}}.dot{{background:var(--accent)}}
    input[type=checkbox],input[type=radio]{{accent-color:var(--accent)}}
    .wizard-steps li.current,.process-steps li.current{{border-color:var(--accent);color:var(--accent)}}
    .notice.info{{background:{color}09;border-color:{color}30;color:var(--accent)}}
    input:focus,select:focus,textarea:focus,button:focus-visible,a:focus-visible{{outline-color:{color}80}}
    .stage{{border-top-color:{color}60;background:{color}04}}
    '''.encode()
