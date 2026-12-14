"""One-shot motion sample; never leaves an idle animation timer running."""
from PyQt5 import QtCore as C, QtGui as G, QtWidgets as W


class MotionPreview(W.QWidget):
    def __init__(self):
        super().__init__()
        self.setFixedHeight(94)
        self.progress = 1.0
        self.mode = 'off'
        self.animation = C.QVariantAnimation(self)
        self.animation.setStartValue(0.0)
        self.animation.setEndValue(1.0)
        self.animation.setEasingCurve(C.QEasingCurve.OutCubic)
        self.animation.valueChanged.connect(self.frame)

    def frame(self, value):
        self.progress = float(value)
        self.update()

    def play(self, mode):
        self.mode = mode
        self.animation.stop()
        if mode == 'off': self.frame(1.0); return
        self.animation.setDuration(160 if mode == 'subtle' else 280)
        self.animation.start()

    def paintEvent(self, event):
        p = G.QPainter(self)
        p.setRenderHint(G.QPainter.Antialiasing)
        light = self.palette().color(G.QPalette.Window).lightness() > 128
        p.setPen(C.Qt.NoPen)
        p.setBrush(G.QColor('#edf2fa' if light else '#182232'))
        p.drawRoundedRect(self.rect(), 12, 12)
        opacity = .4 + .6*self.progress
        width = 140*(.88+.12*self.progress)
        x = (self.width()-width)/2
        y = 13+(1-self.progress)*14
        p.setOpacity(opacity)
        p.setBrush(G.QColor('#2563eb'))
        p.drawRoundedRect(C.QRectF(x, y, width, 68), 8, 8)
        p.setBrush(G.QColor('#ffffff'))
        p.drawRoundedRect(C.QRectF(x+7, y+16, width-14, 45), 4, 4)
        p.setOpacity(.6)
        for dx in (9, 15, 21): p.drawEllipse(C.QPointF(x+dx, y+8), 1.5, 1.5)
