#!/usr/bin/env bash
# Explicit, content-pinned deployment of the reviewed component snapshot.
# The normal signed-release updater and its pinned key remain unchanged.
set -euo pipefail
if [ "$(id -u)" -eq 0 ]; then
    echo 'Run as your desktop user; sudo is requested for installation.' >&2
    exit 1
fi
version=v26.04.3-audit.1
expected=ff2cd5bd2d304571ebf067f0c26e6bb9ff113815b75f5a228d4c8b004ff26587
work="$(mktemp -d /tmp/devos-live-update.XXXXXXXX)"
trap 'rm -rf -- "$work"' EXIT
curl -fLsS --retry 2 --proto '=https' --tlsv1.2 \
    "https://github.com/imranbru99/DevOS/releases/download/$version/devos-update.tar.gz" \
    -o "$work/bundle.tar.gz"
printf '%s  %s\n' "$expected" "$work/bundle.tar.gz" | sha256sum --check --status
# The root process rechecks the pinned digest before executing any bundle code.
sudo /usr/bin/python3 - "$work/bundle.tar.gz" "$expected" "$version" <<'PY'
import fcntl
import hashlib
import io
from pathlib import Path
import subprocess
import sys
import tarfile
import types

path, expected, version = sys.argv[1:]
with open(path, 'rb') as stream:
    data = stream.read(128 * 1024 * 1024 + 1)
if len(data) > 128 * 1024 * 1024 or hashlib.sha256(data).hexdigest() != expected:
    raise SystemExit('The update checksum differs; nothing was installed.')
with tarfile.open(fileobj=io.BytesIO(data), mode='r:gz') as archive:
    member = archive.getmember('components/updater/updater.py')
    if not member.isfile() or member.size > 1024 * 1024:
        raise SystemExit('Invalid updater in bundle.')
    source = archive.extractfile(member).read()
updater = types.ModuleType('devos_live_updater')
updater.__file__ = '/usr/local/share/devos/components/updater/updater.py'
exec(compile(source, updater.__file__, 'exec'), updater.__dict__)
manifest, files = updater.unpack(data)
if manifest['version'] != version:
    raise SystemExit('The update version differs; nothing was installed.')
root = Path('/')
if updater.ubuntu_series(root) not in manifest['ubuntu_series']:
    raise SystemExit('Unsupported OS base; this component update does not upgrade Ubuntu.')
state = updater.safe_target(root, updater.STATE)
state.mkdir(parents=True, exist_ok=True)
with (state/'update.lock').open('w') as lock:
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    updater.prepare_dependencies(files)
    updater.install(root, manifest, files)
    subprocess.run(['systemctl', 'daemon-reload'], check=True)
    # daemon-reload updates resource policy without restarting the AI model.
    # Reset only the exact old quotas; preserve explicit administrator limits.
    for unit, old in [('devos-ai-core.service', '750ms'), ('devos-agents.slice', '850ms')]:
        result = subprocess.run(['systemctl', 'show', unit, '-p', 'CPUQuotaPerSecUSec', '--value'],
                                capture_output=True, text=True)
        if result.returncode == 0 and result.stdout.strip() == old:
            subprocess.run(['systemctl', 'set-property', '--runtime', unit, 'CPUQuota=infinity'], check=True)
    try:
        updater.refresh_enabled_features()
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        print('Files installed; optional feature refresh needs attention:', error)
print('Installed', version, 'with rollback backup.')
PY
systemctl --user daemon-reload
# Refresh only already-running background helpers; never restart the desktop,
# browsers, AI engine, network or user applications.
for unit in devos-browser-profiles.service devos-agent-endurance.service devos-quick-selection.service devos-islamic.service; do
    if systemctl --user is-active --quiet "$unit"; then
        systemctl --user restart "$unit"
    fi
done
if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database "$HOME/.local/share/applications" >/dev/null 2>&1 || true
fi
printf '\nUpdate complete. Reopen DevOS apps when convenient to load their new code.\n'
printf 'Rollback: sudo devos-update --rollback\nNo desktop restart or reboot was requested.\n'
