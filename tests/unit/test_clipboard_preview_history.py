import importlib.util
from pathlib import Path
p = Path(__file__).resolve().parents[2] / "components/clipboard/clipboard.py"
spec = importlib.util.spec_from_file_location("devos_clipboard_extra", p)
clip = importlib.util.module_from_spec(spec)
spec.loader.exec_module(clip)


def test_narrow_preview_and_text_only_history():
    assert clip.preview("hello storage", 1) == "…"
    assert clip.preview("hi", 80) == "hi"
    assert clip.add_entry([12, "keep"], "next") == ["next", "keep"]
