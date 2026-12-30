"""Spark year-end (Dec 31) odometer reminder: narrow window, and silent once done / logged / dismissed.

Regression: the pop-up used to fire every day Dec 28 - Jan 7 (days_until goes negative in January so
`<= 3` stayed true), repeated every 90 minutes at high focus levels, ignored a logged odometer reading,
and a sample-data reminder dated "today" kept firing forever.

Run:  cd finance_manager && python3 -m unittest discover -s tests -v

Uses a throwaway data dir (never ./data). stdlib only.
"""
from __future__ import annotations

import datetime as dt
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

_TMP = tempfile.TemporaryDirectory()
os.environ["LIFELEDGER_DATA_DIR"] = _TMP.name  # must be set before backend.db is imported
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend import db  # noqa: E402
from backend.analytics import _spark_odo_reminder  # noqa: E402
from backend import notifier  # noqa: E402

db.init_db(False)

D = dt.date


def _noon(d: dt.date) -> dt.datetime:
    return dt.datetime(d.year, d.month, d.day, 12, 0, 0)


class RuleTests(unittest.TestCase):
    """Pure date rule: `_spark_odo_reminder(settings, today)`."""

    def check(self, today: dt.date, *, shown: bool, notify: bool, year: int, settings: dict | None = None):
        r = _spark_odo_reminder(settings or {}, today)
        self.assertEqual(r["is_active_window"], shown, f"{today} shown")
        self.assertEqual(r["should_notify"], notify, f"{today} notify")
        self.assertEqual(r["year"], year, f"{today} year")
        return r

    def test_far_from_year_end_is_hidden_and_silent(self) -> None:
        for d in (D(2026, 6, 15), D(2026, 12, 1), D(2026, 12, 23), D(2027, 3, 1)):
            self.check(d, shown=False, notify=False, year=d.year)

    def test_before_dec_31(self) -> None:
        self.check(D(2026, 12, 24), shown=True, notify=False, year=2026)  # card appears, no pop-up
        self.check(D(2026, 12, 29), shown=True, notify=False, year=2026)  # the day this bug was reported
        r = self.check(D(2026, 12, 30), shown=True, notify=True, year=2026)
        self.assertEqual(r["days_until"], 1)

    def test_on_dec_31(self) -> None:
        r = self.check(D(2026, 12, 31), shown=True, notify=True, year=2026)
        self.assertEqual(r["days_until"], 0)
        self.assertEqual(r["due_date"], "2026-12-31")

    def test_after_dec_31_counts_for_the_year_just_ended(self) -> None:
        r = self.check(D(2027, 1, 1), shown=True, notify=True, year=2026)
        self.assertEqual(r["days_until"], -1)
        self.check(D(2027, 1, 2), shown=True, notify=True, year=2026)
        # Jan 3-7: still visible as overdue, but no more pop-ups
        for day in (3, 5, 7):
            self.check(D(2027, 1, day), shown=True, notify=False, year=2026)
        # Jan 8 on: gone, and the target year rolls to the new year
        self.check(D(2027, 1, 8), shown=False, notify=False, year=2027)

    def test_done_silences_until_next_year(self) -> None:
        s = {"spark_odo_reminder_done_year": "2026"}
        for d in (D(2026, 12, 30), D(2026, 12, 31), D(2027, 1, 1), D(2027, 1, 2)):
            r = _spark_odo_reminder(s, d)
            self.assertTrue(r["is_done"], d)
            self.assertFalse(r["should_notify"], d)
        # Next December it re-arms
        self.assertTrue(_spark_odo_reminder(s, D(2027, 12, 31))["should_notify"])

    def test_dismissed_silences_but_is_not_done(self) -> None:
        s = {"spark_odo_reminder_dismissed_year": "2026"}
        for d in (D(2026, 12, 30), D(2026, 12, 31), D(2027, 1, 1), D(2027, 1, 2)):
            r = _spark_odo_reminder(s, d)
            self.assertTrue(r["is_dismissed"], d)
            self.assertFalse(r["is_done"], d)  # tax checklist must not auto-tick on a dismiss
            self.assertFalse(r["should_notify"], d)
        self.assertTrue(_spark_odo_reminder(s, D(2027, 12, 31))["should_notify"])

    def test_old_flags_do_not_silence_a_new_year(self) -> None:
        s = {"spark_odo_reminder_done_year": "2025", "spark_odo_reminder_dismissed_year": "2025"}
        self.assertTrue(_spark_odo_reminder(s, D(2026, 12, 31))["should_notify"])
        # In early January the prior year's flag is what counts
        s = {"spark_odo_reminder_done_year": "2026"}
        self.assertFalse(_spark_odo_reminder(s, D(2027, 1, 1))["should_notify"])


