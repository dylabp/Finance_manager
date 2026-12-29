import QtQuick
import QtQuick.Layouts
import org.kde.plasma.components as PlasmaComponents3
import org.kde.kirigami as Kirigami
import org.kde.kcmutils as KCM

KCM.SimpleKCM {
    property alias cfg_serverUrl: urlField.text
    property alias cfg_refreshIntervalSec: refreshSpin.value
    property alias cfg_showShifts: chkShifts.checked
    property alias cfg_showCheckin: chkCheckin.checked

    Kirigami.FormLayout {
        PlasmaComponents3.TextField { id: urlField; Kirigami.FormData.label: "LifeLedger URL:"; Layout.fillWidth: true }
        PlasmaComponents3.SpinBox { id: refreshSpin; Kirigami.FormData.label: "Refresh (sec):"; from: 10; to: 3600; stepSize: 10 }
        PlasmaComponents3.CheckBox { id: chkShifts; Kirigami.FormData.label: "Sections:"; text: "Today's work shifts" }
        PlasmaComponents3.CheckBox { id: chkCheckin; text: "Daily check-in badge" }
    }
}
