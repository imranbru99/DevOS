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
nodes = [node for node in ast.walk(tree) if isinstance(node, ast.FunctionDef) and node.name in ['bookmarks', 'recent']]
exec(compile(ast.Module(body=nodes, type_ignores=[]), str(source), 'exec'), m.__dict__)


@pytest.mark.parametrize('method', ['bookmarks', 'recent'])
def test_bad_records_do_not_reach_dict_only_ui_callbacks(tmp_path, method):
    file = tmp_path/'records.json'
    valid = {'title': 'Example', 'url': 'https://example.invalid/'}
    file.write_text(json.dumps([None, 'broken', {'url': 7}, valid]))
    setattr(m, method+'_path', lambda: file)
    m.DEFAULT_BOOKMARKS = []
    result = getattr(m, method)(Mock(private=False))
    assert result == [valid]

def test_deliberately_empty_bookmarks_stay_empty(tmp_path):
    file = tmp_path/'bookmarks.json'
    file.write_text('[]')
    m.bookmarks_path = lambda: file
    m.DEFAULT_BOOKMARKS = [{'url': 'https://default.invalid/'}]
    assert m.bookmarks(None) == []
