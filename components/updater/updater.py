#!/usr/bin/env python3
"""Install published DevOS component releases; OS upgrades remain explicit."""
import argparse
import fcntl
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import urllib.request
import urllib.error

REPO = "imranbru99/DevOS"
ASSET = "devos-update.tar.gz"
STATE = "var/lib/devos-updater"
MAX_BYTES = 128 * 1024 * 1024
# Detached signature of the update tarball (minisign or OpenSSH/signify style).
# When the release publishes ASSET+".sig" and a pinned public key is present,
# verification is mandatory. SHA-256 from the same channel remains required.
SIG_ASSET_SUFFIX = ".sig"
PINNED_PUBKEY_PATHS = (
    Path("/etc/devos/update-pubkey.pub"),
    Path("/usr/local/share/devos/keys/update-pubkey.pub"),
)
DESKTOP_FILES = {
    "overlay/usr/share/applications/devos-kids-mode.desktop",
    "overlay/etc/xdg/kglobalshortcutsrc",
    "overlay/etc/xdg/kded6rc",
    "overlay/etc/systemd/user/plasma-polkit-agent.service.d/20-devos-style.conf",
    "overlay/usr/local/share/devos/keys/update-pubkey.pub",
    "overlay/usr/share/xdg-desktop-portal/portals/devos.portal",
    "overlay/usr/share/plasma/plasmoids/org.kde.desktopcontainment/contents/ui/FolderViewLayer.qml",
}
KIDS_PACKAGES = ("python3-gi", "python3-cairo", "python3-gi-cairo", "gir1.2-gtk-3.0", "gir1.2-gtklayershell-0.1")


def pinned_pubkey():
    for path in PINNED_PUBKEY_PATHS:
        if path.is_file():
            return path
    return None


def verify_detached_signature(data: bytes, signature: bytes, pubkey: Path) -> None:
    """Verify ASSET.sig against a pinned public key (minisign or ssh-keygen)."""
    with tempfile.TemporaryDirectory(prefix="devos-sig-") as tmp:
        root = Path(tmp)
        blob = root / "bundle"
        sig = root / "bundle.sig"
        blob.write_bytes(data)
        sig.write_bytes(signature)
        # Choose by signature format, not whichever verifier is installed first.
        # An OpenSSH release must still work on a PC that also has minisign.
        openssh = signature.lstrip().startswith(b"-----BEGIN SSH SIGNATURE-----")
        if not openssh and shutil.which("minisign"):
            proc = subprocess.run(
                ["minisign", "-Vm", str(blob), "-x", str(sig), "-p", str(pubkey)],
                capture_output=True,
                text=True,
            )
            if proc.returncode != 0:
                raise ValueError("Detached update signature failed minisign verification.")
            return
        # OpenSSH signing (ssh-keygen -Y verify) as a portable fallback.
        if openssh and shutil.which("ssh-keygen"):
            allowed = root / "allowed_signers"
            # Format: namespaces=file principal key-type key-data
            key_text = pubkey.read_text(encoding="utf-8").strip()
            allowed.write_text(f"devos-update {key_text}\n", encoding="utf-8")
            proc = subprocess.run(
                [
                    "ssh-keygen",
                    "-Y",
                    "verify",
                    "-f",
                    str(allowed),
                    "-I",
                    "devos-update",
                    "-n",
                    "file",
                    "-s",
                    str(sig),
                ],
                input=data,
                capture_output=True,
            )
            if proc.returncode != 0:
                raise ValueError("Detached update signature failed ssh-keygen verification.")
            return
        raise ValueError(
            "A signed update was published, but neither minisign nor ssh-keygen is available to verify it."
        )


