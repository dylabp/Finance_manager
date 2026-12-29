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
    property string lastError: ""
    property string appVersion: ""
    property string updatedAt: ""
    property double netWorth: 0
    property double liquidCash: 0
    property double totalDebt: 0
    property double monthlyIncome: 0
    property double monthlyExpenses: 0
    property double billsWeekTotal: 0
    property bool checkinDone: false
    property int dueCount: 0
    property int assignmentsDueWeek: 0
    property var upcomingBills: []
    property var medsDue: []
    property var remindersDue: []
    property var todaysShifts: []
    property string widgetTitle: "LifeLedger"
    property var customSlots: []

    property bool privacyMask: !plasmoid.configuration.showBalances

    readonly property string apiBase: {
        var u = (plasmoid.configuration.serverUrl || "http://127.0.0.1:8742").trim();
        while (u.endsWith("/")) u = u.slice(0, -1);
        return u;
    }

    toolTipMainText: "LifeLedger" + (root.appVersion ? " v" + root.appVersion : "")
    toolTipSubText: root.online
        ? (root.privacyMask
            ? (root.dueCount + " due today • Click to open")
            : ("Net Worth: " + formatMoney(root.netWorth) + " • Liquid: " + formatMoney(root.liquidCash) + " • " + root.dueCount + " due"))
        : "Offline — start LifeLedger or enable Background Autostart"

    switchWidth: Kirigami.Units.gridUnit * 14
    switchHeight: Kirigami.Units.gridUnit * 14

    function formatMoney(val) {
        if (root.privacyMask) return "••••";
        var n = Number(val || 0);
        var sign = n < 0 ? "-" : "";
        var absVal = Math.abs(n);
        var fixed = absVal.toFixed(2);
        var parts = fixed.split(".");
        parts[0] = parts[0].replace(/\B(?=(\d{3})+(?!\d))/g, ",");
        return sign + "$" + parts[0] + (absVal >= 1000 ? "" : "." + parts[1]);
    }

    function formatMoneyExact(val) {
        if (root.privacyMask) return "••••";
        var n = Number(val || 0);
        var sign = n < 0 ? "-" : "";
        var fixed = Math.abs(n).toFixed(2);
        var parts = fixed.split(".");
        parts[0] = parts[0].replace(/\B(?=(\d{3})+(?!\d))/g, ",");
        return sign + "$" + parts[0] + "." + parts[1];
    }

    function compactLabelText() {
        if (!root.online) return "Offline";
        var mode = plasmoid.configuration.compactDisplay || "net_worth";
        if (mode === "liquid") return formatMoney(root.liquidCash);
        if (mode === "due_count") return root.dueCount + " due";
        if (mode === "icon_only") return "";
        return formatMoney(root.netWorth);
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
                    root.lastError = "";
                    root.appVersion = d.version || "";
                    root.updatedAt = d.updated_at || "";
                    root.netWorth = Number(d.net_worth || 0);
                    root.liquidCash = Number(d.liquid_cash || 0);
                    root.totalDebt = Number(d.total_debt || 0);
                    root.monthlyIncome = Number(d.monthly_income || 0);
                    root.monthlyExpenses = Number(d.monthly_expenses || 0);
                    root.billsWeekTotal = Number(d.bills_week_total || 0);
                    root.checkinDone = !!d.checkin_done;
                    root.dueCount = Number(d.due_count || 0);
                    root.assignmentsDueWeek = Number(d.assignments_due_week || 0);
                    root.upcomingBills = d.upcoming_bills || [];
                    root.medsDue = d.meds_due || [];
                    root.remindersDue = d.reminders_due || [];
                    root.todaysShifts = d.todays_shifts || [];
                    root.widgetTitle = d.widget_title || "LifeLedger";
                    root.customSlots = Array.isArray(d.slots) ? d.slots : [];
                } catch (e) {
                    root.online = false;
                    root.lastError = "Invalid JSON response";
                }
            } else {
                root.online = false;
                root.lastError = xhr.status ? ("HTTP " + xhr.status) : "Connection refused";
            }
        };
        xhr.ontimeout = function() {
            root.loading = false;
            root.online = false;
            root.lastError = "Timed out";
        };
        xhr.onerror = function() {
            root.loading = false;
            root.online = false;
            root.lastError = "Not running";
        };
        try {
            xhr.send();
        } catch (e) {
            root.loading = false;
            root.online = false;
            root.lastError = "Request error";
        }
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
        try {
            xhr.send(JSON.stringify({ id: remId, is_completed: true }));
        } catch (e) {}
    }

    Timer {
        id: pollTimer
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

    compactRepresentation: MouseArea {
        id: compactRoot
        acceptedButtons: Qt.LeftButton | Qt.MiddleButton
        hoverEnabled: true

        readonly property bool isVertical: Plasmoid.formFactor === PlasmaCore.Types.Vertical
        readonly property bool showText: (plasmoid.configuration.compactDisplay || "net_worth") !== "icon_only" && !isVertical

        Layout.minimumWidth: compactRow.implicitWidth + Kirigami.Units.smallSpacing * 2
        Layout.minimumHeight: isVertical ? Kirigami.Units.iconSizes.smallMedium : -1
        Layout.preferredWidth: Layout.minimumWidth
        Layout.preferredHeight: Layout.minimumHeight

        onClicked: function(mouse) {
            if (mouse.button === Qt.MiddleButton) {
                root.refreshSummary();
            } else {
                root.expanded = !root.expanded;
            }
        }

        RowLayout {
            id: compactRow
            anchors.centerIn: parent
            spacing: Kirigami.Units.smallSpacing

            Item {
                Layout.preferredWidth: Kirigami.Units.iconSizes.smallMedium
                Layout.preferredHeight: Kirigami.Units.iconSizes.smallMedium

                Kirigami.Icon {
                    anchors.fill: parent
                    source: "lifeledger"
                    fallback: "wallet-open"
                    opacity: root.online ? 1.0 : 0.6
                }

                Rectangle {
                    width: 7
                    height: 7
                    radius: 3.5
                    anchors.right: parent.right
                    anchors.bottom: parent.bottom
                    color: !root.online
                        ? Kirigami.Theme.neutralTextColor
                        : (root.dueCount > 0 ? Kirigami.Theme.negativeTextColor : Kirigami.Theme.positiveTextColor)
                    border.width: 1
                    border.color: Kirigami.Theme.backgroundColor
                }
            }

            PlasmaComponents3.Label {
                visible: compactRoot.showText
                text: root.compactLabelText()
                font.bold: true
                font.pointSize: Kirigami.Theme.smallFont.pointSize
                color: root.online ? Kirigami.Theme.textColor : Kirigami.Theme.disabledTextColor
            }
        }
    }

    fullRepresentation: Item {
        Layout.preferredWidth: Kirigami.Units.gridUnit * 22
        Layout.preferredHeight: Kirigami.Units.gridUnit * 26
        Layout.minimumWidth: Kirigami.Units.gridUnit * 16
        Layout.minimumHeight: Kirigami.Units.gridUnit * 16

        ColumnLayout {
            anchors.fill: parent
            anchors.margins: Kirigami.Units.smallSpacing * 2
            spacing: Kirigami.Units.smallSpacing * 1.5

            // Header bar
            RowLayout {
                Layout.fillWidth: true
                spacing: Kirigami.Units.smallSpacing

                Kirigami.Icon {
                    Layout.preferredWidth: Kirigami.Units.iconSizes.smallMedium
                    Layout.preferredHeight: Kirigami.Units.iconSizes.smallMedium
                    source: "lifeledger"
                    fallback: "wallet-open"
                }

                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 0

                    PlasmaComponents3.Label {
                        text: "LifeLedger" + (root.appVersion ? " v" + root.appVersion : "")
                        font.bold: true
                        elide: Text.ElideRight
                        Layout.fillWidth: true
                    }

                    RowLayout {
                        spacing: 4
                        Rectangle {
                            width: 7
                            height: 7
                            radius: 3.5
                            color: root.online ? Kirigami.Theme.positiveTextColor : Kirigami.Theme.neutralTextColor
                        }
                        PlasmaComponents3.Label {
                            text: root.online
                                ? ("Live" + (root.updatedAt ? " • " + root.updatedAt : ""))
                                : ("Offline (" + (root.lastError || "stopped") + ")")
                            font.pointSize: Kirigami.Theme.smallFont.pointSize
                            opacity: 0.72
                        }
                    }
                }

                PlasmaComponents3.ToolButton {
                    icon.name: root.privacyMask ? "view-hidden" : "view-visible"
                    onClicked: root.privacyMask = !root.privacyMask
                    PlasmaComponents3.ToolTip.text: root.privacyMask ? "Show balances" : "Hide balances"
                    PlasmaComponents3.ToolTip.visible: hovered
                }

                PlasmaComponents3.ToolButton {
                    icon.name: "view-refresh"
                    enabled: !root.loading
                    onClicked: root.refreshSummary()
                    PlasmaComponents3.ToolTip.text: "Refresh now"
                    PlasmaComponents3.ToolTip.visible: hovered
                }

                PlasmaComponents3.Button {
                    text: "Open"
                    icon.name: "window-new"
                    onClicked: Qt.openUrlExternally(root.apiBase)
                }
            }

            Kirigami.Separator { Layout.fillWidth: true }

            // Offline state card
            Rectangle {
                visible: !root.online
                Layout.fillWidth: true
                Layout.fillHeight: true
                radius: Kirigami.Units.smallSpacing * 1.5
                color: Qt.rgba(Kirigami.Theme.textColor.r, Kirigami.Theme.textColor.g, Kirigami.Theme.textColor.b, 0.06)
                border.color: Qt.rgba(Kirigami.Theme.textColor.r, Kirigami.Theme.textColor.g, Kirigami.Theme.textColor.b, 0.12)
                border.width: 1

                ColumnLayout {
                    anchors.centerIn: parent
                    width: parent.width - Kirigami.Units.gridUnit * 2
                    spacing: Kirigami.Units.smallSpacing * 1.5

                    Kirigami.Icon {
                        Layout.alignment: Qt.AlignHCenter
                        Layout.preferredWidth: Kirigami.Units.iconSizes.large
                        Layout.preferredHeight: Kirigami.Units.iconSizes.large
                        source: "network-disconnect"
                        opacity: 0.7
                    }
                    PlasmaComponents3.Label {
                        Layout.fillWidth: true
                        horizontalAlignment: Text.AlignHCenter
                        font.bold: true
                        text: "LifeLedger backend isn't running"
                    }
                    PlasmaComponents3.Label {
                        Layout.fillWidth: true
                        horizontalAlignment: Text.AlignHCenter
                        wrapMode: Text.WordWrap
                        font.pointSize: Kirigami.Theme.smallFont.pointSize
                        opacity: 0.75
                        text: "Enable 'Background Only' or 'Full App Window' autostart in LifeLedger Settings → Notifications so this widget stays live on login."
                    }
                    RowLayout {
                        Layout.alignment: Qt.AlignHCenter
                        spacing: Kirigami.Units.smallSpacing
                        PlasmaComponents3.Button {
                            text: "Retry"
                            icon.name: "view-refresh"
                            onClicked: root.refreshSummary()
                        }
                        PlasmaComponents3.Button {
                            text: "Open URL"
                            icon.name: "internet-web-browser"
                            onClicked: Qt.openUrlExternally(root.apiBase)
                        }
                    }
                }
            }

            // Online dashboard body
            PlasmaComponents3.ScrollView {
                visible: root.online
                Layout.fillWidth: true
                Layout.fillHeight: true
                clip: true

                ColumnLayout {
                    width: parent.width - Kirigami.Units.smallSpacing
                    spacing: Kirigami.Units.smallSpacing * 1.5

                    // Custom Configurable Slots Grid (Settings → Widgets)
                    GridLayout {
                        visible: root.customSlots.length > 0
                        Layout.fillWidth: true
                        columns: 2
                        rowSpacing: Kirigami.Units.smallSpacing
                        columnSpacing: Kirigami.Units.smallSpacing

                        Repeater {
                            model: root.customSlots
                            Rectangle {
                                required property var modelData
                                Layout.fillWidth: true
                                implicitHeight: csCol.implicitHeight + 12
                                radius: 8
                                color: Qt.rgba(Kirigami.Theme.textColor.r, Kirigami.Theme.textColor.g, Kirigami.Theme.textColor.b, 0.06)
                                border.width: 1
                                border.color: Qt.rgba(Kirigami.Theme.highlightColor.r, Kirigami.Theme.highlightColor.g, Kirigami.Theme.highlightColor.b, 0.18)

                                ColumnLayout {
                                    id: csCol
                                    anchors.fill: parent
                                    anchors.margins: 7
                                    spacing: 1
                                    PlasmaComponents3.Label {
                                        text: (modelData.label || modelData.short || "").toUpperCase()
                                        font.pointSize: Math.max(7, Kirigami.Theme.smallFont.pointSize - 1)
                                        opacity: 0.65
                                    }
                                    PlasmaComponents3.Label {
                                        Layout.fillWidth: true
                                        elide: Text.ElideRight
                                        text: (root.privacyMask && modelData.sensitive) ? "••••" : (modelData.value || "—")
                                        font.bold: true
                                        font.pointSize: Kirigami.Theme.defaultFont.pointSize
                                    }
                                }
                            }
                        }
                    }

                    // Fallback KPI Grid (when connected to an older backend)
                    GridLayout {
                        visible: root.customSlots.length === 0 && plasmoid.configuration.showNetWorth
                        Layout.fillWidth: true
                        columns: 2
                        rowSpacing: Kirigami.Units.smallSpacing
                        columnSpacing: Kirigami.Units.smallSpacing

                        Rectangle {
                            Layout.fillWidth: true
                            implicitHeight: nwCol.implicitHeight + 14
                            radius: 8
                            color: Qt.rgba(Kirigami.Theme.textColor.r, Kirigami.Theme.textColor.g, Kirigami.Theme.textColor.b, 0.06)
                            border.width: 1
                            border.color: Qt.rgba(Kirigami.Theme.highlightColor.r, Kirigami.Theme.highlightColor.g, Kirigami.Theme.highlightColor.b, 0.25)

                            ColumnLayout {
                                id: nwCol
                                anchors.fill: parent
                                anchors.margins: 7
                                spacing: 1
                                PlasmaComponents3.Label {
                                    text: "NET WORTH"
                                    font.pointSize: Math.max(7, Kirigami.Theme.smallFont.pointSize - 1)
                                    opacity: 0.65
                                }
                                PlasmaComponents3.Label {
                                    text: root.formatMoneyExact(root.netWorth)
                                    font.bold: true
                                    font.pointSize: Kirigami.Theme.defaultFont.pointSize + 1
                                }
                            }
                        }

                        Rectangle {
                            Layout.fillWidth: true
                            implicitHeight: liqCol.implicitHeight + 14
                            radius: 8
                            color: Qt.rgba(Kirigami.Theme.textColor.r, Kirigami.Theme.textColor.g, Kirigami.Theme.textColor.b, 0.06)

                            ColumnLayout {
                                id: liqCol
                                anchors.fill: parent
                                anchors.margins: 7
                                spacing: 1
                                PlasmaComponents3.Label {
                                    text: "LIQUID CASH"
                                    font.pointSize: Math.max(7, Kirigami.Theme.smallFont.pointSize - 1)
                                    opacity: 0.65
                                }
                                PlasmaComponents3.Label {
                                    text: root.formatMoneyExact(root.liquidCash)
                                    font.bold: true
                                    font.pointSize: Kirigami.Theme.defaultFont.pointSize + 1
                                    color: Kirigami.Theme.positiveTextColor
                                }
                            }
                        }

                        Rectangle {
                            Layout.fillWidth: true
                            implicitHeight: debtCol.implicitHeight + 14
                            radius: 8
                            color: Qt.rgba(Kirigami.Theme.textColor.r, Kirigami.Theme.textColor.g, Kirigami.Theme.textColor.b, 0.06)

                            ColumnLayout {
                                id: debtCol
                                anchors.fill: parent
                                anchors.margins: 7
                                spacing: 1
                                PlasmaComponents3.Label {
                                    text: "TOTAL DEBT"
                                    font.pointSize: Math.max(7, Kirigami.Theme.smallFont.pointSize - 1)
                                    opacity: 0.65
                                }
                                PlasmaComponents3.Label {
                                    text: root.formatMoneyExact(root.totalDebt)
                                    font.bold: true
                                    color: root.totalDebt > 0 ? Kirigami.Theme.negativeTextColor : Kirigami.Theme.textColor
                                }
                            }
                        }

                        Rectangle {
                            visible: plasmoid.configuration.showCheckin
                            Layout.fillWidth: true
                            implicitHeight: ciCol.implicitHeight + 14
                            radius: 8
                            color: Qt.rgba(Kirigami.Theme.textColor.r, Kirigami.Theme.textColor.g, Kirigami.Theme.textColor.b, 0.06)

                            ColumnLayout {
                                id: ciCol
                                anchors.fill: parent
                                anchors.margins: 7
                                spacing: 1
                                PlasmaComponents3.Label {
                                    text: "DAILY CHECK-IN"
                                    font.pointSize: Math.max(7, Kirigami.Theme.smallFont.pointSize - 1)
                                    opacity: 0.65
                                }
                                PlasmaComponents3.Label {
                                    text: root.checkinDone ? "✓ Complete" : "⏳ Pending"
                                    font.bold: true
                                    color: root.checkinDone ? Kirigami.Theme.positiveTextColor : Kirigami.Theme.neutralTextColor
                                }
                            }
                        }
                    }

                    // Today's Shifts
                    ColumnLayout {
                        visible: plasmoid.configuration.showShifts && root.todaysShifts.length > 0
                        Layout.fillWidth: true
                        spacing: 3

                        PlasmaComponents3.Label {
                            text: "⏰ Today's Shifts"
                            font.bold: true
                            font.pointSize: Kirigami.Theme.smallFont.pointSize
                            opacity: 0.85
                        }
                        Repeater {
                            model: root.todaysShifts
                            delegate: Rectangle {
                                Layout.fillWidth: true
                                implicitHeight: shRow.implicitHeight + 10
                                radius: 6
                                color: Qt.rgba(Kirigami.Theme.textColor.r, Kirigami.Theme.textColor.g, Kirigami.Theme.textColor.b, 0.05)
                                RowLayout {
                                    id: shRow
                                    anchors.fill: parent
                                    anchors.margins: 5
                                    PlasmaComponents3.Label {
                                        text: modelData.job_name || "Shift"
                                        font.bold: true
                                        Layout.fillWidth: true
                                        elide: Text.ElideRight
                                    }
                                    PlasmaComponents3.Label {
                                        text: (modelData.start_time || "") + (modelData.end_time ? "–" + modelData.end_time : "")
                                        font.pointSize: Kirigami.Theme.smallFont.pointSize
                                        opacity: 0.78
                                    }
                                }
                            }
                        }
                    }

                    // Medications Due Today
                    ColumnLayout {
                        visible: plasmoid.configuration.showMeds && root.medsDue.length > 0
                        Layout.fillWidth: true
                        spacing: 3

                        PlasmaComponents3.Label {
                            text: "💊 Medications Due (" + root.medsDue.length + ")"
                            font.bold: true
                            font.pointSize: Kirigami.Theme.smallFont.pointSize
                            opacity: 0.85
                        }
                        Repeater {
                            model: root.medsDue
                            delegate: Rectangle {
                                Layout.fillWidth: true
                                implicitHeight: medRow.implicitHeight + 10
                                radius: 6
                                color: Qt.rgba(Kirigami.Theme.textColor.r, Kirigami.Theme.textColor.g, Kirigami.Theme.textColor.b, 0.05)
                                RowLayout {
                                    id: medRow
                                    anchors.fill: parent
                                    anchors.margins: 5
                                    PlasmaComponents3.Label {
                                        text: (modelData.name || "Medication") + (modelData.dose ? " · " + modelData.dose : "")
                                        Layout.fillWidth: true
                                        elide: Text.ElideRight
                                    }
                                    PlasmaComponents3.Label {
                                        text: modelData.time || ""
                                        font.pointSize: Kirigami.Theme.smallFont.pointSize
                                        opacity: 0.72
                                    }
                                }
                            }
                        }
                    }

                    // Upcoming Bills
                    ColumnLayout {
                        visible: plasmoid.configuration.showBills
                        Layout.fillWidth: true
                        spacing: 3

                        RowLayout {
                            Layout.fillWidth: true
                            PlasmaComponents3.Label {
                                text: "↻ Upcoming Bills (7d)"
                                font.bold: true
                                font.pointSize: Kirigami.Theme.smallFont.pointSize
                                opacity: 0.85
                                Layout.fillWidth: true
                            }
                            PlasmaComponents3.Label {
                                visible: root.upcomingBills.length > 0
                                text: root.formatMoneyExact(root.billsWeekTotal)
                                font.pointSize: Kirigami.Theme.smallFont.pointSize
                                opacity: 0.75
                            }
                        }
                        PlasmaComponents3.Label {
                            visible: root.upcomingBills.length === 0
                            text: "No bills due in the next 7 days."
                            font.pointSize: Kirigami.Theme.smallFont.pointSize
                            opacity: 0.6
                        }
                        Repeater {
                            model: root.upcomingBills
                            delegate: Rectangle {
                                Layout.fillWidth: true
                                implicitHeight: billRow.implicitHeight + 10
                                radius: 6
                                color: modelData.overdue
                                    ? Qt.rgba(Kirigami.Theme.negativeTextColor.r, Kirigami.Theme.negativeTextColor.g, Kirigami.Theme.negativeTextColor.b, 0.14)
                                    : Qt.rgba(Kirigami.Theme.textColor.r, Kirigami.Theme.textColor.g, Kirigami.Theme.textColor.b, 0.05)
                                RowLayout {
                                    id: billRow
                                    anchors.fill: parent
                                    anchors.margins: 5
                                    ColumnLayout {
                                        Layout.fillWidth: true
                                        spacing: 0
                                        PlasmaComponents3.Label {
                                            text: modelData.name || "Bill"
                                            elide: Text.ElideRight
                                            Layout.fillWidth: true
                                        }
                                        PlasmaComponents3.Label {
                                            text: (modelData.due_date || "") + (modelData.overdue ? " · Overdue" : (modelData.auto_deduct ? " · Auto-pay" : ""))
                                            font.pointSize: Math.max(7, Kirigami.Theme.smallFont.pointSize - 1)
                                            color: modelData.overdue ? Kirigami.Theme.negativeTextColor : Kirigami.Theme.textColor
                                            opacity: modelData.overdue ? 1.0 : 0.65
                                        }
                                    }
                                    PlasmaComponents3.Label {
                                        text: root.formatMoneyExact(modelData.amount)
                                        font.bold: true
                                    }
                                }
                            }
                        }
                    }

                    // Interactive Reminders & Tasks
                    ColumnLayout {
                        visible: plasmoid.configuration.showTasks
                        Layout.fillWidth: true
                        spacing: 3

                        PlasmaComponents3.Label {
                            text: "☑ Reminders & Tasks" + (root.remindersDue.length ? " (" + root.remindersDue.length + ")" : "")
                            font.bold: true
                            font.pointSize: Kirigami.Theme.smallFont.pointSize
                            opacity: 0.85
                        }
                        PlasmaComponents3.Label {
                            visible: root.remindersDue.length === 0
                            text: "All caught up!"
                            font.pointSize: Kirigami.Theme.smallFont.pointSize
                            opacity: 0.6
                        }
                        Repeater {
                            model: root.remindersDue
                            delegate: Rectangle {
                                Layout.fillWidth: true
                                implicitHeight: remRow.implicitHeight + 8
                                radius: 6
                                color: modelData.overdue
                                    ? Qt.rgba(Kirigami.Theme.negativeTextColor.r, Kirigami.Theme.negativeTextColor.g, Kirigami.Theme.negativeTextColor.b, 0.12)
                                    : Qt.rgba(Kirigami.Theme.textColor.r, Kirigami.Theme.textColor.g, Kirigami.Theme.textColor.b, 0.05)
                                RowLayout {
                                    id: remRow
                                    anchors.fill: parent
                                    anchors.margins: 4
                                    spacing: 6

                                    PlasmaComponents3.ToolButton {
                                        icon.name: "checkmark"
                                        Layout.preferredWidth: Kirigami.Units.iconSizes.smallMedium + 4
                                        Layout.preferredHeight: Kirigami.Units.iconSizes.smallMedium + 4
                                        onClicked: root.toggleReminderDone(modelData.id)
                                        PlasmaComponents3.ToolTip.text: "Mark complete"
                                        PlasmaComponents3.ToolTip.visible: hovered
                                    }

                                    ColumnLayout {
                                        Layout.fillWidth: true
                                        spacing: 0
                                        PlasmaComponents3.Label {
                                            text: (modelData.is_flagged ? "🚩 " : "") + (modelData.title || "")
                                            elide: Text.ElideRight
                                            Layout.fillWidth: true
                                        }
                                        PlasmaComponents3.Label {
                                            visible: !!(modelData.due_date || modelData.due_time)
                                            text: (modelData.due_date || "") + (modelData.due_time ? " " + modelData.due_time : "") + (modelData.overdue ? " · Overdue" : "")
                                            font.pointSize: Math.max(7, Kirigami.Theme.smallFont.pointSize - 1)
                                            color: modelData.overdue ? Kirigami.Theme.negativeTextColor : Kirigami.Theme.textColor
                                            opacity: modelData.overdue ? 1.0 : 0.65
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
            }

            Kirigami.Separator { visible: root.online; Layout.fillWidth: true }

            // Compact footer
            RowLayout {
                visible: root.online
                Layout.fillWidth: true
                PlasmaComponents3.Label {
                    text: "This mo: +" + root.formatMoney(root.monthlyIncome) + " / -" + root.formatMoney(root.monthlyExpenses)
                    font.pointSize: Kirigami.Theme.smallFont.pointSize
                    opacity: 0.72
                    Layout.fillWidth: true
                    elide: Text.ElideRight
                }
                PlasmaComponents3.Label {
                    visible: root.assignmentsDueWeek > 0
                    text: "🎓 " + root.assignmentsDueWeek
                    font.pointSize: Kirigami.Theme.smallFont.pointSize
                    opacity: 0.8
                }
            }
        }
    }
}
