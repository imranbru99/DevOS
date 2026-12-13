#!/usr/bin/env python3
"""
Clipboard history, the Windows Win+V habit.

KDE already remembers what you copy. This window shows that list (and a
small local copy) so a click puts one back and pastes it into the app you
were using. Nothing is uploaded.

    devos-clipboard            the window (Meta+V)
    devos-clipboard --list     print the saved clips
"""

import json
import os
import subprocess
import tempfile
import sys

MAX_ITEMS = 25
MAX_CHARS = 20000
STORE_NAME = "clipboard-history.json"


def add_entry(history, text):
    """Newest first. Blank and repeats of the newest clip are ignored."""
    raw = (text or "").replace("\x00", "").strip()
    if not raw:
        return list(history or [])
    if len(raw) > MAX_CHARS:
        raw = raw[:MAX_CHARS]
    items = [item for item in (history or []) if isinstance(item, str) and item != raw]
    items.insert(0, raw)
    return items[:MAX_ITEMS]


def merge_history(current, klipper, saved):
    """Klipper is newest-first. The live clipboard wins the top spot."""
    items = list(saved or [])
    for text in reversed(list(klipper or [])):
        items = add_entry(items, text)
    return add_entry(items, current)


def preview(text, width=80):
    one = " ".join((text or "").split())
    if width < 2 or len(one) <= width:
        return one if width >= 2 else ("…" if one else "")
    return one[: width - 1] + "…"


def store_path(home=None):
    home = home or os.path.expanduser("~")
    return os.path.join(home, ".local", "share", "DevOS", STORE_NAME)


def load_saved(home=None):
    try:
        with open(store_path(home), encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, ValueError):
        return []
    items = data.get("items") if isinstance(data, dict) else None
    if not isinstance(items, list):
        return []
    return [item for item in items if isinstance(item, str) and item.strip()][:MAX_ITEMS]


def save_history(items, home=None):
    path = store_path(home)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".clipboard-history-", dir=os.path.dirname(path))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump({"items": list(items)[:MAX_ITEMS]}, handle, ensure_ascii=False)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def read_klipper(run):
    """Lines from the desktop's own clipboard, or [] when it is not there."""
    for exe in ("qdbus6", "qdbus", "qdbus-qt6"):
        try:
            result = run([exe, "org.kde.klipper", "/klipper", "getClipboardHistoryMenu"])
        except (OSError, subprocess.TimeoutExpired):
            continue
        if result and getattr(result, "returncode", 1) == 0:
            text = getattr(result, "stdout", "") or ""
            return [line.strip() for line in text.splitlines() if line.strip()]
    return []


def read_clipboard(run, selection=False):
    """Read Wayland first, with X11 support for terminals such as PuTTY."""
    commands = [
        ["wl-paste", "--no-newline", *(["--primary"] if selection else [])],
        ["xclip", "-selection", "primary" if selection else "clipboard", "-o"],
    ]
    for command in commands:
        try:
            result = run(command)
        except (OSError, subprocess.TimeoutExpired):
            continue
        if result and result.returncode == 0 and result.stdout:
            return result.stdout
    return ""


def write_clipboard(text, run):
    """Keep the clipboard owned after this window closes on either desktop."""
    for command in (["wl-copy"], set_clipboard_command(text)):
        try:
            result = run(command, input_text=text)
        except (OSError, subprocess.TimeoutExpired):
            continue
        if result and result.returncode == 0:
            return True
    return False


def active_window(run):
    try:
        result = run(["xdotool", "getactivewindow"])
    except OSError:
        return ""
    if not result or getattr(result, "returncode", 1) != 0:
        return ""
    return (getattr(result, "stdout", "") or "").strip()


def paste_commands(window_id):
    """Bring the previous app forward, then paste. Empty when we have no window."""
    if not window_id:
        return []
    return [
        ["xdotool", "windowactivate", "--sync", str(window_id)],
        ["xdotool", "key", "--clearmodifiers", "ctrl+v"],
    ]


def set_clipboard_command(text):
    return ["xclip", "-selection", "clipboard"]


def refresh(home, run):
    items = merge_history(read_clipboard(run), read_klipper(run), load_saved(home))
    save_history(items, home)
    return items


