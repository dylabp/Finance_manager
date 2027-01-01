"""#143 + #144: Life Hub Overview is the Overview tab of My Day, Planner is a tab of Tasks & Planner.

The pure rules (catalog, route fallback) run in node against static/module_catalog.js; the rest are source checks so an old
sidebar entry or a dropped phone tab cannot come back unnoticed."""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NODE = shutil.which("node")

HARNESS = """
const M = require(process.argv[2]);
const out = {};
const ctx = (s) => M.ctxFromSettings(s || {});
out.fallback = M.fallbackView();
out.myDay = M.APPS.filter((a) => a.key === "my_day").map((a) => ({ locked: !!(a.master && a.master.locked), subs: a.subs.map((s) => s.key), views: a.views }))[0];
out.lifeHubApp = M.APPS.some((a) => a.key === "complete_overview" || a.key === "planner");
out.tasksSubs = M.APPS.find((a) => a.key === "tasks").subs.map((s) => s.key);
out.tasksViews = M.APPS.find((a) => a.key === "tasks").views;
out.myDayOff = M.appVisible("my_day", ctx({ disabled_sections: "my_day" }));
out.oldRoute = M.resolveRoute({ view: "complete_overview", tab: "" }, ctx({}));
out.plannerOff = M.resolveRoute({ view: "planner", tab: "" }, ctx({ disabled_sections: "planner" }));
out.onlyPlanner = M.visibleSubs("tasks", ctx({ disabled_sections: "reminders,routines" })).filter((s) => s.nav !== false).map((s) => s.key);
out.allOff = M.appVisible("tasks", ctx({ disabled_sections: "reminders,routines,planner" }));
out.planner = M.appOfMobileTab("planner");
out.mobilePlannerOff = M.mobileOn("planner", ctx({ disabled_sections: "planner" }));
out.mobilePlannerOn = M.mobileOn("planner", ctx({}));
console.log(JSON.stringify(out));
"""


def run_catalog() -> dict:
    with tempfile.TemporaryDirectory() as d:
        h = Path(d) / "h.js"
        h.write_text(HARNESS, encoding="utf-8")
        p = subprocess.run([NODE, str(h), str(ROOT / "static" / "module_catalog.js")], capture_output=True, text=True, timeout=60)
        if p.returncode:
            raise AssertionError(p.stderr)
        return json.loads(p.stdout)


@unittest.skipUnless(NODE, "node not installed")
class MyDayTasksPlannerMergeTests(unittest.TestCase):
    def test_my_day_is_default_home_with_today_and_overview(self):
        r = run_catalog()
        self.assertEqual(r["fallback"], "my_day")
        self.assertFalse(r["myDay"]["locked"])  # #147: My Day can be switched off
        self.assertEqual(r["myDay"]["subs"], ["today", "overview"])
        self.assertIn("complete_overview", r["myDay"]["views"])
        self.assertFalse(r["myDayOff"])  # off means off; the start page falls back (see test_start_page.py)
        self.assertFalse(r["lifeHubApp"])  # no standalone Life Hub or Planner app in the registry
        self.assertEqual(r["oldRoute"]["view"], "complete_overview")  # app.js maps it to My Day > Overview before rendering
        self.assertFalse(r["oldRoute"]["changed"])

    def test_planner_is_a_tab_of_tasks_and_planner(self):
        r = run_catalog()
        self.assertEqual(r["tasksSubs"][:3], ["reminders", "planner", "routines"])  # then the hidden Home Upkeep entry
        self.assertIn("planner", r["tasksViews"])
        self.assertEqual(r["planner"], {"app": "tasks", "sub": "planner"})
        # Planner alone keeps the app in the sidebar; switching it off falls back to the next tab that is on
        self.assertEqual(r["onlyPlanner"], ["planner"])
        self.assertEqual(r["plannerOff"]["view"], "reminders")
        self.assertTrue(r["plannerOff"]["changed"])
        self.assertFalse(r["allOff"])
        self.assertFalse(r["mobilePlannerOff"])
        self.assertTrue(r["mobilePlannerOn"])

    def test_sidebar_has_one_entry_each(self):
        html = (ROOT / "static" / "index.html").read_text(encoding="utf-8")
        self.assertNotIn('data-view="complete_overview"', html)
        self.assertNotIn('data-view="planner"', html)
        self.assertIn('data-view="my_day"', html)
        self.assertEqual(len(re.findall(r'data-view="my_day"', html)), 1)

    def test_default_start_view_is_my_day_and_old_value_still_routes(self):
        db = (ROOT / "backend" / "db.py").read_text(encoding="utf-8")
        self.assertIn('"default_start_view": "my_day"', db)
        app = (ROOT / "static" / "app.js").read_text(encoding="utf-8")
        self.assertIn('state.view === "complete_overview") { state.view = "my_day"; state.myDayTab = "overview"; }', app)
        views = (ROOT / "static" / "views.js").read_text(encoding="utf-8")
        self.assertIn('const _DEAD_HOME_KEYS = new Set(["complete_overview"', views)

    def test_every_life_hub_block_survives_in_the_overview_tab(self):
        views = (ROOT / "static" / "views.js").read_text(encoding="utf-8")
        i = views.index("function renderMyDayOverview(data)")
        body = views[i:views.index("16. DISC GOLF", i)]
        for marker in ("Net Worth", "This Week Net", "Credit &amp; BNPL", "Safe to Spend", "co-nw-chart", "Upcoming Bills",
                       "Credit Monitoring", "Subscriptions &amp; Auto-Bills", "Active Goals", "Upcoming Assignments",
                       "Next 7 Days Work Shifts", "School Snapshot", "Garage &amp; Maintenance", "Upkeep &amp; Appointments",
                       "Pinned &amp; Recent Notes", "Disc Golf Pulse", "Wellness Snapshot", "Running Log"):
            self.assertIn(marker, body, marker)
        self.assertNotIn("☀ Today</div>", body)  # the duplicate Today card is gone (it is the Today tab)

    def test_phone_tasks_bar_lists_planner_and_today_has_overview(self):
        m = (ROOT / "mobile" / "app.js").read_text(encoding="utf-8")
        i = m.index("function renderTasksHubBar(")
        self.assertIn('data-m-tab="planner"', m[i:i + 900])
        self.assertIn('t === "planner" ? renderTasksHubBar("planner") + renderPlannerTab()', m)
        self.assertIn('data-m-today-seg="overview"', m)
        self.assertIn("Financial Glimpse", m)  # moved to the phone Overview, not dropped
        self.assertIn("Due Soon (7d)", m)


if __name__ == "__main__":
    unittest.main()
