import importlib.util
import io
import json
import os
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace
from unittest.mock import Mock, patch
import pytest
ROOT = Path(__file__).resolve().parents[2]
source = ROOT / 'components/apphub/type_router.py'
sys.path.insert(0, str(source.parent))
spec = importlib.util.spec_from_file_location('_regression_apphub_nonregular_input', source)
m = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = m
spec.loader.exec_module(m)


def test_fifo_is_rejected_without_opening_it(tmp_path):
    fifo = tmp_path/'installer.exe'
    os.mkfifo(fifo)
    with patch('builtins.open', side_effect=AssertionError('must not open FIFO')):
        result = m.AppTypeRouter.identify_type(str(fifo))
    assert 'regular file' in result['error']

def test_permission_error_is_a_user_facing_result(tmp_path):
    file = tmp_path/'installer.exe'
    file.write_bytes(b'MZ')
    with patch('builtins.open', side_effect=PermissionError('denied')):
        assert 'Cannot read' in m.AppTypeRouter.identify_type(str(file))['error']
