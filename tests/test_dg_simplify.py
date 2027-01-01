"""Disc golf simplification (#135): no auto-linking of typed names, Stats + Analytics as one tab, DG settings moved into Settings,
Made in Basket closes the hole, Essentials live round.

The behaviour checks run the REAL code (community.js, and the two pure helpers pulled out of mobile/app.js) in node.
All names are made up.

Run:  cd finance_manager && python3 -m unittest tests.test_dg_simplify -v      (needs `node`)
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
COMM = ROOT / "static" / "community.js"
MOBILE = (ROOT / "mobile" / "app.js").read_text(encoding="utf-8")
DESK_APP = (ROOT / "static" / "app.js").read_text(encoding="utf-8")
VIEWS = (ROOT / "static" / "views.js").read_text(encoding="utf-8")
DB = (ROOT / "backend" / "db.py").read_text(encoding="utf-8")


def _fn_source(src: str, header: str) -> str:
    """Source of one function whose first line starts with `header` (brace matched; strings here hold no braces)."""
    a = src.index(header)
    i = src.index("{", a)
    depth = 0
    for j in range(i, len(src)):
        ch = src[j]
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return src[a:j + 1]
    raise AssertionError("unbalanced " + header)


def run_node(body: str, extra: str = ""):
    node = shutil.which("node")
    if not node:
        raise unittest.SkipTest("node is not installed")
    prelude = r"""
const fs = require("fs"), vm = require("vm");
const makeLS = () => { const m = new Map(); return { getItem: (k) => (m.has(k) ? m.get(k) : null), setItem: (k, v) => m.set(k, String(v)), removeItem: (k) => m.delete(k) }; };
const win = { localStorage: makeLS() };
const ctx = vm.createContext({ window: win, console, setTimeout, clearTimeout, Date, JSON, Math, Set, Map, Promise, Number, String, Object, Array, isFinite, RegExp });
vm.runInContext(fs.readFileSync(process.argv[2], "utf8"), ctx, { filename: "community.js" });
const C = win.LifeLedgerCommunity;
const out = (v) => console.log(JSON.stringify(v));
"""
    with tempfile.TemporaryDirectory() as td:
        f = Path(td) / "t.js"
        f.write_text(prelude + "\n" + extra + "\n" + body, encoding="utf-8")
        r = subprocess.run([node, str(f), str(COMM)], capture_output=True, text=True, timeout=60)
    if r.returncode != 0:
        raise AssertionError(f"node failed:\n{r.stderr}\n{r.stdout}")
    return json.loads(r.stdout.strip().splitlines()[-1])


class NoAutoLinking(unittest.TestCase):
    MEMBERS = "const members = [{ user_id: 11, username: 'tarin', display_name: 'Tarin R' }, { user_id: 12, username: 'samw', display_name: 'Sam W' }];"

    def test_typed_name_is_never_matched_by_spelling(self):
        r = run_node("""
C.linkPlayer('Sam', members[1]);          // explicitly picked as a Social friend
out({
  exact: (C.getLinkedMember('Sam') || {}).user_id || null,
  typo: (C.getLinkedMember('Samm') || {}).user_id || null,
  typed_real_username: (C.getLinkedMember('tarin') || {}).user_id || null,
  opt_in_fuzzy: (C.getLinkedMember('Samm', { fuzzy: true }) || {}).user_id || null,
});""", self.MEMBERS)
        self.assertEqual(r["exact"], 12)
        self.assertIsNone(r["typo"], "a misspelt name must not link")
        self.assertIsNone(r["typed_real_username"], "typing someone's username must not link")

    def test_only_picked_friends_receive_the_round(self):
        r = run_node("""
