#!/usr/bin/env python3
"""DevOS Reminders — premium alert manager, floating alert card, and CLI."""
from __future__ import annotations

import argparse
from datetime import datetime, timedelta
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
COMPONENTS_DIR = HERE.parent
for entry in (str(HERE), str(COMPONENTS_DIR)):
    if entry not in sys.path:
        sys.path.insert(0, entry)

import audio  # noqa: E402
import daemon  # noqa: E402
import store  # noqa: E402

QUICK_MINUTES = (10, 15, 20, 30, 45, 60)

STYLE = """
QWidget#root {
    background: #0b1220;
    color: #ecf3ff;
    font-family: Inter, "Noto Sans", "Segoe UI", sans-serif;
    font-size: 10.5pt;
}
QLabel { background: transparent; color: #e2ecfb; }
QLabel#eyebrow {
    color: #38bdf8;
    font-size: 8.5pt;
    font-weight: 700;
    letter-spacing: 1.4px;
}
QLabel#heading {
    color: #f8fbff;
    font-size: 22pt;
    font-weight: 700;
}
QLabel#subtitle { color: #94a8c4; font-size: 10pt; }
QLabel#sectionTitle {
    color: #93c5fd;
    font-size: 9pt;
    font-weight: 700;
    letter-spacing: 1px;
}
QLabel#badgeOk {
    background: #0f293a;
    color: #5eead4;
    border: 1px solid #1e4b60;
    border-radius: 12px;
    padding: 4px 11px;
    font-size: 8.8pt;
    font-weight: 600;
}
QLabel#previewPill {
    background: #10243d;
    color: #7dd3fc;
    border: 1px solid #1e4268;
    border-radius: 10px;
    padding: 6px 12px;
    font-weight: 600;
    font-size: 9.5pt;
}
QFrame#composerCard {
    background: #111c2e;
    border: 1px solid #243854;
    border-radius: 18px;
}
QFrame#itemCard {
    background: #122036;
    border: 1px solid #223654;
    border-radius: 14px;
}
QFrame#itemCard:hover {
    border-color: #38bdf8;
}
QFrame#doneCard {
    background: #0f1829;
    border: 1px solid #1c2c44;
    border-radius: 12px;
}
QLabel#itemTitle {
    color: #f8fbff;
    font-size: 12pt;
    font-weight: 700;
}
QLabel#doneTitle {
    color: #94a8c4;
    font-size: 10.5pt;
    font-weight: 600;
}
QLabel#itemMeta {
    color: #93a7c4;
    font-size: 9.2pt;
}
QLabel#countdown {
    color: #38bdf8;
    font-family: "JetBrains Mono", "DejaVu Sans Mono", monospace;
    font-size: 15pt;
    font-weight: 700;
}
QLineEdit#titleInput {
    background: #0c1526;
    color: #f8fbff;
    border: 1.5px solid #294161;
    border-radius: 12px;
    padding: 12px 14px;
    font-size: 11.5pt;
    font-weight: 500;
}
QLineEdit#titleInput:focus {
    border-color: #38bdf8;
    background: #0d182b;
}
QSpinBox, QTimeEdit, QComboBox {
    background: #0c1526;
    color: #f8fbff;
    border: 1px solid #294161;
    border-radius: 10px;
    padding: 7px 10px;
    font-weight: 600;
}
QSpinBox:focus, QTimeEdit:focus, QComboBox:focus {
    border-color: #38bdf8;
}
QPushButton {
    background: #172740;
    color: #e6f0ff;
    border: 1px solid #2b4263;
    border-radius: 10px;
    padding: 8px 14px;
    font-weight: 600;
}
QPushButton:hover {
    background: #1f3454;
    border-color: #38bdf8;
}
QPushButton#chip {
    background: #15243b;
    color: #c7d8f0;
    border: 1px solid #253b59;
    border-radius: 10px;
    padding: 7px 12px;
    font-weight: 600;
}
QPushButton#chip:checked {
    background: #0ea5e9;
    color: #061321;
    border-color: #7dd3fc;
}
QPushButton#modeBtn {
    background: #122036;
    color: #9cb2ce;
    border: 1px solid #243854;
    border-radius: 9px;
    padding: 6px 12px;
    font-weight: 600;
}
QPushButton#modeBtn:checked {
    background: #1e3a5f;
    color: #f0f9ff;
    border-color: #38bdf8;
}
QPushButton#primary {
    background: #0ea5e9;
    color: #061321;
    border: 1px solid #7dd3fc;
    border-radius: 12px;
    padding: 11px 22px;
    font-size: 11pt;
    font-weight: 700;
}
QPushButton#primary:hover {
    background: #38bdf8;
}
QPushButton#subtle {
    background: transparent;
    color: #94a8c4;
    border: 1px solid #22344f;
    border-radius: 8px;
    padding: 5px 10px;
    font-size: 9pt;
}
QPushButton#subtle:hover {
    color: #f8fbff;
    border-color: #38bdf8;
    background: #16263d;
}
QPushButton#danger {
    background: transparent;
    color: #fca5a5;
    border: 1px solid #4c2230;
    border-radius: 8px;
    padding: 5px 10px;
    font-size: 9pt;
}
QPushButton#danger:hover {
    background: #3d1825;
    border-color: #f87171;
}
QProgressBar {
    background: #0c1526;
    border: none;
    border-radius: 3px;
    max-height: 5px;
    min-height: 5px;
}
QProgressBar::chunk {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #0284c7, stop:1 #38bdf8);
    border-radius: 3px;
}
QScrollArea { background: transparent; border: none; }
QCheckBox { color: #d6e4f7; spacing: 8px; font-weight: 500; }
"""

