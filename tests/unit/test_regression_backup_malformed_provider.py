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
source = ROOT / 'components/backup/cloud_backup.py'
sys.path.insert(0, str(source.parent))
spec = importlib.util.spec_from_file_location('_regression_backup_malformed_provider', source)
m = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = m
spec.loader.exec_module(m)


@pytest.mark.parametrize('provider', [[], {}, None, 7])
def test_bad_provider_type_keeps_backup_settings_loadable(tmp_path, provider):
    file = tmp_path/'backup.json'
    file.write_text(json.dumps({'provider': provider, 'enabled': False}))
    cfg = m.load_settings(str(file))
    assert cfg['provider'] == m.DEFAULT_PROVIDER
    assert cfg['enabled'] is False
    assert cfg['remote'] == m.PROVIDERS[m.DEFAULT_PROVIDER]['remote']
