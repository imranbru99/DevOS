#!/usr/bin/env bash
# Run as the desktop user. Only the user's Konsole launcher is customized.
set -euo pipefail
dir="$HOME/.local/lib/devos-konsole"
apps="$HOME/.local/share/applications"
launchers=(org.kde.konsole.desktop devos-terminal.desktop)
launcher_paths() {
    entry="$apps/$1"
    backup="$dir/original.desktop"
    if [[ $1 == devos-terminal.desktop ]]; then backup="$dir/original-terminal.desktop"; fi
    base="/usr/share/applications/$1"
    if [[ -f /usr/local/share/applications/$1 ]]; then base="/usr/local/share/applications/$1"; fi
}
if [[ ${1:-} == --image ]]; then
    [[ $EUID == 0 ]]
    dir=/usr/local/lib/devos-konsole
    apps=/usr/local/share/applications
else
    [[ $EUID != 0 ]] || { echo "Run without sudo"; exit 1; }
fi
if [[ ${1:-} == --remove ]]; then
    if [[ -L "$HOME/.local/bin/konsole" && "$(readlink "$HOME/.local/bin/konsole")" == "$dir/launch" ]]; then
        rm -- "$HOME/.local/bin/konsole"
    fi
    for id in "${launchers[@]}"; do
        launcher_paths "$id"
        if grep -qs '^X-DevOS-Copy=true' "$entry"; then
            rm -- "$entry"
            if [[ -f "$backup" ]]; then mv "$backup" "$entry"; fi
        fi
    done
    kbuildsycoca6 --noincremental
    exit
fi
[[ -x /usr/bin/konsole ]]
ldd /usr/bin/konsole | grep 'libQt6Widgets' >/dev/null || { echo "Qt6 Konsole required"; exit 1; }
if ! command -v g++ >/dev/null || ! pkg-config --exists Qt6Widgets; then
    sudo apt-get install --no-install-recommends g++ pkg-config qt6-base-dev
fi
mkdir -p "$dir" "$apps"
g++ -std=c++17 -O2 -fPIC -shared -x c++ - -o "$dir/copy.new" $(pkg-config --cflags --libs Qt6Widgets) <<'CPP'
#include <QtWidgets>
#include <QtGui/QClipboard>

