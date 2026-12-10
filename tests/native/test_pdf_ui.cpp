#include <cassert>
#include <QMessageBox>
#include "../../build/includes.chroot/usr/local/share/devos/pdf/pdf-ui.cpp"

int main(int argc, char **argv)
{
    QApplication app(argc, argv);
    app.setStyleSheet(QStringLiteral("QToolTip { padding: 7px; }"));
    PdfUi ui;
    QMainWindow window;
    window.setWindowTitle(QStringLiteral("Notes about Okular.pdf — Okular"));
    window.show();
    app.processEvents();
    assert(window.windowTitle() == QStringLiteral("Notes about Okular.pdf — DevOS PDF Reader"));
    assert(app.applicationDisplayName() == QStringLiteral("DevOS PDF Reader"));
    assert(app.styleSheet().contains(QStringLiteral("QToolTip { padding: 7px; }")));
    assert(app.styleSheet().contains(QStringLiteral("#f5f7fb")));
    window.setWindowTitle(QStringLiteral("Second document.pdf — Okular"));
    app.processEvents();
    assert(window.windowTitle() == QStringLiteral("Second document.pdf — DevOS PDF Reader"));
    QMessageBox about;
    about.setWindowTitle(QStringLiteral("About Okular"));
    about.show();
    app.processEvents();
    assert(about.windowTitle() == QStringLiteral("About Okular"));
    QPalette dark = app.palette();
    dark.setColor(QPalette::Window, QColor("#101827"));
    app.setPalette(dark);
    app.processEvents();
    app.processEvents();
    assert(app.styleSheet().contains(QStringLiteral("#141d2c")));
    assert(app.styleSheet().count(QStringLiteral("QToolTip { padding: 7px; }")) == 1);
    assert(readerTitle(QStringLiteral("Okular")) == QStringLiteral("DevOS PDF Reader"));
    assert(readerTitle(QStringLiteral("Okular project notes")) == QStringLiteral("Okular project notes — DevOS PDF Reader"));
    assert(window.menuBar()->cornerWidget(Qt::TopLeftCorner));
    PdfPlugin plugin;
    qunsetenv("DEVOS_PDF_READER");
    assert(plugin.create(QStringLiteral("devospdf"), {}) == nullptr);
    qputenv("DEVOS_PDF_READER", "1");
    assert(plugin.create(QStringLiteral("wrong-key"), {}) == nullptr);
    about.close();
    window.close();
    return 0;
}
