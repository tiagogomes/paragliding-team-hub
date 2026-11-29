from pathlib import Path
from pypdf import PdfReader

root = Path(__file__).resolve().parents[1]
for path in (root / 'forms').rglob('*.pdf'):
    r = PdfReader(path)
    print(path.name)
    form = r.trailer['/Root']['/AcroForm']
    canonical = {}
    def visit(ref, prefix=''):
        obj = ref.get_object()
        name = '.'.join(x for x in [prefix, obj.get('/T', '')] if x)
        if obj.get('/T'):
            canonical[name] = ref
        for child in obj.get('/Kids', []):
            if child.get_object().get('/T'):
                visit(child, name)
    for ref in form['/Fields']:
        visit(ref)
    issues=[]
    for page in r.pages:
        for ref in page.get('/Annots', []):
            w=ref.get_object()
            if w.get('/Subtype')!='/Widget':
                continue
            if w.get('/T') in canonical and ref != canonical[w['/T']] and not w.get('/Parent'):
                issues.append((w['/T'], ref.idnum, canonical[w['/T']].idnum))
    print('Unlinked duplicate canonical/widget fields:', issues)
