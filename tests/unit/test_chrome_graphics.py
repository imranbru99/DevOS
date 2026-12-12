"""Reversible graphics selection and boot persistence, without starting Chrome."""
import importlib.util
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('chrome_graphics', ROOT/'components/browser/chrome_graphics.py')
graphics = importlib.util.module_from_spec(spec)
spec.loader.exec_module(graphics)


class ChromeGraphicsTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.policy = self.root/graphics.POLICY
        self.policy.parent.mkdir(parents=True)
        self.original = {'HardwareAccelerationModeEnabled': True, 'TotalMemoryLimitMb': 20704,
                         'BackgroundModeEnabled': False, 'CustomAdminPolicy': 'preserve'}
        self.policy.write_text(json.dumps(self.original))

    def test_software_and_undo_change_only_graphics_choice(self):
        graphics.set_mode(self.root, 'software')
        self.assertEqual(json.loads(self.policy.read_text()), {**self.original, 'HardwareAccelerationModeEnabled': False})
        self.assertEqual((self.root/graphics.MODE).read_text(), 'software\n')
        graphics.set_mode(self.root, 'hardware')
        self.assertEqual(json.loads(self.policy.read_text()), self.original)
        self.assertEqual((self.root/graphics.MODE).read_text(), 'hardware\n')

    def test_invalid_policy_is_rejected_before_settings_are_written(self):
        self.policy.write_text('[]')
        with self.assertRaises(ValueError):
            graphics.set_mode(self.root, 'software')
        self.assertFalse((self.root/graphics.MODE).exists())

    def test_failed_setting_write_restores_policy(self):
        original = self.policy.read_bytes()
        real = graphics.atomic_write
        count = 0
        def fail_second(path, data):
            nonlocal count
            count += 1
            if count == 2:
                raise OSError('simulated disk error')
            real(path, data)
        with patch.object(graphics, 'atomic_write', side_effect=fail_second), self.assertRaises(OSError):
            graphics.set_mode(self.root, 'software')
        self.assertEqual(self.policy.read_bytes(), original)
        self.assertFalse((self.root/graphics.MODE).exists())

    def test_boot_tuning_preserves_chrome_choice_without_changing_other_browsers(self):
        graphics.set_mode(self.root, 'software')
        memory = self.root/'meminfo'
        memory.write_text('MemTotal: 32617932 kB\n')
        script = (ROOT/'build/includes.chroot/usr/local/sbin/devos-chrome-tune').read_text()
        script = script.replace('/etc/', str(self.root/'etc')+'/').replace('/proc/meminfo', str(memory))
        subprocess.run(['bash'], input=script, text=True, check=True)
        self.assertFalse(json.loads(self.policy.read_text())['HardwareAccelerationModeEnabled'])
        other = self.root/'etc/chromium/policies/managed/devos-performance.json'
        self.assertTrue(json.loads(other.read_text())['HardwareAccelerationModeEnabled'])
        self.assertTrue(json.loads(self.policy.read_text())['HighEfficiencyModeEnabled'])

    def test_boot_tuning_reserves_desktop_memory_and_preserves_cloud_pc_tabs(self):
        memory = self.root/'meminfo'
        memory.write_text('MemTotal: 32617932 kB\n')
        script = (ROOT/'build/includes.chroot/usr/local/sbin/devos-chrome-tune').read_text()
        script = script.replace('/etc/', str(self.root/'etc')+'/').replace('/proc/meminfo', str(memory))
        subprocess.run(['bash'], input=script, text=True, check=True)
        policy = json.loads(self.policy.read_text())
        self.assertEqual(policy['TotalMemoryLimitMb'], 3072)
        self.assertIn('windows.cloud.microsoft', policy['TabDiscardingExceptions'])
        self.assertIn('login.microsoftonline.com', policy['TabDiscardingExceptions'])
        for browser in ('chromium', 'chromium-browser', 'brave'):
            other = self.root/f'etc/{browser}/policies/managed/devos-performance.json'
            self.assertEqual(json.loads(other.read_text())['TotalMemoryLimitMb'], 3072)

    def test_low_memory_boot_retains_minimum_chrome_budget(self):
        memory = self.root/'meminfo'
        memory.write_text('MemTotal: 3145728 kB\n')
        script = (ROOT/'build/includes.chroot/usr/local/sbin/devos-chrome-tune').read_text()
        script = script.replace('/etc/', str(self.root/'etc')+'/').replace('/proc/meminfo', str(memory))
        subprocess.run(['bash'], input=script, text=True, check=True)
        self.assertEqual(json.loads(self.policy.read_text())['TotalMemoryLimitMb'], 1075)

    def test_shell_syntax(self):
        for path in ['tools/update-chrome-graphics.sh', 'build/includes.chroot/usr/local/bin/devos-chrome-graphics',
                     'build/includes.chroot/usr/local/sbin/devos-chrome-tune']:
            subprocess.run(['bash', '-n', str(ROOT/path)], check=True)


if __name__ == '__main__':
    unittest.main()
