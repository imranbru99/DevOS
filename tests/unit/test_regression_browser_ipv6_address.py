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
nodes = [node for node in ast.walk(tree) if isinstance(node, ast.FunctionDef) and node.name in ['address_url', '_is_ip_host']]
exec(compile(ast.Module(body=nodes, type_ignores=[]), str(source), 'exec'), m.__dict__)


def test_ipv6_loopback_with_port_navigates_to_local_service():
    url = m.address_url('[::1]:8787')
    assert url.host() == '::1'
    assert url.port() == 8787
    assert url.scheme() in ('http', 'https')

def test_words_are_still_searched():
    assert m.address_url('find my files').host() == 'duckduckgo.com'
