import ast
import json
from pathlib import Path
import sys
import types
from unittest.mock import Mock, patch
import pytest
from PyQt5.QtCore import QUrl
from urllib.parse import urlencode
import ipaddress
ROOT = Path(__file__).resolve().parents[2]
source = ROOT / 'components/browser/web_browser.py'
m = types.ModuleType('_isolated_callback')
m.__dict__.update(json=json, Path=Path, QUrl=QUrl, urlencode=urlencode, ipaddress=ipaddress)
tree = ast.parse(source.read_text(encoding='utf-8'))
nodes = [node for node in ast.walk(tree) if isinstance(node, ast.FunctionDef) and node.name in ['print_page']]
exec(compile(ast.Module(body=nodes, type_ignores=[]), str(source), 'exec'), m.__dict__)


def test_qt6_print_uses_view_api_and_releases_completion_handler():
    dialog_type = Mock(return_value=object())
    dialog_type.DialogCode = types.SimpleNamespace(Accepted=1)
    printer_type = Mock(return_value=object())
    printer_type.PrinterMode = types.SimpleNamespace(HighResolution=1)
    qtprint = types.SimpleNamespace(QPrintDialog=dialog_type, QPrinter=printer_type)
    view = Mock()
    view.page.side_effect = AssertionError('Qt6 printing belongs to the view')
    window = Mock()
    window.current_view.return_value = view
    m.QT_MAJOR, m.run_dialog, m.QMessageBox = 6, lambda dialog: 1, Mock()
    with patch.dict(sys.modules, {'PyQt6': types.ModuleType('PyQt6'), 'PyQt6.QtPrintSupport': qtprint}):
        m.print_page(window)
    view.print.assert_called_once_with(printer_type.return_value)
    m.QMessageBox.information.assert_not_called()
    complete = view.printFinished.connect.call_args.args[0]
    complete(True)
    view.printFinished.disconnect.assert_called_once_with(complete)
