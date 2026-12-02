import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('photos_defaults', ROOT/'components/photos/defaults.py')
d = importlib.util.module_from_spec(spec)
spec.loader.exec_module(d)


class PhotosDefaultsTests(unittest.TestCase):
    def test_kde_priority_and_generic_defaults_are_both_updated(self):
        with tempfile.TemporaryDirectory() as folder:
            for name in ('mimeapps.list', 'kde-mimeapps.list'):
                (Path(folder)/name).write_text('# keep\n[Default Applications]\nimage/jpeg=old.desktop;\n'
                                             'text/plain=notes.desktop;\n[Added Associations]\nimage/jpeg=old.desktop;\n'
                                             '[Removed Associations]\nimage/jpeg=devos-photos.desktop;other.desktop;\n')
            paths = d.apply(folder, 'KDE')
            for path in paths:
                actual = d.read_config(path.read_text())
                self.assertEqual(actual['Default Applications']['text/plain'], 'notes.desktop;')
                self.assertEqual(actual['Default Applications']['image/jpeg'], 'devos-photos.desktop;')
                self.assertEqual(actual['Added Associations']['image/jpeg'], 'devos-photos.desktop;old.desktop;')
                self.assertEqual(actual['Removed Associations']['image/jpeg'], 'other.desktop;')
                self.assertTrue(path.read_text().startswith('# keep'))

    def test_backup_and_idempotence(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/'mimeapps.list'
            original = '[Default Applications]\nimage/png=previous.desktop;\n'
            path.write_text(original)
            d.apply(folder, 'KDE')
            first = path.read_text()
            d.apply(folder, 'KDE')
            self.assertEqual(first, path.read_text())
            self.assertEqual(path.with_name(path.name+'.before-devos-photos').read_text(), original)

    def test_custom_desktop_and_missing_files_need_no_qt_command(self):
        with tempfile.TemporaryDirectory() as folder:
            paths = d.apply(folder, 'KDE:DevOS:../../bad')
            self.assertEqual({p.name for p in paths}, {'mimeapps.list', 'kde-mimeapps.list', 'devos-mimeapps.list'})
            for path in paths:
                config = d.read_config(path.read_text())
                self.assertTrue(all(config['Default Applications'][mime] == d.DESKTOP+';' for mime in d.MIMES))

    def test_failed_atomic_write_preserves_original(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/'mimeapps.list'
            path.write_text('[Default Applications]\ntext/plain=keep.desktop;\n')
            with patch.object(d.os, 'replace', side_effect=OSError('disk full')):
                with self.assertRaises(OSError): d.apply(folder, 'KDE')
            self.assertIn('text/plain=keep.desktop;', path.read_text())
            self.assertFalse(any(p.name.startswith('.devos-photos-') for p in Path(folder).iterdir()))


if __name__ == '__main__': unittest.main()
