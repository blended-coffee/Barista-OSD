import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "."

ApplicationWindow {
    id: window
    width: 1280; height: 720
    minimumWidth: 480; minimumHeight: 480
    visible: true
    title: "Barista OSD"
    color: Theme.page

    readonly property bool dark: backend.setup.dark
    onDarkChanged: Theme.dark = dark
    Component.onCompleted: Theme.dark = dark

    property bool settingUp: backend.status.state === "setup"
    readonly property string state: backend.status.state
    // Sizes are for a 1080p screen and follow the real one.
    readonly property real unit: Math.min(width, height) / 1080
    readonly property bool tall: height > width

    Shortcut { sequence: "F2"; autoRepeat: false; onActivated: window.settingUp = !window.settingUp || window.state === "setup" }
    Shortcut {
        sequence: "F11"; autoRepeat: false
        onActivated: window.visibility = window.visibility === Window.FullScreen ? Window.Windowed : Window.FullScreen
    }
    Shortcut { sequence: "Escape"; onActivated: { if (window.settingUp && window.state !== "setup") window.settingUp = false; else window.visibility = Window.Windowed } }

    Item {
        id: board
        anchors { fill: parent; margins: 36 * window.unit }
        visible: !window.settingUp

        Item {
            id: top
            width: parent.width; height: 84 * window.unit
            Label {
                anchors { left: parent.left; leftMargin: 8 * window.unit; right: clock.left }
                text: backend.setup.shopName; font.pixelSize: 46 * window.unit; font.weight: Font.Bold; font.letterSpacing: -0.6
            }
            Label {
                id: clock
                anchors { right: parent.right; rightMargin: 8 * window.unit }
                font.pixelSize: 46 * window.unit; font.weight: Font.DemiBold; color: Theme.muted
                function show() { text = Qt.formatTime(new Date(), Qt.locale().timeFormat(Locale.ShortFormat)) }
                Component.onCompleted: show()
                Timer { interval: 1000; running: true; repeat: true; onTriggered: clock.show() }
            }
        }
        GridLayout {
            anchors { top: top.bottom; bottom: parent.bottom; left: parent.left; right: parent.right }
            visible: window.state === "online" || window.state === "retrying"
            columns: window.tall ? 1 : 2
            columnSpacing: 28 * window.unit; rowSpacing: columnSpacing
            OrderPanel {
                objectName: "preparing"
                Layout.fillWidth: true; Layout.fillHeight: true
                Layout.preferredWidth: 9; Layout.preferredHeight: 9
                unit: window.unit; heading: "Preparing"; empty: "No orders right now"; orders: backend.preparing
            }
            OrderPanel {
                objectName: "servingPanel"
                Layout.fillWidth: true; Layout.fillHeight: true
                Layout.preferredWidth: 11; Layout.preferredHeight: 11
                unit: window.unit; serving: true; heading: "Now serving"; empty: "Your number appears here when it's ready"; orders: backend.serving
            }
        }
        // Customers never see technical messages, or numbers that are too old to trust.
        Label {
            objectName: "stale"
            anchors.centerIn: parent
            visible: window.state === "stale"
            text: "Please ask our staff\nabout your order"
            horizontalAlignment: Text.AlignHCenter; elide: Text.ElideNone
            font.pixelSize: 84 * window.unit; font.weight: Font.Bold
        }
    }

    // The pointer hides itself, and moving it brings up the way into Setup.
    MouseArea {
        id: pointer
        property bool awake: false
        anchors.fill: parent
        visible: !window.settingUp
        hoverEnabled: true
        cursorShape: awake ? Qt.ArrowCursor : Qt.BlankCursor
        // A window opening or changing under a resting pointer also reports a position, so compare.
        property point last: Qt.point(-1, -1)
        onPositionChanged: mouse => {
            const moved = last.x >= 0 && (mouse.x !== last.x || mouse.y !== last.y)
            last = Qt.point(mouse.x, mouse.y)
            if (moved) { awake = true; sleep.restart() }
        }
        onClicked: { awake = true; sleep.restart() }
        Timer { id: sleep; interval: 3000; onTriggered: pointer.awake = false }
        PosButton {
            objectName: "openSetup"
            anchors { bottom: parent.bottom; horizontalCenter: parent.horizontalCenter; bottomMargin: 24 }
            visible: pointer.awake; text: "Setup"; primary: true
            onClicked: window.settingUp = true
        }
    }

    SetupScreen { anchors.fill: parent; visible: window.settingUp; onClosed: window.settingUp = false }

    Rectangle {
        id: toast
        visible: window.settingUp && words.text !== ""
        anchors { bottom: parent.bottom; bottomMargin: 24; horizontalCenter: parent.horizontalCenter }
        width: words.width + 44; height: words.height + 28
        radius: Theme.radius; color: Theme.ink
        Label { id: words; anchors.centerIn: parent; width: Math.min(implicitWidth, window.width - 100); color: Theme.page; wrapMode: Text.Wrap; elide: Text.ElideNone }
        Timer { id: hide; interval: 6000; onTriggered: words.text = "" }
        Connections {
            target: backend
            function onMessage(kind, text) { words.text = text; hide.restart(); if (kind === "good") window.settingUp = false }
        }
    }
}
