/* Desktop "📱 iPhone & Automations" guided setup (Settings tab).
 * Mounts into #ios-hub-root. Uses the shared goal/step data in shortcuts_guides.js (window.LL_SHORTCUTS).
 * Private links are created at runtime on the user's own sync server and live only in memory here (shown once). */
window.LifeLedgerIosHub = (function () {
  "use strict";
  const S = { goal: "", step: 0, token: "", tokens: [], inbox: 0, testMsg: "", testOk: false, pt: null, pullMsg: "", guide: "health", loaded: false, err: "", metrics: ["steps"] };

  const esc = (v) => String(v == null ? "" : v).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;").replace(/'/g, "&#39;");
  const base = (ctx) => String((ctx.getCfg() || {}).server_url || "").replace(/\/+$/, "");
  const signedIn = (ctx) => Boolean((ctx.getCfg() || {}).has_token && (ctx.getCfg() || {}).server_url);

  const wiz = (ctx, goal) => (goal ? window.LL_SHORTCUTS.wizard(goal, base(ctx), { metrics: S.metrics }) : null);

  function stopPoll() { if (S.pt) { clearInterval(S.pt); S.pt = null; } }

  async function load(ctx, root) {
    if (!signedIn(ctx)) { S.loaded = true; draw(ctx, root); return; }
    try {
      const r = await ctx.syncRelay("GET", "/sync/v1/shortcuts/tokens");
      if (r && r.ok && r.data) { S.tokens = r.data.tokens || []; S.inbox = Number(r.data.inbox_count || 0); S.err = ""; }
      else S.err = (r && r.error) || "Couldn't reach your sync server.";
    } catch (e) { S.err = (e && e.message) || "Couldn't reach your sync server."; }
    S.loaded = true;
    draw(ctx, root);
  }

  function goalCard(g) {
    return `<button type="button" class="ios-goal" data-ios-goal="${esc(g.id)}"><span class="ios-goal-ico">${g.ico}</span><span class="ios-goal-txt"><strong>${esc(g.title)}</strong><small>${esc(g.sub)}</small></span><span class="ios-chev">›</span></button>`;
  }

  function stepBody(st, w, ctx) {
    const paras = (st.p || []).map((x) => `<p class="ios-p">${x}</p>`).join("");
    if (st.type === "link") {
      if (!signedIn(ctx)) return `${paras}<div class="vault-security-banner warn" style="margin:0"><span>ℹ️</span><div>Sign in under <button type="button" class="link-btn" data-settings-tab="online_account">Online Account</button> first. The private link points at your own sync server.</div></div>`;
      const url = S.token ? `${base(ctx)}/sync/v1/ingest/${w.kind}?token=${encodeURIComponent(S.token)}` : "";
      return `${paras}${url
        ? `<div class="ios-link"><code>${esc(url)}</code></div>
           <button type="button" class="btn btn-primary" data-ios-copy="${esc(url)}">📋 Copy my private link</button>
           <div class="muted" style="font-size:11.5px;margin-top:8px;line-height:1.5">Shown once for your safety. The Shortcut runs on your <strong>iPhone</strong>, so get this link there: open LifeLedger on your phone (Settings → iPhone Shortcuts) to make one directly, or send this one to yourself by AirDrop, Messages or email. Treat it like a password.</div>`
        : `<button type="button" class="btn btn-primary" id="ios-make-link">🔗 Create my private link</button>${S.tokens.length ? `<div class="muted" style="font-size:11.5px;margin-top:8px">You already have ${S.tokens.length} link${S.tokens.length === 1 ? "" : "s"}, but a link can only be shown once at creation. Making a new one doesn't affect the old.</div>` : ""}`}`;
    }
    if (st.type === "get") return `${paras}<a class="btn btn-primary" href="${esc(st.url)}" target="_blank" rel="noopener">⬇ Get Shortcut</a>`;
    if (st.type === "test") {
      return `<p class="ios-p">Run your Shortcut once on your iPhone (open it in the Shortcuts app and tap <strong>▶</strong>). We'll watch for it here.</p>
        <div class="ios-status ${S.testOk ? "ok" : ""}">${esc(S.testMsg || "Waiting for your Shortcut… (checks automatically)")}</div>
        ${S.pullMsg && S.testOk ? `<div class="muted" style="font-size:12px;margin:6px 0">${esc(S.pullMsg)}</div>` : ""}
        <div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:8px"><button type="button" class="btn btn-ghost btn-sm" id="ios-check">↻ Check now</button>${w.kind ? `<button type="button" class="btn btn-ghost btn-sm" id="ios-sample">Send a sample instead</button>` : ""}</div>
        <div class="muted" style="font-size:11.5px;margin-top:6px">No Shortcut yet? “Send a sample” only checks that your private link works.</div>`;
    }
    if (st.type === "pick") {
      return `${paras}<div class="ios-pick">${(st.metrics || []).map((m) => `<label class="ios-pick-row"><input type="checkbox" data-ios-metric="${esc(m.key)}" ${(st.selected || []).includes(m.key) ? "checked" : ""} /><span class="ios-pick-txt"><strong>${m.ico} ${esc(m.label)}</strong><small>${esc(m.sub)}</small></span></label>`).join("")}</div>
        <div class="muted" style="font-size:11.5px;margin-top:6px">Each one you tick adds a short step to the Shortcut. Nothing is sent that you leave unticked.</div>`;
    }
    if (st.type === "file") return `${paras}<div class="vault-security-banner warn" style="margin:0"><span>📱</span><div>The Health export import runs on your phone: open LifeLedger on your iPhone → Settings → iPhone Shortcuts &amp; Apple Health → <strong>Bring in my Health history</strong>. Your data syncs here afterwards.</div></div>`;
    const chips = (st.chips && st.chips.length) ? `<div class="ios-chips">${st.chips.map((c) => `<button type="button" class="badge" data-ios-copy="${esc(c)}">${esc(c)} ⧉</button>`).join("")}<span class="muted" style="font-size:11px">click to copy the exact name</span></div>` : "";
    return `${paras}${chips}`;
  }

  function draw(ctx, root) {
    if (!root || !document.body.contains(root)) { stopPoll(); return; }
    const si = signedIn(ctx);
    if (ctx.getLinks) window.LL_SHORTCUTS.setUserLinks(window.LL_SHORTCUTS.parseUserLinks(ctx.getLinks()));
    const hasTok = S.tokens.length > 0 || Boolean(S.token);
    const isAdv = ["advanced", "analyst"].includes(String((ctx.mode && ctx.mode()) || "basic"));
    const w = wiz(ctx, S.goal);
    let status;
    if (!si) status = `<div class="card mb-16"><div class="card-header"><div><div class="card-title">⚡ iPhone Shortcuts <span class="badge">Not connected</span></div><div class="card-subtitle">Shortcuts send data from your iPhone to your own LifeLedger sync server, so you need to be signed in. <button type="button" class="link-btn" data-settings-tab="online_account">Open Online Account →</button></div></div></div></div>`;
    else status = `<div class="card mb-16"><div class="card-header" style="flex-wrap:wrap;gap:8px"><div><div class="card-title">⚡ iPhone Shortcuts <span class="badge ${hasTok ? "badge-green" : "badge-amber"}">${hasTok ? "Private link ready ✓" : "Not set up yet"}</span></div>
      <div class="card-subtitle">${S.err ? esc(S.err) : (S.inbox > 0 ? `<strong>${S.inbox} item${S.inbox === 1 ? "" : "s"} waiting</strong> from your iPhone, ready to import.` : (hasTok ? "Nothing waiting. New data from your Shortcuts shows up here." : "Pick a goal below. We'll walk you through it one step at a time."))}</div>${S.pullMsg ? `<div class="muted" style="font-size:12px;margin-top:4px">${esc(S.pullMsg)}</div>` : ""}</div>
      <div style="display:flex;gap:8px;flex-wrap:wrap">${S.inbox > 0 ? `<button type="button" class="btn btn-primary btn-sm" id="ios-pull">⬇ Pull now (${S.inbox})</button>` : ""}<button type="button" class="btn btn-ghost btn-sm" id="ios-refresh">↻ Refresh</button></div></div>
      ${ctx.setAutoPull ? `<label class="checkbox-row" style="margin-top:8px;font-size:12.5px"><input type="checkbox" id="ios-autopull" ${ctx.getAutoPull && ctx.getAutoPull() ? "checked" : ""} /> Pull my iPhone inbox automatically <span class="muted" style="font-size:11.5px">(on launch and every 15 minutes. Purchases wait on your server as plain text until pulled.)</span></label>` : ""}</div>`;
    let main;
    if (w) {
      const n = w.steps.length, i = Math.max(0, Math.min(n - 1, S.step)), st = w.steps[i];
      main = `<div class="card mb-16 ios-wiz">
        <div class="ios-top"><button type="button" class="btn btn-ghost btn-sm" data-ios-wiz="exit">‹ All goals</button><span class="muted" style="font-size:12px">${esc(w.g.title)} • Step ${i + 1} of ${n}</span></div>
        <div class="ios-bar"><i style="width:${Math.round(((i + 1) / n) * 100)}%"></i></div>
        <div class="ios-title">${i + 1}. ${esc(st.t || "")}</div>
        ${stepBody(st, w, ctx)}
        <div style="display:flex;gap:8px;margin-top:14px">${i > 0 ? `<button type="button" class="btn btn-ghost" data-ios-wiz="back">‹ Back</button>` : ""}<button type="button" class="btn btn-primary" data-ios-wiz="${i >= n - 1 ? "exit" : "next"}">${i >= n - 1 ? "Done ✓" : "Next ›"}</button></div></div>`;
    } else {
      main = `<div class="card mb-16"><div class="card-header"><div class="card-title">What do you want to do?</div></div>
        <div class="ios-goals">${window.LL_SHORTCUTS.goals.map(goalCard).join("")}</div>
        <details style="margin-top:10px"><summary style="cursor:pointer;font-weight:700;font-size:13px">More automations</summary><div class="ios-goals" style="margin-top:8px">${window.LL_SHORTCUTS.moreGoals.map(goalCard).join("")}</div></details></div>`;
    }
    const gl = window.LL_SHORTCUTS.guides(S.token || "PASTE_YOUR_TOKEN_HERE", base(ctx) || "https://your-server");
    const og = gl.find((g) => g.id === S.guide) || gl[0];
    const ref = `<details class="card mb-16" ${isAdv ? "open" : ""}><summary style="cursor:pointer;font-weight:700">🔧 Private links &amp; full technical reference</summary>
      <div style="margin-top:10px;display:flex;flex-direction:column;gap:10px">
        ${si ? `<div><div style="font-weight:700;margin-bottom:6px">Private links (${S.tokens.length})</div>${S.tokens.map((t) => `<div style="display:flex;justify-content:space-between;align-items:center;gap:8px;border-top:1px solid var(--border);padding:6px 0"><div><strong>${esc(t.label)}</strong> <code>${esc(t.token_prefix)}…</code><div class="muted" style="font-size:11px">${t.last_used_at ? `used ${esc(String(t.last_used_at).slice(0, 16).replace("T", " "))}` : "never used yet"}</div></div><button type="button" class="btn btn-ghost btn-sm" data-ios-revoke="${esc(t.id)}">Revoke</button></div>`).join("") || `<div class="muted">No links yet.</div>`}</div>` : ""}
        ${ctx.saveLinks ? `<div><div style="font-weight:700;margin-bottom:4px">Ready-made Shortcut links (optional)</div>
          <div class="muted" style="font-size:12px;margin-bottom:6px;line-height:1.5">Built a Shortcut once and shared it as an iCloud link? Paste the link here and the guide above shows a one-tap “Get Shortcut” button for everyone using this setup. Links look like <code>https://www.icloud.com/shortcuts/…</code>. Leave a box empty to use the step-by-step guide.</div>
          ${window.LL_SHORTCUTS.linkGoals.map(([k, lbl]) => `<div style="display:flex;gap:8px;align-items:center;margin-bottom:6px;flex-wrap:wrap"><label style="min-width:210px;font-size:12.5px">${esc(lbl)}</label><input type="url" class="input" data-ios-link="${esc(k)}" value="${esc(window.LL_SHORTCUTS.userLinks()[k] || "")}" placeholder="https://www.icloud.com/shortcuts/…" style="flex:1;min-width:220px" /></div>`).join("")}
          <button type="button" class="btn btn-primary btn-sm" id="ios-links-save">Save links</button></div>` : ""}
        <div><div style="font-weight:700;margin-bottom:6px">Classic guides (header + JSON method)</div>
          <select id="ios-guide-sel" class="select">${gl.map((g) => `<option value="${esc(g.id)}" ${g.id === og.id ? "selected" : ""}>${esc(g.title)}</option>`).join("")}</select>
          <ol style="margin:8px 0 8px 18px;padding:0;font-size:12.5px;line-height:1.55">${og.steps.map((x) => `<li>${esc(x)}</li>`).join("")}</ol>
          <div class="muted" style="font-size:12px">Endpoint (POST): <code>${esc(og.endpoint)}</code> <button type="button" class="badge" data-ios-copy="${esc(og.endpoint)}">copy</button></div>
          <div class="muted" style="font-size:12px;margin-top:4px">Header <code>X-Shortcut-Token</code>, or add <code>?token=…</code> to the URL.</div>
          <pre style="font-size:11.5px;white-space:pre-wrap;padding:8px;border-radius:8px;background:rgba(128,128,128,0.12);margin:8px 0 0">${esc(og.body)}</pre></div>
      </div></details>`;
    root.innerHTML = status + main + ref;
  }

  async function check(ctx, root, manual) {
    const w = wiz(ctx, S.goal);
    if (!w || !w.kind || !signedIn(ctx)) return;
    try {
      const r = await ctx.syncRelay("GET", "/sync/v1/shortcuts/inbox");
      const all = (r && r.ok && r.data && r.data.items) || [];
      S.inbox = all.length;
      const eff = (i) => (window.LL_SCINGEST ? window.LL_SCINGEST.effectiveKind(i) : String(i.kind || "").toLowerCase());
      const mine = all.filter((i) => eff(i) === w.kind);
      const oldSrv = mine.some((i) => String(i.kind || "").toLowerCase() === "generic") ? " (Tip: your sync server is older. Update it so this kind is recognised directly.)" : "";
      const real = mine.filter((i) => !window.LL_SHORTCUTS.isTest(i));
      if (real.length) {
        S.testOk = true; S.testMsg = `✓ We got it: ${window.LL_SHORTCUTS.describe(real[real.length - 1])}${oldSrv}`; stopPoll();
        draw(ctx, root);
        S.pullMsg = (await ctx.pull()) || ""; S.inbox = 0; draw(ctx, root);
      } else if (mine.length) {
        S.testOk = true; S.testMsg = "✓ Your link works! The sample arrived. Tap Pull now above to import it."; stopPoll(); draw(ctx, root);
      } else if (manual) { S.testMsg = "Nothing yet. Run your Shortcut once (▶), then check again."; draw(ctx, root); }
    } catch (e) { if (manual) { S.testMsg = (e && e.message) || "Couldn't check the inbox."; draw(ctx, root); } }
  }

  function syncPoll(ctx, root) {
    const w = wiz(ctx, S.goal);
    const st = w && w.steps[S.step];
    if (!(st && st.type === "test" && w.kind)) { stopPoll(); return; }
    if (S.pt) return;
    let ticks = 0;
    S.pt = setInterval(() => { if (!document.body.contains(root) || ++ticks > 40) { stopPoll(); return; } check(ctx, root, false); }, 4000);
    check(ctx, root, false);
  }

  function mount(root, ctx) {
    if (!root || !window.LL_SHORTCUTS) return;
    draw(ctx, root);
    if (!root._iosBound) {
      root._iosBound = true;
      root.addEventListener("click", async (e) => {
        const t = e.target;
        const cp = t.closest("[data-ios-copy]");
        if (cp) { try { await navigator.clipboard.writeText(cp.dataset.iosCopy); ctx.toast("Copied ✓"); } catch { ctx.toast("Copy manually from the box.", true); } return; }
        if (t.closest("#ios-links-save") && ctx.saveLinks) {
          const out = {}; let bad = "";
          root.querySelectorAll("[data-ios-link]").forEach((i) => { const v = i.value.trim(); if (!v) return; if (window.LL_SHORTCUTS.isValidIcloud(v)) out[i.dataset.iosLink] = v; else bad = v; });
          if (bad) { ctx.toast("That doesn't look like an iCloud Shortcut link (https://www.icloud.com/shortcuts/…).", true); return; }
          try { await ctx.saveLinks(JSON.stringify(out)); ctx.toast("Links saved ✓"); draw(ctx, root); } catch (err) { ctx.toast(err.message || "Couldn't save.", true); }
          return;
        }
        const mb = t.closest("[data-ios-metric]");
        if (mb) {
          const key = mb.dataset.iosMetric, cur = window.LL_SHORTCUTS.pickMetrics(S.metrics);
          const next = cur.includes(key) ? cur.filter((k) => k !== key) : cur.concat(key);
          if (!next.length) ctx.toast("Pick at least one thing to send.", true); else S.metrics = next;
          draw(ctx, root); return;
        }
        const gb = t.closest("[data-ios-goal]");
        if (gb) { S.goal = gb.dataset.iosGoal; S.step = 0; S.testMsg = ""; S.testOk = false; draw(ctx, root); syncPoll(ctx, root); return; }
        const wb = t.closest("[data-ios-wiz]");
        if (wb) {
          const w = wiz(ctx, S.goal);
          const act = wb.dataset.iosWiz;
          if (act === "exit" || !w) { S.goal = ""; S.step = 0; S.testMsg = ""; S.testOk = false; }
          else if (act === "next") S.step = Math.min(w.steps.length - 1, S.step + 1);
          else if (act === "back") S.step = Math.max(0, S.step - 1);
          draw(ctx, root); syncPoll(ctx, root); return;
        }
        if (t.closest("#ios-make-link")) {
          const r = await ctx.syncRelay("POST", "/sync/v1/shortcuts/tokens", { label: "iPhone Shortcuts" });
          if (r && r.ok && r.data && r.data.token) { S.token = r.data.token; S.tokens = r.data.tokens || S.tokens; ctx.toast("Private link created ✓"); }
          else ctx.toast((r && r.error) || "Couldn't create the link.", true);
          draw(ctx, root); return;
        }
        if (t.closest("#ios-check")) { check(ctx, root, true); return; }
        if (t.closest("#ios-sample")) {
          const w = wiz(ctx, S.goal);
          if (!w || !w.kind) return;
          if (!S.token) { ctx.toast("Create your private link first (step 1).", true); return; }
          const sample = window.LL_SHORTCUTS.sample(w.kind, S.metrics);
          try {
            const res = await fetch(`${base(ctx)}/sync/v1/ingest/${w.kind}?token=${encodeURIComponent(S.token)}`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(sample) });
            if (!res.ok) throw new Error(`HTTP ${res.status}`);
            await check(ctx, root, true);
          } catch (err) { ctx.toast(`Test failed: ${(err && err.message) || "check your connection"}`, true); }
          return;
        }
        if (t.closest("#ios-refresh")) { await load(ctx, root); return; }
        if (t.closest("#ios-pull")) { S.pullMsg = (await ctx.pull()) || ""; await load(ctx, root); return; }
        const rv = t.closest("[data-ios-revoke]");
        if (rv) {
          if (!confirm("Revoke this private link? Any Shortcut using it will stop working.")) return;
          const r = await ctx.syncRelay("DELETE", `/sync/v1/shortcuts/tokens/${rv.dataset.iosRevoke}`);
          if (r && r.ok) { S.tokens = (r.data && r.data.tokens) || S.tokens.filter((x) => String(x.id) !== String(rv.dataset.iosRevoke)); ctx.toast("Link revoked"); } else ctx.toast((r && r.error) || "Couldn't revoke.", true);
          draw(ctx, root); return;
        }
      });
      root.addEventListener("change", (e) => {
        if (e.target && e.target.id === "ios-guide-sel") { S.guide = e.target.value; draw(ctx, root); }
        if (e.target && e.target.id === "ios-autopull" && ctx.setAutoPull) ctx.setAutoPull(e.target.checked);
      });
    }
    if (!S.loaded || !S.tokens.length) load(ctx, root);
  }

  /** Open the guided setup on a goal (used by the Setup Hub). */
  function preselect(goal) { S.goal = goal || ""; S.step = 0; S.testMsg = ""; S.testOk = false; }

  return { mount, preselect };
})();
