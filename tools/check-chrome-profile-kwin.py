#!/usr/bin/python3
"""Run under isolated KWin --exit-with-session to verify real profile app identities.

Requires Xwayland, PyQt5, python3-dbus and python3-gi. Run with an isolated HOME.
Optional render check uses a Qt6 qml runner and chrome-taskbar-probe.qml.
Only the isolated compositor test may enable its protocol-permission test flag.
The KWin script below only reads properties; it never assigns desktopFileName.
"""
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

os.environ['QT_QPA_PLATFORM'] = 'xcb'
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'components/browser'))
from PyQt5 import QtWidgets
from gi.repository import GLib
import dbus
import dbus.service
from dbus.mainloop.glib import DBusGMainLoop
import chrome_profiles as profiles

DBusGMainLoop(set_as_default=True)
bus = dbus.SessionBus()
observations = []
class Probe(dbus.service.Object):
    @dbus.service.method('org.devos.ProfileProbe', in_signature='s', out_signature='')
    def Report(self, state):
        observations.append(json.loads(str(state)))
probe = Probe(bus, '/Probe')
app = QtWidgets.QApplication(['google-chrome', '-name', 'google-chrome'])
windows = []
for _ in range(3):
    window = QtWidgets.QWidget()
    window.setWindowTitle('New Tab')  # Same PID, WM_CLASS and title.
    window.resize(320, 200)
    window.show()
    windows.append(window)
app.processEvents()
time.sleep(.5)
context = GLib.MainContext.default()
with tempfile.TemporaryDirectory(prefix='devos-profile-probe-') as work:
    home = str(Path.home())
    # Install the generic launcher too: Plasma 6.6 matches StartupWMClass
    # before its explicit desktop hint. Missing this entry hid the bug.
    generic = Path(home) / '.local/share/applications/google-chrome.desktop'
    generic.parent.mkdir(parents=True, exist_ok=True)
    generic.write_text('[Desktop Entry]\nType=Application\nName=Google Chrome\nExec=/usr/bin/true\nStartupWMClass=google-chrome\nIcon=applications-internet\n')
    rows = []
    expected = ['chrome-work', 'chrome-personal', 'chrome-client']
    for window, name in zip(windows, expected):
        icon48 = Path(home) / '.local/share/icons/hicolor/48x48/apps' / (name + '.png')
        icon128 = Path(home) / '.local/share/icons/hicolor/128x128/apps' / (name + '.png')
        profiles.generate_badged_icon(name, str(icon48), str(icon128))
        desktop = profiles.ensure_window_task_desktop(home, name, name, name, name)
        rows.append({'id': int(window.winId()), 'pid': os.getpid(), 'title': 'New Tab', 'desktop': desktop, 'wm_class': 'google-chrome.Google-chrome', 'profile_instance': name})
    # Match a live upgraded desktop: the absolute hints are already correct,
    # but all instances are still generic and the footer has cached its icon.
    for row in rows:
        old_hint = str((Path(home) / '.local/share/applications' / row['desktop']).with_suffix(''))
        subprocess.run(['xprop', '-id', hex(row['id']), '-f', '_KDE_NET_WM_DESKTOP_FILE', '8u', '-set', '_KDE_NET_WM_DESKTOP_FILE', old_hint], check=True)
    profiles._refresh_service_cache()
    qml = '/tmp/devos-qt-taskprobe/extracted/usr/lib/qt6/bin/qml'
    process = None
    if os.path.isfile(qml):
        process = subprocess.Popen([qml, str(Path(__file__).with_name('chrome-taskbar-probe.qml'))], env={**os.environ, 'QT_QPA_PLATFORM': 'wayland', 'QT_QUICK_BACKEND': 'software'}, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        deadline = time.monotonic() + 1
        while time.monotonic() < deadline:
            app.processEvents()
            time.sleep(.02)
    # Keep the same taskbar model alive while converting generic windows.
    assert profiles.apply_kwin_window_desktops(rows, home)
    # Reproduce Chrome overwriting a previously-correct hint with the wrong type.
    subprocess.run(['xprop', '-id', hex(rows[0]['id']), '-f', '_KDE_NET_WM_DESKTOP_FILE', '8s',
                    '-set', '_KDE_NET_WM_DESKTOP_FILE', 'google-chrome'], check=True)
    assert profiles.read_window_desktop_hint(rows[0]['id']) == ''
    assert profiles.apply_kwin_window_desktops(rows, home)
    for row, name in zip(rows, expected):
        atom = subprocess.check_output(['xprop', '-id', hex(row['id']), '_KDE_NET_WM_DESKTOP_FILE'], text=True)
        assert f'(UTF8_STRING) = "{profiles.desktop_hint_identity(name, home)}"' in atom, atom
    script = Path(home) / 'probe.js'
    script.write_text('var state = workspace.windowList().filter(function(w){return String(w.resourceClass).toLowerCase().indexOf("chrome")>=0;}).map(function(w){return String(w.desktopFileName);});'
                      + 'callDBus(' + json.dumps(bus.get_unique_name()) + ', "/Probe", "org.devos.ProfileProbe", "Report", JSON.stringify(state));')
    sid = subprocess.check_output(['qdbus6', 'org.kde.KWin', '/Scripting', 'org.kde.kwin.Scripting.loadScript', str(script), 'devosreadonlyprobe'], text=True).strip()
    subprocess.run(['qdbus6', 'org.kde.KWin', '/Scripting/Script' + sid, 'org.kde.kwin.Script.run'], check=True)
    deadline = time.monotonic() + 5
    while not observations and time.monotonic() < deadline:
        app.processEvents()
        while context.pending():
            context.iteration(False)
        time.sleep(.02)
    assert observations, 'KWin did not return its actual desktop identities'
    assert sorted(observations[-1]) == sorted(profiles.desktop_hint_identity(name, home) for name in expected), observations[-1]
    actual = profiles.kwin_identity_snapshot([row['id'] for row in rows])
    assert actual['available'], actual
    assert sorted(row['resourceName'] for row in actual['windows']) == sorted(expected), actual
    assert sorted(row['desktop'] for row in actual['windows']) == sorted(profiles.desktop_hint_identity(name, home) for name in expected), actual
    for window in windows:
        window.setWindowTitle('Changed tab')
    app.processEvents()
    assert profiles.apply_kwin_window_desktops(rows, home)
    assert all(window.isVisible() for window in windows)
    if process is not None:
        deadline = time.monotonic() + 8
        while process.poll() is None and time.monotonic() < deadline:
            app.processEvents()
            time.sleep(.02)
        if process.poll() is None:
            process.terminate()
            process.wait(timeout=3)
        output = process.stdout.read()
        print(output, flush=True)
        assert process.returncode == 0
        rendered = [json.loads(line.split('TASK_FINAL ', 1)[1]) for line in output.splitlines() if 'TASK_FINAL {' in line]
        for name in expected:
            task = next(row for row in rendered if row['window'] and row['appId'] in (name, name + '.desktop'))
            assert 'QIcon(null)' not in task['icon'], task
            assert task['launcher'] == 'applications:' + name + '.desktop', task
    print('PASS: generic Chrome pin coexists with three profile windows; stable profile instances, icons, and launcher links verified:', actual['windows'], flush=True)
