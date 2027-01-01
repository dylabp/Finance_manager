"""Apps & Modules (static/module_catalog.js): one registry of apps + tabs, the switches behind them, and route safety.

Run:  cd finance_manager && python3 -m unittest discover -s tests -v
Drives the real JS under node (skipped if node is missing). stdlib only, made-up settings only.
"""
from __future__ import annotations

import json
import re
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
const ctx = (s) => M.ctxFromSettings(s || {});
const out = {};
out.apps = M.APPS.map((a) => ({ key: a.key, group: a.group, locked: !!(a.master && a.master.locked), subs: a.subs.map((s) => ({ key: s.key, locked: !!s.locked })) }));
out.groups = M.GROUPS.map((g) => g[0]);
out.mobileMap = M.MOBILE_MAP;
out.route = (q.routes || []).map((r) => M.resolveRoute(r.route, ctx(r.settings)));
out.change = (q.changes || []).map((c) => {
  const r = M.changesFor(ctx(c.settings), c.req);
  const a = M.applyChanges(c.settings || {}, r.changes);
  return { refused: r.refused || null, patch: a.patch, visible: (c.check || []).map((k) => M.appVisible(k, ctx(a.settings))),
    subs: (c.checkSubs || []).map((id) => M.subOn(id.split('.')[0], id.split('.')[1], ctx(a.settings))) };
});
out.mobile = (q.mobile || []).map((m) => M.mobileOn(m.tab, ctx(m.settings)));
out.roundtrip = (q.roundtrip || []).map((c) => {
  let st = c.settings || {};
  const off = M.applyChanges(st, M.changesFor(ctx(st), { app: c.app, on: false }).changes);
  const on = M.applyChanges(off.settings, M.changesFor(ctx(off.settings), { app: c.app, on: true }).changes);
  return { offVisible: M.appVisible(c.app, ctx(off.settings)), onVisible: M.appVisible(c.app, ctx(on.settings)), back: on.settings };
});
console.log(JSON.stringify(out));
"""


def run(query: dict) -> dict:
    p = subprocess.run([NODE, "-e", RUNNER, str(JS)], input=json.dumps(query), capture_output=True, text=True, timeout=30)
    assert p.returncode == 0, p.stderr
    return json.loads(p.stdout)


@unittest.skipUnless(NODE, "node not installed")
class ModuleVisibilityTests(unittest.TestCase):
    def test_registry_shape_and_locked_core(self):
        r = run({})
        keys = [a["key"] for a in r["apps"]]
        self.assertEqual(len(keys), len(set(keys)))
        for a in r["apps"]:
            self.assertIn(a["group"], r["groups"])
            sk = [s["key"] for s in a["subs"]]
            self.assertEqual(len(sk), len(set(sk)), a["key"])
        by = {a["key"]: a for a in r["apps"]}
        for core in ("overview", "transactions", "accounts"):  # My Day can be switched off since #147 (start page falls back)
            self.assertTrue(by[core]["locked"], core)
        # Settings and privacy can never be switched off
        self.assertTrue(all(s["locked"] for s in by["social"]["subs"] if s["key"] in ("privacy", "profile")))

    def test_every_phone_tab_maps_to_a_real_app_and_tab(self):
        r = run({})
        by = {a["key"]: {s["key"] for s in a["subs"]} for a in r["apps"]}
        for tab, m in r["mobileMap"].items():
            self.assertIn(m[0], by, tab)
            if len(m) > 1:
                self.assertIn(m[1], by[m[0]], f"{tab} -> {m}")

    def test_every_phone_tab_is_mapped_or_core(self):
        src = (ROOT / "mobile" / "app.js").read_text(encoding="utf-8")
        block = src[src.index("const ALL_MOBILE_TABS = ["):src.index("const MOBILE_CORE_TABS")]
        tabs = re.findall(r'\["([a-z_0-9]+)", "', block)
        mapped = set(run({})["mobileMap"])
        core = {"today", "divisions", "money", "more", "data"}
        for t in tabs:
            self.assertTrue(t in mapped or t in core, f"phone tab {t} is neither mapped to an app nor core")

    def test_empty_visibility_json_changes_nothing(self):
        r = run({"routes": [
            {"route": {"view": "wellness", "tab": "sleep"}, "settings": {}},
            {"route": {"view": "disc_golf", "tab": "courses"}, "settings": {"module_visibility_json": "{}"}},
            {"route": {"view": "social", "tab": "compare"}, "settings": {"module_visibility_json": "not json"}},
        ]})["route"]
        self.assertFalse(any(x["changed"] for x in r))

    def test_tab_switch_and_route_fallback(self):
        r = run({"changes": [
            {"settings": {}, "req": {"app": "disc_golf", "sub": "courses", "on": False}, "checkSubs": ["disc_golf.courses", "disc_golf.bag"]},
            {"settings": {}, "req": {"app": "health", "sub": "mood", "on": False}, "checkSubs": ["health.mood", "health.sleep"]},
        ]})["change"]
        self.assertEqual(json.loads(r[0]["patch"]["module_visibility_json"])["subs_off"], ["disc_golf.courses"])
        self.assertEqual(r[0]["subs"], [False, True])
        self.assertEqual(r[1]["patch"], {"wellness_mood_enabled": "false"})  # an existing key is reused, not a new one
        self.assertEqual(r[1]["subs"], [False, True])
        routes = run({"routes": [
            {"route": {"view": "disc_golf", "tab": "courses"}, "settings": {"module_visibility_json": json.dumps({"subs_off": ["disc_golf.courses"]})}},
            {"route": {"view": "wellness", "tab": "mood"}, "settings": {"wellness_mood_enabled": "false"}},
            {"route": {"view": "disc_golf", "tab": "rounds"}, "settings": {"disabled_sections": "disc_golf"}},
            {"route": {"view": "social", "tab": "feed"}, "settings": {"feature_social_enabled": "false"}},
        ]})["route"]
        self.assertTrue(routes[0]["changed"] and routes[0]["view"] == "disc_golf" and routes[0]["tab"] != "courses")
        self.assertEqual((routes[1]["view"], routes[1]["tab"]), ("wellness", "metrics"))  # first tab that is on
        self.assertEqual(routes[2]["view"], "my_day")  # app off -> home (My Day unless another start page is chosen)
        self.assertEqual(routes[3]["view"], "my_day")

    def test_main_switch_keeps_tab_choices(self):
        st = {"module_visibility_json": json.dumps({"subs_off": ["disc_golf.courses"]}), "wellness_mood_enabled": "false"}
        r = run({"roundtrip": [{"app": "disc_golf", "settings": st}, {"app": "health", "settings": st}]})["roundtrip"]
        for x in r:
            self.assertFalse(x["offVisible"])
            self.assertTrue(x["onVisible"])
        self.assertEqual(json.loads(r[0]["back"]["module_visibility_json"])["subs_off"], ["disc_golf.courses"])
        self.assertEqual(r[1]["back"]["wellness_mood_enabled"], "false")  # Health off/on never touches Mood's own switch

    def test_merged_app_restores_exactly_the_parts_that_were_on(self):
        st = {"disabled_sections": "spark"}  # Gigs already off
        r = run({"roundtrip": [{"app": "work", "settings": st}]})["roundtrip"][0]
        self.assertFalse(r["offVisible"])
        self.assertEqual(r["back"]["disabled_sections"], "spark")  # Gigs stays off, Shifts and Jobs come back

    def test_locked_and_last_tab_are_refused(self):
        r = run({"changes": [
            {"settings": {}, "req": {"app": "accounts", "on": False}},
            {"settings": {}, "req": {"app": "social", "sub": "privacy", "on": False}},
            {"settings": {"module_visibility_json": json.dumps({"subs_off": ["taxes.center"]})}, "req": {"app": "taxes", "sub": "estimator", "on": False}},
        ]})["change"]
        self.assertEqual([x["refused"] for x in r], ["locked", "locked", "last_tab"])
        self.assertTrue(all(x["patch"] == {} for x in r))

    def test_phone_tab_follows_the_shared_switches(self):
        st = {"module_visibility_json": json.dumps({"subs_off": ["disc_golf.people"]}), "disabled_sections": "vehicles"}
        m = run({"mobile": [{"tab": "dg_people", "settings": st}, {"tab": "dg_bag", "settings": st}, {"tab": "vehicles", "settings": st}, {"tab": "today", "settings": st}, {"tab": "more", "settings": {"disabled_sections": "everything"}}]})["mobile"]
        self.assertEqual(m, [False, True, False, True, True])

    def test_default_setting_is_registered(self):
        self.assertIn('"module_visibility_json": "{}"', (ROOT / "backend" / "db.py").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
