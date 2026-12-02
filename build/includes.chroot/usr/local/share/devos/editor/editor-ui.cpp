// SPDX-License-Identifier: MIT
// App-local Qt plugin: preserve Kate's editing engine and upstream credits.
#include <QApplication>
#include <QGenericPlugin>
#include <QEvent>
#include <QIcon>
#include <QPalette>
#include <QRegularExpression>
#include <QTimer>
#include <QWidget>

class EditorUi : public QObject {
    bool updating = false;
    int styledMode = -1;
public:
    explicit EditorUi(QObject *parent) : QObject(parent) {
        qApp->installEventFilter(this);
    }
    bool eventFilter(QObject *object, QEvent *event) override {
        auto *widget = qobject_cast<QWidget *>(object);
        if (!widget || updating || !widget->isWindow() || widget->windowType() != Qt::Window)
            return false;
        if (event->type() == QEvent::Show || event->type() == QEvent::WindowTitleChange || event->type() == QEvent::PaletteChange) {
            updating = true;
            QApplication::setApplicationDisplayName(QStringLiteral("Code Editor"));
            QString title = widget->windowTitle();
            // Only the product suffix; never replace a filename containing Kate.
            title.replace(QRegularExpression(QStringLiteral("(?: — | - )Kate$")), QStringLiteral(" — Code Editor"));
            if (title == QStringLiteral("Kate")) title = QStringLiteral("Code Editor");
            if (title != widget->windowTitle()) widget->setWindowTitle(title);
            widget->setWindowIcon(QIcon::fromTheme(QStringLiteral("devos-code-editor")));
            const bool light = qApp->palette().color(QPalette::Window).lightness() > 128;
            if (styledMode != int(light)) {
                styledMode = int(light);
                const QString ink = light ? "#172033" : "#e7edf7";
                const QString surface = light ? "#f3f5f9" : "#182232";
                const QString hover = light ? "#e3eaf5" : "#26364c";
                qApp->setStyleSheet(QStringLiteral(
                    "QMenuBar { padding: 4px 6px; spacing: 3px; }"
                    "QMenuBar::item { padding: 6px 10px; border-radius: 6px; color: %1; }"
                    "QMenuBar::item:selected, QToolButton:hover { background: %3; }"
                    "QToolBar { spacing: 5px; padding: 5px; border: none; }"
                    "QToolButton { padding: 6px 9px; border: none; border-radius: 6px; }"
                    "QToolButton:pressed { background: %3; }"
                    "QMenu { padding: 6px; } QMenu::item { padding: 7px 24px; border-radius: 5px; }"
                    "QMenu::item:selected { background: %3; color: %1; }"
                    "QTabBar::tab { padding: 8px 15px; margin: 2px; border-radius: 6px; }"
                    "QTabBar::tab:selected { background: %2; color: %1; }"
                    ).arg(ink, surface, hover));
            }
            updating = false;
        }
        return false;
    }
};

class EditorPlugin : public QGenericPlugin {
    Q_OBJECT
    Q_PLUGIN_METADATA(IID "org.qt-project.Qt.QGenericPluginFactoryInterface" FILE "editor-ui.json")
public:
    QObject *create(const QString &key, const QString &) override {
        if (key.compare(QStringLiteral("devoseditor"), Qt::CaseInsensitive) != 0) return nullptr;
        // Activate only through the explicit editor launcher.
        // Qt owns generic-plugin instances; parenting to qApp would allow
        // both owners to delete the filter during application shutdown.
        return new EditorUi(nullptr);
    }
};
#include "editor-ui.moc"
