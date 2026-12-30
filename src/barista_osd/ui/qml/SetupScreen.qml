import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "."

Rectangle {
    id: screen
    signal closed()
    color: Theme.surface

    component Heading: Label { font.pixelSize: Theme.title; font.weight: Font.DemiBold; Layout.topMargin: 12 }

    Flickable {
        anchors.fill: parent
        contentHeight: page.height + 80
        boundsBehavior: Flickable.StopAtBounds
        ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }
        ColumnLayout {
            id: page
            width: Math.min(720, screen.width - 40)
            x: (screen.width - width) / 2; y: 40
            spacing: 12
            RowLayout {
                Label { Layout.fillWidth: true; text: "Setup"; font.pixelSize: 28; font.weight: Font.Bold }
                PosButton { visible: backend.status.state !== "setup"; text: "Show orders"; onClicked: screen.closed() }
            }
            Label {
                Layout.fillWidth: true; wrapMode: Text.Wrap; visible: text !== ""
                text: backend.status.problem; color: Theme.bad; font.weight: Font.Medium
            }
            Heading { text: "Connection" }
            Label { Layout.fillWidth: true; wrapMode: Text.Wrap; color: Theme.muted; text: "The ERPNext site with barista_app. In ERPNext, open the user for this display and generate an API key and secret." }
            Field { id: url; objectName: "url"; Layout.fillWidth: true; placeholderText: "Site address, such as https://shop.example.com"; text: backend.setup.siteUrl }
            RowLayout {
                spacing: 12
                Field { id: key; objectName: "key"; Layout.fillWidth: true; Layout.preferredWidth: 1; placeholderText: "API key"; text: backend.setup.apiKey }
                Field { id: secret; objectName: "secret"; Layout.fillWidth: true; Layout.preferredWidth: 1; echoMode: TextInput.Password; placeholderText: backend.setup.siteUrl ? "API secret, saved" : "API secret" }
            }
            PosButton {
                objectName: "connect"
                primary: true; enabled: !backend.busy; text: backend.busy ? "Connecting" : "Connect"
                onClicked: { backend.connectSite(url.text, key.text, secret.text); secret.clear() }
            }
            Heading { text: "Display" }
            Field { Layout.fillWidth: true; placeholderText: "Shop name, shown at the top"; text: backend.setup.shopName; maximumLength: 60; onEditingFinished: backend.setShopName(text) }
            Label { visible: profiles.count > 0; text: "Show orders from" }
            Flow {
                Layout.fillWidth: true; spacing: 8
                Repeater {
                    id: profiles
                    model: backend.setup.profiles
                    Chip {
                        required property var modelData
                        rest: Theme.raised
                        text: (modelData.on ? "✓  " : "") + modelData.name; current: modelData.on
                        onClicked: backend.showProfile(modelData.name, !modelData.on)
                    }
                }
            }
            RowLayout {
                spacing: 8
                Label { text: "Colours"; Layout.preferredWidth: 160 }
                Chip { rest: Theme.raised; text: "Dark"; current: backend.setup.dark; onClicked: backend.setDark(true) }
                Chip { rest: Theme.raised; text: "Light"; current: !backend.setup.dark; onClicked: backend.setDark(false) }
            }
            RowLayout {
                spacing: 8
                Label { text: "Sound when ready"; Layout.preferredWidth: 160 }
                Chip { rest: Theme.raised; text: "On"; current: backend.setup.sound; onClicked: backend.setSound(true) }
                Chip { rest: Theme.raised; text: "Off"; current: !backend.setup.sound; onClicked: backend.setSound(false) }
                PosButton { text: "Play"; plain: true; enabled: backend.setup.sound; onClicked: backend.testSound() }
            }
            Label { Layout.topMargin: 12; text: "F2 opens this page. F11 switches full screen on or off."; color: Theme.muted }
        }
    }
}
