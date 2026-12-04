"""Shared presentation for DevOS Qt dialogs; authentication remains with Polkit."""
import configparser
import math
import os
from pathlib import Path

from PyQt5 import QtCore, QtGui, QtWidgets


def dialog_is_dark(widget):
    """Follow the DevOS appearance mode, then the window that opened the dialog."""
    try:
        from devos_appearance import current_mode
        return current_mode() not in ("light", "mac-light")
    except Exception:
        pass
    dark = widget.palette().color(QtGui.QPalette.Window).lightness() < 128
    parent = widget.parentWidget()
    sheet = parent.styleSheet() if parent is not None else ""
    return dark or ("#080d1a" in sheet)


def motion_enabled():
    """Dialogs drift unless the user set Motion to Off."""
    folder = Path(os.environ.get('XDG_CONFIG_HOME') or Path.home() / '.config')
    path = folder / 'devos' / 'motion.ini'
    try:
        parser = configparser.ConfigParser(interpolation=None, strict=False)
        parser.read(path, encoding='utf-8')
        return parser.get('Motion', 'Mode', fallback='smooth') != 'off'
    except (OSError, configparser.Error):
        return True


class MotionBackdrop(QtWidgets.QWidget):
    """Soft cyan drift behind a short dialog. Static when motion is off."""

    def __init__(self, parent, dark):
        super().__init__(parent)
        self.setObjectName('devosMotionBackdrop')
        self.setAttribute(QtCore.Qt.WA_TransparentForMouseEvents, True)
        self.setAttribute(QtCore.Qt.WA_NoSystemBackground, True)
        self.dark = dark
        self.phase = 0.0
        self.timer = QtCore.QTimer(self)
        self.timer.timeout.connect(self._tick)
        parent.installEventFilter(self)
        self.sync()
        if motion_enabled():
            self.timer.start(40)

    def sync(self):
        parent = self.parentWidget()
        if parent is not None:
            self.setGeometry(parent.rect())
            self.show()
            self.lower()

    def eventFilter(self, obj, event):
        if obj is self.parentWidget() and event.type() in (QtCore.QEvent.Resize, QtCore.QEvent.Show):
            self.sync()
        elif obj is self.parentWidget() and event.type() == QtCore.QEvent.Hide:
            timer = getattr(self, "timer", None)
            if timer is not None:
                timer.stop()
        return False

    def _tick(self):
        self.phase = (self.phase + 0.01) % 1.0
        self.update()

    def paintEvent(self, _event):
        painter = QtGui.QPainter(self)
        painter.setRenderHint(QtGui.QPainter.Antialiasing)
        rect = self.rect()
        base = QtGui.QColor('#0b1220' if self.dark else '#f3f6fb')
        painter.fillRect(rect, base)
        width = max(rect.width(), 1)
        height = max(rect.height(), 1)
        phase = self.phase * math.tau
        orbs = (
            (0.18 + 0.22 * math.sin(phase), 0.22 + 0.08 * math.cos(phase),
             QtGui.QColor(56, 189, 248, 78 if self.dark else 58), 240),
            (0.82 + 0.12 * math.cos(phase * 0.8), 0.78 + 0.1 * math.sin(phase),
             QtGui.QColor(14, 165, 233, 64 if self.dark else 46), 280),
            (0.5 + 0.16 * math.sin(phase * 0.6), 0.5,
             QtGui.QColor(125, 211, 252, 36 if self.dark else 28), 200),
        )
        painter.setPen(QtCore.Qt.NoPen)
        for cx, cy, color, radius in orbs:
            center = QtCore.QPointF(width * cx, height * cy)
            gradient = QtGui.QRadialGradient(center, radius)
            gradient.setColorAt(0.0, color)
            edge = QtGui.QColor(color)
            edge.setAlpha(0)
            gradient.setColorAt(1.0, edge)
            painter.setBrush(QtGui.QBrush(gradient))
            painter.drawEllipse(center, radius, radius)
        sheen = QtGui.QLinearGradient(0, 0, 0, height)
        sheen.setColorAt(0.0, QtGui.QColor(255, 255, 255, 22 if self.dark else 70))
        sheen.setColorAt(0.45, QtGui.QColor(255, 255, 255, 0))
        painter.fillRect(rect, sheen)


