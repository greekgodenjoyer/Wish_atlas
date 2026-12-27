import json
import tempfile
import unittest
from pathlib import Path
from wish_atlas_export import Problem, profiles, selected_bundle, save_new, load_document, serialized

UID = '123456789'
OTHER='987654321'
ROW = dict(uid=UID,id='19000000000000000001',gacha_type='301',time='2026-12-01 21:30:00',name='Тестовое имя',item_type='Character',rank_type=5)

def legacy(*rows):
    return {'wishes':list(rows),'banners':{}}

class Tests(unittest.TestCase):
    def record(self, **kwargs):
        return dict(ROW,**kwargs)
    def bundle(self, doc):
        return selected_bundle(profiles(doc))
    def test_native(self):
        row=self.record()
        doc=legacy(row)
        doc['banners']['302']=[self.record(id='19000000000000000002',gacha_type='302',item_type='Weapon')]
        bundle=self.bundle(doc)
        self.assertEqual(bundle['uid'],UID)
        self.assertEqual([r['item_type'] for r in bundle['records']],['Персонажи','Оружие'])
    def test_big_id_and_numeric(self):
        row=self.record(id=19000000000000000001)
        self.assertEqual(self.bundle(legacy(row))['records'][0]['id'], ROW['id'])
    def test_dedupe(self):
        self.assertEqual(len(self.bundle(legacy(ROW,ROW))['records']),1)
    def test_pool_id_conflict(self):
        with self.assertRaises(Problem): self.bundle(legacy(ROW,self.record(gacha_type='400')))
    def test_uid_envelope(self):
        row=self.record()
        del row['uid']
        self.assertEqual(self.bundle({'wishes':[row], 'uid':UID})['uid'],UID)
    def test_mixed_native(self):
        with self.assertRaises(Problem): profiles(legacy(ROW,self.record(uid=OTHER,id='2')))
    def test_v1_roundtrip(self):
        a=self.bundle(legacy(ROW))
        self.assertEqual(self.bundle(a),a)
    def test_v4(self):
        row=self.record()
        del row['uid']
        doc={'hk4e':[{'uid':UID,'timezone':8,'lang':'ru-ru','list':[row]}],'hkrpg':[{'secret':'do-not-export'}]}
        bundle=self.bundle(doc)
        self.assertEqual(bundle['records'][0]['timezone'],8)
        self.assertNotIn('do-not-export',serialized(bundle))
    def test_multi_uid(self):
        doc={'hk4e':[{'uid':UID,'list':[ROW]},{'uid':OTHER,'list':[self.record(uid=OTHER)]}]}
        groups=profiles(doc)
        with self.assertRaises(Problem): selected_bundle(groups)
        self.assertEqual(selected_bundle(groups,OTHER)['uid'],OTHER)
    def test_wrong_uid(self):
        with self.assertRaises(Problem): profiles({'hk4e':[{'uid':OTHER,'list':[ROW]}]})
    def test_uigf_legacy(self):
        self.assertEqual(self.bundle({'info':{'uid':UID},'list':[ROW]})['uid'],UID)
    def test_missing_enrichment(self):
        row=self.record()
        del row['name']
        with self.assertRaises(Problem): self.bundle(legacy(row))
    def test_allowlist(self):
        row=self.record(authkey='LEAK_SENTINEL',nested={'access_token':'LEAK_SENTINEL'})
        out=serialized(self.bundle({'wishes':[row],'password':'LEAK_SENTINEL','url':'LEAK_SENTINEL'}))
        self.assertNotIn('LEAK_SENTINEL',out)
        self.assertNotIn('authkey',out)
        self.assertEqual(set(json.loads(out)['records'][0]), {'id','gacha_type','time','name','item_type','rank_type'})
    def test_injected_name(self):
        with self.assertRaises(Problem): self.bundle(legacy(self.record(name='https://example.invalid?authkey=LEAK_SENTINEL')))
    def test_bad_date(self):
        with self.assertRaises(Problem): self.bundle(legacy(self.record(time='2026-12-32 12:34:56')))
    def test_ordering(self):
        result=self.bundle(legacy(self.record(id='5',time='2026-12-02 00:00:00'),self.record(id='2')))
        self.assertEqual([r['id'] for r in result['records']],['2','5'])
    def test_time_order_conflict(self):
        with self.assertRaises(Problem): self.bundle(legacy(self.record(id='2',time='2026-12-02 00:00:00'),self.record(id='5')))
    def test_unknown_pool(self):
        with self.assertRaises(Problem): self.bundle(legacy(self.record(gacha_type='999')))
    def test_pool_mismatch(self):
        with self.assertRaises(Problem): self.bundle(legacy(self.record(gacha_type='302')))
    def test_unknown_version(self):
        with self.assertRaises(Problem): profiles({'format':'wish-atlas-export-v1','version':99,'records':[ROW]})
    def test_duplicate_json_keys(self):
        with tempfile.TemporaryDirectory(prefix='atlas-test-') as td:
            f=Path(td)/'fixture.json';f.write_text('{"wishes":[],"wishes":[]}')
            with self.assertRaises(Problem): load_document(f)
    def test_no_overwrite(self):
        with tempfile.TemporaryDirectory(prefix='atlas-test-') as td:
            src=Path(td)/'source.json';src.write_text('SYNTHETIC')
            dst=Path(td)/'new.json'
            payload=serialized(self.bundle(legacy(ROW)))
            with self.assertRaises(Problem): save_new(src,src,payload)
            save_new(src,dst,payload)
            self.assertEqual(dst.read_text(encoding='utf-8'),payload)
            with self.assertRaises(Problem): save_new(src,dst,payload)
            self.assertEqual(src.read_text(),'SYNTHETIC')

if __name__ == '__main__':
    unittest.main(verbosity=2)
