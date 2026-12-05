import runpy
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[2]
CODE = runpy.run_path(str(ROOT / 'components/cloudpc/workspace.py'))
rdp_address = CODE['rdp_address']
connection_input = CODE['connection_input']


class CloudWorkspaceTests(unittest.TestCase):
    def test_accepts_dns_ipv4_and_ipv6(self):
        self.assertEqual(rdp_address('desktop.example.org', 3389), 'desktop.example.org:3389')
        self.assertEqual(rdp_address('192.0.2.9', 443), '192.0.2.9:443')
        self.assertEqual(rdp_address('[2001:db8::1]', 3389), '[2001:db8::1]:3389')

    def test_refuses_url_and_pipe_injection(self):
        for host in ('', 'https://example.org/', 'example.org:3389', '/cert:ignore',
                     'example.org\n/cert:ignore', 'fe80::1%eth0\n/cert:ignore'):
            with self.subTest(host=host), self.assertRaises(ValueError):
                rdp_address(host, 3389)
        for username, password in [('user\n/x', 'p'), ('user', 'pass\r\n/cert:ignore'), ('user', 'p\0')]:
            with self.subTest(username=username), self.assertRaises(ValueError):
                connection_input('example.org', 3389, username, password)

    def test_defaults_keep_certificate_checks_and_device_sharing_off(self):
        args = connection_input('example.org', 3389, 'user', 'test password').splitlines()
        for option in (b'/cert:deny', b'/sec:nla', b'/sound', b'/p:test password', b'-clipboard'):
            self.assertIn(option, args)
        self.assertNotIn(b'/microphone', args)

    def test_microphone_and_text_clipboard_can_be_used_together(self):
        args = connection_input('example.org', 3389, 'user', 'p',
                                microphone=True, clipboard=True).splitlines()
        self.assertIn(b'/microphone', args)
        self.assertIn(b'/clipboard:direction-to:all,files-to:off', args)
        self.assertNotIn(b'-clipboard', args)


if __name__ == '__main__':
    unittest.main()
