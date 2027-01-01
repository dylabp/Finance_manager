"""Module catalog (static/module_catalog.js): main apps + their sub-tabs, shared by the sidebar, top bar and shortcuts.

Run:  cd finance_manager && python3 -m unittest discover -s tests -v

Drives the real JS under node (skipped if node is missing). stdlib only, no data dir touched.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
JS = ROOT / "static" / "module_catalog.js"
NODE = shutil.which("node")

RUNNER = r"""
const M = require(process.argv[1]);
const q = JSON.parse(require('fs').readFileSync(0, 'utf8'));
const out = {};
out.modules = M.MODULES.map((a) => ({ key: a.key, treeKey: a.treeKey, sbKey: a.sbKey, desktop: a.desktop,
  subs: a.subs.map((s) => ({ key: s.key, desktop: s.desktop, gate: s.gate })) }));
out.subsOn = (q.cases || []).map((c) => {
  const ctx = M.ctxFromSettings(c.settings);
  return M.subsOn(c.app, ctx).map((s) => s.key);
});
out.modes = (q.modes || []).map((c) => M.sidebarMode(c.app, M.readSubtabCfg(c.settings)));
out.appOfView = (q.views || []).map((v) => { const a = M.appOfView(v); return a ? a.key : null; });
out.findSub = (q.ids || []).map((id) => { const f = M.findSub(id); return f ? f.app.key + ":" + f.sub.key : null; });
console.log(JSON.stringify(out));
"""


def run(query: dict) -> dict:
    p = subprocess.run([NODE, "-e", RUNNER, str(JS)], input=json.dumps(query), capture_output=True, text=True, timeout=30)
    assert p.returncode == 0, p.stderr
    return json.loads(p.stdout)


@unittest.skipUnless(NODE, "node not installed")
class ModuleCatalogTests(unittest.TestCase):
    def test_catalog_ships_to_the_mobile_pwa(self):
        self.assertIn('"module_catalog.js"', (ROOT / "package_pwa.py").read_text(encoding="utf-8"))
        self.assertIn("/m/module_catalog.js", (ROOT / "mobile" / "index.html").read_text(encoding="utf-8"))
        self.assertIn("/m/module_catalog.js", (ROOT / "mobile" / "sw.js").read_text(encoding="utf-8"))

    def test_catalog_shape(self):
        mods = run({})["modules"]
        self.assertTrue(mods)
        tree_keys = [m["treeKey"] for m in mods if m["treeKey"]]  # treeKey null = no sidebar drawer (Accounts & Debts)
        self.assertEqual(len(tree_keys), len(set(tree_keys)), "treeKey must be unique")
        for m in mods:
            self.assertTrue(m["subs"], m["key"])
            keys = [s["key"] for s in m["subs"]]
            self.assertEqual(len(keys), len(set(keys)), f"duplicate sub key in {m['key']}")
            self.assertTrue(m["sbKey"].startswith("tree:") if m["treeKey"] else m["sbKey"])
            for s in m["subs"]:
                self.assertTrue(s["desktop"].get("view"), f"{m['key']}.{s['key']} needs a desktop view")
                for g in s["gate"]:
                    self.assertIn(g, {"sec", "on", "opt", "fit"})

    def test_every_tree_in_index_html_is_in_the_catalog(self):
        html = (ROOT / "static" / "index.html").read_text(encoding="utf-8")
        mods = run({})["modules"]
        for m in [m for m in mods if m["treeKey"]]:
            self.assertIn(f'data-tree-children="{m["treeKey"]}"', html, f"index.html has no drawer for {m['key']}")

    def test_meds_lives_inside_health_and_follows_its_own_switch(self):
        r = run({"cases": [
            {"app": "health", "settings": {"disabled_sections": ""}},
            {"app": "health", "settings": {"disabled_sections": "medications"}},
            {"app": "health", "settings": {"disabled_sections": "wellness"}},
        ]})["subsOn"]
        self.assertIn("meds", r[0])
        self.assertNotIn("meds", r[1])  # switch off hides it...
        self.assertEqual(r[2], ["meds"])  # ...and meds alone survives Health being off (data never deleted)
        self.assertEqual(run({"ids": ["health.meds", "school.assignments", "nope.x"]})["findSub"], ["health:meds", "school:assignments", None])

    def test_credit_is_a_tab_of_accounts_and_follows_its_own_switch(self):
        r = run({"cases": [
            {"app": "accounts", "settings": {"disabled_sections": ""}},
            {"app": "accounts", "settings": {"disabled_sections": "credit"}},
        ]})["subsOn"]
        self.assertEqual(r[0], ["accounts", "credit"])
        self.assertEqual(r[1], ["accounts"])  # switch off hides the tab; its credit_scores data is never touched
        self.assertEqual(run({"ids": ["accounts.credit"]})["findSub"], ["accounts:credit"])
        html = (ROOT / "static" / "index.html").read_text(encoding="utf-8")
        self.assertNotIn('data-view="credit"', html)  # no standalone Credit sidebar app any more

    def test_routines_is_a_tab_of_reminders_and_tasks_and_follows_its_own_switch(self):
        r = run({"cases": [
            {"app": "tasks", "settings": {"disabled_sections": ""}},
            {"app": "tasks", "settings": {"disabled_sections": "routines"}},
            {"app": "tasks", "settings": {"disabled_sections": "reminders"}},
        ]})["subsOn"]
        self.assertEqual(r[0], ["reminders", "planner", "routines"])
        self.assertEqual(r[1], ["reminders", "planner"])  # switch off hides the tab; routines/routine_logs data is never touched
        self.assertEqual(r[2], ["planner", "routines"])  # Planner and Routines survive Reminders being off
        self.assertEqual(run({"ids": ["tasks.routines", "tasks.reminders"]})["findSub"], ["tasks:routines", "tasks:reminders"])
        self.assertEqual(run({"views": ["routines", "reminders"]})["appOfView"], ["tasks", "tasks"])
        mods = {m["key"]: m for m in run({})["modules"]}
        self.assertIsNone(mods["tasks"]["treeKey"])  # no sidebar drawer: one plain entry
        html = (ROOT / "static" / "index.html").read_text(encoding="utf-8")
        self.assertNotIn('data-view="routines"', html)  # no standalone Routines sidebar app any more
        self.assertIn('data-view="reminders" data-section-keys="reminders,planner,routines"', html)  # shows while any part is on

    def test_routines_keeps_its_data_and_deep_links(self):
        """The merge is navigation only: every route, table and deep link Routines had must still exist."""
        server = (ROOT / "backend" / "server.py").read_text(encoding="utf-8")
        for route in ('"/api/routines"', "/api/routines/(\\d+)/toggle-step", "/api/routines/(\\d+)/complete", "/api/routines/templates"):
            self.assertIn(route, server)
        db = (ROOT / "backend" / "db.py").read_text(encoding="utf-8")
        for table in ("routines", "routine_steps", "routine_logs"):
            self.assertIn(f"CREATE TABLE IF NOT EXISTS {table} (", db)
        # the view itself still exists, so data-nav="routines" links (My Day, Check-In, Life Hub, search) keep working
        app_js = (ROOT / "static" / "app.js").read_text(encoding="utf-8")
        self.assertIn('state.view === "routines"', app_js)
        self.assertNotIn("routine_logs(routine_id, date)", db)  # the old index named a column that does not exist

    def test_optional_subs_default_off(self):
        r = run({"cases": [{"app": "health", "settings": {}}, {"app": "health", "settings": {
            "wellness_supplements_enabled": "true", "feature_cycle_tracker_enabled": "true", "feature_diet_tracker_enabled": "true"}}]})["subsOn"]
        for k in ("supplements", "cycle", "diet"):
            self.assertNotIn(k, r[0])
            self.assertIn(k, r[1])

    def test_metric_toggles_and_fitness_mode(self):
        r = run({"cases": [{"app": "health", "settings": {"wellness_sleep_enabled": "false", "fitness_nav_mode": "running_only"}}]})["subsOn"][0]
        self.assertNotIn("sleep", r)
        self.assertNotIn("workouts", r)
        self.assertIn("hydration", r)

    def test_sidebar_modes_per_preset(self):
        def mode(app, settings):
            return run({"modes": [{"app": app, "settings": settings}]})["modes"][0]
        self.assertEqual(mode("health", {}), "off")  # balanced default: big apps stay one entry
        self.assertEqual(mode("school", {}), "off")
        self.assertEqual(mode("vehicles", {}), "arrow")
        self.assertEqual(mode("disc_golf", {}), "arrow")
        self.assertEqual(mode("health", {"sidebar_subtabs_json": '{"preset":"detailed"}'}), "arrow")
        self.assertEqual(mode("vehicles", {"sidebar_subtabs_json": '{"preset":"clean"}'}), "off")
        self.assertEqual(mode("health", {"sidebar_subtabs_json": '{"preset":"clean","apps":{"health":"arrow"}}'}), "arrow")
        self.assertEqual(mode("health", {"sidebar_subtabs_json": "not json"}), "off")

    def test_view_to_app(self):
        r = run({"views": ["wellness", "medications", "cycle_tracker", "diet_tracker", "school", "tax_center", "taxes", "overview", "accounts"]})["appOfView"]
        self.assertEqual(r, ["health", "health", "health", "health", "school", "taxes", "taxes", None, "accounts"])


if __name__ == "__main__":
    unittest.main()
