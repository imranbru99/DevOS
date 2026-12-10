"""Launch the Microsoft Windows App PWA in a dedicated browser profile."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import shutil
import shlex
import subprocess
import time

URL = "https://windows.cloud.microsoft/"
WM_CLASS = "chrome-windows.cloud.microsoft__-Default"
WINDOWS_APP_ID = "ikpngljipehikgkhoejokmkciamanopi"
# Chrome includes the profile's basename in its desktop filenames.
WINDOWS_APP_PROFILE = "DevOS Windows App"
# Keep window.open() / Cloud PC / Microsoft login inside the same app container.
PWA_NAV = "PwaNavigationCapturing:aux_context_keep_same_container/true"
BASE_FEATURES = f"{PWA_NAV},PointerLockOptions,KeyboardLock,OverlayScrollbar"


def browser_binary():
    # Prefer Chrome (diverted wrapper injects PWA_NAV on every start). Edge is
    # second — it has no equivalent divert and often falls back to --app=URL.
    prefer = (os.environ.get("DEVOS_WINDOWS_APP_BROWSER") or "chrome").strip().lower()
    chrome_first = (
        ("chrome", shutil.which("google-chrome-stable")),
        ("chrome", shutil.which("google-chrome")),
        ("chrome", "/opt/google/chrome/google-chrome"),
        ("chrome", "/opt/google/chrome/chrome"),
        ("edge", "/opt/microsoft/msedge/msedge"),
        ("edge", shutil.which("microsoft-edge-stable")),
        ("edge", shutil.which("microsoft-edge")),
        ("chromium", shutil.which("chromium")),
    )
    edge_first = (
        ("edge", "/opt/microsoft/msedge/msedge"),
        ("edge", shutil.which("microsoft-edge-stable")),
        ("edge", shutil.which("microsoft-edge")),
        ("chrome", shutil.which("google-chrome-stable")),
        ("chrome", shutil.which("google-chrome")),
        ("chrome", "/opt/google/chrome/google-chrome"),
        ("chrome", "/opt/google/chrome/chrome"),
        ("chromium", shutil.which("chromium")),
    )
    candidates = edge_first if prefer in ("edge", "msedge", "microsoft-edge") else chrome_first
    for family, candidate in candidates:
        if candidate and Path(candidate).is_file() and os.access(candidate, os.X_OK):
            return family, str(candidate)
    raise OSError("Install Google Chrome or Microsoft Edge to open Windows App.")


def profile_dir(family: str) -> Path:
    base = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share"))
    profile = base / "devos/windows-app" / family
    profile.mkdir(parents=True, exist_ok=True, mode=0o700)
    profile.chmod(0o700)
    return profile


def applications_dir() -> Path:
    return Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share")) / "applications"


def config_dir() -> Path:
    return Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "devos"


def pinned_pwa_registration() -> tuple[str | None, str | None]:
    """Optional user-selected Chrome PWA registration (app_id, profile)."""
    pin = config_dir() / "windows-app-pwa"
    try:
        lines = pin.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return None, None
    app_id = lines[0].strip() if len(lines) >= 1 else ""
    profile = lines[1].strip() if len(lines) >= 2 else ""
    if re.fullmatch(r"[a-p]{32}", app_id) and re.fullmatch(r"(Default|Profile [0-9]+)", profile):
        return app_id, profile
    return None, None


def ensure_pwa_icon_mapping(app_id: str | None) -> Path | None:
    """Map Chrome's crx_<app_id> WM_CLASS to Windows App's icon and launcher.

    When Chrome is already open, Chromium ignores --class= on a new PWA window
    and sets WM_CLASS to crx_<app_id>.Google-chrome. Without a StartupWMClass
    matching crx_<app_id>, Plasma falls back to google-chrome.desktop and shows
    the Chrome icon instead of Windows App.
    """
    if not app_id or not re.fullmatch(r"[a-z0-9]{32}", app_id):
        return None
    apps = applications_dir()
    try:
        apps.mkdir(parents=True, exist_ok=True)
    except OSError:
        return None
    path = apps / f"devos-winapp-crx-{app_id}.desktop"
    content = (
        "[Desktop Entry]\n"
        "Type=Application\n"
        "Name=Windows App\n"
        "GenericName=Microsoft Cloud PC\n"
        "Comment=Windows 365, Azure Virtual Desktop and remote apps\n"
        "Exec=/usr/local/bin/devos-windows-app\n"
        "Icon=devos-web-winapp\n"
        f"StartupWMClass=crx_{app_id}\n"
        "Terminal=false\n"
        "NoDisplay=true\n"
        "Categories=Network;Office;\n"
        "X-DevOS-WebApp=true\n"
        "X-DevOS-WindowsAppIdentity=true\n"
    )
    try:
        if path.is_file() and path.read_text(encoding="utf-8", errors="replace") == content:
            return path
        path.write_text(content, encoding="utf-8")
    except OSError:
        return None
    return path


def everyday_browser_profiles() -> list[Path]:
    home = Path.home()
    return [
        home / ".config/google-chrome",
        home / ".config/chromium",
        home / ".config/microsoft-edge",
        home / ".config/microsoft-edge-stable",
    ]


def _app_id_from_desktop(text: str, filename: str = "") -> str | None:
    low = text.lower()
    if "windows.cloud.microsoft" not in low and "windows app" not in low:
        return None
    m = re.search(r"--app-id=([a-z0-9]{32})", text)
    if m:
        return m.group(1)
    # Updates rewrite Exec to devos-windows-app and drop --app-id. The id is
    # still the chrome-<id>-Default.desktop filename Chrome created.
    fm = re.fullmatch(r"chrome-([a-p]{32})(?:-Default|-Profile_\d+|-DevOS_Windows_App)?\.desktop", filename)
    return fm.group(1) if fm else None


def _app_id_from_preferences(profile: Path) -> str | None:
    for name in ("Preferences", "Secure Preferences"):
        pref = profile / "Default" / name
        if not pref.is_file():
            continue
        try:
            data = json.loads(pref.read_text(encoding="utf-8", errors="replace"))
        except (OSError, json.JSONDecodeError):
            continue
        blob = json.dumps(data)
        if "windows.cloud.microsoft" not in blob:
            continue
        for m in re.finditer(r'"app_id"\s*:\s*"([a-z0-9]{32})"', blob):
            return m.group(1)
        for m in re.finditer(r'"([a-z0-9]{32})"[^}]{0,240}windows\.cloud\.microsoft', blob):
            return m.group(1)
        for m in re.finditer(r'windows\.cloud\.microsoft[^}]{0,240}"([a-z0-9]{32})"', blob):
            return m.group(1)
    return None


def discover_app_id(profile: Path | None = None) -> str | None:
    """Find a Chromium/Edge PWA app id for windows.cloud.microsoft."""
    pinned = os.environ.get("DEVOS_WINDOWS_APP_ID", "").strip()
    if re.fullmatch(r"[a-z0-9]{32}", pinned):
        return pinned

    if profile is None:
        pinned_id, _pinned_profile = pinned_pwa_registration()
        if pinned_id:
            return pinned_id

    apps = applications_dir()
    if apps.is_dir():
        for entry in sorted(apps.glob("chrome-*-Default.desktop")) + sorted(apps.glob("chrome-*.desktop")):
            try:
                text = entry.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            found = _app_id_from_desktop(text, entry.name)
            if found:
                return found

    candidates: list[Path] = []
    if profile is not None:
        candidates.append(profile)
    else:
        candidates.extend(everyday_browser_profiles())
        for family in ("chrome", "edge", "chromium"):
            candidates.append(
                Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share"))
                / "devos/windows-app"
                / family
            )

    seen: set[Path] = set()
    for prof in candidates:
        try:
            key = prof.resolve()
        except OSError:
            key = prof
        if key in seen or not prof.is_dir():
            continue
        seen.add(key)
        found = _app_id_from_preferences(prof)
        if found:
            return found
    return None


def focus_existing_window(app_id: str | None = None, *, browser_pid: int | None = None) -> bool:
    """Raise an already-open Windows App window if one exists.

    A Chrome or installer process that merely mentions the portal is not a
    window, and Chrome shares one process id across windows. Match a mapped
    window only.
    """
    if not shutil.which("wmctrl"):
        return False
    try:
        listing = subprocess.check_output(
            ["wmctrl", "-lxp" if browser_pid is not None else "-lx"], text=True, timeout=3,
        )
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired, OSError):
        return False
    expected_classes = [WM_CLASS.casefold()]
    if app_id and re.fullmatch(r"[a-z0-9]{32}", app_id):
        expected_classes.append(f"crx_{app_id}".casefold())
    for line in listing.splitlines():
        parts = line.split(None, 5 if browser_pid is not None else 4)
        if browser_pid is not None:
            if len(parts) < 4 or parts[2] != str(browser_pid):
                continue
            del parts[2]
        if len(parts) < 3:
            continue
        wid = parts[0]
        # wmctrl -lx: id, desktop, WM_CLASS, host, title. Titles are not
        # identity: a regular browser tab or terminal may mention Windows App.
        window_class = parts[2].casefold()
        matched_class = any(
            window_class == expected
            or window_class.startswith(expected + ".")
            or window_class.endswith("." + expected)
            for expected in expected_classes
        )
        if not matched_class:
            continue
        title = parts[4].strip().casefold() if len(parts) > 4 else ""
        # --class can be inherited by normal tabs in the shared Chrome process.
        # The user's Facebook window had exactly our resource class. Reject
        # browser chrome, then inspect its role rather than trusting class alone.
        if title.endswith((" - google chrome", " — google chrome", " - chromium", " - microsoft edge")):
            continue
        role = None
        if shutil.which("xprop"):
            try:
                properties = subprocess.check_output(["xprop", "-id", wid, "WM_WINDOW_ROLE"],
                                                     text=True, timeout=2)
                match = re.search(r'WM_WINDOW_ROLE[^=]*=\s*"([^"]+)"', properties)
                role = match.group(1).casefold() if match else None
            except (OSError, subprocess.CalledProcessError, subprocess.TimeoutExpired):
                pass
        if role == "browser":
            continue
        is_crx_winapp = bool(
            app_id and (
                window_class.startswith(f"crx_{app_id}".casefold() + ".")
                or window_class == f"crx_{app_id}".casefold()
            )
        )
        if not is_crx_winapp and role not in ("pop-up", "app") and not title.startswith(("windows app", "microsoft windows app")):
            continue
        try:
            result = subprocess.run(["wmctrl", "-ia", wid], check=False, timeout=3)
            if result.returncode == 0:
                return True
        except (OSError, subprocess.TimeoutExpired):
            continue
    return False


def _chrome_extra() -> list[str]:
    extra = ["--no-first-run", "--no-default-browser-check"]
    if os.environ.get("XDG_SESSION_TYPE") == "wayland" or os.environ.get("WAYLAND_DISPLAY"):
        extra.append("--disable-features=WaylandFractionalScaleV1")
    flags = os.environ.get("DEVOS_PWA_CHROME_FLAGS", "").strip()
    if flags:
        extra.extend(flags.split())
    return extra


def launch_via_default_pwa(app_id: str, profile_directory: str | None = None) -> list[str]:
    """Installed Windows App in the everyday Chrome profile — Cloud PC stays in-window."""
    _family, binary = browser_binary()
    pinned_id, pinned_profile = pinned_pwa_registration()
    if profile_directory:
        profile_args = [f"--profile-directory={profile_directory}"]
    elif pinned_id == app_id and pinned_profile:
        profile_args = [f"--profile-directory={pinned_profile}"]
    else:
        profile_args = ["--profile-directory=Default"]
        # App registrations belong to a particular browser profile. Never send an
        # id discovered in Profile 2 or a private data directory to Default.
        for entry in sorted(applications_dir().glob(f"chrome-{app_id}-*.desktop")):
            try:
                text = entry.read_text(encoding="utf-8")
                exec_line = next((line[5:] for line in text.splitlines() if line.startswith("Exec=")), "")
                args = shlex.split(exec_line)
            except (OSError, ValueError):
                continue
            match = re.fullmatch(r"chrome-[a-z0-9]{32}-(Default|Profile_\d+)\.desktop", entry.name)
            directory = next((a for a in args if a.startswith("--profile-directory=")), None)
            if directory is None and match:
                directory = "--profile-directory=" + match.group(1).replace("_", " ")
            data_dir = next((a for a in args if a.startswith("--user-data-dir=")), None)
            if directory:
                profile_args = ([data_dir] if data_dir else []) + [directory]
                break
    return [
        binary,
        *_chrome_extra(),
        *profile_args,
        f"--class={WM_CLASS}",
        f"--enable-features={BASE_FEATURES}",
        f"--app-id={app_id}",
    ]


def allow_plain_app_url() -> bool:
    return os.environ.get("DEVOS_WINDOWS_APP_ALLOW_PLAIN_APP", "").strip().lower() in (
        "1",
        "true",
        "yes",
    )


def launch_command(app_id: str | None = None, *, isolated: bool = True):
    family, binary = browser_binary()
    profile = profile_dir(family) if isolated else None
    if app_id is None and profile is not None:
        app_id = discover_app_id(profile)
    if app_id is None:
        app_id = discover_app_id(None)

    # Prefer the everyday Chrome/Edge PWA when we have an id and isolation is
    # not forced — that is the only reliable Cloud PC / login window path.
    force_isolated = os.environ.get("DEVOS_WINDOWS_APP_ISOLATED", "").strip() in ("1", "true", "yes")
    if app_id and not force_isolated:
        return launch_via_default_pwa(app_id)

    cmd = [
        binary,
        *_chrome_extra(),
        f"--class={WM_CLASS}",
        f"--enable-features={BASE_FEATURES}",
        "--enable-gpu-rasterization",
        "--enable-zero-copy",
        "--ozone-platform-hint=auto",
    ]
    if profile is not None:
        cmd[1:1] = [
            f"--user-data-dir={profile}",
            "--profile-directory=Default",
        ]
    else:
        cmd.append("--profile-directory=Default")

    if app_id:
        cmd.append(f"--app-id={app_id}")
    elif allow_plain_app_url() or force_isolated:
        # Setup / forced isolation only. Plain --app= shows a URL bar on
        # login.microsoftonline.com — never use for normal launches.
        cmd.append(f"--app={URL}")
    else:
        # Caller must install the PWA first (open_isolated waits for --app-id).
        cmd.append(f"--app-id=pending")
    return cmd


def _spawn(cmd: list[str]):
    if any(a == "--app-id=pending" for a in cmd):
        raise OSError("Windows App PWA is not installed yet.")
    state = Path(os.environ.get("XDG_STATE_HOME", Path.home() / ".local/state")) / "devos"
    state.mkdir(parents=True, exist_ok=True)
    fd = os.open(state / "windows-app-browser.log", os.O_CREAT | os.O_APPEND | os.O_WRONLY, 0o600)
    env = os.environ.copy()
    # Same Chromium+KDE trap as the main browser: colorreload-gtk-module SIGSEGVs
    # on theme/palette changes. Keep Windows App isolated from those modules.
    # Skip the Chrome profile sync: it hides this menu entry and wipes icons.
    # Mark this process as Windows App so Chrome wrapper rules (User-Agent
    # overrides, aggressive renderer limits) never alter Cloud PC login.
    env["DEVOS_SKIP_CHROME_SYNC"] = "1"
    env["DEVOS_WINDOWS_APP_LAUNCH"] = "1"
    env["CHROME_DESKTOP"] = "devos-web-winapp.desktop"
    env["GTK_MODULES"] = ""
    env["GTK3_MODULES"] = ""
    env.pop("LOADED_GTK_MODULES", None)
    for key in ("CHROME_WRAPPER", "CHROME_USER_DATA_DIR", "CHROME_EXTRA_FLAGS", "CHROMIUM_FLAGS"):
        env.pop(key, None)
    with os.fdopen(fd, "a") as log:
        # Mark each actual spawn so a fresh failure can be distinguished from
        # old Chromium warnings. Do not record URLs, tokens or arbitrary flags.
        profile = next((a.split("=", 1)[1] for a in cmd if a.startswith("--profile-directory=")), "default")
        app_id = next((a.split("=", 1)[1] for a in cmd if a.startswith("--app-id=")), "portal-window")
        container = "dedicated" if any(a.startswith("--user-data-dir=") for a in cmd) else "shared"
        log.write("\n[DevOS Windows App %s] launch browser=%s profile=%s app=%s container=%s\n" %
                  (time.strftime("%Y-%m-%dT%H:%M:%S%z"), Path(cmd[0]).name, profile, app_id, container))
        log.flush()
        return subprocess.Popen(
            cmd,
            stdin=subprocess.DEVNULL,
            stdout=log,
            stderr=log,
            start_new_session=True,
            env=env,
        )


def _wait_for_pwa_install(timeout_s: float = 45.0) -> str | None:
    """Chrome force-installs policy PWAs only while a real window is open."""
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        found = discover_app_id(None)
        if found:
            return found
        time.sleep(0.5)
    return None


def _portal_command() -> list[str]:
    """App window for the portal when a PWA id is not ready yet."""
    family, binary = browser_binary()
    force_isolated = os.environ.get("DEVOS_WINDOWS_APP_ISOLATED", "").strip() in ("1", "true", "yes")
    cmd = [
        binary,
        *_chrome_extra(),
        f"--class={WM_CLASS}",
        f"--enable-features={BASE_FEATURES}",
        f"--app={URL}",
        "--window-size=1280,800",
    ]
    if force_isolated:
        profile = profile_dir(family)
        cmd[1:1] = [f"--user-data-dir={profile}", "--profile-directory=Default"]
    else:
        cmd.insert(1, "--profile-directory=Default")
    return cmd


def open_via_devos_pwa() -> bool:
    """Use the same installer path as other DevOS web apps (Office, Outlook…)."""
    # devos-pwa used to exec this launcher, which started devos-pwa again.
    if os.environ.get("DEVOS_WINDOWS_APP_IN_PWA") == "1":
        return False
    pwa = shutil.which("devos-pwa")
    if not pwa:
        return False
    try:
        browser_binary()
    except OSError:
        return False
    names = "Windows App|Microsoft Windows App"
    desktop = "devos-web-winapp.desktop"
    env = os.environ.copy()
    env["GTK_MODULES"] = ""
    env["GTK3_MODULES"] = ""
    env.pop("LOADED_GTK_MODULES", None)
    env["DEVOS_WINDOWS_APP_IN_PWA"] = "1"
    env["DEVOS_WINDOWS_APP_PARENT"] = "1"
    subprocess.Popen(
        [pwa, URL, names, desktop],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
        env=env,
    )
    return True


def _notify(message: str) -> None:
    if shutil.which("kdialog"):
        subprocess.Popen(
            ["kdialog", "--title", "Windows App", "--sorry", message],
            start_new_session=True,
        )
    elif shutil.which("notify-send"):
        subprocess.Popen(
            ["notify-send", "-a", "DevOS", "Windows App", message],
            start_new_session=True,
        )


def restore_menu_entry() -> None:
    """Remove a user shortcut that marks Windows App deleted.

    ~/.local/share/applications overrides /usr/share. The PWA installer used to
    write Hidden=true there, so the menu still showed a cached icon that would
    not open.
    """
    path = applications_dir() / "devos-web-winapp.desktop"
    try:
        if path.is_symlink():
            return
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return
    if "Hidden=true" not in text and "NoDisplay=true" not in text and (
        "Exec=/usr/local/bin/devos-windows-app" in text.splitlines()
    ):
        return
    try:
        if "Exec=" not in text:
            path.unlink()
        else:
            kept = [
                "Exec=/usr/local/bin/devos-windows-app" if line.startswith("Exec=") else line
                for line in text.splitlines()
                if line.strip() not in {"Hidden=true", "NoDisplay=true", "X-DevOS-Hidden=true"}
            ]
            path.write_text("\n".join(kept).rstrip() + "\n", encoding="utf-8")
    except OSError:
        return
    for cmd in ("kbuildsycoca6", "kbuildsycoca5"):
        if shutil.which(cmd):
            subprocess.Popen(
                [cmd],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )
            break


def dedicated_browser():
    family, executable = browser_binary()
    if family == "chrome":
        # Use the vendor launcher (possibly diverted by DevOS) or official binary.
        for path in (Path("/opt/google/chrome/google-chrome.devos-real"), Path("/opt/google/chrome/chrome")):
            if path.is_file() and os.access(path, os.X_OK):
                executable = str(path)
                break
    return family, executable


def _dedicated_app_id(data_dir: Path) -> str | None:
    resources = data_dir / WINDOWS_APP_PROFILE / "Web Applications" / "Manifest Resources"
    pinned_id, _ = pinned_pwa_registration()
    for app_id in (WINDOWS_APP_ID, pinned_id):
        if app_id and (resources / app_id).is_dir():
            return app_id
    for entry in sorted(applications_dir().glob("chrome-*-DevOS_Windows_App.desktop")):
        try:
            text = entry.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        app_id = _app_id_from_desktop(text, entry.name)
        if app_id and (resources / app_id).is_dir():
            return app_id
    return None


def _dedicated_browser_pid(data_dir: Path) -> int | None:
    try:
        lock = os.readlink(data_dir / "SingletonLock")
        pid = int(lock.rsplit("-", 1)[-1])
    except (OSError, ValueError):
        return None
    if pid <= 0:
        return None
    try:
        args = Path(f"/proc/{pid}/cmdline").read_bytes().split(b"\0")
    except OSError:
        return None
    return pid if os.fsencode(f"--user-data-dir={data_dir}") in args else None


def open_isolated(*, setup: bool = False):
    restore_menu_entry()
    family, executable = dedicated_browser()
    # Keep the new process independent of both personal Chrome and earlier
    # experimental Windows App launches in the parent directory.
    data_dir = profile_dir(family) / "session"
    data_dir.mkdir(mode=0o700, exist_ok=True)
    data_dir.chmod(0o700)
    app_id = _dedicated_app_id(data_dir)
    command = [
        executable,
        f"--user-data-dir={data_dir}",
        f"--profile-directory={WINDOWS_APP_PROFILE}",
        "--no-first-run",
        "--no-default-browser-check",
        "--ozone-platform=x11",
        f"--class={WM_CLASS}",
        f"--enable-features={BASE_FEATURES}",
    ]
    if setup or not app_id:
        _notify(
            "Set up Windows App in the dedicated browser window. Install the official app from "
            "the browser menu if it has not already been installed. Then close the setup window "
            "and open Windows App from the DevOS menu."
        )
        return _spawn([*command, "--new-window", URL])

    ensure_pwa_icon_mapping(app_id)
    browser_pid = _dedicated_browser_pid(data_dir)
    if browser_pid is not None and focus_existing_window(app_id, browser_pid=browser_pid):
        return None
    return _spawn([*command, f"--app-id={app_id}"])


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--setup", action="store_true", help="Open the official app installation page")
    args = parser.parse_args(argv)
    try:
        open_isolated(setup=args.setup)
    except OSError as err:
        _notify(str(err))
        print(f"Windows App: {err}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
