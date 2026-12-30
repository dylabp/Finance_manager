"""Regression: desktop buttons that "do nothing" because two elements shared one id.

Root cause (seen as the dead "Run Setup Wizard" button in Virtual File Cabinet): the empty-state card
reused the id of a header toolbar button, and the module bound its handler with
`document.getElementById(id)`, which only returns the FIRST match. The card's button looked fine and
did nothing.

For every state of File Cabinet and Workout Plans this test, under node with a tiny stub `document`:
  * renders the view and checks that no id is used twice,
  * wires the view up and checks that every rendered `btn-*` button received a click handler,
  * clicks the empty-state buttons and checks that a modal really opens.

Run:  cd finance_manager && python3 -m unittest tests.test_dead_buttons -v
Stdlib only; skipped when node is missing. All fixtures are made up.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# Runs inside node. argv[1] = module path, argv[2] = JSON list of scenarios.
_RUNNER = r"""
const fs = require("fs"), vm = require("vm");
const [file, scenariosJson, globalName] = process.argv.slice(1);
const scenarios = JSON.parse(scenariosJson);

function fakeEl(id) {
  const el = {
    id, onclick: null, dataset: {}, style: {}, value: "", checked: false, textContent: "", innerHTML: "",
    classList: { add() {}, remove() {}, toggle() {}, contains: () => false },
    addEventListener() {}, removeEventListener() {}, focus() {}, click() {},
    querySelector: () => fakeEl("q"), querySelectorAll: () => [], closest: () => null, appendChild() {}, setAttribute() {},
  };
  return el;
}

