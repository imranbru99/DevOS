import QtQuick
import QtQuick.Window
import org.kde.taskmanager as TaskManager
import org.kde.kirigami as Kirigami
Window {
    id: root
    width: 700; height: 180; visible: true
    color: "#e0e3ef"
    TaskManager.TasksModel { id: tasks; groupMode: TaskManager.TasksModel.GroupDisabled }
    Row {
        Repeater {
            model: tasks
            delegate: Column {
                required property var model
                width: 150
                Kirigami.Icon { width: 64; height: 64; source: model.decoration }
                Text { text: model.AppId; width: 145; wrapMode: Text.WrapAnywhere }
                Component.onCompleted: console.log("TASK_PROBE " + JSON.stringify({appId:String(model.AppId), name:String(model.AppName), icon:String(model.decoration), launcher:String(model.LauncherUrl)}))
            }
        }
    }
    Timer {
        interval: 2500; running: true
        onTriggered: { console.log("TASK_PROBE_DONE"); root.contentItem.grabToImage(function(result) { result.saveToFile("/tmp/devos-taskbar-render.png"); }); Qt.callLater(Qt.quit); }
    }
}
