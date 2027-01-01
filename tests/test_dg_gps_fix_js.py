"""Disc golf GPS drift (issue #139): throws and pins must come from a FRESH, accurate fix.

Runs the REAL `gpsFix.pick` / `metersPerPixel` from static/dg_map_picker.js in node, and checks the phone source no longer
accepts a cached or coarse position (the old "retry with enableHighAccuracy:false, maximumAge:60000" fallback put throws
100-200 ft away). Coordinates are made up.

Run:  cd finance_manager && python3 -m unittest tests.test_dg_gps_fix_js -v      (needs `node`)
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PICKER = ROOT / "static" / "dg_map_picker.js"
MOBILE = (ROOT / "mobile" / "app.js").read_text(encoding="utf-8")
DESK = (ROOT / "static" / "app.js").read_text(encoding="utf-8")
PICKER_SRC = PICKER.read_text(encoding="utf-8")

PRELUDE = r"""
const fs = require("fs"), vm = require("vm");
const win = {};
vm.runInNewContext(fs.readFileSync(process.argv[2], "utf8"), { window: win, console, setTimeout, clearTimeout, Date, JSON, Math, Set, Map, Promise, Number, String, Object, Array, isFinite }, { filename: "dg_map_picker.js" });
const G = win.LifeLedgerMapPicker.gpsFix, MPP = win.LifeLedgerMapPicker.metersPerPixel;
const NOW = 1_700_000_000_000;
const smp = (ageMs, accM, dLat = 0, dLng = 0) => ({ lat: 40 + dLat, lng: -100 + dLng, accM, ts: NOW - ageMs });
const out = (v) => console.log(JSON.stringify(v));
"""


def run_js(body: str):
    node = shutil.which("node")
    if not node:
        raise unittest.SkipTest("node is not installed")
    with tempfile.TemporaryDirectory() as td:
        f = Path(td) / "t.js"
        f.write_text(PRELUDE + "\n" + body, encoding="utf-8")
        r = subprocess.run([node, str(f), str(PICKER)], capture_output=True, text=True, timeout=60)
    if r.returncode != 0:
        raise AssertionError(f"node failed:\n{r.stderr}\n{r.stdout}")
    return json.loads(r.stdout.strip().splitlines()[-1])


class PickFix(unittest.TestCase):
    def test_fresh_good_fix_is_used_at_once(self):
        r = run_js("out(G.pick([smp(800, 6)], NOW, { goodM: 15, freshMs: 5000 }));")
        self.assertEqual(r["status"], "good")
        self.assertEqual(r["pos"]["accM"], 6)

    def test_stale_sample_is_never_returned(self):
        r = run_js("out(G.pick([smp(60000, 3), smp(20000, 4)], NOW, { goodM: 15, freshMs: 5000 }));")
        self.assertEqual(r["status"], "none", "a fix older than the freshness window must not be used, however accurate")
        self.assertIsNone(r["pos"])

    def test_only_weak_samples_give_low_with_the_best_one(self):
        r = run_js("out(G.pick([smp(1000, 70), smp(2000, 32), smp(500, 55)], NOW, { goodM: 15, freshMs: 5000 }));")
        self.assertEqual(r["status"], "low")
        self.assertEqual(r["pos"]["accM"], 32)

    def test_good_samples_from_one_spot_are_averaged(self):
        r = run_js("""
const a = smp(1000, 10, 0.000000, 0.000000), b = smp(2000, 10, 0.000020, 0.000000);   // 2.2 m apart, same accuracy
const res = G.pick([a, b], NOW, { goodM: 15, freshMs: 5000 });
out({ status: res.status, n: res.n, lat: res.pos.lat, mid: 40 + 0.00001 });""")
        self.assertEqual(r["status"], "good")
        self.assertEqual(r["n"], 2)
        self.assertAlmostEqual(r["lat"], r["mid"], places=5)

    def test_a_walk_between_samples_is_not_averaged_in(self):
        r = run_js("""