namespace {
void feedback(QToolButton *button) {
    auto *timer = button->findChild<QTimer*>("devosReset");
    if (!timer) {
        timer = new QTimer(button);
        timer->setObjectName("devosReset");
        timer->setSingleShot(true);
        QObject::connect(timer, &QTimer::timeout, button, [button] {
            button->setText(button->defaultAction()->iconText());
            button->setToolButtonStyle(Qt::ToolButtonStyle(button->property("oldStyle").toInt()));
            button->setGraphicsEffect(nullptr);
        });
    }
    if (!timer->isActive()) button->setProperty("oldStyle", int(button->toolButtonStyle()));
    button->setToolButtonStyle(Qt::ToolButtonTextBesideIcon);
    button->setText(QStringLiteral("✓ Copied"));
    auto *fade = new QGraphicsOpacityEffect(button);
    button->setGraphicsEffect(fade);
    auto *anim = new QPropertyAnimation(fade,"opacity",fade);
    anim->setDuration(1550);
    anim->setStartValue(0.35);
    anim->setKeyValueAt(0.12,1.0);
    anim->setKeyValueAt(0.82,1.0);
    anim->setEndValue(0.4);
    anim->start();
    timer->start(1600);
}

QAction *copyAction(QToolBar *bar) {
    for (auto *a : bar->actions()) {
        if (a->objectName()=="edit_copy") return a;
        if (a->text().remove('&').trimmed()=="Copy" || a->shortcuts().contains(QKeySequence("Ctrl+Shift+C")))
            return a;
    }
    return nullptr;
}

bool singleCommand(const QMimeData *data) {
    if (!data || !data->hasText() || data->hasUrls()) return false;
    const QString text=data->text();
    if (text.trimmed().isEmpty() || text.size()>4096) return false;
    for (QChar c:text)
        if (!c.isPrint() || c==QChar::LineSeparator || c==QChar::ParagraphSeparator) return false;
    return true;
}

class PasteClick : public QObject {
public:
    using QObject::QObject;
    bool eventFilter(QObject *obj,QEvent *event) override {
        if (event->type()!=QEvent::MouseButtonRelease) return false;
        auto *mouse=static_cast<QMouseEvent*>(event);
        auto *btn=qobject_cast<QToolButton*>(obj);
        if (!btn || !btn->isDown() || mouse->button()!=Qt::LeftButton ||
            mouse->modifiers()!=Qt::NoModifier || !btn->rect().contains(mouse->pos())) return false;
        QPointer<QWidget> view=QApplication::focusWidget();
        auto *action=btn->defaultAction();
        if (!action || !action->isEnabled() || !view || view->window()!=btn->window() ||
            !singleCommand(QApplication::clipboard()->mimeData())) return false;
        // Only submit when Konsole actually emits input during this paste.
        // A separate Return also works with Bash bracketed paste enabled.
        int idx=view->metaObject()->indexOfSignal("keyPressedSignal(QKeyEvent*)");
        if (idx<0) return false;
        QTimer pasted;
        pasted.setSingleShot(true);
        pasted.setInterval(1000);
        if (!QObject::connect(view,view->metaObject()->method(idx),&pasted,
                pasted.metaObject()->method(pasted.metaObject()->indexOfSlot("start()")),
                Qt::DirectConnection)) return false;
        btn->setDown(false);
        action->trigger();
        if (pasted.isActive() && view && view==QApplication::focusWidget()) {
            QKeyEvent enter(QEvent::KeyPress,Qt::Key_Return,Qt::NoModifier,"\r");
            QCoreApplication::sendEvent(view,&enter);
        }
        return true;
    }
};

void setup(QToolBar *bar) {
    for (auto *action:bar->actions()) {
        if (action->objectName()!="edit_paste" && action->text().remove('&').trimmed()!="Paste" &&
            !action->shortcuts().contains(QKeySequence("Ctrl+Shift+V"))) continue;
        auto *paste=qobject_cast<QToolButton*>(bar->widgetForAction(action));
        if (!paste || paste->property("devosPasteBound").toBool()) continue;
        paste->setProperty("devosPasteBound",true);
        paste->setFocusPolicy(Qt::NoFocus);
        paste->setToolButtonStyle(Qt::ToolButtonTextBesideIcon);
        paste->setText("Paste ↵");
        paste->setToolTip("Paste and run one line. Shift+click or Ctrl+Shift+V to paste only.");
        paste->installEventFilter(new PasteClick(paste));
    }
    QAction *copy = nullptr;
    auto *extra = bar->findChild<QAction*>("devosCopyAll",Qt::FindDirectChildrenOnly);
    auto *clearButton = bar->findChild<QAction*>("devosClear",Qt::FindDirectChildrenOnly);
    copy=copyAction(bar);
    if (!copy) {
        if (clearButton && bar->actions().contains(clearButton)) bar->removeAction(clearButton);
        if (extra && bar->actions().contains(extra)) bar->removeAction(extra);
        return;
    }
    auto *btn = qobject_cast<QToolButton*>(bar->widgetForAction(copy));
    if (!btn) return;
    if (!clearButton) {
        clearButton = new QAction(QIcon::fromTheme("edit-clear-history"),"Clear",bar);
        clearButton->setObjectName("devosClear");
        clearButton->setToolTip("Clear the active terminal and its scrollback, and reset the display");
        QObject::connect(clearButton,&QAction::triggered,bar,[bar] {
            // Resolve the active session at click time. Never submit pending shell input.
            auto *current=copyAction(bar);
            auto *owner=current ? current->parent() : nullptr;
            const QString name=QStringLiteral("clear-history-and-reset");
            auto *reset=owner ? owner->findChild<QAction*>(name) : nullptr;
            if (!reset) {
                for (auto *menu:bar->window()->findChildren<QMenu*>()) {
                    for (auto *action:menu->actions())
                        if (action->objectName()==name) { reset=action; break; }
                    if (reset) break;
                }
            }
            if (reset && reset->isEnabled()) reset->trigger();
            else QToolTip::showText(QCursor::pos(),"Clear unavailable in this session",bar);
        });
    }
    if (bar->actions().indexOf(clearButton) != bar->actions().indexOf(copy)-1 ||
        !bar->actions().contains(clearButton))
        bar->insertAction(copy,clearButton);
    if (auto *clear=qobject_cast<QToolButton*>(bar->widgetForAction(clearButton))) {
        clear->setToolButtonStyle(Qt::ToolButtonTextBesideIcon);
        clear->setFocusPolicy(Qt::NoFocus);
    }
    if (!extra) {
        extra = new QAction(QIcon::fromTheme("edit-select-all"),"Copy All",bar);
        extra->setObjectName("devosCopyAll");
        extra->setToolTip("Copy all available text in this tab, including scrollback");
        QObject::connect(extra,&QAction::triggered,bar,[bar,extra] {
            QAction *current=copyAction(bar);
            if (!current) return;
            auto *select=current->parent() ? current->parent()->findChild<QAction*>("select-all") : nullptr;
            if (!select) {
                for (auto *menu:bar->window()->findChildren<QMenu*>())
                    for (auto *a:menu->actions()) if (a->objectName()=="select-all") select=a;
            }
            if (!select || !select->isEnabled()) {
                QToolTip::showText(QCursor::pos(),"Select All unavailable",bar);
                return;
            }
            select->trigger();
            QTimer::singleShot(0,bar,[bar,guard=QPointer<QAction>(current)] {
                if (!guard || guard!=copyAction(bar) || !guard->isEnabled()) {
                    QToolTip::showText(QCursor::pos(),"No text selected",bar);
                    return;
                }
                bar->setProperty("copyingAll",true);
                guard->trigger();
                bar->setProperty("copyingAll",false);
            });
        });
    }
    if (!bar->actions().contains(extra)) {
        auto list=bar->actions();
        bar->insertAction(list.value(list.indexOf(copy)+1),extra);
    }
    if (auto *all=qobject_cast<QToolButton*>(bar->widgetForAction(extra)))
        all->setToolButtonStyle(Qt::ToolButtonTextBesideIcon);
    if (btn->property("devosBound").toBool()) return;
    btn->setProperty("devosBound",true);
    auto *clip=QGuiApplication::clipboard();
    QObject::connect(clip,&QClipboard::dataChanged,btn,[btn] {
        btn->setProperty("clipChanged",true);
        QTimer::singleShot(0,btn,[btn]{btn->setProperty("clipChanged",false);});
    });
    QObject::connect(copy,&QAction::triggered,btn,[=] {
        if (!btn->property("clipChanged").toBool() || !clip->mimeData() || !clip->mimeData()->hasText()) return;
        auto *target=bar->property("copyingAll").toBool()
            ? qobject_cast<QToolButton*>(bar->widgetForAction(extra)) : btn;
        if (target) feedback(target);
    });
}
class Watch : public QObject {
    bool eventFilter(QObject *obj,QEvent *event) override {
        if (event->type()==QEvent::Show || event->type()==QEvent::ActionAdded || event->type()==QEvent::ActionRemoved || event->type()==QEvent::Polish)
            if (auto *bar=qobject_cast<QToolBar*>(obj))
                QTimer::singleShot(0,bar,[bar]{setup(bar);});
        return false;
    }
};
void start() {
    qunsetenv("LD_PRELOAD");
    QTimer::singleShot(0,QCoreApplication::instance(),[] {
        auto *watch=new Watch;
        watch->setParent(qApp);
        qApp->installEventFilter(watch);
        for (int delay : {0,350,1500})
            QTimer::singleShot(delay,watch,[] {
                for (auto *win:QApplication::topLevelWidgets())
                    for (auto *bar:win->findChildren<QToolBar*>()) setup(bar);
            });
    });
}
}
Q_COREAPP_STARTUP_FUNCTION(start)
CPP
mv "$dir/copy.new" "$dir/copy.so"
if [[ ${1:-} == --image ]]; then
    cat > /usr/local/bin/devos-konsole <<'SH'
