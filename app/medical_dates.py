"""Club workflow defaults for dates; certificate-specific expiry remains editable."""
from calendar import monthrange
from datetime import date


def default_medical_expiry(issued):
    source = date.fromisoformat(issued)
    offset = source.year * 12 + source.month - 1 + 6
    year, month_index = divmod(offset, 12)
    month = month_index + 1
    return date(year, month, min(source.day, monthrange(year, month)[1])).isoformat()
