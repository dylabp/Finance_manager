/* =====================================================================
 * LifeLedger Desktop — Developer Plans / Roadmap & Quick-Links UI
 *
 * 1. Multi-phase roadmap manager (Active / Planned / Future / Done)
 *    with live GitHub Issues sync from Finance_manager & Life_Ledger_Server.
 * 2. Quick-Pay / Open Bank App modal for Accounts & Bills
 *    (strictly opt-in via `exp_quick_links_enabled == 'true'`).
 * ===================================================================== */
window.DevPlansView = (function () {
  "use strict";

  function esc(s) {
    return String(s === null || s === undefined ? "" : s)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;").replace(/'/g, "&#39;");
  }

  function ensureUi(state) {
    if (!state.devPlansUi) {
      state.devPlansUi = {
        tab: "plans",
        filterRepo: "all",
        editing: null,
        issues: [],
        issueErrors: [],
        issueState: "open",
        loadingIssues: false,
      };
    }
    return state.devPlansUi;
  }

  const STATUS_META = {
    active: { label: "Active Phase", cls: "badge-blue" },
    planned: { label: "Planned", cls: "badge-amber" },
    future: { label: "Future Idea", cls: "badge-neutral" },
    done: { label: "Done", cls: "badge-green" },
  };

  function render(data, state) {
    const ui = ensureUi(state);
    const plans = (data && data.plans) || [];
    const filtered = ui.filterRepo === "all" ? plans : plans.filter((p) => p.repo === ui.filterRepo || p.repo === "both");
    const ed = ui.editing;

    return `
      <div class="card-hero mb-16">
        <div class="card-header" style="flex-wrap:wrap;gap:10px">
          <div>
            <div class="rh-eyebrow">Developer Mode — Roadmap, Phases &amp; GitHub Sync</div>
            <div class="rh-value">📋 Plans &amp; Issues <span style="font-size:17px;color:var(--text-muted)">(${plans.length})</span></div>
            <div class="muted" style="font-size:12px">Track phased updates, future ideas, and live GitHub issues across <code>Finance_manager</code> (App) and <code>Life_Ledger_Server</code> (Server).</div>
          </div>
          <div style="display:flex;gap:8px;flex-wrap:wrap">
            <button type="button" class="btn btn-primary btn-sm" id="btn-dp-new">＋ New Plan / Phase</button>
            <button type="button" class="btn btn-ghost btn-sm" id="btn-dp-sync-gh">↻ Sync GitHub Issues</button>
          </div>
        </div>
        <div class="subtabs" style="margin-top:8px">
          <button type="button" class="subtab-btn ${ui.tab === "plans" ? "active" : ""}" data-dp-tab="plans">📋 Local Plans (${plans.length})</button>
          <button type="button" class="subtab-btn ${ui.tab === "github" ? "active" : ""}" data-dp-tab="github">🐙 GitHub Issues (${ui.issues.length})</button>
        </div>
      </div>

      ${ed ? `
        <form id="dp-form" class="card mb-16" style="border-left:4px solid var(--accent)">
          <div class="card-header"><div class="card-title">${ed.id ? "Edit Plan / Phase" : "New Plan / Phase"}</div><button type="button" class="btn btn-ghost btn-sm" id="btn-dp-cancel">Cancel</button></div>
          <input type="hidden" name="id" value="${esc(ed.id || "")}" />
          <div class="form-grid">
            <div class="form-field full"><label>Title</label><input type="text" name="title" value="${esc(ed.title || "")}" required maxlength="160" placeholder="e.g. Quick-Pay Deep Links — Phase 2" /></div>
            <div class="form-field"><label>Repository</label><select name="repo"><option value="app" ${ed.repo === "app" ? "selected" : ""}>App (Finance_manager)</option><option value="server" ${ed.repo === "server" ? "selected" : ""}>Server (Life_Ledger_Server)</option><option value="both" ${ed.repo === "both" ? "selected" : ""}>Both</option></select></div>
            <div class="form-field"><label>Phase Label</label><input type="text" name="phase" value="${esc(ed.phase || "Phase 1")}" placeholder="Phase 1 / Backlog" /></div>
            <div class="form-field"><label>Status</label><select name="status">${Object.entries(STATUS_META).map(([k, v]) => `<option value="${k}" ${(ed.status || "planned") === k ? "selected" : ""}>${v.label}</option>`).join("")}</select></div>
            <div class="form-field"><label>Priority</label><select name="priority"><option value="high" ${ed.priority === "high" ? "selected" : ""}>High</option><option value="medium" ${(ed.priority || "medium") === "medium" ? "selected" : ""}>Medium</option><option value="low" ${ed.priority === "low" ? "selected" : ""}>Low</option></select></div>
            <div class="form-field full"><label>Details / Scope</label><textarea name="description" rows="3" placeholder="Break down goals, phases, or links…">${esc(ed.description || "")}</textarea></div>
            <div class="form-field full" style="display:flex;justify-content:flex-end"><button type="submit" class="btn btn-primary btn-sm">💾 Save Plan</button></div>
          </div>
        </form>
      ` : ""}

      ${ui.tab === "github" ? `
        <div class="card mb-16">
          <div class="card-header" style="flex-wrap:wrap;gap:8px">
            <div class="card-title">🐙 Live GitHub Issues</div>
            <div style="display:flex;gap:6px;flex-wrap:wrap">
              <select id="dp-gh-state">
                <option value="open" ${ui.issueState === "open" ? "selected" : ""}>Open</option>
                <option value="closed" ${ui.issueState === "closed" ? "selected" : ""}>Closed</option>
                <option value="all" ${ui.issueState === "all" ? "selected" : ""}>All</option>
              </select>
              <button type="button" class="btn btn-primary btn-sm" id="btn-dp-gh-fetch">${ui.loadingIssues ? "Loading…" : "↻ Fetch Latest"}</button>
            </div>
          </div>
          ${ui.issueErrors.length ? `<div class="vault-security-banner danger mb-12"><span>⚠️</span><div>${esc(ui.issueErrors.join(" • "))}</div></div>` : ""}
          <div class="table-wrap"><table>
            <thead><tr><th>Repo</th><th>#</th><th>Title</th><th>State</th><th class="right">Action</th></tr></thead>
            <tbody>
              ${ui.issues.length ? ui.issues.map((it, idx) => `<tr>
                <td><span class="badge ${it.repo === "server" ? "badge-amber" : "badge-blue"}">${it.repo === "server" ? "Server" : "App"}</span></td>
                <td class="num"><a href="${/^https?:\/\//i.test(String(it.url || "")) ? esc(it.url) : "#"}" target="_blank" rel="noopener noreferrer">#${esc(it.number)}</a></td>
                <td><strong>${esc(it.title)}</strong>${it.labels && it.labels.length ? `<div style="margin-top:2px">${it.labels.map((l) => `<span class="badge badge-neutral" style="font-size:9.5px;margin-right:3px">${esc(l)}</span>`).join("")}</div>` : ""}</td>
                <td><span class="badge ${it.state === "open" ? "badge-green" : "badge-neutral"}">${esc(it.state)}</span></td>
                <td class="right"><button type="button" class="link-btn" data-dp-import-gh="${idx}">＋ Import to Plans</button></td>
              </tr>`).join("") : `<tr><td colspan="5" class="muted">${ui.loadingIssues ? "Fetching issues from GitHub…" : "No issues loaded — click ↻ Fetch Latest above."}</td></tr>`}
            </tbody>
          </table></div>
        </div>
      ` : `
        <div class="card mb-16">
          <div class="card-header" style="flex-wrap:wrap;gap:8px">
            <div class="card-title">Roadmap Items</div>
            <div style="display:flex;gap:6px">
              ${[["all", "All"], ["app", "App"], ["server", "Server"]].map(([k, l]) => `<button type="button" class="btn ${ui.filterRepo === k ? "btn-primary" : "btn-ghost"} btn-sm" data-dp-filter="${k}">${l}</button>`).join("")}
            </div>
          </div>
          ${["active", "planned", "future", "done"].map((stKey) => {
            const grp = filtered.filter((p) => p.status === stKey);
            if (!grp.length) return "";
            const sm = STATUS_META[stKey];
            return `
              <div style="margin-bottom:14px">
                <div style="font-size:12px;font-weight:800;margin-bottom:6px;display:flex;align-items:center;gap:6px">
                  <span class="badge ${sm.cls}">${sm.label}</span>
                  <span class="muted">(${grp.length})</span>
                </div>
                ${grp.map((p) => `
                  <div style="background:var(--surface-2);border:1px solid var(--border-subtle);border-radius:10px;padding:10px 12px;margin-bottom:8px;display:flex;justify-content:space-between;gap:10px;flex-wrap:wrap">
                    <div style="flex:1;min-width:220px">
                      <div style="display:flex;gap:6px;align-items:center;flex-wrap:wrap">
                        <strong>${esc(p.title)}</strong>
                        <span class="badge badge-neutral" style="font-size:9.5px">${esc(p.phase || "")}</span>
                        <span class="badge ${p.repo === "server" ? "badge-amber" : p.repo === "both" ? "badge-blue" : "badge-neutral"}" style="font-size:9.5px">${esc(p.repo)}</span>
                        ${p.github_url && /^https?:\/\//i.test(String(p.github_url)) ? `<a href="${esc(p.github_url)}" target="_blank" rel="noopener noreferrer" style="font-size:11px">GitHub #${esc(p.github_issue_num || "")} ↗</a>` : ""}
                      </div>
                      ${p.description ? `<div class="muted" style="font-size:12px;margin-top:4px;line-height:1.45">${esc(p.description)}</div>` : ""}
                    </div>
                    <div style="display:flex;gap:6px;align-items:flex-start;white-space:nowrap">
                      <button type="button" class="link-btn" data-dp-edit="${p.id}">Edit</button>
                      <button type="button" class="link-btn danger" data-dp-del="${p.id}">Del</button>
                    </div>
                  </div>
                `).join("")}
              </div>
            `;
          }).join("") || `<div class="empty-state">No plans yet — click ＋ New Plan / Phase above.</div>`}
        </div>
      `}
    `;
  }

  function bind(ctx) {
    const { state, api, toast, reload } = ctx;
    const ui = ensureUi(state);
    const plans = (state.lastData.devPlans && state.lastData.devPlans.plans) || [];

    const fetchGh = async () => {
      ui.loadingIssues = true;
      reload(false);
      try {
        const res = await api(`/api/dev/github-issues?repo=all&state=${encodeURIComponent(ui.issueState || "open")}`);
        ui.issues = (res && res.issues) || [];
        ui.issueErrors = (res && res.errors) || [];
        toast(`Synced ${ui.issues.length} GitHub issue(s) ✓`);
      } catch (e) {
        ui.issueErrors = [e.message || "GitHub fetch failed"];
      } finally {
        ui.loadingIssues = false;
        reload(false);
      }
    };

    document.querySelectorAll("[data-dp-tab]").forEach((b) => {
      b.onclick = () => { ui.tab = b.dataset.dpTab; reload(false); if (ui.tab === "github" && !ui.issues.length) fetchGh(); };
    });
    document.querySelectorAll("[data-dp-filter]").forEach((b) => {
      b.onclick = () => { ui.filterRepo = b.dataset.dpFilter; reload(false); };
    });
    const newB = document.getElementById("btn-dp-new");
    if (newB) newB.onclick = () => { ui.editing = { repo: "app", phase: "Phase 1", status: "planned", priority: "medium" }; reload(false); };
    const canB = document.getElementById("btn-dp-cancel");
    if (canB) canB.onclick = () => { ui.editing = null; reload(false); };
    const syncB = document.getElementById("btn-dp-sync-gh");
    if (syncB) syncB.onclick = () => { ui.tab = "github"; fetchGh(); };
    const ghF = document.getElementById("btn-dp-gh-fetch");
    if (ghF) ghF.onclick = fetchGh;
    const ghSt = document.getElementById("dp-gh-state");
    if (ghSt) ghSt.onchange = () => { ui.issueState = ghSt.value; fetchGh(); };

    document.querySelectorAll("[data-dp-edit]").forEach((b) => {
      b.onclick = () => {
        const f = plans.find((p) => String(p.id) === String(b.dataset.dpEdit));
        if (f) { ui.editing = { ...f }; reload(false); }
      };
    });
    document.querySelectorAll("[data-dp-del]").forEach((b) => {
      b.onclick = async () => {
        if (!confirm("Delete this roadmap item?")) return;
        const res = await api(`/api/dev/plans/${b.dataset.dpDel}/delete`, { method: "POST", body: "{}" });
        state.lastData.devPlans.plans = res.plans || [];
        reload(false);
      };
    });
    document.querySelectorAll("[data-dp-import-gh]").forEach((b) => {
      b.onclick = async () => {
        const it = ui.issues[Number(b.dataset.dpImportGh)];
        if (!it) return;
        const res = await api("/api/dev/plans", {
          method: "POST",
          body: JSON.stringify({
            title: it.title,
            repo: it.repo,
            phase: "GitHub Issue",
            status: it.state === "closed" ? "done" : "planned",
            priority: "medium",
            description: it.body || "",
            github_issue_num: it.number,
            github_url: it.url,
          }),
        });
        state.lastData.devPlans.plans = res.plans || [];
        toast(`Imported #${it.number} into Plans ✓`);
        ui.tab = "plans";
        reload(false);
      };
    });
    const form = document.getElementById("dp-form");
    if (form) {
      form.onsubmit = async (e) => {
        e.preventDefault();
        const fd = new FormData(form);
        const payload = {
          id: fd.get("id") ? Number(fd.get("id")) : undefined,
          title: String(fd.get("title") || ""),
          repo: String(fd.get("repo") || "app"),
          phase: String(fd.get("phase") || "Backlog"),
          status: String(fd.get("status") || "planned"),
          priority: String(fd.get("priority") || "medium"),
          description: String(fd.get("description") || ""),
        };
        const res = await api("/api/dev/plans", { method: "POST", body: JSON.stringify(payload) });
        state.lastData.devPlans.plans = res.plans || [];
        ui.editing = null;
        toast("Saved plan ✓");
        reload(false);
      };
    }
  }

  return { render, bind };
})();
