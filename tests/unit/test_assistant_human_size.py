import os, sys
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../../components/assistant")))
from tools import human_size


def test_negative_size_is_zero_and_unknown_stays():
    assert human_size(-50) == "0 B"
    assert human_size(None) == "unknown"
    assert human_size("nope") == "unknown"