ALERT_STYLE = """
QWidget#alertRoot {
    background: #0d1729;
    color: #f8fbff;
    border: 2px solid #38bdf8;
    border-radius: 20px;
    font-family: Inter, "Noto Sans", "Segoe UI", sans-serif;
}
QLabel { background: transparent; color: #eaf2ff; }
QLabel#alertEyebrow {
    color: #38bdf8;
    font-size: 9pt;
    font-weight: 700;
    letter-spacing: 1.5px;
}
QLabel#alertTitle {
    color: #ffffff;
    font-size: 18pt;
    font-weight: 700;
}
QLabel#alertStatus {
    color: #93c5fd;
    font-size: 9.5pt;
    font-weight: 600;
}
QLabel#bellBadge {
    background: #0c3352;
    color: #38bdf8;
    border: 1.5px solid #38bdf8;
    border-radius: 22px;
    font-size: 18pt;
    font-weight: 700;
}
QPushButton {
    background: #172943;
    color: #e2ecfb;
    border: 1px solid #2b4466;
    border-radius: 10px;
    padding: 9px 14px;
    font-weight: 600;
}
QPushButton:hover {
    background: #213a5e;
    border-color: #38bdf8;
}
QPushButton#dismiss {
    background: #0ea5e9;
    color: #061321;
    border: 1px solid #7dd3fc;
    border-radius: 11px;
    padding: 10px 20px;
    font-size: 10.5pt;
    font-weight: 700;
}
QPushButton#dismiss:hover { background: #38bdf8; }
"""


