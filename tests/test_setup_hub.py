"""Setup Hub: the shared catalog, the live status endpoint and every launcher stay in step.

Run:  cd finance_manager && python3 -m unittest tests.test_setup_hub -v

- static/setup_catalog.js (window.LL_SETUP) is loaded under node (skipped without node).
- backend/setup_status.py is run against a throwaway data dir (never ./data) and must answer for every desktop item,
  from real state, and flip when that state changes.
- Every launch string must point at something that exists: a Settings tab, an app view, a feature wizard, a named fn.
stdlib only. All fixtures are made up.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

_TMP = tempfile.TemporaryDirectory()
os.environ["LIFELEDGER_DATA_DIR"] = _TMP.name  # must be set before backend.db is imported
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from backend import db  # noqa: E402
from backend.setup_status import compute_setup_status  # noqa: E402

db.init_db(False)
NODE = shutil.which("node")

RUNNER = r"""
const fs = require("fs"), vm = require("vm");
global.window = global;
for (const f of process.argv.slice(1)) vm.runInThisContext(fs.readFileSync(f, "utf8"));
const L = window.LL_SETUP, FW = window.LifeLedgerFeatureWizards;
const wizardIds = new Set((FW.listWizards("desktop") || []).map((w) => w.id));
console.log(JSON.stringify({
  items: L.ITEMS, groups: L.GROUPS.map((g) => g.id), states: Object.keys(L.STATES), wizardIds: [...wizardIds],
  wizardIdsMobile: (FW.listWizards("mobile") || []).map((w) => w.id),
  progress: L.progress("desktop", { region: { state: "ok" }, modules: { state: "todo" }, backups: { state: "ok" }, account: { state: "attention" } }),
  labels: ["todo", "ok", "attention", "off", "pending"].map((s) => L.actionLabel(s)),
  launchOff: L.launchFor(L.getItem("garmin"), "off", "desktop"),
  launchTodo: L.launchFor(L.getItem("account"), "todo", "desktop"),
  launchOk: L.launchFor(L.getItem("account"), "ok", "desktop"),
}));
"""


def _catalog() -> dict:
    p = subprocess.run(
        [NODE, "-e", RUNNER, str(ROOT / "static" / "setup_catalog.js"), str(ROOT / "static" / "feature_wizards.js")],
        capture_output=True, text=True, timeout=30,
    )
    assert p.returncode == 0, p.stderr
    return json.loads(p.stdout)


def _block(text: str, start: str) -> str:
    """Source text from `start` to its matching closing brace/bracket line (first line that is just the closer at that indent)."""
    i = text.index(start)
    return text[i:i + 60000]


@unittest.skipUnless(NODE, "node is required to load the shared catalog")
class Catalog(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.c = _catalog()
        cls.items = cls.c["items"]
        cls.views_src = (ROOT / "static" / "views.js").read_text(encoding="utf-8")
        cls.app_src = (ROOT / "static" / "app.js").read_text(encoding="utf-8")

    def test_ids_unique_and_valid(self) -> None:
        ids = [it["id"] for it in self.items]
        self.assertEqual(len(ids), len(set(ids)), "duplicate setup item id")
        for it in self.items:
            self.assertIn(it["group"], self.c["groups"], it["id"])
            self.assertTrue(set(it["platforms"]) <= {"desktop", "mobile"}, it["id"])
            self.assertTrue(it["title"] and it["blurb"], f"{it['id']} needs plain-language text")

    def test_few_essentials(self) -> None:
        ess = [it["id"] for it in self.items if it.get("essential")]
        self.assertTrue(2 <= len(ess) <= 6, f"keep 'recommended' short, got {ess}")

    def test_progress_and_labels(self) -> None:
        self.assertEqual(self.c["progress"], {"done": 2, "total": 4})
        self.assertEqual(self.c["labels"], ["Set up", "Open", "Fix", "Turn on…", "Open"])
        self.assertEqual(self.c["launchOff"], "tab:sections", "an off item must send people to the section switches, never enable it")
        self.assertEqual(self.c["launchTodo"], "fn:easySync")
        self.assertEqual(self.c["launchOk"], "tab:online_account")

    def test_desktop_launch_targets_exist(self) -> None:
        settings_tabs = set(re.findall(r'\["(\w+)", "[^"]*", "[^"]+"\]', _block(self.views_src, "const SETTINGS_GROUPS = [")))
        titles_block = _block(self.app_src, "  const TITLES = {")
        views = set(re.findall(r"^    (\w+): \[", titles_block, re.M))
        fns = set(re.findall(r"^    (\w+): ", _block(self.app_src, "  const SETUP_FNS = {")[:3000], re.M))
        wizards = set(self.c["wizardIds"])
        for it in self.items:
            if "desktop" not in it["platforms"]:
                continue
            spec = it["desktop"]
            for key in ("launch", "open"):
                kind, _, rest = spec[key].partition(":")
                a = rest.split(":")[0]
                where = f"{it['id']}.{key}={spec[key]}"
                if kind == "tab":
                    self.assertIn(a, settings_tabs, where)
                elif kind == "view":
                    self.assertIn(a, views, where)
                elif kind == "wizard":
                    self.assertIn(a, wizards, where)
                elif kind == "fn":
                    self.assertIn(a, fns, where)
                elif kind == "external":
                    self.assertEqual(a, "server", where)
                else:
                    self.fail(f"unknown launch kind in {where}")

    def test_mobile_launch_targets_exist(self) -> None:
        mob = (ROOT / "mobile" / "app.js").read_text(encoding="utf-8")
        subs = set(re.findall(r'if \(sub === "(\w+)"\)', mob))
        # a phone tab is either listed in ALL_MOBILE_TABS or rendered by render() (workouts is the latter)
        tabs = set(re.findall(r'^\s*\["(\w+)", "[^"]*", "[^"]*"', _block(mob, "const ALL_MOBILE_TABS"), re.M)) | set(re.findall(r'\bt === "(\w+)" \?', mob))
        fns = set(re.findall(r"^    (\w+): ", _block(mob, "  const SETUP_FNS_M = {")[:3500], re.M))
        wizards = set(self.c["wizardIdsMobile"])
        for it in self.items:
            if "mobile" not in it["platforms"]:
                self.assertNotIn("mobile", it, f"{it['id']} is desktop only but has a phone launch target")
                continue
            self.assertIn("mobile", it, f"{it['id']} is on the phone but has no phone launch target")
            for key in ("launch", "open"):
                kind, _, rest = it["mobile"][key].partition(":")
                a = rest.split(":")[0]
                where = f"{it['id']}.mobile.{key}={it['mobile'][key]}"
                if kind == "more":
                    self.assertIn(a, subs, where)
                elif kind == "tab":
                    self.assertIn(a, tabs, where)
                elif kind == "wizard":
                    self.assertIn(a, wizards, where)
                elif kind == "fn":
                    self.assertIn(a, fns, where)
                else:
                    self.fail(f"unknown phone launch kind in {where}")

    def test_phone_and_desktop_agree_on_essentials(self) -> None:
        ess = {it["id"] for it in self.items if it.get("essential")}
        self.assertTrue(all("mobile" in it["platforms"] and "desktop" in it["platforms"] for it in self.items if it["id"] in ess), "recommended items must exist on both platforms")

    def test_hub_tab_kept_its_id(self) -> None:
        # Old links (data-settings-tab="region_setup", saved group order) must keep working after the relabel.
        self.assertIn('["region_setup", "🧭", "Setup Hub"]', self.views_src)


class Status(unittest.TestCase):
    def setUp(self) -> None:
        # one shared throwaway DB: every test starts from the same brand-new-user baseline
        db.update_settings({"region_preset": "", "feature_mail_enabled": "false", "disabled_sections": ",".join(db.DEFAULT_NEW_USER_DISABLED_SECTIONS)})
        with db.get_conn() as conn:
            conn.execute("DELETE FROM import_logs")

    def status(self) -> dict:
        with db.get_conn() as conn:
            return compute_setup_status(conn)["items"]

    @unittest.skipUnless(NODE, "node is required to load the shared catalog")
    def test_answers_every_desktop_item(self) -> None:
        items = self.status()
        want = {it["id"] for it in _catalog()["items"] if "desktop" in it["platforms"]}
        self.assertEqual(set(items), want, "backend/setup_status.py and static/setup_catalog.js disagree on item ids")
        valid = set(_catalog()["states"])
        for k, v in items.items():
            self.assertIn(v["state"], valid, k)

    def test_flips_with_real_state(self) -> None:
        before = self.status()
        self.assertEqual(before["region"]["state"], "todo")
        self.assertEqual(before["imports"]["state"], "todo")
        self.assertEqual(before["mail"]["state"], "off")
        self.assertEqual(before["modules"]["state"], "todo")

        db.update_settings({"region_preset": "us", "feature_mail_enabled": "true", "disabled_sections": ""})
        with db.get_conn() as conn:
            conn.execute("INSERT INTO import_logs (filename, format, imported_count) VALUES ('made_up.csv', 'csv', 3)")
        after = self.status()
        self.assertEqual(after["region"]["state"], "ok")
        self.assertEqual(after["imports"]["state"], "ok")
        self.assertIn("1 file", after["imports"]["detail"])
        self.assertEqual(after["mail"]["state"], "todo", "mail on but no mailbox yet is 'not set up', not 'configured'")
        self.assertEqual(after["modules"]["state"], "ok")

    def test_off_items_follow_their_switch_and_never_enable_anything(self) -> None:
        db.update_settings({"disabled_sections": "medications,school,vehicles,running,disc_golf"})
        s = self.status()
        for k in ("meds", "school", "vehicles", "garmin", "disc_golf"):
            self.assertEqual(s[k]["state"], "off", k)
        # reading status must not change a single setting
        with db.get_conn() as conn:
            cur = db.get_settings(conn)
        self.status()
        with db.get_conn() as conn:
            self.assertEqual(db.get_settings(conn), cur)

    def test_pending_items_are_left_to_the_page(self) -> None:
        s = self.status()
        for k in ("twofa", "shortcuts", "server_admin"):
            self.assertEqual(s[k]["state"], "pending", k)


if __name__ == "__main__":
    unittest.main()
