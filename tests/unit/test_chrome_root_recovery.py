import importlib.util
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location('recovery', Path(__file__).resolve().parents[2]/'tools/recover-chrome-data-root.py')
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


class RecoveryTests(unittest.TestCase):
    def test_cli_test_propagates_crash_and_normal_exit_status(self):
        for chrome_code, expected in ((-11, 139), (1, 1), (0, 0)):
            with self.subTest(chrome_code=chrome_code), tempfile.TemporaryDirectory() as folder:
                root, manifest = self.setup_data(folder)
                manifest = Path(folder)/'state/devos/chrome-root-recovery.json'
                m.prepare(root, manifest)
                results = [subprocess.CompletedProcess(['pgrep'], 1),
                           subprocess.CompletedProcess(['chrome'], chrome_code)]
                with patch.dict(os.environ, {'XDG_STATE_HOME': str(Path(folder)/'state')}), \
                        patch('sys.argv', ['recover-chrome-data-root.py', 'test']), \
                        patch.object(m.os, 'geteuid', return_value=1000), \
                        patch.object(m.subprocess, 'run', side_effect=results), \
                        patch('builtins.print'):
                    self.assertEqual(m.main(), expected)

    def setup_data(self, folder):
        root = Path(folder)/'google-chrome'
        root.mkdir()
        (root/'Local State').write_text(json.dumps({'profile': {'info_cache': {'Default': {}, 'Profile 1': {}}}}))
        for key in ('Default', 'Profile 1'):
            (root/key/'GPUCache').mkdir(parents=True)
            (root/key/'GPUCache/item').write_text('cache')
            (root/key/'Bookmarks').write_text(key)
            (root/key/'Preferences').write_text('{}')
        (root/'shared-model').write_text('suspect shared state')
        return root, Path(folder)/'plan.json'

    def test_all_profiles_preserved_and_shared_data_excluded(self):
        with tempfile.TemporaryDirectory() as folder:
            root, manifest = self.setup_data(folder)
            info = m.prepare(root, manifest)
            candidate = Path(info['candidate'])
            for key in ('Default', 'Profile 1'):
                self.assertEqual((candidate/key/'Bookmarks').read_text(), key)
                self.assertTrue((candidate/key/'Preferences').exists())
                self.assertFalse((candidate/key/'GPUCache').exists())
            self.assertFalse((candidate/'shared-model').exists())
            self.assertTrue((root/'shared-model').exists())

    def test_activation_and_rollback_keep_both_data_sets(self):
        with tempfile.TemporaryDirectory() as folder:
            root, manifest = self.setup_data(folder)
            m.prepare(root, manifest)
            info = m.activate(manifest)
            self.assertTrue((Path(info['backup'])/'shared-model').exists())
            self.assertFalse((root/'shared-model').exists())
            info = m.rollback(manifest)
            self.assertTrue((root/'shared-model').exists())
            self.assertTrue((Path(info['retained'])/'Default/Bookmarks').exists())

    def test_failed_activation_restores_original(self):
        with tempfile.TemporaryDirectory() as folder:
            root, manifest = self.setup_data(folder)
            info = m.prepare(root, manifest)
            original = Path.rename
            def rename(path, target):
                if path == Path(info['candidate']): raise OSError('simulated failure')
                return original(path, target)
            with patch.object(Path, 'rename', rename):
                with self.assertRaises(OSError): m.activate(manifest)
            self.assertTrue((root/'shared-model').exists())
            self.assertTrue(Path(info['candidate']).is_dir())

    def test_new_recovery_preserves_rolled_back_plan(self):
        with tempfile.TemporaryDirectory() as folder:
            root, manifest = self.setup_data(folder)
            m.prepare(root, manifest)
            m.activate(manifest)
            previous = m.rollback(manifest)
            current = m.prepare(root, manifest)
            history = list(manifest.with_name(manifest.stem+'-history').glob('*.json'))
            self.assertEqual(len(history), 1)
            self.assertEqual(json.loads(history[0].read_text()), previous)
            self.assertTrue(Path(previous['retained']).is_dir())
            self.assertNotEqual(current['candidate'], previous['candidate'])
            self.assertEqual(json.loads(manifest.read_text()), current)

    def test_profile_traversal_is_rejected_before_copy(self):
        with tempfile.TemporaryDirectory() as folder:
            root, manifest = self.setup_data(folder)
            (root/'Local State').write_text(json.dumps({'profile': {'info_cache': {'../outside': {}}}}))
            with self.assertRaises(ValueError): m.prepare(root, manifest)
            self.assertFalse(manifest.exists())


if __name__ == '__main__': unittest.main()
