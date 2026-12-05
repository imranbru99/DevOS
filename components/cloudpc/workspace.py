"""DevOS Cloud Workspace for direct Remote Desktop connections."""

import ipaddress
import os
from pathlib import Path
import re
import shutil
import sys


DNS_LABEL = re.compile(r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?', re.I | re.ASCII)


def rdp_address(host, port):
    host = host.strip()
    if any(char in host for char in '\r\n\0%'):
        raise ValueError('Enter an unscoped DNS name or IP address supplied by your administrator.')
    if host.startswith('[') and host.endswith(']'):
        host = host[1:-1]
    if not 1 <= port <= 65535:
        raise ValueError('Enter a port from 1 to 65535.')
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        if len(host) > 253 or not all(DNS_LABEL.fullmatch(part) for part in host.rstrip('.').split('.')):
            raise ValueError('Enter a DNS name or IP address supplied by your administrator.') from None
        return f'{host}:{port}'
    if address.version == 6:
        return f'[{address}]:{port}'
    return f'{address}:{port}'


def connection_input(host, port, username, password, *, microphone=False, clipboard=False):
    username = username.strip()
    if not username or not password:
        raise ValueError('Enter your remote desktop username and password.')
    if any(char in value for value in (username, password) for char in '\r\n\0'):
        raise ValueError('Credentials cannot contain line breaks or NUL characters.')
    options = [f'/v:{rdp_address(host, port)}', f'/u:{username}', f'/p:{password}',
               '/cert:deny', '/sec:nla', '/dynamic-resolution', '/sound',
               '/title:DevOS Cloud Workspace']
    options.append('/clipboard:direction-to:all,files-to:off' if clipboard else '-clipboard')
    if microphone:
        options.append('/microphone')
    return ('\n'.join(options) + '\n').encode('utf-8')


def main():
    from PyQt5 import QtCore, QtGui, QtWidgets
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from app_identity import apply, prepare, show_window

    class Workspace(QtWidgets.QWidget):
        def __init__(self):
            super().__init__()
            self.setWindowTitle('Cloud Workspace')
            self.setMinimumWidth(500)
            self.setWindowIcon(QtGui.QIcon.fromTheme('preferences-system-network'))
            self.rdp = QtCore.QProcess(self)
            # Backend messages can contain account identifiers. Keep them out of logs.
            self.rdp.setStandardOutputFile(QtCore.QProcess.nullDevice())
            self.rdp.setStandardErrorFile(QtCore.QProcess.nullDevice())
            self.rdp.errorOccurred.connect(self.process_error)
            self.rdp.finished.connect(self.process_finished)
            self.rdp.stateChanged.connect(self.state_changed)
            self.rdp.started.connect(self.send_connection)
            self.pending = None
            self.disconnecting = False
            self.stop_timeout = QtCore.QTimer(self)
            self.stop_timeout.setSingleShot(True)
            self.stop_timeout.timeout.connect(self.rdp.kill)

            layout = QtWidgets.QVBoxLayout(self)
            layout.setContentsMargins(24, 20, 24, 20)
            layout.setSpacing(14)
            heading = QtWidgets.QLabel('Cloud Workspace')
            font = heading.font()
            font.setPointSize(font.pointSize() + 7)
            font.setBold(True)
            heading.setFont(font)
            layout.addWidget(heading)

            form_box = QtWidgets.QGroupBox('Direct Remote Desktop')
            form = QtWidgets.QFormLayout(form_box)
            self.host = QtWidgets.QLineEdit()
            self.host.setPlaceholderText('RDP address from your administrator')
            self.port = QtWidgets.QSpinBox()
            self.port.setRange(1, 65535)
            self.port.setValue(3389)
            self.username = QtWidgets.QLineEdit()
            self.password = QtWidgets.QLineEdit()
            self.password.setEchoMode(QtWidgets.QLineEdit.Password)
            self.password.returnPressed.connect(self.connect_rdp)
            self.microphone = QtWidgets.QCheckBox('Share microphone with the remote desktop')
            self.clipboard = QtWidgets.QCheckBox('Share text clipboard')
            for label, field in (('&Host', self.host), ('&Port', self.port), ('&Username', self.username),
                                 ('Pass&word', self.password)):
                form.addRow(label, field)
            form.addRow(self.microphone)
            form.addRow(self.clipboard)
            layout.addWidget(form_box)

            row = QtWidgets.QHBoxLayout()
            self.connect_button = QtWidgets.QPushButton('Connect')
            self.connect_button.clicked.connect(self.connect_rdp)
            self.disconnect_button = QtWidgets.QPushButton('Disconnect')
            self.disconnect_button.clicked.connect(self.disconnect_rdp)
            self.disconnect_button.setEnabled(False)
            row.addWidget(self.connect_button)
            row.addWidget(self.disconnect_button)
            row.addStretch()
            layout.addLayout(row)
            self.status = QtWidgets.QLabel()
            self.status.setTextFormat(QtCore.Qt.PlainText)
            self.status.setWordWrap(True)
            layout.addWidget(self.status)

            portal = QtWidgets.QGroupBox('Microsoft Windows 365')
            portal_layout = QtWidgets.QVBoxLayout(portal)
            description = QtWidgets.QLabel('Open the Microsoft portal in your browser to view Cloud PCs assigned to your work account.')
            description.setWordWrap(True)
            portal_layout.addWidget(description)
            open_portal = QtWidgets.QPushButton('Open Windows 365 portal')
            open_portal.clicked.connect(self.open_portal)
            portal_layout.addWidget(open_portal, alignment=QtCore.Qt.AlignLeft)
            layout.addWidget(portal)

        def connect_rdp(self):
            if self.rdp.state() != QtCore.QProcess.NotRunning:
                return
            binary = shutil.which('xfreerdp3') or shutil.which('xfreerdp')
            if not binary:
                self.status.setText('Install the FreeRDP 3 client to use Direct Remote Desktop.')
                return
            if not os.environ.get('DISPLAY'):
                self.status.setText('Direct Remote Desktop requires an X11 or XWayland desktop session.')
                return
            try:
                self.pending = connection_input(
                    self.host.text(), self.port.value(), self.username.text(), self.password.text(),
                    microphone=self.microphone.isChecked(), clipboard=self.clipboard.isChecked())
            except ValueError as error:
                self.status.setText(str(error))
                return
            self.password.clear()
            self.disconnecting = False
            self.status.setText('Opening the Remote Desktop window…')
            self.rdp.start(binary, ['/args-from:stdin'])

        def send_connection(self):
            if self.pending is not None:
                self.rdp.write(self.pending)
                self.pending = None
            self.rdp.closeWriteChannel()

        def state_changed(self, state):
            idle = state == QtCore.QProcess.NotRunning
            self.connect_button.setEnabled(idle)
            self.disconnect_button.setEnabled(not idle)

        def process_error(self, error):
            self.pending = None
            if error == QtCore.QProcess.FailedToStart:
                self.status.setText('FreeRDP could not start.')

        def process_finished(self, code, exit_status):
            self.pending = None
            self.stop_timeout.stop()
            if self.disconnecting or (code == 0 and exit_status == QtCore.QProcess.NormalExit):
                self.status.setText('Remote Desktop window closed.')
            else:
                self.status.setText(f'Remote Desktop exited ({code}). Check the address, credentials and server certificate.')

        def disconnect_rdp(self):
            if self.rdp.state() == QtCore.QProcess.NotRunning:
                return
            self.disconnecting = True
            self.rdp.terminate()
            self.stop_timeout.start(2500)

        def closeEvent(self, event):
            if self.rdp.state() != QtCore.QProcess.NotRunning:
                self.status.setText('Disconnect the Remote Desktop session before closing Cloud Workspace.')
                event.ignore()
                return
            event.accept()

        def open_portal(self):
            if not QtGui.QDesktopServices.openUrl(QtCore.QUrl('https://windows.cloud.microsoft/')):
                self.status.setText('Could not open the Windows 365 portal in your browser.')

    prepare('devos-cloud-workspace')
    app = QtWidgets.QApplication(sys.argv)
    apply(app, 'devos-cloud-workspace')
    window = Workspace()
    show_window(window, 'devos-cloud-workspace')
    return app.exec_()


if __name__ == '__main__':
    raise SystemExit(main())
