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
source = ROOT / 'components/ai-core/models_cli.py'
sys.path.insert(0, str(source.parent))
spec = importlib.util.spec_from_file_location('_regression_ai_api_private_atomic_config', source)
if spec is None:
    from importlib.machinery import SourceFileLoader
    spec = importlib.util.spec_from_loader('_regression_ai_api_private_atomic_config', SourceFileLoader('_regression_ai_api_private_atomic_config', str(source)))
m = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = m
spec.loader.exec_module(m)


def test_failed_api_config_replace_keeps_previous_key(tmp_path):
    file = tmp_path/'ai-api.conf'
    file.write_text('listen=local\nkey=previous\n')
    with patch.object(m.os, 'replace', side_effect=OSError('simulated failure')):
        with pytest.raises(OSError):
            m.write_api_conf({'listen': 'lan', 'key': 'replacement'}, str(file))
    assert file.read_text() == 'listen=local\nkey=previous\n'
    assert not list(tmp_path.glob('.ai-api-*'))

def test_key_file_is_private_even_with_open_umask(tmp_path):
    file = tmp_path/'ai-api.conf'
    old = os.umask(0)
    try:
        m.write_api_conf({'listen': 'local', 'key': 'example'}, str(file))
    finally:
        os.umask(old)
    assert file.stat().st_mode & 0o777 == 0o600
