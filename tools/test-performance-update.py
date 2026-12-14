"""Exercise the built archive against a disposable DevOS tree, never the host OS."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

import performance_update as package

root = Path(__file__).resolve().parents[1]
archive = root / "out/devos-performance.pyz"
sys.path.insert(0, str(archive))
import updater

with zipfile.ZipFile(archive) as bundle:
    edits = json.loads(bundle.read("edits.json"))

with tempfile.TemporaryDirectory() as folder:
    test = Path(folder)
    (test / "etc").mkdir()
    (test / "etc/os-release").write_text("VERSION_ID=24.04\n")
    originals = {}
    for name in package.TARGETS:
        target = test / updater.destination(name)
        target.parent.mkdir(parents=True, exist_ok=True)
        originals[target] = subprocess.check_output(["git", "show", package.BASE + ":" + name], cwd=root)
        target.write_bytes(originals[target])

    def run(action):
        print(package.run(test, edits, updater, action))

    run("check")
    assert all(p.read_bytes() == body for p, body in originals.items())
    run("install")
    run("install")
    for name in package.TARGETS:
        assert (test / updater.destination(name)).read_bytes() == (root / name).read_bytes()
    current = target.read_bytes()
    target.write_bytes(current + b"# unrelated change\n")
    try:
        run("rollback")
    except ValueError as exc:
        assert "Refusing rollback" in str(exc)
    else:
        raise AssertionError("Rollback overwrote a later edit")
    target.write_bytes(current)
    run("rollback")
    assert all(p.read_bytes() == body for p, body in originals.items())
    target.write_bytes(b"# incompatible\n")
    try:
        run("install")
    except ValueError as exc:
        assert "Incompatible" in str(exc)
    else:
        raise AssertionError("Accepted incompatible component")
    assert all(p.read_bytes() == body for p, body in originals.items() if p != target)
    print("Temporary installation, repeat install, rollback and refusal tests passed.")
