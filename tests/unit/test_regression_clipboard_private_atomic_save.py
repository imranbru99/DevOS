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
spec = importlib.util.spec_from_file_location('_regression_clipboard_private_atomic_save', source)
m = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = m
spec.loader.exec_module(m)


def test_history_is_private_even_with_permissive_umask(tmp_path):
    previous = os.umask(0)
    try:
        m.save_history(['private copied text'], str(tmp_path))
    finally:
        os.umask(previous)
    assert Path(m.store_path(str(tmp_path))).stat().st_mode & 0o777 == 0o600

def test_failed_replace_preserves_old_history_and_cleans_temporary(tmp_path):
    m.save_history(['original'], str(tmp_path))
    with patch.object(m.os, 'replace', side_effect=OSError('simulated write failure')):
        with pytest.raises(OSError):
            m.save_history(['replacement'], str(tmp_path))
    assert m.load_saved(str(tmp_path)) == ['original']
    assert list(Path(m.store_path(str(tmp_path))).parent.glob('.clipboard-history-*')) == []
