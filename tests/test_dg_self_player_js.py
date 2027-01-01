"""Disc golf: the account owner is ONE player ("You"), never also their username / display name / an imported spelling (issue #145).

Covers the shared rules in static/community.js (`selfNameSet`, `isSelfName`, `foldSelfPlayers`, `planSelfCleanup`) and source checks that the
desktop and phone screens use them. All names are made up.

Run:  cd finance_manager && python3 -m unittest tests.test_dg_self_player_js -v      (needs `node`)
"""
from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
COMM = ROOT / "static" / "community.js"

PRELUDE = r"""
const fs = require("fs"), vm = require("vm");
const makeLS = () => { const m = new Map(); return { getItem: (k) => (m.has(k) ? m.get(k) : null), setItem: (k, v) => m.set(k, String(v)), removeItem: (k) => m.delete(k) }; };
const win = { localStorage: makeLS() };
vm.runInNewContext(fs.readFileSync(process.argv[2], "utf8"), { window: win, console, setTimeout, clearTimeout, Date, JSON, Math, Set, Map, Promise, Number, String, Object, Array, isFinite, RegExp }, { filename: "community.js" });
const C = win.LifeLedgerCommunity;
const ME = C.meContext({ username: "sam", display_name: "Sam R" });
const solo = (id, round_id, name, is_me) => ({ id, round_id, player_name: name, is_me, is_team: 0, team_members_json: "[]" });
const team = (id, round_id, name, members, is_me = 0) => ({ id, round_id, player_name: name, is_me, is_team: 1, team_members_json: JSON.stringify(members) });
const out = (v) => console.log(JSON.stringify(v));
"""


def run_js(body: str):
    node = shutil.which("node")
    if not node:
        raise unittest.SkipTest("node is not installed")
    with tempfile.TemporaryDirectory() as td:
        f = Path(td) / "t.js"
        f.write_text(PRELUDE + "\n" + body, encoding="utf-8")
        r = subprocess.run([node, str(f), str(COMM)], capture_output=True, text=True, timeout=60)
    if r.returncode != 0:
        raise AssertionError(f"node failed:\n{r.stderr}\n{r.stdout}")
    return json.loads(r.stdout.strip().splitlines()[-1])


class SelfNameSet(unittest.TestCase):
    def test_account_names_and_aliases(self):
        r = run_js("""
const S = C.selfNameSet(ME, [], []);
out({ you: C.isSelfName("You", S), me: C.isSelfName(" ME ", S), user: C.isSelfName("Sam", S), disp: C.isSelfName("sam r", S),
      friend: C.isSelfName("Sammy Lee", S), first: C.isSelfName("Sam Other", S) });""")
        self.assertTrue(r["you"] and r["me"] and r["user"] and r["disp"])
        self.assertFalse(r["friend"], "a close spelling must not match (strict)")
        self.assertFalse(r["first"], "a friend who shares a first name must not match")

    def test_saved_me_person_counts(self):
        r = run_js("""
const S = C.selfNameSet(C.meContext({ username: "acct" }), [], [{ id: 1, name: "Robin", is_me: 1, is_active: 1 }, { id: 2, name: "Pat", is_me: 0, is_active: 1 }]);
out({ robin: C.isSelfName("robin", S), pat: C.isSelfName("Pat", S) });""")
        self.assertTrue(r["robin"])
        self.assertFalse(r["pat"])

    def test_history_majority_rule(self):
        r = run_js("""
const many = [solo(1, 1, "Robin", 1), solo(2, 2, "Robin", 1), solo(3, 3, "Robin", 1)];
const once = [solo(4, 4, "Lee", 1)];                                  // flagged once only: not enough
const mixed = [solo(5, 5, "Kim", 1), solo(6, 6, "Kim", 1), solo(7, 7, "Kim", 0), solo(8, 8, "Kim", 0), solo(9, 9, "Kim", 0)];  // 2 of 5: a friend
const S = C.selfNameSet(C.meContext({ username: "acct" }), many.concat(once, mixed), []);
out({ robin: C.isSelfName("Robin", S), lee: C.isSelfName("Lee", S), kim: C.isSelfName("Kim", S) });""")
        self.assertTrue(r["robin"])
        self.assertFalse(r["lee"])
        self.assertFalse(r["kim"])


class FoldPlayers(unittest.TestCase):
    def test_self_entries_become_one_you(self):
        r = run_js("""
const S = C.selfNameSet(ME, [], []);
const list = [{ name: "Alex", is_me: 0 }, { name: "Sam", is_me: 0, color_hex: "#123456" }, { name: "You", is_me: 1 }, { name: "Jo" }];
out(C.foldSelfPlayers(list, S));""")
        self.assertEqual([p["name"] for p in r], ["Alex", "You", "Jo"])
        self.assertEqual(r[1]["is_me"], 1)
        self.assertEqual(r[1]["color_hex"], "#123456", "keeps the first self entry's details")

    def test_no_self_entry_adds_nothing(self):
        r = run_js("""
const S = C.selfNameSet(ME, [], []);
out(C.foldSelfPlayers([{ name: "Alex" }, { name: "Jo" }], S));""")
        self.assertEqual([p["name"] for p in r], ["Alex", "Jo"])


