import os, sys
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../../components/settings")))
from disk_manager import format_size, parse_partition_parent


def test_format_size_keeps_a_fraction():
    assert format_size(1536) == "1.5 KB"
    assert format_size(1024) == "1 KB"
    assert format_size(536870912) == "512 MB"


def test_short_partition_names():
    assert parse_partition_parent("nvme0n1p2") == ("/dev/nvme0n1", "2")
    assert parse_partition_parent("sda1") == ("/dev/sda", "1")
    assert parse_partition_parent("") == ("", "")
