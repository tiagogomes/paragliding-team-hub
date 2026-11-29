"""Read supplied sources without changing them or running workbook macros."""
import json
import argparse
from pathlib import Path
from collections import Counter
import openpyxl
from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'tmp' / 'inspection'
OUT.mkdir(parents=True, exist_ok=True)
parser = argparse.ArgumentParser(description='Inspect a local associate workbook without running macros.')
parser.add_argument('workbook', type=Path)
args = parser.parse_args()
wb = openpyxl.load_workbook(args.workbook, read_only=True, data_only=False)
summary = []
for ws in wb:
    rows = []
    for row in ws.iter_rows():
        populated = [{'cell': c.coordinate, 'value': str(c.value)} for c in row if c.value is not None]
        if populated:
            rows.append(populated)
        if len(rows) >= 2:
            break
    if ws.title != 'PILOTOS':
        rows = []
    summary.append({'sheet': ws.title, 'rows': ws.max_row, 'columns': ws.max_column, 'headers_and_rates': rows})
(OUT / 'workbook-structure.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding='utf-8')
for entry in summary:
    print(json.dumps(entry, ensure_ascii=False))
for path in (ROOT / 'forms').rglob('*.pdf'):
    reader = PdfReader(path)
    fields = reader.get_fields() or {}
    widgets = []
    for n, page in enumerate(reader.pages):
        for ref in page.get('/Annots', []):
            a = ref.get_object()
            if a.get('/Subtype') == '/Widget':
                widgets.append({'page': n+1, 'name': str(a.get('/T', '')), 'type': str(a.get('/FT', '')), 'rect': str(a.get('/Rect', ''))})
    text = '\n\n'.join(f'PAGE {i+1}\n{p.extract_text()}' for i,p in enumerate(reader.pages))
    (OUT / (path.stem + '.txt')).write_text(text, encoding='utf-8')
    details = {'file': path.name, 'pages': len(reader.pages), 'fields': {k: {str(a): str(b) for a,b in v.items()} for k,v in fields.items()}, 'widgets': widgets}
    (OUT / (path.stem + '-fields.json')).write_text(json.dumps(details,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({'file': path.name, 'pages': len(reader.pages), 'fields': len(fields), 'widgets': len(widgets)}, ensure_ascii=False))
