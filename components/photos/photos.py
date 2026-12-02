#!/usr/bin/env python3
"""DevOS Photos: a native image viewer with direct wheel zoom and safe originals."""
import os
from pathlib import Path
import subprocess
import sys

from PyQt5 import QtCore as C, QtGui as G, QtWidgets as W


class ImageCanvas(W.QGraphicsView):
    zoomChanged = C.pyqtSignal(float)

    def __init__(self):
        super().__init__()
        self.setObjectName('imageCanvas')
        self.setScene(W.QGraphicsScene(self))
        self.picture = W.QGraphicsPixmapItem()
        self.scene().addItem(self.picture)
        self.setFrameShape(W.QFrame.NoFrame)
        self.setRenderHints(G.QPainter.Antialiasing | G.QPainter.SmoothPixmapTransform)
        self.setDragMode(self.ScrollHandDrag)
        self.setTransformationAnchor(self.NoAnchor)
        self.setResizeAnchor(self.AnchorViewCenter)
        self.fit_mode = True
        self.rotation = 0
        self.setFocusPolicy(C.Qt.StrongFocus)

    def load(self, pixmap):
        self.rotation = 0
        self.picture.setPixmap(pixmap)
        self.scene().setSceneRect(self.picture.boundingRect())
        self.fit_image()

    def scale_value(self):
        transform = self.transform()
        return (transform.m11() ** 2 + transform.m12() ** 2) ** 0.5

    def zoom_to(self, scale, point=None):
        if self.picture.pixmap().isNull():
            return
        self.fit_mode = False
        point = point if point is not None else self.viewport().rect().center()
        before = self.mapToScene(point)
        scale = max(0.01, min(32.0, scale))
        self.scale(scale / self.scale_value(), scale / self.scale_value())
        after = self.mapToScene(point)
        delta = after - before
        self.translate(delta.x(), delta.y())
        self.zoomChanged.emit(self.scale_value())

    def wheelEvent(self, event):
        if self.picture.pixmap().isNull():
            event.ignore()
            return
        delta = event.angleDelta().y() or event.pixelDelta().y()
        if delta:
            self.zoom_to(self.scale_value() * 1.2 ** (max(-480, min(480, delta)) / 120), event.pos())
        event.accept()

    def fit_image(self):
        if self.picture.pixmap().isNull():
            return
        self.resetTransform()
        self.rotate(self.rotation)
        rect = self.picture.boundingRect()
        rotated = self.transform().mapRect(rect)
        factor = min(max(1, self.viewport().width() - 48) / max(1, rotated.width()),
                     max(1, self.viewport().height() - 48) / max(1, rotated.height()), 1.0)
        self.scale(factor, factor)
        self.centerOn(rect.center())
        self.fit_mode = True
        self.zoomChanged.emit(self.scale_value())

    def rotate_image(self):
        self.rotation = (self.rotation + 90) % 360
        self.fit_image()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self.fit_mode:
            self.fit_image()

    def mouseDoubleClickEvent(self, event):
        if self.fit_mode:
            self.zoom_to(1.0, event.pos())
        else:
            self.fit_image()
        event.accept()


