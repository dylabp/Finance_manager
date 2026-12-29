import QtQuick
import QtQuick.Layouts
import org.kde.plasma.components as PlasmaComponents3
import org.kde.kirigami as Kirigami
import org.kde.kcmutils as KCM

KCM.SimpleKCM {
    property alias cfg_showBalances: chkBalances.checked
    property alias cfg_showNetWorth: chkNetWorth.checked
    property alias cfg_showCheckin: chkCheckin.checked
    property alias cfg_showShifts: chkShifts.checked
    property alias cfg_showMeds: chkMeds.checked
    property alias cfg_showBills: chkBills.checked
    property alias cfg_showTasks: chkTasks.checked

    Kirigami.FormLayout {
        PlasmaComponents3.CheckBox {
            id: chkBalances
            Kirigami.FormData.label: "Privacy:"
            text: "Show dollar balances by default (uncheck to mask as ••••)"
        }
        PlasmaComponents3.CheckBox {
            id: chkNetWorth
            Kirigami.FormData.label: "Sections:"
            text: "Net worth, liquid cash & debt cards"
        }
        PlasmaComponents3.CheckBox {
            id: chkCheckin
            text: "Daily check-in status badge"
        }
        PlasmaComponents3.CheckBox {
            id: chkShifts
            text: "Today's work shifts"
        }
        PlasmaComponents3.CheckBox {
            id: chkMeds
            text: "Medications due today"
        }
        PlasmaComponents3.CheckBox {
            id: chkBills
            text: "Upcoming bills (next 7 days)"
        }
        PlasmaComponents3.CheckBox {
            id: chkTasks
            text: "Interactive reminders & tasks checklist"
        }
    }
}
