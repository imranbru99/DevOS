"""
Unit tests for DevOS Power & Sleep Settings Manager.
Covers config loading/saving, power source telemetry, screen timeout calculations,
and assistant routing for power & sleep settings.
"""

import os
import sys
import tempfile
import unittest
from unittest import mock

SYS_PATH_POWER = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../components/power"))
SYS_PATH_ASSISTANT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../components/assistant"))
sys.path.insert(0, SYS_PATH_POWER)
sys.path.insert(0, SYS_PATH_ASSISTANT)

import power_settings as ps
from tools import route, Action


class TestPowerSettings(unittest.TestCase):

    def test_wayland_screen_timeout_uses_native_timer_without_changing_lock(self):
        calls = []
        with mock.patch.dict(os.environ, {'XDG_SESSION_TYPE': 'wayland'}), \
             mock.patch.object(ps.shutil, 'which', side_effect=lambda name: '/usr/bin/'+name if name in ('kwriteconfig6', 'qdbus6') else None), \
             mock.patch.object(ps, '_quiet_command', side_effect=lambda command: calls.append(command) or True):
            self.assertTrue(ps.apply_screen_timeout(3600))
        writes = [c for c in calls if '--key' in c]
        self.assertEqual(len(writes), 9)
        self.assertEqual({c[c.index('--group')+1] for c in writes}, {'AC', 'Battery', 'LowBattery'})
        self.assertTrue(all(c[-1]=='3600' for c in writes if c[-2].endswith('Sec')))
        self.assertFalse(any('kscreenlockerrc' in c or c[0]=='xset' for c in calls))
        self.assertTrue(any(c[-1].endswith('.reparseConfiguration') for c in calls))

    def test_sleep_and_screen_never_have_distinct_native_settings(self):
        with mock.patch.object(ps.shutil, 'which', side_effect=lambda name: '/bin/'+name if name=='kwriteconfig6' else None):
            screen = ps.kde_timeout_commands('screen', 0, 0)
            sleep = ps.kde_timeout_commands('sleep', 0, 0)
        self.assertTrue(all(c[-1]=='false' for c in screen if c[-2]=='TurnOffDisplayWhenIdle'))
        self.assertTrue(all(c[-1]=='0' for c in sleep if c[-2]=='AutoSuspendAction'))
        self.assertTrue(all('Display' in c for c in screen))
        self.assertTrue(all('SuspendAndShutdown' in c for c in sleep))

    def test_legacy_sleep_uses_milliseconds_and_keeps_ac_battery_separate(self):
        with mock.patch.object(ps.shutil, 'which', side_effect=lambda name: '/bin/'+name if name=='kwriteconfig5' else None):
            commands = ps.kde_timeout_commands('sleep', 3600, 1800)
        times = [c for c in commands if c[-2]=='idleTime']
        self.assertEqual([c[-1] for c in times], ['3600000', '1800000', '1800000'])
        self.assertTrue(all('powermanagementprofilesrc' in c for c in times))

    def test_failed_native_reload_is_not_reported_as_applied(self):
        with mock.patch.object(ps, 'kde_timeout_commands', return_value=[['writer']]), \
             mock.patch.object(ps, '_quiet_command', return_value=True), \
             mock.patch.object(ps, 'reload_powerdevil', return_value=False):
            self.assertFalse(ps.apply_kde_timeout('screen', 3600, 3600))

    def test_cli_sleep_change_updates_battery_and_real_backend(self):
        cfg = dict(ps.DEFAULT_CONFIG)
        with mock.patch.object(ps, 'load_config', return_value=cfg), \
             mock.patch.object(ps, 'save_config', return_value=True), \
             mock.patch.object(ps, 'apply_sleep_timeout', return_value=True) as apply:
            self.assertEqual(ps.main(['--sleep-timeout', '3600']), 0)
        self.assertEqual(cfg['sleep_timeout_plugged'], 3600)
        self.assertEqual(cfg['sleep_timeout_battery'], 3600)
        apply.assert_called_once_with(cfg)

    def test_wayland_fallback_daemon_never_uses_xwayland_idle_for_suspend(self):
        with mock.patch.dict(os.environ, {'XDG_SESSION_TYPE': 'wayland'}), \
             mock.patch.object(ps, 'get_x11_idle_ms') as idle, \
             mock.patch.object(ps, 'suspend_pc') as suspend, \
             mock.patch.object(ps.time, 'sleep', side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                ps.run_sleep_daemon()
        idle.assert_not_called()
        suspend.assert_not_called()

    @unittest.skipUnless(os.name=='posix', 'KDE Linux integration')
    def test_actual_kconfig_writer_changes_only_power_keys(self):
        import shutil
        from pathlib import Path
        if shutil.which('kwriteconfig6') is None:
            self.skipTest('KDE 6 configuration tool unavailable')
        with tempfile.TemporaryDirectory() as temp, \
             mock.patch.dict(os.environ, {'XDG_CONFIG_HOME': temp, 'XDG_SESSION_TYPE': 'wayland'}), \
             mock.patch.object(ps, 'reload_powerdevil', return_value=True):
            locker = Path(temp)/'kscreenlockerrc'
            locker.write_text('[Daemon]\nAutolock=true\nTimeout=5\n')
            self.assertTrue(ps.apply_screen_timeout(3600))
            self.assertTrue(ps.apply_sleep_timeout({**ps.DEFAULT_CONFIG,'sleep_timeout_plugged':3600}))
            text = (Path(temp)/'powerdevilrc').read_text()
            self.assertIn('[AC][Display]', text)
            self.assertIn('TurnOffDisplayIdleTimeoutSec=3600', text)
            self.assertIn('[AC][SuspendAndShutdown]', text)
            self.assertIn('AutoSuspendIdleTimeoutSec=3600', text)
            self.assertEqual(locker.read_text(), '[Daemon]\nAutolock=true\nTimeout=5\n')

    @unittest.skipUnless(os.name=='posix', 'Linux live installer')
    def test_live_repair_applies_one_hour_and_preserves_lock_configuration(self):
        from pathlib import Path
        if ps.shutil.which('kwriteconfig6') is None:
            self.skipTest('KDE 6 configuration tool unavailable')
        root = Path(__file__).resolve().parents[2]
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            target = base/'power_settings.py'
            target.write_bytes((root/'components/power/power_settings.py').read_bytes())
            binaries = base/'bin'
            binaries.mkdir()
            for name, text in {
                'id': '#!/bin/sh\necho 1000\n',
                'sudo': '#!/bin/sh\nexec "$@"\n',
                'curl': '#!/bin/sh\ncp "$POWER_SOURCE" "$4"\n',
                'qdbus6': '#!/bin/sh\nexit 0\n',
            }.items():
                p = binaries/name
                p.write_text(text)
                p.chmod(0o755)
            locker = base/'kscreenlockerrc'
            locker.write_text('[Daemon]\nAutolock=true\nTimeout=5\n')
            script = (root/'tools/update-power-timeouts.sh').read_text().replace(
                'target=/usr/local/share/devos/components/power/power_settings.py', 'target='+str(target))
            env = dict(os.environ, PATH=str(binaries)+os.pathsep+os.environ['PATH'],
                       POWER_SOURCE=str(root/'components/power/power_settings.py'),
                       XDG_CONFIG_HOME=temp, XDG_SESSION_TYPE='wayland')
            result = ps.subprocess.run(['bash', '-s', '--', 'test-revision', '3600'],
                                       input=script, env=env, capture_output=True, text=True, timeout=20)
            self.assertEqual(result.returncode, 0, result.stderr)
            cfg = ps.load_config(str(base/'devos/power.json'))
            for key in ('screen_timeout_plugged', 'screen_timeout_battery',
                        'sleep_timeout_plugged', 'sleep_timeout_battery'):
                self.assertEqual(cfg[key], 3600)
            text = (base/'powerdevilrc').read_text()
            self.assertIn('TurnOffDisplayIdleTimeoutSec=3600', text)
            self.assertIn('AutoSuspendIdleTimeoutSec=3600', text)
            self.assertEqual(locker.read_text(), '[Daemon]\nAutolock=true\nTimeout=5\n')

    def test_idle_query_preserves_64_bit_display_pointer_and_closes_it(self):
        import ctypes
        display = 0x123456789ABC
        x11 = mock.Mock()
        xss = mock.Mock()
        x11.XOpenDisplay.return_value = display
        x11.XDefaultRootWindow.return_value = 42
        def query(dpy, root, info):
            self.assertEqual(dpy, display)
            ctypes.cast(info, ctypes.POINTER(ps._XScreenSaverInfo)).contents.idle = 12345
            return 1
        xss.XScreenSaverQueryInfo.side_effect = query
        with mock.patch.object(ps.ctypes.cdll, 'LoadLibrary', side_effect=[x11, xss]):
            self.assertEqual(ps.get_x11_idle_ms(), 12345)
        self.assertIs(x11.XOpenDisplay.restype, ctypes.c_void_p)
        self.assertEqual(x11.XDefaultRootWindow.argtypes, [ctypes.c_void_p])
        x11.XCloseDisplay.assert_called_once_with(display)

    def test_failed_idle_query_does_not_report_false_idle_time(self):
        x11, xss = mock.Mock(), mock.Mock()
        x11.XOpenDisplay.return_value = 0x123456789ABC
        xss.XScreenSaverQueryInfo.return_value = 0
        with mock.patch.object(ps.ctypes.cdll, 'LoadLibrary', side_effect=[x11, xss]), \
             mock.patch.object(ps.subprocess, 'run', return_value=mock.Mock(returncode=1)):
            self.assertIsNone(ps.get_x11_idle_ms())
        x11.XCloseDisplay.assert_called_once()

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.cfg_path = os.path.join(self.tmp, "power.json")

    def tearDown(self):
        import shutil
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_default_config(self):
        cfg = ps.load_config(os.path.join(self.tmp, "nonexistent.json"))
        self.assertEqual(cfg["screen_timeout_plugged"], 600)
        self.assertEqual(cfg["screen_timeout_battery"], 300)
        self.assertEqual(cfg["sleep_timeout_plugged"], 1800)
        self.assertEqual(cfg["power_mode"], "balanced")

    def test_save_and_load_config(self):
        custom = {
            "screen_timeout_plugged": 300,
            "sleep_timeout_plugged": 900,
            "power_mode": "performance",
        }
        ok = ps.save_config(custom, self.cfg_path)
        self.assertTrue(ok)
        loaded = ps.load_config(self.cfg_path)
        self.assertEqual(loaded["screen_timeout_plugged"], 300)
        self.assertEqual(loaded["sleep_timeout_plugged"], 900)
        self.assertEqual(loaded["power_mode"], "performance")

    def test_timeout_choices_defined(self):
        self.assertIn(60, ps.TIMEOUT_MAP)
        self.assertIn(300, ps.TIMEOUT_MAP)
        self.assertIn(600, ps.TIMEOUT_MAP)
        self.assertIn(1800, ps.TIMEOUT_MAP)
        self.assertIn(0, ps.TIMEOUT_MAP)
        self.assertEqual(ps.TIMEOUT_MAP[0], "Never")

    def test_power_source_detection(self):
        src = ps.get_power_source()
        self.assertIn("has_battery", src)
        self.assertIn("charging", src)
        self.assertIn("status", src)

    def test_assistant_routes_power_settings(self):
        queries = [
            "open power settings",
            "sleep time setting",
            "screen timeout",
            "turn off screen settings",
            "change sleep time",
        ]
        for q in queries:
            res = route(q)
            self.assertTrue(res.handled, f"Query '{q}' was not handled")
            self.assertEqual(len(res.actions), 1, f"Expected 1 action for '{q}'")
            action = res.actions[0]
            self.assertEqual(action.name, "open_settings")
            self.assertEqual(action.args.get("page"), "devos-power")

    def test_assistant_routes_power_actions(self):
        res_shutdown = route("shut down the pc")
        self.assertTrue(res_shutdown.handled)
        self.assertEqual(res_shutdown.actions[0].name, "power")
        self.assertEqual(res_shutdown.actions[0].args.get("op"), "poweroff")

        res_restart = route("restart this computer")
        self.assertTrue(res_restart.handled)
        self.assertEqual(res_restart.actions[0].name, "power")
        self.assertEqual(res_restart.actions[0].args.get("op"), "reboot")

        res_sleep = route("put computer to sleep")
        self.assertTrue(res_sleep.handled)
        self.assertEqual(res_sleep.actions[0].name, "power")
        self.assertEqual(res_sleep.actions[0].args.get("op"), "suspend")


if __name__ == "__main__":
    unittest.main()
