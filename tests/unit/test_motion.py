import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch
import configparser

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('motion', ROOT/'components/settings/motion.py')
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


class MotionTests(unittest.TestCase):
    def test_config_without_final_newline_preserves_existing_key(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/'kwinrc'
            original = '[Plugins]\nblurEnabled=false'
            path.write_text(original)
            m.apply_mode('subtle', folder, notify=False)
            config = configparser.ConfigParser()
            config.read(path)
            self.assertEqual(config['Plugins']['blurEnabled'], 'false')
            self.assertEqual(config['Plugins']['scaleEnabled'], 'true')
            self.assertEqual(path.with_name('kwinrc.before-devos-motion').read_text(), original)

    def test_profiles_preserve_unrelated_desktop_settings_and_backup(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/'kwinrc'
            original = '# preserve\n[Compositing]\nEnabled=false\n[Plugins]\nblurEnabled=false\n[Windows]\nBorderlessMaximizedWindows=false\n'
            path.write_text(original)
            for mode, factor in [('smooth', '1.0'), ('subtle', '0.6'), ('off', '0')]:
                result = m.apply_mode(mode, folder, notify=False)
                config = configparser.ConfigParser()
                config.read(path)
                self.assertEqual(config['KDE']['AnimationDurationFactor'], factor)
                self.assertEqual(config['Plugins']['scaleEnabled'], 'false' if mode == 'off' else 'true')
                self.assertEqual(config['Compositing']['Enabled'], 'false')
                self.assertEqual(config['Plugins']['blurEnabled'], 'false')
                self.assertEqual(config['Windows']['BorderlessMaximizedWindows'], 'false')
                self.assertEqual(m.selected_mode(folder), mode)
                self.assertFalse(result['reconfigured'])
            self.assertEqual(path.with_name('kwinrc.before-devos-motion').read_text(), original)

    def test_live_update_only_requests_reconfigure(self):
        with patch.object(m.shutil, 'which', return_value='/bin/qdbus6'), \
             patch.object(m.subprocess, 'run', return_value=Mock(returncode=0)) as run:
            self.assertTrue(m.notify_compositor())
            self.assertEqual(run.call_args.args[0], ['/bin/qdbus6', 'org.kde.KWin', '/KWin', 'org.kde.KWin.reconfigure'])

    def test_invalid_choice_and_missing_compositor(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaises(ValueError): m.apply_mode('fire', folder)
            self.assertFalse((Path(folder)/'kwinrc').exists())
            with patch.object(m.shutil, 'which', return_value=None):
                result = m.apply_mode('subtle', folder)
            self.assertIn('next sign-in', result['message'])

    def test_failed_atomic_save_leaves_original(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/'kwinrc'
            path.write_text('[Windows]\nFocusPolicy=ClickToFocus\n')
            with patch.object(m.os, 'replace', side_effect=OSError('disk full')):
                with self.assertRaises(OSError): m.apply_mode('smooth', folder, notify=False)
            self.assertEqual(path.read_text(), '[Windows]\nFocusPolicy=ClickToFocus\n')


if __name__ == '__main__': unittest.main()
