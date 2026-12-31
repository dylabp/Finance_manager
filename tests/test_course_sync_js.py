"""Disc golf course pins & tees: the shared client logic in static/community.js (courseSync + roundPins).

Covers the 3-way course sync (offline edits, admin decisions, edits made while a sync is running), a live round that never writes the
course mid-round, two solo rounds on the same course, and two phones in a collab room (against the REAL sync-server store when the
sibling `life_ledger_server` checkout is present).

Run:  cd finance_manager && python3 -m unittest tests.test_course_sync_js -v      (needs `node`)
All names and coordinates are made up.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
JS_PATH = ROOT / "static" / "community.js"
SERVER_DIR = ROOT.parent / "life_ledger_server"

PRELUDE = r"""
const fs = require("fs"), vm = require("vm");
const src = fs.readFileSync(process.argv[1], "utf8");
const makeLS = () => { const m = new Map(); return { getItem: (k) => (m.has(k) ? m.get(k) : null), setItem: (k, v) => m.set(k, String(v)), removeItem: (k) => m.delete(k) }; };
const win = { localStorage: makeLS() };
vm.runInNewContext(src, { window: win, console, setTimeout, clearTimeout, Date, JSON, Math, Set, Map, Promise, Number, String, Object, Array, isFinite }, { filename: "community.js" });
const C = win.LifeLedgerCommunity, CS = C.courseSync, RP = C.roundPins;
const LAT = 40.0, LNG = -100.0, STEP = 0.0001;      // 0.0001 degrees of latitude is about 11 m
const spot = (n, m = 0) => ({ lat: LAT + n * STEP, lng: LNG + m * STEP });
const pin = (n, m = 0, extra = {}) => ({ ...spot(n, m), par: 3, ...extra });
const clone = (o) => JSON.parse(JSON.stringify(o));
const put = (obj, k, item) => {
  const [hk, kind, key] = k.split("|"); const h = obj[hk] || (obj[hk] = {});
  if (kind === "pin") { h.pins = h.pins || {}; h.pins[key] = { ...(h.pins[key] || {}), ...item }; }
  else if (key === "") { h.tee_lat = item.lat; h.tee_lng = item.lng; }
  else { h.tees = h.tees || {}; h.tees[key] = { ...(h.tees[key] || {}), ...item }; }
};
const meters = (a, b) => { const R = 6371000, r = Math.PI / 180, dl = (b.lat - a.lat) * r, dg = (b.lng - a.lng) * r;
  const h = Math.sin(dl / 2) ** 2 + Math.cos(a.lat * r) * Math.cos(b.lat * r) * Math.sin(dg / 2) ** 2; return 2 * R * Math.asin(Math.sqrt(h)); };
// A tiny stand-in for the sync server's delta rules: new items are added, a move over 3 m wins, a move an admin already decided is ignored.
function makeServer(pins) {
  const srv = { pins: clone(pins), posts: 0, down: false, decided: [], onRequest: null };
  const course = () => ({ id: 1, name: "Maple Hollow DGC", layout: "Main 9", holes_count: 9, hole_pars: "3,3,3,3,3,3,3,3,3", course_par: 27, hole_pins: clone(srv.pins) });
  srv.request = async (method, path, body) => {
    if (srv.onRequest) await srv.onRequest(method);
    if (srv.down) return { ok: false, status: 0, data: {} };
    if (method === "GET") return { ok: true, status: 200, data: { enabled: true, auto_sync_courses: true, courses: [course()] } };
    srv.posts++;
    const ignored = [], have = CS.items(srv.pins);
    Object.entries(CS.items(CS.canon(body.hole_pins_json))).forEach(([k, it]) => {
      const cur = have[k], hasLL = (x) => x && x.lat != null && x.lng != null;
      if (!hasLL(it)) { if (!cur) put(srv.pins, k, it); return; }
      if (!hasLL(cur)) { put(srv.pins, k, it); return; }
      if (meters(cur, it) <= 3) return;
      if (srv.decided.some((d) => d.k === k && meters(d, it) <= 3)) { const [hole, kind, key] = k.split("|"); ignored.push({ hole, kind, key }); return; }
      put(srv.pins, k, it);
    });
    return { ok: true, status: 200, data: { ok: true, course: { ...course(), ignored } } };
  };
  return srv;
}
const localCourse = (pins) => ({ id: 7, name: "Maple Hollow DGC", layout: "Main 9", holes_count: 9, course_par: 27, hole_pins_json: JSON.stringify(pins) });
const pinsOf = (c) => JSON.parse(c.hole_pins_json);
const mkSync = (srv, courses, extra = {}) => CS.create({
  request: (m, p, b) => srv.request(m, p, b), enabled: () => true, getCourses: () => courses,
  saveCourse: (c, patch) => { Object.assign(c, patch); }, createCourse: (f) => { courses.push({ id: 99, ...f }); }, ...extra });
