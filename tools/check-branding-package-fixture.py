"""Exercise only branding functions against an unpacked, disposable package tree."""
import ast
import importlib.util
import json
import os
from pathlib import Path
import re
import sys

repo = Path(__file__).resolve().parents[1]
root = Path(sys.argv[1]).resolve()
if str(root) == '/' or not (root/'usr/share/applications').is_dir():
    raise SystemExit('Pass an unpacked package fixture, never the running OS root.')
spec = importlib.util.spec_from_file_location('branding', repo/'components/desktop/branding.py')
branding = importlib.util.module_from_spec(spec)
spec.loader.exec_module(branding)
script = (repo/'build/includes.chroot/usr/local/sbin/devos-debrand-desktop').read_text()
code = script.split('# Every settings page, menu entry and theme name.', 1)[1]
code = code.split("python3 - << 'PY'\n", 1)[1].split('\nPY\n', 1)[0]
nodes = [node for node in ast.parse(code).body if isinstance(node, ast.FunctionDef)
         or isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id in
             {'APP_BRAND', 'VISIBLE', 'JSON_KEYS', 'DESKTOP_SUFFIXES'} for t in node.targets)]
env = {'os': os, 're': re, 'json': json}
exec(compile(ast.Module(body=nodes, type_ignores=[]), '<branding functions>', 'exec'), env)
before = branding.audit(root)
commands = {p: [line for line in p.read_text(errors='replace').splitlines()
                 if line.startswith(('Exec=', 'TryExec=', 'OnlyShowIn=', 'X-KDE-'))]
            for p in root.rglob('*.desktop') if p.is_file() and not p.is_symlink()}
for folder in ('usr/share', 'etc/xdg'):
    env['walk_tree'](str(root/folder))
env['brand_settings_qml']([str(root/'usr/share'), str(root/'usr/lib')])
for path, original in commands.items():
    result = [line for line in path.read_text(errors='replace').splitlines()
              if line.startswith(('Exec=', 'TryExec=', 'OnlyShowIn=', 'X-KDE-'))]
    assert result == original, path
after = branding.audit(root)
print(json.dumps({'before': len(before), 'after': len(after),
                  'technical_desktop_entries_preserved': len(commands), 'remaining': after}, indent=2, ensure_ascii=False))
