"""Read the PILOTOS register. Never execute macros or evaluate legacy totals."""
from collections import Counter
from datetime import date, datetime
import hashlib
from pathlib import Path
import openpyxl

COLUMNS = {
    'A': 'nickname', 'B': 'name', 'C': 'birth_date', 'D': 'education',
    'E': 'profession', 'F': 'address', 'G': 'postal_code', 'H': 'city',
    'I': 'document_type', 'J': 'document_number', 'K': 'document_issued',
    'L': 'document_expiry', 'M': 'nif', 'N': 'home_phone', 'O': 'work_phone',
    'P': 'mobile', 'Q': 'fax', 'R': 'email', 'T': 'level', 'U': 'license_number',
    'V': 'tandem', 'W': 'instructor_status', 'X': 'endorsement1',
    'Y': 'endorsement2', 'Z': 'endorsement3',
}


def value(v):
    if v is None or v == '-':
        return ''
    if isinstance(v, (date, datetime)):
        return v.strftime('%Y-%m-%d')
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return str(v).strip()


def inspect_workbook(path):
    path = Path(path)
    book = openpyxl.load_workbook(path, read_only=True, data_only=False)
    try:
        ws = book['PILOTOS']
        if ws['B2'].value != 'Nome' or ws['M2'].value != 'Num. Contrib':
            raise ValueError('Cabeçalhos inesperados em PILOTOS. Reveja o mapeamento antes de importar.')
        rows, errors = [], []
        for row in ws.iter_rows(min_row=3):
            if not row[1].value:
                continue
            data = {}
            for cell in row:
                if cell.column_letter in COLUMNS:
                    if cell.data_type == 'f' or cell.data_type == 'e':
                        errors.append({'row': cell.row, 'field': COLUMNS[cell.column_letter], 'reason': 'formula_or_error'})
                        data[COLUMNS[cell.column_letter]] = ''
                    else:
                        data[COLUMNS[cell.column_letter]] = value(cell.value)
            rows.append({'row': row[1].row, 'data': data})
        duplicate_nifs = Counter(r['data'].get('nif') for r in rows if r['data'].get('nif'))
        formula_errors = sum(1 for sheet in book for row in sheet.iter_rows() for c in row
                             if c.data_type == 'e' or (c.data_type == 'f' and '#REF!' in str(c.value)))
        return {
            'file': path.name, 'sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
            'sheet': 'PILOTOS', 'count': len(rows), 'rows': rows,
            'diagnostics': {
                'legacy_formula_errors': formula_errors,
                'duplicate_nif_groups': sum(n > 1 for n in duplicate_nifs.values()),
                'mapped_formula_cells': errors,
                'missing_nationality': len(rows), 'missing_sex': len(rows),
                'missing_email': sum(not r['data'].get('email') for r in rows),
                'missing_nif': sum(not r['data'].get('nif') for r in rows),
            },
        }
    finally:
        book.close()
