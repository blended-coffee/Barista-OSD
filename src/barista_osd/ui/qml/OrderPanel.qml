import QtQuick
import "."

// One column of numbers. With more than fit, it shows them a page at a time.
Rectangle {
    id: panel
    property string heading
    property string empty
    property var orders: []
    property bool serving: false
    property real unit: 1

    readonly property real cell: (serving ? 250 : 170) * unit
    readonly property int columns: Math.max(1, Math.floor(grid.width / (cell * 1.55)))
    readonly property int rows: Math.max(1, Math.floor(grid.height / cell))
    readonly property int perPage: columns * rows
    readonly property int pages: Math.max(1, Math.ceil(orders.length / perPage))
    property int page: 0
    onOrdersChanged: if (serving && orders.some(o => o.fresh)) page = 0; else page = Math.min(page, pages - 1)
    onPagesChanged: page = Math.min(page, pages - 1)
    Timer { interval: 7000; repeat: true; running: panel.pages > 1; onTriggered: panel.page = (panel.page + 1) % panel.pages }

    radius: 28 * unit
    color: Theme.surface

    Rectangle {
        id: head
        width: parent.width; height: 130 * panel.unit
        radius: parent.radius
        color: panel.serving ? Theme.good : Theme.pressed
        Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: parent.radius; color: parent.color }
        Label {
            anchors { left: parent.left; leftMargin: 40 * panel.unit; verticalCenter: parent.verticalCenter }
            text: panel.heading
            color: panel.serving ? Theme.surface : Theme.ink
            font.pixelSize: 62 * panel.unit; font.weight: Font.Bold; font.letterSpacing: -1
        }
        Label {
            objectName: "pages"
            anchors { right: parent.right; rightMargin: 40 * panel.unit; verticalCenter: parent.verticalCenter }
            visible: panel.pages > 1
            text: (panel.page + 1) + " / " + panel.pages
            color: panel.serving ? Theme.surface : Theme.muted
            font.pixelSize: 36 * panel.unit; font.weight: Font.DemiBold
        }
    }
    Item {
        id: grid
        anchors { top: head.bottom; bottom: parent.bottom; left: parent.left; right: parent.right; margins: 20 * panel.unit }
        Repeater {
            model: panel.orders.slice(panel.page * panel.perPage, (panel.page + 1) * panel.perPage)
            Item {
                id: order
                required property int index
                required property var modelData
                objectName: "order"
                x: index % panel.columns * width
                y: Math.floor(index / panel.columns) * height
                width: grid.width / panel.columns
                height: grid.height / panel.rows
                Rectangle {
                    anchors { fill: parent; margins: 10 * panel.unit }
                    radius: 20 * panel.unit
                    color: order.modelData.fresh ? Theme.good : "transparent"
                    Label {
                        anchors.centerIn: parent
                        width: parent.width - 20 * panel.unit
                        horizontalAlignment: Text.AlignHCenter
                        text: order.modelData.number
                        color: order.modelData.fresh ? Theme.surface : Theme.ink
                        fontSizeMode: Text.HorizontalFit; minimumPixelSize: 20
                        font.pixelSize: (panel.serving ? 170 : 104) * panel.unit
                        font.weight: panel.serving ? Font.Bold : Font.DemiBold
                    }
                }
            }
        }
        Label {
            anchors.centerIn: parent
            visible: panel.orders.length === 0
            text: panel.empty; color: Theme.muted; font.pixelSize: 38 * panel.unit
        }
    }
}
