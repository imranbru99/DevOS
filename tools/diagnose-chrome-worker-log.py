#!/usr/bin/env python3
"""Read-only worker-failure summary and local extension-name resolution."""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
import re

LIMIT = 4 * 1024 * 1024
FAILURE = re.compile(r'DidStartWorkerFail ([a-p]{32}): (\d+)')


def extension_names(root, ids):
    rows = {}
    if not root.is_dir(): return rows
    profiles = [root/'Default'] + list(root.glob('Profile *'))
    for profile in profiles:
        if not profile.is_dir(): continue
        for identity in ids:
            manifests = list((profile/'Extensions'/identity).glob('*/manifest.json'))
            if not manifests: continue
            try:
                path = max(manifests, key=lambda p: p.stat().st_mtime)
                data = json.loads(path.read_text(encoding='utf-8'))
                if not isinstance(data, dict): continue
                name = str(data.get('name', identity))
                key = re.fullmatch(r'__MSG_([A-Za-z0-9_]+)__', name)
                if key:
                    locale = str(data.get('default_locale', 'en'))
                    if re.fullmatch(r'[A-Za-z0-9_-]+', locale):
                        messages = json.loads((path.parent/'_locales'/locale/'messages.json').read_text(encoding='utf-8'))
                        entry = messages.get(key.group(1), {}) if isinstance(messages, dict) else {}
                        if isinstance(entry, dict):
                            name = str(entry.get('message', name))
                rows.setdefault(identity, []).append({'profile': profile.name, 'name': name[:160],
                                                      'version': str(data.get('version', ''))[:50]})
            except (OSError, ValueError, TypeError): continue
    return rows


def summarize(path, root):
    with path.open('rb') as handle:
        length = path.stat().st_size
        handle.seek(max(0, length-LIMIT))
        text = handle.read(LIMIT).decode('utf-8', errors='replace')
    failures = Counter(FAILURE.findall(text))
    names = extension_names(root, {identity for identity, _ in failures})
    return {'log': path.name, 'tail_only': length > LIMIT,
            'worker_failure_count': sum(failures.values()),
            'extensions': [{'id': identity, 'status_code': int(code), 'count': count,
                            'installed': names.get(identity, [])}
                           for (identity, code), count in failures.most_common()],
            'crashpad_snapshot_warning_count': sum(1 for line in text.splitlines() if 'crashpad/' in line and 'ERROR:' in line),
            'fatal_marker_count': len(re.findall(r'FATAL|Received signal|Segmentation fault', text)),
            'conclusion': 'Worker failures are diagnostic leads, not proof of the SIGSEGV cause. Match the latest dump and system journal.',
            'privacy': 'No URLs, raw log lines, memory dumps, profile contents or uploads in this summary.'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('log', nargs='?', type=Path)
    parser.add_argument('--chrome-root', type=Path)
    args = parser.parse_args()
    path = args.log
    if path is None:
        state = Path(os.environ.get('XDG_STATE_HOME') or Path.home()/'.local/state')/'devos'
        paths = list(state.glob('chrome-launch-*.log'))
        if not paths: raise SystemExit('No Chrome failure log found.')
        path = max(paths, key=lambda p: p.stat().st_mtime)
    root = args.chrome_root or Path(os.environ.get('XDG_CONFIG_HOME') or Path.home()/'.config')/'google-chrome'
    print(json.dumps(summarize(path, root), indent=2, ensure_ascii=False))


if __name__ == '__main__': main()
