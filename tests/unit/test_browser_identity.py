import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('browser_identity', ROOT/'components/browser/identity.py')
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
UA = 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/158.0.8127.88 Safari/537.36'


class BrowserIdentityTests(unittest.TestCase):
    def test_preserves_real_engine_version_and_default(self):
        self.assertEqual(m.user_agent(UA, 'default'), UA)
        for mode, platform in [('windows', 'Windows NT 10.0; Win64; x64'), ('macos', 'Macintosh; Intel Mac OS X 10_15_7')]:
            changed = m.user_agent(UA, mode)
            self.assertIn(platform, changed)
            self.assertIn('Chrome/158.0.8127.88', changed)
            self.assertIn('(KHTML, like Gecko)', changed)
            self.assertNotIn('Linux', changed)

    def test_user_override_and_invalid_config_fallback(self):
        with tempfile.TemporaryDirectory() as folder:
            user, system = Path(folder)/'user.json', Path(folder)/'system.json'
            m.save_mode('windows', system, system=True)
            self.assertEqual(m.load_mode([user, system]), 'windows')
            m.save_mode('default', user)
            self.assertEqual(m.load_mode([user, system]), 'default')
            user.write_text('broken')
            self.assertEqual(m.load_mode([user, system]), 'windows')
            user.write_text(json.dumps({'mode': '--no-sandbox'}))
            self.assertEqual(m.load_mode([user]), 'default')
            user.write_text(json.dumps({'mode': ['windows']}))
            self.assertEqual(m.load_mode([user]), 'default')
            with self.assertRaises(ValueError): m.save_mode('--no-sandbox', user)

    def test_chrome_flags_use_actual_version_and_fail_without_guessing(self):
        self.assertEqual(m.chrome_flags('default'), [])
        flags = m.chrome_flags('windows', '158.0.8127.88')
        self.assertEqual(len(flags), 1)
        self.assertTrue(flags[0].startswith('--user-agent=Mozilla'))
        self.assertIn('Chrome/158.0.0.0', flags[0])
        self.assertEqual(m.chrome_flags('windows', 'bad --flag'), [])
        with patch.object(m.subprocess, 'run', side_effect=OSError()):
            self.assertEqual(m.chrome_flags('windows'), [])

    def test_supported_qt_client_hints(self):
        profile = Mock()
        profile.httpUserAgent.return_value = UA
        result = m.apply_profile(profile, 'windows')
        self.assertEqual(result['client_hints'], 'configured')
        profile.clientHints().setPlatform.assert_called_once_with('Windows')
        self.assertIn('Windows', profile.setHttpUserAgent.call_args.args[0])

    def test_older_qt_and_native_default_are_explicit(self):
        class Profile:
            def httpUserAgent(self): return UA
            def setHttpUserAgent(self, agent): self.agent = agent
        profile = Profile()
        self.assertIn('unsupported', m.apply_profile(profile, 'macos')['client_hints'])
        self.assertIn('Macintosh', profile.agent)
        untouched = Mock()
        m.apply_profile(untouched, 'default')
        untouched.setHttpUserAgent.assert_not_called()

    def test_installer_selection_is_preserved_before_application(self):
        settings = (ROOT/'build/includes.chroot/etc/calamares/settings.conf').read_text()
        steps = settings.split('  - exec:', 1)[1]
        self.assertLess(steps.index('- devospreserve'), steps.index('- shellprocess@browseridentity-apply'))
        self.assertLess(steps.index('- shellprocess@browseridentity-apply'), steps.index('- shellprocess@features-shell'))
        self.assertIn('packagechooser_browseridentity', (ROOT/'build/includes.chroot/usr/lib/x86_64-linux-gnu/calamares/modules/devospreserve/main.py').read_text())
        self.assertIn('packagechooserq@browseridentity', settings)


if __name__ == '__main__': unittest.main()
