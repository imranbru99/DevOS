import os, sys
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../../components/features")))
import first_boot_notice as notice


def test_missing_ids_are_empty():
    assert notice.names(None) == []
    assert notice.names([]) == []
    assert notice.names(["not-a-real-feature"]) == ["not-a-real-feature"]
