"""Exercise the voice lifecycle without opening the microphone or Qt."""
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "components/assistant"))
import listen


def test_no_login_listener(monkeypatch):
    monkeypatch.setattr(listen, "live_session", lambda: False)
    monkeypatch.setattr(listen, "hands_free_enabled", lambda *a: True)
    monkeypatch.setattr(listen, "listener_requested", lambda: False)
    monkeypatch.setattr(listen, "take_lock", lambda *a: 1 / 0)
    assert listen.run_daemon() == 0


def test_last_client_releases_listener(monkeypatch, tmp_path):
    if sys.platform == "win32":
        # Model the Linux advisory lock lifetime on a Windows build host.
        readers = []
        def flock(file, flags):
            if flags == 1:
                readers.append(file)
            elif any(not f.closed for f in readers):
                raise BlockingIOError()
        monkeypatch.setitem(sys.modules, "fcntl", SimpleNamespace(
            LOCK_SH=1, LOCK_EX=2, LOCK_NB=4, flock=flock))
    monkeypatch.setattr(listen, "runtime_dir", lambda: str(tmp_path))
    monkeypatch.setattr(listen, "live_session", lambda: False)
    monkeypatch.setattr(listen, "hands_free_enabled", lambda: True)
    launch = Mock(return_value=True)
    monkeypatch.setattr(listen.tools, "popen_detached", launch)
    assert not listen.listener_requested()
    a = listen.request_listener()
    b = listen.request_listener()
    assert listen.listener_requested()
    a.close()
    assert listen.listener_requested()
    b.close()
    assert not listen.listener_requested()
    launch.return_value = False
    assert listen.request_listener() is None
    assert not listen.listener_requested()


def test_disabled_never_launches(monkeypatch):
    monkeypatch.setattr(listen, "live_session", lambda: False)
    monkeypatch.setattr(listen, "hands_free_enabled", lambda: False)
    launch = Mock()
    monkeypatch.setattr(listen.tools, "popen_detached", launch)
    assert listen.request_listener() is None
    launch.assert_not_called()
