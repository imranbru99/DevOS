import QtQuick 2.15

Rectangle {
    id: splash
    // KSplash raises this as the desktop starts. The bar does not wait on it:
    // a frozen stage used to leave a static line on screen.
    property int stage: 0
    readonly property real scaleUnit: Math.max(0.75, Math.min(1.5, Math.min(width / 1024, height / 640)))
    readonly property int holdMs: 3500
    color: "#080e1b"

    SequentialAnimation {
        running: true
        loops: Animation.Infinite
        NumberAnimation {
            target: ring
            property: "opacity"
            from: 0.28
            to: 0.95
            duration: 900
            easing.type: Easing.InOutQuad
        }
        NumberAnimation {
            target: ring
            property: "opacity"
            from: 0.95
            to: 0.28
            duration: 900
            easing.type: Easing.InOutQuad
        }
    }

    NumberAnimation {
        id: fillGrow
        target: fill
        property: "grown"
        from: 0.08
        to: 0.92
        duration: splash.holdMs
        running: true
        easing.type: Easing.InOutCubic
    }

    Column {
        anchors.centerIn: parent
        spacing: 18 * splash.scaleUnit

        Item {
            anchors.horizontalCenter: parent.horizontalCenter
            width: 104 * splash.scaleUnit
            height: width

            Canvas {
                id: ring
                anchors.fill: parent
                onPaint: {
                    var ctx = getContext("2d")
                    ctx.reset()
                    ctx.lineCap = "round"
                    ctx.lineWidth = 4 * splash.scaleUnit
                    ctx.strokeStyle = "#38bdf8"
                    ctx.beginPath()
                    ctx.arc(width / 2, height / 2, width / 2 - ctx.lineWidth, -0.2, Math.PI * 1.35)
                    ctx.stroke()
                }
                RotationAnimation on rotation {
                    from: 0
                    to: 360
                    duration: 1300
                    loops: Animation.Infinite
                    running: true
                }
                Component.onCompleted: requestPaint()
            }

            Image {
                anchors.centerIn: parent
                width: 72 * splash.scaleUnit
                height: width
                source: "file:///usr/share/pixmaps/devos-logo.png"
                fillMode: Image.PreserveAspectFit
            }
        }

        Text {
            anchors.horizontalCenter: parent.horizontalCenter
            text: "DevOS"
            color: "#f1f7ff"
            font.pixelSize: 44 * splash.scaleUnit
            font.weight: Font.DemiBold
        }

        Text {
            anchors.horizontalCenter: parent.horizontalCenter
            text: qsTr("Starting your desktop")
            color: "#b8cce6"
            font.pixelSize: 16 * splash.scaleUnit
        }

        Rectangle {
            id: track
            anchors.horizontalCenter: parent.horizontalCenter
            width: 220 * splash.scaleUnit
            height: 6 * splash.scaleUnit
            radius: height / 2
            color: "#22334b"
            clip: true

            Rectangle {
                id: fill
                property real grown: 0.08
                width: parent.width * Math.max(grown, Math.min(1, splash.stage / 6))
                height: parent.height
                radius: height / 2
                color: "#0ea5e9"
            }

            Rectangle {
                id: sheen
                width: parent.width * 0.32
                height: parent.height
                radius: height / 2
                color: "#e0f2fe"
                x: -width

                SequentialAnimation on x {
                    running: true
                    loops: Animation.Infinite
                    NumberAnimation {
                        from: -sheen.width
                        to: track.width
                        duration: 1100
                        easing.type: Easing.InOutQuad
                    }
                }
            }
        }
    }
}
