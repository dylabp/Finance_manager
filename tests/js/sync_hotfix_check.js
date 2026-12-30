// Pure-helper checks for static/sync_merge.js (pullAction, createSerialLock, retryDelay, classifyError).
// Run by tests/test_sync_hotfix.py; exits non-zero on the first failed assertion.
"use strict";
const assert = require("assert");
const path = require("path");
global.window = undefined;
require(path.join(__dirname, "..", "..", "static", "sync_merge.js"));
const SM = globalThis.LL_SYNCMERGE;
const tick = (ms = 0) => new Promise((r) => setTimeout(r, ms));

// ---- pullAction: the data-loss regression is "dirty + same revision must NOT replace" ----
const A = (o) => SM.pullAction(Object.assign({ force: false, dirty: false, hasSnapshot: true, localRev: 5, remoteRev: 5 }, o));
assert.strictEqual(A({}), "uptodate");
assert.strictEqual(A({ remoteRev: 7 }), "replace");                       // clean and behind: take the server copy
assert.strictEqual(A({ remoteRev: 3 }), "replace");                       // server rolled back, nothing unsynced
assert.strictEqual(A({ dirty: true }), "push");                           // unsynced edits on the server's revision
assert.strictEqual(A({ dirty: true, remoteRev: 7 }), "merge");            // server ahead: merge
assert.strictEqual(A({ dirty: true, remoteRev: 3 }), "merge");            // server behind: still never a replace
assert.strictEqual(A({ force: true, dirty: true }), "replace");           // explicit Force Pull keeps its meaning
assert.strictEqual(A({ hasSnapshot: false, dirty: true }), "replace");    // nothing loaded locally
for (const rev of [0, 1, 5, 6, 99]) {
  assert.notStrictEqual(A({ dirty: true, remoteRev: rev }), "replace", `dirty must never replace (remoteRev ${rev})`);
}

// ---- retryDelay: 2s doubling, capped at 5 min, +/-20% jitter ----
assert.strictEqual(SM.retryDelay(0, () => 0.5), 2000);
assert.strictEqual(SM.retryDelay(1, () => 0.5), 4000);
assert.strictEqual(SM.retryDelay(3, () => 0.5), 16000);
assert.strictEqual(SM.retryDelay(50, () => 0.5), 300000);
assert.strictEqual(SM.retryDelay(2, () => 0), Math.round(8000 * 0.8));
assert.strictEqual(SM.retryDelay(2, () => 1), Math.round(8000 * 1.2));
assert.strictEqual(SM.retryDelay(-3, () => 0.5), 2000);
for (let i = 0; i < 200; i++) {
  const d = SM.retryDelay(4);
  assert.ok(d >= 25600 && d <= 38400, `jitter out of range: ${d}`);
}

// ---- classifyError ----
const C = (status, extra) => SM.classifyError(Object.assign({ status }, extra));
assert.strictEqual(C(401), "auth");
assert.strictEqual(C(413), "quota");
assert.strictEqual(C(409), "conflict");
assert.strictEqual(C(403), "blocked");
assert.strictEqual(C(undefined), "transient");        // fetch threw: offline, DNS, abort
assert.strictEqual(C(undefined, { transient: true }), "transient");
assert.strictEqual(C(500), "transient");
assert.strictEqual(C(502), "transient");
assert.strictEqual(C(429), "transient");
assert.strictEqual(C(408), "transient");
assert.strictEqual(C(400), "fatal");
assert.strictEqual(SM.classifyError(null), "transient");

// ---- createSerialLock ----
(async () => {
  // runs one at a time, in order
  {
    const lock = SM.createSerialLock();
    const log = [];
    let running = 0, maxRunning = 0;
    const task = (name, ms) => lock.run(async () => {
      running++; maxRunning = Math.max(maxRunning, running);
      log.push("start " + name); await tick(ms); log.push("end " + name); running--; return name;
    });
    const res = await Promise.all([task("a", 15), task("b", 5), task("c", 1)]);
    assert.deepStrictEqual(res, ["a", "b", "c"]);
    assert.strictEqual(maxRunning, 1, "tasks overlapped");
    assert.deepStrictEqual(log, ["start a", "end a", "start b", "end b", "start c", "end c"]);
  }
  // a task that throws still releases the lock
  {
    const lock = SM.createSerialLock();
    const bad = lock.run(async () => { throw new Error("boom"); });
    await assert.rejects(bad, /boom/);
    assert.strictEqual(await lock.run(async () => "after"), "after");
    const sync = lock.run(() => { throw new Error("sync throw"); });
    await assert.rejects(sync, /sync throw/);
    assert.strictEqual(await lock.run(async () => "still ok"), "still ok");
  }
  // same key while still WAITING coalesces into one run; a call during the RUN queues a fresh one (it carries newer edits)
  {
    const lock = SM.createSerialLock();
    let runs = 0;
    const push = () => lock.run(async () => { runs++; await tick(10); return runs; }, "push");
    const first = push();                       // starts
    await tick(2);                              // let it begin: from here on it is RUNNING, not waiting
    const q1 = push(), q2 = push(), q3 = push(); // queue behind it: one shared run
    assert.strictEqual(q1, q2); assert.strictEqual(q2, q3);
    assert.notStrictEqual(first, q1);
    const out = await Promise.all([first, q1, q2, q3]);
    assert.strictEqual(runs, 2, "ten quick edits must queue one extra push, not ten");
    assert.deepStrictEqual(out, [1, 2, 2, 2]);
    // after everything drained the key is free again
    assert.strictEqual(await push(), 3);
  }
  // different keys / no key never coalesce
  {
    const lock = SM.createSerialLock();
    let runs = 0;
    await Promise.all([lock.run(async () => { runs++; }), lock.run(async () => { runs++; }), lock.run(async () => { runs++; }, "pull"), lock.run(async () => { runs++; }, "push")]);
    assert.strictEqual(runs, 4);
  }
  // a hung task holds the lock until it settles (the app bounds this with fetch timeouts)
  {
    const lock = SM.createSerialLock();
    let release;
    const hung = lock.run(() => new Promise((r) => { release = r; }));
    let ran = false;
    const next = lock.run(async () => { ran = true; });
    await tick(20);
    assert.strictEqual(ran, false);
    release();
    await Promise.all([hung, next]);
    assert.strictEqual(ran, true);
  }
  console.log("sync_hotfix_check: ok");
})().catch((e) => { console.error(e); process.exit(1); });
