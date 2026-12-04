import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "components"))
import app_friendly_names as names


def test_hyphenated_unknown_names_are_words():
    assert names.friendly_app_name("code-oss") == "Code Oss"
    assert names.friendly_app_name("dolphin") == "File Explorer"
