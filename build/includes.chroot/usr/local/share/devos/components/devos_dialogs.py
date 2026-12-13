"""Shared presentation for stock Qt prompts and file dialogs."""
from PyQt5 import QtCore, QtWidgets


def polish_dialog(widget, mode):
    custom = widget.property("devosCompactDialog") is True
    compact = isinstance(widget, (QtWidgets.QMessageBox, QtWidgets.QInputDialog, QtWidgets.QProgressDialog))
    if not custom and not compact and not isinstance(widget, QtWidgets.QFileDialog):
        return ""

    if compact and not widget.property("devosDialogStyled"):
        widget.setProperty("devosDialogStyled", True)
        if widget.layout():
            widget.layout().setContentsMargins(22, 18, 22, 18)
            widget.layout().setSpacing(12)
        if isinstance(widget, QtWidgets.QMessageBox):
            for label in widget.findChildren(QtWidgets.QLabel):
                if label.objectName() in ("qt_msgbox_label", "qt_msgbox_informativelabel"):
                    label.setTextInteractionFlags(
                        label.textInteractionFlags() | QtCore.Qt.TextSelectableByMouse
                    )
    light = mode in ("light", "mac-light")
    surface, field, panel, ink, muted, edge, focus = (
        ("#f8faff", "#ffffff", "#edf3fb", "#17263b", "#55667e", "#ccdaed", "#245dcc")
        if light else
        ("#141e30", "#10192a", "#202e46", "#f1f6ff", "#a9b9d0", "#3b4d68", "#87baff")
    )
    # Scope the rules so a dialog's child menus keep the shared popup style.
    if custom:
        selector = 'QDialog[devosCompactDialog="true"]'
    else:
        selector = next(cls.__name__ for cls in (
            QtWidgets.QMessageBox, QtWidgets.QInputDialog, QtWidgets.QProgressDialog, QtWidgets.QFileDialog
        ) if isinstance(widget, cls))
    return f"""
{selector} {{ background: {surface}; color: {ink}; }}
{selector} QLabel {{ background: transparent; color: {ink}; }}
{selector} QLabel#compactHeading {{ font-size: 16px; font-weight: 600; }}
{selector} QLabel#compactHint {{ color: {muted}; }}
{selector} QLabel#qt_msgbox_label {{ font-weight: 600; }}
{selector} QLabel#qt_msgbox_informativelabel {{ color: {muted}; }}
{selector} QPushButton {{
    background: {panel}; color: {ink}; border: 1px solid {edge};
    border-radius: 8px; padding: 6px 13px; min-height: 22px;
}}
{selector} QPushButton:hover, {selector} QPushButton:focus {{ border-color: {focus}; }}
{selector} QPushButton:default {{
    background: #245dcc; color: #ffffff; border-color: #245dcc; font-weight: 600;
}}
{selector} QPushButton:default:hover, {selector} QPushButton:default:focus {{
    background: #194eaf; border-color: {focus};
}}
{selector} QPushButton:pressed {{ background: {field}; }}
{selector} QPushButton:default:pressed {{ background: #133f8f; }}
{selector} QPushButton:disabled {{ background: {surface}; color: {muted}; border-color: {edge}; }}
{selector} QPushButton[devosDestructive="true"] {{
    background: #a52542; color: #ffffff; border-color: #a52542;
}}
{selector} QPushButton[devosDestructive="true"]:hover,
{selector} QPushButton[devosDestructive="true"]:focus {{ background: #8e2038; border-color: {focus}; }}
{selector} QLineEdit, {selector} QComboBox, {selector} QPlainTextEdit, {selector} QTextEdit {{
    background: {field}; color: {ink}; border: 1px solid {edge};
    border-radius: 7px; padding: 6px 9px; selection-background-color: #245dcc;
}}
{selector} QLineEdit:focus, {selector} QComboBox:focus, {selector} QPlainTextEdit:focus,
{selector} QTextEdit:focus {{ border-color: {focus}; }}
{selector} QProgressBar {{
    background: {panel}; color: {ink}; border: 1px solid {edge};
    border-radius: 5px; min-height: 8px; text-align: center;
}}
{selector} QProgressBar::chunk {{ background: {focus}; border-radius: 4px; }}
"""


def install(app):
    """Compatibility entry point for apps that install dialog styling directly."""
    from devos_appearance import install as install_appearance
    install_appearance(app)
