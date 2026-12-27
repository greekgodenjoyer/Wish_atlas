import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock,patch
from wish_atlas_export import (Problem,Cancelled,expected_previous_output,read_previous_export,selected_bundle,serialized,save_new,main)

ROW={"uid":"123456789","id":"9100000000000000001","gacha_type":"301","time":"2026-12-01 10:00:00","name":"Кадзуха","item_type":"Персонажи","rank_type":"5","unknown":{"credential_like":"SYNTHETIC_NEVER_RETURN"}}
def sample():
    return {"wishes":[dict(ROW)],"banners":{},"unknown":"SYNTHETIC_NEVER_RETURN"}

class PreviousBridgeTests(unittest.TestCase):
    def test_declared_path_is_pure_no_probe(self):
        with tempfile.TemporaryDirectory(prefix='atlas R3 pure path ') as d:
            p=Path(d)
            with patch.object(Path,'exists',side_effect=AssertionError('unexpected probe')),patch.object(Path,'is_file',side_effect=AssertionError('unexpected probe')):
                self.assertEqual(expected_previous_output(d),p/'WishAtlas'/'wish_history.json')
    def test_denial_before_path_gate_or_read(self):
        with tempfile.TemporaryDirectory(prefix='atlas R3 denial ') as d:
            p=Path(d)/'wish_history.json'
            consent=Mock(return_value=False);reader=Mock()
            with patch('wish_atlas_export.local_path',side_effect=AssertionError('touched path')):
                with self.assertRaises(Cancelled): read_previous_export(p,consent,reader)
            consent.assert_called_once_with(str(p))
            reader.assert_not_called()
            self.assertFalse(p.exists())
    def test_fresh_absent_file_no_creation(self):
        with tempfile.TemporaryDirectory(prefix='atlas R3 absent ') as d:
            p=Path(d)/'wish_history.json'
            reader=Mock()
            with self.assertRaises(Problem): read_previous_export(p,lambda _:True,reader)
            self.assertFalse(p.exists());reader.assert_not_called()
    def test_empty_result_is_not_real_success(self):
        with tempfile.TemporaryDirectory(prefix='atlas R3 empty ') as d:
            p=Path(d)/'wish_history.json'
            p.write_text('{"wishes": []}','utf-8')
            old=p.read_bytes()
            with self.assertRaises(Problem): read_previous_export(p,lambda _:True)
            self.assertEqual(p.read_bytes(),old)
    def test_fresh_prior_app_result(self):
        with tempfile.TemporaryDirectory(prefix='atlas R3 result ') as d:
            # Simulate previous trusted app having just saved a new file, not live game data.
            p=Path(d)/'wish_history.json';self.assertFalse(p.exists())
            p.write_text(json.dumps(sample()),'utf-8'); old=p.read_bytes()
            consent=Mock(return_value=True)
            profiles,orig=read_previous_export(p,consent)
            bundle=selected_bundle(profiles)
            self.assertEqual(orig,p);consent.assert_called_once_with(str(p))
            self.assertEqual(bundle['uid'],ROW['uid']);self.assertEqual(len(bundle['records']),1)
            self.assertNotIn('SYNTHETIC_NEVER_RETURN',serialized(bundle))
            dst=Path(d)/'new atlas export.json'
            save_new(orig,dst,serialized(bundle))
            self.assertEqual(p.read_bytes(),old)
            self.assertEqual(json.loads(dst.read_text('utf-8')),bundle)
    def test_reject_other_filename_before_consent(self):
        with tempfile.TemporaryDirectory(prefix='atlas R3 name ') as d:
            p=Path(d)/'cache.dat';c=Mock(return_value=True);r=Mock()
            with self.assertRaises(Problem): read_previous_export(p,c,r)
            c.assert_not_called();r.assert_not_called()
    def test_refuse_mixed_uid(self):
        with tempfile.TemporaryDirectory(prefix='atlas R3 UID ') as d:
            p=Path(d)/'wish_history.json';doc=sample()
            doc['wishes'].append(dict(ROW,uid='987654321',id='9100000000000000002'))
            p.write_text(json.dumps(doc),'utf-8')
            with self.assertRaises(Problem): read_previous_export(p,lambda _:True)
    def test_reader_error_no_raw_secret(self):
        with tempfile.TemporaryDirectory(prefix='atlas R3 failed read ') as d:
            p=Path(d)/'wish_history.json';p.write_text('{}','utf-8')
            with self.assertRaises(Problem) as e:
                read_previous_export(p,lambda _:True,Mock(side_effect=ValueError('DO_NOT_ECHO_RAW_DATA')))
            self.assertNotIn('DO_NOT_ECHO',str(e.exception))
    def test_cli_requires_consent_before_touch(self):
        with tempfile.TemporaryDirectory(prefix='atlas R3 CLI consent ') as d:
            p=Path(d)/'wish_history.json';dst=Path(d)/'new.json'
            with patch('wish_atlas_export.read_previous_export',side_effect=AssertionError('unexpected read')):
                self.assertEqual(main(['--previous-file',str(p),'--output',str(dst)]),2)
            self.assertFalse(dst.exists())
    def test_cli_preserves_old_and_no_overwrite(self):
        with tempfile.TemporaryDirectory(prefix='atlas R3 CLI success ') as d:
            p=Path(d)/'wish_history.json';dst=Path(d)/'new.json'
            p.write_text(json.dumps(sample()),'utf-8');before=p.read_bytes()
            argv=['--previous-file',str(p),'--consent-previous-export','--output',str(dst)]
            self.assertEqual(main(argv),0)
            result=dst.read_bytes();self.assertNotIn(b'SYNTHETIC_NEVER_RETURN',result)
            self.assertEqual(main(argv),2)
            self.assertEqual(dst.read_bytes(),result);self.assertEqual(p.read_bytes(),before)
    @unittest.skipUnless(os.name=='nt','Windows local path gate')
    def test_unc_refused_without_remote_read(self):
        reader=Mock()
        with self.assertRaises(Problem): read_previous_export(r'\\NO_SERVER_ACCESS\share\wish_history.json',lambda _:True,reader)
        reader.assert_not_called()

if __name__=='__main__':
    unittest.main(verbosity=2)
