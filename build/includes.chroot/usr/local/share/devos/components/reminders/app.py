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
import traceback

HERE = Path(__file__).resolve().parent
COMPONENTS_DIR = HERE.parent
if str(COMPONENTS_DIR) not in sys.path:
    sys.path.insert(0, str(COMPONENTS_DIR))

from reminders import audio  # noqa: E402
from reminders import daemon  # noqa: E402
from reminders import store  # noqa: E402

DELAY_UNITS = {
    "minutes": (60, 1440, (5, 15, 30, 60)),
    "hours": (3600, 24 * 365, (1, 2, 4, 8)),
    "days": (86400, 365, (1, 3, 7, 30)),
}

STYLE = """
QWidget#root {
    background: #080f1e;
    color: #ecf3ff;
    font-family: Inter, "Noto Sans", "Segoe UI", sans-serif;
    font-size: 10.5pt;
}
QLabel { background: transparent; color: #e4eeff; }
QLabel#heading {
    color: #f8fbff;
    font-size: 22pt;
    font-weight: 800;
}
QLabel#subtitle { color: #8ea4c4; font-size: 9.8pt; }
QLabel#liveClock {
    color: #f8fbff;
    font-family: "JetBrains Mono", "DejaVu Sans Mono", monospace;
    font-size: 13pt;
    font-weight: 700;
}
QLabel#liveDate {
    color: #8ea4c4;
    font-size: 8.8pt;
    font-weight: 500;
}
QLabel#sectionTitle {
    color: #7dd3fc;
    font-size: 8.8pt;
    font-weight: 700;
    letter-spacing: 1.2px;
}
QLabel#badgeOk {
    background: #0a2933;
    color: #5eead4;
    border: 1px solid #165363;
    border-radius: 11px;
    padding: 4px 11px;
    font-size: 8.5pt;
    font-weight: 700;
}
QLabel#schedulePreview {
    color: #bae6fd;
    font-weight: 700;
    font-size: 10pt;
}
QFrame#scheduleSummary {
    background: #0a1528;
    border: 1px solid #284467;
    border-radius: 13px;
}
QFrame#heroCard {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #13213a, stop:1 #0e192d);
    border: 1px solid #263d61;
    border-top: 2px solid #38bdf8;
    border-radius: 20px;
}
QFrame#cardActive {
    background: #101d33;
    border: 1px solid #22385c;
    border-left: 4px solid #38bdf8;
    border-radius: 14px;
}
QFrame#cardActive:hover {
    border-color: #38bdf8;
    background: #13233d;
}
QFrame#cardDone {
    background: #0d1627;
    border: 1px solid #1a2a44;
    border-radius: 12px;
}
QLabel#itemTitle {
    color: #f8fbff;
    font-size: 12pt;
    font-weight: 700;
}
QLabel#doneTitle {
    color: #8fa5c4;
    font-size: 10.2pt;
    font-weight: 600;
}
QLabel#itemMeta {
    color: #8fa5c4;
    font-size: 9pt;
}
QLabel#countdown {
    color: #38bdf8;
    font-family: "JetBrains Mono", "DejaVu Sans Mono", monospace;
    font-size: 16pt;
    font-weight: 800;
}
QLineEdit#titleInput {
    background: #091222;
    color: #f8fbff;
    border: 1.5px solid #2a4369;
    border-radius: 13px;
    padding: 13px 15px;
    font-size: 11.5pt;
    font-weight: 500;
}
QLineEdit#titleInput:focus {
    border: 2px solid #38bdf8;
    background: #0a162a;
}
QSpinBox, QDateEdit, QTimeEdit, QComboBox {
    background: #091222;
    color: #f8fbff;
    border: 1px solid #2a4369;
    border-radius: 10px;
    padding: 7px 11px;
    font-weight: 600;
}
QSpinBox:focus, QDateEdit:focus, QTimeEdit:focus, QComboBox:focus {
    border-color: #38bdf8;
}
QPushButton#presetChip {
    background: #13223b;
    color: #c9dbf4;
    border: 1px solid #263d61;
    border-radius: 10px;
    padding: 7px 11px;
    font-weight: 700;
}
QPushButton#presetChip:hover {
    background: #1b3154;
    border-color: #38bdf8;
    color: #ffffff;
}
QPushButton#presetChip:checked {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #38bdf8, stop:1 #0284c7);
    color: #051120;
    border: 1px solid #bae6fd;
}
QPushButton#modeBtn {
    background: #0e1a2f;
    color: #93aac9;
    border: 1px solid #233859;
    border-radius: 9px;
    padding: 9px 12px;
    font-weight: 600;
}
QPushButton#modeBtn:hover { border-color: #38bdf8; }
QPushButton#modeBtn:checked {
    background: #1a355b;
    color: #f0f9ff;
    border-color: #38bdf8;
}
QPushButton#primaryBtn {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #0ea5e9, stop:1 #2563eb);
    color: #ffffff;
    border: 1px solid #7dd3fc;
    border-radius: 12px;
    padding: 11px 22px;
    font-size: 10.8pt;
    font-weight: 700;
}
QPushButton#primaryBtn:hover {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #38bdf8, stop:1 #3b82f6);
}
QPushButton#pillBtn {
    background: #13223a;
    color: #c5d7f2;
    border: 1px solid #273e62;
    border-radius: 9px;
    padding: 6px 12px;
    font-size: 9.2pt;
    font-weight: 600;
}
QPushButton#pillBtn:hover {
    color: #ffffff;
    border-color: #38bdf8;
    background: #1b3152;
}
QPushButton#dangerBtn {
    background: #1f1422;
    color: #fca5a5;
    border: 1px solid #522536;
    border-radius: 9px;
    padding: 6px 11px;
    font-size: 9.2pt;
    font-weight: 600;
}
QPushButton#dangerBtn:hover {
    background: #3f1828;
    border-color: #f87171;
    color: #ffffff;
}
QProgressBar {
    background: #091222;
    border: none;
    border-radius: 3px;
    max-height: 6px;
    min-height: 6px;
}
QProgressBar::chunk {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #0284c7, stop:0.65 #38bdf8, stop:1 #fbbf24);
    border-radius: 3px;
}
QScrollArea { background: transparent; border: none; }
QCheckBox { color: #d8e7fb; spacing: 8px; font-weight: 600; }
"""

