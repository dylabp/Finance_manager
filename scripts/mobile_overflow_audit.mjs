#!/usr/bin/env node
// Phone PWA horizontal-overflow audit (no dependencies, Node 22+).
//
// Drives headless Chrome over raw CDP against a SCRATCH phone PWA (never real data or the live
// 8742/8750 instances). Enables every tab, opens each one and each in-app subtab chip, and reports:
//   - the page or an element sticking out past the viewport (outside intentional scroll strips)
//   - an element sticking out past its own card (.m-card / .m-med-card / details)
//   - a button hidden under the floating + (FAB) once scrolled to the bottom
//
// usage:
//   node scripts/mobile_overflow_audit.mjs --out <dir> --phone http://127.0.0.1:<port>/m/
//        --phone-user U --phone-pass P [--phone-register] [--widths 360,375,390] [--tabs meds,money]
//        [--themes dark,light] [--density ultra] [--shots] [--chrome google-chrome-stable]
import { spawn } from "node:child_process";
import { mkdirSync, writeFileSync, mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

const arg = (k, d) => { const i = process.argv.indexOf("--" + k); return i < 0 ? d : (process.argv[i + 1] && !process.argv[i + 1].startsWith("--") ? process.argv[i + 1] : true); };
const OUT = arg("out"); const PHONE = arg("phone");
if (!OUT || !PHONE) { console.error("--out <dir> and --phone <url> required"); process.exit(2); }
const CHROME = arg("chrome", "google-chrome-stable");
const WIDTHS = String(arg("widths", "360,375,390")).split(",").map(Number);
const THEMES = String(arg("themes", "dark,light")).split(",");
const ONLY_TABS = arg("tabs", "") ? String(arg("tabs")).split(",") : null;
const DENSITY = arg("density", "");
const SHOTS = !!arg("shots", false);
mkdirSync(OUT, { recursive: true });

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const PORT = 19700 + Math.floor(Math.random() * 250);
const profile = mkdtempSync(join(tmpdir(), "ll-ovf-"));
const chrome = spawn(CHROME, [`--remote-debugging-port=${PORT}`, `--user-data-dir=${profile}`, "--headless=new", "--no-sandbox", "--disable-gpu", "--no-first-run", "--hide-scrollbars", "about:blank"], { stdio: "ignore" });
const cleanup = () => { try { chrome.kill(); } catch {} try { rmSync(profile, { recursive: true, force: true }); } catch {} };
process.on("exit", cleanup); process.on("SIGINT", () => process.exit(1));

async function connect() {
  for (let i = 0; i < 60; i++) {
    try { const j = await (await fetch(`http://127.0.0.1:${PORT}/json/list`)).json(); const pg = j.find((t) => t.type === "page"); if (pg) return pg.webSocketDebuggerUrl; } catch {}
    await sleep(250);
  }
  throw new Error("chrome did not start");
}
const ws = new WebSocket(await connect());
await new Promise((r) => (ws.onopen = r));
let nid = 0; const pend = new Map();
ws.onmessage = (m) => { const d = JSON.parse(m.data); if (d.id && pend.has(d.id)) { const { res, rej } = pend.get(d.id); pend.delete(d.id); d.error ? rej(new Error(d.error.message)) : res(d.result); } };
const send = (method, params = {}) => new Promise((res, rej) => { const id = ++nid; pend.set(id, { res, rej }); ws.send(JSON.stringify({ id, method, params })); });
const ev = async (expr) => { const r = await send("Runtime.evaluate", { expression: expr, awaitPromise: true, returnByValue: true }); if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description || "eval failed"); return r.result.value; };
await send("Page.enable"); await send("Runtime.enable");
ws.addEventListener("message", (m) => { const d = JSON.parse(m.data); if (process.env.AUDIT_DEBUG && d.method === "Runtime.exceptionThrown") console.log("page exception:", d.params.exceptionDetails.exception?.description?.slice(0, 300) || d.params.exceptionDetails.text); });
// Tabs are bound by closures inside app.js, so expose state/render to the audit by rewriting the response in flight.
// Nothing on disk or in the product changes.
await send("Network.enable"); await send("Network.setBypassServiceWorker", { bypass: true }); await send("Network.setCacheDisabled", { cacheDisabled: true });
await send("Fetch.enable", { patterns: [{ urlPattern: "*/m/app.js*", requestStage: "Response" }] });
const HOOK_AT = "\n  boot();\n})();";
ws.addEventListener("message", async (m) => {
  const d = JSON.parse(m.data); if (d.method !== "Fetch.requestPaused") return;
  const id = d.params.requestId; if (process.env.AUDIT_DEBUG) console.log("paused", d.params.request.url, d.params.responseStatusCode);
  try {
    const body = await send("Fetch.getResponseBody", { requestId: id });
    let txt = Buffer.from(body.body, body.base64Encoded ? "base64" : "utf8").toString("utf8");
    if (!txt.includes(HOOK_AT)) throw new Error("hook anchor not found in app.js");
    txt = txt.replace(HOOK_AT, "\n  window.__llAudit = { state, render, tbl: (n) => state.snapshot.tables[n] || (state.snapshot.tables[n] = []), Starter };" + HOOK_AT);
    await send("Fetch.fulfillRequest", { requestId: id, responseCode: 200, responseHeaders: [{ name: "Content-Type", value: "application/javascript" }, { name: "Cache-Control", value: "no-store" }], body: Buffer.from(txt).toString("base64") });
  } catch (e) { console.log("hook failed: " + e.message); await send("Fetch.continueRequest", { requestId: id }).catch(() => {}); }
});

