"""Disc golf Round App: static/dg_round_app.js (feed cards + 3-tab app) and the extra shared-detail fields from static/community.js.

Covers the stat definitions (a stat with no data must be ABSENT, never 0%), the vector GPS sketch, the compact card (escaping, shapes,
no-GPS / no-detail fallbacks), and the payload additions `dists` + `info.duration_min`. All names and coordinates are made up.

Run:  cd finance_manager && python3 -m unittest tests.test_round_app_js -v      (needs `node`)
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
COMM = ROOT / "static" / "community.js"
APP = ROOT / "static" / "dg_round_app.js"

PRELUDE = r"""
const fs = require("fs"), vm = require("vm");
const makeLS = () => { const m = new Map(); return { getItem: (k) => (m.has(k) ? m.get(k) : null), setItem: (k, v) => m.set(k, String(v)), removeItem: (k) => m.delete(k) }; };
function load(withApp) {
  const win = { localStorage: makeLS() };
  const ctx = vm.createContext({ window: win, console, setTimeout, clearTimeout, Date, JSON, Math, Set, Map, Promise, Number, String, Object, Array, isFinite, RegExp });
  vm.runInContext(fs.readFileSync(process.argv[2], "utf8"), ctx, { filename: "community.js" });
  if (withApp) vm.runInContext(fs.readFileSync(process.argv[3], "utf8"), ctx, { filename: "dg_round_app.js" });
  return win;
}
const W = load(true), R = W.LLRoundApp, C = W.LifeLedgerCommunity;
const shot = (hole, stroke, lie, extra = {}) => ({ hole, stroke, lie, disc_name: "", ...extra });
// Six holes, one player with every shot tracked. Expected numbers are worked out by hand in the Python test.
const PARS = [3, 4, 3, 4, 3, 4];
const SHOTS = [
  shot(1, 1, "Tee Shot"), shot(1, 2, "Circle 1"), shot(1, 3, "Putt"),
  shot(2, 1, "Tee Shot"), shot(2, 2, "Fairway"), shot(2, 3, "Approach"), shot(2, 4, "Putt"),
  shot(3, 1, "Tee Shot"), shot(3, 2, "Approach"), shot(3, 3, "Circle 1"), shot(3, 4, "Putt"),
  shot(4, 1, "Tee Shot", { dist_ft: 310 }), shot(4, 2, "Water Hazard"), shot(4, 3, "Approach"), shot(4, 4, "Circle 1"), shot(4, 5, "Putt"),
  shot(5, 1, "Tee Shot"), shot(5, 2, "Putt"),
  shot(6, 1, "Tee Shot"), shot(6, 2, "Fairway"), shot(6, 3, "Circle 1"),
];
const detail = (over = {}) => ({ v: 1, pars: PARS, scores: [{ name: "You", is_me: true, hole_scores: [3, 4, 4, 5, 2, 3], total: 21, ob: 0 }], shots: SHOTS, pins: {}, unit: "ft", ...over });
const spot = (n, m = 0) => ({ lat: 40.0 + n * 0.0003, lng: -100.0 + m * 0.0003 });
const pinsFor = (holes) => { const o = {}; holes.forEach((h) => { const t = spot(h, 0), p = spot(h, 1); o[String(h)] = { active: "A", tee_lat: t.lat, tee_lng: t.lng, pins: { A: { lat: p.lat, lng: p.lng } } }; }); return o; };
const item = (over = {}) => ({ kind: "disc_golf_round", date: "2026-12-20", title: "Maple Hollow DGC", layout_name: "Main 18", author: { display_name: "Sam", username: "sam", avatar_emoji: "🥏", user_id: 7 },
  stats: { holes: 6, score: 21, par: 22, diff: -1, aces: 0, birdies: 2, is_scramble: false, is_partial: false }, players: [], detail: detail(), ...over });