ALERT_STYLE = """
QFrame#alertRoot {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #132341, stop:1 #0a1426);
    color: #f8fbff;
    border: 2px solid #38bdf8;
    border-top: 4px solid #fbbf24;
    border-radius: 22px;
    font-family: Inter, "Noto Sans", "Segoe UI", sans-serif;
}
QLabel { background: transparent; color: #eaf2ff; }
QLabel#alertEyebrow {
    color: #fde68a;
    font-size: 9pt;
    font-weight: 800;
    letter-spacing: 1.5px;
}
QLabel#alertTitle {
    color: #ffffff;
    font-size: 18pt;
    font-weight: 800;
}
QLabel#alertStatus {
    color: #7dd3fc;
    font-size: 9.5pt;
    font-weight: 600;
}
QPushButton#alertAction {
    background: #162947;
    color: #e2ecfb;
    border: 1px solid #2b456d;
    border-radius: 10px;
    padding: 9px 14px;
    font-weight: 600;
}
QPushButton#alertAction:hover {
    background: #203b63;
    border-color: #38bdf8;
    color: #ffffff;
}
QPushButton#alertDismiss {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #0ea5e9, stop:1 #2563eb);
    color: #ffffff;
    border: 1px solid #7dd3fc;
    border-radius: 11px;
    padding: 10px 22px;
    font-size: 10.5pt;
    font-weight: 700;
}
QPushButton#alertDismiss:hover {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #38bdf8, stop:1 #3b82f6);
}
"""


def _qt_modules():
    """Load PyQt5 (primary on DevOS) or PyQt6 seamlessly, with optional QtNetwork."""
    try:
        from PyQt5 import QtCore, QtGui, QtWidgets
        try:
            from PyQt5 import QtNetwork
        except ImportError:
            QtNetwork = None
        return QtCore, QtGui, QtWidgets, QtNetwork, 5
    except ImportError:
        from PyQt6 import QtCore, QtGui, QtWidgets  # type: ignore
        try:
            from PyQt6 import QtNetwork  # type: ignore
        except ImportError:
            QtNetwork = None
        return QtCore, QtGui, QtWidgets, QtNetwork, 6


def _log_error(context: str, exc: BaseException) -> Path:
    state = Path(os.environ.get("XDG_STATE_HOME") or (Path.home() / ".local/state")) / "devos"
    state.mkdir(parents=True, exist_ok=True)
    log_file = state / "reminders.log"
    with open(log_file, "a", encoding="utf-8") as fh:
        fh.write(f"\n[{time.strftime('%Y-%m-%d %H:%M:%S')}] {context}: {exc}\n")
        traceback.print_exc(file=fh)
    return log_file


def _find_icon_file() -> Path | None:
    for root in (
        Path("/usr/share/icons/hicolor"),
        Path.home() / ".local/share/icons/hicolor",
        HERE.parent.parent / "build/includes.chroot/usr/share/icons/hicolor",
    ):
        for rel in (
            "256x256/apps/devos-reminders.png",
            "128x128/apps/devos-reminders.png",
            "48x48/apps/devos-reminders.png",
            "scalable/apps/devos-reminders.svg",
        ):
            cand = root / rel
            if cand.is_file():
                return cand
    return None


def _ensure_background_service() -> bool:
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


def _format_due(ts: float) -> str:
    return f"{time.strftime('%a, %d %b %Y', time.localtime(ts))} · {_format_clock(ts)}"


def _delay_seconds(amount: int, unit: str) -> int:
    multiplier, maximum, _presets = DELAY_UNITS[unit]
    if not 1 <= amount <= maximum:
        raise ValueError(f"Choose a delay between 1 and {maximum} {unit}.")
    return amount * multiplier


