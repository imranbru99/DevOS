"""Check release inputs and the actual SquashFS inside a mastered DevOS ISO."""
import argparse
import hashlib
import os
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
OVERLAY = ROOT / "build/includes.chroot"
COMP = "usr/local/share/devos/components/"
PRIVATE = (COMP + "modesty/key.pem", COMP + "modesty/dist", "var/lib/devos-modesty/key.pem")
STAMP = "usr/local/share/devos/build-inputs.sha256"
BASELINE = ROOT / "build/required-sources.txt"
GENERATED = ("usr/local/bin/devos-konsole", "usr/local/lib/devos-konsole/copy.so",
             "etc/systemd/system/timers.target.wants/devos-desktop-health.timer",
             "usr/local/share/applications/devos-terminal.desktop",
             "usr/local/share/applications/org.kde.konsole.desktop")
REQUIRED = (
    "etc/default/grub.d/devos.cfg", "etc/calamares/modules/grubcfg.conf",
    "etc/default/grub.d/zz-devos-no-menu.cfg",
    "etc/calamares/branding/devos/featuresq.qml", "usr/local/bin/devos-desktop-health",
    "usr/share/sddm/themes/devos/BootIntro.qml", "usr/share/sddm/themes/devos/Main.qml",
    COMP + "features/features_cli.py", COMP + "apps/apps_manager.py",
    COMP + "browser/chrome_profiles.py", COMP + "taskman/taskman.py",
)


def files(folder):
    for base, dirs, names in os.walk(folder):
        dirs[:] = [d for d in dirs if d not in (".git", "__pycache__", ".pytest_cache")]
        for name in names:
            if name.endswith((".pem", ".key")) or "modesty/dist" in Path(base).as_posix():
                continue
            if not name.endswith((".pyc", ".pyo", "~")) and name != ".gitkeep":
                yield Path(base) / name


def data(p):
    return os.readlink(p).encode() if p.is_symlink() else p.read_bytes()


def sources():
    sources = [*files(ROOT / "build"), *files(ROOT / "components")]
    sources.extend(ROOT / "tools" / n for n in (
        "install-konsole-copy.sh", "collect-session-report.sh", "gen-installer-data.py"))
    return sorted(p for p in sources if p != BASELINE)


def check_inventory(paths, baseline):
    expected = set(baseline.read_text(encoding="utf-8").splitlines())
    if not expected:
        raise SystemExit("Empty release inventory")
    missing = expected - set(paths)
    if missing:
        raise SystemExit("Missing release sources:\n" + "\n".join(sorted(missing)))


def inputs():
    paths = sources()
    check_inventory((p.relative_to(ROOT).as_posix() for p in paths), BASELINE)
    return b"".join((hashlib.sha256(data(p)).hexdigest() + "  " +
                     p.relative_to(ROOT).as_posix() + "\n").encode() for p in [BASELINE, *paths])


def payload():
    result = {p.relative_to(OVERLAY).as_posix(): p for p in files(OVERLAY)}
    for p in files(ROOT / "components"):
        result[COMP + p.relative_to(ROOT / "components").as_posix()] = p
    result["usr/local/bin/apps_manager"] = ROOT / "components/apps/apps_manager.py"
    result["usr/local/bin/devos-incident-report"] = ROOT / "tools/collect-session-report.sh"
    for name in REQUIRED:
        if name not in result:
            raise SystemExit("Missing release source: " + name)
    for name in ("usr/local/bin/devos-browser", "usr/local/lib/devos/chrome-app-windows"):
        if name not in result:
            raise SystemExit("Missing Chrome launcher: " + name)
        for line in result[name].read_text().splitlines():
            if line.lstrip().startswith("#"):
                continue
            if "--process-per-site" in line or "--renderer-process-limit" in line:
                raise SystemExit("Unexpected Chrome renderer override in " + name)
    for key, value in (("GRUB_TIMEOUT", "0"), ("GRUB_TIMEOUT_STYLE", "hidden"),
                       ("GRUB_RECORDFAIL_TIMEOUT", "0")):
        for name in (REQUIRED[0], REQUIRED[2]):
            cfg = result[name].read_text().splitlines()
            if [s for s in cfg if s.startswith(key + "=")] != [key + "=" + value]:
                raise SystemExit(f"Invalid {name} setting: {key}")
        if f"{key}: {value}" not in [s.strip() for s in result[REQUIRED[1]].read_text().splitlines()]:
            raise SystemExit("Invalid installer boot setting: " + key)
    return result


def link_target(name, src):
    # Windows Git can materialize symlinks as one-line text files.
    if src.is_symlink():
        return os.readlink(src)
    if ".wants/" in name or name == "usr/share/pixmaps/antigravity.png":
        raw = src.read_bytes()
        if len(raw) < 256 and b"\n" not in raw and b"\x00" not in raw:
            return raw.decode()


def prepare(root):
    if not (root / "etc/os-release").exists() or root.resolve() == Path("/"):
        raise SystemExit("Expected a build chroot")
    for name, src in payload().items():
        link = link_target(name, src)
        if link:
            dest = root / name
            if dest.is_symlink() and os.readlink(dest) == link:
                continue
            if dest.is_file() and not dest.is_symlink() and dest.read_bytes() == link.encode():
                dest.unlink()
                dest.symlink_to(link)
            else:
                raise SystemExit("Unexpected symlink placeholder: " + name)