const out = (v) => console.log(JSON.stringify(v));
"""


def run_js(body: str, with_extra: bool = True):
    node = shutil.which("node")
    if not node:
        raise unittest.SkipTest("node is not installed")
    with tempfile.TemporaryDirectory() as td:
        f = Path(td) / "t.js"
        f.write_text(PRELUDE + "\n" + body, encoding="utf-8")
        r = subprocess.run([node, str(f), str(COMM), str(APP)], capture_output=True, text=True, timeout=60)
    if r.returncode != 0:
        raise AssertionError(f"node failed:\n{r.stderr}\n{r.stdout}")
    return json.loads(r.stdout.strip().splitlines()[-1])


class StatDefinitions(unittest.TestCase):
    def setUp(self):
        self.st = run_js("out(R.stats(detail(), 0));")

    def test_distribution(self):
        self.assertEqual(self.st["dist"], {"ace": 0, "eagle": 0, "bird": 2, "par": 2, "bog": 2, "dbl": 0})
        self.assertEqual(self.st["birdies"], 2)
        self.assertEqual(self.st["toPar"], 0)  # 21 strokes on pars 3,4,3,4,3,4 (= 21)

    def test_fairway_counts_par4_plus_only(self):
        # holes 2, 4, 6 are par 4: hit, miss (water), hit
        self.assertEqual(self.st["fairway"], {"hit": 2, "n": 3, "pct": 67})

    def test_c1_in_regulation_and_scramble(self):
        self.assertEqual(self.st["c1r"], {"hit": 3, "n": 6, "pct": 50})
        # missed C1 in regulation on holes 2, 3, 4; only hole 2 still made par
        self.assertEqual(self.st["scramble"], {"made": 1, "n": 3, "pct": 33})

    def test_c1_putting_and_missing_c2_is_absent(self):
        self.assertEqual(self.st["c1"], {"made": 6, "att": 9, "pct": 67})
        self.assertNotIn("c2", self.st)  # no Circle 2 shots: hidden, not 0%

    def test_ob_and_longest(self):
        self.assertEqual(self.st["ob"], 1)  # one Water Hazard throw
        self.assertEqual(self.st["longest_ft"], 310)

    def test_scorecard_only_has_no_shot_stats(self):
        st = run_js("out(R.stats(detail({ shots: [] }), 0));")
        for k in ("fairway", "c1r", "c1", "c2", "scramble", "ob", "longest_ft"):
            self.assertNotIn(k, st)
        self.assertEqual(st["dist"]["bird"], 2)

    def test_group_player_without_shots_has_no_shot_stats(self):
        st = run_js("""
          const g = { players: [
            { name: "Sam", is_author: true, hole_scores: [3,4,4,5,2,3], total: 21, shots: SHOTS, has_gps: true },
            { name: "Riley", hole_scores: [4,4,3,5,3,4], total: 23, shots: [], has_gps: false } ] };
          out([R.stats(detail({ group: g }), 0), R.stats(detail({ group: g }), 1)]);""")
        self.assertIn("c1", st[0])
        self.assertNotIn("c1", st[1])
        self.assertNotIn("ob", st[1])

    def test_duration_only_when_shared(self):
        a = run_js("out(R.stats(detail({ info: { duration_min: 95 } }), 0).duration);")
        b = run_js("out(R.stats(detail(), 0).duration === undefined);")
        self.assertEqual(a, 95)
        self.assertTrue(b)


class Sketch(unittest.TestCase):
    def test_needs_two_points(self):
        self.assertEqual(run_js("out(R.sketchSvg(detail({ pins: {}, shots: [] })));"), "")
        self.assertEqual(run_js("out(R.sketchSvg(detail({ pins: { '1': { active: 'A', tee_lat: 40, tee_lng: -100, pins: {} } }, shots: [] })));"), "")

    def test_draws_tee_and_basket(self):
        svg = run_js("out(R.sketchSvg(detail({ pins: pinsFor([1, 2]), shots: [] })));")
        self.assertIn("<svg", svg)
        self.assertIn("ll-rc-sk-pin", svg)
        self.assertIn("ll-rc-sk-tee", svg)

    def test_far_outlier_does_not_shrink_the_course(self):
        xs = run_js("""
          const bad = [{ hole: 1, stroke: 2, lie: "Fairway", lat: 40.5, lng: -100.0 }]; // about 55 km away
          const svg = R.sketchSvg(detail({ pins: pinsFor([1, 2]), shots: bad }));
          out([...svg.matchAll(/class="ll-rc-sk-pin" cx="[\\d.]+" cy="([\\d.]+)"/g)].map((m) => Number(m[1])));""")
        self.assertEqual(len(xs), 2)
        self.assertGreater(abs(xs[0] - xs[1]), 40)  # the two baskets (33 m apart north-south) stay well apart in the 200 high viewBox

    def test_never_takes_pointer_events(self):
        css = (ROOT / "static" / "styles.css").read_text(encoding="utf-8")
        self.assertRegex(css, r"\.ll-rc-sk\s*\{[^}]*pointer-events:\s*none")


class Card(unittest.TestCase):
    def test_escapes_other_peoples_text(self):
        html = run_js("""out(R.cardHtml(item({ title: "<b>Course</b>", author: { display_name: "<img src=x onerror=alert(1)>", avatar_emoji: "<i>", user_id: 9 } }), {}));""")
        self.assertNotIn("<img", html)
        self.assertNotIn("<b>Course", html)
        self.assertIn("&lt;img", html)

    def test_score_badge_classes(self):
        r = run_js("""out([-4, 0, 3].map((d) => R.cardHtml(item({ stats: { holes: 18, score: 60, par: 54, diff: d } }), {})));""")
        self.assertIn("ll-rc-par under", r[0]); self.assertIn(">-4<", r[0])
        self.assertIn("ll-rc-par even", r[1]); self.assertIn(">E<", r[1])
        self.assertIn("ll-rc-par over", r[2]); self.assertIn(">+3<", r[2])

    def test_gps_and_no_gps_layouts(self):
        gps, plain, map_only, compact = run_js("""out([
          R.cardHtml(item({ detail: detail({ pins: pinsFor([1, 2]) }) }), {}),
          R.cardHtml(item(), {}),
          R.cardHtml(item({ detail: detail({ scores: [], pins: pinsFor([1, 2]) }) }), {}),
          R.cardHtml(item({ detail: null }), {}),
        ]);""")
        self.assertIn('data-rc-layout="both"', gps)
        self.assertIn("ll-rc-map-card", gps); self.assertIn("ll-rc-sk", gps); self.assertIn("data-rc-geo", gps); self.assertIn("data-rc-seg", gps)
        self.assertIn('data-rc-layout="card"', plain)
        self.assertNotIn("ll-rc-map-card", plain); self.assertNotIn("ll-rc-sk", plain); self.assertNotIn("data-rc-geo", plain); self.assertNotIn("data-rc-seg", plain)
        self.assertIn('data-rc-layout="map"', map_only)
        self.assertIn("ll-rc-map-card", map_only); self.assertNotIn("ll-rc-cardpane", map_only)
        self.assertIn('data-rc-layout="compact"', compact)
        self.assertNotIn("ll-rc-map-card", compact); self.assertNotIn("ll-rc-cardpane", compact)

    def test_front_back_rows(self):
        rows = run_js("""
          const big = (n) => item({ detail: detail({ pars: Array(n).fill(3), scores: [{ name: "You", is_me: true, hole_scores: Array(n).fill(3), total: n * 3, ob: 0 }], shots: [] }) });
          out([9, 18, 27].map((n) => (R.cardHtml(big(n), {}).match(/class="ll-rc-row"/g) || []).length));""")
        self.assertEqual(rows, [1, 2, 3])
        labels = run_js("""out(R.cardHtml(item({ detail: detail({ pars: Array(18).fill(3), scores: [{ name: "You", is_me: true, hole_scores: Array(18).fill(3), total: 54 }], shots: [] }) }), {}));""")
        self.assertIn("Front 9", labels); self.assertIn("Back 9", labels)

    def test_shapes_follow_the_score(self):
        html = run_js("""out(R.cardHtml(item(), {}));""")
        self.assertIn("k-bird", html); self.assertIn("k-bog", html); self.assertIn("k-par", html)

    def test_badges_and_fallbacks(self):
        ace, partial, none, off = run_js("""out([
          R.cardHtml(item({ kind: "ace", stats: { holes: 18, score: 50, par: 54, diff: -4, aces: 1 } }), {}),
          R.cardHtml(item({ stats: { holes: 18, score: 30, par: 30, diff: 0, is_partial: true, played_holes: 10 } }), {}),
          R.cardHtml(item({ detail: null }), {}),
          R.cardHtml(item({ detail: null, detail_state: "author_off" }), {}) ]);""")
        self.assertIn("ACE", ace)
        self.assertIn("Partial 10/18H", partial)
        self.assertIn("Scorecard not shared yet", none)
        self.assertNotIn("ll-rc-map-card", none); self.assertNotIn("ll-rc-sk", none); self.assertNotIn("data-rc-geo", none)
        self.assertIn("Scorecard not shared", off)

    def test_breakdown_bar_stats_weather_handle_and_share(self):
        html = run_js("""out(R.cardHtml(item({
          author: { display_name: "Sam Reynolds", username: "sam_r", avatar_emoji: "🥏", user_id: 7 },
          detail: detail({
            pins: pinsFor([1, 2]),
            dists: [310, 420, 280, 510, 240, 460],
            info: { duration_min: 95, weather: "Sunny 68F", wind: "8 mph W", rating: 965 },
          }),
        }), {}));""")
        self.assertIn("@sam_r", html)
        self.assertIn("GPS Verified", html)
        self.assertIn("Sunny 68F", html)
        self.assertIn("8 mph W", html)
        self.assertIn("~965", html)
        self.assertIn("2,220 ft", html)
        self.assertIn("ll-rc-dbar", html)
        self.assertIn("2</strong> Birdies", html)
        self.assertIn("2</strong> Pars", html)
        self.assertIn("2</strong> Bogeys", html)
        self.assertIn("Fairway", html); self.assertIn("C1 Putt", html); self.assertIn("C1 Reg", html); self.assertIn("Scramble", html)
        self.assertIn("data-rc-share", html)
        self.assertIn("2 pars", html)

    def test_rating_and_weather_omitted_when_absent_and_extra_fields_escaped(self):
        html = run_js("""out(R.cardHtml(item({
          layout_name: "<script>alert(1)</script>",
          author: { display_name: "Sam", username: "<b>u</b>", avatar_emoji: "🥏", user_id: 7 },
          detail: detail({ info: { weather: "<img src=x>", wind: "<svg onload=1>" } }),
          detail_from: "<i>Pat</i>",
        }), {}));""")
        self.assertNotIn("<script>", html)
        self.assertNotIn("<img", html)
        self.assertNotIn("<svg onload", html)
        self.assertNotIn("<i>Pat", html)
        self.assertNotIn("ll-rc-rating", html)
        self.assertIn("&lt;script&gt;", html)
        self.assertIn("&lt;svg onload=1&gt;", html)
        self.assertIn("&lt;i&gt;Pat", html)

    def test_feed_container_constrained_and_sat_bounds_filter_outliers(self):
        css = (ROOT / "static" / "styles.css").read_text(encoding="utf-8")
        self.assertRegex(css, r"\.ll-feed-shell\s*\{[^}]*max-width:\s*\d+px")
        geo = run_js("""
          const bad = [{ hole: 1, stroke: 2, lie: "Fairway", lat: 40.5, lng: -100.0 }];
          const html = R.cardHtml(item({ detail: detail({ pins: pinsFor([1, 2]), shots: bad }) }), {});
          const m = /data-rc-geo="([^"]+)"/.exec(html);
          out(m ? JSON.parse(m[1].replace(/&quot;/g, '"')) : null);""")
        self.assertIsNotNone(geo)
        self.assertLess(geo["b"][2], 40.01)  # 55 km outlier dropped from satellite bounds

    def test_companions_and_duration_and_open_attr(self):
        html = run_js("""out(R.cardHtml(item({ detail: detail({ info: { duration_min: 95 } }) }), { openAttr: 'data-comm-open="3"', companions: [{ name: "Riley", is_viewer: false }, { name: "Me", is_viewer: true }] }));""")
        self.assertIn('data-comm-open="3"', html)
        self.assertIn("1h 35m", html)
        self.assertIn("Riley", html)
        self.assertIn("You", html)


class HostileData(unittest.TestCase):
    def test_pars_and_scores_are_never_rendered_raw(self):
        r = run_js("""
          const bad = "<img src=x onerror=alert(1)>";
          const d = detail({ pars: [bad, 4, "<b>", 4, 3, 4], scores: [{ name: "You", is_me: true, hole_scores: [3, bad, 4, 5, 2, 3], total: bad, ob: bad }], dists: [bad, 0, 0, 0, 0, 0] });
          out([C.sharedItemDetailHtml(item({ detail: d })), R.cardHtml(item({ detail: d }), {})]);""")
        for html in r:
            self.assertNotIn("<img", html)
            self.assertNotIn("onerror", html)
        self.assertIn("<td>3</td>", r[0])  # junk par falls back to 3

    def test_clean_pars_bounds(self):
        st = run_js("out(R.stats(detail({ pars: [99, -4, 'x', 4, 3, 4] }), 0).toPar);")
        self.assertEqual(st, 21 - (3 + 3 + 3 + 4 + 3 + 4))  # 99, -4 and 'x' all read as par 3


class RoundAppPopup(unittest.TestCase):
    def test_popup_hands_off_to_the_app_and_falls_back_without_it(self):
        r = run_js("""
          const a = W.LifeLedgerCommunity.sharedItemDetailHtml(item());
          const bare = load(false).LifeLedgerCommunity.sharedItemDetailHtml(item());
          out([a, bare]);""")
        self.assertIn("data-rc-app", r[0])
        self.assertIn("Scorecard", r[0]); self.assertIn("Stats", r[0])
        self.assertNotIn("data-rc-app", r[1])  # classic popup still works if the new script is missing

    def test_gps_tab_only_when_the_round_has_gps(self):
        r = run_js("""out([C.sharedItemDetailHtml(item()), C.sharedItemDetailHtml(item({ detail: detail({ pins: pinsFor([1, 2]) }) }))]);""")
        self.assertNotIn('data-rc-tab="map"', r[0])
        self.assertIn('data-rc-tab="map"', r[1])

    def test_distance_column_from_preset_then_hidden(self):
        r = run_js("""out([C.sharedItemDetailHtml(item({ detail: detail({ dists: [310, 0, 0, 0, 0, 0] }) })), C.sharedItemDetailHtml(item())]);""")
        self.assertIn("<th>Dist</th>", r[0]); self.assertIn("310", r[0])
        self.assertNotIn("<th>Dist</th>", r[1])


class PayloadFields(unittest.TestCase):
    def test_dists_layout_match_and_duration(self):
        d = run_js("""
          const pars = "3,3,3,3,3,3,3,3,3";
          const rd = { id: 1, date: "2026-12-20", course_name: "Maple Hollow DGC", layout: "Main 9", holes_count: 9, hole_pars: pars,
            shot_log_json: JSON.stringify([{ hole: 1, stroke: 1, lie: "Tee Shot", ts: "2026-12-20T15:00:00Z" }, { hole: 9, stroke: 3, lie: "Putt", ts: "2026-12-20T16:30:00Z" }]) };
          const sc = [{ round_id: 1, player_name: "You", is_me: 1, total_score: 27, hole_scores: "3,3,3,3,3,3,3,3,3" }];
          const courses = [
            { name: "Maple Hollow DGC", layout: "Long 9", hole_distances: "999,999,999,999,999,999,999,999,999", hole_pins_json: "{}" },
            { name: "Maple Hollow DGC", layout: "Main 9", hole_distances: "310,240,0,280,9999,200,190,260,330", hole_pins_json: "{}", distance_unit: "ft" } ];
          const r = C.buildDiscGolfSummary([rd], sc, { share_dg_rounds: true, share_dg_round_detail: true }, courses);
          out(r.recent_rounds[0].detail);""")
        self.assertEqual(d["dists"], [310, 240, 0, 280, 0, 200, 190, 260, 330])  # the matching layout wins; 9999 is junk
        self.assertEqual(d["info"]["duration_min"], 90)

    def test_omitted_when_unknown(self):
        d = run_js("""
          const rd = { id: 1, date: "2026-12-20", course_name: "Pine Ridge DGC", layout: "Main 9", holes_count: 9, hole_pars: "3,3,3,3,3,3,3,3,3",
            shot_log_json: JSON.stringify([{ hole: 1, stroke: 1, lie: "Tee Shot" }, { hole: 1, stroke: 2, lie: "Putt" }]) };
          const sc = [{ round_id: 1, player_name: "You", is_me: 1, total_score: 27, hole_scores: "3,3,3,3,3,3,3,3,3" }];
          const r = C.buildDiscGolfSummary([rd], sc, { share_dg_rounds: true, share_dg_round_detail: true }, [{ name: "Pine Ridge DGC", layout: "Main 9", hole_distances: "", hole_pins_json: "{}" }]);
          out(r.recent_rounds[0].detail);""")
        self.assertNotIn("dists", d)
        self.assertNotIn("duration_min", d["info"])

    def test_implausible_duration_dropped(self):
        d = run_js("""
          const rd = { id: 1, date: "2026-12-20", course_name: "Pine Ridge DGC", layout: "Main 9", holes_count: 9, hole_pars: "3,3,3,3,3,3,3,3,3",
            shot_log_json: JSON.stringify([{ hole: 1, stroke: 1, lie: "Tee Shot", ts: "2026-12-20T10:00:00Z" }, { hole: 1, stroke: 2, lie: "Putt", ts: "2026-12-20T10:01:00Z" }]) };
          const sc = [{ round_id: 1, player_name: "You", is_me: 1, total_score: 27, hole_scores: "3,3,3,3,3,3,3,3,3" }];
          out(C.buildDiscGolfSummary([rd], sc, { share_dg_rounds: true, share_dg_round_detail: true }, []).recent_rounds[0].detail);""")
        self.assertNotIn("duration_min", d["info"])  # 1 minute is not a round


if __name__ == "__main__":
    unittest.main()
