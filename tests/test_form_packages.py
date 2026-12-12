import hashlib
import json
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch
from functools import partial
from app.form_packages import ROOT, load_package, application_package, validated_packages
from app.store import Store


class FormPackageTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.root=Path(self.temp.name)
        shutil.copytree(ROOT/'forms',self.root/'forms')
        # These fixture tests exercise a registry starting on the archived v1.
        self.write(self.root/'forms/registry.json',{'active_package':'fpvl/2027/v1','packages':['fpvl/2027/v1']})

    def tearDown(self):
        self.temp.cleanup()

    def write(self,path,value):
        path.write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')

    def test_old_application_keeps_v1_when_active_revision_changes(self):
        original=load_package(root=self.root)
        app={'year':2027,'template_package':original['id'],'template_fingerprint':original['fingerprint']}
        directory=self.root/'forms'/'fpvl'/'2027'/'v2'
        shutil.copytree(directory.with_name('v1'),directory,dirs_exist_ok=True)
        manifest=json.loads((directory/'manifest.json').read_text(encoding='utf-8'))
        manifest['id']='fpvl/2027/v2';manifest['revision']='v2'
        manifest['fees']['file']='fpvl/2027/v2/fees.json'
        fees=json.loads((directory/'fees.json').read_text(encoding='utf-8'))
        fees['LP'][1]['cents']=23000
        self.write(directory/'fees.json',fees)
        manifest['fees']['sha256']=hashlib.sha256((directory/'fees.json').read_bytes()).hexdigest()
        self.write(directory/'manifest.json',manifest)
        self.write(self.root/'forms'/'registry.json',{'active_package':'fpvl/2027/v2','packages':['fpvl/2027/v1','fpvl/2027/v2']})
        self.assertEqual(load_package(root=self.root)['catalog']['LP'][1]['cents'],23000)
        old=application_package(app,self.root)
        self.assertEqual(old['id'],'fpvl/2027/v1')
        self.assertEqual(old['catalog']['LP'][1]['cents'],22500)

    def test_changed_original_or_mapping_is_rejected(self):
        path=self.root/'forms'/'fpvl'/'2027'/'v1'/'LP.pdf'
        path.write_bytes(path.read_bytes()+b'\nchanged')
        with self.assertRaisesRegex(ValueError,'alterado'):
            load_package(root=self.root)

    def test_unreviewed_package_and_wrong_year_are_rejected(self):
        path=self.root/'forms'/'fpvl'/'2027'/'v1'/'manifest.json'
        manifest=json.loads(path.read_text(encoding='utf-8'));manifest['status']='draft'
        self.write(path,manifest)
        with self.assertRaisesRegex(ValueError,'validado'):
            load_package(root=self.root)
        with self.assertRaises(ValueError):
            load_package(2028)

    def test_legacy_applications_are_pinned_without_recalculating(self):
        store=Store(self.root/'data'/'test.sqlite3')
        pid=store.save_person({'name':'Pessoa de teste'})
        aid=store.save_application({'person_id':pid,'kind':'LP','options':['renew'],'year':2027})
        before=store.application(aid)
        with store.connect() as db:
            raw=json.loads(db.execute('SELECT data FROM applications WHERE id=?',(aid,)).fetchone()[0])
            raw.pop('template_package');raw.pop('template_fingerprint')
            db.execute('UPDATE applications SET data=? WHERE id=?',(json.dumps(raw),aid))
        updated=Store(store.path).application(aid)
        self.assertEqual(updated['template_package'],'fpvl/2027/v1')
        self.assertEqual(updated['charges'],before['charges'])
        self.assertEqual(updated['snapshot'],before['snapshot'])
        self.assertEqual(updated['version'],before['version'])

    def test_original_hashes_and_medical_reference(self):
        package=load_package()
        self.assertIn('ipdj/2022-12/v1',package['templates']['MED']['file'])
        for spec in package['templates'].values():
            original=ROOT/spec['original_filename']
            if original.exists():
                self.assertEqual(hashlib.sha256(original.read_bytes()).hexdigest(),spec['sha256'])

    def add_synthetic_year(self, year, status='validated'):
        # Synthetic registry fixture only; this does not approve real future forms.
        package_id=f'fpvl/{year}/v1'
        directory=self.root/'forms'/package_id
        shutil.copytree(self.root/'forms'/'fpvl/2027/v1',directory)
        manifest=json.loads((directory/'manifest.json').read_bytes())
        manifest.update({'id':package_id,'year':year,'status':status})
        manifest['fees']['file']=package_id+'/fees.json'
        fees=json.loads((directory/'fees.json').read_bytes());fees['LP'][1]['cents']=33300
        self.write(directory/'fees.json',fees)
        manifest['fees']['sha256']=hashlib.sha256((directory/'fees.json').read_bytes()).hexdigest()
        self.write(directory/'manifest.json',manifest)
        registered=json.loads((self.root/'forms/registry.json').read_bytes())
        registered['packages'].append(package_id)
        self.write(self.root/'forms/registry.json',registered)
        return package_id

    def test_requested_year_resolves_its_own_package_and_fees(self):
        future=self.add_synthetic_year(2028)
        self.assertEqual(load_package(root=self.root)['year'],2027)
        self.assertEqual(load_package(2028,root=self.root)['id'],future)
        self.assertEqual({p['year'] for p in validated_packages(self.root)},{2027,2028})
        store=Store(self.root/'data/club.sqlite3')
        pid=store.save_person({'name':'Pessoa de teste'})
        with patch('app.store.load_package',partial(load_package,root=self.root)):
            old_id=store.save_application({'person_id':pid,'kind':'LP','year':2027,'options':['renew'],'club_fee':'20'})
            new_id=store.save_application({'person_id':pid,'kind':'LP','year':2028,'options':['renew'],'club_fee':'20'})
        old,new=store.application(old_id),store.application(new_id)
        self.assertEqual((old['year'],new['year']),(2027,2028))
        self.assertEqual((old['total_cents'],new['total_cents']),(24500,35300))
        self.assertEqual(old['template_package'],'fpvl/2027/v1')
        self.assertEqual(new['template_package'],future)

    def test_unreviewed_year_is_not_selectable_for_preparation(self):
        self.add_synthetic_year(2028,status='draft')
        self.assertEqual([p['year'] for p in validated_packages(self.root)],[2027])
        with self.assertRaisesRegex(ValueError,'2028'):
            load_package(2028,root=self.root)


if __name__=='__main__':
    unittest.main()
