"""#147: the start page (default_start_view) can be any app; My Day is the default and can be switched off.

Pure rules run in node against static/module_catalog.js; the rest are source checks for the wiring."""
from __future__ import annotations

import json
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NODE = shutil.which("node")

HARNESS = """
const M = require(process.argv[1]);
const ctx = (s) => M.ctxFromSettings(s || {});
const out = {};
out.def = M.homeView(ctx({}));
out.pick = M.homeView(ctx({ default_start_view: "calendar" }));
out.legacyOverview = M.homeView(ctx({ default_start_view: "complete_overview" }));
out.pickOff = M.homeView(ctx({ default_start_view: "calendar", disabled_sections: "calendar" }));
out.myDayOffDefault = M.homeView(ctx({ disabled_sections: "my_day" }));
out.myDayOffSwitch = M.changesFor(ctx({}), { app: "my_day", on: false });
out.choices = M.homeChoices(ctx({})).map((c) => c.app);
out.choicesNoCal = M.homeChoices(ctx({ disabled_sections: "calendar" })).map((c) => c.app);
out.routeFallback = M.resolveRoute({ view: "calendar", tab: "" }, ctx({ default_start_view: "shopping", disabled_sections: "calendar" }));
const c1 = M.changesFor(ctx({ default_start_view: "calendar" }), { app: "calendar", on: false });
out.offHome = c1.changes.filter((c) => c.k === "default_start_view");
const c2 = M.changesFor(ctx({ default_start_view: "calendar" }), { app: "shopping", on: false });
out.offOther = c2.changes.filter((c) => c.k === "default_start_view");
const c3 = M.changesFor(ctx({ default_start_view: "my_day", disabled_sections: "" }), { app: "my_day", on: false });
out.offMyDay = c3.changes.filter((c) => c.k === "default_start_view");
console.log(JSON.stringify(out));
"""


def run() -> dict:
    res = subprocess.run([NODE, "-e", HARNESS, str(ROOT / "static" / "module_catalog.js")], capture_output=True, text=True, timeout=30)
    assert res.returncode == 0, res.stderr
    return json.loads(res.stdout)


@unittest.skipUnless(NODE, "node not installed")
class StartPageTests(unittest.TestCase):
    def test_default_and_pick(self):
        r = run()
        self.assertEqual(r["def"], "my_day")
        self.assertEqual(r["pick"], "calendar")
        self.assertEqual(r["legacyOverview"], "complete_overview")  # old value still opens My Day > Overview

    def test_my_day_can_be_switched_off(self):
        r = run()
        self.assertNotIn("refused", r["myDayOffSwitch"])
        self.assertIn("my_day", r["choices"])
        self.assertNotEqual(r["myDayOffDefault"], "my_day")  # falls to the first app that is left

    def test_disabled_start_page_falls_back_to_my_day(self):
        r = run()
        self.assertEqual(r["pickOff"], "my_day")
        self.assertNotIn("calendar", r["choicesNoCal"])
        self.assertEqual(r["routeFallback"]["view"], "shopping")  # a switched-off route lands on the chosen start page

    def test_turning_off_the_start_app_saves_the_new_one(self):
        r = run()
        self.assertEqual([c["v"] for c in r["offHome"]], ["my_day"])
        self.assertEqual(r["offOther"], [])
        self.assertEqual(len(r["offMyDay"]), 1)
        self.assertNotEqual(r["offMyDay"][0]["v"], "my_day")

    def test_wiring(self):
        app = (ROOT / "static" / "app.js").read_text(encoding="utf-8")
        self.assertIn("function goHome()", app)
        self.assertIn('id="apps-start-page"', (ROOT / "static" / "views.js").read_text(encoding="utf-8"))
        self.assertIn("sel-m-start-page", (ROOT / "mobile" / "app.js").read_text(encoding="utf-8"))
        self.assertNotIn('set.delete("my_day")', app)


if __name__ == "__main__":
    unittest.main()