C.linkPlayer('Sam', members[1]);          // picked
const sent = [];
const rd = { date: '2026-01-01', course_name: 'Test Park', scores: [
  { player_name: 'You', is_me: 1, total_score: 50, hole_scores: '' },
  { player_name: 'Tarin', is_me: 0, total_score: 55, hole_scores: '' },   // typed, never linked
  { player_name: 'Sam', is_me: 0, total_score: 52, hole_scores: '' },
] };
C.autoShareRound(rd, { members, myUserId: 1, me: null, guess: true, send: async (p) => { sent.push(p.to_user_id); return { ok: true }; } })
  .then((res) => out({ sent, summary: res.sent, unmatched: res.unmatched, ambiguous: res.ambiguous }));""", self.MEMBERS)
        self.assertEqual(r["sent"], [12], "only the picked friend gets the round, even with guess:true")
        self.assertEqual(r["unmatched"], [])
        self.assertEqual(r["ambiguous"], [])

    def test_guessing_helpers_are_gone(self):
        r = run_node("out(Object.keys(C).filter((k) => ['matchMember','matchPlayers','autoLinkPlayers','shareRoundToMember'].includes(k)));")
        self.assertEqual(r, [])

    def test_no_auto_link_settings_or_ui(self):
        for name, src in (("mobile", MOBILE), ("desktop app", DESK_APP), ("desktop views", VIEWS)):
            self.assertNotIn("dg_auto_link_social", src, name)
            self.assertNotIn("social_auto_guess_names", src, name)
            self.assertNotIn("_runMobileAutoLinkSocial", src, name)
            self.assertNotIn("_llAutoLinkSocialPlayers", src, name)
            self.assertNotIn("askWhoIsThis", src, name)
            self.assertNotIn("askMobileWhoIsThis", src, name)
        self.assertNotIn("social_auto_guess_names", DB)
        # People tab: no Link / Aliases / Open Social / Social profile / Compare buttons
        people = MOBILE[MOBILE.index('if (sub === "dg_people") {'):MOBILE.index('if (sub === "dg_pbs" && statsView === "analytics")')]
        for needle in ("btn-m-bulk-link-ppl", "btn-m-soc-feed", "data-m-soc-profile", "data-m-soc-cmp", "data-m-dg-blink"):
            self.assertNotIn(needle, people)
        d_people = VIEWS[VIEWS.index('(tab === "people" || tab === "social")'):VIEWS.index('tab === "analytics"')]
        for needle in ("data-dg-bulk-link", "data-open-community", "Social profile", "Link Social"):
            self.assertNotIn(needle, d_people)


class NavigationCleanup(unittest.TestCase):
    def test_phone_tab_strip(self):
        a = MOBILE.index("const headerStrip = `${LLMSubtabs.html([")
        strip = MOBILE[a:a + 900]
        for gone in ("dg_analytics", "dg_settings"):
            self.assertNotIn(f'dgTab("{gone}"', strip)
        for kept in ("dg_rounds", "dg_courses", "dg_people", "dg_bag", "dg_pbs"):
            self.assertIn(f'dgTab("{kept}"', strip)

    def test_old_phone_tab_keys_still_land_somewhere(self):
        self.assertIn('state.tab === "dg_analytics") { state.tab = "dg_pbs"; state.dgStatsSeg = "analytics"; }', MOBILE)
        self.assertIn('state.tab === "dg_settings") { state.tab = "more"; state.moreSub = "disc_golf"; }', MOBILE)
        self.assertRegex(MOBILE, r'if \(sub === "disc_golf"\)')           # the page they now open
        self.assertIn('data-more-sub="disc_golf"', MOBILE)

    def test_stats_switch_has_both_views(self):
        self.assertIn('data-m-dgstats-seg="pbs"', MOBILE)
        self.assertIn('data-m-dgstats-seg="analytics"', MOBILE)
        self.assertIn("const statsSeg = `", VIEWS)
        a = VIEWS.index("function renderDiscGolf(")
        bar = VIEWS[VIEWS.index('<div class="subtabs"', a):VIEWS.index("</div>", VIEWS.index('<div class="subtabs"', a))]
        self.assertNotIn('data-dg-tab="settings"', bar)
        self.assertIn(">Stats</button>", bar)
        self.assertNotIn(">Analytics</button>", bar)     # Analytics is inside the Stats switch, not a tab of its own

    def test_desktop_settings_page_exists(self):
        self.assertIn('["disc_golf", "🥏", "Disc Golf"]', VIEWS)
        self.assertRegex(VIEWS, r'tab === "disc_golf"\s*\n\s*\? \(\(\) => \{')
        self.assertIn('data-dg-set-key="${k}"', VIEWS)

    def test_rounds_screen_has_no_filters_or_import(self):
        rounds = MOBILE[MOBILE.index("const visibleRounds = rounds;"):MOBILE.index("function renderRunningTab(")]
        for needle in ("btn-dg-rfilter", 'data-open-imp="udisc"', "dg-ftags"):
            self.assertNotIn(needle, rounds)
        for needle in ("data-dg-round-filter", "data-dg-hole-filter"):
            self.assertNotIn(needle, VIEWS)
            self.assertNotIn(needle, DESK_APP)


HELPERS = "\n".join([
    'const DG_BASKET_LIE = "In Basket ✓";',
    _fn_source(MOBILE, "function _dgHoleHoled(rd, hNum)"),
    _fn_source(MOBILE, "function _dgMissingCardmates(rd)"),
])


class LiveRound(unittest.TestCase):
    def test_holed_detection(self):
        r = run_node("""
