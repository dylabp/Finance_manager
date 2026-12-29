import QtQuick
import QtQuick.Layouts
import org.kde.plasma.components as PlasmaComponents3
import org.kde.kirigami as Kirigami
import org.kde.kcmutils as KCM

KCM.SimpleKCM {
    id: generalPage

    property alias cfg_serverUrl: urlField.text
    property alias cfg_refreshIntervalSec: refreshSpin.value
    property string cfg_compactDisplay: "net_worth"

    readonly property var compactModes: [
        { key: "net_worth", label: "Icon + Net Worth" },
        { key: "liquid", label: "Icon + Liquid Cash" },
        { key: "due_count", label: "Icon + Due Count" },
        { key: "icon_only", label: "Icon Only" }
    ]

    Kirigami.FormLayout {
        PlasmaComponents3.TextField {
            id: urlField
            Kirigami.FormData.label: "LifeLedger URL:"
            placeholderText: "http://127.0.0.1:8742"
            Layout.fillWidth: true
        }

        PlasmaComponents3.SpinBox {
            id: refreshSpin
            Kirigami.FormData.label: "Refresh interval (sec):"
            from: 10
            to: 3600
            stepSize: 10
        }

        PlasmaComponents3.ComboBox {
            id: compactCombo
            Kirigami.FormData.label: "Panel display:"
            textRole: "label"
            model: generalPage.compactModes
            currentIndex: {
                for (var i = 0; i < generalPage.compactModes.length; i++) {
                    if (generalPage.compactModes[i].key === generalPage.cfg_compactDisplay) return i;
                }
                return 0;
            }
            onActivated: {
                generalPage.cfg_compactDisplay = generalPage.compactModes[currentIndex].key;
            }
        }

        PlasmaComponents3.Label {
            Layout.fillWidth: true
            wrapMode: Text.WordWrap
            font.pointSize: Kirigami.Theme.smallFont.pointSize
            opacity: 0.72
            text: "Tip: Middle-click the panel icon to refresh immediately. Enable 'Background Only' or 'Full App Window' autostart in LifeLedger Settings → Notifications so the widget stays live on login."
        }
    }
}