const run = (sync) => sync.run({ force: true });
const runAs = (phone, sync) => { win.localStorage = phone.ls; return run(sync); };      // each phone keeps its own sync base
"""

SCENARIOS = r"""
const results = {};
const T = async (name, fn) => { win.localStorage = makeLS(); try { results[name] = await fn(); } catch (e) { results[name] = { crashed: String(e && e.stack || e) }; } };
const H1 = (pinsObj) => (pinsObj["1"] || {});

(async () => {
  // ---- course sync -------------------------------------------------------------------------------------------------
  await T("pull_keeps_unsynced_local_edit", async () => {
    const srv = makeServer({ "1": { active: "A", pins: { A: pin(0) } }, "2": { active: "A", pins: { A: pin(0, 2) } } });
    const local = localCourse(srv.pins); const courses = [local]; const sync = mkSync(srv, courses);
    await run(sync);                                              // establishes the base
    local.hole_pins_json = JSON.stringify({ ...pinsOf(local), "1": { active: "A", pins: { A: pin(5) } } });   // I moved hole 1 pin A
    srv.pins["3"] = { active: "A", pins: { A: pin(0, 3) } };         // someone else added hole 3
    await run(sync);
    return { server1: srv.pins["1"].pins.A.lat, local1: pinsOf(local)["1"].pins.A.lat, local3: !!(pinsOf(local)["3"] || {}).pins, expect1: LAT + 5 * STEP };
  });

  await T("offline_edit_survives_and_syncs_on_reconnect", async () => {
    const srv = makeServer({ "1": { active: "A", pins: { A: pin(0) } } });
    const local = localCourse(srv.pins); const sync = mkSync(srv, [local]);
    await run(sync);
    local.hole_pins_json = JSON.stringify({ "1": { active: "A", pins: { A: pin(6) } } });
    srv.down = true; await run(sync);
    const whileOffline = pinsOf(local)["1"].pins.A.lat;
    srv.down = false; await run(sync);
    return { whileOffline, expect: LAT + 6 * STEP, server: srv.pins["1"].pins.A.lat, local: pinsOf(local)["1"].pins.A.lat, posts: srv.posts };
  });

  await T("decided_move_is_adopted_and_not_resent", async () => {
    const srv = makeServer({ "1": { active: "A", pins: { A: pin(0) } } });
    const local = localCourse(srv.pins); const sync = mkSync(srv, [local]);
    await run(sync);
    srv.decided.push({ k: "1|pin|A", ...spot(8) });                 // an admin already reverted a move to this spot
    local.hole_pins_json = JSON.stringify({ "1": { active: "A", pins: { A: pin(8) } } });   // this device still has it
    await run(sync); const afterFirst = { posts: srv.posts, local: pinsOf(local)["1"].pins.A.lat };
    await run(sync); await run(sync);
    return { afterFirst, posts: srv.posts, local: pinsOf(local)["1"].pins.A.lat, expect: LAT };
  });

  await T("edit_made_while_syncing_is_kept_live_objects", async () => {
    const srv = makeServer({ "1": { active: "A", pins: { A: pin(0) } } });
    const local = localCourse(srv.pins); const sync = mkSync(srv, [local]);
    await run(sync);
    srv.pins["2"] = { active: "A", pins: { A: pin(0, 2) } };                 // someone else's pin is waiting on the server
    local.hole_pins_json = JSON.stringify({ "1": { active: "A", pins: { A: pin(5) } } });   // I moved a pin, so this run pushes
    srv.onRequest = async (m) => { if (m === "POST") { await null; local.hole_pins_json = JSON.stringify({ ...pinsOf(local), "4": { active: "A", pins: { A: pin(0, 4) } } }); } };   // ...and mark another while it is in flight
    await run(sync);
    return { kept4: !!(pinsOf(local)["4"] || {}).pins, got2: !!(pinsOf(local)["2"] || {}).pins, moved1: pinsOf(local)["1"].pins.A.lat };
  });

  await T("edit_made_while_syncing_is_kept_copies_with_reload", async () => {      // desktop style: the adapter hands out copies
    const srv = makeServer({ "1": { active: "A", pins: { A: pin(0) } } });
    const db = localCourse(srv.pins);
    const sync = mkSync(srv, [], { getCourses: () => [clone(db)], reload: () => clone(db), saveCourse: (c, patch) => { Object.assign(db, patch); } });
    await run(sync);
    srv.pins["2"] = { active: "A", pins: { A: pin(0, 2) } };
    db.hole_pins_json = JSON.stringify({ "1": { active: "A", pins: { A: pin(5) } } });
    srv.onRequest = async (m) => { if (m === "POST") { db.hole_pins_json = JSON.stringify({ ...pinsOf(db), "4": { active: "A", pins: { A: pin(0, 4) } } }); } };
    await run(sync);
    return { kept4: !!(pinsOf(db)["4"] || {}).pins, got2: !!(pinsOf(db)["2"] || {}).pins, moved1: pinsOf(db)["1"].pins.A.lat };
  });

  await T("apply_delta_never_changes_course_default", async () => {
    const course = { "5": { active: "A", active_tee: "Main", pins: { A: pin(0) } } };
    const delta = { "5": { active: "B", active_tee: "Long", pins: { B: pin(0, 1) }, tees: { Long: spot(-3) } } };
    const out = CS.applyDelta(course, delta);
    const fresh = CS.applyDelta({ "6": { pins: { A: pin(0) } } }, { "6": { active: "B", pins: { B: pin(0, 1) } } });
    return { active: out["5"].active, activeTee: out["5"].active_tee, hasB: !!out["5"].pins.B, hasLong: !!out["5"].tees.Long, filledWhenMissing: fresh["6"].active };
  });

  // ---- a live round ----------------------------------------------------------------------------------------------------
  await T("fill_from_course_never_moves_a_marked_pin", async () => {
    const round = { "1": { active: "A", pins: { A: pin(5, 0, { note: "mine", dist: 250 }) } }, "2": { active: "A", pins: { A: { par: 4, lat: null, lng: null } } } };
    const course = { "1": { active: "A", pins: { A: pin(0), B: pin(0, 1) } }, "2": { active: "A", pins: { A: pin(0, 2, { par: 3 }) } } };
    const r = RP.fillFromCourse(round, course, { "1": { active: "A", pins: { A: pin(0) } } });
    return { a1: r.pins["1"].pins.A.lat, expectA1: LAT + 5 * STEP, note: r.pins["1"].pins.A.note, hasB: !!r.pins["1"].pins.B,
             a2: r.pins["2"].pins.A.lat, a2par: r.pins["2"].pins.A.par, seenA1: r.seen["1"].pins.A.lat, seenB: !!(r.seen["1"].pins || {}).B, changed: r.changed };
  });

  await T("round_changes_lists_adds_moves_and_tees", async () => {
    const seen = { "1": { tee_lat: LAT - STEP, tee_lng: LNG, active: "A", pins: { A: pin(0) } }, "2": { active: "A", pins: { A: pin(0, 2) } } };
    const round = clone(seen);
    round["1"].pins.A = pin(4); round["1"].pins.B = pin(0, 3); round["1"].tees = { Long: spot(-4) }; round["2"].pins.A = pin(0, 2, { lat: LAT + 0.00001 });   // 1 m of noise
    const r = RP.roundChanges(round, seen);
    return { list: r.list.map((x) => `${x.hole}|${x.kind}|${x.key}|${x.action}`).sort(), movedFeet: (r.list.find((x) => x.action === "moved") || {}).feet,
             deltaHoles: Object.keys(r.delta).sort(), noSeen: RP.roundChanges(round, null).list.length };
  });

  await T("apply_room_follows_the_leader_for_members", async () => {
    const seen = { "1": { active: "A", pins: { A: pin(0) } } };
    const member = { "1": { active: "A", pins: { A: pin(0), C: pin(0, 9) } } };                        // C is the member's own addition
    const room = { "1": { active: "B", pins: { A: pin(4), B: pin(0, 2) } } };                           // the leader moved A, added B, picked B
    const r = RP.applyRoom(member, room, seen, { isOwner: false });
    return { a: r.pins["1"].pins.A.lat, expectA: LAT + 4 * STEP, hasB: !!r.pins["1"].pins.B, keepsC: !!r.pins["1"].pins.C, active: r.pins["1"].active,
             seenA: r.seen["1"].pins.A.lat, seenC: !!(r.seen["1"].pins || {}).C, changed: r.changed.map((x) => `${x.kind}|${x.key}|${x.what}`).sort() };
  });

  await T("apply_room_never_overrides_the_owner", async () => {
    const seen = { "1": { active: "A", pins: { A: pin(0) } } };
    const owner = { "1": { active: "A", pins: { A: pin(7) } } };                                          // the leader moved A in the round
    const room = { "1": { active: "B", pins: { A: pin(0), B: pin(0, 2) } } };                           // a member added B; the room has no leader move yet
    const r = RP.applyRoom(owner, room, seen, { isOwner: true });
    const rl = RP.roundChanges(r.pins, r.seen).list.map((x) => `${x.key}|${x.action}`).sort();
    return { a: r.pins["1"].pins.A.lat, expectA: LAT + 7 * STEP, hasB: !!r.pins["1"].pins.B, active: r.pins["1"].active, offered: rl };
  });

  // ---- two solo rounds on one course -----------------------------------------------------------------------------------
  await T("two_solo_rounds_on_one_course_stay_apart", async () => {
    const base = { "1": { active: "A", pins: { A: pin(0) } }, "2": { active: "A", pins: { A: pin(0, 2) } } };
    const srv = makeServer(base);
    const phoneA = { ls: makeLS(), course: localCourse(base), round: clone(base), seen: clone(base) };
    const phoneB = { ls: makeLS(), course: localCourse(base), round: clone(base), seen: clone(base) };
    const syncA = mkSync(srv, [phoneA.course]), syncB = mkSync(srv, [phoneB.course]);
    await runAs(phoneA, syncA); await runAs(phoneB, syncB);
    // mid-round: player A moves hole 1 pin A, player B moves hole 2 pin A (round only: nothing is written anywhere)
    phoneA.round["1"].pins.A = pin(6); phoneB.round["2"].pins.A = pin(0, 8);
    await runAs(phoneA, syncA); await runAs(phoneB, syncB);
    const midServer = clone(srv.pins);
    const fillB = RP.fillFromCourse(phoneB.round, pinsOf(phoneB.course), phoneB.seen);
    // each player finishes and saves to the course
    const finish = async (ph, sync) => {
      const ch = RP.roundChanges(ph.round, ph.seen);
      ph.course.hole_pins_json = JSON.stringify(CS.applyDelta(ph.course.hole_pins_json, ch.delta));
      await runAs(ph, sync); return ch.list.map((x) => `${x.hole}|${x.key}|${x.action}`);
    };
    const listA = await finish(phoneA, syncA); const listB = await finish(phoneB, syncB);
    await runAs(phoneA, syncA);
    return { midServer1: midServer["1"].pins.A.lat, midServer2: midServer["2"].pins.A.lat, base1: LAT, base2: LAT,
             fillBChanged: fillB.changed, bRound1StillBase: fillB.pins["1"].pins.A.lat, listA, listB,
             server1: srv.pins["1"].pins.A.lat, server2: srv.pins["2"].pins.A.lng, expect1: LAT + 6 * STEP, expect2: LNG + 8 * STEP,
             aCourse2: pinsOf(phoneA.course)["2"].pins.A.lng };
  });

  console.log(JSON.stringify(results));
})();
"""

RUNNER = PRELUDE + r"""
let buf = "";
process.stdin.on("data", (d) => { buf += d; });
process.stdin.on("end", () => {
  const q = JSON.parse(buf);
  let out;
  if (q.op === "applyRoom") out = RP.applyRoom(q.round, q.room, q.seen, { isOwner: !!q.isOwner });
  else if (q.op === "roundChanges") out = RP.roundChanges(q.round, q.seen);
  else if (q.op === "canon") out = CS.canon(q.pins);
  console.log(JSON.stringify(out));
});
"""

LAT, LNG, STEP = 40.0, -100.0, 0.0001


def _node() -> str | None:
    return shutil.which("node")


def _near(a: float, b: float, tol: float = 1e-9) -> bool:
    return abs(float(a) - float(b)) <= tol


@unittest.skipUnless(_node(), "node is not installed")
class CourseSyncJsTests(unittest.TestCase):
    results: dict = {}

    @classmethod
    def setUpClass(cls) -> None:
        res = subprocess.run([_node(), "-e", PRELUDE + SCENARIOS, str(JS_PATH)], capture_output=True, text=True, timeout=120)
        if res.returncode != 0 or not res.stdout.strip():
            raise AssertionError(f"node failed: {res.stderr[-2000:]}")
        cls.results = json.loads(res.stdout.strip().splitlines()[-1])

    def r(self, name: str) -> dict:
        out = self.results[name]
        self.assertNotIn("crashed", out, out.get("crashed", ""))
        return out

    # ---- course sync -------------------------------------------------------------------------------------------------

    def test_pull_keeps_unsynced_local_edit_and_pushes_it(self):
        r = self.r("pull_keeps_unsynced_local_edit")
        self.assertTrue(_near(r["server1"], r["expect1"]), "my move reached the server")
        self.assertTrue(_near(r["local1"], r["expect1"]), "a pull never replaced my unsynced edit")
        self.assertTrue(r["local3"], "someone else's new pin arrived")

    def test_offline_edit_survives_and_syncs_on_reconnect(self):
        r = self.r("offline_edit_survives_and_syncs_on_reconnect")
        self.assertTrue(_near(r["whileOffline"], r["expect"]), "offline: nothing reverts")
        self.assertTrue(_near(r["server"], r["expect"]) and _near(r["local"], r["expect"]))
        self.assertEqual(r["posts"], 1, "pushed once, on reconnect")

    def test_a_decided_move_is_adopted_and_never_re_sent(self):
        r = self.r("decided_move_is_adopted_and_not_resent")
        self.assertEqual(r["afterFirst"]["posts"], 1)
        self.assertTrue(_near(r["afterFirst"]["local"], r["expect"]), "the server's spot won on the same run")
        self.assertEqual(r["posts"], 1, "no repeat push every 2 minutes")
        self.assertTrue(_near(r["local"], r["expect"]))

    def test_a_pin_placed_while_a_sync_runs_is_not_overwritten(self):
        for name in ("edit_made_while_syncing_is_kept_live_objects", "edit_made_while_syncing_is_kept_copies_with_reload"):
            r = self.r(name)
            self.assertTrue(r["kept4"], f"{name}: the pin placed during the sync was lost")
            self.assertTrue(r["got2"], f"{name}: the server's pin did not arrive")
            self.assertTrue(_near(r["moved1"], LAT + 5 * STEP), f"{name}: my own move was lost")

    def test_apply_delta_never_changes_the_course_default(self):
        r = self.r("apply_delta_never_changes_course_default")
        self.assertEqual((r["active"], r["activeTee"]), ("A", "Main"))
        self.assertTrue(r["hasB"] and r["hasLong"], "the new pin and tee still arrive")
        self.assertEqual(r["filledWhenMissing"], "B", "a course with no default takes one")

    # ---- a live round ------------------------------------------------------------------------------------------------

    def test_fill_from_course_never_moves_a_marked_pin(self):
        r = self.r("fill_from_course_never_moves_a_marked_pin")
        self.assertTrue(_near(r["a1"], r["expectA1"]), "the round's own mark stays")
        self.assertEqual(r["note"], "mine")
        self.assertTrue(r["hasB"], "a pin the round lacks is added")
        self.assertTrue(_near(r["a2"], LAT), "a pin with no spot takes the course's spot")
        self.assertEqual(r["a2par"], 4, "...but keeps the round's own par")
        self.assertTrue(_near(r["seenA1"], LAT), "the round's own mark is not recorded as seen: it is still the round's to offer")
        self.assertTrue(r["seenB"], "what came from the course is")

    def test_round_changes_lists_adds_moves_and_tees_but_not_gps_noise(self):
        r = self.r("round_changes_lists_adds_moves_and_tees")
        self.assertEqual(r["list"], ["1|pin|A|moved", "1|pin|B|added", "1|tee|Long|added"])
        self.assertTrue(140 <= r["movedFeet"] <= 150, r["movedFeet"])   # 4 steps of 0.0001 degrees is about 44 m
        self.assertEqual(r["deltaHoles"], ["1"])
        self.assertEqual(r["noSeen"], 0, "without a record of the start nothing is offered")

    def test_members_follow_the_leader_and_keep_their_own_additions(self):
        r = self.r("apply_room_follows_the_leader_for_members")
        self.assertTrue(_near(r["a"], r["expectA"]), "the leader's move wins")
        self.assertTrue(r["hasB"] and r["keepsC"])
        self.assertEqual(r["active"], "B", "the leader's pick is followed")
        self.assertTrue(_near(r["seenA"], r["expectA"]))
        self.assertFalse(r["seenC"], "the member's own pin is still theirs to offer")
        self.assertEqual(r["changed"], ["pin|A|moved", "pin|B|active", "pin|B|added"])

    def test_the_leaders_own_copy_is_never_overridden(self):
        r = self.r("apply_room_never_overrides_the_owner")
        self.assertTrue(_near(r["a"], r["expectA"]))
        self.assertTrue(r["hasB"], "a member's added pin reaches the leader")
        self.assertEqual(r["active"], "A")
        self.assertEqual(r["offered"], ["A|moved"], "only the leader's own move is offered; the member's pin is not")

    # ---- two solo rounds on one course ------------------------------------------------------------------------------------

    def test_two_solo_rounds_on_one_course_stay_apart_and_both_save(self):
        r = self.r("two_solo_rounds_on_one_course_stay_apart")
        self.assertTrue(_near(r["midServer1"], r["base1"]) and _near(r["midServer2"], r["base2"]), "mid-round marks never reach the course")
        self.assertEqual(r["fillBChanged"], 0, "the other player's round is not touched")
        self.assertTrue(_near(r["bRound1StillBase"], LAT))
        self.assertEqual(r["listA"], ["1|A|moved"])
        self.assertEqual(r["listB"], ["2|A|moved"])
        self.assertTrue(_near(r["server1"], r["expect1"]) and _near(r["server2"], r["expect2"]), "both players' saves landed")
        self.assertTrue(_near(r["aCourse2"], r["expect2"]), "...and reached the other phone's course")


@unittest.skipUnless(_node() and SERVER_DIR.is_dir(), "needs node and the sibling life_ledger_server checkout")
class TwoPhonesInOneRoomTests(unittest.TestCase):
    """Real sync-server store + the real client helpers: two phones in one collab room."""

    def setUp(self) -> None:
        sys.path.insert(0, str(SERVER_DIR))
        self.addCleanup(lambda: sys.path.remove(str(SERVER_DIR)))
        from sync_server.db import SyncStore  # noqa: WPS433
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.store = SyncStore(self._tmp.name)
        self.conn = self.store.connect()
        self.addCleanup(self.conn.close)
        ts = "2026-12-20T12:00:00Z"
        ids = []
        for nm in ("player_a", "player_b"):
            cur = self.conn.execute(
                "INSERT INTO users (username, password_salt, password_hash, password_iters, role, status, quota_bytes, created_at, approved_at)"
                " VALUES (?, 's', 'h', 1, 'user', 'approved', 1000000, ?, ?)", (nm, ts, ts))
            ids.append(int(cur.lastrowid))
        self.owner, self.member = ids

    def node(self, op: dict) -> dict:
        res = subprocess.run([_node(), "-e", RUNNER, str(JS_PATH)], input=json.dumps(op), capture_output=True, text=True, timeout=60)
        self.assertEqual(res.returncode, 0, res.stderr[-1500:])
        return json.loads(res.stdout.strip().splitlines()[-1])

    def room_pins(self, rid: int) -> dict:
        return json.loads(self.store.get_dg_collab_room(self.conn, rid, self.owner)["hole_pins_json"])

    def push(self, rid: int, uid: int, phone: dict) -> None:
        self.store.submit_dg_collab_score(self.conn, rid, uid, {"hole_pins_json": json.dumps(phone["round"]), "client_course_sync": True})

    def poll(self, rid: int, uid: int, phone: dict, is_owner: bool) -> list:
        res = self.node({"op": "applyRoom", "round": phone["round"], "room": self.room_pins(rid), "seen": phone["seen"], "isOwner": is_owner})
        phone["round"], phone["seen"] = res["pins"], res["seen"]
        return res["changed"]

    def test_leader_moves_member_adds_everyone_converges_without_looping(self):
        start = {"1": {"active": "A", "tee_lat": LAT - STEP, "tee_lng": LNG, "pins": {"A": {"lat": LAT, "lng": LNG, "par": 3}}}}
        room = self.store.create_dg_collab_room(self.conn, self.owner, "player_a", {
            "course_name": "Maple Hollow DGC", "layout": "Main 9", "holes_count": 9, "hole_pars": ",".join(["3"] * 9),
            "hole_pins_json": start, "invited_user_ids": [self.member]})
        rid = int(room["id"])
        self.store.join_dg_collab_room(self.conn, rid, self.member, "player_b")
        self.store.start_dg_collab_room(self.conn, rid, self.owner)
        canon = self.node({"op": "canon", "pins": start})
        leader = {"round": json.loads(json.dumps(canon)), "seen": json.loads(json.dumps(canon))}
        member = {"round": json.loads(json.dumps(canon)), "seen": json.loads(json.dumps(canon))}

        # the leader moves pin A; the member (an older app that does not lock it) tries to move A elsewhere and adds pin B
        leader["round"]["1"]["pins"]["A"].update({"lat": LAT + 4 * STEP})
        member["round"]["1"]["pins"]["A"].update({"lat": LAT + 9 * STEP})
        member["round"]["1"]["pins"]["B"] = {"lat": LAT, "lng": LNG + 3 * STEP, "par": 3}
        self.push(rid, self.member, member)
        self.push(rid, self.owner, leader)
        shared = self.room_pins(rid)["1"]["pins"]
        self.assertAlmostEqual(shared["A"]["lat"], LAT + 4 * STEP, places=9, msg="the leader's move won")
        self.assertIn("B", shared, "the member's addition is in the room")

        m_changes = self.poll(rid, self.member, member, False)
        l_changes = self.poll(rid, self.owner, leader, True)
        self.assertAlmostEqual(member["round"]["1"]["pins"]["A"]["lat"], LAT + 4 * STEP, places=9, msg="the member follows the leader")
        self.assertIn("B", leader["round"]["1"]["pins"], "the leader receives the member's pin")
        self.assertTrue(any(c["what"] == "moved" for c in m_changes))
        self.assertEqual([c for c in l_changes if c["what"] == "moved"], [])

        # one more full cycle changes nothing anywhere: no ping-pong
        before = json.dumps(self.room_pins(rid), sort_keys=True)
        for _ in range(2):
            self.push(rid, self.member, member)
            self.push(rid, self.owner, leader)
            self.assertEqual(self.poll(rid, self.member, member, False), [])
            self.assertEqual(self.poll(rid, self.owner, leader, True), [])
        self.assertEqual(json.dumps(self.room_pins(rid), sort_keys=True), before)

        # at the finish prompt each player is offered only their own marks
        offered_leader = [f"{x['key']}|{x['action']}" for x in self.node({"op": "roundChanges", "round": leader["round"], "seen": leader["seen"]})["list"]]
        offered_member = [f"{x['key']}|{x['action']}" for x in self.node({"op": "roundChanges", "round": member["round"], "seen": member["seen"]})["list"]]
        self.assertEqual(offered_leader, ["A|moved"])
        self.assertEqual(offered_member, ["B|added"])


if __name__ == "__main__":
    unittest.main()
