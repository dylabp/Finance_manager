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
        db.update_settings({"notif_sent_keys": "{}", "focus_level": "3", "notif_enabled": "true"})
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
