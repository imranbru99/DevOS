"""Release checks using a disposable ISO9660 directory and real SquashFS."""
import importlib.util
import shutil
import subprocess
from pathlib import Path
from unittest.mock import patch

import pytest


spec = importlib.util.spec_from_file_location("gate", Path(__file__).resolve().parents[2] / "build/verify-image.py")
gate = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gate)


def test_source_deletion_cannot_silently_shrink_manifest(tmp_path):
    baseline = tmp_path / "required"
    baseline.write_text("components/apps/apps_manager.py\nbuild/hooks/branding\n")
    with pytest.raises(SystemExit, match="build/hooks/branding"):
        gate.check_inventory(["components/apps/apps_manager.py"], baseline)
    gate.check_inventory(["components/apps/apps_manager.py", "build/hooks/branding", "new"], baseline)


def test_release_paths_share_publication_check():
    folder = gate.ROOT / "build"
    for name in ("build-iso.sh", "finalize-iso.sh", "master_remaster.sh", "rebuild_iso.sh"):
        script = (folder / name).read_text()
        assert "devos_master_iso " in script and "xorriso -as mkisofs" not in script
    assert "build-iso.sh" in (folder / "build_wsl.sh").read_text()
    master = (folder / "lib-boot-iso.sh").read_text()
    assert master.index('verify-image.py" iso') < master.index('mv -f "$staged_iso" "$out_iso"')


def record(name, sector):
    b = bytearray(34 + len(name))
    b[0] = len(b)
    b[2:6] = sector.to_bytes(4, "little")
    b[10:14] = (2048).to_bytes(4, "little")
    b[32] = len(name)
    b[33:33 + len(name)] = name
    return b


@pytest.mark.skipif(not shutil.which("mksquashfs"), reason="needs squashfs-tools")
def test_candidate_must_match_source_and_manifest(tmp_path):
    root = tmp_path / "root"
    src = tmp_path / "devos.cfg"
    src.write_text("GRUB_TIMEOUT=0\n")
    name = "etc/default/grub.d/devos.cfg"
    for path in (name, gate.STAMP, *gate.GENERATED):
        (root / path).parent.mkdir(parents=True, exist_ok=True)
        if path.endswith(".timer"):
            (root / path).symlink_to("/etc/systemd/system/devos-desktop-health.timer")
        elif path.endswith(".desktop"):
            (root / path).write_bytes(b"Exec=/usr/local/bin/devos-konsole\n")
        elif path.endswith(".so"):
            (root / path).write_bytes(b"\x7fELF")
        else:
            (root / path).write_bytes(src.read_bytes() if path == name else b"input")
    squash = tmp_path / "image"
    subprocess.run(["mksquashfs", str(root), str(squash), "-noappend", "-processors", "1"], check=True)
    iso = tmp_path / "test.iso"
    image = bytearray(20 * 2048)
    for start, value in [(16 * 2048, b"\x01CD001"), (16 * 2048 + 156, record(b".", 18)),
                         (18 * 2048, record(b"CASPER", 19)),
                         (19 * 2048, record(b"FILESYSTEM.SQUASHFS;1", 20))]:
        image[start:start + len(value)] = value
    iso.write_bytes(image + squash.read_bytes())
    with patch.object(gate, "payload", return_value={name: src}), patch.object(gate, "inputs", return_value=b"input") as stamp:
        gate.verify_iso(iso)
        stamp.return_value = b"updated"
        with pytest.raises(SystemExit, match="manifest"):
            gate.verify_iso(iso)
        stamp.return_value = b"input"
        src.write_text("GRUB_TIMEOUT=3\n")
        with pytest.raises(SystemExit, match="changed etc/default"):
            gate.verify_iso(iso)


def test_windows_link_placeholder(tmp_path):
    link = "etc/systemd/system/halt.target.wants/plymouth-halt.service"
    src = tmp_path / "placeholder"
    src.write_text("/usr/lib/systemd/system/plymouth-halt.service")
    assert gate.link_target(link, src) == src.read_text()
    assert gate.link_target("etc/default/grub.d/devos.cfg", src) is None


def test_private_build_artifacts_block_publication(tmp_path):
    for name in gate.PRIVATE:
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("fixture")
        with pytest.raises(SystemExit, match="private build artifact"):
            gate.check(tmp_path, {}, b"test")
        path.unlink()


def test_stale_branding_cannot_replace_app_or_hide_code_drift(tmp_path):
    root = tmp_path / "image"
    stamp = root / gate.STAMP
    stamp.parent.mkdir(parents=True)
    stamp.write_text("test")
    name = "usr/share/applications/devos-sample.desktop"
    override = "usr/local/share/applications/devos-sample.desktop"
    code = "usr/local/bin/sample"
    src = tmp_path / "devos-sample.desktop"
    src.write_text("Exec=/usr/bin/new")
    for filename in (name, override, code):
        dst = root / filename
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_text("old")
    with patch.object(gate, "payload", return_value={name: src, code: src}):
        gate.restore_metadata(root)
    assert (root / name).read_bytes() == (root / override).read_bytes() == src.read_bytes()
    assert (root / code).read_text() == "old"
