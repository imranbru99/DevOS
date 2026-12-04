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
source = ROOT / 'build/includes.chroot/usr/local/bin/devos-portal-filechooser'
m = types.ModuleType('_isolated_callback')
m.__dict__.update(json=json, Path=Path, QUrl=QUrl, urlencode=urlencode, ipaddress=ipaddress)
tree = ast.parse(source.read_text(encoding='utf-8'))
nodes = [node for node in ast.walk(tree) if isinstance(node, ast.FunctionDef) and node.name in ['clean_glob_pattern']]
exec(compile(ast.Module(body=nodes, type_ignores=[]), str(source), 'exec'), m.__dict__)


@pytest.mark.parametrize('pattern,expected', [('report-??.pdf', 'report-??.pdf'), ('file[0-9].txt', 'file[0-9].txt'), ('file[ab].txt', 'file[ab].txt'), ('*.[pP][dD][fF]', '*.pdf')])
def test_normalization_keeps_real_glob_semantics(pattern, expected):
    import re
    m.re = re
    assert m.clean_glob_pattern(pattern) == expected
