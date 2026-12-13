#!/usr/bin/env bash
# Install the safe launcher without touching open browsers or profile data.
set -euo pipefail
revision="${1:?Pass the published Git revision}"
case "$revision" in *[!a-zA-Z0-9._/-]*) echo 'Invalid Git revision' >&2; exit 2 ;; esac
work="$(mktemp -d /tmp/devos-chrome-stability.XXXXXX)"
trap 'rm -rf -- "$work"' EXIT
base="https://raw.githubusercontent.com/imranbru99/DevOS/${revision}"
download=(curl -fLsS --proto '=https' --tlsv1.2)
"${download[@]}" "$base/build/includes.chroot/usr/local/bin/devos-browser" -o "$work/devos-browser"
"${download[@]}" "$base/build/includes.chroot/usr/local/lib/devos/chrome-app-windows" -o "$work/chrome-app-windows"
"${download[@]}" "$base/tools/collect-chrome-crash-report.sh" -o "$work/devos-chrome-crash-report"
"${download[@]}" "$base/components/cloudpc/browser_launch.py" -o "$work/browser_launch.py"
/usr/bin/python3 -m py_compile "$work/browser_launch.py"
for file in devos-browser chrome-app-windows devos-chrome-crash-report; do
    bash -n "$work/$file"
done
sudo /usr/bin/python3 - "$work" <<'PY'
from pathlib import Path
import subprocess
import sys
import tempfile

source = Path(sys.argv[1])
files = {
    Path('/usr/local/bin/devos-browser'): 'devos-browser',
    Path('/usr/local/lib/devos/chrome-app-windows'): 'chrome-app-windows',
    Path('/usr/local/bin/devos-chrome-crash-report'): 'devos-chrome-crash-report',
}
windows_app = Path('/usr/local/share/devos/components/cloudpc/browser_launch.py')
if windows_app.is_file():
    files[windows_app] = 'browser_launch.py'
chrome = Path('/opt/google/chrome/google-chrome')
real = chrome.with_name(chrome.name + '.devos-real')
diverted = subprocess.check_output(['/usr/bin/dpkg-divert', '--truename', str(chrome)], text=True).strip()
if diverted == str(real):
    if not real.is_file() or b'# DEVOS-APP-WINDOWS\n' not in chrome.read_bytes().splitlines(keepends=True)[:4]:
        sys.exit('The live Chrome diversion is not a recognized DevOS launcher. Update stopped.')
    files[chrome] = 'chrome-app-windows'
elif diverted != str(chrome):
    sys.exit('Chrome has a different package diversion. Update stopped.')

def write(path, data, mode):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.devos-chrome-', dir=path.parent) as directory:
        temp = Path(directory) / path.name
        temp.write_bytes(data)
        temp.chmod(mode)
        temp.replace(path)

state = Path('/var/lib/DevOS/chrome-stability')
state.mkdir(parents=True, exist_ok=True)
backup = Path(tempfile.mkdtemp(prefix='backup-', dir=state))
updates = []
for target, name in files.items():
    if target.resolve() != target:
        sys.exit(f'Refusing symlink launcher path: {target}')
    old = (target.read_bytes(), target.stat().st_mode & 0o777) if target.exists() else None
    if old:
        write(backup / target.relative_to('/'), *old)
    mode = 0o644 if target == windows_app else 0o755
    updates.append((target, (source / name).read_bytes(), mode, old))

applied = []
try:
    for target, data, mode, old in updates:
        write(target, data, mode)
        applied.append((target, old))
except OSError:
    for target, old in reversed(applied):
        if old:
            write(target, *old)
        else:
            target.unlink()
    raise
print(f'Chrome launchers updated. Backup: {backup}')
PY
printf 'Save browser work, then fully exit and reopen Chrome to start with the new launcher.\n'
/usr/local/bin/devos-chrome-crash-report "${2:-2 hours ago}" "${3:-now}"
