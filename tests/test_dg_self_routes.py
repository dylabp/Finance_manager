"""Disc golf backend routes for issues #145 and #139, exercised over HTTP against a throwaway data dir:

  * POST /api/disc-golf/normalize-me     applies the app's "you are one player" plan (only ids it lists, is_me is only ever SET)
  * POST /api/disc-golf/import-udisc-commit   also folds the app's strict self-name set (me_aliases) into "You"
  * POST /api/disc-golf/rounds/<id>/shots/move  nudges one throw and re-measures that hole's distances

Rows created here are removed again (unittest discover shares one data dir). All names and coordinates are made up.

Run:  cd finance_manager && python3 -m unittest tests.test_dg_self_routes -v
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

_TMP = tempfile.TemporaryDirectory()
os.environ["LIFELEDGER_DATA_DIR"] = _TMP.name  # must be set before backend.db is imported
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend import db  # noqa: E402
from backend.server import PulseHandler  # noqa: E402

db.init_db(False)


class DgSelfRoutes(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.srv = ThreadingHTTPServer(("127.0.0.1", 0), PulseHandler)
        cls.base = f"http://127.0.0.1:{cls.srv.server_address[1]}"
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.srv.shutdown()
        cls.srv.server_close()

    def setUp(self) -> None:
        self.round_ids: list[int] = []
        self.people_ids: list[int] = []

    def tearDown(self) -> None:
        with db.get_conn() as conn:
            for rid in self.round_ids:
                conn.execute("DELETE FROM disc_golf_scores WHERE round_id = ?", (rid,))
                conn.execute("DELETE FROM disc_golf_rounds WHERE id = ?", (rid,))
            for pid in self.people_ids:
                conn.execute("DELETE FROM saved_people WHERE id = ?", (pid,))
            conn.commit()

    def _post(self, path: str, body: dict, method: str = "POST") -> dict:
        req = urllib.request.Request(self.base + path, data=json.dumps(body).encode(), method=method, headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                return json.loads(r.read().decode() or "{}")
        except urllib.error.HTTPError as e:
            raise AssertionError(f"{path} -> {e.code} {e.read().decode()}")

    def _round(self, day: str, scores: list[dict], shots: list[dict] | None = None) -> int:
        body = {"course_name": "Maple Hollow DGC", "layout": "Main 9", "date": day, "holes_count": 9, "course_par": 27, "scores": scores}
        if shots is not None:
            body["shot_log_json"] = json.dumps(shots)
        rid = self._post("/api/disc-golf/rounds", body)["id"]
        self.round_ids.append(rid)
        return rid

    def _scores(self, rid: int) -> dict:
        with db.get_conn() as conn:
            return {r["player_name"]: dict(r) for r in conn.execute("SELECT * FROM disc_golf_scores WHERE round_id = ?", (rid,)).fetchall()}

    def _person(self, name: str, is_me: int = 0) -> int:
        pid = self._post("/api/people", {"name": name, "is_me": bool(is_me), "sports": ["disc_golf"]})["id"]
        self.people_ids.append(pid)
        return pid

    # ---- #145 ----
    def test_normalize_me_sets_me_and_renames_only_what_it_is_told(self):
        pid_me = self._person("Sam Test")
        pid_other = self._person("Alex Test")
        r1 = self._round("2031-01-01", [
            {"player_name": "Sam Test", "is_me": True, "total_score": 30},
            {"player_name": "Alex Test", "is_me": False, "total_score": 33},
        ])
        r2 = self._round("2031-01-02", [
            {"player_name": "Sam Test + Alex Test", "is_me": False, "total_score": 25, "team_members": ["Sam Test", "Alex Test"]},
        ])
        with db.get_conn() as conn:
            mine = conn.execute("SELECT id FROM disc_golf_scores WHERE round_id = ? AND player_name = 'Sam Test'", (r1,)).fetchone()["id"]
            team = conn.execute("SELECT id FROM disc_golf_scores WHERE round_id = ?", (r2,)).fetchone()["id"]
        res = self._post("/api/disc-golf/normalize-me", {
            "people_ids": [pid_me],
            "scores": [
                {"id": mine, "player_name": "You"},
                {"id": team, "player_name": "You + Alex Test", "team_members_json": ["You", "Alex Test"]},
            ],
        })
        self.assertTrue(res["ok"])
        self.assertEqual(res["people_marked"], 1)
        self.assertEqual(res["scores_updated"], 2)
        s1 = self._scores(r1)
        self.assertEqual(s1["You"]["is_me"], 1)
        self.assertIn("Alex Test", s1, "another player is untouched")
        self.assertEqual(s1["Alex Test"]["is_me"], 0)
        s2 = self._scores(r2)
        self.assertIn("You + Alex Test", s2)
        self.assertEqual(s2["You + Alex Test"]["is_me"], 1)
        self.assertEqual(json.loads(s2["You + Alex Test"]["team_members_json"]), ["You", "Alex Test"])
        with db.get_conn() as conn:
            self.assertEqual(conn.execute("SELECT is_me FROM saved_people WHERE id = ?", (pid_me,)).fetchone()["is_me"], 1)
            self.assertEqual(conn.execute("SELECT is_me FROM saved_people WHERE id = ?", (pid_other,)).fetchone()["is_me"], 0)

    def test_normalize_me_never_clears_me_and_ignores_garbage(self):
        pid = self._person("Sam Test", is_me=1)
        res = self._post("/api/disc-golf/normalize-me", {"people_ids": ["x", pid], "scores": [{"id": "nope"}, {"id": 999999, "player_name": "  "}, "junk"]})
        self.assertEqual(res["scores_updated"], 0)
        with db.get_conn() as conn:
            self.assertEqual(conn.execute("SELECT is_me FROM saved_people WHERE id = ?", (pid,)).fetchone()["is_me"], 1)

    def test_udisc_import_folds_the_apps_self_names_into_you(self):
        rounds = [{"course_name": "Maple Hollow DGC", "layout": "Main 9", "date": "2031-02-01", "holes_count": 9, "course_par": 27,
                   "scores": [{"player_name": "sam.test", "total_score": 28}, {"player_name": "Alex Test", "total_score": 31}]}]
        res = self._post("/api/disc-golf/import-udisc-commit", {"rounds": rounds, "allow_duplicates": True, "me_player": "", "me_aliases": ["sam test"]})
        self.assertEqual(res["imported_rounds"], 1)
        with db.get_conn() as conn:
            rid = conn.execute("SELECT id FROM disc_golf_rounds WHERE date = '2031-02-01'").fetchone()["id"]
        self.round_ids.append(rid)
        sc = self._scores(rid)
        self.assertIn("You", sc, "punctuation and case never make a second me (sam.test == Sam Test)")
        self.assertEqual(sc["You"]["is_me"], 1)
        self.assertEqual(sc["Alex Test"]["is_me"], 0)

    # ---- #139 ----
    def test_shot_move_updates_the_throw_and_remeasures(self):
        tee = {"lat": 40.0, "lng": -100.0}
        shots = [
            {"hole": 1, "stroke": 1, "lie": "Tee Shot", "lat": 40.0010, "lng": -100.0, "dist_ft": 365, "gps_low": True, "gps_acc_ft": 180},
            {"hole": 1, "stroke": 2, "lie": "Putt", "lat": 40.0012, "lng": -100.0, "dist_ft": 73},
            {"hole": 2, "stroke": 1, "lie": "Tee Shot", "lat": 40.0020, "lng": -100.0, "dist_ft": 100},
        ]
        rid = self._round("2031-03-01", [{"player_name": "You", "is_me": True, "total_score": 3}], shots)
        res = self._post(f"/api/disc-golf/rounds/{rid}/shots/move", {"idx": 0, "lat": 40.0005, "lng": -100.0, "tee": tee})
        out = json.loads(res["shot_log_json"])
        self.assertEqual(out[0]["lat"], 40.0005)
        self.assertTrue(out[0]["gps_adjusted"])
        self.assertNotIn("gps_low", out[0])
        self.assertNotIn("gps_acc_ft", out[0])
        self.assertAlmostEqual(out[0]["dist_ft"], 182, delta=3)        # 0.0005 deg of latitude = ~55.6 m = ~182 ft from the tee
        self.assertAlmostEqual(out[1]["dist_ft"], 255, delta=3)        # the next throw is measured from the moved one: 0.0007 deg = ~77.8 m = ~255 ft
        self.assertEqual(out[2]["dist_ft"], 100, "another hole is untouched")

    def test_shot_move_rejects_bad_input(self):
        rid = self._round("2031-03-02", [{"player_name": "You", "is_me": True, "total_score": 3}], [{"hole": 1, "stroke": 1, "lie": "Tee Shot", "lat": 40.0, "lng": -100.0}])
        for bad in ({"idx": 5, "lat": 40.0, "lng": -100.0}, {"idx": 0, "lat": 999, "lng": -100.0}, {"idx": 0, "lat": "x", "lng": 1}):
            with self.assertRaises(AssertionError):
                self._post(f"/api/disc-golf/rounds/{rid}/shots/move", bad)


if __name__ == "__main__":
    unittest.main()
