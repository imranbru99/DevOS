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
spec = importlib.util.spec_from_file_location('_regression_emoji_nonpositive_limit', source)
m = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = m
spec.loader.exec_module(m)


@pytest.mark.parametrize('limit', [0, -1, -20])
def test_nonpositive_limits_do_not_leak_search_or_recent_results(limit):
    catalog = [('a', 'alpha'), ('b', 'beta')]
    assert m.search('alpha', catalog, limit) == []
    assert m.search('', catalog, limit) == []
    assert m.visible('', ['a', 'b'], catalog, limit) == []
