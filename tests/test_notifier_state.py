"""Desktop "already notified today" state is device-local and must survive a sync pull.

Regression: the dedupe map lived in the synced `settings` table, so pulling a snapshot from the phone (which
carried an older/empty copy) rolled it back and every reminder for the day fired again.

Run:  cd finance_manager && python3 -m unittest discover -s tests -v

Uses a throwaway data dir (never ./data). stdlib only; no real OS notifications are sent.
"""
from __future__ import annotations

import datetime as dt
import json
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
from backend import notifier  # noqa: E402

db.init_db(False)

NOON = dt.datetime(2026, 12, 29, 12, 0, 0)
TODAY = NOON.date().isoformat()


class NotifierStateTests(unittest.TestCase):
    def setUp(self) -> None:
        with db.get_conn() as conn:
            conn.execute("DELETE FROM reminders")
            conn.execute("INSERT INTO reminders (title, due_date) VALUES ('Pay the test bill', ?)", (TODAY,))
            conn.commit()
        db.update_settings({"notif_sent_keys": "{}", "focus_level": "3", "notif_enabled": "true", "notif_reminder_devices": "all"})
        p = notifier._state_path()
        if p.exists():
            p.unlink()
        self.sent: list[str] = []

        def _fake(title, body, urgency="normal"):
            self.sent.append(title)
            return {"ok": True, "method": "test", "title": title, "body": body, "error": ""}

        patcher = mock.patch.object(notifier, "send_desktop_notification", side_effect=_fake)
        patcher.start()
        self.addCleanup(patcher.stop)

    def _check(self, hours: int = 0):
        return notifier.check_and_send_notifications(force=False, now=NOON + dt.timedelta(hours=hours))

    def test_second_check_does_not_resend(self) -> None:
        self.assertGreaterEqual(self._check()["sent"], 1)
        before = len(self.sent)
        self._check(1)
        self.assertEqual(len(self.sent), before)

    def test_state_is_not_written_to_the_synced_settings_table(self) -> None:
        self._check()
        self.assertEqual(db.get_settings().get("notif_sent_keys"), "{}")
        self.assertTrue(notifier._state_path().is_file())

    def test_sync_pull_with_older_settings_does_not_refire(self) -> None:
        self._check()
        before = len(self.sent)
        snap = db.export_full_backup()
        for row in snap["tables"]["settings"]:
            if row.get("key") == "notif_sent_keys":
                row["value"] = "{}"  # what an older phone/desktop snapshot carries
        db.restore_full_backup(snap)
        self._check(1)
        self.assertEqual(len(self.sent), before)

    def test_legacy_synced_setting_is_migrated_once(self) -> None:
        # An upgrade from the old behaviour: state exists only in the settings table, no file yet.
        self._check()
        first = len(self.sent)
        notifier._state_path().unlink()
        legacy = {TODAY: {k: "2026-12-29T09:00:00" for k in ("rem-%d" % i for i in range(1, 50))}}
        db.update_settings({"notif_sent_keys": json.dumps(legacy)})
        self._check(1)
        self.assertEqual(len(self.sent), first)  # the reminder id is in the legacy map, so it stays quiet

    def test_clear_sent_keys_allows_a_fresh_check(self) -> None:
        self._check()
        before = len(self.sent)
        notifier.clear_sent_keys()
        self._check(1)
        self.assertGreater(len(self.sent), before)

    def test_new_day_starts_clean(self) -> None:
        self._check()
        before = len(self.sent)
        tomorrow = NOON + dt.timedelta(days=1)
        with db.get_conn() as conn:
            conn.execute("UPDATE reminders SET due_date = ?", (tomorrow.date().isoformat(),))
            conn.commit()
        notifier.check_and_send_notifications(force=False, now=tomorrow)
        self.assertGreater(len(self.sent), before)

    def test_read_only_data_dir_does_not_crash(self) -> None:
        with mock.patch.object(Path, "write_text", side_effect=OSError("read-only")):
            notifier._save_sent_times(TODAY, {"rem-1": "x"})  # must swallow the error


if __name__ == "__main__":
    unittest.main()


class CheckNowAndDeviceTests(unittest.TestCase):
    setUp = NotifierStateTests.setUp
    """'Check now' and the 'remind me on' choice. Inherits the fixture (one due reminder, fake OS sender)."""

    def test_check_now_does_not_repeat_what_was_just_shown(self) -> None:
        first = notifier.check_and_send_notifications(force=True, now=NOON)
        self.assertGreaterEqual(first["sent"], 1)  # the due reminder (and the forced check-in)
        n = len(self.sent)
        again = notifier.check_and_send_notifications(force=True, now=NOON + dt.timedelta(minutes=1))
        self.assertEqual(again["sent"], 0)
        self.assertEqual(again["skipped_cooldown"], first["sent"])
        self.assertIn("already shown", again["message"])
        self.assertEqual(len(self.sent), n)

    def test_check_now_still_works_in_quiet_hours(self) -> None:
        night = dt.datetime(2026, 12, 29, 23, 30)
        self.assertEqual(notifier.check_and_send_notifications(force=False, now=night)["reason"], "quiet_hours")
        self.assertGreaterEqual(notifier.check_and_send_notifications(force=True, now=night)["sent"], 1)

    def test_failed_send_is_not_marked_as_sent(self) -> None:
        with mock.patch.object(notifier, "send_desktop_notification", return_value={"ok": False, "error": "no daemon"}):
            res = notifier.check_and_send_notifications(force=True, now=NOON)
        self.assertEqual(res["sent"], 0)
        self.assertGreaterEqual(res["failed"], 1)
        self.assertIn("Could not show", res["message"])
        # nothing was marked as sent, so the next check retries (and now it works)
        self.assertGreaterEqual(notifier.check_and_send_notifications(force=True, now=NOON + dt.timedelta(minutes=1))["sent"], 1)

    def test_phone_first_keeps_the_computer_quiet_for_phone_covered_reminders(self) -> None:
        db.update_settings({"notif_reminder_devices": "phone"})
        res = notifier.check_and_send_notifications(force=True, now=NOON)
        self.assertEqual(res["sent"], 0)
        self.assertGreaterEqual(res["skipped_device"], 1)
        self.assertEqual(self.sent, [])
        db.update_settings({"notif_reminder_devices": "all"})
        self.assertGreaterEqual(notifier.check_and_send_notifications(force=True, now=NOON)["sent"], 1)

    def test_desktop_only_and_unknown_values_behave_like_all_on_this_side(self) -> None:
        for v in ("desktop", "all", "banana", ""):
            db.update_settings({"notif_reminder_devices": v})
            notifier.clear_sent_keys()
            self.sent.clear()
            self.assertGreaterEqual(notifier.check_and_send_notifications(force=True, now=NOON)["sent"], 1, v)

    def test_default_is_all(self) -> None:
        self.assertEqual(db.DEFAULT_SETTINGS.get("notif_reminder_devices"), "all")
        self.assertEqual(db.DEFAULT_SETTINGS.get("feature_server_alerts_enabled"), "false")
