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
source = ROOT / 'components/settings/disk_manager.py'
sys.path.insert(0, str(source.parent))
spec = importlib.util.spec_from_file_location('_regression_disk_numbered_device_parent', source)
m = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = m
spec.loader.exec_module(m)


@pytest.mark.parametrize('disk', ['/dev/nvme0n12', '/dev/mmcblk10', '/dev/loop0', '/dev/md127'])
def test_whole_numbered_device_is_not_split_into_a_fake_partition(disk):
    assert m.parse_partition_parent(disk) == ('', '')

@pytest.mark.parametrize('partition,expected', [('nvme0n12p3', ('/dev/nvme0n12', '3')), ('mmcblk10p2', ('/dev/mmcblk10', '2')), ('sda1', ('/dev/sda', '1')), ('loop0p1', ('/dev/loop0', '1'))])
def test_real_partition_parent_is_preserved(partition, expected):
    assert m.parse_partition_parent(partition) == expected
