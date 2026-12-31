#!/usr/bin/env node
// Settings small-screen audit (no dependencies, Node 22+).
//
// Drives headless Chrome over raw CDP against a SCRATCH desktop app and/or a SCRATCH
// phone PWA (never the real data dir or the live 8742/8750 instances) and reports
// horizontal overflow, off-screen elements, small tap targets and clipped modals for
// every Settings page.
//
// usage:
//   node scripts/settings_mobile_audit.mjs --out <dir> [--chrome google-chrome-stable]
//        [--desktop http://127.0.0.1:18742] [--phone http://127.0.0.1:18750/m/ --phone-user U --phone-pass P [--phone-register]]
//        [--widths 360,390,600,820] [--min-tap 44] [--only desktop|phone] [--pages id,id] [--shots]
import { spawn } from "node:child_process";
import { mkdirSync, writeFileSync, mkdtempSync, rmSync, readFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

const arg = (k, d) => { const i = process.argv.indexOf("--" + k); return i < 0 ? d : (process.argv[i + 1] && !process.argv[i + 1].startsWith("--") ? process.argv[i + 1] : true); };
const OUT = arg("out"); if (!OUT) { console.error("--out <dir> required"); process.exit(2); }
const CHROME = arg("chrome", "google-chrome-stable");
const DESKTOP = arg("desktop", "");
const PHONE = arg("phone", "");
const WIDTHS = String(arg("widths", "360,390,600,820")).split(",").map(Number);
const ONLY = arg("only", "");
const PAGES = arg("pages", "") ? String(arg("pages")).split(",") : null;
const SHOTS = !!arg("shots", false);
const VIEWS = arg("views", "static/views.js"); // read to list every page id in SETTINGS_GROUPS, even ones hidden in Simple mode
mkdirSync(OUT, { recursive: true });

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const PORT = 19300 + Math.floor(Math.random() * 400);
const profile = mkdtempSync(join(tmpdir(), "ll-audit-"));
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

async function setViewport(w, dark) {
  await send("Emulation.setDeviceMetricsOverride", { width: w, height: 800, deviceScaleFactor: 1, mobile: true });
  await send("Emulation.setTouchEmulationEnabled", { enabled: true });
  await send("Emulation.setEmulatedMedia", { features: [{ name: "prefers-color-scheme", value: dark ? "dark" : "light" }] });
}
async function shot(name) {
  if (!SHOTS) return;
  const r = await send("Page.captureScreenshot", { format: "png" });
  writeFileSync(join(OUT, name + ".png"), Buffer.from(r.data, "base64"));
}
async function goto(url) { await send("Page.navigate", { url }); await sleep(1800); }

// Runs inside the page: measure what sticks out of the viewport.
const MEASURE_FN = (minTap) => `(() => {
  const vw = document.documentElement.clientWidth, vh = window.innerHeight;
  const de = document.documentElement;
  const out = { vw, docOverflow: de.scrollWidth - vw, bodyOverflow: document.body.scrollWidth - vw, wide: [], small: [], modal: null };
  const inWrap = (el) => { for (let p = el.parentElement; p; p = p.parentElement) { const cs = getComputedStyle(p); if ((cs.overflowX === "auto" || cs.overflowX === "scroll" || cs.overflowX === "hidden") && p.scrollWidth > p.clientWidth + 1 && p !== document.body && p !== de) return true; } return false; };
  const label = (el) => { const id = el.id ? "#" + el.id : ""; const cls = (typeof el.className === "string" && el.className) ? "." + el.className.trim().split(/\\s+/).slice(0, 2).join(".") : ""; const nm = el.getAttribute("name") || el.getAttribute("data-settings-tab") || ""; return el.tagName.toLowerCase() + id + cls + (nm ? "[" + nm + "]" : "") + " " + (el.textContent || el.value || el.placeholder || "").trim().slice(0, 28).replace(/\\s+/g, " "); };
  const seen = new Set();
  for (const el of document.querySelectorAll("body *")) {
    const r = el.getBoundingClientRect(); const cs = getComputedStyle(el);
    if (!r.width || !r.height || cs.visibility === "hidden" || cs.display === "none" || cs.position === "fixed" && r.right <= vw + 1) continue;
    if (el.closest("[hidden],.sidebar:not(.open)")) continue;
    if (r.right > vw + 2 && !inWrap(el)) { const k = label(el); if (!seen.has(k) && out.wide.length < 12) { seen.add(k); out.wide.push({ el: k, right: Math.round(r.right), w: Math.round(r.width) }); } }
    if (el.matches("button,a[href],input:not([type=hidden]),select,textarea,[role=button],summary,label.m-menu-row") && !el.closest(".sidebar:not(.open)")) {
      const h = Math.round(r.height), w = Math.round(r.width);
      if ((h < ${minTap} || w < 32) && r.bottom > 0 && r.top < 6000 && !(el.type === "checkbox" || el.type === "radio")) { const k = label(el); if (!seen.has("s" + k) && out.small.length < 12) { seen.add("s" + k); out.small.push({ el: k, w, h }); } }
    }
  }
  const md = document.querySelector("#modal-backdrop:not(.hidden) .modal, .m-sheet");
  if (md) { const r = md.getBoundingClientRect(); out.modal = { top: Math.round(r.top), bottom: Math.round(r.bottom), vh, right: Math.round(r.right), clipped: r.bottom > vh + 1 || r.right > vw + 1 || r.top < -1 }; }
  return out;
})()`;

const MEASURE = MEASURE_FN(Number(arg("min-tap", 44))); // phone: touch target
const MEASURE_DESK = MEASURE_FN(32); // narrow desktop: mouse/trackpad
const results = [];
function record(kind, page, w, theme, m, extra = {}) {
  const bad = m.docOverflow > 1 || m.bodyOverflow > 1 || m.wide.length || (m.modal && m.modal.clipped);
  results.push({ kind, page, width: w, theme, bad, ...m, ...extra });
  const flag = bad ? "FAIL" : (m.small.length ? "tap" : "ok");
  console.log(`${flag.padEnd(4)} ${kind} ${String(page).padEnd(24)} ${w}px ${theme}  overflow=${Math.max(m.docOverflow, m.bodyOverflow)} wide=${m.wide.length} small=${m.small.length}${m.modal ? " modal" + (m.modal.clipped ? "!" : "") : ""}`);
}

// ---------------------------------------------------------------- desktop
async function desktopPages() {
  // ids come straight from SETTINGS_GROUPS markup so new pages are picked up automatically
  const src = readFileSync(VIEWS, "utf8"); const a = src.indexOf("const SETTINGS_GROUPS = ["); const b = src.indexOf("const SETTINGS_GROUP_DEFAULT_ORDER", a);
  return [...src.slice(a, b).matchAll(/\[\s*"([a-z_0-9]+)",\s*"[^"]*",\s*"[^"]*"\s*\]/g)].map((m) => m[1]);
}
async function dismissOverlays() {
  // first-run notices and wizards: click their dismiss buttons until none are left
  for (let i = 0; i < 6; i++) {
    const hit = await ev(`(() => { const m = document.querySelector('#modal-backdrop:not(.hidden), .m-sheet-backdrop') ; if (!m) return false; for (const b of m.querySelectorAll('button')) { if (/got it|skip|not now|maybe later|close|dismiss|cancel|×|✕|later/i.test(b.textContent) && b.offsetParent) { b.click(); return true; } } const x = m.querySelector('[data-close], .modal-close'); if (x) { x.click(); return true; } return false; })()`);
    if (!hit) break; await sleep(400);
  }
}
async function openDesktopSettings() {
  await ev(`(() => { const b = document.querySelector('[data-view="settings"]'); if (b) b.click(); return !!b; })()`);
  await sleep(900);
}
async function auditDesktop() {
  await setViewport(1280, false); await goto(DESKTOP);
  await dismissOverlays(); await openDesktopSettings();
  let ids = await desktopPages(); if (PAGES) ids = ids.filter((i) => PAGES.includes(i));
  console.log(`desktop: ${ids.length} settings pages`);
  for (const dark of [false, true]) for (const w of WIDTHS) {
    await setViewport(w, dark); await goto(DESKTOP); await dismissOverlays(); await openDesktopSettings();
    for (const id of ids) {
      // use the real nav button when it exists, otherwise a throwaway one (pages hidden in Simple mode still render)
      await ev(`(() => { let b = document.querySelector('.settings-nav-btn[data-settings-tab="${id}"]'); if (!b) { b = document.createElement('button'); b.dataset.settingsTab = "${id}"; (document.querySelector('.settings-pane') || document.body).appendChild(b); } b.click(); })()`);
      await sleep(700); await dismissOverlays();
      const m = await ev(MEASURE_DESK);
      record("desktop", id, w, dark ? "dark" : "light", m);
      if (SHOTS && (w === 390 || m.docOverflow > 1)) await shot(`desktop_${id}_${w}_${dark ? "d" : "l"}`);
    }
  }
}

// ---------------------------------------------------------------- phone
const setv = (id, v) => ev(`(() => { const e = document.getElementById("${id}"); if (!e) return false; Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value").set.call(e, ${JSON.stringify(v)}); e.dispatchEvent(new Event("input", { bubbles: true })); return true; })()`);
async function phoneDismiss() {
  for (let i = 0; i < 6; i++) {
    const hit = await ev(`(() => { for (const id of ["btn-rec-done", "m-obn-ok", "m-sheet-x-close"]) { const b = document.getElementById(id); if (b) { b.click(); return id; } } const nn = [...document.querySelectorAll("button")].find((b) => /^\\s*Not now\\s*$/.test(b.textContent)); if (nn) { nn.click(); return "notnow"; } return ""; })()`);
    if (!hit) break; await sleep(500);
  }
}
async function phoneRegister(user, pass) {
  // scratch servers only: the first account on a fresh server is auto-approved as admin
  await goto(PHONE);
  if (!(await ev(`!!document.getElementById("au-tab-reg")`))) return;
  await ev(`document.getElementById("au-tab-reg").click()`); await sleep(500);
  await setv("au-username", user); await setv("au-password", pass);
  await ev(`document.getElementById("m-auth-submit").click()`); await sleep(6500);
}
async function phoneSignIn(user, pass) {
  await goto(PHONE);
  if (await ev(`!!document.getElementById("au-username")`)) {
    await setv("au-username", user); await setv("au-password", pass);
    await ev(`(() => { const k = document.getElementById("au-keep-login"); if (k && !k.checked) k.click(); })()`);
    await ev(`document.getElementById("m-auth-submit").click()`); await sleep(6500);
  }
  await phoneDismiss();
}
async function phoneOpenSettings() {
  await ev(`(() => { const t = [...document.querySelectorAll("button")].find((b) => b.textContent.replace(/\\s+/g, " ").trim() === "⚙️ Settings"); if (t) t.click(); })()`);
  await sleep(900);
  if (await ev(`!!document.querySelector('[data-settings-depth="advanced"]')`)) { await ev(`document.querySelector('[data-settings-depth="advanced"]').click()`); await sleep(700); }
  return ev(`!!document.getElementById("m-settings-search")`);
}
// the rows of the Settings root, as stable keys (a page link, a sheet button or an id)
const ROWKEYS = `(() => [...document.querySelectorAll("#m-settings-default-lists .m-menu-row")].map((r, i) => ({ i, key: r.getAttribute("data-more-sub") || r.id || r.getAttribute("data-m-open-sheet") || ("row" + i), title: (r.querySelector(".m-menu-title") || r).textContent.trim().slice(0, 40) })))()`;
async function backToSettingsRoot() {
  await phoneDismiss();
  for (let i = 0; i < 3; i++) {
    if (await ev(`!!document.getElementById("m-settings-search")`)) return true;
    const ok = await ev(`(() => { const b = document.querySelector('.m-sub-back[data-more-sub="settings"], .m-sub-back'); if (b) { b.click(); return true; } return false; })()`);
    if (!ok) break; await sleep(600);
  }
  return ev(`!!document.getElementById("m-settings-search")`);
}
async function auditPhone() {
  const user = arg("phone-user", "auditor"), pass = arg("phone-pass", "");
  await setViewport(390, true);
  if (arg("phone-register", false)) { await phoneRegister(user, pass); console.log("phone: registered scratch account"); }
  await phoneSignIn(user, pass);
  if (!(await phoneOpenSettings())) { console.log("phone: could not reach Settings (signed in?)"); return; }
  const rows = await ev(ROWKEYS); console.log(`phone: ${rows.length} rows on the Settings root`);
  const themes = [["dark", 390], ["dark", 360], ["light", 390]];
  for (const [theme, w] of themes) {
    await setViewport(w, theme === "dark");
    if (theme === "light") { await backToSettingsRoot(); await ev(`document.getElementById("btn-settings-quick-mode")?.click()`); await sleep(600); }
    for (const r of rows) {
      if (PAGES && !PAGES.includes(r.key)) continue;
      if (!(await backToSettingsRoot())) {
        // some rows open another app (Social, Household…): start again from the signed-in Home
        await phoneSignIn(user, pass); if (!(await phoneOpenSettings())) { console.log("lost the Settings root before", r.key); continue; }
      }
      await ev(`document.querySelectorAll("#m-settings-default-lists .m-menu-row")[${r.i}]?.click()`); await sleep(900);
      const m = await ev(MEASURE);
      record("phone", r.key + " (" + r.title + ")", w, theme, m);
      if (SHOTS && (w === 390 || m.docOverflow > 1)) await shot(`phone_${r.key}_${w}_${theme[0]}`);
    }
  }
}

try {
  if (DESKTOP && ONLY !== "phone") await auditDesktop();
  if (PHONE && ONLY !== "desktop") await auditPhone();
} finally {
  writeFileSync(join(OUT, "audit.json"), JSON.stringify(results, null, 1));
  const bad = results.filter((r) => r.bad);
  console.log(`\n${results.length} checks, ${bad.length} with overflow/clipping; details in ${join(OUT, "audit.json")}`);
  cleanup(); process.exit(0);
}
