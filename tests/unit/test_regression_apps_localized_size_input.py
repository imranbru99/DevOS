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
source = ROOT / 'components/apps/apps_manager.py'
sys.path.insert(0, str(source.parent))
spec = importlib.util.spec_from_file_location('_regression_apps_localized_size_input', source)
m = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = m
spec.loader.exec_module(m)


@pytest.mark.parametrize('text,expected', [('1.234,56 MB', 1234560000), ('1,234.56 MB', 1234560000), ('1.5 mb', 1500000), ('1.5 gib', 1610612736), ('-5 MB', None)])
def test_localized_package_size_is_not_misread(text, expected):
    assert m.parse_human_size(text) == expected
