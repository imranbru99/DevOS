import os, sys
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../../components/optimizer")))
import storage_insight


def test_storage_size_guards():
    assert storage_insight.human_size(None) == "0 B"
    assert storage_insight.human_size(-5) == "0 B"
    assert storage_insight.human_size(512) == "512 B"
