import os, sys
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../../components/optimizer")))
import optimizer


def test_human_size_keeps_fractions_and_rejects_bad_input():
    assert optimizer.human_size(1536) == "1.5 KB"
    assert optimizer.human_size(1024) == "1 KB"
    assert optimizer.human_size(0) == "0 B"
    assert optimizer.human_size(None) == "0 B"
    assert optimizer.human_size(-20) == "0 B"


def test_desktop_names_stay_friendly():
    assert optimizer.PRETTY_NAMES["dolphin"] == "File Explorer"
    assert optimizer.PRETTY_NAMES["konsole"] == "Terminal"
    assert optimizer.PRETTY_NAMES["kate"] == "Text Editor"