const rd = { shot_log: [
  { hole: 1, stroke: 1, lie: 'Tee Shot' }, { hole: 1, stroke: 2, lie: 'In Basket ✓' },
  { hole: 2, stroke: 1, lie: 'Tee Shot' },
  { hole: 3, stroke: 1, lie: 'In Basket ✓', is_mulligan: true },   // a mulligan never closes a hole
] };
out([1, 2, 3, 4].map((h) => _dgHoleHoled(rd, h)));""", HELPERS)
        self.assertEqual(r, [True, False, False, False])

    def test_missing_cardmates(self):
        r = run_node("""
const rd = { holes_count: 3, players: [
  { name: 'You', is_me: true, scores: [3, 4, null] },
  { name: 'Sam', scores: [3, null, null], skips: [false, false, false] },
  { name: 'Lee', scores: [null, null, null], skips: [true, false, false] },   // skipped hole 1 on purpose
] };
out(_dgMissingCardmates(rd));""", HELPERS)
        self.assertEqual(r, {"1": ["Sam", "Lee"]})      # hole 1: Sam has a score, Lee skipped on purpose; hole 3 is not scored by me yet

    def test_solo_round_has_nothing_to_nag_about(self):
        r = run_node("out(_dgMissingCardmates({ holes_count: 2, players: [{ name: 'You', is_me: true, scores: [3, 3] }] }));", HELPERS)
        self.assertEqual(r, {})

    def test_made_in_basket_wiring(self):
        a = MOBILE.index("const recordShot = (opts = {}) =>")
        rec = MOBILE[a:a + 6000]
        self.assertIn("_dgHoleHoled(rd, hNum)", rec)           # locked once the hole is holed
        self.assertIn("opts.afterLog", rec)
        hole_out = MOBILE[MOBILE.index('const holeOutBtn = document.getElementById("dgl-hole-out");'):MOBILE.index('const deleteHoleShot')]
        self.assertIn("rd.hole_idx = hIdx + 1", hole_out)      # advances
        self.assertIn("openRoundCompleteSheet", hole_out)      # summary after the last hole
        self.assertIn('id="dgl-undo-basket"', MOBILE)          # explicit way back in

    def test_essentials_setting(self):
        self.assertIn('"dg_live_essentials": "true"', DB)
        self.assertIn("function _dgEssentialsOn()", MOBILE)
        self.assertIn('data-dgl-vmode="more"', MOBILE)
        self.assertIn('id="dgl-ess-off"', MOBILE)
        # the setting is in Settings on both platforms
        self.assertIn('row("dg_live_essentials"', VIEWS)
        self.assertIn('mRow("dg_live_essentials"', MOBILE)


if __name__ == "__main__":
    unittest.main()