def _run(argv, input_text=None):
    if input_text is not None:
        # Clipboard owners fork and retain output pipes. DEVNULL lets their
        # launcher exit without communicate() waiting on the background owner.
        return subprocess.run(argv, input=input_text, stdout=subprocess.DEVNULL,
                              stderr=subprocess.DEVNULL, text=True, timeout=3)
    return subprocess.run(argv, capture_output=True, text=True, timeout=3)


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if "--list" in argv:
        for i, text in enumerate(load_saved(), 1):
            print(f"{i}. {preview(text)}")
        return 0
    # Capture PRIMARY before opening our window can change the focused selection.
    selected_text = read_clipboard(_run, selection=True)
    items = refresh(None, _run)
    try:
        from PyQt5 import QtCore, QtGui, QtWidgets
    except ImportError:
        if not items:
            print("Nothing copied yet.")
        for i, text in enumerate(items, 1):
            print(f"{i}. {preview(text)}")
        return 0
    # Keep confirmation and input dialogs consistent across DevOS apps.
    import sys as _dialog_sys
    from pathlib import Path as _DialogPath
    _dialog_sys.path.insert(0, str(_DialogPath(__file__).resolve().parent.parent))
    from devos_dialogs import install as _install_dialog_style
    from app_identity import prepare as prepare_identity
    prepare_identity("devos-clipboard")
    app = QtWidgets.QApplication(sys.argv)
    _install_dialog_style(app)
    app.setApplicationName("devos-clipboard")
    app.setApplicationDisplayName("Clipboard")
    if hasattr(app, "setDesktopFileName"):
        app.setDesktopFileName("devos-clipboard")
        from app_identity import apply as apply_identity
        apply_identity(app, "devos-clipboard")
    win = _Window(items, "", QtCore, QtGui, QtWidgets, selected_text)
    win.show()
    return app.exec_()


class _Window:
    """Filled in main() once PyQt5 is imported. Placeholder for the class built there."""


