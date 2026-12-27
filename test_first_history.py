import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock
from wish_atlas_export import Problem, Cancelled, DemoProvider, acquire_demo, simulate, profiles, selected_bundle, serialized, save_new, launch_external_atlas, DEMO_UID, SCENARIOS

class DemoTests(unittest.TestCase):
    def test_pagination(self):
        p=DemoProvider()
        bundle=acquire_demo(p)
        self.assertEqual(p.calls,8)  # 301:3 pages, 302:2, 200/500/100:1 each
        self.assertEqual(bundle['uid'],DEMO_UID)
        self.assertTrue(bundle['demo'])
        self.assertEqual(len(bundle['records']),4)
        self.assertEqual([r['id'] for r in bundle['records']],[f'910000000000000000{i}' for i in range(1,5)])
        self.assertEqual([r['gacha_type'] for r in bundle['records']],['301','400','301','302'])
        self.assertNotIn('SYNTHETIC_NEVER_EXPORT',serialized(bundle))
    def test_marker_roundtrip(self):
        bundle=simulate('success')
        self.assertEqual(selected_bundle(profiles(bundle)),bundle)
    def test_reserved_uid_guard(self):
        bundle=simulate('success')
        del bundle['demo']
        with self.assertRaises(Problem): profiles(bundle)
    def test_empty(self):
        with self.assertRaises(Problem): simulate('empty')
    def test_repeat(self):
        with self.assertRaises(Problem): simulate('repeat')
    def test_wrong_uid(self):
        with self.assertRaises(Problem): simulate('uid-mismatch')
    def test_expired(self):
        with self.assertRaises(Problem): simulate('expired')
    def test_unavailable(self):
        with self.assertRaises(Problem): simulate('unavailable')
    def test_cancelled(self):
        with self.assertRaises(Cancelled): simulate('cancelled')
    def test_cancelled_before_first_page(self):
        p=DemoProvider()
        with self.assertRaises(Cancelled): acquire_demo(p,lambda:True)
        self.assertEqual(p.calls,0)
    def test_provider_injected_failure(self):
        class Provider:
            def fetch_page(self,*_):
                raise ValueError("DO_NOT_LEAK_SECRET_OR_URL")
        with self.assertRaises(Problem) as e: acquire_demo(Provider())
        self.assertNotIn("DO_NOT_LEAK",str(e.exception))
    def test_duplicate_conflict(self):
        class Provider(DemoProvider):
            def fetch_page(self,banner,cursor):
                rows=super().fetch_page(banner,cursor)
                if banner=='301' and cursor and rows:
                    rows[0]=dict(rows[0],name='Плохой дубль')
                return rows
        with self.assertRaises(Problem): acquire_demo(Provider())
    def test_no_clobber_on_success(self):
        with tempfile.TemporaryDirectory(prefix='atlas-demo ') as t:
            dst=Path(t)/'original.json';dst.write_text('SENTINEL')
            with self.assertRaises(Problem): save_new(None,dst,serialized(simulate('success')))
            self.assertEqual(dst.read_text(),'SENTINEL')
    def test_bridge_requires_explicit_selection_and_confirmation(self):
        with tempfile.TemporaryDirectory(prefix='atlas trust path ') as t:
            path=Path(t)/'WishAtlas.exe';path.write_bytes(b'NOT_AN_EXECUTABLE_SYNTHETIC')
            runner=Mock()
            confirm=Mock(return_value=False)
            self.assertFalse(launch_external_atlas(path,confirm,runner))
            confirm.assert_called_once_with(str(path))
            runner.assert_not_called()
            consent=Mock(return_value=True)
            self.assertTrue(launch_external_atlas(path,consent,runner))
            runner.assert_called_once_with([str(path)],cwd=str(path.parent),shell=False)
    def test_bridge_invalid_name_no_launch(self):
        with tempfile.TemporaryDirectory(prefix='atlas trust ') as t:
            path=Path(t)/'Other.exe';path.write_bytes(b'FAKE')
            runner=Mock();confirm=Mock(return_value=True)
            with self.assertRaises(Problem): launch_external_atlas(path,confirm,runner)
            runner.assert_not_called();confirm.assert_not_called()
    @unittest.skipUnless(os.name=='nt','Windows UNC gate')
    def test_bridge_unc_rejected_before_file_read(self):
        runner=Mock();confirm=Mock(return_value=True)
        with self.assertRaises(Problem): launch_external_atlas(r'\\SERVER_DO_NOT_CONTACT\FakeShare\WishAtlas.exe',confirm,runner)
        runner.assert_not_called();confirm.assert_not_called()
    def test_bridge_failure_redacted(self):
        with tempfile.TemporaryDirectory(prefix='atlas trust ') as t:
            path=Path(t)/'WishAtlas.exe';path.write_bytes(b'FAKE')
            runner=Mock(side_effect=OSError("NEVER_LEAK"))
            with self.assertRaises(Problem) as e: launch_external_atlas(path,lambda _:True,runner)
            self.assertNotIn('NEVER_LEAK',str(e.exception))

if __name__=='__main__':
    unittest.main(verbosity=2)