class LoggedOdometerTests(unittest.TestCase):
    """A real odometer reading around Dec 31 counts as done."""

    @classmethod
    def setUpClass(cls) -> None:
        with db.get_conn() as conn:
            cls.vid = conn.execute("INSERT INTO vehicles (name, year, make, model) VALUES ('Test Car', 2020, 'Honda', 'Civic')").lastrowid
            conn.commit()

    def setUp(self) -> None:
        with db.get_conn() as conn:
            conn.execute("DELETE FROM vehicle_odometer_logs")
            conn.commit()

    def _log(self, date: str, demo: int = 0) -> None:
        with db.get_conn() as conn:
            conn.execute("INSERT INTO vehicle_odometer_logs (vehicle_id, date, odometer, is_demo) VALUES (?, ?, 50000, ?)", (self.vid, date, demo))
            conn.commit()

    def rem(self, today: dt.date) -> dict:
        with db.get_conn() as conn:
            return _spark_odo_reminder({}, today, conn)

    def test_no_log_still_fires(self) -> None:
        r = self.rem(D(2026, 12, 31))
        self.assertFalse(r["is_logged"])
        self.assertTrue(r["should_notify"])

    def test_log_on_dec_31_silences(self) -> None:
        self._log("2026-12-31")
        for d in (D(2026, 12, 31), D(2027, 1, 1), D(2027, 1, 2)):
            r = self.rem(d)
            self.assertTrue(r["is_logged"], d)
            self.assertTrue(r["is_done"], d)
            self.assertFalse(r["should_notify"], d)

    def test_log_in_the_window_edges_counts(self) -> None:
        self._log("2027-01-02")
        self.assertTrue(self.rem(D(2026, 12, 30))["is_logged"])

    def test_log_outside_window_or_demo_does_not_count(self) -> None:
        self._log("2026-12-15")
        self._log("2027-01-03")
        self._log("2026-12-31", demo=1)
        r = self.rem(D(2026, 12, 31))
        self.assertFalse(r["is_logged"])
        self.assertTrue(r["should_notify"])

    def test_last_years_log_does_not_silence_this_year(self) -> None:
        self._log("2025-12-31")
        self.assertTrue(self.rem(D(2026, 12, 31))["should_notify"])


