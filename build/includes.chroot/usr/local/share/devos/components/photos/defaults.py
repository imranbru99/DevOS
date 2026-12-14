#!/usr/bin/env python3
"""Set Photos MIME defaults without xdg-mime's legacy Qt tool dependency."""
import configparser
import os
from pathlib import Path
import re
import shutil
import tempfile

MIMES = ('image/jpeg', 'image/png', 'image/webp', 'image/gif', 'image/bmp', 'image/tiff', 'image/svg+xml')
DESKTOP = 'devos-photos.desktop'


def set_entry(text, section, key, value):
    key = (str(key or "").splitlines() or [""])[0].strip()
    value = (str(value or "").splitlines() or [""])[0].strip()
    if not key:
        return text
    lines = text.splitlines(keepends=True)
    start = next((i for i, line in enumerate(lines) if line.strip() == '['+section+']'), None)
    entry = key+'='+value+'\n'
    if start is None:
        return text.rstrip()+'\n\n['+section+']\n'+entry
    lines[start] = lines[start].rstrip('\r\n')+'\n'
    end = next((i for i in range(start+1, len(lines)) if lines[i].lstrip().startswith('[')), len(lines))
    group = []
    replaced = False
    for line in lines[start+1:end]:
        if line.partition('=')[0].strip() == key:
            if not replaced: group.append(entry)
            replaced = True
        else:
            group.append(line)
    if not replaced:
        position = len(group)
        while position and not group[position-1].strip(): position -= 1
        if position and not group[position-1].endswith(('\n', '\r')):
            group[position-1] += '\n'
        group.insert(position, entry)
    return ''.join(lines[:start+1]+group+lines[end:])


def read_config(text):
    config = configparser.ConfigParser(interpolation=None, strict=False)
    config.optionxform = str
    config.read_string(text)
    return config


def apply(config_home=None, desktop_names=None):
    folder = Path(config_home or os.environ.get('XDG_CONFIG_HOME') or Path.home()/'.config')
    names = (desktop_names if desktop_names is not None else os.environ.get('XDG_CURRENT_DESKTOP', 'KDE')).split(':')
    names = {'kde', *(name.lower() for name in names if re.fullmatch(r'[A-Za-z0-9_-]+', name))}
    paths = [folder/'mimeapps.list'] + [folder/(name+'-mimeapps.list') for name in sorted(names)]
    folder.mkdir(parents=True, exist_ok=True)
    for path in paths:
        text = path.read_text(encoding='utf-8') if path.exists() else ''
        config = read_config(text)
        original = text
        for mime in MIMES:
            text = set_entry(text, 'Default Applications', mime, DESKTOP+';')
            old = config.get('Added Associations', mime, fallback='').split(';')
            added = [DESKTOP]+[item for item in old if item and item != DESKTOP]
            text = set_entry(text, 'Added Associations', mime, ';'.join(dict.fromkeys(added))+';')
            removed = config.get('Removed Associations', mime, fallback=None)
            if removed is not None:
                text = set_entry(text, 'Removed Associations', mime,
                                 ';'.join(item for item in removed.split(';') if item and item != DESKTOP)+';')
        if text != original:
            backup = path.with_name(path.name+'.before-devos-photos')
            if path.exists() and not backup.exists(): shutil.copy2(path, backup)
            fd, temporary = tempfile.mkstemp(prefix='.devos-photos-', dir=folder)
            try:
                with os.fdopen(fd, 'w', encoding='utf-8') as handle:
                    handle.write(text)
                    handle.flush()
                    os.fsync(handle.fileno())
                os.replace(temporary, path)
            finally:
                if os.path.exists(temporary): os.unlink(temporary)
        actual = read_config(path.read_text(encoding='utf-8'))
        if any(actual.get('Default Applications', mime).split(';')[0] != DESKTOP for mime in MIMES):
            raise RuntimeError('Could not verify Photos defaults: '+str(path))
    return paths


if __name__ == '__main__':
    for path in apply(): print('Verified Photos defaults:', path)