class CleanupPlan(unittest.TestCase):
    DATA = """
const people = [{ id: 1, name: "Sam", is_me: 0, is_active: 1 }, { id: 2, name: "Alex", is_me: 0, is_active: 1 }];
const scores = [
  solo(10, 1, "Sam", 1), solo(11, 1, "Alex", 0),
  solo(12, 2, "Sam", 1), solo(13, 2, "You", 1),
  team(14, 3, "Sam + Alex", ["Sam", "Alex"], 0), solo(15, 3, "Jo", 0),
  solo(16, 4, "sam", 0),
];
"""

    def test_plan(self):
        r = run_js(self.DATA + """
const S = C.selfNameSet(ME, scores, people);
const P = C.planSelfCleanup({ scores, savedPeople: people }, S);
out(P);""")
        self.assertEqual(r["markMePeopleIds"], [1], "saved Sam becomes Me; Alex is left alone")
        upd = {u["id"]: u for u in r["scoreUpdates"]}
        self.assertEqual(upd[10]["player_name"], "You")
        self.assertEqual(upd[10]["is_me"], 1)
        self.assertNotIn(11, upd, "another player is never touched")
        self.assertEqual(upd[14]["player_name"], "You + Alex")
        self.assertEqual(json.loads(upd[14]["team_members_json"]), ["You", "Alex"])
        self.assertEqual(upd[14]["is_me"], 1)
        self.assertEqual(upd[16]["player_name"], "You")
        self.assertEqual(upd[16]["is_me"], 1, "a self-named row that was not flagged is flagged")
        self.assertNotIn(15, upd)

    def test_round_with_two_me_rows_is_skipped_and_reported(self):
        r = run_js(self.DATA + """
const S = C.selfNameSet(ME, scores, people);
out(C.planSelfCleanup({ scores, savedPeople: people }, S));""")
        self.assertIn("2", [str(x) for x in r["conflicts"]])
        touched = {u["id"] for u in r["scoreUpdates"]}
        self.assertNotIn(12, touched)
        self.assertNotIn(13, touched)

    def test_idempotent_and_never_clears_is_me(self):
        r = run_js(self.DATA + """
const S = C.selfNameSet(ME, scores, people);
const P = C.planSelfCleanup({ scores, savedPeople: people }, S);
// apply it, then plan again
P.scoreUpdates.forEach((u) => { const row = scores.find((s) => s.id === u.id); Object.assign(row, { player_name: u.player_name, is_me: u.is_me }); if (u.team_members_json) row.team_members_json = u.team_members_json; });
P.markMePeopleIds.forEach((id) => { people.find((p) => p.id === id).is_me = 1; });
const S2 = C.selfNameSet(ME, scores, people);
const P2 = C.planSelfCleanup({ scores, savedPeople: people }, S2);
out({ again: P2.scoreUpdates.filter((u) => u.id !== 12 && u.id !== 13), people: P2.markMePeopleIds, anyClears: P.scoreUpdates.some((u) => u.is_me !== 1) });""")
        self.assertEqual(r["again"], [])
        self.assertEqual(r["people"], [])
        self.assertFalse(r["anyClears"])

    def test_cali_marker_is_kept(self):
        r = run_js("""
const scores = [solo(1, 1, "Sam (Cali)", 1), solo(2, 2, "Sam", 1), solo(3, 3, "Sam", 1)];
const S = C.selfNameSet(ME, scores, []);
out(C.planSelfCleanup({ scores, savedPeople: [] }, S).scoreUpdates.map((u) => [u.id, u.player_name]));""")
        self.assertIn([1, "You (Cali)"], r)
        self.assertIn([2, "You"], r)


class ScreensUseTheSharedRules(unittest.TestCase):
    """The screens must go through the shared rules (a regression here brings the second "Dylan" chip back)."""

    DESK = (ROOT / "static" / "app.js").read_text(encoding="utf-8")
    MOBILE = (ROOT / "mobile" / "app.js").read_text(encoding="utf-8")

    def test_desktop_new_round_cleans_up_first_and_blocks_a_double_me(self):
        self.assertIn("deskNormalizeSelf().catch(() => 0).then(() => openDiscRoundModalImpl(null))", self.DESK)
        self.assertIn("foldSelfPlayers(dgData.saved_people || [], selfSetRm)", self.DESK)
        self.assertIn("You're on this card twice", self.DESK)

    def test_received_rounds_store_the_recipient_as_you(self):
        # desktop used to write the Social display name ("Dylan"), the phone already wrote "You"
        self.assertNotIn("sc.is_recipient ? (myProf.display_name || sc.player_name)", self.DESK)
        self.assertNotIn("idx === _recIdx ? (myProf.display_name || sc.player_name)", self.DESK)
        self.assertIn('sc.is_recipient ? "You"', self.DESK)
        self.assertIn('idx === _recIdx ? "You"', self.DESK)

    def test_phone_pickers_fold_my_names(self):
        self.assertIn("mobileNormalizeSelf().catch(() => 0).then(() => openDgStartLiveSheetImpl())", self.MOBILE)
        self.assertIn("mobileNormalizeSelf().catch(() => 0).then(() => openDiscRoundSheetImpl(null))", self.MOBILE)
        self.assertIn("knownPpl.filter((p) => p.name && !isSelfL(p.name) && !isFriendNm(p.name))", self.MOBILE)
        self.assertIn('const meDefault = "You";', self.MOBILE)
        self.assertIn("You're on this card twice", self.MOBILE)

    def test_udisc_import_sends_the_strict_set(self):
        self.assertIn("me_aliases: Array.from(deskSelfSet())", self.DESK)
        self.assertIn("CommImp.isSelfName(t, selfSetImp)", self.MOBILE)

    def test_friends_are_never_folded_into_me(self):
        # only typed guests are mapped to You; a Social friend with my first name stays a friend (no auto-linking by spelling)
        self.assertIn('addPlayerName(isSelfL(nm) ? "You" : nm);', self.MOBILE)
        self.assertNotIn("addPlayerName(isSelfL(", self.MOBILE.split("document.querySelectorAll(\"[data-dgl-soc]\")")[1].split("dgl-cancel")[0])


if __name__ == "__main__":
    unittest.main()
