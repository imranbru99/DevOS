import importlib.util
from pathlib import Path
p = Path(__file__).resolve().parents[2] / "components/backup/cloud_backup.py"
spec = importlib.util.spec_from_file_location("cloud_backup", p)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


def test_backup_size_keeps_a_fraction():
    assert mod.human_size(1536) == "1.5 KB"
    assert mod.human_size(None) == "0 B"
    assert mod.human_size(-4) == "0 B"
