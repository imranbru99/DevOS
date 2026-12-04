import os, sys
from pathlib import Path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../../components/audio")))
import camera_defaults


def test_video10_follows_video2(tmp_path):
    for name in ("video10", "video2"):
        node = tmp_path / name
        node.mkdir()
        (node / "name").write_text("Webcam " + name, encoding="utf-8")
    found = camera_defaults.list_cameras(tmp_path, include_all=True)
    assert [item["index"] for item in found] == ["video2", "video10"]
