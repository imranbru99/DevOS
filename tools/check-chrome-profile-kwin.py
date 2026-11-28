#!/usr/bin/python3
"""Run under isolated KWin --exit-with-session to verify real profile app identities.

Requires Xwayland, PyQt5, python3-dbus and python3-gi. Uses a temporary HOME.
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
with tempfile.TemporaryDirectory(prefix='devos-profile-probe-') as home:
    rows = []
    expected = ['chrome-work', 'chrome-personal', 'chrome-client']
    for window, name in zip(windows, expected):
        desktop = profiles.ensure_window_task_desktop(home, name, name, name, name)
        rows.append({'id': int(window.winId()), 'pid': os.getpid(), 'title': 'New Tab', 'desktop': desktop})
    assert profiles.apply_kwin_window_desktops(rows, home)
    # Reproduce Chrome overwriting a previously-correct hint with the wrong type.
    subprocess.run(['xprop', '-id', hex(rows[0]['id']), '-f', '_KDE_NET_WM_DESKTOP_FILE', '8s',
                    '-set', '_KDE_NET_WM_DESKTOP_FILE', 'google-chrome'], check=True)
    assert profiles.read_window_desktop_hint(rows[0]['id']) == ''
    assert profiles.apply_kwin_window_desktops(rows, home)
    for row, name in zip(rows, expected):
        atom = subprocess.check_output(['xprop', '-id', hex(row['id']), '_KDE_NET_WM_DESKTOP_FILE'], text=True)
        assert f'(UTF8_STRING) = "{name}"' in atom, atom
    script = Path(home) / 'probe.js'
    script.write_text('var state = workspace.windowList().map(function(w){return String(w.desktopFileName);});'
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
    assert sorted(observations[-1]) == sorted(expected), observations[-1]
    for window in windows:
        window.setWindowTitle('Changed tab')
    app.processEvents()
    assert profiles.apply_kwin_window_desktops(rows, home)
    assert all(window.isVisible() for window in windows)
    print('PASS: three simultaneous windows with the same PID, class and title have separate KWin identities:', observations[-1], flush=True)
