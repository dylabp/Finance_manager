import QtQuick
import QtQuick.Layouts
import org.kde.plasma.components as PlasmaComponents3
import org.kde.kirigami as Kirigami
import org.kde.kcmutils as KCM

KCM.SimpleKCM {
    property alias cfg_serverUrl: urlField.text
    property alias cfg_refreshIntervalSec: refreshSpin.value
    property alias cfg_showBalances: chkBalances.checked
    property alias cfg_showBills: chkBills.checked
    property alias cfg_showMeds: chkMeds.checked

    Kirigami.FormLayout {
        PlasmaComponents3.TextField { id: urlField; Kirigami.FormData.label: "LifeLedger URL:"; Layout.fillWidth: true }
        PlasmaComponents3.SpinBox { id: refreshSpin; Kirigami.FormData.label: "Refresh (sec):"; from: 10; to: 3600; stepSize: 10 }
        PlasmaComponents3.CheckBox { id: chkBalances; Kirigami.FormData.label: "Privacy:"; text: "Show bill amounts (uncheck for ••••)" }
        PlasmaComponents3.CheckBox { id: chkBills; Kirigami.FormData.label: "Sections:"; text: "Upcoming bills (7 days)" }
        PlasmaComponents3.CheckBox { id: chkMeds; text: "Medications due today" }
    }
}