async function setViewport(w, dark) {
  await send("Emulation.setDeviceMetricsOverride", { width: w, height: 800, deviceScaleFactor: 1, mobile: true });
  await send("Emulation.setTouchEmulationEnabled", { enabled: true }); // coarse pointer: the 44px tap floor applies
  await send("Emulation.setEmulatedMedia", { features: [{ name: "prefers-color-scheme", value: dark ? "dark" : "light" }] });
}
async function shot(name) {
  const lm = await send("Page.getLayoutMetrics"); const h = Math.min(4000, Math.ceil(lm.cssContentSize?.height || lm.contentSize.height));
  const r = await send("Page.captureScreenshot", { format: "png", captureBeyondViewport: true, clip: { x: 0, y: 0, width: lm.cssContentSize?.width || lm.contentSize.width, height: h, scale: 1 } });
  writeFileSync(join(OUT, name + ".png"), Buffer.from(r.data, "base64"));
}
async function goto(url) {
  await send("Page.navigate", { url }); await sleep(1500);
  // 60+ scripts with the cache off: wait for the app to finish booting (the hook is defined at the end of app.js)
  for (let i = 0; i < 40; i++) { if (await ev(`document.readyState === "complete" && !!window.__llAudit`).catch(() => false)) break; await sleep(500); }
  await sleep(700);
}

// ---- measuring (runs inside the page)
const MEASURE = `(() => {
  const vw = document.documentElement.clientWidth, vh = window.innerHeight;
  const de = document.documentElement;
  const out = { vw, docOverflow: de.scrollWidth - vw, wide: [], cardEscape: [], fab: [] };
  const scroller = (p) => { const cs = getComputedStyle(p); return (cs.overflowX === "auto" || cs.overflowX === "scroll") && p.scrollWidth > p.clientWidth + 1; };
  const inScroll = (el) => { for (let p = el.parentElement; p && p !== document.body; p = p.parentElement) if (scroller(p)) return true; return false; };
  const label = (el) => { const id = el.id ? "#" + el.id : ""; const cls = (typeof el.className === "string" && el.className) ? "." + el.className.trim().split(/\\s+/).slice(0, 2).join(".") : ""; return el.tagName.toLowerCase() + id + cls + " " + (el.textContent || "").trim().slice(0, 24).replace(/\\s+/g, " "); };
  const seen = new Set();
  const main = document.querySelector(".m-main");
  if (!main) return { ...out, nomain: true };
  for (const el of main.querySelectorAll("*")) {
    const r = el.getBoundingClientRect(), cs = getComputedStyle(el);
    if (!r.width || !r.height || cs.visibility === "hidden" || cs.display === "none") continue;
    if (el.closest("details:not([open]) > :not(summary)")) continue;
    if (inScroll(el)) continue;
    if (r.right > vw + 1 || r.left < -1) { const k = label(el); if (!seen.has(k) && out.wide.length < 10) { seen.add(k); out.wide.push({ el: k, right: Math.round(r.right), left: Math.round(r.left) }); } continue; }
    const card = el.closest(".m-card, .m-med-card, details");
    if (card && card !== el) { const c = card.getBoundingClientRect(); if (r.right > c.right + 1 && !el.closest(".m-chip-row,.m-subtab-bar")) { const k = label(el); if (!seen.has("c" + k) && out.cardEscape.length < 10) { seen.add("c" + k); out.cardEscape.push({ el: k, over: Math.round(r.right - c.right) }); } } }
  }
  // FAB overlap: scroll to the bottom and see whether a control sits under the + button
  const fab = document.getElementById("btn-m-fab");
  if (fab) {
    window.scrollTo(0, document.documentElement.scrollHeight);
    const f = fab.getBoundingClientRect();
    for (const el of main.querySelectorAll("button,a[href],input,select,textarea,summary,[role=button]")) {
      const r = el.getBoundingClientRect(); if (!r.width || !r.height || !el.checkVisibility({ checkVisibilityCSS: true, contentVisibilityAuto: true })) continue;
      const ox = Math.min(r.right, f.right) - Math.max(r.left, f.left), oy = Math.min(r.bottom, f.bottom) - Math.max(r.top, f.top);
      if (ox > 2 && oy > 2) out.fab.push({ el: label(el) });
    }
    window.scrollTo(0, 0);
  }
  return out;
})()`;

