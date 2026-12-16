// Run moc konsole_paste.cpp -o paste.moc before compiling with Qt6Test.
#include "copy.cpp"
#include <QtTest/QTest>

class View : public QWidget {
    Q_OBJECT
public:
    int returns=0;
    void keyPressEvent(QKeyEvent *key) override {
        if (key->key()==Qt::Key_Return) ++returns;
    }
signals:
    void keyPressedSignal(QKeyEvent *);
};

int main(int argc,char **argv) {
    QApplication app(argc,argv);
    View view;
    QToolBar bar(&view);
    QAction *paste=bar.addAction("Paste");
    paste->setObjectName("edit_paste");
    int count=0;
    bool deliver=true;
    QObject::connect(paste,&QAction::triggered,[&]{
        ++count;
        if (deliver) emit view.keyPressedSignal(nullptr);
    });
    setup(&bar);
    setup(&bar);
    view.show();
    view.setFocus();
    app.processEvents();
    auto *button=bar.widgetForAction(paste);
    auto click=[&](QString text,Qt::KeyboardModifiers mods=Qt::NoModifier) {
        app.clipboard()->setText(text);
        QTest::mouseClick(button,Qt::LeftButton,mods);
    };
    click("pwd");
    if (count!=1 || view.returns!=1) return 1;
    click("pwd",Qt::ShiftModifier);
    click("ls\npwd");
    click("pwd\n");
    click(" ");
    click("ls\t");
    paste->trigger();
    if (count!=7 || view.returns!=1) return 2;
    deliver=false;
    click("pwd");
    if (count!=8 || view.returns!=1) return 3;
    deliver=true;
    click("echo hello");
    return count==9 && view.returns==2 ? 0 : 4;
}
#include "paste.moc"
