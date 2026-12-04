import os, sys
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../../components/kids")))
import parental


def test_spaces_around_a_pin_still_match(tmp_path):
    parental.CONFIG_DIR = str(tmp_path)
    parental.CONFIG_PATH = str(tmp_path / "parental.json")
    parental.set_pin("1234")
    assert parental.verify_pin(" 1234 ")
    assert parental.verify_pin("9999") is False
