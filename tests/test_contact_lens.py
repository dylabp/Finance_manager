"""Contact lens day counter (static/contact_lens.js) + the small #140/#142 display rules.

Drives the real JS under node (skipped if node is missing). stdlib only, made-up dates only.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NODE = shutil.which("node")

RUNNER = r"""
const L = require(process.argv[1]);
const q = JSON.parse(require('fs').readFileSync(0, 'utf8'));
const out = {};
out.status = q.status.map(([start, cycle, today]) => L.status({ start, cycle }, today));
out.label = q.status.map(([start, cycle, today]) => L.label(L.status({ start, cycle }, today)));
let s = L.read({ contact_lens_json: JSON.stringify({ start: '2026-12-01', cycle: 14 }) });
const n = L.newPair(s, '2026-12-20');
out.newPair = n; out.canUndo = L.canUndo(n, '2026-12-20'); out.canUndoLater = L.canUndo(n, '2026-12-21');
out.undo = L.undo(n);
let h = { start: '2026-01-01', cycle: 30, prev: null, history: [] };
for (let i = 0; i < 40; i++) { const d = new Date(Date.UTC(2026, 0, 2 + i * 30)); h = L.newPair(h, d.toISOString().slice(0, 10)); }
out.histLen = h.history.length;
out.badJson = L.read({ contact_lens_json: '{nope' });
out.badCycle = L.read({ contact_lens_json: JSON.stringify({ start: '2026-12-01', cycle: 'x' }) }).cycle;
out.setStart = L.setStart(s, 'not-a-date').start;
console.log(JSON.stringify(out));
"""


def run(q):
    p = subprocess.run([NODE, "-e", RUNNER, str(ROOT / "static" / "contact_lens.js")], input=json.dumps(q), capture_output=True, text=True, check=True)
    return json.loads(p.stdout)


@unittest.skipUnless(NODE, "node not installed")
class ContactLensTests(unittest.TestCase):
    def test_day_counting_and_levels(self):
        r = run({"status": [
            ["2026-12-31", 14, "2026-12-31"],  # opened today = day 1
            ["2026-12-25", 14, "2027-01-02"],  # across the year end = day 9
            ["2026-12-01", 14, "2026-12-11"],  # day 11 = 3 left = ok
            ["2026-12-01", 14, "2026-12-12"],  # day 12 = 2 left = soon
            ["2026-12-01", 14, "2026-12-14"],  # day 14 = due
            ["2026-12-01", 14, "2026-12-17"],  # day 17 = overdue by 3
            ["", 14, "2026-12-17"],
        ]})
        st = r["status"]
        self.assertEqual([x["day"] for x in st[:2]], [1, 9])
        self.assertEqual([x["level"] for x in st], ["ok", "ok", "ok", "soon", "due", "overdue", "ok"])
        self.assertEqual(st[5]["over"], 3)
        self.assertFalse(st[6]["set"])
        self.assertEqual(r["label"][4], "Change today")
        self.assertEqual(r["label"][5], "Overdue by 3 days")
        self.assertEqual(r["label"][0], "Day 1 of 14")
        self.assertEqual(r["label"][6], "Not started")

    def test_new_pair_and_undo(self):
        r = run({"status": []})
        self.assertEqual(r["newPair"]["start"], "2026-12-20")
        self.assertEqual(r["newPair"]["prev"], {"start": "2026-12-01"})
        self.assertEqual(r["newPair"]["history"], [{"start": "2026-12-01", "end": "2026-12-20"}])
        self.assertTrue(r["canUndo"])
        self.assertFalse(r["canUndoLater"])
        self.assertEqual(r["undo"]["start"], "2026-12-01")
        self.assertEqual(r["undo"]["history"], [])
        self.assertIsNone(r["undo"]["prev"])

    def test_history_is_capped_and_bad_input_is_safe(self):
        r = run({"status": []})
        self.assertEqual(r["histLen"], 24)
        self.assertEqual(r["badJson"]["start"], "")
        self.assertEqual(r["badCycle"], 14)
        self.assertEqual(r["setStart"], "2026-12-01")


class WiringTests(unittest.TestCase):
    def test_default_settings_off_and_shared_everywhere(self):
        db = (ROOT / "backend" / "db.py").read_text(encoding="utf-8")
        self.assertIn('"feature_contact_lens_enabled": "false"', db)
        self.assertIn('"contact_lens_json": "{}"', db)
        self.assertIn('"contact_lens.js"', (ROOT / "package_pwa.py").read_text(encoding="utf-8"))
        self.assertIn("/m/contact_lens.js", (ROOT / "mobile" / "index.html").read_text(encoding="utf-8"))
        self.assertIn("/m/contact_lens.js", (ROOT / "mobile" / "sw.js").read_text(encoding="utf-8"))
        self.assertIn("/contact_lens.js", (ROOT / "static" / "index.html").read_text(encoding="utf-8"))

    def test_blank_zero_helper_on_both_sides(self):
        self.assertIn("const moneyOrBlank", (ROOT / "static" / "views.js").read_text(encoding="utf-8"))
        self.assertIn("function moneyOrBlank", (ROOT / "mobile" / "app.js").read_text(encoding="utf-8"))

    @unittest.skipUnless(NODE, "node not installed")
    def test_blank_zero_behaviour(self):
        src = (ROOT / "static" / "views.js").read_text(encoding="utf-8")
        m = re.search(r"const moneyOrBlank = [^\n]*", src)
        self.assertIsNotNone(m)
        js = "const money=(v)=>'$'+Number(v).toFixed(2);" + m.group(0) + ";console.log(JSON.stringify([0,'0.00',-0,0.001,5,-2.5,null].map((v)=>moneyOrBlank(v))))"
        out = json.loads(subprocess.run([NODE, "-e", js], capture_output=True, text=True, check=True).stdout)
        self.assertEqual(out, ["", "", "", "", "$5.00", "$-2.50", ""])

    def test_app_and_system_is_last_settings_section(self):
        views = (ROOT / "static" / "views.js").read_text(encoding="utf-8")
        labels = re.findall(r'^      \{\n        label: "([^"]+)"', views[views.index("const SETTINGS_GROUPS = ["):], re.M)[:6]
        self.assertEqual(labels[-1], "App & System")

    def test_badge_last_day_and_worn_days(self):
        code = (
            "const L=require(process.argv[1]);"
            "const a=L.status({start:'2026-12-01',cycle:14},'2026-12-06');"
            "const b=L.status({start:'2026-12-01',cycle:14},'2026-12-13');"
            "const c=L.status({start:'2026-12-01',cycle:14},'2026-12-20');"
            "console.log(JSON.stringify([L.badge(a),L.badge(b),L.badge(c),L.lastDay({start:'2026-12-01',cycle:14}),L.wornDays({start:'2026-12-01',end:'2026-12-15'})]));"
        )
        p = subprocess.run([NODE, "-e", code, str(ROOT / "static" / "contact_lens.js")], capture_output=True, text=True, check=True)
        self.assertEqual(json.loads(p.stdout), ["On track", "Replace soon", "Overdue", "2026-12-14", 14])

    def test_lenses_is_its_own_tab(self):
        cat = (ROOT / "static" / "module_catalog.js").read_text(encoding="utf-8")
        self.assertIn('tab: "lenses"', cat)
        views = (ROOT / "static" / "views.js").read_text(encoding="utf-8")
        self.assertIn('lenses: "contacts"', views)


if __name__ == "__main__":
    unittest.main()
