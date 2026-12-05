// SPDX-License-Identifier: MIT
// Opt-in, process-local presentation for Okular; upstream engine and credits stay intact.
#include <QApplication>
#include <QEvent>
#include <QGenericPlugin>
#include <QIcon>
#include <QMainWindow>
#include <QLabel>
#include <QMenuBar>
#include <QPalette>
#include <QPointer>
#include <QRegularExpression>
#include <QScopedValueRollback>
#include <QTimer>

static QString readerTitle(QString title)
{
    if (title == QStringLiteral("Okular")) return QStringLiteral("DevOS PDF Reader");
    title.replace(QRegularExpression(QStringLiteral("(?: — | – | - )Okular$")),
                  QStringLiteral(" — DevOS PDF Reader"));
    if (!title.isEmpty() && !title.endsWith(QStringLiteral(" — DevOS PDF Reader")))
        title += QStringLiteral(" — DevOS PDF Reader");
    return title;
}

static QString readerStyle(bool light)
{
    const QString ink = light ? "#172438" : "#e5edf8";
    const QString muted = light ? "#526176" : "#aab9cf";
    const QString chrome = light ? "#f5f7fb" : "#141d2c";
    const QString paper = light ? "#ffffff" : "#1b2638";
    const QString hover = light ? "#e8eef7" : "#293a52";
    const QString edge = light ? "#dce3ed" : "#304057";
    return QStringLiteral(
        "QMainWindow { background: %3; }"
        "QLabel#pdfBrand { color: %1; background: transparent; font-size: 14px; font-weight: 600; padding: 5px 20px 5px 8px; }"
        "QMenuBar { background: %3; color: %1; padding: 4px 8px; spacing: 3px; border: none; }"
        "QMenuBar::item { padding: 6px 11px; border-radius: 6px; background: transparent; }"
        "QMenuBar::item:selected { background: %5; }"
        "QToolBar { background: %3; border: none; border-bottom: 1px solid %6; padding: 7px 10px; spacing: 6px; }"
        "QToolBar::separator { background: %6; width: 1px; margin: 5px 8px; }"
        "QToolButton { color: %1; border: none; background: transparent; border-radius: 6px; padding: 6px 9px; min-height: 24px; }"
        "QToolButton:hover { background: %5; }"
        "QToolButton:checked { background: %5; color: %1; }"
        "QToolButton:disabled { color: %2; }"
        "QToolButton::menu-button { background: transparent; border: none; width: 16px; }"
        "QToolButton::menu-arrow { width: 0; height: 0; border-left: 3px solid transparent; border-right: 3px solid transparent; border-top: 4px solid %2; }"
        "QLineEdit, QSpinBox, QComboBox { background: %4; color: %1; border: 1px solid %6; border-radius: 6px; padding: 6px 9px; selection-background-color: #2563eb; selection-color: #ffffff; }"
        "QLineEdit:focus, QSpinBox:focus, QComboBox:focus { border-color: #2563eb; }"
        "QComboBox::drop-down { border: none; width: 22px; }"
        "QDockWidget::title { color: %2; background: %3; padding: 10px; }"
        "QMenu { color: %1; background: %4; border: 1px solid %6; padding: 6px; }"
        "QMenu::item { padding: 8px 30px 8px 12px; border-radius: 5px; }"
        "QMenu::item:selected { background: %5; }"
        "QMenu::separator { background: %6; height: 1px; margin: 5px 8px; }"
        "QStatusBar { color: %2; background: %3; padding: 4px 12px; border: none; }"
        "QScrollBar:vertical { width: 8px; background: transparent; margin: 2px; }"
        "QScrollBar::handle:vertical { background: %6; border-radius: 3px; min-height: 28px; }"
        "QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }"
    ).arg(ink, muted, chrome, paper, hover, edge);
}

class PdfUi : public QObject {
    bool updating = false;
    bool queued = false;
    int styledMode = -1;
    QString originalStyle;
    void scheduleStyle() {
        if (queued) return;
        queued = true;
        QTimer::singleShot(0, this, [this] {
            queued = false;
            const bool light = qApp->palette().color(QPalette::Window).lightness() > 128;
            QScopedValueRollback<bool> guard(updating, true);
            if (styledMode != int(light)) {
                if (styledMode == -1) originalStyle = qApp->styleSheet();
                styledMode = int(light);
                qApp->setStyleSheet(originalStyle + readerStyle(light));
            }
        });
    }
public:
    explicit PdfUi(QObject *parent = nullptr) : QObject(parent) {
        qApp->installEventFilter(this);
    }
    bool eventFilter(QObject *object, QEvent *event) override {
        if (updating) return false;
        if (object == qApp && event->type() == QEvent::ApplicationPaletteChange) {
            scheduleStyle();
            return false;
        }
        auto *window = qobject_cast<QMainWindow *>(object);
        if (!window || !window->isWindow() || updating) return false;
        const auto type = event->type();
        if (type != QEvent::Show && type != QEvent::WindowTitleChange && type != QEvent::PaletteChange)
            return false;
        {
            QScopedValueRollback<bool> guard(updating, true);
            QApplication::setApplicationDisplayName(QStringLiteral("DevOS PDF Reader"));
            const auto title = readerTitle(window->windowTitle());
            if (title != window->windowTitle()) window->setWindowTitle(title);
            auto *menu = window->menuBar();
            if (!menu->cornerWidget(Qt::TopLeftCorner)) {
                auto *brand = new QLabel(QStringLiteral("DevOS PDF Reader"), menu);
                brand->setObjectName(QStringLiteral("pdfBrand"));
                menu->setCornerWidget(brand, Qt::TopLeftCorner);
            }
            const QIcon icon = QIcon::fromTheme(QStringLiteral("devos-pdf"));
            if (!icon.isNull()) window->setWindowIcon(icon);
        }
        // Apply after window construction, never inside a constructor's style event.
        scheduleStyle();
        return false;
    }
};

class PdfPlugin : public QGenericPlugin {
    Q_OBJECT
    Q_PLUGIN_METADATA(IID "org.qt-project.Qt.QGenericPluginFactoryInterface" FILE "pdf-ui.json")
public:
    QObject *create(const QString &key, const QString &) override {
        if (key.compare(QStringLiteral("devospdf"), Qt::CaseInsensitive) != 0
            || qEnvironmentVariable("DEVOS_PDF_READER") != QStringLiteral("1")) return nullptr;
        // Qt owns generic plugin instances. Do not give this object two owners.
        return new PdfUi;
    }
};
#include "pdf-ui.moc"