const results = [];
function record(page, w, theme, m) {
  const bad = m.docOverflow > 1 || m.wide?.length || m.cardEscape?.length || m.fab?.length;
  results.push({ page, width: w, theme, bad, ...m });
  const flag = m.nomain ? "skip" : bad ? "FAIL" : "ok";
  if (flag !== "ok") console.log(`${flag.padEnd(4)} ${String(page).padEnd(26)} ${w}px ${theme}  doc=${m.docOverflow ?? "-"} wide=${m.wide?.length ?? 0} card=${m.cardEscape?.length ?? 0} fab=${m.fab?.length ?? 0}${m.wide?.[0] ? "  e.g. " + m.wide[0].el : m.cardEscape?.[0] ? "  e.g. " + m.cardEscape[0].el : m.fab?.[0] ? "  e.g. " + m.fab[0].el : ""}`);
}

// ---- phone session
const setv = (id, v) => ev(`(() => { const e = document.getElementById("${id}"); if (!e) return false; Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value").set.call(e, ${JSON.stringify(v)}); e.dispatchEvent(new Event("input", { bubbles: true })); return true; })()`);
async function dismiss() {
  for (let i = 0; i < 6; i++) {
    const hit = await ev(`(() => { for (const id of ["btn-rec-done", "m-obn-ok", "m-sheet-x-close"]) { const b = document.getElementById(id); if (b) { b.click(); return id; } } const nn = [...document.querySelectorAll("button")].find((b) => /^\\s*(Not now|Maybe later)\\s*$/i.test(b.textContent)); if (nn) { nn.click(); return "x"; } return ""; })()`);
    if (!hit) break; await sleep(500);
  }
}
async function register(user, pass) {
  await goto(PHONE);
  if (!(await ev(`!!document.getElementById("au-tab-reg")`))) return;
  await ev(`document.getElementById("au-tab-reg").click()`); await sleep(500);
  await setv("au-username", user); await setv("au-password", pass);
  await ev(`document.getElementById("m-auth-submit").click()`); await sleep(6500);
}
async function signIn(user, pass) {
  await goto(PHONE);
  if (await ev(`!!document.getElementById("au-username")`)) {
    await setv("au-username", user); await setv("au-password", pass);
    await ev(`(() => { const k = document.getElementById("au-keep-login"); if (k && !k.checked) k.click(); })()`);
    await ev(`document.getElementById("m-auth-submit").click()`); await sleep(6500);
  }
  await dismiss();
}
// Tabs are bound with onclick at render time, so navigate by clicking a real [data-m-tab] button.
// Everything tab keys live in ALL_MOBILE_TABS; read them from the served app.js.
async function tabKeys() {
  const src = await (await fetch(new URL("app.js", PHONE))).text();
  const a = src.indexOf("const ALL_MOBILE_TABS = ["); const b = src.indexOf("];", a);
  return [...src.slice(a, b).matchAll(/\["([a-z_0-9]+)",/g)].map((m) => m[1]);
}
async function openTab(k) {
  const ok = await ev(`(() => { const a = window.__llAudit; if (!a) return false; localStorage.setItem("ll_m_disabled_tabs", "[]"); a.state.tab = ${JSON.stringify(k)}; a.state.moreSub = ""; try { a.render(); } catch (e) { window.__llAuditErr = String(e && e.stack || e); return false; } return true; })()`);
  await sleep(700); await dismiss(); 
  if (!ok) console.log("  render error: " + await ev("window.__llAuditErr || 'no hook'"));
  const landed = await ev(`window.__llAudit.state.tab`);
  if (landed !== k) console.log(`  note: ${k} redirected to ${landed}`);
  return ok && landed === k && (await ev(`!!document.querySelector(".m-main")`));
}
// made-up rows that exercise the rigid button rows: two-slot med (one taken), PRN med, paused med, plan
async function seed() {
  return ev(`(() => { const a = window.__llAudit; if (!a || !a.state.snapshot) return "no snapshot";
    const S = a.Starter; if (S && !S.hasSampleData(a.state.snapshot)) a.state.snapshot = S.buildSampleSnapshot("Audit User");
    const t = a.state.snapshot.tables; const d = new Date().toISOString().slice(0, 10);
    t.medications = [
      { id: 101, name: "Audit Medication With A Rather Long Name", dosage: "200 mg", schedule_type: "daily", times_of_day: "08:00,20:00", pills_remaining: 3, refill_remind_at: 7, active: 1 },
      { id: 102, name: "Audit Prn Med", dosage: "1 tab", schedule_type: "as_needed", pills_remaining: 12, active: 1 },
      { id: 103, name: "Audit Paused Med", dosage: "5 mg", schedule_type: "daily", times_of_day: "09:00", pills_remaining: 4, active: 0 },
    ];
    t.medication_logs = [{ id: 1, med_id: 101, log_date: d, log_time: "08:00", status: "taken", slot: "08:00" }];
    t.medication_plans = [{ id: 1, name: "Audit Taper Plan", med_id: 101, start_date: d, steps_json: JSON.stringify([{ label: "Step one", duration_days: 7, dosage: "200 mg", times: ["08:00"] }, { label: "Step two", duration_days: 7, dosage: "100 mg", times: ["08:00"] }]) }];
    a.render(); return "seeded";
  })()`);
}
// every in-app subtab / chip that navigates: open each in turn
const SUBSEL = `.m-subtab, .m-subtab-bar [data-m-well-sub], .m-subtab-bar [data-m-school-sub], .m-subtab-bar [data-m-veh-sub]`;
async function main() {
  const user = arg("phone-user", "auditor"), pass = arg("phone-pass", "");
  await setViewport(390, true);
  if (arg("phone-register", false)) { await register(user, pass); console.log("registered scratch account"); }
  await signIn(user, pass);
  // make every tab reachable, then reload so the nav is rebuilt
  await ev(`(() => { localStorage.setItem("ll_m_disabled_tabs", "[]"); ${DENSITY ? `localStorage.setItem("ll_m_density", ${JSON.stringify(DENSITY)});` : ""} })()`);
  await signIn(user, pass);
  console.log("seed:", await seed());
  console.log("debug:", await ev(`typeof window.__llAudit + " ctx=" + typeof window.__llMobileSearchCtx + " delegated=" + window.__llDelegated + " | " + (window.__llAudit ? window.__llAudit.state.screen + " snapshot=" + !!window.__llAudit.state.snapshot : "") + " | " + document.body.innerText.slice(0, 120).replace(/\\s+/g, " ")`));
  await shot("debug_after_seed");
  let keys = await tabKeys(); if (ONLY_TABS) keys = keys.filter((k) => ONLY_TABS.includes(k));
  console.log(`${keys.length} tabs: ${keys.join(" ")}`);
  for (const theme of THEMES) for (const w of WIDTHS) {
    await setViewport(w, theme === "dark");
    await ev(`localStorage.setItem("ll_m_theme_mode", ${JSON.stringify(theme)})`);
    await signIn(user, pass); await seed();
    for (const k of keys) {
      if (!(await openTab(k))) { console.log(`skip ${k}: no [data-m-tab] reachable`); if (SHOTS) await shot(`skip_${k}_${w}`); console.log("  tabs seen: " + await ev(`[...new Set([...document.querySelectorAll("[data-m-tab]")].map((b) => b.dataset.mTab))].join(",") + " | " + document.body.innerText.slice(0, 160).replace(/\\s+/g, " ")`)); continue; }
      record(k, w, theme, await ev(MEASURE));
      if (SHOTS && w === 375) await shot(`${k}_${w}_${theme[0]}`);
      const n = await ev(`document.querySelectorAll(${JSON.stringify(SUBSEL)}).length`);
      for (let i = 0; i < n; i++) {
        const name = await ev(`(() => { const b = document.querySelectorAll(${JSON.stringify(SUBSEL)})[${i}]; if (!b) return ""; const t = b.textContent.replace(/\\s+/g, " ").trim().slice(0, 18); b.click(); return t; })()`);
        if (!name) break;
        await sleep(700);
        record(`${k} > ${name}`, w, theme, await ev(MEASURE));
        if (SHOTS && w === 375) await shot(`${k}_${name.replace(/\W+/g, "_")}_${w}_${theme[0]}`);
      }
    }
  }
}
try { await main(); } finally {
  writeFileSync(join(OUT, "overflow.json"), JSON.stringify(results, null, 1));
  const bad = results.filter((r) => r.bad);
  console.log(`\n${results.length} checks, ${bad.length} failing; details in ${join(OUT, "overflow.json")}`);
  cleanup(); process.exit(bad.length ? 1 : 0);
}
