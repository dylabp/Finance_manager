"""Phone subtab bar (mobile/subtabs.js = window.LLMSubtabs): in-app view switches are an underlined bar, never `.m-chip` / `.m-seg`.

Run:  cd finance_manager && python3 -m unittest tests.test_mobile_subtabs -v
Static checks on mobile/*.js plus the real component under node (skipped if node is missing). Made-up data only.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MOBILE = ROOT / "mobile"
NODE = shutil.which("node")

# Attributes that switch a view inside an app. A button carrying one must come from LLMSubtabs, not a chip/segment.
NAV_ATTRS = [
    "data-msch-sub", "data-m-veh-seg", "data-m-well-seg", "data-m-money-seg", "data-m-inv-seg", "data-mw-seg",
    "data-m-mt-chip", "data-mcomm-tab", "data-mcomm-psub", "data-m-setup-seg", "data-msa-tab",
]
BUTTON = re.compile(r"<button\b[^>]*>", re.S)


def _sources():
    return {p.name: p.read_text(encoding="utf-8") for p in sorted(MOBILE.glob("*.js"))}


class SubtabMarkupRules(unittest.TestCase):
    def test_no_chip_or_seg_button_carries_a_nav_attribute(self):
        bad = []
        for name, src in _sources().items():
            for m in BUTTON.finditer(src):
                tag = m.group(0)
                if not re.search(r'class="[^"]*\bm-chip\b|class="(?:\$\{[^}]*\}|active|)*"', tag) and "m-chip" not in tag:
                    continue
                for a in NAV_ATTRS:
                    if a in tag:
                        bad.append(f"{name}: {a} on a chip button")
        # Fallback chip rows (older cached shell) in work_mobile.js / server_admin_mobile.js are allowed on purpose.
        bad = [b for b in bad if not b.startswith(("work_mobile.js", "server_admin_mobile.js"))]
        self.assertEqual(bad, [])

    def test_dg_and_running_headers_use_the_bar(self):
        app = _sources()["app.js"]
        for label in ("Disc Golf views", "Running views"):
            self.assertIn(f'label: "{label}"', app)
        self.assertNotIn('class="dg-hub-nav">\n        <div class="m-chip-bar">', app)

    def test_component_is_loaded_before_its_users_and_cached_offline(self):
        html = (MOBILE / "index.html").read_text(encoding="utf-8")
        self.assertIn("/m/subtabs.js", html)
        self.assertLess(html.index("/m/subtabs.js"), html.index("/m/server_admin_mobile.js"))
        self.assertLess(html.index("/m/subtabs.js"), html.index("/m/work_mobile.js"))
        self.assertLess(html.index("/m/subtabs.js"), html.index("/m/app.js"))
        self.assertIn("/m/subtabs.js", (MOBILE / "sw.js").read_text(encoding="utf-8"))


RUNNER = r"""
global.window = {};
global.document = { querySelectorAll: () => [] };
require(process.argv[1]);
const S = window.LLMSubtabs;
const out = {};
out.few = S.html([{ label: "Only" }]);
out.none = S.html([false, null]);
const four = S.html([{ label: "A <b>", attrs: 'data-x="1"', active: true }, false, { label: "B", badge: 3, warn: true }, { label: "C" }, { label: "D" }], { label: "Demo", sticky: true });
out.four = four;
out.three = S.html([{ label: "A" }, { label: "B" }, { label: "C" }]);
out.inset = S.html([{ label: "A" }, { label: "B" }], { inset: true });
out.zeroBadge = S.html([{ label: "A", badge: 0 }, { label: "B", badge: "" }]);
console.log(JSON.stringify(out));
"""


@unittest.skipUnless(NODE, "node not installed")
class SubtabComponent(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        r = subprocess.run([NODE, "-e", RUNNER, str(MOBILE / "subtabs.js")], capture_output=True, text=True, timeout=30)
        assert r.returncode == 0, r.stderr
        cls.out = json.loads(r.stdout)

    def test_needs_two_visible_tabs(self):
        self.assertEqual(self.out["few"], "")
        self.assertEqual(self.out["none"], "")

    def test_escapes_labels_and_skips_falsy_items(self):
        four = self.out["four"]
        self.assertIn("A &lt;b&gt;", four)
        self.assertNotIn("<b>", four)
        self.assertEqual(four.count('role="tab"'), 4)
        self.assertIn('data-x="1"', four)
        self.assertIn('aria-label="Demo"', four)

    def test_active_state_and_modifiers(self):
        four = self.out["four"]
        self.assertEqual(four.count('aria-selected="true"'), 1)
        self.assertIn("m-subtab is-active", four)
        self.assertIn("m-subtabs--sticky", four)
        self.assertNotIn("m-subtabs--fit", four)  # 4+ tabs scroll
        self.assertIn("m-subtabs--fit", self.out["three"])  # <=3 share the width
        self.assertIn("m-subtabs--inset", self.out["inset"])

    def test_badges(self):
        self.assertIn('m-subtab-badge warn">3<', self.out["four"])
        # empty/false badges are dropped; a numeric 0 is a real count and stays
        self.assertEqual(self.out["zeroBadge"].count("m-subtab-badge"), 1)


if __name__ == "__main__":
    unittest.main()