def _build_window(QtCore, QtGui, QtWidgets, items, window_id, selected_text=""):
    class CopyWorker(QtCore.QThread):
        def __init__(self, text, parent):
            super().__init__(parent)
            self.text = text
            self.ok = False

        def run(self):
            try:
                self.ok = write_clipboard(self.text, _run)
            except (OSError, subprocess.SubprocessError):
                self.ok = False

    class Window(QtWidgets.QDialog):
        def __init__(self):
            super().__init__(None, QtCore.Qt.Window | QtCore.Qt.WindowStaysOnTopHint
                             | QtCore.Qt.WindowTitleHint | QtCore.Qt.WindowSystemMenuHint
                             | QtCore.Qt.WindowCloseButtonHint)
            self.setObjectName("clipboardWindow")
            self.setWindowTitle("Clipboard")
            self.setMinimumSize(360, 380)
            self.resize(480, 540)
            self.history = list(items)
            self.selection_text = selected_text
            self.worker = None
            self.copy_buttons = []
            self.pending_button = None
            self.close_after_copy = False
            self.reset_timer = QtCore.QTimer(self)
            self.reset_timer.setSingleShot(True)
            self.reset_timer.timeout.connect(self._reset_buttons)
            try:
                from devos_appearance import current_mode
                light = current_mode() in ("light", "mac-light")
            except ImportError:
                light = self.palette().window().color().lightness() > 128
            background = "#f5f6fa" if light else "#10141e"
            card = "#ffffff" if light else "#1a2130"
            text = "#23283a" if light else "#e9edf5"
            muted = "#697387" if light else "#9caac0"
            line = "#e0e5ef" if light else "#2c374b"
            hover = "#ece9fa" if light else "#302a48"
            accent = "#6d4bc3" if light else "#bea6ff"
            self.setStyleSheet(f"""
                QDialog#clipboardWindow {{ background: {background}; color: {text}; }}
                QDialog#clipboardWindow QLabel {{
                    background: transparent; color: {text}; border: none; font-size: 13px;
                }}
                QDialog#clipboardWindow QLabel#heading {{ font-size: 22px; font-weight: 700; }}
                QDialog#clipboardWindow QLabel#muted, QDialog#clipboardWindow QLabel#status {{
                    color: {muted}; font-size: 12px;
                }}
                QFrame#selectionCard, QFrame#clipboardCard {{
                    background: {card}; border: 1px solid {line}; border-radius: 12px;
                }}
                QFrame#clipboardCard:hover {{ border-color: {accent}; }}
                QListWidget {{
                    background: transparent; border: none; outline: none; padding: 0px;
                }}
                QListWidget::item {{ border: none; background: transparent; padding-bottom: 8px; }}
                QListWidget::item:selected {{ background: transparent; }}
                QPushButton {{
                    background: {card}; color: {accent}; border: 1px solid {line};
                    border-radius: 8px; padding: 7px 13px; font-size: 12px; font-weight: 600;
                }}
                QPushButton:hover {{ background: {hover}; border-color: {accent}; }}
                QPushButton:focus {{ border: 1px solid {accent}; }}
                QPushButton:disabled {{ color: {muted}; }}
                QPushButton#primary {{ background: #7351c5; color: white; border-color: #7351c5; }}
                QPushButton#primary[copied="true"], QPushButton[copied="true"] {{
                    background: #126149; border-color: #126149; color: white;
                }}
                QScrollBar:vertical {{ background: transparent; width: 7px; margin: 0px; }}
                QScrollBar::handle:vertical {{ background: {line}; border-radius: 3px; min-height: 28px; }}
                QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0px; }}
                QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background: transparent; }}
            """)
            font = QtGui.QFont("Noto Sans")
            font.setPixelSize(13)
            self.setFont(font)
            layout = QtWidgets.QVBoxLayout(self)
            layout.setContentsMargins(20, 18, 20, 16)
            layout.setSpacing(14)
            header = QtWidgets.QHBoxLayout()
            title = QtWidgets.QLabel("Clipboard")
            title.setObjectName("heading")
            header.addWidget(title)
            header.addStretch()
            count = QtWidgets.QLabel(f"{len(items)} saved")
            count.setObjectName("muted")
            header.addWidget(count)
            layout.addLayout(header)

            selected = QtWidgets.QFrame()
            selected.setObjectName("selectionCard")
            selected_layout = QtWidgets.QVBoxLayout(selected)
            selected_layout.setContentsMargins(14, 12, 14, 12)
            selected_layout.setSpacing(8)
            selected_header = QtWidgets.QHBoxLayout()
            selected_header.addWidget(QtWidgets.QLabel("Selected text"))
            selected_header.addStretch()
            self.copy_selection = QtWidgets.QPushButton("Copy")
            self.copy_selection.setObjectName("primary")
            self.copy_selection.setAccessibleName("Copy selected text")
            self.copy_selection.clicked.connect(self._copy_selection)
            self.copy_buttons.append(self.copy_selection)
            selected_header.addWidget(self.copy_selection)
            selected_layout.addLayout(selected_header)
            selected_preview = QtWidgets.QLabel(
                preview(selected_text, 140) if selected_text
                else "Select text in another app, then press Win+V."
            )
            selected_preview.setObjectName("muted")
            selected_preview.setWordWrap(True)
            selected_preview.setTextFormat(QtCore.Qt.PlainText)
            selected_layout.addWidget(selected_preview)
            layout.addWidget(selected)

            self.list = QtWidgets.QListWidget()
            self.list.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOff)
            self.list.setVerticalScrollMode(QtWidgets.QAbstractItemView.ScrollPerPixel)
            self.list.setSpacing(0)
            self.list.viewport().installEventFilter(self)
            for saved_text in items:
                item = QtWidgets.QListWidgetItem()
                item.setData(QtCore.Qt.UserRole, saved_text)
                item.setSizeHint(QtCore.QSize(0, 86))
                self.list.addItem(item)
                row = QtWidgets.QFrame()
                row.setObjectName("clipboardCard")
                row_layout = QtWidgets.QHBoxLayout(row)
                row_layout.setContentsMargins(14, 10, 12, 10)
                row_layout.setSpacing(12)
                label = QtWidgets.QLabel(preview(saved_text, 130))
                label.setMinimumWidth(0)
                label.setSizePolicy(QtWidgets.QSizePolicy.Ignored, QtWidgets.QSizePolicy.Preferred)
                label.setWordWrap(True)
                label.setTextFormat(QtCore.Qt.PlainText)
                label.setToolTip(preview(saved_text, 600))
                label.setAttribute(QtCore.Qt.WA_TransparentForMouseEvents, True)
                row_layout.addWidget(label, 1)
                copy = QtWidgets.QPushButton("Copy")
                copy.setFixedWidth(84)
                copy.setAccessibleName("Copy " + preview(saved_text, 40))
                copy.clicked.connect(lambda _checked=False, value=saved_text, button=copy:
                                     self._copy_text(value, button))
                self.copy_buttons.append(copy)
                row_layout.addWidget(copy)
                self.list.setItemWidget(item, row)
            if not items:
                empty = QtWidgets.QListWidgetItem("Copied text will appear here.")
                empty.setFlags(QtCore.Qt.NoItemFlags)
                self.list.addItem(empty)
            self.list.itemClicked.connect(self._pick)
            layout.addWidget(self.list, 1)
            self.status = QtWidgets.QLabel("Click Copy to use an item. Esc closes.")
            self.status.setObjectName("status")
            self.status.setWordWrap(True)
            layout.addWidget(self.status)
            footer = QtWidgets.QHBoxLayout()
            hint = QtWidgets.QLabel("Win+V")
            hint.setObjectName("muted")
            footer.addWidget(hint)
            footer.addStretch()
            close = QtWidgets.QPushButton("Close")
            close.setAccessibleName("Close clipboard")
            close.clicked.connect(self.close)
            footer.addWidget(close)
            layout.addLayout(footer)
            if items:
                self.list.setCurrentRow(0)
            QtCore.QTimer.singleShot(0, self._fit_cards)
            screen = QtWidgets.QApplication.primaryScreen()
            if screen:
                geo = screen.availableGeometry()
                self.resize(min(self.width(), geo.width()), min(self.height(), geo.height()))
                self.move(geo.center().x() - self.width() // 2,
                          geo.center().y() - self.height() // 2)

        def _fit_cards(self):
            for index in range(self.list.count()):
                row = self.list.itemWidget(self.list.item(index))
                if row:
                    row.setFixedWidth(max(1, self.list.viewport().width()))

        def eventFilter(self, watched, event):
            if watched is self.list.viewport() and event.type() == QtCore.QEvent.Resize:
                QtCore.QTimer.singleShot(0, self._fit_cards)
            return super().eventFilter(watched, event)

        def keyPressEvent(self, event):
            if event.key() == QtCore.Qt.Key_Escape:
                self.close()
                return
            if event.key() in (QtCore.Qt.Key_Return, QtCore.Qt.Key_Enter):
                self._pick(self.list.currentItem())
                return
            super().keyPressEvent(event)

        def closeEvent(self, event):
            if self.worker is not None and self.worker.isRunning():
                self.close_after_copy = True
                self.status.setText("Finishing copy…")
                event.ignore()
                return
            super().closeEvent(event)

        def _reset_buttons(self):
            for button in self.copy_buttons:
                button.setText("Copy")
                button.setProperty("copied", False)
                button.style().unpolish(button)
                button.style().polish(button)

        def _pick(self, item):
            if item is not None:
                text = item.data(QtCore.Qt.UserRole)
                if text:
                    row = self.list.itemWidget(item)
                    button = row.findChild(QtWidgets.QPushButton) if row else None
                    self._copy_text(text, button)

        def _copy_selection(self):
            text = self.selection_text or read_clipboard(_run, selection=True)
            if not text:
                self.status.setText("No selected text found. Select text in another app and reopen with Win+V.")
                return
            self._copy_text(text, self.copy_selection)

        def _copy_text(self, text, button):
            if self.worker is not None and self.worker.isRunning():
                return
            self.reset_timer.stop()
            self._reset_buttons()
            self.pending_button = button
            for copy in self.copy_buttons:
                copy.setEnabled(False)
            if button:
                button.setText("Copying…")
            self.status.setText("Copying to clipboard…")
            self.worker = CopyWorker(text, self)
            self.worker.finished.connect(self._copy_finished)
            self.worker.start()

        def _copy_finished(self):
            worker = self.worker
            for button in self.copy_buttons:
                button.setEnabled(True)
            if worker.ok:
                self.history = add_entry(self.history, worker.text)
                self.status.setText("Copied. Paste into another app with Ctrl+V.")
                try:
                    save_history(self.history)
                except OSError:
                    self.status.setText("Copied. Clipboard history could not be saved.")
                if self.pending_button:
                    self.pending_button.setText("✓ Copied")
                    self.pending_button.setProperty("copied", True)
                    self.pending_button.style().unpolish(self.pending_button)
                    self.pending_button.style().polish(self.pending_button)
                self.reset_timer.start(2200)
            else:
                self._reset_buttons()
                self.status.setText("Copy failed. Check that wl-clipboard or xclip is installed.")
            self.worker = None
            worker.deleteLater()
            if self.close_after_copy:
                self.close()

    return Window()


# Rebuild the placeholder so `main` can call one function.
def _Window(items, window_id, QtCore, QtGui, QtWidgets, selected_text=""):
    return _build_window(QtCore, QtGui, QtWidgets, items, window_id, selected_text)


if __name__ == "__main__":
    sys.exit(main())
