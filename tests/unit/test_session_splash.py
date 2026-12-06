"""The desktop loading line keeps moving, and the cover stays a few seconds."""
import os

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../.."))


def _read(rel):
    with open(os.path.join(ROOT, rel), encoding="utf-8") as fh:
        return fh.read()


def _load_splash():
    import importlib.machinery
    import importlib.util
    path = os.path.join(ROOT, "build/includes.chroot/usr/local/bin/devos-session-splash")
    loader = importlib.machinery.SourceFileLoader("devos_session_splash", path)
    spec = importlib.util.spec_from_loader(loader.name, loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


def test_ksplash_line_is_animated_for_a_few_seconds():
    qml = _read("build/includes.chroot/usr/share/plasma/look-and-feel/org.devos.desktop/contents/splash/Splash.qml")
    assert "Animation.Infinite" in qml
    assert "holdMs: 3500" in qml
    assert "Starting your desktop" in qml
    # The bright segment travels on its own. Stage only helps the fill along.
    assert "SequentialAnimation on x" in qml
    assert "splash.stage / 6" in qml


def test_cover_stays_between_two_and_five_seconds():
    splash = _load_splash()
    assert 2000 <= splash.HOLD_MS <= 5000
    assert splash.fill_ratio(0) < splash.fill_ratio(splash.HOLD_MS / 2) < splash.fill_ratio(splash.HOLD_MS)
    start = splash.sheen_x(0, 220, 70)
    mid = splash.sheen_x(splash.SHEEN_MS // 2, 220, 70)
    assert mid > start
    desktop = _read("build/includes.chroot/etc/xdg/autostart/aa-devos-session-splash.desktop")
    assert "Exec=/usr/local/bin/devos-session-splash" in desktop
    assert "X-KDE-autostart-phase=0" in desktop
