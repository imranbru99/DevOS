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
nodes = [node for node in ast.walk(tree) if isinstance(node, ast.FunctionDef) and node.name in ['clean_glob_pattern', '_run_picker_worker']]
exec(compile(ast.Module(body=nodes, type_ignores=[]), str(source), 'exec'), m.__dict__)


def test_suggested_download_filename_is_not_interpreted_as_a_glob():
    import contextlib, os, re, subprocess, uuid
    m.os, m.re, m.subprocess, m.uuid = os, re, subprocess, uuid
    m.parse_portal_folder = lambda value: ''
    m.devos_files_bin = lambda: 'devos-files'
    m.session_environment = lambda: {}
    window = types.SimpleNamespace(_lock=contextlib.nullcontext(), _active_processes={})
    name = 'Annual [Final] Sales Report.pdf'
    with patch.object(subprocess, 'Popen', side_effect=SystemExit(0)) as popen:
        with pytest.raises(SystemExit):
            m._run_picker_worker(window, 'handle', 'app', '', 'Save', {'current_name': name}, True, Mock(), Mock())
    argv = popen.call_args.args[0]
    assert argv[argv.index('--name')+1] == name
