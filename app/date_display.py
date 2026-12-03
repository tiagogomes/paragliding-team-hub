"""Portuguese human-readable dates; persisted records remain ISO."""
from datetime import date


def portuguese_date(value, timestamp=False):
    if not isinstance(value, str) or not value:
        return value
    try:
        formatted = date.fromisoformat(value[:10]).strftime('%d/%m/%Y')
    except ValueError:
        return value
    return formatted + (' ' + value[11:] if timestamp and len(value) > 10 else '')


def date_column(key, value):
    if key.endswith('_at'):
        return portuguese_date(value, timestamp=True)
    if key.endswith(('_date', '_expiry')) or key in ('document_issued', 'course_start', 'theory_exam', 'practical_exam'):
        return portuguese_date(value)
    return value
