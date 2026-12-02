import io.calamares.core 1.0
import io.calamares.ui 1.0
import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Layouts 1.3

Page {
    id: page
    background: InstallerBackground {}
    property string identity: "default"
    function save() { config.packageChoice = identity; }
    onIdentityChanged: save()
    Component.onCompleted: {
        if (Global.contains("packagechooser_browseridentity")) {
            var previous = String(Global.value("packagechooser_browseridentity"))
            if (["default", "windows", "macos"].indexOf(previous) >= 0) identity = previous
        }
        save()
    }
    Flickable {
        anchors.fill: parent
        contentHeight: form.implicitHeight + 48
        clip: true
        ScrollBar.vertical: ScrollBar {}
        ColumnLayout {
            id: form
            x: Math.max(24, (page.width - width) / 2)
            y: 24
            width: Math.min(850, page.width - 48)
            spacing: 14
            PageIntro {
                Layout.fillWidth: true
                eyebrow: "BROWSER COMPATIBILITY"
                title: "Choose your browser identity"
                subtitle: "Choose the User-Agent identity sent for website compatibility. You can change this later in Browser Compatibility."
            }
            Repeater {
                model: [
                    { key: "default", title: "Default · Linux", description: "Use the browser’s original identity. Recommended for normal browsing." },
                    { key: "windows", title: "Windows compatibility", description: "Use a Windows desktop User-Agent while keeping the installed browser version." },
                    { key: "macos", title: "macOS compatibility", description: "Use a Mac desktop User-Agent while keeping the installed browser version." }
                ]
                delegate: Rectangle {
                    objectName: "identity-" + modelData.key
                    Layout.fillWidth: true
                    implicitHeight: content.implicitHeight + 28
                    radius: 14
                    color: page.identity === modelData.key ? "#12304a" : "#101b2c"
                    border.color: page.identity === modelData.key ? "#38bdf8" : "#334155"
                    RowLayout {
                        id: content
                        anchors.left: parent.left; anchors.right: parent.right
                        anchors.margins: 16; anchors.verticalCenter: parent.verticalCenter
                        RadioButton {
                            checked: page.identity === modelData.key
                            onClicked: page.identity = modelData.key
                            Accessible.name: modelData.title
                        }
                        ColumnLayout {
                            Layout.fillWidth: true
                            Label { text: modelData.title; color: "#f1f5f9"; font.pixelSize: 17; font.bold: true }
                            Label { Layout.fillWidth: true; text: modelData.description; color: "#b7c9de"; wrapMode: Text.WordWrap }
                        }
                    }
                    TapHandler { onTapped: page.identity = modelData.key }
                }
            }
            Label {
                Layout.fillWidth: true
                wrapMode: Text.WordWrap
                color: "#cbd5e1"
                text: "DevOS Browser also adjusts Client Hints when its engine supports them. Chrome launched through DevOS changes its User-Agent only; other platform information may still show Linux. This does not change your OS or guarantee anonymity. Some sites may offer downloads for the selected platform."
            }
        }
    }
}
