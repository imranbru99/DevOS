"""Load the real installer page with mocked Calamares storage and click a card."""
from pathlib import Path
from PyQt6.QtCore import QObject, QUrl, pyqtSlot, pyqtProperty, pyqtSignal, QPoint, QPointF, Qt
from PyQt6.QtGui import QGuiApplication
from PyQt6.QtQml import QQmlComponent, QQmlEngine
from PyQt6.QtQuick import QQuickView
from PyQt6.QtTest import QTest

ROOT = Path(__file__).resolve().parents[2]
path = ROOT/'build/includes.chroot/etc/calamares/branding/devos/browseridentityq.qml'


class Storage(QObject):
    @pyqtSlot(str, result=bool)
    def contains(self, key): return key == 'packagechooser_browseridentity'
    @pyqtSlot(str, result=str)
    def value(self, key): return 'macos'


class Config(QObject):
    changed = pyqtSignal()
    value = ''
    @pyqtProperty(str, notify=changed)
    def packageChoice(self): return self.value
    @packageChoice.setter
    def packageChoice(self, value): self.value = value; self.changed.emit()


app = QGuiApplication(['installer-identity-test'])
engine = QQmlEngine()
storage, config = Storage(), Config()
engine.rootContext().setContextProperty('Global', storage)
engine.rootContext().setContextProperty('config', config)
# The page and its local visual components are unchanged. Only Calamares's
# unavailable import is replaced by the context objects above in this harness.
source = '\n'.join(line for line in path.read_text().splitlines() if not line.startswith('import io.calamares.'))
component = QQmlComponent(engine)
component.setData(source.encode(), QUrl.fromLocalFile(str(path)))
assert not component.isError(), '\n'.join(e.toString() for e in component.errors())
root = component.create()
assert root is not None, '\n'.join(e.toString() for e in component.errors())
view = QQuickView(engine, None)
view.setContent(QUrl.fromLocalFile(str(path)), component, root)
view.setResizeMode(QQuickView.ResizeMode.SizeRootObjectToView)
view.resize(1000, 700)
view.show()
QTest.qWait(300)
assert root.property('identity') == 'macos'
assert config.value == 'macos'
def find_item(item, name):
    if item.objectName() == name: return item
    for child in item.childItems():
        found = find_item(child, name)
        if found is not None: return found
    return None
card = find_item(root, 'identity-windows')
assert card is not None
center = card.mapToScene(QPointF(card.width()/2, card.height()/2))
QTest.mouseClick(view, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier,
                 QPoint(round(center.x()), round(center.y())))
QTest.qWait(50)
assert root.property('identity') == 'windows', root.property('identity')
assert config.value == 'windows'
print('Installer QML: saved choice restored; clicking Windows updates packageChoice')
view.close()