def _local_due(dt: datetime) -> float:
    due = dt.timestamp()
    if datetime.fromtimestamp(due) != dt:
        raise ValueError("This local time is skipped by a clock change. Choose another time.")
    return due


def _init_qt_app():
    QtCore, QtGui, QtWidgets, _QtNetwork, qt_ver = _qt_modules()
    try:
        from app_identity import apply as apply_identity, prepare
        prepare("devos-reminders")
    except Exception:
        apply_identity = None

    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication(sys.argv)
    app.setApplicationName("devos-reminders")
    app.setApplicationDisplayName("Reminders • DevOS")
    try:
        app.setDesktopFileName("devos-reminders")
    except Exception:
        pass
    if apply_identity is not None:
        try:
            apply_identity(app, "devos-reminders")
        except Exception:
            pass
    icon_file = _find_icon_file()
    if icon_file is not None:
        icon = QtGui.QIcon(str(icon_file))
        if not icon.isNull():
            app.setWindowIcon(icon)
    if qt_ver == 5:
        try:
            from devos_appearance import install as install_appearance
            install_appearance(app)
        except Exception:
            pass
    return app


def _run_alert_popup(reminder_id: str, store_file: str | None = None) -> int:
    QtCore, QtGui, QtWidgets, _QtNetwork, qt_ver = _qt_modules()

    item = store.get_reminder(reminder_id, path=store_file)
    if item is None:
        return 0

    app = _init_qt_app()
    win_flags = (
        QtCore.Qt.WindowType.Window
        | QtCore.Qt.WindowType.FramelessWindowHint
        | QtCore.Qt.WindowType.WindowStaysOnTopHint
        | QtCore.Qt.WindowType.Tool
        if qt_ver == 6
        else QtCore.Qt.Window
        | QtCore.Qt.FramelessWindowHint
        | QtCore.Qt.WindowStaysOnTopHint
        | QtCore.Qt.Tool
    )
    wa_translucent = QtCore.Qt.WidgetAttribute.WA_TranslucentBackground if qt_ver == 6 else QtCore.Qt.WA_TranslucentBackground
    align_center = QtCore.Qt.AlignmentFlag.AlignCenter if qt_ver == 6 else QtCore.Qt.AlignCenter
    key_esc = QtCore.Qt.Key.Key_Escape if qt_ver == 6 else QtCore.Qt.Key_Escape
    key_ret = QtCore.Qt.Key.Key_Return if qt_ver == 6 else QtCore.Qt.Key_Return
    key_ent = QtCore.Qt.Key.Key_Enter if qt_ver == 6 else QtCore.Qt.Key_Enter
    smooth_tf = QtCore.Qt.TransformationMode.SmoothTransformation if qt_ver == 6 else QtCore.Qt.SmoothTransformation
    keep_ar = QtCore.Qt.AspectRatioMode.KeepAspectRatio if qt_ver == 6 else QtCore.Qt.KeepAspectRatio

    class AlertPopup(QtWidgets.QWidget):
        audio_done = QtCore.pyqtSignal()

        def __init__(self, reminder: store.ReminderItem):
            super().__init__(None, win_flags)
            self.reminder = reminder
            self.setAttribute(wa_translucent, True)
            self.setWindowTitle(f"Reminder — {reminder.title}")
            self.setFixedWidth(480)

            outer = QtWidgets.QVBoxLayout(self)
            outer.setContentsMargins(12, 12, 12, 12)

            card = QtWidgets.QFrame()
            card.setObjectName("alertRoot")
            card.setStyleSheet(ALERT_STYLE)
            shadow = QtWidgets.QGraphicsDropShadowEffect(card)
            shadow.setBlurRadius(32)
            shadow.setOffset(0, 10)
            shadow.setColor(QtGui.QColor(0, 0, 0, 190))
            card.setGraphicsEffect(shadow)
            outer.addWidget(card)

            layout = QtWidgets.QVBoxLayout(card)
            layout.setContentsMargins(24, 22, 24, 22)
            layout.setSpacing(15)

            top = QtWidgets.QHBoxLayout()
            top.setSpacing(14)
            icon_lbl = QtWidgets.QLabel()
            icon_lbl.setFixedSize(48, 48)
            icon_lbl.setAlignment(align_center)
            icon_path = _find_icon_file()
            if icon_path is not None:
                pm = QtGui.QPixmap(str(icon_path)).scaled(48, 48, keep_ar, smooth_tf)
                icon_lbl.setPixmap(pm)
            else:
                icon_lbl.setText("🔔")
            top.addWidget(icon_lbl)

            head = QtWidgets.QVBoxLayout()
            head.setSpacing(3)
            eyebrow = QtWidgets.QLabel(f"REMINDER  •  {_format_clock(reminder.due_at)}")
            eyebrow.setObjectName("alertEyebrow")
            head.addWidget(eyebrow)
            sound_name = audio.SOUND_LABELS.get(reminder.sound, "Celestial Chime")
            self.status_lbl = QtWidgets.QLabel(
                f"Playing {sound_name} & speaking title…" if reminder.speak else f"Playing {sound_name}…"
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
            for label, fn in (
                ("Snooze 5m", lambda: self._snooze(5)),
                ("Snooze 10m", lambda: self._snooze(10)),
                ("Replay", self._play),
            ):
                btn = QtWidgets.QPushButton(label)
                btn.setObjectName("alertAction")
                btn.clicked.connect(fn)
                actions.addWidget(btn)
            actions.addStretch()
            dismiss = QtWidgets.QPushButton("Dismiss")
            dismiss.setObjectName("alertDismiss")
            dismiss.setDefault(True)
            dismiss.clicked.connect(self._dismiss)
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
            sound_name = audio.SOUND_LABELS.get(self.reminder.sound, "Celestial Chime")
            self.status_lbl.setText(
                f"Speaking reminder ({sound_name})…" if self.reminder.speak else f"Playing {sound_name}…"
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
            if event.key() in (key_esc, key_ret, key_ent):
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
    return app.exec() if qt_ver == 6 else app.exec_()


def _run_manager_gui(store_file: str | None = None) -> int:
    QtCore, QtGui, QtWidgets, QtNetwork, qt_ver = _qt_modules()
    app = _init_qt_app()

    # Optional single-instance IPC (gracefully skipped if QtNetwork is unavailable).
    server = None
    if QtNetwork is not None:
        try:
            uid = os.getuid() if hasattr(os, "getuid") else os.getpid()
            server_name = f"devos-reminders-{uid}"
            sock = QtNetwork.QLocalSocket()
            sock.connectToServer(server_name)
            if sock.waitForConnected(200):
                sock.write(b"show")
                sock.flush()
                sock.waitForBytesWritten(200)
                return 0
            QtNetwork.QLocalServer.removeServer(server_name)
            server = QtNetwork.QLocalServer(app)
            if hasattr(QtNetwork.QLocalServer, "UserAccessOption"):
                server.setSocketOptions(QtNetwork.QLocalServer.UserAccessOption)
            server.listen(server_name)
        except Exception:
            server = None

    daemon_ready = _ensure_background_service()
    align_right = QtCore.Qt.AlignmentFlag.AlignRight if qt_ver == 6 else QtCore.Qt.AlignRight
    align_vcenter = QtCore.Qt.AlignmentFlag.AlignVCenter if qt_ver == 6 else QtCore.Qt.AlignVCenter
    align_center = QtCore.Qt.AlignmentFlag.AlignCenter if qt_ver == 6 else QtCore.Qt.AlignCenter
    smooth_tf = QtCore.Qt.TransformationMode.SmoothTransformation if qt_ver == 6 else QtCore.Qt.SmoothTransformation
    keep_ar = QtCore.Qt.AspectRatioMode.KeepAspectRatio if qt_ver == 6 else QtCore.Qt.KeepAspectRatio

    class RemindersWindow(QtWidgets.QWidget):
        def __init__(self):
            super().__init__()
            self.setObjectName("root")
            self.setStyleSheet(STYLE)
            self.setWindowTitle("Reminders — DevOS")
            self.setMinimumSize(620, 565)
            self.resize(720, 690)
            self.prefs = store.load_prefs()
            self.mode = "after"
            self._daemon_active = daemon_ready
            self._last_structure = None
            self._live_rows = []

            root = QtWidgets.QVBoxLayout(self)
            root.setContentsMargins(24, 20, 24, 20)
            root.setSpacing(14)

            # Premium header with app icon + live digital clock + service status
            header = QtWidgets.QHBoxLayout()
            header.setSpacing(14)

            icon_box = QtWidgets.QLabel()
            icon_box.setFixedSize(52, 52)
            icon_box.setAlignment(align_center)
            icon_path = _find_icon_file()
            if icon_path is not None:
                icon_box.setPixmap(QtGui.QPixmap(str(icon_path)).scaled(52, 52, keep_ar, smooth_tf))
            else:
                icon_box.setText("🔔")
            header.addWidget(icon_box)

            title_col = QtWidgets.QVBoxLayout()
            title_col.setSpacing(1)
            heading = QtWidgets.QLabel("Reminders")
            heading.setObjectName("heading")
            title_col.addWidget(heading)
            header.addLayout(title_col, 1)

            right_col = QtWidgets.QVBoxLayout()
            right_col.setSpacing(3)
            self.clock_lbl = QtWidgets.QLabel("")
            self.clock_lbl.setObjectName("liveClock")
            self.clock_lbl.setAlignment(align_right)
            self.date_lbl = QtWidgets.QLabel("")
            self.date_lbl.setObjectName("liveDate")
            self.date_lbl.setAlignment(align_right)
            status_badge = QtWidgets.QLabel(
                "● Background alerts active" if self._daemon_active else "● Live timer active"
            )
            status_badge.setObjectName("badgeOk")
            right_col.addWidget(self.clock_lbl)
            right_col.addWidget(self.date_lbl)
            right_col.addWidget(status_badge, alignment=align_right)
            header.addLayout(right_col)
            root.addLayout(header)

            # Hero Quick-Create Card
            card = QtWidgets.QFrame()
            card.setObjectName("heroCard")
            c_lay = QtWidgets.QVBoxLayout(card)
            c_lay.setContentsMargins(22, 20, 22, 20)
            c_lay.setSpacing(14)

            self.title_input = QtWidgets.QLineEdit()
            self.title_input.setObjectName("titleInput")
            self.title_input.setAccessibleName("Reminder title")
            self.title_input.setMinimumHeight(49)
            self.title_input.setMaxLength(store.MAX_TITLE_LEN)
            self.title_input.setPlaceholderText("What should I remind you about?")
            self.title_input.returnPressed.connect(self.create_reminder)
            c_lay.addWidget(self.title_input)

            mode_row = QtWidgets.QHBoxLayout()
            mode_row.setSpacing(8)
            self.mode_buttons = QtWidgets.QButtonGroup(self)
            for index, (mode, label) in enumerate((
                ("after", "After a delay"), ("exact", "Date and time"), ("monthly", "Monthly"),
            )):
                button = QtWidgets.QPushButton(label)
                button.setObjectName("modeBtn")
                button.setCheckable(True)
                button.setChecked(mode == self.mode)
                button.clicked.connect(lambda _checked, selected=mode: self._set_mode(selected))
                self.mode_buttons.addButton(button, index)
                mode_row.addWidget(button, 1)
            c_lay.addLayout(mode_row)

            self.after_box = QtWidgets.QWidget()
            self.after_box.setStyleSheet("background: transparent;")
            after_lay = QtWidgets.QHBoxLayout(self.after_box)
            after_lay.setContentsMargins(0, 0, 0, 0)
            after_lay.setSpacing(7)
            self.preset_buttons = QtWidgets.QButtonGroup(self)
            for index in range(4):
                btn = QtWidgets.QPushButton()
                btn.setObjectName("presetChip")
                btn.setCheckable(True)
                btn.clicked.connect(lambda _checked, slot=index: self._pick_preset(slot))
                self.preset_buttons.addButton(btn, index)
                after_lay.addWidget(btn)
            self.preset_buttons.setExclusive(False)
            after_lay.addStretch()
            self.delay_spin = QtWidgets.QSpinBox()
            self.delay_spin.setAccessibleName("Delay amount")
            self.delay_spin.setRange(1, 1440)
            self.delay_spin.setValue(15)
            self.delay_spin.setMinimumWidth(78)
            self.delay_spin.valueChanged.connect(self._update_preview)
            after_lay.addWidget(self.delay_spin)
            self.unit_combo = QtWidgets.QComboBox()
            self.unit_combo.setAccessibleName("Delay unit")
            for unit in DELAY_UNITS:
                self.unit_combo.addItem(unit.capitalize(), unit)
            self.unit_combo.currentIndexChanged.connect(self._change_unit)
            after_lay.addWidget(self.unit_combo)
            c_lay.addWidget(self.after_box)

            self.exact_box = QtWidgets.QWidget()
            self.exact_box.setStyleSheet("background: transparent;")
            exact_lay = QtWidgets.QHBoxLayout(self.exact_box)
            exact_lay.setContentsMargins(0, 0, 0, 0)
            exact_lay.setSpacing(10)
            date_caption = QtWidgets.QLabel("Date")
            self.date_edit = QtWidgets.QDateEdit()
            date_caption.setBuddy(self.date_edit)
            self.date_edit.setAccessibleName("First reminder date")
            self.date_edit.setCalendarPopup(True)
            self.date_edit.setDisplayFormat("ddd, dd MMM yyyy")
            self.date_edit.setMinimumDate(QtCore.QDate.currentDate())
            self.date_edit.setMaximumDate(QtCore.QDate(2099, 12, 31))
            default_dt = datetime.now() + timedelta(minutes=15)
            self.date_edit.setDate(QtCore.QDate(default_dt.year, default_dt.month, default_dt.day))
            self.date_edit.dateChanged.connect(self._update_preview)
            exact_lay.addWidget(date_caption)
            exact_lay.addWidget(self.date_edit, 1)
            time_caption = QtWidgets.QLabel("Time")
            self.time_edit = QtWidgets.QTimeEdit()
            time_caption.setBuddy(self.time_edit)
            self.time_edit.setAccessibleName("Reminder time")
            self.time_edit.setTime(QtCore.QTime(default_dt.hour, default_dt.minute))
            self.time_edit.setDisplayFormat("hh:mm AP")
            self.time_edit.setFixedWidth(144)
            self.time_edit.timeChanged.connect(lambda _t: self._update_preview())
            exact_lay.addWidget(time_caption)
            exact_lay.addWidget(self.time_edit)
            self.exact_box.setVisible(False)
            c_lay.addWidget(self.exact_box)

            summary = QtWidgets.QFrame()
            summary.setObjectName("scheduleSummary")
            summary_layout = QtWidgets.QVBoxLayout(summary)
            summary_layout.setContentsMargins(13, 9, 13, 9)
            summary_layout.setSpacing(3)
            self.preview_lbl = QtWidgets.QLabel()
            self.preview_lbl.setObjectName("schedulePreview")
            self.preview_lbl.setWordWrap(True)
            summary_layout.addWidget(self.preview_lbl)
            self.monthly_note = QtWidgets.QLabel()
            self.monthly_note.setObjectName("subtitle")
            self.monthly_note.setWordWrap(True)
            summary_layout.addWidget(self.monthly_note)
            c_lay.addWidget(summary)

            # Audio + Voice + Set button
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

            test_btn = QtWidgets.QPushButton("Play chime")
            test_btn.setObjectName("pillBtn")
            test_btn.clicked.connect(self._test_audio)
            bottom.addWidget(test_btn)

            bottom.addStretch()
            self.add_btn = QtWidgets.QPushButton("Set reminder")
            self.add_btn.setObjectName("primaryBtn")
            self.add_btn.clicked.connect(self.create_reminder)
            bottom.addWidget(self.add_btn)
            c_lay.addLayout(bottom)

            self.feedback_lbl = QtWidgets.QLabel("")
            self.feedback_lbl.setObjectName("subtitle")
            self.feedback_lbl.setWordWrap(True)
            self.feedback_lbl.setVisible(False)
            c_lay.addWidget(self.feedback_lbl)
            root.addWidget(card)

            # Upcoming header
            list_head = QtWidgets.QHBoxLayout()
            self.active_hdr = QtWidgets.QLabel("Upcoming")
            self.active_hdr.setObjectName("sectionTitle")
            list_head.addWidget(self.active_hdr)
            list_head.addStretch()
            self.clear_btn = QtWidgets.QPushButton("Clear Completed")
            self.clear_btn.setObjectName("pillBtn")
            self.clear_btn.clicked.connect(self._clear_done)
            self.clear_btn.setVisible(False)
            list_head.addWidget(self.clear_btn)
            root.addLayout(list_head)

            scroll = QtWidgets.QScrollArea()
            scroll.setWidgetResizable(True)
            self.list_host = QtWidgets.QWidget()
            self.list_host.setStyleSheet("background: transparent;")
            self.list_layout = QtWidgets.QVBoxLayout(self.list_host)
            constraints = getattr(QtWidgets.QLayout, "SizeConstraint", QtWidgets.QLayout)
            self.list_layout.setSizeConstraint(constraints.SetMinAndMaxSize)
            self.list_layout.setContentsMargins(0, 0, 4, 0)
            self.list_layout.setSpacing(10)
            self.list_layout.addStretch()
            scroll.setWidget(self.list_host)
            root.addWidget(scroll, 1)

            self.tick_timer = QtCore.QTimer(self)
            self.tick_timer.timeout.connect(self._on_tick)
            self.tick_timer.start(1000)

            self._update_clock()
            self._change_unit()
            self._refresh_list(force=True)
            self.title_input.setFocus()

        def _update_clock(self):
            now_lt = time.localtime()
            self.clock_lbl.setText(time.strftime("%I:%M:%S %p", now_lt).lstrip("0"))
            self.date_lbl.setText(time.strftime("%a, %b %d", now_lt))

        def _set_mode(self, mode: str):
            self.mode = mode
            self.after_box.setVisible(mode == "after")
            self.exact_box.setVisible(mode != "after")
            self._update_preview()

        def _change_unit(self):
            unit = self.unit_combo.currentData()
            _multiplier, maximum, presets = DELAY_UNITS[unit]
            suffix = {"minutes": "m", "hours": "h", "days": "d"}[unit]
            self.delay_spin.setMaximum(maximum)
            self.delay_spin.setValue(15 if unit == "minutes" else 1)
            for index, value in enumerate(presets):
                self.preset_buttons.button(index).setText(f"{value}{suffix}")
            self._update_preview()

        def _pick_preset(self, index: int):
            presets = DELAY_UNITS[self.unit_combo.currentData()][2]
            self.delay_spin.setValue(presets[index])
            self._update_preview()

        def _save_prefs(self):
            sound = str(self.sound_combo.currentData() or store.DEFAULT_SOUND)
            speak = self.speak_chk.isChecked()
            self.prefs = store.save_prefs(sound=sound, speak=speak)

        def _due_at(self, now: float) -> float:
            if self.mode == "after":
                return now + _delay_seconds(self.delay_spin.value(), self.unit_combo.currentData())
            dt = datetime.combine(self.date_edit.date().toPyDate(), self.time_edit.time().toPyTime())
            due = _local_due(dt)
            if due <= now:
                raise ValueError("Choose a date and time in the future.")
            return due

        def _update_preview(self, *_args):
            now = time.time()
            if self.mode == "after":
                presets = DELAY_UNITS[self.unit_combo.currentData()][2]
                for index, value in enumerate(presets):
                    self.preset_buttons.button(index).setChecked(value == self.delay_spin.value())
            monthly = self.mode == "monthly"
            self.monthly_note.setVisible(monthly)
            if monthly:
                day = self.date_edit.date().day()
                note = f"Repeats on day {day} of each month"
                if day > 28:
                    note += ", or the last day in shorter months"
                self.monthly_note.setText(note)
            try:
                due = self._due_at(now)
            except ValueError as err:
                self.preview_lbl.setText(str(err))
                self.add_btn.setEnabled(False)
            else:
                self.preview_lbl.setText(f"{'First alert' if monthly else 'Alert'} · {_format_due(due)}")
                self.add_btn.setEnabled(True)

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
                now = time.time()
                item = store.add_reminder(
                    title, due_at=self._due_at(now), monthly=self.mode == "monthly",
                    sound=sound, speak=speak, path=store_file, now=now,
                )
            except ValueError as err:
                self._show_feedback(str(err))
                return
            self.title_input.clear()
            self._show_feedback(f"Scheduled for {_format_due(item.due_at)}.")
            self._refresh_list(force=True)
            self.title_input.setFocus()

        def _on_tick(self):
            self._update_clock()
            self._update_preview()
            if not self._daemon_active:
                daemon.poll_once(path=store_file)
            self._refresh_list(force=False)

        def _postpone_item(self, rid: str):
            store.postpone_reminder(rid, path=store_file)
            self._refresh_list(force=True)

        def _delete_item(self, rid: str):
            store.delete_reminder(rid, path=store_file)
            self._refresh_list(force=True)

        def _repeat_item(self, item: store.ReminderItem):
            store.add_reminder(
                item.title,
                due_at=time.time() + max(1, item.duration_minutes) * 60,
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
            self.active_hdr.setText(f"Upcoming ({len(pending)})")
            self.clear_btn.setVisible(bool(completed))

            structure = [(i.id, i.status, i.due_at, i.title, i.sound, i.speak, i.monthly_anchor) for i in items]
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
                    w.hide()
                    w.deleteLater()

            if not pending and not completed:
                empty = QtWidgets.QFrame()
                empty.setObjectName("cardDone")
                e_lay = QtWidgets.QVBoxLayout(empty)
                e_lay.setContentsMargins(20, 30, 20, 30)
                lbl = QtWidgets.QLabel(
                    "No reminders scheduled"
                )
                lbl.setObjectName("subtitle")
                lbl.setAlignment(align_center)
                e_lay.addWidget(lbl)
                self.list_layout.addWidget(empty)
                self.list_layout.addStretch()
                return

            for item in pending:
                card = QtWidgets.QFrame()
                card.setObjectName("cardActive")
                lay = QtWidgets.QVBoxLayout(card)
                lay.setContentsMargins(18, 14, 18, 14)
                lay.setSpacing(8)

                top = QtWidgets.QHBoxLayout()
                info = QtWidgets.QVBoxLayout()
                info.setSpacing(3)
                t_lbl = QtWidgets.QLabel(item.title)
                t_lbl.setObjectName("itemTitle")
                t_lbl.setWordWrap(True)
                sound_name = audio.SOUND_LABELS.get(item.sound, "Celestial Chime")
                voice_tag = "Voice + " if item.speak else ""
                recurrence = "  ·  Monthly" if item.monthly_anchor else ""
                meta = QtWidgets.QLabel(f"{_format_due(item.due_at)}{recurrence}  ·  {voice_tag}{sound_name}")
                meta.setObjectName("itemMeta")
                meta.setWordWrap(True)
                info.addWidget(t_lbl)
                info.addWidget(meta)
                top.addLayout(info, 1)

                remaining = max(0.0, item.due_at - now)
                cd = QtWidgets.QLabel(store.format_remaining(remaining))
                cd.setObjectName("countdown")
                top.addWidget(cd, alignment=align_right | align_vcenter)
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
                plus10.setObjectName("pillBtn")
                plus10.setToolTip("Postpone this alert by ten minutes")
                plus10.clicked.connect(lambda _checked, rid=item.id: self._postpone_item(rid))
                preview = QtWidgets.QPushButton("Play")
                preview.setObjectName("pillBtn")
                preview.clicked.connect(
                    lambda _c=False, r=item: audio.play_alert_async(r.title, sound=r.sound, speak=r.speak)
                )
                delete = QtWidgets.QPushButton("Stop monthly" if item.monthly_anchor else "Remove")
                delete.setObjectName("dangerBtn")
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
                    card.setObjectName("cardDone")
                    row = QtWidgets.QHBoxLayout(card)
                    row.setContentsMargins(16, 10, 16, 10)
                    row.setSpacing(10)
                    t_lbl = QtWidgets.QLabel(item.title)
                    t_lbl.setObjectName("doneTitle")
                    t_lbl.setWordWrap(True)
                    row.addWidget(t_lbl, 1)
                    when = QtWidgets.QLabel(_format_due(item.due_at))
                    when.setObjectName("itemMeta")
                    row.addWidget(when)
                    rep = QtWidgets.QPushButton("Again")
                    rep.setToolTip(f"Remind me again in {store.format_remaining(item.duration_minutes * 60)}")
                    rep.setObjectName("pillBtn")
                    rep.clicked.connect(lambda _c=False, r=item: self._repeat_item(r))
                    row.addWidget(rep)
                    rm = QtWidgets.QPushButton("×")
                    rm.setObjectName("dangerBtn")
                    rm.setFixedWidth(32)
                    rm.clicked.connect(lambda _c=False, rid=item.id: self._delete_item(rid))
                    row.addWidget(rm)
                    self.list_layout.addWidget(card)

            self.list_layout.addStretch()

    win = RemindersWindow()

    if server is not None:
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
        win.raise_()
        win.activateWindow()
    return app.exec() if qt_ver == 6 else app.exec_()


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="devos-reminders", description="DevOS Reminders")
    parser.add_argument("--daemon", action="store_true", help="Run background reminder service")
    parser.add_argument("--alert", metavar="ID", help="Show floating alert popup for a due reminder")
    parser.add_argument("--store", metavar="PATH", help=argparse.SUPPRESS)
    sub = parser.add_subparsers(dest="cmd")

    add_p = sub.add_parser("add", help="Add a reminder from the command line")
    add_p.add_argument("amount", type=int, help="Delay amount (minutes by default)")
    add_p.add_argument("title", nargs="+", help="Reminder title")
    add_p.add_argument("--unit", choices=DELAY_UNITS, default="minutes")
    add_p.add_argument("--sound", choices=store.SOUNDS, default=None)
    add_p.add_argument("--no-voice", action="store_true")

    at_p = sub.add_parser("at", help="Schedule a local date and time")
    at_p.add_argument("date", metavar="YYYY-MM-DD")
    at_p.add_argument("time", metavar="HH:MM")
    at_p.add_argument("title", nargs="+", help="Reminder title")
    at_p.add_argument("--monthly", action="store_true", help="Repeat on the same day of each month")
    at_p.add_argument("--sound", choices=store.SOUNDS)
    at_p.add_argument("--no-voice", action="store_true")

    sub.add_parser("list", help="List scheduled reminders")

    test_p = sub.add_parser("test", help="Preview alert chime and voice")
    test_p.add_argument("title", nargs="*", help="Sample title to speak")
    test_p.add_argument("--sound", choices=store.SOUNDS, default=None)
    test_p.add_argument("--no-voice", action="store_true")

    args = parser.parse_args(argv)

    try:
        if args.daemon:
            return daemon.run_daemon(path=args.store)
        if args.alert:
            return _run_alert_popup(args.alert, store_file=args.store)
        if args.cmd in ("add", "at"):
            now = time.time()
            try:
                if args.cmd == "add":
                    due = now + _delay_seconds(args.amount, args.unit)
                else:
                    dt = datetime.strptime(f"{args.date} {args.time}", "%Y-%m-%d %H:%M")
                    due = _local_due(dt)
                    if due <= now:
                        raise ValueError("Choose a date and time in the future.")
            except (ValueError, OverflowError, OSError) as err:
                parser.error(str(err))
            prefs = store.load_prefs()
            item = store.add_reminder(
                " ".join(args.title),
                due_at=due,
                monthly=getattr(args, "monthly", False),
                sound=args.sound or prefs["sound"],
                speak=(not args.no_voice) and prefs["speak"],
                now=now,
                path=args.store,
            )
            _ensure_background_service()
            suffix = " (monthly)" if item.monthly_anchor else ""
            print(f'Reminder set: "{item.title}" for {_format_due(item.due_at)}{suffix}')
            return 0
        if args.cmd == "list":
            items = [i for i in store.list_reminders(path=args.store) if i.status == "pending"]
            if not items:
                print("No active reminders.")
                return 0
            now = time.time()
            for item in items:
                rem = store.format_remaining(max(0.0, item.due_at - now))
                suffix = " · monthly" if item.monthly_anchor else ""
                print(f"  [{item.id}] {_format_due(item.due_at)} ({rem} left){suffix} — {item.title}")
            return 0
        if args.cmd == "test":
            prefs = store.load_prefs()
            title = " ".join(args.title).strip() or "This is your DevOS reminder"
            audio.play_alert(title, sound=args.sound or prefs["sound"], speak=not args.no_voice)
            return 0
        return _run_manager_gui(store_file=args.store)
    except Exception as exc:
        log_file = _log_error("devos-reminders", exc)
        msg = f"Reminders failed to start: {exc}\nLog: {log_file}"
        print(msg, file=sys.stderr)
        if shutil.which("kdialog"):
            subprocess.Popen(["kdialog", "--title", "Reminders", "--error", msg], start_new_session=True)
        elif shutil.which("notify-send"):
            subprocess.Popen(["notify-send", "-u", "critical", "Reminders", msg], start_new_session=True)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