def _ensure_background_service() -> bool:
    """Start the user reminder daemon if systemd is available."""
    if not shutil.which("systemctl"):
        return False
    try:
        active = subprocess.run(
            ["systemctl", "--user", "is-active", "--quiet", "devos-reminders.service"],
            check=False,
            timeout=3,
        )
        if active.returncode == 0:
            return True
        res = subprocess.run(
            ["systemctl", "--user", "enable", "--now", "devos-reminders.service"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
            timeout=5,
        )
        return res.returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def _format_clock(ts: float) -> str:
    return time.strftime("%I:%M %p", time.localtime(ts)).lstrip("0")


def _compute_exact_due(hour: int, minute: int, now: float | None = None) -> float:
    base = datetime.fromtimestamp(time.time() if now is None else now)
    candidate = base.replace(hour=hour, minute=minute, second=0, microsecond=0)
    if candidate <= base:
        candidate += timedelta(days=1)
    return candidate.timestamp()


def _init_qt_app():
    from PyQt5 import QtGui, QtWidgets
    try:
        from app_identity import apply as apply_identity, prepare, resolve_icon
        prepare("devos-reminders")
    except Exception:
        apply_identity = None
        resolve_icon = None

    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication(sys.argv)
    app.setApplicationName("devos-reminders")
    app.setApplicationDisplayName("Reminders • DevOS")
    app.setDesktopFileName("devos-reminders")
    if apply_identity is not None:
        try:
            apply_identity(app, "devos-reminders")
        except Exception:
            pass
    if resolve_icon is not None:
        try:
            icon = resolve_icon("devos-reminders")
            if not icon.isNull():
                app.setWindowIcon(icon)
        except Exception:
            pass
    try:
        from devos_appearance import install as install_appearance
        install_appearance(app)
    except Exception:
        pass
    return app


def _run_alert_popup(reminder_id: str, store_file: str | None = None) -> int:
    from PyQt5 import QtCore, QtGui, QtWidgets

    item = store.get_reminder(reminder_id, path=store_file)
    if item is None:
        return 0

    app = _init_qt_app()

    class AlertPopup(QtWidgets.QWidget):
        audio_done = QtCore.pyqtSignal()

        def __init__(self, reminder: store.ReminderItem):
            super().__init__(
                None,
                QtCore.Qt.Window
                | QtCore.Qt.FramelessWindowHint
                | QtCore.Qt.WindowStaysOnTopHint
                | QtCore.Qt.Tool,
            )
            self.reminder = reminder
            self.setAttribute(QtCore.Qt.WA_TranslucentBackground, True)
            self.setWindowTitle(f"Reminder — {reminder.title}")
            self.setFixedWidth(460)

            outer = QtWidgets.QVBoxLayout(self)
            outer.setContentsMargins(10, 10, 10, 10)

            card = QtWidgets.QFrame()
            card.setObjectName("alertRoot")
            card.setStyleSheet(ALERT_STYLE)
            shadow = QtWidgets.QGraphicsDropShadowEffect(card)
            shadow.setBlurRadius(28)
            shadow.setOffset(0, 8)
            shadow.setColor(QtGui.QColor(0, 0, 0, 175))
            card.setGraphicsEffect(shadow)
            outer.addWidget(card)

            layout = QtWidgets.QVBoxLayout(card)
            layout.setContentsMargins(24, 22, 24, 20)
            layout.setSpacing(14)

            top = QtWidgets.QHBoxLayout()
            top.setSpacing(14)
            badge = QtWidgets.QLabel("🔔")
            badge.setObjectName("bellBadge")
            badge.setFixedSize(44, 44)
            badge.setAlignment(QtCore.Qt.AlignCenter)
            top.addWidget(badge)

            head = QtWidgets.QVBoxLayout()
            head.setSpacing(2)
            eyebrow = QtWidgets.QLabel(f"REMINDER  •  {_format_clock(reminder.due_at)}")
            eyebrow.setObjectName("alertEyebrow")
            head.addWidget(eyebrow)
            self.status_lbl = QtWidgets.QLabel(
                f"Playing {audio.SOUND_LABELS.get(reminder.sound, 'Aurora Chime')} & speaking title…"
                if reminder.speak else f"Playing {audio.SOUND_LABELS.get(reminder.sound, 'Aurora Chime')}…"
            )
            self.status_lbl.setObjectName("alertStatus")
            head.addWidget(self.status_lbl)
            top.addLayout(head, 1)
            layout.addLayout(top)

            title = QtWidgets.QLabel(reminder.title)
            title.setObjectName("alertTitle")
            title.setWordWrap(True)
            layout.addWidget(title)

            actions = QtWidgets.QHBoxLayout()
            actions.setSpacing(8)
            snooze5 = QtWidgets.QPushButton("Snooze 5m")
            snooze5.clicked.connect(lambda: self._snooze(5))
            snooze10 = QtWidgets.QPushButton("Snooze 10m")
            snooze10.clicked.connect(lambda: self._snooze(10))
            replay = QtWidgets.QPushButton("Replay")
            replay.clicked.connect(self._play)
            dismiss = QtWidgets.QPushButton("Dismiss")
            dismiss.setObjectName("dismiss")
            dismiss.setDefault(True)
            dismiss.clicked.connect(self._dismiss)
            for btn in (snooze5, snooze10, replay):
                actions.addWidget(btn)
            actions.addStretch()
            actions.addWidget(dismiss)
            layout.addLayout(actions)

            self.audio_done.connect(self._on_audio_done)
            self._position_top_right()
            self._play()

        def _position_top_right(self):
            self.adjustSize()
            screen = QtWidgets.QApplication.primaryScreen()
            if screen is not None:
                geo = screen.availableGeometry()
                x = geo.right() - self.width() - 24
                y = geo.top() + 28
                self.move(max(geo.left() + 12, x), max(geo.top() + 12, y))

        def _play(self):
            self.status_lbl.setText(
                f"Speaking reminder ({audio.SOUND_LABELS.get(self.reminder.sound, 'Aurora Chime')})…"
                if self.reminder.speak else "Playing chime…"
            )
            audio.play_alert_async(
                self.reminder.title,
                sound=self.reminder.sound,
                speak=self.reminder.speak,
                on_done=self.audio_done.emit,
            )

        def _on_audio_done(self):
            self.status_lbl.setText("Alert delivered • Click Dismiss or Snooze")

        def _snooze(self, minutes: int):
            audio.stop_playback()
            store.snooze_reminder(self.reminder.id, minutes, path=store_file)
            self.close()

        def _dismiss(self):
            audio.stop_playback()
            store.dismiss_reminder(self.reminder.id, path=store_file)
            self.close()

        def keyPressEvent(self, event):
            if event.key() in (QtCore.Qt.Key_Escape, QtCore.Qt.Key_Return, QtCore.Qt.Key_Enter):
                self._dismiss()
                return
            super().keyPressEvent(event)

        def closeEvent(self, event):
            audio.stop_playback()
            event.accept()

    popup = AlertPopup(item)
    popup.show()
    popup.raise_()
    popup.activateWindow()
    return app.exec_()


def _run_manager_gui(store_file: str | None = None) -> int:
    from PyQt5 import QtCore, QtGui, QtNetwork, QtWidgets

    app = _init_qt_app()

    # Single-instance check: raise existing Reminders window if already open.
    uid = os.getuid() if hasattr(os, "getuid") else os.getpid()
    server_name = f"devos-reminders-{uid}"
    sock = QtNetwork.QLocalSocket()
    sock.connectToServer(server_name)
    if sock.waitForConnected(250):
        sock.write(b"show")
        sock.flush()
        sock.waitForBytesWritten(250)
        return 0
    QtNetwork.QLocalServer.removeServer(server_name)
    server = QtNetwork.QLocalServer(app)
    server.setSocketOptions(QtNetwork.QLocalServer.UserAccessOption)
    server.listen(server_name)

    daemon_ready = _ensure_background_service()

    class RemindersWindow(QtWidgets.QWidget):
        def __init__(self):
            super().__init__()
            self.setObjectName("root")
            self.setStyleSheet(STYLE)
            self.setWindowTitle("Reminders — DevOS")
            self.setMinimumSize(620, 680)
            self.resize(680, 760)
            self.prefs = store.load_prefs()
            self.mode = "after"  # after | exact
            self.selected_minutes = 15
            self._daemon_active = daemon_ready
            self._last_structure = None
            self._live_rows: list[tuple[store.ReminderItem, QtWidgets.QLabel, QtWidgets.QProgressBar]] = []

            root = QtWidgets.QVBoxLayout(self)
            root.setContentsMargins(28, 24, 28, 24)
            root.setSpacing(18)

            # Header
            header = QtWidgets.QHBoxLayout()
            title_col = QtWidgets.QVBoxLayout()
            title_col.setSpacing(2)
            eyebrow = QtWidgets.QLabel("DEVOS  /  SMART ALERTS")
            eyebrow.setObjectName("eyebrow")
            heading = QtWidgets.QLabel("Reminders")
            heading.setObjectName("heading")
            subtitle = QtWidgets.QLabel("Enter a title and time — we alert you with chime and voice.")
            subtitle.setObjectName("subtitle")
            title_col.addWidget(eyebrow)
            title_col.addWidget(heading)
            title_col.addWidget(subtitle)
            header.addLayout(title_col, 1)

            status_badge = QtWidgets.QLabel(
                "● Background alerts active" if self._daemon_active else "● App timer active"
            )
            status_badge.setObjectName("badgeOk")
            header.addWidget(status_badge, alignment=QtCore.Qt.AlignTop)
            root.addLayout(header)

            # Composer Card
            card = QtWidgets.QFrame()
            card.setObjectName("composerCard")
            c_lay = QtWidgets.QVBoxLayout(card)
            c_lay.setContentsMargins(22, 20, 22, 20)
            c_lay.setSpacing(14)

            self.title_input = QtWidgets.QLineEdit()
            self.title_input.setObjectName("titleInput")
            self.title_input.setMaxLength(store.MAX_TITLE_LEN)
            self.title_input.setPlaceholderText("What should I remind you?  (e.g., Join Cloud PC call)")
            self.title_input.returnPressed.connect(self.create_reminder)
            c_lay.addWidget(self.title_input)

            # Mode toggle + preview
            mode_row = QtWidgets.QHBoxLayout()
            mode_row.setSpacing(8)
            self.after_btn = QtWidgets.QPushButton("After minutes")
            self.after_btn.setObjectName("modeBtn")
            self.after_btn.setCheckable(True)
            self.after_btn.setChecked(True)
            self.after_btn.clicked.connect(lambda: self._set_mode("after"))
            self.exact_btn = QtWidgets.QPushButton("Exact time")
            self.exact_btn.setObjectName("modeBtn")
            self.exact_btn.setCheckable(True)
            self.exact_btn.clicked.connect(lambda: self._set_mode("exact"))
            mode_row.addWidget(self.after_btn)
            mode_row.addWidget(self.exact_btn)
            mode_row.addStretch()
            self.preview_lbl = QtWidgets.QLabel("")
            self.preview_lbl.setObjectName("previewPill")
            mode_row.addWidget(self.preview_lbl)
            c_lay.addLayout(mode_row)

            # Quick presets (10 - 60 min) + custom spinner
            self.after_box = QtWidgets.QWidget()
            after_lay = QtWidgets.QHBoxLayout(self.after_box)
            after_lay.setContentsMargins(0, 0, 0, 0)
            after_lay.setSpacing(8)
            self.preset_buttons: dict[int, QtWidgets.QPushButton] = {}
            for mins in QUICK_MINUTES:
                btn = QtWidgets.QPushButton(f"{mins}m")
                btn.setObjectName("chip")
                btn.setCheckable(True)
                btn.setChecked(mins == self.selected_minutes)
                btn.clicked.connect(lambda _checked=False, m=mins: self._pick_preset(m))
                self.preset_buttons[mins] = btn
                after_lay.addWidget(btn)
            after_lay.addStretch()
            self.min_spin = QtWidgets.QSpinBox()
            self.min_spin.setRange(1, 1440)
            self.min_spin.setValue(self.selected_minutes)
            self.min_spin.setSuffix(" min")
            self.min_spin.setFixedWidth(112)
            self.min_spin.valueChanged.connect(self._on_spin_changed)
            after_lay.addWidget(self.min_spin)
            c_lay.addWidget(self.after_box)

            # Exact time row (hidden until toggled)
            self.exact_box = QtWidgets.QWidget()
            exact_lay = QtWidgets.QHBoxLayout(self.exact_box)
            exact_lay.setContentsMargins(0, 0, 0, 0)
            exact_lay.setSpacing(10)
            exact_lbl = QtWidgets.QLabel("Alert at:")
            self.time_edit = QtWidgets.QTimeEdit()
            default_dt = datetime.now() + timedelta(minutes=15)
            self.time_edit.setTime(QtCore.QTime(default_dt.hour, default_dt.minute))
            self.time_edit.setDisplayFormat("hh:mm AP")
            self.time_edit.setFixedWidth(140)
            self.time_edit.timeChanged.connect(lambda _t: self._update_preview())
            exact_lay.addWidget(exact_lbl)
            exact_lay.addWidget(self.time_edit)
            exact_lay.addStretch()
            self.exact_box.setVisible(False)
            c_lay.addWidget(self.exact_box)

            # Sound + Voice + Submit row
            bottom = QtWidgets.QHBoxLayout()
            bottom.setSpacing(10)
            self.sound_combo = QtWidgets.QComboBox()
            for key, label in audio.SOUND_LABELS.items():
                self.sound_combo.addItem(label, key)
            idx = self.sound_combo.findData(self.prefs["sound"])
            if idx >= 0:
                self.sound_combo.setCurrentIndex(idx)
            self.sound_combo.currentIndexChanged.connect(self._save_prefs)
            bottom.addWidget(self.sound_combo)

            self.speak_chk = QtWidgets.QCheckBox("Speak title")
            self.speak_chk.setChecked(bool(self.prefs["speak"]))
            self.speak_chk.toggled.connect(self._save_prefs)
            bottom.addWidget(self.speak_chk)

            test_btn = QtWidgets.QPushButton("Test Voice")
            test_btn.setObjectName("subtle")
            test_btn.clicked.connect(self._test_audio)
            bottom.addWidget(test_btn)

            bottom.addStretch()
            self.add_btn = QtWidgets.QPushButton("+ Set Reminder")
            self.add_btn.setObjectName("primary")
            self.add_btn.clicked.connect(self.create_reminder)
            bottom.addWidget(self.add_btn)
            c_lay.addLayout(bottom)

            self.feedback_lbl = QtWidgets.QLabel("")
            self.feedback_lbl.setObjectName("subtitle")
            self.feedback_lbl.setVisible(False)
            c_lay.addWidget(self.feedback_lbl)
            root.addWidget(card)

            # Active list header
            list_head = QtWidgets.QHBoxLayout()
            self.active_hdr = QtWidgets.QLabel("UPCOMING REMINDERS")
            self.active_hdr.setObjectName("sectionTitle")
            list_head.addWidget(self.active_hdr)
            list_head.addStretch()
            self.clear_btn = QtWidgets.QPushButton("Clear Completed")
            self.clear_btn.setObjectName("subtle")
            self.clear_btn.clicked.connect(self._clear_done)
            self.clear_btn.setVisible(False)
            list_head.addWidget(self.clear_btn)
            root.addLayout(list_head)

            # Scrollable list container
            scroll = QtWidgets.QScrollArea()
            scroll.setWidgetResizable(True)
            self.list_host = QtWidgets.QWidget()
            self.list_host.setStyleSheet("background: transparent;")
            self.list_layout = QtWidgets.QVBoxLayout(self.list_host)
            self.list_layout.setContentsMargins(0, 0, 4, 0)
            self.list_layout.setSpacing(10)
            self.list_layout.addStretch()
            scroll.setWidget(self.list_host)
            root.addWidget(scroll, 1)

            # 1-second UI tick (also acts as in-app fallback if systemd user daemon isn't running)
            self.tick_timer = QtCore.QTimer(self)
            self.tick_timer.timeout.connect(self._on_tick)
            self.tick_timer.start(1000)

            self._update_preview()
            self._refresh_list(force=True)
            self.title_input.setFocus()

        def _set_mode(self, mode: str):
            self.mode = mode
            self.after_btn.setChecked(mode == "after")
            self.exact_btn.setChecked(mode == "exact")
            self.after_box.setVisible(mode == "after")
            self.exact_box.setVisible(mode == "exact")
            if mode == "exact":
                dt = datetime.now() + timedelta(minutes=self.min_spin.value())
                self.time_edit.setTime(QtCore.QTime(dt.hour, dt.minute))
            self._update_preview()

        def _pick_preset(self, minutes: int):
            self.selected_minutes = minutes
            self.min_spin.blockSignals(True)
            self.min_spin.setValue(minutes)
            self.min_spin.blockSignals(False)
            for m, btn in self.preset_buttons.items():
                btn.setChecked(m == minutes)
            self._update_preview()

        def _on_spin_changed(self, value: int):
            self.selected_minutes = value
            for m, btn in self.preset_buttons.items():
                btn.setChecked(m == value)
            self._update_preview()

        def _save_prefs(self):
            sound = str(self.sound_combo.currentData() or store.DEFAULT_SOUND)
            speak = self.speak_chk.isChecked()
            self.prefs = store.save_prefs(sound=sound, speak=speak)

        def _update_preview(self):
            if self.mode == "after":
                due = time.time() + self.min_spin.value() * 60.0
            else:
                qt_time = self.time_edit.time()
                due = _compute_exact_due(qt_time.hour(), qt_time.minute())
            self.preview_lbl.setText(f"Alerts at {_format_clock(due)}")

        def _test_audio(self):
            sample = store.clean_title(self.title_input.text()) or "Time to take a quick break"
            sound = str(self.sound_combo.currentData() or store.DEFAULT_SOUND)
            speak = self.speak_chk.isChecked()
            self._show_feedback(f"Playing {audio.SOUND_LABELS.get(sound, 'chime')}…")
            audio.play_alert_async(sample, sound=sound, speak=speak)

        def _show_feedback(self, msg: str):
            self.feedback_lbl.setText(msg)
            self.feedback_lbl.setVisible(bool(msg))

        def create_reminder(self):
            title = store.clean_title(self.title_input.text())
            if not title:
                self._show_feedback("Type a reminder title first.")
                self.title_input.setFocus()
                return
            sound = str(self.sound_combo.currentData() or store.DEFAULT_SOUND)
            speak = self.speak_chk.isChecked()
            try:
                if self.mode == "after":
                    item = store.add_reminder(
                        title,
                        minutes=self.min_spin.value(),
                        sound=sound,
                        speak=speak,
                        path=store_file,
                    )
                else:
                    qt_time = self.time_edit.time()
                    due = _compute_exact_due(qt_time.hour(), qt_time.minute())
                    item = store.add_reminder(
                        title,
                        due_at=due,
                        sound=sound,
                        speak=speak,
                        path=store_file,
                    )
            except ValueError as err:
                self._show_feedback(str(err))
                return
            self.title_input.clear()
            self._show_feedback(f"Scheduled \"{item.title}\" for {_format_clock(item.due_at)}.")
            self._refresh_list(force=True)
            self.title_input.setFocus()

        def _on_tick(self):
            self._update_preview()
            if not self._daemon_active:
                daemon.poll_once(path=store_file)
            self._refresh_list(force=False)

        def _snooze_item(self, rid: str, minutes: int):
            store.snooze_reminder(rid, minutes, path=store_file)
            self._refresh_list(force=True)

        def _delete_item(self, rid: str):
            store.delete_reminder(rid, path=store_file)
            self._refresh_list(force=True)

        def _repeat_item(self, item: store.ReminderItem):
            store.add_reminder(
                item.title,
                minutes=max(1, item.duration_minutes),
                sound=item.sound,
                speak=item.speak,
                path=store_file,
            )
            self._refresh_list(force=True)

        def _clear_done(self):
            store.clear_completed(path=store_file)
            self._refresh_list(force=True)

        def _refresh_list(self, force: bool = False):
            items = store.list_reminders(path=store_file)
            now = time.time()
            pending = [i for i in items if i.status == "pending"]
            completed = [i for i in items if i.status != "pending"]
            self.active_hdr.setText(f"UPCOMING REMINDERS ({len(pending)})")
            self.clear_btn.setVisible(bool(completed))

            structure = [(i.id, i.status, int(i.due_at), i.title, i.sound, i.speak) for i in items]
            if not force and structure == self._last_structure:
                for item, cd_lbl, bar in self._live_rows:
                    remaining = max(0.0, item.due_at - now)
                    cd_lbl.setText(store.format_remaining(remaining))
                    total_span = max(1.0, item.due_at - item.created_at)
                    elapsed = max(0.0, min(total_span, now - item.created_at))
                    bar.setValue(int((elapsed / total_span) * 1000))
                return
            self._last_structure = structure
            self._live_rows = []

            while self.list_layout.count():
                child = self.list_layout.takeAt(0)
                w = child.widget()
                if w is not None:
                    w.deleteLater()

            if not pending and not completed:
                empty = QtWidgets.QFrame()
                empty.setObjectName("doneCard")
                e_lay = QtWidgets.QVBoxLayout(empty)
                e_lay.setContentsMargins(20, 26, 20, 26)
                lbl = QtWidgets.QLabel("No active reminders yet.\nType a title above, pick 10–60 minutes, and press Enter.")
                lbl.setObjectName("subtitle")
                lbl.setAlignment(QtCore.Qt.AlignCenter)
                e_lay.addWidget(lbl)
                self.list_layout.addWidget(empty)
                self.list_layout.addStretch()
                return

            for item in pending:
                card = QtWidgets.QFrame()
                card.setObjectName("itemCard")
                lay = QtWidgets.QVBoxLayout(card)
                lay.setContentsMargins(18, 14, 18, 14)
                lay.setSpacing(8)

                top = QtWidgets.QHBoxLayout()
                info = QtWidgets.QVBoxLayout()
                info.setSpacing(2)
                t_lbl = QtWidgets.QLabel(item.title)
                t_lbl.setObjectName("itemTitle")
                t_lbl.setWordWrap(True)
                sound_name = audio.SOUND_LABELS.get(item.sound, "Aurora Chime")
                voice_tag = "Voice + " if item.speak else ""
                meta = QtWidgets.QLabel(f"At {_format_clock(item.due_at)}  •  {voice_tag}{sound_name}")
                meta.setObjectName("itemMeta")
                info.addWidget(t_lbl)
                info.addWidget(meta)
                top.addLayout(info, 1)

                remaining = max(0.0, item.due_at - now)
                cd = QtWidgets.QLabel(store.format_remaining(remaining))
                cd.setObjectName("countdown")
                top.addWidget(cd, alignment=QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                lay.addLayout(top)

                total_span = max(1.0, item.due_at - item.created_at)
                elapsed = max(0.0, min(total_span, now - item.created_at))
                bar = QtWidgets.QProgressBar()
                bar.setRange(0, 1000)
                bar.setValue(int((elapsed / total_span) * 1000))
                bar.setTextVisible(False)
                lay.addWidget(bar)
                self._live_rows.append((item, cd, bar))

                btns = QtWidgets.QHBoxLayout()
                btns.setSpacing(8)
                plus10 = QtWidgets.QPushButton("+10m")
                plus10.setObjectName("subtle")
                plus10.clicked.connect(lambda _c=False, r=item: self._snooze_item(r.id, max(1, int((max(0, r.due_at - time.time()) / 60.0) + 10))))
                preview = QtWidgets.QPushButton("Play")
                preview.setObjectName("subtle")
                preview.clicked.connect(lambda _c=False, r=item: audio.play_alert_async(r.title, sound=r.sound, speak=r.speak))
                delete = QtWidgets.QPushButton("Remove")
                delete.setObjectName("danger")
                delete.clicked.connect(lambda _c=False, rid=item.id: self._delete_item(rid))
                btns.addStretch()
                btns.addWidget(plus10)
                btns.addWidget(preview)
                btns.addWidget(delete)
                lay.addLayout(btns)
                self.list_layout.addWidget(card)

            if completed:
                done_hdr = QtWidgets.QLabel("RECENT")
                done_hdr.setObjectName("sectionTitle")
                self.list_layout.addWidget(done_hdr)
                for item in completed[:8]:
                    card = QtWidgets.QFrame()
                    card.setObjectName("doneCard")
                    row = QtWidgets.QHBoxLayout(card)
                    row.setContentsMargins(16, 10, 16, 10)
                    row.setSpacing(10)
                    t_lbl = QtWidgets.QLabel(item.title)
                    t_lbl.setObjectName("doneTitle")
                    t_lbl.setWordWrap(True)
                    row.addWidget(t_lbl, 1)
                    when = QtWidgets.QLabel(_format_clock(item.due_at))
                    when.setObjectName("itemMeta")
                    row.addWidget(when)
                    rep = QtWidgets.QPushButton(f"Again ({item.duration_minutes}m)")
                    rep.setObjectName("subtle")
                    rep.clicked.connect(lambda _c=False, r=item: self._repeat_item(r))
                    row.addWidget(rep)
                    rm = QtWidgets.QPushButton("×")
                    rm.setObjectName("danger")
                    rm.setFixedWidth(32)
                    rm.clicked.connect(lambda _c=False, rid=item.id: self._delete_item(rid))
                    row.addWidget(rm)
                    self.list_layout.addWidget(card)

            self.list_layout.addStretch()

    win = RemindersWindow()

    def _on_ipc():
        client = server.nextPendingConnection()
        if client is not None:
            client.readAll()
            client.disconnectFromServer()
        win.showNormal()
        win.raise_()
        win.activateWindow()

    server.newConnection.connect(_on_ipc)
    try:
        from app_identity import show_window
        show_window(win, "devos-reminders")
    except Exception:
        win.show()
    return app.exec_()


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="devos-reminders", description="DevOS Reminders")
    parser.add_argument("--daemon", action="store_true", help="Run background reminder service")
    parser.add_argument("--alert", metavar="ID", help="Show floating alert popup for a due reminder")
    parser.add_argument("--store", metavar="PATH", help=argparse.SUPPRESS)
    sub = parser.add_subparsers(dest="cmd")

    add_p = sub.add_parser("add", help="Add a reminder from the command line")
    add_p.add_argument("minutes", type=int, help="Minutes from now (1-1440)")
    add_p.add_argument("title", nargs="+", help="Reminder title")
    add_p.add_argument("--sound", choices=store.SOUNDS, default=None)
    add_p.add_argument("--no-voice", action="store_true")

    sub.add_parser("list", help="List scheduled reminders")

    test_p = sub.add_parser("test", help="Preview alert chime and voice")
    test_p.add_argument("title", nargs="*", help="Sample title to speak")
    test_p.add_argument("--sound", choices=store.SOUNDS, default=None)
    test_p.add_argument("--no-voice", action="store_true")

    args = parser.parse_args(argv)

    if args.daemon:
        return daemon.run_daemon(path=args.store)
    if args.alert:
        return _run_alert_popup(args.alert, store_file=args.store)
    if args.cmd == "add":
        prefs = store.load_prefs()
        item = store.add_reminder(
            " ".join(args.title),
            minutes=args.minutes,
            sound=args.sound or prefs["sound"],
            speak=(not args.no_voice) and prefs["speak"],
            path=args.store,
        )
        _ensure_background_service()
        print(f"Reminder set: \"{item.title}\" at {_format_clock(item.due_at)} (in {item.duration_minutes} min)")
        return 0
    if args.cmd == "list":
        items = [i for i in store.list_reminders(path=args.store) if i.status == "pending"]
        if not items:
            print("No active reminders.")
            return 0
        now = time.time()
        for item in items:
            rem = store.format_remaining(max(0.0, item.due_at - now))
            print(f"  [{item.id}] {_format_clock(item.due_at)} ({rem} left) — {item.title}")
        return 0
    if args.cmd == "test":
        prefs = store.load_prefs()
        title = " ".join(args.title).strip() or "This is your DevOS reminder"
        audio.play_alert(title, sound=args.sound or prefs["sound"], speak=not args.no_voice)
        return 0
    return _run_manager_gui(store_file=args.store)


if __name__ == "__main__":
    raise SystemExit(main())
