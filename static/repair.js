/* Settings > Repair: every manual repair / cleanup tool in one place (desktop).
 *
 * One catalog drives the page. Each entry has an id; a click on [data-repair-run="<id>"] is handled by
 * runRepairAction() in app.js, which holds the same preview / confirm / toast code the old buttons used.
 * Small safe problems also fix themselves (backend/auto_repair.py); this page shows what that did and
 * keeps the tools that need a human decision (they always show a preview first).
 * Turning a module off hides its cards; it never deletes data.
 */
(function () {
  "use strict";

  const esc = (s) => String(s == null ? "" : s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

  const CHANGE_LABELS = {
    dangling_cleared: "lost links cleared",
    relinked: "bank accounts re-linked",
    twins_folded: "duplicate bank rows folded",
    masks_filled: "last-four digits filled in",
    connections_reset: "old connection errors cleared",
    orphans_dropped: "leftover copies removed",
    orphans_rehomed: "leftover rows put back",
  };

  // `gate(ctx)` decides if the card shows; `badge(ctx)` adds a "needs attention" tag.
  const CATALOG = [
    {
      id: "plaid_repair", module: "Bank Sync", icon: "🧹", title: "Repair duplicate & unlinked bank accounts",
      desc: "Finds the same bank account listed twice or cut loose from its local account, and puts it back together without losing any history. You see a preview first.",
      button: "Preview repair", gate: (c) => c.plaidCount > 0, badge: (c) => c.plaidNeedsRepair,
    },
    {
      id: "plaid_clean", module: "Bank Sync", icon: "✨", title: "Clean existing bank descriptions",
      desc: "Turns long raw bank text into a tidy name. The original text is kept in Notes, and rows you edited are not touched.",
      button: "Preview cleanup", gate: (c) => c.plaidCount > 0,
    },
    {
      id: "clean_merchants", module: "Transactions", icon: "🧹", title: "Clean merchant names",
      desc: "Strips raw bank and OFX prefixes (timestamps, action words) from existing transaction names. Manually edited rows are skipped and the raw text stays.",
      button: "Clean merchant names",
    },
    {
      id: "spark_dedupe", module: "Work & Gigs", icon: "🧹", title: "Fix double-counted earnings",
      desc: "Finds deposits that were counted as pay but are not: your own transfers between accounts, or weeks you also entered by hand. Asks before removing anything.",
      button: "Check for double-counted pay", gate: (c) => !c.off("spark"),
    },
    {
      id: "dg_repair", module: "Disc Golf", icon: "🔧", title: "Repair imported / partial rounds",
      desc: "Recalculates played par, hole counts and birdie/par/bogey totals from the hole scores, and tags old \"Player + Player\" scramble rounds. Preview first.",
      button: "Preview repair", gate: (c) => !c.off("disc_golf"),
    },
    {
      id: "dg_cleanup", module: "Disc Golf", icon: "🧹", title: "Find duplicate rounds & cleanup",
      desc: "Scans for the same round imported twice and other leftovers, and lets you pick what to merge or remove.",
      button: "Scan for duplicates", gate: (c) => !c.off("disc_golf"),
    },
    {
      id: "veh_restore_seed", module: "Vehicles", icon: "↩", title: "Undo the maintenance \"done\" fix",
      desc: "Some maintenance items were stamped \"done\" on the day the car was added, which was not a real service, so they were reset to Not recorded. This puts them back as they were.",
      button: "Put them back", gate: (c) => !c.off("vehicles") && c.vehSeedFix > 0, count: (c) => c.vehSeedFix,
    },
    {
      id: "veh_restore_moved", module: "Vehicles", icon: "↩", title: "Undo the Home Upkeep move",
      desc: "Car items (car wash, tires, ...) were moved here from Home Upkeep. Your originals are backed up. This puts them back in Home Upkeep.",
      button: "Put them back", gate: (c) => !c.off("vehicles") && c.vehMoved > 0, count: (c) => c.vehMoved,
    },
    {
      id: "devices_cleanup", module: "Sync & Devices", icon: "🧹", title: "Clean up duplicate signed-in devices",
      desc: "Repeated browser logins show up as separate sessions. This revokes the extra copies and keeps your newest session per device.",
      button: "Clean up duplicates", gate: (c) => c.syncOn,
    },
    {
      id: "vacuum", module: "Storage", icon: "🗜", title: "Compact the database (VACUUM)",
      desc: "Rewrites the local database file so deleted rows stop taking up disk space. Safe, and can take a few seconds on a big database.",
      button: "Compact database",
    },
    {
      id: "self_check", module: "Diagnostics", icon: "▶", title: "Run self-check",
      desc: "Runs the built-in health checks (database, folders, key tables) and reports what passed.",
      button: "Run self-check",
    },
  ];

  const MODULE_ORDER = ["Bank Sync", "Transactions", "Work & Gigs", "Disc Golf", "Vehicles", "Sync & Devices", "Storage", "Diagnostics"];

  function context(settings, state) {
    const s = settings || {};
    const ld = (state && state.lastData) || {};
    const off = new Set(String(s.disabled_sections || "").split(",").map((x) => x.trim()).filter(Boolean));
    const enrs = ld.plaidEnrollments || [];
    const veh = ld.vehicles || {};
    return {
      settings: s,
      off: (k) => off.has(k),
      plaidCount: enrs.length,
      plaidNeedsRepair: enrs.some((e) => e.status === "replaced" || (e.accounts || []).some((a) => !a.local_account_id && a.last_synced_at)),
      vehSeedFix: Number(veh.seed_fix_count || 0),
      vehMoved: Number(veh.moved_upkeep_count || 0),
      syncOn: s.feature_sync_enabled !== "false" && Boolean(state && state.sync && state.sync.config && state.sync.config.has_token),
    };
  }

  function autoLogHtml(settings) {
    let log = [];
    try { log = JSON.parse((settings && settings.auto_repair_log) || "[]") || []; } catch { log = []; }
    if (!Array.isArray(log) || !log.length) {
      return `<div class="muted" style="font-size:12.5px">Nothing has needed fixing yet. If a bank account loses its link or leaves a stray copy behind, it is put right on the next sync and listed here.</div>`;
    }
    return `<div style="display:flex;flex-direction:column;gap:6px">${log.slice(0, 6).map((r) => {
      const parts = Object.keys(r.changes || {}).filter((k) => r.changes[k]).map((k) => `${r.changes[k]} ${CHANGE_LABELS[k] || k}`);
      return `<div style="font-size:12.5px;padding:7px 9px;border-radius:8px;background:var(--surface-2)"><strong>${esc(String(r.at || "").replace("T", " "))}</strong> <span class="muted">(${esc(r.source || "sync")})</span><div>${esc(parts.join(", ") || "Checked")}${r.backup ? ` <span class="muted">• backup first: ${esc(r.backup)}</span>` : ""}</div></div>`;
    }).join("")}</div>`;
  }

  function render(settings, state) {
    const c = context(settings, state);
    const autoOn = (settings && settings.feature_auto_repair_enabled) !== "false";
    const cards = CATALOG.filter((e) => !e.gate || e.gate(c));
    const groups = MODULE_ORDER.map((m) => [m, cards.filter((e) => e.module === m)]).filter(([, list]) => list.length);
    const check = state && state.lastData && state.lastData.selfCheck;
    return `
      <div class="card mb-16">
        <div class="card-header" style="flex-wrap:wrap;gap:8px">
          <div>
            <div class="card-title">🩺 Repair</div>
            <div class="card-subtitle">Small problems fix themselves. Anything that needs your say-so lives here, and always shows a preview before it changes anything.</div>
          </div>
        </div>
        <label class="toggle-row" style="display:flex;gap:8px;align-items:flex-start;margin-top:6px">
          <input type="checkbox" id="chk-auto-repair" ${autoOn ? "checked" : ""} />
          <span><strong>Fix small problems automatically</strong>
            <span class="muted" style="display:block;font-size:12px">After each bank sync and at startup: re-link lost bank links, fold duplicate bank rows, fill in missing last-four digits, clear old connection errors and remove leftover copies of history. It never merges accounts or deletes anything you can see, and it takes a backup first (at most once a day).</span></span>
        </label>
        <div style="margin-top:10px"><div class="muted" style="font-size:11.5px;margin-bottom:4px">Recent automatic fixes</div>${autoLogHtml(settings)}</div>
      </div>
      ${groups.map(([m, list]) => `
        <div class="card mb-16">
          <div class="card-header"><div class="card-title">${esc(m)}</div></div>
          <div style="display:flex;flex-direction:column;gap:10px">
            ${list.map((e) => `
              <div class="repair-card" data-repair-card="${esc(e.id)}" style="display:flex;gap:12px;align-items:center;justify-content:space-between;flex-wrap:wrap;padding:10px 12px;border:1px solid var(--border-subtle);border-radius:10px">
                <div style="min-width:0;flex:1 1 280px">
                  <strong style="font-size:13.5px">${e.icon} ${esc(e.title)}</strong>
                  ${e.count ? ` <span class="badge badge-amber">${esc(e.count(c))}</span>` : ""}
                  ${e.badge && e.badge(c) ? ` <span class="badge badge-amber">Needs attention</span>` : ""}
                  <div class="muted" style="font-size:12px;margin-top:3px;max-width:75ch">${esc(e.desc)}</div>
                </div>
                <button type="button" class="btn btn-ghost btn-sm" data-repair-run="${esc(e.id)}">${esc(e.button)}</button>
              </div>`).join("")}
            ${m === "Diagnostics" && check ? `<div class="muted" style="font-size:12px">Last self-check: ${esc(check.passed)}/${esc(check.total)} passed${check.ok ? "" : " (some failed; see Developer Mode for details)"}</div>` : ""}
          </div>
        </div>`).join("")}
      <div class="muted" style="font-size:11.5px">Looking for a reset? Resetting settings, walkthroughs, the vault or local code stays in Advanced, Developer, Sync and Updates because those wipe things rather than repair them.</div>`;
  }

  window.LL_REPAIR = { CATALOG, MODULE_ORDER, render, context };
})();
