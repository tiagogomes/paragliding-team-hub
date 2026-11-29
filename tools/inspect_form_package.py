"""Inspect draft or validated form fields; optionally compare two revisions."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pypdf import PdfReader
from app.form_packages import ROOT, form_path


def inspect(package_id):
    manifest = json.loads(form_path(ROOT, package_id + '/manifest.json').read_text(encoding='utf-8'))
    catalog = json.loads(form_path(ROOT, manifest['fees']['file']).read_text(encoding='utf-8'))
    report = {'package':package_id,'status':manifest['status'],'templates':{}}
    for kind, spec in manifest['templates'].items():
        reader = PdfReader(form_path(ROOT, spec['file']))
        fields = reader.get_fields() or {}
        mapping = json.loads(form_path(ROOT, spec['mapping']).read_text(encoding='utf-8'))[kind]
        expected = set(mapping['fields']) | set(mapping.get('discipline_fields', {}).values())
        expected.update(item['field'] for item in catalog.get(kind, []))
        report['templates'][kind] = {'pages':len(reader.pages),'fields':sorted(fields),
            'mapped_fields_missing':sorted(expected-set(fields)),
            'sha256':hashlib.sha256(form_path(ROOT,spec['file']).read_bytes()).hexdigest(),
            'mapping_sha256':hashlib.sha256(form_path(ROOT,spec['mapping']).read_bytes()).hexdigest(),
            'choice_states':{name:field.get('/_States_',field.get('/Opt',[])) for name,field in fields.items() if field.get('/FT') in ('/Btn','/Ch')}}
    return report


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('package')
    parser.add_argument('--compare')
    args=parser.parse_args()
    result=inspect(args.package)
    if args.compare:
        previous=inspect(args.compare)
        result['comparison']={kind:{'added_fields':sorted(set(info['fields'])-set(previous['templates'][kind]['fields'])),
                                   'removed_fields':sorted(set(previous['templates'][kind]['fields'])-set(info['fields']))}
                              for kind,info in result['templates'].items()}
    print(json.dumps(result,ensure_ascii=False,indent=2))


if __name__=='__main__':
    main()
