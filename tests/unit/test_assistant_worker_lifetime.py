"""Native Qt regression: deleting a window must not destroy an active QThread."""
import os
from pathlib import Path
import sys
import threading
import time
from unittest.mock import patch

import pytest

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
pytest.importorskip('PyQt5')
from PyQt5 import QtCore, QtWidgets, sip

sys.path.insert(0, str(Path(__file__).resolve().parents[2]/'components/assistant'))
import assistant


def test_window_deletion_keeps_worker_alive_and_discards_late_ui_results(tmp_path):
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    released = threading.Event()
    delivered = []
    with patch.object(assistant.AssistantWindow, 'check_voice'), \
         patch.object(assistant.engine, 'request_ai_sleep'):
        win = assistant.AssistantWindow(store=assistant.engine.ChatStore(str(tmp_path)).load())
        win.status_timer.stop()
        worker = win._run(lambda _: released.wait(2), delivered.append, track_busy=False)
        assert worker.parent() is None
        win.deleteLater()
        QtCore.QCoreApplication.sendPostedEvents(None, QtCore.QEvent.DeferredDelete)
        assert sip.isdeleted(win)
        assert worker in assistant._LIVE_WORKERS
        released.set()
        deadline = time.monotonic()+3
        while worker in assistant._LIVE_WORKERS and time.monotonic() < deadline:
            app.processEvents()
            time.sleep(.005)
        assert worker not in assistant._LIVE_WORKERS
        assert delivered == []
