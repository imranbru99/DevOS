import os, sys
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../../components/photos")))
from defaults import set_entry


def test_newline_cannot_split_an_entry():
    text = set_entry("", "Default Applications", "image/png\nbad", "devos-photos.desktop\nEvil=1")
    assert "\nEvil" not in text
    assert "bad" not in text.split("image/png", 1)[-1].split("=", 1)[0]
    assert set_entry("x", "Default Applications", "\n", "y") == "x"
