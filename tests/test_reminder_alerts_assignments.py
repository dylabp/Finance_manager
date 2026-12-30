"""Reminders: per-reminder alert times (Python rule == JS rule) and School assignments inside Reminders.

- reminder_alert_at (backend/notifier.py) must give the same moment as LL_QUICKADD.alertAt (static/quick_add.js).
- parseReminder reads date, time, !priority and #tags from one line.
- Finished assignments (done / completed / submitted / graded) never show in Reminders; open ones show exactly once,
  and the toggle School uses is the same one Reminders calls.

Run:  cd finance_manager && python3 -m unittest discover -s tests -v
Uses a throwaway data dir (never ./data). stdlib only; node is optional (JS checks skip without it). Made-up fixtures.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

_TMP = tempfile.TemporaryDirectory()
os.environ["LIFELEDGER_DATA_DIR"] = _TMP.name  # must be set before backend.db is imported
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend import db  # noqa: E402
from backend.analytics import compute_reminders  # noqa: E402
from backend.notifier import reminder_alert_at  # noqa: E402

NODE = shutil.which("node")
JS = str(Path(__file__).resolve().parent.parent / "static" / "quick_add.js")
RUNNER = """
require(process.argv[1]);
const Q = globalThis.LL_QUICKADD;
const cases = JSON.parse(require('fs').readFileSync(0, 'utf8'));
console.log(JSON.stringify(cases.map(c => c.fn === 'alertAt' ? Q.alertAt(...c.args) : Q.parseReminder(...c.args))));
"""


def _node(cases):
    if not NODE:
        raise unittest.SkipTest("node is not installed")
    res = subprocess.run([NODE, "-e", RUNNER, JS], input=json.dumps(cases), capture_output=True, text=True, timeout=30)
    if res.returncode != 0:
        raise AssertionError(res.stderr)
    return json.loads(res.stdout)


ALERT_CASES = [
    ("2027-01-01", "00:10", "15m"),   # crosses midnight backwards
    ("2027-01-05", "", "1d"),         # no time = 09:00 the day before
    ("2027-01-05", "14:00", "1h"),
    ("2027-03-01", "08:30", "at"),
    ("2027-03-01", "8:30", "at"),     # single-digit hour
    ("2027-01-05", "", "none"),
    ("2027-01-05", "10:00", ""),      # normal behaviour = no special moment
    ("", "10:00", "at"),
    ("2027-01-05", "10:00", "bogus"),
]


class AlertParity(unittest.TestCase):
    def test_python_matches_js(self):
        js = _node([{"fn": "alertAt", "args": list(c)} for c in ALERT_CASES])
        for case, got in zip(ALERT_CASES, js):
            py = reminder_alert_at(*case)
            want = None if py is None else {"date": py.date().isoformat(), "time": py.strftime("%H:%M")}
            self.assertEqual(want, got, f"mismatch for {case}")

    def test_known_values(self):
        self.assertEqual("2026-12-31 23:55", reminder_alert_at("2027-01-01", "00:10", "15m").strftime("%Y-%m-%d %H:%M"))
        self.assertEqual("2027-01-04 09:00", reminder_alert_at("2027-01-05", "", "1d").strftime("%Y-%m-%d %H:%M"))
        self.assertIsNone(reminder_alert_at("2027-01-05", "10:00", "none"))


class ParseReminder(unittest.TestCase):
    def test_line(self):
        out = _node([
            {"fn": "parse", "args": ["Call dentist fri 3pm !high #Health", "2026-12-30"]},
            {"fn": "parse", "args": ["buy milk", "2026-12-30"]},
            {"fn": "parse", "args": ["pay rent 3/14 !p1 #home #home", "2026-12-30"]},
        ])
        self.assertEqual({"title": "Call dentist", "date": "2027-01-01", "time": "15:00", "priority": 3, "tags": ["health"]}, out[0])
        self.assertEqual({"title": "Buy milk", "date": "", "time": "", "priority": 0, "tags": []}, out[1])
        self.assertEqual(("Pay rent", "2027-03-14", 4, ["home"]), (out[2]["title"], out[2]["date"], out[2]["priority"], out[2]["tags"]))


class AssignmentsInReminders(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        db.init_db(False)
        db.update_settings({"disabled_sections": ""})  # a fresh install starts with School off

    def _add(self, conn, title, status):
        conn.execute("INSERT INTO assignments (title, course_label, due_date, status) VALUES (?, 'TEST 101', '2099-01-01', ?)", (title, status))

    def test_only_open_assignments_show_once(self):
        with db.get_conn() as conn:
            conn.execute("DELETE FROM assignments")
            for t, st in (("Open", "todo"), ("Working", "in_progress"), ("Done", "done"), ("Completed", "completed"), ("Submitted", "submitted"), ("Graded", "graded")):
                self._add(conn, t, st)
            conn.commit()
            data = compute_reminders(conn)
        titles = sorted(x["title"] for x in data["external_items"] if x["source"] == "assignments")
        self.assertEqual(["Open", "Working"], titles)
        row = next(x for x in data["external_items"] if x["title"] == "Open")
        self.assertEqual("School", row["source_label"])
        self.assertTrue(row["assignment_id"])
        # nothing was copied into the reminders table, so sync can never double them
        with db.get_conn() as conn:
            self.assertEqual(0, conn.execute("SELECT COUNT(*) FROM reminders WHERE title IN ('Open','Working')").fetchone()[0])

    def test_alert_offset_column_exists_and_defaults_empty(self):
        with db.get_conn() as conn:
            cols = {r["name"]: r for r in conn.execute("PRAGMA table_info(reminders)").fetchall()}
            self.assertIn("alert_offset", cols)
            conn.execute("INSERT INTO reminders (title, due_date) VALUES ('x', '2099-01-01')")
            self.assertEqual("", conn.execute("SELECT alert_offset FROM reminders WHERE title='x'").fetchone()[0])


if __name__ == "__main__":
    unittest.main()