const results = [];
for (const sc of scenarios) {
  const out = { name: sc.name, dupIds: [], unwired: [], notOpening: [], error: "" };
  try {
    let html = "";
    let ids = [];
    const els = {};
    let permissive = false;
    const doc = {
      getElementById: (id) => {
        if (els[id]) return els[id];
        return permissive ? fakeEl(id) : null;
      },
      querySelectorAll: () => [],
      querySelector: () => null,
      addEventListener() {}, createElement: () => fakeEl("c"), body: fakeEl("body"),
    };
    const sandbox = { window: {}, document: doc, console, setTimeout, clearTimeout, TextEncoder, TextDecoder, URL, atob, btoa, Blob, Uint8Array, localStorage: { getItem: () => null, setItem() {} } };
    sandbox.window.document = doc;
    sandbox.globalThis = sandbox;
    vm.createContext(sandbox);
    vm.runInContext(fs.readFileSync(file, "utf8"), sandbox, { filename: file });
    const mod = sandbox.window[globalName];
    const state = JSON.parse(JSON.stringify(sc.state || {}));
    html = mod.renderView(sc.data, state);
    ids = [...html.matchAll(/\bid="([^"]+)"/g)].map((m) => m[1]);
    const seen = new Set();
    for (const id of ids) { if (seen.has(id)) out.dupIds.push(id); seen.add(id); }
    for (const id of seen) els[id] = fakeEl(id);

    const opened = [];
    const noop = () => {};
    const args = { cabData: sc.data, wpData: sc.data, state, api: async () => ({}), toast: noop,
      openModal: (title) => { opened.push(title); }, closeModal: noop, renderCurrentView: noop };
    mod.wireEvents(args);
    const buttonIds = [...seen].filter((id) => id.startsWith("btn-"));
    // ids that are bound with .onclick; the rest are delegated or handled elsewhere and must be listed in sc.delegated
    out.unwired = buttonIds.filter((id) => typeof els[id].onclick !== "function" && !(sc.delegated || []).includes(id));
    permissive = true;
    for (const id of (sc.mustOpenModal || [])) {
      opened.length = 0;
      if (!els[id]) { out.notOpening.push(id + " (not rendered)"); continue; }
      try { const r = els[id].onclick && els[id].onclick({ preventDefault() {}, target: els[id] }); if (r && r.catch) r.catch(() => {}); } catch (e) { /* later modal wiring may need a real DOM */ }
      if (!opened.length) out.notOpening.push(id);
    }
  } catch (e) {
    out.error = String(e && e.stack || e);
  }
  results.push(out);
}
process.stdout.write(JSON.stringify(results));
"""


def _run(module: str, global_name: str, scenarios: list[dict]) -> list[dict]:
    node = shutil.which("node")
    if not node:
        raise unittest.SkipTest("node is not installed")
    res = subprocess.run(
        [node, "-e", _RUNNER, str(ROOT / "static" / module), json.dumps(scenarios), global_name],
        capture_output=True, text=True, timeout=60,
    )
    if res.returncode != 0:
        raise AssertionError(res.stderr)
    return json.loads(res.stdout)


def _check(test: unittest.TestCase, results: list[dict]) -> None:
    for r in results:
        with test.subTest(r["name"]):
            test.assertEqual(r["error"], "", r["error"])
            test.assertEqual(r["dupIds"], [], "ids used more than once: getElementById would bind only the first")
            test.assertEqual(r["unwired"], [], "buttons rendered without a click handler")
            test.assertEqual(r["notOpening"], [], "buttons whose click did not open a modal")


_DRAWER = {"id": 1, "name": "Taxes", "icon": "🧾", "color_hex": "#3b82f6", "description": "demo"}
_FILE = {"id": 1, "drawer_id": 1, "title": "Demo scan", "doc_type": "tax_form", "has_blob": False, "size_bytes": 0,
         "is_starred": 0, "is_double_encrypted": 0, "tags": "a,b", "created_at": "2025-01-01"}


class FileCabinetButtons(unittest.TestCase):
    def test_every_state(self) -> None:
        empty = {"drawers": [], "items": [], "stats": {}, "security": {}, "starter_drawers": []}
        full = {"drawers": [_DRAWER], "items": [_FILE], "stats": {"drawer_count": 1, "item_count": 1}, "security": {},
                "starter_drawers": []}
        scenarios = [
            # the reported bug: brand-new cabinet, wizard not run yet
            {"name": "empty, wizard not run", "data": empty, "state": {"meta": {"settings": {}}},
             "mustOpenModal": ["btn-cab-wizard", "btn-cab-wizard-empty", "btn-cab-wizard-banner",
                               "btn-cab-add-file", "btn-cab-add-file-empty"]},
            {"name": "empty, wizard done", "data": empty,
             "state": {"meta": {"settings": {"cabinet_wizard_done": "true"}}},
             "mustOpenModal": ["btn-cab-wizard", "btn-cab-wizard-empty", "btn-cab-add-file", "btn-cab-add-file-empty"]},
        ]
        for layout in ("drawers", "grid", "gallery", "list", "split", "timeline"):
            scenarios.append({"name": f"with data, {layout}", "data": full,
                              "state": {"cabLayout": layout, "meta": {"settings": {"cabinet_wizard_done": "true"}}},
                              "mustOpenModal": ["btn-cab-wizard", "btn-cab-add-file"]})
        _check(self, _run("file_cabinet.js", "LifeLedgerFileCabinet", scenarios))


class WorkoutPlanButtons(unittest.TestCase):
    def test_every_state(self) -> None:
        empty = {"plans": [], "items": []}
        one = {"plans": [{"id": 1, "name": "Demo plan", "items": []}], "items": []}
        scenarios = [
            {"name": "no plans", "data": empty, "state": {},
             "mustOpenModal": ["btn-wp-import", "btn-wp-import-empty", "btn-wp-new", "btn-wp-new-empty"]},
            {"name": "one plan", "data": one, "state": {}, "mustOpenModal": ["btn-wp-import", "btn-wp-new"]},
        ]
        _check(self, _run("workout_plans.js", "LifeLedgerWorkoutPlans", scenarios))


if __name__ == "__main__":
    unittest.main()
