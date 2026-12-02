import importlib.util
import ast
import json
import os
import re
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('desktop_branding', ROOT/'components/desktop/branding.py')
b = importlib.util.module_from_spec(spec)
spec.loader.exec_module(b)


class DesktopBrandingTests(unittest.TestCase):
    def test_visible_metadata_changes_preserve_exec_ids_and_credits(self):
        script = (ROOT/'build/includes.chroot/usr/local/sbin/devos-debrand-desktop').read_text()
        code = script.split('# Every settings page, menu entry and theme name.', 1)[1]
        code = code.split("python3 - << 'PY'\n", 1)[1].split('\nPY\n', 1)[0]
        tree = ast.parse(code)
        nodes = [node for node in tree.body if isinstance(node, ast.FunctionDef)
                 or isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id in {'APP_BRAND', 'VISIBLE', 'JSON_KEYS', 'DESKTOP_SUFFIXES'} for t in node.targets)]
        env = {'os': os, 're': re, 'json': json}
        exec(compile(ast.Module(body=nodes, type_ignores=[]), '<branding functions>', 'exec'), env)
        with tempfile.TemporaryDirectory() as folder:
            desktop = Path(folder)/'settings.desktop'
            desktop.write_text('[Desktop Entry]\nName=Plasma Search\nExec=kcmshell6 kcm_plasmasearch\nOnlyShowIn=KDE;\n')
            env['brand_desktop'](str(desktop))
            self.assertIn('Name=Desktop Search', desktop.read_text())
            self.assertIn('Exec=kcmshell6 kcm_plasmasearch', desktop.read_text())
            self.assertIn('OnlyShowIn=KDE;', desktop.read_text())
            metadata = Path(folder)/'metadata.json'
            metadata.write_text(json.dumps({'KPlugin': {'Name': 'Plasma Style', 'Id': 'org.kde.plasma', 'Authors': [{'Name': 'KDE Team'}]}}))
            env['brand_json'](str(metadata))
            result = json.loads(metadata.read_text())['KPlugin']
            self.assertEqual(result['Name'], 'Desktop Style')
            self.assertEqual(result['Id'], 'org.kde.plasma')
            self.assertEqual(result['Authors'][0]['Name'], 'KDE Team')

    def test_policy_preserves_other_modules_and_is_idempotent(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/'kded5rc'
            path.write_text('# keep\n[Module-networkmanagement]\nautoload=true\n'
                            '[Module-donationmessage]\nautoload=true\nOther=value\n')
            self.assertTrue(b.disable_donation(folder))
            text = path.read_text()
            self.assertIn('[Module-networkmanagement]\nautoload=true', text)
            self.assertIn('[Module-donationmessage]\nautoload=false\nOther=value', text)
            self.assertFalse(b.disable_donation(folder))

    def test_empty_and_missing_newline_config(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/'kded5rc'
            b.disable_donation(folder)
            self.assertIn('autoload=false', path.read_text())
            path.write_text('[Module-donationmessage]')
            b.disable_donation(folder)
            self.assertEqual(path.read_text(), '[Module-donationmessage]\nautoload=false\n')

    def test_system_default_is_readable_and_user_state_is_private(self):
        with tempfile.TemporaryDirectory() as folder:
            b.disable_donation(Path(folder)/'system', mode=0o644)
            b.disable_donation(Path(folder)/'user')
            self.assertEqual((Path(folder)/'system/kded5rc').stat().st_mode & 0o777, 0o644)
            self.assertEqual((Path(folder)/'user/kded5rc').stat().st_mode & 0o777, 0o600)

    def test_failed_save_preserves_existing_file(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/'kded5rc'
            path.write_text('[Other]\nvalue=keep\n')
            with patch.object(b.os, 'replace', side_effect=OSError('disk full')):
                with self.assertRaises(OSError): b.disable_donation(folder)
            self.assertEqual(path.read_text(), '[Other]\nvalue=keep\n')
            self.assertEqual(len(list(Path(folder).iterdir())), 1)

    def test_unload_targets_only_donation_module(self):
        with patch.object(b.shutil, 'which', return_value='/bin/qdbus6'), \
             patch.object(b.subprocess, 'run') as run:
            b.unload_donation()
            self.assertEqual(run.call_args.args[0], ['/bin/qdbus6', 'org.kde.kded6', '/kded',
                                                     'org.kde.kded6.unloadModule', 'donationmessage'])

    def test_audit_reports_labels_not_service_ids_and_does_not_modify(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/'usr/share/applications/test.desktop'
            path.parent.mkdir(parents=True)
            text = '[Desktop Entry]\nName=Plasma Search\nExec=plasmashell\nOnlyShowIn=KDE;\nComment=Copyright KDE authors\n'
            path.write_text(text)
            rows = b.audit(Path(folder))
            self.assertEqual(len(rows), 2)
            self.assertEqual(rows[0]['classification'], 'review')
            self.assertEqual(rows[1]['classification'], 'upstream-credit-or-link')
            self.assertEqual(path.read_text(), text)

    def test_system_default_disables_donation_without_muting_notifications(self):
        policy = (ROOT/'build/includes.chroot/etc/xdg/kded5rc').read_text()
        self.assertIn('[Module-donationmessage]\nautoload=false', policy)
        self.assertIn('[Module-kwallet]\nautoload=false', policy)
        self.assertNotIn('Notifications', policy)


if __name__ == '__main__': unittest.main()
