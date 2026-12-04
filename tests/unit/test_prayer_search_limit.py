import os, sys
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../../components/islamic")))
import prayer_times


def test_non_positive_limit_is_empty():
    assert prayer_times.search_cities("Dhaka", 0) == []
    assert prayer_times.search_cities("Dhaka", -3) == []
    assert "Dhaka" in prayer_times.search_cities("dha", 5)
