"""Backend tests for Contact Lenses supply tracking, presets, Calendar, Reminders & My Day."""

from __future__ import annotations

import datetime as dt
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

_TMP = tempfile.TemporaryDirectory(prefix="ll_lens_test_")
os.environ.setdefault("LIFELEDGER_DATA_DIR", _TMP.name)

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend import db as _db
from backend.analytics import _contact_lens_alerts, compute_calendar, compute_my_day, compute_reminders


class ContactLensBackendTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        _db.init_db(seed_demo_if_new=False)

    def setUp(self) -> None:
        self.conn = _db.get_conn()
        self.conn.execute("INSERT OR REPLACE INTO settings (key, value) VALUES ('feature_contact_lens_enabled', 'true')")
        self.conn.execute("INSERT OR REPLACE INTO settings (key, value) VALUES ('disabled_sections', '')")
        self.conn.commit()

    def tearDown(self) -> None:
        self.conn.execute("INSERT OR REPLACE INTO settings (key, value) VALUES ('feature_contact_lens_enabled', 'false')")
        self.conn.execute("INSERT OR REPLACE INTO settings (key, value) VALUES ('contact_lens_json', '{}')")
        self.conn.commit()
        self.conn.close()

    def test_disabled_returns_no_alerts(self) -> None:
        res = _contact_lens_alerts({"feature_contact_lens_enabled": "false", "contact_lens_json": json.dumps({"pairs": 0})}, dt.date(2027, 1, 10))
        self.assertFalse(res["enabled"])
        self.assertEqual(res["alerts"], [])

    def test_monthly_out_of_stock_and_overdue_alerts(self) -> None:
        settings = {
            "feature_contact_lens_enabled": "true",
            "contact_lens_json": json.dumps({"start": "2026-12-01", "cycle": 30, "trackEyes": False, "pairs": 0, "reorderAt": 2}),
        }
        res = _contact_lens_alerts(settings, dt.date(2027, 1, 5))
        self.assertEqual(res["cycle"], 30)
        self.assertEqual(res["stock_level"], "out")
        self.assertEqual(res["due_level"], "overdue")
        ids = {a["id"] for a in res["alerts"]}
        self.assertIn("stock-out", ids)
        self.assertIn("replace-due", ids)

    def test_separate_eyes_flags_out_when_one_eye_empty(self) -> None:
        settings = {
            "feature_contact_lens_enabled": "true",
            "contact_lens_json": json.dumps({"start": "2027-01-01", "cycle": 30, "trackEyes": True, "left": 0, "right": 6, "reorderAt": 2}),
        }
        res = _contact_lens_alerts(settings, dt.date(2027, 1, 2))
        self.assertEqual(res["stock_level"], "out")
        self.assertEqual(res["pairs_left"], 0)
        self.assertIn("left", res["stock_summary"].lower())

    def test_calendar_reminders_and_my_day_surface_out_of_contacts(self) -> None:
        today = dt.date.today()
        cfg = json.dumps({
            "start": (today - dt.timedelta(days=5)).isoformat(),
            "cycle": 30,
            "trackEyes": False,
            "pairs": 0,
            "reorderAt": 2,
        })
        self.conn.execute("INSERT OR REPLACE INTO settings (key, value) VALUES ('contact_lens_json', ?)", (cfg,))
        self.conn.commit()

        cal = compute_calendar(self.conn, today.year, today.month)
        self.assertTrue(any("contact" in e["title"].lower() and "reorder" in e["title"].lower() for e in cal["events"]))

        rem = compute_reminders(self.conn)
        self.assertTrue(any(r.get("source") == "contact_lenses" and "out of contact" in r["title"].lower() for r in rem["external_items"]))

        md = compute_my_day(self.conn, today.isoformat())
        self.assertTrue(any(str(u.get("id") or "").startswith("contact-lens-") for u in md.get("upkeep_due") or []))


if __name__ == "__main__":
    unittest.main()
