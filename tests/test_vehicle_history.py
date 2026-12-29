"""Vehicle history: no fake "done today" stamps, honest baselines, past services that really apply, record edit/delete
recalculation, the one-time repair (and its undo), and Python <-> JS parity of the shared rules.

Run:  cd finance_manager && python3 -m unittest discover -s tests -v

Uses a throwaway data dir (never ./data). stdlib only. All fixtures are made up.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import sys
import tempfile
import threading
import unittest
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

_TMP = tempfile.TemporaryDirectory()
os.environ["LIFELEDGER_DATA_DIR"] = _TMP.name  # must be set before backend.db is imported
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend import db  # noqa: E402
from backend.server import PulseHandler  # noqa: E402
from backend.vehicle_service import (  # noqa: E402
    FIX_BACKUP,
    FIX_FLAG,
    effective_last,
    find_seed_stamps,
    is_newer_service,
    latest_record_for,
    repair_seed_stamps,
    restore_seed_stamps,
)

db.init_db(False)

TODAY = dt.date.today()


def _iso(days_ago: int) -> str:
    return (TODAY - dt.timedelta(days=days_ago)).isoformat()


def _reset(conn) -> None:
    for t in ("vehicle_records", "vehicle_maintenance", "vehicle_odometer_logs", "vehicles"):
        conn.execute(f"DELETE FROM {t}")
    conn.execute("DELETE FROM settings WHERE key IN (?, ?)", (FIX_FLAG, FIX_BACKUP))
    conn.commit()


def _vehicle(conn, odo: int = 50000) -> int:
    return conn.execute("INSERT INTO vehicles (name, odometer) VALUES ('Test Car', ?)", (odo,)).lastrowid


def _item(conn, vid: int, name: str, date: str | None, miles: int | None, created: str | None = None, **kw) -> int:
    cur = conn.execute(
        """INSERT INTO vehicle_maintenance (vehicle_id, name, category, interval_miles, interval_months,
            last_done_date, last_done_miles, created_at, baseline_date, baseline_miles) VALUES (?,?,?,?,?,?,?,?,?,?)""",
        (vid, name, kw.get("category", "other"), kw.get("interval_miles", 5000), kw.get("interval_months", 6), date, miles,
         (created or _iso(0)) + " 12:00:00", kw.get("baseline_date"), kw.get("baseline_miles")))
    return cur.lastrowid


def _record(conn, vid: int, title: str, date: str, odo: int | None, mid: int | None = None, category: str = "other") -> int:
    return conn.execute(
        "INSERT INTO vehicle_records (vehicle_id, date, odometer, category, title, maintenance_id) VALUES (?,?,?,?,?,?)",
        (vid, date, odo, category, title, mid)).lastrowid


class SeedStampDetection(unittest.TestCase):
    def test_group_stamp_is_caught_and_record_backed_stamp_is_not(self) -> None:
        items = [
            {"id": 1, "vehicle_id": 1, "name": "Oil", "last_done_date": "2026-01-05", "last_done_miles": 40000},
            {"id": 2, "vehicle_id": 1, "name": "Tires", "last_done_date": "2026-01-05", "last_done_miles": 40000},
            {"id": 3, "vehicle_id": 1, "name": "Brakes", "last_done_date": "2026-01-05", "last_done_miles": 40000},
        ]
        recs = [{"id": 9, "vehicle_id": 1, "date": "2026-01-05", "title": "Brakes", "maintenance_id": 3}]
        self.assertEqual(sorted(find_seed_stamps(items, recs)), [1, 2])  # Brakes has a real service that day

    def test_stamp_on_the_creation_day_is_caught_without_a_group(self) -> None:
        items = [{"id": 1, "vehicle_id": 1, "name": "Oil", "last_done_date": "2026-03-10", "last_done_miles": 1000,
                  "created_at": "2026-03-10 09:00:00"}]
        self.assertEqual(find_seed_stamps(items, []), [1])

    def test_a_lone_genuine_item_is_left_alone(self) -> None:
        items = [{"id": 1, "vehicle_id": 1, "name": "Oil", "last_done_date": "2025-06-01", "last_done_miles": 30000}]
        self.assertEqual(find_seed_stamps(items, []), [])
        # same numbers on a different vehicle do not form a group
        items.append({"id": 2, "vehicle_id": 2, "name": "Oil", "last_done_date": "2025-06-01", "last_done_miles": 30000})
        self.assertEqual(find_seed_stamps(items, []), [])

    def test_items_without_miles_are_never_flagged(self) -> None:  # e.g. migrated Home Upkeep items
        items = [{"id": 1, "vehicle_id": 1, "name": "Wash", "last_done_date": "2026-03-10", "last_done_miles": None,
                  "created_at": "2026-03-10 09:00:00"}]
        self.assertEqual(find_seed_stamps(items, []), [])

    def test_effective_last_falls_back_to_the_baseline(self) -> None:
        m = {"last_done_date": None, "baseline_date": "2026-02-01", "baseline_miles": 12000}
        self.assertEqual(effective_last(m), {"date": "2026-02-01", "miles": 12000, "estimated": True})
        m["last_done_date"], m["last_done_miles"] = "2025-01-01", 5000
        self.assertEqual(effective_last(m), {"date": "2025-01-01", "miles": 5000, "estimated": False})
        self.assertEqual(effective_last({}), {"date": "", "miles": None, "estimated": False})

    def test_an_item_with_no_last_done_accepts_any_service(self) -> None:
        self.assertTrue(is_newer_service({"last_done_date": None, "last_done_miles": None}, "2020-01-01", None))


class RepairAndRestore(unittest.TestCase):
    def setUp(self) -> None:
        with db.get_conn() as conn:
            _reset(conn)

    def test_repair_moves_stamps_to_baseline_and_restore_puts_them_back(self) -> None:
        with db.get_conn() as conn:
            vid = _vehicle(conn)
            stamp = (_iso(30), 50000)
            oil = _item(conn, vid, "Oil Change", *stamp, category="oil")
            tires = _item(conn, vid, "Tire Rotation", *stamp, category="tires")
            brakes = _item(conn, vid, "Brake Inspection", *stamp, category="brakes")
            # a real, older oil change was logged but could never apply (the fake stamp was "newer")
            _record(conn, vid, "Oil Change", _iso(400), 38000)
            _record(conn, vid, "Brake Inspection", stamp[0], 50000)  # genuinely done that day: stays
            before = [dict(r) for r in conn.execute("SELECT * FROM vehicle_maintenance ORDER BY id")]
            res = repair_seed_stamps(conn)
            conn.commit()
            self.assertEqual(res, {"applied": True, "fixed": 2})
            rows = {r["id"]: dict(r) for r in conn.execute("SELECT * FROM vehicle_maintenance")}
            self.assertEqual((rows[oil]["last_done_date"], rows[oil]["last_done_miles"]), (_iso(400), 38000))  # newest real record
            self.assertEqual((rows[oil]["baseline_date"], rows[oil]["baseline_miles"]), stamp)
            self.assertIsNone(rows[tires]["last_done_date"])  # nothing real behind it -> "Not logged yet"
            self.assertEqual(rows[tires]["baseline_date"], stamp[0])
            self.assertEqual(rows[brakes]["last_done_date"], stamp[0])  # record-backed, untouched
            # linked the unambiguous record to its item
            self.assertEqual(conn.execute("SELECT maintenance_id FROM vehicle_records WHERE title='Oil Change'").fetchone()[0], oil)
            # runs once only
            self.assertEqual(repair_seed_stamps(conn), {"applied": False})
            restore_seed_stamps(conn)
            conn.commit()
            after = [dict(r) for r in conn.execute("SELECT * FROM vehicle_maintenance ORDER BY id")]
            self.assertEqual(after, before)
            self.assertIsNone(conn.execute("SELECT 1 FROM settings WHERE key = ?", (FIX_BACKUP,)).fetchone())

    def test_repair_waits_until_there_is_a_vehicle(self) -> None:
        with db.get_conn() as conn:
            self.assertEqual(repair_seed_stamps(conn).get("reason"), "no vehicles")
            self.assertIsNone(conn.execute("SELECT 1 FROM settings WHERE key = ?", (FIX_FLAG,)).fetchone())


class HttpFlow(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.srv = ThreadingHTTPServer(("127.0.0.1", 0), PulseHandler)
        cls.base = f"http://127.0.0.1:{cls.srv.server_address[1]}"
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.srv.shutdown()
        cls.srv.server_close()

    def setUp(self) -> None:
        with db.get_conn() as conn:
            _reset(conn)

    def call(self, method: str, path: str, body: dict | None = None):
        req = urllib.request.Request(self.base + path, method=method, data=json.dumps(body).encode() if body is not None else None,
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=10) as r:
            return json.loads(r.read() or b"{}")

    def vehicle(self) -> dict:
        return self.call("GET", "/api/vehicles")["vehicles"][0]

    def item(self, name: str) -> dict:
        return next(m for m in self.vehicle()["maintenance"] if m["name"] == name)

    def _car_with_schedule(self) -> int:
        vid = self.call("POST", "/api/vehicles", {"name": "Test Car", "odometer": 60000})["id"]
        self.call("POST", f"/api/vehicles/{vid}/seed-maintenance", {"items": [
            {"name": "Oil Change", "category": "oil", "interval_miles": 5000, "interval_months": 6},
            {"name": "Tire Rotation", "category": "tires", "interval_miles": 7500, "interval_months": 6},
        ]})
        return vid

    def test_adding_a_car_does_not_stamp_items_as_done_today(self) -> None:
        self._car_with_schedule()
        for m in self.vehicle()["maintenance"]:
            self.assertIsNone(m["last_done_date"])
            self.assertIsNone(m["last_done_miles"])
            self.assertTrue(m["last_done_estimated"])
            self.assertEqual(m["baseline_date"], TODAY.isoformat())
            self.assertEqual(m["baseline_miles"], 60000)
            self.assertEqual(m["history"], [])

    def test_manual_item_with_blank_last_done_stays_not_logged(self) -> None:
        vid = self.call("POST", "/api/vehicles", {"name": "Car", "odometer": 1000})["id"]
        self.call("POST", "/api/vehicles/maintenance", {"vehicle_id": vid, "name": "Wipers", "last_done_date": "", "last_done_miles": ""})
        self.assertIsNone(self.item("Wipers")["last_done_date"])

    def test_a_past_service_now_applies_and_shows_date_and_odometer(self) -> None:
        vid = self._car_with_schedule()
        oil = self.item("Oil Change")["id"]
        res = self.call("POST", "/api/vehicles/records", {"vehicle_id": vid, "title": "Oil Change", "category": "oil_change",
                                                           "months_ago": 14, "miles_ago": 15000, "maintenance_id": oil})
        self.assertEqual(res["updated_item"], "Oil Change")
        m = self.item("Oil Change")
        self.assertFalse(m["last_done_estimated"])
        self.assertEqual(m["last_done_miles"], 45000)
        self.assertTrue(m["last_done_date"] < TODAY.isoformat())
        self.assertEqual(m["status"], "overdue")  # 14 months ago on a 6-month interval
        self.assertEqual([h["odometer"] for h in m["history"]], [45000])
        self.assertEqual(self.vehicle()["odometer"], 60000)  # past services never lower the odometer

    def test_editing_and_deleting_a_record_recalculates_the_item(self) -> None:
        vid = self._car_with_schedule()
        oil = self.item("Oil Change")["id"]
        rid = self.call("POST", "/api/vehicles/records", {"vehicle_id": vid, "title": "Oil Change", "category": "oil_change",
                                                           "date": _iso(100), "odometer": 55000, "maintenance_id": oil})["id"]
        self.call("PUT", f"/api/vehicles/records/{rid}", {"date": _iso(200), "odometer": 52000, "cost": 39.5, "shop_or_store": "DIY"})
        m = self.item("Oil Change")
        self.assertEqual((m["last_done_date"], m["last_done_miles"]), (_iso(200), 52000))
        self.call("DELETE", f"/api/vehicles/records/{rid}")
        m = self.item("Oil Change")
        self.assertIsNone(m["last_done_date"])
        self.assertTrue(m["last_done_estimated"])  # back to the honest baseline estimate

    def test_deleting_an_unrelated_record_keeps_a_manual_override(self) -> None:
        vid = self._car_with_schedule()
        oil = self.item("Oil Change")["id"]
        self.call("PUT", f"/api/vehicles/maintenance/{oil}", {"last_done_date": _iso(20), "last_done_miles": 59000})
        rid = self.call("POST", "/api/vehicles/records", {"vehicle_id": vid, "title": "Oil Change", "category": "oil_change",
                                                          "date": _iso(300), "odometer": 40000, "maintenance_id": oil,
                                                          "update_maintenance": False})["id"]
        self.call("DELETE", f"/api/vehicles/records/{rid}")
        m = self.item("Oil Change")
        self.assertEqual((m["last_done_date"], m["last_done_miles"]), (_iso(20), 59000))

    def test_item_edit_and_clear(self) -> None:
        self._car_with_schedule()
        mid = self.item("Tire Rotation")["id"]
        self.call("PUT", f"/api/vehicles/maintenance/{mid}", {"name": "Rotate Tires", "interval_miles": 6000, "notes": "front to back"})
        m = self.item("Rotate Tires")
        self.assertEqual((m["interval_miles"], m["notes"]), (6000, "front to back"))
        self.call("PUT", f"/api/vehicles/maintenance/{mid}", {"last_done_date": _iso(10), "last_done_miles": 59000})
        self.call("PUT", f"/api/vehicles/maintenance/{mid}", {"last_done_date": "", "last_done_miles": ""})
        self.assertIsNone(self.item("Rotate Tires")["last_done_date"])

    def test_repair_banner_count_and_restore_endpoint(self) -> None:
        with db.get_conn() as conn:
            vid = _vehicle(conn)
            _item(conn, vid, "Oil", _iso(5), 50000)
            _item(conn, vid, "Tires", _iso(5), 50000)
            repair_seed_stamps(conn)
            conn.commit()
        self.assertEqual(self.call("GET", "/api/vehicles")["seed_fix_count"], 2)
        self.assertEqual(self.call("POST", "/api/vehicles/restore-seed-fix", {})["restored"], 2)
        self.assertEqual(self.call("GET", "/api/vehicles")["seed_fix_count"], 0)


PARITY_ITEMS = [
    {"id": 1, "vehicle_id": 1, "name": "Oil Change", "last_done_date": "2026-01-05", "last_done_miles": 40000, "baseline_date": None, "baseline_miles": None},
    {"id": 2, "vehicle_id": 1, "name": "Tire Rotation", "last_done_date": "2026-01-05", "last_done_miles": 40000, "baseline_date": None, "baseline_miles": None},
    {"id": 3, "vehicle_id": 1, "name": "Brake Inspection", "last_done_date": "2026-01-05", "last_done_miles": 40000, "baseline_date": None, "baseline_miles": None},
    {"id": 4, "vehicle_id": 1, "name": "Wipers", "last_done_date": None, "last_done_miles": None, "baseline_date": "2026-02-01", "baseline_miles": 41000},
    {"id": 5, "vehicle_id": 2, "name": "Oil Change", "last_done_date": "2026-03-10", "last_done_miles": 900, "created_at": "2026-03-10 09:00:00"},
    {"id": 6, "vehicle_id": 2, "name": "Cabin Filter", "last_done_date": "2025-05-01", "last_done_miles": 100, "created_at": "2026-03-10 09:00:00"},
]
PARITY_RECORDS = [
    {"id": 10, "vehicle_id": 1, "date": "2026-01-05", "title": "Brake Inspection", "maintenance_id": 3, "odometer": 40000},
    {"id": 11, "vehicle_id": 1, "date": "2024-11-02", "title": "oil change!", "maintenance_id": None, "odometer": 31000},
    {"id": 12, "vehicle_id": 1, "date": "2025-09-09", "title": "Anything", "maintenance_id": 1, "odometer": 36000},
    {"id": 13, "vehicle_id": 1, "date": "2025-09-09", "title": "Tire Rotation", "maintenance_id": 2, "odometer": None},
    {"id": 14, "vehicle_id": 2, "date": "2026-03-10", "title": "Tire Alignment", "maintenance_id": None, "odometer": 900},
]


class PythonJsParity(unittest.TestCase):
    """static/vehicle_history_rules.js (used by the mobile PWA) must give the same answers as backend/vehicle_service.py."""

    def test_same_answers_in_python_and_js(self) -> None:
        import shutil
        import subprocess
        node = shutil.which("node")
        if not node:
            self.skipTest("node is not installed")
        script = (
            "const r=require(process.argv[1]);const i=JSON.parse(require('fs').readFileSync(0,'utf8'));"
            "const out={stamps:r.findSeedStamps(i.items,i.records),eff:i.items.map(m=>r.effectiveLast(m)),"
            "latest:i.items.map(m=>{const b=r.latestRecordFor(m,i.records);return b?b.id:null}),"
            "newer:i.probes.map(p=>r.isNewer(i.items.find(m=>m.id===p[0]),p[1],p[2]))};"
            "process.stdout.write(JSON.stringify(out));"
        )
        probes = [[1, "2026-01-06", None], [1, "2026-01-04", 1], [1, "2026-01-05", 39000], [1, "2026-01-05", 40000], [4, "2020-01-01", None]]
        js_path = str(Path(__file__).resolve().parent.parent / "static" / "vehicle_history_rules.js")
        res = subprocess.run([node, "-e", script, js_path], capture_output=True, text=True, timeout=30,
                             input=json.dumps({"items": PARITY_ITEMS, "records": PARITY_RECORDS, "probes": probes}))
        self.assertEqual(res.returncode, 0, res.stderr)
        js = json.loads(res.stdout)
        py_stamps = find_seed_stamps(PARITY_ITEMS, PARITY_RECORDS)
        self.assertEqual(js["stamps"], py_stamps)
        self.assertEqual(sorted(py_stamps), [1, 2, 5])  # 3 is record-backed, 6 is an old genuine stamp
        self.assertEqual(js["eff"], [effective_last(m) for m in PARITY_ITEMS])
        self.assertEqual(js["latest"], [(latest_record_for(m, PARITY_RECORDS) or {}).get("id") for m in PARITY_ITEMS])
        self.assertEqual(js["newer"], [is_newer_service(next(m for m in PARITY_ITEMS if m["id"] == p[0]), p[1], p[2]) for p in probes])


if __name__ == "__main__":
    unittest.main()