#!/bin/sh
exec env LD_PRELOAD=/usr/local/lib/devos-konsole/copy.so /usr/bin/konsole --separate -p InvertSelectionColors=true "$@"
SH
    chmod 755 /usr/local/bin/devos-konsole
    for id in "${launchers[@]}"; do
        launcher_paths "$id"
        sed -E -e 's#^Exec=(/usr/bin/)?konsole( |$)#Exec=/usr/local/bin/devos-konsole\2#' \
            -e 's/^DBusActivatable=.*/DBusActivatable=false/' "$base" > "$entry.new"
        grep -q '^Exec=/usr/local/bin/devos-konsole' "$entry.new"
        mv "$entry.new" "$entry"
    done
    exit 0
fi
cat > "$dir/launch" <<'SH'
#!/bin/sh
exec env LD_PRELOAD="$HOME/.local/lib/devos-konsole/copy.so" /usr/bin/konsole --separate -p InvertSelectionColors=true "$@"
SH
chmod 755 "$dir/launch"
for id in "${launchers[@]}"; do
    launcher_paths "$id"
    if [[ -f "$entry" ]] && ! grep -q '^X-DevOS-Copy=true' "$entry"; then
        cp "$entry" "$backup"
    fi
    if [[ -f "$backup" ]]; then base="$backup"; fi
    if [[ "$id" == devos-terminal.desktop && -f /usr/share/applications/devos-terminal.desktop ]]; then
        base=/usr/share/applications/devos-terminal.desktop
    fi
    [[ -f "$base" ]] || continue
    sed -E -e "s#^Exec=((/usr/(local/)?bin/)?konsole|/usr/local/bin/devos-konsole)( |$)#Exec=\"$dir/launch\"\\4#" \
        -e '/^X-DBUS-(StartupType|ServiceName)=/d' \
        -e '/^\[Desktop Entry\]$/a X-DevOS-Copy=true' \
        -e 's/^DBusActivatable=true/DBusActivatable=false/' "$base" > "$dir/new.desktop"
    if ! grep -Fq "Exec=\"$dir/launch\"" "$dir/new.desktop"; then
        echo "Skipped custom launcher: $base" >&2
        continue
    fi
    install -m644 "$dir/new.desktop" "$entry"
    echo "Updated $id"
done
mkdir -p "$HOME/.local/bin"
if [[ ! -e "$HOME/.local/bin/konsole" && ! -L "$HOME/.local/bin/konsole" ]]; then
    ln -s "$dir/launch" "$HOME/.local/bin/konsole"
fi
kbuildsycoca6 --noincremental
if [[ ${1:-} == --open ]]; then
    grep -Fq "Exec=\"$dir/launch\"" "$apps/devos-terminal.desktop" || {
        echo "DevOS Terminal launcher missing or unchanged" >&2
        exit 1
    }
    if command -v gtk-launch >/dev/null; then
        gtk-launch devos-terminal
    else
        kioclient6 exec applications:devos-terminal.desktop
    fi
fi
