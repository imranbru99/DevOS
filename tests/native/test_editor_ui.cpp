#include <QApplication>
#include <QWidget>
#include <QPalette>
#include <cassert>
int main(int argc, char **argv) {
    QApplication app(argc, argv);
    QWidget window;
    window.setWindowTitle("example.md — Kate");
    window.show();
    app.processEvents();
    assert(window.windowTitle() == "example.md — Code Editor");
    assert(app.applicationDisplayName() == "Code Editor");
    window.setWindowTitle("Kate-notes.py - Kate");
    assert(window.windowTitle() == "Kate-notes.py — Code Editor");
    window.setWindowModified(true);
    window.setWindowTitle("draft [*] — Kate");
    assert(window.windowTitle() == "draft [*] — Code Editor");
    assert(window.isWindowModified());
    for (bool light : {true, false}) {
        QPalette palette;
        palette.setColor(QPalette::Window, light ? Qt::white : Qt::black);
        app.setPalette(palette);
        window.hide(); window.show(); app.processEvents();
        assert(app.styleSheet().contains(light ? "#172033" : "#e7edf7"));
    }
    return 0;
}