class Photos(W.QMainWindow):
    def __init__(self, paths=()):
        super().__init__()
        self.setWindowTitle('Photos')
        self.setWindowIcon(G.QIcon.fromTheme('devos-photos'))
        self.resize(1120, 780)
        self.paths, self.index = [], -1
        self.current = None
        self.movie = None
        self.generation = 0
        self.setAcceptDrops(True)
        root = W.QWidget()
        self.setCentralWidget(root)
        layout = W.QVBoxLayout(root)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        header = W.QWidget()
        header.setObjectName('photosHeader')
        bar = W.QHBoxLayout(header)
        bar.setContentsMargins(18, 12, 18, 12)
        brand = W.QLabel('Photos')
        brand.setObjectName('brand')
        bar.addWidget(brand)
        self.name = W.QLabel('Open a photo to get started')
        self.name.setObjectName('photoName')
        self.name.setSizePolicy(W.QSizePolicy.Ignored, W.QSizePolicy.Preferred)
        bar.addWidget(self.name, 1)
        self.button(bar, 'Open…', self.choose, 'Open a picture · Ctrl+O')
        self.button(bar, 'Rotate', self.rotate_current, 'Rotate the view · original file stays unchanged')
        self.button(bar, 'Edit…', self.advanced, 'Open the original in the advanced photo editor')
        layout.addWidget(header)
        self.canvas = ImageCanvas()
        layout.addWidget(self.canvas, 1)
        self.empty = W.QLabel('Your photos, with room to breathe.\nOpen a picture or drop it here.')
        self.empty.setAlignment(C.Qt.AlignCenter)
        self.empty.setObjectName('emptyState')
        layout.addWidget(self.empty, 1)
        self.canvas.hide()
        controls = W.QWidget()
        controls.setObjectName('photoControls')
        row = W.QHBoxLayout(controls)
        row.setContentsMargins(18, 8, 18, 8)
        self.button(row, '‹', lambda: self.step(-1), 'Previous picture · Left arrow')
        self.counter = W.QLabel('No photo selected')
        row.addWidget(self.counter)
        self.button(row, '›', lambda: self.step(1), 'Next picture · Right arrow')
        row.addStretch()
        self.button(row, '−', lambda: self.canvas.zoom_to(self.canvas.scale_value()/1.2), 'Zoom out · −')
        self.zoom = W.QLabel('100%')
        self.zoom.setAlignment(C.Qt.AlignCenter)
        self.zoom.setMinimumWidth(58)
        row.addWidget(self.zoom)
        self.button(row, '+', lambda: self.canvas.zoom_to(self.canvas.scale_value()*1.2), 'Zoom in · +')
        self.button(row, 'Fit', self.canvas.fit_image, 'Fit picture to window · F')
        self.button(row, '100%', lambda: self.canvas.zoom_to(1.0), 'Actual size · Ctrl+1')
        self.button(row, 'Full screen', self.fullscreen, 'Toggle full screen · F11')
        layout.addWidget(controls)
        self.thumbnails = W.QListWidget()
        self.thumbnails.setObjectName('photoStrip')
        self.thumbnails.setViewMode(W.QListView.IconMode)
        self.thumbnails.setFlow(W.QListView.LeftToRight)
        self.thumbnails.setWrapping(False)
        self.thumbnails.setIconSize(C.QSize(90, 62))
        self.thumbnails.setGridSize(C.QSize(108, 84))
        self.thumbnails.setFixedHeight(102)
        self.thumbnails.setHorizontalScrollMode(W.QAbstractItemView.ScrollPerPixel)
        self.thumbnails.setVerticalScrollBarPolicy(C.Qt.ScrollBarAlwaysOff)
        self.thumbnails.currentRowChanged.connect(self.show_index)
        layout.addWidget(self.thumbnails)
        self.status = W.QLabel('  Wheel to zoom  ·  Drag to pan  ·  Double-click for actual size')
        self.status.setObjectName('photoStatus')
        layout.addWidget(self.status)
        self.canvas.zoomChanged.connect(lambda value: self.zoom.setText(f'{value*100:.0f}%'))
        shortcuts = {'Ctrl+O': self.choose, 'Left': lambda: self.step(-1), 'Right': lambda: self.step(1),
                     '+': lambda: self.canvas.zoom_to(self.canvas.scale_value()*1.2),
                     '=': lambda: self.canvas.zoom_to(self.canvas.scale_value()*1.2),
                     '-': lambda: self.canvas.zoom_to(self.canvas.scale_value()/1.2),
                     'F': self.canvas.fit_image, 'Ctrl+1': lambda: self.canvas.zoom_to(1.0),
                     'F11': self.fullscreen, 'Escape': self.leave_fullscreen, 'Ctrl+C': self.copy_image}
        for key, callback in shortcuts.items():
            W.QShortcut(G.QKeySequence(key), self, activated=callback)
        self.setStyleSheet('''
            QMainWindow, QWidget { background: #111827; color: #e2e8f0; font-family: "Inter", "Segoe UI", sans-serif; font-size: 13px; }
            QLabel { background: transparent; }
            QWidget#photosHeader, QWidget#photoControls { background: #182232; }
            QLabel#brand { font-size: 18px; font-weight: 700; padding-right: 20px; }
            QLabel#photoName { color: #cbd5e1; }
            QPushButton { background: #243247; border: 1px solid #334155; border-radius: 8px; padding: 7px 12px; min-height: 18px; }
            QPushButton:hover { background: #334155; border-color: #64748b; }
            QPushButton:pressed { background: #1e3a5f; }
            QGraphicsView#imageCanvas { background: #0c131f; border: none; }
            QListWidget#photoStrip { background: #111827; border: none; padding: 4px 12px; outline: none; }
            QListWidget#photoStrip::item { border: 2px solid transparent; border-radius: 8px; padding: 3px; }
            QListWidget#photoStrip::item:selected { background: #1e3a5f; border-color: #38bdf8; color: #f8fafc; }
            QLabel#photoStatus { color: #94a3b8; padding: 6px 16px; font-size: 11px; }
            QLabel#emptyState { font-size: 20px; color: #94a3b8; }
        ''')
        if paths:
            self.open_path(paths[0])
        else:
            self.thumbnails.hide()

    def button(self, layout, text, callback, tooltip):
        button = W.QPushButton(text)
        button.setToolTip(tooltip)
        button.setCursor(C.Qt.PointingHandCursor)
        button.clicked.connect(callback)
        layout.addWidget(button)
        return button

    def choose(self):
        path, _ = W.QFileDialog.getOpenFileName(self, 'Open photo', str(Path.home()/'Pictures'),
                                              'Pictures (*.jpg *.jpeg *.png *.webp *.bmp *.gif *.tif *.tiff *.svg *.avif);;All files (*)')
        if path:
            self.open_path(path)

    def open_path(self, path):
        url = C.QUrl(str(path))
        if url.isLocalFile(): path = url.toLocalFile()
        elif url.scheme():
            W.QMessageBox.information(self, 'Photos', 'Open a picture saved on this PC.')
            return
        path = Path(path).expanduser().resolve()
        if not path.is_file():
            W.QMessageBox.warning(self, 'Photos', 'This picture is no longer available.')
            return
        formats = {'.'+bytes(fmt).decode().lower() for fmt in G.QImageReader.supportedImageFormats()}
        try:
            self.paths = sorted((p for p in path.parent.iterdir() if p.is_file() and p.suffix.lower() in formats), key=lambda p: p.name.casefold())
        except OSError:
            self.paths = []
        if path not in self.paths: self.paths.insert(0, path)
        self.generation += 1
        generation = self.generation
        self.thumbnails.blockSignals(True)
        self.thumbnails.clear()
        for p in self.paths:
            item = W.QListWidgetItem(p.name)
            item.setToolTip(p.name)
            self.thumbnails.addItem(item)
        self.thumbnails.blockSignals(False)
        self.thumbnails.setVisible(len(self.paths) > 1)
        self.thumbnails.setCurrentRow(self.paths.index(path))
        # Decode one small thumbnail per event-loop turn, keeping controls live.
        C.QTimer.singleShot(0, lambda: self.thumbnail_batch(0, generation))

    def thumbnail_batch(self, index, generation):
        if generation != self.generation or index >= len(self.paths): return
        reader = G.QImageReader(str(self.paths[index]))
        reader.setAutoTransform(True)
        size = reader.size()
        if size.width()*size.height() > 100_000_000:
            C.QTimer.singleShot(0, lambda: self.thumbnail_batch(index+1, generation))
            return
        if size.isValid(): reader.setScaledSize(size.scaled(90, 62, C.Qt.KeepAspectRatio))
        image = reader.read()
        if not image.isNull(): self.thumbnails.item(index).setIcon(G.QIcon(G.QPixmap.fromImage(image)))
        C.QTimer.singleShot(0, lambda: self.thumbnail_batch(index+1, generation))

    def show_index(self, index):
        if not 0 <= index < len(self.paths): return
        if self.movie is not None:
            self.movie.stop()
            self.movie.deleteLater()
            self.movie = None
        path = self.paths[index]
        reader = G.QImageReader(str(path))
        reader.setAutoTransform(True)
        size = reader.size()
        if size.width()*size.height() > 100_000_000:
            self.show_error(path, index, 'Large picture — use Edit… to open in the advanced editor.')
            return
        image = reader.read()
        if image.isNull():
            self.show_error(path, index, 'Cannot display this picture. Use Edit… for other formats.')
            return
        self.index, self.current = index, path
        self.canvas.show()
        self.empty.hide()
        self.canvas.load(G.QPixmap.fromImage(image))
        self.setWindowTitle(f'{path.name} — Photos')
        self.name.setText(path.name)
        self.name.setToolTip(str(path))
        self.counter.setText(f'{index+1} / {len(self.paths)}')
        self.status.setText(f'  {image.width()} × {image.height()}  ·  Wheel to zoom  ·  Drag to pan  ·  Original stays unchanged')
        self.thumbnails.scrollToItem(self.thumbnails.item(index))
        if reader.supportsAnimation() and reader.imageCount() != 1:
            movie = G.QMovie(str(path), C.QByteArray(), self)
            if movie.isValid():
                self.movie = movie
                movie.frameChanged.connect(lambda _: self.canvas.picture.setPixmap(movie.currentPixmap()))
                movie.start()
            else:
                movie.deleteLater()
                self.status.setText(self.status.text()+'  ·  First frame shown; Edit… for animation playback')

    def show_error(self, path, index, message):
        self.index, self.current = index, path
        self.canvas.picture.setPixmap(G.QPixmap())
        self.canvas.hide()
        self.empty.setText(message)
        self.empty.show()
        self.name.setText(path.name)
        self.setWindowTitle(f'{path.name} — Photos')
        self.counter.setText(f'{index+1} / {len(self.paths)}')
        self.status.setText('  Original stays unchanged')

    def step(self, delta):
        if self.paths: self.thumbnails.setCurrentRow((self.index+delta) % len(self.paths))

    def rotate_current(self):
        self.canvas.rotate_image()

    def advanced(self):
        if self.current:
            try: subprocess.Popen(['/usr/bin/gwenview', str(self.current)], start_new_session=True)
            except OSError: W.QMessageBox.warning(self, 'Photos', 'The advanced photo editor is unavailable.')

    def copy_image(self):
        if self.current: W.QApplication.clipboard().setPixmap(self.canvas.picture.pixmap())

    def fullscreen(self):
        self.showNormal() if self.isFullScreen() else self.showFullScreen()

    def leave_fullscreen(self):
        if self.isFullScreen(): self.showNormal()

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls() and event.mimeData().urls()[0].isLocalFile(): event.acceptProposedAction()

    def dropEvent(self, event):
        urls = event.mimeData().urls()
        if urls and urls[0].isLocalFile(): self.open_path(urls[0].toLocalFile()); event.acceptProposedAction()

    def closeEvent(self, event):
        self.generation += 1
        if self.movie is not None: self.movie.stop()
        super().closeEvent(event)


def main():
    os.environ.setdefault('QT_AUTO_SCREEN_SCALE_FACTOR', '1')
    app = W.QApplication(sys.argv)
    app.setApplicationName('devos-photos')
    app.setApplicationDisplayName('Photos')
    app.setDesktopFileName('devos-photos')
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    try:
        from devos_appearance import install
        install(app)
    except ImportError:
        pass
    window = Photos([arg for arg in sys.argv[1:] if not arg.startswith('-')])
    window.show()
    sys.exit(app.exec_())


if __name__ == '__main__': main()
