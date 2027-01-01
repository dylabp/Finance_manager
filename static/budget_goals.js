/* LifeLedger — Desktop Unified Budget & Goals module + redistributed inline Smart Detector strips.
 * Exposes window.LLBudgetGoals. */
(function () {
  "use strict";

  const SEC_META = [
    ["income", "Expected Income", "💵", "#00c805"],
    ["fixed_expense", "Fixed Expenses & Bills", "↻", "#f59e0b"],
    ["variable_expense", "Variable Spending", "🛒", "#38bdf8"],
    ["debt", "Debt Payments", "💳", "#ef4444"],
    ["savings", "Savings Goals", "◎", "#22c55e"],
  ];
  const MONTH_NAMES = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  const CHART_COLORS = ["#00c805", "#38bdf8", "#a78bfa", "#f59e0b", "#ec4899", "#64748b"];

  let _tab = null; // null = auto-choose summary if plan exists else plan
  let _year = new Date().getFullYear();
  let _month = new Date().getMonth() + 1; // 1..12 or "year"
  let _chartToggles = { income: true, expenses: true, savings: true, remaining: true };
  let _lastBundle = null;
  let _lastDetectors = null;
  let _collapsed = {};

  const esc = (s) => String(s == null ? "" : s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
  const fmt = (n) => {
    const v = Number(n || 0);
    const abs = Math.abs(v).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
    return v < 0 ? `-$${abs}` : `$${abs}`;
  };

  function statusBadge(st, sec) {
    const inc = sec === "income" || sec === "savings" || sec === "debt";
    const map = {
      met: ["badge-green", inc ? "✓ On Goal" : "Met"],
      on_track: ["badge-green", "On Track"],
      watch: ["badge-amber", "Watch Pace"],
      over: ["badge-red", "Over Budget"],
      under: ["badge-amber", "Behind Goal"],
      unplanned: ["badge-neutral", "Unplanned"],
      idle: ["badge-neutral", "—"],
    };
    const [cls, lbl] = map[st] || ["badge-neutral", st || "—"];
    return `<span class="badge ${cls}">${lbl}</span>`;
  }

  function renderDoughnutSvg(items, emptyText) {
    const list = (items || []).filter((x) => Number(x.value || 0) > 0);
    const total = list.reduce((s, x) => s + Number(x.value), 0);
    if (!total) return `<div class="muted" style="font-size:12px;padding:18px 0;text-align:center">${esc(emptyText || "No activity yet")}</div>`;
    const r = 46, cx = 60, cy = 60, sw = 18, circ = 2 * Math.PI * r;
    let off = 0;
    const segs = list.map((it, i) => {
      const frac = Number(it.value) / total;
      const len = Math.max(1, frac * circ);
      const html = `<circle cx="${cx}" cy="${cy}" r="${r}" fill="none" stroke="${CHART_COLORS[i % CHART_COLORS.length]}" stroke-width="${sw}" stroke-dasharray="${len.toFixed(2)} ${circ.toFixed(2)}" stroke-dashoffset="${(-off).toFixed(2)}" transform="rotate(-90 ${cx} ${cy})"><title>${esc(it.label)}: ${fmt(it.value)} (${Math.round(frac * 100)}%)</title></circle>`;
      off += len;
      return html;
    }).join("");
    const legend = list.map((it, i) => `<div style="display:flex;justify-content:space-between;align-items:center;gap:8px;font-size:11.5px;padding:2px 0"><span style="display:flex;align-items:center;gap:6px;min-width:0"><span style="width:8px;height:8px;border-radius:50%;background:${CHART_COLORS[i % CHART_COLORS.length]};flex:none"></span><span style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${esc(it.label)}</span></span><span class="num muted">${fmt(it.value)}</span></div>`).join("");
    return `<div style="display:flex;gap:14px;align-items:center;flex-wrap:wrap">
      <svg viewBox="0 0 120 120" width="112" height="112" style="flex:none">${segs}<text x="60" y="64" text-anchor="middle" font-size="11" font-weight="700" fill="var(--text)">${fmt(total).replace(/\.00$/, "")}</text></svg>
      <div style="flex:1;min-width:120px">${legend}</div>
    </div>`;
  }

  function renderMonthlyBarSvg(series, toggles) {
    const rows = series || [];
    let maxVal = 100;
    for (const r of rows) {
      if (toggles.income) maxVal = Math.max(maxVal, r.income_actual, r.income_budget);
      if (toggles.expenses) maxVal = Math.max(maxVal, r.expenses_actual + r.debt_actual, r.expenses_budget + r.debt_budget);
      if (toggles.savings) maxVal = Math.max(maxVal, r.savings_actual, r.savings_budget);
    }
    const W = 720, H = 220, padL = 52, padR = 12, padT = 14, padB = 28;
    const plotW = W - padL - padR, plotH = H - padT - padB;
    const y = (v) => padT + plotH - (Math.max(0, v) / maxVal) * plotH;
    const slotW = plotW / 12;
    const bars = [];
    const activeTypes = [];
    if (toggles.income) activeTypes.push(["income", "#00c805"]);
    if (toggles.expenses) activeTypes.push(["expenses", "#f59e0b"]);
    if (toggles.savings) activeTypes.push(["savings", "#38bdf8"]);
    const bw = Math.max(4, Math.min(13, (slotW - 10) / Math.max(1, activeTypes.length)));

    for (let i = 0; i < rows.length; i++) {
      const r = rows[i];
      const gx = padL + i * slotW + 5;
      const op = r.in_focus ? 1 : 0.34;
      activeTypes.forEach(([k, col], j) => {
        const act = k === "expenses" ? (r.expenses_actual + r.debt_actual) : r[`${k}_actual`];
        const bud = k === "expenses" ? (r.expenses_budget + r.debt_budget) : r[`${k}_budget`];
        const x = gx + j * (bw + 2);
        const inBud = bud > 0 ? Math.min(act, bud) : act;
        const rem = (toggles.remaining && bud > act) ? (bud - act) : 0;
        const exc = (bud > 0 && act > bud) ? (act - bud) : 0;
        if (inBud > 0) bars.push(`<rect x="${x.toFixed(1)}" y="${y(inBud).toFixed(1)}" width="${bw.toFixed(1)}" height="${Math.max(1, y(0) - y(inBud)).toFixed(1)}" rx="2" fill="${col}" opacity="${op}"><title>${r.label} ${k}: ${fmt(act)} / ${fmt(bud)}</title></rect>`);
        if (rem > 0) bars.push(`<rect x="${x.toFixed(1)}" y="${y(inBud + rem).toFixed(1)}" width="${bw.toFixed(1)}" height="${Math.max(1, y(inBud) - y(inBud + rem)).toFixed(1)}" rx="2" fill="var(--surface-3, #64748b)" opacity="${(op * 0.42).toFixed(2)}"><title>${r.label} ${k} remaining: ${fmt(rem)}</title></rect>`);
        if (exc > 0) bars.push(`<rect x="${x.toFixed(1)}" y="${y(inBud + exc).toFixed(1)}" width="${bw.toFixed(1)}" height="${Math.max(1, y(inBud) - y(inBud + exc)).toFixed(1)}" rx="2" fill="#ef4444" opacity="${op}"><title>${r.label} ${k} over: ${fmt(exc)}</title></rect>`);
      });
      bars.push(`<text x="${(padL + i * slotW + slotW / 2).toFixed(1)}" y="${H - 8}" text-anchor="middle" font-size="10.5" font-weight="${r.in_focus ? 700 : 400}" fill="var(--text-muted, var(--muted))">${r.label}</text>`);
    }
    const grid = [0, 0.25, 0.5, 0.75, 1].map((f) => {
      const val = maxVal * f;
      const gy = y(val);
      return `<line x1="${padL}" y1="${gy.toFixed(1)}" x2="${W - padR}" y2="${gy.toFixed(1)}" stroke="var(--border)" stroke-width="0.6" stroke-dasharray="2 3"/><text x="${padL - 6}" y="${(gy + 3).toFixed(1)}" text-anchor="end" font-size="9.5" fill="var(--text-muted, var(--muted))">$${Math.round(val >= 1000 ? val / 1000 : val)}${val >= 1000 ? "k" : ""}</text>`;
    }).join("");
    return `<svg viewBox="0 0 ${W} ${H}" style="width:100%;height:auto;display:block">${grid}${bars.join("")}</svg>`;
  }

  function renderSummaryView(b, det) {
    const s = b.summary || {};
    const p = b.period || {};
    const srTxt = s.savings_rate == null ? "—" : `${s.savings_rate}%`;
    const srSub = s.savings_rate_mode === "unspent" ? "(Income − Spending) / Income" : "Savings / Income";
    const cashAlerts = (det && det.cashflow_alerts) || [];
    const goalAlerts = ((det && det.life_alerts) || []).filter((a) => a.subtype === "goal");

    const sectionCards = SEC_META.map(([sec, title, ico, col]) => {
      const rows = (b.sections && b.sections[sec]) || [];
      if (!rows.length) return "";
      const secTgt = rows.reduce((a, r) => a + Number(r.target || 0), 0);
      const secAct = rows.reduce((a, r) => a + Number(r.actual || 0), 0);
      const secPct = secTgt > 0 ? Math.min(140, Math.round((secAct / secTgt) * 100)) : 0;
      const isGoodOver = sec === "income" || sec === "savings" || sec === "debt";
      const barCol = !secTgt ? col : (secAct > secTgt && !isGoodOver ? "#ef4444" : col);
      return `<div class="card mb-12" style="border-top:3px solid ${col}">
        <div class="card-header" style="margin-bottom:8px;flex-wrap:wrap;gap:8px">
          <div class="card-title">${ico} ${esc(title)} <span class="muted num" style="font-weight:500;font-size:12.5px">${fmt(secAct)} / ${fmt(secTgt)}</span></div>
          ${secTgt > 0 ? `<div style="display:flex;align-items:center;gap:8px"><div class="progress-track" style="width:90px;height:7px"><div class="progress-fill" style="width:${Math.min(100, secPct)}%;background:${barCol}"></div></div><span class="num" style="font-size:12px;font-weight:700">${secPct}%</span></div>` : ""}
        </div>
        <div style="display:flex;flex-direction:column;gap:8px">
          ${rows.map((r) => {
            const pct = r.pct_complete == null ? 0 : Math.min(100, r.pct_complete);
            const rBar = r.status === "over" ? "#ef4444" : r.status === "watch" || r.status === "under" ? "#f59e0b" : col;
            const deltaTxt = r.target > 0 ? (r.excess > 0 ? `${fmt(r.excess)} ${isGoodOver ? "above goal" : "over"}` : `${fmt(r.remaining)} left`) : "No target set";
            return `<div style="padding:6px 0;border-bottom:1px solid var(--border)">
              <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap">
                <div style="font-weight:600;font-size:13px">${esc(r.name)}${r.is_virtual_legacy ? ` <span class="badge badge-neutral" style="font-size:10px">weekly</span>` : ""}${r.is_unplanned ? ` <button type="button" class="link-btn" style="font-size:11px;margin-left:6px" data-bg-quick-plan="${esc(r.category)}" data-bg-quick-sec="${esc(r.section)}" data-bg-quick-amt="${r.actual}">+ Set Target</button>` : ""}</div>
                <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap">
                  <span class="num" style="font-size:12.5px"><strong>${fmt(r.actual)}</strong>${r.target > 0 ? ` <span class="muted">/ ${fmt(r.target)}</span>` : ""}</span>
                  ${statusBadge(r.status, r.section)}
                </div>
              </div>
              <div style="display:flex;align-items:center;gap:8px;margin-top:5px">
                <div class="progress-track" style="flex:1;height:6px"><div class="progress-fill" style="width:${r.target > 0 ? pct : 0}%;background:${rBar}"></div></div>
                <span class="muted num" style="font-size:11px;min-width:110px;text-align:right">${deltaTxt}${r.pct_complete != null ? ` · ${r.pct_complete}%` : ""}</span>
              </div>
            </div>`;
          }).join("")}
        </div>
      </div>`;
    }).join("");

    const alertHtml = (cashAlerts.length || goalAlerts.length)
      ? `<div class="card mb-12" style="border-left:3px solid var(--amber, #f59e0b)">
          <div class="card-title" style="margin-bottom:6px;font-size:13px">💡 Smart Nudges</div>
          ${cashAlerts.map((a) => `<div style="display:flex;justify-content:space-between;align-items:center;gap:8px;padding:4px 0;font-size:12.5px"><span><strong>${esc(a.title)}</strong> — <span class="muted">${esc(a.detail)}</span></span><button type="button" class="btn btn-ghost btn-sm" data-bg-dismiss-kind="cashflow" data-bg-dismiss-fp="${esc(a.fingerprint)}">Dismiss</button></div>`).join("")}
          ${goalAlerts.map((a) => `<div style="display:flex;justify-content:space-between;align-items:center;gap:8px;padding:4px 0;font-size:12.5px"><span><strong>${esc(a.title)}</strong> — <span class="muted">${esc(a.detail)}</span></span><button type="button" class="btn btn-ghost btn-sm" data-bg-dismiss-kind="life" data-bg-dismiss-fp="${esc(a.fingerprint)}">Dismiss</button></div>`).join("")}
        </div>` : "";

    return `
      <div class="grid g-4 mb-16">
        <div class="kpi-card">
          <div class="kpi-label">Actual Income</div>
          <div class="kpi-value pos num">${fmt(s.actual_income)}</div>
          <div class="kpi-meta">${s.planned_income > 0 ? `Goal: ${fmt(s.planned_income)}` : "Set income target in Plan"}</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">Total Out (Exp + Debt + Goals)</div>
          <div class="kpi-value num">${fmt(s.actual_total_out)}</div>
          <div class="kpi-meta">${s.planned_total_out > 0 ? `Planned: ${fmt(s.planned_total_out)}` : "Link bills & goals in Plan"}</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">${s.actual_balance >= 0 ? "Remaining Cashflow" : "Over Income"}</div>
          <div class="kpi-value ${s.actual_balance >= 0 ? "pos" : "neg"} num">${fmt(s.actual_balance)}</div>
          <div class="kpi-meta">Unallocated plan: ${fmt(s.to_be_allocated)}</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">Savings Rate · ${p.pct_elapsed || 0}% of period</div>
          <div class="kpi-value num">${srTxt}</div>
          <div class="kpi-meta">${srSub}</div>
        </div>
      </div>

      ${alertHtml}

      <div class="card mb-16">
        <div class="card-header" style="flex-wrap:wrap;gap:8px">
          <div class="card-title">📊 ${p.year} Tracked vs. Budget Trend</div>
          <div style="display:flex;gap:10px;flex-wrap:wrap;font-size:12px">
            ${[["income", "Income"], ["expenses", "Expenses & Debt"], ["savings", "Savings"], ["remaining", "Remaining"]].map(([k, lbl]) => `<label style="display:flex;align-items:center;gap:4px;cursor:pointer"><input type="checkbox" data-bg-chart-tog="${k}" ${_chartToggles[k] ? "checked" : ""} />${lbl}</label>`).join("")}
          </div>
        </div>
        ${renderMonthlyBarSvg(b.monthly_series, _chartToggles)}
      </div>

      <div class="grid g-3 mb-16">
        <div class="card"><div class="card-title" style="margin-bottom:8px;font-size:13px">Income Mix</div>${renderDoughnutSvg(b.doughnuts && b.doughnuts.income, "No income yet")}</div>
        <div class="card"><div class="card-title" style="margin-bottom:8px;font-size:13px">Spending &amp; Debt Mix</div>${renderDoughnutSvg(b.doughnuts && b.doughnuts.expenses, "No expenses yet")}</div>
        <div class="card"><div class="card-title" style="margin-bottom:8px;font-size:13px">Savings Mix</div>${renderDoughnutSvg(b.doughnuts && b.doughnuts.savings, "No savings yet")}</div>
      </div>

      ${sectionCards || `<div class="card"><div class="muted" style="text-align:center;padding:24px">No budget plan yet — switch to <strong>Plan &amp; Inputs</strong> or click <strong>Import .xlsx</strong> to get started.</div></div>`}
    `;
  }

  function renderGoalCardsInline(goalsBundle) {
    const goals = (goalsBundle && goalsBundle.goals) || [];
    if (!goals.length) return `<div class="muted" style="font-size:12.5px;padding:8px 0">No savings goals yet — click <strong>+ Create Goal</strong> to track items, emergency funds, or trips.</div>`;
    return `<div class="grid g-2" style="margin-top:10px">${goals.map((g) => {
      const col = g.color || "#00c805";
      const pace = g.is_completed ? `<span class="badge badge-green">✓ Goal reached!</span>`
        : g.monthly_needed != null ? `<span class="muted">Need <strong class="num">${fmt(g.monthly_needed)}/mo</strong> • ${g.days_left}d left</span>`
        : `<span class="muted">${fmt(g.remaining_amount)} to go</span>`;
      return `<div class="card" style="border-top:3px solid ${esc(col)};padding:12px">
        <div style="display:flex;justify-content:space-between;align-items:center;gap:8px">
          <div style="display:flex;gap:10px;align-items:center;min-width:0">
            <span style="font-size:20px">${esc(g.icon || "🎯")}</span>
            <div style="min-width:0"><div style="font-weight:700;font-size:13.5px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${esc(g.name)}</div><div class="muted" style="font-size:11px">${g.linked_account_name ? esc(g.linked_account_name) : esc(String(g.category || "goal").replace(/_/g, " "))}</div></div>
          </div>
          <div style="white-space:nowrap;display:flex;gap:6px;align-items:center"><button type="button" class="link-btn" data-edit-goal="${g.id}">Edit</button><button type="button" class="link-btn danger" data-del-goal="${g.id}">Del</button></div>
        </div>
        <div style="display:flex;justify-content:space-between;margin:10px 0 5px;font-size:12.5px"><span><strong class="num">${fmt(g.current_amount)}</strong> <span class="muted">/ ${fmt(g.target_amount)}</span></span><strong class="num" style="color:${esc(col)}">${g.progress_pct}%</strong></div>
        <div class="progress-track" style="height:8px"><div class="progress-fill" style="width:${g.progress_pct}%;background:${esc(col)}"></div></div>
        <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;margin-top:8px;font-size:11.5px;flex-wrap:wrap">${pace}<div style="display:flex;gap:6px"><button type="button" class="btn btn-primary btn-sm" data-contrib-goal="${g.id}" data-contrib-sign="1">+ Add</button><button type="button" class="btn btn-ghost btn-sm" data-contrib-goal="${g.id}" data-contrib-sign="-1">− Withdraw</button></div></div>
      </div>`;
    }).join("")}</div>`;
  }

  function renderPlanView(b, det) {
    const s = b.summary || {};
    const ss = b.sync_sources || {};
    const incStreams = (det && det.income_streams) || [];
    const tbaCls = s.to_be_allocated > 0.01 ? "pos" : s.to_be_allocated < -0.01 ? "neg" : "";
    const tbaLabel = Math.abs(s.to_be_allocated) <= 0.01 ? "Every dollar allocated ✓" : (s.to_be_allocated > 0 ? "Left to allocate" : "Over-allocated");

    const sectionsHtml = SEC_META.map(([sec, title, ico, col]) => {
      const rows = ((b.sections && b.sections[sec]) || []).filter((r) => !r.is_unplanned);
      const secSum = rows.reduce((a, r) => a + Number(r.target || 0), 0);
      const open = !_collapsed[sec];
      let syncBtn = "";
      if (sec === "fixed_expense" && (ss.subscriptions || []).length) syncBtn = `<button type="button" class="btn btn-ghost btn-sm" data-bg-sync="bills">↻ Pull ${ss.subscriptions.length} Bill${ss.subscriptions.length === 1 ? "" : "s"}</button>`;
      if (sec === "debt" && (ss.debts || []).length) syncBtn = `<button type="button" class="btn btn-ghost btn-sm" data-bg-sync="debts">↻ Pull ${ss.debts.length} Debt${ss.debts.length === 1 ? "" : "s"}</button>`;
      if (sec === "savings" && (ss.goals || []).length) syncBtn = `<button type="button" class="btn btn-ghost btn-sm" data-bg-sync="goals">↻ Pull ${ss.goals.length} Goal${ss.goals.length === 1 ? "" : "s"}</button>`;

      const incDetectHtml = (sec === "income" && incStreams.length)
        ? `<div style="margin-bottom:8px;padding:8px 10px;border-radius:8px;background:var(--surface-2);font-size:12px">
            <strong>Detected repeating income:</strong>
            ${incStreams.map((inc) => `<div style="display:flex;justify-content:space-between;align-items:center;gap:8px;margin-top:4px;flex-wrap:wrap"><span>${esc(inc.name)} • <span class="num">${fmt(inc.monthly_equivalent)}/mo</span> (${esc(inc.frequency)})</span><span style="display:flex;gap:6px"><button type="button" class="btn btn-primary btn-sm" data-bg-add-income="${esc(inc.name)}" data-bg-add-amt="${inc.monthly_equivalent}">+ Add to Plan</button><button type="button" class="btn btn-ghost btn-sm" data-bg-dismiss-kind="income_stream" data-bg-dismiss-fp="${esc(inc.fingerprint)}">Dismiss</button></span></div>`).join("")}
          </div>` : "";

      return `<div class="card mb-12" style="border-top:3px solid ${col}">
        <div class="card-header" style="margin-bottom:${open ? "8px" : "0"};flex-wrap:wrap;gap:8px;cursor:pointer" data-bg-toggle-sec="${sec}">
          <div class="card-title">${open ? "▾" : "▸"} ${ico} ${esc(title)} <span class="num muted" style="font-size:12.5px;font-weight:600">${fmt(secSum)}</span></div>
          <div style="display:flex;gap:6px;flex-wrap:wrap" onclick="event.stopPropagation()">
            ${syncBtn}
            ${sec === "savings" ? `<button type="button" class="btn btn-primary btn-sm" data-action="add-goal">+ Create Goal</button>` : ""}
            <button type="button" class="btn btn-ghost btn-sm" data-bg-add-line="${sec}">+ Add Line</button>
          </div>
        </div>
        ${open ? `
          ${incDetectHtml}
          ${rows.length ? `<div style="display:flex;flex-direction:column;gap:6px">${rows.map((r) => `
            <div class="list-row" style="align-items:center;gap:10px;flex-wrap:wrap">
              <div style="min-width:0;flex:1 1 180px">
                <div class="list-title">${esc(r.name)}${r.has_override ? ` <span class="badge badge-blue" style="font-size:10px">custom month</span>` : ""}${r.linked_subscription_id ? ` <span class="badge badge-neutral" style="font-size:10px">bill</span>` : ""}${r.linked_account_id && r.section === "debt" ? ` <span class="badge badge-neutral" style="font-size:10px">debt</span>` : ""}${r.linked_goal_id ? ` <span class="badge badge-neutral" style="font-size:10px">goal</span>` : ""}</div>
                <div class="list-sub">Category: ${esc(r.category)}${r.notes ? ` · ${esc(r.notes)}` : ""}</div>
              </div>
              <div style="display:flex;align-items:center;gap:8px">
                <strong class="num">${fmt(r.monthly_target)}/mo</strong>
                ${r.is_virtual_legacy ? `<button type="button" class="btn btn-ghost btn-sm" data-bg-promote="${esc(r.category)}" data-bg-promote-sec="${esc(r.section)}" data-bg-promote-amt="${r.monthly_target}">Customize</button>` : `<button type="button" class="link-btn" data-bg-edit-line="${r.id}">Edit</button><button type="button" class="link-btn danger" data-bg-del-line="${r.id}">Del</button>`}
              </div>
            </div>`).join("")}</div>` : `<div class="muted" style="font-size:12.5px;padding:6px 0">No lines yet. Click <strong>+ Add Line</strong>${syncBtn ? " or pull existing records above" : ""}.</div>`}
          ${sec === "savings" ? renderGoalCardsInline(b.goals) : ""}
        ` : ""}
      </div>`;
    }).join("");

    return `
      <div class="card mb-16" style="display:flex;justify-content:space-between;align-items:center;gap:14px;flex-wrap:wrap">
        <div>
          <div class="muted" style="font-size:11px;text-transform:uppercase;letter-spacing:.04em;font-weight:700">${tbaLabel}</div>
          <div class="num ${tbaCls}" style="font-size:24px;font-weight:800">${fmt(s.to_be_allocated)}</div>
          <div class="muted" style="font-size:12px">Income ${fmt(s.planned_income)} − (Fixed ${fmt(s.planned_fixed)} + Variable ${fmt(s.planned_variable)} + Debt ${fmt(s.planned_debt)} + Goals ${fmt(s.planned_savings)})</div>
        </div>
        <div style="display:flex;gap:8px;flex-wrap:wrap">
          <button type="button" class="btn btn-ghost btn-sm" id="btn-bg-import-xlsx">⇪ Import .xlsx</button>
          <input type="file" id="inp-bg-xlsx-file" accept=".xlsx" style="display:none" />
          <button type="button" class="btn btn-primary btn-sm" data-bg-sync="all">↻ Pull Bills, Debts &amp; Goals</button>
        </div>
      </div>
      ${sectionsHtml}
    `;
  }

  function renderAssignView(b, categories) {
    const txns = b.unassigned_txns || [];
    const lines = [];
    SEC_META.forEach(([sec, label]) => {
      ((b.sections && b.sections[sec]) || []).filter((r) => r.id && r.id > 0).forEach((r) => lines.push({ id: r.id, name: r.name, category: r.category, sectionLabel: label }));
    });
    const highSugs = txns.filter((t) => t.suggestion && t.suggestion.confidence === "high");
    const catOpts = (sel) => (categories || []).map((c) => `<option value="${esc(c)}" ${String(c).toLowerCase() === String(sel || "").toLowerCase() ? "selected" : ""}>${esc(c)}</option>`).join("");

    return `
      <div class="card mb-12" style="display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap">
        <div>
          <div class="card-title">🏷 Assign Bank Transactions &amp; Teach Auto-Rules</div>
          <div class="muted" style="font-size:12px">Assign uncategorized or unmapped deposits &amp; charges. Check <strong>Remember</strong> to auto-categorize future matches automatically.</div>
        </div>
        ${highSugs.length ? `<button type="button" class="btn btn-primary btn-sm" id="btn-bg-apply-high">Apply All High-Confidence (${highSugs.length})</button>` : ""}
      </div>
      ${txns.length ? `<div class="card" style="padding:8px 14px">${txns.map((t) => {
        const sug = t.suggestion;
        const preCat = (sug && sug.suggested_category) || t.category;
        const prePat = (sug && sug.suggested_pattern) || (window.LLCategoryMatcher ? window.LLCategoryMatcher.suggestPatternFromTx(t) : "");
        return `<div class="bg-assign-row" data-tx-id="${t.id}" style="padding:10px 0;border-bottom:1px solid var(--border);display:flex;flex-direction:column;gap:6px">
          <div style="display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap">
            <div style="min-width:0;flex:1 1 220px">
              <div style="font-weight:700;font-size:13px">${esc(t.merchant || t.description)} <span class="badge badge-neutral" style="font-size:10px">${esc(t.source)}</span></div>
              <div class="muted" style="font-size:11.5px">${esc(t.date)} · ${esc(t.description)}</div>
              ${sug ? `<div style="margin-top:3px;font-size:11.5px"><span class="badge ${sug.confidence === "high" ? "badge-green" : "badge-amber"}" style="font-size:10px">Suggested: ${esc(sug.suggested_category)}</span> <span class="muted">${esc(sug.reason)}</span></div>` : ""}
            </div>
            <strong class="num ${t.type === "income" ? "pos" : "neg"}" style="font-size:13.5px">${t.type === "income" ? "+" : "−"}${fmt(t.amount)}</strong>
          </div>
          <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap">
            <select class="bg-asg-cat" style="min-width:160px;flex:1 1 160px">${catOpts(preCat)}</select>
            ${lines.length ? `<select class="bg-asg-line" style="min-width:150px;flex:1 1 150px"><option value="">No specific line</option>${lines.map((l) => `<option value="${l.id}" ${sug && sug.budget_line_id === l.id ? "selected" : ""}>${esc(l.name)} (${esc(l.sectionLabel)})</option>`).join("")}</select>` : ""}
            <input type="text" class="bg-asg-pat" value="${esc(prePat)}" placeholder="Match keyword" style="width:140px" title="Keyword saved when Remember is checked" />
            <label style="font-size:11.5px;display:flex;align-items:center;gap:4px;cursor:pointer"><input type="checkbox" class="bg-asg-rem" checked /> Remember</label>
            <button type="button" class="btn btn-primary btn-sm bg-asg-save">Assign</button>
          </div>
        </div>`;
      }).join("")}</div>` : `<div class="card"><div class="muted" style="text-align:center;padding:22px">All caught up! Every recent bank transaction is categorized and mapped. ✓</div></div>`}
    `;
  }

  function renderHtml(bundle, det, categories) {
    const s = bundle.summary || {};
    const p = bundle.period || {};
    if (!_tab) _tab = s.has_plan ? "summary" : "plan";
    const yrs = [];
    const curY = new Date().getFullYear();
    for (let y = Math.min(curY - 2, bundle.settings.budget_starting_year || curY); y <= curY + 2; y++) yrs.push(y);
    const shiftOn = Boolean(bundle.settings && bundle.settings.budget_shift_late_income);
    const shiftDay = (bundle.settings && bundle.settings.budget_shift_late_income_day) || 21;
    const srMode = (bundle.settings && bundle.settings.budget_savings_rate_mode) || "allocated";

    return `
      <div class="card mb-16">
        <div class="card-header" style="margin-bottom:0;flex-wrap:wrap;gap:10px">
          <div class="subtabs">
            <button type="button" class="subtab-btn ${_tab === "summary" ? "active" : ""}" data-bg-tab="summary">📊 Summary &amp; Trends</button>
            <button type="button" class="subtab-btn ${_tab === "plan" ? "active" : ""}" data-bg-tab="plan">✎ Plan &amp; Inputs</button>
            <button type="button" class="subtab-btn ${_tab === "assign" ? "active" : ""}" data-bg-tab="assign">🏷 Assign Transactions${s.unassigned_count ? ` (${s.unassigned_count})` : ""}</button>
          </div>
          <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap">
            <select id="bg-sel-month" style="width:auto">
              <option value="year" ${_month === "year" ? "selected" : ""}>Total Year</option>
              ${MONTH_NAMES.map((mn, i) => `<option value="${i + 1}" ${_month === i + 1 ? "selected" : ""}>${mn}</option>`).join("")}
            </select>
            <select id="bg-sel-year" style="width:auto">
              ${yrs.map((y) => `<option value="${y}" ${_year === y ? "selected" : ""}>${y}</option>`).join("")}
            </select>
            <button type="button" class="btn btn-ghost btn-sm" id="btn-bg-opts" title="Late-income shift & savings rate settings">⚙ Options</button>
            <button type="button" class="btn btn-primary btn-sm" data-action="add-goal">+ Goal</button>
          </div>
        </div>
        <div id="bg-opts-drawer" style="display:none;margin-top:12px;padding-top:12px;border-top:1px solid var(--border);gap:14px;flex-wrap:wrap;align-items:center;font-size:12.5px">
          <label style="display:flex;align-items:center;gap:6px;cursor:pointer">
            <input type="checkbox" id="bg-opt-shift" ${shiftOn ? "checked" : ""} />
            <span>Shift late income starting day</span>
            <input type="number" min="1" max="28" id="bg-opt-shift-day" value="${shiftDay}" style="width:54px" />
          </label>
          <label style="display:flex;align-items:center;gap:6px">
            <span>Savings rate:</span>
            <select id="bg-opt-sr" style="width:auto">
              <option value="allocated" ${srMode === "allocated" ? "selected" : ""}>Savings / Income</option>
              <option value="unspent" ${srMode === "unspent" ? "selected" : ""}>(Income − Expenses) / Income</option>
            </select>
          </label>
          <button type="button" class="btn btn-primary btn-sm" id="btn-bg-save-opts">Save Options</button>
        </div>
      </div>
      ${_tab === "summary" ? renderSummaryView(bundle, det) : _tab === "plan" ? renderPlanView(bundle, det) : renderAssignView(bundle, categories)}
    `;
  }

  function openLineModal(existing, sectionDefault, categories, api, openModal, closeModal, toast, reload) {
    const ln = existing || { section: sectionDefault || "variable_expense", name: "", category: "", monthly_target: 0, month_overrides: {}, notes: "" };
    const ymKey = `${_year}-${String(_month === "year" ? (new Date().getMonth() + 1) : _month).padStart(2, "0")}`;
    const curOv = (ln.month_overrides && ln.month_overrides[ymKey] != null) ? ln.month_overrides[ymKey] : "";
    const body = `<form id="bg-line-form" class="form-grid">
      <div class="form-field"><label>Name</label><input name="name" required value="${esc(ln.name)}" placeholder="e.g., Groceries, Rent, Paycheck" /></div>
      <div class="form-field"><label>Section</label><select name="section">${SEC_META.map(([k, lbl]) => `<option value="${k}" ${ln.section === k ? "selected" : ""}>${esc(lbl)}</option>`).join("")}</select></div>
      <div class="form-field"><label>Category</label><select name="category">${(categories || []).map((c) => `<option value="${esc(c)}" ${String(c).toLowerCase() === String(ln.category || ln.name).toLowerCase() ? "selected" : ""}>${esc(c)}</option>`).join("")}</select></div>
      <div class="form-field"><label>Monthly Target ($)</label><input type="number" step="0.01" min="0" name="monthly_target" value="${esc(ln.monthly_target || 0)}" /></div>
      ${existing && existing.id > 0 ? `<div class="form-field"><label>Override for ${ymKey} ($ optional)</label><input type="number" step="0.01" min="0" name="month_override_val" value="${esc(curOv)}" placeholder="Blank = use default" /></div>` : ""}
      <div class="form-field full"><label>Notes</label><input name="notes" value="${esc(ln.notes || "")}" placeholder="Optional note" /></div>
      <div class="form-field full" style="align-items:flex-end"><button type="submit" class="btn btn-primary">${existing ? "Save Changes" : "Add Budget Line"}</button></div>
    </form>`;
    openModal(existing ? `Edit: ${ln.name}` : "Add Budget Line", body);
    const f = document.getElementById("bg-line-form");
    if (f) f.onsubmit = async (e) => {
      e.preventDefault();
      const fd = new FormData(f);
      const payload = {
        name: fd.get("name"),
        section: fd.get("section"),
        category: fd.get("category"),
        monthly_target: Number(fd.get("monthly_target") || 0),
        notes: fd.get("notes") || "",
        linked_goal_id: ln.linked_goal_id || null,
        linked_account_id: ln.linked_account_id || null,
        linked_subscription_id: ln.linked_subscription_id || null,
      };
      try {
        if (existing && existing.id > 0) {
          await api(`/api/budget-plan/lines/${existing.id}`, { method: "PUT", body: JSON.stringify(payload) });
          const ovVal = fd.get("month_override_val");
          if (ovVal !== null) {
            await api(`/api/budget-plan/lines/${existing.id}/override`, { method: "POST", body: JSON.stringify({ ym: ymKey, amount: ovVal === "" ? null : Number(ovVal) }) });
          }
          toast("Budget line updated");
        } else {
          await api("/api/budget-plan/lines", { method: "POST", body: JSON.stringify(payload) });
          toast("Budget line added");
        }
        closeModal();
        reload();
      } catch (err) { toast(err.message, true); }
    };
  }

  function openXlsxPreviewModal(preview, api, openModal, closeModal, toast, reload) {
    const lines = preview.lines || [];
    const warns = (preview.warnings || []).map((w) => `<div style="padding:8px 10px;border-radius:8px;background:var(--surface-2);border-left:3px solid var(--amber,#f59e0b);font-size:12px;margin-bottom:8px">${esc(w)}</div>`).join("");
    const setBits = [];
    if (preview.settings && preview.settings.budget_starting_year) setBits.push(`Starting year: ${preview.settings.budget_starting_year}`);
    if (preview.settings && preview.settings.budget_shift_late_income) setBits.push(`Late income shift: ${preview.settings.budget_shift_late_income === "true" ? "On (day " + (preview.settings.budget_shift_late_income_day || 21) + ")" : "Off"}`);
    if (preview.settings && preview.settings.budget_savings_rate_mode) setBits.push(`Savings rate: ${preview.settings.budget_savings_rate_mode}`);
    const body = `<div>
      <div class="muted" style="font-size:12px;margin-bottom:8px">Parsed <strong>${esc(preview.filename)}</strong> (${esc((preview.sheets_found || []).join(", "))})</div>
      ${warns}
      ${setBits.length ? `<label style="display:flex;gap:6px;align-items:center;font-size:12.5px;margin-bottom:10px"><input type="checkbox" id="bg-imp-settings" checked /> Apply spreadsheet settings: ${esc(setBits.join(" · "))}</label>` : ""}
      ${preview.transaction_count ? `<label style="display:flex;gap:6px;align-items:center;font-size:12.5px;margin-bottom:10px"><input type="checkbox" id="bg-imp-txns" /> Also import ${preview.transaction_count} Budget Tracking transaction(s)</label>` : ""}
      ${lines.length ? `<div style="max-height:260px;overflow:auto;border:1px solid var(--border);border-radius:8px;padding:6px 10px;margin-bottom:12px">
        ${lines.map((l) => `<div style="display:flex;justify-content:space-between;font-size:12.5px;padding:4px 0;border-bottom:1px solid var(--border)"><span><strong>${esc(l.name)}</strong> <span class="badge badge-neutral" style="font-size:10px">${esc(l.section)}</span>${l.category_exists ? "" : ` <span class="badge badge-blue" style="font-size:10px">new cat</span>`}</span><span class="num">${fmt(l.monthly_target)}/mo</span></div>`).join("")}
      </div>` : `<div class="muted" style="font-size:12.5px;margin-bottom:12px">No filled-in category rows found to import.</div>`}
      <div style="display:flex;justify-content:flex-end;gap:8px">
        <button type="button" class="btn btn-ghost" id="bg-imp-cancel">Cancel</button>
        <button type="button" class="btn btn-primary" id="bg-imp-commit" ${lines.length || setBits.length || preview.transaction_count ? "" : "disabled"}>Confirm Import</button>
      </div>
    </div>`;
    openModal("Preview Excel Budget Import", body);
    const cBtn = document.getElementById("bg-imp-cancel");
    if (cBtn) cBtn.onclick = closeModal;
    const go = document.getElementById("bg-imp-commit");
    if (go) go.onclick = async () => {
      try {
        const res = await api("/api/budget-plan/import/commit", {
          method: "POST",
          body: JSON.stringify({
            apply_settings: Boolean(document.getElementById("bg-imp-settings")?.checked),
            import_transactions: Boolean(document.getElementById("bg-imp-txns")?.checked),
            settings: preview.settings || {},
            lines: preview.lines || [],
            transactions: preview.transactions || [],
          }),
        });
        closeModal();
        toast(`Imported ${res.lines_created} new + ${res.lines_updated} updated line(s)${res.transactions_imported ? `, ${res.transactions_imported} txns` : ""}!`);
        reload();
      } catch (err) { toast(err.message, true); }
    };
  }

  async function renderInto(container, ctx) {
    const { api, state, toast, openModal, closeModal, rerender } = ctx;
    const categories = (state.meta && state.meta.categories) || [];
    const moParam = _month === "year" ? "year" : String(_month);
    const [bundle, det] = await Promise.all([
      api(`/api/budget-plan?year=${_year}&month=${moParam}`),
      api("/api/detectors").catch(() => null),
    ]);
    _lastBundle = bundle;
    _lastDetectors = det;
    if (bundle.goals) state.lastData.goals = bundle.goals;
    container.innerHTML = renderHtml(bundle, det, categories);

    container.querySelectorAll("[data-bg-tab]").forEach((btn) => {
      btn.onclick = () => { _tab = btn.dataset.bgTab; container.innerHTML = renderHtml(_lastBundle, _lastDetectors, categories); bind(container, ctx, categories); };
    });
    bind(container, ctx, categories);
  }

  function bind(container, ctx, categories) {
    const { api, toast, openModal, closeModal, rerender } = ctx;
    const rebind = () => { container.innerHTML = renderHtml(_lastBundle, _lastDetectors, categories); bind(container, ctx, categories); };
    const moSel = container.querySelector("#bg-sel-month");
    const yrSel = container.querySelector("#bg-sel-year");
    if (moSel) moSel.onchange = () => { _month = moSel.value === "year" ? "year" : Number(moSel.value); renderInto(container, ctx); };
    if (yrSel) yrSel.onchange = () => { _year = Number(yrSel.value); renderInto(container, ctx); };

    const optsBtn = container.querySelector("#btn-bg-opts");
    const optsDrawer = container.querySelector("#bg-opts-drawer");
    if (optsBtn && optsDrawer) optsBtn.onclick = () => { optsDrawer.style.display = optsDrawer.style.display === "none" ? "flex" : "none"; };
    const saveOpts = container.querySelector("#btn-bg-save-opts");
    if (saveOpts) saveOpts.onclick = async () => {
      try {
        await api("/api/settings", {
          method: "PUT",
          body: JSON.stringify({
            budget_shift_late_income: container.querySelector("#bg-opt-shift")?.checked ? "true" : "false",
            budget_shift_late_income_day: String(container.querySelector("#bg-opt-shift-day")?.value || "21"),
            budget_savings_rate_mode: String(container.querySelector("#bg-opt-sr")?.value || "allocated"),
          }),
        });
        toast("Budget options saved");
        renderInto(container, ctx);
      } catch (err) { toast(err.message, true); }
    };

    container.querySelectorAll("[data-bg-chart-tog]").forEach((ck) => {
      ck.onchange = () => { _chartToggles[ck.dataset.bgChartTog] = ck.checked; rebind(); };
    });
    container.querySelectorAll("[data-bg-tab]").forEach((btn) => {
      btn.onclick = () => { _tab = btn.dataset.bgTab; rebind(); };
    });
    container.querySelectorAll("[data-bg-toggle-sec]").forEach((hdr) => {
      hdr.onclick = () => { const s = hdr.dataset.bgToggleSec; _collapsed[s] = !_collapsed[s]; rebind(); };
    });
    container.querySelectorAll("[data-bg-add-line]").forEach((btn) => {
      btn.onclick = () => openLineModal(null, btn.dataset.bgAddLine, categories, api, openModal, closeModal, toast, () => renderInto(container, ctx));
    });
    container.querySelectorAll("[data-bg-edit-line]").forEach((btn) => {
      btn.onclick = () => {
        const lid = Number(btn.dataset.bgEditLine);
        let found = null;
        for (const [sec] of SEC_META) {
          const hit = ((_lastBundle.sections && _lastBundle.sections[sec]) || []).find((r) => r.id === lid);
          if (hit) { found = hit; break; }
        }
        if (found) openLineModal(found, found.section, categories, api, openModal, closeModal, toast, () => renderInto(container, ctx));
      };
    });
    container.querySelectorAll("[data-bg-del-line]").forEach((btn) => {
      btn.onclick = async () => {
        try { await api(`/api/budget-plan/lines/${btn.dataset.bgDelLine}`, { method: "DELETE" }); toast("Budget line removed"); renderInto(container, ctx); }
        catch (err) { toast(err.message, true); }
      };
    });
    container.querySelectorAll("[data-bg-promote],[data-bg-quick-plan]").forEach((btn) => {
      btn.onclick = () => {
        const cat = btn.dataset.bgPromote || btn.dataset.bgQuickPlan;
        const sec = btn.dataset.bgPromoteSec || btn.dataset.bgQuickSec || "variable_expense";
        const amt = Number(btn.dataset.bgPromoteAmt || btn.dataset.bgQuickAmt || 0);
        openLineModal({ name: cat, category: cat, section: sec, monthly_target: amt, month_overrides: {} }, sec, categories, api, openModal, closeModal, toast, () => renderInto(container, ctx));
      };
    });
    container.querySelectorAll("[data-bg-sync]").forEach((btn) => {
      btn.onclick = async () => {
        try {
          const res = await api("/api/budget-plan/sync-sources", { method: "POST", body: JSON.stringify({ kind: btn.dataset.bgSync }) });
          toast(res.added ? `Linked ${res.added} item(s) into your plan!` : "Everything is already linked.");
          renderInto(container, ctx);
        } catch (err) { toast(err.message, true); }
      };
    });
    container.querySelectorAll("[data-bg-add-income]").forEach((btn) => {
      btn.onclick = async () => {
        try {
          await api("/api/budget-plan/lines", {
            method: "POST",
            body: JSON.stringify({ name: btn.dataset.bgAddIncome, category: "Paycheck / Income", section: "income", monthly_target: Number(btn.dataset.bgAddAmt || 0), notes: "From detected repeating income" }),
          });
          toast("Income stream added to plan");
          renderInto(container, ctx);
        } catch (err) { toast(err.message, true); }
      };
    });
    container.querySelectorAll("[data-bg-dismiss-fp]").forEach((btn) => {
      btn.onclick = async () => {
        try {
          await api("/api/detectors/dismiss", { method: "POST", body: JSON.stringify({ kind: btn.dataset.bgDismissKind, fingerprint: btn.dataset.bgDismissFp }) });
          renderInto(container, ctx);
        } catch (err) { toast(err.message, true); }
      };
    });

    const impBtn = container.querySelector("#btn-bg-import-xlsx");
    const impInp = container.querySelector("#inp-bg-xlsx-file");
    if (impBtn && impInp) {
      impBtn.onclick = () => impInp.click();
      impInp.onchange = async () => {
        const f = impInp.files && impInp.files[0];
        if (!f) return;
        const reader = new FileReader();
        reader.onload = async () => {
          try {
            const b64 = String(reader.result || "").split(",")[1] || "";
            const preview = await api("/api/budget-plan/import/preview", { method: "POST", body: JSON.stringify({ filename: f.name, data_base64: b64 }) });
            openXlsxPreviewModal(preview, api, openModal, closeModal, toast, () => renderInto(container, ctx));
          } catch (err) { toast(err.message, true); }
          impInp.value = "";
        };
        reader.readAsDataURL(f);
      };
    }

    container.querySelectorAll(".bg-asg-save").forEach((btn) => {
      btn.onclick = async () => {
        const row = btn.closest(".bg-assign-row");
        if (!row) return;
        const txId = Number(row.dataset.txId);
        const cat = row.querySelector(".bg-asg-cat")?.value || "Other";
        const bl = row.querySelector(".bg-asg-line")?.value || "";
        const pat = row.querySelector(".bg-asg-pat")?.value || "";
        const rem = Boolean(row.querySelector(".bg-asg-rem")?.checked);
        try {
          const res = await api(`/api/transactions/${txId}/assign`, {
            method: "POST",
            body: JSON.stringify({ category: cat, budget_line_id: bl ? Number(bl) : null, remember_rule: rem, pattern: pat, apply_similar: rem }),
          });
          toast(`Assigned → ${cat}${res.similar_updated ? ` (+${res.similar_updated} similar)` : ""}`);
          renderInto(container, ctx);
        } catch (err) { toast(err.message, true); }
      };
    });

    const applyAllHigh = container.querySelector("#btn-bg-apply-high");
    if (applyAllHigh) applyAllHigh.onclick = async () => {
      try {
        const res = await api("/api/detectors/apply-categories", { method: "POST", body: JSON.stringify({ min_confidence: "high" }) });
        toast(`Applied ${res.updated || 0} high-confidence categorization(s)!`);
        renderInto(container, ctx);
      } catch (err) { toast(err.message, true); }
    };
  }

  /* ---- Redistributed inline Smart Detector strips (Bills, Ledger, Accounts, Life modules) ---- */
  async function mountInlineStrip(targetEl, scope, api, toast, onChanged) {
    if (!targetEl) return;
    let det;
    try { det = await api("/api/detectors"); } catch { return; }
    if (!det) return;
    const render = () => {
      let html = "";
      if (scope === "bills") {
        const bills = det.recurring_bills || [];
        const hikes = (det.anomalies || []).filter((a) => a.subtype === "price_hike");
        if (!bills.length && !hikes.length) { targetEl.innerHTML = ""; return; }
        html = `<div class="card mb-16" style="border-left:3px solid var(--blue)">
          <details ${bills.length ? "open" : ""}>
            <summary style="cursor:pointer;font-weight:700;font-size:13px">🔄 Detected Repeating Charges (${bills.length})${hikes.length ? ` · Price Hikes (${hikes.length})` : ""}</summary>
            <div style="margin-top:8px;display:flex;flex-direction:column;gap:6px">
              ${bills.slice(0, 8).map((b, i) => `<div style="display:flex;justify-content:space-between;align-items:center;gap:8px;font-size:12.5px;flex-wrap:wrap;border-top:1px solid var(--border);padding-top:6px"><span><strong>${esc(b.name)}</strong> · <span class="num">${fmt(b.amount)}</span> ${esc(b.frequency)} <span class="muted">(${b.occurrences} charges, next ~${esc(b.next_due_date)})</span></span><span style="display:flex;gap:6px"><button type="button" class="btn btn-primary btn-sm" data-ind-track="${i}">+ Track</button><button type="button" class="btn btn-ghost btn-sm" data-ind-dis="recurring_bill" data-ind-fp="${esc(b.fingerprint)}">Dismiss</button></span></div>`).join("")}
              ${hikes.slice(0, 5).map((h) => `<div style="display:flex;justify-content:space-between;align-items:center;gap:8px;font-size:12.5px;flex-wrap:wrap;border-top:1px solid var(--border);padding-top:6px"><span><span class="badge badge-amber">Price hike</span> <strong>${esc(h.title)}</strong> — <span class="muted">${esc(h.detail)}</span></span><button type="button" class="btn btn-ghost btn-sm" data-ind-dis="anomaly" data-ind-fp="${esc(h.fingerprint)}">Dismiss</button></div>`).join("")}
            </div>
          </details>
        </div>`;
      } else if (scope === "ledger") {
        const dups = det.duplicate_clusters || [];
        const fees = (det.anomalies || []).filter((a) => a.subtype !== "price_hike");
        const cats = det.category_suggestions || [];
        const cas = det.cash_advances || [];
        const tot = dups.length + fees.length + cats.length + cas.length;
        if (!tot) { targetEl.innerHTML = ""; return; }
        html = `<div class="card mb-16" style="border-left:3px solid var(--amber,#f59e0b)">
          <details>
            <summary style="cursor:pointer;font-weight:700;font-size:13px">✨ Needs Review: ${[dups.length ? `${dups.length} possible duplicate${dups.length === 1 ? "" : "s"}` : "", fees.length ? `${fees.length} fee/spike${fees.length === 1 ? "" : "s"}` : "", cats.length ? `${cats.length} uncategorized suggestion${cats.length === 1 ? "" : "s"}` : "", cas.length ? `${cas.length} cash advance${cas.length === 1 ? "" : "s"}` : ""].filter(Boolean).join(" · ")}</summary>
            <div style="margin-top:8px;display:flex;flex-direction:column;gap:8px;font-size:12.5px">
              ${cats.length ? `<div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap"><span>🏷 <strong>${cats.length} auto-categorization suggestion(s)</strong> ready from your rules &amp; history.</span><span style="display:flex;gap:6px"><button type="button" class="btn btn-primary btn-sm" id="ind-apply-cats">Apply High-Confidence</button><button type="button" class="btn btn-ghost btn-sm" data-goto-view="goals">Review in Budget &amp; Goals →</button></span></div>` : ""}
              ${dups.length ? `<div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap"><span>👯 <strong>${dups.length} duplicate cluster(s)</strong> detected.</span><button type="button" class="btn btn-ghost btn-sm" data-goto-view="smart_detectors">Review &amp; Merge →</button></div>` : ""}
              ${cas.length ? `<div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap"><span>💳 <strong>${cas.length} possible cash advance(s)</strong> detected.</span><button type="button" class="btn btn-ghost btn-sm" data-goto-view="smart_detectors">Review →</button></div>` : ""}
              ${fees.slice(0, 4).map((a) => `<div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;border-top:1px solid var(--border);padding-top:6px"><span>🚨 <strong>${esc(a.title)}</strong> — <span class="muted">${esc(a.detail)}</span></span><button type="button" class="btn btn-ghost btn-sm" data-ind-dis="anomaly" data-ind-fp="${esc(a.fingerprint)}">Dismiss</button></div>`).join("")}
            </div>
          </details>
        </div>`;
      } else if (scope === "accounts") {
        const cards = ((det.life_alerts || []).filter((a) => a.subtype === "credit"));
        if (!cards.length) { targetEl.innerHTML = ""; return; }
        html = `<div class="card mb-16" style="border-left:3px solid var(--red,#ef4444)">
          <div style="font-weight:700;font-size:13px;margin-bottom:4px">💳 Credit Utilization Alerts</div>
          ${cards.map((c) => `<div style="display:flex;justify-content:space-between;align-items:center;gap:8px;font-size:12.5px;padding:3px 0"><span><strong>${esc(c.title)}</strong> — <span class="muted">${esc(c.detail)}</span></span><button type="button" class="btn btn-ghost btn-sm" data-ind-dis="life" data-ind-fp="${esc(c.fingerprint)}">Dismiss</button></div>`).join("")}
        </div>`;
      }
      targetEl.innerHTML = html;

      targetEl.querySelectorAll("[data-ind-dis]").forEach((b) => {
        b.onclick = async () => {
          try {
            await api("/api/detectors/dismiss", { method: "POST", body: JSON.stringify({ kind: b.dataset.indDis, fingerprint: b.dataset.indFp }) });
            det = await api("/api/detectors");
            render();
          } catch (err) { toast(err.message, true); }
        };
      });
      targetEl.querySelectorAll("[data-ind-track]").forEach((b) => {
        b.onclick = async () => {
          const item = (det.recurring_bills || [])[Number(b.dataset.indTrack)];
          if (!item) return;
          try {
            await api("/api/detectors/accept-subscription", { method: "POST", body: JSON.stringify(item) });
            toast(`Tracking "${item.name}" in Bills & Subscriptions!`);
            if (onChanged) onChanged();
            else { det = await api("/api/detectors"); render(); }
          } catch (err) { toast(err.message, true); }
        };
      });
      const ap = targetEl.querySelector("#ind-apply-cats");
      if (ap) ap.onclick = async () => {
        try {
          const r = await api("/api/detectors/apply-categories", { method: "POST", body: JSON.stringify({ min_confidence: "high" }) });
          toast(`Categorized ${r.updated || 0} transaction(s)!`);
          if (onChanged) onChanged();
          else { det = await api("/api/detectors"); render(); }
        } catch (err) { toast(err.message, true); }
      };
    };
    render();
  }

  window.LLBudgetGoals = { renderInto, mountInlineStrip };
})();