const here = smp(500, 6), earlier = smp(3500, 6, 0.0010, 0);   // ~111 m away, 3 s earlier: I have walked on
const res = G.pick([here, earlier], NOW, { goodM: 15, freshMs: 5000 });
out({ n: res.n, lat: res.pos.lat });""")
        self.assertEqual(r["n"], 1)
        self.assertAlmostEqual(r["lat"], 40.0, places=6)

    def test_a_noisy_sample_does_not_beat_a_good_one(self):
        r = run_js("""
const res = G.pick([smp(300, 60, 0.0005, 0), smp(900, 8)], NOW, { goodM: 15, freshMs: 5000 });
out({ status: res.status, lat: res.pos.lat });""")
        self.assertEqual(r["status"], "good")
        self.assertAlmostEqual(r["lat"], 40.0, places=6)

    def test_invalid_samples_are_ignored(self):
        r = run_js("""
out(G.pick([{ lat: NaN, lng: 1, accM: 5, ts: NOW }, { lat: 40, lng: -100, accM: 0, ts: NOW }, null, { lat: 40, lng: -100, accM: 5 }], NOW, {}).status);""")
        self.assertEqual(r, "none")


class AccuracyRing(unittest.TestCase):
    def test_metres_per_pixel(self):
        r = run_js("out({ eq: MPP(0, 0), z18: MPP(40, 18), z19: MPP(40, 19) });")
        self.assertAlmostEqual(r["eq"], 156543.03, delta=0.5)        # the Web Mercator constant at the equator, zoom 0
        self.assertAlmostEqual(r["z18"], 0.5859 * 0.766, delta=0.01)   # ~0.449 m per pixel at 40 degrees N, zoom 18
        self.assertAlmostEqual(r["z18"] / r["z19"], 2.0, places=6)


class SourceGuards(unittest.TestCase):
    def test_no_coarse_or_cached_fix_fallback_on_the_phone(self):
        self.assertNotIn("enableHighAccuracy: false", MOBILE, "the coarse fallback read put throws 100-200 ft off")
        self.assertNotRegex(MOBILE, r"maximumAge:\s*(?!0\b)\d", "a cached position must never be accepted for a throw or pin")
        self.assertIn("maximumAge: 0", MOBILE)

    def test_every_mark_goes_through_the_fix_gate(self):
        a = MOBILE.index("const recordShot = (opts = {}) =>")
        body = MOBILE[a:a + 4200]
        self.assertIn('hasOwnProperty.call(opts, "pos")', body, "recordShot takes the position it is given")
        self.assertNotRegex(body.split("rd.shot_log.push({")[1].split("});")[0], r"_dgLastPos", "the logged lat/lng come from the gated fix, not the last cached one")
        # the mark buttons ask getDgMarkFix, they no longer use a cached _dgLastPos directly
        self.assertNotIn("if (_dgLastPos) doSavePin(_dgLastPos", MOBILE)
        self.assertNotIn("if (_dgLastPos) doSaveTee(_dgLastPos", MOBILE)
        self.assertGreaterEqual(len(re.findall(r"getDgMarkFix\(", MOBILE)), 8)

    def test_fix_keeps_its_own_timestamp(self):
        self.assertIn("ts: Number(pos.timestamp) || Date.now()", MOBILE)

    def test_watch_restarts_after_the_phone_wakes(self):
        self.assertIn("function bindDgGpsVisibility", MOBILE)
        self.assertIn('document.visibilityState === "hidden") { stopDgGpsWatch(); return; }', MOBILE)

    def test_desktop_gps_reads_are_fresh(self):
        self.assertIn("{ enableHighAccuracy: true, maximumAge: 0, timeout: 12000 }", DESK)
        self.assertIn("{ enableHighAccuracy: true, maximumAge: 0, timeout: 10000 }", PICKER_SRC)

    def test_map_halo_is_the_real_accuracy(self):
        self.assertIn("metersPerPixel(Number(state.userPos.lat), state.zoom)", PICKER_SRC)


if __name__ == "__main__":
    unittest.main()
