"""The startup line moves. Nothing covers the desktop again after it opens."""
import os

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../.."))


def _read(rel):
    with open(os.path.join(ROOT, rel), encoding="utf-8") as fh:
        return fh.read()


def test_ksplash_line_keeps_moving():
    qml = _read("build/includes.chroot/usr/share/plasma/look-and-feel/org.devos.desktop/contents/splash/Splash.qml")
    assert "Animation.Infinite" in qml
    assert "Starting your desktop" in qml
    assert "SequentialAnimation on x" in qml
    assert "splash.stage / 6" in qml


def test_desktop_is_not_covered_again_after_login():
    assert not os.path.exists(os.path.join(
        ROOT, "build/includes.chroot/etc/xdg/autostart/aa-devos-session-splash.desktop"))
    assert not os.path.exists(os.path.join(
        ROOT, "build/includes.chroot/usr/local/bin/devos-session-splash"))
