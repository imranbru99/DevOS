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
source = ROOT / 'components/security/updates.py'
sys.path.insert(0, str(source.parent))
spec = importlib.util.spec_from_file_location('_regression_security_update_config_precedence', source)
if spec is None:
    from importlib.machinery import SourceFileLoader
    spec = importlib.util.spec_from_loader('_regression_security_update_config_precedence', SourceFileLoader('_regression_security_update_config_precedence', str(source)))
m = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = m
spec.loader.exec_module(m)


@pytest.mark.parametrize('text,expected', [
    ('APT::Periodic::Unattended-Upgrade "0";\nAPT::Periodic::Unattended-Upgrade "1";', True),
    ('APT::Periodic::Unattended-Upgrade "0"; // use "1" to enable', False),
    ('APT::Periodic::Unattended-Upgrade-Other "1";', None),
    ('/*\nAPT::Periodic::Unattended-Upgrade "1";\n*/', None)])
def test_effective_setting_uses_exact_key_and_last_active_value(text, expected):
    assert m.parse_enabled(text) is expected