def restore_metadata(root):
    # Desktop branding and language hooks rewrite stock distro files. Restore
    # the authored variants only for metadata that belongs to this overlay.
    if root.resolve() == Path("/") or not (root / STAMP).is_file():
        raise SystemExit("Expected a stamped build chroot")
    payload_names = payload()
    for name, src in payload_names.items():
        if not (name.endswith((".desktop", "/metadata.json")) or name in (
                "etc/locale.conf", "etc/profile.d/devos-english-ui.sh", "etc/skel/.config/kdeglobals")):
            continue
        dst = root / name
        if dst.is_symlink() or not dst.is_file() or not dst.resolve().is_relative_to(root.resolve()):
            raise SystemExit("Unexpected metadata destination: " + name)
        content = src.read_bytes()
        if dst.read_bytes() != content:
            dst.write_bytes(content)
        if name.startswith("usr/share/applications/devos-") and name != "usr/share/applications/devos-terminal.desktop":
            override = root / "usr/local/share/applications" / src.name
            if (override.relative_to(root).as_posix() not in payload_names and
                    override.is_file() and not override.is_symlink() and
                    override.resolve().is_relative_to(root.resolve())):
                override.write_bytes(content)


def check(root, expected, stamp):
    errors = []
    for name in PRIVATE:
        if os.path.lexists(root / name):
            errors.append("private build artifact " + name)
    for name, src in expected.items():
        dst = root / name
        link = link_target(name, src)
        if link:
            if not dst.is_symlink() or os.readlink(dst) != link:
                errors.append("wrong link " + name)
        elif dst.is_symlink() or not dst.is_file():
            errors.append("missing " + name)
        elif dst.read_bytes() != src.read_bytes():
            errors.append("changed " + name)
        elif name.startswith(("usr/local/bin/", "usr/local/sbin/")) and not dst.stat().st_mode & 0o111:
            errors.append("not executable " + name)
    for extra in GENERATED:
        p = root / extra
        if extra.endswith(".timer"):
            if not p.is_symlink() or os.readlink(p) != "/etc/systemd/system/devos-desktop-health.timer":
                errors.append("wrong link " + extra)
        elif not p.is_file() or p.is_symlink():
            errors.append("missing " + extra)
        elif extra.endswith(".desktop") and b"Exec=/usr/local/bin/devos-konsole" not in p.read_bytes():
            errors.append("old terminal launcher " + extra)
        elif extra.endswith(".so") and not p.read_bytes().startswith(b"\x7fELF"):
            errors.append("invalid terminal plugin " + extra)
    if not (root / STAMP).is_file() or (root / STAMP).read_bytes() != stamp:
        errors.append("missing or outdated build input manifest")
    if errors:
        raise SystemExit("\n".join(errors) + f"\n{len(errors)} mismatches. Run a full build.")
    print(f"Verified {len(expected)} DevOS payload files and the build input manifest.")


def offset(iso):
    # ISO9660 primary directory records. Level 3 splits large images into
    # multiple extents. The first record points at the SquashFS superblock.
    def location(record):
        return (int.from_bytes(record[2:6], "little") * 2048,
                int.from_bytes(record[10:14], "little"))
    with iso.open("rb") as f:
        f.seek(16 * 2048)
        header = f.read(2048)
        if header[:6] != b"\x01CD001":
            raise ValueError("ISO9660 primary descriptor missing")
        pos, size = location(header[156:])
        for name in (b"casper", b"filesystem.squashfs"):
            if not 0 < size <= 16 * 1024 * 1024:
                raise ValueError("Invalid directory length")
            f.seek(pos)
            buf = f.read(size)
            i = 0
            while i < len(buf):
                if not buf[i]:
                    i = (i // 2048 + 1) * 2048
                    continue
                record = buf[i:i + buf[i]]
                i += len(record)
                if record[33:33 + record[32]].lower().split(b";")[0] == name:
                    pos, size = location(record)
                    break
            else:
                raise ValueError("Missing ISO entry " + name.decode())
        f.seek(pos)
        if f.read(4) != b"hsqs":
            raise ValueError("Invalid embedded SquashFS")
        return pos


def verify_iso(iso):
    expected = payload()
    with tempfile.TemporaryDirectory(prefix="devos-verify-") as tmp:
        tmp = Path(tmp)
        paths = tmp / "paths"
        paths.write_text("\n".join([*expected, STAMP, *GENERATED, *PRIVATE]) + "\n")
        subprocess.run(["unsquashfs", "-o", str(offset(iso)), "-no-progress", "-no-xattrs",
                        "-no-wildcards", "-d", str(tmp / "root"), "-extract-file", str(paths),
                        str(iso)], check=True)
        check(tmp / "root", expected, inputs())


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("stamp", "links", "metadata", "check", "iso"))
    parser.add_argument("path", type=Path)
    args = parser.parse_args()
    if args.action == "stamp":
        payload()
        args.path.write_bytes(inputs())
    elif args.action == "links":
        prepare(args.path)
    elif args.action == "metadata":
        restore_metadata(args.path)
    elif args.action == "check":
        check(args.path, payload(), inputs())
    else:
        verify_iso(args.path)
