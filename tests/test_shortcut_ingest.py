"""iPhone Shortcut inbox normalizer (static/shortcut_ingest.js): the one set of rules both importers use.

Run:  cd finance_manager && python3 -m unittest discover -s tests -v

Drives the real JS under node (skipped if node is missing). stdlib only, no data dir touched.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import unittest
from pathlib import Path

JS = Path(__file__).resolve().parent.parent / "static" / "shortcut_ingest.js"
NODE = shutil.which("node")

# Fixed "today" + local-day so results never depend on the machine clock/timezone.
RUNNER = r"""
const m = require(process.argv[1]);
const cases = JSON.parse(require('fs').readFileSync(0, 'utf8'));
const opts = { today: "2026-12-29", localDay: (iso) => String(iso || "").slice(0, 10) };
console.log(JSON.stringify(cases.map((c) => ({ n: m.normalize(c, opts), d: m.describe(c) }))));
"""


def run_cases(cases):
    if not NODE:
        raise unittest.SkipTest("node is not installed")
    res = subprocess.run([NODE, "-e", RUNNER, str(JS)], input=json.dumps(cases), capture_output=True, text=True, timeout=30)
    if res.returncode != 0:
        raise AssertionError(res.stderr)
    return json.loads(res.stdout)


def item(kind, payload, created="2026-12-28 22:00:00"):
    return {"kind": kind, "payload": payload, "created_at": created}


class ShortcutIngestTests(unittest.TestCase):
    def one(self, it):
        return run_cases([it])[0]

    def test_legacy_steps_only_touches_only_steps(self):
        n = self.one(item("health", {"steps": 8420}))["n"]
        self.assertEqual(n["table"], "wellness_daily")
        # undated payload takes the day it was sent (the legacy beginner Shortcut sends no date)
        self.assertEqual(n["row"], {"date": "2026-12-28", "steps": 8420})

    def test_zero_is_a_real_value_and_empty_is_skipped(self):
        row = self.one(item("health", {"date": "2026-12-27", "steps": 0, "sleep_hours": "", "resting_hr": None}))["n"]["row"]
        self.assertEqual(row, {"date": "2026-12-27", "steps": 0})

    def test_full_imperial_health(self):
        row = self.one(item("health", {"date": "2026-12-26", "steps": "8,420", "sleep_hours": 7.44, "weight_lbs": 172.54,
                                       "active_calories": 480.4, "resting_hr": 58, "water_oz": 64}))["n"]["row"]
        self.assertEqual(row, {"date": "2026-12-26", "steps": 8420, "sleep_hours": 7.4, "weight_lbs": 172.5,
                               "water_oz": 64, "resting_hr": 58, "active_calories": 480})

    def test_metric_units_are_converted(self):
        row = self.one(item("health", {"date": "2026-12-26", "weight_kg": 78, "water_ml": 2000, "sleep_minutes": 450}))["n"]["row"]
        self.assertAlmostEqual(row["weight_lbs"], 172.0, places=1)
        self.assertEqual(row["water_oz"], 68)
        self.assertEqual(row["sleep_hours"], 7.5)

    def test_legacy_weight_alias(self):
        self.assertEqual(self.one(item("health", {"date": "2026-12-26", "weight": 180}))["n"]["row"]["weight_lbs"], 180)

    def test_mood_out_of_range_dropped(self):
        # the app's mood/energy/soreness scale is 1-5 on desktop and mobile
        row = self.one(item("health", {"date": "2026-12-26", "mood": 8, "energy": 4}))["n"]["row"]
        self.assertNotIn("mood", row)
        self.assertEqual(row["energy"], 4)

    def test_workout_legacy_keys(self):
        n = self.one(item("workout", {"date": "2026-12-26", "type": "Running", "duration_min": 35, "distance_mi": 3.2, "calories": 340}))["n"]
        self.assertEqual(n["table"], "wellness_workouts")
        r = n["row"]
        self.assertEqual((r["workout_type"], r["title"], r["duration_mins"], r["distance_mi"], r["calories"]), ("running", "Running", 35, 3.2, 340))
        self.assertEqual(n["dedupKey"], "2026-12-26|running|35")

    def test_workout_seconds_and_km(self):
        r = self.one(item("workout", {"date": "2026-12-26", "type": "Cycling", "duration_sec": 2700, "distance_km": 20}))["n"]["row"]
        self.assertEqual(r["duration_mins"], 45)
        self.assertAlmostEqual(r["distance_mi"], 12.43, places=2)

    def test_run_with_clock_duration(self):
        n = self.one(item("run", {"date": "2026-12-26", "start_time": "07:15", "distance_km": 5, "duration": "0:25:30", "avg_hr": 151}))["n"]
        self.assertEqual(n["table"], "runs")
        r = n["row"]
        self.assertEqual((r["duration_sec"], r["distance_mi"], r["avg_hr"], r["source"]), (1530, 3.11, 151, "ios_shortcut"))
        self.assertAlmostEqual(r["pace_sec_per_mi"], 1530 / 3.11, delta=0.1)
        self.assertEqual(n["dedupKey"], r["import_hash"])
        self.assertTrue(r["import_hash"].startswith("ios_sc:2026-12-26|07:15|3.11|1530"))

    def test_same_run_same_hash(self):
        a, b = run_cases([item("run", {"date": "2026-12-26", "distance_mi": 3, "duration_sec": 1800}),
                          item("run", {"date": "2026-12-26", "distance_mi": "3.0", "duration_sec": "1800"})])
        self.assertEqual(a["n"]["dedupKey"], b["n"]["dedupKey"])

    def test_run_without_distance_falls_back_to_workout(self):
        n = self.one(item("run", {"date": "2026-12-26", "distance_mi": 0, "duration_sec": 1800}))["n"]
        self.assertEqual(n["table"], "wellness_workouts")
        self.assertTrue(n["fallback"])
        self.assertEqual(n["row"]["workout_type"], "running")
        self.assertEqual(n["row"]["duration_mins"], 30)

    def test_old_server_generic_with_payload_kind_run(self):
        n = self.one(item("generic", {"kind": "run", "date": "2026-12-26", "distance_mi": 2, "duration_sec": 1000}))["n"]
        self.assertEqual((n["kind"], n["table"]), ("run", "runs"))

    def test_other_kinds_left_to_caller(self):
        for kind in ("transaction", "medication", "gig", "note", "generic"):
            n = self.one(item(kind, {"merchant": "x"}))["n"]
            self.assertIsNone(n["table"], kind)

    def test_describe(self):
        d = run_cases([item("health", {"steps": 8420, "sleep_hours": 7.4, "resting_hr": 58}),
                       item("run", {"distance_mi": 3.1, "duration_sec": 1720}),
                       item("health", {"foo": 1})])
        self.assertEqual(d[0]["d"], "8,420 steps · 7.4 h sleep · 58 bpm resting")
        self.assertEqual(d[1]["d"], "3.1 mi in 28:40")
        self.assertEqual(d[2]["d"], "a health entry")


if __name__ == "__main__":
    unittest.main()