class DialogStyle(QtCore.QObject):
    def eventFilter(self, widget, event):
        if event.type() == QtCore.QEvent.Show and isinstance(widget, (QtWidgets.QMessageBox, QtWidgets.QInputDialog)):
            if not widget.property('devosDialogStyled'):
                widget.setProperty('devosDialogStyled', True)
                dark = dialog_is_dark(widget)
                fg, muted, panel, border = (
                    ('#f8fafc', '#cbd5e1', '#152033', '#3d516c')
                    if dark else
                    ('#0f172a', '#334155', '#ffffff', '#d5e0ee')
                )
                widget.setAttribute(QtCore.Qt.WA_StyledBackground, True)
                widget.setStyleSheet('''
                    QDialog { background: transparent; color: %s; font-family: "Inter", "Noto Sans", "Segoe UI"; font-size: 12pt; }
                    QLabel { background: transparent; color: %s; padding: 2px 0; }
                    QLabel#qt_msgbox_label { font-size: 18pt; font-weight: 700; color: %s; padding-top: 2px; }
                    QLabel#qt_msgbox_informativelabel { font-size: 11.5pt; color: %s; padding-top: 6px; }
                    QTextEdit { background: %s; color: %s; border: 1px solid %s; border-radius: 12px; padding: 10px; }
                    QPushButton { min-height: 44px; min-width: 112px; padding: 8px 18px;
                        border-radius: 12px; border: 1px solid %s; background: %s; color: %s;
                        font-weight: 600; }
                    QPushButton:hover { border-color: #38bdf8; background: %s; }
                    QPushButton:focus { border: 2px solid #38bdf8; }
                    QPushButton:default { border: 2px solid #38bdf8; }
                    QPushButton[devosDestructive="true"] { background: #9f1239; color: white; border-color: #fb7185; font-weight: 700; }
                    QPushButton[devosDestructive="true"]:hover { background: #be123c; }
                    QLineEdit, QTextEdit { padding: 10px; border: 1px solid %s; border-radius: 12px; background: %s; color: %s; }
                    QLineEdit:focus { border: 2px solid #38bdf8; }
                ''' % (fg, fg, fg, muted, panel, fg, border, border, panel, fg, panel, border, panel, fg))
                screen = widget.screen() or QtWidgets.QApplication.primaryScreen()
                available = screen.availableGeometry().width() - 64 if screen else 680
                widget.setMinimumWidth(min(640, max(420, available)))
                widget.setMinimumHeight(248)
                backdrop = MotionBackdrop(widget, dark)
                backdrop.sync()
                QtCore.QTimer.singleShot(0, backdrop.sync)
                for button in widget.findChildren(QtWidgets.QPushButton):
                    width = max(120, len(button.text().replace('&', '')) * 9 + 28)
                    # Keep dialog button colors — only size, never wipe the themed sheet.
                    button.setMinimumWidth(width)
                    button.setMinimumHeight(46)
                    button.setCursor(QtCore.Qt.PointingHandCursor)
                    button.raise_()
                if widget.layout():
                    widget.layout().setContentsMargins(28, 26, 28, 22)
                    widget.layout().setSpacing(16)
                if isinstance(widget, QtWidgets.QMessageBox):
                    for label in widget.findChildren(QtWidgets.QLabel):
                        if label.objectName() in ('qt_msgbox_label', 'qt_msgbox_informativelabel'):
                            label.setWordWrap(True)
                            label.setMaximumWidth(560)
                            label.setTextInteractionFlags(QtCore.Qt.TextSelectableByMouse | QtCore.Qt.LinksAccessibleByMouse)
                            label.raise_()
                widget.setWindowIcon(QtWidgets.QApplication.windowIcon())
        return False


def install(app):
    """Install once per application without changing dialog results or safe defaults."""
    from devos_appearance import install as install_appearance
    install_appearance(app)
    if not hasattr(app, '_devos_dialog_style'):
        app._devos_dialog_style = DialogStyle(app)
        app.installEventFilter(app._devos_dialog_style)
