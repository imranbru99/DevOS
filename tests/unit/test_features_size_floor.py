import os, sys
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../../components/features")))
from features_gui import format_size


def test_size_floor_and_units():
    assert format_size(-4) == "0 MB"
    assert format_size(None) == "0 MB"
    assert format_size(650) == "650 MB"
    assert format_size(1536) == "1.5 GB"