class NotifierTests(unittest.TestCase):
    """End to end through check_and_send_notifications."""

    def setUp(self) -> None:
        with db.get_conn() as conn:
            conn.execute("DELETE FROM vehicle_odometer_logs")
            conn.execute("DELETE FROM reminders")
            conn.commit()
        db.update_settings({
            "notif_enabled": "true", "notif_spark_odo": "true", "notif_reminders": "true",
            "spark_odo_reminder_done_year": "", "spark_odo_reminder_dismissed_year": "",
            "notif_sent_keys": "{}", "focus_level": "3",
        })

    def run_at(self, when: dt.datetime) -> list[str]:
        """Run the notifier at `when`; return the titles that were sent."""
        sent: list[str] = []

        def fake(title, body, urgency="normal"):
            sent.append(title)
            return {"ok": True, "method": "test", "title": title, "body": body, "error": ""}

        with mock.patch.object(notifier, "send_desktop_notification", side_effect=fake):
            notifier.check_and_send_notifications(now=when)
        return [t for t in sent if "Odometer" in t]

    def test_silent_before_window(self) -> None:
        self.assertEqual(self.run_at(_noon(D(2026, 12, 29))), [])  # the reported "every day" case
        self.assertEqual(self.run_at(_noon(D(2026, 6, 1))), [])

    def test_fires_on_and_around_dec_31_then_stops(self) -> None:
        for d in (D(2026, 12, 30), D(2026, 12, 31), D(2027, 1, 1), D(2027, 1, 2)):
            self.assertEqual(len(self.run_at(_noon(d))), 1, d)
        for d in (D(2027, 1, 3), D(2027, 1, 5), D(2027, 1, 7), D(2027, 1, 20)):
            self.assertEqual(self.run_at(_noon(d)), [], d)

    def test_once_per_day_even_at_high_focus(self) -> None:
        db.update_settings({"focus_level": "5"})
        d = D(2026, 12, 31)
        self.assertEqual(len(self.run_at(dt.datetime(d.year, d.month, d.day, 9, 0))), 1)
        self.assertEqual(self.run_at(dt.datetime(d.year, d.month, d.day, 11, 0)), [])
        self.assertEqual(self.run_at(dt.datetime(d.year, d.month, d.day, 15, 0)), [])

    def test_marked_done_stops_it(self) -> None:
        db.update_settings({"spark_odo_reminder_done_year": "2026"})
        for d in (D(2026, 12, 31), D(2027, 1, 1)):
            self.assertEqual(self.run_at(_noon(d)), [], d)

    def test_dismissed_stops_it(self) -> None:
        db.update_settings({"spark_odo_reminder_dismissed_year": "2026"})
        for d in (D(2026, 12, 31), D(2027, 1, 1)):
            self.assertEqual(self.run_at(_noon(d)), [], d)

    def test_logged_odometer_stops_it(self) -> None:
        with db.get_conn() as conn:
            vid = conn.execute("INSERT INTO vehicles (name, year, make, model) VALUES ('Notifier Car', 2020, 'Honda', 'Civic')").lastrowid
            conn.execute("INSERT INTO vehicle_odometer_logs (vehicle_id, date, odometer) VALUES (?, '2026-12-31', 51000)", (vid,))
            conn.commit()
        self.assertEqual(self.run_at(_noon(D(2026, 12, 31))), [])

    def test_toggle_off_stops_it(self) -> None:
        db.update_settings({"notif_spark_odo": "false"})
        self.assertEqual(self.run_at(_noon(D(2026, 12, 31))), [])

    def test_demo_reminders_never_pop_up_but_real_ones_do(self) -> None:
        with db.get_conn() as conn:
            conn.execute("INSERT INTO reminders (title, due_date, is_demo) VALUES ('Demo overdue', '2026-12-01', 1)")
            conn.commit()
        sent: list[str] = []

        def fake(title, body, urgency="normal"):
            sent.append(title)
            return {"ok": True, "method": "test", "title": title, "body": body, "error": ""}

        with mock.patch.object(notifier, "send_desktop_notification", side_effect=fake):
            notifier.check_and_send_notifications(now=_noon(D(2026, 12, 15)))
        self.assertNotIn("Demo overdue", sent)

        with db.get_conn() as conn:
            conn.execute("INSERT INTO reminders (title, due_date, is_demo) VALUES ('Real overdue', '2026-12-01', 0)")
            conn.commit()
        sent.clear()
        db.update_settings({"notif_sent_keys": "{}"})
        with mock.patch.object(notifier, "send_desktop_notification", side_effect=fake):
            notifier.check_and_send_notifications(now=_noon(D(2026, 12, 15)))
        self.assertIn("Real overdue", sent)


if __name__ == "__main__":
    unittest.main()
