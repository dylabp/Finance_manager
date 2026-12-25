import QtQuick
import QtQuick.Layouts
import org.kde.plasma.components as PlasmaComponents3
import org.kde.kirigami as Kirigami
import org.kde.kcmutils as KCM

KCM.SimpleKCM {
    property alias cfg_serverUrl: urlField.text
    property alias cfg_refreshIntervalSec: refreshSpin.value
    property alias cfg_showBalances: chkBalances.checked
    property alias cfg_showNetWorth: chkNw.checked
    property alias cfg_showCash: chkCash.checked
    property alias cfg_showDebt: chkDebt.checked
    property alias cfg_showCashflow: chkFlow.checked
    property alias cfg_showBills: chkBills.checked
    property alias cfg_showMeds: chkMeds.checked
    property alias cfg_showTasks: chkTasks.checked
    property alias cfg_showShift: chkShift.checked
    property alias cfg_showCheckin: chkCheckin.checked
    property alias cfg_showOpenBtn: chkOpen.checked

    Kirigami.FormLayout {
        PlasmaComponents3.TextField {
            id: urlField
            Kirigami.FormData.label: "LifeLedger URL:"
            placeholderText: "http://127.0.0.1:8742"
            Layout.fillWidth: true
        }
        PlasmaComponents3.SpinBox {
            id: refreshSpin
            Kirigami.FormData.label: "Refresh (sec):"
            from: 10
            to: 3600
            stepSize: 10
        }
        PlasmaComponents3.CheckBox {
            id: chkBalances
            Kirigami.FormData.label: "Privacy:"
            text: "Show dollar balances by default (uncheck for ••••)"
        }
        PlasmaComponents3.CheckBox {
            id: chkNw
            Kirigami.FormData.label: "Bar segments:"
            text: "Net Worth"
        }
        PlasmaComponents3.CheckBox { id: chkCash; text: "Liquid Cash" }
        PlasmaComponents3.CheckBox { id: chkDebt; text: "Total Debt" }
        PlasmaComponents3.CheckBox { id: chkFlow; text: "Monthly Cashflow (+In / -Out)" }
        PlasmaComponents3.CheckBox { id: chkBills; text: "Upcoming Bills (7d)" }
        PlasmaComponents3.CheckBox { id: chkMeds; text: "Medications Due" }
        PlasmaComponents3.CheckBox { id: chkTasks; text: "Reminders & Tasks Due" }
        PlasmaComponents3.CheckBox { id: chkShift; text: "Today's Shift" }
        PlasmaComponents3.CheckBox { id: chkCheckin; text: "Daily Check-In Badge" }
        PlasmaComponents3.CheckBox { id: chkOpen; text: "Open App Button" }
    }
}
