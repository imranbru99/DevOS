// Compile with the Qt code extracted from tools/install-konsole-copy.sh.
#include "copy.cpp"

int main(int argc, char **argv) {
    QApplication app(argc, argv);
    QToolBar bar;
    QObject first, second;
    QAction copy("Copy", &first), next("Copy", &second);
    QAction reset(&first), resetNext(&second);
    reset.setObjectName("clear-history-and-reset");
    resetNext.setObjectName("clear-history-and-reset");
    int a=0, b=0;
    QObject::connect(&reset,&QAction::triggered,[&]{ ++a; });
    QObject::connect(&resetNext,&QAction::triggered,[&]{ ++b; });
    bar.addAction(&copy);
    copy.setEnabled(false);
    setup(&bar);
    setup(&bar);
    auto items=bar.actions();
    if (items.size()!=3 || items[0]->text()!="Clear" || items[1]!=&copy ||
        items[2]->text()!="Copy All") return 1;
    auto *button=qobject_cast<QToolButton*>(bar.widgetForAction(items[0]));
    if (!button) return 2;
    button->click();
    if (a!=1 || b!=0) return 3;
    bar.removeAction(&copy);
    setup(&bar);
    if (!bar.actions().isEmpty()) return 4;
    bar.addAction(&next);
    setup(&bar);
    bar.actions().first()->trigger();
    return a==1 && b==1 ? 0 : 5;
}
