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
source = ROOT / 'components/settings/snapshot_manager.py'
sys.path.insert(0, str(source.parent))
spec = importlib.util.spec_from_file_location('_regression_snapshot_created_id', source)
if spec is None:
    from importlib.machinery import SourceFileLoader
    spec = importlib.util.spec_from_loader('_regression_snapshot_created_id', SourceFileLoader('_regression_snapshot_created_id', str(source)))
m = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = m
spec.loader.exec_module(m)


def test_created_snapshot_id_is_not_replaced_by_a_concurrent_listing():
    calls = []
    def runner(argv):
        calls.append(argv)
        if 'create' in argv:
            return 0, '37\n', ''
        if 'list' in argv:
            return 0, '99 | single | | now | root | number | another snapshot |', ''
        return 1, '', 'unexpected command'
    manager = m.SnapshotManager(runner=runner, euid=0, fstype='btrfs', tools={'snapper': True})
    result = manager.create_restore_point('My restore point')
    assert result['id'] == 37
    assert result['path'] == '/.snapshots/37/snapshot'
    assert '--print-number' in calls[0]
    assert not any('list' in command for command in calls)
