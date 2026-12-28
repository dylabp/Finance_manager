/* Desktop Long-Term Financial Plans View.
 * Works with live synced accounts (Plaid/Teller/Manual), Goals, School items/aid,
 * 30d cashflow baseline, and E2EE sync (tables `financial_plans` & `financial_plan_items`).
 */
(function () {
  "use strict";

  const esc = (s) => String(s ?? "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
  const money = (v) => "$" + Number(v || 0).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  const money0 = (v) => "$" + Math.round(Number(v || 0)).toLocaleString("en-US");

  let selectedPlanId = null;
  const todayISO10 = () => { const d = new Date(); return d.getFullYear() + "-" + String(d.getMonth() + 1).padStart(2, "0") + "-" + String(d.getDate()).padStart(2, "0"); };
  let filterType = "all";
  let whatIfExtra = 0;

  function renderPlanModal(existing, accounts, goals, onSave, openModal, closeModal) {
    const C = window.FinancialPlansCalc;
    const types = C.PLAN_TYPES;
    const p = existing || {
      name: "",
      plan_type: "debt_payoff",
      depth_mode: "basic",
      status: "active",
      horizon_months: 36,
      start_date: new Date().toISOString().slice(0, 10),
      target_date: "",
      target_amount: "",
      starting_amount: "",
      monthly_contribution: "",
      apr_pct: 0,
      inflation_pct: 0,
      tax_fees_pct: 7,
      payoff_strategy: "avalanche",
      down_payment: "",
      trade_in_value: "",
      loan_term_months: 60,
      linked_account_ids: "[]",
      auto_sync_balances: 1,
      notes: "",
    };
    const linkedSet = new Set(C.parseAccountIds(p.linked_account_ids));
    let formMode = p.depth_mode === "advanced" ? "advanced" : "basic";

    const draw = () => {
      const tMeta = C.PLAN_TYPE_MAP[p.plan_type] || types[0];
      const isAll = formMode === "all";
      const isAdv = formMode === "advanced" || isAll;
      const showDown = isAll || p.plan_type === "car_purchase" || p.plan_type === "home_purchase";
      const showCar = isAll || p.plan_type === "car_purchase";
      const showDebt = isAll || p.plan_type === "debt_payoff";
      const showLoan = isAll || showCar || p.plan_type === "school_financing" || p.plan_type === "home_purchase";
      const showInfl = isAll || p.plan_type !== "car_purchase";

      const html = `<form id="fp-plan-form" class="form-grid">
        <div class="form-field full" style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap">
          <div class="subtabs">
            <button type="button" class="subtab-btn ${formMode === "basic" ? "active" : ""}" id="fp-mode-basic">Basic</button>
            <button type="button" class="subtab-btn ${formMode === "advanced" ? "active" : ""}" id="fp-mode-adv">Advanced</button>
            <button type="button" class="subtab-btn ${formMode === "all" ? "active" : ""}" id="fp-mode-all" title="Show every field regardless of plan type">+</button>
          </div>
          <span class="muted" style="font-size:11.5px">${isAll ? "All fields open (ignoring plan type)" : isAdv ? "Type-smart advanced fields" : "Quick setup — switch to Advanced or + anytime"}</span>
        </div>
        <div class="form-field"><label>Plan Type</label>
          <select name="plan_type" id="fp-type-sel">
            ${types.map((t) => `<option value="${esc(t.id)}" ${p.plan_type === t.id ? "selected" : ""}>${esc(t.icon)} ${esc(t.label)}</option>`).join("")}
          </select>
        </div>
        <div class="form-field"><label>Plan Name</label><input name="name" value="${esc(p.name)}" placeholder="e.g. ${esc(tMeta.label)} 2028" required /></div>
        <div class="form-field"><label>${p.plan_type === "car_purchase" ? "Vehicle Price ($)" : p.plan_type === "home_purchase" ? "Home Price ($)" : p.plan_type === "debt_payoff" ? "Starting Debt Goal ($ optional)" : p.plan_type === "school_financing" ? "Total School Cost ($)" : "Target Amount ($)"}</label><input type="number" step="0.01" min="0" name="target_amount" value="${p.target_amount ?? ""}" placeholder="15000" /></div>
        <div class="form-field"><label>${p.plan_type === "debt_payoff" ? "Monthly Extra Above Minimums ($)" : "Monthly Contribution ($)"}</label><input type="number" step="0.01" min="0" name="monthly_contribution" value="${p.monthly_contribution ?? ""}" placeholder="250" /></div>
        <div class="form-field"><label>${p.plan_type === "car_purchase" || p.plan_type === "home_purchase" ? "Saved Toward Down Payment ($)" : p.plan_type === "debt_payoff" ? "Current Debt Balance ($ if no accounts linked)" : "Current Saved ($)"}</label><input type="number" step="0.01" min="0" name="starting_amount" value="${p.starting_amount ?? ""}" placeholder="0" /></div>
        <div class="form-field"><label>Timeline (Months)</label><input type="number" min="1" max="480" name="horizon_months" value="${p.horizon_months || 36}" /></div>
        ${showDebt ? `<div class="form-field"><label>Payoff Strategy</label>
          <select name="payoff_strategy">
            <option value="avalanche" ${p.payoff_strategy !== "snowball" ? "selected" : ""}>Avalanche (Highest APR first — saves most $)</option>
            <option value="snowball" ${p.payoff_strategy === "snowball" ? "selected" : ""}>Snowball (Smallest balance first — quick wins)</option>
          </select>
        </div>` : ""}
        ${showDown ? `<div class="form-field"><label>Down Payment ($)</label><input type="number" step="0.01" min="0" name="down_payment" value="${p.down_payment ?? ""}" placeholder="4000" /></div>` : ""}
        ${showCar ? `<div class="form-field"><label>Trade-In Value ($)</label><input type="number" step="0.01" min="0" name="trade_in_value" value="${p.trade_in_value ?? ""}" placeholder="0" /></div>` : ""}
        ${isAdv ? `
          <div class="form-field"><label>${showDebt || showLoan ? "APR / Interest (%)" : "Expected APY / Return (%)"}</label><input type="number" step="0.01" min="0" max="100" name="apr_pct" value="${p.apr_pct ?? 0}" /></div>
          ${showLoan ? `<div class="form-field"><label>Loan Term (Months)</label><input type="number" min="12" max="480" name="loan_term_months" value="${p.loan_term_months || (p.plan_type === "home_purchase" ? 360 : p.plan_type === "school_financing" ? 120 : 60)}" /></div>` : ""}
          ${showCar ? `<div class="form-field"><label>Sales Tax &amp; Fees (%)</label><input type="number" step="0.1" min="0" max="40" name="tax_fees_pct" value="${p.tax_fees_pct ?? 7}" /></div>` : ""}
          ${showInfl ? `<div class="form-field"><label>Inflation Adjustment (%)</label><input type="number" step="0.1" min="0" max="30" name="inflation_pct" value="${p.inflation_pct ?? 0}" /></div>` : ""}
          <div class="form-field"><label>Status</label>
            <select name="status">
              <option value="active" ${p.status === "active" ? "selected" : ""}>Active</option>
              <option value="draft" ${p.status === "draft" ? "selected" : ""}>Draft</option>
              <option value="paused" ${p.status === "paused" ? "selected" : ""}>Paused</option>
              <option value="completed" ${p.status === "completed" ? "selected" : ""}>Completed</option>
            </select>
          </div>
          <div class="form-field"><label>Target Date (optional)</label><input type="date" name="target_date" value="${esc(p.target_date || "")}" /></div>
          <div class="form-field"><label>Link Existing Goal (optional)</label>
            <select name="linked_goal_id">
              <option value="">— None —</option>
              ${(goals || []).map((g) => `<option value="${g.id}" ${String(p.linked_goal_id || "") === String(g.id) ? "selected" : ""}>${esc(g.name)} (${money0(g.target_amount)})</option>`).join("")}
            </select>
          </div>
          <div class="form-field full">
            <label>Auto-Sync Balances From Live Accounts</label>
            <label class="checkbox-row" style="margin-bottom:6px;font-size:12px"><input type="checkbox" name="auto_sync_balances" ${p.auto_sync_balances !== 0 ? "checked" : ""} /> Keep starting balance / debts updated when Plaid, Teller, or manual balances change</label>
            <div style="display:flex;flex-wrap:wrap;gap:6px">
              ${(accounts || []).map((a) => `<label style="display:inline-flex;align-items:center;gap:5px;padding:4px 9px;border:1px solid var(--border-subtle);border-radius:8px;font-size:12px;background:var(--surface-2)"><input type="checkbox" data-fp-acc="${a.id}" ${linkedSet.has(String(a.id)) ? "checked" : ""} /> ${esc(a.name)} (${money0(a.balance)})</label>`).join("") || `<span class="muted" style="font-size:12px">No active accounts yet.</span>`}
            </div>
          </div>
          <div class="form-field full"><label>Notes / Strategy</label><textarea name="notes" rows="2" placeholder="Why this plan matters, rules, target triggers...">${esc(p.notes || "")}</textarea></div>
        ` : ""}
        <div class="modal-actions full">
          <button type="button" class="btn btn-ghost" onclick="document.getElementById('modal-backdrop').classList.add('hidden')">Cancel</button>
          <button type="submit" class="btn btn-primary">${existing ? "Save Plan" : "Create Plan"}</button>
        </div>
      </form>`;
      openModal(existing ? `Edit Plan — ${existing.name}` : "New Long-Term Financial Plan", html, true, { skipAutoMode: true });

      const bBtn = document.getElementById("fp-mode-basic");
      const aBtn = document.getElementById("fp-mode-adv");
      const allBtn = document.getElementById("fp-mode-all");
      const syncTemp = () => {
        const form = document.getElementById("fp-plan-form");
        if (!form) return;
        const fd = new FormData(form);
        for (const [k, v] of fd.entries()) p[k] = v;
        p.depth_mode = formMode === "basic" ? "basic" : "advanced";
        const newIds = [];
        form.querySelectorAll("[data-fp-acc]:checked").forEach((c) => newIds.push(Number(c.dataset.fpAcc)));
        if (form.querySelector("[data-fp-acc]")) {
          linkedSet.clear();
          newIds.forEach((id) => linkedSet.add(String(id)));
          p.linked_account_ids = JSON.stringify(newIds);
        }
      };
      if (bBtn) bBtn.onclick = () => { syncTemp(); formMode = "basic"; draw(); };
      if (aBtn) aBtn.onclick = () => { syncTemp(); formMode = "advanced"; draw(); };
      if (allBtn) allBtn.onclick = () => { syncTemp(); formMode = "all"; draw(); };
      const tSel = document.getElementById("fp-type-sel");
      if (tSel) tSel.onchange = () => { syncTemp(); p.plan_type = tSel.value; draw(); };

      document.getElementById("fp-plan-form").onsubmit = async (ev) => {
        ev.preventDefault();
        syncTemp();
        const meta = C.PLAN_TYPE_MAP[p.plan_type] || types[0];
        const payload = {
          ...p,
          id: existing ? existing.id : undefined,
          depth_mode: formMode === "basic" ? "basic" : "advanced",
          auto_sync_balances: ev.target.auto_sync_balances ? (ev.target.auto_sync_balances.checked ? 1 : 0) : (p.auto_sync_balances !== 0 ? 1 : 0),
          linked_account_ids: Array.from(linkedSet).map(Number),
          color_hex: meta.color,
          icon: meta.icon,
        };
        await onSave(payload);
        closeModal();
      };
    };
    draw();
  }

  function render(container, ctx) {
    const { api, toast, openModal, closeModal } = ctx;
    const C = window.FinancialPlansCalc;
    if (!C) {
      container.innerHTML = `<div class="card"><div class="muted">Financial Plans engine failed to load.</div></div>`;
      return;
    }
    let bundle = null;

    async function load() {
      bundle = await api("/api/financial-plans");
      if (!selectedPlanId && bundle.plans.length) selectedPlanId = bundle.plans[0].id;
      if (selectedPlanId && !bundle.plans.some((p) => p.id === selectedPlanId)) {
        selectedPlanId = bundle.plans.length ? bundle.plans[0].id : null;
      }
      draw();
    }

    function draw() {
      const plans = (bundle && bundle.plans) || [];
      const accounts = (bundle && bundle.accounts) || [];
      const goals = (bundle && bundle.goals) || [];
      const cf = C.computeCashflowBaseline(bundle.recent_transactions, bundle.active_subscriptions);
      const visible = filterType === "all" ? plans : plans.filter((p) => p.plan_type === filterType);
      const activeMonthlyNeed = plans.filter((p) => p.status === "active").reduce((s, p) => s + Number(p.monthly_contribution || 0), 0);
      const surplusGap = cf.surplus30d - activeMonthlyNeed;
      const sel = plans.find((p) => p.id === selectedPlanId) || null;

      let detailHtml = "";
      if (sel) {
        const effPlan = sel.plan_type === "debt_payoff" ? { ...sel, monthly_contribution: Number(sel.monthly_contribution || 0) + whatIfExtra } : { ...sel, monthly_contribution: Number(sel.monthly_contribution || 0) + whatIfExtra };
        const proj = C.projectPlan(effPlan, sel.items, accounts);
        const tMeta = C.PLAN_TYPE_MAP[sel.plan_type] || C.PLAN_TYPES[0];
        const items = sel.items || [];
        const isSchool = sel.plan_type === "school_financing";
        const isDebt = sel.plan_type === "debt_payoff";
        const isCar = sel.plan_type === "car_purchase";

        detailHtml = `
          <div class="card" style="border-top:3px solid ${esc(sel.color_hex || tMeta.color)}">
            <div class="card-header" style="flex-wrap:wrap;gap:10px">
              <div>
                <div class="card-title">${esc(sel.icon || tMeta.icon)} ${esc(sel.name)} <span class="badge badge-neutral">${esc(tMeta.label)}</span> <span class="badge ${sel.depth_mode === "advanced" ? "badge-blue" : "badge-green"}">${sel.depth_mode === "advanced" ? "Advanced" : "Basic"}</span></div>
                <div class="muted" style="font-size:12px">${sel.auto_sync_balances !== 0 ? "🔄 Live-synced with linked accounts" : "Manual balance mode"} • ${esc(sel.status)}</div>
              </div>
              <div style="display:flex;gap:6px;flex-wrap:wrap">
                ${isDebt ? `<button type="button" class="btn btn-ghost btn-sm" id="fp-btn-imp-debts">⬇ Pull My Debts</button>` : ""}
                ${isSchool ? `<button type="button" class="btn btn-ghost btn-sm" id="fp-btn-imp-school">⬇ Pull School Totals</button>` : ""}
                ${!sel.linked_goal_id ? `<button type="button" class="btn btn-ghost btn-sm" id="fp-btn-to-goal">◎ Save as Goal</button>` : ""}
                <button type="button" class="btn btn-ghost btn-sm" id="fp-btn-dup">⧉ Duplicate</button>
                <button type="button" class="btn btn-ghost btn-sm" id="fp-btn-edit">Edit</button>
                <button type="button" class="btn btn-ghost btn-sm" style="color:var(--red)" id="fp-btn-del">Delete</button>
              </div>
            </div>

            <div class="grid g-4" style="margin-bottom:12px">
              ${isDebt ? `
                <div class="kpi-card" style="padding:10px 12px"><div class="kpi-label">Total Debt</div><div class="kpi-value num">${money(proj.totalDebt)}</div><div class="kpi-meta">${proj.debtCount} account(s)</div></div>
                <div class="kpi-card" style="padding:10px 12px"><div class="kpi-label">Debt-Free Est.</div><div class="kpi-value" style="font-size:19px">${esc(proj.payoffLabel)}</div><div class="kpi-meta">${proj.months} month(s)</div></div>
                <div class="kpi-card" style="padding:10px 12px"><div class="kpi-label">Total Interest</div><div class="kpi-value num">${money(proj.totalInterest)}</div><div class="kpi-meta">Saves ${money0(proj.interestSavedVsMin)} vs min</div></div>
                <div class="kpi-card" style="padding:10px 12px"><div class="kpi-label">Avalanche vs Snowball</div><div class="kpi-value" style="font-size:13.5px">Av: ${money0(proj.avalancheInterest)}</div><div class="kpi-meta">Sn: ${money0(proj.snowballInterest)}</div></div>
              ` : isCar ? `
                <div class="kpi-card" style="padding:10px 12px"><div class="kpi-label">Out-the-Door</div><div class="kpi-value num">${money0(proj.outTheDoor)}</div><div class="kpi-meta">Tax/fees ${money0(proj.taxFees)}</div></div>
                <div class="kpi-card" style="padding:10px 12px"><div class="kpi-label">Est. Monthly Loan</div><div class="kpi-value num">${money(proj.monthlyPayment)}</div><div class="kpi-meta">${sel.loan_term_months} mo @ ${sel.apr_pct}%</div></div>
                <div class="kpi-card" style="padding:10px 12px"><div class="kpi-label">Down Payment Ready</div><div class="kpi-value" style="font-size:19px">${esc(proj.payoffLabel)}</div><div class="kpi-meta">Gap ${money0(proj.downGap)}</div></div>
                <div class="kpi-card" style="padding:10px 12px"><div class="kpi-label">Total Loan Interest</div><div class="kpi-value num">${money0(proj.totalInterest)}</div><div class="kpi-meta">Loan ${money0(proj.loanAmount)}</div></div>
              ` : isSchool ? `
                <div class="kpi-card" style="padding:10px 12px"><div class="kpi-label">Total Cost</div><div class="kpi-value num">${money0(proj.totalCost)}</div><div class="kpi-meta">Tuition &amp; expenses</div></div>
                <div class="kpi-card" style="padding:10px 12px"><div class="kpi-label">Scholarships / Aid</div><div class="kpi-value num pos">${money0(proj.freeAid)}</div><div class="kpi-meta">Non-repayable</div></div>
                <div class="kpi-card" style="padding:10px 12px"><div class="kpi-label">Net Gap</div><div class="kpi-value num ${proj.netGap > 0 ? "neg" : "pos"}">${money0(proj.netGap)}</div><div class="kpi-meta">Loans ${money0(proj.plannedLoans)}</div></div>
                <div class="kpi-card" style="padding:10px 12px"><div class="kpi-label">After-Grad Est.</div><div class="kpi-value num">${money(proj.monthlyAfterGrad)}</div><div class="kpi-meta">/mo est. repayment</div></div>
              ` : `
                <div class="kpi-card" style="padding:10px 12px"><div class="kpi-label">Current / Starting</div><div class="kpi-value num">${money(proj.startBalance)}</div><div class="kpi-meta">${proj.progressPct}% of target</div></div>
                <div class="kpi-card" style="padding:10px 12px"><div class="kpi-label">Projected Final</div><div class="kpi-value num pos">${money(proj.finalBalance)}</div><div class="kpi-meta">Interest ${money0(proj.totalInterest)}</div></div>
                <div class="kpi-card" style="padding:10px 12px"><div class="kpi-label">Target Reached</div><div class="kpi-value" style="font-size:19px">${esc(proj.payoffLabel)}</div><div class="kpi-meta">Horizon ${sel.horizon_months} mo</div></div>
                <div class="kpi-card" style="padding:10px 12px"><div class="kpi-label">${proj.estMortgagePI ? "Est. Mortgage P&I" : "Needed / Mo"}</div><div class="kpi-value num">${money(proj.estMortgagePI || proj.monthlyNeededForTarget)}</div><div class="kpi-meta">${sel.inflation_pct > 0 ? `Real: ${money0(proj.finalRealBalance)}` : `${sel.apr_pct || 0}% APY`}</div></div>
              `}
            </div>

            <div style="background:var(--surface-2);border:1px solid var(--border-subtle);border-radius:11px;padding:12px;margin-bottom:12px">
              <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;margin-bottom:6px">
                <strong style="font-size:12.5px">Projection Curve</strong>
                <label style="font-size:11.5px;display:flex;align-items:center;gap:8px">
                  What-If Extra Monthly: <strong id="fp-whatif-lbl">+${money0(whatIfExtra)}/mo</strong>
                  <input type="range" id="fp-whatif-rng" min="0" max="1500" step="25" value="${whatIfExtra}" />
                </label>
              </div>
              ${C.renderSparkSvg(proj.series, { color: sel.color_hex || tMeta.color, height: 112 })}
            </div>

            ${isDebt && proj.payoffOrder && proj.payoffOrder.length ? `<div class="muted" style="font-size:12px;margin-bottom:12px"><strong>Payoff Order (${esc(proj.strategy)}):</strong> ${esc(proj.payoffOrder.join(" → "))}</div>` : ""}

            <div style="border-top:1px solid var(--border-subtle);padding-top:12px">
              <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px">
                <strong style="font-size:13px">Plan Line Items &amp; Milestones (${items.length})</strong>
                <button type="button" class="btn btn-primary btn-sm" id="fp-btn-add-item">+ Add Item</button>
              </div>
              ${items.length ? `<div style="display:flex;flex-direction:column;gap:6px">
                ${items.map((it) => `<div style="display:flex;justify-content:space-between;align-items:center;gap:8px;padding:8px 10px;background:var(--surface-2);border:1px solid var(--border-subtle);border-radius:9px">
                  <div style="display:flex;align-items:center;gap:8px;min-width:0;flex:1">
                    <input type="checkbox" data-fpi-toggle="${it.id}" ${it.is_completed ? "checked" : ""} />
                    <div style="min-width:0">
                      <strong style="${it.is_completed ? "text-decoration:line-through;opacity:.6" : ""}">${esc(it.title)}</strong>
                      <span class="badge badge-neutral" style="margin-left:6px;font-size:10px">${esc(it.kind)}</span>
                      <div class="muted" style="font-size:11px">${money(it.amount)}${it.monthly_amount ? ` • ${money(it.monthly_amount)}/mo` : ""}${it.apr_pct ? ` • ${it.apr_pct}% APR` : ""}${it.target_date ? ` • Due ${esc(it.target_date)}` : ""}</div>
                    </div>
                  </div>
                  <button type="button" class="link-btn danger" data-fpi-del="${it.id}">×</button>
                </div>`).join("")}
              </div>` : `<div class="muted" style="font-size:12px">No items yet — add milestones, debts, tuition, scholarships, or pull live synced accounts above.</div>`}
            </div>
          </div>`;
      }

      container.innerHTML = `
        <div class="card" style="margin-bottom:14px">
          <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px">
            <div>
              <div class="card-title">🗺️ Long-Term Financial Plans <span class="badge badge-green">E2EE Synced</span></div>
              <div class="muted" style="font-size:12px">Build simple or advanced plans for getting out of debt, college financing, buying a car, emergency savings, a home, or retirement — synced with live balances &amp; Mobile PWA.</div>
            </div>
            <button type="button" class="btn btn-primary btn-sm" id="fp-btn-new">+ New Financial Plan</button>
          </div>
          <div class="grid g-4" style="margin-top:12px">
            <div class="kpi-card" style="padding:9px 12px"><div class="kpi-label">Active Plans</div><div class="kpi-value num">${plans.filter((p) => p.status === "active").length}</div></div>
            <div class="kpi-card" style="padding:9px 12px"><div class="kpi-label">Monthly Plan Need</div><div class="kpi-value num">${money0(activeMonthlyNeed)}/mo</div></div>
            <div class="kpi-card" style="padding:9px 12px"><div class="kpi-label">30d Avg Surplus</div><div class="kpi-value num ${cf.surplus30d >= 0 ? "pos" : "neg"}">${money0(cf.surplus30d)}</div><div class="kpi-meta">Bills ~${money0(cf.monthlyBillsEst)}/mo</div></div>
            <div class="kpi-card" style="padding:9px 12px"><div class="kpi-label">Cashflow Cushion</div><div class="kpi-value num ${surplusGap >= 0 ? "pos" : "neg"}">${surplusGap >= 0 ? "+" : ""}${money0(surplusGap)}/mo</div><div class="kpi-meta">${surplusGap >= 0 ? "Sustainable" : "Over-committed"}</div></div>
          </div>
          <div style="display:flex;flex-wrap:wrap;gap:6px;margin-top:12px">
            <button type="button" class="btn ${filterType === "all" ? "btn-primary" : "btn-ghost"} btn-sm" data-fp-flt="all">All (${plans.length})</button>
            ${C.PLAN_TYPES.map((t) => `<button type="button" class="btn ${filterType === t.id ? "btn-primary" : "btn-ghost"} btn-sm" data-fp-flt="${t.id}">${t.icon} ${esc(t.label)}</button>`).join("")}
          </div>
        </div>

        ${window.LL_ROADMAP && plans.length ? window.LL_ROADMAP.html(plans.map((p) => ({ plan: p, items: p.items || [], st: window.LL_ROADMAP.status(p, p.items || [], C.projectPlan(p, p.items || [], accounts), todayISO10()) })), todayISO10()) : ""}

        ${!plans.length ? `
          <div class="card">
            <div class="card-title">Start Your First Long-Term Plan</div>
            <div class="muted" style="font-size:12.5px;margin-bottom:10px">Pick a template below to create a plan in 10 seconds — switch between <strong>Basic</strong> and <strong>Advanced</strong> anytime.</div>
            <div class="grid g-3" style="gap:10px">
              ${C.PLAN_TYPES.slice(0, 6).map((t) => `<button type="button" class="card" style="text-align:left;cursor:pointer;background:var(--surface-2);border:1px solid var(--border-subtle)" data-fp-quick="${t.id}">
                <div style="font-size:20px">${t.icon}</div>
                <strong style="margin-top:4px;display:block">${esc(t.label)}</strong>
                <div class="muted" style="font-size:11.5px;margin-top:2px">${esc(t.desc)}</div>
              </button>`).join("")}
            </div>
          </div>
        ` : `
          <div style="display:grid;grid-template-columns:minmax(250px,310px) 1fr;gap:14px;align-items:start">
            <div style="display:flex;flex-direction:column;gap:8px">
              ${visible.map((p) => {
                const pr = C.projectPlan(p, p.items, accounts);
                const tM = C.PLAN_TYPE_MAP[p.plan_type] || C.PLAN_TYPES[0];
                return `<button type="button" class="card" style="text-align:left;cursor:pointer;padding:12px;border:${p.id === selectedPlanId ? `1.5px solid ${p.color_hex || tM.color}` : "1px solid var(--border-subtle)"}" data-fp-sel="${p.id}">
                  <div style="display:flex;justify-content:space-between;align-items:center;gap:6px">
                    <strong>${esc(p.icon || tM.icon)} ${esc(p.name)}</strong>
                    <span class="badge badge-neutral" style="font-size:9.5px">${esc(p.depth_mode)}</span>
                  </div>
                  <div class="muted" style="font-size:11.5px;margin-top:4px">${esc(pr.payoffLabel)} • ${money0(p.monthly_contribution)}/mo</div>
                  <div style="height:5px;border-radius:999px;background:var(--surface-2);overflow:hidden;margin-top:7px"><div style="height:100%;width:${pr.progressPct || 0}%;background:${esc(p.color_hex || tM.color)}"></div></div>
                </button>`;
              }).join("") || `<div class="card"><div class="muted">No plans in this category.</div></div>`}
            </div>
            <div>${detailHtml || `<div class="card"><div class="muted">Select a plan on the left.</div></div>`}</div>
          </div>
        `}
      `;

      // Bindings
      const newBtn = container.querySelector("#fp-btn-new");
      if (newBtn) newBtn.onclick = () => renderPlanModal(null, accounts, goals, async (pl) => {
        const res = await api("/api/financial-plans", { method: "POST", body: JSON.stringify(pl) });
        bundle = res;
        selectedPlanId = res.plan && res.plan.id ? res.plan.id : selectedPlanId;
        whatIfExtra = 0;
        toast("Financial plan created!");
        draw();
      }, openModal, closeModal);

      container.querySelectorAll("[data-fp-quick]").forEach((b) => {
        b.onclick = () => renderPlanModal({ plan_type: b.dataset.fpQuick, depth_mode: "basic", horizon_months: b.dataset.fpQuick === "retirement" ? 240 : 36, auto_sync_balances: 1, linked_account_ids: "[]" }, accounts, goals, async (pl) => {
          const res = await api("/api/financial-plans", { method: "POST", body: JSON.stringify(pl) });
          bundle = res;
          selectedPlanId = res.plan && res.plan.id;
          toast("Financial plan created!");
          draw();
        }, openModal, closeModal);
      });

      // Roadmap quick actions: finish the next step or add one without opening the plan.
      container.querySelectorAll("[data-fp-ms-done]").forEach((b) => {
        b.onclick = async (ev) => {
          ev.stopPropagation();
          const [pid, iid] = b.dataset.fpMsDone.split("|");
          const plan = ((bundle && bundle.plans) || []).find((p) => String(p.id) === pid);
          const it = plan && (plan.items || []).find((x) => String(x.id) === iid);
          if (!it) return;
          try { bundle = await api(`/api/financial-plans/${pid}/items`, { method: "POST", body: JSON.stringify({ ...it, is_completed: 1 }) }); toast("Step done ✓"); draw(); } catch (e) { toast(e.message, true); }
        };
      });
      container.querySelectorAll("[data-fp-ms-add]").forEach((b) => {
        b.onclick = (ev) => {
          ev.stopPropagation();
          const pid = b.dataset.fpMsAdd;
          openModal("Add a step", `<form id="fpms-form" class="form-grid">
            <div class="form-field full"><label>What needs to happen?</label><input name="title" placeholder="e.g. Open a savings account" required /></div>
            <div class="form-field"><label>By when (optional)</label><input type="date" name="target_date" /></div>
            <div class="modal-actions full"><button type="button" class="btn btn-ghost" onclick="document.getElementById('modal-backdrop').classList.add('hidden')">Cancel</button><button type="submit" class="btn btn-primary">Add step</button></div>
          </form>`);
          document.getElementById("fpms-form").onsubmit = async (e2) => {
            e2.preventDefault();
            const fd = Object.fromEntries(new FormData(e2.target).entries());
            try { bundle = await api(`/api/financial-plans/${pid}/items`, { method: "POST", body: JSON.stringify({ kind: "milestone", title: fd.title, target_date: fd.target_date || "" }) }); closeModal(); toast("Step added"); draw(); } catch (e) { toast(e.message, true); }
          };
        };
      });
      container.querySelectorAll("[data-fp-road]").forEach((b) => {
        b.onclick = () => { selectedPlanId = Number(b.dataset.fpRoad); whatIfExtra = 0; draw(); };
      });
      container.querySelectorAll("[data-fp-flt]").forEach((b) => {
        b.onclick = () => { filterType = b.dataset.fpFlt; draw(); };
      });
      container.querySelectorAll("[data-fp-sel]").forEach((b) => {
        b.onclick = () => { selectedPlanId = Number(b.dataset.fpSel); whatIfExtra = 0; draw(); };
      });

      const wiRng = container.querySelector("#fp-whatif-rng");
      if (wiRng) {
        wiRng.oninput = () => {
          whatIfExtra = Number(wiRng.value || 0);
          draw();
        };
      }

      if (sel) {
        const ed = container.querySelector("#fp-btn-edit");
        if (ed) ed.onclick = () => renderPlanModal({ ...sel }, accounts, goals, async (pl) => {
          bundle = await api("/api/financial-plans", { method: "POST", body: JSON.stringify(pl) });
          toast("Plan saved!");
          draw();
        }, openModal, closeModal);

        const dl = container.querySelector("#fp-btn-del");
        if (dl) dl.onclick = async () => {
          if (!confirm(`Delete plan "${sel.name}"?`)) return;
          bundle = await api(`/api/financial-plans/${sel.id}/delete`, { method: "POST", body: "{}" });
          selectedPlanId = bundle.plans.length ? bundle.plans[0].id : null;
          toast("Plan deleted.");
          draw();
        };

        const dup = container.querySelector("#fp-btn-dup");
        if (dup) dup.onclick = async () => {
          const res = await api(`/api/financial-plans/${sel.id}/duplicate`, { method: "POST", body: "{}" });
          bundle = res;
          selectedPlanId = res.plan && res.plan.id;
          toast("Plan duplicated!");
          draw();
        };

        const impD = container.querySelector("#fp-btn-imp-debts");
        if (impD) impD.onclick = async () => {
          const res = await api(`/api/financial-plans/${sel.id}/import-debts`, { method: "POST", body: "{}" });
          bundle = res;
          toast(`Imported ${res.added || 0} debt account(s)!`);
          draw();
        };

        const impS = container.querySelector("#fp-btn-imp-school");
        if (impS) impS.onclick = async () => {
          const res = await api(`/api/financial-plans/${sel.id}/import-school`, { method: "POST", body: "{}" });
          bundle = res;
          toast(`Imported ${res.added || 0} school item(s) & aid record(s)!`);
          draw();
        };

        const toG = container.querySelector("#fp-btn-to-goal");
        if (toG) toG.onclick = async () => {
          bundle = await api(`/api/financial-plans/${sel.id}/create-goal`, { method: "POST", body: "{}" });
          toast("Created linked Goal!");
          draw();
        };

        const addIt = container.querySelector("#fp-btn-add-item");
        if (addIt) addIt.onclick = () => {
          const defKind = sel.plan_type === "debt_payoff" ? "debt" : sel.plan_type === "school_financing" ? "tuition" : "milestone";
          openModal(`Add Item — ${sel.name}`, `<form id="fpi-form" class="form-grid">
            <div class="form-field"><label>Kind</label><select name="kind">${["milestone", "debt", "tuition", "scholarship", "grant", "loan", "funding", "expense", "income"].map((k) => `<option value="${k}" ${k === defKind ? "selected" : ""}>${k}</option>`).join("")}</select></div>
            <div class="form-field"><label>Title</label><input name="title" placeholder="e.g. Fall Tuition / Chase Card / Bonus" required /></div>
            <div class="form-field"><label>Amount ($)</label><input type="number" step="0.01" name="amount" placeholder="0" /></div>
            <div class="form-field"><label>Monthly Amount ($ optional)</label><input type="number" step="0.01" name="monthly_amount" placeholder="0" /></div>
            <div class="form-field"><label>APR (% optional)</label><input type="number" step="0.01" name="apr_pct" placeholder="0" /></div>
            <div class="form-field"><label>Target Date (optional)</label><input type="date" name="target_date" /></div>
            <div class="modal-actions full"><button type="button" class="btn btn-ghost" onclick="document.getElementById('modal-backdrop').classList.add('hidden')">Cancel</button><button type="submit" class="btn btn-primary">Add Item</button></div>
          </form>`);
          document.getElementById("fpi-form").onsubmit = async (ev) => {
            ev.preventDefault();
            const fd = Object.fromEntries(new FormData(ev.target).entries());
            bundle = await api(`/api/financial-plans/${sel.id}/items`, { method: "POST", body: JSON.stringify(fd) });
            closeModal();
            toast("Item added!");
            draw();
          };
        };

        container.querySelectorAll("[data-fpi-toggle]").forEach((chk) => {
          chk.onchange = async () => {
            const it = (sel.items || []).find((x) => String(x.id) === String(chk.dataset.fpiToggle));
            if (!it) return;
            bundle = await api(`/api/financial-plans/${sel.id}/items`, { method: "POST", body: JSON.stringify({ ...it, is_completed: chk.checked ? 1 : 0 }) });
            draw();
          };
        });

        container.querySelectorAll("[data-fpi-del]").forEach((b) => {
          b.onclick = async () => {
            bundle = await api(`/api/financial-plans/items/${b.dataset.fpiDel}/delete`, { method: "POST", body: "{}" });
            draw();
          };
        });
      }
    }

    container.innerHTML = `<div class="card"><div class="muted">Loading financial plans…</div></div>`;
    load().catch((err) => { container.innerHTML = `<div class="card"><div style="color:var(--red)">Failed to load Financial Plans: ${esc(err.message)}</div></div>`; });
  }

  window.FinancialPlansView = { render };
})();
