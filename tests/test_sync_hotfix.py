"""Sync hotfix: unsynced phone edits are never replaced by a pull, pushes run one at a time, retries back off.

* static/sync_merge.js helpers (pullAction, createSerialLock, retryDelay, classifyError) are checked in Node.
* mobile/app.js must actually use them (guards against someone undoing the wiring).

Run:  cd finance_manager && python3 -m unittest discover -s tests -v
Stdlib only, all fixtures made up.
"""
from __future__ import annotations

import re
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APP_JS = (ROOT / "mobile" / "app.js").read_text(encoding="utf-8")
DESK_JS = (ROOT / "static" / "app.js").read_text(encoding="utf-8")


def _func_body(src: str, header: str) -> str:
    """Text of `async function <header>(...) { ... }` found by brace matching."""
    i = src.index(header)
    j = src.index("{", src.index(")", i))
    depth = 0
    for k in range(j, len(src)):
        c = src[k]
        if c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                return src[i:k + 1]
    raise AssertionError("unbalanced braces after " + header)


class PureHelpers(unittest.TestCase):
    def test_helpers_in_node(self) -> None:
        node = shutil.which("node")
        if not node:
            self.skipTest("node is not installed")
        res = subprocess.run([node, str(ROOT / "tests" / "js" / "sync_hotfix_check.js")], capture_output=True, text=True, timeout=60)
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        self.assertIn("sync_hotfix_check: ok", res.stdout)


class MobileWiring(unittest.TestCase):
    def test_pull_decides_with_pullaction_and_never_replaces_dirty(self) -> None:
        body = _func_body(APP_JS, "async function _pullLatestImpl")
        self.assertIn("SM.pullAction(", body)
        # the unconditional "state.snapshot = dec" replace sits behind the pullAction decision
        self.assertRegex(body, r'action\s*===\s*"push"')
        self.assertRegex(body, r'action\s*===\s*"merge"')
        self.assertNotIn("state.dirty && state.snapshot && remoteRev > state.localRev", body)

    def test_push_and_pull_are_serialised_and_internal_calls_skip_the_lock(self) -> None:
        self.assertIn("createSerialLock()", APP_JS)
        self.assertRegex(APP_JS, r"function pushLocalToServer\(")
        self.assertRegex(APP_JS, r"function pullLatestFromServer\(")
        push_impl = _func_body(APP_JS, "async function _pushLocalImpl")
        pull_impl = _func_body(APP_JS, "async function _pullLatestImpl")
        for body in (push_impl, pull_impl):
            # a step that already holds the lock must call the _…Impl directly, or it waits on itself forever
            self.assertNotRegex(body, r"(?<![_\w])(pushLocalToServer|pullLatestFromServer)\(")
        self.assertIn("_depth", push_impl)
        self.assertIn("_depth", pull_impl)

    def test_dirty_flag_cleared_only_when_nothing_changed_during_push(self) -> None:
        body = _func_body(APP_JS, "async function _pushLocalImpl")
        self.assertIn("dirtySeq", body)
        self.assertRegex(body, r"state\.dirtySeq\s*===\s*pushSeq")
        # the base saved after a push must be the one built BEFORE the request, not the live (possibly edited) snapshot
        self.assertIn("buildSyncBaseNow(state.snapshot", body)
        self.assertNotRegex(body, r"saveSyncBase\(state\.snapshot,\s*state\.localRev\)")

    def test_mark_dirty_schedules_a_push_and_counts_the_edit(self) -> None:
        mark = _func_body(APP_JS, "function markDirty")
        self.assertIn("noteLocalChange()", mark)
        self.assertIn("scheduleAutoPush(", mark)
        note = _func_body(APP_JS, "function noteLocalChange")
        self.assertIn("dirtySeq", note)

    def test_no_raw_dirty_assignment_outside_the_known_places(self) -> None:
        # every other write to the flag must go through noteLocalChange() so the edit counter stays truthful
        lines = [i + 1 for i, ln in enumerate(APP_JS.splitlines()) if re.search(r"state\.dirty\s*=\s*true", ln)]
        self.assertEqual(len(lines), 2, f"raw `state.dirty = true` at lines {lines}: use noteLocalChange()")

    def test_chip_never_says_dirty(self) -> None:
        self.assertNotRegex(APP_JS, r'\?\s*"Dirty"')
        self.assertIn("syncChipParts()", APP_JS)

    def test_blob_requests_time_out_and_failures_are_marked_transient(self) -> None:
        api = _func_body(APP_JS, "async function api(path")
        self.assertIn("AbortController", api)
        self.assertIn("transient = true", api)

    def test_failures_retry_and_resume_paths_sync(self) -> None:
        self.assertIn("scheduleSyncRetry()", _func_body(APP_JS, "async function _pushLocalImpl"))
        self.assertIn("scheduleSyncRetry()", _func_body(APP_JS, "async function _pullLatestImpl"))
        self.assertIn("flushPendingPush()", APP_JS)
        self.assertRegex(APP_JS, r'addEventListener\("pagehide",\s*flushPendingPush\)')


class DesktopWiring(unittest.TestCase):
    def test_desktop_push_and_smart_sync_are_single_flight(self) -> None:
        self.assertIn("createSerialLock()", DESK_JS)
        self.assertRegex(DESK_JS, r"async function _pushEncryptedSnapshotImpl\(")
        self.assertRegex(DESK_JS, r"function pushEncryptedSnapshot\(")
        self.assertRegex(DESK_JS, r"async function _runSmartSyncImpl\(")
        for header in ("async function _pushEncryptedSnapshotImpl", "async function _runSmartSyncImpl"):
            body = _func_body(DESK_JS, header)
            self.assertNotRegex(body, r"(?<![_\w])(pushEncryptedSnapshot|runSmartSync)\(", header + " calls the locked wrapper")

    def test_read_only_endpoints_do_not_trigger_a_push(self) -> None:
        i = DESK_JS.index("_AUTO_SYNC_SKIP")
        rule = DESK_JS[i:i + 900].replace("\\", "")
        for ep in ("plaid/test-connection", "teller/test-connection", "notifications/(test|check-now)", "email/test", "udisc-preview"):
            self.assertIn(ep, rule, ep)
        self.assertIn("_AUTO_SYNC_SKIP.test(", _func_body(DESK_JS, "function scheduleAutoSyncIfEnabled"))


if __name__ == "__main__":
    unittest.main()
