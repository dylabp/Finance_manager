import QtQuick
import QtQuick.Layouts
import org.kde.plasma.plasmoid
import org.kde.plasma.components as PlasmaComponents3
import org.kde.kirigami as Kirigami

PlasmoidItem {
    id: root

    property bool online: false
    property bool loading: false
    property bool checkinDone: false
    property int assignmentsDueWeek: 0
    property var todaysShifts: []
    property var remindersDue: []
    property var customSlots: []

    readonly property string apiBase: {
        var u = (plasmoid.configuration.serverUrl || "http://127.0.0.1:8742").trim();
        while (u.endsWith("/")) u = u.slice(0, -1);
        return u;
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
                    root.checkinDone = !!d.checkin_done;
                    root.assignmentsDueWeek = Number(d.assignments_due_week || 0);
                    root.todaysShifts = d.todays_shifts || [];
                    root.remindersDue = d.reminders_due || [];
                    root.customSlots = Array.isArray(d.slots) ? d.slots.slice(0, 4) : [];
                } catch (e) { root.online = false; }
            } else { root.online = false; }
        };
        xhr.ontimeout = function() { root.loading = false; root.online = false; };
        xhr.onerror = function() { root.loading = false; root.online = false; };
        try { xhr.send(); } catch (e) { root.loading = false; root.online = false; }
    }

    function toggleReminderDone(remId) {
        var xhr = new XMLHttpRequest();
        xhr.open("POST", root.apiBase + "/api/widget/reminder-toggle");
        xhr.setRequestHeader("Content-Type", "application/json");
        xhr.timeout = 4000;
        xhr.onreadystatechange = function() {
            if (xhr.readyState === XMLHttpRequest.DONE && xhr.status >= 200 && xhr.status < 300) {
                root.refreshSummary();
            }
        };
        try { xhr.send(JSON.stringify({ id: remId, is_completed: true })); } catch (e) {}
    }

    Timer {
        interval: Math.max(10, Number(plasmoid.configuration.refreshIntervalSec || 60)) * 1000
        repeat: true; running: true; triggeredOnStart: true
        onTriggered: root.refreshSummary()
    }

    Connections {
        target: plasmoid.configuration
        function onServerUrlChanged() { root.refreshSummary(); }
    }

    compactRepresentation: MouseArea {
        Layout.minimumWidth: cRow.implicitWidth + 12
        Layout.preferredWidth: Layout.minimumWidth
        acceptedButtons: Qt.LeftButton | Qt.MiddleButton
        onClicked: function(m) { if (m.button === Qt.MiddleButton) root.refreshSummary(); else root.expanded = !root.expanded; }
        RowLayout {
            id: cRow; anchors.centerIn: parent; spacing: 4
            Kirigami.Icon { Layout.preferredWidth: Kirigami.Units.iconSizes.smallMedium; Layout.preferredHeight: Kirigami.Units.iconSizes.smallMedium; source: "view-task"; fallback: "lifeledger" }
            PlasmaComponents3.Label {
                text: root.online ? (root.remindersDue.length + " tasks") : "Off"
                font.bold: true; font.pointSize: Kirigami.Theme.smallFont.pointSize
            }
        }
    }

    fullRepresentation: Item {
        Layout.preferredWidth: Kirigami.Units.gridUnit * 19
        Layout.preferredHeight: Kirigami.Units.gridUnit * 21
        Layout.minimumWidth: Kirigami.Units.gridUnit * 14
        Layout.minimumHeight: Kirigami.Units.gridUnit * 12

        ColumnLayout {
            anchors.fill: parent; anchors.margins: Kirigami.Units.smallSpacing * 2; spacing: 8
            RowLayout {
                Layout.fillWidth: true
                PlasmaComponents3.Label { text: "☑ Reminders & Shifts"; font.bold: true; Layout.fillWidth: true }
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
                                Layout.fillWidth: true; implicitHeight: cst.implicitHeight + 8; radius: 6
                                color: Qt.rgba(Kirigami.Theme.textColor.r, Kirigami.Theme.textColor.g, Kirigami.Theme.textColor.b, 0.06)
                                ColumnLayout {
                                    id: cst; anchors.fill: parent; anchors.margins: 4; spacing: 0
                                    PlasmaComponents3.Label { text: (modelData.short || "").toUpperCase(); opacity: 0.6; font.pointSize: Math.max(6, Kirigami.Theme.smallFont.pointSize - 1) }
                                    PlasmaComponents3.Label { Layout.fillWidth: true; elide: Text.ElideRight; font.bold: true; text: modelData.value || "—" }
                                }
                            }
                        }
                    }
                    Rectangle {
                        visible: plasmoid.configuration.showCheckin
                        Layout.fillWidth: true; implicitHeight: ciR.implicitHeight + 10; radius: 6
                        color: root.checkinDone ? Qt.rgba(Kirigami.Theme.positiveTextColor.r, Kirigami.Theme.positiveTextColor.g, Kirigami.Theme.positiveTextColor.b, 0.14) : Qt.rgba(Kirigami.Theme.textColor.r, Kirigami.Theme.textColor.g, Kirigami.Theme.textColor.b, 0.06)
                        RowLayout { id: ciR; anchors.fill: parent; anchors.margins: 6
                            PlasmaComponents3.Label { text: root.checkinDone ? "✓ Daily Check-In Complete" : "⏳ Daily Check-In Pending"; font.bold: true; Layout.fillWidth: true }
                            PlasmaComponents3.Label { visible: root.assignmentsDueWeek > 0; text: "🎓 " + root.assignmentsDueWeek + " due"; font.pointSize: Kirigami.Theme.smallFont.pointSize; opacity: 0.8 }
                        }
                    }
                    ColumnLayout {
                        visible: plasmoid.configuration.showShifts && root.todaysShifts.length > 0; Layout.fillWidth: true; spacing: 3
                        PlasmaComponents3.Label { text: "⏰ Today's Shifts"; font.bold: true; font.pointSize: Kirigami.Theme.smallFont.pointSize }
                        Repeater {
                            model: root.todaysShifts
                            delegate: Rectangle {
                                Layout.fillWidth: true; implicitHeight: shR.implicitHeight + 10; radius: 6
                                color: Qt.rgba(Kirigami.Theme.textColor.r, Kirigami.Theme.textColor.g, Kirigami.Theme.textColor.b, 0.06)
                                RowLayout { id: shR; anchors.fill: parent; anchors.margins: 5
                                    PlasmaComponents3.Label { text: modelData.job_name || "Shift"; font.bold: true; Layout.fillWidth: true; elide: Text.ElideRight }
                                    PlasmaComponents3.Label { text: (modelData.start_time || "") + (modelData.end_time ? "–" + modelData.end_time : ""); font.pointSize: Kirigami.Theme.smallFont.pointSize; opacity: 0.78 }
                                }
                            }
                        }
                    }
                    ColumnLayout {
                        Layout.fillWidth: true; spacing: 3
                        PlasmaComponents3.Label { text: "☑ Due Reminders (" + root.remindersDue.length + ")"; font.bold: true; font.pointSize: Kirigami.Theme.smallFont.pointSize }
                        PlasmaComponents3.Label { visible: root.remindersDue.length === 0; text: "All caught up!"; opacity: 0.6; font.pointSize: Kirigami.Theme.smallFont.pointSize }
                        Repeater {
                            model: root.remindersDue
                            delegate: Rectangle {
                                Layout.fillWidth: true; implicitHeight: rR.implicitHeight + 8; radius: 6
                                color: modelData.overdue ? Qt.rgba(Kirigami.Theme.negativeTextColor.r, Kirigami.Theme.negativeTextColor.g, Kirigami.Theme.negativeTextColor.b, 0.14) : Qt.rgba(Kirigami.Theme.textColor.r, Kirigami.Theme.textColor.g, Kirigami.Theme.textColor.b, 0.06)
                                RowLayout { id: rR; anchors.fill: parent; anchors.margins: 4; spacing: 6
                                    PlasmaComponents3.ToolButton { icon.name: "checkmark"; onClicked: root.toggleReminderDone(modelData.id) }
                                    ColumnLayout { Layout.fillWidth: true; spacing: 0
                                        PlasmaComponents3.Label { text: (modelData.is_flagged ? "🚩 " : "") + (modelData.title || ""); elide: Text.ElideRight; Layout.fillWidth: true }
                                        PlasmaComponents3.Label { visible: !!(modelData.due_date || modelData.due_time); text: (modelData.due_date || "") + (modelData.due_time ? " " + modelData.due_time : "") + (modelData.overdue ? " · Overdue" : ""); font.pointSize: Math.max(7, Kirigami.Theme.smallFont.pointSize - 1); opacity: 0.7 }
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}
