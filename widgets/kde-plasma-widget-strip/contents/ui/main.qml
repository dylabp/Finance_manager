import QtQuick
import QtQuick.Layouts
import org.kde.plasma.plasmoid
import org.kde.plasma.core as PlasmaCore
import org.kde.plasma.components as PlasmaComponents3
import org.kde.kirigami as Kirigami

PlasmoidItem {
    id: root

    property bool online: false
    property bool loading: false
    property string updatedAt: ""
    property double netWorth: 0
    property double liquidCash: 0
    property double totalDebt: 0
    property double monthlyIncome: 0
    property double monthlyExpenses: 0
    property double billsWeekTotal: 0
    property int billsCount: 0
    property int medsCount: 0
    property int tasksCount: 0
    property string shiftLabel: ""
    property bool checkinDone: false
    property int dueCount: 0
    property bool privacyMask: !plasmoid.configuration.showBalances
    property string widgetTitle: "LifeLedger"
    property var customSlots: []

    readonly property string apiBase: {
        var u = (plasmoid.configuration.serverUrl || "http://127.0.0.1:8742").trim();
        while (u.endsWith("/")) u = u.slice(0, -1);
        return u;
    }

    // Prefer rendering the full sleek horizontal bar directly inside wide bottom panels
    preferredRepresentation: fullRepresentation

    toolTipMainText: "LifeLedger Strip"
    toolTipSubText: root.online
        ? ("Updated " + root.updatedAt + " • Middle-click to refresh")
        : "Offline — start LifeLedger or enable Background Autostart"

    function fmt(val, compact) {
        if (root.privacyMask) return "••••";
        var n = Number(val || 0);
        var sign = n < 0 ? "-" : "";
        var a = Math.abs(n);
        if (compact && a >= 10000) return sign + "$" + (a / 1000).toFixed(1) + "k";
        var fixed = a.toFixed(compact && a >= 1000 ? 0 : 2);
        var parts = fixed.split(".");
        parts[0] = parts[0].replace(/\B(?=(\d{3})+(?!\d))/g, ",");
        return sign + "$" + parts.join(".");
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
                    root.netWorth = Number(d.net_worth || 0);
                    root.liquidCash = Number(d.liquid_cash || 0);
                    root.totalDebt = Number(d.total_debt || 0);
                    root.monthlyIncome = Number(d.monthly_income || 0);
                    root.monthlyExpenses = Number(d.monthly_expenses || 0);
                    root.billsWeekTotal = Number(d.bills_week_total || 0);
                    root.billsCount = (d.upcoming_bills || []).length;
                    root.medsCount = (d.meds_due || []).length;
                    root.tasksCount = (d.reminders_due || []).length;
                    root.checkinDone = !!d.checkin_done;
                    root.dueCount = Number(d.due_count || 0);
                    root.widgetTitle = d.widget_title || "LifeLedger";
                    root.customSlots = Array.isArray(d.slots) ? d.slots : [];
                    var sh = (d.todays_shifts || []);
                    if (sh.length > 0) {
                        var s0 = sh[0];
                        root.shiftLabel = (s0.job_name || "Shift") + (s0.start_time ? " " + s0.start_time : "") + (s0.end_time ? "–" + s0.end_time : "");
                    } else {
                        root.shiftLabel = "";
                    }
                } catch (e) {
                    root.online = false;
                }
            } else {
                root.online = false;
            }
        };
        xhr.ontimeout = function() { root.loading = false; root.online = false; };
        xhr.onerror = function() { root.loading = false; root.online = false; };
        try { xhr.send(); } catch (e) { root.loading = false; root.online = false; }
    }

    Timer {
        interval: Math.max(10, Number(plasmoid.configuration.refreshIntervalSec || 60)) * 1000
        repeat: true
        running: true
        triggeredOnStart: true
        onTriggered: root.refreshSummary()
    }

    Connections {
        target: plasmoid.configuration
        function onServerUrlChanged() { root.refreshSummary(); }
        function onShowBalancesChanged() { root.privacyMask = !plasmoid.configuration.showBalances; }
    }

    component Pill: Rectangle {
        property string labelText: ""
        property string valueText: ""
        property color valueColor: Kirigami.Theme.textColor
        property color accentBorder: Qt.rgba(Kirigami.Theme.textColor.r, Kirigami.Theme.textColor.g, Kirigami.Theme.textColor.b, 0.14)
        property bool clickable: false
        signal clicked()

        implicitHeight: Math.max(22, Math.min(34, parent.height - 4))
        implicitWidth: pillRow.implicitWidth + 14
        radius: height / 2
        color: Qt.rgba(Kirigami.Theme.textColor.r, Kirigami.Theme.textColor.g, Kirigami.Theme.textColor.b, pMouse.containsMouse && clickable ? 0.13 : 0.06)
        border.width: 1
        border.color: accentBorder

        RowLayout {
            id: pillRow
            anchors.centerIn: parent
            spacing: 5
            PlasmaComponents3.Label {
                visible: labelText !== ""
                text: labelText
                font.pointSize: Math.max(7, Kirigami.Theme.smallFont.pointSize - 1)
                opacity: 0.68
            }
            PlasmaComponents3.Label {
                text: valueText
                font.bold: true
                font.pointSize: Kirigami.Theme.smallFont.pointSize
                color: valueColor
            }
        }

        MouseArea {
            id: pMouse
            anchors.fill: parent
            hoverEnabled: clickable
            acceptedButtons: Qt.LeftButton | Qt.MiddleButton
            cursorShape: clickable ? Qt.PointingHandCursor : Qt.ArrowCursor
            onClicked: function(mouse) {
                if (mouse.button === Qt.MiddleButton) root.refreshSummary();
                else if (clickable) parent.clicked();
            }
        }
    }

    compactRepresentation: MouseArea {
        Layout.minimumWidth: cRow.implicitWidth + 12
        Layout.preferredWidth: Layout.minimumWidth
        acceptedButtons: Qt.LeftButton | Qt.MiddleButton
        onClicked: function(mouse) {
            if (mouse.button === Qt.MiddleButton) root.refreshSummary();
            else root.expanded = !root.expanded;
        }
        RowLayout {
            id: cRow
            anchors.centerIn: parent
            spacing: 5
            Kirigami.Icon {
                Layout.preferredWidth: Kirigami.Units.iconSizes.small
                Layout.preferredHeight: Kirigami.Units.iconSizes.small
                source: "lifeledger"
                fallback: "wallet-open"
            }
            PlasmaComponents3.Label {
                text: root.online ? root.fmt(root.netWorth, true) : "Offline"
                font.bold: true
                font.pointSize: Kirigami.Theme.smallFont.pointSize
            }
        }
    }

    fullRepresentation: Item {
        Layout.fillWidth: true
        Layout.minimumWidth: Kirigami.Units.gridUnit * 22
        Layout.preferredWidth: Kirigami.Units.gridUnit * 60
        Layout.minimumHeight: 28
        Layout.preferredHeight: 36

        MouseArea {
            anchors.fill: parent
            acceptedButtons: Qt.MiddleButton
            onClicked: root.refreshSummary()
        }

        RowLayout {
            id: stripRow
            anchors.fill: parent
            anchors.leftMargin: 8
            anchors.rightMargin: 8
            spacing: 6

            // Brand + Live Status dot
            RowLayout {
                spacing: 5
                Kirigami.Icon {
                    Layout.preferredWidth: Kirigami.Units.iconSizes.smallMedium
                    Layout.preferredHeight: Kirigami.Units.iconSizes.smallMedium
                    source: "lifeledger"
                    fallback: "wallet-open"
                    opacity: root.online ? 1.0 : 0.6
                }
                Rectangle {
                    width: 7
                    height: 7
                    radius: 3.5
                    color: root.online ? Kirigami.Theme.positiveTextColor : Kirigami.Theme.neutralTextColor
                }
                PlasmaComponents3.Label {
                    text: root.widgetTitle
                    font.bold: true
                    font.pointSize: Kirigami.Theme.smallFont.pointSize
                }
            }

            PlasmaComponents3.Label {
                visible: !root.online
                text: "Offline — start app or enable Background Autostart"
                font.pointSize: Kirigami.Theme.smallFont.pointSize
                opacity: 0.72
                Layout.fillWidth: true
                elide: Text.ElideRight
            }

            // Online horizontal ticker pills (stretches nicely across a full-width monitor bottom bar)
            Flickable {
                visible: root.online
                Layout.fillWidth: true
                Layout.fillHeight: true
                contentWidth: pillsRow.implicitWidth
                contentHeight: height
                clip: true
                boundsBehavior: Flickable.StopAtBounds

                RowLayout {
                    id: pillsRow
                    anchors.verticalCenter: parent.verticalCenter
                    spacing: 6

                    // Dynamic customizable slots (configured in LifeLedger Settings → Widgets)
                    Repeater {
                        model: root.customSlots
                        Pill {
                            required property var modelData
                            labelText: modelData.short || modelData.label || ""
                            valueText: (root.privacyMask && modelData.sensitive) ? "••••" : (modelData.value || "—")
                            accentBorder: Qt.rgba(Kirigami.Theme.highlightColor.r, Kirigami.Theme.highlightColor.g, Kirigami.Theme.highlightColor.b, 0.32)
                            clickable: true
                            onClicked: Qt.openUrlExternally(root.apiBase)
                        }
                    }
                    // Fallback pills if connected to older backend without slots
                    Pill {
                        visible: root.customSlots.length === 0 && plasmoid.configuration.showNetWorth
                        labelText: "NW"
                        valueText: root.fmt(root.netWorth, false)
                        accentBorder: Qt.rgba(Kirigami.Theme.highlightColor.r, Kirigami.Theme.highlightColor.g, Kirigami.Theme.highlightColor.b, 0.45)
                    }
                    Pill {
                        visible: root.customSlots.length === 0 && plasmoid.configuration.showCash
                        labelText: "CASH"
                        valueText: root.fmt(root.liquidCash, false)
                        valueColor: Kirigami.Theme.positiveTextColor
                    }
                    Pill {
                        visible: root.customSlots.length === 0 && plasmoid.configuration.showDebt
                        labelText: "DEBT"
                        valueText: root.fmt(root.totalDebt, false)
                        valueColor: root.totalDebt > 0 ? Kirigami.Theme.negativeTextColor : Kirigami.Theme.textColor
                    }
                    Pill {
                        visible: root.customSlots.length === 0 && plasmoid.configuration.showCashflow
                        labelText: "MO"
                        valueText: "+" + root.fmt(root.monthlyIncome, true) + " / -" + root.fmt(root.monthlyExpenses, true)
                    }
                    Pill {
                        visible: root.customSlots.length === 0 && plasmoid.configuration.showBills
                        labelText: "BILLS"
                        valueText: root.billsCount > 0 ? (root.billsCount + " (" + root.fmt(root.billsWeekTotal, true) + ")") : "0"
                        valueColor: root.billsCount > 0 ? Kirigami.Theme.neutralTextColor : Kirigami.Theme.textColor
                        clickable: true
                        onClicked: Qt.openUrlExternally(root.apiBase)
                    }
                    Pill {
                        visible: root.customSlots.length === 0 && plasmoid.configuration.showMeds
                        labelText: "MEDS"
                        valueText: root.medsCount > 0 ? (root.medsCount + " due") : "All taken"
                        valueColor: root.medsCount > 0 ? Kirigami.Theme.negativeTextColor : Kirigami.Theme.positiveTextColor
                        clickable: true
                        onClicked: Qt.openUrlExternally(root.apiBase)
                    }
                    Pill {
                        visible: root.customSlots.length === 0 && plasmoid.configuration.showTasks
                        labelText: "TASKS"
                        valueText: root.tasksCount > 0 ? (root.tasksCount + " due") : "Clear"
                        valueColor: root.tasksCount > 0 ? Kirigami.Theme.neutralTextColor : Kirigami.Theme.positiveTextColor
                        clickable: true
                        onClicked: Qt.openUrlExternally(root.apiBase)
                    }
                    Pill {
                        visible: root.customSlots.length === 0 && plasmoid.configuration.showShift && root.shiftLabel !== ""
                        labelText: "SHIFT"
                        valueText: root.shiftLabel
                    }
                    Pill {
                        visible: root.customSlots.length === 0 && plasmoid.configuration.showCheckin
                        labelText: "CHECK-IN"
                        valueText: root.checkinDone ? "✓ Done" : "Pending"
                        valueColor: root.checkinDone ? Kirigami.Theme.positiveTextColor : Kirigami.Theme.neutralTextColor
                        clickable: true
                        onClicked: Qt.openUrlExternally(root.apiBase)
                    }
                }
            }

            // Right utility controls
            PlasmaComponents3.Label {
                visible: root.online && root.updatedAt !== ""
                text: root.updatedAt
                font.pointSize: Math.max(7, Kirigami.Theme.smallFont.pointSize - 1)
                opacity: 0.55
            }
            PlasmaComponents3.ToolButton {
                Layout.preferredHeight: Math.min(28, stripRow.height)
                Layout.preferredWidth: Layout.preferredHeight
                icon.name: root.privacyMask ? "view-hidden" : "view-visible"
                onClicked: root.privacyMask = !root.privacyMask
                PlasmaComponents3.ToolTip.text: root.privacyMask ? "Show balances" : "Hide balances"
                PlasmaComponents3.ToolTip.visible: hovered
            }
            PlasmaComponents3.ToolButton {
                Layout.preferredHeight: Math.min(28, stripRow.height)
                Layout.preferredWidth: Layout.preferredHeight
                icon.name: "view-refresh"
                enabled: !root.loading
                onClicked: root.refreshSummary()
                PlasmaComponents3.ToolTip.text: "Refresh now"
                PlasmaComponents3.ToolTip.visible: hovered
            }
            PlasmaComponents3.Button {
                visible: plasmoid.configuration.showOpenBtn
                Layout.preferredHeight: Math.min(26, stripRow.height)
                text: "Open"
                icon.name: "window-new"
                onClicked: Qt.openUrlExternally(root.apiBase)
            }
        }
    }
}
