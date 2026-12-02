import importlib.util
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('live_environment', ROOT/'build/includes.chroot/usr/local/share/devos/live_environment.py')
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


class LiveEnvironmentTests(unittest.TestCase):
    def test_real_live_roots(self):
        for filesystem in ('overlay', 'aufs', 'tmpfs', 'squashfs'):
            self.assertTrue(m.is_live('quiet boot=casper splash', filesystem))
        self.assertTrue(m.is_live('boot=live quiet', 'overlay'))

    def test_installed_roots_never_enter_automatic_setup(self):
        for filesystem in ('btrfs', 'ext4', 'xfs', 'zfs'):
            self.assertFalse(m.is_live('quiet', filesystem))
            self.assertFalse(m.is_live('boot=casper quiet', filesystem))
        self.assertFalse(m.is_live('quiet', 'overlay'))
        self.assertFalse(m.is_live('test=boot=casper', 'overlay'))

    def test_guards_precede_live_session_mutations(self):
        path = ROOT/'build/includes.chroot/usr/local/bin/devos-live-session'
        source = path.read_text()
        self.assertLess(source.index('live_environment.py'), source.index('killall'))
        path = ROOT/'build/includes.chroot/usr/local/sbin/devos-force-installer-session'
        source = path.read_text()
        self.assertLess(source.index('live_environment.py'), source.index('mkdir'))


if __name__ == '__main__': unittest.main()
