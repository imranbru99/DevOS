import importlib.machinery
import importlib.util
from pathlib import Path
import subprocess
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[2]
HELPER = ROOT / 'build/includes.chroot/usr/local/bin/devos-desktop-health'
loader = importlib.machinery.SourceFileLoader('desktop_health', str(HELPER))
spec = importlib.util.spec_from_loader(loader.name, loader)
health = importlib.util.module_from_spec(spec)
loader.exec_module(health)


def result(stdout):
    return subprocess.CompletedProcess([], 0, stdout)


class DesktopHealthTests(unittest.TestCase):
    def test_dpkg_output_flags_damage_even_when_exit_status_is_zero(self):
        with patch.object(health, 'run', side_effect=[
            result('amd64\n'), result('install ok installed\t6.10.2-1\n'), result(''),
            result('install ok installed\t6.10.2-1\n'), result('??5??????   /usr/lib/libQt6Gui.so.6\n'),
        ]):
            self.assertEqual(health.verify_qt(), ('amd64', {'libqt6gui6:amd64': '6.10.2-1'}))

    def test_repair_keeps_installed_version_and_requires_apt_confirmation(self):
        with (patch.object(health.os, 'geteuid', return_value=0, create=True),
              patch.object(health, 'run', side_effect=[result(''), result('Inst libqt6gui6 [6.10.2-1] (6.10.2-1)\n')]),
              patch('builtins.input', return_value='y'),
              patch.object(health.subprocess, 'run') as apt):
            health.repair_qt('amd64', {'libqt6gui6:amd64': '6.10.2-1'})
        invoked = apt.call_args.args[0]
        self.assertIn('--no-remove', invoked)
        self.assertIn('libqt6gui6:amd64=6.10.2-1', invoked)
        self.assertNotIn('-y', invoked)

    def test_repair_can_be_declined_before_apt_changes_any_package(self):
        with (patch.object(health.os, 'geteuid', return_value=0, create=True),
              patch.object(health, 'run', side_effect=[result(''), result('Inst libqt6gui6\n')]),
              patch('builtins.input', return_value=''),
              patch.object(health.subprocess, 'run') as apt,
              self.assertRaisesRegex(ValueError, 'repair canceled')):
            health.repair_qt('amd64', {'libqt6gui6:amd64': '6.10.2-1'})
        apt.assert_not_called()

    def test_fatal_dpkg_error_cannot_trigger_a_reinstall(self):
        with (patch.object(health, 'run', side_effect=[
            result('amd64\n'), result('install ok installed\t6.10.2-1\n'),
            subprocess.CompletedProcess(['dpkg', '--verify'], 2, 'dpkg database unavailable'),
        ]), self.assertRaises(subprocess.CalledProcessError)):
            health.verify_qt()

    def test_repair_refuses_unrelated_native_or_foreign_arch_changes(self):
        for proposed in ('Inst kwin-wayland', 'Inst libqt6gui6:i386', 'Remv libqt6gui6'):
            with (self.subTest(proposed=proposed),
                  patch.object(health.os, 'geteuid', return_value=0, create=True),
                  patch.object(health, 'run', side_effect=[result(''), result(proposed + '\n')]),
                  patch.object(health.subprocess, 'run') as apt,
                  self.assertRaisesRegex(ValueError, 'unrelated operation')):
                health.repair_qt('amd64', {'libqt6gui6:amd64': '6.10.2-1'})
                apt.assert_not_called()

    def test_loader_uses_an_isolated_offscreen_environment(self):
        with patch.object(health, 'run', return_value=result('konsole 26.04\n')) as run:
            self.assertEqual(health.verify_loader(), 'konsole 26.04')
        env = run.call_args.kwargs['env']
        self.assertEqual(env['QT_QPA_PLATFORM'], 'offscreen')
        self.assertEqual(env['LD_BIND_NOW'], '1')
        self.assertNotIn('LD_PRELOAD', env)


if __name__ == '__main__':
    unittest.main()
