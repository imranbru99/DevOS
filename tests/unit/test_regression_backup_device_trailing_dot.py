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
spec = importlib.util.spec_from_file_location('_regression_backup_device_trailing_dot', source)
m = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = m
spec.loader.exec_module(m)


def test_truncation_does_not_leave_rejected_trailing_punctuation():
    assert m.clean_device_name('a'*63 + '.more') == 'a'*63
    assert m.clean_device_name('a'*63 + ' more') == 'a'*63
    assert m.clean_device_name('Work PC') == 'Work PC'
