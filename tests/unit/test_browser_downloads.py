"""Exercise the download callback against Qt5/Qt6 API contracts without a display."""
import ast
from pathlib import Path
import types
import unittest
from unittest.mock import Mock

SOURCE = Path(__file__).resolve().parents[2]/'components/browser/web_browser.py'


def callback(major, destination):
    tree = ast.parse(SOURCE.read_text(encoding='utf-8'))
    method = next(node for node in ast.walk(tree)
                  if isinstance(node, ast.FunctionDef) and node.name == 'download')
    module = ast.Module(body=[method], type_ignores=[])
    paths = types.SimpleNamespace(DownloadLocation=1, writableLocation=lambda _: '/downloads')
    dialog = Mock()
    dialog.getSaveFileName.return_value = (destination, '')
    namespace = {'QT_MAJOR': major, 'Path': Path, 'QStandardPaths': paths, 'QFileDialog': dialog}
    exec(compile(module, str(SOURCE), 'exec'), namespace)
    return namespace['download'], dialog


class Qt6Download:
    """Qt6 deliberately has neither path() nor setPath()."""
    def __init__(self):
        self.events = []
    def downloadDirectory(self): return '/downloads'
    def downloadFileName(self): return 'Monthly বাংলা Sales Report.pdf'
    def suggestedFileName(self): return self.downloadFileName()
    def setDownloadDirectory(self, value): self.events.append(('directory', value))
    def setDownloadFileName(self, value): self.events.append(('name', value))
    def accept(self): self.events.append(('accept',))
    def cancel(self): self.events.append(('cancel',))


class DownloadTests(unittest.TestCase):
    def test_qt6_accepts_full_filename_before_starting(self):
        run, dialog = callback(6, '/chosen/Monthly বাংলা Sales Report.pdf')
        item, window = Qt6Download(), Mock()
        run(window, item)
        self.assertEqual(dialog.getSaveFileName.call_args.args[2],
                         '/downloads/Monthly বাংলা Sales Report.pdf')
        self.assertEqual(item.events, [('directory', '/chosen'),
                         ('name', 'Monthly বাংলা Sales Report.pdf'), ('accept',)])

    def test_qt6_cancel_does_not_start_or_change_destination(self):
        run, _ = callback(6, '')
        item = Qt6Download()
        run(Mock(), item)
        self.assertEqual(item.events, [('cancel',)])

    def test_qt5_retains_legacy_path_api(self):
        run, dialog = callback(5, '/chosen/Two Words.zip')
        item = Mock(spec=['path', 'setPath', 'accept', 'cancel'])
        item.path.return_value = '/downloads/Two Words.zip'
        run(Mock(), item)
        self.assertEqual(dialog.getSaveFileName.call_args.args[2], '/downloads/Two Words.zip')
        item.setPath.assert_called_once_with('/chosen/Two Words.zip')
        item.accept.assert_called_once_with()
        item.cancel.assert_not_called()


if __name__ == '__main__': unittest.main()
