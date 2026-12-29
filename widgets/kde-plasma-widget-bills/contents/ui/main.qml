import QtQuick
import QtQuick.Layouts
import org.kde.plasma.plasmoid
import org.kde.plasma.components as PlasmaComponents3
import org.kde.kirigami as Kirigami

PlasmoidItem {
    id: root

    property bool online: false
    property bool loading: false
    property string updatedAt: ""
    property double billsWeekTotal: 0
    property var upcomingBills: []
    property var medsDue: []
    property bool privacyMask: !plasmoid.configuration.showBalances
    property var customSlots: []

    readonly property string apiBase: {
        var u = (plasmoid.configuration.serverUrl || "http://127.0.0.1:8742").trim();
        while (u.endsWith("/")) u = u.slice(0, -1);
        return u;
    }

    function fmt(val) {
        if (root.privacyMask) return "••••";
        var n = Math.abs(Number(val || 0)).toFixed(2).split(".");
        n[0] = n[0].replace(/\B(?=(\d{3})+(?!\d))/g, ",");
        return "$" + n.join(".");
    }

    function refreshSummary() {
        if (root.loading) return;
        root.loading = true;
        var xhr = new XMLHttpRequest();
        xhr.open("GET", root.apiBase + "/api/widget/summary");
        xhr.timeout = 4000;
        xhr.onreadystatechange = function() {
            if (xhr.readyState !== XMLHttpRequest.DONE) return;
            root.loading = false;
            if (xhr.status === 200) {
                try {
                    var d = JSON.parse(xhr.responseText);
                    root.online = true;
                    root.updatedAt = d.updated_at || "";
                    root.billsWeekTotal = Number(d.bills_week_total || 0);
                    root.upcomingBills = d.upcoming_bills || [];
                    root.medsDue = d.meds_due || [];
                    root.customSlots = Array.isArray(d.slots) ? d.slots.slice(0, 4) : [];
                } catch (e) { root.online = false; }
            } else { root.online = false; }
        };
        xhr.ontimeout = function() { root.loading = false; root.online = false; };
        xhr.onerror = function() { root.loading = false; root.online = false; };
        try { xhr.send(); } catch (e) { root.loading = false; root.online = false; }
    }

    Timer {
        interval: Math.max(10, Number(plasmoid.configuration.refreshIntervalSec || 60)) * 1000
        repeat: true; running: true; triggeredOnStart: true
        onTriggered: root.refreshSummary()
    }

    Connections {
        target: plasmoid.configuration
        function onServerUrlChanged() { root.refreshSummary(); }
        function onShowBalancesChanged() { root.privacyMask = !plasmoid.configuration.showBalances; }
    }

    compactRepresentation: MouseArea {
        Layout.minimumWidth: cRow.implicitWidth + 12
        Layout.preferredWidth: Layout.minimumWidth
        acceptedButtons: Qt.LeftButton | Qt.MiddleButton
        onClicked: function(m) { if (m.button === Qt.MiddleButton) root.refreshSummary(); else root.expanded = !root.expanded; }
        RowLayout {
            id: cRow; anchors.centerIn: parent; spacing: 4
            Kirigami.Icon { Layout.preferredWidth: Kirigami.Units.iconSizes.smallMedium; Layout.preferredHeight: Kirigami.Units.iconSizes.smallMedium; source: "view-calendar-upcoming-events"; fallback: "lifeledger" }
            PlasmaComponents3.Label {
                text: root.online ? (root.upcomingBills.length + "b · " + root.medsDue.length + "m") : "Off"
                font.bold: true; font.pointSize: Kirigami.Theme.smallFont.pointSize
            }
        }
    }

    fullRepresentation: Item {
        Layout.preferredWidth: Kirigami.Units.gridUnit * 19
        Layout.preferredHeight: Kirigami.Units.gridUnit * 20
        Layout.minimumWidth: Kirigami.Units.gridUnit * 14
        Layout.minimumHeight: Kirigami.Units.gridUnit * 12

        ColumnLayout {
            anchors.fill: parent; anchors.margins: Kirigami.Units.smallSpacing * 2; spacing: 8
            RowLayout {
                Layout.fillWidth: true
                PlasmaComponents3.Label { text: "↻ Bills & Meds"; font.bold: true; Layout.fillWidth: true }
                PlasmaComponents3.ToolButton { icon.name: root.privacyMask ? "view-hidden" : "view-visible"; onClicked: root.privacyMask = !root.privacyMask }
                PlasmaComponents3.ToolButton { icon.name: "view-refresh"; onClicked: root.refreshSummary() }
                PlasmaComponents3.Button { text: "Open"; onClicked: Qt.openUrlExternally(root.apiBase) }
            }
            Kirigami.Separator { Layout.fillWidth: true }
            PlasmaComponents3.Label { visible: !root.online; text: "LifeLedger offline. Enable Background Autostart in Settings → Notifications."; wrapMode: Text.WordWrap; opacity: 0.72; Layout.fillWidth: true }
            PlasmaComponents3.ScrollView {
                visible: root.online; Layout.fillWidth: true; Layout.fillHeight: true; clip: true
                ColumnLayout {
                    width: parent.width - 4; spacing: 8
                    GridLayout {
                        visible: root.customSlots.length > 0
                        Layout.fillWidth: true
                        columns: 2
                        rowSpacing: 4; columnSpacing: 4
                        Repeater {
                            model: root.customSlots
                            delegate: Rectangle {
                                Layout.fillWidth: true; implicitHeight: csb.implicitHeight + 8; radius: 6
                                color: Qt.rgba(Kirigami.Theme.textColor.r, Kirigami.Theme.textColor.g, Kirigami.Theme.textColor.b, 0.06)
                                ColumnLayout {
                                    id: csb; anchors.fill: parent; anchors.margins: 4; spacing: 0
                                    PlasmaComponents3.Label { text: (modelData.short || "").toUpperCase(); opacity: 0.6; font.pointSize: Math.max(6, Kirigami.Theme.smallFont.pointSize - 1) }
                                    PlasmaComponents3.Label { Layout.fillWidth: true; elide: Text.ElideRight; font.bold: true; text: (root.privacyMask && modelData.sensitive) ? "••••" : (modelData.value || "—") }
                                }
                            }
                        }
                    }
                    ColumnLayout {
                        visible: plasmoid.configuration.showMeds; Layout.fillWidth: true; spacing: 3
                        PlasmaComponents3.Label { text: "💊 Medications Due (" + root.medsDue.length + ")"; font.bold: true; font.pointSize: Kirigami.Theme.smallFont.pointSize }
                        PlasmaComponents3.Label { visible: root.medsDue.length === 0; text: "All doses taken today."; opacity: 0.6; font.pointSize: Kirigami.Theme.smallFont.pointSize }
                        Repeater {
                            model: root.medsDue
                            delegate: Rectangle {
                                Layout.fillWidth: true; implicitHeight: mRow.implicitHeight + 10; radius: 6
                                color: Qt.rgba(Kirigami.Theme.textColor.r, Kirigami.Theme.textColor.g, Kirigami.Theme.textColor.b, 0.06)
                                RowLayout { id: mRow; anchors.fill: parent; anchors.margins: 5
                                    PlasmaComponents3.Label { text: (modelData.name || "") + (modelData.dose ? " · " + modelData.dose : ""); Layout.fillWidth: true; elide: Text.ElideRight }
                                    PlasmaComponents3.Label { text: modelData.time || ""; opacity: 0.7; font.pointSize: Kirigami.Theme.smallFont.pointSize }
                                }
                            }
                        }
                    }
                    ColumnLayout {
                        visible: plasmoid.configuration.showBills; Layout.fillWidth: true; spacing: 3
                        RowLayout { Layout.fillWidth: true
                            PlasmaComponents3.Label { text: "↻ Bills Due (7d)"; font.bold: true; font.pointSize: Kirigami.Theme.smallFont.pointSize; Layout.fillWidth: true }
                            PlasmaComponents3.Label { text: root.fmt(root.billsWeekTotal); font.bold: true; font.pointSize: Kirigami.Theme.smallFont.pointSize }
                        }
                        PlasmaComponents3.Label { visible: root.upcomingBills.length === 0; text: "No bills due this week."; opacity: 0.6; font.pointSize: Kirigami.Theme.smallFont.pointSize }
                        Repeater {
                            model: root.upcomingBills
                            delegate: Rectangle {
                                Layout.fillWidth: true; implicitHeight: bRow.implicitHeight + 10; radius: 6
                                color: modelData.overdue ? Qt.rgba(Kirigami.Theme.negativeTextColor.r, Kirigami.Theme.negativeTextColor.g, Kirigami.Theme.negativeTextColor.b, 0.14) : Qt.rgba(Kirigami.Theme.textColor.r, Kirigami.Theme.textColor.g, Kirigami.Theme.textColor.b, 0.06)
                                RowLayout { id: bRow; anchors.fill: parent; anchors.margins: 5
                                    ColumnLayout { Layout.fillWidth: true; spacing: 0
                                        PlasmaComponents3.Label { text: modelData.name || ""; elide: Text.ElideRight; Layout.fillWidth: true }
                                        PlasmaComponents3.Label { text: (modelData.due_date || "") + (modelData.overdue ? " · Overdue" : (modelData.auto_deduct ? " · Auto" : "")); font.pointSize: Math.max(7, Kirigami.Theme.smallFont.pointSize - 1); opacity: 0.7 }
                                    }
                                    PlasmaComponents3.Label { text: root.fmt(modelData.amount); font.bold: true }
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}
