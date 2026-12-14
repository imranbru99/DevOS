import QtQuick 2.15

FocusScope {
    id: intro
    property url logoSource
    property bool finished: false
    signal dismissed()

    focus: !finished
    enabled: !finished
    opacity: finished ? 0 : 1
    visible: opacity > 0
    Keys.onEscapePressed: dismiss()

    function dismiss() {
        if (finished) return
        finished = true
        dismissed()
    }

    Timer {
        interval: 1450
        running: !intro.finished
        onTriggered: intro.dismiss()
    }
    Behavior on opacity { NumberAnimation { duration: 320; easing.type: Easing.InOutCubic } }

    Rectangle {
        anchors.fill: parent
        gradient: Gradient {
            GradientStop { position: 0; color: "#060c19" }
            GradientStop { position: 0.46; color: "#142747" }
            GradientStop { position: 1; color: "#070d1a" }
        }
    }

    Column {
        anchors.centerIn: parent
        spacing: 14

        Item {
            id: emblem
            anchors.horizontalCenter: parent.horizontalCenter
            width: Math.min(310, intro.width * 0.65, intro.height * 0.50)
            height: width * 0.64

            Repeater {
                model: 3
                delegate: Item {
                    id: orbit
                    anchors.fill: parent
                    readonly property int ring: index
                    property real phase: index * 2.0944
                    readonly property color accent: ["#63d9ff", "#84adff", "#a6f3fa"][ring]
                    NumberAnimation on phase {
                        from: orbit.ring * 2.0944
                        to: from + 2 * Math.PI
                        duration: 1800 + orbit.ring * 420
                        loops: Animation.Infinite
                        running: intro.visible
                    }

                    Repeater {
                        model: 24
                        delegate: Rectangle {
                            readonly property real fraction: index / 23
                            readonly property real angle: orbit.phase + fraction * 1.65
                            width: 1.2 + fraction * 2.8
                            height: width
                            radius: width / 2
                            color: orbit.accent
                            opacity: 0.06 + fraction * fraction * 0.88
                            x: orbit.width / 2 + (orbit.width * (0.34 + orbit.ring * 0.06)) * Math.cos(angle) - width / 2
                            y: orbit.height / 2 + (orbit.height * (0.31 + orbit.ring * 0.07)) * Math.sin(angle) - height / 2
                        }
                    }
                }
            }

            Image {
                anchors.centerIn: parent
                width: emblem.width * 0.36
                height: width
                source: intro.logoSource
                fillMode: Image.PreserveAspectFit
                mipmap: true
                SequentialAnimation on scale {
                    loops: Animation.Infinite
                    running: intro.visible
                    NumberAnimation { from: 0.94; to: 1.04; duration: 820; easing.type: Easing.InOutSine }
                    NumberAnimation { to: 0.94; duration: 820; easing.type: Easing.InOutSine }
                }
            }
        }

        Text {
            anchors.horizontalCenter: parent.horizontalCenter
            text: "DevOS"
            font.family: "Inter"
            font.pixelSize: Math.min(56, emblem.width * 0.21)
            font.weight: Font.DemiBold
            color: "#f3f8ff"
        }
    }

    MouseArea { anchors.fill: parent; onClicked: intro.dismiss() }
}
