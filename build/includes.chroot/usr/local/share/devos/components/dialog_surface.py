"""Lightweight dialog atmosphere; bounded motion, no desktop capture or blur."""
import configparser
import os
from pathlib import Path

from PyQt5 import QtCore as C, QtGui as G, QtWidgets as W


def motion_mode():
    config = configparser.ConfigParser(interpolation=None, strict=False)
    try:
        base = Path(os.environ.get('XDG_CONFIG_HOME') or Path.home() / '.config')
        config.read(base / 'devos/motion.ini')
        mode = config.get('Motion', 'Mode', fallback='off')
        return mode if mode in ('subtle', 'smooth') else 'off'
    except (OSError, configparser.Error):
        return 'off'


class DialogSurface(W.QWidget):
    """A mouse-transparent painted backdrop behind a dialog's real controls."""
    def __init__(self, dialog):
        super().__init__(dialog)
        self.setAttribute(C.Qt.WA_TransparentForMouseEvents)
        self.setFocusPolicy(C.Qt.NoFocus)
        self.mode = 'light'
        self.phase = 1.0
        self.animation = C.QVariantAnimation(self)
        self.animation.setEasingCurve(C.QEasingCurve.OutCubic)
        self.animation.valueChanged.connect(self.advance)
        dialog.installEventFilter(self)
        self.setGeometry(dialog.rect())
        self.lower()

    def advance(self, value):
        self.phase = float(value)
        self.update()

    def reveal(self, mode):
        self.mode = mode
        self.animation.stop()
        self.phase = 1.0
        preference = motion_mode()
        if preference != 'off':
            self.animation.setDuration(550 if preference == 'subtle' else 900)
            self.animation.setStartValue(0.0)
            self.animation.setEndValue(1.0)
            self.animation.start()
        self.setGeometry(self.parentWidget().rect())
        self.show()
        self.lower()
        self.update()

    def eventFilter(self, dialog, event):
        if event.type() == C.QEvent.Resize:
            self.setGeometry(dialog.rect())
        elif event.type() == C.QEvent.Hide:
            self.animation.stop()
        return False

    def paintEvent(self, event):
        light = self.mode in ('light', 'mac-light')
        painter = G.QPainter(self)
        painter.fillRect(self.rect(), G.QColor('#f7f9fd' if light else '#101827'))
        width, height = self.width(), self.height()
        for x, y, color in (
            (.92 - .10 * self.phase, .06, '#60a5fa'),
            (.05 + .08 * self.phase, .96, '#a78bfa'),
        ):
            gradient = G.QRadialGradient(C.QPointF(width * x, height * y), max(width, height) * .72)
            tint = G.QColor(color)
            tint.setAlpha(32 if light else 22)
            gradient.setColorAt(0, tint)
            tint.setAlpha(0)
            gradient.setColorAt(1, tint)
            painter.fillRect(self.rect(), gradient)
        painter.end()


def decorate(dialog, mode, opening=False):
    if not isinstance(dialog, W.QDialog) or not dialog.isWindow():
        return
    # Native platform file pickers retain their platform-managed presentation.
    if isinstance(dialog, W.QFileDialog):
        return
    if isinstance(dialog, W.QMessageBox):
        dialog.layout().setContentsMargins(24, 22, 24, 20)
        dialog.layout().setSpacing(14)
        kind = getattr(dialog, '_devos_message_icon', dialog.icon())
        if kind != W.QMessageBox.NoIcon:
            dialog._devos_message_icon = kind
            symbol, color = {
                W.QMessageBox.Question: ('?', '#2563eb'),
                W.QMessageBox.Information: ('i', '#0284c7'),
                W.QMessageBox.Warning: ('!', '#b45309'),
                W.QMessageBox.Critical: ('!', '#dc2626'),
            }.get(kind, ('i', '#0284c7'))
            icon = G.QPixmap(44, 44)
            icon.fill(C.Qt.transparent)
            painter = G.QPainter(icon)
            painter.setRenderHint(G.QPainter.Antialiasing)
            tint = G.QColor(color)
            tint.setAlpha(28 if mode in ('light', 'mac-light') else 55)
            painter.setPen(C.Qt.NoPen)
            painter.setBrush(tint)
            painter.drawRoundedRect(C.QRectF(0, 0, 44, 44), 14, 14)
            painter.setPen(G.QColor(color if mode in ('light', 'mac-light') else '#bfdbfe'))
            font = painter.font()
            font.setPixelSize(25)
            font.setBold(True)
            painter.setFont(font)
            painter.drawText(icon.rect(), C.Qt.AlignCenter, symbol)
            painter.end()
            dialog.setIconPixmap(icon)
    surface = getattr(dialog, '_devos_dialog_surface', None)
    if surface is None:
        surface = dialog._devos_dialog_surface = DialogSurface(dialog)
    if opening:
        surface.reveal(mode)
    else:
        surface.mode = mode
        if motion_mode() == 'off':
            surface.animation.stop()
            surface.phase = 1.0
        surface.update()


def dialog_controls(mode):
    light = mode in ('light', 'mac-light')
    ink, muted, edge = ('#172438', '#475569', '#d8e1ed') if light else ('#edf3fc', '#b3c1d5', '#35435b')
    return '''
QMessageBox { background: transparent; }
QMessageBox QLabel { color: INK; background: transparent; font-size: 14px; }
QMessageBox QLabel#qt_msgbox_label { font-size: 17px; font-weight: 600; min-width: 260px; }
QMessageBox QLabel#qt_msgbox_informativelabel { color: MUTED; font-size: 13px; }
QMessageBox QPushButton { min-width: 82px; min-height: 24px; padding: 6px 16px; }
QMessageBox QPushButton:default { background: #2563eb; border: 1px solid #2563eb; color: #ffffff; }
QMessageBox QPushButton:default:hover { background: #1d4ed8; }
QWidget#choiceFooter { background: transparent; border-top: 1px solid EDGE; }
'''.replace('INK', ink).replace('MUTED', muted).replace('EDGE', edge)
