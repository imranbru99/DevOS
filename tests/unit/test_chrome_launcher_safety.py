"""Exercise the launch prelude against locks without starting Chrome."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]


@unittest.skipUnless(os.name == 'posix' and shutil.which('bash'), 'Linux launcher')
class ChromeLauncherSafetyTests(unittest.TestCase):
    def launcher_args(self, free_kb, *args):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            source = ROOT / 'build/includes.chroot/usr/local/lib/devos/chrome-app-windows'
            wrapper = base / source.name
            shutil.copyfile(source, wrapper)
            real = base / 'google-chrome.devos-real'
            real.write_text('#!/bin/sh\nprintf "%s\\n" "$@"\n')
            real.chmod(0o755)
            df = base / 'df'
            df.write_text(f'#!/bin/sh\necho header\necho "shm 1000000 0 {free_kb}"\n')
            df.chmod(0o755)
            env = dict(os.environ, PATH=str(base) + os.pathsep + os.environ['PATH'])
            result = subprocess.run(['bash', str(wrapper), *args], capture_output=True,
                                    text=True, env=env, check=True, timeout=10)
            return result.stdout.splitlines()

    def test_diverted_launcher_leaves_renderer_allocation_to_chrome(self):
        args = self.launcher_args(500000, '--profile-directory=Profile 2', 'https://example.com/')
        self.assertNotIn('--process-per-site', args)
        self.assertFalse(any(arg.startswith('--renderer-process-limit') for arg in args))
        self.assertNotIn('--no-sandbox', args)
        self.assertIn('--ozone-platform=x11', args)
        self.assertIn('--profile-directory=Profile 2', args)
        self.assertIn('--enable-features=PwaNavigationCapturing:aux_context_keep_same_container/true', args)

    def test_explicit_switches_are_preserved_and_shared_memory_override_is_not_duplicated(self):
        args = self.launcher_args(200, '--ozone-platform=wayland', '--renderer-process-limit=23',
                                  '--disable-dev-shm-usage', '--enable-features=CallerFeature')
        self.assertIn('--renderer-process-limit=23', args)
        self.assertIn('--ozone-platform=wayland', args)
        self.assertNotIn('--ozone-platform=x11', args)
        self.assertEqual(args.count('--disable-dev-shm-usage'), 1)
        self.assertTrue(args[0].endswith(',CallerFeature'))

    def test_wrapper_preserves_positionals_after_end_of_switches(self):
        args = self.launcher_args(200, '--', '--ozone-platform=wayland', 'https://example.com/')
        self.assertIn('--ozone-platform=x11', args[:args.index('--')])
        self.assertEqual(args[args.index('--') + 1:], ['--ozone-platform=wayland', 'https://example.com/'])
        self.assertEqual(args.count('--disable-dev-shm-usage'), 1)

    def test_windows_app_navigation_feature_is_passed_once(self):
        args = self.launcher_args(500000, '--enable-features=PwaNavigationCapturing:aux_context_keep_same_container/true,KeyboardLock')
        self.assertIn('--enable-features=PwaNavigationCapturing:aux_context_keep_same_container/true,KeyboardLock', args)
        self.assertEqual(sum(arg.count('PwaNavigationCapturing') for arg in args), 1)

    def test_existing_locks_are_owned_by_chrome(self):
        source = (ROOT/'build/includes.chroot/usr/local/bin/devos-browser').read_text()
        prelude = source.split('# Isolate Chromium', 1)[0]
        for state, pid in [('D', os.getpid()), ('Z', os.getpid()), ('S', 2147483647)]:
            with self.subTest(state=state), tempfile.TemporaryDirectory() as temp:
                base = Path(temp)
                config = base/'google-chrome'
                config.mkdir()
                lock = config/'SingletonLock'
                lock.symlink_to(f'other-host-{pid}')
                for name in ['SingletonCookie', 'SingletonSocket']:
                    (config/name).write_text('owned by browser')
                marker = base/'mutations'
                fake = base/'chrome'
                fake.write_text('#!/bin/sh\nexit 0\n')
                fake.chmod(0o755)
                prelude_fixture = prelude.replace('/usr/bin/google-chrome-stable', str(fake))
                # Intercept destructive builtins/commands so regression cannot kill
                # the test runner; awk simulates a blocked/zombie status read.
                guards = f'''\nkill() {{ echo kill >> "$MARKER"; }}
pkill() {{ echo pkill >> "$MARKER"; }}
rm() {{ echo rm >> "$MARKER"; }}
awk() {{ echo {state}; }}
'''
                script = prelude_fixture.replace('set -u', 'set -u'+guards, 1)
                env = dict(os.environ, XDG_CONFIG_HOME=temp, MARKER=str(marker))
                result = subprocess.run(['bash', '-c', script], env=env, capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertFalse(marker.exists(), 'launch must not kill processes or remove locks')
                self.assertEqual(os.readlink(lock), f'other-host-{pid}')
                self.assertEqual((config/'SingletonCookie').read_text(), 'owned by browser')
                self.assertEqual((config/'SingletonSocket').read_text(), 'owned by browser')

    def test_shell_syntax(self):
        for name in ['build/includes.chroot/usr/local/bin/devos-browser',
                     'tools/collect-chrome-crash-report.sh', 'tools/update-chrome-stability.sh',
                     'build/includes.chroot/usr/local/lib/devos/chrome-app-windows']:
            result = subprocess.run(['bash', '-n', str(ROOT/name)], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)

    def test_exit_notification_keeps_private_failure_evidence(self):
        source = (ROOT/'build/includes.chroot/usr/local/bin/devos-browser').read_text()
        launch = source[source.index('# Keep failure evidence:'):]
        for code in (0, 139):
            with self.subTest(code=code), tempfile.TemporaryDirectory() as temp:
                base = Path(temp)
                fake = base/'chrome'
                fake.write_text(f'#!/bin/sh\necho "test diagnostic" >&2\nexit {code}\n')
                fake.chmod(0o755)
                prefix = 'set -u\nchrome="$FAKE_CHROME"\nargs=()\ntell() { echo "$1" >&2; }\n'
                env = dict(os.environ, HOME=temp, XDG_STATE_HOME=str(base/'state'), FAKE_CHROME=str(fake))
                result = subprocess.run(['bash', '-c', prefix+launch], env=env,
                                        capture_output=True, text=True, timeout=10)
                self.assertEqual(result.returncode, code)
                logs = list((base/'state/devos').glob('chrome-launch-*.log'))
                if code:
                    self.assertEqual(len(logs), 1)
                    self.assertEqual(logs[0].stat().st_mode & 0o777, 0o600)
                    self.assertIn('test diagnostic', logs[0].read_text())
                    self.assertIn('exited with code 139', result.stderr)
                    self.assertIn(str(logs[0]), result.stderr)
                    self.assertNotIn('did not open', result.stderr)
                else:
                    self.assertEqual(logs, [])
                    self.assertEqual(result.stderr, '')

    def test_report_survives_missing_diagnostics_and_stays_private(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            bin_dir = base/'bin'
            bin_dir.mkdir()
            # Restricted machines may deny sudo/journal access or lack tools.
            for name in ['sudo', 'google-chrome', 'dpkg-query', 'lscpu', 'lspci',
                         'journalctl', 'coredumpctl', 'systemctl', 'timedatectl']:
                p = bin_dir/name
                p.write_text('#!/bin/sh\necho unavailable >&2\nexit 1\n')
                p.chmod(0o755)
            p = bin_dir/'id'
            p.write_text('#!/bin/sh\necho 1000\n')
            p.chmod(0o755)
            env = dict(os.environ, HOME=temp, XDG_CONFIG_HOME=temp,
                       PATH=str(bin_dir)+os.pathsep+os.environ['PATH'])
            result = subprocess.run(['bash', str(ROOT/'tools/collect-chrome-crash-report.sh'),
                                     '2026-11-29 14:00:00', '2026-11-29 14:30:00'],
                                    env=env, capture_output=True, text=True, timeout=30)
            self.assertEqual(result.returncode, 0, result.stderr)
            reports = list(base.glob('devos-chrome-crash-*.txt'))
            self.assertEqual(len(reports), 1)
            self.assertEqual(reports[0].stat().st_mode & 0o777, 0o600)
            report = reports[0].read_text()
            self.assertIn('2026-11-29 14:00:00', report)
            self.assertIn('unavailable or failed', report)
            self.assertIn('Chrome crash file metadata', report)
            self.assertIn('Allowlisted launch switches', report)
            self.assertIn('Browsers were left open', result.stdout)


if __name__ == '__main__':
    unittest.main()