def fetch(url, limit=MAX_BYTES):
    req = urllib.request.Request(url, headers={"User-Agent": "DevOS-Updater/1", "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=60) as response:
        data = response.read(limit + 1)
    if len(data) > limit:
        raise ValueError("Release download exceeds the size limit.")
    return data


def release(version=None):
    if version and not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,79}", version):
        raise ValueError("Invalid release tag.")
    suffix = "tags/" + version if version else "latest"
    try:
        data = json.loads(fetch(f"https://api.github.com/repos/{REPO}/releases/{suffix}", 1024 * 1024))
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            raise ValueError("No published stable DevOS release was found for this selection. A maintainer must publish an update bundle first.") from exc
        raise
    if data.get("draft") or data.get("prerelease"):
        raise ValueError("Choose a published stable release.")
    return data


def destination(name):
    path = PurePosixPath(name)
    if path.is_absolute() or ".." in path.parts or str(path) != name or "\\" in name:
        raise ValueError(f"Unsafe update path: {name}")
    if name.startswith("components/") and len(path.parts) > 1:
        return "usr/local/share/devos/" + name
    if name.startswith(("overlay/usr/local/bin/", "overlay/usr/local/sbin/")) and len(path.parts) == 5:
        return name.removeprefix("overlay/")
    if re.fullmatch(r"overlay/usr/share/applications/devos-[a-z0-9-]+\.desktop", name):
        return name.removeprefix("overlay/")
    if re.fullmatch(r"overlay/usr/share/icons/hicolor/(?:[0-9]+x[0-9]+|scalable)/apps/devos-[a-z0-9-]+\.(?:png|svg)", name):
        return name.removeprefix("overlay/")
    if re.fullmatch(r"overlay/etc/systemd/(?:system|user)/devos-[a-z0-9-]+\.(?:service|timer|slice|path)", name):
        return name.removeprefix("overlay/")
    if re.fullmatch(r"overlay/etc/systemd/user/(?:app|background|session)\.slice\.d/20-devos-responsiveness\.conf", name):
        return name.removeprefix("overlay/")
    if re.fullmatch(r"overlay/etc/xdg/autostart/devos-[a-z0-9-]+\.desktop", name):
        return name.removeprefix("overlay/")
    if re.fullmatch(r"overlay/etc/xdg/xdg-desktop-portal/(?:kde-portals|portals)\.conf", name):
        return name.removeprefix("overlay/")
    if re.fullmatch(r"overlay/usr/share/kio/servicemenus/devos-[a-z0-9-]+\.desktop", name):
        return name.removeprefix("overlay/")
    if re.fullmatch(r"overlay/usr/local/share/applications/(?:devos-[a-z0-9-]+|google-chrome)\.desktop", name):
        return name.removeprefix("overlay/")
    if re.fullmatch(r"overlay/usr/share/dbus-1/services/(?:org\.freedesktop\.FileManager1|org\.freedesktop\.impl\.portal\.desktop\.devos)\.service", name):
        return name.removeprefix("overlay/")
    if name in DESKTOP_FILES:
        return name.removeprefix("overlay/")
    raise ValueError(f"Update cannot modify {name}")


def unpack(data):
    """Validate every member before any system file is touched; never extract links."""
    files = {}
    total = 0
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as archive:
        for member in archive:
            if not member.isfile() or member.name in files:
                raise ValueError("Release contains a link, directory, or duplicate entry.")
            total += member.size
            if total > MAX_BYTES * 2 or len(files) >= 20000:
                raise ValueError("Expanded release exceeds limits.")
            if member.name != "manifest.json":
                destination(member.name)
            files[member.name] = (archive.extractfile(member).read(), member.mode & 0o111)
    raw_manifest = files.pop("manifest.json", None)
    if raw_manifest is None:
        raise ValueError("Release is missing manifest.json.")
    manifest = json.loads(raw_manifest[0])
    if not isinstance(manifest, dict):
        raise ValueError("Update manifest must be an object.")
    if type(manifest.get("format")) is not int or manifest["format"] != 1 or not isinstance(manifest.get("version"), str):
        raise ValueError("Unsupported update manifest.")
    if not isinstance(manifest.get("files"), dict):
        raise ValueError("Update manifest files must be an object.")
    if set(manifest["files"]) != set(files):
        raise ValueError("Manifest does not match release contents.")
    for name, (body, _) in files.items():
        if hashlib.sha256(body).hexdigest() != manifest["files"][name]:
            raise ValueError(f"Checksum mismatch: {name}")
    return manifest, files


def ubuntu_series(root):
    for name in ("usr/lib/os-release.ubuntu", "etc/os-release"):
        path = root / name
        if path.exists():
            fields = dict(line.split("=", 1) for line in path.read_text().splitlines() if "=" in line)
            version = fields.get("VERSION_ID", "").strip('"')
            if version:
                return version
    return "unknown"


def safe_target(root, rel):
    target = root / rel
    if target.is_symlink() or any(parent.is_symlink() for parent in target.parents if parent != root):
        raise ValueError(f"Refusing symlink target: {rel}")
    return target


def atomic_write(path, body, mode):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".devos-update-", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(body)
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(tmp, mode)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def restore(root, backup, record):
    for rel, existed in reversed(list(record.items())):
        target = safe_target(root, rel)
        if existed:
            original = backup / rel
            atomic_write(target, original.read_bytes(), original.stat().st_mode & 0o777)
        elif target.exists():
            target.unlink()


def ensure_desktop_refresh_action(root, files):
    """Keep Plasma's desktop refresh action without replacing distro QML."""
    name = "overlay/usr/share/plasma/plasmoids/org.kde.desktopcontainment/contents/ui/FolderViewLayer.qml"
    if name in files:
        return
    try:
        target = safe_target(root, destination(name))
    except ValueError:
        return
    if not target.is_file():
        return
    try:
        source = target.read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        return
    pattern = re.compile(r"(?m)^([ \t]*property[ \t]+var[ \t]+sharedActions[ \t]*:[ \t]*\[)([^\]]*)(\])")
    match = pattern.search(source)
    if not match:
        return
    actions = re.findall(r"['\"]([^'\"]+)['\"]", match.group(2))
    if "refresh" in actions:
        return
    patched = (source[:match.start()] + match.group(1) + '"refresh", '
               + match.group(2).lstrip() + match.group(3) + source[match.end():])
    mode = target.stat().st_mode & 0o111
    files[name] = (patched.encode("utf-8"), mode)


def install(root, manifest, files, *, refresh_desktop=True):
    root = Path(root).resolve()
    files = dict(files)
    if refresh_desktop:
        ensure_desktop_refresh_action(root, files)
    # The chat window and its engine must come from the same release bundle.
    assistant = "components/assistant/assistant.py"
    if assistant in files and "components/assistant/engine.py" not in files:
        raise ValueError("Assistant update is incomplete: engine.py is required.")
    for name, (body, _) in files.items():
        if name.endswith(".py"):
            try:
                compile(body, name, "exec")
            except (SyntaxError, ValueError) as exc:
                raise ValueError(f"Invalid Python in update: {name}: {exc}") from exc
    if ubuntu_series(root) not in manifest.get("ubuntu_series", []):
        raise ValueError("This release needs a different Ubuntu base. Use devos update --os-upgrade first.")
    state = root / STATE
    safe_target(root, STATE)
    state.mkdir(parents=True, exist_ok=True)
    # Backups and replacement files coexist during installation. Refuse before
    # touching components if there is insufficient room for a recoverable update.
    needed = sum(len(body) for body, _ in files.values()) + 32 * 1024 * 1024
    for name in files:
        target = safe_target(root, destination(name))
        if target.is_file():
            needed += target.stat().st_size
    if shutil.disk_usage(state).free < needed:
        raise ValueError("Not enough free space for the update and rollback backup.")
    with tempfile.TemporaryDirectory(prefix="backup-", dir=state) as temp:
        backup = Path(temp)
        record = {}
        targets = [(destination(name), body, executable) for name, (body, executable) in files.items()]
        targets.append((STATE + "/installed.json", json.dumps({"version": manifest["version"]}).encode(), 0))
        for rel, _, _ in targets:
            target = safe_target(root, rel)
            if target.exists() and not target.is_file():
                raise ValueError(f"Not a regular file: {rel}")
            record[rel] = target.exists()
            if target.exists():
                saved = backup / rel
                saved.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(target, saved)
        try:
            for rel, body, executable in targets:
                atomic_write(root / rel, body, 0o755 if executable else 0o644)
            atomic_write(backup / "record.json", json.dumps(record).encode(), 0o600)
            atomic_write(backup / "ubuntu-series", ubuntu_series(root).encode(), 0o600)
            previous = state / "rollback"
            retired = state / "rollback-previous"
            if previous.exists():
                if retired.exists():
                    shutil.rmtree(retired)
                os.replace(previous, retired)
            try:
                os.replace(backup, previous)
            except BaseException:
                if retired.exists() and not previous.exists():
                    os.replace(retired, previous)
                raise
        except BaseException:
            restore(root, backup, record)
            raise
        shutil.rmtree(retired, ignore_errors=True)


def rollback(root):
    root = Path(root).resolve()
    backup = root / STATE / "rollback"
    if not backup.exists() and (backup.parent / "rollback-previous").is_dir():
        os.replace(backup.parent / "rollback-previous", backup)
    safe_target(root, STATE + "/rollback")
    if not (backup / "record.json").exists():
        raise ValueError("No previous component update is available to restore.")
    if (backup / "ubuntu-series").read_text() != ubuntu_series(root):
        raise ValueError("The Ubuntu base changed since this update. Install a compatible component release instead of restoring old files.")
    record = json.loads((backup / "record.json").read_text())
    for rel in record:
        if rel == STATE + "/installed.json":
            continue
        if rel.startswith("usr/local/share/devos/components/"):
            name = rel.removeprefix("usr/local/share/devos/")
        else:
            name = "overlay/" + rel
        if destination(name) != rel:
            raise ValueError("Invalid rollback record.")
    restore(root, backup, record)
    shutil.rmtree(backup)


def prepare_dependencies(files):
    # Fixed, locally reviewed prerequisites, never commands from a release manifest.
    required = list(KIDS_PACKAGES) if "components/kids/kids_mode.py" in files else []
    if "components/devos_dialogs.py" in files:
        required.extend(("qt5-style-kvantum", "qt6-style-kvantum"))
    if "components/clipboard/clipboard.py" in files:
        required.extend(("wl-clipboard", "xclip"))
    missing = []
    for package in required:
        check = subprocess.run(["dpkg-query", "-W", "-f=${db:Status-Status}", package],
                               capture_output=True, text=True)
        if check.returncode or check.stdout.strip() != "installed":
            missing.append(package)
    if missing:
        print("Installing the desktop libraries needed by this DevOS update…", flush=True)
        subprocess.run(["apt-get", "update", "-o", "APT::Update::Error-Mode=any"], check=True)
        subprocess.run(["apt-get", "install", "-y", "--no-install-recommends", *missing], check=True)


def refresh_enabled_features():
    # Refresh an already-enabled launcher; do not enable an unselected feature.
    entry = Path("/usr/local/share/applications/devos-web-winapp.desktop")
    if entry.is_file() and not entry.is_symlink():
        contents = entry.read_text()
        if "X-DevOS-WebApp=true" in contents and "Hidden=true" not in contents:
            feature_dir = Path(__file__).resolve().parents[1] / "features"
            sys.path.insert(0, str(feature_dir))
            import features_cli
            feature = features_cli.catalog.feature("winapp")
            entry.write_text(features_cli.webapp_entry(feature))
    state = Path("/etc/devos/modesty.json")
    if state.exists():
        settings = json.loads(state.read_text())
        if settings.get("enabled"):
            mode = settings.get("mode", "women")
            if mode not in ("women", "people"):
                raise ValueError("Unknown saved Modesty Filter mode; open its settings to refresh it.")
            command = ["/usr/local/bin/devos-modesty", "enable", "--mode", mode]
            if settings.get("locked", False):
                command.append("--locked")
            if settings.get("shield_videos", False):
                command.append("--shield-videos")
            if not settings.get("lock_private_modes", True):
                command.append("--keep-incognito")
            subprocess.run(command, check=True)
    print("Sign out and back in to load new desktop shortcuts. Restart browsers to load the refreshed filter.")


def update(version=None, check=False):
    info = release(version)
    assets = {item["name"]: item["browser_download_url"] for item in info.get("assets", [])}
    if ASSET not in assets or ASSET + ".sha256" not in assets:
        raise ValueError("This GitHub release has no DevOS update bundle. A maintainer must publish one first.")
    state = Path("/") / STATE
    installed = json.loads((state / "installed.json").read_text()) if (state / "installed.json").exists() else {}
    tag = info["tag_name"]
    print(f"Latest release: {tag}. Installed component release: {installed.get('version', 'not recorded')}.")
    pending_refresh = state / "refresh-pending"
    if check:
        return
    if installed.get("version") == tag:
        if pending_refresh.exists():
            refresh_enabled_features()
            pending_refresh.unlink()
        return
    words = fetch(assets[ASSET + ".sha256"], 4096).decode().split()
    checksum = words[0] if words else ""
    data = fetch(assets[ASSET])
    if not re.fullmatch(r"[a-fA-F0-9]{64}", checksum) or hashlib.sha256(data).hexdigest() != checksum.lower():
        raise ValueError("Release download checksum mismatch.")
    # Detached signature: required when both the release asset and a pinned key exist.
    sig_name = ASSET + SIG_ASSET_SUFFIX
    pubkey = pinned_pubkey()
    if sig_name in assets and pubkey is not None:
        signature = fetch(assets[sig_name], 64 * 1024)
        verify_detached_signature(data, signature, pubkey)
    elif pubkey is not None and sig_name not in assets:
        raise ValueError(
            "This system has a pinned DevOS update key, but the release has no detached signature (.sig)."
        )
    manifest, files = unpack(data)
    if manifest["version"] != tag:
        raise ValueError("Release tag and bundle version differ.")
    if ubuntu_series(Path("/")) not in manifest.get("ubuntu_series", []):
        raise ValueError("This release needs a different Ubuntu base. Use devos update --os-upgrade first.")
    prepare_dependencies(files)
    pending_refresh.touch()
    install(Path("/"), manifest, files)
    try:
        refresh_enabled_features()
        pending_refresh.unlink()
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        print(f"Component files were updated, but feature refresh needs attention: {exc}", file=sys.stderr)
        print("Rerun sudo devos-modesty enable with your saved mode to refresh the browser filter.", file=sys.stderr)
        return 1
    print(f"DevOS components updated to {tag}. Reopen DevOS applications to use the update.")


def main(argv=None):
    parser = argparse.ArgumentParser(description="Update DevOS from stable GitHub releases")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--check", action="store_true", help="Check without changing anything")
    modes.add_argument("--rollback", action="store_true", help="Restore files from the previous DevOS component update")
    parser.add_argument("--version", help="Install a specific published release tag")
    modes.add_argument("--os-upgrade", action="store_true", help="Launch the separate Ubuntu LTS upgrade")
    args = parser.parse_args(argv)
    if (args.os_upgrade or args.rollback) and args.version:
        parser.error("--version selects a DevOS component release; it cannot be combined with --os-upgrade")
    if args.os_upgrade:
        helper = Path(__file__).resolve().parents[2] / "build/includes.chroot/usr/local/sbin/devos-upgrade-os"
        if not helper.exists():
            helper = Path("/usr/local/sbin/devos-upgrade-os")
        return subprocess.call(["sudo", "bash", str(helper)])
    if not args.check and os.geteuid() != 0:
        return subprocess.call(["sudo", sys.executable, str(Path(__file__).resolve()), *(argv if argv is not None else sys.argv[1:])])
    try:
        if args.check:
            update(args.version, check=True)
        else:
            state = Path("/") / STATE
            state.mkdir(parents=True, exist_ok=True)
            with (state / "update.lock").open("w") as lock:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                if args.rollback:
                    rollback(Path("/"))
                    print("Previous DevOS component files restored. Reopen DevOS applications.")
                else:
                    return update(args.version) or 0
    except (OSError, ValueError, KeyError, tarfile.TarError, subprocess.CalledProcessError) as exc:
        print(f"Update stopped: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
