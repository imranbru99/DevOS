"""Shared, compact choice cards for standalone DevOS settings dialogs."""
from PyQt5 import QtCore as C, QtWidgets as W


class ChoiceCard(W.QFrame):
    def __init__(self, key, title, description, badge, group, parent=None):
        super().__init__(parent)
        self.setObjectName('choiceCard')
        self.setProperty('selected', False)
        self.setCursor(C.Qt.PointingHandCursor)
        row = W.QHBoxLayout(self)
        row.setContentsMargins(16, 14, 16, 14)
        row.setSpacing(14)
        icon = W.QLabel(badge)
        icon.setObjectName('choiceBadge')
        icon.setAlignment(C.Qt.AlignCenter)
        icon.setFixedSize(42, 42)
        row.addWidget(icon)
        words = W.QVBoxLayout()
        words.setSpacing(4)
        heading = W.QLabel(title)
        heading.setObjectName('choiceTitle')
        subtitle = W.QLabel(description)
        subtitle.setObjectName('choiceDescription')
        subtitle.setWordWrap(True)
        words.addWidget(heading)
        words.addWidget(subtitle)
        row.addLayout(words, 1)
        self.radio = W.QRadioButton()
        self.radio.setAccessibleName(title)
        self.radio.setProperty('choice', key)
        self.radio.setCursor(C.Qt.PointingHandCursor)
        group.addButton(self.radio)
        row.addWidget(self.radio)
        self.radio.toggled.connect(self.mark)
        for label in (icon, heading, subtitle): label.setAttribute(C.Qt.WA_TransparentForMouseEvents)

    def mark(self, checked):
        self.setProperty('selected', checked)
        self.style().unpolish(self)
        self.style().polish(self)
        self.update()

    def mouseReleaseEvent(self, event):
        if event.button() == C.Qt.LeftButton and self.rect().contains(event.pos()):
            self.radio.setChecked(True)
        super().mouseReleaseEvent(event)

    def mousePressEvent(self, event):
        if event.button() == C.Qt.LeftButton: event.accept()
        else: super().mousePressEvent(event)


class ChoiceDialog(W.QDialog):
    def __init__(self, title, eyebrow, subtitle, choices, selected, note, save_label='Save changes'):
        super().__init__()
        self.setWindowTitle(title)
        self.setMinimumWidth(520)
        self.resize(620, 540)
        self.group = W.QButtonGroup(self)
        self.cards = {}
        outer = W.QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        scroll = W.QScrollArea()
        scroll.setObjectName('choiceScroll')
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(W.QFrame.NoFrame)
        body = W.QWidget()
        body.setObjectName('choiceBody')
        scroll.setWidget(body)
        outer.addWidget(scroll, 1)
        root = W.QVBoxLayout(body)
        root.setContentsMargins(24, 22, 24, 12)
        root.setSpacing(12)
        label = W.QLabel(eyebrow.upper())
        label.setObjectName('eyebrow')
        root.addWidget(label)
        heading = W.QLabel(title)
        heading.setObjectName('dialogTitle')
        root.addWidget(heading)
        intro = W.QLabel(subtitle)
        intro.setObjectName('dialogIntro')
        intro.setWordWrap(True)
        root.addWidget(intro)
        self.extra = W.QVBoxLayout()
        root.addLayout(self.extra)
        for key, name, description, badge in choices:
            card = ChoiceCard(key, name, description, badge, self.group)
            self.cards[key] = card
            root.addWidget(card)
            card.radio.setChecked(key == selected)
        self.note = W.QLabel(note)
        self.note.setObjectName('dialogNote')
        self.note.setWordWrap(True)
        root.addWidget(self.note)
        root.addStretch(1)
        footer_widget = W.QWidget()
        footer_widget.setObjectName('choiceFooter')
        footer = W.QHBoxLayout(footer_widget)
        footer.setContentsMargins(24, 12, 24, 18)
        footer.addStretch()
        cancel = W.QPushButton('Cancel')
        cancel.clicked.connect(self.reject)
        footer.addWidget(cancel)
        self.save_button = W.QPushButton(save_label)
        self.save_button.setObjectName('primary')
        self.save_button.setDefault(True)
        self.save_button.clicked.connect(self.accept)
        footer.addWidget(self.save_button)
        outer.addWidget(footer_widget)
        self.setStyleSheet('''
            QDialog { background: #0c131f; color: #e2e8f0; font-family: "Inter", "Segoe UI", sans-serif; font-size: 13px; }
            QScrollArea#choiceScroll, QWidget#choiceBody { background: transparent; border: none; }
            QLabel { background: transparent; color: #e2e8f0; }
            QLabel#eyebrow { color: #38bdf8; font-size: 10px; font-weight: 700; letter-spacing: 1px; }
            QLabel#dialogTitle { font-size: 25px; font-weight: 700; }
            QLabel#dialogIntro { color: #94a3b8; padding-bottom: 4px; }
            QFrame#choiceCard { background: #182232; border: 1px solid #334155; border-radius: 12px; }
            QFrame#choiceCard:hover { border-color: #64748b; }
            QFrame#choiceCard[selected="true"] { background: #1e3a5f; border: 2px solid #38bdf8; }
            QLabel#choiceBadge { background: #243247; color: #7dd3fc; border-radius: 10px; font-size: 19px; font-weight: 600; }
            QLabel#choiceTitle { font-size: 14px; font-weight: 600; }
            QLabel#choiceDescription { color: #cbd5e1; font-size: 12px; }
            QLabel#dialogNote { color: #94a3b8; font-size: 11px; padding: 4px 0; }
            QRadioButton { background: transparent; spacing: 0px; }
            QRadioButton::indicator { width: 17px; height: 17px; border-radius: 9px; border: 1px solid #64748b; background: #111827; }
            QRadioButton::indicator:checked { border: 5px solid #38bdf8; width: 9px; height: 9px; background: #f8fafc; }
            QPushButton { background: #182232; color: #e2e8f0; border: 1px solid #334155; padding: 8px 15px; border-radius: 8px; min-height: 18px; }
            QPushButton:hover { background: #243247; }
            QPushButton#primary { background: #2563eb; border-color: #2563eb; color: #ffffff; font-weight: 600; }
            QPushButton#primary:hover { background: #1d4ed8; }
        ''')

    def selected(self):
        button = self.group.checkedButton()
        return button.property('choice') if button else None
