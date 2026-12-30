"""Navigation parity guards: one visibility rule for every app list, and saved Home layouts that outlive merged apps.

Run:  cd finance_manager && python3 -m unittest tests.test_nav_gates -v

Drives the real static/views.js + static/module_catalog.js under node with a stub `window` (skipped without node).
stdlib only; no data dir touched; all fixtures are made up.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NODE = shutil.which("node")

RUNNER = r"""
const fs = require("fs"), vm = require("vm");
global.window = global;
vm.runInThisContext(fs.readFileSync(process.argv[1], "utf8"));
vm.runInThisContext(fs.readFileSync(process.argv[2], "utf8"));
const V = window.PulseViews;
const q = JSON.parse(fs.readFileSync(0, "utf8"));
const out = {};
const vis = (s, dis, ctx) => V.simpleAppsFor(s).filter((a) => V.appVisible(a, s, new Set(dis || []), ctx || {})).map((a) => a.view);
out.visible = (q.cases || []).map((c) => vis(c.settings, c.disabled, c.ctx));
out.simpleViews = V.SIMPLE_APPS.map((a) => a.view);
out.labels = V.SIMPLE_APPS.map((a) => [a.view, a.label]);
out.custom = (q.customs || []).map((raw) => {
  const c = V.parseHomeCustom({ home_launcher_custom_json: JSON.stringify(raw) });
  return { order: c.order, hidden: c.hidden, home_keys: c.home_keys, groups: c.groups.map((g) => g.keys) };
});
console.log(JSON.stringify(out));
"""


def run(query: dict) -> dict:
    p = subprocess.run(
        [NODE, "-e", RUNNER, str(ROOT / "static" / "module_catalog.js"), str(ROOT / "static" / "views.js")],
        input=json.dumps(query), capture_output=True, text=True, timeout=60,
    )
    assert p.returncode == 0, p.stderr
    return json.loads(p.stdout)


@unittest.skipUnless(NODE, "node not installed")
class NavGateTests(unittest.TestCase):
    def test_gated_apps_hide_on_every_list(self):
        r = run({"cases": [
            {"settings": {}, "ctx": {}},
            {"settings": {"dev_plans_tab_enabled": "true", "dev_ai_integration_enabled": "true", "feature_trends_enabled": "true",
                          "dev_everything_tab_enabled": "true"}, "ctx": {"isStaff": True, "showWrapped": True}},
            {"settings": {"feature_mail_enabled": "false", "feature_joint_enabled": "false", "feature_social_enabled": "false"}, "ctx": {}},
        ]})["visible"]
        off, on, feat_off = r
        for v in ("server_admin", "ai_assistant", "dev_plans", "wrapped", "everything", "cycle_tracker", "diet_tracker"):
            self.assertNotIn(v, off, f"{v} must be hidden by default (ribbon, dock and Home share this rule)")
        for v in ("server_admin", "ai_assistant", "dev_plans", "wrapped", "everything"):
            self.assertIn(v, on, f"{v} must show once its own switch is on")
        for v in ("email", "household", "social"):
            self.assertIn(v, off)
            self.assertNotIn(v, feat_off)

    def test_metrics_and_trends_is_one_app_with_two_switches(self):
        # Trends is the first tab of Metrics & Trends; the app shows while its Money tab (section "metrics") OR its Trends tab is on.
        r = run({"cases": [
            {"settings": {}, "disabled": []},
            {"settings": {}, "disabled": ["metrics"]},
            {"settings": {"feature_trends_enabled": "true"}, "disabled": ["metrics"]},
        ]})
        money_only, none_on, trends_only = r["visible"]
        self.assertIn("metrics", money_only)
        self.assertNotIn("metrics", none_on)
        self.assertIn("metrics", trends_only)
        for v in (money_only, none_on, trends_only):
            self.assertNotIn("trends", v, "Trends is no longer its own Home app")

    def test_roadmap_follows_the_sidebar_switch(self):
        r = run({"cases": [{"settings": {"dev_plans_tab_enabled": "true"}}, {"settings": {"dev_plans_enabled": "true"}}]})["visible"]
        self.assertIn("dev_plans", r[0])
        self.assertNotIn("dev_plans", r[1], "the old, never-declared key must not gate the tile")

    def test_section_switches_still_hide_tiles(self):
        r = run({"cases": [{"settings": {}, "disabled": ["school", "spark", "paystubs", "work_schedule"]}]})["visible"][0]
        self.assertNotIn("school", r)
        self.assertNotIn("work", r)  # secAny: Work stays only while one of its sections is on

    def test_every_app_has_a_unique_view_key_and_no_dead_entries(self):
        r = run({})
        keys = [v if lbl not in ("Themes",) else v + ":themes" for v, lbl in r["labels"]]
        self.assertEqual(len(keys), len(set(keys)))
        for dead in ("subscriptions", "spark", "paystubs", "work_schedule", "financial_plans", "k401", "smart_detectors", "trends"):
            self.assertNotIn(dead, r["simpleViews"])

    def test_home_names_match_the_sidebar(self):
        labels = dict(run({})["labels"])
        self.assertEqual(labels["wellness"], "Health & Wellness")
        self.assertEqual(labels["school"], "School & Homework")
        self.assertEqual(labels["accounts"], "Accounts & Debts")
        self.assertEqual(labels["overview"], "Finance Dashboard")

    def test_saved_layout_drops_keys_of_merged_apps(self):
        c = run({"customs": [{
            "order": ["spark", "wellness", "paystubs", "k401"],
            "hidden": ["credit", "work_schedule", "financial_plans"],
            "home_keys": ["subscriptions", "trends", "school"],
            "groups": [{"id": "g1", "name": "Work", "keys": ["spark", "work"]}],
        }]})["custom"][0]
        self.assertEqual(c["order"], ["wellness"])
        self.assertEqual(c["hidden"], ["credit"])  # a live key (Credit sub-tile) is kept; only dead ones go
        self.assertEqual(c["home_keys"], ["school"])
        self.assertEqual(c["groups"], [["work"]])


if __name__ == "__main__":
    unittest.main()
