"""Cached rootfs gate detects damaged native executables without rewriting files."""
import hashlib
import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location('package_integrity', Path(__file__).resolve().parents[2] / 'build/verify-package-binaries.py')
checker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checker)


class BinaryIntegrityTests(unittest.TestCase):
    def test_missing_or_non_elf_qt_library_fails_verification(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            info = root / 'var/lib/dpkg/info'
            info.mkdir(parents=True)
            relative = 'usr/lib/libQt6Gui.so.6.10.2'
            lib = root / relative
            lib.parent.mkdir(parents=True)
            original = b'\x7fELF' + b'_ZTV10QBasicDrag'
            (info / 'libqt6gui6.md5sums').write_text(
                f'{hashlib.md5(original).hexdigest()}  {relative}\n'
            )
            self.assertEqual(checker.mismatches(root)[0]['actual'], 'missing or not a regular file')
            lib.write_bytes(b'not an ELF')
            self.assertEqual(checker.mismatches(root)[0]['path'], relative)
            lib.write_bytes(original.replace(b'_ZTV', b']ZTV'))
            self.assertEqual(checker.mismatches(root)[0]['path'], relative)
            lib.write_bytes(original)
            self.assertEqual(checker.mismatches(root), [])

    def test_root_without_package_metadata_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(ValueError, 'No dpkg checksum manifests'):
                checker.mismatches(tmp)

    def test_desktop_gate_propagates_loader_failure(self):
        failure = checker.subprocess.CalledProcessError(127, 'konsole')
        with (patch('sys.argv', ['verify-package-binaries.py', '--root', '/image', '--desktop']),
              patch.object(checker, 'mismatches', return_value=[]),
              patch.object(checker.subprocess, 'run', side_effect=failure) as run,
              self.assertRaises(checker.subprocess.CalledProcessError)):
            checker.main()
        command = run.call_args.args[0]
        self.assertIn('LD_BIND_NOW=1', command)
        self.assertEqual(command[-2:], ['/usr/bin/konsole', '--version'])

    def test_detects_modified_library_and_preserves_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            info = root / 'var/lib/dpkg/info'
            info.mkdir(parents=True)
            lib = root / 'usr/lib/libexample.so'
            lib.parent.mkdir(parents=True)
            original = b'\x7fELF' + b'original payload'
            lib.write_bytes(original)
            package = 'example:amd64' if ':' not in Path(tmp).anchor else 'example'
            (info / f'{package}.md5sums').write_text(hashlib.md5(original).hexdigest() + '  usr/lib/libexample.so\n')
            self.assertEqual(checker.mismatches(root), [])
            lib.write_bytes(original + b'damage')
            problems = checker.mismatches(root)
            self.assertEqual(problems[0]['package'], package)
            self.assertEqual(problems[0]['path'], 'usr/lib/libexample.so')
            self.assertEqual(lib.read_bytes(), original + b'damage')

    def test_intentionally_branded_text_is_not_an_elf_mismatch(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            info = root / 'var/lib/dpkg/info'; info.mkdir(parents=True)
            script = root / 'usr/bin/example'; script.parent.mkdir(parents=True)
            script.write_text('#!/bin/sh\necho DevOS\n')
            (info / 'example.md5sums').write_text('0'*32 + '  usr/bin/example\n')
            self.assertEqual(checker.mismatches(root), [])


if __name__ == '__main__': unittest.main()
