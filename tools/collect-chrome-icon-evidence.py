#!/usr/bin/env python3
"""Read-only Chrome icon evidence: compares source photos with actual badge PNGs.

Writes two evidence files in HOME. Does not install code, edit taskbar settings,
close Chrome, restart services, or clear caches.
"""
import importlib.util
import json
import os
from pathlib import Path
import re
import sys
from PIL import Image, ImageDraw, ImageFont


def taskbar_settings(home):
    path = Path(home) / '.config/plasma-org.kde.plasma.desktop-appletsrc'
    if not path.is_file():
        return []
    parts = re.split(r'(?m)(?=^\[)', path.read_text(encoding='utf-8', errors='replace'))
    task_sections = set()
    for part in parts:
        if re.search(r'(?m)^plugin=org\.kde\.plasma\.(icontasks|taskmanager)\s*$', part):
            task_sections.add(part.split('\n', 1)[0])
    result = []
    keys = {'launchers', 'groupingStrategy', 'groupInline', 'separateLaunchers',
            'hideActivatedLaunchers', 'launchInPlace', 'showOnlyCurrentDesktop'}
    for part in parts:
        section = part.split('\n', 1)[0]
        if not section.endswith('[Configuration][General]') or section.removesuffix('[Configuration][General]') not in task_sections:
            continue
        values = {'section': section}
        for line in part.splitlines()[1:]:
            key, sep, value = line.partition('=')
            if sep and key in keys:
                values[key] = value
        result.append(values)
    return result


def plasma_environment():
    keys = {'QT_QPA_PLATFORM', 'DISPLAY', 'WAYLAND_DISPLAY', 'XDG_SESSION_TYPE',
            'XDG_DATA_HOME', 'XDG_DATA_DIRS', 'XDG_CURRENT_DESKTOP', 'XDG_MENU_PREFIX', 'HOME'}
    result = []
    for proc in Path('/proc').glob('[0-9]*'):
        try:
            if proc.stat().st_uid != os.getuid() or proc.joinpath('comm').read_text().strip() != 'plasmashell':
                continue
            entries = proc.joinpath('environ').read_bytes().split(b'\0')
            env = {}
            for entry in entries:
                key, sep, value = entry.partition(b'=')
                name = key.decode(errors='replace')
                if sep and name in keys:
                    env[name] = value.decode(errors='replace')
            result.append({'pid': int(proc.name), 'environment': env})
        except (OSError, ValueError):
            continue
    return result


def make_preview(report, photos, destination):
    rows = report.get('windows', [])
    canvas = Image.new('RGB', (1040, 120 + max(1, len(rows)) * 220), '#edf1f8')
    draw = ImageDraw.Draw(canvas)
    try:
        font = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', 18)
        title = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 23)
    except OSError:
        font = title = ImageFont.load_default()
    draw.text((24, 16), 'DevOS: actual Chrome icon files (not a mockup)', fill='#172337', font=title)
    for x, label in ((240, 'Source photo'), (440, 'Saved badge'), (640, '24px, enlarged 4x')):
        draw.text((x, 65), label, fill='#34465f', font=font)
    for index, row in enumerate(rows):
        y = 110 + index * 220
        name = row.get('matched_profile', 'Unknown')
        draw.text((24, y + 20), name[:18], fill='#172337', font=title)
        draw.text((24, y + 54), row.get('id', ''), fill='#34465f', font=font)
        paths = ((photos.get(name, ''), 240, 128), (row.get('icon', ''), 440, 128), (row.get('icon', ''), 640, 24))
        for path, x, size in paths:
            draw.rounded_rectangle((x - 8, y - 8, x + 144, y + 144), radius=14, fill='white')
            try:
                image = Image.open(path).convert('RGBA')
                image.thumbnail((size, size), Image.Resampling.LANCZOS)
                if size == 24:
                    image = image.resize((image.width * 4, image.height * 4), Image.Resampling.NEAREST)
                canvas.paste(image, (x + (128 - image.width) // 2, y + (128 - image.height) // 2), image)
            except (OSError, ValueError):
                draw.text((x, y + 50), 'Missing image', fill='#b32834', font=font)
        draw.text((24, y + 164), Path(row.get('icon', '')).name[:96], fill='#34465f', font=font)
    if not rows:
        draw.text((24, 160), 'No Chrome windows were detected on this display.', fill='#b32834', font=font)
    canvas.save(destination)


def main():
    home = Path.home()
    module_path = Path('/usr/local/share/devos/components/browser/chrome_profiles.py')
    spec = importlib.util.spec_from_file_location('devos_chrome_evidence', module_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    report = module.profile_diagnostics(str(home))
    details = module.get_chrome_profile_details(str(home / '.config/google-chrome'))
    photos = {value['name']: value.get('avatar', '') for value in details.values()}
    report['taskbars'] = taskbar_settings(home)
    report['plasma_processes'] = plasma_environment()
    image_path = home / 'devos-chrome-icon-evidence.png'
    report_path = home / 'devos-chrome-icon-evidence.json'
    make_preview(report, photos, image_path)
    report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding='utf-8')
    print(json.dumps({'image': str(image_path), 'report': str(report_path),
                      'taskbars': report['taskbars'], 'plasma_processes': report['plasma_processes']}, indent=2))


if __name__ == '__main__':
    main()
