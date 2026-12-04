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
source = ROOT / 'components/emoji/emoji.py'
sys.path.insert(0, str(source.parent))
spec = importlib.util.spec_from_file_location('_regression_emoji_paste_timeout', source)
m = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = m
spec.loader.exec_module(m)


def test_active_window_timeout_is_a_safe_empty_result():
    with patch.object(m, '_run', side_effect=subprocess.TimeoutExpired('xdotool', 3)):
        assert m._active_window() == ''

def test_failed_clipboard_write_never_sends_a_paste_keystroke():
    with patch.object(m.subprocess, 'run', side_effect=OSError('clipboard unavailable')) as run:
        m._deliver('example', '123')
    assert run.call_count == 1

def test_clipboard_timeout_does_not_escape_to_ui():
    with patch.object(m.subprocess, 'run', side_effect=subprocess.TimeoutExpired('xclip', 3)):
        m._deliver('example', '123')
