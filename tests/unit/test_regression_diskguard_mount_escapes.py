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
source = ROOT / 'components/security/diskguard.py'
sys.path.insert(0, str(source.parent))
spec = importlib.util.spec_from_file_location('_regression_diskguard_mount_escapes', source)
m = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = m
spec.loader.exec_module(m)


def test_mount_names_with_tabs_or_backslashes_resolve_to_real_paths():
    text = '/dev/sda /data/My\\011Drive ext4 rw 0 0\n/dev/sdb /data/Backup\\134Drive ext4 rw 0 0\n'
    assert m.parse_mounts(text) == ['/data/My\tDrive', '/data/Backup\\Drive']
