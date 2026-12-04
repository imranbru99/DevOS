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
source = ROOT / 'components/clipboard/clipboard.py'
sys.path.insert(0, str(source.parent))
spec = importlib.util.spec_from_file_location('_regression_clipboard_dbus_timeout', source)
m = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = m
spec.loader.exec_module(m)


def test_klipper_timeout_tries_next_dbus_client():
    run = Mock(side_effect=[subprocess.TimeoutExpired('qdbus6', 3),
                           SimpleNamespace(returncode=0, stdout='first\nsecond\n')])
    assert m.read_klipper(run) == ['first', 'second']
    assert run.call_count == 2
