/* View renderers for LifeLedger */

window.PulseViews = (function () {
  const esc = (s) =>
    String(s ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");

  const money = (v, signed = false) => {
    const n = Number(v || 0);
    const s = Math.abs(n).toLocaleString("en-US", {
      minimumFractionDigits: 2,
      maximumFractionDigits: 2,
    });
    if (n < 0) return `-$${s}`;
    if (signed && n > 0) return `+$${s}`;
    return `$${s}`;
  };

  const pct = (v, signed = false) => {
    const n = Number(v || 0);
    const s = Math.abs(n).toFixed(1) + "%";
    if (n < 0) return `-${s}`;
    if (signed && n > 0) return `+${s}`;
    return s;
  };

  const ACC_ICON = {
    checking: "🏦",
    savings: "💰",
    deposit: "⏳",
    cash: "💵",
    roth_ira: "🌱",
    traditional_ira: "🏛",
    brokerage: "📈",
    "401k": "🎯",
    crypto: "₿",
    credit_card: "💳",
    pay_in_4: "④",
    student_loan: "🎓",
    car_loan: "🚗",
    loan: "📄",
  };

  const TIMEFRAMES = ["1W", "1M", "3M", "6M", "YTD", "1Y", "ALL"];

  let _chartPrefs = {};
  function setChartPrefs(settings) {
    _chartPrefs = settings || {};
  }

  function chartTypePills(settingKey, fallback = "bar") {
    const cur = _chartPrefs[settingKey] || fallback;
    return `<div class="chart-type-pills" role="group" aria-label="Chart type">
      ${[["bar", "Bar"], ["line", "Line"], ["area", "Area"]]
        .map(
          ([val, lbl]) =>
            `<button type="button" class="chart-type-btn ${cur === val ? "active" : ""}" data-chart-setting="${esc(settingKey)}" data-chart-val="${val}">${lbl}</button>`
        )
        .join("")}
    </div>`;
  }

  function timeframeTabs(active, cls = "") {
    return `<div class="tf-tabs">
      ${TIMEFRAMES.map(
        (tf) =>
          `<button class="tf-btn ${tf === active ? "active " + cls : ""}" data-range="${tf}">${tf}</button>`
      ).join("")}
    </div>`;
  }

  function insightsHTML(insights) {
    if (!insights || !insights.length) {
      return `<div class="muted" style="font-size:12.5px">Add accounts, transactions, or Spark logs to unlock personalized insights.</div>`;
    }
    return insights
      .map(
        (ins) => `<div class="insight-item">
          <div class="insight-dot ${esc(ins.tone)}"></div>
          <div>
            <div class="insight-title">${esc(ins.title)}</div>
            <div class="insight-body">${esc(ins.body)}</div>
          </div>
        </div>`
      )
      .join("");
  }

  /* =====================================================
   * 1. DASHBOARD / OVERVIEW (Adapts to Basic & Advanced)
   * ===================================================== */
  function renderOverview(data, state) {
    const mode = state.mode;
    const nw = data.net_worth;
    const tot = data.totals;
    const cw = data.current_week;
    const isPos = nw.delta >= 0;
    const spendPct = cw.spending_budget > 0 ? Math.min(100, (cw.spending / cw.spending_budget) * 100) : 0;
    const incPct = cw.income_goal > 0 ? Math.min(100, (cw.income / cw.income_goal) * 100) : 0;

    if (mode === "basic") {
      // BASIC MODE: Simple weekly pay, spending, safe-to-spend, upcoming Pay-in-4, quick entries
      return `
        <div class="grid g-4">
          <div class="kpi-card">
            <div class="kpi-label"><span>This Week's Pay</span><span class="badge badge-green">Inflow</span></div>
            <div class="kpi-value pos num">${money(cw.income)}</div>
            <div class="kpi-meta">${cw.income_goal > 0 ? `${incPct.toFixed(0)}% of ${money(cw.income_goal)} goal` : `Last week: ${money(cw.prev_income)}`}</div>
            <div class="progress-track mt-12"><div class="progress-fill" style="width:${incPct}%"></div></div>
          </div>

          <div class="kpi-card">
            <div class="kpi-label"><span>This Week's Spending</span><span class="badge ${cw.spending > cw.spending_budget ? "badge-red" : "badge-neutral"}">Outflow</span></div>
            <div class="kpi-value ${cw.spending > cw.spending_budget ? "neg" : ""} num">${money(cw.spending)}</div>
            <div class="kpi-meta">Target: ${money(cw.spending_budget)} / week • Last: ${money(cw.prev_spending)}</div>
            <div class="progress-track mt-12"><div class="progress-fill ${spendPct > 100 ? "danger" : spendPct > 80 ? "warn" : ""}" style="width:${Math.min(100, spendPct)}%"></div></div>
          </div>

          <div class="kpi-card">
            <div class="kpi-label"><span>Safe to Spend</span><span class="badge badge-blue">Weekly</span></div>
            <div class="kpi-value num">${money(cw.safe_to_spend)}</div>
            <div class="kpi-meta">Net this week: <span class="${cw.net >= 0 ? "pos" : "neg"}">${money(cw.net, true)}</span></div>
          </div>

          <div class="kpi-card">
            <div class="kpi-label"><span>Net Worth</span><span class="badge ${isPos ? "badge-green" : "badge-red"}">${pct(nw.delta_pct, true)}</span></div>
            <div class="kpi-value num">${money(nw.current)}</div>
            <div class="kpi-meta">Cash: ${money(tot.cash)} • Debt: ${money(tot.debt)}</div>
          </div>
        </div>

        <div class="grid g-main-side mt-16">
          <div>
            <div class="card-hero">
              <div class="rh-eyebrow">Net Worth • Basic Weekly View</div>
              <div class="rh-value" id="hero-value">${money(nw.current)}</div>
              <div class="rh-delta" id="hero-delta">
                <span class="${isPos ? "pos" : "neg"}">${money(nw.delta, true)} (${pct(nw.delta_pct, true)})</span>
                <span class="rh-delta-label">${esc(data.range)} • Hover chart to scrub</span>
              </div>
              <div class="chart-box">
                <canvas id="hero-nw-chart"></canvas>
              </div>
              ${timeframeTabs(data.range, isPos ? "" : "neg-active")}
            </div>

            <div class="card mt-16">
              <div class="card-header">
                <div>
                  <div class="card-title">Weekly Pay vs. Spending</div>
                  <div class="card-subtitle">Last 8 weeks at a glance</div>
                </div>
                <div style="display:flex;gap:12px;font-size:12px">
                  <span style="color:var(--green)">● Pay</span>
                  <span style="color:var(--red)">● Spending</span>
                </div>
              </div>
              <div class="chart-box">
                <canvas id="weekly-bars-chart"></canvas>
                <div class="chart-tooltip" id="weekly-bars-tip"></div>
              </div>
            </div>

            <div class="card mt-16">
              <div class="card-header">
                <div>
                  <div class="card-title">Weekly Spending Categories</div>
                  <div class="card-subtitle">Compare spending against your weekly budgets</div>
                </div>
                <button class="link-btn" data-nav="settings">Edit budgets</button>
              </div>
              ${
                cw.categories.length
                  ? cw.categories
                      .map((c) => {
                        const over = c.limit > 0 && c.spent > c.limit;
                        const w = c.limit > 0 ? Math.min(100, (c.spent / c.limit) * 100) : 45;
                        return `<div style="margin-bottom:12px">
                          <div style="display:flex;justify-content:space-between;font-size:13px;margin-bottom:5px">
                            <strong>${esc(c.category)}</strong>
                            <span class="num ${over ? "neg" : ""}">${money(c.spent)}${c.limit > 0 ? ` <span class="muted">/ ${money(c.limit)}</span>` : ""}</span>
                          </div>
                          <div class="progress-track"><div class="progress-fill ${over ? "danger" : c.limit > 0 && c.spent / c.limit > 0.8 ? "warn" : ""}" style="width:${w}%"></div></div>
                        </div>`;
                      })
                      .join("")
                  : `<div class="empty-state"><p>No spending logged this week yet.</p><button class="btn btn-primary btn-sm" data-action="add-tx">+ Add Transaction</button></div>`
              }
            </div>
          </div>

          <div class="grid" style="align-content:start">
            <div class="card">
              <div class="card-header">
                <div class="card-title">Quick Actions</div>
                <span class="badge badge-neutral">Manual</span>
              </div>
              <div class="grid g-2">
                <button class="btn btn-ghost btn-sm" data-action="add-tx">＋ Expense / Income</button>
                <button class="btn btn-ghost btn-sm" data-action="add-spark">⚡ Log Spark Week</button>
                <button class="btn btn-ghost btn-sm" data-action="add-paystub">◫ Add Paystub</button>
                <button class="btn btn-ghost btn-sm" data-action="switch-advanced">⇄ Advanced View</button>
              </div>
            </div>

            <div class="card">
              <div class="card-header">
                <div class="card-title">Upcoming Bills &amp; Pay in 4</div>
                <button class="link-btn" data-nav="accounts">All debts</button>
              </div>
              ${
                data.upcoming_bills.length
                  ? data.upcoming_bills
                      .map(
                        (b) => `<div class="list-row">
                          <div class="list-left">
                            <div class="avatar">${ACC_ICON[b.type] || "📄"}</div>
                            <div>
                              <div class="list-title">${esc(b.name)}</div>
                              <div class="list-sub">${b.due_date ? `Due ${esc(b.due_date)}` : "Scheduled"} ${b.progress ? `• ${esc(b.progress)} paid` : ""}</div>
                            </div>
                          </div>
                          <div class="list-right">
                            <div class="num" style="font-weight:700">${money(b.amount)}</div>
                            ${b.type === "pay_in_4" ? `<button class="link-btn" data-pay-installment="${b.id}">Mark paid</button>` : `<div class="list-sub">${money(b.remaining_balance)} left</div>`}
                          </div>
                        </div>`
                      )
                      .join("")
                  : `<div class="muted" style="font-size:12.5px">No upcoming bills or Pay-in-4s.</div>`
              }
            </div>

            <div class="card">
              <div class="card-header">
                <div class="card-title">Personalized Insights</div>
                <span class="badge badge-green">Live</span>
              </div>
              ${insightsHTML(data.insights)}
            </div>

            <div class="card">
              <div class="card-header">
                <div class="card-title">Quick Tax &amp; IRA Pulse</div>
              </div>
              <div class="list-row">
                <div class="list-left"><div><div class="list-title">Est. Federal Tax Balance</div><div class="list-sub">After W-2 withholding</div></div></div>
                <div class="list-right num ${data.tax_snapshot.federal_balance_owed > 0 ? "neg" : "pos"}" style="font-weight:700">
                  ${data.tax_snapshot.federal_balance_owed > 0 ? `Owe ${money(data.tax_snapshot.federal_balance_owed)}` : `Refund ${money(Math.abs(data.tax_snapshot.federal_balance_owed))}`}
                </div>
              </div>
              <div class="list-row">
                <div class="list-left"><div><div class="list-title">Spark Tax Set-Aside</div><div class="list-sub">Recommended per net profit</div></div></div>
                <div class="list-right num" style="font-weight:700">${data.tax_snapshot.recommended_spark_set_aside_pct}%</div>
              </div>
              <div style="margin-top:10px">
                <div style="display:flex;justify-content:space-between;font-size:12px;margin-bottom:5px">
                  <span>IRA Contribution (${new Date().getFullYear()})</span>
                  <strong class="num">${money(data.ira_summary.contributed)} / ${money(data.ira_summary.limit)}</strong>
                </div>
                <div class="progress-track"><div class="progress-fill purple" style="width:${data.ira_summary.progress_pct}%"></div></div>
              </div>
            </div>
          </div>
        </div>
      `;
    }

    // ADVANCED MODE: Full portfolio wealth view + account matrix + recent ledger
    return `
      <div class="grid g-main-side">
        <div class="card-hero">
          <div class="rh-eyebrow">Total Net Worth • Advanced Portfolio View</div>
          <div class="rh-value" id="hero-value">${money(nw.current)}</div>
          <div class="rh-delta" id="hero-delta">
            <span class="${isPos ? "pos" : "neg"}">${money(nw.delta, true)} (${pct(nw.delta_pct, true)})</span>
            <span class="rh-delta-label">${esc(data.range)} • Assets ${money(tot.assets)} − Debt ${money(tot.debt)}</span>
          </div>
          <div class="chart-box">
            <canvas id="hero-nw-chart"></canvas>
          </div>
          ${timeframeTabs(data.range, isPos ? "" : "neg-active")}
        </div>

        <div class="card" style="display:flex;flex-direction:column;justify-content:space-between">
          <div>
            <div class="card-header">
              <div class="card-title">Balance Sheet Summary</div>
              <button class="link-btn" data-nav="accounts">Manage →</button>
            </div>
            <div class="list-row"><span class="secondary">Checking &amp; Savings</span><strong class="num pos">${money(tot.cash - tot.pending_deposits)}</strong></div>
            <div class="list-row"><span class="secondary">Pending Deposits</span><strong class="num">${money(tot.pending_deposits)}</strong></div>
            <div class="list-row"><span class="secondary">IRAs &amp; Stock Accounts</span><strong class="num pos">${money(tot.investments)}</strong></div>
            <div class="list-row"><span class="secondary">Credit Cards (${tot.credit_utilization}% util.)</span><strong class="num neg">-${money(tot.credit_cards)}</strong></div>
            <div class="list-row"><span class="secondary">Pay in 4s (BNPL)</span><strong class="num neg">-${money(tot.pay_in_4)}</strong></div>
            <div class="list-row"><span class="secondary">Student Loans</span><strong class="num neg">-${money(tot.student_loans)}</strong></div>
            <div class="list-row"><span class="secondary">Car &amp; Other Loans</span><strong class="num neg">-${money(tot.car_loans + tot.other_loans)}</strong></div>
          </div>
          <div class="mt-16" style="display:flex;gap:8px">
            <button class="btn btn-primary btn-sm" style="flex:1" data-nav="transactions">⇄ Ledger &amp; Import</button>
            <button class="btn btn-ghost btn-sm" style="flex:1" data-nav="metrics">∿ Deep Metrics</button>
          </div>
        </div>
      </div>

      <div class="grid g-4 mt-16">
        <div class="kpi-card">
          <div class="kpi-label"><span>Spark YTD Gross</span><span class="badge badge-amber">1099</span></div>
          <div class="kpi-value num">${money(data.spark_summary.gross_pay)}</div>
          <div class="kpi-meta">${data.spark_summary.mileage.toFixed(0)} mi • $${data.spark_summary.avg_hourly.toFixed(2)}/hr avg</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label"><span>${esc(data.settings.employer_name || "Job")} YTD Gross</span><span class="badge badge-blue">W-2</span></div>
          <div class="kpi-value num">${money(data.paystub_summary.ytd_gross)}</div>
          <div class="kpi-meta">Net: ${money(data.paystub_summary.ytd_net)} • Proj: ${money(data.paystub_summary.projected_annual_gross)}/yr</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label"><span>Portfolio Return</span><span class="badge ${data.investments_summary.unrealized_gain >= 0 ? "badge-green" : "badge-red"}">${pct(data.investments_summary.unrealized_gain_pct, true)}</span></div>
          <div class="kpi-value num ${data.investments_summary.unrealized_gain >= 0 ? "pos" : "neg"}">${money(data.investments_summary.unrealized_gain, true)}</div>
          <div class="kpi-meta">Holdings value: ${money(data.investments_summary.invested_market_value)}</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label"><span>Total Est. Tax Rate</span><span class="badge badge-purple">2026</span></div>
          <div class="kpi-value num">${data.tax_snapshot.effective_tax_rate_pct}%</div>
          <div class="kpi-meta">${data.tax_snapshot.net_balance_owed > 0 ? `Est. owe ${money(data.tax_snapshot.net_balance_owed)}` : `Est. refund ${money(Math.abs(data.tax_snapshot.net_balance_owed))}`}</div>
        </div>
      </div>

      <div class="grid g-main-side mt-16">
        <div class="card">
          <div class="card-header">
            <div>
              <div class="card-title">Recent Individual Transactions</div>
              <div class="card-subtitle">Latest activity across all accounts</div>
            </div>
            <button class="link-btn" data-nav="transactions">View all / Import CSV →</button>
          </div>
          <div class="table-wrap">
            <table>
              <thead>
                <tr><th>Date</th><th>Description</th><th>Account</th><th>Category</th><th>Source</th><th class="right">Amount</th></tr>
              </thead>
              <tbody>
                ${
                  data.recent_transactions.length
                    ? data.recent_transactions
                        .map((t) => {
                          const isIn = ["income", "deposit", "refund"].includes(t.type);
                          return `<tr>
                            <td class="muted num">${esc(t.date)}</td>
                            <td><strong>${esc(t.description)}</strong></td>
                            <td class="secondary">${esc(t.account_name || "—")}</td>
                            <td><span class="badge badge-neutral">${esc(t.category)}</span></td>
                            <td><span class="badge ${t.source.includes("import") ? "badge-blue" : "badge-neutral"}">${esc(t.source)}</span></td>
                            <td class="right num ${isIn ? "pos" : ""}" style="font-weight:700">${isIn ? "+" : "-"}${money(t.amount)}</td>
                          </tr>`;
                        })
                        .join("")
                    : `<tr><td colspan="6" class="empty-state">No transactions yet. Add one manually or import a CSV/OFX file!</td></tr>`
                }
              </tbody>
            </table>
          </div>
        </div>

        <div class="card">
          <div class="card-header"><div class="card-title">Personalized Insights</div></div>
          ${insightsHTML(data.insights)}
        </div>
      </div>
    `;
  }

  /* =====================================================
   * 2. TRANSACTIONS & CSV/OFX/JSON IMPORTER (Advanced)
   * ===================================================== */
  function renderTransactions(txData, accounts, categories, state) {
    const f = state.txFilters;
    return `
      <div class="card mb-16">
        <div class="card-header" style="margin-bottom:0">
          <div class="subtabs">
            <button class="subtab-btn ${state.txTab === "ledger" ? "active" : ""}" data-tx-tab="ledger">Ledger (${txData.count})</button>
            <button class="subtab-btn ${state.txTab === "import" ? "active" : ""}" data-tx-tab="import">⇪ Import File (CSV / OFX / JSON)</button>
          </div>
          <div style="display:flex;gap:8px;flex-wrap:wrap">
            <a class="btn btn-ghost btn-sm" href="/api/export/transactions.csv">⇩ Export CSV</a>
            <button type="button" class="btn btn-ghost btn-sm" data-goto-import="imp-sec-finance">⇪ Import</button>
            <button type="button" class="btn btn-ghost btn-sm" data-action="transfer-funds" style="border-color:var(--blue);color:var(--blue)">⇄ Transfer</button>
            <button class="btn btn-primary btn-sm" data-action="add-tx">+ Add Transaction</button>
          </div>
        </div>
      </div>

      ${
        state.txTab === "import"
          ? renderImportPanel(accounts, state.importPreview, categories, state)
          : `
      <div class="grid g-3 mb-16">
        <div class="kpi-card">
          <div class="kpi-label">Filtered Inflow</div>
          <div class="kpi-value pos num">${money(txData.inflow)}</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">Filtered Outflow</div>
          <div class="kpi-value neg num">${money(txData.outflow)}</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">Net Cash Flow</div>
          <div class="kpi-value num ${txData.net >= 0 ? "pos" : "neg"}">${money(txData.net, true)}</div>
          ${txData.transfer_count ? `<div class="muted" style="font-size:10.5px;margin-top:2px">${txData.transfer_count} linked transfer row(s) excluded</div>` : ""}
        </div>
      </div>

      <div class="card">
        <div class="filter-bar">
          <input type="text" id="tx-search" placeholder="Search merchant, notes, category..." value="${esc(f.search)}" style="min-width:220px;flex:1" />
          <select id="tx-account">
            <option value="">All accounts</option>
            ${accounts.map((a) => `<option value="${a.id}" ${String(f.account_id) === String(a.id) ? "selected" : ""}>${esc(a.name)}</option>`).join("")}
          </select>
          <select id="tx-category">
            <option value="">All categories</option>
            ${categories.map((c) => `<option value="${esc(c)}" ${f.category === c ? "selected" : ""}>${esc(c)}</option>`).join("")}
          </select>
          <select id="tx-type">
            <option value="">All types</option>
            ${["income", "expense", "payment", "transfer", "investment", "deposit", "refund"].map((t) => `<option value="${t}" ${f.type === t ? "selected" : ""}>${t}</option>`).join("")}
          </select>
          <select id="tx-status" title="Filter by pending, posted, or matched transfers">
            <option value="">All statuses</option>
            ${[["pending", "Pending Only"], ["posted", "Posted Only"], ["transfers", "Linked Transfers"], ["non_transfers", "Hide Transfers"]].map(([v, l]) => `<option value="${v}" ${f.status === v ? "selected" : ""}>${l}</option>`).join("")}
          </select>
          <input type="date" id="tx-from" value="${esc(f.date_from)}" title="From date" />
          <input type="date" id="tx-to" value="${esc(f.date_to)}" title="To date" />
          <button class="btn btn-ghost btn-sm" id="btn-tx-match-transfers" title="Auto-match internal transfers &amp; credit card payments across accounts">⇄ Match Transfers</button>
          <button class="btn btn-ghost btn-sm" id="tx-filter-clear">Reset</button>
        </div>

        <div class="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Date</th>
                <th>Description / Merchant</th>
                <th>Account</th>
                <th>Category</th>
                <th>Type</th>
                <th>Source</th>
                <th class="right">Amount</th>
                <th class="right">Actions</th>
              </tr>
            </thead>
            <tbody>
              ${
                txData.transactions.length
                  ? txData.transactions
                      .map((t) => {
                        const isIn = ["income", "deposit", "refund"].includes(t.type);
                        return `<tr>
                          <td class="muted num">${esc(t.date)}</td>
                          <td>
                            <strong>${esc(t.description)}</strong>
                            ${t.status === "pending" ? `<span class="badge badge-amber" style="margin-left:5px;font-size:9.5px">Pending</span>` : ""}
                            ${t.is_transfer ? `<span class="badge badge-purple" style="margin-left:5px;font-size:9.5px" title="${esc(t.linked_account_name ? `Linked to ${t.linked_account_name} (${t.linked_date || ""})` : "Matched internal transfer / CC payment — excluded from income & spending totals")}">⇄ Transfer</span>` : ""}
                            ${t.manual_override ? `<span class="badge badge-amber" style="margin-left:5px;font-size:9.5px" title="Manually edited — protected from automatic bank sync overwrites">🔒 Protected</span>` : ""}
                            ${t.is_tax_deductible ? `<span class="badge badge-amber" style="margin-left:5px">Tax Ded.</span>` : ""}
                            ${t.notes ? `<div class="list-sub">${esc(t.notes)}</div>` : ""}
                          </td>
                          <td class="secondary">${esc(t.account_name || "—")}</td>
                          <td><span class="badge badge-neutral">${esc(t.category)}</span></td>
                          <td class="muted">${esc(t.type)}</td>
                          <td><span class="badge ${t.source === "teller" ? "badge-green" : t.source.includes("import") ? "badge-blue" : t.source === "spark" ? "badge-amber" : t.source === "paystub" ? "badge-purple" : "badge-neutral"}">${esc(t.source)}</span></td>
                          <td class="right num ${isIn ? "pos" : ""}" style="font-weight:700;${t.is_transfer ? "opacity:.68" : ""}">${isIn ? "+" : "-"}${money(t.amount)}</td>
          <td class="right" style="white-space:nowrap">
            <button type="button" class="icon-pick-btn" data-pick-icon="transactions:${t.id}" data-cur-icon="${esc(t.icon || "")}" title="Change icon" style="margin-right:4px">${formatIcon(t.icon, "⇄")}</button>
            ${t.is_transfer
              ? `<button class="link-btn" data-unlink-tx="${t.id}" title="Unlink transfer so both transactions count normally">Unlink</button><span class="muted"> · </span>`
              : `<button class="link-btn" data-link-tx="${t.id}" title="Link as transfer / credit card payment">Link</button><span class="muted"> · </span>`}
            <button class="link-btn" data-edit-tx="${t.id}">Edit</button>
                            <span class="muted"> · </span>
                            <button class="link-btn danger" data-del-tx="${t.id}">Del</button>
                          </td>
                        </tr>`;
                      })
                      .join("")
                  : `<tr><td colspan="8" class="empty-state">No matching transactions. Try adjusting filters, adding one, or importing a bank CSV.</td></tr>`
              }
            </tbody>
          </table>
        </div>
      </div>
      `
      }
    `;
  }

  function renderImportPanel(accounts, preview, categories = [], state = {}) {
    const impMode = state.importUiMode || "basic";
    const isAdv = impMode === "advanced";
    const opts = (preview && preview.options) || state.importOpts || {};
    const newCnt = preview ? (preview.rows || []).filter((r) => r.include !== false).length : 0;
    const dupCnt = preview ? Number(preview.duplicate_count || 0) : 0;
    const cleanCnt = preview ? Number(preview.cleaned_count || 0) : 0;
    const preamble = (preview && preview.preamble_lines) || [];

    return `
      <div class="card">
        <div class="card-header" style="flex-wrap:wrap;gap:10px">
          <div>
            <div class="card-title">Import Bank, Credit Card, or Credit Union Statements</div>
            <div class="card-subtitle">CSV, TSV, OFX, QFX &amp; JSON • Auto-detects BHFCU preamble rows, cleans merchant names &amp; keeps raw descriptions</div>
          </div>
          <div class="subtabs">
            <button type="button" class="subtab-btn ${!isAdv ? "active" : ""}" data-imp-mode="basic">Basic</button>
            <button type="button" class="subtab-btn ${isAdv ? "active" : ""}" data-imp-mode="advanced">Advanced Tools</button>
          </div>
        </div>

        <div class="dropzone" id="import-dropzone">
          <div style="font-size:28px;margin-bottom:8px">⇪</div>
          <div style="font-weight:700;font-size:15px">Drop a CSV / OFX / QFX / JSON file here</div>
          <div class="muted" style="font-size:12.5px;margin-top:4px">or click to browse files exported from BHFCU, Discover, Chase, Robinhood, PayPal, or any bank</div>
          <input type="file" id="import-file-input" accept=".csv,.tsv,.ofx,.qfx,.json,.txt" class="hidden" />
        </div>

        ${isAdv && !preview ? `
          <div class="card mt-16" style="background:var(--surface-2);padding:14px">
            <div style="font-size:12.5px;font-weight:700;margin-bottom:6px">Or Paste Raw CSV Text</div>
            <textarea id="import-paste-text" rows="5" style="width:100%;font-family:var(--mono);font-size:11.5px;margin-bottom:8px" placeholder="Paste statement lines directly from your bank portal (including metadata rows)..."></textarea>
            <div style="display:flex;justify-content:flex-end">
              <button type="button" class="btn btn-ghost btn-sm" id="import-paste-btn">Preview Pasted CSV</button>
            </div>
          </div>
        ` : ""}

        ${
          preview
            ? `
          <div class="mt-20">
            <div class="alert-banner mb-16" style="flex-wrap:wrap;gap:10px">
              <div>
                <strong>Loaded:</strong> ${esc(preview.filename)} (${esc(preview.format.toUpperCase())})
                — <strong>${preview.total_rows}</strong> parsed
                • <span class="pos"><strong>${preview.new_count ?? newCnt}</strong> new</span>
                ${dupCnt ? ` • <span style="color:#f5b942"><strong>${dupCnt}</strong> duplicate${dupCnt === 1 ? "" : "s"}</span>` : ""}
                ${preview.filtered_out ? ` • <span class="muted">${preview.filtered_out} filtered out</span>` : ""}
                ${cleanCnt ? ` • <span class="badge badge-blue" style="font-size:10px">${cleanCnt} cleaned</span>` : ""}
                ${preview.header_row && preview.header_row > 1 ? ` • <span class="badge badge-green" style="font-size:10px">Header Row #${preview.header_row} (${preamble.length} preamble skipped)</span>` : ""}
              </div>
              <button class="btn btn-ghost btn-sm" id="import-clear-preview">Clear</button>
            </div>

            ${preamble.length ? `
              <details class="mb-16" style="font-size:11.5px">
                <summary class="link-btn" style="cursor:pointer">Skipped ${preview.preamble_count || preamble.length} metadata row(s) above header (Row #${preview.header_row})</summary>
                <pre style="background:var(--surface-2);border:1px solid var(--border);border-radius:8px;padding:8px 10px;margin-top:6px;white-space:pre-wrap;color:var(--text-muted);font-family:var(--mono);font-size:11px">${esc(preamble.join("\n"))}</pre>
              </details>
            ` : ""}

            <div class="grid g-4 mb-16" style="align-items:end">
              <div class="form-field">
                <label>
                  Assign to Account
                  ${
                    preview.suggested_account && preview.suggested_account.account_id
                      ? `<span class="badge badge-green" style="margin-left:5px" title="${esc(preview.suggested_account.reason)}">Auto-matched</span>`
                      : `<span class="badge badge-amber" style="margin-left:5px">Pick account</span>`
                  }
                </label>
                <select id="import-account-id" style="${preview.suggested_account && preview.suggested_account.account_id ? "border-color:var(--green)" : "border-color:var(--amber)"}">
                  <option value="">— Select an account —</option>
                  ${accounts
                    .map(
                      (a) => `<option value="${a.id}" ${String((state.importAccountId !== undefined && state.importAccountId !== "" ? state.importAccountId : (preview.suggested_account && preview.suggested_account.account_id)) || "") === String(a.id) ? "selected" : ""}>${esc(a.name)}${a.mask ? ` ••${esc(a.mask)}` : ""} (${esc(a.type_label)})</option>`
                    )
                    .join("")}
                </select>
                ${
                  preview.suggested_account && preview.suggested_account.reason
                    ? `<div class="muted" style="font-size:11px">Matched via ${esc(preview.suggested_account.reason)}</div>`
                    : `<div class="muted" style="font-size:11px">Add last 4 digits (<code>mask</code>) in Accounts for auto-matching</div>`
                }
              </div>
              <div class="form-field" style="gap:6px">
                <label class="checkbox-row"><input type="checkbox" id="import-clean-names" ${opts.clean_names !== false ? "checked" : ""} /> Clean merchant names</label>
                <label class="checkbox-row"><input type="checkbox" id="import-skip-dups" checked /> Skip duplicates</label>
              </div>
              <div class="form-field" style="gap:6px">
                <label class="checkbox-row"><input type="checkbox" id="import-invert-sign" ${preview.invert ? "checked" : ""} /> Flip +/- signs</label>
                ${isAdv ? `<label class="checkbox-row"><input type="checkbox" id="import-update-balance" /> Also update account balance</label>` : `<span class="muted" style="font-size:11px">Raw descriptions kept in DB</span>`}
              </div>
              <div class="form-field" style="align-items:flex-end">
                <button class="btn btn-primary" id="import-commit-btn">Import ${newCnt} Selected</button>
              </div>
            </div>

            ${
              isAdv
                ? `
              <div class="card mb-16" style="background:var(--surface-2);padding:14px">
                <div style="font-size:12px;font-weight:700;margin-bottom:10px">Advanced Parser, Cleaner &amp; Filter Options</div>
                <div class="grid g-4 mb-12">
                  <div class="form-field">
                    <label>Header Row # (1-based)</label>
                    <input type="number" min="1" max="50" id="imp-opt-header-row" value="${esc(opts.header_row || preview.header_row || 1)}" />
                  </div>
                  <div class="form-field">
                    <label>Delimiter</label>
                    <select id="imp-opt-delim">
                      ${[["auto", "Auto-detect"], [",", "Comma (,)"], ["\\t", "Tab"], [";", "Semicolon (;)"], ["|", "Pipe (|)"]]
                        .map(([v, l]) => `<option value="${v}" ${(opts.delimiter || "auto") === v ? "selected" : ""}>${l}</option>`)
                        .join("")}
                    </select>
                  </div>
                  <div class="form-field">
                    <label>Date From</label>
                    <input type="date" id="imp-opt-date-from" value="${esc(opts.date_from || "")}" />
                  </div>
                  <div class="form-field">
                    <label>Date To</label>
                    <input type="date" id="imp-opt-date-to" value="${esc(opts.date_to || "")}" />
                  </div>
                  <div class="form-field">
                    <label>Skip Rows Containing</label>
                    <input id="imp-opt-skip" value="${esc(opts.skip_patterns || "")}" placeholder="pending, dividend" />
                  </div>
                  <div class="form-field">
                    <label>Custom Strip Regex</label>
                    <input id="imp-opt-regex" value="${esc(opts.custom_strip_regex || "")}" placeholder="e.g. \\bBHFCU\\b" />
                  </div>
                  <div class="form-field">
                    <label>Default Category</label>
                    <select id="imp-opt-defcat">
                      <option value="">Auto (Other)</option>
                      ${categories.map((c) => `<option value="${esc(c)}" ${opts.default_category === c ? "selected" : ""}>${esc(c)}</option>`).join("")}
                    </select>
                  </div>
                  <div class="form-field" style="justify-content:flex-end;gap:6px">
                    <label class="checkbox-row"><input type="checkbox" id="imp-opt-titlecase" ${opts.title_case !== false ? "checked" : ""} /> Title-case names</label>
                    <button type="button" class="btn btn-primary btn-sm" id="imp-opt-apply-btn">↻ Re-Preview</button>
                  </div>
                </div>

                ${
                  preview.headers && preview.headers.length
                    ? `<div style="border-top:1px solid var(--border-subtle);padding-top:10px">
                        <div style="font-size:11.5px;font-weight:700;margin-bottom:8px">Column Mapping (Auto-detected — adjust if needed)</div>
                        <div class="grid g-4">
                          ${["date", "description", "memo", "amount", "debit", "credit", "category", "status"]
                            .map(
                              (field) => `<div class="form-field">
                                <label>${field.toUpperCase()}</label>
                                <select class="import-map-select" data-map-field="${field}">
                                  <option value="">— none —</option>
                                  ${preview.headers.map((h) => `<option value="${esc(h)}" ${preview.mapping[field] === h ? "selected" : ""}>${esc(h)}</option>`).join("")}
                                </select>
                              </div>`
                            )
                            .join("")}
                        </div>
                      </div>`
                    : ""
                }
              </div>
              `
                : `<div class="muted mb-16" style="font-size:11.5px">Importing adds rows to the ledger without altering your current account balance. Switch to <strong>Advanced Tools</strong> for header row override, date filters, regex cleaner, column mapping &amp; inline editing.</div>`
            }

            <div class="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th style="width:32px"><input type="checkbox" id="imp-toggle-all" checked title="Select/deselect all visible rows" /></th>
                    <th>Date</th>
                    <th>Merchant (Cleaned) &amp; Raw Description</th>
                    <th>Category</th>
                    <th>Type</th>
                    <th class="right">Amount</th>
                    <th>Status</th>
                  </tr>
                </thead>
                <tbody>
                  ${preview.rows
                    .slice(0, 100)
                    .map((r, idx) => {
                      const isIn = r.type === "income" || r.type === "deposit" || r.type === "refund";
                      const diff = r.raw_description && r.merchant && r.raw_description !== r.merchant;
                      return `<tr style="${r.include === false ? "opacity:0.48" : ""}">
                        <td><input type="checkbox" class="imp-row-cb" data-row-idx="${idx}" ${r.include !== false ? "checked" : ""} /></td>
                        <td class="muted num" style="white-space:nowrap">${esc(r.date)}</td>
                        <td>
                          ${isAdv
                            ? `<input class="imp-merch-inp" data-row-idx="${idx}" value="${esc(r.merchant)}" style="width:100%;padding:4px 6px;font-size:12.5px;font-weight:600" />`
                            : `<strong>${esc(r.merchant)}</strong>`}
                          ${diff ? `<div class="muted" style="font-size:10.5px;margin-top:2px;font-family:var(--mono)">Raw: ${esc(r.raw_description)}</div>` : ""}
                        </td>
                        <td>
                          ${isAdv
                            ? `<select class="imp-cat-sel" data-row-idx="${idx}" style="padding:4px 6px;font-size:11.5px">${categories.map((c) => `<option ${r.category === c ? "selected" : ""}>${esc(c)}</option>`).join("")}${!categories.includes(r.category) ? `<option selected>${esc(r.category)}</option>` : ""}</select>`
                            : `<span class="badge badge-neutral">${esc(r.category)}</span>`}
                        </td>
                        <td class="muted">${esc(r.type)}</td>
                        <td class="right num ${isIn ? "pos" : ""}" style="font-weight:700;white-space:nowrap">${isIn ? "+" : "-"}${money(r.amount)}</td>
                        <td>${r.is_duplicate ? `<span class="badge badge-amber" style="font-size:10px">Dup</span>` : `<span class="badge badge-green" style="font-size:10px">New</span>`}</td>
                      </tr>`;
                    })
                    .join("")}
                </tbody>
              </table>
              ${preview.rows.length > 100 ? `<div class="muted mt-12" style="font-size:12px">Showing first 100 of ${preview.rows.length} rows. All selected rows will be imported.</div>` : ""}
            </div>
          </div>
          `
            : `
          <div class="mt-20 muted" style="font-size:12.5px">
            <strong>Tip:</strong> Want personalized auto-categorization during imports? Add keyword rules under <strong>Settings → Categories</strong> or <strong>Rules &amp; Backups</strong>.
          </div>`
        }
      </div>
    `;
  }

  /* =====================================================
   * 3. METRICS & TRENDS (Robinhood Multi-Chart Analytics)
   * ===================================================== */
  function renderMetrics(m) {
    const k = m.kpis;
    const nw = m.net_worth_series;
    const nwStart = nw.length ? nw[0].value : 0;
    const nwEnd = nw.length ? nw[nw.length - 1].value : 0;
    const nwDelta = nwEnd - nwStart;
    const nwPct = Math.abs(nwStart) > 0.01 ? (nwDelta / Math.abs(nwStart)) * 100 : 0;
    const isPos = nwDelta >= 0;

    return `
      <div class="card-hero">
        <div class="rh-eyebrow">Metrics &amp; Trends • Net Worth Trajectory</div>
        <div class="rh-value" id="metrics-hero-val">${money(nwEnd)}</div>
        <div class="rh-delta" id="metrics-hero-delta">
          <span class="${isPos ? "pos" : "neg"}">${money(nwDelta, true)} (${pct(nwPct, true)})</span>
          <span class="rh-delta-label">${esc(m.range)} • ${esc(m.granularity)} buckets</span>
        </div>
        <div class="chart-box">
          <canvas id="metrics-nw-chart"></canvas>
        </div>
        ${timeframeTabs(m.range, isPos ? "" : "neg-active")}
      </div>

      <div class="grid g-4 mt-16">
        <div class="kpi-card">
          <div class="kpi-label">Savings Rate</div>
          <div class="kpi-value ${k.savings_rate_pct >= 15 ? "pos" : k.savings_rate_pct < 0 ? "neg" : ""} num">${k.savings_rate_pct}%</div>
          <div class="kpi-meta">Net flow: ${money(k.net_cash_flow, true)}</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">Avg Monthly Income</div>
          <div class="kpi-value pos num">${money(k.avg_monthly_income)}</div>
          <div class="kpi-meta">Total in period: ${money(k.total_income)}</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">Avg Monthly Spending</div>
          <div class="kpi-value num">${money(k.avg_monthly_spend)}</div>
          <div class="kpi-meta">${money(k.avg_daily_spend)} / day burn rate</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">Cash Runway &amp; Debt</div>
          <div class="kpi-value num">${k.cash_runway_months} mo</div>
          <div class="kpi-meta">Debt / Assets: ${k.debt_to_asset_pct}%</div>
        </div>
      </div>

      <div class="grid g-2 mt-16">
        <div class="card">
          <div class="card-header">
            <div>
              <div class="card-title">Earnings vs. Spending Trend</div>
              <div class="card-subtitle">Grouped ${esc(m.granularity)} comparison</div>
            </div>
            <div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap">
              <div style="font-size:12px;display:flex;gap:10px">
                <span style="color:var(--green)">● Income</span>
                <span style="color:var(--red)">● Spending</span>
              </div>
              ${chartTypePills("chart_type_cashflow", "bar")}
            </div>
          </div>
          <div class="chart-box">
            <canvas id="metrics-cashflow-bars"></canvas>
            <div class="chart-tooltip" id="metrics-bars-tip"></div>
          </div>
        </div>

        <div class="card">
          <div class="card-header">
            <div>
              <div class="card-title">Cumulative Cash Flow Curve</div>
              <div class="card-subtitle">Running net surplus / deficit over ${esc(m.range)}</div>
            </div>
          </div>
          <div class="chart-box">
            <canvas id="metrics-cum-line"></canvas>
          </div>
        </div>
      </div>

      <div class="grid g-2 mt-16">
        <div class="card">
          <div class="card-header">
            <div class="card-title">Spending Breakdown by Category</div>
            <span class="muted num">${money(k.total_spending)}</span>
          </div>
          <div class="donut-wrap">
            <div>${PulseCharts.renderDonutSVG(m.spending_by_category.slice(0, 7).map((c) => ({ label: c.category, value: c.amount })), 172, "SPENT", PulseCharts.fmtMoney(k.total_spending, true))}</div>
            <div class="donut-legend">
              ${
                m.spending_by_category.length
                  ? m.spending_by_category
                      .slice(0, 8)
                      .map(
                        (c, i) => `<div class="legend-item">
                          <span style="display:flex;align-items:center;gap:7px">
                            <span class="legend-swatch" style="background:${PulseCharts.PALETTE[i % PulseCharts.PALETTE.length]}"></span>
                            <span>${esc(c.category)}</span>
                          </span>
                          <span class="num"><strong>${money(c.amount)}</strong> <span class="muted">${c.pct}%</span></span>
                        </div>`
                      )
                      .join("")
                  : `<div class="muted">No spending yet in this range.</div>`
              }
            </div>
          </div>
        </div>

        <div class="card">
          <div class="card-header">
            <div class="card-title">Income Sources Mix</div>
            <span class="pos num">${money(k.total_income)}</span>
          </div>
          <div class="donut-wrap">
            <div>${PulseCharts.renderDonutSVG(m.income_by_source.map((c) => ({ label: c.source, value: c.amount })), 172, "EARNED", PulseCharts.fmtMoney(k.total_income, true))}</div>
            <div class="donut-legend">
              ${
                m.income_by_source.length
                  ? m.income_by_source
                      .map(
                        (s, i) => `<div class="legend-item">
                          <span style="display:flex;align-items:center;gap:7px">
                            <span class="legend-swatch" style="background:${PulseCharts.PALETTE[i % PulseCharts.PALETTE.length]}"></span>
                            <span>${esc(s.source)}</span>
                          </span>
                          <span class="num"><strong>${money(s.amount)}</strong> <span class="muted">${s.pct}%</span></span>
                        </div>`
                      )
                      .join("")
                  : `<div class="muted">No income yet in this range.</div>`
              }
            </div>
          </div>
        </div>
      </div>

      <div class="grid g-2 mt-16">
        <div class="card">
          <div class="card-header"><div class="card-title">Top Merchants &amp; Payees</div></div>
          ${
            m.top_merchants.length
              ? m.top_merchants
                  .map((tm) => {
                    const maxM = m.top_merchants[0].amount || 1;
                    return `<div style="margin-bottom:10px">
                      <div style="display:flex;justify-content:space-between;font-size:13px;margin-bottom:4px">
                        <span>${esc(tm.merchant)}</span>
                        <strong class="num">${money(tm.amount)}</strong>
                      </div>
                      <div class="progress-track"><div class="progress-fill danger" style="width:${(tm.amount / maxM) * 100}%"></div></div>
                    </div>`;
                  })
                  .join("")
              : `<div class="muted">No merchant data yet.</div>`
          }
        </div>
        <div class="card">
          <div class="card-header"><div class="card-title">Personalized Takeaways</div></div>
          ${insightsHTML(m.insights)}
        </div>
      </div>
    `;
  }

  /* =====================================================
   * 4. ACCOUNTS & DEBTS
   * ===================================================== */
  function renderAccounts(data) {
    const t = data.totals;
    const cash = data.accounts.filter((a) => a.group === "cash");
    const inv = data.accounts.filter((a) => a.group === "investments");
    const debt = data.accounts.filter((a) => a.group === "debt");

    const cardRow = (a) => {
      let extra = "";
      if (a.type === "credit_card" && a.credit_limit) {
        const u = Math.min(100, (a.balance / a.credit_limit) * 100);
        extra = `<div class="mt-12">
          <div style="display:flex;justify-content:space-between;font-size:11.5px;margin-bottom:4px">
            <span class="muted">Utilization ${u.toFixed(1)}%</span>
            <span class="muted">Limit ${money(a.credit_limit)}${a.apr ? ` • ${a.apr}% APR` : ""}</span>
          </div>
          <div class="progress-track"><div class="progress-fill ${u > 30 ? "danger" : u > 10 ? "warn" : ""}" style="width:${u}%"></div></div>
        </div>`;
      } else if (a.type === "pay_in_4") {
        const totI = a.installments_total || 4;
        const paidI = a.installments_paid || 0;
        const p = Math.min(100, (paidI / totI) * 100);
        extra = `<div class="mt-12">
          <div style="display:flex;justify-content:space-between;font-size:11.5px;margin-bottom:4px">
            <span class="muted">${paidI}/${totI} installments paid ${a.next_due_date ? `• Next ${esc(a.next_due_date)}` : ""}</span>
            ${a.balance > 0 ? `<button class="link-btn" data-pay-installment="${a.id}">Pay next →</button>` : `<span class="badge badge-green">Paid off</span>`}
          </div>
          <div class="progress-track"><div class="progress-fill blue" style="width:${p}%"></div></div>
        </div>`;
      } else if (["student_loan", "car_loan", "loan"].includes(a.type) && a.original_amount) {
        const paidPct = Math.max(0, Math.min(100, ((a.original_amount - a.balance) / a.original_amount) * 100));
        extra = `<div class="mt-12">
          <div style="display:flex;justify-content:space-between;font-size:11.5px;margin-bottom:4px">
            <span class="muted">${paidPct.toFixed(1)}% paid off${a.apr ? ` • ${a.apr}% APR` : ""}</span>
            <span class="muted">${a.monthly_payment ? `${money(a.monthly_payment)}/mo` : ""}</span>
          </div>
          <div class="progress-track"><div class="progress-fill" style="width:${paidPct}%"></div></div>
        </div>`;
      } else if (a.target_amount) {
        const p = Math.min(100, (a.balance / a.target_amount) * 100);
        extra = `<div class="mt-12">
          <div style="display:flex;justify-content:space-between;font-size:11.5px;margin-bottom:4px">
            <span class="muted">Goal progress ${p.toFixed(0)}%</span>
            <span class="muted">Target ${money(a.target_amount)}</span>
          </div>
          <div class="progress-track"><div class="progress-fill" style="width:${p}%"></div></div>
        </div>`;
      }

      return `<div class="card" style="padding:16px">
        <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:10px">
          <div style="display:flex;gap:11px;align-items:center">
            <div class="avatar">${ACC_ICON[a.type] || "▤"}</div>
            <div>
              <div style="font-weight:700;font-size:14px">${esc(a.name)} ${a.mask ? `<span class="muted" style="font-weight:400">••${esc(a.mask)}</span>` : ""} ${a.teller_synced ? `<span class="badge ${a.teller_synced.status === "needs_relink" ? "badge-amber" : a.teller_synced.sync_enabled ? "badge-green" : "badge-neutral"}" style="font-size:9.5px;vertical-align:middle" title="${esc(`${a.teller_synced.bank_name}${a.teller_synced.last_synced_at ? " • Last synced " + a.teller_synced.last_synced_at.replace("T", " ").slice(0, 16) : ""}`)}">${a.teller_synced.status === "needs_relink" ? "⚠ Relink" : a.teller_synced.sync_enabled ? "🏦 Bank Sync" : "Sync Paused"}</span>` : ""} ${a.balance_locked ? `<span class="badge badge-amber" style="font-size:9.5px;vertical-align:middle" title="Balance manually edited — protected from automatic bank sync overwrites">🔒 Balance Locked</span>` : ""}</div>
              <div class="list-sub">${esc(a.institution || a.type_label)} • ${esc(a.type_label)}</div>
            </div>
          </div>
          <div style="text-align:right">
            <div class="num ${a.is_liability && a.balance > 0 ? "neg" : ""}" style="font-size:18px;font-weight:700">${a.is_liability ? (a.balance > 0 ? "-" : "") : ""}${money(a.balance)}</div>
            <div style="margin-top:4px;display:flex;gap:8px;justify-content:flex-end;align-items:center">
              <button type="button" class="icon-pick-btn" data-pick-icon="accounts:${a.id}" data-cur-icon="${esc(a.icon || "")}" title="Change icon">${formatIcon(a.icon, "▤")}</button>
              <button type="button" class="btn btn-ghost btn-sm" style="padding:3px 9px;font-size:11px" data-transfer-from="${a.id}" title="Transfer funds between accounts">⇄ Transfer</button>
              ${a.is_liability && a.balance > 0 ? `<button class="btn btn-primary btn-sm" style="padding:3px 10px;font-size:11.5px" data-make-payment="${a.id}">Pay</button>` : ""}
              <button class="link-btn" data-edit-acc="${a.id}">Edit</button>
              <button class="link-btn danger" data-del-acc="${a.id}">Del</button>
            </div>
          </div>
        </div>
        ${extra}
        ${a.notes ? `<div class="list-sub mt-12">${esc(a.notes)}</div>` : ""}
      </div>`;
    };

    return `
      <div class="grid g-4 mb-16">
        <div class="kpi-card">
          <div class="kpi-label">Checking, Savings &amp; Deposits</div>
          <div class="kpi-value pos num">${money(t.cash)}</div>
          <div class="kpi-meta">Pending deposits: ${money(t.pending_deposits)}</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">IRAs &amp; Investments</div>
          <div class="kpi-value pos num">${money(t.investments)}</div>
          <div class="kpi-meta">Total assets: ${money(t.assets)}</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">Credit Cards &amp; Pay in 4s</div>
          <div class="kpi-value neg num">${money(t.credit_cards + t.pay_in_4)}</div>
          <div class="kpi-meta">CC util: ${t.credit_utilization}% • BNPL: ${money(t.pay_in_4)}</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">Loans (Student + Car + Other)</div>
          <div class="kpi-value neg num">${money(t.student_loans + t.car_loans + t.other_loans)}</div>
          <div class="kpi-meta">Total debt: ${money(t.debt)}</div>
        </div>
      </div>

      <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:12px;flex-wrap:wrap;gap:8px">
        <h3 style="font-size:15px">Checking, Savings &amp; Deposits</h3>
        <div style="display:flex;gap:8px;flex-wrap:wrap">
          ${data.teller_connected_count ? `<button type="button" class="btn btn-ghost btn-sm" id="btn-acc-sync-banks" title="Pull latest transactions from connected Teller banks">↻ Sync Banks</button>` : ""}
          <button type="button" class="btn btn-ghost btn-sm" data-action="transfer-funds" style="border-color:var(--blue);color:var(--blue)">⇄ Internal Transfer</button>
          <button class="btn btn-primary btn-sm" data-action="add-account">+ Add Account / Debt</button>
        </div>
      </div>
      <div class="grid g-2 mb-16">
        ${cash.length ? cash.map(cardRow).join("") : `<div class="card muted">No cash or deposit accounts added yet.</div>`}
      </div>

      <h3 style="font-size:15px;margin:18px 0 12px">Credit Cards, Pay in 4s &amp; Loans</h3>
      <div class="grid g-2 mb-16">
        ${debt.length ? debt.map(cardRow).join("") : `<div class="card muted">No debts, credit cards, Pay in 4s, or loans added yet.</div>`}
      </div>

      <h3 style="font-size:15px;margin:18px 0 12px">IRAs, Brokerages &amp; Retirement</h3>
      <div class="grid g-2">
        ${inv.length ? inv.map(cardRow).join("") : `<div class="card muted">No investment accounts yet.</div>`}
      </div>
    `;
  }

  /* =====================================================
   * 5. WALMART SPARK (Weekly Pay, Tips, Mileage & Taxes)
   * ===================================================== */
  function renderSpark(data) {
    const s = data.summary;
    const rem = data.odo_reminder || null;
    const remBanner = rem
      ? `<div class="card mb-16" style="padding:12px 16px;display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px;border-left:4px solid ${rem.is_done ? "var(--green)" : rem.is_urgent ? "#f5b942" : "var(--blue)"};background:${rem.is_done ? "rgba(0,200,5,0.06)" : rem.is_urgent ? "rgba(245,185,66,0.09)" : "var(--surface)"}">
          <div style="display:flex;align-items:center;gap:10px;min-width:0">
            <span style="font-size:20px">${rem.is_done ? "✅" : "📸"}</span>
            <div>
              <div style="font-weight:700;font-size:13.5px">
                ${rem.is_done
                  ? `Dec 31, ${rem.year} Odometer Photo Recorded`
                  : `Year-End Spark Reminder: Record Odometer Picture on Dec 31, ${rem.year}`}
                ${!rem.is_done && rem.days_until === 0 ? `<span class="badge badge-amber" style="margin-left:6px">Due Today!</span>` : !rem.is_done && rem.days_until < 0 ? `<span class="badge badge-red" style="margin-left:6px">${Math.abs(rem.days_until)}d Overdue</span>` : !rem.is_done && rem.days_until <= 31 ? `<span class="badge badge-amber" style="margin-left:6px">In ${rem.days_until} day${rem.days_until === 1 ? "" : "s"}</span>` : ""}
              </div>
              <div class="muted" style="font-size:11.5px">
                ${rem.is_done
                  ? `Tax mileage proof marked done for ${rem.year}. This reminder will automatically re-arm next December 31st.`
                  : "Snap a timestamped photo of your car's odometer on December 31st for Schedule C / IRS mileage tax proof."}
              </div>
            </div>
          </div>
          <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center">
            <button type="button" class="btn btn-ghost btn-sm" data-nav="vehicles">🚗 Vehicles</button>
            <button type="button" class="btn btn-ghost btn-sm" data-nav="safe_vault">🔐 Safe &amp; Vault</button>
            <button type="button" class="btn ${rem.is_done ? "btn-ghost" : "btn-primary"} btn-sm" data-spark-odo-toggle="${rem.is_done ? "" : rem.year}">
              ${rem.is_done ? "Undo" : `✓ Mark Recorded (${rem.year})`}
            </button>
          </div>
        </div>`
      : "";
    return `
      ${remBanner}
      <div class="grid g-4">
        <div class="kpi-card">
          <div class="kpi-label"><span>${data.tax_year} Gross Spark Pay</span><span class="badge badge-amber">1099</span></div>
          <div class="kpi-value pos num">${money(s.gross_pay)}</div>
          <div class="kpi-meta">Base ${money(s.base_pay)} • Tips ${money(s.tips)} (${s.tip_pct}%)</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">Mileage Logged</div>
          <div class="kpi-value num">${s.mileage.toLocaleString("en-US", { maximumFractionDigits: 1 })} mi</div>
          <div class="kpi-meta">Est. deduction: <strong class="pos">${money(s.mileage_deduction)}</strong> ($${s.current_mileage_rate.toFixed(3)}/mi)</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">Effective Rate</div>
          <div class="kpi-value num">${money(s.avg_hourly)}/hr</div>
          <div class="kpi-meta">After gas: ${money(s.avg_net_hourly)}/hr • ${money(s.avg_per_mile)}/mi</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">Net Taxable Profit</div>
          <div class="kpi-value num">${money(s.net_taxable_profit)}</div>
          <div class="kpi-meta">Est. SE tax: <span class="neg">${money(s.estimated_se_tax)}</span> • Best: ${esc(s.better_deduction_method)}</div>
        </div>
      </div>

      <div class="grid g-main-side mt-16">
        <div class="card-hero">
          <div class="card-header" style="margin-bottom:4px">
            <div>
              <div class="rh-eyebrow">Weekly Walmart Spark Earnings</div>
              <div class="rh-value" id="spark-hero-val">${money(s.avg_weekly_gross)}<span style="font-size:15px;color:var(--text-muted);font-weight:500"> /wk avg</span></div>
              <div class="rh-delta" id="spark-hero-delta">
                <span class="pos">${s.weeks_logged} weeks logged</span>
                <span class="rh-delta-label">Hover to inspect weekly gross, tips &amp; $/hr</span>
              </div>
            </div>
            <button class="btn btn-ghost btn-sm" data-action="import-stride">⇪ Import Stride / CSV</button>
            <button class="btn btn-primary btn-sm" data-action="add-spark">+ Log Spark Week</button>
          </div>
          <div class="chart-box"><canvas id="spark-trend-chart"></canvas></div>
        </div>

        <div class="card">
          <div class="card-header">
            <div class="card-title">Base + Incentives vs. Tips</div>
          </div>
          <div class="chart-box">
            <canvas id="spark-bars-chart"></canvas>
            <div class="chart-tooltip" id="spark-bars-tip"></div>
          </div>
          <div class="mt-16" style="font-size:12.5px;display:grid;gap:6px">
            <div style="display:flex;justify-content:space-between"><span class="muted">Gas &amp; Vehicle Expenses</span><strong class="num">${money(s.actual_expenses)}</strong></div>
            <div style="display:flex;justify-content:space-between"><span class="muted">IRS Standard Mileage Deduction</span><strong class="num pos">${money(s.mileage_deduction)}</strong></div>
            <div style="display:flex;justify-content:space-between"><span class="muted">Better Tax Method</span><span class="badge badge-green">${s.better_deduction_method === "mileage" ? "Standard Mileage" : "Actual Expenses"}</span></div>
          </div>
        </div>
      </div>

      <div class="card mt-16">
        <div class="card-header">
          <div>
            <div class="card-title">Weekly Spark History</div>
            <div class="card-subtitle">IRS 2026 split rate applied automatically (72.5¢/mi Jan–Jun, 76.0¢/mi Jul–Dec)</div>
          </div>
          <button class="link-btn" data-nav="taxes">View full tax impact →</button>
        </div>
        <div class="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Week</th>
                <th class="right">Base</th>
                <th class="right">Tips</th>
                <th class="right">Bonus</th>
                <th class="right">Gross</th>
                <th class="right">Miles</th>
                <th class="right">Mileage Ded.</th>
                <th class="right">Gas/Exp</th>
                <th class="right">$/Hr</th>
                <th class="right">$/Mi</th>
                <th class="right">Tax Save</th>
                <th></th>
              </tr>
            </thead>
            <tbody>
              ${
                data.entries.length
                  ? data.entries
                      .map(
                        (r) => `<tr>
                          <td class="num"><strong>${esc(r.week_start)}</strong><div class="list-sub">to ${esc(r.week_end)}</div></td>
                          <td class="right num">${money(r.base_pay)}</td>
                          <td class="right num pos">${money(r.tips)}</td>
                          <td class="right num">${money(r.incentives)}</td>
                          <td class="right num"><strong>${money(r.gross_pay)}</strong></td>
                          <td class="right num">${Number(r.mileage).toFixed(0)}</td>
                          <td class="right num pos">${money(r.mileage_deduction)}</td>
                          <td class="right num neg">${money(r.total_expenses)}</td>
                          <td class="right num">${money(r.effective_hourly)}</td>
                          <td class="right num">${money(r.pay_per_mile)}</td>
                          <td class="right num muted">${money(r.suggested_tax_set_aside)}</td>
                          <td class="right"><button class="link-btn danger" data-del-spark="${r.id}">Del</button></td>
                        </tr>`
                      )
                      .join("")
                  : `<tr><td colspan="12" class="empty-state">No Walmart Spark weeks logged yet. Click "+ Log Spark Week" to start tracking!</td></tr>`
              }
            </tbody>
          </table>
        </div>
      </div>
    `;
  }

  /* =====================================================
   * 6. JOBS & PAYSTUBS (Multi-Job W-2 Manager)
   * ===================================================== */
  function renderPaystubs(data) {
    const s = data.summary;
    const jobs = data.jobs || [];
    const selId = data.selected_job_id;

    return `
      <div class="card mb-16">
        <div class="card-header">
          <div>
            <div class="card-title">Your Jobs (${jobs.length})</div>
            <div class="card-subtitle">Manage multiple jobs, hourly/salary pay rates, overtime multipliers &amp; pay frequencies</div>
          </div>
          <div style="display:flex;gap:8px;flex-wrap:wrap">
            <button class="btn btn-ghost btn-sm" data-action="add-job">+ Add Job</button>
            <button class="btn btn-primary btn-sm" data-action="add-paystub">+ Add Paystub</button>
          </div>
        </div>

        <div class="grid g-3">
          ${
            jobs.length
              ? jobs
                  .map((j) => {
                    const active = selId === j.id;
                    const rateText =
                      j.pay_type === "salary"
                        ? `${money(j.salary_annual)}/yr salary`
                        : `${money(j.hourly_rate)}/hr • ${j.overtime_multiplier || 1.5}× OT`;
                    return `<div class="card" style="padding:14px;background:var(--surface-2);border-color:${active ? j.color || "var(--green)" : "var(--border)"};cursor:pointer" data-select-job="${j.id}">
                      <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:8px">
                        <div>
                          <div style="display:flex;align-items:center;gap:7px">
                            <span style="width:9px;height:9px;border-radius:50%;background:${esc(j.color || "#3b82f6")};display:inline-block"></span>
                            <strong style="font-size:14.5px">${esc(j.name)}</strong>
                            ${j.is_active ? "" : `<span class="badge badge-neutral">Inactive</span>`}
                          </div>
                          <div class="list-sub" style="margin-top:2px">${esc(j.role || "W-2 Job")} • ${esc(j.pay_frequency)}</div>
                        </div>
                        <div style="white-space:nowrap">
                          <button class="link-btn" data-edit-job="${j.id}">Edit</button>
                          <span class="muted"> · </span>
                          <button class="link-btn danger" data-del-job="${j.id}">Del</button>
                        </div>
                      </div>
                      <div style="display:flex;justify-content:space-between;align-items:baseline;margin-top:12px;padding-top:10px;border-top:1px solid var(--border)">
                        <div>
                          <div class="muted" style="font-size:11px">Pay Rate</div>
                          <div class="num" style="font-weight:700;font-size:13px">${rateText}</div>
                        </div>
                        <div style="text-align:right">
                          <div class="muted" style="font-size:11px">YTD Gross</div>
                          <div class="num pos" style="font-weight:700;font-size:14px">${money(j.ytd_gross)}</div>
                        </div>
                      </div>
                      <div class="list-sub mt-12" style="margin-top:6px">${j.paystubs_count} paystubs • Est. ${money(j.projected_annual_gross)}/yr</div>
                    </div>`;
                  })
                  .join("")
              : `<div class="muted" style="grid-column:1/-1;padding:10px 0">No jobs added yet. Click <strong>+ Add Job</strong> to save your pay rate and pay schedule!</div>`
          }
        </div>

        ${
          jobs.length > 1
            ? `<div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:14px">
                <button class="btn ${!selId ? "btn-primary" : "btn-ghost"} btn-sm" data-select-job="">All Jobs</button>
                ${jobs.map((j) => `<button class="btn ${selId === j.id ? "btn-primary" : "btn-ghost"} btn-sm" data-select-job="${j.id}">${esc(j.name)}</button>`).join("")}
              </div>`
            : ""
        }
      </div>

      <div class="grid g-4">
        <div class="kpi-card">
          <div class="kpi-label"><span>${esc(data.employer_name)} YTD Gross</span><span class="badge badge-blue">W-2</span></div>
          <div class="kpi-value pos num">${money(s.ytd_gross)}</div>
          <div class="kpi-meta">${s.paystubs_count} paystubs • ${s.ytd_hours} hrs (${s.ytd_overtime_hours} OT)</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">YTD Take-Home Net</div>
          <div class="kpi-value num">${money(s.ytd_net)}</div>
          <div class="kpi-meta">Avg check net: ${money(s.avg_biweekly_net)}</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">Projected Annual Pay</div>
          <div class="kpi-value num">${money(s.projected_annual_gross)}</div>
          <div class="kpi-meta">Est. annual net: ${money(s.projected_annual_net)}</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">Taxes Withheld YTD</div>
          <div class="kpi-value neg num">${money(s.ytd_total_taxes)}</div>
          <div class="kpi-meta">${s.effective_tax_rate}% effective • Feeds Taxes page</div>
        </div>
      </div>

      <div class="grid g-main-side mt-16">
        <div class="card-hero">
          <div class="card-header" style="margin-bottom:4px">
            <div>
              <div class="rh-eyebrow">${esc(data.employer_name)} Net Pay Trend</div>
              <div class="rh-value" id="paystub-hero-val">${money(s.avg_biweekly_net)}<span style="font-size:15px;color:var(--text-muted);font-weight:500"> /check avg</span></div>
              <div class="rh-delta" id="paystub-hero-delta">
                <span class="pos">${money(s.avg_hourly_net)}/hr take-home</span>
                <span class="rh-delta-label">${money(s.avg_hourly_gross)}/hr gross</span>
              </div>
            </div>
            <button class="btn btn-primary btn-sm" data-action="add-paystub">+ Add Paystub</button>
          </div>
          <div class="chart-box"><canvas id="paystub-trend-chart"></canvas></div>
        </div>

        <div class="card">
          <div class="card-header"><div class="card-title">YTD Withholding Breakdown</div></div>
          <div class="list-row"><span class="secondary">Federal Income Tax</span><strong class="num">${money(s.ytd_federal_tax)}</strong></div>
          <div class="list-row"><span class="secondary">State Income Tax</span><strong class="num">${money(s.ytd_state_tax)}</strong></div>
          <div class="list-row"><span class="secondary">Social Security (6.2%)</span><strong class="num">${money(s.ytd_social_security)}</strong></div>
          <div class="list-row"><span class="secondary">Medicare (1.45%)</span><strong class="num">${money(s.ytd_medicare)}</strong></div>
          <div class="list-row"><span class="secondary">Other Deductions</span><strong class="num">${money(s.ytd_other_deductions)}</strong></div>
        </div>
      </div>

      <div class="card mt-16">
        <div class="card-header"><div class="card-title">Paystub Log</div></div>
        <div class="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Pay Date</th>
                <th>Job</th>
                <th>Period</th>
                <th class="right">Hours</th>
                <th class="right">Gross</th>
                <th class="right">Fed Tax</th>
                <th class="right">State Tax</th>
                <th class="right">FICA</th>
                <th class="right">Other</th>
                <th class="right">Net Pay</th>
                <th class="right">Tax %</th>
                <th></th>
              </tr>
            </thead>
            <tbody>
              ${
                data.paystubs.length
                  ? data.paystubs
                      .map(
                        (p) => `<tr>
                          <td class="num"><strong>${esc(p.pay_date)}</strong></td>
                          <td><span class="badge badge-neutral" style="border-left:3px solid ${esc(p.job_color || "#3b82f6")}">${esc(p.job_name || p.employer)}</span></td>
                          <td class="muted num">${esc(p.pay_period_start)} → ${esc(p.pay_period_end)}</td>
                          <td class="right num">${p.total_hours}${p.overtime_hours > 0 ? ` <span class="badge badge-amber">+${p.overtime_hours} OT</span>` : ""}</td>
                          <td class="right num">${money(p.gross_pay)}</td>
                          <td class="right num muted">${money(p.federal_tax)}</td>
                          <td class="right num muted">${money(p.state_tax)}</td>
                          <td class="right num muted">${money(Number(p.social_security) + Number(p.medicare))}</td>
                          <td class="right num muted">${money(p.other_deductions)}</td>
                          <td class="right num pos"><strong>${money(p.net_pay)}</strong></td>
                          <td class="right num">${p.effective_tax_pct}%</td>
                          <td class="right"><button class="link-btn danger" data-del-paystub="${p.id}">Del</button></td>
                        </tr>`
                      )
                      .join("")
                  : `<tr><td colspan="12" class="empty-state">No paystubs entered yet. Add your paycheck to track earnings &amp; auto-feed your Taxes page!</td></tr>`
              }
            </tbody>
          </table>
        </div>
      </div>
    `;
  }

  /* =====================================================
   * 6b. CUSTOM GOALS (Fun Items & Savings Goals)
   * ===================================================== */
  function renderGoals(data) {
    const s = data.summary;
    const goals = data.goals || [];

    return `
      <div class="grid g-4 mb-16">
        <div class="kpi-card">
          <div class="kpi-label">Total Saved for Goals</div>
          <div class="kpi-value pos num">${money(s.total_saved)}</div>
          <div class="kpi-meta">${s.overall_pct}% of ${money(s.total_target)} combined targets</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">Remaining to Fund</div>
          <div class="kpi-value num">${money(Math.max(0, s.total_target - s.total_saved))}</div>
          <div class="kpi-meta">${s.active_goals} active goal${s.active_goals === 1 ? "" : "s"}</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">Completed Goals</div>
          <div class="kpi-value pos num">${s.completed_goals}</div>
          <div class="kpi-meta">Out of ${s.total_goals} total goals</div>
        </div>
        <div class="kpi-card" style="justify-content:center;align-items:center">
          <button class="btn btn-primary" style="width:100%" data-action="add-goal">+ Create New Goal</button>
          <div class="kpi-meta" style="margin-top:6px">Items, trips, upgrades, savings &amp; more</div>
        </div>
      </div>

      ${
        goals.length
          ? `<div class="grid g-2">
              ${goals
                .map((g) => {
                  const col = g.color || "#00c805";
                  let pace = "";
                  if (g.is_completed) {
                    pace = `<span class="badge badge-green">✓ Goal reached!</span>`;
                  } else if (g.weekly_needed !== null) {
                    pace = `<span class="muted">Save <strong class="num">${money(g.weekly_needed)}/wk</strong> (${money(g.monthly_needed)}/mo) • ${g.days_left}d left</span>`;
                  } else if (g.target_date) {
                    pace = `<span class="neg">Target date passed (${esc(g.target_date)})</span>`;
                  } else {
                    pace = `<span class="muted">No deadline set • ${money(g.remaining_amount)} to go</span>`;
                  }

                  return `<div class="card" style="border-top:3px solid ${esc(col)}">
                    <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:10px">
                      <div style="display:flex;gap:12px;align-items:center">
                        <div class="avatar" style="font-size:20px;width:44px;height:44px;background:var(--surface-2)">${esc(g.icon || "🎯")}</div>
                        <div>
                          <div style="font-weight:700;font-size:15.5px">${esc(g.name)}</div>
                          <div class="list-sub">${esc(g.category.replace(/_/g, " "))}${g.linked_account_name ? ` • ${esc(g.linked_account_name)}` : ""}${g.target_date ? ` • By ${esc(g.target_date)}` : ""}</div>
                        </div>
                      </div>
                      <div style="text-align:right;white-space:nowrap;display:flex;align-items:center;gap:6px">
                        <button type="button" class="icon-pick-btn" data-pick-icon="goals:${g.id}" data-cur-icon="${esc(g.icon || "")}" title="Change icon">${formatIcon(g.icon, "◎")}</button>
                        <button class="link-btn" data-edit-goal="${g.id}">Edit</button>
                        <span class="muted"> · </span>
                        <button class="link-btn danger" data-del-goal="${g.id}">Del</button>
                      </div>
                    </div>

                    <div style="display:flex;justify-content:space-between;align-items:baseline;margin-top:16px;margin-bottom:7px">
                      <div>
                        <span class="num" style="font-size:22px;font-weight:700">${money(g.current_amount)}</span>
                        <span class="muted num"> / ${money(g.target_amount)}</span>
                      </div>
                      <strong class="num" style="color:${esc(col)};font-size:14px">${g.progress_pct}%</strong>
                    </div>
                    <div class="progress-track" style="height:10px">
                      <div class="progress-fill" style="width:${g.progress_pct}%;background:${esc(col)}"></div>
                    </div>

                    <div style="display:flex;justify-content:space-between;align-items:center;gap:10px;margin-top:12px;flex-wrap:wrap;font-size:12px">
                      ${pace}
                      <div style="display:flex;gap:6px">
                        <button class="btn btn-primary btn-sm" data-contrib-goal="${g.id}" data-contrib-sign="1">+ Add Funds</button>
                        <button class="btn btn-ghost btn-sm" data-contrib-goal="${g.id}" data-contrib-sign="-1">−</button>
                      </div>
                    </div>
                    ${g.notes ? `<div class="list-sub mt-12">${esc(g.notes)}</div>` : ""}
                  </div>`;
                })
                .join("")}
            </div>`
          : `<div class="card empty-state">
              <p style="font-size:15px">No goals yet — add something fun to save for!</p>
              <button class="btn btn-primary" data-action="add-goal">+ Create Your First Goal</button>
            </div>`
      }
    `;
  }

  /* =====================================================
   * 6c. SCHOOL & SEMESTERS (Costs, Aid, Loans & Courses)
   * ===================================================== */
  const AID_LABELS = {
    scholarship: ["Scholarship", "badge-green"],
    grant: ["Grant", "badge-green"],
    waiver: ["Tuition Waiver", "badge-green"],
    federal_subsidized: ["Fed. Sub Loan", "badge-amber"],
    federal_unsubsidized: ["Fed. Unsub Loan", "badge-red"],
    private_loan: ["Private Loan", "badge-red"],
    parent_plus: ["Parent PLUS", "badge-amber"],
    work_study: ["Work-Study", "badge-blue"],
    cash_payment: ["Cash / Paid", "badge-blue"],
    family_529: ["529 / Family", "badge-purple"],
  };

  const SEM_STATUS = {
    completed: ["Completed", "badge-green"],
    in_progress: ["In Progress", "badge-blue"],
    enrolled: ["Enrolled", "badge-purple"],
    planned: ["Planned", "badge-neutral"],
  };

  function renderSchool(data, state) {
    const s = data.summary;
    const semesters = data.semesters || [];
    const loans = data.loans || [];
    const selId = state.selectedSemesterId;
    const shownSems = selId ? semesters.filter((x) => String(x.id) === String(selId)) : semesters;
    const gapIsOwe = s.total_remaining_gap > 0.01;

    const semCard = (sem) => {
      const [stLbl, stCls] = SEM_STATUS[sem.status] || [sem.status, "badge-neutral"];
      const semOwe = sem.remaining_gap > 0.01;
      const semRefund = sem.remaining_gap < -0.01;

      return `<div class="card mb-16" style="border-left:3px solid ${sem.status === "in_progress" ? "var(--blue)" : sem.status === "completed" ? "var(--green)" : sem.status === "enrolled" ? "var(--purple)" : "var(--border)"}">
        <div class="card-header">
          <div>
            <div style="display:flex;align-items:center;gap:9px;flex-wrap:wrap">
              <div class="card-title" style="font-size:16.5px">${esc(sem.name)}</div>
              <span class="badge ${stCls}">${esc(stLbl)}</span>
              ${sem.semester_gpa !== null ? `<span class="badge badge-green">GPA ${sem.semester_gpa.toFixed(2)}</span>` : ""}
            </div>
            <div class="card-subtitle">
              ${esc(sem.school_name || "School")} • ${sem.course_credits > 0 ? sem.course_credits : sem.credits} credits
              • ${money(sem.cost_per_credit)}/cr (${money(sem.net_cost_per_credit)}/cr after aid)
              ${sem.payment_due_date ? ` • Due <strong>${esc(sem.payment_due_date)}</strong>` : ""}
            </div>
          </div>
          <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap">
            <button class="btn btn-ghost btn-sm" data-edit-sem="${sem.id}">Edit</button>
            <button class="link-btn danger" data-del-sem="${sem.id}">Del</button>
          </div>
        </div>

        <!-- Semester Summary Strip -->
        <div class="grid g-4 mb-16" style="gap:10px">
          <div class="kpi-card" style="padding:11px 13px;background:var(--surface-2)">
            <div class="kpi-label">Total Costs</div>
            <div class="num" style="font-size:18px;font-weight:700">${money(sem.total_cost)}</div>
            <div class="kpi-meta">${money(sem.paid_cost)} paid • ${money(sem.unpaid_cost)} unpaid</div>
          </div>
          <div class="kpi-card" style="padding:11px 13px;background:var(--surface-2)">
            <div class="kpi-label">Scholarships &amp; Grants</div>
            <div class="num pos" style="font-size:18px;font-weight:700">-${money(sem.free_aid)}</div>
            <div class="kpi-meta">${sem.total_cost > 0 ? ((sem.free_aid / sem.total_cost) * 100).toFixed(0) : 0}% free coverage</div>
          </div>
          <div class="kpi-card" style="padding:11px 13px;background:var(--surface-2)">
            <div class="kpi-label">Loans &amp; Cash</div>
            <div class="num" style="font-size:18px;font-weight:700">${money(sem.loans_total + sem.out_of_pocket)}</div>
            <div class="kpi-meta">Loans: ${money(sem.loans_total)} • Cash/529: ${money(sem.out_of_pocket)}</div>
          </div>
          <div class="kpi-card" style="padding:11px 13px;background:var(--surface-2);border-color:${semOwe ? "var(--red)" : semRefund ? "var(--green)" : "var(--border)"}">
            <div class="kpi-label">${semRefund ? "Est. Refund Check" : "Remaining Gap"}</div>
            <div class="num ${semOwe ? "neg" : semRefund ? "pos" : "pos"}" style="font-size:18px;font-weight:700">${semRefund ? "+" : ""}${money(Math.abs(sem.remaining_gap))}</div>
            <div class="kpi-meta">${semOwe ? "Needs funding/payment" : semRefund ? "Surplus back to you" : "Fully covered"}</div>
          </div>
        </div>

        <div class="grid g-2">
          <!-- Itemized Costs -->
          <div>
            <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px">
              <strong style="font-size:13px">Itemized Costs</strong>
              <button class="link-btn" data-add-school-item="${sem.id}">+ Add Cost</button>
            </div>
            <div class="table-wrap">
              <table>
                <thead><tr><th>Item</th><th>Cat.</th><th>Status</th><th class="right">Amount</th><th></th></tr></thead>
                <tbody>
                  ${
                    sem.items.length
                      ? sem.items
                          .map(
                            (it) => `<tr>
                              <td><strong>${esc(it.description)}</strong>${it.notes ? `<div class="list-sub">${esc(it.notes)}</div>` : ""}</td>
                              <td><span class="badge badge-neutral">${esc(it.category)}</span></td>
                              <td><button class="badge ${it.is_paid ? "badge-green" : "badge-amber"}" style="border:0;cursor:pointer" data-toggle-paid="${it.id}" title="Click to toggle Paid / Unpaid">${it.is_paid ? "✓ Paid" : "Unpaid"}</button></td>
                              <td class="right num"><strong>${money(it.amount)}</strong></td>
                              <td class="right"><button class="link-btn danger" data-del-school-item="${it.id}">×</button></td>
                            </tr>`
                          )
                          .join("")
                      : `<tr><td colspan="5" class="muted" style="padding:14px 8px">No itemized costs yet.</td></tr>`
                  }
                </tbody>
              </table>
            </div>
          </div>

          <!-- Scholarships, Grants, Cash & Loans -->
          <div>
            <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px">
              <strong style="font-size:13px">Scholarships, Aid &amp; Loans</strong>
              <button class="link-btn" data-add-school-aid="${sem.id}">+ Add Aid / Loan</button>
            </div>
            <div class="table-wrap">
              <table>
                <thead><tr><th>Source</th><th>Type</th><th>Loan Link</th><th class="right">Amount</th><th></th></tr></thead>
                <tbody>
                  ${
                    sem.aid.length
                      ? sem.aid
                          .map((a) => {
                            const [lbl, cls] = AID_LABELS[a.aid_type] || [a.aid_type, "badge-neutral"];
                            let loanCol = "—";
                            if (a.is_loan) {
                              if (a.synced_to_loan) {
                                loanCol = `<span class="badge badge-green" title="Rolled into loan balance">✓ ${esc(a.linked_account_name || "Synced")}</span>`;
                              } else if (a.linked_account_id) {
                                loanCol = `<button class="link-btn" data-sync-loan="${a.id}" title="Add ${money(a.amount)} to ${esc(a.linked_account_name)} balance">Sync → ${esc(a.linked_account_name)}</button>`;
                              } else {
                                loanCol = `<span class="muted">Unlinked</span>`;
                              }
                            } else if (a.linked_account_name) {
                              loanCol = `<span class="muted">${esc(a.linked_account_name)}</span>`;
                            }
                            return `<tr>
                              <td>
                                <strong>${esc(a.name)}</strong>
                                <div class="list-sub">${esc(a.status)}${a.interest_rate ? ` • ${a.interest_rate}% APR` : ""}</div>
                              </td>
                              <td><span class="badge ${cls}">${esc(lbl)}</span></td>
                              <td style="font-size:11.5px">${loanCol}</td>
                              <td class="right num ${a.is_free_aid ? "pos" : ""}"><strong>${money(a.amount)}</strong></td>
                              <td class="right"><button class="link-btn danger" data-del-school-aid="${a.id}">×</button></td>
                            </tr>`;
                          })
                          .join("")
                      : `<tr><td colspan="5" class="muted" style="padding:14px 8px">No scholarships, grants, or loans yet.</td></tr>`
                  }
                </tbody>
              </table>
            </div>
          </div>
        </div>

        <!-- Courses & Credits -->
        <div class="mt-16" style="padding-top:14px;border-top:1px solid var(--border-subtle)">
          <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px">
            <strong style="font-size:13px">Courses &amp; Credits (${sem.courses.length})</strong>
            <button class="link-btn" data-add-course="${sem.id}">+ Add Course</button>
          </div>
          ${
            sem.courses.length
              ? `<div style="display:flex;flex-wrap:wrap;gap:8px">
                  ${sem.courses
                    .map(
                      (c) => `<div style="background:var(--surface-2);border:1px solid var(--border);border-radius:10px;padding:7px 11px;font-size:12px;display:flex;align-items:center;gap:8px">
                        <strong style="color:var(--blue)">${esc(c.code || "COURSE")}</strong>
                        <span>${esc(c.name)}</span>
                        <span class="muted">${c.credits} cr</span>
                        ${c.grade ? `<span class="badge ${c.grade === "IP" ? "badge-neutral" : "badge-green"}">${esc(c.grade)}</span>` : ""}
                        ${c.book_cost > 0 ? `<span class="muted num">📚 ${money(c.book_cost)}</span>` : ""}
                        <button type="button" class="icon-pick-btn" data-pick-icon="school_courses:${c.id}" data-cur-icon="${esc(c.icon || "")}" title="Change class icon">${formatIcon(c.icon, "🎓")}</button>
                        <button class="link-btn danger" data-del-course="${c.id}" style="margin-left:2px">×</button>
                      </div>`
                    )
                    .join("")}
                </div>`
              : `<div class="muted" style="font-size:12px">Optional: add your classes to track credit load, book costs &amp; GPA.</div>`
          }
        </div>
      </div>`;
    };

    return `
      <div class="grid g-4">
        <div class="kpi-card">
          <div class="kpi-label"><span>Total Degree Cost</span><span class="badge badge-neutral">${s.semesters_count} terms</span></div>
          <div class="kpi-value num">${money(s.total_degree_cost)}</div>
          <div class="kpi-meta">${s.total_credits} credits${s.cumulative_gpa !== null ? ` • GPA ${s.cumulative_gpa.toFixed(2)}` : ""}</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label"><span>Scholarships &amp; Grants</span><span class="badge badge-green">${s.free_aid_pct}% free</span></div>
          <div class="kpi-value pos num">${money(s.total_free_aid)}</div>
          <div class="kpi-meta">Never has to be repaid</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label"><span>Projected Grad Debt</span><span class="badge badge-amber">${s.avg_loan_apr}% avg</span></div>
          <div class="kpi-value neg num">${money(s.projected_graduation_debt)}</div>
          <div class="kpi-meta">Est. ${money(s.est_10yr_monthly_payment)}/mo (10-yr standard)</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">${gapIsOwe ? "Total Unfunded Gap" : "Est. Surplus / Refund"}</div>
          <div class="kpi-value ${gapIsOwe ? "neg" : "pos"} num">${money(Math.abs(s.total_remaining_gap))}</div>
          <div class="kpi-meta">Out-of-pocket logged: ${money(s.total_out_of_pocket)}</div>
        </div>
      </div>

      <div class="grid g-main-side mt-16">
        <div class="card">
          <div class="card-header">
            <div>
              <div class="card-title">Cost vs. Scholarships &amp; Loans by Semester</div>
              <div class="card-subtitle">Compare total charges against free aid and borrowed loans</div>
            </div>
            <div style="font-size:12px;display:flex;gap:10px">
              <span style="color:var(--red)">● Cost</span>
              <span style="color:var(--green)">● Free Aid</span>
              <span style="color:var(--amber)">● Loans</span>
            </div>
          </div>
          <div class="chart-box">
            <canvas id="school-bars-chart"></canvas>
            <div class="chart-tooltip" id="school-bars-tip"></div>
          </div>
        </div>

        <div class="card">
          <div class="card-header"><div class="card-title">Cost Category Breakdown</div></div>
          <div class="donut-wrap">
            <div>${PulseCharts.renderDonutSVG(data.cost_breakdown, 150, "COSTS", PulseCharts.fmtMoney(s.total_degree_cost, true))}</div>
            <div class="donut-legend">
              ${
                data.cost_breakdown.length
                  ? data.cost_breakdown
                      .map(
                        (c, i) => `<div class="legend-item">
                          <span style="display:flex;align-items:center;gap:6px"><span class="legend-swatch" style="background:${PulseCharts.PALETTE[i % PulseCharts.PALETTE.length]}"></span>${esc(c.label)}</span>
                          <strong class="num">${c.pct}%</strong>
                        </div>`
                      )
                      .join("")
                  : `<div class="muted">No costs added yet.</div>`
              }
            </div>
          </div>
        </div>
      </div>

      <!-- Linked Student & Private Loans -->
      <div class="card mt-16">
        <div class="card-header">
          <div>
            <div class="card-title">Linked Student &amp; Private Loans</div>
            <div class="card-subtitle">Wraps directly into your Accounts &amp; Debts — sync future disbursements when they hit</div>
          </div>
          <button class="link-btn" data-nav="accounts">Manage Loans →</button>
        </div>
        ${
          loans.length
            ? `<div class="table-wrap">
                <table>
                  <thead><tr><th>Loan Account</th><th>Institution</th><th class="right">APR</th><th class="right">Current Balance</th><th class="right">Future Pending</th><th class="right">Projected Total</th><th class="right">Est. 10-Yr/Mo</th><th class="right">Action</th></tr></thead>
                  <tbody>
                    ${loans
                      .map(
                        (l) => `<tr>
                          <td><strong>${esc(l.name)}</strong></td>
                          <td class="secondary">${esc(l.institution || "—")}</td>
                          <td class="right num">${l.apr}%</td>
                          <td class="right num neg"><strong>${money(l.current_balance)}</strong></td>
                          <td class="right num muted">${l.planned_future_disbursements > 0 ? `+${money(l.planned_future_disbursements)}` : "—"}</td>
                          <td class="right num"><strong>${money(l.projected_total)}</strong></td>
                          <td class="right num">${money(l.est_10yr_monthly)}/mo</td>
                          <td class="right"><button class="btn btn-primary btn-sm" style="padding:3px 10px;font-size:11.5px" data-make-payment="${l.id}">Pay</button></td>
                        </tr>`
                      )
                      .join("")}
                  </tbody>
                </table>
              </div>`
            : `<div class="muted" style="font-size:13px">No student/private loan accounts yet. Add one under <button class="link-btn" data-nav="accounts">Accounts &amp; Debts</button> to link semester disbursements!</div>`
        }
        <div class="muted mt-12" style="font-size:11.5px">💡 Tip: Save tuition &amp; textbook receipts — qualified education expenses may qualify for the <strong>American Opportunity Tax Credit (up to $2,500)</strong> or Lifetime Learning Credit when filing.</div>
      </div>

      <!-- Semester Filter Pills + Add -->
      <div style="display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap;margin:20px 0 14px">
        <div style="display:flex;gap:8px;flex-wrap:wrap">
          <button class="btn ${!selId ? "btn-primary" : "btn-ghost"} btn-sm" data-select-sem="">All Semesters (${semesters.length})</button>
          ${semesters.map((sem) => `<button class="btn ${String(selId) === String(sem.id) ? "btn-primary" : "btn-ghost"} btn-sm" data-select-sem="${sem.id}">${esc(sem.name)}</button>`).join("")}
        </div>
        <button class="btn btn-primary btn-sm" data-action="add-semester">+ Add Semester</button>
      </div>

      ${
        shownSems.length
          ? shownSems.map(semCard).join("")
          : `<div class="card empty-state">
              <p>No semesters added yet. Add past, current, or future semesters to plan tuition, scholarships &amp; loans!</p>
              <button class="btn btn-primary" data-action="add-semester">+ Add Your First Semester</button>
            </div>`
      }
    `;
  }

  /* =====================================================
   * 7. IN-DEPTH TAXES PAGE
   * ===================================================== */
  function renderTaxes(t) {
    const owe = t.totals.net_balance_owed > 0;
    const fedOwe = t.totals.federal_balance_owed > 0;
    const maxBracketTax = Math.max(1, ...t.federal.brackets.map((b) => b.taxable_in_bracket));

    return `
      <div class="alert-banner warn mb-16">
        <div><strong>Tax Year ${t.tax_year} Estimate</strong> • Filing: <strong>${esc(t.filing_status.replace(/_/g, " "))}</strong> • State rate: <strong>${t.state_tax_rate_pct}%</strong>. Combines W-2 paystubs + Walmart Spark Schedule C + IRAs.</div>
        <button class="btn btn-ghost btn-sm" data-nav="settings">Edit Tax Profile</button>
      </div>

      <div class="grid g-4">
        <div class="kpi-card">
          <div class="kpi-label">${owe ? "Est. Total Balance Owed" : "Est. Total Refund"}</div>
          <div class="kpi-value ${owe ? "neg" : "pos"} num">${money(Math.abs(t.totals.net_balance_owed))}</div>
          <div class="kpi-meta">Fed: ${fedOwe ? `owe ${money(t.totals.federal_balance_owed)}` : `refund ${money(Math.abs(t.totals.federal_balance_owed))}`}</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">Total Estimated Taxes</div>
          <div class="kpi-value num">${money(t.totals.total_tax_liability)}</div>
          <div class="kpi-meta">Effective rate: ${t.totals.effective_tax_rate_pct}% • Marginal: ${t.federal.marginal_rate_pct}%</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">Self-Employment Tax (Spark)</div>
          <div class="kpi-value neg num">${money(t.self_employment.total_se_tax)}</div>
          <div class="kpi-meta">15.3% of 92.35% net profit (${money(t.self_employment.se_taxable_earnings)})</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">Spark Set-Aside Target</div>
          <div class="kpi-value pos num">${t.totals.recommended_spark_set_aside_pct}%</div>
          <div class="kpi-meta">Save ~${money(t.totals.recommended_spark_set_aside_dollars)} from Spark profit</div>
        </div>
      </div>

      <div class="grid g-2 mt-16">
        <div class="card">
          <div class="card-header"><div class="card-title">Income → Taxable Income Waterfall</div></div>
          <div class="list-row"><span class="secondary">W-2 Gross Income (Job)</span><strong class="num">${money(t.income.w2_gross)}</strong></div>
          <div class="list-row"><span class="secondary">Walmart Spark Gross (1099)</span><strong class="num">${money(t.income.spark_gross)}</strong></div>
          <div class="list-row"><span class="secondary">Other / Deposit Income</span><strong class="num">${money(t.income.other_income)}</strong></div>
          <div class="list-row"><span class="secondary">− Spark Best Deduction (${esc(t.spark_deductions.better_method)})</span><strong class="num pos">-${money(t.spark_deductions.applied_deduction)}</strong></div>
          <div class="list-row"><span class="secondary">− Half of Self-Employment Tax</span><strong class="num pos">-${money(t.self_employment.half_se_deduction)}</strong></div>
          ${t.federal.traditional_ira_deduction > 0 ? `<div class="list-row"><span class="secondary">− Traditional IRA Deduction</span><strong class="num pos">-${money(t.federal.traditional_ira_deduction)}</strong></div>` : ""}
          <div class="list-row"><strong>Adjusted Gross Income (AGI)</strong><strong class="num">${money(t.federal.agi)}</strong></div>
          <div class="list-row"><span class="secondary">− 2026 Standard Deduction</span><strong class="num pos">-${money(t.federal.standard_deduction)}</strong></div>
          <div class="list-row"><span class="secondary">− QBI Deduction (20% est.)</span><strong class="num pos">-${money(t.federal.qbi_deduction)}</strong></div>
          <div class="list-row"><strong>Federal Taxable Income</strong><strong class="num pos">${money(t.federal.taxable_income)}</strong></div>
        </div>

        <div class="card">
          <div class="card-header">
            <div class="card-title">Spark Deduction Method Comparison</div>
            <span class="badge badge-green">Saves ${money(t.spark_deductions.savings_vs_other)}</span>
          </div>
          <div class="grid g-2 mb-16">
            <div class="kpi-card" style="background:var(--surface-2);border-color:${t.spark_deductions.better_method === "mileage" ? "var(--green)" : "var(--border)"}">
              <div class="kpi-label"><span>Standard Mileage</span>${t.spark_deductions.better_method === "mileage" ? '<span class="badge badge-green">BEST</span>' : ""}</div>
              <div class="kpi-value pos num">${money(t.spark_deductions.mileage_deduction)}</div>
              <div class="kpi-meta">${t.spark_deductions.mileage.toFixed(0)} mi × IRS 2026 rate</div>
            </div>
            <div class="kpi-card" style="background:var(--surface-2);border-color:${t.spark_deductions.better_method === "actual" ? "var(--green)" : "var(--border)"}">
              <div class="kpi-label"><span>Actual Expenses</span>${t.spark_deductions.better_method === "actual" ? '<span class="badge badge-green">BEST</span>' : ""}</div>
              <div class="kpi-value num">${money(t.spark_deductions.actual_expenses)}</div>
              <div class="kpi-meta">Gas ${money(t.spark_deductions.gas_expense)} + Other ${money(t.spark_deductions.other_expenses)}</div>
            </div>
          </div>

          <div class="list-row"><span class="secondary">Federal Income Tax</span><strong class="num">${money(t.federal.income_tax)}</strong></div>
          <div class="list-row"><span class="secondary">Self-Employment Tax (SS + Medicare)</span><strong class="num">${money(t.self_employment.total_se_tax)}</strong></div>
          <div class="list-row"><span class="secondary">State Income Tax (${t.state_tax_rate_pct}% est.)</span><strong class="num">${money(t.state.estimated_tax)}</strong></div>
          <div class="list-row"><span class="secondary">Already Paid via W-2 Fed Withholding</span><strong class="num pos">-${money(t.totals.w2_federal_withheld)}</strong></div>
          <div class="list-row"><span class="secondary">Already Paid via W-2 State Withholding</span><strong class="num pos">-${money(t.totals.w2_state_withheld)}</strong></div>
          <div class="list-row"><span class="secondary">Transactions Tagged Tax Deductible</span><strong class="num">${money(t.spark_deductions.tagged_tx_deductible)}</strong></div>
        </div>
      </div>

      <div class="grid g-2 mt-16">
        <div class="card">
          <div class="card-header"><div class="card-title">2026 Federal Tax Brackets Breakdown</div></div>
          ${t.federal.brackets
            .map(
              (b) => `<div class="bracket-row">
                <span class="badge ${b.filled ? "badge-green" : "badge-neutral"}">${b.rate_pct}%</span>
                <span class="muted num">${esc(b.range)}</span>
                <div class="progress-track"><div class="progress-fill" style="width:${b.filled ? Math.max(4, (b.taxable_in_bracket / maxBracketTax) * 100) : 0}%"></div></div>
                <strong class="num" style="text-align:right">${money(b.tax)}</strong>
              </div>`
            )
            .join("")}
        </div>

        <div class="card">
          <div class="card-header">
            <div class="card-title">Quarterly Estimated Tax Schedule</div>
            <span class="badge badge-blue">IRS Form 1040-ES</span>
          </div>
          <div class="table-wrap">
            <table>
              <thead><tr><th>Quarter</th><th>Income Period</th><th>Due Date</th><th class="right">Est. Payment</th></tr></thead>
              <tbody>
                ${t.quarterly_schedule
                  .map(
                    (q) => `<tr>
                      <td><strong>${esc(q.quarter)}</strong></td>
                      <td class="muted">${esc(q.period)}</td>
                      <td class="num">${esc(q.due_date)}</td>
                      <td class="right num"><strong>${money(q.amount)}</strong></td>
                    </tr>`
                  )
                  .join("")}
              </tbody>
            </table>
          </div>
          <p class="muted mt-12" style="font-size:11.5px">${esc(t.disclaimer)}</p>
        </div>
      </div>
    `;
  }

  /* =====================================================
   * 8. INVESTMENTS & IRAs
   * ===================================================== */
  function renderInvestments(data) {
    const s = data.summary;
    const ira = data.ira;
    const ps = data.price_status || {};
    const isPos = s.unrealized_gain >= 0;
    const dayPos = (s.day_change || 0) >= 0;

    return `
      <div class="card-hero mb-16">
        <div class="card-header" style="margin-bottom:4px;flex-wrap:wrap">
          <div>
            <div class="rh-eyebrow">Investments &amp; IRAs • Saved Daily Price History</div>
            <div class="rh-value" id="inv-hero-val">${money(s.invested_market_value)}</div>
            <div class="rh-delta" id="inv-hero-delta">
              <span class="${dayPos ? "pos" : "neg"}">${money(s.day_change || 0, true)} (${pct(s.day_change_pct || 0, true)})</span>
              <span class="rh-delta-label">1D • ${ps.last_price_date ? `Last snapshot ${esc(ps.last_price_date)}` : "No snapshots yet"}</span>
            </div>
          </div>
          <div style="display:flex;gap:8px;flex-wrap:wrap">
            <button class="btn btn-ghost btn-sm" data-action="refresh-prices" title="Pull latest prices from Yahoo Finance (auto-runs once per day)">↻ Refresh Live Prices</button>
            <button class="btn btn-ghost btn-sm" data-action="log-price-snapshot" title="Log prices & shares manually (e.g. weekly check-in)">+ Log Prices / Shares</button>
            <button class="btn btn-primary btn-sm" data-action="add-holding">+ Add Position</button>
          </div>
        </div>
        <div class="chart-box"><canvas id="inv-history-chart"></canvas></div>
      </div>

      <div class="grid g-4">
        <div class="kpi-card">
          <div class="kpi-label">Total Investment Accounts</div>
          <div class="kpi-value num">${money(s.total_account_balance)}</div>
          <div class="kpi-meta">Holdings: ${money(s.invested_market_value)} • Cash: ${money(s.cash_uninvested)}</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">Total Unrealized Return</div>
          <div class="kpi-value num ${isPos ? "pos" : "neg"}">${money(s.unrealized_gain, true)}</div>
          <div class="kpi-meta">${pct(s.unrealized_gain_pct, true)} vs ${money(s.total_cost_basis)} cost basis</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">Est. Annual Dividends</div>
          <div class="kpi-value pos num">${money(s.estimated_annual_dividends)}</div>
          <div class="kpi-meta">${s.dividend_yield_pct}% portfolio yield</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label"><span>IRA Limit (${ira.tax_year})</span><span class="badge badge-purple">${ira.progress_pct}%</span></div>
          <div class="kpi-value num">${money(ira.contributed)}</div>
          <div class="kpi-meta">${money(ira.remaining)} remaining of ${money(ira.limit)}</div>
          <div class="progress-track mt-12"><div class="progress-fill purple" style="width:${ira.progress_pct}%"></div></div>
        </div>
      </div>

      <div class="grid g-main-side mt-16">
        <div class="card">
          <div class="card-header">
            <div>
              <div class="card-title">Positions &amp; Holdings</div>
              <div class="card-subtitle">Auto-pulls daily quotes via Yahoo Finance (stocks, ETFs &amp; crypto) • or log manually anytime</div>
            </div>
          </div>
          <div class="table-wrap">
            <table>
              <thead>
                <tr><th>Symbol</th><th>Account</th><th class="right">Shares</th><th class="right">Avg Cost</th><th class="right">Price</th><th class="right">1D</th><th class="right">Value</th><th class="right">Total Return</th><th></th></tr>
              </thead>
              <tbody>
                ${
                  data.holdings.length
                    ? data.holdings
                        .map((h) => {
                          const gPos = h.unrealized_gain >= 0;
                          const dPos = (h.day_change || 0) >= 0;
                          return `<tr>
                            <td><strong>${esc(h.symbol)}</strong><div class="list-sub">${esc(h.name)} ${h.price_source === "yahoo" ? `<span class="badge badge-green" style="font-size:9px;padding:1px 5px">live</span>` : ""}</div></td>
                            <td class="secondary">${esc(h.account_name)}</td>
                            <td class="right num">${Number(h.shares).toLocaleString("en-US", { maximumFractionDigits: 6 })}</td>
                            <td class="right num muted">${money(h.avg_cost)}</td>
                            <td class="right num">${money(h.current_price)}</td>
                            <td class="right num ${dPos ? "pos" : "neg"}">${money(h.day_change || 0, true)}<div class="list-sub">${pct(h.day_change_pct || 0, true)}</div></td>
                            <td class="right num"><strong>${money(h.market_value)}</strong></td>
                            <td class="right num ${gPos ? "pos" : "neg"}"><strong>${money(h.unrealized_gain, true)}</strong><div class="list-sub">${pct(h.unrealized_gain_pct, true)}</div></td>
                            <td class="right" style="white-space:nowrap">
                              <button class="link-btn" data-edit-holding="${h.id}">Edit</button>
                              <span class="muted"> · </span>
                              <button class="link-btn danger" data-del-holding="${h.id}">Del</button>
                            </td>
                          </tr>`;
                        })
                        .join("")
                    : `<tr><td colspan="9" class="empty-state">No positions added yet. Add stocks, ETFs, or IRA holdings to track P&amp;L.</td></tr>`
                }
              </tbody>
            </table>
          </div>
        </div>

        <div class="grid" style="align-content:start">
          <div class="card">
            <div class="card-header"><div class="card-title">Asset Allocation</div></div>
            <div class="donut-wrap">
              <div>${PulseCharts.renderDonutSVG(data.allocation, 152, "ASSETS", PulseCharts.fmtMoney(s.total_account_balance, true))}</div>
              <div class="donut-legend">
                ${data.allocation
                  .map(
                    (a, i) => `<div class="legend-item">
                      <span style="display:flex;align-items:center;gap:6px"><span class="legend-swatch" style="background:${PulseCharts.PALETTE[i % PulseCharts.PALETTE.length]}"></span>${esc(a.label)}</span>
                      <strong class="num">${a.pct}%</strong>
                    </div>`
                  )
                  .join("")}
              </div>
            </div>
          </div>

          <div class="card">
            <div class="card-header">
              <div class="card-title">${ira.tax_year} IRA Contributions</div>
              <button class="link-btn" data-action="add-ira">+ Log deposit</button>
            </div>
            ${
              ira.contributions.length
                ? ira.contributions
                    .map(
                      (c) => `<div class="list-row">
                        <div><div class="list-title">${esc(c.contribution_type.toUpperCase())} IRA</div><div class="list-sub">${esc(c.date)} ${c.notes ? `• ${esc(c.notes)}` : ""}</div></div>
                        <div class="list-right"><strong class="num pos">+${money(c.amount)}</strong><div><button class="link-btn danger" data-del-ira="${c.id}">Del</button></div></div>
                      </div>`
                    )
                    .join("")
                : `<div class="muted" style="font-size:12.5px">No IRA contributions logged for ${ira.tax_year}.</div>`
            }
          </div>
        </div>
      </div>
    `;
  }

  /* =====================================================
   * 9. SETTINGS, RULES, BACKUPS & ADVANCED SERVER
   * ===================================================== */
  const OPTIONAL_SECTIONS = [
    ["my_day", "My Day at a Glance", "Hub", "Calm daily sheet showing everything due, scheduled & overdue today"],
    ["daily_checkin", "Daily Check-In", "Hub", "Fast end-of-day log for transactions, wellness, habits & reflection"],
    ["email", "Mail (Zero-Storage)", "Hub", "Live multi-account IMAP/SMTP client — zero emails saved on disk, encrypted passwords only"],
    ["metrics", "Metrics & Trends", "Finance", "Multi-chart analytics, savings rate & spending breakdowns"],
    ["subscriptions", "Subscriptions & Bills", "Finance", "Auto-renewals, recurring bills & automatic account pulls"],
    ["credit", "Credit Monitoring", "Finance", "Manual Equifax / Experian / TransUnion tracking & utilization targets"],
    ["investments", "IRAs & Stocks", "Finance", "Holdings, daily price history, 1D gains/losses & IRA limits"],
    ["goals", "Goals", "Finance", "Custom savings goals, fun items & target pace calculator"],
    ["spark", "Walmart Spark", "Income", "Weekly delivery pay, tips, mileage & IRS deduction tracker"],
    ["paystubs", "Jobs & Paystubs", "Income", "Multiple W-2 jobs, hourly/salary rates & biweekly paystubs"],
    ["work_schedule", "Work Schedule", "Income", "Shift assignments, repeating schedules & estimated pay"],
    ["taxes", "Taxes", "Income", "In-depth 2026 federal, SE & state tax estimate"],
    ["school", "School & Semesters", "School", "Past/future semesters, costs, scholarships & linked loans"],
    ["assignments", "Assignments", "School", "Homework, exams, priority sorting & per-class checkboxes"],
    ["vehicles", "Vehicles & Maintenance", "Life & Assets", "Multi-car garage, odometer, repeating maintenance & records"],
    ["schedule", "Schedule & Upkeep", "Life & Assets", "Long-term chores/renewals & one-time appointments"],
    ["notes", "Notes", "Life & Assets", "Folders, tags, account-linked notes & reminders"],
    ["safe_vault", "Safe & Vault", "Life & Assets", "Encrypted virtual fireproof safe for PDFs, warranties, IDs & recovery notes"],
    ["passwords", "Passwords", "Life & Assets", "Zero-knowledge local password manager & generator sharing your vault lock"],
    ["disc_golf", "Disc Golf", "Hobbies", "My Bag, flight numbers, multi-player rounds & metrics"],
    ["wellness", "Wellness", "Health", "Workouts, streaks, weight, sleep, water, steps & mood trends"],
    ["medications", "Medications", "Health", "Apple Health-style meds, supplements, daily/PRN/one-time doses & refills"],
    ["running", "Running Log", "Hobbies", "Offline Strava-style runs, GPS import (GPX/TCX), splits, PRs & shoes"],
    ["everything", "Everything (Full Archive)", "System", "Scrollable top-to-bottom full database archive tab"],
    ["calendar", "Calendar Summary", "Footer", "Bottom sidebar button aggregating every date into one calendar"],
    ["planner", "Planner", "Hub", "Day time-block, 7-day weekly board & agenda linked to Calendar & Reminders"],
    ["reminders", "Reminders", "Hub", "Apple Reminders / Todoist-style tasks with toggleable hub due feeds"],
    ["routines", "Routines", "Hub", "Daily chores, workout routines, morning/evening resets, study blocks & streaks"],
    ["shopping", "Shopping List", "Hub", "Multi-store grocery & shopping lists with smart add, aisle grouping & expense checkout"],
  ];

  function renderSettings(settings, rules, budgets, categories, importLogs, diagnostics, state, categoryObjs = []) {
    const tab = (state && state.settingsTab) || "general";
    const diag = diagnostics || {};
    const tableCounts = diag.table_counts || {};
    const disabledSet = new Set((settings.disabled_sections || "").split(",").map((x) => x.trim()).filter(Boolean));
    const catList = Array.isArray(categoryObjs) ? categoryObjs : [];
    const grpMeta = {
      spending: ["Spending", "badge-neutral"],
      bills: ["Bills & Fixed", "badge-amber"],
      income: ["Income", "badge-green"],
      transfers: ["Transfers & Debt", "badge-blue"],
      investing: ["Investing", "badge-purple"],
      life: ["Life & Misc", "badge-neutral"],
    };

    const SETTINGS_GROUPS = [
      {
        label: "Appearance",
        items: [
          ["themes", "🎨", "Themes"],
          ["layouts", "🧩", "Layouts"],
          ["customize", "🎛", "Customize UI"],
          ["sidebar_style", "🎨", "Sidebar Colors & Names"],
          ["icons", "🖼️", "Icons"],
        ],
      },
      {
        label: "Workspace",
        items: [
          ["general", "⚙", "General & Hub"],
          ["sections", "🗂", "Sections"],
          ["categories", "🏷", "Categories"],
          ["graphs", "📈", "Graphs"],
        ],
      },
      {
        label: "Finance & Tools",
        items: [
          ["finance", "💳", "Finance, Subs & Credit"],
          ["bank_sync", "🏦", "Bank Sync (Free • Plaid)"],
          ["income", "💼", "Taxes & Work"],
          ["gig_work", "🚗", "Gig Work & Mileage"],
          ["notifications", "🔔", "Notifications"],
          ["mail", "✉", "Mail"],
          ["integrations", "🔗", "Integrations"],
          ["imports", "⇪", "Imports"],
        ],
      },
      {
        label: "Security & Data",
        items: [
          ["vault", "🔐", "Safe & Vault"],
          ["joint", "👥", "Household & Shared"],
          ["protected", "🔒", "Protected Data"],
          ["lockdown", "🛡️", "Lockdown Ledger"],
          ["online_account", "👤", "Online Account"],
          ["sync", "🔄", "Sync & Cloud (E2EE)"],
          ["storage", "💽", "My Data & Storage"],
          ["backups", "💾", "Backups"],
          ["rules", "📋", "Rules & Data"],
        ],
      },
      {
        label: "System",
        items: [
          ["updates", "🔄", "Updates"],
          ["advanced", "🛠", "Advanced & Server"],
          ["developer", "🧪", "Developer Mode"],
          ["about", "ℹ", "About & Features"],
        ],
      },
    ];
    let activeGroupLabel = "Settings";
    let activeTabLabel = tab;
    let activeTabIcon = "⚙";
    let _sgOrder = [];
    try { _sgOrder = JSON.parse((settings && settings.settings_group_order_json) || "[]") || []; } catch { _sgOrder = []; }
    if (Array.isArray(_sgOrder) && _sgOrder.length) {
      SETTINGS_GROUPS.sort((a, b) => {
        const ia = _sgOrder.indexOf(a.label);
        const ib = _sgOrder.indexOf(b.label);
        if (ia === -1 && ib === -1) return 0;
        if (ia === -1) return 1;
        if (ib === -1) return -1;
        return ia - ib;
      });
    }
    const MASTER_TAB_GATES = {
      online_account: settings.feature_sync_enabled !== "false",
      sync: settings.feature_sync_enabled !== "false",
      storage: settings.feature_sync_enabled !== "false",
      lockdown: settings.feature_lockdown_enabled !== "false",
      vault: settings.feature_vault_enabled !== "false",
      joint: settings.feature_joint_enabled !== "false",
      mail: settings.feature_mail_enabled !== "false",
      notifications: settings.feature_notifications_enabled !== "false",
      developer: settings.feature_dev_mode_enabled !== "false",
    };
    if (tab in MASTER_TAB_GATES && !MASTER_TAB_GATES[tab]) {
      tab = "general";
    }
    SETTINGS_GROUPS.forEach((grp) => {
      grp.items.forEach(([id, ico, lbl]) => {
        if (id === tab) { activeGroupLabel = grp.label; activeTabLabel = lbl; activeTabIcon = ico; }
      });
    });

    const SETTINGS_SEARCH_INDEX = {
      themes: ["dark", "light", "obsidian", "robinhood", "catppuccin", "tokyo night", "dracula", "gruvbox", "apple", "vista", "paper sepia", "ocean breeze", "midnight", "accent", "color", "palette", "border", "radius", "blur", "font", "button shape", "density", "custom css", "theme editor", "wallpaper", "gradient"],
      layouts: ["sidebar", "top bar", "topbar", "bottom bar", "compact", "split", "cards", "reorder", "tab order", "group order", "menu order", "layout preset", "mode", "simple", "basic", "advanced", "analyst"],
      customize: ["header buttons", "mode toggle", "theme button", "import button", "add button", "show", "hide", "ui", "clutter", "toolbar", "widgets", "badges", "density", "labels"],
      sidebar_style: ["sidebar color", "rename", "nav color", "icon color", "custom names", "menu names", "accent dot"],
      icons: ["app icon", "custom icon", "upload icon", "taskbar", "favicon", "logo", "catppuccin", "png"],
      general: ["currency", "usd", "date format", "week start", "monday", "sunday", "hub", "pizzahouse", "map", "personal hub", "mc world", "minecraft", "custom domain", "spark reminder", "my day", "startup", "default view", "first run", "setup wizard", "focus level", "master switches"],
      sections: ["enable", "disable", "hide tab", "master switch", "modules", "disc golf", "running", "workouts", "wellness", "medications", "routines", "shopping list", "school", "work", "spark", "vehicles", "email", "mail", "vault", "lockdown", "joint", "household", "sync", "calendar", "anger", "401k"],
      categories: ["category pack", "basic", "advanced", "max", "clean slate", "budget", "tags", "emoji", "group", "income category", "expense category", "rules"],
      graphs: ["chart", "analytics", "sparkline", "trend", "line graph", "bar chart", "pie", "forecast", "net worth chart", "tooltip", "analyst"],
      finance: ["accounts", "credit card", "utilization", "subscriptions", "recurring bills", "goals", "savings", "debt", "pay in 4", "401k", "ira", "roth", "investments", "brokerage", "budget", "cashflow", "net worth", "shopping prices"],
      bank_sync: ["plaid", "bank sync", "automatic bank", "free bank sync", "trial plan", "client_id", "secret", "proxy", "stateless proxy", "access token", "connect bank", "chase", "amex", "capital one", "credit union", "pending", "posted", "transfer matching", "credit card payment", "teller", "deprecated", "legacy"],
      income: ["taxes", "w-2", "1099", "spark", "odometer", "irs", "mileage", "standard deduction", "tax bracket", "tax season", "shift", "hourly rate", "overtime", "time off", "paycheck", "withholding"],
      gig_work: ["gig", "spark", "walmart spark", "doordash", "instacart", "uber", "uber eats", "lyft", "grubhub", "amazon flex", "shipt", "stride", "mileage", "tips", "delivery", "rideshare", "preset", "every sunday", "daily", "custom days", "reminder", "custom platform"],
      notifications: ["focus level", "interactivity", "silent", "calm", "balanced", "active", "high focus", "frequency", "cooldown", "quiet hours", "do not disturb", "dnd", "interval", "push", "toast", "notify-send", "kdialog", "autostart", "background service", "launch on startup", "bills alert", "assignments alert", "reminders alert", "daily check-in", "medication", "vehicle maintenance", "spark odo", "gig", "doordash", "routines", "workouts", "shopping", "test notification"],
      mail: ["email", "imap", "smtp", "gmail", "icloud", "yahoo", "outlook", "microsoft 365", "proton", "bridge", "fastmail", "zoho", "app password", "remote images", "auto load images", "html", "plain text", "threads", "sort", "group", "layout", "reader theme", "zoom", "shortcuts", "local cache", "offline mail", "store emails", "export mbox", "multiple accounts", "badge", "signature"],
      integrations: ["garmin", "udisc", "stride", "spark", "gpx", "fit", "health", "disc golf", "running", "courses", "rotating holes", "api", "external"],
      imports: ["csv", "ofx", "qfx", "json", "401k import", "bank statement", "chase", "apple card", "amex", "fidelity", "vanguard", "schwab", "udisc csv", "stride csv", "garmin csv", "duplicate", "column mapping"],
      vault: ["password manager", "passwords", "safe", "vault", "passphrase", "encryption", "aes-256", "auto lock", "clipboard", "secrets", "credentials", "totp", "2fa", "notes"],
      joint: ["local users", "household", "joint account", "members", "partner", "spouse", "family", "assign person", "split", "linked accounts", "same server", "shared"],
      protected: ["immutable", "locked data", "freeze", "prevent overwrite", "import protection", "shift lock", "read-only records", "protect dates"],
      lockdown: ["lockdown ledger", "hide finances", "privacy lock", "mask", "passphrase", "pin", "scopes", "panic lock", "blur balances", "auto unlock", "single password", "account key"],
      online_account: ["online account", "login", "sign in", "username", "password", "register", "request account", "email", "2fa", "totp", "authenticator", "email otp", "backup codes", "mode a", "mode b", "single password", "two password", "auto login", "recovery key", "forgot password", "email reset", "delete account", "devices", "sessions"],
      sync: ["e2ee", "end-to-end", "cloud sync", "server url", "stay signed in", "keep signed in", "reprompt", "auto sync", "conflict", "recovery key", "reset key", "forgotten passkey", "archive", "delete account", "revoke device", "sessions", "mobile pwa", "iphone", "server updater"],
      storage: ["quota", "gb", "mb", "database size", "cloud backups", "upload backup", "max 3 backups", "attachments", "revision", "history", "clear oldest"],
      backups: ["auto backup", "export json", "restore", "backup folder", "interval", "keep count", "offline backup", "sqlite copy", "snapshot", "download"],
      rules: ["auto-categorize", "rules engine", "merchant match", "regex", "keyword", "contains", "assign category", "split", "recurring rule", "priority", "rule pack"],
      updates: ["version", "changelog", "release notes", "branch", "main", "beta", "alpha", "git update", "cloud update", "zip package", "check on startup", "update popup", "don't show again", "installer", "appimage", "exe"],
      advanced: ["server port", "host", "data directory", "paths", "shutdown", "stop server", "quit backend", "reset settings", "wipe local", "cache", "service worker", "cors", "logs", "diagnostics"],
      developer: ["sql", "sqlite", "database inspector", "query runner", "sample data", "sample packs", "github packs", "test notification", "anger management", "hunter", "debug", "experimental", "raw tables", "complete shutdown"],
      about: ["about", "features", "feature list", "version", "architecture", "security", "disclaimers", "zero knowledge", "e2ee", "setup wizard", "guided setup", "help", "everything", "documentation", "readme"],
    };

    const ADV_SETTINGS_TABS = new Set(["customize", "sidebar_style", "graphs", "lockdown", "rules", "advanced", "developer"]);
    const showAllSettings = (state && (state.mode === "advanced" || state.mode === "analyst" || state.showAllSettings)) || ADV_SETTINGS_TABS.has(tab);
    const curSearchQ = (state && state.settingsSearch || "").trim();
    const visibleGroups = SETTINGS_GROUPS.map((grp) => ({
      ...grp,
      items: grp.items.filter(([id]) => {
        if (id in MASTER_TAB_GATES && !MASTER_TAB_GATES[id]) return false;
        return showAllSettings || Boolean(curSearchQ) || !ADV_SETTINGS_TABS.has(id);
      }),
    })).filter((grp) => grp.items.length > 0);

    return `
      <div class="settings-shell">
        <aside class="settings-nav" aria-label="Settings categories">
          <input type="search" class="settings-nav-search" id="settings-nav-search" placeholder="Search settings, toggles, apps…" value="${esc((state && state.settingsSearch) || "")}" autocomplete="off" />
          ${visibleGroups.map((grp) => `
            <div class="settings-nav-group" data-settings-group="${esc(grp.label)}">
              <div class="settings-nav-group-label">${esc(grp.label)}</div>
              ${grp.items.map(([id, ico, lbl]) => {
                const kws = (SETTINGS_SEARCH_INDEX[id] || []).join(", ");
                const isAdvTab = ADV_SETTINGS_TABS.has(id);
                return `
                <button type="button" class="settings-nav-btn ${tab === id ? "active" : ""}" data-settings-tab="${id}" data-settings-label="${esc((lbl + " " + grp.label).toLowerCase())}" data-settings-keywords="${esc(kws.toLowerCase())}" data-settings-is-adv="${isAdvTab ? "1" : "0"}">
                  <span class="settings-nav-ico">${ico}</span>
                  <span class="settings-nav-btn-col">
                    <span style="display:flex;align-items:center;gap:6px"><span>${esc(lbl)}</span>${isAdvTab && !showAllSettings ? `<span class="settings-nav-adv-tag">Adv</span>` : ""}</span>
                    <span class="settings-nav-match hidden"></span>
                  </span>
                </button>`;
              }).join("")}
            </div>
          `).join("")}
          <div class="settings-nav-empty hidden" id="settings-nav-empty">No settings matched.</div>
          ${!(state && (state.mode === "advanced" || state.mode === "analyst")) ? `
            <button type="button" class="btn btn-ghost btn-sm" id="btn-toggle-adv-settings" style="width:100%;margin-top:10px;justify-content:center">
              ${showAllSettings ? "Hide Advanced Settings" : "Show Advanced Settings →"}
            </button>
          ` : ""}
        </aside>
        <div class="settings-pane">
          <div class="settings-pane-hdr">
            <div class="settings-crumb">
              <span class="muted">${esc(activeGroupLabel)}</span>
              <span class="muted">›</span>
              <span>${activeTabIcon} ${esc(activeTabLabel)}</span>
            </div>
            <span class="badge badge-neutral">v${esc(diag.app_version || "2.6.5")} • Schema v${esc(diag.schema_version || 20)}</span>
          </div>

      ${
        tab === "themes"
          ? (() => {
            const rawCurTheme = settings.theme || "dark";
            const curTheme = rawCurTheme === "light" ? "dark" : rawCurTheme === "apple_frosted_dark" ? "apple_frosted" : rawCurTheme;
            const curMode = settings.theme_mode === "light" || settings.theme_mode === "dark"
              ? settings.theme_mode
              : (rawCurTheme === "light" || rawCurTheme === "apple_frosted" || rawCurTheme === "vista" || rawCurTheme === "paper_sepia" || rawCurTheme === "ocean_breeze" || rawCurTheme === "win11" || rawCurTheme === "win7" || rawCurTheme === "winxp" || rawCurTheme === "win98") ? "light" : "dark";
            const advOpen = Boolean(state && state.themeAdvancedOpen);
            const curShape = settings.theme_btn_shape || "pill";
            const curRadius = settings.theme_card_radius || "14";
            const curBlur = settings.theme_blur_strength || "16";
            const curFont = settings.theme_font_family || "system";
            const curBorder = settings.theme_border_style || "subtle";
            const curDensity = settings.theme_density || "normal";
            const renderThemeCard = (t) => {
              const isAct = curTheme === t.id;
              const pMode = curMode;
              const pv = (pMode === "light" && t.lightPreview) ? t.lightPreview : (pMode === "dark" && t.darkPreview) ? t.darkPreview : t;
              return `
              <div role="button" tabindex="0" class="theme-card ${isAct ? "active" : ""}" data-select-theme="${t.id}" title="${isAct ? "Click to flip Light / Dark mode" : "Click to apply " + esc(t.name)}">
                <div class="theme-preview" style="background:${pv.previewBg}">
                  <div class="theme-preview-side" style="background:${pv.previewSide}"></div>
                  <div class="theme-preview-main" style="background:${pv.previewCard};border:1px solid ${pMode === "light" ? "rgba(0,0,0,0.12)" : "rgba(255,255,255,0.2)"}">
                    <div style="height:6px;width:58%;border-radius:4px;background:${pv.previewText};opacity:0.82"></div>
                    <div style="display:flex;gap:5px;align-items:center">
                      <span style="height:10px;width:36%;border-radius:999px;background:${pv.accent || t.accent}"></span>
                      <span style="height:10px;width:20%;border-radius:999px;background:${pv.danger || t.danger};opacity:0.88"></span>
                    </div>
                  </div>
                </div>
                <div class="theme-card-top">
                  <strong style="font-size:13.5px;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${esc(t.name)}</strong>
                  <div class="theme-mode-pills">
                    <button type="button" class="theme-mode-pill ${isAct && curMode === "light" ? "active" : ""}" data-select-theme-mode="${t.id}:light" title="${esc(t.name)} — Light mode" aria-label="${esc(t.name)} Light mode">☀</button>
                    <button type="button" class="theme-mode-pill ${isAct && curMode === "dark" ? "active" : ""}" data-select-theme-mode="${t.id}:dark" title="${esc(t.name)} — Dark mode" aria-label="${esc(t.name)} Dark mode">☾</button>
                  </div>
                </div>
                <div style="display:flex;gap:6px;align-items:center;flex-wrap:wrap">
                  ${isAct ? `<span class="badge badge-green" style="font-size:9.5px">Active • ${curMode === "light" ? "Light" : "Dark"}</span>` : t.badge ? `<span class="badge badge-neutral" style="font-size:9.5px">${esc(t.badge)}</span>` : ""}
                </div>
                <div class="muted" style="font-size:11.5px;line-height:1.35">${esc(t.desc)}</div>
                <div class="theme-swatch-row">
                  <span class="theme-swatch" style="background:${pv.swatchBg || t.swatchBg}"></span>
                  <span class="theme-swatch" style="background:${pv.accent || t.accent}"></span>
                  <span class="theme-swatch" style="background:${pv.danger || t.danger}"></span>
                  <span class="theme-swatch" style="background:${pv.previewCard}"></span>
                </div>
              </div>`;
            };
            const colorRow = (key, label, fallback) => {
              const val = /^#[0-9a-fA-F]{6}$/.test(settings[key] || "") ? settings[key] : fallback;
              return `<div class="form-field">
                <label>${esc(label)}</label>
                <div class="color-wheel-row">
                  <input type="color" data-custom-color="${key}" value="${val}" />
                  <input type="text" data-custom-hex="${key}" value="${val}" maxlength="7" placeholder="${fallback}" />
                </div>
              </div>`;
            };
            const winThemes = THEME_PRESETS.filter((t) => t.group === "windows");
            const coreThemes = THEME_PRESETS.filter((t) => t.group !== "windows");
            return `
        <div class="card mb-16">
          <div class="card-header" style="flex-wrap:wrap;gap:10px">
            <div>
              <div class="card-title">🎨 Themes Gallery <span class="badge badge-green">${THEME_PRESETS.length} Themes • Light &amp; Dark</span></div>
              <div class="card-subtitle">Every theme has its own <strong>Light (☀)</strong> and <strong>Dark (☾)</strong> mode — click a card's toggle, click the active card again, or use the topbar ☀/☾ button.</div>
            </div>
            <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center">
              <div class="theme-gallery-mode-bar" role="group" aria-label="Theme polarity">
                <button type="button" class="${curMode === "light" ? "active" : ""}" data-gallery-mode="light">☀ Light</button>
                <button type="button" class="${curMode === "dark" ? "active" : ""}" data-gallery-mode="dark">☾ Dark</button>
              </div>
              <button type="button" class="btn btn-primary btn-sm" id="btn-desktop-redo-setup-themes">🧭 Redo Interface Setup</button>
              <button type="button" class="btn ${advOpen ? "btn-primary" : "btn-ghost"} btn-sm" id="btn-toggle-theme-adv">${advOpen ? "Hide Advanced Builder" : "⚙ Advanced Theme Builder"}</button>
              <button type="button" class="btn btn-ghost btn-sm" id="btn-reset-theme">↺ Reset Defaults</button>
            </div>
          </div>

          <div class="theme-gallery">
            <div class="theme-section-label">Classic &amp; Modern Themes (Each supports Light &amp; Dark)</div>
            ${coreThemes.map(renderThemeCard).join("")}
            <div class="theme-section-label">Windows Eras (11 • 10 • 8 • 7 • Vista • XP • 98 — Light &amp; Dark)</div>
            ${winThemes.map(renderThemeCard).join("")}
          </div>
        </div>

        <div class="card mb-16 ${advOpen ? "" : "hidden"}" id="theme-advanced-card" style="border-left:4px solid var(--green)">
          <div class="card-header" style="flex-wrap:wrap;gap:10px">
            <div>
              <div class="card-title">🛠 Advanced Theme Builder</div>
              <div class="card-subtitle">Customize hex color wheels (switches to <strong>Custom Theme</strong>), button shape, corner radius, blur, fonts, border style &amp; spacing</div>
            </div>
            <button type="button" class="btn btn-primary btn-sm" id="btn-apply-custom-theme">Activate Custom Palette</button>
          </div>

          <div style="font-size:12px;font-weight:700;color:var(--text-secondary);margin-bottom:8px;text-transform:uppercase;letter-spacing:0.06em">Hex Color Wheels (Custom Theme)</div>
          <div class="grid g-3 mb-16">
            ${colorRow("theme_custom_bg", "Background Canvas", "#0b0f14")}
            ${colorRow("theme_custom_surface", "Cards & Surfaces", "#141a22")}
            ${colorRow("theme_custom_text", "Primary Text", "#f3f6fa")}
            ${colorRow("theme_custom_accent", "Accent (Buttons / Gains)", "#00c805")}
            ${colorRow("theme_custom_danger", "Danger / Losses", "#ff5000")}
            ${colorRow("theme_custom_border", "Borders & Dividers", "#25303d")}
          </div>

          <div style="font-size:12px;font-weight:700;color:var(--text-secondary);margin-bottom:8px;text-transform:uppercase;letter-spacing:0.06em">Button Shape (Applies to Any Theme)</div>
          <div class="shape-picker mb-16">
            ${[
              ["pill", "Pill", "999px"],
              ["squircle", "Squircle", "14px"],
              ["rounded", "Rounded", "9px"],
              ["soft", "Soft", "5px"],
              ["sharp", "Sharp", "0px"],
            ].map(([id, lbl, r]) => `<button type="button" class="shape-btn ${curShape === id ? "active" : ""}" data-btn-shape="${id}" style="border-radius:${r}">${lbl}</button>`).join("")}
          </div>

          <div class="grid g-3 mb-16">
            <div class="form-field">
              <label>Card Corner Radius: <strong id="lbl-card-radius">${esc(curRadius)}px</strong></label>
              <input type="range" min="0" max="28" step="1" id="rng-card-radius" value="${esc(curRadius)}" />
            </div>
            <div class="form-field">
              <label>Glass Blur Strength: <strong id="lbl-ui-blur">${esc(curBlur)}px</strong></label>
              <input type="range" min="0" max="32" step="1" id="rng-ui-blur" value="${esc(curBlur)}" />
            </div>
            <div class="form-field">
              <label>Font Family</label>
              <select id="sel-ui-font">
                ${[
                  ["system", "System Sans (Inter / SF)"],
                  ["rounded", "Rounded Friendly"],
                  ["vista", "Segoe UI / Vista Classic"],
                  ["serif", "Editorial Serif"],
                  ["mono", "Developer Monospace"],
                ].map(([v, l]) => `<option value="${v}" ${curFont === v ? "selected" : ""}>${l}</option>`).join("")}
              </select>
            </div>
            <div class="form-field">
              <label>Border Style</label>
              <select id="sel-border-style">
                ${[
                  ["subtle", "Subtle Hairline"],
                  ["bold", "Bold Frame (2px)"],
                  ["glass", "Specular Glass Rim"],
                  ["none", "Borderless Flat"],
                ].map(([v, l]) => `<option value="${v}" ${curBorder === v ? "selected" : ""}>${l}</option>`).join("")}
              </select>
            </div>
            <div class="form-field">
              <label>UI Spacing Density</label>
              <select id="sel-ui-density">
                ${[
                  ["cozy", "Cozy (Spacious)"],
                  ["normal", "Normal (Balanced)"],
                  ["compact", "Compact (High Info)"],
                ].map(([v, l]) => `<option value="${v}" ${curDensity === v ? "selected" : ""}>${l}</option>`).join("")}
              </select>
            </div>
          </div>

          <div class="live-preview-strip">
            <div>
              <div style="font-weight:700;font-size:14px">Live Component Preview</div>
              <div class="muted" style="font-size:12px">Active theme: <code>${esc(curTheme)}</code> • Button shape: <code>${esc(curShape)}</code> • Radius: <code>${esc(curRadius)}px</code></div>
            </div>
            <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center">
              <span class="badge badge-green">+$420.00</span>
              <span class="badge badge-red">-$48.50</span>
              <button type="button" class="btn btn-ghost btn-sm">Secondary</button>
              <button type="button" class="btn btn-primary btn-sm">Primary Action</button>
            </div>
          </div>
        </div>

        <div class="card mb-16" style="border-left:4px solid var(--purple)">
          <div class="card-header" style="flex-wrap:wrap;gap:10px">
            <div>
              <div class="card-title">✨ Limitless Appearance Engine &amp; Theme Sharing <span class="badge badge-green">v3.4</span></div>
              <div class="card-subtitle">Control page width, sidebar size, shadows, background wallpaper/gradient, custom CSS &amp; export/import your full look as JSON</div>
            </div>
            <div style="display:flex;gap:6px;flex-wrap:wrap">
              <button type="button" class="btn btn-ghost btn-sm" id="btn-export-theme">⬇ Export Theme</button>
              <label class="btn btn-ghost btn-sm" style="cursor:pointer;margin:0">⬆ Import Theme<input type="file" id="inp-import-theme" accept=".json,application/json" style="display:none" /></label>
              <button type="button" class="btn btn-ghost btn-sm" id="btn-reset-limitless">↺ Reset</button>
            </div>
          </div>
          <div class="grid g-3 mb-12">
            <div class="form-field">
              <label>Content Max Width</label>
              <select id="sel-max-w">
                ${[
                  ["960px", "Narrow (960px)"],
                  ["1200px", "Comfortable (1200px)"],
                  ["1420px", "Standard (1420px)"],
                  ["1680px", "Wide (1680px)"],
                  ["100%", "Ultra-Wide (Full 100%)"],
                ].map(([v, l]) => `<option value="${v}" ${(settings.ui_content_max_w || "1420px") === v ? "selected" : ""}>${l}</option>`).join("")}
              </select>
            </div>
            <div class="form-field">
              <label>Sidebar Width: <strong id="lbl-sidebar-w">${esc(settings.ui_sidebar_w || "244")}px</strong></label>
              <input type="range" min="196" max="340" step="4" id="rng-sidebar-w" value="${esc(settings.ui_sidebar_w || "244")}" />
            </div>
            <div class="form-field">
              <label>Card Shadow Style</label>
              <select id="sel-shadow-style">
                ${[
                  ["none", "Flat (No Shadow)"],
                  ["soft", "Soft Elevation"],
                  ["deep", "Deep Float"],
                  ["glow", "Accent Glow"],
                ].map(([v, l]) => `<option value="${v}" ${(settings.ui_shadow_style || "none") === v ? "selected" : ""}>${l}</option>`).join("")}
              </select>
            </div>
          </div>
          <div class="grid g-2 mb-12">
            <div class="form-field">
              <label>Card Opacity (Translucency): <strong id="lbl-card-opacity">${esc(settings.ui_card_opacity || "100")}%</strong></label>
              <input type="range" min="45" max="100" step="1" id="rng-card-opacity" value="${esc(settings.ui_card_opacity || "100")}" />
            </div>
            <div class="form-field">
              <label>Background Gradient or Image URL</label>
              <input class="input" id="inp-bg-image" value="${esc(settings.ui_bg_image || "")}" placeholder="e.g. radial-gradient(circle at top, #132a1e, #000)" />
            </div>
          </div>
          <div class="form-field mb-12">
            <label>Custom CSS Override <span class="muted" style="font-size:11px">(applied live on every screen — cleared safely with Reset)</span></label>
            <textarea class="input" id="txt-custom-css" rows="4" style="font-family:var(--mono);font-size:12px" placeholder="/* Example: .card { border-width: 1px; } */">${esc(settings.ui_custom_css || "")}</textarea>
          </div>
          <div style="border-top:1px solid var(--border-subtle);padding-top:12px;margin-top:8px">
            <div style="font-size:12px;font-weight:700;margin-bottom:6px">💾 Saved Custom Theme Library</div>
            <div style="display:flex;gap:8px;flex-wrap:wrap;margin-bottom:8px">
              <input class="input" id="inp-save-theme-name" placeholder="Name your theme (e.g. My Neon Green)" style="flex:1;min-width:180px" />
              <button type="button" class="btn btn-primary btn-sm" id="btn-save-named-theme">+ Save Current as Theme</button>
            </div>
            <div class="saved-preset-list" id="saved-themes-list">
              ${(() => {
                let list = [];
                try { list = JSON.parse(settings.saved_custom_themes_json || "[]"); } catch { list = []; }
                if (!Array.isArray(list) || !list.length) return `<span class="muted" style="font-size:12px">No saved custom themes yet — tweak any colors, shapes, or CSS and save it here!</span>`;
                return list.map((t, i) => `
                  <span class="saved-preset-chip">
                    <button type="button" class="btn btn-ghost btn-xs" style="border:none" data-load-custom-theme="${i}">🎨 ${esc(t.name)}</button>
                    <button type="button" class="btn btn-ghost btn-xs" style="border:none;padding:0 4px;opacity:0.65" data-del-custom-theme="${i}">×</button>
                  </span>`).join("");
              })()}
            </div>
          </div>
          <div style="display:flex;justify-content:flex-end;margin-top:10px">
            <button type="button" class="btn btn-primary btn-sm" id="btn-save-limitless">💾 Save Limitless Styles</button>
          </div>
        </div>
        `;
          })()
          : tab === "layouts"
          ? (() => {
            const curLayout = settings.layout_mode || "sidebar";
            return `
        <div class="card mb-16">
          <div class="card-header" style="flex-wrap:wrap;gap:10px">
            <div>
              <div class="card-title">🧩 App Layouts <span class="beta-pill">v2.0</span></div>
              <div class="card-subtitle">Completely change how you navigate LifeLedger — every layout honors your disabled sections and theme</div>
            </div>
            <button type="button" class="btn btn-ghost btn-sm" id="btn-launch-simple-home">📱 Open Simple Mode Home</button>
          </div>

          <div class="layout-gallery">
            ${LAYOUT_PRESETS.map((l) => `
              <button type="button" class="layout-card ${curLayout === l.id ? "active" : ""}" data-select-layout="${l.id}">
                <div class="layout-wire">${l.wire}</div>
                <div style="display:flex;justify-content:space-between;align-items:center;gap:6px">
                  <strong style="font-size:14px">${esc(l.name)}</strong>
                  ${curLayout === l.id ? `<span class="badge badge-green" style="font-size:9.5px">Active</span>` : l.badge ? `<span class="badge badge-blue" style="font-size:9.5px">${esc(l.badge)}</span>` : ""}
                </div>
                <div class="muted" style="font-size:12px;line-height:1.4">${esc(l.desc)}</div>
              </button>
            `).join("")}
          </div>

          <div class="vault-security-banner" style="margin-top:16px">
            <span>💡</span>
            <div><strong>Tip:</strong> Try <strong>Simplified / Kid Mode</strong> for friends, parents, or quick mobile-like checks — it replaces the sidebar with big colorful iPhone-style app tiles and puts a huge <strong>← Home Apps</strong> button at the top left of every screen.</div>
          </div>
        </div>

        <div class="card mb-16" style="border-left:4px solid var(--green)">
          <div class="card-header" style="flex-wrap:wrap;gap:10px">
            <div>
              <div class="card-title">📐 Custom Layout Editor <span class="badge badge-green">v3.5</span></div>
              <div class="card-subtitle">Design your own exact workspace layout (columns, card spacing, padding, nav shell) and save unlimited named presets</div>
            </div>
            <button type="button" class="btn btn-ghost btn-sm" id="btn-reset-custom-layout">↺ Reset Layout Overrides</button>
          </div>
          <div class="grid g-3 mb-12">
            <div class="form-field">
              <label>Grid Columns Override</label>
              <select id="sel-ly-cols">
                ${[
                  ["auto", "Auto (Default)"],
                  ["1", "1 Column (Stack)"],
                  ["2", "2 Columns"],
                  ["3", "3 Columns"],
                  ["4", "4 Columns (Wide)"],
                ].map(([v, l]) => `<option value="${v}" ${(settings.ui_grid_cols || "auto") === v ? "selected" : ""}>${l}</option>`).join("")}
              </select>
            </div>
            <div class="form-field">
              <label>Card Gap: <strong id="lbl-ly-gap">${esc(settings.ui_card_gap || "16")}px</strong></label>
              <input type="range" min="4" max="36" step="2" id="rng-ly-gap" value="${esc(settings.ui_card_gap || "16")}" />
            </div>
            <div class="form-field">
              <label>Card Padding: <strong id="lbl-ly-pad">${esc(settings.ui_card_pad || "18")}px</strong></label>
              <input type="range" min="6" max="34" step="2" id="rng-ly-pad" value="${esc(settings.ui_card_pad || "18")}" />
            </div>
          </div>
          <div style="display:flex;gap:8px;flex-wrap:wrap;margin-bottom:10px">
            <input class="input" id="inp-save-layout-name" placeholder="Name your layout (e.g. Ultra Bento)" style="flex:1;min-width:180px" />
            <button type="button" class="btn btn-primary btn-sm" id="btn-save-named-layout">+ Save Custom Layout</button>
          </div>
          <div class="saved-preset-list" id="saved-layouts-list">
            ${(() => {
              let list = [];
              try { list = JSON.parse(settings.saved_custom_layouts_json || "[]"); } catch { list = []; }
              if (!Array.isArray(list) || !list.length) return `<span class="muted" style="font-size:12px">No saved custom layouts yet — pick a shell, tune columns/gaps/padding, and save it here!</span>`;
              return list.map((l, i) => `
                <span class="saved-preset-chip">
                  <button type="button" class="btn btn-ghost btn-xs" style="border:none" data-load-custom-layout="${i}">🧩 ${esc(l.name)}</button>
                  <button type="button" class="btn btn-ghost btn-xs" style="border:none;padding:0 4px;opacity:0.65" data-del-custom-layout="${i}">×</button>
                </span>`).join("");
            })()}
          </div>
        </div>
        `;
          })()
          : tab === "customize"
          ? (() => {
            const on = (k, def = true) => (def ? settings[k] !== "false" : settings[k] === "true");
            const scale = String(settings.ui_font_scale || "100");
            const modeCards = [
              ["mode_show_simple", "simple", "Simple Mode", "Largest readable text, big 44px+ buttons, calm plain-English hints & zero clutter."],
              ["mode_show_basic", "basic", "Basic Mode", "Everyday balanced view for quick tracking without overwhelming tables."],
              ["mode_show_advanced", "advanced", "Advanced Mode", "Full metrics, deeper fields, granular filters & advanced form controls."],
              ["mode_show_analyst", "analyst", "Analyst Mode", "Every chart, ratio, projection & data-analyst telemetry panel enabled."],
            ];
            const topbarToggles = [
              ["ui_show_mode_toggle", "Show Mode Switcher (Simple / Basic / Advanced / Analyst)"],
              ["ui_show_themes_btn", "Show Quick Themes Button (🎨)"],
              ["ui_show_theme_cycle_btn", "Show Theme Cycle Button (◐)"],
              ["ui_show_import_btn", "Show Quick Import Button (⇪ Import)"],
              ["ui_show_add_btn", "Show Primary Action Button (+ Add Entry)"],
              ["ui_show_subtitle", "Show Page Subtitle Under Header Title"],
            ];
            const chromeToggles = [
              ["ui_show_nav_sections", "Show Sidebar Section Headers (Finance, School, System…)"],
              ["ui_show_nav_zones", "Show Sidebar Zone Dividers (Finance & Wealth / School & Life)"],
              ["ui_show_footer_backup", "Show Sidebar Export Backup (.json) Button"],
              ["ui_show_footer_privacy", "Show Local-Only SQLite Privacy Footer Note"],
              ["ui_show_simple_greeting", "Show Greeting Header on Simple Mode Home Grid"],
            ];
            return `
        <div class="card mb-16" style="border-left:4px solid var(--blue)">
          <div class="card-header" style="flex-wrap:wrap;gap:10px">
            <div>
              <div class="card-title">📦 Starter Category &amp; Auto-Rule Packs</div>
              <div class="card-subtitle">Quickly load expanded merchant rules (Walmart, Amazon, Spark, 401(k), Pay-in-4, school, insurance &amp; more) without deleting your existing categories</div>
            </div>
          </div>
          <div style="display:flex;gap:8px;flex-wrap:wrap">
            <button type="button" class="btn btn-ghost btn-sm" data-cat-pack="clean">Clean Slate (4 cats)</button>
            <button type="button" class="btn btn-ghost btn-sm" data-cat-pack="basic">Basic (17 cats • ~38 rules)</button>
            <button type="button" class="btn btn-primary btn-sm" data-cat-pack="advanced">Advanced (32 cats • ~105 rules)</button>
            <button type="button" class="btn btn-ghost btn-sm" data-cat-pack="max">Max Power (56 cats • ~190 rules)</button>
          </div>
        </div>

        <div class="card mb-16" style="border-left:4px solid var(--green)">
          <div class="card-header" style="flex-wrap:wrap;gap:10px">
            <div>
              <div class="card-title">🎛 Clutter &amp; Accessibility Presets <span class="beta-pill">v2.0</span></div>
              <div class="card-subtitle">Instantly tune LifeLedger from ultra-minimalist and accessible to full power-user density</div>
            </div>
            <button type="button" class="btn btn-ghost btn-sm" id="btn-reset-customize">↺ Reset Defaults</button>
          </div>
          <div class="clutter-preset-grid">
            <button type="button" class="clutter-preset-card" data-clutter-preset="accessible">
              <strong>♿ Accessible / Simple</strong>
              <span class="muted" style="font-size:11.5px">Enables Simple mode, 115% text, high-contrast focus rings, reduce motion &amp; calm UI.</span>
            </button>
            <button type="button" class="clutter-preset-card" data-clutter-preset="minimal">
              <strong>🧼 Ultra Clean</strong>
              <span class="muted" style="font-size:11.5px">Hides subtitles, extra toolbar icons, sidebar labels &amp; footer clutter.</span>
            </button>
            <button type="button" class="clutter-preset-card" data-clutter-preset="balanced">
              <strong>⚖️ Balanced (Default)</strong>
              <span class="muted" style="font-size:11.5px">All 4 modes, standard spacing, helpful topbar actions &amp; clean hierarchy.</span>
            </button>
            <button type="button" class="clutter-preset-card" data-clutter-preset="power">
              <strong>🚀 Power User / Max Info</strong>
              <span class="muted" style="font-size:11.5px">Every button, label &amp; metric visible in compact Analyst density.</span>
            </button>
          </div>
        </div>

        <form id="customize-ui-form">
          <div class="card mb-16">
            <div class="card-header">
              <div>
                <div class="card-title">Visible Depth Modes (Topbar Switcher)</div>
                <div class="card-subtitle">Turn off any modes you don't use — at least one mode always stays active</div>
              </div>
            </div>
            <div class="grid g-2">
              ${modeCards.map(([k, mid, lbl, desc]) => `
                <label class="mode-toggle-card">
                  <input type="checkbox" name="${k}" data-mode-toggle-key="${mid}" ${on(k, true) ? "checked" : ""} />
                  <div>
                    <div style="font-weight:700;font-size:13.5px">${esc(lbl)} ${state.mode === mid ? `<span class="badge badge-green" style="font-size:9px;margin-left:4px">Current</span>` : ""}</div>
                    <div class="muted" style="font-size:11.5px;margin-top:2px">${esc(desc)}</div>
                  </div>
                </label>
              `).join("")}
            </div>
          </div>

          <div class="grid g-2 mb-16">
            <div class="card">
              <div class="card-header"><div class="card-title">Topbar &amp; Header Controls</div></div>
              <div style="display:grid;gap:10px">
                ${topbarToggles.map(([k, lbl]) => `<label class="checkbox-row"><input type="checkbox" name="${k}" ${on(k, true) ? "checked" : ""} /> ${esc(lbl)}</label>`).join("")}
              </div>
            </div>

            <div class="card">
              <div class="card-header"><div class="card-title">Sidebar &amp; Shell Chrome</div></div>
              <div style="display:grid;gap:10px">
                ${chromeToggles.map(([k, lbl]) => `<label class="checkbox-row"><input type="checkbox" name="${k}" ${on(k, true) ? "checked" : ""} /> ${esc(lbl)}</label>`).join("")}
              </div>
            </div>
          </div>

          <div class="card">
            <div class="card-header"><div class="card-title">Accessibility &amp; Simple Mode Options</div></div>
            <div class="grid g-2" style="align-items:center">
              <div class="form-field">
                <label>Global Text Size / Scale: <strong id="lbl-font-scale">${esc(scale)}%</strong></label>
                <input type="range" min="90" max="130" step="5" name="ui_font_scale" id="rng-font-scale" value="${esc(scale)}" />
              </div>
              <div style="display:grid;gap:9px">
                <label class="checkbox-row"><input type="checkbox" name="ui_high_contrast_focus" ${on("ui_high_contrast_focus", false) ? "checked" : ""} /> High-contrast keyboard focus outlines</label>
                <label class="checkbox-row"><input type="checkbox" name="ui_reduce_motion" ${on("ui_reduce_motion", false) ? "checked" : ""} /> Reduce motion &amp; blinking animations</label>
                <label class="checkbox-row"><input type="checkbox" name="ui_simple_hints" ${on("ui_simple_hints", true) ? "checked" : ""} /> Show plain-English helper banners in Simple Mode</label>
                <label class="checkbox-row"><input type="checkbox" name="ui_simple_hide_charts" ${on("ui_simple_hide_charts", false) ? "checked" : ""} /> Hide charts in Simple Mode for ultra-clean text</label>
              </div>
            </div>
          </div>
        </form>
        `;
          })()
          : tab === "sidebar_style"
          ? (() => {
            let sbMap = {};
            try { sbMap = JSON.parse(settings.sidebar_custom_json || "{}") || {}; } catch { sbMap = {}; }
            let sbOrder = {};
            try { sbOrder = JSON.parse(settings.sidebar_order_json || "{}") || {}; } catch { sbOrder = {}; }
            let sgOrder = [];
            try { sgOrder = JSON.parse(settings.settings_group_order_json || "[]") || []; } catch { sgOrder = []; }
            const DEFAULT_SG = ["Appearance", "Workspace", "Finance & Tools", "Security & Data", "System"];
            const effSg = [...sgOrder.filter((x) => DEFAULT_SG.includes(x)), ...DEFAULT_SG.filter((x) => !sgOrder.includes(x))];
            const DEFAULT_MAIN_ITEMS = [
              ["complete_overview", "Life Hub Overview"], ["my_day", "My Day"], ["daily_checkin", "Daily Check-In"],
              ["planner", "Planner"], ["calendar", "Calendar"], ["reminders", "Reminders"], ["routines", "Routines"], ["shopping", "Shopping List"], ["email", "Mail"], ["overview", "Finance Dashboard"],
              ["metrics", "Metrics & Trends"], ["transactions", "Transactions"], ["subscriptions", "Subscriptions & Bills"],
              ["accounts", "Accounts & Debts"], ["credit", "Credit Monitoring"], ["investments", "IRAs & Stocks"],
              ["k401", "401(k) & Retirement"], ["goals", "Goals"], ["spark", "Walmart Spark"], ["paystubs", "Jobs & Paystubs"],
              ["work_schedule", "Work Schedule"], ["school", "School & Semesters"], ["assignments", "Assignments"],
              ["vehicles", "Vehicles"], ["schedule", "Schedule & Upkeep"], ["notes", "Notes"],
              ["safe_vault", "Safe & Vault"], ["passwords", "Passwords"], ["medications", "Medications"],
            ];
            const itemOrderArr = Array.isArray(sbOrder.items) ? sbOrder.items : [];
            const sortedMainItems = [
              ...itemOrderArr.map((k) => DEFAULT_MAIN_ITEMS.find((x) => x[0] === k)).filter(Boolean),
              ...DEFAULT_MAIN_ITEMS.filter((x) => !itemOrderArr.includes(x[0])),
            ];
            const SWATCHES = ["#00c805", "#0a84ff", "#a78bfa", "#ff5000", "#f5b942", "#ec4899", "#14b8a6", "#64748b"];
            return `
        <div class="card mb-16" style="border-left:4px solid var(--blue)">
          <div class="card-header" style="flex-wrap:wrap;gap:10px">
            <div>
              <div class="card-title">↕ Reorder Menus (Main Sidebar &amp; Settings)</div>
              <div class="card-subtitle">Safely move items up or down within their groups — never hides or breaks navigation links or tree menus</div>
            </div>
            <button type="button" class="btn btn-ghost btn-sm" id="btn-order-reset">↺ Reset All Order</button>
          </div>
          <div class="grid g-2">
            <div style="background:var(--surface-2);border:1px solid var(--border-subtle);border-radius:10px;padding:12px">
              <div style="font-size:12px;font-weight:700;margin-bottom:8px">Settings Sidebar Groups</div>
              <div id="sg-order-list" style="display:flex;flex-direction:column;gap:5px">
                ${effSg.map((g, i) => `
                  <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;padding:6px 10px;border-radius:8px;background:var(--surface);border:1px solid var(--border-subtle)" data-sg-key="${esc(g)}">
                    <span style="font-size:12.5px;font-weight:600">${esc(g)}</span>
                    <div style="display:flex;gap:4px">
                      <button type="button" class="btn btn-ghost btn-sm" style="padding:2px 7px;font-size:11px" data-sg-move="${i}|-1" ${i === 0 ? "disabled" : ""}>▲</button>
                      <button type="button" class="btn btn-ghost btn-sm" style="padding:2px 7px;font-size:11px" data-sg-move="${i}|1" ${i === effSg.length - 1 ? "disabled" : ""}>▼</button>
                    </div>
                  </div>
                `).join("")}
              </div>
            </div>
            <div style="background:var(--surface-2);border:1px solid var(--border-subtle);border-radius:10px;padding:12px">
              <div style="font-size:12px;font-weight:700;margin-bottom:8px">Main Sidebar Items Order (within each group)</div>
              <div id="sb-order-list" style="display:flex;flex-direction:column;gap:4px;max-height:240px;overflow:auto">
                ${sortedMainItems.map(([k, lbl], i) => `
                  <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;padding:5px 9px;border-radius:8px;background:var(--surface);border:1px solid var(--border-subtle)" data-sbo-key="${esc(k)}">
                    <span style="font-size:12px">${esc(lbl)}</span>
                    <div style="display:flex;gap:4px">
                      <button type="button" class="btn btn-ghost btn-sm" style="padding:1px 6px;font-size:10.5px" data-sbo-move="${i}|-1" ${i === 0 ? "disabled" : ""}>▲</button>
                      <button type="button" class="btn btn-ghost btn-sm" style="padding:1px 6px;font-size:10.5px" data-sbo-move="${i}|1" ${i === sortedMainItems.length - 1 ? "disabled" : ""}>▼</button>
                    </div>
                  </div>
                `).join("")}
              </div>
            </div>
          </div>
        </div>

        <div class="card mb-16">
          <div class="card-header" style="flex-wrap:wrap;gap:10px">
            <div>
              <div class="card-title">🎨 Sidebar Colors &amp; Custom Labels</div>
              <div class="card-subtitle">Color-code any sidebar button or rename it to whatever makes sense to you — updates live across all themes &amp; layouts</div>
            </div>
            <div style="display:flex;gap:8px;flex-wrap:wrap">
              <button type="button" class="btn btn-ghost btn-sm" id="btn-sb-reset-all">↺ Reset All Defaults</button>
              <button type="button" class="btn btn-primary btn-sm" id="btn-sb-save-all">💾 Save Sidebar Styling</button>
            </div>
          </div>
          <div class="sb-cust-grid" id="sb-cust-grid">
            ${SIDEBAR_ITEMS_META.map((item) => {
              const cur = sbMap[item.key] || {};
              const curLabel = cur.label || "";
              const curColor = /^#[0-9a-fA-F]{6}$/.test(cur.color || "") ? cur.color : "";
              return `<div class="sb-cust-row" data-sb-row="${esc(item.key)}" ${curColor ? `style="border-left:3px solid ${esc(curColor)}"` : ""}>
                <div class="sb-cust-top">
                  <span style="font-size:16px;width:22px;text-align:center">${item.icon}</span>
                  <strong style="font-size:13px">${esc(item.defaultLabel)}</strong>
                  <span class="badge badge-neutral" style="margin-left:auto;font-size:9.5px">${esc(item.group)}</span>
                </div>
                <div class="sb-cust-controls">
                  <input type="text" data-sb-label="${esc(item.key)}" value="${esc(curLabel)}" placeholder="Rename (default: ${esc(item.defaultLabel)})" autocomplete="off" />
                  <input type="color" data-sb-color="${esc(item.key)}" value="${curColor || "#00c805"}" title="Pick accent color" />
                  <button type="button" class="btn btn-ghost btn-sm" style="padding:4px 7px;font-size:11px" data-sb-clear="${esc(item.key)}" title="Clear color & custom name">↺</button>
                </div>
                <div style="display:flex;gap:5px;align-items:center">
                  <span class="muted" style="font-size:10px;margin-right:2px">Quick:</span>
                  ${SWATCHES.map((sw) => `<button type="button" class="sb-swatch" data-sb-swatch="${esc(item.key)}|${sw}" style="background:${sw}" title="${sw}"></button>`).join("")}
                  <span class="muted" data-sb-state="${esc(item.key)}" style="font-size:10px;margin-left:auto">${curColor ? esc(curColor) : "Default"}</span>
                </div>
              </div>`;
            }).join("")}
          </div>
        </div>`;
          })()
          : tab === "icons"
          ? (() => {
            const customIcons = (state && state.lastData && state.lastData.customIcons) || [];
            const dirPath = (state && state.lastData && state.lastData.customIconsDir) || "data/custom_icons";
            return `
        <div class="card mb-16" style="border-left:4px solid var(--blue)">
          <div class="card-header" style="flex-wrap:wrap;gap:10px">
            <div>
              <div class="card-title">📦 Starter Category &amp; Auto-Rule Packs</div>
              <div class="card-subtitle">Quickly load expanded merchant rules (Walmart, Amazon, Spark, 401(k), Pay-in-4, school, insurance &amp; more) without deleting your existing categories</div>
            </div>
          </div>
          <div style="display:flex;gap:8px;flex-wrap:wrap">
            <button type="button" class="btn btn-ghost btn-sm" data-cat-pack="clean">Clean Slate (4 cats)</button>
            <button type="button" class="btn btn-ghost btn-sm" data-cat-pack="basic">Basic (17 cats • ~38 rules)</button>
            <button type="button" class="btn btn-primary btn-sm" data-cat-pack="advanced">Advanced (32 cats • ~105 rules)</button>
            <button type="button" class="btn btn-ghost btn-sm" data-cat-pack="max">Max Power (56 cats • ~190 rules)</button>
          </div>
        </div>

        <div class="card mb-16" style="border-left:4px solid var(--green)">
          <div class="card-header" style="flex-wrap:wrap;gap:10px">
            <div>
              <div class="card-title">🖼️ Custom Icon Library</div>
              <div class="card-subtitle">Import your own icons into <code>${esc(dirPath)}</code> and assign them to classes, reminders, transactions, accounts, goals, vehicles &amp; more</div>
            </div>
            <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap">
              <input type="file" id="custom-icon-upload-input" accept=".png,.svg,.webp,.jpg,.jpeg,image/*" style="display:none" multiple />
              <button type="button" class="btn btn-primary btn-sm" id="btn-upload-custom-icon">⇪ Upload Custom Icon(s)</button>
            </div>
          </div>
          <div class="vault-security-banner" style="margin-top:0;margin-bottom:14px">
            <span>ℹ️</span>
            <div><strong>Ideal File Specs:</strong> <strong><code>PNG</code></strong> or <strong><code>SVG</code></strong> (also supports <code>WebP</code> &amp; <code>JPG</code>) • <strong><code>128×128 px</code> to <code>256×256 px</code> square</strong> • Transparent background recommended • Under <code>200 KB</code> (max <code>512 KB</code> per file).</div>
          </div>

          <div style="font-size:12px;font-weight:700;color:var(--text-secondary);margin-bottom:8px;text-transform:uppercase;letter-spacing:0.06em">Your Uploaded Icons (${customIcons.length})</div>
          ${customIcons.length
            ? `<div class="grid g-4 mb-16" style="gap:10px">
                ${customIcons.map((ic) => `
                  <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;padding:10px;border-radius:10px;background:var(--surface-2);border:1px solid var(--border-subtle)">
                    <div style="display:flex;align-items:center;gap:9px;min-width:0">
                      <img src="${esc(ic.url)}" alt="${esc(ic.filename)}" style="width:30px;height:30px;object-fit:contain;border-radius:6px;background:rgba(255,255,255,0.06);padding:2px" />
                      <div style="min-width:0">
                        <div style="font-size:12px;font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">${esc(ic.filename)}</div>
                        <div class="muted" style="font-size:10.5px">${esc(ic.ext.toUpperCase())} • ${esc(ic.size_kb)} KB</div>
                      </div>
                    </div>
                    <button type="button" class="link-btn danger" data-del-custom-icon="${esc(ic.filename)}" title="Delete icon">×</button>
                  </div>
                `).join("")}
              </div>`
            : `<div class="empty-state mb-16" style="padding:18px">No custom icons uploaded yet. Click <strong>⇪ Upload Custom Icon(s)</strong> above to add PNG/SVG/WebP/JPG icons.</div>`}

          <div style="font-size:12px;font-weight:700;color:var(--text-secondary);margin-bottom:8px;text-transform:uppercase;letter-spacing:0.06em">Built-In Icon Library (${BUILTIN_ICONS.reduce((s, g) => s + g.icons.length, 0)} Icons)</div>
          ${BUILTIN_ICONS.map((grp) => `
            <div style="margin-bottom:12px">
              <div class="muted" style="font-size:11px;font-weight:700;margin-bottom:5px">${esc(grp.name)}</div>
              <div class="icon-grid">
                ${grp.icons.map((emo) => `<div class="icon-choice" style="cursor:default" title="${esc(grp.name)}">${emo}</div>`).join("")}
              </div>
            </div>
          `).join("")}
        </div>
        `;
          })()
          : tab === "notifications"
          ? (() => {
            const ns = (state && state.lastData && state.lastData.notifStatus) || {};
            const caps = ns.capabilities || {};
            const auto = ns.autostart || {};
            const recent = ns.recent || [];
            const focusLvl = ["1", "2", "3", "4", "5"].includes(String(settings.focus_level || "3")) ? String(settings.focus_level || "3") : "3";
            const FOCUS_META = [
              ["1", "🔕", "Silent", "Badges only — no pop-ups or nudges."],
              ["2", "🌙", "Calm", "Essentials only (key reminders & Spark odo). Max once/day."],
              ["3", "⚖️", "Balanced", "Normal daily bills, assignments, reminders & check-in alerts."],
              ["4", "⚡", "Active", "Repeats unfinished alerts every 30 min during waking hours."],
              ["5", "🔥", "High Focus", "Most interactive — repeats every 15 min & starts check-in nudges early."],
            ];
            const curFM = FOCUS_META.find(([v]) => v === focusLvl) || FOCUS_META[2];
            return `
        <div class="grid g-2 mb-16">
          <div class="card">
            <div class="card-header">
              <div>
                <div class="card-title">🔔 Desktop Push Notifications</div>
                <div class="card-subtitle">Native OS alerts via <code>${esc(caps.backend || "detecting…")}</code> (zero external dependencies)</div>
              </div>
              <span class="badge ${caps.supported ? "badge-green" : "badge-amber"}">${caps.supported ? "Ready" : "Unavailable"}</span>
            </div>
            <form id="notif-settings-form" class="form-grid">
              <div class="form-field full">
                <label class="checkbox-row"><input type="checkbox" name="notif_enabled" ${settings.notif_enabled !== "false" ? "checked" : ""} /> Enable desktop push notifications</label>
              </div>
              <div class="form-field full">
                <label>Focus Level (Interactivity &amp; Alert Frequency)</label>
                <input type="hidden" name="focus_level" id="focus-lvl-input" value="${esc(focusLvl)}" />
                <div class="focus-lvl-grid">
                  ${FOCUS_META.map(([v, ico, lbl]) => `
                    <button type="button" class="focus-lvl-btn ${focusLvl === v ? "active" : ""}" data-focus-lvl="${v}" title="${esc(lbl)}">
                      <span class="focus-lvl-ico">${ico}</span>
                      <span>${esc(lbl)}</span>
                      <span class="focus-lvl-num">Lv ${v}</span>
                    </button>`).join("")}
                </div>
                <div class="muted mt-4" id="focus-lvl-preview" style="font-size:11.5px">${curFM[1]} <strong>Level ${curFM[0]} — ${esc(curFM[2])}:</strong> ${esc(curFM[3])}</div>
              </div>
              <div class="form-field">
                <label>Quiet Hours Start</label>
                <input type="time" name="notif_quiet_start" value="${esc(settings.notif_quiet_start || "22:00")}" />
              </div>
              <div class="form-field">
                <label>Quiet Hours End</label>
                <input type="time" name="notif_quiet_end" value="${esc(settings.notif_quiet_end || "07:30")}" />
              </div>
              <div class="form-field full">
                <label>Check Interval</label>
                <select name="notif_check_interval_mins">
                  ${[["15", "Every 15 minutes"], ["30", "Every 30 minutes"], ["60", "Every hour"], ["120", "Every 2 hours"]].map(([v, l]) => `<option value="${v}" ${String(settings.notif_check_interval_mins || "30") === v ? "selected" : ""}>${l}</option>`).join("")}
                </select>
              </div>
              <div class="form-field full" style="display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:6px">
                <label class="checkbox-row"><input type="checkbox" name="notif_bills" ${settings.notif_bills !== "false" ? "checked" : ""} /> Bills &amp; Subs Due</label>
                <label class="checkbox-row"><input type="checkbox" name="notif_assignments" ${settings.notif_assignments !== "false" ? "checked" : ""} /> Assignments Due</label>
                <label class="checkbox-row"><input type="checkbox" name="notif_reminders" ${settings.notif_reminders !== "false" ? "checked" : ""} /> Reminders Due</label>
                <label class="checkbox-row"><input type="checkbox" name="notif_checkin" ${settings.notif_checkin !== "false" ? "checked" : ""} /> Daily Check-In</label>
                <label class="checkbox-row"><input type="checkbox" name="notif_gig" ${settings.notif_gig !== "false" ? "checked" : ""} /> Gig Platforms (Spark/DoorDash/etc.)</label>
                <label class="checkbox-row"><input type="checkbox" name="notif_routines" ${settings.notif_routines !== "false" ? "checked" : ""} /> Routines Due</label>
                <label class="checkbox-row"><input type="checkbox" name="notif_workouts" ${settings.notif_workouts === "true" ? "checked" : ""} /> Workouts / Running</label>
                <label class="checkbox-row"><input type="checkbox" name="notif_shopping" ${settings.notif_shopping === "true" ? "checked" : ""} /> Shopping List Nudge</label>
                <label class="checkbox-row"><input type="checkbox" name="notif_spark_odo" ${settings.notif_spark_odo !== "false" ? "checked" : ""} /> Dec 31 Odometer Photo</label>
                <label class="checkbox-row"><input type="checkbox" name="notif_vehicles" ${settings.notif_vehicles !== "false" ? "checked" : ""} /> Vehicle Maint.</label>
              </div>
              <div class="form-field full" style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;margin-top:6px">
                <div style="display:flex;gap:6px;flex-wrap:wrap">
                  <button type="button" class="btn btn-ghost btn-sm" id="btn-notif-test">🔔 Send Test</button>
                  <button type="button" class="btn btn-ghost btn-sm" id="btn-notif-check">↻ Check Now</button>
                </div>
                <button type="submit" class="btn btn-primary btn-sm">Save Notification Settings</button>
              </div>
            </form>
          </div>

          <div class="card">
            <div class="card-header">
              <div>
                <div class="card-title">Background Service &amp; Autostart</div>
                <div class="card-subtitle">Start silently on login (KDE Plasma / CachyOS &amp; Windows) so notifications &amp; auto-backups run even with the window closed</div>
              </div>
              <span class="badge ${auto.enabled ? "badge-green" : "badge-neutral"}">${auto.enabled ? "Enabled" : "Disabled"}</span>
            </div>
            <div class="list-row"><span class="secondary">Platform</span><strong>${esc(auto.platform || "")}</strong></div>
            <div class="list-row"><span class="secondary">Autostart Entry</span><code style="font-size:10.5px;word-break:break-all">${esc(auto.path || "—")}</code></div>
            <div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:12px">
              <button type="button" class="btn ${auto.enabled ? "btn-danger" : "btn-primary"} btn-sm" id="btn-toggle-autostart" data-next-autostart="${auto.enabled ? "false" : "true"}">
                ${auto.enabled ? "Disable Background Autostart" : "Enable Background Autostart"}
              </button>
            </div>
            <div class="muted mt-12" style="font-size:11.5px;line-height:1.5">
              • Runs <code>python3 app.py --no-browser</code> silently on login (on Windows uses <code>pythonw</code> with zero popup console).<br/>
              • Opening the normal Desktop shortcut simply attaches straight to the already-running background server.
            </div>
          </div>
        </div>

        <div class="card">
          <div class="card-header"><div class="card-title">Recent Notification History (Session)</div></div>
          ${recent.length
            ? recent.map((n) => `<div class="list-row">
                <div>
                  <div class="list-title">${esc(n.title)}</div>
                  <div class="list-sub">${esc(n.body)}</div>
                </div>
                <div style="text-align:right;white-space:nowrap">
                  <span class="badge ${n.delivered === "yes" ? "badge-green" : "badge-amber"}" style="font-size:10px">${n.delivered === "yes" ? "Sent" : "Logged"}</span>
                  <div class="muted num" style="font-size:10px;margin-top:2px">${esc(n.ts.slice(11, 19))}</div>
                </div>
              </div>`).join("")
            : `<div class="muted" style="font-size:12px;padding:10px 0">No notifications sent in this session yet. Click <strong>🔔 Send Test</strong> above to verify!</div>`}
        </div>
        `;
          })()
          : tab === "bank_sync"
          ? (() => {
            const pc = (state && state.lastData && state.lastData.plaidConfig) || {};
            const pEnrs = (state && state.lastData && Array.isArray(state.lastData.plaidEnrollments)) ? state.lastData.plaidEnrollments : [];
            const tc = (state && state.lastData && state.lastData.tellerConfig) || {};
            const enrs = (state && state.lastData && Array.isArray(state.lastData.tellerEnrollments)) ? state.lastData.tellerEnrollments : [];
            const localAccs = (state && Array.isArray(state.accounts)) ? state.accounts : [];
            const pMode = pc.mode === "proxy" ? "proxy" : "direct";
            const pCanConn = pMode === "proxy" ? Boolean(pc.proxy_ready) : Boolean(pc.direct_ready);
            const pSum = pc.last_sync_summary || {};
            const mode = tc.mode === "proxy" ? "proxy" : "direct";
            const uiMode = tc.ui_mode === "advanced" ? "advanced" : "basic";
            const isAdvUI = uiMode === "advanced";
            const rh = String(tc.refresh_hours ?? 6);
            const rhLabel = { "0": "Manual Only", "1": "Every hour", "4": "Every 4 hours", "6": "Every 6 hours", "12": "Every 12 hours", "24": "Every day" }[rh] || "Every 6 hours";
            const sum = tc.last_sync_summary || {};
            const canConnect = mode === "proxy" ? Boolean(tc.proxy_ready) : Boolean(tc.direct_ready);
            const showGuideOpen = !canConnect || enrs.length === 0;
            return `
              <div class="card mb-16" style="border-left:4px solid var(--green)">
                <div class="card-header">
                  <div>
                    <div class="card-title">🏦 Free Automatic Bank Sync (Plaid) <span class="badge ${pMode === "direct" ? "badge-green" : "badge-blue"}">${pMode === "direct" ? "Mode A • Direct" : "Mode B • Easy Proxy"}</span></div>
                    <div class="card-subtitle">Each person gets <strong>10 free live US/Canada banks</strong> with their own free Plaid keys (<strong>$0/mo, no credit card, no cert files</strong>). 6 friends = 60 free banks total!</div>
                  </div>
                  <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap">
                    <button type="button" class="btn btn-ghost btn-sm" id="btn-plaid-sync-now" ${pEnrs.length ? "" : "disabled"}>↻ Sync Now</button>
                    <button type="button" class="btn btn-primary btn-sm" id="btn-plaid-connect">＋ Add a Bank</button>
                  </div>
                </div>
                ${pc.last_sync_error ? `<div class="vault-security-banner warn" style="margin:0 0 12px"><span>⚠</span><div>${esc(pc.last_sync_error)}</div></div>` : ""}
                <div class="grid g-3 mb-12" style="gap:10px">
                  <div class="kpi-card" style="padding:10px 12px"><div class="kpi-label">Banks Connected</div><div class="kpi-value num" style="font-size:20px">${pEnrs.length}</div></div>
                  <div class="kpi-card" style="padding:10px 12px"><div class="kpi-label">Accounts Syncing</div><div class="kpi-value num" style="font-size:20px">${Number(pc.enabled_account_count || 0)}</div></div>
                  <div class="kpi-card" style="padding:10px 12px"><div class="kpi-label">Last Synced</div><div style="font-size:12.5px;font-weight:700;margin-top:4px">${pc.last_sync_at ? esc(pc.last_sync_at.replace("T", " ").slice(0, 16)) : "Never"}</div>${pSum && (pSum.imported || pSum.updated || pSum.matched_transfers) ? `<div class="muted" style="font-size:10.5px">+${pSum.imported || 0} new • ${pSum.updated || 0} updated • ${pSum.matched_transfers || 0} transfer(s)</div>` : ""}</div>
                </div>
                <form id="plaid-config-form" class="form-grid">
                  <div class="form-field full" style="display:flex;gap:14px;flex-wrap:wrap;align-items:center">
                    <label class="checkbox-row"><input type="radio" name="plaid_mode" value="direct" ${pMode === "direct" ? "checked" : ""} /> <strong>Mode A — My Own Free Plaid Keys (Recommended — 10 Free Banks Each, Zero Server Use)</strong></label>
                    <label class="checkbox-row"><input type="radio" name="plaid_mode" value="proxy" ${pMode === "proxy" ? "checked" : ""} /> <strong>Mode B — Sync Server Relay (Your Own Keys via Server, or Shared Host Key if Permitted)</strong></label>
                  </div>
                  <div class="form-field" id="plaid-direct-cid" style="${pMode === "direct" ? "" : "display:none"}">
                    <label>Plaid Client ID (<code>PLAID_CLIENT_ID</code>)</label>
                    <input type="text" name="direct_client_id" value="${esc(pc.direct_client_id || "")}" placeholder="64f..." autocomplete="off" />
                  </div>
                  <div class="form-field" id="plaid-direct-sec" style="${pMode === "direct" ? "" : "display:none"}">
                    <label>Plaid Secret (${pc.direct_secret_set ? "saved — leave blank to keep" : "required for Mode A"})</label>
                    <input type="password" name="direct_secret" placeholder="${pc.direct_secret_set ? "•••••••• (saved)" : "Paste secret from Plaid Dashboard"}" autocomplete="new-password" />
                  </div>
                  <div class="form-field" id="plaid-direct-env" style="${pMode === "direct" ? "" : "display:none"}">
                    <label>Environment</label>
                    <select name="direct_env">
                      <option value="production" ${(pc.direct_env || "production") === "production" ? "selected" : ""}>production (Free Trial Plan — up to 10 live banks)</option>
                      <option value="sandbox" ${pc.direct_env === "sandbox" ? "selected" : ""}>sandbox (fake test banks)</option>
                    </select>
                  </div>
                  <div class="form-field full" id="plaid-proxy-url" style="${pMode === "proxy" ? "" : "display:none"}">
                    <label>Proxy Server URL (leave blank to reuse your Online Account Sync Server)</label>
                    <input type="text" name="proxy_server_url" value="${esc(pc.proxy_server_url || "")}" placeholder="${esc(pc.resolved_proxy_url || "https://sync.yourdomain.com")}" />
                  </div>
                  <div class="form-field full" style="display:flex;gap:8px;flex-wrap:wrap;align-items:center">
                    <button type="submit" class="btn btn-primary btn-sm">Save Plaid Settings</button>
                    <button type="button" class="btn btn-ghost btn-sm" id="btn-plaid-test">Test Connection</button>
                    <button type="button" class="btn btn-ghost btn-sm" id="btn-plaid-use-proxy-quick">Use My Sync Server (Easy Mode)</button>
                    <button type="button" class="btn btn-ghost btn-sm" id="btn-plaid-manual-token">Paste Access Token</button>
                    <button type="button" class="btn btn-ghost btn-sm" id="btn-plaid-match-transfers">⇄ Match Transfers</button>
                  </div>
                </form>
              </div>

              <details class="card mb-16" ${!pCanConn || !pEnrs.length ? "open" : ""}>
                <summary style="cursor:pointer;font-weight:700;font-size:13.5px;list-style:none">📖 4-Step Free Setup Guide (Personal Use → Trial Plan, $0/mo)</summary>
                <ol style="margin:10px 0 0;padding-left:18px;font-size:12.5px;line-height:1.55;display:flex;flex-direction:column;gap:5px">
                  <li><strong>Why your own key?</strong> Plaid's free Trial Plan allows <strong>10 live bank logins per Plaid account</strong> (6 friends = 60 free banks!). The server's stateless per-user relay is <strong>ON by default</strong> — no server setup needed.</li>
                  <li><strong>Sign up free:</strong> Go to <code>https://dashboard.plaid.com/signup</code> (no credit card). Choosing <em>Personal use</em> drops you into <strong>Sandbox</strong> (fake test data) first — that's normal; Plaid doesn't ask about the Trial during signup.</li>
                  <li><strong>Unlock real banks (Free Trial):</strong> While signed in, go directly to <strong><code>https://dashboard.plaid.com/trial-plan</code></strong> (or click <em>Get Free Trial</em> / <em>Request Production Access</em> on the Dashboard home). Approval in the US/Canada is usually automated in under a minute.</li>
                  <li><strong>Copy the <code>production</code> secret &amp; connect:</strong> Open <strong>Developers → Keys</strong> → copy <strong><code>client_id</code></strong> and your <strong><code>production</code></strong> <strong><code>secret</code></strong> (<em>NOT</em> the <code>sandbox</code> secret!). Paste in <strong>Mode A</strong> above → <strong>Save Plaid Settings</strong> → <strong>＋ Add a Bank</strong>! On Mobile (<code>/m/</code>), paste your own keys inside <strong>Settings → Bank Sync</strong>.</li>
                </ol>
                <div class="muted" style="font-size:11.5px;margin-top:8px"><strong>⚠ 10-Item Cap Note:</strong> Plaid's docs note that calling <code>/item/remove</code> does <strong>not</strong> reset your 10-Item Trial count — keep Environment on <code>sandbox</code> if you're only testing, and switch to <code>production</code> when linking real banks. <strong>Optional Shared Host Key:</strong> If the admin granted you <em>Shared Plaid Key</em> permission, use <strong>Mode B → Use My Sync Server</strong>. <strong>Unlimited Free Fallback:</strong> CSV / OFX / QFX import always works.</div>
              </details>

              <div class="card mb-16">
                <div class="card-header">
                  <div>
                    <div class="card-title">Connected Plaid Banks (${pEnrs.length})</div>
                    <div class="card-subtitle">Incremental cursor-based sync (<code>/transactions/sync</code>) • pending → posted • removed transactions handled automatically</div>
                  </div>
                </div>
                ${pEnrs.length ? pEnrs.map((e) => {
                  const accs = e.accounts || [];
                  const unmap = accs.filter((a) => !a.local_account_id).length;
                  return `<div class="card" style="padding:12px 14px;margin-bottom:10px;background:var(--surface-2);border:1px solid ${e.status === "needs_relink" ? "rgba(245,158,11,0.55)" : "var(--border-subtle)"}">
                    <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;margin-bottom:8px">
                      <div>
                        <strong style="font-size:14px">🏛 ${esc(e.institution_name)}</strong>
                        <span class="badge ${e.status === "active" ? "badge-green" : "badge-amber"}" style="margin-left:6px">${e.status === "active" ? "Connected ✓" : esc(e.status)}</span>
                      </div>
                      <div style="display:flex;gap:6px;flex-wrap:wrap">
                        ${unmap ? `<button type="button" class="btn btn-primary btn-sm" data-plaid-create-missing="${e.id}">+ Add ${unmap} Missing</button>` : ""}
                        <button type="button" class="btn btn-ghost btn-sm" data-plaid-sync-enr="${e.id}">↻ Sync</button>
                        <button type="button" class="btn btn-danger btn-sm" data-plaid-del-enr="${e.id}" data-plaid-inst="${esc(e.institution_name)}">Disconnect</button>
                      </div>
                    </div>
                    ${e.last_error ? `<div style="font-size:11.5px;color:#fbbf24;margin-bottom:6px">${esc(e.last_error)}</div>` : ""}
                    <div class="table-wrap">
                      <table style="font-size:12px">
                        <thead><tr><th>Sync</th><th>Account</th><th>Type</th><th>Map to Local Account</th></tr></thead>
                        <tbody>
                          ${accs.map((a) => `<tr>
                            <td><input type="checkbox" data-plaid-acc-tog="${a.id}" ${a.sync_enabled ? "checked" : ""} style="accent-color:var(--green)" /></td>
                            <td><strong>${esc(a.name)}</strong> ${a.last_four ? `<span class="muted">••••${esc(a.last_four)}</span>` : ""}</td>
                            <td class="muted">${esc(a.type)}${a.subtype ? ` / ${esc(a.subtype)}` : ""}</td>
                            <td><select data-plaid-acc-map="${a.id}" style="min-width:170px;font-size:11.5px;padding:3px 6px"><option value="">— Unmapped —</option>${localAccs.map((la) => `<option value="${la.id}" ${String(a.local_account_id) === String(la.id) ? "selected" : ""}>${esc(la.name)} (${esc(la.type)})</option>`).join("")}</select></td>
                          </tr>`).join("")}
                        </tbody>
                      </table>
                    </div>
                  </div>`;
                }).join("") : `<div class="empty-state" style="padding:18px">No Plaid banks connected yet. Set up your free keys or click <strong>Use My Sync Server</strong>, then tap <strong>＋ Add a Bank</strong>!</div>`}
              </div>

              <details class="card mb-16">
                <summary style="cursor:pointer;font-weight:700;font-size:13px;list-style:none">🕰 Legacy / Deprecated: Teller.io <span class="badge badge-amber" style="margin-left:6px">API Shut Down</span></summary>
                <div class="muted" style="font-size:12px;margin:8px 0 12px">Teller.io discontinued its developer API / public signups. This section is kept strictly for legacy users who already hold old certificates. Use <strong>Plaid Free Tier</strong> above for all new connections.</div>
              <div class="card mb-16" style="border-left:4px solid var(--amber)">
                <div class="card-header">
                  <div>
                    <div class="card-title">🏦 Bank Sync <span class="badge ${mode === "direct" ? "badge-green" : "badge-blue"}">${mode === "direct" ? "Direct (Private)" : "Easy Proxy"}</span></div>
                    <div class="card-subtitle">${isAdvUI ? "Full Teller.io configuration, mTLS credentials, refresh schedule, live balances, and inline account mapping." : "Link your bank once — new transactions appear automatically and transfers/CC payments match themselves."}</div>
                  </div>
                  <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap">
                    <div class="subtab-bar" style="margin:0">
                      <button type="button" class="subtab-btn ${!isAdvUI ? "active" : ""}" data-teller-ui-mode="basic">Basic</button>
                      <button type="button" class="subtab-btn ${isAdvUI ? "active" : ""}" data-teller-ui-mode="advanced">Advanced Setup</button>
                    </div>
                    <button type="button" class="btn btn-ghost btn-sm" id="btn-teller-sync-now" ${enrs.length ? "" : "disabled"}>↻ Sync Now</button>
                    <button type="button" class="btn btn-primary btn-sm" id="btn-teller-connect">＋ Add a Bank</button>
                  </div>
                </div>
                ${tc.last_sync_error ? `<div class="vault-security-banner warn" style="margin:0 0 12px"><span>⚠</span><div><strong>Heads up:</strong> ${esc(tc.last_sync_error)}</div></div>` : ""}
                <div class="grid g-3" style="gap:10px">
                  <div class="kpi-card" style="padding:10px 12px">
                    <div class="kpi-label">Banks Connected</div>
                    <div class="kpi-value num" style="font-size:20px">${enrs.length}</div>
                  </div>
                  <div class="kpi-card" style="padding:10px 12px">
                    <div class="kpi-label">Accounts Syncing</div>
                    <div class="kpi-value num" style="font-size:20px">${Number(tc.enabled_account_count || 0)}</div>
                  </div>
                  <div class="kpi-card" style="padding:10px 12px">
                    <div class="kpi-label">Refresh • Last Synced</div>
                    <div style="font-size:12.5px;font-weight:700;margin-top:4px">${esc(rhLabel)} • ${tc.last_sync_at ? esc(tc.last_sync_at.replace("T", " ").slice(0, 16)) : "Never"}</div>
                    ${sum && (sum.imported || sum.updated || sum.matched_transfers) ? `<div class="muted" style="font-size:10.5px">+${sum.imported || 0} new • ${sum.updated || 0} posted • ${sum.matched_transfers || 0} transfer(s)</div>` : ""}
                  </div>
                </div>
              </div>

              ${!isAdvUI ? `
                <details class="card mb-16" ${showGuideOpen ? "open" : ""}>
                  <summary style="cursor:pointer;font-weight:700;font-size:13.5px;list-style:none;display:flex;justify-content:space-between;align-items:center">
                    <span>📖 Easy 3-Step Setup Guide (no coding needed)</span>
                    <span class="badge ${canConnect ? "badge-green" : "badge-amber"}">${canConnect ? "Ready to Add a Bank ✓" : "Step 1 Needed"}</span>
                  </summary>
                  <div style="display:flex;flex-direction:column;gap:10px;margin-top:12px;font-size:12.5px;line-height:1.5">
                    <div>
                      <strong>1. Choose how to connect:</strong>
                      <div class="muted" style="margin-top:3px">
                        • <strong>Using a friend's/home sync server (easiest):</strong> Open <strong>Advanced Setup</strong> above → pick <em>Mode B — Easy Setup / Stateless Proxy</em> → click <strong>Save</strong>. You don't need any developer files!<br/>
                        • <strong>Setting it up completely on your own (most private):</strong> Sign up for a free account at <code>teller.io</code>, create an application, copy your <strong>Application ID</strong> (<code>app_...</code>), and download <code>certificate.pem</code> + <code>private_key.pem</code>. Paste those file paths in <strong>Advanced Setup → Mode A</strong> and click <strong>Save</strong>.
                      </div>
                    </div>
                    <div>
                      <strong>2. Click "＋ Add a Bank":</strong>
                      <div class="muted" style="margin-top:3px">A secure Teller window opens where you pick your bank and sign in directly. LifeLedger <strong>never sees or stores your bank password</strong>.</div>
                    </div>
                    <div>
                      <strong>3. Turn on your accounts:</strong>
                      <div class="muted" style="margin-top:3px">Your bank shows up in the list below! Click <strong>+ Add Missing Accounts</strong> (or <strong>Edit</strong>) to create matching checking, savings, or credit card accounts in one click. Internal transfers and credit card payments are matched automatically so nothing double-counts.</div>
                    </div>
                    ${!canConnect ? `<div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:2px">
                      <button type="button" class="btn btn-primary btn-sm" data-teller-ui-mode="advanced">Open Setup Options →</button>
                      <button type="button" class="btn btn-ghost btn-sm" id="btn-teller-use-proxy-quick">Use My Sync Server (Easy Mode)</button>
                    </div>` : ""}
                  </div>
                </details>
                <details class="card mb-16">
                  <summary style="cursor:pointer;font-weight:700;font-size:13px;list-style:none">🛠 Server Host Guide &amp; Troubleshooting (Setting up Teller.io on your server)</summary>
                  <ol style="margin:10px 0 0;padding-left:18px;font-size:12px;line-height:1.5;display:flex;flex-direction:column;gap:5px">
                    <li>Sign up free at <code>https://teller.io</code> → Developer Dashboard → create an Application → copy your <strong>Application ID</strong> (<code>app_...</code>) and download <code>certificate.pem</code> + <code>private_key.pem</code>.</li>
                    <li>Put both files on your server PC outside git (e.g. <code>C:\lifeledger-server\certs\</code> on Windows, <code>~/lifeledger-server/certs/</code> on Linux, or mount <code>/certs:ro</code> in Docker).</li>
                    <li>Open your <strong>Server Admin Console (<code>/</code>) → Admin → Bank Sync (Teller.io Proxy) Control</strong> (<code>v3.8.0+</code>). Paste <code>app_...</code>, pick <code>development</code> (free real banks, up to 100), and paste both full paths (Windows tip: <strong>Shift + Right-click → Copy as path</strong>). Click <strong>Save Teller Settings</strong> — no restart needed!</li>
                    <li>Verify <code>https://your-sync-domain/api/teller-proxy/config</code> shows <code>"enabled": true</code>.</li>
                    <li>Back here on Desktop: sign in under <strong>Settings → Online Account</strong> (base URL only, not <code>/m/</code>), then click <strong>Use My Sync Server (Easy Mode)</strong> → <strong>＋ Add a Bank</strong>.</li>
                  </ol>
                  <div class="muted" style="font-size:11.5px;margin-top:8px;line-height:1.45"><strong>Common errors:</strong> <code>file not found</code> → check for hidden <code>.pem.txt</code> • <code>HTTP 403</code> → update Desktop to <code>v5.8.1+</code> (Cloudflare User-Agent fix) • <code>HTTP 401</code> → sign into Online Account first • <code>HTTP 404</code> → update server to <code>v3.8.0+</code> • <code>mTLS handshake failed</code> → certs must be from the same Teller app.</div>
                </details>

                <div class="card mb-16">
                  <div class="card-header">
                    <div>
                      <div class="card-title">Your Connected Banks</div>
                      <div class="card-subtitle">Click <strong>Edit</strong> on any bank to rename it, choose which accounts sync, refresh balances, or reconnect.</div>
                    </div>
                    <button type="button" class="btn btn-ghost btn-sm" id="btn-teller-match-transfers">⇄ Match Transfers</button>
                  </div>
                  ${enrs.length ? `<div style="display:flex;flex-direction:column;gap:10px">
                    ${enrs.map((e) => {
                      const accs = e.accounts || [];
                      const unmappedCnt = accs.filter((a) => !a.local_account_id).length;
                      const activeCnt = accs.filter((a) => a.sync_enabled && a.local_account_id).length;
                      return `
                      <div class="card" style="padding:13px 15px;background:var(--surface-2);border:1px solid ${e.status === "needs_relink" ? "rgba(245,158,11,0.55)" : "var(--border-subtle)"}">
                        <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px">
                          <div style="min-width:0">
                            <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap">
                              <strong style="font-size:14.5px">🏛 ${esc(e.institution_name)}</strong>
                              <span class="badge ${e.status === "active" ? "badge-green" : e.status === "needs_relink" ? "badge-amber" : "badge-red"}">${e.status === "active" ? "Connected ✓" : e.status === "needs_relink" ? "Needs Reconnect" : "Error"}</span>
                              <span class="muted" style="font-size:11.5px">${activeCnt}/${accs.length} account${accs.length === 1 ? "" : "s"} syncing</span>
                            </div>
                            ${e.last_error ? `<div style="font-size:11.5px;color:#fbbf24;margin-top:4px">${esc(e.last_error)}</div>` : ""}
                            <div style="display:flex;gap:6px;flex-wrap:wrap;margin-top:8px">
                              ${accs.map((a) => `<span class="badge ${a.local_account_id && a.sync_enabled ? "badge-neutral" : "badge-amber"}" style="font-size:11px">${a.sync_enabled && a.local_account_id ? "●" : "○"} ${esc(a.name)}${a.last_four ? ` ••••${esc(a.last_four)}` : ""}</span>`).join("") || `<span class="muted" style="font-size:11.5px">No accounts found yet.</span>`}
                            </div>
                          </div>
                          <div style="display:flex;gap:6px;flex-wrap:wrap;flex-shrink:0">
                            ${unmappedCnt ? `<button type="button" class="btn btn-primary btn-sm" data-teller-create-missing="${e.id}">+ Add ${unmappedCnt} Missing</button>` : ""}
                            <button type="button" class="btn btn-ghost btn-sm" data-teller-sync-enr="${e.id}">↻ Sync</button>
                            <button type="button" class="btn btn-ghost btn-sm" data-teller-edit-enr="${e.id}">✎ Edit</button>
                          </div>
                        </div>
                      </div>`;
                    }).join("")}
                  </div>` : `<div class="empty-state" style="padding:22px 10px">No banks added yet. Follow the 3 steps above and click <strong>＋ Add a Bank</strong>!</div>`}
                </div>
              ` : `
                <div class="card mb-16">
                  <div class="card-header">
                    <div>
                      <div class="card-title">Connection Mode &amp; Schedule (Advanced)</div>
                      <div class="card-subtitle">Stored strictly locally in <code>data/teller_local.json</code> (0600) — never synced to your server</div>
                    </div>
                  </div>
                  <form id="teller-config-form" class="form-grid">
                    <div class="form-field full">
                      <label>Connection Mode</label>
                      <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:10px">
                        <label class="card" style="padding:12px;cursor:pointer;border:1.5px solid ${mode === "direct" ? "var(--green)" : "var(--border-subtle)"};margin:0">
                          <div style="display:flex;align-items:center;gap:8px;font-weight:700;font-size:13px">
                            <input type="radio" name="teller_mode" value="direct" ${mode === "direct" ? "checked" : ""} />
                            <span>Mode A — Strict E2EE / Direct (Default)</span>
                          </div>
                          <div class="muted" style="font-size:11.5px;margin-top:5px;line-height:1.4">Zero-knowledge: desktop connects directly to <code>api.teller.io</code> with your own free Teller developer credentials and local mTLS certs. Sync server never sees tokens or transactions.</div>
                        </label>
                        <label class="card" style="padding:12px;cursor:pointer;border:1.5px solid ${mode === "proxy" ? "var(--blue)" : "var(--border-subtle)"};margin:0">
                          <div style="display:flex;align-items:center;gap:8px;font-weight:700;font-size:13px">
                            <input type="radio" name="teller_mode" value="proxy" ${mode === "proxy" ? "checked" : ""} />
                            <span>Mode B — Easy Setup / Stateless Proxy</span>
                          </div>
                          <div class="muted" style="font-size:11.5px;margin-top:5px;line-height:1.4">Easier setup (uses host's Teller cert via stateless proxy; no bank passwords or tokens are stored on the server, though transaction JSON passes through server RAM during sync).</div>
                        </label>
                      </div>
                    </div>

                    <div class="form-field full" id="teller-direct-fields" style="${mode === "direct" ? "" : "display:none"}">
                      <div class="form-grid">
                        <div class="form-field">
                          <label>TELLER_APP_ID</label>
                          <input type="text" name="direct_app_id" value="${esc(tc.direct_app_id || "")}" placeholder="app_xxxxxxxxxxxxx" autocomplete="off" />
                        </div>
                        <div class="form-field">
                          <label>TELLER_ENV</label>
                          <select name="direct_env">
                            <option value="development" ${tc.direct_env === "development" ? "selected" : ""}>development (real banks, free dev tier)</option>
                            <option value="production" ${tc.direct_env === "production" ? "selected" : ""}>production</option>
                            <option value="sandbox" ${tc.direct_env === "sandbox" ? "selected" : ""}>sandbox (test data)</option>
                          </select>
                        </div>
                        <div class="form-field">
                          <label>cert.pem Local Path ${tc.direct_cert_exists ? `<span class="badge badge-green" style="font-size:9px">Found ✓</span>` : tc.direct_cert_path ? `<span class="badge badge-red" style="font-size:9px">Missing</span>` : ""}</label>
                          <input type="text" name="direct_cert_path" value="${esc(tc.direct_cert_path || "")}" placeholder="/path/to/certificate.pem" autocomplete="off" />
                        </div>
                        <div class="form-field">
                          <label>key.pem Local Path ${tc.direct_key_exists ? `<span class="badge badge-green" style="font-size:9px">Found ✓</span>` : tc.direct_key_path ? `<span class="badge badge-red" style="font-size:9px">Missing</span>` : ""}</label>
                          <input type="text" name="direct_key_path" value="${esc(tc.direct_key_path || "")}" placeholder="/path/to/private_key.pem" autocomplete="off" />
                        </div>
                      </div>
                    </div>

                    <div class="form-field full" id="teller-proxy-fields" style="${mode === "proxy" ? "" : "display:none"}">
                      <div class="form-field">
                        <label>Stateless Proxy Server URL (blank = reuse Sync Server URL)</label>
                        <input type="url" name="proxy_server_url" value="${esc(tc.proxy_server_url || "")}" placeholder="${esc(tc.resolved_proxy_url || "https://sync.example.com")}" autocomplete="off" />
                        <div class="muted" style="font-size:11px;margin-top:3px">Active proxy target: <code>${esc(tc.resolved_proxy_url || "Not set — configure Sync Server or enter URL above")}</code></div>
                      </div>
                    </div>

                    <div class="form-field">
                      <label>Auto-Refresh Rate</label>
                      <select name="refresh_hours">
                        ${[["0", "Manual Only"], ["1", "Every 1 hour"], ["4", "Every 4 hours"], ["6", "Every 6 hours (Default)"], ["12", "Every 12 hours"], ["24", "Every 24 hours"]].map(([v, l]) => `<option value="${v}" ${rh === v ? "selected" : ""}>${l}</option>`).join("")}
                      </select>
                    </div>
                    <div class="form-field" style="justify-content:flex-end;gap:6px">
                      <label class="checkbox-row"><input type="checkbox" name="sync_on_launch" ${tc.sync_on_launch !== false ? "checked" : ""} /> Sync on App Launch</label>
                      <label class="checkbox-row"><input type="checkbox" name="sync_balances" ${tc.sync_balances ? "checked" : ""} /> Also refresh live account balances from Teller</label>
                      <label class="checkbox-row"><input type="checkbox" name="dedup_csv_overlap" ${tc.dedup_csv_overlap !== false ? "checked" : ""} /> Skip probable CSV/manual overlaps on import</label>
                    </div>

                    <div class="form-field full" style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;margin-top:6px">
                      <button type="button" class="btn btn-ghost btn-sm" id="btn-teller-test">Test Connection</button>
                      <button type="submit" class="btn btn-primary btn-sm">Save Bank Sync Settings</button>
                    </div>
                  </form>
                </div>

                <div class="card mb-16">
                  <div class="card-header">
                    <div>
                      <div class="card-title">Connected Institutions &amp; Account Mapping</div>
                      <div class="card-subtitle">Link multiple banks/cards, toggle sync per account, map to existing accounts, or auto-create missing ones.</div>
                    </div>
                    <div style="display:flex;gap:6px;flex-wrap:wrap">
                      <button type="button" class="btn btn-ghost btn-sm" id="btn-teller-match-transfers">⇄ Match Transfers</button>
                      <button type="button" class="btn btn-ghost btn-sm" id="btn-teller-manual-token" title="Paste a Teller access_token manually if Teller Connect CDN is blocked">Paste Token</button>
                    </div>
                  </div>
                  ${enrs.length ? enrs.map((e) => {
                    const accs = e.accounts || [];
                    const unmappedCnt = accs.filter((a) => !a.local_account_id).length;
                    return `
                    <div class="card" style="padding:12px 14px;margin-bottom:10px;background:var(--surface-2);border:1px solid ${e.status === "needs_relink" ? "rgba(245,158,11,0.55)" : "var(--border-subtle)"}">
                      <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;margin-bottom:8px">
                        <div>
                          <strong style="font-size:14px">🏛 ${esc(e.institution_name)}</strong>
                          <span class="badge ${e.status === "active" ? "badge-green" : e.status === "needs_relink" ? "badge-amber" : "badge-red"}" style="margin-left:6px">${esc(e.status === "needs_relink" ? "Needs Relink / 2FA" : e.status)}</span>
                          <span class="muted" style="font-size:11px;margin-left:6px">Added ${esc(String(e.created_at || "").slice(0, 10))}</span>
                        </div>
                        <div style="display:flex;gap:6px;flex-wrap:wrap">
                          ${unmappedCnt ? `<button type="button" class="btn btn-primary btn-sm" data-teller-create-missing="${e.id}">+ Create ${unmappedCnt} Missing</button>` : ""}
                          <button type="button" class="btn btn-ghost btn-sm" data-teller-edit-enr="${e.id}">✎ Edit / Relink</button>
                          <button type="button" class="btn btn-ghost btn-sm" data-teller-sync-enr="${e.id}">↻ Sync</button>
                          <button type="button" class="btn btn-danger btn-sm" data-teller-del-enr="${e.id}" data-teller-inst="${esc(e.institution_name)}">Disconnect</button>
                        </div>
                      </div>
                      ${e.last_error ? `<div class="muted" style="font-size:11.5px;color:#fbbf24;margin-bottom:8px">${esc(e.last_error)}</div>` : ""}
                      <div class="table-wrap">
                        <table style="font-size:12px">
                          <thead>
                            <tr>
                              <th>Sync</th>
                              <th>Bank Account</th>
                              <th>Type</th>
                              <th>Local LifeLedger Account</th>
                              <th>Last Synced</th>
                            </tr>
                          </thead>
                          <tbody>
                            ${accs.map((a) => `
                              <tr>
                                <td><input type="checkbox" data-teller-acc-tog="${a.id}" ${a.sync_enabled ? "checked" : ""} style="accent-color:var(--green)" /></td>
                                <td><strong>${esc(a.name)}</strong> ${a.last_four ? `<span class="muted">••••${esc(a.last_four)}</span>` : ""}</td>
                                <td class="muted">${esc(a.type)}${a.subtype ? ` / ${esc(a.subtype)}` : ""}</td>
                                <td>
                                  <div style="display:flex;gap:6px;align-items:center;flex-wrap:wrap">
                                    <select data-teller-acc-map="${a.id}" style="min-width:170px;font-size:11.5px;padding:3px 6px">
                                      <option value="">— Unmapped —</option>
                                      ${localAccs.map((la) => `<option value="${la.id}" ${String(a.local_account_id) === String(la.id) ? "selected" : ""}>${esc(la.name)} (${esc(la.type)})</option>`).join("")}
                                    </select>
                                    ${!a.local_account_id ? `<button type="button" class="btn btn-ghost btn-sm" style="padding:2px 8px;font-size:11px" data-teller-acc-create="${a.id}">+ Create Local</button>` : ""}
                                  </div>
                                </td>
                                <td class="muted num">${a.last_synced_at ? esc(a.last_synced_at.replace("T", " ")) : "—"}</td>
                              </tr>
                            `).join("") || `<tr><td colspan="5" class="muted">No accounts returned for this enrollment.</td></tr>`}
                          </tbody>
                        </table>
                      </div>
                    </div>`;
                  }).join("") : `<div class="empty-state" style="padding:20px 10px">No bank institutions connected yet. Click <strong>＋ Add a Bank</strong> above to link your first bank or credit card.</div>`}
                </div>
                ${(Array.isArray(tc.sync_history) && tc.sync_history.length) ? `
                  <details class="card mb-16">
                    <summary style="cursor:pointer;font-weight:700;font-size:13px;list-style:none">📜 Recent Bank Sync Runs (${tc.sync_history.length}, local-only metadata)</summary>
                    <div class="table-wrap" style="margin-top:10px">
                      <table style="font-size:11.5px">
                        <thead><tr><th>Time</th><th>Mode</th><th>Status</th><th>+New</th><th>Posted</th><th>CSV Skip</th><th>Transfers</th><th>Errors</th></tr></thead>
                        <tbody>
                          ${tc.sync_history.slice(0, 20).map((h) => `<tr>
                            <td class="num muted">${esc(String(h.at || "").replace("T", " "))}</td>
                            <td>${esc(h.mode || "direct")}</td>
                            <td><span class="badge ${h.status === "ok" ? "badge-green" : h.status === "partial" ? "badge-amber" : "badge-red"}" style="font-size:9px">${esc(h.status || "ok")}</span></td>
                            <td class="num">${Number(h.imported || 0)}</td>
                            <td class="num">${Number(h.updated || 0)}</td>
                            <td class="num">${Number(h.skipped_csv_overlaps || 0)}</td>
                            <td class="num">${Number(h.matched_transfers || 0)}</td>
                            <td class="num">${Number(h.errors || 0)}</td>
                          </tr>`).join("")}
                        </tbody>
                      </table>
                    </div>
                  </details>
                ` : ""}
              `}
              </details>
            `;
          })()
          : tab === "joint"
          ? (() => {
            const j = (state && state.lastData && state.lastData.joint) || { members: [], tables: [], scopes: [], finance: {}, joint_counts: {}, member_counts: {} };
            const f = j.finance || {};
            const mems = j.members || [];
            const scopes = j.scopes || [];
            const tbls = j.tables || [];
            const memById = Object.fromEntries(mems.map((m) => [String(m.id), m]));
            const enabledSet = new Set(
              String(settings.joint_enabled_modules || "jobs,accounts,transactions,subscriptions,goals,shopping_lists,reminders,routines,vehicles,notes")
                .split(",").map((s) => s.trim()).filter(Boolean)
            );
            const activeTbls = tbls.filter((t) => enabledSet.has(t.table));
            const tagTbls = activeTbls.length ? activeTbls : tbls;
            const sy = (state && state.sync) || {};
            const syncCfg = sy.config || {};
            const syncOn = settings.feature_sync_enabled !== "false";
            const signedIn = Boolean(syncCfg.has_token);
            const hhEnabled = settings.feature_joint_enabled !== "false";
            const hhMode = !hhEnabled ? "off" : (settings.household_mode || "local");
            const links = (state && state.lastData && Array.isArray(state.lastData.syncLinks)) ? state.lastData.syncLinks : [];
            const pickedMod = (state && state.jointPickerTable) || (tagTbls[0] && tagTbls[0].table) || "accounts";
            const pickedRecs = (state && state.lastData && state.lastData.jointPickerRecords && state.lastData.jointPickerRecords[pickedMod]) || [];
            const groups = [];
            const groupMap = {};
            tbls.forEach((t) => {
              const g = t.group || "Other";
              if (!groupMap[g]) { groupMap[g] = []; groups.push([g, groupMap[g]]); }
              groupMap[g].push(t);
            });
            return `
            <div class="card mb-16" style="border-left:4px solid ${hhEnabled ? "var(--green)" : "var(--border)"}">
              <div class="card-header" style="flex-wrap:wrap;gap:10px">
                <div>
                  <div class="card-title">👥 Household &amp; Shared Setup <span class="badge ${hhEnabled ? "badge-green" : "badge-neutral"}">${hhMode === "off" ? "Disabled (Solo)" : hhMode === "online" ? "Linked Online Accounts" : hhMode === "both" ? "Local + Online Linked" : "Local Household"}</span></div>
                  <div class="card-subtitle">Choose whether you use LifeLedger solo, track 2+ people inside this single account, or link separate logins on your same sync server.</div>
                </div>
                <button type="button" class="btn btn-ghost btn-sm" id="btn-joint-refresh">↻ Refresh</button>
              </div>
              <div class="grid g-4" style="gap:10px">
                ${[
                  ["off", "Solo (Off)", "Completely disables Household & hides sidebar/owner pickers. Zero data deleted."],
                  ["local", "Local Members", "Track 2+ people inside this same account. Works 100% offline, no server needed."],
                  ["online", "Online Linked", "Link separate user logins on the same Life_Ledger_Server (encrypted relay)."],
                  ["both", "Local + Online", "Use local member tags here AND link a separate online account on the server."],
                ].map(([k, lbl, dsc]) => `
                  <button type="button" class="btn ${hhMode === k ? "btn-primary" : "btn-ghost"}" style="height:auto;text-align:left;padding:10px 12px;display:flex;flex-direction:column;align-items:flex-start;gap:3px;white-space:normal" data-hh-mode="${k}">
                    <strong style="font-size:12.5px">${lbl}</strong>
                    <span style="font-size:11px;opacity:0.82;font-weight:400;line-height:1.35">${dsc}</span>
                  </button>
                `).join("")}
              </div>
            </div>

            ${hhMode === "off" ? `
              <div class="card">
                <div class="empty-state" style="padding:26px">
                  <div style="font-size:28px;margin-bottom:8px">👤</div>
                  <strong>Household &amp; Shared features are turned off.</strong>
                  <div class="muted mt-8" style="font-size:12.5px">LifeLedger is in clean Solo mode — no owner pickers or split tags appear anywhere. Your existing members &amp; tags are safely preserved if you ever turn it back on above.</div>
                </div>
              </div>
            ` : `
            ${(hhMode === "local" || hhMode === "both") ? `
            <div class="card mb-16" style="border-left:4px solid var(--green)">
              <div class="card-header">
                <div>
                  <div class="card-title">🏠 Local Household Members <span class="badge badge-neutral">${mems.length} Member${mems.length === 1 ? "" : "s"}</span></div>
                  <div class="card-subtitle">Profiles stored inside this account (works completely offline). When an expense or bill is marked <strong>Shared (Split)</strong>, the split % below calculates each person's share.</div>
                </div>
              </div>
              <div class="grid g-4 mb-16">
                <div class="kpi-card"><div class="kpi-label">Shared Net Worth</div><div class="kpi-value num">${money(f.joint_net || 0)}</div><div class="kpi-meta">${f.joint_accounts || 0} shared account(s)</div></div>
                <div class="kpi-card"><div class="kpi-label">Shared Monthly Bills</div><div class="kpi-value num neg">${money(f.joint_bills_monthly || 0)}</div><div class="kpi-meta">${f.joint_bills_count || 0} active shared bill(s)</div></div>
                <div class="kpi-card"><div class="kpi-label">30d Shared Spending</div><div class="kpi-value num">${money(f.joint_spend_30d || 0)}</div><div class="kpi-meta">Your share ${money(f.primary_share_spend_30d || 0)} • Other ${money(f.partner_share_spend_30d || 0)}</div></div>
                <div class="kpi-card"><div class="kpi-label">Total Shared Items</div><div class="kpi-value num">${j.total_joint_items || 0}</div><div class="kpi-meta">${mems.length} member(s) • ${(j.joint_counts && j.joint_counts.jobs) || 0} shared job(s)</div></div>
              </div>
              <form id="joint-add-member-form" style="display:flex;gap:8px;flex-wrap:wrap;align-items:end;margin-bottom:12px">
                <div class="form-field" style="width:54px"><label>Icon</label><input class="input" name="emoji" value="👤" style="text-align:center" /></div>
                <div class="form-field" style="flex:1;min-width:150px"><label>Member Name</label><input class="input" name="name" required placeholder="e.g. Alex, Jordan" /></div>
                <div class="form-field" style="width:130px"><label>Role</label><select class="input" name="role"><option>Owner</option><option selected>Partner</option><option>Family</option><option>Roommate</option></select></div>
                <div class="form-field" style="width:110px"><label>Default Split %</label><input class="input" type="number" min="0" max="100" step="1" name="default_split_pct" value="50" /></div>
                <div class="form-field" style="width:56px"><label>Color</label><input type="color" name="color" value="#3b82f6" style="height:38px;padding:2px;width:100%" /></div>
                <button type="submit" class="btn btn-primary btn-sm" style="height:38px">+ Add Member</button>
              </form>
              <div style="display:flex;gap:8px;flex-wrap:wrap">
                ${mems.length ? mems.map((m) => `
                  <span style="display:inline-flex;align-items:center;gap:6px;padding:6px 10px;border-radius:999px;background:var(--surface-2);border:1px solid ${esc(m.color || "var(--border)")};font-size:12.5px">
                    <span style="width:8px;height:8px;border-radius:999px;background:${esc(m.color || "#3b82f6")};display:inline-block"></span>
                    <span>${esc(m.emoji || "👤")} <strong>${esc(m.name)}</strong>${m.is_primary ? " <span class=\"muted\" style=\"font-size:10px\">(You)</span>" : ""}</span>
                    <span class="badge badge-neutral">${esc(m.role)} • ${m.default_split_pct}%${(j.member_counts && j.member_counts[String(m.id)]) ? ` • ${j.member_counts[String(m.id)]} assigned` : ""}</span>
                    <button type="button" class="btn btn-ghost btn-xs" style="border:none;padding:0 4px" data-joint-edit-mem="${esc(m.id)}" title="Edit member">✎</button>
                    <button type="button" class="btn btn-ghost btn-xs" style="border:none;padding:0 4px" data-joint-del-mem="${esc(m.id)}" title="Remove member">×</button>
                  </span>
                `).join("") : `<span class="muted" style="font-size:12.5px">No local members added yet — add 2+ people above and an <strong>Assign To / Owner</strong> picker appears across Jobs, Accounts, Bills &amp; Transactions!</span>`}
              </div>
            </div>

            <div class="card mb-16">
              <div class="card-header">
                <div>
                  <div class="card-title">🏷 Assign Items (Shared, Just Me, or Specific Member)</div>
                  <div class="card-subtitle">Pick a module to browse real named items — no guessing ID numbers.</div>
                </div>
              </div>
              <form id="joint-scope-form" style="display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:8px;align-items:end">
                <div class="form-field"><label>Module</label><select class="input" id="joint-scope-module" name="table_name">${tagTbls.map((t) => `<option value="${esc(t.table)}" ${t.table === pickedMod ? "selected" : ""}>${esc(t.label)}</option>`).join("")}</select></div>
                <div class="form-field"><label>Item</label><select class="input" id="joint-scope-record" name="record_id">${pickedRecs.length ? pickedRecs.map((r) => `<option value="${r.id}">${esc(r.label)}${r.sub ? ` (${esc(r.sub)})` : ""}</option>`).join("") : `<option value="">No items in module yet</option>`}</select></div>
                <div class="form-field"><label>Ownership</label><select class="input" id="joint-scope-kind" name="scope"><option value="joint">Shared (Split)</option><option value="personal">Just Me (Personal)</option><option value="member">Specific Member</option></select></div>
                <div class="form-field" id="joint-scope-mem-wrap"><label>Member</label><select class="input" name="member_id"><option value="">— Pick Member —</option>${mems.map((m) => `<option value="${m.id}">${esc(m.emoji || "👤")} ${esc(m.name)}</option>`).join("")}</select></div>
                <div class="form-field"><label>Your Share %</label><input class="input" type="number" min="0" max="100" step="1" name="split_pct" value="50" /></div>
                <button type="submit" class="btn btn-primary btn-sm" style="height:38px" ${pickedRecs.length ? "" : "disabled"}>Save Assignment</button>
              </form>
              ${scopes.length ? `
                <div class="table-wrap mt-12">
                  <table><thead><tr><th>Module</th><th>Item</th><th>Owner / Sharing</th><th>Share %</th><th class="right">Action</th></tr></thead>
                  <tbody>${scopes.slice(0, 80).map((s) => {
                    const mm = s.member_id != null ? memById[String(s.member_id)] : null;
                    const scopeLbl = s.scope === "member" && mm ? `${mm.emoji || "👤"} ${mm.name}` : s.scope === "joint" ? "Shared (Split)" : "Just Me (Personal)";
                    return `<tr><td><strong>${esc(s.table_name)}</strong></td><td>${esc(s.record_label || ("#" + s.record_id))}</td><td><span class="badge ${s.scope === "joint" ? "badge-green" : s.scope === "member" ? "badge-blue" : "badge-neutral"}">${esc(scopeLbl)}</span></td><td class="mono">${esc(s.split_pct)}%</td>
                    <td class="right"><button type="button" class="btn btn-ghost btn-xs" data-joint-clr="${esc(s.table_name)}|${esc(s.record_id)}">Remove</button></td></tr>`;
                  }).join("")}
                  </tbody></table>
                </div>` : `<div class="muted mt-12" style="font-size:12px">No items tagged yet. Select a module and item above to tag it as Shared, Just Me, or assign it to a member!</div>`}
            </div>

            <div class="card mb-16">
              <div class="card-header" style="flex-wrap:wrap;gap:8px">
                <div>
                  <div class="card-title">🧩 Enabled Modules for Member Assignment</div>
                  <div class="card-subtitle">Pick exactly which areas show ownership/split pickers when adding or editing records.</div>
                </div>
                <div style="display:flex;gap:6px">
                  <button type="button" class="btn btn-ghost btn-xs" id="btn-joint-mods-core">Core Money &amp; Jobs</button>
                  <button type="button" class="btn btn-ghost btn-xs" id="btn-joint-mods-all">Enable All</button>
                </div>
              </div>
              <form id="joint-modules-form">
                <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:10px">
                  ${groups.map(([gName, items]) => `
                    <div style="background:var(--surface-2);border:1px solid var(--border-subtle);border-radius:10px;padding:10px">
                      <div style="font-size:11px;font-weight:700;text-transform:uppercase;letter-spacing:0.05em;opacity:0.75;margin-bottom:6px">${esc(gName)}</div>
                      <div style="display:grid;gap:6px">
                        ${items.map((t) => `<label class="checkbox-row" style="font-size:12px"><input type="checkbox" class="joint-mod-cb" value="${esc(t.table)}" ${enabledSet.has(t.table) ? "checked" : ""} /> ${esc(t.label)}</label>`).join("")}
                      </div>
                    </div>
                  `).join("")}
                </div>
                <div style="display:flex;justify-content:flex-end;margin-top:12px">
                  <button type="submit" class="btn btn-primary btn-sm">Save Enabled Modules</button>
                </div>
              </form>
            </div>
            ` : ""}

            ${(hhMode === "online" || hhMode === "both") ? `
            <div class="card" style="border-left:4px solid var(--blue)">
              <div class="card-header" style="flex-wrap:wrap;gap:8px">
                <div>
                  <div class="card-title">🔗 Linked Online Accounts (Same Sync Server)</div>
                  <div class="card-subtitle">Link two <strong>separate user logins</strong> on the same <strong>Life_Ledger_Server</strong>. Both accounts stay private &amp; zero-knowledge encrypted — the server only relays link status &amp; opaque ciphertext.</div>
                </div>
                ${syncOn && signedIn ? `<button type="button" class="btn btn-ghost btn-sm" id="btn-joint-links-refresh">↻ Refresh Links</button>` : ""}
              </div>
              ${!syncOn
                ? `<div class="muted" style="font-size:12.5px">Cloud E2EE Sync is currently turned off in <strong>Settings → General &amp; Hub</strong>. Enable Sync to link separate online logins (or switch to <strong>Local Members</strong> above to stay 100% offline).</div>`
                : !signedIn
                ? `<div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px">
                    <span class="muted" style="font-size:12.5px">Sign in to your sync server first to send or accept link requests with another user login.</span>
                    <button type="button" class="btn btn-primary btn-sm" data-settings-tab="online_account">Open Online Account →</button>
                  </div>`
                : `
                  <div class="muted mb-12" style="font-size:11.5px">Signed in as <strong>${esc(syncCfg.username || (sy.me && sy.me.username) || "you")}</strong> on <code>${esc(syncCfg.server_url || "")}</code>. Ask your partner for their exact username on this same server.</div>
                  <form id="joint-link-req-form" style="display:flex;gap:8px;flex-wrap:wrap;align-items:end;margin-bottom:12px">
                    <div class="form-field" style="flex:1;min-width:190px"><label>Partner Sync Username</label><input class="input" name="username" required placeholder="e.g. partner_user" /></div>
                    <button type="submit" class="btn btn-primary btn-sm" style="height:38px">+ Send Link Request</button>
                  </form>
                  ${links.length
                    ? links.map((l) => `
                        <div class="list-row">
                          <div>
                            <strong>${esc(l.partner_username || l.username || "User")}</strong>
                            <span class="badge ${l.status === "accepted" ? "badge-green" : l.status === "revoked" || l.status === "rejected" ? "badge-neutral" : "badge-amber"}" style="margin-left:6px">${esc(l.status || "pending")}</span>
                            <span class="muted" style="font-size:11.5px;margin-left:6px">${l.direction === "incoming" ? "Incoming request" : l.direction === "outgoing" ? "Sent by you" : esc(l.direction || "")}</span>
                          </div>
                          <div style="display:flex;gap:6px">
                            ${l.status === "pending" && l.direction === "incoming" ? `<button type="button" class="btn btn-primary btn-xs" data-joint-link-act="accept|${esc(l.id)}">Accept</button><button type="button" class="btn btn-ghost btn-xs" data-joint-link-act="reject|${esc(l.id)}">Decline</button>` : ""}
                            ${l.status !== "revoked" && l.status !== "rejected" ? `<button type="button" class="btn btn-danger btn-xs" data-joint-link-act="revoke|${esc(l.id)}">Revoke</button>` : ""}
                          </div>
                        </div>`).join("")
                    : `<div class="muted" style="font-size:12px">No linked online accounts yet. Enter a partner's username on your sync server above or click <strong>↻ Refresh Links</strong>.</div>`}
                `}
            </div>` : ""}
            `}`;
          })()
          : tab === "protected"
          ? (() => {
            const lkData = (state && state.lastData && state.lastData.locks) || { locks: [], settings: {}, tables: [] };
            const lkCfg = lkData.settings || {};
            const lockedTables = lkCfg.locked_tables || {};
            const tablesList = lkData.tables || [];
            const lockRows = lkData.locks || [];
            const todayIso = new Date().toISOString().slice(0, 10);
            return `
            <div class="card" style="margin-bottom:14px">
              <div class="card-header">
                <div>
                  <div class="card-title">🔒 Protected Data <span class="badge badge-green">Prevent Overwrites</span></div>
                  <div class="muted" style="font-size:12px">Lock specific records, entire dates (like a verified work shift), or whole data types so imports, schedule rebuilds, edits, or deletes can't accidentally overwrite them until you unlock them.</div>
                </div>
                <button type="button" class="btn btn-ghost btn-sm" id="btn-prot-refresh">↻ Refresh</button>
              </div>
              <form id="prot-rules-form" style="display:flex;flex-direction:column;gap:10px">
                <label class="toggle-row" style="display:flex;gap:9px;align-items:center;cursor:pointer">
                  <input type="checkbox" id="prot-auto-shifts" ${lkCfg.auto_protect_actual_shifts !== false ? "checked" : ""} />
                  <span><strong>Auto-protect actual shift times</strong> <span class="muted" style="font-size:12px">— When you enter actual shift hours in Daily Check-In, lock that day so schedule rebuilds or re-imports never overwrite it.</span></span>
                </label>
                <label class="toggle-row" style="display:flex;gap:9px;align-items:center;cursor:pointer">
                  <input type="checkbox" id="prot-auto-tx" ${lkCfg.auto_protect_imported_tx ? "checked" : ""} />
                  <span><strong>Auto-protect imported bank transactions</strong> <span class="muted" style="font-size:12px">— Newly imported CSV/OFX transactions start locked against edits or deletes.</span></span>
                </label>
                <label class="toggle-row" style="display:flex;gap:9px;align-items:center;cursor:pointer">
                  <input type="checkbox" id="prot-auto-act" ${lkCfg.auto_protect_imported_activity ? "checked" : ""} />
                  <span><strong>Auto-protect imported runs, disc golf &amp; Spark logs</strong> <span class="muted" style="font-size:12px">— Flag imported activity logs as protected by default.</span></span>
                </label>
                <div style="border-top:1px solid var(--border-subtle);padding-top:10px">
                  <div style="font-size:12px;font-weight:700;margin-bottom:8px">Protect Entire Data Types (Blocks Edits, Deletes &amp; Bulk Imports)</div>
                  <div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(195px,1fr));gap:6px">
                    ${tablesList.map((t) => `
                      <label style="display:flex;gap:7px;align-items:center;padding:6px 9px;border-radius:8px;background:var(--surface-2);border:1px solid var(--border-subtle);font-size:12px;cursor:pointer">
                        <input type="checkbox" class="prot-tbl-cb" value="${esc(t.table)}" ${lockedTables[t.table] ? "checked" : ""} />
                        <span>${esc(t.label)}</span>
                      </label>
                    `).join("")}
                  </div>
                </div>
                <div style="display:flex;justify-content:flex-end">
                  <button type="submit" class="btn btn-primary btn-sm">💾 Save Protection Rules</button>
                </div>
              </form>
            </div>

            <div class="card" style="margin-bottom:14px">
              <div class="card-header">
                <div>
                  <div class="card-title">➕ Lock a Date or Specific Item</div>
                  <div class="muted" style="font-size:12px">Example: lock <strong>Work Shifts</strong> on a date after verifying your hours so nothing else overwrites that day.</div>
                </div>
              </div>
              <form id="prot-add-form" style="display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:9px;align-items:end">
                <div class="field">
                  <label>Data Type</label>
                  <select class="input" name="table_name" id="prot-add-tbl">
                    ${tablesList.map((t) => `<option value="${esc(t.table)}">${esc(t.label)}</option>`).join("")}
                  </select>
                </div>
                <div class="field">
                  <label>Lock Mode</label>
                  <select class="input" name="scope" id="prot-add-scope">
                    <option value="date">Entire Date</option>
                    <option value="record">Single Item ID</option>
                  </select>
                </div>
                <div class="field" id="prot-add-date-wrap">
                  <label>Date</label>
                  <input class="input" type="date" name="lock_date" value="${todayIso}" />
                </div>
                <div class="field hidden" id="prot-add-id-wrap">
                  <label>Item ID #</label>
                  <input class="input" type="number" min="1" name="record_id" placeholder="e.g. 42" />
                </div>
                <div class="field">
                  <label>Reason (optional)</label>
                  <input class="input" name="reason" placeholder="e.g. Verified shift hours" />
                </div>
                <button type="submit" class="btn btn-primary btn-sm" style="height:38px">🔒 Lock Now</button>
              </form>
            </div>

            <div class="card">
              <div class="card-header">
                <div>
                  <div class="card-title">Currently Locked Items &amp; Dates <span class="badge ${lockRows.length ? "badge-green" : "badge-neutral"}">${lockRows.length}</span></div>
                  <div class="muted" style="font-size:12px">Unlock any entry here to make it editable or replaceable again.</div>
                </div>
              </div>
              ${lockRows.length ? `
                <div class="table-wrap">
                  <table class="table">
                    <thead><tr><th>Data Type</th><th>Scope</th><th>Target</th><th>Reason</th><th>Source</th><th style="text-align:right">Action</th></tr></thead>
                    <tbody>
                      ${lockRows.map((r) => `
                        <tr>
                          <td><strong>${esc(r.label || r.table_name)}</strong></td>
                          <td><span class="badge ${r.scope === "date" ? "badge-amber" : "badge-blue"}">${esc(r.scope)}</span></td>
                          <td class="mono">${r.scope === "date" ? esc(r.lock_date) : "#" + esc(r.record_id)}</td>
                          <td class="muted">${esc(r.reason || "")}</td>
                          <td><span class="badge badge-neutral">${esc(r.source || "manual")}</span></td>
                          <td style="text-align:right"><button type="button" class="btn btn-ghost btn-xs" data-prot-unlock="${esc(r.id)}">🔓 Unlock</button></td>
                        </tr>
                      `).join("")}
                    </tbody>
                  </table>
                </div>
              ` : `<div class="muted" style="font-size:12.5px">No individual records or dates are locked yet. Actual shift times entered in Daily Check-In will appear here automatically.</div>`}
            </div>
            `;
          })()
          : tab === "lockdown"
          ? (() => {
            const ld = (state && state.lastData && state.lastData.lockdown) || {};
            const sy = (state && state.sync) || {};
            const syCfg = sy.config || {};
            const syMe = sy.me || null;
            const sySignedIn = Boolean(syCfg.has_token);
            const syModeA = sySignedIn && syMe && syMe.auth_mode === "single_password";
            const syUnlocked = Boolean(window.PulseSyncCrypto && window.PulseSyncCrypto.isUnlocked());
            const canUseAccountKey = syModeA && syUnlocked;
            const ldKeySrc = ld.key_source || settings.lockdown_key_source || (canUseAccountKey ? "account_dek" : "passphrase");
            const groups = ld.groups || {
              finance: { label: "Finance & Wealth", desc: "Accounts, transactions, snapshots, budgets, goals, credit & subs", table_count: 12 },
              income: { label: "Income, Jobs & Spark", desc: "Jobs, W-2 paystubs, work shifts & Walmart Spark", table_count: 4 },
              school: { label: "School & Assignments", desc: "Semesters, courses, costs, aid & assignments", table_count: 5 },
              life: { label: "Life, Vehicles & Notes", desc: "Vehicles, maintenance, records, upkeep, appointments, notes & reminders", table_count: 10 },
              hobbies: { label: "Hobbies & Health", desc: "Disc golf, wellness, running log & daily check-ins", table_count: 9 },
              calendar: { label: "Synced External Calendars", desc: "iCloud/Google/Outlook/Canvas .ics feeds & events", table_count: 2 },
            };
            const curScopes = new Set(ld.scopes || (settings.lockdown_scopes || "finance,income,school,life,hobbies,calendar").split(",").map((x) => x.trim()).filter(Boolean));
            return `
        <div class="grid g-2 mb-16">
          <div class="card" style="border-left:4px solid var(--green)">
            <div class="card-header">
              <div>
                <div class="card-title">🛡️ Lockdown Ledger</div>
                <div class="card-subtitle">Encrypts selected personal data with <strong>AES-256-GCM</strong> and scrubs plaintext rows from SQLite while locked</div>
              </div>
              <span class="badge ${ld.active ? "badge-amber" : "badge-green"}">${ld.active ? "Locked" : "Unlocked"}</span>
            </div>
            <div class="vault-security-banner ${syModeA ? "secure" : "info"} mb-12" style="margin-top:0;font-size:12px;line-height:1.45">
              <span>${syModeA ? "🔗" : "🔐"}</span>
              <div>
                ${syModeA
                  ? `<strong>Mode A (Single-Password) Active:</strong> Your Online Account password doubles as your vault key. Lockdown Ledger can use your active Online Account key so it <strong>auto-unlocks automatically</strong> when you sign in (no separate passphrase prompt).`
                  : sySignedIn
                  ? `<strong>Mode B (Two-Password) Active:</strong> Because your Online Account uses a separate Master Passphrase, Lockdown Ledger will <strong>always require a separate passphrase</strong> unless you opt in to "Remember unlock key on this computer" below.`
                  : `<strong>Local-Only Mode:</strong> Sign in with a Mode A Online Account in <button type="button" class="link-btn" data-settings-tab="online_account">Online Account</button> if you want single-password auto-unlock, or lock with a separate local passphrase below.`}
              </div>
            </div>
            <form id="lockdown-engage-form" style="display:flex;flex-direction:column;gap:11px">
              ${canUseAccountKey ? `
                <div class="form-field">
                  <label>Lockdown Encryption Key Source</label>
                  <div style="display:flex;flex-direction:column;gap:6px">
                    <label class="checkbox-row" style="font-size:12.5px;gap:8px;padding:8px 10px;background:var(--surface-2);border:1px solid var(--border-subtle);border-radius:9px">
                      <input type="radio" name="key_source" value="account_dek" ${ldKeySrc === "account_dek" ? "checked" : ""} />
                      <span><strong>Use Online Account Vault Key (Recommended for Mode A)</strong> — auto-unlocks whenever your Online Account is unlocked</span>
                    </label>
                    <label class="checkbox-row" style="font-size:12.5px;gap:8px;padding:8px 10px;background:var(--surface-2);border:1px solid var(--border-subtle);border-radius:9px">
                      <input type="radio" name="key_source" value="passphrase" ${ldKeySrc !== "account_dek" ? "checked" : ""} />
                      <span><strong>Use a Separate Lockdown Passphrase / PIN</strong> — extra independent lock prompt</span>
                    </label>
                  </div>
                </div>
              ` : `<input type="hidden" name="key_source" value="passphrase" />`}
              <div id="ld-custom-pass-wrap" style="${canUseAccountKey && ldKeySrc === "account_dek" ? "display:none" : "display:flex;flex-direction:column;gap:11px"}">
                <div class="form-field">
                  <label>Lockdown Passphrase (recommended) or PIN (min 4 chars)</label>
                  <input type="password" name="secret" id="ld-secret-inp" placeholder="e.g. Summit-Quartz-Cedar-88!" minlength="4" ${canUseAccountKey && ldKeySrc === "account_dek" ? "" : "required"} autocomplete="new-password" />
                  <div class="vault-strength-bar"><div class="vault-strength-fill weak" id="ld-secret-meter" style="width:0%"></div></div>
                  <div class="muted" id="ld-secret-fb" style="font-size:11px;margin-top:3px">Enter a passphrase to see strength. Never stored anywhere on disk.</div>
                </div>
                <div class="form-field">
                  <label>Confirm Passphrase / PIN</label>
                  <input type="password" name="confirm" id="ld-confirm-inp" minlength="4" ${canUseAccountKey && ldKeySrc === "account_dek" ? "" : "required"} autocomplete="new-password" />
                </div>
                <label class="checkbox-row" style="font-size:12.5px;gap:8px">
                  <input type="checkbox" name="remember_key" id="ld-remember-engage" checked />
                  <span>Remember unlock key on this computer (skip prompt on next restart)</span>
                </label>
              </div>
              <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap">
                <button type="button" class="btn btn-ghost btn-sm" id="btn-ld-forget-key">Forget Saved Key</button>
                <button type="submit" class="btn btn-primary" id="btn-engage-lockdown">🔒 Encrypt &amp; Engage Lockdown</button>
              </div>
            </form>
            <div class="vault-security-banner warn" style="margin-top:12px">
              <span>⚠️</span>
              <div><strong>Zero-Knowledge Warning:</strong> ${canUseAccountKey && ldKeySrc === "account_dek" ? "When linked to your Online Account key, your account password (or 32-char Recovery Key) unlocks Lockdown Ledger automatically in RAM." : "Your passphrase lives only in RAM during encryption/decryption. If you forget it, locked data in <code>data/lockdown_ledger.enc</code> <strong>cannot be recovered</strong>."} Safe &amp; Vault + Passwords stay independently encrypted.</div>
            </div>
          </div>

          <div class="card">
            <div class="card-header">
              <div>
                <div class="card-title">Advanced: Customize Encrypted Data</div>
                <div class="card-subtitle">Pick exactly which sections get encrypted &amp; scrubbed on Lockdown</div>
              </div>
              <div style="display:flex;gap:6px">
                <button type="button" class="btn btn-ghost btn-sm" id="ld-preset-all">All Data</button>
                <button type="button" class="btn btn-ghost btn-sm" id="ld-preset-money">Finance Only</button>
              </div>
            </div>
            <form id="lockdown-scopes-form" style="display:flex;flex-direction:column;gap:8px">
              ${Object.entries(groups).map(([gk, gv]) => `
                <label style="display:flex;align-items:flex-start;gap:9px;padding:9px 11px;background:var(--surface-2);border:1px solid var(--border-subtle);border-radius:9px;cursor:pointer">
                  <input type="checkbox" class="ld-scope-cb" value="${gk}" ${curScopes.has(gk) ? "checked" : ""} style="margin-top:3px;accent-color:var(--green)" />
                  <div>
                    <div style="font-weight:700;font-size:13px">${esc(gv.label)} <span class="muted" style="font-weight:400;font-size:11px">(${gv.table_count} tables)</span></div>
                    <div class="muted" style="font-size:11.5px">${esc(gv.desc)}</div>
                  </div>
                </label>
              `).join("")}
              <div style="display:flex;justify-content:flex-end;margin-top:6px">
                <button type="submit" class="btn btn-ghost btn-sm">Save Scope Selection</button>
              </div>
            </form>
          </div>
        </div>
        `;
          })()
          : tab === "online_account"
          ? (() => {
            const sy = (state && state.sync) || {};
            const cfg = sy.config || {};
            const me = sy.me || null;
            const unlocked = Boolean(window.PulseSyncCrypto && window.PulseSyncCrypto.isUnlocked());
            const signedIn = Boolean(cfg.has_token);
            const isAdmin = signedIn && ((me && me.role === "admin") || cfg.user_role === "admin");
            const isSingle = Boolean(me && me.auth_mode === "single_password");
            const devices = sy.devices || [];
            const fmtBytes = (b) => {
              const n = Number(b || 0);
              if (n >= 1048576) return `${(n / 1048576).toFixed(2)} MB`;
              if (n >= 1024) return `${(n / 1024).toFixed(1)} KB`;
              return `${n} B`;
            };
            return `
        <div class="vault-security-banner secure mb-16" style="margin-top:0">
          <span>👤</span>
          <div style="display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap;width:100%">
            <div>
              <strong>Online Account (Cloud Identity)</strong> — Controls your server login, Password Mode (auto-login vs. separate master passphrase), 2FA, Recovery Key, and active devices. To add local household members OR link a second online account on this server, open <button type="button" class="link-btn" data-settings-tab="joint">Household &amp; Shared</button>.
            </div>
            <button type="button" class="btn btn-ghost btn-sm" data-settings-tab="sync">Open Sync &amp; Cloud →</button>
          </div>
        </div>

        ${sy.pendingMessage ? `<div class="vault-security-banner warn mb-16" style="margin-top:0"><span>⏳</span><div>${esc(sy.pendingMessage)}</div></div>` : ""}
        ${sy.lastError ? `<div class="vault-security-banner danger mb-16" style="margin-top:0"><span>⚠️</span><div>${esc(sy.lastError)}</div></div>` : ""}

        <div class="grid g-2 mb-16">
          <div class="card">
            <div class="card-header">
              <div>
                <div class="card-title">1. Sync Server &amp; Account Login</div>
                <div class="card-subtitle">Self-hosted home server (e.g. Cloudflare Tunnel / Caddy HTTPS)</div>
              </div>
              ${signedIn
                ? `<span class="badge badge-green">Signed In (${esc(cfg.username || (me && me.username) || "user")})</span>`
                : `<span class="badge badge-neutral">Not Signed In</span>`}
            </div>
            <form id="sync-server-form" class="form-grid">
              <div class="form-field full">
                <label>Sync Server URL</label>
                <input name="server_url" id="sync-server-url" value="${esc(cfg.server_url || "")}" placeholder="https://sync.yourdomain.com or http://127.0.0.1:8750" />
              </div>
              <div class="form-field full">
                <label>This Device Name</label>
                <input name="device_name" value="${esc(cfg.device_name || "")}" placeholder="My Desktop" />
              </div>
              <div class="form-field full" style="display:flex;flex-direction:row;gap:8px;flex-wrap:wrap;align-items:center">
                <button type="submit" class="btn btn-primary btn-sm">Save Server</button>
                <button type="button" class="btn btn-ghost btn-sm" id="btn-sync-test">↻ Test Connection</button>
                ${sy.health ? `<span class="badge badge-green" style="font-size:10px">Online • ${esc(sy.health.version || "v1")}</span>` : ""}
              </div>
            </form>

            ${!signedIn ? `
              <hr style="border:none;border-top:1px solid var(--border-subtle);margin:14px 0" />
              <div style="display:flex;gap:6px;margin-bottom:10px">
                <button type="button" class="btn btn-sm ${(sy.authMode || "login") === "login" ? "btn-primary" : "btn-ghost"}" data-sync-auth-mode="login">Sign In</button>
                <button type="button" class="btn btn-sm ${sy.authMode === "register" ? "btn-primary" : "btn-ghost"}" data-sync-auth-mode="register">Request Account</button>
              </div>
              <form id="sync-auth-form" class="form-grid">
                <div class="form-field">
                  <label>Username</label>
                  <input name="username" required autocomplete="username" placeholder="dylan" />
                </div>
                <div class="form-field">
                  <label>${sy.authMode === "register" && sy.regVaultMode === "single_password" ? "Password (Login + Auto-Unlock)" : "Account Password (server login)"}</label>
                  <input type="password" name="password" required minlength="8" autocomplete="${sy.authMode === "register" ? "new-password" : "current-password"}" placeholder="Min 8 chars" />
                </div>
                ${sy.authMode === "register" ? `
                  <div class="form-field full">
                    <label>Email (optional — for 2FA &amp; password reset)</label>
                    <input type="email" name="email" autocomplete="email" placeholder="you@example.com" />
                  </div>
                  <div class="form-field full">
                    <label>Password Mode</label>
                    <select name="auth_mode" id="sync-reg-vault-mode">
                      <option value="two_password" ${(sy.regVaultMode || "two_password") === "two_password" ? "selected" : ""}>Mode B — Two-Password Mode (Separate Login &amp; Master Passphrase — Default)</option>
                      <option value="single_password" ${sy.regVaultMode === "single_password" ? "selected" : ""}>Mode A — Single-Password Mode (Auto-Unlocks Vault &amp; Lockdown Ledger)</option>
                    </select>
                  </div>
                  <div class="form-field full" id="sync-reg-mode-a-warn" style="${sy.regVaultMode === "single_password" ? "" : "display:none"}">
                    <div class="vault-security-banner warn" style="margin:0;font-size:11.5px;line-height:1.45">
                      <span>⚠️</span>
                      <div>Convenient one-step login &amp; auto-unlock (also unlocks Lockdown Ledger if linked). Risk: if your login password is compromised, your vault is too (2FA strongly recommended). Email resets still cannot recover your vault without your Recovery Key.</div>
                    </div>
                  </div>
                ` : ""}
                <div class="form-field full">
                  <button type="submit" class="btn btn-primary btn-sm" style="width:100%;justify-content:center">
                    ${sy.authMode === "register" ? "Request Account (Admin Approval Required)" : "Sign In to Online Account"}
                  </button>
                </div>
              </form>
              <div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:8px">
                <button type="button" class="btn btn-ghost btn-sm" id="btn-sync-open-email-reset">🔑 Forgot Password? (Email Reset)</button>
              </div>
              <div class="muted mt-8" style="font-size:11px;line-height:1.4">
                ${sy.authMode === "register" && sy.regVaultMode === "single_password"
                  ? "In <strong>Single-Password Mode</strong>, your device derives separate <code>auth_hash</code> and <code>vault_key</code> via PBKDF2 + HKDF. Your plaintext password is <strong>never sent to the server</strong>."
                  : "Your <strong>account password</strong> authenticates with the server. First account on a fresh server becomes approved Admin; later sign-ups stay <strong>Pending</strong> until approved."}
              </div>
            ` : `
              <hr style="border:none;border-top:1px solid var(--border-subtle);margin:14px 0" />
              <div class="list-row"><span class="secondary">Account / Role</span><strong>${esc(cfg.username || "")} <span class="badge ${isAdmin ? "badge-blue" : "badge-neutral"}" style="font-size:9.5px">${esc((me && me.role) || cfg.user_role || "user")}</span></strong></div>
              <div class="list-row"><span class="secondary">Storage Used</span><strong class="num">${me ? `${fmtBytes(me.storage_bytes)} / ${fmtBytes(me.quota_bytes)}` : "—"}</strong></div>
              <div class="list-row"><span class="secondary">Server Latest Rev</span><strong class="num">rev ${me ? esc(me.latest_rev) : esc(cfg.last_rev || 0)}</strong></div>
              <div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:10px">
                <button type="button" class="btn btn-ghost btn-sm" id="btn-sync-refresh">↻ Refresh Account</button>
                <button type="button" class="btn btn-danger btn-sm" id="btn-sync-logout">Sign Out This Device</button>
              </div>
            `}
          </div>

          <div class="card">
            <div class="card-header">
              <div>
                <div class="card-title">2. Password Mode &amp; Auto-Unlock Policy</div>
                <div class="card-subtitle">Controls whether E2EE Sync &amp; Lockdown Ledger auto-unlock on sign-in</div>
              </div>
              <span class="badge ${isSingle ? "badge-amber" : "badge-green"}">${isSingle ? "Mode A • Single" : "Mode B • Separate"}</span>
            </div>
            ${!signedIn ? `
              <div class="empty-state" style="padding:18px">Sign in on the left to manage your Password Mode, Recovery Key, and auto-unlock behavior.</div>
            ` : `
              <div class="vault-security-banner ${isSingle ? "warn" : "secure"} mb-12" style="margin-top:0;font-size:12px;line-height:1.45">
                <span>${isSingle ? "⚡" : "🛡"}</span>
                <div>
                  ${isSingle
                    ? "<strong>Single-Password Mode (Mode A):</strong> Your Online Account password automatically unlocks your E2EE vault <strong>and</strong> any account-linked Lockdown Ledger container — zero extra passphrase prompts on sign-in. <em>2FA is strongly recommended.</em>"
                    : "<strong>Two-Password Mode (Mode B):</strong> Your Online Account password signs you in only. Your E2EE vault and Lockdown Ledger still require your <strong>separate Master Passphrase</strong> (unless you save a non-extractable key handle on this computer)."}
                </div>
              </div>
              <div class="list-row"><span class="secondary">Vault Status</span><strong class="${unlocked ? "pos" : ""}">${unlocked ? "Unlocked in RAM" : "Locked"}</strong></div>
              <div class="list-row"><span class="secondary">Lockdown Ledger Mode</span><strong>${isSingle ? "Auto-unlock eligible" : "Separate passphrase required"}</strong></div>
              <div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:12px">
                <button type="button" class="btn btn-primary btn-sm" id="btn-sync-switch-mode" ${!unlocked ? "disabled title='Unlock E2EE vault first'" : ""}>⇄ Switch to ${isSingle ? "Two-Password Mode (Mode B)" : "Single-Password Mode (Mode A)"}</button>
                <button type="button" class="btn btn-ghost btn-sm" data-settings-tab="lockdown">🛡 Configure Lockdown</button>
                <button type="button" class="btn btn-ghost btn-sm" id="btn-sync-regen-recovery" ${!unlocked ? "disabled" : ""}>🛟 New Recovery Key</button>
                <button type="button" class="btn btn-ghost btn-sm" id="btn-sync-open-recover">Use Recovery Key</button>
                <button type="button" class="btn btn-ghost btn-sm" id="btn-sync-reset-archive" style="color:var(--amber)">♻ Wipe &amp; Reset Vault</button>
                <button type="button" class="btn btn-danger btn-sm" id="btn-sync-delete-account">⚠ Delete Online Account</button>
              </div>
            `}
          </div>
        </div>

        ${signedIn ? `
        <div class="card mb-16">
          <div class="card-header">
            <div>
              <div class="card-title">Security, Email &amp; Two-Factor Authentication (2FA)</div>
              <div class="card-subtitle">Protect your Online Account with Authenticator App (TOTP), Email OTP, and 8 single-use backup codes</div>
            </div>
            ${me && (me.totp_enabled || me.email_otp_enabled)
              ? `<span class="badge badge-green">🛡 2FA Active</span>`
              : `<span class="badge badge-amber">2FA Off</span>`}
          </div>
          <div class="grid g-2">
            <div>
              <form id="sync-email-form" class="form-grid">
                <div class="form-field full">
                  <label>Account Email (for Email OTP &amp; Password Reset)</label>
                  <div style="display:flex;gap:8px;align-items:center">
                    <input type="email" name="email" value="${esc((me && me.email) || "")}" placeholder="you@example.com" style="flex:1" />
                    <button type="submit" class="btn btn-ghost btn-sm">Save Email</button>
                  </div>
                </div>
              </form>
              <div class="list-row mt-8"><span class="secondary">SMTP Email Service</span>${me && me.smtp_enabled ? `<span class="badge badge-green">Configured</span>` : `<span class="badge badge-neutral">Not Configured (TOTP Still Active)</span>`}</div>
              <div class="list-row"><span class="secondary">Authenticator App (TOTP)</span>${me && me.totp_enabled ? `<span class="badge badge-green">Enabled</span>` : `<span class="badge badge-neutral">Off</span>`}</div>
              <div class="list-row"><span class="secondary">Email OTP (6-digit, 10m)</span>${me && me.email_otp_enabled ? `<span class="badge badge-green">Enabled</span>` : `<span class="badge badge-neutral">${me && me.smtp_enabled ? "Off" : "Unavailable (No SMTP)"}</span>`}</div>
              <div class="list-row"><span class="secondary">Backup Codes Remaining</span><strong class="num">${me ? esc(me.backup_codes_remaining || 0) : 0} / 8</strong></div>
            </div>
            <div style="display:flex;flex-direction:column;gap:8px;justify-content:center">
              ${me && me.totp_enabled
                ? `<button type="button" class="btn btn-ghost btn-sm" id="btn-sync-totp-disable">Disable Authenticator App (TOTP)</button>`
                : `<button type="button" class="btn btn-primary btn-sm" id="btn-sync-totp-setup">📱 Set Up Authenticator App (TOTP)</button>`}
              ${me && me.email_otp_enabled
                ? `<button type="button" class="btn btn-ghost btn-sm" id="btn-sync-email-otp-disable">Disable Email OTP</button>`
                : `<button type="button" class="btn btn-ghost btn-sm" id="btn-sync-email-otp-enable" ${!(me && me.smtp_enabled) ? "disabled title='Server SMTP is not configured'" : ""}>✉ Enable Email OTP (6-digit Code)</button>`}
              ${me && (me.totp_enabled || me.email_otp_enabled)
                ? `<button type="button" class="btn btn-ghost btn-sm" id="btn-sync-backup-regen">↻ Regenerate 8 Backup Codes</button>`
                : ""}
              <div class="muted" style="font-size:11px;line-height:1.4">
                ${me && me.smtp_enabled
                  ? "Email resets restore server login ONLY — your vault still requires your password/passkey or Recovery Key."
                  : "Server SMTP is not configured yet, so Email OTP and Email Password Reset are gracefully disabled. Authenticator App (TOTP) works offline with zero email setup."}
              </div>
            </div>
          </div>
        </div>
        <div class="card mb-16">
          <div class="card-header">
            <div>
              <div class="card-title">Signed-In Devices &amp; Sessions (${devices.filter((d) => d.is_active).length} active)</div>
              <div class="card-subtitle">Revoke any lost laptop or phone instantly</div>
            </div>
          </div>
          ${devices.length ? `<div class="table-wrap" style="max-height:220px;overflow:auto"><table>
            <thead><tr><th>Device</th><th>Last Seen</th><th>Status</th><th class="right">Action</th></tr></thead>
            <tbody>
              ${devices.map((d) => `<tr>
                <td><strong>${esc(d.device_name || "Device")}</strong>${d.is_current ? ` <span class="badge badge-blue" style="font-size:9px">This</span>` : ""}</td>
                <td class="muted num" style="font-size:11px">${esc((d.last_seen_at || "").slice(0, 16).replace("T", " "))}</td>
                <td>${d.is_active ? `<span class="badge badge-green" style="font-size:9.5px">Active</span>` : `<span class="badge badge-neutral" style="font-size:9.5px">Revoked</span>`}</td>
                <td class="right">${d.is_active ? `<button type="button" class="link-btn danger" data-sync-revoke-device="${esc(d.id)}" data-sync-current="${d.is_current ? "1" : "0"}">Revoke</button>` : "—"}</td>
              </tr>`).join("")}
            </tbody>
          </table></div>` : `<div class="muted" style="font-size:12px">No active devices reported yet.</div>`}
        </div>
        ` : ""}
        `;
          })()
          : tab === "sync"
          ? (() => {
            const sy = (state && state.sync) || {};
            const cfg = sy.config || {};
            const me = sy.me || null;
            const unlocked = Boolean(window.PulseSyncCrypto && window.PulseSyncCrypto.isUnlocked());
            const signedIn = Boolean(cfg.has_token);
            const hasKeystore = Boolean(sy.keystoreExists);
            const isAdmin = signedIn && ((me && me.role === "admin") || cfg.user_role === "admin");
            const revisions = sy.revisions || [];
            const backups = sy.backups || [];
            const maxBackups = sy.maxBackups != null ? Number(sy.maxBackups) : 3;
            const devices = sy.devices || [];
            const admOv = sy.adminOverview || null;
            const admUsers = sy.adminUsers || [];
            const admAudit = sy.adminAudit || [];
            const admCfg = sy.adminSettings || null;
            const admUpd = sy.adminUpdater || null;
            const admMail = sy.adminMailProxy || null;
            const admMobBlk = sy.adminMobileBlocked;
            const admUpdBr = sy.adminUpdaterBranch || (admUpd && admUpd.target_branch) || (admUpd && admUpd.branch && !admUpd.detached ? admUpd.branch : "master");
            const pendingUsers = admUsers.filter((u) => u.status === "pending");
            const fmtBytes = (b) => {
              const n = Number(b || 0);
              if (n >= 1048576) return `${(n / 1048576).toFixed(2)} MB`;
              if (n >= 1024) return `${(n / 1024).toFixed(1)} KB`;
              return `${n} B`;
            };
            return `
        <div class="vault-security-banner secure mb-16" style="margin-top:0">
          <span>🔒</span>
          <div>
            <strong>Optional Zero-Knowledge E2EE Sync <span class="badge badge-green">E2EE</span></strong><br/>
            Local PC/Linux mode stays 100% independent — no external server is contacted unless you turn this on. <strong>External server warning:</strong> whether you know the server admin or not, turning on sync sends your data to an external server — it is <strong>ALWAYS encrypted on your device with AES-256-GCM before upload</strong>. The server sees only opaque ciphertext, wrapped key envelopes, and account metadata (username, IP, timestamps, storage size) — <strong>never plaintext data or your encryption key.</strong>
          </div>
        </div>

        ${sy.versionWarning ? `<div class="vault-security-banner warn mb-16" style="margin-top:0"><span>ℹ️</span><div>${esc(sy.versionWarning)}</div></div>` : ""}
        ${sy.pendingMessage ? `<div class="vault-security-banner warn mb-16" style="margin-top:0"><span>⏳</span><div>${esc(sy.pendingMessage)}</div></div>` : ""}
        ${sy.lastError ? `<div class="vault-security-banner danger mb-16" style="margin-top:0"><span>⚠️</span><div>${esc(sy.lastError)}</div></div>` : ""}

        <div class="grid g-2 mb-16">
          <!-- Online Account Summary (managed in dedicated Online Account tab) -->
          <div class="card">
            <div class="card-header">
              <div>
                <div class="card-title">1. Online Account &amp; Server</div>
                <div class="card-subtitle">Managed separately from Local Users &amp; Household</div>
              </div>
              ${signedIn
                ? `<span class="badge badge-green">Signed In (${esc(cfg.username || (me && me.username) || "user")})</span>`
                : `<span class="badge badge-neutral">Local Only</span>`}
            </div>
            <div class="list-row"><span class="secondary">Sync Server</span><strong style="word-break:break-all">${esc(cfg.server_url || "Not configured")}</strong></div>
            <div class="list-row"><span class="secondary">Password Mode</span><span class="badge ${(me && me.auth_mode) === "single_password" ? "badge-amber" : "badge-green"}" style="font-size:10px">${!signedIn ? "—" : (me && me.auth_mode) === "single_password" ? "Mode A • Single-Password (Auto-Unlock)" : "Mode B • Two-Password"}</span></div>
            <div class="list-row"><span class="secondary">2FA Protection</span><span class="badge ${me && (me.totp_enabled || me.email_otp_enabled) ? "badge-green" : "badge-neutral"}" style="font-size:10px">${me && (me.totp_enabled || me.email_otp_enabled) ? "Active" : "Off"}</span></div>
            <div class="list-row"><span class="secondary">Storage Used</span><strong class="num">${me ? `${fmtBytes(me.storage_bytes)} / ${fmtBytes(me.quota_bytes)}` : "—"}</strong></div>
            <div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:12px">
              <button type="button" class="btn btn-primary btn-sm" data-settings-tab="online_account">👤 Manage Online Account &amp; 2FA →</button>
              <button type="button" class="btn btn-ghost btn-sm" id="btn-sync-refresh" ${!signedIn ? "disabled" : ""}>↻ Refresh</button>
              ${signedIn ? `<button type="button" class="btn btn-danger btn-sm" id="btn-sync-logout">Sign Out</button>` : ""}
            </div>
            <div class="muted mt-8" style="font-size:11px;line-height:1.4">
              Want to add a local household member or link a partner's account on this server? Open <button type="button" class="link-btn" data-settings-tab="joint">Household &amp; Shared</button>.
            </div>
          </div>

          <!-- Encryption Key & Unlock -->
          <div class="card">
            <div class="card-header">
              <div>
                <div class="card-title">2. End-to-End Encryption Key</div>
                <div class="card-subtitle">${(me && me.auth_mode) === "single_password" ? "Single-Password Mode (HKDF-linked) — DEK held in RAM only" : "Separate from login password — held in RAM only"}</div>
              </div>
              ${unlocked
                ? `<span class="badge badge-green">🔓 Unlocked</span>`
                : signedIn && hasKeystore
                ? `<span class="badge badge-amber">🔒 Locked</span>`
                : `<span class="badge badge-neutral">Not Set Up</span>`}
            </div>
            ${!signedIn ? `
              <div class="empty-state" style="padding:20px">Sign in on the left to initialize or unlock your zero-knowledge encryption key.</div>
            ` : !hasKeystore ? `
              ${(me && me.auth_mode) === "single_password" ? `
                <form id="sync-setup-key-form" class="form-grid">
                  <div class="form-field full">
                    <label>Enter Your Account Password to Initialize Vault</label>
                    <input type="password" name="passphrase" required minlength="8" autocomplete="current-password" placeholder="Your linked account password" />
                  </div>
                  <div class="form-field full">
                    <button type="submit" class="btn btn-primary btn-sm" style="width:100%;justify-content:center">🔐 Create Linked Vault &amp; 32-Char Recovery Key</button>
                  </div>
                </form>
                <div class="muted mt-8" style="font-size:11px;line-height:1.4">Wraps a random 256-bit DEK using your HKDF-derived vault key and generates a one-time 32-character Recovery Key.</div>
              ` : `
                <form id="sync-setup-key-form" class="form-grid">
                  <div class="form-field full">
                    <label>Create Sync Encryption Passphrase (10+ recommended, or 4+ char PIN)</label>
                    <input type="password" name="passphrase" required minlength="4" autocomplete="new-password" placeholder="10+ char passphrase recommended (4+ PIN allowed w/ warning)" />
                  </div>
                  <div class="form-field full">
                    <label>Confirm Passphrase / PIN</label>
                    <input type="password" name="confirm" required minlength="4" autocomplete="new-password" placeholder="Repeat passphrase / PIN" />
                  </div>
                  <div class="form-field full">
                    <button type="submit" class="btn btn-primary btn-sm" style="width:100%;justify-content:center">🔐 Create Encryption Key &amp; 32-Char Recovery Key</button>
                  </div>
                </form>
                <div class="muted mt-8" style="font-size:11px;line-height:1.4">Uses PBKDF2-SHA256 (310,000 iterations) to wrap a random 256-bit DEK. A 32-character Recovery Key is generated once so you can regain access if you forget this passphrase.</div>
              `}
            ` : !unlocked ? `
              <form id="sync-unlock-form" class="form-grid">
                <div class="form-field full">
                  <label>${(me && me.auth_mode) === "single_password" ? "Enter Your Password to Unlock Vault" : "Enter Sync Encryption Passphrase"}</label>
                  <input type="password" name="passphrase" required autocomplete="current-password" placeholder="Unlock DEK into memory" />
                </div>
                <label class="checkbox-row full" style="font-size:12px;gap:8px">
                  <input type="checkbox" name="remember_key" checked />
                  <span>Keep me signed in &amp; remember key on this computer (non-extractable handle)</span>
                </label>
                <div class="form-field full">
                  <button type="submit" class="btn btn-primary btn-sm" style="width:100%;justify-content:center">🔓 Unlock Sync Encryption</button>
                </div>
              </form>
              <div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:10px">
                <button type="button" class="btn btn-ghost btn-sm" id="btn-sync-open-recover">🛟 Forgot Password/Passphrase? Use Recovery Key</button>
                <button type="button" class="btn btn-ghost btn-sm" id="btn-sync-reset-archive" style="color:var(--amber)">♻ Forgot Both? Archive &amp; Reset Key</button>
              </div>
            ` : `
              <div class="list-row"><span class="secondary">Key Status</span><strong class="pos">Unlocked in RAM (AES-256-GCM)</strong></div>
              <div class="list-row"><span class="secondary">Password Mode</span><strong>${(me && me.auth_mode) === "single_password" ? "Mode A • Single-Password" : "Mode B • Two-Password"}</strong></div>
              <div class="list-row"><span class="secondary">Key Epoch</span><strong class="num">Epoch ${esc((sy.keystore && sy.keystore.key_epoch) || 1)}</strong></div>
              <div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:12px">
                <button type="button" class="btn btn-ghost btn-sm" id="btn-sync-lock">🔒 Lock Now</button>
                <button type="button" class="btn btn-ghost btn-sm" id="btn-sync-forget-key">Forget Saved Key</button>
                <button type="button" class="btn btn-ghost btn-sm" id="btn-sync-switch-mode">⇄ Switch Password Mode</button>
                ${(me && me.auth_mode) === "single_password" ? "" : `<button type="button" class="btn btn-ghost btn-sm" id="btn-sync-change-pass">Change Passphrase</button>`}
                <button type="button" class="btn btn-ghost btn-sm" id="btn-sync-regen-recovery">🛟 New Recovery Key</button>
                <button type="button" class="btn btn-ghost btn-sm" id="btn-sync-open-recover">Use Recovery Key</button>
                <button type="button" class="btn btn-ghost btn-sm" id="btn-sync-reset-archive" style="color:var(--amber)">♻ Wipe &amp; Reset Vault</button>
                <button type="button" class="btn btn-danger btn-sm" id="btn-sync-delete-account">⚠ Delete Sync Account</button>
              </div>
            `}
          </div>
        </div>

        <!-- Sync Controls & Revisions -->
        <div class="grid g-2 mb-16">
          <div class="card">
            <div class="card-header">
              <div>
                <div class="card-title">3. Sync Controls</div>
                <div class="card-subtitle">Manual push/pull or automatic debounced sync while unlocked</div>
              </div>
            </div>
            <div class="list-row"><span class="secondary">Local Synced Revision</span><strong class="num">rev ${esc(cfg.last_rev || 0)}</strong></div>
            <div class="list-row"><span class="secondary">Last Sync</span><span class="muted">${esc(cfg.last_sync_at ? cfg.last_sync_at.replace("T", " ") : "Never")}</span></div>
            <div class="list-row"><span class="secondary">Last Status</span><span style="font-size:12px">${esc(cfg.last_sync_status || "—")}</span></div>
            <div class="form-field mt-12">
              <label class="checkbox-row">
                <input type="checkbox" id="chk-sync-auto" ${cfg.auto_sync ? "checked" : ""} ${!signedIn ? "disabled" : ""} />
                Auto-sync changes automatically while unlocked (debounced)
              </label>
            </div>
            <div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:12px">
              <button type="button" class="btn btn-primary btn-sm" id="btn-sync-smart" ${(!signedIn || !unlocked) ? "disabled" : ""}>⇄ Smart Sync Now</button>
              <button type="button" class="btn btn-ghost btn-sm" id="btn-sync-push" ${(!signedIn || !unlocked) ? "disabled" : ""}>⇧ Push Local Snapshot</button>
              <button type="button" class="btn btn-ghost btn-sm" id="btn-sync-pull" ${(!signedIn || !unlocked) ? "disabled" : ""}>⇩ Pull Latest Remote</button>
              <button type="button" class="btn btn-ghost btn-sm" id="btn-sync-view-log">📋 Sync Change Log</button>
            </div>
            <div class="muted mt-8" style="font-size:11px">Every remote pull automatically creates a local <code>pre-sync</code> backup in <strong>Security &amp; Data → Backups</strong> before applying changes.</div>
          </div>

          <!-- My Devices -->
          <div class="card">
            <div class="card-header">
              <div>
                <div class="card-title">My Devices &amp; Sessions (${devices.filter((d) => d.is_active).length} active)</div>
                <div class="card-subtitle">Revoke any lost laptop or phone instantly</div>
              </div>
            </div>
            ${!signedIn ? `<div class="empty-state" style="padding:18px">Sign in to manage active devices.</div>`
              : devices.length ? `<div class="table-wrap" style="max-height:220px;overflow:auto"><table>
                <thead><tr><th>Device</th><th>Last Seen</th><th>Status</th><th class="right">Action</th></tr></thead>
                <tbody>
                  ${devices.map((d) => `<tr>
                    <td><strong>${esc(d.device_name || "Device")}</strong>${d.is_current ? ` <span class="badge badge-blue" style="font-size:9px">This</span>` : ""}</td>
                    <td class="muted num" style="font-size:11px">${esc((d.last_seen_at || "").slice(0, 16).replace("T", " "))}</td>
                    <td>${d.is_active ? `<span class="badge badge-green" style="font-size:9.5px">Active</span>` : `<span class="badge badge-neutral" style="font-size:9.5px">Revoked</span>`}</td>
                    <td class="right">${d.is_active ? `<button type="button" class="link-btn danger" data-sync-revoke-device="${esc(d.id)}" data-sync-current="${d.is_current ? "1" : "0"}">Revoke</button>` : "—"}</td>
                  </tr>`).join("")}
                </tbody>
              </table></div>`
              : `<div class="empty-state" style="padding:18px">No device sessions loaded yet.</div>`}
          </div>
        </div>

        ${signedIn ? `
        <div class="card mb-16">
          <div class="card-header" style="flex-wrap:wrap;gap:8px">
            <div>
              <div class="card-title">Encrypted Cloud Backups (${backups.length} / ${esc(maxBackups)})</div>
              <div class="card-subtitle">Manual point-in-time AES-256-GCM snapshots stored separately from sync history (server limit: max ${esc(maxBackups)})</div>
            </div>
          </div>
          <form id="sync-backup-upload-form" style="display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin-bottom:12px">
            <input name="label" placeholder="Optional label (e.g. Pre-Tax Season)" style="flex:1;min-width:200px;padding:7px 10px;border-radius:8px;border:1px solid var(--border);background:var(--surface-2);color:var(--text)" ${!unlocked ? "disabled" : ""} />
            <label class="checkbox-row" style="font-size:12px"><input type="checkbox" name="replace_oldest" /> Replace oldest if full</label>
            <button type="submit" class="btn btn-primary btn-sm" ${(!unlocked || maxBackups === 0) ? "disabled" : ""}>⇧ Upload Cloud Backup</button>
          </form>
          ${backups.length ? `<div class="table-wrap" style="max-height:200px;overflow:auto"><table>
            <thead><tr><th>Label</th><th>Created</th><th class="right">Size</th><th class="right">Actions</th></tr></thead>
            <tbody>
              ${backups.map((b) => `<tr>
                <td><strong>${esc(b.label || `Backup #${b.id}`)}</strong></td>
                <td class="muted num" style="font-size:11px">${esc((b.created_at || "").replace("T", " "))}</td>
                <td class="right num">${fmtBytes(b.size_bytes)}</td>
                <td class="right" style="white-space:nowrap">
                  <button type="button" class="btn btn-ghost btn-sm" style="padding:2px 8px;font-size:11px;margin-right:6px" data-sync-restore-backup="${esc(b.id)}" ${!unlocked ? "disabled" : ""}>Restore</button>
                  <button type="button" class="link-btn danger" data-sync-delete-backup="${esc(b.id)}">Delete</button>
                </td>
              </tr>`).join("")}
            </tbody>
          </table></div>` : `<div class="empty-state" style="padding:14px">No cloud backups uploaded yet. Upload up to ${esc(maxBackups)} encrypted backup(s) anytime.</div>`}
        </div>

        <div class="card mb-16">
          <div class="card-header">
            <div>
              <div class="card-title">Encrypted Revision History (${revisions.length})</div>
              <div class="card-subtitle">Opaque AES-256-GCM snapshots stored on server — rollback creates a local backup first</div>
            </div>
          </div>
          ${revisions.length ? `<div class="table-wrap" style="max-height:220px;overflow:auto"><table>
            <thead><tr><th>Rev</th><th>Created</th><th>Schema</th><th class="right">Ciphertext Size</th><th class="right">Action</th></tr></thead>
            <tbody>
              ${revisions.map((r) => `<tr>
                <td><strong>rev ${esc(r.rev)}</strong></td>
                <td class="muted num" style="font-size:11px">${esc((r.created_at || "").replace("T", " "))}</td>
                <td class="muted num" style="font-size:11px">v${esc(r.schema_version || 19)}</td>
                <td class="right num">${fmtBytes(r.size_bytes)}</td>
                <td class="right"><button type="button" class="btn btn-ghost btn-sm" style="padding:2px 8px;font-size:11px" data-sync-restore-rev="${esc(r.rev)}" ${!unlocked ? "disabled" : ""}>Restore</button></td>
              </tr>`).join("")}
            </tbody>
          </table></div>` : `<div class="empty-state" style="padding:18px">No encrypted snapshots uploaded yet. Click <strong>⇧ Push Local Snapshot</strong> once unlocked.</div>`}
        </div>` : ""}

        ${isAdmin ? `
        <div class="card" style="border-color:rgba(59,130,246,0.45)">
          <div class="card-header">
            <div>
              <div class="card-title">🛡 Admin Console <span class="badge badge-blue" style="font-size:9.5px">Metadata Only</span></div>
              <div class="card-subtitle">Approve/reject accounts, monitor storage quotas &amp; revoke sessions — ZERO access to user plaintext or keys</div>
            </div>
            <button type="button" class="btn btn-ghost btn-sm" id="btn-sync-admin-refresh">↻ Refresh Admin</button>
          </div>
          ${admOv ? `<div class="grid g-4 mb-16">
            <div class="kpi-card"><div class="kpi-label">Total Users</div><div class="kpi-value num">${esc(admOv.users.total)}</div></div>
            <div class="kpi-card"><div class="kpi-label">Pending Approval</div><div class="kpi-value num" style="color:${admOv.users.pending > 0 ? "#f5b942" : "inherit"}">${esc(admOv.users.pending)}</div></div>
            <div class="kpi-card"><div class="kpi-label">Active Devices</div><div class="kpi-value num">${esc(admOv.active_sessions)}</div></div>
            <div class="kpi-card"><div class="kpi-label">Encrypted Storage</div><div class="kpi-value num">${fmtBytes(admOv.total_storage_bytes)}</div></div>
          </div>` : ""}

          ${pendingUsers.length ? `
          <div class="mb-16">
            <div style="font-size:12px;font-weight:700;color:#f5b942;margin-bottom:6px">Pending Account Requests (${pendingUsers.length})</div>
            <div class="table-wrap"><table>
              <thead><tr><th>Username</th><th>Requested</th><th class="right">Decision</th></tr></thead>
              <tbody>
                ${pendingUsers.map((u) => `<tr>
                  <td><strong>${esc(u.username)}</strong></td>
                  <td class="muted num" style="font-size:11px">${esc((u.created_at || "").replace("T", " "))}</td>
                  <td class="right" style="white-space:nowrap">
                    <button type="button" class="btn btn-primary btn-sm" data-admin-user-act="approve" data-admin-uid="${esc(u.id)}">✓ Approve</button>
                    <button type="button" class="btn btn-danger btn-sm" data-admin-user-act="reject" data-admin-uid="${esc(u.id)}">✕ Reject</button>
                  </td>
                </tr>`).join("")}
              </tbody>
            </table></div>
          </div>` : ""}

          <div style="font-size:12px;font-weight:700;color:var(--text-secondary);margin-bottom:6px">All Accounts (Account &amp; Storage Metadata Only)</div>
          <div class="table-wrap mb-16"><table>
            <thead><tr><th>User</th><th>Status</th><th class="right">Devices</th><th class="right">Revs</th><th class="right">Storage</th><th class="right">Actions</th></tr></thead>
            <tbody>
              ${admUsers.map((u) => `<tr>
                <td><strong>${esc(u.username)}</strong> <span class="badge ${u.role === "admin" ? "badge-blue" : "badge-neutral"}" style="font-size:9px">${esc(u.role)}</span></td>
                <td><span class="badge ${u.status === "approved" ? "badge-green" : u.status === "pending" ? "badge-amber" : "badge-red"}" style="font-size:9.5px">${esc(u.status)}</span></td>
                <td class="right num">${esc(u.active_devices)}</td>
                <td class="right num">${esc(u.blob_count)} (latest ${esc(u.latest_rev)})</td>
                <td class="right num">${fmtBytes(u.storage_bytes)}</td>
                <td class="right" style="white-space:nowrap">
                  ${u.status === "pending" ? `<button type="button" class="link-btn" data-admin-user-act="approve" data-admin-uid="${esc(u.id)}" style="margin-right:6px">Approve</button>` : ""}
                  ${u.status === "disabled" || u.status === "rejected" ? `<button type="button" class="link-btn" data-admin-user-act="enable" data-admin-uid="${esc(u.id)}" style="margin-right:6px">Enable</button>` : ""}
                  ${u.status === "approved" && u.role !== "admin" ? `<button type="button" class="link-btn danger" data-admin-user-act="disable" data-admin-uid="${esc(u.id)}" style="margin-right:6px">Disable</button>` : ""}
                  <button type="button" class="link-btn" data-admin-user-act="revoke-sessions" data-admin-uid="${esc(u.id)}">Revoke Sessions</button>
                </td>
              </tr>`).join("")}
            </tbody>
          </table></div>

          ${admCfg ? `
          <div style="background:var(--surface-2);border:1px solid var(--border-subtle);border-radius:11px;padding:12px;margin-bottom:14px">
            <div style="font-size:12.5px;font-weight:700;margin-bottom:8px">⚙ Server Storage &amp; Sync Limits (Admin)</div>
            <form id="sync-admin-settings-form" class="form-grid">
              <div class="form-field">
                <label>Max Quota per User (MB, 50–2048)</label>
                <input type="number" name="default_quota_mb" id="sync-adm-quota-mb" min="50" max="2048" value="${esc(admCfg.default_quota_mb)}" required />
                <div style="display:flex;gap:5px;margin-top:4px;flex-wrap:wrap">
                  <button type="button" class="btn btn-ghost btn-sm" style="padding:2px 7px;font-size:10.5px" data-sync-quota-preset="1024">1 GB</button>
                  <button type="button" class="btn btn-ghost btn-sm" style="padding:2px 7px;font-size:10.5px" data-sync-quota-preset="1536">1.5 GB</button>
                  <button type="button" class="btn btn-ghost btn-sm" style="padding:2px 7px;font-size:10.5px" data-sync-quota-preset="2048">2 GB</button>
                </div>
              </div>
              <div class="form-field">
                <label>Max Sync Revisions (oldest cleared first)</label>
                <input type="number" name="max_revisions" min="1" max="200" value="${esc(admCfg.max_revisions)}" required />
              </div>
              <div class="form-field">
                <label>Max Cloud Backups per User (0–10)</label>
                <input type="number" name="max_backups_per_user" min="0" max="10" value="${esc(admCfg.max_backups_per_user)}" required />
              </div>
              <div class="form-field">
                <label>Max Single Upload Body (MB, 10–2048)</label>
                <input type="number" name="max_upload_mb" min="10" max="2048" value="${esc(admCfg.max_upload_mb)}" required />
              </div>
              <div class="form-field full" style="display:flex;flex-direction:row;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px">
                <label class="checkbox-row"><input type="checkbox" name="apply_quota_to_users" checked /> Apply quota to all existing users</label>
                <button type="submit" class="btn btn-primary btn-sm">Save Server Limits</button>
              </div>
            </form>
            <div class="muted mt-8" style="font-size:11px">Note: Cloudflare Tunnel free tier caps single HTTP request bodies at 100 MB even when total quota is 1–2 GB.</div>
          </div>` : ""}

          <div style="background:var(--surface-2);border:1px solid var(--border-subtle);border-radius:11px;padding:12px;margin-bottom:14px">
            <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;margin-bottom:8px">
              <div style="font-size:12.5px;font-weight:700">🛠 Sync Server Updater &amp; Live Switches (Admin)</div>
              <div style="display:flex;gap:6px;flex-wrap:wrap">
                <select id="sync-adm-upd-branch" style="font-size:11.5px;padding:3px 7px;border-radius:7px;background:var(--surface);border:1px solid var(--border-subtle);color:var(--text)">
                  <option value="master" ${admUpdBr === "master" ? "selected" : ""}>Release (master)</option>
                  <option value="Beta" ${admUpdBr === "Beta" ? "selected" : ""}>Beta</option>
                  <option value="ALPHA" ${admUpdBr === "ALPHA" ? "selected" : ""}>Alpha</option>
                </select>
                <button type="button" class="btn btn-ghost btn-sm" id="btn-sync-adm-upd-check">↻ Check</button>
                <button type="button" class="btn btn-ghost btn-sm" id="btn-sync-adm-upd-restart">⟳ Restart Server</button>
              </div>
            </div>
            ${(() => {
              if (!admUpd) return `<div class="muted" style="font-size:12px;margin-bottom:8px">Click <strong>Check</strong> to load server git branch &amp; commit status.</div>`;
              const cls = admUpd.fetch_error ? "banner-danger" : (admUpd.update_available || admUpd.dirty || admUpd.in_docker) ? "banner-warn" : admUpd.is_git_repo ? "banner-secure" : "banner-info";
              const msg = admUpd.fetch_error ? `Fetch error: ${admUpd.fetch_error}`
                : admUpd.in_docker ? "Running in Docker — in-place edits work, though rebuilding/pulling the image persists cleanly."
                : admUpd.update_available ? `Update available on ${admUpd.branch}: +${admUpd.behind} commit(s) (${admUpd.head_short} → ${admUpd.tip_short} — ${admUpd.tip_subject})`
                : (admUpd.is_git_repo && admUpd.dirty) ? `Local code edits: ${(admUpd.dirty_files || []).join(", ")}. data/ & .env stay safe.`
                : admUpd.message || `Up to date on ${admUpd.branch || admUpd.default_branch || "master"}${admUpd.head_short ? ` (${admUpd.head_short})` : ""}.`;
              return `<div class="banner ${cls}" style="font-size:11.5px;padding:7px 10px;margin-bottom:8px">${esc(msg)}</div>`;
            })()}
            <div style="display:flex;gap:6px;flex-wrap:wrap;margin-bottom:10px">
              ${admUpd && admUpd.is_git_repo ? `<button type="button" class="btn btn-primary btn-sm" id="btn-sync-adm-upd-pull">⬇ Pull Latest via Git (${esc(admUpdBr)})</button>` : ""}
              ${admUpd && admUpd.git_available && !admUpd.is_git_repo ? `<button type="button" class="btn btn-primary btn-sm" id="btn-sync-adm-upd-init">🔗 Connect Git (${esc(admUpdBr)})</button>` : ""}
              ${admUpd && admUpd.is_git_repo && admUpd.dirty ? `<button type="button" class="btn btn-ghost btn-sm" id="btn-sync-adm-upd-clean">🧹 Reset Local Code</button>` : ""}
              <button type="button" class="btn btn-ghost btn-sm" id="btn-sync-adm-upd-cloud">☁ Direct Cloud Update (${esc(admUpdBr)})</button>
              <button type="button" class="btn btn-ghost btn-sm" id="btn-sync-adm-upd-zip">📦 Upload Server .zip</button>
              <input type="file" id="sync-adm-upd-zip-input" accept=".zip,application/zip" style="display:none" />
            </div>
            <div style="display:flex;gap:12px;flex-wrap:wrap;border-top:1px solid var(--border-subtle);padding-top:8px;align-items:center">
              <button type="button" class="btn ${admMail && admMail.enabled ? "btn-primary" : "btn-ghost"} btn-sm" id="btn-sync-adm-toggle-mail">
                ✉ Mobile Mail Relay: ${admMail ? (admMail.enabled ? "ON" : "OFF") : "—"}
              </button>
              <button type="button" class="btn ${admMobBlk === true ? "btn-danger" : "btn-ghost"} btn-sm" id="btn-sync-adm-toggle-mobile">
                📱 Mobile Access: ${admMobBlk === true ? "BLOCKED" : admMobBlk === false ? "ALLOWED" : "—"}
              </button>
              <span class="muted" style="font-size:11px">DB &amp; <code>.env</code> stay safe during updates; live toggles apply without restarting.</span>
            </div>
          </div>

          ${admAudit.length ? `
          <div style="font-size:12px;font-weight:700;color:var(--text-secondary);margin-bottom:6px">Recent Audit Log (Metadata Only)</div>
          <div class="table-wrap" style="max-height:170px;overflow:auto"><table>
            <thead><tr><th>Time</th><th>Event</th><th>Target Detail</th></tr></thead>
            <tbody>
              ${admAudit.slice(0, 25).map((ev) => `<tr>
                <td class="muted num" style="font-size:11px;white-space:nowrap">${esc((ev.created_at || "").slice(0, 16).replace("T", " "))}</td>
                <td><code style="font-size:11px">${esc(ev.event)}</code></td>
                <td class="muted" style="font-size:11.5px">${esc(ev.detail || "")}</td>
              </tr>`).join("")}
            </tbody>
          </table></div>` : ""}
        </div>` : ""}
        `;
          })()
          : tab === "backups"
          ? (() => {
            const bData = (state && state.lastData && state.lastData.backups) || {};
            const bList = bData.backups || [];
            const enabled = bData.auto_backup_enabled !== undefined ? bData.auto_backup_enabled : (settings.auto_backup_enabled !== "false");
            const ivHrs = String(bData.auto_backup_interval_hours ?? settings.auto_backup_interval_hours ?? "24");
            const keepN = String(bData.auto_backup_keep_count ?? settings.auto_backup_keep_count ?? "10");
            return `
        <div class="grid g-2 mb-16">
          <div class="card">
            <div class="card-header">
              <div>
                <div class="card-title">Manual Backup &amp; Restore</div>
                <div class="card-subtitle">Portable <code>.json</code> snapshot covering all ${Object.keys(tableCounts).length || 48} tables (including encrypted Vault ciphertext)</div>
              </div>
            </div>
            <div style="display:flex;flex-wrap:wrap;gap:8px">
              <a class="btn btn-primary btn-sm" href="/api/export/backup.json">⇩ Export Full Backup (.json)</a>
              <button type="button" class="btn btn-ghost btn-sm" id="btn-restore-backup">⇪ Restore Backup (.json)</button>
              <input type="file" id="restore-backup-input" accept=".json" class="hidden" />
              <a class="btn btn-ghost btn-sm" href="/api/export/transactions.csv">⇩ Transactions CSV</a>
              <a class="btn btn-ghost btn-sm" href="/api/vault/export-encrypted" download>⇩ Encrypted Vault (.json)</a>
            </div>
            <div class="muted mt-12" style="font-size:11.5px">Automatic safety backups are also created right before any GitHub update, branch switch, or commit rollback.</div>
          </div>

          <div class="card">
            <div class="card-header">
              <div>
                <div class="card-title">Automatic Backup Settings</div>
                <div class="card-subtitle">Runs quietly on startup &amp; keeps your latest N snapshots</div>
              </div>
              <button type="button" class="btn btn-primary btn-sm" id="btn-run-backup-now">↻ Backup Now</button>
            </div>
            <form id="auto-backup-form" class="form-grid">
              <div class="form-field full">
                <label class="checkbox-row"><input type="checkbox" name="auto_backup_enabled" ${enabled ? "checked" : ""} /> Enable automatic backups</label>
              </div>
              <div class="form-field">
                <label>Backup Frequency</label>
                <select name="auto_backup_interval_hours">
                  ${[["6", "Every 6 hours"], ["12", "Every 12 hours"], ["24", "Daily (24h)"], ["72", "Every 3 days"], ["168", "Weekly (7 days)"]].map(([v, l]) => `<option value="${v}" ${ivHrs === v ? "selected" : ""}>${l}</option>`).join("")}
                </select>
              </div>
              <div class="form-field">
                <label>Keep Last N Backups</label>
                <select name="auto_backup_keep_count">
                  ${["3", "5", "10", "20", "30"].map((v) => `<option value="${v}" ${keepN === v ? "selected" : ""}>Keep last ${v}</option>`).join("")}
                </select>
              </div>
              <div class="form-field full">
                <label>Custom Folder Path (optional — blank uses <code>data/backups/</code>)</label>
                <input name="auto_backup_dir" value="${esc(settings.auto_backup_dir || "")}" placeholder="${esc(bData.backup_dir || "data/backups/")}" />
              </div>
              <div class="form-field full" style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px">
                <span class="muted" style="font-size:11.5px">${settings.auto_backup_last_status ? `Last: ${esc(settings.auto_backup_last_status)}` : "No auto-backup recorded yet."}</span>
                <button type="submit" class="btn btn-primary btn-sm">Save Auto-Backup Settings</button>
              </div>
            </form>
          </div>
        </div>

        <div class="card">
          <div class="card-header">
            <div>
              <div class="card-title">Saved Local Backups (${bList.length})</div>
              <div class="card-subtitle">Folder: <code>${esc(bData.backup_dir || "data/backups/")}</code></div>
            </div>
            <button type="button" class="btn btn-ghost btn-sm" id="btn-refresh-backups">↻ Refresh</button>
          </div>
          ${bList.length
            ? `<div class="table-wrap"><table>
                <thead><tr><th>Filename</th><th>Type</th><th>Created</th><th class="right">Size</th><th class="right">Actions</th></tr></thead>
                <tbody>
                  ${bList.map((b) => `<tr>
                    <td><code style="font-size:11.5px">${esc(b.filename)}</code></td>
                    <td><span class="badge ${b.reason.startsWith("pre-") ? "badge-amber" : b.reason === "auto" ? "badge-blue" : "badge-green"}" style="font-size:10px">${esc(b.reason)}</span></td>
                    <td class="muted num" style="font-size:11.5px">${esc(b.created_at.replace("T", " "))}</td>
                    <td class="right num">${b.size_kb} KB</td>
                    <td class="right" style="white-space:nowrap">
                      <a class="link-btn" href="/api/backups/download/${encodeURIComponent(b.filename)}" style="margin-right:8px">Download</a>
                      <button type="button" class="link-btn" data-restore-local-backup="${esc(b.filename)}" style="margin-right:8px">Restore</button>
                      <button type="button" class="link-btn danger" data-del-local-backup="${esc(b.filename)}">×</button>
                    </td>
                  </tr>`).join("")}
                </tbody>
              </table></div>`
            : `<div class="empty-state">No saved local backups yet. Click <strong>↻ Backup Now</strong> above to create your first snapshot.</div>`}
        </div>
        `;
          })()
          : tab === "updates"
          ? (() => {
            const g = (state && state.lastData && state.lastData.gitStatus) || null;
            const brs = (g && g.branches) || {};
            const mainB = brs.main || {};
            const betaB = brs.Beta || {};
            const alphaB = brs.ALPHA || brs["ALPHA-CROSSPLAT"] || {};
            const commits = (g && g.commits) || [];
            return `
        <div class="card mb-16">
          <div class="card-header" style="flex-wrap:wrap;gap:10px">
            <div>
              <div class="card-title">🔄 GitHub Sync &amp; Updater <span class="badge badge-neutral" style="font-size:10px">github.com/dylabp/Finance_Manager</span></div>
              <div class="card-subtitle">Update from GitHub, switch between <strong>main</strong> (stable), <strong>Beta</strong> (unstable) &amp; <strong>ALPHA</strong> (extremely unstable), or backtrack to any commit</div>
            </div>
            <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center">
              <label class="checkbox-row" style="font-size:12px;margin-right:4px" title="Show a pop-up on launch when a newer commit exists on your active branch"><input type="checkbox" id="chk-update-popup" ${settings.update_popup_enabled !== "false" ? "checked" : ""} /> Notify on startup</label>
              <label class="checkbox-row" style="font-size:12px;margin-right:4px" title="Automatically check GitHub for updates every 10 minutes while the app is open"><input type="checkbox" id="chk-auto-update-10m" ${settings.auto_update_check_10m !== "false" ? "checked" : ""} /> Auto-check every 10m</label>
              <button type="button" class="btn btn-primary btn-sm" id="btn-git-check">↻ Check for Updates</button>
              <button type="button" class="btn btn-ghost btn-sm" id="btn-restart-server">↻ Restart Server</button>
            </div>
          </div>

          ${!g ? `<div class="muted" style="padding:14px">Loading repository status…</div>`
            : g.is_appimage
              ? `<div class="vault-security-banner secure" style="margin-top:0"><span>📦</span><div>${esc(g.message || "Running as Linux AppImage.")}</div></div>`
            : !g.git_available || !g.is_git_repo
              ? `
                <div class="vault-security-banner warn" style="margin-top:0;margin-bottom:14px"><span>ℹ️</span><div>${esc(g.message || "Git repository not initialized yet.")}</div></div>

                <div class="grid g-2">
                  ${g.git_available ? `
                    <div style="background:var(--surface-2);border:1px solid var(--green);border-radius:12px;padding:14px">
                      <div style="font-weight:700;font-size:13.5px;margin-bottom:4px">🔗 1-Click Connect to GitHub <span class="badge badge-green" style="font-size:9.5px">Recommended</span></div>
                      <div class="muted" style="font-size:11.5px;margin-bottom:10px;line-height:1.45">Initializes <code>.git</code> in this folder pointing to <code>github.com/dylabp/Finance_Manager</code>, auto-excludes <code>data/</code>, saves a safety backup first, and unlocks full <strong>branch switching + commit rollback</strong> forever.</div>
                      <div style="display:flex;gap:8px;flex-wrap:wrap">
                        <button type="button" class="btn btn-primary btn-sm" data-git-init="main">🔗 Connect to main (Stable)</button>
                        <button type="button" class="btn btn-ghost btn-sm" style="border-color:rgba(245,185,66,0.5);color:#f5b942" data-git-init="Beta">⚠ Connect to Beta</button>
                        <button type="button" class="btn btn-ghost btn-sm btn-alpha" data-git-init="ALPHA">☢ Connect to ALPHA</button>
                      </div>
                    </div>
                  ` : `
                    <div style="background:var(--surface-2);border:1px solid rgba(245,185,66,0.55);border-radius:12px;padding:14px">
                      <div style="font-weight:700;font-size:13.5px;margin-bottom:4px">🛠 Install &amp; Link Git CLI (Windows / Step-by-Step)</div>
                      <div class="muted" style="font-size:11.5px;margin-bottom:8px;line-height:1.45">Direct Cloud Update works fine without Git, or install Git once to unlock branch switching &amp; commit rollback:</div>
                      <ol style="font-size:11.5px;line-height:1.6;padding-left:18px;margin:0 0 10px">
                        <li>Click <strong>Auto-Install Git (Windows)</strong> below — or run in PowerShell/Terminal:<br/><code>winget install --id Git.Git -e --source winget</code></li>
                        <li><em>Alternative manual download:</em> <a href="https://git-scm.com/download/win" target="_blank" rel="noopener">git-scm.com/download/win</a> (keep default options, ensuring <strong>“Git from the command line and also from 3rd-party software”</strong> is selected).</li>
                        <li>Click <strong>↻ Re-Check Git</strong> below (or restart LifeLedger once after install).</li>
                        <li>Then click <strong>🔗 Connect to main (Stable)</strong> — your <code>data/</code> folder stays 100% safe!</li>
                      </ol>
                      <div style="display:flex;gap:8px;flex-wrap:wrap">
                        <button type="button" class="btn btn-primary btn-sm" id="btn-git-install">⬇ Auto-Install Git (Windows)</button>
                        <button type="button" class="btn btn-ghost btn-sm" id="btn-git-recheck">↻ Re-Check Git</button>
                      </div>
                      <div id="git-install-status" class="muted" style="font-size:11px;margin-top:8px"></div>
                    </div>
                  `}

                  <div style="background:var(--surface-2);border:1px solid var(--border);border-radius:12px;padding:14px">
                    <div style="font-weight:700;font-size:13.5px;margin-bottom:4px">☁ Direct Cloud Update <span class="badge badge-blue" style="font-size:9.5px">No Git Needed</span></div>
                    <div class="muted" style="font-size:11.5px;margin-bottom:10px;line-height:1.45">Downloads the latest archive straight from GitHub and applies it safely while keeping <code>data/</code>, databases, and logs untouched — works on any PC even without Git installed.</div>
                    <div style="display:flex;gap:8px;flex-wrap:wrap">
                      <button type="button" class="btn btn-primary btn-sm" data-gh-zip="main">⬇ Update main</button>
                      <button type="button" class="btn btn-ghost btn-sm" style="border-color:rgba(245,185,66,0.5);color:#f5b942" data-gh-zip="Beta">⚠ Update Beta</button>
                      <button type="button" class="btn btn-ghost btn-sm btn-alpha" data-gh-zip="ALPHA">☢ Update ALPHA</button>
                    </div>
                  </div>
                </div>
              `
              : `
                ${g.is_alpha ? `<div class="vault-security-banner danger" style="margin-top:0;margin-bottom:12px"><span>☢️</span><div><strong>EXTREMELY UNSTABLE: You are on the <code>${esc(g.branch || "ALPHA")}</code> branch (v2.6.0-alpha).</strong> Experimental Live Mail, cross-platform &amp; E2EE sync code lives here and may break unexpectedly. Keep regular backups and switch back to <strong><code>main</code></strong> anytime for the stable release.</div></div>` : ""}
                ${g.is_beta ? `<div class="vault-security-banner warn" style="margin-top:0;margin-bottom:12px"><span>⚠️</span><div><strong>You are on the unstable <code>Beta</code> branch.</strong> Features here may change or have bugs. Switch to <strong><code>main</code></strong> anytime for the stable release.</div></div>` : ""}
                ${g.detached ? `<div class="vault-security-banner warn" style="margin-top:0;margin-bottom:12px"><span>⏪</span><div><strong>Backtracked (Detached HEAD at <code>${esc(g.head_short)}</code>).</strong> You're running an older commit. Click <strong>Return to Latest main</strong>, <strong>Beta</strong>, or <strong>ALPHA</strong> below to jump back up!</div></div>` : ""}
                ${g.dirty ? `<div class="vault-security-banner danger" style="margin-top:0;margin-bottom:12px;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px">
                  <div style="display:flex;gap:10px;align-items:flex-start;flex:1;min-width:240px">
                    <span>⚠️</span>
                    <div><strong>Uncommitted local code edits detected:</strong> ${esc((g.dirty_files || []).slice(0, 4).join(", "))}${(g.dirty_files || []).length > 4 ? ` (+${g.dirty_files.length - 4} more)` : ""}. Copying/unzipping files over a git clone can trigger this even if the code matches! Your <code>data/</code> folder is gitignored and safe.</div>
                  </div>
                  <button type="button" class="btn btn-danger btn-sm" id="btn-git-clean">🔄 Reset Local Code &amp; Keep data/</button>
                </div>` : ""}
                ${g.fetch_error ? `<div class="vault-security-banner danger" style="margin-top:0;margin-bottom:12px"><span>⚠️</span><div>Fetch error: ${esc(g.fetch_error)}</div></div>` : ""}

                <div class="updater-branch-grid mb-16">
                  <div style="background:var(--surface-2);border:1px solid ${g.branch === "main" ? "var(--green)" : "var(--border-subtle)"};border-radius:11px;padding:12px">
                    <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px;gap:6px;flex-wrap:wrap">
                      <strong><code>main</code> <span class="badge badge-green" style="font-size:9.5px">Stable</span></strong>
                      ${g.branch === "main" ? `<span class="badge badge-green">Current (${esc(g.head_short)})</span>` : ""}
                    </div>
                    ${mainB.exists ? `<div class="muted" style="font-size:11.5px;margin-bottom:8px">Latest: <code>${esc(mainB.tip_short)}</code> — ${esc(mainB.tip_subject)} (${esc(mainB.tip_date)})${g.branch === "main" ? (mainB.behind > 0 ? ` • <strong style="color:#f5b942">${mainB.behind} update(s) available!</strong>` : ` • <strong>Up to date</strong>`) : ""}</div>` : `<div class="muted" style="font-size:11.5px;margin-bottom:8px">Run Check for Updates to fetch remote tip.</div>`}
                    <div style="display:flex;gap:8px;flex-wrap:wrap">
                      ${g.branch === "main"
                        ? `<button type="button" class="btn btn-primary btn-sm" data-git-pull="main">⬇ Update main</button>`
                        : `<button type="button" class="btn btn-ghost btn-sm" data-git-switch="main">Switch to main</button>`}
                    </div>
                  </div>

                  <div style="background:var(--surface-2);border:1px solid ${g.is_beta ? "#f5b942" : "var(--border-subtle)"};border-radius:11px;padding:12px">
                    <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px;gap:6px;flex-wrap:wrap">
                      <strong><code>Beta</code> <span class="beta-pill">Unstable</span></strong>
                      ${g.is_beta ? `<span class="badge badge-amber">Current (${esc(g.head_short)})</span>` : ""}
                    </div>
                    ${betaB.exists ? `<div class="muted" style="font-size:11.5px;margin-bottom:8px">Latest: <code>${esc(betaB.tip_short)}</code> — ${esc(betaB.tip_subject)} (${esc(betaB.tip_date)})${g.is_beta ? (betaB.behind > 0 ? ` • <strong style="color:#f5b942">${betaB.behind} update(s) available!</strong>` : ` • <strong>Up to date</strong>`) : ""}</div>` : `<div class="muted" style="font-size:11.5px;margin-bottom:8px">Run Check for Updates to fetch remote tip.</div>`}
                    <div style="display:flex;gap:8px;flex-wrap:wrap">
                      ${g.is_beta
                        ? `<button type="button" class="btn btn-primary btn-sm" data-git-pull="Beta">⬇ Update Beta</button>`
                        : `<button type="button" class="btn btn-ghost btn-sm" style="border-color:rgba(245,185,66,0.5);color:#f5b942" data-git-switch="Beta">⚠ Switch to Beta</button>`}
                    </div>
                  </div>

                  <div style="background:var(--surface-2);border:1px solid ${g.is_alpha ? "#ef4444" : "rgba(239,68,68,0.28)"};border-radius:11px;padding:12px">
                    <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px;gap:6px;flex-wrap:wrap">
                      <strong><code>ALPHA</code> <span class="alpha-pill">EXTREMELY UNSTABLE</span></strong>
                      ${g.is_alpha ? `<span class="badge badge-red">Current (${esc(g.head_short)})</span>` : ""}
                    </div>
                    ${alphaB.exists ? `<div class="muted" style="font-size:11.5px;margin-bottom:8px">Latest: <code>${esc(alphaB.tip_short)}</code> — ${esc(alphaB.tip_subject)} (${esc(alphaB.tip_date)})${g.is_alpha ? (alphaB.behind > 0 ? ` • <strong style="color:#f87171">${alphaB.behind} update(s) available!</strong>` : ` • <strong>Up to date</strong>`) : ""}</div>` : `<div class="muted" style="font-size:11.5px;margin-bottom:8px">Experimental Live Mail, cross-platform &amp; E2EE sync branch (v2.6.0-alpha).</div>`}
                    <div style="display:flex;gap:8px;flex-wrap:wrap">
                      ${g.is_alpha
                        ? `<button type="button" class="btn btn-danger btn-sm" data-git-pull="ALPHA">⬇ Update ALPHA</button>`
                        : `<button type="button" class="btn btn-ghost btn-sm btn-alpha" data-git-switch="ALPHA">☢ Switch to ALPHA</button>`}
                    </div>
                  </div>
                </div>

                ${commits.length ? `
                  <div class="vault-security-banner warn" style="margin-top:0;margin-bottom:8px">
                    <span>⚠️</span>
                    <div><strong>Rollback Caution:</strong> Rolling back to any <strong>pre-1.23 commit on <code>main</code> (or <code>Beta</code>)</strong> may leave the built-in updater unstable and could require a <code>lifeledger-portable.zip</code> update from GitHub Releases or a complete reinstall to recover. Your <code>data/</code> folder and backups always stay safe.</div>
                  </div>
                  <div style="font-size:12px;font-weight:700;color:var(--text-secondary);margin-bottom:6px">Commit History &amp; Rollback (auto-backs up before backtracking)</div>
                  <div class="table-wrap" style="max-height:280px;overflow:auto;border:1px solid var(--border-subtle);border-radius:10px">
                    <table>
                      <thead><tr><th>Commit</th><th>Message</th><th>Date</th><th class="right">Action</th></tr></thead>
                      <tbody>
                        ${commits.map((cm) => {
                          const m1 = /(?:^|[\s(\[])v?1\.(\d+)/i.exec(cm.subject || "");
                          const isPre123 = (m1 && Number(m1[1]) < 23) || /^repo\s*init/i.test((cm.subject || "").trim());
                          return `<tr>
                          <td style="white-space:nowrap"><code>${esc(cm.short)}</code> ${cm.is_head ? `<span class="badge badge-green" style="font-size:9px">HEAD</span>` : ""}</td>
                          <td>
                            <div style="font-weight:600;font-size:12.5px">${esc(cm.subject)} ${!cm.is_head && isPre123 ? `<span class="badge badge-amber" style="font-size:9px;margin-left:3px" title="Pre-1.23 commit — built-in updater may be unstable after rollback">⚠ Updater</span>` : ""}</div>
                            ${cm.refs ? `<div class="muted" style="font-size:10.5px">${esc(cm.refs)}</div>` : ""}
                          </td>
                          <td class="muted num" style="font-size:11px;white-space:nowrap">${esc(cm.date)}</td>
                          <td class="right">
                            ${cm.is_head ? `<span class="muted" style="font-size:11px">Current</span>` : `<button type="button" class="btn btn-ghost btn-sm" style="padding:2px 8px;font-size:11px" data-git-rollback="${esc(cm.sha)}" data-git-short="${esc(cm.short)}" data-git-subject="${esc(cm.subject)}" data-git-warn="${isPre123 ? "1" : "0"}">↩ Rollback</button>`}
                          </td>
                        </tr>`;
                        }).join("")}
                      </tbody>
                    </table>
                  </div>
                ` : ""}
              `}
        </div>

        <div class="card">
          <div class="card-header">
            <div>
              <div class="card-title">Legacy Drop-In ZIP Updater</div>
              <div class="card-subtitle">Updates app code from <code>lifeledger-portable.zip</code> without touching your data!</div>
            </div>
            <span class="badge badge-neutral">Legacy</span>
          </div>
          <div class="dropzone" id="update-dropzone" style="padding:20px">
            <div style="font-size:24px;margin-bottom:4px">⇪</div>
            <div style="font-weight:700">Drop new LifeLedger .zip here</div>
            <div class="muted" style="font-size:12px;margin-top:3px">Automatically skips <code>data/</code>, <code>*.db</code>, and <code>*.log</code> — then offers a 1-click restart</div>
            <input type="file" id="update-zip-input" accept=".zip" class="hidden" />
          </div>
          <div class="muted mt-12" style="font-size:11.5px">
            Your <code>data/</code> folder is always excluded. You can also update manually by copying everything <em>except</em> <code>data/</code> over your existing folder.
          </div>
        </div>
        `;
          })()
          : tab === "vault"
          ? `
        <!-- SAFE & VAULT SETTINGS TAB -->
        <div class="grid g-2 mb-16">
          <div class="card">
            <div class="card-header">
              <div>
                <div class="card-title">🔐 Safe &amp; Vault Preferences</div>
                <div class="card-subtitle">Applies to both Safe &amp; Vault (PDFs, warranties, secure notes) and Passwords</div>
              </div>
              <span class="badge badge-green">AES-256-GCM</span>
            </div>
            <form id="settings-vault-prefs-form" class="form-grid">
              <div class="form-field">
                <label>Warranty / ID Expiry Warning Window (days)</label>
                <select name="vault_warn_days">
                  ${[14, 30, 60, 90, 120].map((d) => `<option value="${d}" ${String(settings.vault_warn_days || "60") === String(d) ? "selected" : ""}>${d} days before expiry</option>`).join("")}
                </select>
              </div>
              <div class="form-field">
                <label>Password Clipboard Auto-Clear</label>
                <select name="vault_clip_clear_sec">
                  ${[[15, "15 seconds"], [30, "30 seconds"], [60, "60 seconds"], [0, "Off (manual clear)"]].map(([v, l]) => `<option value="${v}" ${String(settings.vault_clip_clear_sec || "30") === String(v) ? "selected" : ""}>${l}</option>`).join("")}
                </select>
              </div>
              <div class="form-field full" style="display:flex;justify-content:flex-end;gap:8px">
                <button type="submit" class="btn btn-primary btn-sm">Save Vault Preferences</button>
              </div>
            </form>
          </div>
          <div class="card">
            <div class="card-header">
              <div>
                <div class="card-title">Master Lock, Re-Key &amp; Backups</div>
                <div class="card-subtitle">Zero-knowledge controls — passphrase never leaves RAM</div>
              </div>
            </div>
            <div style="display:flex;flex-wrap:wrap;gap:8px;margin-bottom:12px">
              <button type="button" class="btn btn-primary btn-sm" data-nav="safe_vault">Open Safe &amp; Vault →</button>
              <button type="button" class="btn btn-ghost btn-sm" data-nav="passwords">Open Passwords →</button>
              <button type="button" class="btn btn-ghost btn-sm" data-action="vault-settings">⚙ Lock / Re-Key Settings</button>
              <button type="button" class="btn btn-ghost btn-sm" data-action="import-passwords">⇪ Import Passwords</button>
              <a class="btn btn-ghost btn-sm" href="/api/vault/export-encrypted" download>⬇ Export Encrypted Vault (.json)</a>
            </div>
            <div class="muted" style="font-size:12px;line-height:1.5">
              • To change your master passphrase/PIN, adjust auto-lock timer, or wipe the vault, open <strong>Safe &amp; Vault → Settings</strong> (or click <strong>Lock / Re-Key Settings</strong> when unlocked).<br/>
              • All imported passwords are parsed &amp; encrypted directly inside your browser before saving to SQLite.
            </div>
          </div>
        </div>
        `
          : tab === "imports"
          ? `
        <div class="grid g-2 mb-16">
          <div class="card" id="imp-sec-finance" style="border-left:3px solid var(--green)">
            <div class="card-header">
              <div>
                <div class="card-title">⇄ Bank, Card &amp; Loan Statements</div>
                <div class="card-subtitle">Import CSV, OFX, QFX, or JSON statements with duplicate detection &amp; auto-categorization rules</div>
              </div>
              <span class="badge badge-green">Finance</span>
            </div>
            <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center">
              <button type="button" class="btn btn-primary btn-sm" data-open-importer="finance">⇪ Open Statement Importer</button>
              <a class="btn btn-ghost btn-sm" href="/api/export/transactions.csv">⇩ Export CSV</a>
            </div>
          </div>

          <div class="card" id="imp-sec-running" style="border-left:3px solid #ff5000">
            <div class="card-header">
              <div>
                <div class="card-title">🏃 Running GPS (.GPX / .TCX) &amp; Garmin</div>
                <div class="card-subtitle">Parse GPX/TCX offline (route map, splits, HR, cadence) or sync directly from Garmin Connect</div>
              </div>
              <span class="badge" style="background:rgba(255,80,0,0.16);color:#ff5000">Running</span>
            </div>
            <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center">
              <button type="button" class="btn btn-primary btn-sm" data-open-importer="running">⇪ Open GPS &amp; Garmin Importer</button>
            </div>
          </div>

          <div class="card" id="imp-sec-discgolf" style="border-left:3px solid #a78bfa">
            <div class="card-header">
              <div>
                <div class="card-title">🥏 Disc Golf — UDisc CSV Scorecards</div>
                <div class="card-subtitle">Auto-imports multi-player rounds, exact Par 4/5 rows, aces, birdies &amp; hole-by-hole scores</div>
              </div>
              <span class="badge badge-purple">Disc Golf</span>
            </div>
            <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center">
              <button type="button" class="btn btn-primary btn-sm" data-action="import-udisc">⇪ Import UDisc CSV</button>
            </div>
          </div>

          <div class="card" id="imp-sec-calendar" style="border-left:3px solid #38bdf8">
            <div class="card-header">
              <div>
                <div class="card-title">📅 Calendars (iCloud / Google / Outlook / .ics)</div>
                <div class="card-subtitle">Subscribe to private .ics / webcal:// feeds or upload .ics files so events appear in Calendar &amp; My Day</div>
              </div>
              <span class="badge badge-blue">Calendar</span>
            </div>
            <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center">
              <button type="button" class="btn btn-primary btn-sm" data-open-importer="calendar">⇪ Manage Calendar Feeds &amp; .ics</button>
              <button type="button" class="btn btn-ghost btn-sm" id="btn-settings-sync-cals">↻ Sync All Feeds</button>
            </div>
          </div>

          <div class="card" id="imp-sec-stride" style="border-left:3px solid #f5b942">
            <div class="card-header">
              <div>
                <div class="card-title">⚡ Stride Mileage Tracker &amp; Spark Earnings CSV</div>
                <div class="card-subtitle">Import Stride drive logs (auto-grouped by Mon–Sun week into Walmart Spark) or any Spark / ONE Pay / gig earnings CSV</div>
              </div>
              <span class="badge badge-amber">Spark</span>
            </div>
            <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center">
              <button type="button" class="btn btn-primary btn-sm" data-action="import-stride">⇪ Import Stride / Spark CSV</button>
              <button type="button" class="btn btn-ghost btn-sm" data-nav="spark">Open Spark →</button>
            </div>
            <div class="muted mt-12" style="font-size:11px">Note: Walmart Spark doesn't offer a built-in CSV export button yet, so this supports Stride Mileage CSVs, Stride Income/Expense CSVs, and custom/ONE Pay earnings CSVs.</div>
          </div>
        </div>

        <div class="card">
          <div class="card-header"><div class="card-title">Recent Statement Import Logs</div></div>
          ${
            importLogs && importLogs.length
              ? `<div class="table-wrap"><table>
                  <thead><tr><th>When</th><th>File</th><th>Format</th><th>Account</th><th class="right">Imported</th><th class="right">Skipped</th></tr></thead>
                  <tbody>
                    ${importLogs.map((l) => `<tr>
                      <td class="muted num">${esc((l.created_at || "").slice(0, 16))}</td>
                      <td><strong>${esc(l.filename)}</strong></td>
                      <td><span class="badge badge-blue">${esc(l.format)}</span></td>
                      <td class="secondary">${esc(l.account_name || "—")}</td>
                      <td class="right num pos">${l.imported_count}</td>
                      <td class="right num muted">${l.skipped_duplicates}</td>
                    </tr>`).join("")}
                  </tbody>
                </table></div>`
              : `<div class="muted" style="font-size:12.5px">No CSV/OFX/JSON imports run yet.</div>`
          }
        </div>
        `
          : tab === "categories"
          ? (() => {
            const rulesByCat = {};
            const catNamesLower = new Set(catList.map((c) => String(c.name || "").toLowerCase()));
            const orphanRules = [];
            (rules || []).forEach((r) => {
              const key = String(r.category || "").toLowerCase();
              if (!catNamesLower.has(key)) orphanRules.push(r);
              if (!rulesByCat[key]) rulesByCat[key] = [];
              rulesByCat[key].push(r);
            });
            return `
        <div class="card mb-16" style="border-left:4px solid var(--blue)">
          <div class="card-header" style="flex-wrap:wrap;gap:10px">
            <div>
              <div class="card-title">📦 Starter Category &amp; Auto-Rule Packs</div>
              <div class="card-subtitle">Quickly load expanded merchant rules (Walmart, Amazon, Spark, 401(k), Pay-in-4, school, insurance &amp; more) without deleting your existing categories</div>
            </div>
          </div>
          <div style="display:flex;gap:8px;flex-wrap:wrap">
            <button type="button" class="btn btn-ghost btn-sm" data-cat-pack="clean">Clean Slate (4 cats)</button>
            <button type="button" class="btn btn-ghost btn-sm" data-cat-pack="basic">Basic (17 cats • ~38 rules)</button>
            <button type="button" class="btn btn-primary btn-sm" data-cat-pack="advanced">Advanced (32 cats • ~105 rules)</button>
            <button type="button" class="btn btn-ghost btn-sm" data-cat-pack="max">Max Power (56 cats • ~190 rules)</button>
          </div>
        </div>

        <div class="card mb-16" style="border-left:4px solid var(--green)">
          <div class="card-header" style="flex-wrap:wrap;gap:10px">
            <div>
              <div class="card-title">🏷 Categories &amp; Auto-Rules (${catList.length} categories • ${(rules || []).length} rules)</div>
              <div class="card-subtitle"><strong>Simple 2-step setup:</strong> ① Create a category → ② Type any keyword (like <code>costco</code> or <code>spotify</code>) right inside its card to auto-tag future imports &amp; existing transactions.</div>
            </div>
            <div style="display:flex;gap:8px;flex-wrap:wrap">
              <button type="button" class="btn btn-ghost btn-sm" id="btn-apply-all-rules">↻ Apply All Rules (${(rules || []).length})</button>
              <button type="button" class="btn btn-primary btn-sm" data-action="add-category">+ New Category</button>
            </div>
          </div>

          <div class="cat-rule-grid">
            ${catList.map((c) => {
              const [gLbl, gCls] = grpMeta[c.cat_group] || [c.cat_group || "spending", "badge-neutral"];
              const myRules = rulesByCat[String(c.name || "").toLowerCase()] || [];
              return `<div class="cat-rule-card" style="border-top:3px solid ${esc(c.color_hex || "#3b82f6")}">
                <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:8px">
                  <div style="display:flex;align-items:center;gap:8px;min-width:0">
                    <span style="width:30px;height:30px;border-radius:9px;background:var(--surface);border:1px solid var(--border);display:grid;place-items:center;font-size:15px;flex-shrink:0">${formatIcon(c.icon, "🏷")}</span>
                    <div style="min-width:0">
                      <div style="font-weight:700;font-size:14px;display:flex;align-items:center;gap:5px;flex-wrap:wrap">
                        <span>${esc(c.name)}</span>
                        ${c.is_system ? "" : `<span class="badge badge-blue" style="font-size:9px">Custom</span>`}
                      </div>
                      <div class="muted" style="font-size:11px;display:flex;gap:6px;flex-wrap:wrap;margin-top:2px">
                        <span class="badge ${gCls}" style="font-size:9.5px">${esc(gLbl)}</span>
                        <span>${c.is_fixed ? "Fixed" : "Discretionary"}</span>
                        ${c.weekly_budget ? `• ${money(c.weekly_budget)}/wk` : ""}
                        ${c.spend_30d ? `• <strong>${money(c.spend_30d)}</strong>/30d` : ""}
                      </div>
                    </div>
                  </div>
                  <div style="white-space:nowrap;display:flex;gap:6px">
                    <button type="button" class="link-btn" data-edit-cat="${c.id}">Edit</button>
                    <button type="button" class="link-btn danger" data-del-cat="${c.id}" title="Delete category">×</button>
                  </div>
                </div>

                <div>
                  <div class="muted" style="font-size:10.5px;font-weight:700;text-transform:uppercase;letter-spacing:0.05em;margin-bottom:5px">Keyword Rules (${myRules.length})</div>
                  <div class="cat-rule-chips">
                    ${myRules.length
                      ? myRules.map((r) => `<span class="rule-chip" title="Matches '${esc(r.pattern)}'${r.tx_type ? ` (${esc(r.tx_type)})` : ""}${r.is_tax_deductible ? " • Tax deductible" : ""}"><span>${esc(r.pattern)}</span><button type="button" data-del-rule-chip="${r.id}" title="Remove rule">×</button></span>`).join("")
                      : `<span class="muted" style="font-size:11.5px;font-style:italic">No keyword rules yet — add one below.</span>`}
                  </div>
                </div>

                <form class="cat-inline-rule-form" data-inline-rule-cat="${esc(c.name)}">
                  <input type="text" name="pattern" placeholder="Add keyword (e.g. costco, maverik)…" required autocomplete="off" />
                  <button type="submit" class="btn btn-primary btn-sm">+ Rule</button>
                </form>
              </div>`;
            }).join("") || `<div class="empty-state" style="grid-column:1/-1">No categories yet. Click <strong>+ New Category</strong> to create your first one!</div>`}
          </div>
        </div>

        ${orphanRules.length ? `
          <div class="card mb-16" style="border-left:4px solid #f59e0b">
            <div class="card-header">
              <div>
                <div class="card-title">⚠️ Unlinked Rules (${orphanRules.length})</div>
                <div class="card-subtitle">These rules point to categories that were renamed or deleted — remove them or recreate the category</div>
              </div>
            </div>
            <div class="cat-rule-chips">
              ${orphanRules.map((r) => `<span class="rule-chip"><span>${esc(r.pattern)} → <em>${esc(r.category)}</em></span><button type="button" data-del-rule-chip="${r.id}" title="Remove rule">×</button></span>`).join("")}
            </div>
          </div>
        ` : ""}

        <div class="card">
          <div class="card-header" style="flex-wrap:wrap;gap:8px">
            <div>
              <div class="card-title">Advanced Rule Builder (Optional)</div>
              <div class="card-subtitle">Use this only if you also want to force a transaction type (expense/income/payment) or mark matches tax-deductible</div>
            </div>
          </div>
          <form id="rule-add-form" class="filter-bar">
            <input name="pattern" placeholder="Keyword (e.g. walmart spark, shell)" required />
            <select name="category">${catList.map((c) => `<option value="${esc(c.name)}">${esc(c.name)}</option>`).join("")}</select>
            <select name="tx_type">
              <option value="">Auto type from +/-</option>
              <option value="expense">expense</option>
              <option value="income">income</option>
              <option value="payment">payment</option>
              <option value="investment">investment</option>
            </select>
            <label class="checkbox-row"><input type="checkbox" name="is_tax_deductible" /> Tax deductible</label>
            <button type="submit" class="btn btn-primary btn-sm">+ Add Rule</button>
          </form>
        </div>
        `;
          })()
          : tab === "graphs"
          ? `
        <div class="card">
          <div class="card-header">
            <div>
              <div class="card-title">Graphs &amp; Display Preferences</div>
              <div class="card-subtitle">Choose Bar, Line, or Area style for every chart — you can also flip any chart live using its inline pills!</div>
            </div>
          </div>
          <form id="settings-form" class="form-grid">
            ${[
              ["chart_type_running_mileage", "Running Mileage (Weekly & Monthly)", "bar"],
              ["chart_type_running_pace", "Running Pace Trend", "line"],
              ["chart_type_wellness_minutes", "Wellness Weekly Active Minutes", "bar"],
              ["chart_type_disc_golf", "Disc Golf Round Score Trend", "line"],
              ["chart_type_subs_forecast", "Subscriptions 12-Month Forecast", "bar"],
              ["chart_type_cashflow", "Finance Earnings vs. Spending", "bar"],
              ["chart_type_credit", "Credit Score Trend", "line"],
            ]
              .map(([key, label, def]) => {
                const val = settings[key] || def;
                return `<div class="form-field">
                  <label>${esc(label)}</label>
                  <select name="${key}">
                    <option value="bar" ${val === "bar" ? "selected" : ""}>Bar Chart</option>
                    <option value="line" ${val === "line" ? "selected" : ""}>Line Chart</option>
                    <option value="area" ${val === "area" ? "selected" : ""}>Area Chart</option>
                  </select>
                </div>`;
              })
              .join("")}
            <div class="form-field full" style="display:flex;flex-direction:row;flex-wrap:wrap;gap:18px;padding-top:6px">
              <label class="checkbox-row"><input type="checkbox" name="chart_show_grid" ${settings.chart_show_grid !== "false" ? "checked" : ""} /> Show dashed horizontal gridlines</label>
              <label class="checkbox-row"><input type="checkbox" name="chart_smooth_lines" ${settings.chart_smooth_lines !== "false" ? "checked" : ""} /> Smooth Bezier curves on line/area charts</label>
              <label class="checkbox-row"><input type="checkbox" name="chart_show_points" ${settings.chart_show_points === "true" ? "checked" : ""} /> Always show data dots on line/area charts</label>
            </div>
            <div class="form-field full" style="align-items:flex-end">
              <button type="submit" class="btn btn-primary">Save Graph Preferences</button>
            </div>
          </form>
        </div>
        `
          : tab === "sections"
          ? `
        <div class="card">
          <div class="card-header" style="flex-wrap:wrap">
            <div>
              <div class="card-title">Enable / Disable Sections</div>
              <div class="card-subtitle">Hide sections you (or a friend!) don't need. <strong>No data is ever deleted</strong> — re-enabling brings everything right back, and core Accounts/Loans stay intact.</div>
            </div>
            <div style="display:flex;gap:8px;flex-wrap:wrap">
              <button type="button" class="btn btn-ghost btn-sm" data-section-preset="all">Enable All</button>
              <button type="button" class="btn btn-ghost btn-sm" data-section-preset="finance_only">Finance Only</button>
              <button type="button" class="btn btn-ghost btn-sm" data-section-preset="student">Finance + School</button>
            </div>
          </div>
          <form id="sections-toggle-form">
            <div class="grid g-2">
              ${OPTIONAL_SECTIONS.map(([key, title, grp, desc]) => {
                const enabled = !disabledSet.has(key);
                const cbId = `sec-cb-${key}`;
                return `<div class="section-card-row ${enabled ? "" : "is-disabled"}" data-section-row="${esc(key)}">
                  <label for="${cbId}" style="flex:1;cursor:pointer">
                    <div style="display:flex;align-items:center;gap:7px">
                      <strong style="font-size:13.5px">${esc(title)}</strong>
                      <span class="badge badge-neutral" style="font-size:10px">${esc(grp)}</span>
                    </div>
                    <div class="muted" style="font-size:11.5px;margin-top:2px">${esc(desc)}</div>
                  </label>
                  <input type="checkbox" id="${cbId}" class="section-enable-cb" value="${esc(key)}" ${enabled ? "checked" : ""} style="width:20px;height:20px;accent-color:var(--green);margin-top:2px;flex-shrink:0;cursor:pointer" />
                </div>`;
              }).join("")}
            </div>
            <div style="display:flex;justify-content:space-between;align-items:center;margin-top:16px;padding-top:14px;border-top:1px solid var(--border-subtle)">
              <span class="muted" style="font-size:12px">Core pages (<strong>Complete Overview</strong>, <strong>Finance Dashboard</strong>, <strong>Transactions</strong>, <strong>Accounts &amp; Debts</strong>, and <strong>Settings</strong>) always stay visible.</span>
              <button type="submit" class="btn btn-primary">Save Visible Sections</button>
            </div>
          </form>
        </div>
        `
          : tab === "general"
          ? (() => {
            const masterGroups = [
              {
                title: "Platform, Security & Sync",
                kind: "feature",
                items: [
                  ["feature_sync_enabled", "🔄 Cloud E2EE Sync", "Optional encrypted backup & multi-device sync with Life_Ledger_Server."],
                  ["feature_lockdown_enabled", "🛡️ Lockdown Ledger", "Encrypt & lock selected personal data categories with a passphrase."],
                  ["feature_vault_enabled", "🔐 Safe & Vault", "Encrypted document safe & sensitive record storage."],
                  ["feature_joint_enabled", "👥 Household & Joint", "Household members, shared accounts, job assignment & split tracking."],
                  ["feature_mail_enabled", "✉ Built-in Mail Client", "Optional live IMAP/SMTP email client inside LifeLedger."],
                  ["feature_hub_viewer_enabled", "🌐 Personal Hub Viewer", "In-app launcher for custom sites & world maps."],
                  ["feature_notifications_enabled", "🔔 Notifications & Autostart", "Desktop reminders & silent login background service."],
                  ["feature_dev_mode_enabled", "🧪 Developer Mode", "SQLite inspector, diagnostics & indicator test tools."],
                ],
              },
              {
                title: "Hub & Daily Productivity",
                kind: "section",
                items: [
                  ["my_day", "☀ My Day", "Calm daily glance showing due items & schedules."],
                  ["daily_checkin", "✓ Daily Check-In", "Morning / midday / evening habits, sleep & shift log."],
                  ["planner", "🗓 Planner", "Day time-block & weekly board linked to Calendar."],
                  ["calendar", "📅 Calendar", "Master calendar aggregating every date."],
                  ["reminders", "☑ Reminders", "Task lists with toggleable due feeds."],
                  ["routines", "🔁 Routines", "Daily chores, checklists, timers & streaks."],
                  ["shopping", "🛒 Shopping List", "Multi-store grocery lists & expense checkout."],
                  ["notes", "✎ Notes", "Folders, tags & linked personal notes."],
                ],
              },
              {
                title: "Finance, Work & Taxes",
                kind: "section",
                items: [
                  ["metrics", "∿ Metrics & Trends", "Multi-chart analytics & savings rates."],
                  ["subscriptions", "↻ Subscriptions & Bills", "Recurring bills & auto-pay tracking."],
                  ["credit", "★ Credit Monitoring", "Equifax / Experian / TransUnion scores & utilization."],
                  ["investments", "↗ IRAs & Stocks", "Holdings, prices, 1D moves & IRA caps."],
                  ["k401", "🏛 401(k) & Retirement", "Contributions, employer match & projections."],
                  ["goals", "◎ Savings Goals", "Targets & progress pace calculators."],
                  ["spark", "⚡ Walmart Spark", "Gig pay, tips, mileage & IRS deductions."],
                  ["paystubs", "◫ Jobs & Paystubs", "Multiple jobs, hourly/salary & paystubs."],
                  ["work_schedule", "◴ Work Schedule", "Shifts, PTO/time off & projected pay."],
                  ["taxes", "§ Tax Center & Estimator", "Filing checklist + federal/SE/state estimates."],
                ],
              },
              {
                title: "School, Life & Assets",
                kind: "section",
                items: [
                  ["school", "🎓 School & Semesters", "Semesters, costs, scholarships & aid."],
                  ["assignments", "📝 Assignments", "Homework, exams & priority sorting."],
                  ["vehicles", "🚗 Vehicles", "Multi-car garage, odometer & maintenance."],
                  ["schedule", "◷ Upkeep & Appointments", "Home maintenance & renewals."],
                  ["passwords", "🔑 Passwords", "Zero-knowledge password manager (uses Vault lock)."],
                ],
              },
              {
                title: "Health, Fitness & Hobbies",
                kind: "section",
                items: [
                  ["medications", "💊 Medications", "Apple Health-style meds, doses & refills."],
                  ["wellness", "♥ Wellness", "Sleep, water, steps, mood & workouts."],
                  ["running", "🏃 Running Log", "Offline GPS runs, splits, PBs & shoes."],
                  ["disc_golf", "🥏 Disc Golf", "Rounds, courses, bag & scorecards."],
                  ["everything", "∞ Everything Archive", "Top-to-bottom full database view."],
                ],
              },
            ];
            return `
        <div class="card mb-16" style="border-left:4px solid var(--green)">
          <div class="card-header" style="flex-wrap:wrap;gap:10px">
            <div>
              <div class="card-title">Master Control Center — Feature Switches <span class="badge badge-green">v4.0</span></div>
              <div class="card-subtitle">Turn <strong>any</strong> LifeLedger module or platform feature completely ON or OFF. Disabled features disappear everywhere across the sidebar, Settings &amp; Mobile app — <strong>zero data is ever deleted</strong>.</div>
            </div>
            <button type="button" class="btn btn-primary btn-sm" id="btn-desktop-redo-setup">🧭 Redo Interface Setup</button>
          </div>
          <div style="display:flex;gap:8px;flex-wrap:wrap;margin-bottom:14px">
            <button type="button" class="btn btn-primary btn-sm" data-master-preset="all">✦ Everything On</button>
            <button type="button" class="btn btn-ghost btn-sm" data-master-preset="finance">💰 Finance Only</button>
            <button type="button" class="btn btn-ghost btn-sm" data-master-preset="everyday">☀ Everyday Life</button>
            <button type="button" class="btn btn-ghost btn-sm" data-master-preset="student">🎓 Student + Finance</button>
            <button type="button" class="btn btn-ghost btn-sm" data-master-preset="private_local">🛡 Private Local Only</button>
          </div>
          <form id="master-features-form" style="display:flex;flex-direction:column;gap:16px">
            ${masterGroups.map((grp) => `
              <div>
                <div style="font-size:11.5px;font-weight:800;text-transform:uppercase;letter-spacing:0.06em;opacity:0.78;margin-bottom:8px">${esc(grp.title)}</div>
                <div class="grid g-2">
                  ${grp.items.map(([k, title, desc]) => {
                    const enabled = grp.kind === "feature" ? settings[k] !== "false" : !disabledSet.has(k);
                    const cls = grp.kind === "feature" ? "master-feature-cb" : "master-sec-cb";
                    const attr = grp.kind === "feature" ? `data-master-key="${k}"` : `data-master-sec="${k}"`;
                    return `<label class="section-card-row ${enabled ? "" : "is-disabled"}" style="cursor:pointer;display:flex;gap:10px;align-items:flex-start">
                      <div style="flex:1">
                        <div style="font-weight:700;font-size:13px">${esc(title)}</div>
                        <div class="muted" style="font-size:11.5px;margin-top:2px">${esc(desc)}</div>
                      </div>
                      <input type="checkbox" class="${cls}" name="${k}" ${attr} ${enabled ? "checked" : ""} style="width:19px;height:19px;accent-color:var(--green);margin-top:2px;flex-shrink:0;cursor:pointer" />
                    </label>`;
                  }).join("")}
                </div>
              </div>
            `).join("")}
          </form>
        </div>

        <div class="grid g-2">
          <div class="card">
            <div class="card-header"><div class="card-title">Personal Profile, Startup &amp; Alert Thresholds</div></div>
            <form id="settings-form" class="form-grid">
              <div class="form-field">
                <label>Display Name</label>
                <input name="user_name" value="${esc(settings.user_name || "You")}" />
              </div>
              <div class="form-field">
                <label>Currency Code</label>
                <input name="currency" value="${esc(settings.currency || "USD")}" />
              </div>
              <div class="form-field">
                <label>Default App Mode</label>
                <select name="mode">
                  <option value="simple" ${settings.mode === "simple" ? "selected" : ""}>Simple (Big tiles, kid-friendly &amp; calm)</option>
                  <option value="basic" ${(!settings.mode || settings.mode === "basic") ? "selected" : ""}>Basic (Default — clean &amp; easy)</option>
                  <option value="advanced" ${settings.mode === "advanced" ? "selected" : ""}>Advanced (Full ledger &amp; controls)</option>
                  <option value="analyst" ${settings.mode === "analyst" ? "selected" : ""}>Data Analyst (Every metric &amp; stat)</option>
                </select>
              </div>
              <div class="form-field">
                <label>Default Startup Page</label>
                <select name="default_start_view">
                  <option value="complete_overview" ${settings.default_start_view === "complete_overview" ? "selected" : ""}>Life Hub Overview</option>
                  <option value="my_day" ${settings.default_start_view === "my_day" ? "selected" : ""}>My Day at a Glance</option>
                  <option value="daily_checkin" ${settings.default_start_view === "daily_checkin" ? "selected" : ""}>Daily Check-In</option>
                  <option value="overview" ${settings.default_start_view === "overview" ? "selected" : ""}>Finance Dashboard</option>
                </select>
              </div>
              <div class="form-field">
                <label>Data Analyst Layout Density</label>
                <select name="analyst_density">
                  <option value="compact" ${settings.analyst_density !== "comfortable" ? "selected" : ""}>Compact (High density)</option>
                  <option value="comfortable" ${settings.analyst_density === "comfortable" ? "selected" : ""}>Comfortable</option>
                </select>
              </div>
              <div class="form-field">
                <label>Daily Check-In Schedule</label>
                <select name="checkin_schedule">
                  <option value="morning" ${settings.checkin_schedule === "morning" ? "selected" : ""}>Morning (asks sleep right away)</option>
                  <option value="midday" ${settings.checkin_schedule === "midday" ? "selected" : ""}>Midday / Lunch</option>
                  <option value="evening" ${(!settings.checkin_schedule || settings.checkin_schedule === "evening") ? "selected" : ""}>Evening (sleep = night before)</option>
                  <option value="split" ${settings.checkin_schedule === "split" ? "selected" : ""}>Split (Morning + Evening)</option>
                  <option value="custom" ${settings.checkin_schedule === "custom" ? "selected" : ""}>Custom Time</option>
                </select>
              </div>
              <div class="form-field">
                <label>Morning Check-In Time</label>
                <input type="time" name="checkin_morning_time" value="${esc(settings.checkin_morning_time || "08:30")}" />
              </div>
              <div class="form-field">
                <label>Midday / Lunch Check-In Time</label>
                <input type="time" name="checkin_midday_time" value="${esc(settings.checkin_midday_time || "12:30")}" />
              </div>
              <div class="form-field">
                <label>Evening / Main Check-In Reminder</label>
                <input type="time" name="checkin_reminder_time" value="${esc(settings.checkin_reminder_time || "20:00")}" />
              </div>
              <div class="form-field">
                <label>Daily Water Goal (oz)</label>
                <input type="number" step="4" name="checkin_water_goal_oz" value="${esc(settings.checkin_water_goal_oz || "80")}" />
              </div>
              <div class="form-field">
                <label>Daily Steps Goal</label>
                <input type="number" step="500" name="checkin_steps_goal" value="${esc(settings.checkin_steps_goal || "8000")}" />
              </div>
              <div class="form-field">
                <label>Daily Sleep Goal (hrs)</label>
                <input type="number" step="0.5" name="checkin_sleep_goal_hrs" value="${esc(settings.checkin_sleep_goal_hrs || "7.5")}" />
              </div>
              <div class="form-field full">
                <label class="checkbox-row"><input type="checkbox" name="checkin_auto_meds" ${settings.checkin_auto_meds !== "false" ? "checked" : ""} /> <strong>Auto-create Medication Check-Ins</strong> — show meds due today inside Daily Check-In and alert at each med's exact scheduled time (even if it's the only thing due then)</label>
              </div>
              <div class="form-field">
                <label>Workouts &amp; Running Layout</label>
                <select name="fitness_nav_mode">
                  <option value="combined" ${(!settings.fitness_nav_mode || settings.fitness_nav_mode === "combined") ? "selected" : ""}>Combined (Workouts &amp; Running hub — Default)</option>
                  <option value="separate" ${settings.fitness_nav_mode === "separate" ? "selected" : ""}>Separate (Workouts + Running Log)</option>
                  <option value="workouts_only" ${settings.fitness_nav_mode === "workouts_only" ? "selected" : ""}>Workouts Only (hides Running)</option>
                  <option value="running_only" ${settings.fitness_nav_mode === "running_only" ? "selected" : ""}>Running Only (hides Workouts)</option>
                </select>
              </div>
              <div class="form-field">
                <label>Theme</label>
                <select name="theme">
                  <option value="dark" ${(!settings.theme || settings.theme === "dark") ? "selected" : ""}>Clean Dark (Default)</option>
                  <option value="light" ${settings.theme === "light" ? "selected" : ""}>Clean Light</option>
                  <option value="robinhood" ${settings.theme === "robinhood" ? "selected" : ""}>Robinhood OLED</option>
                  <option value="midnight" ${settings.theme === "midnight" ? "selected" : ""}>Midnight Slate</option>
                  <option value="apple_frosted" ${settings.theme === "apple_frosted" ? "selected" : ""}>Apple Frosted Light</option>
                  <option value="apple_frosted_dark" ${settings.theme === "apple_frosted_dark" ? "selected" : ""}>Apple Frosted Dark</option>
                </select>
              </div>
              <div class="form-field">
                <label>Weekly Income Goal ($)</label>
                <input type="number" step="10" name="weekly_income_goal" value="${esc(settings.weekly_income_goal)}" />
              </div>
              <div class="form-field">
                <label>Weekly Spending Target ($)</label>
                <input type="number" step="10" name="weekly_spending_budget" value="${esc(settings.weekly_spending_budget)}" />
              </div>
              <div class="form-field">
                <label>Emergency Fund Goal ($)</label>
                <input type="number" step="100" name="emergency_fund_goal" value="${esc(settings.emergency_fund_goal)}" />
              </div>
              <div class="form-field">
                <label>Vehicle "Due Soon" Warning (mi)</label>
                <input type="number" step="50" name="vehicle_due_soon_miles" value="${esc(settings.vehicle_due_soon_miles || "600")}" />
              </div>
              <div class="form-field">
                <label>Upkeep "Due Soon" Warning (days)</label>
                <input type="number" step="1" name="upkeep_due_soon_days" value="${esc(settings.upkeep_due_soon_days || "14")}" />
              </div>
              <div class="form-field">
                <label>Preferred Date Format</label>
                <select name="date_format">
                  <option value="YYYY-MM-DD" ${settings.date_format === "YYYY-MM-DD" ? "selected" : ""}>YYYY-MM-DD</option>
                  <option value="MM/DD/YYYY" ${settings.date_format === "MM/DD/YYYY" ? "selected" : ""}>MM/DD/YYYY</option>
                </select>
              </div>
              <div class="form-field full" style="align-items:flex-end">
                <button type="submit" class="btn btn-primary">Save General Settings</button>
              </div>
            </form>
          </div>

          <div class="card">
            <div class="card-header"><div class="card-title">Weekly Category Budgets (Basic Mode)</div></div>
            <form id="budget-add-form" style="display:flex;gap:8px;margin-bottom:12px">
              <select name="category" style="flex:1">${categories.map((c) => `<option>${esc(c)}</option>`).join("")}</select>
              <input type="number" step="5" name="weekly_limit" placeholder="$/wk" style="width:95px" required />
              <button type="submit" class="btn btn-ghost btn-sm">Set</button>
            </form>
            ${
              budgets.length
                ? budgets
                    .map(
                      (b) => `<div class="list-row">
                        <span>${esc(b.category)}</span>
                        <span style="display:flex;gap:12px;align-items:center"><strong class="num">${money(b.weekly_limit)}/wk</strong><button class="link-btn danger" data-del-budget="${b.id}">Del</button></span>
                      </div>`
                    )
                    .join("")
                : `<div class="muted" style="font-size:12.5px">No category budgets set yet.</div>`
            }
          </div>
        </div>
        `;
          })()
          : tab === "finance"
          ? `
        <div class="grid g-2">
          <div class="card">
            <div class="card-header"><div class="card-title">Subscriptions, Credit &amp; Alert Preferences</div></div>
            <form id="settings-form" class="form-grid">
              <div class="form-field full">
                <label class="checkbox-row"><input type="checkbox" name="auto_process_subscriptions" ${settings.auto_process_subscriptions !== "false" ? "checked" : ""} /> Automatically pull due auto-pay subscriptions &amp; bills (startup + hourly)</label>
              </div>
              <div class="form-field">
                <label>Target Credit Score</label>
                <input type="number" min="300" max="850" name="credit_target_score" value="${esc(settings.credit_target_score || "750")}" />
              </div>
              <div class="form-field">
                <label>Target Utilization (%)</label>
                <input type="number" step="1" min="1" max="100" name="credit_util_target_pct" value="${esc(settings.credit_util_target_pct || "10")}" />
              </div>
              <div class="form-field">
                <label>Credit Score Check-In Reminder (days)</label>
                <input type="number" min="7" max="180" name="credit_checkin_days" value="${esc(settings.credit_checkin_days || "30")}" />
              </div>
              <div class="form-field">
                <label>Weekly Spending Budget (\$)</label>
                <input type="number" step="10" name="weekly_spending_budget" value="${esc(settings.weekly_spending_budget || "500")}" />
              </div>
              <div class="form-field full" style="align-items:flex-end">
                <button type="submit" class="btn btn-primary">Save Finance &amp; Credit Settings</button>
              </div>
            </form>
          </div>
          <div class="card">
            <div class="card-header"><div class="card-title">Quick Navigation</div></div>
            <div class="list-row"><div><div class="list-title">Subscriptions &amp; Bills</div><div class="list-sub">Manage auto-pay items, splits &amp; charge history</div></div><button class="btn btn-ghost btn-sm" data-nav="subscriptions">Open →</button></div>
            <div class="list-row"><div><div class="list-title">Credit Monitoring</div><div class="list-sub">Log Equifax / Experian / TransUnion scores &amp; paydown targets</div></div><button class="btn btn-ghost btn-sm" data-nav="credit">Open →</button></div>
            <div class="list-row"><div><div class="list-title">Accounts &amp; Debts</div><div class="list-sub">Credit limits, APRs, due days &amp; loan balances</div></div><button class="btn btn-ghost btn-sm" data-nav="accounts">Open →</button></div>
          </div>
        </div>
        `
          : tab === "mail"
          ? (() => {
            const em = (state && state.email) || {};
            const accs = em.accounts || [];
            const tel = em.telemetry || {};
            const curLayout = settings.email_layout || "3-pane";
            const LAYOUTS = [
              ["3-pane", "Classic 3-Pane", "Folders • List • Reader", `<span style="width:18%"></span><span style="width:32%"></span><span style="flex:1;background:var(--green-soft)"></span>`],
              ["vertical", "Split Bottom", "Top list • Wide HTML reader below", `<span style="width:18%"></span><span style="flex:1;display:flex;flex-direction:column;gap:2px;background:transparent"><span style="height:40%;width:100%;display:block"></span><span style="flex:1;width:100%;display:block;background:var(--green-soft)"></span></span>`],
              ["list", "Inbox List", "Full-width Gmail-style rows", `<span style="width:18%"></span><span style="flex:1;background:var(--green-soft)"></span>`],
              ["compact", "Compact Dense", "Single-line power-user list", `<span style="width:16%"></span><span style="width:36%"></span><span style="flex:1;background:var(--green-soft)"></span>`],
              ["cards", "Card Feed", "Spacious rounded email cards", `<span style="width:18%"></span><span style="flex:1;display:grid;grid-template-columns:1fr 1fr;gap:2px;background:transparent"><span style="background:var(--green-soft)"></span><span style="background:var(--green-soft)"></span><span style="background:var(--green-soft)"></span><span style="background:var(--green-soft)"></span></span>`],
            ];
            return `
        <div class="card mb-16">
          <div class="card-header" style="flex-wrap:wrap;gap:10px">
            <div>
              <div class="card-title">✉ Zero-Storage Live Mail <span class="badge badge-green" style="font-size:9.5px">0 B ON DISK</span></div>
              <div class="card-subtitle">Manage IMAP/SMTP accounts, pick a layout, tune sorting/grouping, privacy rules, HTML rendering, composing &amp; shortcuts</div>
            </div>
            <div style="display:flex;gap:8px;flex-wrap:wrap">
              <button type="button" class="btn btn-primary btn-sm" data-nav="email">✉ Open Inbox</button>
              <button type="button" class="btn btn-ghost btn-sm" id="btn-ms-add-acc">+ Add Account</button>
              <button type="button" class="btn btn-ghost btn-sm" id="btn-ms-manage-acc">⚙ Accounts (${accs.length})</button>
            </div>
          </div>

          <div style="display:flex;flex-direction:column;gap:8px">
            ${accs.length ? accs.map((a) => `
              <div class="list-row" style="padding:9px 12px;border:1px solid var(--border-subtle);border-radius:10px;gap:10px;flex-wrap:wrap">
                <div style="display:flex;align-items:center;gap:9px;min-width:200px;flex:1">
                  <span class="mail-acc-dot" style="background:${esc(a.color_hex || "#3b82f6")}"></span>
                  <div>
                    <div class="list-title">${esc(a.label)} ${a.is_default ? `<span class="badge badge-green" style="font-size:9px">Default</span>` : ""} ${a.unlocked ? `<span class="badge badge-blue" style="font-size:9px">Unlocked</span>` : `<span class="badge badge-neutral" style="font-size:9px">Locked</span>`}</div>
                    <div class="list-sub">${esc(a.email_address)} • ${esc(a.imap_host)}:${a.imap_port} • ${a.has_saved_creds ? "Encrypted cred" : "Session-only"}</div>
                  </div>
                </div>
                <span class="muted" style="font-size:11.5px">${esc(a.provider)}</span>
              </div>
            `).join("") : `<div class="muted" style="font-size:12.5px">No accounts connected yet. Click <strong>+ Add Account</strong> to connect Gmail, iCloud, Outlook, Yahoo, Fastmail, Proton Bridge, or custom IMAP/SMTP.</div>`}
          </div>
        </div>

        <form id="mail-settings-tab-form">
          <div class="card mb-16">
            <div class="card-header"><div class="card-title">🧩 Mail Layout</div><span class="muted" style="font-size:11.5px">Also switchable anytime in the Mail toolbar</span></div>
            <div class="mail-layout-grid">
              ${LAYOUTS.map(([k, title, desc, wire]) => `
                <label class="mail-layout-card ${curLayout === k ? "active" : ""}" data-ms-layout-card="${k}">
                  <input type="radio" name="email_layout" value="${k}" ${curLayout === k ? "checked" : ""} class="hidden" />
                  <div class="mail-layout-wire">${wire}</div>
                  <div style="font-weight:700;font-size:12.8px">${esc(title)}</div>
                  <div class="muted" style="font-size:11px">${esc(desc)}</div>
                </label>
              `).join("")}
            </div>
          </div>

          <div class="grid g-2 mb-16">
            <div class="card">
              <div class="card-header"><div class="card-title">↕ Sorting, Grouping &amp; Display</div></div>
              <div class="form-grid">
                <div class="form-field">
                  <label>Default Sort Order</label>
                  <select name="email_sort">
                    ${[
                      ["date_desc", "Date: Newest First"],
                      ["date_asc", "Date: Oldest First"],
                      ["from_asc", "Sender: A → Z"],
                      ["from_desc", "Sender: Z → A"],
                      ["subject_asc", "Subject: A → Z"],
                      ["subject_desc", "Subject: Z → A"],
                      ["unread_first", "Unread First"],
                      ["starred_first", "Starred First"],
                      ["attach_first", "With Attachments First"],
                      ["size_desc", "Size: Largest First"],
                      ["size_asc", "Size: Smallest First"],
                    ].map(([v, l]) => `<option value="${v}" ${(settings.email_sort || "date_desc") === v ? "selected" : ""}>${l}</option>`).join("")}
                  </select>
                </div>
                <div class="form-field">
                  <label>Default Group By</label>
                  <select name="email_group_by">
                    ${[["none", "No Grouping"], ["date", "Date (Today / Yesterday / Week / Older)"], ["sender", "Sender"], ["account", "Account"]].map(([v, l]) => `<option value="${v}" ${(settings.email_group_by || "none") === v ? "selected" : ""}>${l}</option>`).join("")}
                  </select>
                </div>
                <div class="form-field">
                  <label>Messages Per Page</label>
                  <select name="email_per_page">
                    ${["25", "40", "60", "100"].map((v) => `<option value="${v}" ${String(settings.email_per_page || "40") === v ? "selected" : ""}>${v} messages</option>`).join("")}
                  </select>
                </div>
                <div class="form-field">
                  <label>HTML Reader Paper Theme</label>
                  <select name="email_reader_theme">
                    ${[["light", "Light Paper (Original colors)"], ["dim", "Dim Warm Paper"], ["dark", "Dark Inverted"]].map(([v, l]) => `<option value="${v}" ${(settings.email_reader_theme || "light") === v ? "selected" : ""}>${l}</option>`).join("")}
                  </select>
                </div>
                <div class="form-field">
                  <label>HTML Reader Zoom</label>
                  <select name="email_reader_zoom">
                    ${["90", "100", "115", "130"].map((v) => `<option value="${v}" ${String(settings.email_reader_zoom || "100") === v ? "selected" : ""}>${v}%</option>`).join("")}
                  </select>
                </div>
                <div class="form-field" style="justify-content:center;gap:7px">
                  <label class="checkbox-row" style="font-size:12px"><input type="checkbox" name="email_show_avatars" ${settings.email_show_avatars !== "false" ? "checked" : ""} /> Show sender avatars</label>
                  <label class="checkbox-row" style="font-size:12px"><input type="checkbox" name="email_show_size" ${settings.email_show_size !== "false" ? "checked" : ""} /> Show message size</label>
                  <label class="checkbox-row" style="font-size:12px"><input type="checkbox" name="email_thread_grouping" ${settings.email_thread_grouping === "true" ? "checked" : ""} /> Group matching subjects (threads)</label>
                </div>
              </div>
            </div>

            <div class="card">
              <div class="card-header"><div class="card-title">🛡 Privacy, Sync &amp; Composing</div></div>
              <div class="form-grid">
                <div class="form-field">
                  <label>Auto-Poll Interval</label>
                  <select name="email_poll_mins">
                    ${[["0", "Off (manual refresh)"], ["2", "Every 2 minutes"], ["5", "Every 5 minutes"], ["10", "Every 10 minutes"], ["15", "Every 15 minutes"], ["30", "Every 30 minutes"]].map(([v, l]) => `<option value="${v}" ${String(settings.email_poll_mins || "0") === v ? "selected" : ""}>${l}</option>`).join("")}
                  </select>
                </div>
                <div class="form-field">
                  <label>Always Bcc (optional)</label>
                  <input type="email" name="email_always_bcc" value="${esc(settings.email_always_bcc || "")}" placeholder="archive@example.com" />
                </div>
                <div class="form-field full" style="gap:7px">
                  <label class="checkbox-row" style="font-size:12px"><input type="checkbox" name="email_auto_load_images" ${settings.email_default_block_images === "false" ? "checked" : ""} /> <span>Auto-load remote images in emails (off = safer against tracking pixels; inline <code>cid:</code> images always load offline)</span></label>
                  <label class="checkbox-row" style="font-size:12px"><input type="checkbox" name="email_allow_links" ${settings.email_allow_links !== "false" ? "checked" : ""} /> Allow clicking links inside sandboxed emails (JS remains 100% blocked)</label>
                  <label class="checkbox-row" style="font-size:12px"><input type="checkbox" name="email_mark_read_open" ${settings.email_mark_read_open !== "false" ? "checked" : ""} /> Automatically mark email as read when opened</label>
                  <label class="checkbox-row" style="font-size:12px"><input type="checkbox" name="email_notif_enabled" ${settings.email_notif_enabled === "true" ? "checked" : ""} /> Desktop alert on new unread (subject-free for privacy)</label>
                  <label class="checkbox-row" style="font-size:12px"><input type="checkbox" name="email_warn_no_subject" ${settings.email_warn_no_subject !== "false" ? "checked" : ""} /> Warn before sending without a subject</label>
                  <label class="checkbox-row" style="font-size:12px"><input type="checkbox" name="email_shortcuts_enabled" ${settings.email_shortcuts_enabled !== "false" ? "checked" : ""} /> Enable Mail keyboard shortcuts</label>
                  <label class="checkbox-row" style="font-size:12px;border-top:1px solid var(--border-subtle);padding-top:7px"><input type="checkbox" name="mail_local_store" ${settings.mail_local_store === "true" ? "checked" : ""} /> <span><strong>Locally store &amp; cache synced emails in SQLite (OFF by default)</strong> — keeps a local copy for offline browsing/search. Excluded from cloud sync unless you export a backup.</span></label>
                </div>
              </div>
            </div>
          </div>

          <div class="card mb-16">
            <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px">
              <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center">
                <button type="button" class="btn btn-ghost btn-sm" id="btn-ms-clear-ram">🧹 Clear RAM Cache (${tel.ram_cache_entries || 0})</button>
                <button type="button" class="btn btn-ghost btn-sm" id="btn-ms-clear-local-mail">🗑 Clear Local Mail DB</button>
                <button type="button" class="btn btn-ghost btn-sm" id="btn-ms-lock-all">🔒 Lock All Accounts</button>
                <button type="button" class="btn btn-ghost btn-sm" id="btn-ms-export-mail">⬇ Export Mail Offline (.mbox / .zip)</button>
              </div>
              <button type="submit" class="btn btn-primary">💾 Save Mail Settings</button>
            </div>
            <div class="muted" style="font-size:11.5px;margin-top:10px;padding-top:10px;border-top:1px solid var(--border-subtle)">
              <strong>Storage Architecture:</strong> LifeLedger keeps <strong>zero emails on disk</strong> by default (90s volatile RAM cache only; IMAP server stays the source of truth). You can download any message (<code>.eml</code>), folder (<code>.mbox</code> for Thunderbird/Apple Mail), or full account archive (<code>.zip</code> of <code>.eml</code> + <code>manifest.json</code>) offline directly to your computer anytime.
            </div>
          </div>
        </form>

        <div class="card">
          <div class="card-header"><div class="card-title">⌨ Mail Keyboard Shortcuts</div><span class="muted" style="font-size:11.5px">Active whenever viewing Mail (disabled while typing)</span></div>
          <div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(195px,1fr));gap:8px;font-size:12px">
            ${[
              ["j / k", "Next / Previous email"],
              ["c", "Compose new email"],
              ["r / a", "Reply / Reply All"],
              ["f", "Forward email"],
              ["s", "Star / unstar"],
              ["u", "Toggle read / unread"],
              ["e", "Archive email"],
              ["#", "Move to Trash"],
              ["/", "Focus search bar"],
              ["Esc", "Close open email"],
            ].map(([k, d]) => `<div style="display:flex;align-items:center;gap:8px"><span class="mail-kbd">${esc(k)}</span><span class="muted">${esc(d)}</span></div>`).join("")}
          </div>
        </div>
            `;
          })()
          : tab === "integrations"
          ? `
        <div class="grid g-2">
          <div class="card">
            <div class="card-header"><div class="card-title">⌚ Garmin Connect Direct Sync</div><button class="btn btn-ghost btn-sm" data-nav="running" data-subtab="import">Configure →</button></div>
            <form id="settings-form" class="form-grid">
              <div class="form-field full">
                <label class="checkbox-row"><input type="checkbox" name="garmin_auto_sync" ${settings.garmin_auto_sync === "true" ? "checked" : ""} /> Auto-sync Garmin Connect once per day</label>
              </div>
              <div class="form-field full">
                <label class="checkbox-row"><input type="checkbox" name="garmin_sync_wellness" ${settings.garmin_sync_wellness !== "false" ? "checked" : ""} /> Also sync daily steps &amp; sleep to Wellness</label>
              </div>
              <div class="form-field">
                <label>Lookback Window (days)</label>
                <input type="number" min="1" max="365" name="garmin_lookback_days" value="${esc(settings.garmin_lookback_days || "14")}" />
              </div>
              <div class="form-field">
                <label>Last Sync Status</label>
                <input value="${esc(settings.garmin_last_status || "Never synced")}" disabled />
              </div>
              <div class="form-field full">
                <div class="muted" style="font-size:12px">Passwords are never stored — OAuth session tokens stay locally in <code>data/garmin_tokens/</code>. Windows installer: <code>setup-garmin.bat</code>.</div>
              </div>
              <div class="form-field full" style="align-items:flex-end">
                <button type="submit" class="btn btn-primary">Save Integration Settings</button>
              </div>
            </form>
          </div>
          <div class="card">
            <div class="card-header"><div class="card-title">↗ Stock Prices &amp; Desktop Shell</div></div>
            <div class="list-row"><div><div class="list-title">Daily Stock / Crypto Auto-Fetch</div><div class="list-sub">Zero API key via Yahoo Finance (${settings.auto_fetch_stock_prices !== "false" ? "ON" : "OFF"})</div></div><button class="btn btn-ghost btn-sm" data-nav="investments">Open →</button></div>
            <div class="list-row"><div><div class="list-title">Standalone Electron App</div><div class="list-sub">Runs natively with no browser tabs via <code>run.sh</code> or Chromium <code>--app=</code> fallback</div></div><span class="badge badge-green">Ready</span></div>
            <div class="list-row"><div><div class="list-title">Local Database</div><div class="list-sub"><code>${esc(diag.db_path || "data/pulse_finance.db")}</code></div></div><span class="badge badge-neutral">${esc(diag.db_size_kb || 0)} KB</span></div>
          </div>
        </div>
        `
          : tab === "gig_work"
          ? (() => {
            const DAY_LABELS = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
            const DEFAULT_GIG = [
              { id: "spark", name: "Walmart Spark", emoji: "⚡", color: "#0071ce", enabled: true, schedule: "weekly", weekly_day: 0, custom_days: [0, 5, 6], reminder_time: "19:00", track_miles: true, track_pay: true, track_tips: true, track_hours: true, track_trips: true },
              { id: "doordash", name: "DoorDash", emoji: "🚗", color: "#ff3008", enabled: false, schedule: "weekly", weekly_day: 0, custom_days: [0, 5, 6], reminder_time: "20:00", track_miles: true, track_pay: true, track_tips: true, track_hours: true, track_trips: true },
              { id: "instacart", name: "Instacart", emoji: "🛒", color: "#43b02a", enabled: false, schedule: "weekly", weekly_day: 0, custom_days: [0, 6], reminder_time: "19:30", track_miles: true, track_pay: true, track_tips: true, track_hours: true, track_trips: true },
              { id: "uber_eats", name: "Uber Eats", emoji: "🍔", color: "#06c167", enabled: false, schedule: "weekly", weekly_day: 0, custom_days: [0, 5, 6], reminder_time: "20:00", track_miles: true, track_pay: true, track_tips: true, track_hours: true, track_trips: true },
              { id: "uber", name: "Uber Rideshare", emoji: "🚘", color: "#374151", enabled: false, schedule: "weekly", weekly_day: 0, custom_days: [0, 5, 6], reminder_time: "20:00", track_miles: true, track_pay: true, track_tips: true, track_hours: true, track_trips: true },
              { id: "lyft", name: "Lyft", emoji: "💗", color: "#ff00bf", enabled: false, schedule: "weekly", weekly_day: 0, custom_days: [0, 5, 6], reminder_time: "20:00", track_miles: true, track_pay: true, track_tips: true, track_hours: true, track_trips: true },
              { id: "grubhub", name: "Grubhub", emoji: "🥡", color: "#f63440", enabled: false, schedule: "weekly", weekly_day: 0, custom_days: [0, 5, 6], reminder_time: "20:00", track_miles: true, track_pay: true, track_tips: true, track_hours: true, track_trips: true },
              { id: "amazon_flex", name: "Amazon Flex", emoji: "📦", color: "#ff9900", enabled: false, schedule: "weekly", weekly_day: 0, custom_days: [0, 3, 6], reminder_time: "19:00", track_miles: true, track_pay: true, track_tips: true, track_hours: true, track_trips: true },
              { id: "shipt", name: "Shipt", emoji: "🛍", color: "#00a86b", enabled: false, schedule: "weekly", weekly_day: 0, custom_days: [0, 6], reminder_time: "19:30", track_miles: true, track_pay: true, track_tips: true, track_hours: true, track_trips: true },
              { id: "stride", name: "Stride Mileage", emoji: "🛣", color: "#0ea5e9", enabled: false, schedule: "weekly", weekly_day: 0, custom_days: [0], reminder_time: "19:00", track_miles: true, track_pay: false, track_tips: false, track_hours: false, track_trips: false },
            ];
            let plats = DEFAULT_GIG;
            try {
              const p = JSON.parse(settings.gig_platforms_json || "[]");
              if (Array.isArray(p) && p.length) plats = p;
            } catch {}
            const activePreset = settings.gig_active_preset || "spark_only";
            const enabledCount = plats.filter((x) => x.enabled).length;
            const PACKS = [
              ["spark_only", "⚡ Spark Only"],
              ["food_delivery", "🍔 Food Delivery"],
              ["grocery_delivery", "🛒 Grocery Delivery"],
              ["rideshare", "🚘 Rideshare"],
              ["multi_app", "🚀 Full Multi-App"],
              ["none", "Off / None"],
            ];
            return `
        <div class="card mb-16" style="border-left:4px solid var(--green)">
          <div class="card-header">
            <div>
              <div class="card-title">🚗 Gig Work Platforms &amp; Presets <span class="badge badge-green">${enabledCount} enabled</span></div>
              <div class="card-subtitle">Walmart Spark is now a preset alongside DoorDash, Instacart, Uber, Lyft, Grubhub, Amazon Flex, Shipt, Stride &amp; custom platforms. Pick one or combine multiple — schedules sync automatically to Mobile &amp; Notifications.</div>
            </div>
          </div>
          <div class="muted" style="font-size:11.5px;margin-bottom:6px;font-weight:700">1-Tap Preset Packs</div>
          <div style="display:flex;gap:7px;flex-wrap:wrap;margin-bottom:14px">
            ${PACKS.map(([pid, lbl]) => `<button type="button" class="btn ${activePreset === pid ? "btn-primary" : "btn-ghost"} btn-sm" data-gig-preset="${pid}">${lbl}</button>`).join("")}
          </div>
          <div id="gig-platforms-list" style="display:flex;flex-direction:column;gap:10px">
            ${plats.map((p, idx) => {
              const cDays = new Set((p.custom_days || []).map(Number));
              return `
              <div style="padding:11px 12px;border-radius:11px;background:var(--surface-2);border:1px solid ${p.enabled ? "var(--green)" : "var(--border-subtle)"}">
                <div style="display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap">
                  <label class="checkbox-row" style="font-size:13.5px;font-weight:700;gap:8px">
                    <input type="checkbox" data-gig-idx="${idx}" data-gig-field="enabled" ${p.enabled ? "checked" : ""} />
                    <span>${esc(p.emoji || "🚗")} ${esc(p.name)}</span>
                    ${p.is_custom ? `<span class="badge badge-blue" style="font-size:9.5px">Custom</span>` : ""}
                  </label>
                  <div style="display:flex;gap:6px;align-items:center;flex-wrap:wrap">
                    <select data-gig-idx="${idx}" data-gig-field="schedule" style="font-size:12px;padding:4px 8px;border-radius:8px;background:var(--surface);border:1px solid var(--border-subtle);color:var(--text)">
                      <option value="daily" ${p.schedule === "daily" ? "selected" : ""}>Log Every Day</option>
                      <option value="weekly" ${p.schedule === "weekly" ? "selected" : ""}>Log Weekly (Pick Day)</option>
                      <option value="custom_days" ${p.schedule === "custom_days" ? "selected" : ""}>Custom Days</option>
                      <option value="off" ${p.schedule === "off" ? "selected" : ""}>No Reminder (Manual)</option>
                    </select>
                    ${p.schedule === "weekly" ? `
                    <select data-gig-idx="${idx}" data-gig-field="weekly_day" style="font-size:12px;padding:4px 8px;border-radius:8px;background:var(--surface);border:1px solid var(--border-subtle);color:var(--text)">
                      ${DAY_LABELS.map((dl, di) => `<option value="${di}" ${Number(p.weekly_day || 0) === di ? "selected" : ""}>Every ${dl}</option>`).join("")}
                    </select>` : ""}
                    <input type="time" data-gig-idx="${idx}" data-gig-field="reminder_time" value="${esc(p.reminder_time || "19:00")}" style="font-size:12px;padding:3px 7px;border-radius:8px;background:var(--surface);border:1px solid var(--border-subtle);color:var(--text)" />
                    ${p.is_custom ? `<button type="button" class="btn btn-ghost btn-sm" data-gig-del="${idx}" style="color:var(--red)">✕</button>` : ""}
                  </div>
                </div>
                ${p.schedule === "custom_days" ? `
                <div style="display:flex;gap:5px;flex-wrap:wrap;margin-top:8px">
                  ${DAY_LABELS.map((dl, di) => `<label class="checkbox-row" style="font-size:11.5px;padding:3px 8px;border-radius:999px;background:var(--surface);border:1px solid ${cDays.has(di) ? "var(--green)" : "var(--border-subtle)"}">
                    <input type="checkbox" data-gig-idx="${idx}" data-gig-cday="${di}" ${cDays.has(di) ? "checked" : ""} /> ${dl}
                  </label>`).join("")}
                </div>` : ""}
                ${p.enabled ? `
                <div style="display:flex;gap:12px;flex-wrap:wrap;margin-top:8px;font-size:11.5px;color:var(--text-secondary)">
                  <label class="checkbox-row"><input type="checkbox" data-gig-idx="${idx}" data-gig-field="track_miles" ${p.track_miles !== false ? "checked" : ""} /> Miles</label>
                  <label class="checkbox-row"><input type="checkbox" data-gig-idx="${idx}" data-gig-field="track_pay" ${p.track_pay !== false ? "checked" : ""} /> Base Pay</label>
                  <label class="checkbox-row"><input type="checkbox" data-gig-idx="${idx}" data-gig-field="track_tips" ${p.track_tips !== false ? "checked" : ""} /> Tips</label>
                  <label class="checkbox-row"><input type="checkbox" data-gig-idx="${idx}" data-gig-field="track_hours" ${p.track_hours !== false ? "checked" : ""} /> Hours</label>
                  <label class="checkbox-row"><input type="checkbox" data-gig-idx="${idx}" data-gig-field="track_trips" ${p.track_trips !== false ? "checked" : ""} /> Trips</label>
                </div>` : ""}
              </div>`;
            }).join("")}
          </div>
          <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;margin-top:14px">
            <button type="button" class="btn btn-ghost btn-sm" id="btn-gig-log-now">+ Log Gig Entry Now</button>
            <button type="button" class="btn btn-primary btn-sm" id="btn-gig-save">Save Gig Settings</button>
          </div>
        </div>
        <div class="card">
          <div class="card-header">
            <div>
              <div class="card-title">＋ Add Custom Gig Platform</div>
              <div class="card-subtitle">Track any local courier, catering, tutoring, or mileage-based side hustle</div>
            </div>
          </div>
          <form id="gig-add-custom-form" style="display:flex;gap:8px;flex-wrap:wrap;align-items:end">
            <div class="form-field" style="width:58px"><label>Emoji</label><input class="input" name="emoji" value="🚚" style="text-align:center" /></div>
            <div class="form-field" style="flex:1;min-width:170px"><label>Platform Name</label><input class="input" name="name" required placeholder="e.g. Roadie, GoPuff, Catering" /></div>
            <div class="form-field" style="width:150px"><label>Log Schedule</label><select class="input" name="schedule"><option value="daily">Every Day</option><option value="weekly" selected>Every Sunday</option><option value="custom_days">Custom Days</option><option value="off">Manual Only</option></select></div>
            <div class="form-field" style="width:110px"><label>Time</label><input class="input" type="time" name="reminder_time" value="19:00" /></div>
            <button type="submit" class="btn btn-primary btn-sm" style="height:38px">+ Add Platform</button>
          </form>
        </div>
            `;
          })()
          : tab === "income"
          ? `
        <div class="card">
          <div class="card-header"><div class="card-title">Jobs, Walmart Spark, Tax Profile &amp; Stock Auto-Sync</div></div>
          <form id="settings-form" class="form-grid">
            <div class="form-field">
              <label>Default Employer Name</label>
              <input name="employer_name" value="${esc(settings.employer_name)}" />
            </div>
            <div class="form-field">
              <label>Default Pay Frequency</label>
              <select name="employer_pay_freq">
                ${["weekly", "biweekly", "semimonthly", "monthly"].map((f) => `<option value="${f}" ${settings.employer_pay_freq === f ? "selected" : ""}>${f}</option>`).join("")}
              </select>
            </div>
            <div class="form-field">
              <label>Tax Year</label>
              <input type="number" name="tax_year" value="${esc(settings.tax_year)}" />
            </div>
            <div class="form-field">
              <label>Filing Status</label>
              <select name="filing_status">
                <option value="single" ${settings.filing_status === "single" ? "selected" : ""}>Single</option>
                <option value="married_joint" ${settings.filing_status === "married_joint" ? "selected" : ""}>Married Filing Jointly</option>
                <option value="head_of_household" ${settings.filing_status === "head_of_household" ? "selected" : ""}>Head of Household</option>
                <option value="married_separate" ${settings.filing_status === "married_separate" ? "selected" : ""}>Married Filing Separately</option>
              </select>
            </div>
            <div class="form-field">
              <label>State Name</label>
              <input name="state_name" value="${esc(settings.state_name)}" />
            </div>
            <div class="form-field">
              <label>Est. State Income Tax Rate (%)</label>
              <input type="number" step="0.1" name="state_tax_rate" value="${esc(settings.state_tax_rate)}" />
            </div>
            <div class="form-field">
              <label>Mileage Deduction Rate Mode</label>
              <select name="mileage_rate_mode">
                <option value="irs_2026_split" ${settings.mileage_rate_mode === "irs_2026_split" ? "selected" : ""}>IRS 2026 Split (72.5¢ / 76¢)</option>
                <option value="custom" ${settings.mileage_rate_mode === "custom" ? "selected" : ""}>Custom flat rate</option>
              </select>
            </div>
            <div class="form-field">
              <label>Custom Mileage Rate ($/mi)</label>
              <input type="number" step="0.005" name="mileage_rate_custom" value="${esc(settings.mileage_rate_custom)}" />
            </div>
            <div class="form-field">
              <label>Spark Tax Set-Aside (%)</label>
              <input type="number" step="1" name="tax_savings_pct_spark" value="${esc(settings.tax_savings_pct_spark)}" />
            </div>
            <div class="form-field">
              <label>Annual IRA Limit ($)</label>
              <input type="number" step="100" name="ira_annual_limit" value="${esc(settings.ira_annual_limit)}" />
            </div>
            <div class="form-field">
              <label class="checkbox-row"><input type="checkbox" name="age_50_plus" ${settings.age_50_plus === "true" ? "checked" : ""} /> Age 50+ IRA catch-up limit (\$8,600)</label>
            </div>
            <div class="form-field">
              <label class="checkbox-row"><input type="checkbox" name="auto_fetch_stock_prices" ${settings.auto_fetch_stock_prices !== "false" ? "checked" : ""} /> Auto-fetch stock/crypto prices once/day</label>
            </div>
            <div class="form-field">
              <label class="checkbox-row"><input type="checkbox" name="auto_log_spark_tx" ${settings.auto_log_spark_tx !== "false" ? "checked" : ""} /> Default: auto-log Spark payouts to ledger</label>
            </div>
            <div class="form-field">
              <label>My Day / Today Spark Log Reminder</label>
              <select name="my_day_spark_schedule">
                <option value="sunday" ${(settings.my_day_spark_schedule || "sunday") === "sunday" ? "selected" : ""}>Weekly (Sundays)</option>
                <option value="friday" ${settings.my_day_spark_schedule === "friday" ? "selected" : ""}>Weekend (Fri–Sun)</option>
                <option value="daily" ${settings.my_day_spark_schedule === "daily" ? "selected" : ""}>Daily</option>
                <option value="off" ${settings.my_day_spark_schedule === "off" ? "selected" : ""}>Off</option>
              </select>
            </div>
            <div class="form-field">
              <label class="checkbox-row"><input type="checkbox" name="auto_log_paystub_tx" ${settings.auto_log_paystub_tx !== "false" ? "checked" : ""} /> Default: auto-log paystubs to ledger</label>
            </div>
            <div class="form-field">
              <label class="checkbox-row"><input type="checkbox" name="tax_season_flash_enabled" ${settings.tax_season_flash_enabled !== "false" ? "checked" : ""} /> Flash <strong>&ldquo; - Tax Season!&rdquo;</strong> on Taxes dropdown (Jan 1 – Apr 15)</label>
            </div>
            <div class="form-field">
              <label class="checkbox-row"><input type="checkbox" name="tax_season_force_show" ${settings.tax_season_force_show === "true" ? "checked" : ""} /> Always preview &ldquo; - Tax Season!&rdquo; flash (for testing)</label>
            </div>
            <div class="form-field full" style="align-items:flex-end">
              <button type="submit" class="btn btn-primary">Save Income &amp; Tax Settings</button>
            </div>
          </form>
        </div>
        `
          : tab === "storage"
          ? (() => {
            const ov = (state && state.lastData && state.lastData.storageOverview) || null;
            const br = (state && state.lastData && state.lastData.browserStorage) || null;
            const sy = (state && state.sync) || {};
            const cfg = sy.config || {};
            const me = sy.me || null;
            const signedIn = Boolean(cfg.has_token);
            const isAdmin = signedIn && ((me && me.role === "admin") || cfg.user_role === "admin");
            const revisions = sy.revisions || [];
            const syncBackups = sy.backups || [];
            const maxBackups = sy.maxBackups != null ? Number(sy.maxBackups) : 3;
            const devices = sy.devices || [];
            const admOv = sy.adminOverview || null;
            const admUsers = sy.adminUsers || [];
            const fmtB = (b) => {
              const n = Number(b || 0);
              if (n >= 1073741824) return `${(n / 1073741824).toFixed(2)} GB`;
              if (n >= 1048576) return `${(n / 1048576).toFixed(2)} MB`;
              if (n >= 1024) return `${(n / 1024).toFixed(1)} KB`;
              return `${n} B`;
            };
            const cats = (ov && ov.categories) || [];
            const totalCatBytes = cats.reduce((s, c) => s + Number(c.bytes || 0), 0);
            const sq = (ov && ov.sqlite) || {};
            const files = (ov && ov.files) || {};
            const tables = (ov && ov.tables) || [];
            const tblFilter = String((state && state.storageTableSearch) || "").trim().toLowerCase();
            const filteredTables = tblFilter ? tables.filter((t) => t.name.toLowerCase().includes(tblFilter)) : tables;
            const maxTblBytes = Math.max(1, ...tables.map((t) => Number(t.size_bytes || t.rows || 0)));
            const mailRam = (ov && ov.mail_ram) || {};
            const syncUsed = me ? Number(me.storage_bytes || 0) : 0;
            const syncQuota = me ? Math.max(1, Number(me.quota_bytes || 1)) : 1;
            const syncPct = me ? Math.min(100, Math.round((syncUsed / syncQuota) * 1000) / 10) : 0;
            const syncRevBytes = revisions.reduce((s, r) => s + Number(r.size_bytes || 0), 0);
            const syncBakBytes = syncBackups.reduce((s, r) => s + Number(r.size_bytes || 0), 0);
            const brLs = (br && br.localKeys) || [];
            const brLsBytes = (br && br.localBytes) || 0;
            const brSsBytes = (br && br.sessionBytes) || 0;
            const brCaches = (br && br.caches) || [];
            const brEstUsed = br && br.estimate && br.estimate.usage != null ? Number(br.estimate.usage) : null;
            const brEstQuota = br && br.estimate && br.estimate.quota != null ? Number(br.estimate.quota) : null;
            const totalBrowserBytes = brLsBytes + brSsBytes;
            return `
        <div class="card mb-16">
          <div class="card-header" style="flex-wrap:wrap;gap:10px">
            <div>
              <div class="card-title">💽 Local Storage &amp; Sync Data Manager</div>
              <div class="card-subtitle">Complete breakdown and management of everything taking up space locally (disk, SQLite, browser) and on your E2EE Sync server</div>
            </div>
            <div style="display:flex;gap:8px;flex-wrap:wrap">
              <button type="button" class="btn btn-primary btn-sm" id="btn-stor-refresh">↻ Refresh All</button>
              <button type="button" class="btn btn-ghost btn-sm" id="btn-stor-vacuum">🗜 Compact DB (VACUUM)</button>
            </div>
          </div>
          ${!ov
            ? `<div class="muted" style="padding:18px;text-align:center">Scanning local disk, SQLite tables, browser storage &amp; sync server…</div>`
            : `
            <div class="grid g-4 mb-16">
              <div class="kpi-card">
                <div class="kpi-label">Local Data Folder</div>
                <div class="kpi-value num">${fmtB(ov.total_data_bytes)}</div>
                <div class="kpi-meta">${fmtB(ov.total_with_sample_bytes)} incl. sample_data</div>
              </div>
              <div class="kpi-card">
                <div class="kpi-label">SQLite Database</div>
                <div class="kpi-value num">${fmtB((sq.db_bytes || 0) + (sq.wal_bytes || 0) + (sq.shm_bytes || 0))}</div>
                <div class="kpi-meta">${esc(sq.table_count || 0)} tables • ${esc(sq.total_rows || 0)} rows${sq.reclaimable_bytes ? ` • ${fmtB(sq.reclaimable_bytes)} free` : ""}</div>
              </div>
              <div class="kpi-card">
                <div class="kpi-label">Backups Saved</div>
                <div class="kpi-value num">${esc((files.backups && files.backups.length) || 0)} local${signedIn ? ` / ${esc(syncBackups.length)} cloud` : ""}</div>
                <div class="kpi-meta">${fmtB((files.backups || []).reduce((s, b) => s + Number(b.size_bytes || 0), 0))}${signedIn ? ` • Cloud max ${maxBackups}` : " • Local folder"}</div>
              </div>
              <div class="kpi-card">
                <div class="kpi-label">Browser &amp; Cloud Used</div>
                <div class="kpi-value num">${signedIn && me ? fmtB(syncUsed) : fmtB(totalBrowserBytes)}</div>
                <div class="kpi-meta">${signedIn && me ? `${syncPct}% of ${fmtB(syncQuota)} • rev ${esc(me.latest_rev || 0)} • ${fmtB(totalBrowserBytes)} browser` : `${brLs.length} localStorage • ${brCaches.length} SW cache(s)`}</div>
              </div>
            </div>

            <div class="card" style="background:var(--surface-2);margin-bottom:14px;padding:12px 14px">
              <div style="font-size:12px;font-weight:700;margin-bottom:6px">📍 Where Your Data Is Stored</div>
              <div class="grid g-2" style="gap:8px;font-size:11.5px">
                <div><strong>SQLite DB:</strong> <code>${esc(ov.db_path || "")}</code></div>
                <div><strong>Backups Folder:</strong> <code>${esc(ov.backup_dir || "")}</code> (${esc((files.backups && files.backups.length) || 0)} file(s))</div>
                <div><strong>Browser Cache / Prefs:</strong> <code>localStorage</code> (${brLs.length} keys, ${fmtB(brLsBytes)}) • ${brCaches.length} SW cache(s)</div>
                <div><strong>Sync Server:</strong> ${signedIn ? `<code>${esc(cfg.server_url || "Connected")}</code> (${esc(me && me.username || cfg.username || "")} • ${esc(me && me.role || "user")})` : "<em>Not signed in — data stays 100% local on this device</em>"}</div>
              </div>
            </div>

            <div style="margin-bottom:6px;display:flex;justify-content:space-between;font-size:12px">
              <strong>Local Storage Breakdown</strong>
              <span class="muted num">${fmtB(totalCatBytes)} total across app files</span>
            </div>
            <div class="storage-bar-track">
              ${cats.filter((c) => Number(c.bytes || 0) > 0).map((c) => {
                const pct = totalCatBytes > 0 ? Math.max(0.8, (Number(c.bytes) / totalCatBytes) * 100) : 0;
                return `<div class="storage-bar-seg" style="width:${pct.toFixed(2)}%;background:${esc(c.color)}" title="${esc(c.label)}: ${esc(fmtB(c.bytes))} (${pct.toFixed(1)}%)"></div>`;
              }).join("")}
            </div>
            <div class="storage-legend">
              ${cats.map((c) => `<span class="storage-legend-item"><span class="storage-dot" style="background:${esc(c.color)}"></span>${esc(c.label)}: <strong class="num">${fmtB(c.bytes)}</strong></span>`).join("")}
            </div>
            <div class="muted mt-12" style="font-size:11.5px">Data dir: <code>${esc(ov.data_dir || "")}</code> • Mail on disk: <strong class="pos">0 B</strong> (${esc(mailRam.ram_cache_entries || 0)} volatile RAM cache entries)</div>
          `}
        </div>

        ${ov ? `
        <div class="grid g-2 mb-16">
          <!-- Disk Files & Quick Actions -->
          <div class="card">
            <div class="card-header">
              <div>
                <div class="card-title">📁 Local Files &amp; Folders</div>
                <div class="card-subtitle">Manage database journal, logs, tokens, icons &amp; sample data</div>
              </div>
            </div>
            <div class="list-row">
              <div><div class="list-title">SQLite Database (<code>pulse_finance.db</code>)</div><div class="list-sub">WAL: ${fmtB(sq.wal_bytes)} • SHM: ${fmtB(sq.shm_bytes)} • Reclaimable: ${fmtB(sq.reclaimable_bytes)}</div></div>
              <div style="display:flex;gap:6px;align-items:center">
                <strong class="num">${fmtB(sq.db_bytes)}</strong>
                <button type="button" class="btn btn-ghost btn-sm" id="btn-stor-vacuum-2">Compact</button>
              </div>
            </div>
            <div class="list-row">
              <div><div class="list-title">Server Log (<code>pulse-finance.log</code>)</div><div class="list-sub">${files.log && files.log.modified ? `Modified ${esc(files.log.modified.replace("T", " "))}` : "Empty / absent"}</div></div>
              <div style="display:flex;gap:6px;align-items:center">
                <strong class="num">${fmtB(files.log && files.log.size_bytes)}</strong>
                <a class="btn btn-ghost btn-sm" href="/api/system/log">⇩</a>
                <button type="button" class="btn btn-ghost btn-sm" id="btn-stor-clear-log" ${files.log && files.log.size_bytes > 0 ? "" : "disabled"}>Clear</button>
              </div>
            </div>
            <div class="list-row">
              <div><div class="list-title">Lockdown Ledger Blob (<code>lockdown_ledger.enc</code>)</div><div class="list-sub">${files.lockdown && files.lockdown.exists ? "Encrypted snapshot present" : "Not created"}</div></div>
              <strong class="num">${fmtB(files.lockdown && files.lockdown.size_bytes)}</strong>
            </div>
            <div class="list-row">
              <div><div class="list-title">Sync Session Config (<code>sync_local.json</code>)</div><div class="list-sub">${files.sync_config && files.sync_config.exists ? "Device URL & token metadata (chmod 0600)" : "Not created"}</div></div>
              <strong class="num">${fmtB(files.sync_config && files.sync_config.size_bytes)}</strong>
            </div>
            <div class="list-row">
              <div><div class="list-title">Garmin Session Tokens (<code>garmin_tokens/</code>)</div><div class="list-sub">${(files.garmin_tokens || []).length} file(s)</div></div>
              <div style="display:flex;gap:6px;align-items:center">
                <strong class="num">${fmtB(files.garmin_tokens_bytes)}</strong>
                <button type="button" class="btn btn-ghost btn-sm" id="btn-stor-clear-garmin" ${(files.garmin_tokens || []).length ? "" : "disabled"}>Clear</button>
              </div>
            </div>
            <div class="list-row">
              <div><div class="list-title">Optional Sample Data (<code>sample_data/</code>)</div><div class="list-sub">${files.sample_data && files.sample_data.exists ? `${esc(files.sample_data.file_count || 0)} file(s) — used for fresh install` : "Removed"}</div></div>
              <div style="display:flex;gap:6px;align-items:center;flex-wrap:wrap;justify-content:flex-end">
                <strong class="num">${fmtB(files.sample_data && files.sample_data.size_bytes)}</strong>
                <button type="button" class="btn btn-ghost btn-sm" id="btn-stor-pull-sample">↻ Pull Repo</button>
                ${files.sample_data && files.sample_data.exists ? `<button type="button" class="btn btn-danger btn-sm" id="btn-stor-del-sample">Delete</button>` : ""}
              </div>
            </div>
            ${(files.other || []).map((o) => `
              <div class="list-row">
                <div><div class="list-title"><code>${esc(o.name)}</code></div><div class="list-sub">${o.is_dir ? `${esc(o.item_count || 0)} files inside` : `Modified ${esc((o.modified || "").replace("T", " "))}`}</div></div>
                <strong class="num">${fmtB(o.size_bytes)}</strong>
              </div>
            `).join("")}
          </div>

          <!-- Local Backups & Custom Icons -->
          <div class="card">
            <div class="card-header" style="flex-wrap:wrap;gap:8px">
              <div>
                <div class="card-title">💾 Local Backups (${(files.backups || []).length})</div>
                <div class="card-subtitle">${fmtB(files.backups_bytes)} in <code>${esc(ov.backup_dir || "")}</code></div>
              </div>
              <div style="display:flex;gap:6px;flex-wrap:wrap">
                <button type="button" class="btn btn-primary btn-sm" id="btn-stor-backup-now">+ Backup</button>
                <button type="button" class="btn btn-ghost btn-sm" id="btn-stor-prune-backups" ${(files.backups || []).length > 3 ? "" : "disabled"}>Keep 3</button>
                <button type="button" class="btn btn-danger btn-sm" id="btn-stor-del-all-backups" ${(files.backups || []).length ? "" : "disabled"}>Delete All</button>
              </div>
            </div>
            <div style="max-height:220px;overflow:auto">
              ${(files.backups || []).length
                ? (files.backups || []).map((b) => `
                  <div class="list-row" style="padding:7px 4px">
                    <div style="min-width:0;flex:1">
                      <div style="font-size:12px;font-weight:600;word-break:break-all">${esc(b.name)}</div>
                      <div class="muted" style="font-size:11px">${esc(b.reason || "manual")} • ${esc((b.modified || "").replace("T", " "))}</div>
                    </div>
                    <div style="display:flex;gap:6px;align-items:center;flex-shrink:0">
                      <span class="num" style="font-size:11.5px">${fmtB(b.size_bytes)}</span>
                      <a class="btn btn-ghost btn-sm" style="padding:2px 7px;font-size:11px" href="/api/backups/download/${encodeURIComponent(b.name)}">⇩</a>
                      <button type="button" class="btn btn-ghost btn-sm" style="padding:2px 7px;font-size:11px;color:var(--red)" data-stor-del-backup="${esc(b.name)}">🗑</button>
                    </div>
                  </div>`).join("")
                : `<div class="muted" style="font-size:12px;padding:12px 0">No local backup files stored yet.</div>`}
            </div>

            <hr style="border:none;border-top:1px solid var(--border-subtle);margin:14px 0" />
            <div class="card-header" style="margin-bottom:6px">
              <div class="card-title" style="font-size:13.5px">🖼️ Custom Icons (${(files.custom_icons || []).length})</div>
              <span class="num muted" style="font-size:12px">${fmtB(files.custom_icons_bytes)}</span>
            </div>
            <div style="max-height:130px;overflow:auto">
              ${(files.custom_icons || []).length
                ? (files.custom_icons || []).map((ic) => `
                  <div class="list-row" style="padding:5px 4px">
                    <span style="font-size:12px;word-break:break-all">${esc(ic.name)}</span>
                    <div style="display:flex;gap:6px;align-items:center">
                      <span class="num muted" style="font-size:11px">${fmtB(ic.size_bytes)}</span>
                      <button type="button" class="btn btn-ghost btn-sm" style="padding:2px 7px;font-size:11px;color:var(--red)" data-stor-del-icon="${esc(ic.name)}">Delete</button>
                    </div>
                  </div>`).join("")
                : `<div class="muted" style="font-size:12px">No custom uploaded icons.</div>`}
            </div>
          </div>
        </div>

        <!-- SQLite Table Sizes -->
        <div class="card mb-16">
          <div class="card-header" style="flex-wrap:wrap;gap:8px">
            <div>
              <div class="card-title">🗄 SQLite Table Usage (${tables.length} tables • ${esc(sq.total_rows || 0)} rows)</div>
              <div class="card-subtitle">${sq.has_dbstat ? "Exact page sizes measured via SQLite dbstat" : "Row counts (dbstat unavailable in this SQLite build)"}</div>
            </div>
            <input type="search" id="stor-table-search" value="${esc((state && state.storageTableSearch) || "")}" placeholder="Filter tables…" style="min-width:190px;max-width:240px" />
          </div>
          <div class="table-wrap" style="max-height:360px;overflow:auto">
            <table>
              <thead><tr><th>Table</th><th class="right">Rows</th><th class="right">Size</th><th>Share</th><th class="right">Action</th></tr></thead>
              <tbody>
                ${filteredTables.map((t) => {
                  const pct = Math.min(100, Math.round((Number(t.size_bytes || t.rows || 0) / maxTblBytes) * 100));
                  return `<tr>
                    <td><code>${esc(t.name)}</code>${!t.in_backup ? ` <span class="badge badge-neutral" style="font-size:9px">local-only</span>` : ""}</td>
                    <td class="right num">${esc(t.rows)}</td>
                    <td class="right num">${sq.has_dbstat ? fmtB(t.size_bytes) : "—"}</td>
                    <td style="white-space:nowrap"><span class="storage-mini-bar"><span class="storage-mini-fill" style="width:${pct}%"></span></span><span class="muted num" style="font-size:11px">${pct}%</span></td>
                    <td class="right">${t.clearable && t.rows > 0 ? `<button type="button" class="link-btn danger" data-stor-clear-table="${esc(t.name)}">Clear</button>` : `<span class="muted">—</span>`}</td>
                  </tr>`;
                }).join("")}
              </tbody>
            </table>
          </div>
        </div>
        ` : ""}

        <!-- Browser Local Storage & Caches -->
        <div class="card mb-16">
          <div class="card-header" style="flex-wrap:wrap;gap:8px">
            <div>
              <div class="card-title">🌐 Browser Storage &amp; Offline Cache</div>
              <div class="card-subtitle">Inspect and manage <code>localStorage</code>, <code>sessionStorage</code> &amp; Service Worker shell caches</div>
            </div>
            <div style="display:flex;gap:6px;flex-wrap:wrap">
              <button type="button" class="btn btn-ghost btn-sm" id="btn-stor-clear-ss" ${brSsBytes > 0 ? "" : "disabled"}>Clear sessionStorage (${fmtB(brSsBytes)})</button>
              <button type="button" class="btn btn-ghost btn-sm" id="btn-stor-clear-caches" ${brCaches.length ? "" : "disabled"}>Clear SW Caches (${brCaches.length})</button>
              <button type="button" class="btn btn-danger btn-sm" id="btn-stor-clear-ls" ${brLs.length ? "" : "disabled"}>Clear localStorage</button>
            </div>
          </div>
          ${brEstUsed != null && brEstQuota != null ? `
            <div class="list-row" style="margin-bottom:8px">
              <span class="secondary">Browser Origin Quota Estimate</span>
              <strong class="num">${fmtB(brEstUsed)} / ${fmtB(brEstQuota)}</strong>
            </div>
          ` : ""}
          ${brCaches.length ? `
            <div style="margin-bottom:12px">
              <div style="font-size:12px;font-weight:700;margin-bottom:4px">Service Worker Caches</div>
              ${brCaches.map((c) => `<div class="list-row" style="padding:5px 0"><code>${esc(c.name)}</code><span class="muted num">${esc(c.entries)} cached asset(s)</span></div>`).join("")}
            </div>
          ` : ""}
          <div class="table-wrap" style="max-height:240px;overflow:auto">
            <table>
              <thead><tr><th>localStorage Key</th><th>Preview</th><th class="right">Size</th><th class="right">Action</th></tr></thead>
              <tbody>
                ${brLs.length
                  ? brLs.map((k) => `<tr>
                      <td><code>${esc(k.key)}</code></td>
                      <td class="muted" style="font-size:11px;max-width:300px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${esc(k.preview)}</td>
                      <td class="right num">${fmtB(k.bytes)}</td>
                      <td class="right"><button type="button" class="link-btn danger" data-stor-del-ls="${esc(k.key)}">Delete</button></td>
                    </tr>`).join("")
                  : `<tr><td colspan="4" class="muted" style="text-align:center;padding:12px">localStorage is empty.</td></tr>`}
              </tbody>
            </table>
          </div>
        </div>

        <!-- What Is Stored on Sync (E2EE Cloud) -->
        <div class="card mb-16" style="border-left:4px solid var(--blue)">
          <div class="card-header" style="flex-wrap:wrap;gap:8px">
            <div>
              <div class="card-title">☁️ What Is Stored on Sync (E2EE Cloud)</div>
              <div class="card-subtitle">Live inspection of encrypted revisions, cloud backups, keystore &amp; devices stored on your sync server</div>
            </div>
            <div style="display:flex;gap:6px;flex-wrap:wrap">
              ${signedIn ? `<button type="button" class="btn btn-primary btn-sm" id="btn-stor-sync-refresh">↻ Refresh Sync</button>` : ""}
              <button type="button" class="btn btn-ghost btn-sm" data-settings-tab="sync">Open Sync Settings →</button>
            </div>
          </div>
          ${!signedIn
            ? `<div class="muted" style="font-size:12.5px;padding:10px 0">Not currently signed in to a Sync server — your data is <strong>100% local only</strong>. Connect anytime from <strong>Settings → Sync &amp; Cloud (E2EE)</strong>.</div>`
            : `
            <div style="margin-bottom:14px">
              <div style="display:flex;justify-content:space-between;font-size:12.5px;margin-bottom:5px;flex-wrap:wrap;gap:6px">
                <span><strong>${esc(cfg.username || (me && me.username) || "user")}</strong> on <code>${esc(cfg.server_url || "")}</code></span>
                <span class="num"><strong>${me ? fmtB(syncUsed) : "—"}</strong> / ${me ? fmtB(syncQuota) : "—"} (${syncPct}%)</span>
              </div>
              <div class="storage-quota-track">
                <div class="storage-quota-fill" style="width:${syncPct}%;background:${syncPct > 85 ? "var(--red)" : syncPct > 60 ? "var(--amber)" : "var(--blue)"}"></div>
              </div>
            </div>
            <div class="grid g-4 mb-16">
              <div class="kpi-card">
                <div class="kpi-label">Sync Revisions</div>
                <div class="kpi-value num">${revisions.length}</div>
                <div class="kpi-meta">${fmtB(syncRevBytes)} total ciphertext</div>
              </div>
              <div class="kpi-card">
                <div class="kpi-label">Cloud Backups</div>
                <div class="kpi-value num">${syncBackups.length} / ${esc(maxBackups)}</div>
                <div class="kpi-meta">${fmtB(syncBakBytes)} total ciphertext</div>
              </div>
              <div class="kpi-card">
                <div class="kpi-label">Active Devices</div>
                <div class="kpi-value num">${devices.filter((d) => d.is_active).length}</div>
                <div class="kpi-meta">${devices.length} total sessions</div>
              </div>
              <div class="kpi-card">
                <div class="kpi-label">E2EE Keystore</div>
                <div class="kpi-value num" style="font-size:17px">${sy.keystoreExists ? "Stored" : "None"}</div>
                <div class="kpi-meta">${sy.keystore ? `epoch ${esc(sy.keystore.key_epoch || 1)} • ${esc(sy.keystore.kdf_alg || "PBKDF2")}` : "No key envelope yet"}</div>
              </div>
            </div>

            <div style="font-weight:700;font-size:13px;margin-bottom:6px">Encrypted Sync Revisions (${revisions.length})</div>
            <div class="table-wrap mb-16" style="max-height:220px;overflow:auto">
              <table>
                <thead><tr><th>Rev</th><th>Device</th><th>Schema / Epoch</th><th class="right">Size</th><th>Created</th><th class="right">Download</th></tr></thead>
                <tbody>
                  ${revisions.length
                    ? revisions.map((r) => `<tr>
                        <td class="num"><strong>r${esc(r.rev)}</strong>${me && Number(r.rev) === Number(me.latest_rev) ? ` <span class="badge badge-green" style="font-size:9px">latest</span>` : ""}</td>
                        <td class="muted" style="font-size:11.5px"><code>${esc((r.device_id || "").slice(0, 12))}</code></td>
                        <td class="muted num">v${esc(r.schema_version || "?")} / e${esc(r.key_epoch || 1)}</td>
                        <td class="right num">${fmtB(r.size_bytes)}</td>
                        <td class="muted num" style="font-size:11.5px">${esc((r.created_at || "").replace("T", " ").slice(0, 19))}</td>
                        <td class="right"><button type="button" class="link-btn" data-stor-dl-rev="${esc(r.rev)}">⇩ Enc JSON</button></td>
                      </tr>`).join("")
                    : `<tr><td colspan="6" class="muted" style="text-align:center;padding:10px">No sync revisions uploaded yet.</td></tr>`}
                </tbody>
              </table>
            </div>

            <div style="font-weight:700;font-size:13px;margin-bottom:6px">Encrypted Cloud Backups (${syncBackups.length} / ${esc(maxBackups)})</div>
            <div class="table-wrap mb-16" style="max-height:220px;overflow:auto">
              <table>
                <thead><tr><th>ID</th><th>Label</th><th>SHA-256</th><th class="right">Size</th><th>Created</th><th class="right">Actions</th></tr></thead>
                <tbody>
                  ${syncBackups.length
                    ? syncBackups.map((b) => `<tr>
                        <td class="num">#${esc(b.id)}</td>
                        <td><strong>${esc(b.label || "Snapshot")}</strong></td>
                        <td><code style="font-size:10.5px">${esc((b.ciphertext_sha256 || "").slice(0, 12))}</code></td>
                        <td class="right num">${fmtB(b.size_bytes)}</td>
                        <td class="muted num" style="font-size:11.5px">${esc((b.created_at || "").replace("T", " ").slice(0, 19))}</td>
                        <td class="right" style="white-space:nowrap">
                          <button type="button" class="link-btn" data-stor-dl-syncbak="${esc(b.id)}">⇩ Enc</button>
                          <button type="button" class="link-btn danger" style="margin-left:8px" data-stor-del-syncbak="${esc(b.id)}">Delete</button>
                        </td>
                      </tr>`).join("")
                    : `<tr><td colspan="6" class="muted" style="text-align:center;padding:10px">No cloud backups stored yet.</td></tr>`}
                </tbody>
              </table>
            </div>

            <div style="font-weight:700;font-size:13px;margin-bottom:6px">Authorized Sync Devices (${devices.length})</div>
            <div class="table-wrap" style="max-height:220px;overflow:auto">
              <table>
                <thead><tr><th>Device</th><th>Status</th><th>Last Seen</th><th>Expires</th><th class="right">Action</th></tr></thead>
                <tbody>
                  ${devices.length
                    ? devices.map((d) => `<tr>
                        <td><strong>${esc(d.device_name || d.device_id || "Device")}</strong>${d.is_current ? ` <span class="badge badge-blue" style="font-size:9px">This device</span>` : ""}<div class="muted" style="font-size:10.5px"><code>${esc((d.device_id || "").slice(0, 16))}</code></div></td>
                        <td><span class="badge ${d.is_active ? "badge-green" : "badge-neutral"}">${d.is_active ? "Active" : "Revoked"}</span></td>
                        <td class="muted num" style="font-size:11.5px">${esc((d.last_seen_at || "").replace("T", " ").slice(0, 19))}</td>
                        <td class="muted num" style="font-size:11.5px">${esc((d.expires_at || "").replace("T", " ").slice(0, 10))}</td>
                        <td class="right">${d.is_active ? `<button type="button" class="link-btn danger" data-stor-revoke-dev="${esc(d.id)}">Revoke</button>` : `<span class="muted">—</span>`}</td>
                      </tr>`).join("")
                    : `<tr><td colspan="5" class="muted" style="text-align:center;padding:10px">No device sessions found.</td></tr>`}
                </tbody>
              </table>
            </div>

            ${isAdmin && admOv ? `
              <hr style="border:none;border-top:1px solid var(--border-subtle);margin:16px 0" />
              <div style="font-weight:700;font-size:13px;margin-bottom:6px">🛠 Admin: Whole Server Storage Breakdown</div>
              <div class="grid g-4 mb-12">
                <div class="kpi-card"><div class="kpi-label">Users</div><div class="kpi-value num">${esc(admOv.users_total || admUsers.length)}</div></div>
                <div class="kpi-card"><div class="kpi-label">Server Total Used</div><div class="kpi-value num">${fmtB(admOv.storage_total_bytes || admOv.total_storage_bytes || 0)}</div></div>
                <div class="kpi-card"><div class="kpi-label">Server DB Size</div><div class="kpi-value num">${fmtB((admOv.db_size_bytes || (admOv.db_size_kb ? admOv.db_size_kb * 1024 : 0)))}</div></div>
                <div class="kpi-card"><div class="kpi-label">Total Revisions</div><div class="kpi-value num">${esc(admOv.blobs_total || admOv.revisions_total || 0)}</div></div>
              </div>
              ${admUsers.length ? `
                <div class="table-wrap" style="max-height:200px;overflow:auto">
                  <table>
                    <thead><tr><th>User</th><th>Status</th><th>Role</th><th class="right">Used</th><th class="right">Quota</th></tr></thead>
                    <tbody>
                      ${admUsers.map((u) => `<tr>
                        <td><strong>${esc(u.username)}</strong></td>
                        <td><span class="badge ${u.status === "approved" || u.status === "active" ? "badge-green" : "badge-amber"}">${esc(u.status)}</span></td>
                        <td class="muted">${esc(u.role)}</td>
                        <td class="right num">${fmtB(u.storage_bytes || 0)}</td>
                        <td class="right num">${fmtB(u.quota_bytes || 0)}</td>
                      </tr>`).join("")}
                    </tbody>
                  </table>
                </div>
              ` : ""}
            ` : ""}
          `}
        </div>
        `;
          })()
          : tab === "rules"
          ? `
        <div class="card mb-16">
          <div class="card-header">
            <div>
              <div class="card-title">Data Management &amp; Quick Links</div>
              <div class="card-subtitle">Backups and updates now have their own dedicated tabs!</div>
            </div>
            <div style="display:flex;gap:8px;flex-wrap:wrap">
              <button type="button" class="btn btn-ghost btn-sm" data-settings-tab="backups">Open Backups Tab →</button>
              <button type="button" class="btn btn-ghost btn-sm" data-settings-tab="updates">Open Updates Tab →</button>
            </div>
          </div>
          <div style="display:flex;flex-wrap:wrap;gap:10px">
            <button class="btn btn-ghost btn-sm" id="btn-load-demo" ${diag.has_sample_data === false ? "disabled title=\"sample_data/ has been permanently deleted\"" : ""}>${diag.has_sample_data === false ? "Sample Data Removed" : "↻ Load Sample Data"}</button>
            <button class="btn btn-danger btn-sm" id="btn-wipe-data">✕ Clear All Data &amp; Start Fresh</button>
          </div>
        </div>

        <div class="card mb-16">
          <div class="card-header" style="flex-wrap:wrap;gap:10px">
            <div>
              <div class="card-title">Auto-Categorization Rules (for File Imports)</div>
              <div class="card-subtitle">When an imported transaction contains a keyword, the tracker auto-assigns the category &amp; tax flag</div>
            </div>
            <button type="button" class="btn btn-ghost btn-sm" id="btn-apply-all-rules">↻ Apply All Rules Retroactively</button>
          </div>
          <form id="rule-add-form" class="filter-bar">
            <input name="pattern" placeholder="Keyword (e.g. maverik, costco)" required />
            <select name="category">${categories.map((c) => `<option>${esc(c)}</option>`).join("")}</select>
            <select name="tx_type">
              <option value="">Auto type from +/-</option>
              <option value="expense">expense</option>
              <option value="income">income</option>
              <option value="payment">payment</option>
              <option value="investment">investment</option>
            </select>
            <label class="checkbox-row"><input type="checkbox" name="is_tax_deductible" /> Tax deductible</label>
            <button type="submit" class="btn btn-primary btn-sm">+ Add Rule</button>
          </form>
          <div class="table-wrap">
            <table>
              <thead><tr><th>Keyword</th><th>Category</th><th>Type Override</th><th>Tax Ded.</th><th></th></tr></thead>
              <tbody>
                ${rules
                  .map(
                    (r) => `<tr>
                      <td><code>${esc(r.pattern)}</code></td>
                      <td><span class="badge badge-neutral">${esc(r.category)}</span></td>
                      <td class="muted">${esc(r.tx_type || "auto")}</td>
                      <td>${r.is_tax_deductible ? '<span class="badge badge-amber">Yes</span>' : "—"}</td>
                      <td class="right"><button class="link-btn danger" data-del-rule="${r.id}">Del</button></td>
                    </tr>`
                  )
                  .join("")}
              </tbody>
            </table>
          </div>
        </div>

        <div class="card">
          <div class="card-header"><div class="card-title">Recent File Import Logs</div></div>
          ${
            importLogs && importLogs.length
              ? `<div class="table-wrap"><table>
                  <thead><tr><th>When</th><th>File</th><th>Format</th><th>Account</th><th class="right">Imported</th><th class="right">Skipped</th></tr></thead>
                  <tbody>
                    ${importLogs.map((l) => `<tr>
                      <td class="muted num">${esc((l.created_at || "").slice(0, 16))}</td>
                      <td><strong>${esc(l.filename)}</strong></td>
                      <td><span class="badge badge-blue">${esc(l.format)}</span></td>
                      <td class="secondary">${esc(l.account_name || "—")}</td>
                      <td class="right num pos">${l.imported_count}</td>
                      <td class="right num muted">${l.skipped_duplicates}</td>
                    </tr>`).join("")}
                  </tbody>
                </table></div>`
              : `<div class="muted" style="font-size:12.5px">No CSV/OFX/JSON imports run yet.</div>`
          }
        </div>
        `
          : tab === "advanced"
          ? `
        <!-- ADVANCED & SERVER TAB -->
        <div class="grid g-2">
          <div class="card">
            <div class="card-header">
              <div>
                <div class="card-title">Server Control &amp; Diagnostics</div>
                <div class="card-subtitle">Restart cleanly after edits or check local SQLite health</div>
              </div>
              <button class="btn btn-primary btn-sm" id="btn-restart-server">↻ Restart Server</button>
            </div>
            <div class="list-row"><span class="secondary">App / Schema Version</span><strong class="num">v${esc(diag.app_version || "2.6.5")} (schema v${esc(diag.schema_version || 20)})</strong></div>
            <div class="list-row"><span class="secondary">Listening Address</span><strong class="num">${esc(diag.host || "127.0.0.1")}:${esc(diag.port || 8742)}</strong></div>
            <div class="list-row"><span class="secondary">Python / Platform</span><strong class="num">${esc(diag.python_version || "")} • ${esc(diag.platform || "")}</strong></div>
            <div class="list-row"><span class="secondary">Database Size / Total Rows</span><strong class="num">${esc(diag.db_size_kb || 0)} KB • ${esc(diag.total_records || 0)} rows</strong></div>
            <div class="list-row"><span class="secondary">Database Path</span><code style="font-size:11px;word-break:break-all">${esc(diag.db_path || "")}</code></div>
            <div class="list-row">
              <span class="secondary">Sample Data Folder (<code>sample_data/</code>)</span>
              ${diag.has_sample_data !== false
                ? `<span class="badge badge-amber">Present (${esc(diag.sample_data_size_kb || 0)} KB)</span>`
                : `<span class="badge badge-green">Removed (clean install)</span>`}
            </div>
            <div style="display:flex;flex-wrap:wrap;gap:8px;margin-top:14px">
              <a class="btn btn-ghost btn-sm" href="/api/system/log">⇩ Download Log</a>
              <button type="button" class="btn btn-ghost btn-sm" id="btn-create-shortcut">📌 Create Desktop Shortcut</button>
              <button class="btn btn-ghost btn-sm" id="btn-reset-settings">↺ Reset Default Settings</button>
              ${diag.has_sample_data !== false
                ? `<button type="button" class="btn btn-ghost btn-sm" style="color:var(--red);border-color:rgba(255,80,0,0.4)" id="btn-delete-sample-data">🗑 Permanently Delete Sample Data</button>`
                : ""}
            </div>
          </div>

          <div class="card">
            <div class="card-header">
              <div>
                <div class="card-title">Updates &amp; Backups Moved</div>
                <div class="card-subtitle">Now organized in their own dedicated Settings tabs</div>
              </div>
            </div>
            <div style="display:flex;gap:8px;flex-wrap:wrap">
              <button type="button" class="btn btn-primary btn-sm" data-settings-tab="updates">🔄 Open Updates Tab →</button>
              <button type="button" class="btn btn-ghost btn-sm" data-settings-tab="backups">💾 Open Backups Tab →</button>
            </div>
            <div class="muted mt-12" style="font-size:12px">Use <strong>Updates</strong> for GitHub sync (<code>main</code> / <code>Beta</code>), commit rollbacks, and the Legacy ZIP Updater. Use <strong>Backups</strong> for manual exports, restores, and automatic scheduled backups.</div>
          </div>
        </div>

        <div class="card mt-16">
          <div class="card-header"><div class="card-title">Database Table Row Counts</div></div>
          <div class="grid g-4" style="gap:8px">
            ${Object.entries(tableCounts)
              .map(
                ([tbl, cnt]) => `<div style="background:var(--surface-2);border:1px solid var(--border-subtle);border-radius:9px;padding:8px 11px;display:flex;justify-content:space-between;font-size:12px">
                  <span class="muted">${esc(tbl)}</span>
                  <strong class="num">${cnt}</strong>
                </div>`
              )
              .join("")}
          </div>
        </div>

        <div class="card mt-16">
          <div class="card-header">
            <div class="card-title">All Preference Keys (Safe Key/Value Editor)</div>
            <span class="muted" style="font-size:11.5px">Only safe app settings — cannot modify tables or records</span>
          </div>
          <form id="advanced-settings-form" class="form-grid">
            ${Object.entries(settings)
              .filter(([k]) => k !== "is_demo_active")
              .sort(([a], [b]) => a.localeCompare(b))
              .map(
                ([k, v]) => `<div class="form-field">
                  <label><code>${esc(k)}</code></label>
                  <input name="${esc(k)}" value="${esc(v)}" />
                </div>`
              )
              .join("")}
            <div class="form-field full" style="align-items:flex-end">
              <button type="submit" class="btn btn-primary btn-sm">Apply Advanced Settings</button>
            </div>
          </form>
        </div>

        <div class="card mt-16">
          <div class="card-header"><div class="card-title">Recent Server Log (<code>data/pulse-finance.log</code>)</div></div>
          <pre style="background:var(--bg);border:1px solid var(--border);border-radius:10px;padding:12px;font-family:var(--mono);font-size:11.5px;max-height:220px;overflow:auto;white-space:pre-wrap;color:var(--text-secondary)">${esc(diag.log_tail || "No log output yet.")}</pre>
        </div>
        `
          : tab === "developer"
          ? (() => {
            const ns = (state && state.lastData && state.lastData.notifStatus) || {};
            const caps = ns.capabilities || {};
            const auto = ns.autostart || {};
            const ld = (state && state.lastData && state.lastData.lockdown) || {};
            const g = (state && state.lastData && state.lastData.gitStatus) || {};
            const sc = (state && state.lastData && state.lastData.selfCheck) || null;
            return `
        <div class="card mb-16" style="border-left:4px solid var(--blue)">
          <div class="card-header" style="flex-wrap:wrap;gap:10px">
            <div>
              <div class="card-title">🧪 Developer Mode &amp; Database Inspector</div>
              <div class="card-subtitle">Inspect all SQLite tables, run read-only SQL queries, check important files, test notifications, autostart &amp; live health</div>
            </div>
            <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap">
              <button type="button" class="btn btn-ghost btn-sm" id="btn-dev-settings-json">{} Settings JSON</button>
              <button type="button" class="btn btn-ghost btn-sm" id="btn-dev-relock">🔒 Re-Lock Warning</button>
              <span class="badge badge-blue">v${esc(diag.app_version || "2.6.5")} • Schema v${esc(diag.schema_version || 20)}</span>
            </div>
          </div>
          <div class="grid g-2">
            <div style="background:var(--surface-2);border:1px solid var(--border-subtle);border-radius:11px;padding:12px">
              <div style="font-weight:700;font-size:13px;margin-bottom:4px">🔔 Desktop Notifications Test</div>
              <div class="muted" style="font-size:11.5px;margin-bottom:10px">Backend: <code>${esc(caps.backend || "detecting…")}</code> • Status: <strong>${caps.supported ? "Ready" : "Unavailable"}</strong></div>
              <div style="display:flex;flex-wrap:wrap;gap:6px">
                <button type="button" class="btn btn-primary btn-sm" id="btn-dev-notif-test">🔔 Send Test Alert</button>
                <button type="button" class="btn btn-ghost btn-sm" id="btn-dev-notif-check">↻ Run Scan Now</button>
                <button type="button" class="btn btn-ghost btn-sm" id="btn-dev-notif-clear">🧹 Reset Dedup Keys</button>
              </div>
            </div>
            <div style="background:var(--surface-2);border:1px solid var(--border-subtle);border-radius:11px;padding:12px">
              <div style="font-weight:700;font-size:13px;margin-bottom:4px">🚀 Background Autostart Test</div>
              <div class="muted" style="font-size:11.5px;margin-bottom:10px">Platform: <code>${esc(auto.platform || diag.platform || "")}</code> • State: <strong>${auto.enabled ? "Enabled" : "Disabled"}</strong></div>
              <div style="display:flex;flex-wrap:wrap;gap:6px">
                <button type="button" class="btn ${auto.enabled ? "btn-danger" : "btn-primary"} btn-sm" id="btn-dev-autostart" data-next-autostart="${auto.enabled ? "false" : "true"}">${auto.enabled ? "Disable Autostart" : "Enable Autostart"}</button>
                <button type="button" class="btn btn-ghost btn-sm" data-settings-tab="notifications">Open Notifications →</button>
              </div>
            </div>
            <div style="background:var(--surface-2);border:1px solid var(--border-subtle);border-radius:11px;padding:12px">
              <div style="font-weight:700;font-size:13px;margin-bottom:4px">✨ UI Indicator Previews</div>
              <div class="muted" style="font-size:11.5px;margin-bottom:10px">Test the Tax Season flash on the sidebar or reset today's Daily Check-In blink mute</div>
              <div style="display:flex;flex-wrap:wrap;gap:6px">
                <button type="button" class="btn btn-ghost btn-sm" id="btn-dev-tax-flash" data-next-val="${settings.tax_season_force_show === "true" ? "false" : "true"}">${settings.tax_season_force_show === "true" ? "🛑 Stop Tax Season Preview" : "⚡ Preview Tax Season Flash"}</button>
                <button type="button" class="btn btn-ghost btn-sm" id="btn-dev-reset-blink">🟠 Reset Check-In Blink</button>
              </div>
            </div>
            <div style="background:var(--surface-2);border:1px solid var(--border-subtle);border-radius:11px;padding:12px">
              <div style="font-weight:700;font-size:13px;margin-bottom:4px">💾 Quick Utilities</div>
              <div class="muted" style="font-size:11.5px;margin-bottom:10px">Snapshot DB, copy diagnostics JSON, reload UI, or shut down the app completely</div>
              <div style="display:flex;flex-wrap:wrap;gap:6px">
                <button type="button" class="btn btn-ghost btn-sm" id="btn-dev-backup-now">💾 Backup Now</button>
                <button type="button" class="btn btn-ghost btn-sm" id="btn-dev-copy-diag">📋 Copy Diagnostics</button>
                <button type="button" class="btn btn-ghost btn-sm" id="btn-dev-hard-reload">↻ Hard Reload UI</button>
              </div>
            </div>
            <div style="background:var(--surface-2);border:1px solid var(--border-subtle);border-radius:11px;padding:12px;grid-column:1 / -1">
              <div style="font-weight:700;font-size:13px;margin-bottom:4px">🧩 Smart Forms &amp; Sync Overwrite Protection</div>
              <div class="muted" style="font-size:11.5px;margin-bottom:10px">By default, Account &amp; Transaction modals hide irrelevant fields (e.g. installments only show on Pay in 4) and manual edits to synced balances/transactions are protected from being overwritten on re-sync. Toggle below to override either safeguard.</div>
              <div style="display:flex;flex-wrap:wrap;gap:8px">
                <button type="button" class="btn ${settings.dev_show_all_form_fields === "true" ? "btn-primary" : "btn-ghost"} btn-sm" id="btn-dev-all-fields" data-next-val="${settings.dev_show_all_form_fields === "true" ? "false" : "true"}">${settings.dev_show_all_form_fields === "true" ? "🧩 Show All Form Fields: ON" : "🧩 Show All Form Fields: OFF (Smart)"}</button>
                <button type="button" class="btn ${settings.dev_sync_allow_overwrite_manual === "true" ? "btn-danger" : "btn-ghost"} btn-sm" id="btn-dev-sync-overwrite" data-next-val="${settings.dev_sync_allow_overwrite_manual === "true" ? "false" : "true"}">${settings.dev_sync_allow_overwrite_manual === "true" ? "⚠ Sync Overwrite Manual Edits: ON" : "🔒 Protect Manual Edits From Sync: ON"}</button>
              </div>
            </div>
            <div style="background:var(--surface-2);border:1px solid var(--border-subtle);border-radius:11px;padding:12px;grid-column:1 / -1">
              <div style="font-weight:700;font-size:13px;margin-bottom:4px">★ Credit Monitoring Sync Helper (Dev Beta)</div>
              <div class="muted" style="font-size:11.5px;margin-bottom:10px">Equifax, Experian, and TransUnion do not provide free personal APIs (FCRA + business vetting required; Plaid's free Trial excludes Consumer Report). Enable this free local helper to paste credit alert emails/SMS, bulk-import CSV score lines, and set a monthly reminder.</div>
              <div style="display:flex;flex-wrap:wrap;gap:8px">
                <button type="button" class="btn ${settings.dev_credit_sync_helper_enabled === "true" ? "btn-primary" : "btn-ghost"} btn-sm" id="btn-dev-credit-helper" data-next-val="${settings.dev_credit_sync_helper_enabled === "true" ? "false" : "true"}">${settings.dev_credit_sync_helper_enabled === "true" ? "★ Credit Helper: ON" : "★ Credit Helper: OFF"}</button>
                ${settings.dev_credit_sync_helper_enabled === "true" ? `<button type="button" class="btn btn-ghost btn-sm" id="btn-dev-credit-open">⚡ Open Alert Parser &amp; Importer →</button>` : ""}
              </div>
            </div>
            <div style="background:var(--surface-2);border:1px solid var(--border-subtle);border-radius:11px;padding:12px;grid-column:1 / -1">
              <div style="font-weight:700;font-size:13px;margin-bottom:4px">∞ Everything Archive Tab &amp; 10-Min Auto-Update</div>
              <div class="muted" style="font-size:11.5px;margin-bottom:10px">The scrollable <strong>Everything</strong> archive tab is hidden from the main sidebar by default to keep navigation clean. Toggle it on here when needed, or control the 10-minute background update checker.</div>
              <div style="display:flex;flex-wrap:wrap;gap:8px">
                <button type="button" class="btn ${settings.dev_everything_tab_enabled === "true" ? "btn-primary" : "btn-ghost"} btn-sm" id="btn-dev-everything-tab" data-next-val="${settings.dev_everything_tab_enabled === "true" ? "false" : "true"}">${settings.dev_everything_tab_enabled === "true" ? "∞ Everything Tab: ON" : "∞ Everything Tab: OFF"}</button>
                ${settings.dev_everything_tab_enabled === "true" ? `<button type="button" class="btn btn-ghost btn-sm" data-goto-view="everything">∞ Open Everything →</button>` : ""}
                <button type="button" class="btn ${settings.auto_update_check_10m !== "false" ? "btn-primary" : "btn-ghost"} btn-sm" id="btn-dev-auto-upd-10m" data-next-val="${settings.auto_update_check_10m !== "false" ? "false" : "true"}">${settings.auto_update_check_10m !== "false" ? "🔄 10m Auto-Check: ON" : "🔄 10m Auto-Check: OFF"}</button>
              </div>
            </div>
            ${settings.feature_hub_viewer_enabled !== "false" ? `<div style="background:rgba(59,130,246,0.08);border:1px solid rgba(59,130,246,0.38);border-radius:11px;padding:12px;grid-column:1 / -1;display:flex;flex-direction:column;gap:8px">` : `<div class="hidden" style="display:none">`}
              <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px">
                <div>
                  <div style="font-weight:700;font-size:13px;color:#93c5fd">🌐 Personal Hub &amp; Maps Viewer</div>
                  <div class="muted" style="font-size:11.5px">Open <strong>hub.pizzahouse.games</strong>, <strong>map.pizzahouse.games</strong> (Minecraft world map), or any custom site right in a sandboxed LifeLedger window.</div>
                </div>
                <div style="display:flex;gap:8px;flex-wrap:wrap">
                  <button type="button" class="btn btn-primary btn-sm" id="btn-dev-open-hub">🌐 Open Hub</button>
                </div>
              </div>
              <div style="display:flex;gap:6px;flex-wrap:wrap" id="dev-hub-links">
                ${(() => {
                  let links = [];
                  try { links = JSON.parse(settings.personal_hub_links_json || "[]"); } catch { links = []; }
                  if (!Array.isArray(links) || !links.length) {
                    links = [
                      { label: "PizzaHouse Hub", url: "https://hub.pizzahouse.games", icon: "🌐" },
                      { label: "MC World Map", url: "https://map.pizzahouse.games", icon: "🗺️" },
                    ];
                  }
                  return links.map((l, idx) => `
                    <span style="display:inline-flex;align-items:center;gap:2px;background:var(--surface-2);border:1px solid var(--border);border-radius:999px;padding:2px 4px 2px 2px">
                      <button type="button" class="btn btn-ghost btn-xs" style="border:none" data-hub-open="${esc(l.url)}">${esc(l.icon || "🔗")} ${esc(l.label || l.url)}</button>
                      <button type="button" class="btn btn-ghost btn-xs" style="border:none;padding:0 5px;opacity:0.65" data-hub-del="${idx}" title="Remove">×</button>
                    </span>
                  `).join("");
                })()}
              </div>
              <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap">
                <input type="text" id="dev-hub-add-icon" placeholder="🗺️" style="width:48px;text-align:center" />
                <input type="text" id="dev-hub-add-label" placeholder="Label (e.g. Live Map)" style="width:160px" />
                <input type="url" id="dev-hub-add-url" placeholder="https://map.pizzahouse.games" style="flex:1;min-width:200px" />
                <button type="button" class="btn btn-ghost btn-sm" id="btn-dev-add-hub-link">+ Add Link</button>
              </div>
              <div style="display:flex;gap:10px;align-items:center;flex-wrap:wrap;border-top:1px solid rgba(59,130,246,0.2);padding-top:8px">
                <input type="url" id="dev-hub-url" value="${esc(settings.personal_hub_url || "https://hub.pizzahouse.games")}" placeholder="https://hub.pizzahouse.games" style="flex:1;min-width:220px" />
                <button type="button" class="btn btn-ghost btn-sm" id="btn-dev-save-hub">Save Default URL</button>
                <label style="display:flex;align-items:center;gap:6px;font-size:12px;cursor:pointer"><input type="checkbox" id="chk-dev-hub-sidebar" ${settings.personal_hub_sidebar === "true" ? "checked" : ""} /> Show link in sidebar</label>
              </div>
            </div>
            <div style="background:rgba(167,139,250,0.09);border:1px solid rgba(167,139,250,0.38);border-radius:11px;padding:12px;grid-column:1 / -1;display:flex;flex-direction:column;gap:10px">
              <div>
                <div style="font-weight:700;font-size:13px;color:#c4b5fd">🧪 Hidden &amp; Joke Tabs (Always Disabled by Default)</div>
                <div class="muted" style="font-size:11.5px">Toggle optional Dev-only tabs. <strong>Anger Management</strong> is genuinely useful &amp; links across Wellness, Notes, Reminders &amp; Check-In once enabled. <strong>Hunter Tracker</strong> is a pure joke tab that stays strictly inside Developer Mode.</div>
              </div>
              <div class="grid g-2" style="gap:10px">
                <div style="background:var(--surface-2);border:1px solid var(--border-subtle);border-radius:10px;padding:10px;display:flex;flex-direction:column;gap:8px">
                  <label class="checkbox-row" style="font-size:12.5px;font-weight:700"><input type="checkbox" id="chk-dev-anger-enabled" ${settings.anger_mgmt_enabled === "true" ? "checked" : ""} /> 🧘 Enable Anger Management Tab</label>
                  <div class="muted" style="font-size:11px">Adds breathing timers, trigger log, reframe toolkit &amp; trends to the sidebar (always OFF unless toggled here).</div>
                  ${settings.anger_mgmt_enabled === "true" ? `<button type="button" class="btn btn-primary btn-sm" data-nav="anger" style="align-self:flex-start">🧘 Open Anger Management →</button>` : `<span class="badge badge-neutral" style="align-self:flex-start">Disabled</span>`}
                </div>
                <div style="background:var(--surface-2);border:1px solid var(--border-subtle);border-radius:10px;padding:10px;display:flex;flex-direction:column;gap:8px">
                  <label class="checkbox-row" style="font-size:12.5px;font-weight:700"><input type="checkbox" id="chk-dev-hunter-enabled" ${settings.hunter_tracker_enabled === "true" ? "checked" : ""} /> 🕵️ Enable Hunter Tracker (Joke — Dev Only)</label>
                  <div class="muted" style="font-size:11px">Pure friend-lore joke tracker ("5 mins away" ETA predictor, excuse generator &amp; sighting log). Never shown in main sidebar.</div>
                  ${settings.hunter_tracker_enabled === "true" ? `<button type="button" class="btn btn-ghost btn-sm" data-nav="hunter" style="align-self:flex-start;border-color:rgba(245,158,11,0.5);color:var(--amber)">🕵️ Open Hunter Tab →</button>` : `<span class="badge badge-neutral" style="align-self:flex-start">Disabled</span>`}
                </div>
              </div>
            </div>
            <div style="background:rgba(245,158,11,0.08);border:1px solid rgba(245,158,11,0.4);border-radius:11px;padding:12px;grid-column:1 / -1;display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px">
              <div>
                <div style="font-weight:700;font-size:13px;color:var(--amber)">♻️ Reset to Fresh Install (Pull Sample Data from Repo)</div>
                <div class="muted" style="font-size:11.5px">Wipes all current data, resets settings to defaults, pulls <code>sample_data/seed.py</code> from <code>github.com/dylabp/Finance_Manager</code> (with local/git fallback), and reloads starter sample data. Optionally creates a safety backup first. Status: <strong>${diag.has_sample_data !== false ? `sample_data/ present (${esc(diag.sample_data_size_kb || 0)} KB)` : "sample_data/ removed (will pull from repo)"}</strong></div>
              </div>
              <div style="display:flex;gap:8px;flex-wrap:wrap">
                <button type="button" class="btn btn-ghost btn-sm" id="btn-dev-pull-sample">↻ Pull Sample Data Only</button>
                <button type="button" class="btn btn-danger btn-sm" id="btn-dev-fresh-install">♻️ Reset to Fresh Install</button>
              </div>
            </div>
            <div style="background:rgba(59,130,246,0.08);border:1px solid rgba(59,130,246,0.35);border-radius:11px;padding:12px;grid-column:1 / -1">
              <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px">
                <div>
                  <div style="font-weight:700;font-size:13px;color:var(--blue, #60a5fa)">🎭 On-Demand Sample Data Packs (GitHub)</div>
                  <div class="muted" style="font-size:11.5px"><strong>Not auto-downloaded.</strong> Fetch niche sample setups (Student, Disc Golf, Runner, Gig Driver, Household, Minimal) directly from GitHub to preview how each layout looks. Auto-backs up before loading.</div>
                </div>
                <button type="button" class="btn btn-primary btn-sm" id="btn-dev-load-packs">⬇ Load Packs from GitHub</button>
              </div>
              <div id="dev-sample-packs-host" style="margin-top:10px;display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:8px"></div>
            </div>
            <div style="background:rgba(239,68,68,0.08);border:1px solid rgba(239,68,68,0.4);border-radius:11px;padding:12px;grid-column:1 / -1;display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px">
              <div>
                <div style="font-weight:700;font-size:13px;color:#f87171">⏻ Full App Shutdown</div>
                <div class="muted" style="font-size:11.5px">Stops the LifeLedger window, local Python backend, and background process cleanly. Does <strong>not</strong> stop your separate <code>Life_Ledger_Server</code> or delete any data.</div>
              </div>
              <button type="button" class="btn btn-danger btn-sm" id="btn-dev-shutdown">⏻ Shut Down LifeLedger Completely</button>
            </div>
          </div>
        </div>

        <div class="card mb-16">
          <div class="card-header" style="flex-wrap:wrap;gap:8px">
            <div>
              <div class="card-title">🩺 Live Backend Self-Check</div>
              <div class="card-subtitle">Runs read-only checks on SQLite integrity, core engines, notifications, autostart, Lockdown &amp; Git updater</div>
            </div>
            <button type="button" class="btn btn-primary btn-sm" id="btn-dev-self-check">▶ Run Self-Check</button>
          </div>
          ${sc
            ? `<div style="margin-bottom:10px"><span class="badge ${sc.ok ? "badge-green" : "badge-amber"}">${sc.passed}/${sc.total} Checks Passed</span></div>
               <div class="table-wrap"><table><thead><tr><th>Check</th><th>Status</th><th>Details</th><th class="right">Time</th></tr></thead><tbody>
                 ${(sc.checks || []).map((c) => `<tr>
                   <td><strong>${esc(c.name)}</strong></td>
                   <td><span class="badge ${c.ok ? "badge-green" : "badge-red"}">${c.ok ? "PASS" : "FAIL"}</span></td>
                   <td class="muted" style="font-size:12px">${esc(c.detail)}</td>
                   <td class="right num muted" style="font-size:11.5px">${esc(c.ms)} ms</td>
                 </tr>`).join("")}
               </tbody></table></div>`
            : `<div class="empty-state">Click <strong>▶ Run Self-Check</strong> to verify all subsystems live.</div>`}
        </div>

        <div class="card mt-16">
          <div class="card-header" style="flex-wrap:wrap;gap:8px">
            <div>
              <div class="card-title">🗄 Live SQLite Database Inspector</div>
              <div class="card-subtitle">Browse every table, column schema &amp; row — strictly read-only inspection</div>
            </div>
            <button type="button" class="btn btn-ghost btn-sm" id="btn-dev-db-refresh">↻ Refresh Tables</button>
          </div>
          <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin-bottom:10px">
            <select id="dev-db-table-select" style="min-width:220px;flex:1;max-width:340px">
              ${((state && state.lastData && state.lastData.devDbTables) || []).map((t) => `<option value="${esc(t.name)}" ${(state.devDbTable || "accounts") === t.name ? "selected" : ""}>${esc(t.name)} (${t.rows} rows, ${t.cols} cols)</option>`).join("") || `<option value="">Click Refresh Tables…</option>`}
            </select>
            <button type="button" class="btn btn-primary btn-sm" id="btn-dev-db-browse">Browse Rows</button>
            <button type="button" class="btn btn-ghost btn-sm" id="btn-dev-db-schema">View Schema</button>
          </div>
          <div id="dev-db-output"><div class="muted" style="font-size:12px">Select a table and click <strong>Browse Rows</strong> or <strong>View Schema</strong>.</div></div>
        </div>

        <div class="card mt-16">
          <div class="card-header" style="flex-wrap:wrap;gap:8px">
            <div>
              <div class="card-title">⌨️ Read-Only SQL Query Runner</div>
              <div class="card-subtitle">Strictly read-only SQLite URI connection (<code>SELECT</code>, <code>PRAGMA</code>, <code>WITH</code>, <code>EXPLAIN</code> only — max 200 rows)</div>
            </div>
          </div>
          <div style="display:flex;gap:6px;flex-wrap:wrap;margin-bottom:8px">
            <button type="button" class="btn btn-ghost btn-sm" data-dev-sql-preset="SELECT date, description, category, amount FROM transactions ORDER BY date DESC LIMIT 20">Recent Tx</button>
            <button type="button" class="btn btn-ghost btn-sm" data-dev-sql-preset="SELECT key, value FROM settings ORDER BY key ASC">All Settings</button>
            <button type="button" class="btn btn-ghost btn-sm" data-dev-sql-preset="SELECT name, type, balance FROM accounts ORDER BY balance DESC">Accounts</button>
            <button type="button" class="btn btn-ghost btn-sm" data-dev-sql-preset="SELECT * FROM work_time_off ORDER BY start_date DESC LIMIT 20">Time Off</button>
            <button type="button" class="btn btn-ghost btn-sm" data-dev-sql-preset="PRAGMA integrity_check">Integrity Check</button>
          </div>
          <textarea id="dev-sql-input" rows="3" placeholder="SELECT * FROM accounts LIMIT 10" style="width:100%;font-family:var(--mono);font-size:12px;margin-bottom:8px">SELECT key, value FROM settings ORDER BY key ASC LIMIT 25</textarea>
          <div style="display:flex;justify-content:flex-end;margin-bottom:10px">
            <button type="button" class="btn btn-primary btn-sm" id="btn-dev-sql-run">▶ Run Read-Only Query</button>
          </div>
          <div id="dev-sql-output"></div>
        </div>

        <div class="card mt-16">
          <div class="card-header" style="flex-wrap:wrap;gap:8px">
            <div class="card-title">📁 Important Files &amp; Folders Inspector</div>
            <button type="button" class="btn btn-ghost btn-sm" id="btn-dev-files-refresh">↻ Refresh</button>
          </div>
          <div id="dev-files-output">
            ${((state && state.lastData && state.lastData.devFiles) || []).length
              ? `<div class="table-wrap"><table><thead><tr><th>Item</th><th>Status</th><th>Path</th><th class="right">Items</th><th class="right">Size</th><th>Modified</th></tr></thead><tbody>
                  ${state.lastData.devFiles.map((f) => `<tr>
                    <td><strong>${esc(f.label)}</strong></td>
                    <td><span class="badge ${f.exists ? "badge-green" : "badge-neutral"}">${f.exists ? "Present" : "Absent"}</span></td>
                    <td><code style="font-size:10.5px;word-break:break-all">${esc(f.path)}</code></td>
                    <td class="right num">${f.exists ? esc(f.items) : "—"}</td>
                    <td class="right num">${f.exists ? `${esc(f.size_kb)} KB` : "—"}</td>
                    <td class="muted num" style="font-size:11px;white-space:nowrap">${esc(f.modified || "—")}</td>
                  </tr>`).join("")}
                </tbody></table></div>`
              : `<div class="muted" style="font-size:12px">Click <strong>↻ Refresh</strong> to inspect DB, WAL, logs, lockdown blob, backups, icons &amp; sample data.</div>`}
          </div>
        </div>

        <div class="card mt-16">
          <div class="card-header">
            <div class="card-title">📜 Recent Server Log Tail</div>
            <a class="btn btn-ghost btn-sm" href="/api/system/log">⇩ Download Full Log</a>
          </div>
          <pre style="background:var(--bg);border:1px solid var(--border);border-radius:10px;padding:12px;font-family:var(--mono);font-size:11px;max-height:220px;overflow:auto;white-space:pre-wrap;color:var(--text-secondary)">${esc(diag.log_tail || "No log output yet.")}</pre>
        </div>

        <div class="card mt-16">
          <div class="card-header"><div class="card-title">Environment Snapshot</div></div>
          <div class="list-row"><span class="secondary">Git Branch / Dirty</span><code>${esc(g.branch || "n/a")} • dirty=${esc(String(Boolean(g.dirty)))}</code></div>
          <div class="list-row"><span class="secondary">Lockdown Ledger</span><code>active=${esc(String(Boolean(ld.active)))}</code></div>
          <div class="list-row"><span class="secondary">Sample Data Folder</span><code>${diag.has_sample_data !== false ? `present (${esc(diag.sample_data_size_kb || 0)} KB)` : "deleted"}</code></div>
          <div class="list-row"><span class="secondary">Autostart Entry</span><code style="font-size:11px;word-break:break-all">${esc(auto.path || "—")}</code></div>
          <div class="list-row"><span class="secondary">Database Path / Size</span><code style="font-size:11px;word-break:break-all">${esc(diag.db_path || "")} (${esc(diag.db_size_kb || 0)} KB • ${esc(diag.total_records || 0)} rows)</code></div>
        </div>
        `;
          })()
          : tab === "about"
          ? (typeof window !== "undefined" && window.LifeLedgerAboutCatalog
              ? window.LifeLedgerAboutCatalog.renderAboutHtml({
                  variant: "desktop",
                  appVersion: diag.app_version || "6.14.0",
                  serverVersion: "4.14.0",
                  schemaVersion: String(diag.schema_version || 27),
                  tableCount: String(diag.table_count || 73),
                  search: (state && state.aboutSearch) || "",
                  getWizardDone: (id) => settings[`setup_done_${id}`] === "1" || settings[`setup_done_${id}`] === "true",
                })
              : `<div class="card"><div class="muted">About catalog module missing — reload the app.</div></div>`)
          : ""
      }
        </div>
      </div>
    `;
  }

  /* =====================================================
   * 10. NOTES (Folders, Account Tags & Simple Editor)
   * ===================================================== */
  function renderNotes(data, accounts, state) {
    const folders = data.folders || [];
    const notes = data.notes || [];
    const selFolder = state.notesFolder || "";
    const selAcc = state.notesAccount || "";
    const activeId = state.activeNoteId;
    const activeNote = notes.find((n) => String(n.id) === String(activeId)) || notes[0] || null;

    return `
      <div class="grid" style="grid-template-columns:220px minmax(260px, 340px) minmax(0, 1fr);align-items:start">
        <!-- Folders Column -->
        <div class="card" style="padding:14px">
          <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px">
            <strong style="font-size:13px">Folders</strong>
            <button class="link-btn" data-action="add-note-folder">+ New</button>
          </div>
          <button class="nav-item ${!selFolder ? "active" : ""}" data-note-folder="" style="padding:7px 9px">
            <span>All Notes</span>
            <span class="badge badge-neutral" style="margin-left:auto">${data.total_count}</span>
          </button>
          <button class="nav-item ${selFolder === "unfiled" ? "active" : ""}" data-note-folder="unfiled" style="padding:7px 9px">
            <span>Unfiled</span>
            <span class="badge badge-neutral" style="margin-left:auto">${data.unfiled_count}</span>
          </button>
          <div style="margin:6px 0;border-top:1px solid var(--border-subtle)"></div>
          ${folders
            .map(
              (f) => `<div style="display:flex;align-items:center;gap:4px">
                <button class="nav-item ${String(selFolder) === String(f.id) ? "active" : ""}" data-note-folder="${f.id}" style="padding:7px 9px;flex:1">
                  <span style="width:8px;height:8px;border-radius:50%;background:${esc(f.color || "#3b82f6")};flex-shrink:0"></span>
                  <span style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${esc(f.name)}</span>
                  <span class="badge badge-neutral" style="margin-left:auto">${f.count}</span>
                </button>
                <button class="link-btn danger" data-del-note-folder="${f.id}" title="Delete folder" style="padding:0 4px">×</button>
              </div>`
            )
            .join("")}

          <div style="margin-top:14px;padding-top:12px;border-top:1px solid var(--border-subtle)">
            <label style="font-size:11px;font-weight:600;color:var(--text-muted);display:block;margin-bottom:5px">Filter by Account</label>
            <select id="notes-account-filter" style="width:100%">
              <option value="">All accounts</option>
              ${accounts.map((a) => `<option value="${a.id}" ${String(selAcc) === String(a.id) ? "selected" : ""}>${esc(a.name)}</option>`).join("")}
            </select>
          </div>
        </div>

        <!-- Notes List Column -->
        <div class="card" style="padding:14px">
          <div style="display:flex;gap:8px;margin-bottom:10px">
            <input type="text" id="notes-search" placeholder="Search notes..." value="${esc(state.notesSearch || "")}" style="flex:1;min-width:0" />
            <button class="btn btn-primary btn-sm" data-action="add-note">+ Note</button>
          </div>
          ${
            notes.length
              ? notes
                  .map((n) => {
                    const isAct = activeNote && n.id === activeNote.id;
                    const snippet = (n.content || "").replace(/\s+/g, " ").trim().slice(0, 75);
                    return `<div data-select-note="${n.id}" style="padding:10px 11px;border-radius:10px;margin-bottom:6px;cursor:pointer;border:1px solid ${isAct ? "var(--green)" : "var(--border-subtle)"};background:${isAct ? "var(--surface-2)" : "transparent"}">
                      <div style="display:flex;justify-content:space-between;align-items:center;gap:6px">
                        <strong style="font-size:13.5px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${n.is_pinned ? "📌 " : ""}${esc(n.title)}</strong>
                      </div>
                      ${snippet ? `<div class="muted" style="font-size:11.5px;margin-top:3px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${esc(snippet)}</div>` : ""}
                      <div style="display:flex;gap:5px;flex-wrap:wrap;margin-top:6px">
                        ${n.folder_name ? `<span class="badge badge-neutral" style="font-size:10px">${esc(n.folder_name)}</span>` : ""}
                        ${n.account_name ? `<span class="badge badge-blue" style="font-size:10px">＠ ${esc(n.account_name)}</span>` : ""}
                      </div>
                    </div>`;
                  })
                  .join("")
              : `<div class="empty-state" style="padding:26px 10px"><p>No notes found.</p><button class="btn btn-primary btn-sm" data-action="add-note">+ Create Note</button></div>`
          }
        </div>

        <!-- Note Editor Column -->
        <div class="card">
          ${
            activeNote
              ? `<form id="note-editor-form">
                  <input type="hidden" name="id" value="${activeNote.id}" />
                  <div style="display:flex;gap:10px;align-items:center;margin-bottom:12px">
                    <input name="title" value="${esc(activeNote.title)}" style="flex:1;font-size:17px;font-weight:700;padding:8px 12px" placeholder="Note title" required />
                    <label class="checkbox-row" style="white-space:nowrap"><input type="checkbox" name="is_pinned" ${activeNote.is_pinned ? "checked" : ""} /> Pin</label>
                  </div>
                  <div class="grid g-3 mb-12">
                    <div class="form-field">
                      <label>Folder</label>
                      <select name="folder_id">
                        <option value="">Unfiled</option>
                        ${folders.map((f) => `<option value="${f.id}" ${String(activeNote.folder_id) === String(f.id) ? "selected" : ""}>${esc(f.name)}</option>`).join("")}
                      </select>
                    </div>
                    <div class="form-field">
                      <label>Tag Account (optional)</label>
                      <select name="linked_account_id">
                        <option value="">— None —</option>
                        ${accounts.map((a) => `<option value="${a.id}" ${String(activeNote.linked_account_id) === String(a.id) ? "selected" : ""}>${esc(a.name)}</option>`).join("")}
                      </select>
                    </div>
                    <div class="form-field">
                      <label>Tags (comma-separated)</label>
                      <input name="tags" value="${esc(activeNote.tags || "")}" placeholder="taxes, spark, reminder" />
                    </div>
                  </div>
                  <div class="form-field">
                    <textarea name="content" rows="13" style="width:100%;resize:vertical;line-height:1.55;font-size:13.5px;padding:12px" placeholder="Write anything... checklists, reminders, passwords-free notes, account call logs...">${esc(activeNote.content || "")}</textarea>
                  </div>
                  <div style="display:flex;justify-content:space-between;align-items:center;margin-top:14px;padding-top:12px;border-top:1px solid var(--border-subtle)">
                    <span class="muted" style="font-size:11.5px">Updated ${esc((activeNote.updated_at || "").slice(0, 16))}</span>
                    <div style="display:flex;gap:8px">
                      <button type="button" class="btn btn-danger btn-sm" data-del-note="${activeNote.id}">Delete</button>
                      <button type="submit" class="btn btn-primary btn-sm">Save Note</button>
                    </div>
                  </div>
                </form>`
              : `<div class="empty-state" style="padding:60px 20px"><p>Select a note or create a new one.</p><button class="btn btn-primary" data-action="add-note">+ New Note</button></div>`
          }
        </div>
      </div>
    `;
  }

  /* =====================================================
   * 11. VEHICLES / CAR OVERVIEW (AutoZone-style Garage)
   * ===================================================== */
  function renderVehicles(data, state) {
    const vehicles = data.vehicles || [];
    const s = data.summary;
    const selId = state.selectedVehicleId;
    const activeV = vehicles.find((v) => String(v.id) === String(selId)) || vehicles[0] || null;
    const vTab = state.vehicleTab || "maintenance";

    const statusBadge = (st) => {
      if (st === "overdue") return `<span class="badge badge-red">Overdue</span>`;
      if (st === "due_soon") return `<span class="badge badge-amber">Due Soon</span>`;
      return `<span class="badge badge-green">OK</span>`;
    };

    const recSearch = (state.vehicleRecSearch || "").toLowerCase();
    const recCat = state.vehicleRecCat || "";
    const filteredRecords = activeV
      ? (activeV.records || []).filter((r) => {
          if (recCat && r.category !== recCat) return false;
          if (recSearch) {
            const hay = `${r.title} ${r.shop_or_store} ${r.part_numbers} ${r.warranty_info} ${r.notes}`.toLowerCase();
            if (!hay.includes(recSearch)) return false;
          }
          return true;
        })
      : [];

    return `
      <div class="grid g-4 mb-16">
        <div class="kpi-card">
          <div class="kpi-label">Garage Vehicles</div>
          <div class="kpi-value num">${s.vehicle_count}</div>
          <div class="kpi-meta">${activeV ? `Active: ${esc(activeV.name)}` : "Add your first car"}</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">Overdue Maintenance</div>
          <div class="kpi-value ${s.overdue_count > 0 ? "neg" : "pos"} num">${s.overdue_count}</div>
          <div class="kpi-meta">${s.due_soon_count} due soon</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">${activeV ? `${esc(activeV.name)} Odometer` : "Odometer"}</div>
          <div class="kpi-value num">${activeV ? Number(activeV.odometer).toLocaleString("en-US") : "0"} <span style="font-size:13px;color:var(--text-muted)">mi</span></div>
          <div class="kpi-meta">${activeV ? `<button class="link-btn" data-update-odo="${activeV.id}">Update odometer →</button>` : "—"}</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">Total Logged Spend</div>
          <div class="kpi-value num">${money(activeV ? activeV.total_spent : s.total_spent)}</div>
          <div class="kpi-meta">${activeV && activeV.cost_per_mile > 0 ? `${money(activeV.cost_per_mile)}/mi tracked` : "All records & parts"}</div>
        </div>
      </div>

      <!-- Vehicle Selector Cards -->
      <div class="card mb-16">
        <div class="card-header">
          <div>
            <div class="card-title">Your Garage (${vehicles.length})</div>
            <div class="card-subtitle">Track multiple vehicles, repeating maintenance &amp; AutoZone-style service records</div>
          </div>
          <button class="btn btn-primary btn-sm" data-action="add-vehicle">+ Add Vehicle</button>
        </div>
        <div class="grid g-3">
          ${
            vehicles.length
              ? vehicles
                  .map((v) => {
                    const isSel = activeV && v.id === activeV.id;
                    return `<div class="card" style="padding:14px;background:var(--surface-2);border-color:${isSel ? "var(--green)" : "var(--border)"};cursor:pointer" data-select-vehicle="${v.id}">
                      <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:8px">
                        <div>
                          <div style="font-weight:700;font-size:15px">🚗 ${esc(v.name)}</div>
                          <div class="list-sub">${esc([v.year, v.make, v.model, v.trim].filter(Boolean).join(" ") || "Vehicle")}</div>
                        </div>
                        <div style="white-space:nowrap;display:flex;align-items:center;gap:6px">
                          <button type="button" class="icon-pick-btn" data-pick-icon="vehicles:${v.id}" data-cur-icon="${esc(v.icon || "")}" title="Change vehicle icon">${formatIcon(v.icon, "🚗")}</button>
                          <button class="link-btn" data-edit-vehicle="${v.id}">Edit</button>
                          <span class="muted"> · </span>
                          <button class="link-btn danger" data-del-vehicle="${v.id}">Del</button>
                        </div>
                      </div>
                      <div style="display:flex;justify-content:space-between;align-items:center;margin-top:10px;padding-top:8px;border-top:1px solid var(--border);font-size:12px">
                        <span class="num"><strong>${Number(v.odometer).toLocaleString("en-US")}</strong> mi</span>
                        <div style="display:flex;gap:5px">
                          ${v.overdue_count > 0 ? `<span class="badge badge-red">${v.overdue_count} overdue</span>` : ""}
                          ${v.due_soon_count > 0 ? `<span class="badge badge-amber">${v.due_soon_count} soon</span>` : ""}
                          ${v.overdue_count === 0 && v.due_soon_count === 0 ? `<span class="badge badge-green">All OK</span>` : ""}
                        </div>
                      </div>
                    </div>`;
                  })
                  .join("")
              : `<div class="muted" style="grid-column:1/-1;padding:12px 0">No vehicles added yet. Click <strong>+ Add Vehicle</strong> to start tracking maintenance &amp; records!</div>`
          }
        </div>
      </div>

      ${
        activeV
          ? `
        <!-- Specs & Sub-tabs -->
        <div class="card mb-16">
          <div class="card-header" style="flex-wrap:wrap">
            <div class="subtabs">
              <button class="subtab-btn ${vTab === "maintenance" ? "active" : ""}" data-veh-tab="maintenance">Overview &amp; Maintenance (${activeV.maintenance.length})</button>
              <button class="subtab-btn ${vTab === "records" ? "active" : ""}" data-veh-tab="records">Service Records (${activeV.records.length})</button>
            </div>
            <div style="display:flex;gap:8px;flex-wrap:wrap">
              <button class="btn btn-ghost btn-sm" data-update-odo="${activeV.id}">↻ Update Odometer</button>
              <button class="btn btn-ghost btn-sm" data-add-maint="${activeV.id}">+ Maintenance Item</button>
              <button class="btn btn-primary btn-sm" data-add-vrec="${activeV.id}">+ Add Record / Part</button>
            </div>
          </div>

          ${
            vTab === "maintenance"
              ? `
            <!-- Vehicle Spec Grid -->
            <div class="grid g-4 mb-16" style="background:var(--surface-2);border:1px solid var(--border);border-radius:12px;padding:14px;font-size:12.5px">
              <div><div class="muted">Year / Make / Model</div><strong>${esc([activeV.year, activeV.make, activeV.model, activeV.trim].filter(Boolean).join(" ") || "—")}</strong></div>
              <div><div class="muted">VIN</div><strong class="num" style="font-size:11.5px">${esc(activeV.vin || "—")}</strong></div>
              <div><div class="muted">License Plate / Color</div><strong>${esc(activeV.license_plate || "—")} ${activeV.color ? `• ${esc(activeV.color)}` : ""}</strong></div>
              <div><div class="muted">Fuel Type</div><strong>${esc(activeV.fuel_type || "—")}</strong></div>
              <div><div class="muted">Oil Spec</div><strong>${esc(activeV.oil_spec || "—")}</strong></div>
              <div><div class="muted">Tire Size</div><strong>${esc(activeV.tire_size || "—")}</strong></div>
              <div><div class="muted">Reg. / Inspection Due</div><strong>${esc(activeV.registration_due || "—")}${activeV.inspection_due && activeV.inspection_due !== activeV.registration_due ? ` / ${esc(activeV.inspection_due)}` : ""}</strong></div>
              <div>
                <div class="muted">Linked Car Loan</div>
                ${activeV.linked_loan_name ? `<strong class="neg num">${esc(activeV.linked_loan_name)} (${money(activeV.linked_loan_balance)})</strong> <button class="link-btn" data-make-payment="${activeV.linked_loan_id}">Pay</button>` : `<span class="muted">None</span>`}
              </div>
            </div>

            <!-- Repeating Maintenance Checklist -->
            <div class="card-title mb-12">Repeating Maintenance Schedule</div>
            <div class="grid g-2">
              ${
                activeV.maintenance.length
                  ? activeV.maintenance
                      .map((m) => {
                        const intTxt = [m.interval_miles ? `every ${Number(m.interval_miles).toLocaleString()} mi` : "", m.interval_months ? `every ${m.interval_months} mo` : ""].filter(Boolean).join(" or ");
                        const leftTxt = [
                          m.miles_left !== null ? (m.miles_left <= 0 ? `${Math.abs(m.miles_left).toLocaleString()} mi overdue` : `${m.miles_left.toLocaleString()} mi left (at ${m.next_due_miles.toLocaleString()})`) : "",
                          m.days_left !== null ? (m.days_left <= 0 ? `${Math.abs(m.days_left)}d overdue` : `${m.days_left}d left (${m.next_due_date})`) : "",
                        ].filter(Boolean).join(" • ");
                        return `<div class="card" style="padding:14px;background:var(--surface-2);border-color:${m.status === "overdue" ? "var(--red)" : m.status === "due_soon" ? "var(--amber)" : "var(--border)"}">
                          <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:8px">
                            <div>
                              <div style="display:flex;align-items:center;gap:7px">
                                <strong style="font-size:14px">${esc(m.name)}</strong>
                                ${statusBadge(m.status)}
                              </div>
                              <div class="list-sub">${esc(m.category)} • ${intTxt || "manual"}</div>
                            </div>
                            <div style="display:flex;gap:8px;align-items:center;white-space:nowrap">
                              <button class="btn btn-primary btn-sm" style="padding:3px 10px;font-size:11.5px" data-complete-maint="${m.id}">✓ Check Off</button>
                              <button class="link-btn danger" data-del-maint="${m.id}">×</button>
                            </div>
                          </div>
                          <div class="progress-track mt-12">
                            <div class="progress-fill ${m.status === "overdue" ? "danger" : m.status === "due_soon" ? "warn" : ""}" style="width:${m.progress_pct}%"></div>
                          </div>
                          <div style="display:flex;justify-content:space-between;font-size:11.5px;margin-top:6px;gap:8px;flex-wrap:wrap">
                            <span class="${m.status === "overdue" ? "neg" : m.status === "due_soon" ? "" : "muted"}">${leftTxt || "No due calculation"}</span>
                            <span class="muted">Last: ${esc(m.last_done_date || "—")}${m.last_done_miles !== null ? ` @ ${Number(m.last_done_miles).toLocaleString()} mi` : ""}</span>
                          </div>
                          ${m.notes ? `<div class="list-sub mt-12" style="margin-top:6px">${esc(m.notes)}</div>` : ""}
                        </div>`;
                      })
                      .join("")
                  : `<div class="muted" style="grid-column:1/-1;padding:18px 0">No repeating maintenance items yet. Add Oil Change, Tire Rotation, Filters, etc.!</div>`
              }
            </div>

            <!-- Odometer History -->
            <div class="mt-20" style="padding-top:14px;border-top:1px solid var(--border-subtle)">
              <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px">
                <strong style="font-size:13px">Recent Odometer Log</strong>
                <button class="link-btn" data-update-odo="${activeV.id}">+ Log Reading</button>
              </div>
              ${
                activeV.odometer_logs.length
                  ? `<div style="display:flex;flex-wrap:wrap;gap:8px">
                      ${activeV.odometer_logs.slice(0, 8).map((o) => `<div style="background:var(--surface-2);border:1px solid var(--border);border-radius:9px;padding:6px 10px;font-size:12px">
                        <strong class="num">${Number(o.odometer).toLocaleString()} mi</strong>
                        <span class="muted"> • ${esc(o.date)}</span>
                        ${o.notes ? `<span class="secondary"> (${esc(o.notes)})</span>` : ""}
                      </div>`).join("")}
                    </div>`
                  : `<div class="muted" style="font-size:12px">No odometer history yet.</div>`
              }
            </div>
            `
              : `
            <!-- AutoZone-style Service & Parts Records -->
            <div class="filter-bar">
              <input type="text" id="vrec-search" placeholder="Search title, part #, shop, warranty..." value="${esc(state.vehicleRecSearch || "")}" style="flex:1;min-width:200px" />
              <select id="vrec-cat">
                <option value="">All categories</option>
                ${["oil_change", "repair", "part_purchase", "tires", "brakes", "battery", "fluids", "filters", "body_paint", "recall", "registration", "insurance", "inspection", "wash_detail", "other"].map((c) => `<option value="${c}" ${recCat === c ? "selected" : ""}>${c.replace(/_/g, " ")}</option>`).join("")}
              </select>
            </div>
            <div class="table-wrap">
              <table>
                <thead><tr><th>Date</th><th>Record / Part</th><th>Category</th><th>Shop / Store</th><th>Part # / Warranty</th><th class="right">Miles</th><th class="right">Cost</th><th></th></tr></thead>
                <tbody>
                  ${
                    filteredRecords.length
                      ? filteredRecords
                          .map(
                            (r) => `<tr>
                              <td class="muted num">${esc(r.date)}</td>
                              <td><strong>${esc(r.title)}</strong>${r.notes ? `<div class="list-sub">${esc(r.notes)}</div>` : ""}</td>
                              <td><span class="badge badge-neutral">${esc(r.category.replace(/_/g, " "))}</span></td>
                              <td class="secondary">${esc(r.shop_or_store || "—")}</td>
                              <td style="font-size:11.5px">
                                ${r.part_numbers ? `<div><code>${esc(r.part_numbers)}</code></div>` : ""}
                                ${r.warranty_info ? `<span class="badge badge-blue">${esc(r.warranty_info)}</span>` : ""}
                                ${!r.part_numbers && !r.warranty_info ? "—" : ""}
                              </td>
                              <td class="right num muted">${r.odometer ? Number(r.odometer).toLocaleString() : "—"}</td>
                              <td class="right num"><strong>${money(r.cost)}</strong></td>
                              <td class="right"><button class="link-btn danger" data-del-vrec="${r.id}">×</button></td>
                            </tr>`
                          )
                          .join("")
                      : `<tr><td colspan="8" class="empty-state">No service records match. Add parts, repairs, oil changes, warranties, registrations — anything!</td></tr>`
                  }
                </tbody>
              </table>
            </div>
            `
          }
        </div>
        `
          : ""
      }
    `;
  }

  /* =====================================================
   * 12. SCHEDULE & UPKEEP (Recurring Tasks + Appointments)
   * ===================================================== */
  function renderSchedule(data, state) {
    const s = data.summary;
    const upkeep = data.upkeep || [];
    const upcoming = data.upcoming_appointments || [];
    const past = data.past_appointments || [];
    const tab = state.scheduleTab || "upkeep";

    const upBadge = (st) => {
      if (st === "overdue") return `<span class="badge badge-red">Overdue</span>`;
      if (st === "due_soon") return `<span class="badge badge-amber">Due Soon</span>`;
      return `<span class="badge badge-green">On Track</span>`;
    };

    const daysLabel = (d) => {
      if (d === 0) return `<span class="badge badge-red">Today</span>`;
      if (d === 1) return `<span class="badge badge-amber">Tomorrow</span>`;
      if (d < 0) return `<span class="badge badge-neutral">${Math.abs(d)}d ago</span>`;
      return `<span class="badge badge-blue">In ${d}d</span>`;
    };

    return `
      <div class="grid g-4 mb-16">
        <div class="kpi-card">
          <div class="kpi-label">Overdue Upkeep</div>
          <div class="kpi-value ${s.overdue_upkeep > 0 ? "neg" : "pos"} num">${s.overdue_upkeep}</div>
          <div class="kpi-meta">${s.due_soon_upkeep} due soon</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">Recurring Items</div>
          <div class="kpi-value num">${s.upkeep_count}</div>
          <div class="kpi-meta">Deep cleaning, renewals, health &amp; more</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">Upcoming Appointments</div>
          <div class="kpi-value num">${s.upcoming_appointments}</div>
          <div class="kpi-meta">${s.appointments_next_7d} in the next 7 days</div>
        </div>
        <div class="kpi-card" style="justify-content:center;gap:6px">
          <button class="btn btn-primary btn-sm" data-action="add-upkeep">+ Recurring Upkeep</button>
          <button class="btn btn-ghost btn-sm" data-action="add-appointment">+ Appointment</button>
        </div>
      </div>

      <div class="card">
        <div class="card-header" style="flex-wrap:wrap">
          <div class="subtabs">
            <button class="subtab-btn ${tab === "upkeep" ? "active" : ""}" data-sched-tab="upkeep">Recurring Upkeep (${upkeep.length})</button>
            <button class="subtab-btn ${tab === "appointments" ? "active" : ""}" data-sched-tab="appointments">Appointments (${upcoming.length})</button>
          </div>
          <button class="btn btn-primary btn-sm" data-action="${tab === "upkeep" ? "add-upkeep" : "add-appointment"}">
            ${tab === "upkeep" ? "+ Add Upkeep Item" : "+ Add Appointment"}
          </button>
        </div>

        ${
          tab === "upkeep"
            ? `
          <div class="grid g-2">
            ${
              upkeep.length
                ? upkeep
                    .map(
                      (u) => `<div class="card" style="padding:14px;background:var(--surface-2);border-color:${u.status === "overdue" ? "var(--red)" : u.status === "due_soon" ? "var(--amber)" : "var(--border)"}">
                        <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:8px">
                          <div>
                            <div style="display:flex;align-items:center;gap:7px;flex-wrap:wrap">
                              <strong style="font-size:14px">${esc(u.title)}</strong>
                              ${upBadge(u.status)}
                            </div>
                            <div class="list-sub">${esc(u.category)} • ${esc(u.interval_label)}${u.est_cost > 0 ? ` • ~${money(u.est_cost)}` : ""}</div>
                          </div>
                          <div style="display:flex;gap:8px;align-items:center;white-space:nowrap">
                            <button class="btn btn-primary btn-sm" style="padding:3px 10px;font-size:11.5px" data-complete-upkeep="${u.id}">✓ Done</button>
                            <button class="link-btn danger" data-del-upkeep="${u.id}">×</button>
                          </div>
                        </div>
                        <div class="progress-track mt-12">
                          <div class="progress-fill ${u.status === "overdue" ? "danger" : u.status === "due_soon" ? "warn" : ""}" style="width:${u.progress_pct}%"></div>
                        </div>
                        <div style="display:flex;justify-content:space-between;font-size:11.5px;margin-top:6px;flex-wrap:wrap;gap:6px">
                          <span class="${u.days_left < 0 ? "neg" : u.status === "due_soon" ? "" : "muted"}">
                            ${u.days_left < 0 ? `${Math.abs(u.days_left)}d overdue` : u.days_left === 0 ? "Due today" : `Due in ${u.days_left}d (${esc(u.next_due_date)})`}
                          </span>
                          <span class="muted">Last done: ${esc(u.last_done_date || "—")}</span>
                        </div>
                        ${u.notes ? `<div class="list-sub mt-12" style="margin-top:6px">${esc(u.notes)}</div>` : ""}
                      </div>`
                    )
                    .join("")
                : `<div class="empty-state" style="grid-column:1/-1"><p>No recurring upkeep items yet — add deep cleaning, license renewals, filter swaps, etc.!</p><button class="btn btn-primary btn-sm" data-action="add-upkeep">+ Add Upkeep Item</button></div>`
            }
          </div>
          `
            : `
          <div class="card-title mb-12">Upcoming Appointments</div>
          <div class="table-wrap">
            <table>
              <thead><tr><th>Date</th><th>When</th><th>Appointment</th><th>Category</th><th>Location / Contact</th><th class="right">Actions</th></tr></thead>
              <tbody>
                ${
                  upcoming.length
                    ? upcoming
                        .map(
                          (ap) => `<tr>
                            <td class="num"><strong>${esc(ap.date)}</strong>${ap.time ? `<div class="list-sub">${esc(ap.time)}</div>` : ""}</td>
                            <td>${daysLabel(ap.days_until)}</td>
                            <td><strong>${esc(ap.title)}</strong>${ap.notes ? `<div class="list-sub">${esc(ap.notes)}</div>` : ""}</td>
                            <td><span class="badge badge-neutral">${esc(ap.category)}</span></td>
                            <td class="secondary" style="font-size:12px">${esc(ap.location || "—")}${ap.contact_info ? `<div class="list-sub">${esc(ap.contact_info)}</div>` : ""}</td>
                            <td class="right" style="white-space:nowrap">
                              <button class="link-btn" data-appt-status="${ap.id}" data-status="completed">Done</button>
                              <span class="muted"> · </span>
                              <button class="link-btn danger" data-del-appt="${ap.id}">Del</button>
                            </td>
                          </tr>`
                        )
                        .join("")
                    : `<tr><td colspan="6" class="empty-state">No upcoming appointments scheduled.</td></tr>`
                }
              </tbody>
            </table>
          </div>

          ${
            past.length
              ? `<div class="mt-20" style="padding-top:14px;border-top:1px solid var(--border-subtle)">
                  <div class="card-title mb-12 muted">Past / Completed (${past.length})</div>
                  <div class="table-wrap">
                    <table>
                      <tbody>
                        ${past
                          .map(
                            (ap) => `<tr>
                              <td class="muted num" style="width:120px">${esc(ap.date)}</td>
                              <td class="secondary">${esc(ap.title)}</td>
                              <td><span class="badge badge-neutral">${esc(ap.status)}</span></td>
                              <td class="muted">${esc(ap.location || "")}</td>
                              <td class="right"><button class="link-btn danger" data-del-appt="${ap.id}">Del</button></td>
                            </tr>`
                          )
                          .join("")}
                      </tbody>
                    </table>
                  </div>
                </div>`
              : ""
          }
          `
        }
      </div>
    `;
  }

  /* =====================================================
   * 13. ASSIGNMENTS (Sortable, Per-Class Progress & Check-Off)
   * ===================================================== */
  function renderAssignments(data, state) {
    const s = data.summary;
    const rows = data.assignments || [];
    const classes = data.class_stats || [];
    const f = state.assignFilters;
    const grouped = state.assignGroupByClass;

    const prioBadge = (p) => {
      if (p === "high") return `<span class="badge badge-red">High</span>`;
      if (p === "low") return `<span class="badge badge-neutral">Low</span>`;
      return `<span class="badge badge-amber">Medium</span>`;
    };

    const dueLabel = (r) => {
      if (!r.due_date) return `<span class="muted">No date</span>`;
      if (r.status === "completed") return `<span class="muted num">${esc(r.due_date)}</span>`;
      if (r.days_left < 0) return `<strong class="neg num">${esc(r.due_date)}</strong><div class="list-sub neg">${Math.abs(r.days_left)}d overdue</div>`;
      if (r.days_left === 0) return `<strong class="neg num">Today</strong>${r.due_time ? `<div class="list-sub">${esc(r.due_time)}</div>` : ""}`;
      if (r.days_left === 1) return `<strong style="color:var(--amber)" class="num">Tomorrow</strong>${r.due_time ? `<div class="list-sub">${esc(r.due_time)}</div>` : ""}`;
      return `<span class="num">${esc(r.due_date)}</span><div class="list-sub">In ${r.days_left}d${r.due_time ? ` • ${esc(r.due_time)}` : ""}</div>`;
    };

    const rowHTML = (r) => {
      const done = r.status === "completed";
      return `<tr style="${done ? "opacity:0.55" : ""}">
        <td style="width:36px"><input type="checkbox" ${done ? "checked" : ""} data-toggle-assign="${r.id}" style="width:17px;height:17px;accent-color:var(--green);cursor:pointer" /></td>
        <td>
          <strong style="${done ? "text-decoration:line-through" : ""}">${esc(r.title)}</strong>
          ${r.notes ? `<div class="list-sub">${esc(r.notes)}</div>` : ""}
        </td>
        <td><span class="badge badge-blue">${esc(r.course_code)}</span></td>
        <td><span class="badge badge-neutral">${esc(r.assignment_type)}</span></td>
        <td>${prioBadge(r.priority)}</td>
        <td>${dueLabel(r)}</td>
        <td class="right num muted">${r.weight_pct ? `${r.weight_pct}%` : "—"}${r.est_minutes ? `<div class="list-sub">${r.est_minutes}m</div>` : ""}</td>
        <td class="right" style="white-space:nowrap">
          <button type="button" class="icon-pick-btn" data-pick-icon="assignments:${r.id}" data-cur-icon="${esc(r.icon || "")}" title="Change icon" style="margin-right:4px">${formatIcon(r.icon, "📝")}</button>
          <button class="link-btn" data-edit-assign="${r.id}">Edit</button>
          <span class="muted"> · </span>
          <button class="link-btn danger" data-del-assign="${r.id}">Del</button>
        </td>
      </tr>`;
    };

    let bodyHTML = "";
    if (!rows.length) {
      bodyHTML = `<div class="empty-state"><p>No matching assignments!</p><button class="btn btn-primary btn-sm" data-action="add-assignment">+ Add Assignment</button></div>`;
    } else if (grouped) {
      const byC = {};
      rows.forEach((r) => {
        if (!byC[r.course_code]) byC[r.course_code] = { code: r.course_code, name: r.course_name, items: [] };
        byC[r.course_code].items.push(r);
      });
      bodyHTML = Object.values(byC)
        .sort((a, b) => a.code.localeCompare(b.code))
        .map((grp) => {
          const st = classes.find((c) => c.code === grp.code) || { done: 0, total: grp.items.length, pct: 0 };
          return `<div style="margin-bottom:20px">
            <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px">
              <div><strong style="font-size:14.5px">${esc(grp.code)}</strong> <span class="muted">— ${esc(grp.name)}</span></div>
              <span class="badge badge-green">${st.done}/${st.total} done (${st.pct}%)</span>
            </div>
            <div class="progress-track mb-12" style="height:6px"><div class="progress-fill" style="width:${st.pct}%"></div></div>
            <div class="table-wrap"><table><tbody>${grp.items.map(rowHTML).join("")}</tbody></table></div>
          </div>`;
        })
        .join("");
    } else {
      bodyHTML = `<div class="table-wrap"><table>
        <thead><tr><th></th><th>Assignment</th><th>Class</th><th>Type</th><th>Priority</th><th>Due</th><th class="right">Weight</th><th class="right">Actions</th></tr></thead>
        <tbody>${rows.map(rowHTML).join("")}</tbody>
      </table></div>`;
    }

    return `
      <div class="grid g-4 mb-16">
        <div class="kpi-card">
          <div class="kpi-label">Overdue / Today</div>
          <div class="kpi-value ${s.overdue > 0 ? "neg" : s.due_today > 0 ? "" : "pos"} num">${s.overdue + s.due_today}</div>
          <div class="kpi-meta">${s.overdue} overdue • ${s.due_today} due today</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">Due Next 7 Days</div>
          <div class="kpi-value num">${s.due_this_week}</div>
          <div class="kpi-meta">${s.open} open total</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">Completed</div>
          <div class="kpi-value pos num">${s.completed} <span style="font-size:14px;color:var(--text-muted)">/ ${s.total}</span></div>
          <div class="progress-track mt-12"><div class="progress-fill" style="width:${s.completion_pct}%"></div></div>
        </div>
        <div class="kpi-card" style="justify-content:center;align-items:center">
          <button class="btn btn-primary" style="width:100%" data-action="add-assignment">+ Add Assignment</button>
          <div class="kpi-meta" style="margin-top:6px">Links to your School classes</div>
        </div>
      </div>

      ${
        classes.length
          ? `<div class="grid g-4 mb-16">
              ${classes
                .map(
                  (c) => `<div class="card" style="padding:12px 14px;cursor:pointer;border-color:${f.course === c.code ? "var(--green)" : "var(--border)"}" data-assign-course-pill="${esc(c.code)}">
                    <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:4px">
                      <strong style="font-size:13px">${esc(c.code)}</strong>
                      <span class="num muted" style="font-size:11.5px">${c.done}/${c.total}</span>
                    </div>
                    <div class="progress-track" style="height:5px"><div class="progress-fill" style="width:${c.pct}%"></div></div>
                    ${c.overdue > 0 ? `<div class="neg" style="font-size:10.5px;margin-top:4px">${c.overdue} overdue</div>` : `<div class="muted" style="font-size:10.5px;margin-top:4px">${c.pct}% complete</div>`}
                  </div>`
                )
                .join("")}
            </div>`
          : ""
      }

      <div class="card">
        <div class="filter-bar">
          <input type="text" id="assign-search" placeholder="Search assignments..." value="${esc(f.search)}" style="flex:1;min-width:170px" />
          <select id="assign-status">
            <option value="active" ${f.status === "active" ? "selected" : ""}>Open / Active</option>
            <option value="all" ${f.status === "all" ? "selected" : ""}>All</option>
            <option value="overdue" ${f.status === "overdue" ? "selected" : ""}>Overdue</option>
            <option value="in_progress" ${f.status === "in_progress" ? "selected" : ""}>In Progress</option>
            <option value="completed" ${f.status === "completed" ? "selected" : ""}>Completed</option>
          </select>
          <select id="assign-course">
            <option value="">All classes</option>
            ${classes.map((c) => `<option value="${esc(c.code)}" ${f.course === c.code ? "selected" : ""}>${esc(c.code)}</option>`).join("")}
          </select>
          <select id="assign-priority">
            <option value="">All priorities</option>
            <option value="high" ${f.priority === "high" ? "selected" : ""}>High</option>
            <option value="medium" ${f.priority === "medium" ? "selected" : ""}>Medium</option>
            <option value="low" ${f.priority === "low" ? "selected" : ""}>Low</option>
          </select>
          <select id="assign-sort" title="Sort by">
            <option value="due_date" ${f.sort === "due_date" ? "selected" : ""}>Sort: Due Date</option>
            <option value="priority" ${f.sort === "priority" ? "selected" : ""}>Sort: Priority</option>
            <option value="class" ${f.sort === "class" ? "selected" : ""}>Sort: Class</option>
            <option value="type" ${f.sort === "type" ? "selected" : ""}>Sort: Type</option>
            <option value="status" ${f.sort === "status" ? "selected" : ""}>Sort: Status</option>
            <option value="title" ${f.sort === "title" ? "selected" : ""}>Sort: Title</option>
          </select>
          <button class="btn ${grouped ? "btn-primary" : "btn-ghost"} btn-sm" id="btn-assign-group">${grouped ? "Grouped by Class" : "Group by Class"}</button>
        </div>
        ${bodyHTML}
      </div>
    `;
  }

  /* =====================================================
   * 14. WORK SCHEDULE (Shifts, Repeating Rules & Pay Preview)
   * ===================================================== */
  function renderWorkSchedule(data) {
    const s = data.summary;
    const shifts = data.shifts || [];
    const jobs = data.jobs || [];
    const timeOff = data.time_off || [];
    const tos = data.time_off_summary || { pending: 0, approved: 0, declined: 0, approved_days: 0, overridden_shifts: 0, pto_hours: 0, pto_pay: 0 };

    return `
      <div class="grid g-4 mb-16">
        <div class="kpi-card">
          <div class="kpi-label">This Week's Shifts</div>
          <div class="kpi-value pos num">${money(s.this_week_gross)}</div>
          <div class="kpi-meta">${s.this_week_hours} hrs • Est. net ~${money(s.this_week_net_est)}</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">Next 14 Days Pay Preview</div>
          <div class="kpi-value num">${money(s.next_14d_gross)}</div>
          <div class="kpi-meta">${s.next_14d_hours} hrs • Est. net ~${money(s.next_14d_net_est)}</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">Time Off &amp; Overrides</div>
          <div class="kpi-value num">${tos.approved_days}d off</div>
          <div class="kpi-meta">${tos.approved} approved • ${tos.pending} pending • ${tos.overridden_shifts} overridden</div>
        </div>
        <div class="kpi-card" style="justify-content:center;align-items:stretch;gap:6px">
          <button class="btn btn-primary btn-sm" style="width:100%" data-action="add-shift">+ Add Shift / Repeat</button>
          <button class="btn btn-ghost btn-sm" style="width:100%" data-action="add-time-off">🌴 Request Time Off</button>
        </div>
      </div>

      <div class="card mb-16">
        <div class="card-header" style="flex-wrap:wrap;gap:8px">
          <div>
            <div class="card-title">🌴 Time Off &amp; PTO Overrides (${timeOff.length})</div>
            <div class="card-subtitle"><strong>Approved</strong> time off automatically overrides scheduled shifts (and counts any paid PTO hours). Pending &amp; Declined keep shifts active.</div>
          </div>
          <button type="button" class="btn btn-primary btn-sm" data-action="add-time-off">+ Request Time Off</button>
        </div>
        <div class="table-wrap">
          <table>
            <thead><tr><th>Dates</th><th>Job</th><th>Type</th><th class="right">Days</th><th class="right">Paid Hrs</th><th class="right">PTO Pay</th><th>Status</th><th class="right">Actions</th></tr></thead>
            <tbody>
              ${timeOff.length
                ? timeOff.map((to) => {
                    const stBadge = to.status === "approved"
                      ? `<span class="badge badge-green">Approved</span>`
                      : to.status === "pending"
                      ? `<span class="badge badge-amber">Pending</span>`
                      : to.status === "declined"
                      ? `<span class="badge badge-red">Declined</span>`
                      : `<span class="badge badge-neutral">Cancelled</span>`;
                    return `<tr>
                      <td class="num"><strong>${esc(to.start_date)}</strong>${to.end_date !== to.start_date ? ` → ${esc(to.end_date)}` : ""}</td>
                      <td><span class="badge badge-neutral" style="border-left:3px solid ${esc(to.job_color)}">${esc(to.job_name)}</span></td>
                      <td><strong>${esc(to.time_off_type)}</strong>${to.notes ? `<div class="list-sub">${esc(to.notes)}</div>` : ""}</td>
                      <td class="right num">${to.days}d</td>
                      <td class="right num">${to.paid_hours > 0 ? `${to.paid_hours}h` : "—"}</td>
                      <td class="right num pos">${to.est_pay > 0 ? money(to.est_pay) : "—"}</td>
                      <td>${stBadge}</td>
                      <td class="right" style="white-space:nowrap">
                        ${to.status !== "approved" ? `<button type="button" class="link-btn" data-to-status="${to.id}" data-status="approved">Approve</button> · ` : ""}
                        ${to.status !== "declined" ? `<button type="button" class="link-btn danger" data-to-status="${to.id}" data-status="declined">Decline</button> · ` : ""}
                        <button type="button" class="link-btn" data-edit-to="${to.id}">Edit</button> ·
                        <button type="button" class="link-btn danger" data-del-to="${to.id}">Del</button>
                      </td>
                    </tr>`;
                  }).join("")
                : `<tr><td colspan="8" class="empty-state">No time off requests logged yet. Click <strong>+ Request Time Off</strong> to override a normal schedule for vacation, sick days, or PTO!</td></tr>`}
            </tbody>
          </table>
        </div>
      </div>

      <div class="card">
        <div class="card-header" style="flex-wrap:wrap">
          <div>
            <div class="card-title">Shift Schedule (${shifts.length})</div>
            <div class="card-subtitle">Estimated gross pay uses your job's hourly rate • net preview assumes ~21.5% withholding</div>
          </div>
          <div style="display:flex;gap:8px;flex-wrap:wrap">
            <button class="btn btn-ghost btn-sm" data-nav="paystubs">Manage Jobs &amp; Rates</button>
            <button class="btn btn-primary btn-sm" data-action="add-shift">+ Add Shift</button>
          </div>
        </div>
        <div class="table-wrap">
          <table>
            <thead>
              <tr><th>Date</th><th>Job</th><th>Time</th><th class="right">Hours</th><th class="right">Rate</th><th class="right">Est. Gross</th><th class="right">Est. Net</th><th>Status</th><th class="right">Actions</th></tr>
            </thead>
            <tbody>
              ${
                shifts.length
                  ? shifts
                      .map((sh) => {
                        const ov = sh.time_off_override;
                        const pend = sh.time_off_pending;
                        const stBadge = ov
                          ? `<span class="badge badge-amber">🌴 ${esc(ov.time_off_type)} Override</span>`
                          : pend
                          ? `<span class="badge badge-blue">Scheduled</span> <span class="badge badge-amber" style="font-size:9.5px">TO Pending</span>`
                          : sh.status === "completed"
                          ? `<span class="badge badge-green">Completed</span>`
                          : sh.status === "called_off"
                          ? `<span class="badge badge-neutral">Called Off</span>`
                          : `<span class="badge badge-blue">Scheduled</span>`;
                        const dim = sh.status === "called_off" || Boolean(ov);
                        return `<tr style="${dim ? "opacity:0.55" : ""}">
                          <td class="num"><strong>${esc(sh.date)}</strong> <span class="muted">${esc(sh.day_name)}</span></td>
                          <td><span class="badge badge-neutral" style="border-left:3px solid ${esc(sh.job_color)}">${esc(sh.job_name)}</span></td>
                          <td class="num">${esc(sh.start_time)} – ${esc(sh.end_time)}${sh.unpaid_break_mins > 0 ? `<div class="list-sub">${sh.unpaid_break_mins}m break</div>` : ""}</td>
                          <td class="right num" style="${ov ? "text-decoration:line-through" : ""}">${sh.hours.toFixed(2)}</td>
                          <td class="right num muted">${money(sh.hourly_rate)}/hr</td>
                          <td class="right num ${ov ? "muted" : "pos"}" style="${ov ? "text-decoration:line-through" : ""}"><strong>${money(sh.est_gross)}</strong></td>
                          <td class="right num muted">~${money(sh.est_net)}</td>
                          <td>${stBadge}</td>
                          <td class="right" style="white-space:nowrap">
                            ${sh.status !== "completed" && !ov ? `<button class="link-btn" data-shift-status="${sh.id}" data-status="completed">Done</button> · ` : ""}
                            <button class="link-btn danger" data-del-shift="${sh.id}">Del</button>
                            ${sh.repeat_group ? ` <button class="link-btn danger" data-del-shift-series="${esc(sh.repeat_group)}" title="Delete all shifts in this repeating schedule">Series</button>` : ""}
                          </td>
                        </tr>`;
                      })
                      .join("")
                  : `<tr><td colspan="9" class="empty-state">No shifts scheduled yet. Click <strong>+ Add Shift</strong> to add one or build a repeating weekly schedule!</td></tr>`
              }
            </tbody>
          </table>
        </div>
      </div>
    `;
  }

  /* =====================================================
   * 15. MASTER CALENDAR SUMMARY (Everything in One View!)
   * ===================================================== */
  const CAL_KINDS = [
    ["shift", "Shifts", "#3b82f6"],
    ["payday", "Paydays", "#00c805"],
    ["bill", "Bills / BNPL", "#ff5000"],
    ["subscription", "Subs & Auto-Pay", "#ec4899"],
    ["assignment", "Assignments", "#a78bfa"],
    ["appointment", "Appointments", "#14b8a6"],
    ["upkeep", "Upkeep", "#f5b942"],
    ["school", "School", "#60a5fa"],
    ["vehicle", "Vehicles", "#f59e0b"],
    ["goal", "Goals", "#22c55e"],
    ["disc_golf", "Disc Golf", "#a78bfa"],
    ["wellness", "Wellness", "#14b8a6"],
    ["running", "Running", "#ff5000"],
    ["credit", "Credit Scores", "#38bdf8"],
    ["external", "iCloud / Google / .ics", "#60a5fa"],
  ];

  const CAL_PRESETS = [
    ["ALL", "All", null],
    ["money", "Money", ["shift", "payday", "bill", "subscription", "credit"]],
    ["fitness", "Fitness & Hobbies", ["running", "wellness", "disc_golf"]],
    ["life", "School & Life", ["assignment", "school", "appointment", "upkeep", "vehicle", "goal", "external"]],
  ];

  const CAL_KIND_LABEL = Object.fromEntries(CAL_KINDS.map(([k, lbl]) => [k, lbl]));
  const CAL_START_HOUR = 6;
  const CAL_END_HOUR = 23;
  const CAL_HOUR_PX = 48;
  const CAL_MONTH_SHORT = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  const CAL_DOW_SHORT = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
  const CAL_DOW_LONG = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"];

  function _calParseDate(iso) {
    const p = String(iso || "").split("-").map(Number);
    if (p.length !== 3 || !p[0] || !p[1] || !p[2]) return null;
    return new Date(p[0], p[1] - 1, p[2]);
  }

  function _calToISO(dt) {
    return `${dt.getFullYear()}-${String(dt.getMonth() + 1).padStart(2, "0")}-${String(dt.getDate()).padStart(2, "0")}`;
  }

  function _calAddDays(iso, delta) {
    const dt = _calParseDate(iso) || new Date();
    dt.setDate(dt.getDate() + delta);
    return _calToISO(dt);
  }

  function _calParseMinutes(hhmm) {
    const m = String(hhmm || "").trim().match(/^(\d{1,2}):(\d{2})/);
    if (!m) return null;
    const h = Number(m[1]);
    const mm = Number(m[2]);
    if (h < 0 || h > 23 || mm < 0 || mm > 59) return null;
    return h * 60 + mm;
  }

  function _calFmtHour(h) {
    if (h === 0) return "12 AM";
    if (h < 12) return `${h} AM`;
    if (h === 12) return "12 PM";
    return `${h - 12} PM`;
  }

  function _calFmtTime(hhmm) {
    const mins = _calParseMinutes(hhmm);
    if (mins === null) return "";
    const h = Math.floor(mins / 60);
    const m = mins % 60;
    const suf = h >= 12 ? "PM" : "AM";
    const h12 = h % 12 === 0 ? 12 : h % 12;
    return `${h12}:${String(m).padStart(2, "0")} ${suf}`;
  }

  function _calFmtRange(ev) {
    const st = _calFmtTime(ev.start_time);
    if (!st) return "";
    const en = _calFmtTime(ev.end_time);
    return en ? `${st}–${en}` : st;
  }

  function _calFmtDelta(val) {
    const r = Math.round(Number(val) || 0);
    if (r === 0) return "";
    return `${r > 0 ? "+" : "-"}$${Math.abs(r).toLocaleString()}`;
  }

  function _calFmtBal(val) {
    const r = Math.round(Number(val) || 0);
    return `${r < 0 ? "-" : ""}$${Math.abs(r).toLocaleString()}`;
  }

  function _calLayoutTimedEvents(items) {
    // items: [{ ev, idx, startMin, endMin }]
    const minStart = CAL_START_HOUR * 60;
    const maxEnd = (CAL_END_HOUR + 1) * 60;
    const norm = items
      .map((it) => {
        const s = _calParseMinutes(it.ev.start_time);
        const eRaw = _calParseMinutes(it.ev.end_time);
        const e = eRaw !== null && eRaw > s ? eRaw : s + 60;
        const cs = Math.max(minStart, Math.min(maxEnd - 20, s));
        const ce = Math.max(cs + 22, Math.min(maxEnd, e));
        return { ...it, startMin: cs, endMin: ce };
      })
      .sort((a, b) => a.startMin - b.startMin || b.endMin - a.endMin);

    // Cluster overlapping events so side-by-side widths stay crisp
    const placed = [];
    let cluster = [];
    let clusterEnd = -1;
    const flushCluster = () => {
      if (!cluster.length) return;
      const colEnds = [];
      for (const item of cluster) {
        let col = colEnds.findIndex((endT) => endT <= item.startMin);
        if (col < 0) {
          col = colEnds.length;
          colEnds.push(item.endMin);
        } else {
          colEnds[col] = item.endMin;
        }
        item._col = col;
      }
      const totalCols = Math.max(1, colEnds.length);
      for (const item of cluster) {
        placed.push({ ...item, _cols: totalCols });
      }
      cluster = [];
      clusterEnd = -1;
    };

    for (const item of norm) {
      if (!cluster.length || item.startMin < clusterEnd) {
        cluster.push(item);
        if (item.endMin > clusterEnd) clusterEnd = item.endMin;
      } else {
        flushCluster();
        cluster.push(item);
        clusterEnd = item.endMin;
      }
    }
    flushCluster();
    return placed;
  }

  function renderCalendar(data, state) {
    const calTab = state.calTab || "month";
    const activeKinds = state.calFilterKinds; // null = all
    const activePreset = state.calPreset || (!activeKinds ? "ALL" : "custom");
    const hideEmpty = Boolean(state.calHideEmpty);
    const showCF = Boolean(state.calShowCashflow);
    const monthPrefix = `${data.year}-${String(data.month).padStart(2, "0")}`;
    const defaultDay = String(data.today || "").startsWith(monthPrefix) ? data.today : `${monthPrefix}-01`;
    const selectedDay = state.calSelectedDay || defaultDay;
    const selEventKey = state.calSelectedEvent || "";
    const isShown = (k) => !activeKinds || activeKinds.includes(k);
    const feeds = data.feeds || [];
    const agenda = (data.agenda || []).filter((ev) => isShown(ev.kind));
    const cfMap = data.daily_cashflow || {};
    const rollup = data.rollup || {};
    const totalHours = CAL_END_HOUR - CAL_START_HOUR + 1;
    const gridHeight = totalHours * CAL_HOUR_PX;

    const getDayEvents = (ds) => {
      const raw = (data.by_day && data.by_day[ds]) || [];
      return raw
        .map((ev, idx) => ({ ev, idx, key: `${ds}::${idx}` }))
        .filter(({ ev }) => isShown(ev.kind));
    };

    const renderCFMini = (ds, showBal = true) => {
      if (!showCF) return "";
      const cf = cfMap[ds];
      if (!cf) return "";
      const deltaTxt = _calFmtDelta(cf.net);
      const isFutureOrToday = ds >= data.today;
      if (!deltaTxt && !(showBal && isFutureOrToday)) return "";
      const cls = cf.net >= 0 ? "pos" : "neg";
      return `<div class="cal-cf-row">
        ${deltaTxt ? `<span class="cal-cf-badge ${cls}">${deltaTxt}</span>` : `<span></span>`}
        ${showBal && isFutureOrToday ? `<span class="cal-cf-bal" title="Projected end-of-day checking balance (read-only)">${_calFmtBal(cf.projected_balance)}</span>` : ""}
      </div>`;
    };

    const renderCFHeaderBadge = (ds) => {
      if (!showCF) return "";
      const cf = cfMap[ds];
      if (!cf || !cf.net) return "";
      return `<span class="cal-cf-badge ${cf.net >= 0 ? "pos" : "neg"}" title="Net daily cash flow (read-only)">${_calFmtDelta(cf.net)}</span>`;
    };

    // Dynamic nav title & week/day bounds
    const selDateObj = _calParseDate(selectedDay) || _calParseDate(defaultDay) || new Date();
    const weekStartObj = new Date(selDateObj.getFullYear(), selDateObj.getMonth(), selDateObj.getDate() - selDateObj.getDay());
    const weekDays = Array.from({ length: 7 }, (_, i) => {
      const d = new Date(weekStartObj.getFullYear(), weekStartObj.getMonth(), weekStartObj.getDate() + i);
      return { iso: _calToISO(d), dt: d, inMonth: d.getFullYear() === data.year && d.getMonth() + 1 === data.month };
    });

    let navTitle = `${esc(data.month_name)} ${data.year}`;
    if (calTab === "week") {
      const w0 = weekDays[0].dt;
      const w6 = weekDays[6].dt;
      const sameYear = w0.getFullYear() === w6.getFullYear();
      const sLabel = `${CAL_MONTH_SHORT[w0.getMonth()]} ${w0.getDate()}${sameYear ? "" : `, ${w0.getFullYear()}`}`;
      const eLabel = `${CAL_MONTH_SHORT[w6.getMonth()]} ${w6.getDate()}, ${w6.getFullYear()}`;
      navTitle = `${sLabel} – ${eLabel}`;
    } else if (calTab === "day") {
      navTitle = `${CAL_DOW_LONG[selDateObj.getDay()]}, ${CAL_MONTH_SHORT[selDateObj.getMonth()]} ${selDateObj.getDate()}, ${selDateObj.getFullYear()}`;
    }

    // Month Grid Cells
    const cells = [];
    for (let i = 0; i < data.first_weekday; i++) {
      cells.push(`<div class="cal-cell empty"></div>`);
    }
    for (let d = 1; d <= data.days_in_month; d++) {
      const ds = `${monthPrefix}-${String(d).padStart(2, "0")}`;
      const dayEvs = getDayEvents(ds);
      const isToday = ds === data.today;
      const isSel = ds === selectedDay;
      const cf = cfMap[ds];
      const showBalLine = showCF && cf && ds >= data.today;
      cells.push(`<div class="cal-cell ${isToday ? "today" : ""} ${isSel ? "selected" : ""}" data-cal-day="${ds}">
        <div class="cal-day-hdr-row">
          <div class="cal-day-num">${d}</div>
          ${renderCFHeaderBadge(ds)}
        </div>
        ${showBalLine ? `<div class="cal-cf-bal" style="font-family:var(--mono);font-size:9.5px;margin-bottom:2px" title="Projected end-of-day checking balance (read-only)">Bal ${_calFmtBal(cf.projected_balance)}</div>` : ""}
        ${dayEvs
          .slice(0, 3)
          .map(({ ev, key }) => {
            const tr = _calFmtTime(ev.start_time);
            return `<div class="cal-ev" data-cal-ev-key="${esc(key)}" style="border-left-color:${esc(ev.color)}" title="${esc((tr ? tr + " " : "") + ev.title)}">${tr ? `<span class="muted" style="font-size:9.5px;margin-right:3px">${esc(tr.replace(":00 ", ""))}</span>` : ""}${esc(ev.title)}</div>`;
          })
          .join("")}
        ${dayEvs.length > 3 ? `<div class="muted" style="font-size:10px;padding-left:4px">+${dayEvs.length - 3} more</div>` : ""}
      </div>`);
    }

    // Hour rail markup (reused in Week & Day views)
    const hourLabelsHtml = Array.from({ length: totalHours }, (_, i) => {
      const h = CAL_START_HOUR + i;
      return `<div class="cal-hour-label">${_calFmtHour(h)}</div>`;
    }).join("");
    const hourLinesHtml = Array.from({ length: totalHours }, () => `<div class="cal-hour-line"></div>`).join("");

    // Week View HTML
    const renderWeekView = () => {
      const hdrCols = weekDays
        .map(({ iso, dt, inMonth }) => {
          const isToday = iso === data.today;
          const isSel = iso === selectedDay;
          return `<div class="cal-week-day-hdr ${isToday ? "today" : ""} ${isSel ? "selected" : ""} ${inMonth ? "" : "cal-out-month"}" data-cal-day="${iso}">
            <div style="display:flex;justify-content:space-between;align-items:center;gap:4px">
              <span style="font-size:10.5px;font-weight:700;color:${isToday ? "var(--green)" : "var(--text-muted)"}">${CAL_DOW_SHORT[dt.getDay()]}</span>
              <span style="font-size:13px;font-weight:800;color:${isToday ? "var(--green)" : "var(--text)"}">${dt.getDate()}</span>
            </div>
            ${inMonth ? renderCFMini(iso, true) : `<div class="muted" style="font-size:9.5px;margin-top:2px">Outside month</div>`}
          </div>`;
        })
        .join("");

      const allDayCols = weekDays
        .map(({ iso, inMonth }) => {
          const allDayEvs = getDayEvents(iso).filter(({ ev }) => _calParseMinutes(ev.start_time) === null);
          return `<div class="cal-week-col-allday ${inMonth ? "" : "cal-out-month"}" data-cal-day="${iso}">
            ${allDayEvs
              .slice(0, 4)
              .map(({ ev, key }) => `<div class="cal-ev" data-cal-ev-key="${esc(key)}" style="border-left-color:${esc(ev.color)}" title="${esc(ev.title)}">${esc(ev.title)}</div>`)
              .join("")}
            ${allDayEvs.length > 4 ? `<div class="muted" style="font-size:10px;padding-left:4px">+${allDayEvs.length - 4} more</div>` : ""}
          </div>`;
        })
        .join("");

      const dayCols = weekDays
        .map(({ iso, inMonth }) => {
          const timed = getDayEvents(iso).filter(({ ev }) => _calParseMinutes(ev.start_time) !== null);
          const placed = _calLayoutTimedEvents(timed);
          const isToday = iso === data.today;
          const evBlocks = placed
            .map((it) => {
              const top = ((it.startMin - CAL_START_HOUR * 60) / 60) * CAL_HOUR_PX;
              const height = Math.max(22, ((it.endMin - it.startMin) / 60) * CAL_HOUR_PX - 2);
              const wPct = 100 / it._cols;
              const lPct = it._col * wPct;
              const isActive = selEventKey === it.key;
              const tRange = _calFmtRange(it.ev);
              return `<div class="cal-timed-ev ${isActive ? "active" : ""}" data-cal-ev-key="${esc(it.key)}"
                style="top:${top.toFixed(1)}px;height:${height.toFixed(1)}px;left:calc(${lPct.toFixed(2)}% + 2px);width:calc(${wPct.toFixed(2)}% - 4px);right:auto;border-left-color:${esc(it.ev.color)}"
                title="${esc((tRange ? tRange + " — " : "") + it.ev.title)}">
                <div class="tev-time">${esc(tRange)}</div>
                <div class="tev-title">${esc(it.ev.title)}</div>
                ${height >= 50 && it.ev.amount > 0 ? `<div class="tev-time" style="color:var(--green)">${esc(money(it.ev.amount))}</div>` : ""}
              </div>`;
            })
            .join("");
          return `<div class="cal-day-col ${isToday ? "today" : ""} ${inMonth ? "" : "cal-out-month"}" style="height:${gridHeight}px" data-cal-day="${iso}">
            ${hourLinesHtml}
            ${evBlocks}
          </div>`;
        })
        .join("");

      return `<div class="cal-week-wrap">
        <div class="cal-week-header"><div></div>${hdrCols}</div>
        <div class="cal-week-allday">
          <div class="muted" style="font-size:10px;text-align:right;padding-right:6px;padding-top:4px;font-weight:700">ALL DAY</div>
          ${allDayCols}
        </div>
        <div class="cal-week-body">
          <div class="cal-time-col" style="height:${gridHeight}px">${hourLabelsHtml}</div>
          ${dayCols}
        </div>
      </div>`;
    };

    // Day View HTML
    const renderDayView = () => {
      const dayItems = getDayEvents(selectedDay);
      const allDayEvs = dayItems.filter(({ ev }) => _calParseMinutes(ev.start_time) === null);
      const timedEvs = dayItems.filter(({ ev }) => _calParseMinutes(ev.start_time) !== null);
      const placed = _calLayoutTimedEvents(timedEvs);
      const isToday = selectedDay === data.today;
      const cf = cfMap[selectedDay];

      const blocks = placed
        .map((it) => {
          const top = ((it.startMin - CAL_START_HOUR * 60) / 60) * CAL_HOUR_PX;
          const height = Math.max(36, ((it.endMin - it.startMin) / 60) * CAL_HOUR_PX - 2);
          const wPct = 100 / it._cols;
          const lPct = it._col * wPct;
          const isActive = selEventKey === it.key;
          const tRange = _calFmtRange(it.ev);
          const amt = Number(it.ev.amount || 0);
          return `<div class="cal-timed-ev ${isActive ? "active" : ""}" data-cal-ev-key="${esc(it.key)}"
            style="top:${top.toFixed(1)}px;height:${height.toFixed(1)}px;left:calc(${lPct.toFixed(2)}% + 4px);width:calc(${wPct.toFixed(2)}% - 8px);right:auto;border-left-color:${esc(it.ev.color)};padding:5px 10px">
            <div style="display:flex;justify-content:space-between;align-items:center;gap:8px">
              <div style="min-width:0;display:flex;align-items:center;gap:6px">
                <span class="tev-time">${esc(tRange)}</span>
                <span class="badge badge-neutral" style="font-size:9.5px;padding:1px 6px">${esc(CAL_KIND_LABEL[it.ev.kind] || it.ev.kind)}</span>
              </div>
              ${amt > 0 ? `<strong class="num" style="font-size:11px;color:${it.ev.kind === "bill" || it.ev.kind === "subscription" ? "var(--red)" : "var(--green)"}">${money(amt)}</strong>` : ""}
            </div>
            <div class="tev-title" style="font-size:12.5px;margin-top:2px">${esc(it.ev.title)}</div>
            ${height >= 58 && it.ev.subtitle ? `<div class="muted" style="font-size:10.5px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">${esc(it.ev.subtitle)}</div>` : ""}
          </div>`;
        })
        .join("");

      return `
        ${showCF && cf ? `
          <div style="display:flex;flex-wrap:wrap;gap:10px;align-items:center;margin-bottom:10px;padding:7px 11px;border-radius:9px;background:var(--surface-2);border:1px solid var(--border-subtle);font-size:12px">
            <strong class="muted" style="font-size:10.5px;text-transform:uppercase;letter-spacing:0.04em">Cash Flow (Read-Only)</strong>
            <span class="num pos">+${money(cf.inflow || 0)}</span>
            <span class="num neg">-${money(cf.outflow || 0)}</span>
            <span class="cal-cf-badge ${cf.net >= 0 ? "pos" : "neg"}">Net ${_calFmtDelta(cf.net) || "$0"}</span>
            ${selectedDay >= data.today ? `<span class="num muted">Proj. EOD Bal: <strong style="color:var(--text)">${money(cf.projected_balance)}</strong></span>` : ""}
          </div>
        ` : ""}
        <div class="cal-day-allday-strip">
          <span class="muted" style="font-size:10.5px;font-weight:700;text-transform:uppercase;margin-right:4px">All-Day (${allDayEvs.length})</span>
          ${allDayEvs.length
            ? allDayEvs.map(({ ev, key }) => {
                const amt = Number(ev.amount || 0);
                return `<button type="button" class="cal-ev ${selEventKey === key ? "selected" : ""}" data-cal-ev-key="${esc(key)}" style="border:1px solid var(--border);border-left:3px solid ${esc(ev.color)};cursor:pointer;padding:4px 9px;font-size:11.5px">
                  ${esc(ev.title)}${amt > 0 ? ` <span class="num muted">(${money(amt)})</span>` : ""}
                </button>`;
              }).join("")
            : `<span class="muted" style="font-size:11.5px">No all-day items</span>`}
        </div>
        <div class="cal-day-body">
          <div class="cal-time-col" style="height:${gridHeight}px">${hourLabelsHtml}</div>
          <div class="cal-day-col ${isToday ? "today" : ""}" style="height:${gridHeight}px">
            ${hourLinesHtml}
            ${blocks || `<div class="muted" style="position:absolute;top:24px;left:16px;font-size:12px">No timed events scheduled for this day.</div>`}
          </div>
        </div>
      `;
    };

    // Right-hand Inspector (reused across Month, Week, Day)
    const selItems = getDayEvents(selectedDay);
    const selCF = showCF ? cfMap[selectedDay] : null;
    const renderInspector = () => `
      <div class="card" style="align-content:start">
        <div class="card-header">
          <div>
            <div class="card-title">${esc(selectedDay)}</div>
            <div class="card-subtitle">${selItems.length} event${selItems.length === 1 ? "" : "s"}${!selectedDay.startsWith(monthPrefix) ? " (outside loaded month)" : ""}</div>
          </div>
          ${selectedDay === data.today ? `<span class="badge badge-green">Today</span>` : ""}
        </div>
        ${selCF ? `
          <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;padding:7px 10px;border-radius:8px;background:var(--surface-2);border:1px solid var(--border-subtle);margin-bottom:10px;font-size:11.5px">
            <span class="num ${selCF.net >= 0 ? "pos" : "neg"}"><strong>${_calFmtDelta(selCF.net) || "$0"}</strong> net</span>
            ${selectedDay >= data.today ? `<span class="num muted">Bal <strong style="color:var(--text)">${money(selCF.projected_balance)}</strong></span>` : `<span class="muted">Past day</span>`}
          </div>
        ` : ""}
        ${
          selItems.length
            ? selItems
                .map(({ ev, key }) => {
                  const tRange = _calFmtRange(ev);
                  const amt = Number(ev.amount || 0);
                  const isSelEv = selEventKey === key;
                  return `<div class="list-row cal-ev-detail ${isSelEv ? "selected" : ""}" data-cal-ev-key="${esc(key)}" style="cursor:pointer">
                    <div class="list-left">
                      <span style="width:10px;height:10px;border-radius:50%;background:${esc(ev.color)};flex-shrink:0"></span>
                      <div style="min-width:0">
                        <div class="list-title">${esc(ev.title)}</div>
                        <div class="list-sub">${esc(CAL_KIND_LABEL[ev.kind] || ev.kind)}${tRange ? ` • ${esc(tRange)}` : ""}${ev.subtitle ? ` • ${esc(ev.subtitle)}` : ""}</div>
                        ${amt > 0 ? `<div class="num" style="font-size:11.5px;font-weight:700;margin-top:2px;color:${ev.kind === "bill" || ev.kind === "subscription" ? "var(--red)" : "var(--green)"}">${money(amt)}</div>` : ""}
                      </div>
                    </div>
                    ${ev.kind !== "external" ? `<button class="link-btn" data-nav="${esc(ev.nav === "schedule_work" ? "work_schedule" : ev.nav)}">Open →</button>` : `<span class="badge badge-blue" style="font-size:10px">Synced</span>`}
                  </div>`;
                })
                .join("")
            : `<div class="empty-state" style="padding:30px 10px">Nothing scheduled on this day.</div>`
        }
      </div>
    `;

    return `
      <div class="card mb-16">
        <div class="card-header" style="margin-bottom:10px;flex-wrap:wrap;gap:10px">
          <div class="subtabs">
            <button type="button" class="subtab-btn ${calTab === "month" ? "active" : ""}" data-cal-tab="month">Month Grid</button>
            <button type="button" class="subtab-btn ${calTab === "week" ? "active" : ""}" data-cal-tab="week">Week</button>
            <button type="button" class="subtab-btn ${calTab === "day" ? "active" : ""}" data-cal-tab="day">Day</button>
            <button type="button" class="subtab-btn ${calTab === "agenda" ? "active" : ""}" data-cal-tab="agenda">Upcoming 30 Days (${agenda.length})</button>
            <button type="button" class="subtab-btn ${calTab === "feeds" ? "active" : ""}" data-cal-tab="feeds">Feeds &amp; Sync (${feeds.length})</button>
            <button type="button" class="btn btn-ghost btn-sm" data-nav="planner" style="margin-left:6px">🗓 Open Planner →</button>
          </div>
          <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center">
            ${calTab !== "feeds" ? `
              <label class="cal-toggle-pill ${showCF ? "active" : ""}" title="Toggle read-only daily net cash flow & projected end-of-day checking balance">
                <input type="checkbox" id="cal-cashflow-toggle" ${showCF ? "checked" : ""} />
                <span>Cash Flow</span>
              </label>
            ` : ""}
            ${feeds.some((f) => f.feed_url && f.is_enabled) ? `<button type="button" class="btn btn-ghost btn-sm" id="btn-cal-sync-all">↻ Sync All</button>` : ""}
            <button type="button" class="btn btn-ghost btn-sm" data-goto-import="imp-sec-calendar">⇪ Import</button>
            <button type="button" class="btn btn-primary btn-sm" data-action="add-cal-feed">+ Add Feed</button>
          </div>
        </div>

        ${calTab !== "feeds" ? `
          <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px;margin-bottom:4px">
            ${calTab !== "agenda" ? `
              <div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap">
                <button class="btn btn-ghost btn-sm" data-cal-nav="-1">‹ Prev</button>
                <h2 style="font-size:18px;font-weight:700;min-width:190px;text-align:center">${navTitle}</h2>
                <button class="btn btn-ghost btn-sm" data-cal-nav="1">Next ›</button>
                <button class="btn btn-ghost btn-sm" data-cal-nav="0">Today</button>
              </div>
            ` : `<div class="card-subtitle">All scheduled items &amp; synced external events for the next 30 days</div>`}
            <span class="badge badge-green">${data.total_events} events this month</span>
          </div>

          <div class="cal-rollup-strip">
            <div class="cal-rollup-item">
              <span class="rk">Est. Shift Pay / Income</span>
              <span class="rv num pos">${money(rollup.income_total || 0)}</span>
              <span class="rs">Shifts ${money(rollup.shift_est || 0)} • Pay ${money(rollup.payday_net || 0)}</span>
            </div>
            <div class="cal-rollup-item">
              <span class="rk">Bills &amp; Subs Due</span>
              <span class="rv num neg">${money(rollup.bills_subs_total || 0)}</span>
              <span class="rs">Bills ${money(rollup.bills_total || 0)} • Subs ${money(rollup.subs_total || 0)}</span>
            </div>
            <div class="cal-rollup-item">
              <span class="rk">Assignments</span>
              <span class="rv num">${rollup.assignments_count || 0}</span>
              <span class="rs">Due in ${esc(data.month_name)}</span>
            </div>
            <div class="cal-rollup-item">
              <span class="rk">Runs / Workouts</span>
              <span class="rv num">${rollup.runs_workouts_count || 0}</span>
              <span class="rs">${rollup.runs_count || 0} runs (${rollup.run_miles || 0} mi) • ${rollup.workouts_count || 0} workouts</span>
            </div>
          </div>

          <div class="cal-preset-bar">
            ${CAL_PRESETS.map(([pk, plbl]) => `<button type="button" class="cal-preset-btn ${activePreset === pk ? "active" : ""}" data-cal-preset="${pk}">${esc(plbl)}</button>`).join("")}
            <button type="button" class="cal-preset-btn ${hideEmpty ? "active" : ""}" data-cal-hide-empty="1" style="margin-left:auto">${hideEmpty ? "Showing Active Only" : "Hide (0)"}</button>
          </div>
          <div style="display:flex;flex-wrap:wrap;gap:6px">
            ${CAL_KINDS.map(([k, lbl, col]) => {
              const cnt = (data.counts_by_kind || {})[k] || 0;
              const on = activeKinds && activeKinds.includes(k);
              if (hideEmpty && cnt === 0 && !on) return "";
              return `<button class="btn ${on ? "btn-primary" : "btn-ghost"} btn-sm" data-cal-kind="${k}" style="font-size:11.5px;padding:4px 10px">
                <span style="width:7px;height:7px;border-radius:50%;background:${col};display:inline-block"></span>
                ${esc(lbl)} (${cnt})
              </button>`;
            }).join("")}
          </div>
        ` : ""}
      </div>

      ${calTab === "month" ? `
        <div class="grid g-main-side">
          <div class="card" style="padding:14px">
            <div class="cal-grid">
              ${CAL_DOW_SHORT.map((dw) => `<div class="cal-dow">${dw}</div>`).join("")}
              ${cells.join("")}
            </div>
          </div>
          ${renderInspector()}
        </div>
      ` : calTab === "week" ? `
        <div class="grid g-main-side">
          <div class="card" style="padding:14px">
            ${renderWeekView()}
          </div>
          ${renderInspector()}
        </div>
      ` : calTab === "day" ? `
        <div class="grid g-main-side">
          <div class="card" style="padding:14px">
            ${renderDayView()}
          </div>
          ${renderInspector()}
        </div>
      ` : calTab === "agenda" ? `
        <div class="card">
          ${agenda.length
            ? agenda.map((ev) => `<div class="list-row">
                <div class="list-left">
                  <span class="num muted" style="min-width:86px;font-size:12px">${esc(ev.date)}</span>
                  <span style="width:9px;height:9px;border-radius:50%;background:${esc(ev.color)};flex-shrink:0"></span>
                  <div style="min-width:0">
                    <div class="list-title">${esc(ev.title)}</div>
                    <div class="list-sub">${esc(CAL_KIND_LABEL[ev.kind] || ev.kind)}${ev.subtitle ? ` • ${esc(ev.subtitle)}` : ""}</div>
                  </div>
                </div>
                ${ev.kind !== "external" ? `<button class="link-btn" data-nav="${esc(ev.nav === "schedule_work" ? "work_schedule" : ev.nav)}">Open →</button>` : `<span class="badge badge-blue" style="font-size:10px">Synced</span>`}
              </div>`).join("")
            : `<div class="empty-state">Nothing upcoming in the next 30 days matching your filters.</div>`}
        </div>
      ` : `
        <div class="grid g-2 mb-16">
          <div class="card">
            <div class="card-header">
              <div>
                <div class="card-title">Subscribe via iCloud / Google / Outlook / .ics URL</div>
                <div class="card-subtitle">Paste any private <code>.ics</code> or <code>webcal://</code> link — zero OAuth or API keys required!</div>
              </div>
            </div>
            <form id="cal-feed-add-form" class="form-grid">
              <div class="form-field">
                <label>Calendar Name</label>
                <input name="name" placeholder="e.g. Personal iCloud, School Canvas" required />
              </div>
              <div class="form-field">
                <label>Provider</label>
                <select name="provider">
                  <option value="icloud">iCloud Calendar</option>
                  <option value="google">Google Calendar</option>
                  <option value="outlook">Outlook / Microsoft 365</option>
                  <option value="canvas">Canvas / School LMS</option>
                  <option value="ical">Other .ics / webcal://</option>
                </select>
              </div>
              <div class="form-field full">
                <label>Private Feed URL (.ics or webcal://)</label>
                <input name="feed_url" placeholder="webcal://p123-caldav.icloud.com/... or https://calendar.google.com/calendar/ical/..." required />
              </div>
              <div class="form-field">
                <label>Color Tag</label>
                <input type="color" name="color_hex" value="#38bdf8" style="height:38px;padding:2px" />
              </div>
              <div class="form-field" style="align-self:end">
                <button type="submit" class="btn btn-primary">+ Add &amp; Sync Feed</button>
              </div>
            </form>
            <div class="muted mt-12" style="font-size:11.5px;line-height:1.5">
              • <strong>iCloud:</strong> iCloud.com → Calendar → Share icon → toggle <em>Public Calendar</em> → Copy Link.<br/>
              • <strong>Google:</strong> Calendar Settings → your calendar → <em>Secret address in iCal format</em>.<br/>
              • <strong>Canvas:</strong> Calendar → <em>Calendar Feed</em> link at bottom right.
            </div>
          </div>

          <div class="card">
            <div class="card-header">
              <div>
                <div class="card-title">Upload Local .ics Calendar File</div>
                <div class="card-subtitle">Import a one-time snapshot from Apple Calendar, Google, Outlook, or Thunderbird — 100% offline</div>
              </div>
            </div>
            <div class="dropzone" id="ics-dropzone" style="padding:28px;text-align:center;border:2px dashed var(--border);border-radius:12px;cursor:pointer">
              <div style="font-size:26px;margin-bottom:6px">📅</div>
              <div style="font-weight:700;margin-bottom:4px">Drop an .ics file here, or click to browse</div>
              <div class="muted" style="font-size:12px">Parses events &amp; recurring rules into your local SQLite Calendar &amp; My Day</div>
              <input type="file" id="ics-file-input" accept=".ics,text/calendar" class="hidden" />
            </div>
          </div>
        </div>

        <div class="card">
          <div class="card-header">
            <div class="card-title">Connected Calendars (${feeds.length})</div>
            ${feeds.some((f) => f.feed_url && f.is_enabled) ? `<button type="button" class="btn btn-ghost btn-sm" id="btn-cal-sync-all-2">↻ Sync All URLs</button>` : ""}
          </div>
          ${feeds.length
            ? `<div class="table-wrap"><table>
                <thead><tr><th>Calendar</th><th>Provider</th><th>Status</th><th class="right">Events</th><th>Last Synced</th><th></th></tr></thead>
                <tbody>
                  ${feeds.map((f) => `<tr>
                    <td>
                      <div style="display:flex;align-items:center;gap:8px">
                        <span style="width:9px;height:9px;border-radius:50%;background:${esc(f.color_hex || "#38bdf8")}"></span>
                        <strong>${esc(f.name)}</strong>
                        ${!f.is_enabled ? `<span class="badge badge-neutral">Paused</span>` : ""}
                      </div>
                      ${f.feed_url ? `<div class="muted" style="font-size:11px;max-width:340px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${esc(f.feed_url)}</div>` : `<div class="muted" style="font-size:11px">Uploaded .ics file</div>`}
                    </td>
                    <td><span class="badge badge-blue" style="text-transform:uppercase;font-size:10px">${esc(f.provider || "ical")}</span></td>
                    <td class="muted" style="font-size:12px">${esc(f.last_status || "Not synced yet")}</td>
                    <td class="right num"><strong>${f.event_count || 0}</strong></td>
                    <td class="muted num" style="font-size:11.5px">${esc((f.last_synced_at || "—").slice(0, 16))}</td>
                    <td class="right" style="white-space:nowrap">
                      ${f.feed_url ? `<button type="button" class="btn btn-ghost btn-sm" data-sync-cal-feed="${f.id}" style="margin-right:4px">↻ Sync</button>` : ""}
                      <button type="button" class="link-btn" data-toggle-cal-feed="${f.id}" style="margin-right:6px">${f.is_enabled ? "Hide" : "Show"}</button>
                      <button type="button" class="link-btn danger" data-del-cal-feed="${f.id}">×</button>
                    </td>
                  </tr>`).join("")}
                </tbody>
              </table></div>`
            : `<div class="empty-state">No external calendars added yet. Paste an iCloud/Google link above or drop an <code>.ics</code> file!</div>`}
        </div>
      `}
    `;
  }

  /* =====================================================
   * 0. COMPLETE OVERVIEW (Master Hub of Everything Enabled)
   * ===================================================== */
  function renderCompleteOverview(data) {
    const f = data.finance;
    const nw = f.net_worth;
    const cw = f.current_week;
    const tot = f.totals;
    const isPos = nw.delta >= 0;

    const hr = new Date().getHours();
    const greet = hr < 12 ? "Good morning" : hr < 18 ? "Good afternoon" : "Good evening";
    const activeModules = [
      ["Finance", "overview", "#00c805"],
      data.subscriptions ? ["Subs & Bills", "subscriptions", "#ec4899"] : null,
      data.work_schedule ? ["Work", "work_schedule", "#3b82f6"] : null,
      data.school ? ["School", "school", "#a78bfa"] : null,
      data.vehicles ? ["Vehicles", "vehicles", "#f5b942"] : null,
      data.wellness ? ["Wellness", "wellness", "#14b8a6"] : null,
      data.running ? ["Running", "running", "#ff5000"] : null,
      data.disc_golf ? ["Disc Golf", "disc_golf", "#84cc16"] : null,
      data.email_telemetry && data.email_telemetry.account_count > 0 ? ["Mail", "email", "#0ea5e9"] : null,
      data.routines_summary && data.routines_summary.active_count > 0 ? ["Routines", "routines", "#10b981"] : null,
    ].filter(Boolean);

    return `
      <div class="hub-banner">
        <div style="min-width:0">
          <div class="hub-greeting">${greet} — welcome to your hub</div>
          <div class="hub-sub">${esc(data.today)} • ${activeModules.length} active modules across finance, work, school, health &amp; hobbies</div>
          <div class="hub-pills">
            ${activeModules.map(([lbl, nav, col]) => `<button class="hub-pill" data-nav="${nav}"><span class="hub-dot" style="background:${col}"></span>${esc(lbl)}</button>`).join("")}
          </div>
        </div>
        <div class="hub-quick-actions">
          <button class="btn btn-primary btn-sm" data-nav="daily_checkin">✓ Daily Check-In</button>
          <button class="btn btn-ghost btn-sm" data-nav="my_day">☀ My Day</button>
          <button class="btn btn-ghost btn-sm" data-nav="email">✉ Mail${data.email_telemetry && data.email_telemetry.total_unread > 0 ? ` (${data.email_telemetry.total_unread})` : ""}</button>
          ${data.routines_summary && data.routines_summary.due_today > 0 ? `<button class="btn btn-ghost btn-sm" data-nav="routines">🔁 Routines (${data.routines_summary.completed_today}/${data.routines_summary.due_today})</button>` : ""}
          <button class="btn btn-ghost btn-sm" data-action="add-tx">+ Transaction</button>
          ${data.subscriptions ? `<button class="btn btn-ghost btn-sm" data-action="add-sub">+ Sub / Bill</button>` : ""}
          ${data.assignments ? `<button class="btn btn-ghost btn-sm" data-action="add-assignment">+ Assignment</button>` : ""}
        </div>
      </div>

      <div class="hub-zone-header finance">
        <span>💰 Finance &amp; Wealth Hub</span>
        <span style="display:flex;gap:8px">
          <button type="button" class="link-btn" data-nav="overview">Dashboard →</button>
          <button type="button" class="link-btn" data-nav="accounts">Accounts →</button>
        </span>
      </div>

      <div class="grid g-4 mb-16">
        <div class="kpi-card" style="cursor:pointer" data-nav="overview">
          <div class="kpi-label"><span>Net Worth</span><span class="badge ${isPos ? "badge-green" : "badge-red"}">${pct(nw.delta_pct, true)}</span></div>
          <div class="kpi-value num">${money(nw.current)}</div>
          <div class="kpi-meta">Cash ${money(tot.cash)} • Debt ${money(tot.debt)}</div>
        </div>
        <div class="kpi-card" style="cursor:pointer" data-nav="overview">
          <div class="kpi-label"><span>This Week Net</span><span class="badge badge-neutral">Weekly</span></div>
          <div class="kpi-value ${cw.net >= 0 ? "pos" : "neg"} num">${money(cw.net, true)}</div>
          <div class="kpi-meta">Pay ${money(cw.income)} • Spend ${money(cw.spending)}</div>
        </div>
        <div class="kpi-card" style="cursor:pointer" data-nav="accounts">
          <div class="kpi-label"><span>Credit &amp; BNPL</span></div>
          <div class="kpi-value neg num">${money(tot.credit_cards + tot.pay_in_4)}</div>
          <div class="kpi-meta">Util ${tot.credit_utilization}% • Pay in 4: ${money(tot.pay_in_4)}</div>
        </div>
        <div class="kpi-card" style="cursor:pointer" data-nav="accounts">
          <div class="kpi-label"><span>Safe to Spend</span></div>
          <div class="kpi-value num">${money(cw.safe_to_spend)}</div>
          <div class="kpi-meta">This week's remaining target</div>
        </div>
      </div>

      <div class="grid g-main-side mb-16">
        <div class="card-hero">
          <div class="card-header" style="margin-bottom:4px">
            <div>
              <div class="rh-eyebrow">Complete Overview • Wealth Pulse</div>
              <div class="rh-value" id="co-hero-val">${money(nw.current)}</div>
              <div class="rh-delta" id="co-hero-delta">
                <span class="${isPos ? "pos" : "neg"}">${money(nw.delta, true)} (${pct(nw.delta_pct, true)})</span>
                <span class="rh-delta-label">${esc(data.range)} • Hover to scrub</span>
              </div>
            </div>
            <button class="btn btn-ghost btn-sm" data-nav="overview">Finance Dashboard →</button>
          </div>
          <div class="chart-box"><canvas id="co-nw-chart"></canvas></div>
          ${timeframeTabs(data.range, isPos ? "" : "neg-active")}
        </div>

        <div class="card">
          <div class="card-header">
            <div class="card-title">Upcoming Bills &amp; Pay in 4</div>
            <button class="link-btn" data-nav="accounts">Pay / View →</button>
          </div>
          ${
            f.upcoming_bills.length
              ? f.upcoming_bills
                  .slice(0, 5)
                  .map(
                    (b) => `<div class="list-row">
                      <div>
                        <div class="list-title">${esc(b.name)}</div>
                        <div class="list-sub">${b.due_date ? `Due ${esc(b.due_date)}` : "Scheduled"} ${b.progress ? `• ${esc(b.progress)}` : ""}</div>
                      </div>
                      <div class="list-right">
                        <strong class="num">${money(b.amount)}</strong>
                        ${b.type === "pay_in_4" ? `<div><button class="link-btn" data-pay-installment="${b.id}">Pay</button></div>` : ""}
                      </div>
                    </div>`
                  )
                  .join("")
              : `<div class="muted" style="font-size:12.5px">No upcoming bills due!</div>`
          }
          ${f.spark_summary ? `<div class="mt-12" style="padding-top:10px;border-top:1px solid var(--border-subtle);display:flex;justify-content:space-between;font-size:12.5px"><span class="muted">⚡ Spark YTD</span><strong class="num pos">${money(f.spark_summary.gross_pay)} (${f.spark_summary.mileage.toFixed(0)} mi)</strong></div>` : ""}
          ${f.tax_snapshot ? `<div style="display:flex;justify-content:space-between;font-size:12.5px;margin-top:5px"><span class="muted">§ Est. Tax Balance</span><strong class="num ${f.tax_snapshot.federal_balance_owed > 0 ? "neg" : "pos"}">${f.tax_snapshot.federal_balance_owed > 0 ? `Owe ${money(f.tax_snapshot.federal_balance_owed)}` : `Refund ${money(Math.abs(f.tax_snapshot.federal_balance_owed))}`}</strong></div>` : ""}
        </div>
      </div>

      ${
        data.credit || data.subscriptions || data.goals
          ? `<div class="grid g-2 mb-16">
              ${
                data.credit
                  ? `<div class="card">
                      <div class="card-header">
                        <div class="card-title">★ Credit Monitoring</div>
                        <button class="link-btn" data-nav="credit">Details →</button>
                      </div>
                      <div style="display:flex;justify-content:space-between;align-items:baseline;margin-bottom:8px">
                        <div class="score-big" style="color:${esc(data.credit.summary.band_color)}">${data.credit.summary.avg_score ?? "—"}</div>
                        <span class="badge badge-neutral">${esc(data.credit.summary.band)} • Util ${data.credit.summary.live_util_pct}%</span>
                      </div>
                      <div style="display:flex;justify-content:space-between;font-size:12px" class="muted">
                        <span>EXP: <strong>${data.credit.bureaus.experian.score ?? "—"}</strong></span>
                        <span>EQ: <strong>${data.credit.bureaus.equifax.score ?? "—"}</strong></span>
                        <span>TU: <strong>${data.credit.bureaus.transunion.score ?? "—"}</strong></span>
                      </div>
                    </div>`
                  : ""
              }
              ${
                data.subscriptions
                  ? `<div class="card">
                      <div class="card-header">
                        <div class="card-title">↻ Subscriptions &amp; Auto-Bills</div>
                        <button class="link-btn" data-nav="subscriptions">Manage →</button>
                      </div>
                      <div style="display:flex;justify-content:space-between;font-size:12.5px;margin-bottom:8px">
                        <span class="muted">Monthly: <strong class="neg num">${money(data.subscriptions.summary.monthly_burn)}</strong></span>
                        <span class="muted">Next 7d: <strong>${money(data.subscriptions.summary.due_7d_total)}</strong> (${data.subscriptions.summary.due_7d_count})</span>
                      </div>
                      ${(data.subscriptions.upcoming || [])
                        .map(
                          (sb) => `<div class="list-row">
                            <div>
                              <div class="list-title"><span style="display:inline-block;width:7px;height:7px;border-radius:50%;background:${esc(sb.color_hex || "#ec4899")};margin-right:6px"></span>${esc(sb.name)}</div>
                              <div class="list-sub">${esc(sb.account_name)} • ${sb.auto_deduct ? "Auto-pay" : "Manual"}</div>
                            </div>
                            <div style="text-align:right">
                              <strong class="num">${money(sb.effective_charge)}</strong>
                              <div class="muted" style="font-size:11px">${sb.days_until < 0 ? `${Math.abs(sb.days_until)}d late` : sb.days_until === 0 ? "Today" : `in ${sb.days_until}d`}</div>
                            </div>
                          </div>`
                        )
                        .join("") || `<div class="muted" style="font-size:12.5px">No bills or renewals due in the next 14 days!</div>`}
                    </div>`
                  : ""
              }
              ${
                data.goals
                  ? `<div class="card">
                      <div class="card-header">
                        <div class="card-title">◎ Active Goals (${data.goals.summary.active_goals})</div>
                        <button class="link-btn" data-nav="goals">Goals →</button>
                      </div>
                      ${data.goals.goals
                        .slice(0, 4)
                        .map(
                          (g) => `<div style="margin-bottom:11px">
                            <div style="display:flex;justify-content:space-between;font-size:12.5px;margin-bottom:4px">
                              <span>${esc(g.icon)} <strong>${esc(g.name)}</strong></span>
                              <span class="num">${money(g.current_amount)} <span class="muted">/ ${money(g.target_amount)}</span></span>
                            </div>
                            <div class="progress-track" style="height:6px"><div class="progress-fill" style="width:${g.progress_pct}%;background:${esc(g.color || "#00c805")}"></div></div>
                          </div>`
                        )
                        .join("")}
                    </div>`
                  : ""
              }
            </div>`
          : ""
      }

      ${
        data.daily_checkin || data.my_day || data.assignments || data.work_schedule || data.school || data.vehicles || data.schedule || data.notes || data.disc_golf || data.wellness || data.running
          ? `<div class="hub-zone-header life">
              <span>🧭 School, Life &amp; Hobbies Hub</span>
              <span style="display:flex;gap:8px">
                <button type="button" class="link-btn" data-nav="my_day">My Day →</button>
                <button type="button" class="link-btn" data-nav="calendar">Calendar →</button>
              </span>
            </div>`
          : ""
      }

      ${
        data.assignments || data.work_schedule
          ? `<div class="grid g-2 mb-16">
              ${
                data.assignments
                  ? `<div class="kpi-card" style="cursor:pointer" data-nav="assignments">
                      <div class="kpi-label"><span>Assignments Due</span><span class="badge ${data.assignments.summary.overdue > 0 ? "badge-red" : "badge-blue"}">${data.assignments.summary.completion_pct}% done</span></div>
                      <div class="kpi-value ${data.assignments.summary.overdue > 0 ? "neg" : ""} num">${data.assignments.summary.due_this_week + data.assignments.summary.overdue}</div>
                      <div class="kpi-meta">${data.assignments.summary.overdue} overdue • ${data.assignments.summary.due_this_week} next 7d</div>
                    </div>`
                  : ""
              }
              ${
                data.work_schedule
                  ? `<div class="kpi-card" style="cursor:pointer" data-nav="work_schedule">
                      <div class="kpi-label"><span>Shifts This Week</span><span class="badge badge-green">${data.work_schedule.summary.this_week_hours}h</span></div>
                      <div class="kpi-value pos num">${money(data.work_schedule.summary.this_week_gross)}</div>
                      <div class="kpi-meta">Next 14d: ~${money(data.work_schedule.summary.next_14d_gross)}</div>
                    </div>`
                  : ""
              }
            </div>`
          : ""
      }

      <div class="grid g-2">
        ${
          data.daily_checkin || data.my_day
            ? `<div class="card">
                <div class="card-header">
                  <div class="card-title">☀ Today &amp; Check-In</div>
                  <button class="link-btn" data-nav="my_day">My Day →</button>
                </div>
                ${data.my_day ? `<div class="list-row"><span class="muted">Items left today</span><strong class="num ${data.my_day.summary.overdue_count > 0 ? "neg" : ""}">${data.my_day.summary.items_left}${data.my_day.summary.overdue_count ? ` (${data.my_day.summary.overdue_count} overdue)` : ""}</strong></div>` : ""}
                ${data.daily_checkin ? `<div class="list-row"><span class="muted">Check-In streak</span><strong class="pos num">${data.daily_checkin.streak_days}d (${data.daily_checkin.completion_pct}% today)</strong></div>` : ""}
                <div style="margin-top:10px"><button class="btn btn-primary btn-sm" data-nav="daily_checkin" style="width:100%;justify-content:center">✓ Open Daily Check-In</button></div>
              </div>`
            : ""
        }

        ${
          data.assignments
            ? `<div class="card">
                <div class="card-header">
                  <div class="card-title">☑ Upcoming Assignments</div>
                  <button class="link-btn" data-nav="assignments">All (${data.assignments.summary.open}) →</button>
                </div>
                ${
                  data.assignments.upcoming.length
                    ? data.assignments.upcoming
                        .map(
                          (a) => `<div class="list-row">
                            <div class="list-left">
                              <input type="checkbox" data-toggle-assign="${a.id}" style="width:16px;height:16px;accent-color:var(--green);cursor:pointer" />
                              <div style="min-width:0">
                                <div class="list-title">${esc(a.title)}</div>
                                <div class="list-sub">${esc(a.course_code)} • ${esc(a.priority)} priority</div>
                              </div>
                            </div>
                            <span class="badge ${a.is_overdue || a.days_left === 0 ? "badge-red" : a.days_left <= 3 ? "badge-amber" : "badge-neutral"}">
                              ${a.is_overdue ? `${Math.abs(a.days_left)}d late` : a.days_left === 0 ? "Today" : a.due_date ? esc(a.due_date.slice(5)) : "Soon"}
                            </span>
                          </div>`
                        )
                        .join("")
                    : `<div class="muted" style="font-size:12.5px">All caught up on assignments!</div>`
                }
              </div>`
            : ""
        }

        ${
          data.work_schedule
            ? `<div class="card">
                <div class="card-header">
                  <div class="card-title">◴ Next 7 Days Work Shifts</div>
                  <button class="link-btn" data-nav="work_schedule">Schedule →</button>
                </div>
                ${
                  data.work_schedule.next_shifts.length
                    ? data.work_schedule.next_shifts
                        .map(
                          (sh) => `<div class="list-row">
                            <div class="list-left">
                              <span style="width:9px;height:9px;border-radius:50%;background:${esc(sh.job_color)}"></span>
                              <div>
                                <div class="list-title">${esc(sh.job_name)} — ${esc(sh.day_name)} ${esc(sh.date.slice(5))}</div>
                                <div class="list-sub">${esc(sh.start_time)}–${esc(sh.end_time)} (${sh.hours}h)</div>
                              </div>
                            </div>
                            <strong class="num pos">${money(sh.est_gross)}</strong>
                          </div>`
                        )
                        .join("")
                    : `<div class="muted" style="font-size:12.5px">No shifts scheduled in the next 7 days.</div>`
                }
              </div>`
            : ""
        }

        ${
          data.school
            ? `<div class="card">
                <div class="card-header">
                  <div class="card-title">🎓 School Snapshot</div>
                  <button class="link-btn" data-nav="school">School →</button>
                </div>
                <div style="display:flex;justify-content:space-between;font-size:12.5px;margin-bottom:10px">
                  <span class="muted">GPA: <strong>${data.school.summary.cumulative_gpa !== null ? data.school.summary.cumulative_gpa.toFixed(2) : "—"}</strong></span>
                  <span class="muted">Grad Debt: <strong class="neg num">${money(data.school.summary.projected_graduation_debt)}</strong></span>
                </div>
                ${data.school.active_semesters
                  .map(
                    (s) => `<div class="list-row">
                      <div><div class="list-title">${esc(s.name)}</div><div class="list-sub">${s.credits} cr • ${esc(s.status)}</div></div>
                      <div class="list-right num"><div style="font-weight:700">${money(s.total_cost)}</div><div class="list-sub ${s.remaining_gap > 0 ? "neg" : "pos"}">${s.remaining_gap > 0 ? `Gap ${money(s.remaining_gap)}` : "Covered"}</div></div>
                    </div>`
                  )
                  .join("")}
              </div>`
            : ""
        }

        ${
          data.vehicles
            ? `<div class="card">
                <div class="card-header">
                  <div class="card-title">🚗 Garage &amp; Maintenance</div>
                  <button class="link-btn" data-nav="vehicles">Vehicles →</button>
                </div>
                ${
                  data.vehicles.alerts.length
                    ? data.vehicles.alerts
                        .map(
                          (a) => `<div class="list-row">
                            <div><div class="list-title">${esc(a.vehicle)} — ${esc(a.item)}</div><div class="list-sub">${a.miles_left !== null ? `${a.miles_left} mi left` : ""} ${a.days_left !== null ? `${a.days_left}d left` : ""}</div></div>
                            <span class="badge ${a.status === "overdue" ? "badge-red" : "badge-amber"}">${esc(a.status)}</span>
                          </div>`
                        )
                        .join("")
                    : `<div class="muted" style="font-size:12.5px">All vehicle maintenance is on track! (${data.vehicles.primary.map((v) => `${esc(v.name)}: ${Number(v.odometer).toLocaleString()} mi`).join(" • ")})</div>`
                }
              </div>`
            : ""
        }

        ${
          data.schedule
            ? `<div class="card">
                <div class="card-header">
                  <div class="card-title">◷ Upkeep &amp; Appointments</div>
                  <button class="link-btn" data-nav="schedule">Open →</button>
                </div>
                ${[
                  ...data.schedule.next_appointments.map(
                    (ap) => `<div class="list-row"><div><div class="list-title">${esc(ap.title)}</div><div class="list-sub">Appt • ${esc(ap.date)} ${esc(ap.time || "")}</div></div><span class="badge badge-blue">${ap.days_until === 0 ? "Today" : `${ap.days_until}d`}</span></div>`
                  ),
                  ...data.schedule.due_upkeep.slice(0, 3).map(
                    (u) => `<div class="list-row"><div><div class="list-title">${esc(u.title)}</div><div class="list-sub">Upkeep • ${esc(u.interval_label)}</div></div><span class="badge ${u.status === "overdue" ? "badge-red" : "badge-amber"}">${u.days_left < 0 ? `${Math.abs(u.days_left)}d late` : `${u.days_left}d`}</span></div>`
                  ),
                ].join("") || `<div class="muted" style="font-size:12.5px">Nothing pressing right now!</div>`}
              </div>`
            : ""
        }

        ${
          data.notes
            ? `<div class="card">
                <div class="card-header">
                  <div class="card-title">✎ Pinned &amp; Recent Notes (${data.notes.total_count})</div>
                  <button class="link-btn" data-nav="notes">Notes →</button>
                </div>
                ${data.notes.pinned
                  .map(
                    (n) => `<div class="list-row">
                      <div style="min-width:0"><div class="list-title">${n.is_pinned ? "📌 " : ""}${esc(n.title)}</div><div class="list-sub">${esc((n.content || "").replace(/\s+/g, " ").slice(0, 80))}</div></div>
                      ${n.account_name ? `<span class="badge badge-blue">${esc(n.account_name)}</span>` : ""}
                    </div>`
                  )
                  .join("")}
              </div>`
            : ""
        }

        ${
          data.disc_golf
            ? `<div class="card">
                <div class="card-header">
                  <div class="card-title">◎ Disc Golf Pulse</div>
                  <button class="link-btn" data-nav="disc_golf">Open →</button>
                </div>
                <div style="display:flex;justify-content:space-between;font-size:12.5px;margin-bottom:8px">
                  <span class="muted">Best: <strong>${data.disc_golf.summary.best_score} (${data.disc_golf.summary.best_to_par > 0 ? "+" : ""}${data.disc_golf.summary.best_to_par})</strong></span>
                  <span class="muted">Bag: <strong>${data.disc_golf.summary.discs_in_bag} discs</strong> • Aces: <strong>${data.disc_golf.summary.total_aces}</strong></span>
                </div>
                ${(data.disc_golf.recent_rounds || [])
                  .map(
                    (r) => `<div class="list-row">
                      <div><div class="list-title">${esc(r.course_name)}</div><div class="list-sub">${esc(r.date)} • ${r.scores.length} player(s)</div></div>
                      <strong class="num ${r.my_to_par <= 0 ? "pos" : ""}">${r.my_score ?? "—"} (${r.my_to_par > 0 ? "+" : ""}${r.my_to_par ?? 0})</strong>
                    </div>`
                  )
                  .join("")}
              </div>`
            : ""
        }

        ${
          data.wellness
            ? `<div class="card">
                <div class="card-header">
                  <div class="card-title">♥ Wellness Snapshot</div>
                  <button class="link-btn" data-nav="wellness">Open →</button>
                </div>
                <div style="display:flex;justify-content:space-between;font-size:12.5px;margin-bottom:8px">
                  <span class="muted">Streak: <strong class="pos">${data.wellness.summary.streak_days}d</strong></span>
                  <span class="muted">Week: <strong>${data.wellness.summary.week_workouts} workouts • ${data.wellness.summary.week_minutes}m</strong></span>
                </div>
                ${(data.wellness.recent_workouts || [])
                  .map(
                    (w) => `<div class="list-row">
                      <div><div class="list-title">${esc(w.title)}</div><div class="list-sub">${esc(w.date)} • ${esc(w.workout_type)}</div></div>
                      <strong class="num">${w.duration_mins}m</strong>
                    </div>`
                  )
                  .join("")}
              </div>`
            : ""
        }

        ${
          data.running
            ? `<div class="card">
                <div class="card-header">
                  <div class="card-title">🏃 Running Log</div>
                  <button class="link-btn" data-nav="running">Open →</button>
                </div>
                <div style="display:flex;justify-content:space-between;font-size:12.5px;margin-bottom:8px">
                  <span class="muted">Week: <strong style="color:#ff5000">${data.running.summary.week_miles} mi</strong> (${data.running.summary.week_runs})</span>
                  <span class="muted">YTD: <strong>${data.running.summary.ytd_miles} mi</strong> • Streak: <strong class="pos">${data.running.summary.weekly_streak}w</strong></span>
                </div>
                ${(data.running.recent_runs || [])
                  .map(
                    (r) => `<div class="list-row">
                      <div><div class="list-title">${r.has_gps ? "📍 " : ""}${esc(r.title)}</div><div class="list-sub">${esc(r.date)} • ${esc(r.pace_str)}</div></div>
                      <strong class="num">${r.distance_mi.toFixed(2)} mi</strong>
                    </div>`
                  )
                  .join("")}
              </div>`
            : ""
        }
      </div>
    `;
  }

  /* =====================================================
   * 16. DISC GOLF (Metrics, Multi-Player Rounds & My Bag)
   * ===================================================== */
  function renderDiscGolf(data, state) {
    const s = data.summary;
    const bag = data.bag_analytics;
    const tab = state.dgTab || "metrics";
    const bagFilter = state.dgBagFilter || "in_bag";
    const filteredDiscs = bagFilter === "all" ? data.discs : data.discs.filter((d) => d.status === bagFilter);
    const parTxt = (v) => (v === null || v === undefined ? "—" : v === 0 ? "E" : v > 0 ? `+${v}` : `${v}`);

    return `
      <div class="card mb-16">
        <div class="card-header" style="margin-bottom:0;flex-wrap:wrap">
          <div class="subtabs">
            <button class="subtab-btn ${tab === "metrics" ? "active" : ""}" data-dg-tab="metrics">Overview &amp; Metrics</button>
            <button class="subtab-btn ${tab === "rounds" ? "active" : ""}" data-dg-tab="rounds">Rounds &amp; Scores (${s.rounds_played})</button>
            <button class="subtab-btn ${tab === "pbs" ? "active" : ""}" data-dg-tab="pbs">Personal Bests</button>
            <button class="subtab-btn ${tab === "bag" ? "active" : ""}" data-dg-tab="bag">My Bag (${bag.in_bag_count})</button>
          </div>
          <div style="display:flex;gap:8px;flex-wrap:wrap">
            <button type="button" class="btn btn-ghost btn-sm" data-action="manage-dg-courses">📍 Courses (${(data.course_presets || []).length})</button>
            <button type="button" class="btn btn-ghost btn-sm" data-action="manage-dg-people">👥 People (${(data.saved_people || []).length})</button>
            <button type="button" class="btn btn-ghost btn-sm" data-goto-import="imp-sec-discgolf">⇪ Import</button>
            <button class="btn btn-ghost btn-sm" data-action="add-disc">+ Add Disc</button>
            <button class="btn btn-primary btn-sm" data-action="add-dg-round">+ Log Round</button>
          </div>
        </div>
      </div>

      <div class="grid g-4 mb-16">
        <div class="kpi-card">
          <div class="kpi-label"><span>Avg Round / To Par</span><span class="badge badge-neutral">${s.rounds_played} rounds</span></div>
          <div class="kpi-value num">${s.avg_score || "—"} <span style="font-size:15px;color:${s.avg_to_par <= 0 ? "var(--green)" : "var(--red)"}">${parTxt(s.avg_to_par)}</span></div>
          <div class="kpi-meta">${s.total_holes} holes • ${s.unique_courses} courses</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">Personal Best</div>
          <div class="kpi-value pos num">${s.best_score || "—"} <span style="font-size:15px">${parTxt(s.best_to_par)}</span></div>
          <div class="kpi-meta">Lower is better!</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">Birdies &amp; Aces</div>
          <div class="kpi-value pos num">${s.total_birdies} 🐦</div>
          <div class="kpi-meta">Aces: <strong>${s.total_aces}</strong> • OBs: ${s.total_obs}</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">My Bag</div>
          <div class="kpi-value num">${bag.in_bag_count} <span style="font-size:14px;color:var(--text-muted)">discs</span></div>
          <div class="kpi-meta">Avg ${bag.avg_weight_g}g • Est. ${money(bag.total_bag_value)}</div>
        </div>
      </div>

      ${
        tab === "metrics"
          ? `
        <div class="grid g-main-side mb-16">
          <div class="card-hero">
            <div class="card-header" style="margin-bottom:4px;flex-wrap:wrap;gap:8px">
              <div>
                <div class="rh-eyebrow">Score Trend (Lower = Better)</div>
                <div class="rh-value" id="dg-hero-val">${s.avg_score || "—"} avg</div>
                <div class="rh-delta" id="dg-hero-delta">
                  <span class="${s.avg_to_par <= 0 ? "pos" : "neg"}">${parTxt(s.avg_to_par)} avg to par</span>
                  <span class="rh-delta-label">Hover to inspect each round</span>
                </div>
              </div>
              ${chartTypePills("chart_type_disc_golf", "line")}
            </div>
            <div class="chart-box"><canvas id="dg-score-chart"></canvas></div>
          </div>

          <div class="card">
            <div class="card-header"><div class="card-title">Bag Category Mix</div></div>
            <div class="donut-wrap">
              <div>${PulseCharts.renderDonutSVG(bag.categories, 150, "IN BAG", `${bag.in_bag_count}`)}</div>
              <div class="donut-legend">
                ${bag.categories
                  .map(
                    (c, i) => `<div class="legend-item">
                      <span style="display:flex;align-items:center;gap:6px"><span class="legend-swatch" style="background:${PulseCharts.PALETTE[i % PulseCharts.PALETTE.length]}"></span>${esc(c.label)}</span>
                      <strong class="num">${c.value} (${c.pct}%)</strong>
                    </div>`
                  )
                  .join("")}
              </div>
            </div>
          </div>
        </div>

        <div class="grid g-2 mb-16">
          <div class="card">
            <div class="card-header"><div class="card-title">Player Leaderboard</div></div>
            <div class="table-wrap">
              <table>
                <thead><tr><th>Player</th><th class="right">Rounds</th><th class="right">Wins</th><th class="right">Avg</th><th class="right">Best</th><th class="right">Avg +/-</th><th class="right">Birdies</th></tr></thead>
                <tbody>
                  ${data.leaderboard
                    .map(
                      (p) => `<tr>
                        <td><strong>${esc(p.player)}</strong> ${p.is_me ? `<span class="badge badge-green">You</span>` : ""}</td>
                        <td class="right num">${p.rounds}</td>
                        <td class="right num">${p.wins}</td>
                        <td class="right num">${p.avg_score}</td>
                        <td class="right num pos">${p.best_score}</td>
                        <td class="right num ${p.avg_to_par <= 0 ? "pos" : "neg"}"><strong>${parTxt(p.avg_to_par)}</strong></td>
                        <td class="right num">${p.birdies}</td>
                      </tr>`
                    )
                    .join("")}
                </tbody>
              </table>
            </div>
          </div>

          <div class="card">
            <div class="card-header"><div class="card-title">Course Breakdown</div></div>
            <div class="table-wrap">
              <table>
                <thead><tr><th>Course</th><th class="right">Rounds</th><th class="right">Avg</th><th class="right">Best</th><th class="right">Avg +/-</th></tr></thead>
                <tbody>
                  ${data.courses
                    .map(
                      (c) => `<tr>
                        <td><strong>${esc(c.course)}</strong></td>
                        <td class="right num">${c.rounds}</td>
                        <td class="right num">${c.avg_score}</td>
                        <td class="right num pos">${c.best_score}</td>
                        <td class="right num ${c.avg_to_par <= 0 ? "pos" : "neg"}">${parTxt(c.avg_to_par)}</td>
                      </tr>`
                    )
                    .join("")}
                </tbody>
              </table>
            </div>
          </div>
        </div>

        <div class="grid g-2">
          <div class="card">
            <div class="card-header"><div class="card-title">Stability Balance (Turn + Fade)</div></div>
            ${bag.stability
              .map((st) => {
                const maxV = Math.max(1, bag.in_bag_count);
                const col = st.label.startsWith("Over") ? "danger" : st.label.startsWith("Under") ? "blue" : "";
                return `<div style="margin-bottom:10px">
                  <div style="display:flex;justify-content:space-between;font-size:13px;margin-bottom:4px"><span>${esc(st.label)}</span><strong class="num">${st.value} discs</strong></div>
                  <div class="progress-track"><div class="progress-fill ${col}" style="width:${(st.value / maxV) * 100}%"></div></div>
                </div>`;
              })
              .join("")}
          </div>

          <div class="card">
            <div class="card-header"><div class="card-title">Speed Distribution</div></div>
            ${bag.speed_buckets
              .map((sb) => {
                const maxV = Math.max(1, bag.in_bag_count);
                return `<div style="margin-bottom:10px">
                  <div style="display:flex;justify-content:space-between;font-size:13px;margin-bottom:4px"><span>${esc(sb.label)}</span><strong class="num">${sb.value} discs</strong></div>
                  <div class="progress-track"><div class="progress-fill purple" style="width:${(sb.value / maxV) * 100}%"></div></div>
                </div>`;
              })
              .join("")}
          </div>
        </div>
        `
          : tab === "rounds"
          ? `
        <div class="grid g-2">
          ${
            data.rounds.length
              ? data.rounds
                  .map((rd) => {
                    const hasHoles = rd.scores.some((sc) => (sc.hole_scores || "").trim().length > 0);
                    const parList = (rd.hole_pars || "").split(",").map((x) => parseInt(x.trim(), 10)).filter((n) => n > 0);
                    const hCount = Math.max(rd.holes_count || 0, ...rd.scores.map((sc) => (sc.hole_scores || "").split(",").filter((x) => x.trim()).length), 1);
                    const holeNums = Array.from({ length: hCount }, (_, i) => i + 1);
                    const parOf = (idx) => (idx < parList.length ? parList[idx] : 3);
                    const scoreCls = (val, par) => {
                      if (!val) return "";
                      if (val === 1) return "dg-sc-ace";
                      const d = val - par;
                      if (d <= -2) return "dg-sc-eagle";
                      if (d === -1) return "dg-sc-birdie";
                      if (d === 0) return "dg-sc-par";
                      if (d === 1) return "dg-sc-bogey";
                      return "dg-sc-dbl";
                    };
                    const scorecardHtml = hasHoles
                      ? `<details class="mt-12">
                          <summary class="link-btn" style="cursor:pointer;user-select:none">▦ View Hole-by-Hole Scorecard</summary>
                          <div class="dg-sc-wrap mt-12">
                            <table class="dg-sc-table">
                              <thead>
                                <tr>
                                  <th class="dg-sc-name">Hole</th>
                                  ${holeNums.map((n) => `<th class="muted num">${n}</th>`).join("")}
                                  ${hCount >= 18 ? `<th class="muted">Out</th><th class="muted">In</th>` : ""}
                                  <th>Tot</th>
                                  <th>+/-</th>
                                </tr>
                                <tr>
                                  <th class="dg-sc-name muted">Par</th>
                                  ${holeNums.map((_, i) => `<th class="muted num">${parOf(i)}</th>`).join("")}
                                  ${hCount >= 18 ? `<th class="muted num">${holeNums.slice(0, 9).reduce((a, _, i) => a + parOf(i), 0)}</th><th class="muted num">${holeNums.slice(9, 18).reduce((a, _, i) => a + parOf(i + 9), 0)}</th>` : ""}
                                  <th class="num">${rd.course_par}</th>
                                  <th></th>
                                </tr>
                              </thead>
                              <tbody>
                                ${rd.scores
                                  .map((sc) => {
                                    const vals = (sc.hole_scores || "").split(",").map((x) => parseInt(x.trim(), 10));
                                    const front = vals.slice(0, 9).reduce((a, b) => a + (b || 0), 0);
                                    const back = vals.slice(9, 18).reduce((a, b) => a + (b || 0), 0);
                                    return `<tr>
                                      <td class="dg-sc-name"><strong>${esc(sc.player_name)}</strong></td>
                                      ${holeNums.map((_, i) => {
                                        const v = vals[i];
                                        return `<td>${v ? `<span class="dg-sc-cell ${scoreCls(v, parOf(i))}">${v}</span>` : `<span class="muted">—</span>`}</td>`;
                                      }).join("")}
                                      ${hCount >= 18 ? `<td class="num muted">${front || "—"}</td><td class="num muted">${back || "—"}</td>` : ""}
                                      <td class="num"><strong>${sc.total_score}</strong></td>
                                      <td class="num ${sc.to_par <= 0 ? "pos" : "neg"}"><strong>${parTxt(sc.to_par)}</strong></td>
                                    </tr>`;
                                  })
                                  .join("")}
                              </tbody>
                            </table>
                          </div>
                        </details>`
                      : "";
                    return `<div class="card">
                      <div class="card-header">
                        <div>
                          <div class="card-title">${esc(rd.course_name)} <span class="muted" style="font-weight:400">• ${esc(rd.layout)}</span> ${hasHoles ? `<span class="badge badge-blue" style="font-size:10px;margin-left:4px">By Hole</span>` : ""}</div>
                          <div class="card-subtitle">${esc(rd.date)} • ${rd.holes_count} holes (Par ${rd.course_par})${rd.weather ? ` • ${esc(rd.weather)}` : ""}${rd.wind ? ` • Wind: ${esc(rd.wind)}` : ""}</div>
                        </div>
                        <div style="display:flex;gap:10px;align-items:center">
                          <button type="button" class="btn btn-ghost btn-sm" data-view-dg-round="${rd.id}">Details</button>
                          <button type="button" class="link-btn" data-edit-dg-round="${rd.id}">Edit</button>
                          <button type="button" class="link-btn danger" data-del-dg-round="${rd.id}">Del</button>
                        </div>
                      </div>
                      <div class="table-wrap">
                        <table>
                          <thead><tr><th>Player</th><th class="right">Score</th><th class="right">+/-</th><th class="right">Ace</th><th class="right">Bird</th><th class="right">Par</th><th class="right">Bog</th><th class="right">OB</th></tr></thead>
                          <tbody>
                            ${rd.scores
                              .map(
                                (sc, idx) => `<tr>
                                  <td><strong>${idx === 0 && rd.scores.length > 1 ? "🏆 " : ""}${esc(sc.player_name)}</strong> ${sc.is_me ? `<span class="badge badge-green">You</span>` : ""}</td>
                                  <td class="right num"><strong>${sc.total_score}</strong></td>
                                  <td class="right num ${sc.to_par <= 0 ? "pos" : "neg"}"><strong>${parTxt(sc.to_par)}</strong></td>
                                  <td class="right num">${sc.aces || 0}</td>
                                  <td class="right num">${sc.birdies || 0}</td>
                                  <td class="right num muted">${sc.pars || 0}</td>
                                  <td class="right num muted">${sc.bogeys || 0}</td>
                                  <td class="right num muted">${sc.ob_strokes || 0}</td>
                                </tr>`
                              )
                              .join("")}
                          </tbody>
                        </table>
                      </div>
                      ${scorecardHtml}
                      ${rd.notes ? `<div class="list-sub mt-12">${esc(rd.notes)}</div>` : ""}
                    </div>`;
                  })
                  .join("")
              : `<div class="card empty-state" style="grid-column:1/-1"><p>No rounds logged yet!</p><button class="btn btn-primary" data-action="add-dg-round">+ Log Your First Round</button></div>`
          }
        </div>
        `
          : tab === "pbs"
          ? `
        <div class="card mb-16">
          <div class="card-header" style="flex-wrap:wrap;gap:10px">
            <div>
              <div class="card-title">🏆 Disc Golf Personal Bests</div>
              <div class="card-subtitle">Auto-calculated from all logged &amp; UDisc-imported rounds — click <strong>Override</strong> on any card to set a historic personal best manually</div>
            </div>
          </div>
          <div class="grid g-3" style="gap:12px">
            ${(data.personal_bests || [])
              .map((pb) => {
                const badge = pb.is_override
                  ? `<span class="badge badge-amber" style="font-size:9.5px">Manual Override</span>`
                  : pb.display_value
                  ? `<span class="badge badge-green" style="font-size:9.5px">Auto</span>`
                  : `<span class="badge badge-neutral" style="font-size:9.5px">Unset</span>`;
                return `<div class="kpi-card" style="padding:14px;border-left:3px solid ${pb.is_override ? "#f5b942" : pb.display_value ? "var(--green)" : "var(--border)"}">
                  <div class="kpi-label" style="margin-bottom:4px"><span>${esc(pb.label)}</span>${badge}</div>
                  <div class="kpi-value num" style="font-size:22px;margin:2px 0">${pb.display_value ? esc(pb.display_value) : "—"}</div>
                  <div class="kpi-meta" style="min-height:16px">${pb.title ? `${esc(pb.title)}${pb.date ? ` • ${esc(pb.date)}` : ""}` : "Log rounds or set manually"}</div>
                  ${pb.is_override && pb.auto_label ? `<div class="muted" style="font-size:10.5px;margin-top:3px">Auto detected: ${esc(pb.auto_label)}</div>` : ""}
                  <div style="display:flex;gap:8px;margin-top:10px;align-items:center">
                    <button type="button" class="btn btn-ghost btn-sm" data-edit-pb="disc_golf:${esc(pb.key)}">${pb.is_override ? "Edit Override" : "Override"}</button>
                    ${pb.is_override && pb.override_id ? `<button type="button" class="link-btn danger" data-revert-pb="${pb.override_id}">Revert to Auto</button>` : ""}
                    ${pb.round_id ? `<button type="button" class="link-btn" data-view-dg-round="${pb.round_id}" style="margin-left:auto">Round →</button>` : ""}
                  </div>
                </div>`;
              })
              .join("")}
          </div>
        </div>

        <div class="card">
          <div class="card-header"><div class="card-title">Personal Bests by Course</div></div>
          ${(data.course_bests || []).length
            ? `<div class="table-wrap"><table>
                <thead><tr><th>Course</th><th class="right">Rounds</th><th class="right">Best Score</th><th class="right">Best +/-</th><th class="right">Avg Score</th><th class="right">Avg +/-</th></tr></thead>
                <tbody>
                  ${(data.course_bests || []).map((c) => `<tr>
                    <td><strong>${esc(c.course)}</strong></td>
                    <td class="right num">${c.rounds}</td>
                    <td class="right num pos"><strong>${c.best_score}</strong></td>
                    <td class="right num ${c.best_to_par <= 0 ? "pos" : "neg"}"><strong>${parTxt(c.best_to_par)}</strong></td>
                    <td class="right num muted">${c.avg_score}</td>
                    <td class="right num ${c.avg_to_par <= 0 ? "pos" : "neg"}">${parTxt(c.avg_to_par)}</td>
                  </tr>`).join("")}
                </tbody>
              </table></div>`
            : `<div class="empty-state">Log a round or import a UDisc CSV to unlock per-course personal bests.</div>`}
        </div>
        `
          : `
        <div class="card">
          <div class="filter-bar">
            ${[["in_bag", "In Bag"], ["backup", "Backup"], ["lost", "Lost"], ["all", "All Discs"]]
              .map(([v, l]) => `<button class="btn ${bagFilter === v ? "btn-primary" : "btn-ghost"} btn-sm" data-dg-bag-filter="${v}">${l}</button>`)
              .join("")}
          </div>
          <div class="grid g-3">
            ${
              filteredDiscs.length
                ? filteredDiscs
                    .map(
                      (d) => `<div class="card" style="padding:14px;background:var(--surface-2);border-left:4px solid ${esc(d.color_hex || "#3b82f6")}">
                        <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:8px">
                          <div>
                            <strong style="font-size:15px">${esc(d.name)}</strong>
                            <div class="list-sub">${esc(d.brand)} • ${esc(d.plastic || "—")}${d.weight_g ? ` • ${d.weight_g}g` : ""}</div>
                          </div>
                          <div style="white-space:nowrap">
                            <button class="link-btn" data-edit-disc="${d.id}">Edit</button>
                            <span class="muted"> · </span>
                            <button class="link-btn danger" data-del-disc="${d.id}">×</button>
                          </div>
                        </div>
                        <div style="display:flex;align-items:center;gap:8px;margin-top:10px;flex-wrap:wrap">
                          <span class="flight-pill">${d.speed} | ${d.glide} | ${d.turn} | ${d.fade}</span>
                          <span class="badge ${d.stability.startsWith("Over") ? "badge-red" : d.stability.startsWith("Under") ? "badge-blue" : "badge-green"}" ${d.stability_is_override ? `title="Manual override (flight numbers suggest ${esc(d.auto_stability || "")})"` : ""}>${esc(d.stability)}${d.stability_is_override ? " *" : ""}</span>
                          ${d.stability_is_override ? `<span class="badge badge-amber" style="font-size:9.5px">Override</span>` : ""}
                          ${d.aces > 0 ? `<span class="badge badge-amber">★ ${d.aces} Ace${d.aces === 1 ? "" : "s"}</span>` : ""}
                        </div>
                        <div class="list-sub mt-12" style="margin-top:8px">${esc(d.category.replace(/_/g, " "))} • ${esc(d.status.replace(/_/g, " "))}${d.notes ? ` • ${esc(d.notes)}` : ""}</div>
                      </div>`
                    )
                    .join("")
                : `<div class="muted" style="grid-column:1/-1;padding:20px">No discs in this filter.</div>`
            }
          </div>
        </div>
        `
      }
    `;
  }

  /* =====================================================
   * 17. WELLNESS (Workouts, Daily Metrics & Streaks)
   * ===================================================== */
  function renderWellness(data, state) {
    const s = data.summary;
    const tab = state.wellnessTab || "metrics";
    const metric = state.wellnessMetric || "weight";
    const td = data.today_daily || {};
    const medsDue = Array.isArray(data.meds_due_today) ? data.meds_due_today : [];
    const ms = data.meds_stats || {};

    const appleHealthCards = tab === "metrics" ? `
      <div class="card mb-16">
        <div class="card-header" style="flex-wrap:wrap;gap:8px">
          <div>
            <div class="card-title">♥ Health Summary <span class="badge badge-green">Today</span></div>
            <div class="card-subtitle">Organized like Apple Health — sleep, medications due today, activity, hydration, body &amp; mind.</div>
          </div>
          <div style="display:flex;gap:8px;flex-wrap:wrap">
            <button class="btn btn-ghost btn-sm" data-nav="medications">💊 Full Medications →</button>
            <button class="btn btn-ghost btn-sm" data-well-tab="workouts">💪 Workouts →</button>
          </div>
        </div>
        <div class="grid g-3">
          <div class="kpi-card" style="border-left:3px solid var(--purple, #a78bfa)">
            <div class="kpi-label"><span>😴 Sleep (last night)</span><span class="badge badge-neutral">Sleep</span></div>
            <div class="kpi-value num">${td.sleep_hours ? `${td.sleep_hours}h` : (s.avg_sleep ? `${s.avg_sleep}h avg` : "—")}</div>
            <div class="kpi-meta">${td.sleep_hours ? `30d avg: ${s.avg_sleep || "—"}h` : "Not logged today — tap Check-In"}</div>
          </div>
          <div class="kpi-card" style="border-left:3px solid var(--blue)">
            <div class="kpi-label"><span>Steps &amp; Activity</span><span class="badge badge-neutral">Activity</span></div>
            <div class="kpi-value num">${td.steps ? Number(td.steps).toLocaleString() : s.avg_steps.toLocaleString()}</div>
            <div class="kpi-meta">${s.week_workouts} workout(s) this week (${s.week_minutes}m)</div>
          </div>
          <div class="kpi-card" style="border-left:3px solid #06b6d4">
            <div class="kpi-label"><span>Hydration</span><span class="badge badge-neutral">Water</span></div>
            <div class="kpi-value num">${td.water_oz ? `${td.water_oz} oz` : `${s.avg_water_oz} oz`}</div>
            <div class="kpi-meta">${td.water_oz ? `30d avg: ${s.avg_water_oz} oz` : "30d average"}</div>
          </div>
          <div class="kpi-card" style="border-left:3px solid var(--amber)">
            <div class="kpi-label"><span>Body &amp; Weight</span><span class="badge badge-neutral">Body</span></div>
            <div class="kpi-value num">${s.latest_weight ? `${s.latest_weight} lb` : "—"}</div>
            <div class="kpi-meta ${s.weight_delta <= 0 ? "pos" : ""}">${s.weight_delta > 0 ? "+" : ""}${s.weight_delta} lb change</div>
          </div>
          <div class="kpi-card" style="border-left:3px solid var(--green)">
            <div class="kpi-label"><span>Mind &amp; Mood</span><span class="badge badge-neutral">Mood</span></div>
            <div class="kpi-value num">${td.mood ? `${td.mood}/5` : `${s.avg_mood}/5`}</div>
            <div class="kpi-meta">${td.energy ? `Energy ${td.energy}/5 • ` : ""}Streak: ${s.streak_days}d</div>
          </div>
          <div class="kpi-card" style="border-left:3px solid #f43f5e">
            <div class="kpi-label"><span>💊 Meds Due Today</span><span class="badge ${medsDue.length && ms.taken_today >= ms.total_due_today ? "badge-green" : "badge-amber"}">${ms.taken_today || 0}/${medsDue.length}</span></div>
            ${medsDue.length
              ? `<div style="display:flex;flex-direction:column;gap:4px;margin-top:6px">
                  ${medsDue.slice(0, 4).map((m) => `<div style="display:flex;justify-content:space-between;font-size:12px"><span>${esc(m.name)}${(m.dosage_display || m.dosage) ? ` <span class="muted">${esc(m.dosage_display || m.dosage)}</span>` : ""}</span><span class="badge ${m.status === "taken" ? "badge-green" : "badge-neutral"}" style="font-size:10px">${m.status === "taken" ? "Taken ✓" : "Due"}</span></div>`).join("")}
                </div>`
              : `<div class="muted" style="font-size:12px;margin-top:6px">No medications due today.</div>`}
            <div class="kpi-meta" style="margin-top:6px">${ms.as_needed_count ? `${ms.as_needed_count} as-needed in full Medications` : "Only meds scheduled for today appear here"}</div>
          </div>
        </div>
      </div>` : "";

    return `
      <div class="card mb-16">
        <div class="card-header" style="margin-bottom:0;flex-wrap:wrap">
          <div class="subtabs">
            <button class="subtab-btn ${tab === "metrics" ? "active" : ""}" data-well-tab="metrics">Health Summary</button>
            <button class="subtab-btn ${tab === "workouts" ? "active" : ""}" data-well-tab="workouts">Workouts &amp; Logs (${s.total_workouts})</button>
          </div>
          <div style="display:flex;gap:8px;flex-wrap:wrap">
            <button class="btn btn-ghost btn-sm" data-nav="medications">💊 Manage Medications</button>
            <button class="btn btn-primary btn-sm" data-action="add-workout">+ Log Workout</button>
          </div>
        </div>
      </div>

      ${appleHealthCards}

      ${
        tab === "metrics"
          ? `
        <div class="card-hero mb-16">
          <div class="card-header" style="flex-wrap:wrap;margin-bottom:4px">
            <div>
              <div class="rh-eyebrow">Daily Wellness Trend</div>
              <div class="rh-value" id="well-hero-val">${esc(metric === "weight" ? (s.latest_weight ? s.latest_weight + " lb" : "—") : metric === "sleep" ? s.avg_sleep + " hr" : metric === "steps" ? s.avg_steps.toLocaleString() : s.avg_water_oz + " oz")}</div>
              <div class="rh-delta" id="well-hero-delta"><span class="rh-delta-label">Hover to inspect daily values</span></div>
            </div>
            <div class="subtabs">
              ${[["weight", "Weight"], ["sleep", "Sleep"], ["steps", "Steps"], ["water", "Water"]]
                .map(([k, l]) => `<button class="subtab-btn ${metric === k ? "active" : ""}" data-well-metric="${k}">${l}</button>`)
                .join("")}
            </div>
          </div>
          <div class="chart-box"><canvas id="well-trend-chart"></canvas></div>
        </div>

        <div class="grid g-2">
          <div class="card">
            <div class="card-header" style="flex-wrap:wrap;gap:8px">
              <div class="card-title">Weekly Active Minutes (Last 8 Weeks)</div>
              ${chartTypePills("chart_type_wellness_minutes", "bar")}
            </div>
            <div class="chart-box">
              <canvas id="well-bars-chart"></canvas>
              <div class="chart-tooltip" id="well-bars-tip"></div>
            </div>
          </div>

          <div class="card">
            <div class="card-header"><div class="card-title">Workout Type Breakdown (Minutes)</div></div>
            <div class="donut-wrap">
              <div>${PulseCharts.renderDonutSVG(data.type_breakdown, 155, "MINS", `${data.type_breakdown.reduce((a, b) => a + b.value, 0)}`)}</div>
              <div class="donut-legend">
                ${data.type_breakdown
                  .map(
                    (t, i) => `<div class="legend-item">
                      <span style="display:flex;align-items:center;gap:6px"><span class="legend-swatch" style="background:${PulseCharts.PALETTE[i % PulseCharts.PALETTE.length]}"></span>${esc(t.label)} (${t.count})</span>
                      <strong class="num">${t.value}m</strong>
                    </div>`
                  )
                  .join("")}
              </div>
            </div>
          </div>
        </div>
        `
          : `
        <div class="card mb-16">
          <div class="card-header"><div class="card-title">Workouts History</div></div>
          <div class="table-wrap">
            <table>
              <thead><tr><th>Date</th><th>Workout</th><th>Type</th><th>Intensity</th><th class="right">Mins</th><th class="right">Cal</th><th class="right">Dist</th><th class="right">Mood</th><th></th></tr></thead>
              <tbody>
                ${data.workouts
                  .map(
                    (w) => `<tr style="cursor:pointer" data-view-workout="${w.id}">
                      <td class="muted num">${esc(w.date)}</td>
                      <td><strong>${esc(w.title)}</strong>${w.exercises ? `<div class="list-sub">${esc(w.exercises)}</div>` : ""}</td>
                      <td><span class="badge badge-neutral">${esc(w.workout_type.replace(/_/g, " "))}</span></td>
                      <td><span class="badge ${w.intensity === "max" || w.intensity === "high" ? "badge-red" : w.intensity === "moderate" ? "badge-amber" : "badge-green"}">${esc(w.intensity)}</span></td>
                      <td class="right num"><strong>${w.duration_mins}</strong></td>
                      <td class="right num muted">${w.calories || "—"}</td>
                      <td class="right num muted">${w.distance_mi ? `${w.distance_mi} mi` : "—"}</td>
                      <td class="right num">${w.mood_after ? `${w.mood_after}/5` : "—"}</td>
                      <td class="right" onclick="event.stopPropagation()"><button type="button" class="link-btn" data-view-workout="${w.id}" style="margin-right:6px">View</button><button class="link-btn danger" data-del-workout="${w.id}">×</button></td>
                    </tr>`
                  )
                  .join("")}
              </tbody>
            </table>
          </div>
        </div>

        <div class="card">
          <div class="card-header"><div class="card-title">Daily Check-In Logs</div></div>
          <div class="table-wrap">
            <table>
              <thead><tr><th>Date</th><th class="right">Weight</th><th class="right">Sleep</th><th class="right">Water</th><th class="right">Steps</th><th class="right">Energy</th><th class="right">Mood</th><th class="right">Soreness</th><th></th></tr></thead>
              <tbody>
                ${data.daily
                  .map(
                    (d) => `<tr>
                      <td class="muted num">${esc(d.date)}</td>
                      <td class="right num">${d.weight_lbs ? `${d.weight_lbs} lb` : "—"}</td>
                      <td class="right num">${d.sleep_hours ? `${d.sleep_hours}h` : "—"}</td>
                      <td class="right num">${d.water_oz ? `${d.water_oz} oz` : "—"}</td>
                      <td class="right num">${d.steps ? Number(d.steps).toLocaleString() : "—"}</td>
                      <td class="right num">${d.energy ? `${d.energy}/5` : "—"}</td>
                      <td class="right num">${d.mood ? `${d.mood}/5` : "—"}</td>
                      <td class="right num">${d.soreness ? `${d.soreness}/5` : "—"}</td>
                      <td class="right"><button class="link-btn danger" data-del-daily="${d.id}">×</button></td>
                    </tr>`
                  )
                  .join("")}
              </tbody>
            </table>
          </div>
        </div>
        `
      }
    `;
  }

  /* =====================================================
   * 18. RUNNING LOG (Offline Strava-Style + GPS Import)
   * ===================================================== */
  const RUN_TYPE_META = {
    easy: { label: "Easy", color: "#00c805" },
    long: { label: "Long", color: "#3b82f6" },
    tempo: { label: "Tempo", color: "#f5b942" },
    intervals: { label: "Intervals", color: "#ff5000" },
    race: { label: "Race", color: "#a78bfa" },
    trail: { label: "Trail", color: "#14b8a6" },
    recovery: { label: "Recovery", color: "#94a3b8" },
    treadmill: { label: "Treadmill", color: "#ec4899" },
  };

  function _fmtPaceJs(sec) {
    if (!sec || sec <= 0) return "—";
    const p = Math.round(sec);
    return `${Math.floor(p / 60)}:${String(p % 60).padStart(2, "0")}/mi`;
  }

  function _fmtDurJs(sec) {
    const s = Math.max(0, Math.round(sec || 0));
    const h = Math.floor(s / 3600);
    const m = Math.floor((s % 3600) / 60);
    const ss = s % 60;
    return h > 0 ? `${h}:${String(m).padStart(2, "0")}:${String(ss).padStart(2, "0")}` : `${m}:${String(ss).padStart(2, "0")}`;
  }

  function renderRunning(data, state) {
    const s = data.summary || {};
    const tab = state.runTab || "metrics";
    const tf = state.runTypeFilter || "";
    const prs = data.prs || {};
    const shoes = data.shoes || [];
    const activeShoes = shoes.filter((sh) => sh.status === "active");
    const runs = data.runs || [];
    const filteredRuns = tf ? runs.filter((r) => (r.run_type || "easy") === tf) : runs;
    const prev = state.runImportPreview;

    const prCards = [
      ["Fastest 1 Mile", prs.fastest_1mi],
      ["Est. Best 5K", prs.fastest_5k],
      ["Est. Best 10K", prs.fastest_10k],
      ["Longest Run", prs.longest_run],
      ["Most Elevation", prs.most_elev],
      ["Best Avg Pace", prs.fastest_avg_pace],
    ];
    if (prs.fastest_half) prCards.splice(3, 0, ["Est. Half Marathon", prs.fastest_half]);

    return `
      <div class="card mb-16">
        <div class="card-header" style="margin-bottom:0;flex-wrap:wrap;gap:10px">
          <div class="subtabs">
            <button class="subtab-btn ${tab === "metrics" ? "active" : ""}" data-run-tab="metrics">Overview &amp; Metrics</button>
            <button class="subtab-btn ${tab === "activities" ? "active" : ""}" data-run-tab="activities">Activities (${s.total_runs || 0})</button>
            <button class="subtab-btn ${tab === "pbs" ? "active" : ""}" data-run-tab="pbs">Personal Bests</button>
            <button class="subtab-btn ${tab === "shoes" ? "active" : ""}" data-run-tab="shoes">My Shoes (${shoes.length})</button>
          </div>
          <div style="display:flex;gap:8px;flex-wrap:wrap">
            ${data.garmin && data.garmin.connected ? `<button class="btn btn-ghost btn-sm" id="btn-garmin-sync-top">⟳ Sync Garmin</button>` : ""}
            <button type="button" class="btn btn-ghost btn-sm" data-action="manage-run-people">👥 Buddies (${(data.saved_people || []).length})</button>
            <button type="button" class="btn btn-ghost btn-sm" data-goto-import="imp-sec-running">⇪ Import</button>
            <button class="btn btn-ghost btn-sm" data-action="add-shoe">+ Add Shoe</button>
            <button class="btn btn-primary btn-sm" data-action="add-run">+ Log Run</button>
          </div>
        </div>
      </div>

      <div class="grid g-4 mb-16">
        <div class="kpi-card">
          <div class="kpi-label"><span>This Week</span><span class="badge" style="background:rgba(255,80,0,0.16);color:#ff5000">Streak ${s.weekly_streak || 0}w</span></div>
          <div class="kpi-value num" style="color:#ff5000">${s.week_miles || 0} <span style="font-size:14px;color:var(--text-muted)">mi</span></div>
          <div class="kpi-meta">${s.week_runs || 0} run(s) this week</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">Month / YTD Distance</div>
          <div class="kpi-value num">${s.month_miles || 0} <span style="font-size:14px;color:var(--text-muted)">mi</span></div>
          <div class="kpi-meta">YTD: ${s.ytd_miles || 0} mi (${s.ytd_runs || 0} runs)</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">Average Pace</div>
          <div class="kpi-value num">${esc(s.avg_pace_str || "—")}</div>
          <div class="kpi-meta">${s.avg_hr ? `Avg HR ${s.avg_hr} bpm` : "Log HR in Advanced mode"}${s.avg_cadence ? ` • ${s.avg_cadence} spm` : ""}</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">All-Time Total</div>
          <div class="kpi-value num">${s.total_miles || 0} <span style="font-size:14px;color:var(--text-muted)">mi</span></div>
          <div class="kpi-meta">${esc(s.total_duration_str || "0:00")} • ${Math.round(s.total_elevation_ft || 0).toLocaleString()} ft elev</div>
        </div>
      </div>

      ${
        tab === "metrics"
          ? `
        <div class="card mb-16">
            <div class="card-header">
              <div>
                <div class="card-title">Personal Records (Highlights)</div>
                <div class="card-subtitle">Click any PR card to inspect splits &amp; GPS, or view all 24 distances &amp; overrides on the Personal Bests page</div>
              </div>
              <button type="button" class="btn btn-ghost btn-sm" data-run-tab="pbs">All Personal Bests →</button>
            </div>
          <div class="grid g-3" style="gap:10px">
            ${prCards
              .map(
                ([lbl, pr]) => `
                <div class="kpi-card" style="padding:12px 14px;${pr && pr.run_id ? "cursor:pointer" : pr ? "" : "opacity:0.55"}" ${pr && pr.run_id ? `data-view-run="${pr.run_id}"` : ""}>
                  <div class="kpi-label" style="font-size:11px"><span>🏆 ${esc(lbl)}</span>${pr && pr.is_override ? `<span class="badge badge-amber" style="font-size:9px">Manual</span>` : ""}</div>
                  <div class="kpi-value num" style="font-size:20px;margin:2px 0">${pr ? esc(pr.label) : "—"}</div>
                  <div class="kpi-meta" style="font-size:11px">${pr ? `${esc(pr.date || "")}${pr.date && pr.title ? " • " : ""}${esc(pr.title || "")}` : "Not yet logged"}</div>
                </div>`
              )
              .join("")}
          </div>
        </div>

        <div class="grid g-2 mb-16">
          <div class="card">
            <div class="card-header" style="flex-wrap:wrap;gap:8px">
              <div><div class="card-title">Weekly Mileage (Last ${Number(data.weekly_weeks || (data.weekly_bars || []).length || 12)} Weeks)</div><div class="card-subtitle">Total miles per Monday–Sunday week (up to 1 year)</div></div>
              <div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap">
                <div class="chart-type-pills" role="group" aria-label="Weekly mileage range">
                  ${[[4, "4W"], [8, "8W"], [12, "12W"], [26, "26W"], [52, "1Y"]]
                    .map(([w, lbl]) => {
                      const curW = Number(data.weekly_weeks || (state && state.runWeeklyWeeks) || _chartPrefs.running_weekly_weeks || 12);
                      return `<button type="button" class="chart-type-btn ${curW === w ? "active" : ""}" data-run-weeks="${w}">${lbl}</button>`;
                    })
                    .join("")}
                </div>
                ${chartTypePills("chart_type_running_mileage", "bar")}
              </div>
            </div>
            <div class="chart-box" style="height:220px"><canvas id="chart-run-weekly"></canvas><div class="chart-tooltip" id="run-weekly-tip"></div></div>
          </div>
          <div class="card">
            <div class="card-header" style="flex-wrap:wrap;gap:8px">
              <div><div class="card-title">Pace Trend (Last 20 Runs ≥ 1 mi)</div><div class="card-subtitle">Lower line = faster pace (min/mi)</div></div>
              ${chartTypePills("chart_type_running_pace", "line")}
            </div>
            <div class="chart-box" style="height:220px"><canvas id="chart-run-pace"></canvas></div>
          </div>
        </div>

        <div class="grid g-2 mb-16">
          <div class="card">
            <div class="card-header">
              <div class="card-title">Monthly Mileage (Last 6 Months)</div>
            </div>
            <div class="chart-box" style="height:200px"><canvas id="chart-run-monthly"></canvas></div>
          </div>
          <div class="card">
            <div class="card-header">
              <div class="card-title">Mileage by Run Type</div>
            </div>
            ${
              (data.type_breakdown || []).length
                ? (data.type_breakdown || [])
                    .map((t) => {
                      const meta = RUN_TYPE_META[t.key] || { label: t.label, color: "#ff5000" };
                      return `<div style="margin-bottom:10px">
                        <div style="display:flex;justify-content:space-between;font-size:12.5px;margin-bottom:4px">
                          <span><span style="display:inline-block;width:8px;height:8px;border-radius:50%;background:${meta.color};margin-right:6px"></span><strong>${esc(meta.label)}</strong> <span class="muted">(${t.count} runs)</span></span>
                          <span class="num">${t.value} mi (${t.pct}%)</span>
                        </div>
                        <div class="progress-bar"><div class="progress-fill" style="width:${t.pct}%;background:${meta.color}"></div></div>
                      </div>`;
                    })
                    .join("")
                : `<div class="muted" style="font-size:13px">Log your first run to see your breakdown.</div>`
            }
          </div>
        </div>

        ${
          activeShoes.length
            ? `<div class="card">
                <div class="card-header">
                  <div class="card-title">Active Shoe Rotation</div>
                  <button class="link-btn" data-run-tab="shoes">Manage Shoes →</button>
                </div>
                <div class="grid g-2" style="gap:12px">
                  ${activeShoes
                    .map((sh) => {
                      const fillCol = sh.wear_pct >= 90 ? "var(--red)" : sh.wear_pct >= 70 ? "#f5b942" : esc(sh.color_hex || "#ff5000");
                      return `<div style="padding:12px;border:1px solid var(--border);border-radius:10px">
                        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px">
                          <div style="display:flex;align-items:center;gap:8px">
                            <span style="width:10px;height:10px;border-radius:50%;background:${esc(sh.color_hex || "#ff5000")}"></span>
                            <strong>${esc(sh.name)}</strong>
                          </div>
                          <span class="num muted" style="font-size:12px">${sh.total_miles} / ${sh.max_miles} mi</span>
                        </div>
                        <div class="progress-bar"><div class="progress-fill" style="width:${sh.wear_pct}%;background:${fillCol}"></div></div>
                        <div class="muted" style="font-size:11.5px;margin-top:5px">${sh.miles_left} mi left • ${sh.run_count} logged run(s)</div>
                      </div>`;
                    })
                    .join("")}
                </div>
              </div>`
            : ""
        }
        `
          : tab === "activities"
          ? `
        <div class="card">
          <div class="card-header" style="flex-wrap:wrap;gap:10px">
            <div>
              <div class="card-title">Activity Log (${filteredRuns.length})</div>
              <div class="card-subtitle">Click any run to inspect route map, elevation profile &amp; per-mile splits</div>
            </div>
            <div style="display:flex;gap:6px;flex-wrap:wrap">
              <button class="chip-btn ${!tf ? "active" : ""}" data-run-filter="">All</button>
              ${Object.entries(RUN_TYPE_META)
                .map(([k, m]) => `<button class="chip-btn ${tf === k ? "active" : ""}" data-run-filter="${k}">${esc(m.label)}</button>`)
                .join("")}
            </div>
          </div>
          ${
            filteredRuns.length
              ? `<div class="table-wrap">
                  <table>
                    <thead>
                      <tr>
                        <th>Date</th>
                        <th>Activity</th>
                        <th>Type</th>
                        <th class="right">Distance</th>
                        <th class="right">Time</th>
                        <th class="right">Pace</th>
                        <th class="right">Elev</th>
                        <th class="right">HR</th>
                        <th>Shoe</th>
                        <th></th>
                      </tr>
                    </thead>
                    <tbody>
                      ${filteredRuns
                        .map((r) => {
                          const meta = RUN_TYPE_META[r.run_type] || { label: r.run_type, color: "#94a3b8" };
                          const srcTag = r.source === "garmin_sync" ? "Garmin" : r.source === "gpx_import" ? "GPX" : r.source === "tcx_import" ? "TCX" : r.source === "manual_advanced" ? "Adv" : "Basic";
                          return `<tr style="cursor:pointer" data-view-run="${r.id}">
                            <td class="muted num" style="white-space:nowrap">${esc(r.date)}${r.start_time ? `<div style="font-size:10.5px">${esc(r.start_time)}</div>` : ""}</td>
                            <td>
                              <div style="font-weight:600">${r.has_gps ? `<span title="Includes GPS route">📍</span> ` : ""}${esc(r.title)}</div>
                              <div class="muted" style="font-size:11.5px">${esc(srcTag)}${r.location ? ` • ${esc(r.location)}` : ""}${r.surface && r.surface !== "road" ? ` • ${esc(r.surface)}` : ""}</div>
                            </td>
                            <td><span class="badge" style="background:${meta.color}22;color:${meta.color}">${esc(meta.label)}</span></td>
                            <td class="right num"><strong>${r.distance_mi.toFixed(2)}</strong> mi</td>
                            <td class="right num">${esc(r.duration_str)}</td>
                            <td class="right num" style="color:#ff5000;font-weight:600">${esc(r.pace_str)}</td>
                            <td class="right num muted">${r.elevation_gain_ft ? `${Math.round(r.elevation_gain_ft)} ft` : "—"}</td>
                            <td class="right num muted">${r.avg_hr ? `${r.avg_hr}` : "—"}</td>
                            <td style="white-space:nowrap;font-size:12px">${r.shoe_name ? `<span style="display:inline-block;width:7px;height:7px;border-radius:50%;background:${esc(r.shoe_color)};margin-right:5px"></span>${esc(r.shoe_name)}` : `<span class="muted">—</span>`}</td>
                            <td class="right" style="white-space:nowrap" onclick="event.stopPropagation()">
                              <button class="link-btn" data-edit-run="${r.id}" style="margin-right:6px">Edit</button>
                              <button class="link-btn danger" data-del-run="${r.id}">×</button>
                            </td>
                          </tr>`;
                        })
                        .join("")}
                    </tbody>
                  </table>
                </div>`
              : `<div class="empty-state">No runs logged${tf ? ` for type "${esc(tf)}"` : ""} yet. Hit <strong>+ Log Run</strong> or <strong>Import GPX/TCX</strong> to get started!</div>`
          }
        </div>
        `
          : tab === "pbs"
          ? `
        <div class="card mb-16">
          <div class="card-header" style="flex-wrap:wrap;gap:10px">
            <div>
              <div class="card-title">👟 Shoe Usage &amp; Wear Bars</div>
              <div class="card-subtitle">Track miles remaining before cushioning wears out across your shoe rotation</div>
            </div>
            <button class="btn btn-ghost btn-sm" data-run-tab="shoes">Manage Shoes →</button>
          </div>
          ${shoes.length
            ? `<div style="display:grid;gap:12px">
                ${shoes.map((sh) => {
                  const fillCol = sh.status === "retired" ? "var(--text-muted)" : sh.wear_pct >= 90 ? "var(--red)" : sh.wear_pct >= 70 ? "#f5b942" : esc(sh.color_hex || "#ff5000");
                  return `<div>
                    <div style="display:flex;justify-content:space-between;align-items:center;font-size:13px;margin-bottom:5px;flex-wrap:wrap;gap:6px">
                      <span style="display:flex;align-items:center;gap:8px">
                        <span style="width:10px;height:10px;border-radius:50%;background:${esc(sh.color_hex || "#ff5000")}"></span>
                        <strong>${esc(sh.name)}</strong>
                        ${sh.status === "retired" ? `<span class="badge badge-neutral" style="font-size:9.5px">Retired</span>` : ""}
                        <span class="muted" style="font-size:11.5px">${sh.run_count} run(s)</span>
                      </span>
                      <span class="num"><strong>${sh.total_miles}</strong> / ${sh.max_miles} mi <span class="muted">(${sh.wear_pct}% • ${sh.miles_left} mi left)</span></span>
                    </div>
                    <div class="progress-bar" style="height:10px"><div class="progress-fill" style="width:${Math.min(100, sh.wear_pct)}%;background:${fillCol}"></div></div>
                  </div>`;
                }).join("")}
              </div>`
            : `<div class="muted" style="font-size:13px">No shoes added yet. <button type="button" class="link-btn" data-action="add-shoe">+ Add your first shoe</button></div>`}
        </div>

        ${[
          ["speed", "⚡ Speed & Sprint (400m – 1 Mile)"],
          ["middle", "🔥 Middle Distance (2K – 2 Mile)"],
          ["distance", "🛣 Road & Distance (5K – 10 Mile)"],
          ["endurance", "🏔 Endurance & Ultras (Half – 50K)"],
          ["volume", "📈 Volume & Effort Records"],
        ].map(([grpKey, grpTitle]) => {
          const items = (data.personal_bests || []).filter((x) => x.group === grpKey);
          if (!items.length) return "";
          return `<div class="card mb-16">
            <div class="card-header">
              <div class="card-title">${grpTitle}</div>
              <span class="muted" style="font-size:11.5px">Click <strong>Override</strong> on any record to correct or log a historic race PR</span>
            </div>
            <div class="grid g-3" style="gap:10px">
              ${items.map((pb) => {
                const badge = pb.is_override
                  ? `<span class="badge badge-amber" style="font-size:9.5px">Manual</span>`
                  : pb.source_kind === "exact"
                  ? `<span class="badge badge-green" style="font-size:9.5px">Exact</span>`
                  : pb.source_kind === "est"
                  ? `<span class="badge badge-blue" style="font-size:9.5px">Est./GPS</span>`
                  : `<span class="badge badge-neutral" style="font-size:9.5px">Unset</span>`;
                return `<div class="kpi-card" style="padding:13px;border-left:3px solid ${pb.is_override ? "#f5b942" : pb.display_value ? "#ff5000" : "var(--border)"}">
                  <div class="kpi-label" style="margin-bottom:3px"><span>${esc(pb.label)}</span>${badge}</div>
                  <div class="kpi-value num" style="font-size:21px;margin:2px 0">${pb.display_value ? esc(pb.display_value) : "—"}</div>
                  <div class="kpi-meta" style="min-height:16px">
                    ${pb.pace_str ? `<strong style="color:#ff5000">${esc(pb.pace_str)}</strong>${pb.date ? ` • ` : ""}` : ""}${pb.date ? esc(pb.date) : ""}${pb.title ? ` • ${esc(pb.title)}` : (!pb.display_value ? "No run logged yet" : "")}
                  </div>
                  ${pb.is_override && pb.auto_label ? `<div class="muted" style="font-size:10.5px;margin-top:3px">Auto detected: ${esc(pb.auto_label)}</div>` : ""}
                  <div style="display:flex;gap:8px;margin-top:9px;align-items:center">
                    <button type="button" class="btn btn-ghost btn-sm" data-edit-pb="running:${esc(pb.key)}">${pb.is_override ? "Edit" : "Override"}</button>
                    ${pb.is_override && pb.override_id ? `<button type="button" class="link-btn danger" data-revert-pb="${pb.override_id}">Revert</button>` : ""}
                    ${pb.run_id ? `<button type="button" class="link-btn" data-view-run="${pb.run_id}" style="margin-left:auto">Run →</button>` : ""}
                  </div>
                </div>`;
              }).join("")}
            </div>
          </div>`;
        }).join("")}
        `
          : tab === "import"
          ? `
        ${(() => {
          const g = data.garmin || {};
          const mfa = state.garminMfaPending;
          const badge = !g.installed
            ? `<span class="badge badge-amber">Optional package not installed</span>`
            : g.connected
            ? `<span class="badge badge-green">Connected${g.email ? ` • ${esc(g.email)}` : ""}</span>`
            : `<span class="badge badge-neutral">Not connected</span>`;

          if (!g.installed) {
            return `
            <div class="card mb-16">
              <div class="card-header">
                <div>
                  <div class="card-title">⌚ Garmin Connect Direct Sync (Auto-Daily + Manual)</div>
                  <div class="card-subtitle">Pulls runs (full GPS routes, HR, cadence, splits) &amp; optional daily steps/sleep straight from Garmin Connect</div>
                </div>
                ${badge}
              </div>
              <div style="padding:14px;border-radius:10px;border:1px solid var(--border);font-size:13px;line-height:1.55">
                <p style="margin:0 0 8px">To keep the app zero-dependency by default, Garmin direct sync uses the optional <code>garminconnect</code> Python library.</p>
                <p style="margin:0 0 8px"><strong>Windows:</strong> Double-click <code>setup-garmin.bat</code> in your app folder, or run:</p>
                <pre style="margin:0 0 10px;padding:10px 12px;border-radius:8px;background:rgba(255,255,255,0.04);overflow-x:auto"><code>${esc(g.install_cmd || "py -3 -m pip install garminconnect")}</code></pre>
                <p style="margin:0" class="muted"><strong>Linux/macOS:</strong> Run <code>./setup-garmin.sh</code> or <code>python3 -m pip install garminconnect</code>, then restart the app. Manual GPX/TCX import below works offline with zero extra installs.</p>
              </div>
            </div>`;
          }

          if (!g.connected) {
            return `
            <div class="card mb-16">
              <div class="card-header">
                <div>
                  <div class="card-title">⌚ Garmin Connect Direct Sync</div>
                  <div class="card-subtitle">Sign in once to save a local OAuth token in <code>data/garmin_tokens/</code> (your password is never saved)</div>
                </div>
                ${badge}
              </div>
              <form id="garmin-connect-form" class="form-grid">
                <div class="form-field"><label>Garmin Connect Email</label><input name="email" type="email" value="${esc(mfa ? mfa.email : (g.email || ""))}" placeholder="you@example.com" required /></div>
                <div class="form-field"><label>Password ${mfa ? "(leave blank for MFA step)" : ""}</label><input name="password" type="password" ${mfa ? "" : "required"} placeholder="Used once for OAuth token" /></div>
                ${
                  mfa
                    ? `<div class="form-field full">
                        <div style="padding:10px 12px;border-radius:8px;background:rgba(245,185,66,0.14);border:1px solid #f5b942;margin-bottom:8px;font-size:12.5px">${esc(mfa.message)}</div>
                        <label>2-Step Verification (MFA) Code</label>
                        <input name="mfa_code" placeholder="Enter 6-digit code from email / authenticator" required />
                      </div>`
                    : ""
                }
                <div class="form-field full" style="display:flex;justify-content:flex-end;gap:8px">
                  ${mfa ? `<button type="button" class="btn btn-ghost btn-sm" id="btn-garmin-cancel-mfa">Cancel</button>` : ""}
                  <button type="submit" class="btn btn-primary">${mfa ? "Verify &amp; Connect" : "Connect Garmin Account"}</button>
                </div>
              </form>
            </div>`;
          }

          return `
          <div class="card mb-16">
            <div class="card-header" style="flex-wrap:wrap;gap:10px">
              <div>
                <div class="card-title">⌚ Garmin Connect Direct Sync</div>
                <div class="card-subtitle">${g.last_sync_at ? `Last sync: ${esc(g.last_sync_at)} • ${esc(g.last_status || "OK")}` : esc(g.last_status || "Ready to sync")}</div>
              </div>
              <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap">
                ${badge}
                <button class="btn btn-primary btn-sm" id="btn-garmin-sync-now">⟳ Sync Garmin Now</button>
                <button class="btn btn-ghost btn-sm danger" id="btn-garmin-disconnect">Disconnect</button>
              </div>
            </div>
            <div class="form-grid" style="align-items:end">
              <div class="form-field">
                <label style="display:flex;align-items:center;gap:8px;cursor:pointer">
                  <input type="checkbox" id="garmin-opt-auto" ${g.auto_sync ? "checked" : ""} style="width:16px;height:16px;accent-color:#ff5000" />
                  <span><strong>Auto-sync once per day</strong> (in background)</span>
                </label>
              </div>
              <div class="form-field">
                <label style="display:flex;align-items:center;gap:8px;cursor:pointer">
                  <input type="checkbox" id="garmin-opt-wellness" ${g.sync_wellness ? "checked" : ""} style="width:16px;height:16px;accent-color:#00c805" />
                  <span>Sync daily <strong>steps &amp; sleep</strong> to Wellness</span>
                </label>
              </div>
              <div class="form-field">
                <label>Sync Lookback Window</label>
                <select class="select" id="garmin-opt-days">
                  ${[7, 14, 30, 60, 90].map((d) => `<option value="${d}" ${Number(g.lookback_days || 14) === d ? "selected" : ""}>Last ${d} days</option>`).join("")}
                </select>
              </div>
              <div class="form-field">
                <label>Default Shoe for Synced Runs</label>
                <select class="select" id="garmin-opt-shoe">
                  <option value="">— None —</option>
                  ${activeShoes.map((sh) => `<option value="${sh.id}" ${String(g.default_shoe_id || "") === String(sh.id) ? "selected" : ""}>${esc(sh.name)}</option>`).join("")}
                </select>
              </div>
            </div>
          </div>`;
        })()}

        <div class="card mb-16">
          <div class="card-header">
            <div>
              <div class="card-title">Import Garmin / GPS Activity (.GPX or .TCX)</div>
              <div class="card-subtitle">Parsed 100% locally offline — extracts route map, elevation gain, HR, cadence, calories &amp; per-mile splits</div>
            </div>
          </div>
          <div class="dropzone" id="gps-dropzone" style="padding:32px;text-align:center;border:2px dashed var(--border);border-radius:12px;cursor:pointer">
            <div style="font-size:28px;margin-bottom:8px">📍</div>
            <div style="font-weight:600;margin-bottom:4px">Drop a .GPX or .TCX file here, or click to browse</div>
            <div class="muted" style="font-size:12px">Works with Garmin Connect, Strava export, Apple Health GPX, Coros, Suunto, etc.</div>
            <div class="muted" style="font-size:11.5px;margin-top:8px">Have a Garmin <code>.FIT</code> file? In Garmin Connect web, open the run → gear icon → <strong>Export to GPX</strong> or <strong>Export to TCX</strong>.</div>
            <input type="file" id="gps-file-input" accept=".gpx,.tcx,.fit,.xml" style="display:none" />
          </div>
        </div>

        ${
          prev
            ? `
          <div class="card">
            <div class="card-header">
              <div>
                <div class="card-title">Preview: ${esc(prev.filename)}</div>
                <div class="card-subtitle">${prev.points_parsed} GPS trackpoints parsed • Source: ${esc(prev.source.toUpperCase())}</div>
              </div>
              <button class="btn btn-ghost btn-sm" id="btn-cancel-gps-import">Clear</button>
            </div>
            ${
              prev.is_duplicate
                ? `<div style="padding:10px 12px;border-radius:8px;background:rgba(245,185,66,0.14);border:1px solid #f5b942;margin-bottom:14px;font-size:12.5px">
                    <strong>⚠ Duplicate detected:</strong> Already saved as "${esc(prev.duplicate_info?.title)}" on ${esc(prev.duplicate_info?.date)}.
                    <label style="margin-left:10px;cursor:pointer"><input type="checkbox" id="gps-allow-dup" /> Import anyway</label>
                  </div>`
                : ""
            }
            <div class="grid g-4 mb-16" style="gap:10px">
              <div class="kpi-card" style="padding:10px 12px"><div class="kpi-label">Distance</div><div class="kpi-value num" style="font-size:19px">${prev.distance_mi.toFixed(2)} mi</div></div>
              <div class="kpi-card" style="padding:10px 12px"><div class="kpi-label">Moving Time</div><div class="kpi-value num" style="font-size:19px">${_fmtDurJs(prev.duration_sec)}</div></div>
              <div class="kpi-card" style="padding:10px 12px"><div class="kpi-label">Avg Pace</div><div class="kpi-value num" style="font-size:19px;color:#ff5000">${_fmtPaceJs(prev.pace_sec_per_mi)}</div></div>
              <div class="kpi-card" style="padding:10px 12px"><div class="kpi-label">Elev / HR / Cad</div><div class="kpi-value num" style="font-size:16px">${Math.round(prev.elevation_gain_ft || 0)} ft${prev.avg_hr ? ` • ${prev.avg_hr} bpm` : ""}</div></div>
            </div>
            <div class="telemetry-panel">
              <div class="telemetry-hdr">
                <div>
                  <div class="telemetry-title">Offline GPS Route Map</div>
                  <div class="telemetry-sub">Scroll to zoom • Drag to pan • Double-click to reset</div>
                </div>
                <div class="chart-type-pills" id="import-map-color-pills">
                  <button type="button" class="chart-type-btn active" data-imp-map-mode="route">Route</button>
                  <button type="button" class="chart-type-btn" data-imp-map-mode="pace">Pace</button>
                  <button type="button" class="chart-type-btn" data-imp-map-mode="elev">Elev</button>
                  <button type="button" class="chart-type-btn" data-imp-map-mode="hr">HR</button>
                </div>
              </div>
              <div class="chart-box" style="height:320px"><canvas id="chart-run-import-map"></canvas></div>
            </div>
            <div class="telemetry-panel">
              <div class="telemetry-hdr">
                <div>
                  <div class="telemetry-title">Elevation Profile (ft)</div>
                  <div class="telemetry-sub">Synced with GPS route • Scroll to zoom • Drag to pan</div>
                </div>
              </div>
              <div class="chart-box" style="height:220px"><canvas id="chart-run-import-elev"></canvas></div>
            </div>
            <form id="gps-commit-form">
              <div class="form-grid">
                <div class="form-row"><label>Title</label><input class="input" name="title" value="${esc(prev.title)}" required /></div>
                <div class="form-row"><label>Date</label><input class="input" type="date" name="date" value="${esc(prev.date)}" required /></div>
                <div class="form-row"><label>Run Type</label>
                  <select class="select" name="run_type">
                    ${Object.entries(RUN_TYPE_META).map(([k, m]) => `<option value="${k}" ${prev.run_type === k ? "selected" : ""}>${esc(m.label)}</option>`).join("")}
                  </select>
                </div>
                <div class="form-row"><label>Shoe</label>
                  <select class="select" name="shoe_id">
                    <option value="">— None —</option>
                    ${activeShoes.map((sh) => `<option value="${sh.id}">${esc(sh.name)}</option>`).join("")}
                  </select>
                </div>
                <div class="form-row"><label>Surface</label>
                  <select class="select" name="surface">
                    <option value="road">Road</option><option value="trail">Trail</option><option value="track">Track</option><option value="treadmill">Treadmill</option><option value="mixed">Mixed</option>
                  </select>
                </div>
                <div class="form-row"><label>Location</label><input class="input" name="location" placeholder="Park, trail, neighborhood..." /></div>
                <div class="form-row"><label>Weather</label><input class="input" name="weather" placeholder="e.g. 64°F Sunny" /></div>
                <div class="form-row"><label>Effort RPE (1–10)</label><input class="input" type="number" min="1" max="10" name="effort_rpe" /></div>
              </div>
              <div class="form-row" style="margin-top:8px"><label>Notes</label><textarea class="input" name="notes" rows="2" placeholder="How did it feel?"></textarea></div>
              <div style="display:flex;justify-content:flex-end;gap:8px;margin-top:14px">
                <button type="submit" class="btn btn-primary">Save Run to Log</button>
              </div>
            </form>
            ${
              (prev.splits || []).length
                ? `<div style="margin-top:16px">
                    <div style="font-size:12.5px;font-weight:600;margin-bottom:8px">Detected Per-Mile Splits (${prev.splits.length})</div>
                    <div class="table-wrap">
                      <table>
                        <thead><tr><th>Mile</th><th class="right">Dist</th><th class="right">Pace</th><th class="right">Elev Δ</th><th class="right">Avg HR</th></tr></thead>
                        <tbody>
                          ${prev.splits
                            .map(
                              (sp) => `<tr>
                                <td class="num">Mi ${sp.mile}</td>
                                <td class="right num">${sp.distance_mi} mi</td>
                                <td class="right num" style="color:#ff5000;font-weight:600">${_fmtPaceJs(sp.pace_sec)}</td>
                                <td class="right num muted">${sp.elev_ft > 0 ? "+" : ""}${Math.round(sp.elev_ft || 0)} ft</td>
                                <td class="right num muted">${sp.avg_hr ? `${sp.avg_hr} bpm` : "—"}</td>
                              </tr>`
                            )
                            .join("")}
                        </tbody>
                      </table>
                    </div>
                  </div>`
                : ""
            }
          </div>`
            : ""
        }
        `
          : `
        <div class="card">
          <div class="card-header">
            <div><div class="card-title">My Running Shoes (${shoes.length})</div><div class="card-subtitle">Mileage automatically updates every time you log or import a run assigned to a shoe</div></div>
            <button class="btn btn-primary btn-sm" data-action="add-shoe">+ Add Shoe</button>
          </div>
          ${
            shoes.length
              ? `<div class="grid g-2" style="gap:14px">
                  ${shoes
                    .map((sh) => {
                      const fillCol = sh.status === "retired" ? "var(--text-muted)" : sh.wear_pct >= 90 ? "var(--red)" : sh.wear_pct >= 70 ? "#f5b942" : esc(sh.color_hex || "#ff5000");
                      return `<div style="padding:16px;border:1px solid var(--border);border-radius:12px;${sh.status === "retired" ? "opacity:0.65" : ""}">
                        <div style="display:flex;justify-content:space-between;align-items:flex-start;margin-bottom:8px">
                          <div>
                            <div style="display:flex;align-items:center;gap:8px;font-weight:700;font-size:15px">
                              <span style="width:11px;height:11px;border-radius:50%;background:${esc(sh.color_hex || "#ff5000")}"></span>
                              ${esc(sh.name)}
                            </div>
                            <div class="muted" style="font-size:12px">${esc(sh.brand || "Running shoe")} • ${sh.status === "retired" ? "Retired" : "Active"}</div>
                          </div>
                          <span class="badge ${sh.status === "retired" ? "badge-neutral" : sh.wear_pct >= 90 ? "badge-red" : sh.wear_pct >= 70 ? "badge-amber" : "badge-green"}">${sh.wear_pct}%</span>
                        </div>
                        <div style="display:flex;justify-content:space-between;font-size:13px;margin-bottom:6px">
                          <span class="num"><strong>${sh.total_miles}</strong> / ${sh.max_miles} mi</span>
                          <span class="muted num">${sh.miles_left} mi left</span>
                        </div>
                        <div class="progress-bar" style="height:8px"><div class="progress-fill" style="width:${sh.wear_pct}%;background:${fillCol}"></div></div>
                        <div class="muted" style="font-size:11.5px;margin-top:8px">Initial: ${sh.initial_miles} mi • Logged: ${sh.logged_miles} mi (${sh.run_count} runs)</div>
                        ${sh.notes ? `<div class="muted" style="font-size:11.5px;margin-top:4px">${esc(sh.notes)}</div>` : ""}
                        <div style="display:flex;gap:8px;margin-top:12px">
                          <button class="btn btn-ghost btn-sm" data-edit-shoe="${sh.id}">Edit</button>
                          <button class="btn btn-ghost btn-sm" data-toggle-shoe="${sh.id}">${sh.status === "retired" ? "Reactivate" : "Retire"}</button>
                          <button class="link-btn danger" data-del-shoe="${sh.id}" style="margin-left:auto">Delete</button>
                        </div>
                      </div>`;
                    })
                    .join("")}
                </div>`
              : `<div class="empty-state">No shoes yet. Add your daily trainer or race shoe to track mileage and wear!</div>`
          }
        </div>
        `
      }
    `;
  }

  /* =====================================================
   * 19. SUBSCRIPTIONS, AUTO-RENEWALS & RECURRING BILLS
   * ===================================================== */
  function renderSubscriptions(data, state) {
    const s = data.summary || {};
    const tab = state.subTab || "list";
    const filt = state.subFilter || "all";
    const subs = data.subscriptions || [];
    const charges = data.charges || [];

    const filtered = subs.filter((x) => {
      if (filt === "active") return x.status === "active";
      if (filt === "trial") return x.status === "trial";
      if (filt === "paused") return x.status === "paused" || x.status === "cancelled";
      if (filt === "auto") return x.auto_deduct && (x.status === "active" || x.status === "trial");
      if (filt === "manual") return !x.auto_deduct && (x.status === "active" || x.status === "trial");
      return true;
    });

    const typeColors = {
      subscription: "#ec4899",
      bill: "#ff5000",
      auto_renewal: "#3b82f6",
      membership: "#a78bfa",
    };

    return `
      <div class="card mb-16">
        <div class="card-header" style="margin-bottom:0;flex-wrap:wrap;gap:10px">
          <div class="subtabs">
            <button class="subtab-btn ${tab === "list" ? "active" : ""}" data-sub-tab="list">Recurring List (${s.total_count || 0})</button>
            <button class="subtab-btn ${tab === "metrics" ? "active" : ""}" data-sub-tab="metrics">Metrics &amp; Forecast</button>
            <button class="subtab-btn ${tab === "history" ? "active" : ""}" data-sub-tab="history">Charge History (${charges.length})</button>
          </div>
          <div style="display:flex;gap:10px;align-items:center;flex-wrap:wrap">
            <label style="display:flex;align-items:center;gap:6px;font-size:12px;cursor:pointer" title="Automatically deduct due auto-pay items on startup and hourly">
              <input type="checkbox" id="sub-auto-global" ${data.auto_process_enabled ? "checked" : ""} style="width:15px;height:15px;accent-color:var(--green)" />
              <span>Auto-Pay Active</span>
            </label>
            <button class="btn btn-ghost btn-sm" id="btn-process-due-subs">↻ Process Due Now</button>
            <button class="btn btn-primary btn-sm" data-action="add-sub">+ Add Sub / Bill</button>
          </div>
        </div>
      </div>

      <div class="grid g-4 mb-16">
        <div class="kpi-card">
          <div class="kpi-label"><span>Monthly Commitment</span><span class="badge badge-pink">${s.active_count + s.trial_count} active</span></div>
          <div class="kpi-value neg num">${money(s.monthly_burn)}</div>
          <div class="kpi-meta">${s.auto_pay_count} on auto-pay • ${s.trial_count} trial(s)</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">Annualized Total</div>
          <div class="kpi-value num">${money(s.annual_burn)}</div>
          <div class="kpi-meta">Paid YTD: ${money(s.auto_paid_ytd)}</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">Due Next 7 Days</div>
          <div class="kpi-value ${s.due_7d_count > 0 ? "neg" : "pos"} num">${money(s.due_7d_total)}</div>
          <div class="kpi-meta">${s.due_7d_count} item(s) • 30d: ${money(s.due_30d_total)}</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">Paused / Savings</div>
          <div class="kpi-value pos num">${money(s.paused_savings_mo)}<span style="font-size:13px;color:var(--text-muted)">/mo</span></div>
          <div class="kpi-meta">${s.paused_count} paused item(s)</div>
        </div>
      </div>

      ${
        tab === "list"
          ? `
        <div class="card">
          <div class="card-header" style="flex-wrap:wrap;gap:10px">
            <div>
              <div class="card-title">Subscriptions, Auto-Renewals &amp; Bills</div>
              <div class="card-subtitle">Auto-pay items automatically create transactions &amp; update the linked account balance when due</div>
            </div>
            <div style="display:flex;gap:6px;flex-wrap:wrap">
              ${[
                ["all", "All"],
                ["active", "Active"],
                ["trial", "Trials"],
                ["auto", "Auto-Pay"],
                ["manual", "Manual"],
                ["paused", "Paused"],
              ]
                .map(([k, lbl]) => `<button class="chip-btn ${filt === k ? "active" : ""}" data-sub-filter="${k}">${lbl}</button>`)
                .join("")}
            </div>
          </div>
          ${
            filtered.length
              ? `<div class="table-wrap">
                  <table>
                    <thead>
                      <tr>
                        <th>Name</th>
                        <th>Type</th>
                        <th>Account</th>
                        <th>Cadence</th>
                        <th>Next Due</th>
                        <th class="right">Amount</th>
                        <th class="right">Est. / Mo</th>
                        <th>Status</th>
                        <th></th>
                      </tr>
                    </thead>
                    <tbody>
                      ${filtered
                        .map((sb) => {
                          const tc = typeColors[sb.sub_type] || "#ec4899";
                          const dueBadge =
                            sb.status === "paused" || sb.status === "cancelled"
                              ? `<span class="muted">—</span>`
                              : sb.days_until < 0
                              ? `<span class="badge badge-red">${Math.abs(sb.days_until)}d overdue</span>`
                              : sb.days_until === 0
                              ? `<span class="badge badge-red">Due today</span>`
                              : sb.days_until <= 7
                              ? `<span class="badge badge-amber">in ${sb.days_until}d</span>`
                              : `<span class="muted num">${esc(sb.next_due_date)}</span>`;
                          const stBadge =
                            sb.status === "trial"
                              ? `<span class="badge badge-amber">Trial${sb.trial_end_date ? ` → ${esc(sb.trial_end_date.slice(5))}` : ""}</span>`
                              : sb.status === "paused"
                              ? `<span class="badge badge-neutral">Paused</span>`
                              : sb.status === "cancelled"
                              ? `<span class="badge badge-neutral">Cancelled</span>`
                              : sb.auto_deduct
                              ? `<span class="badge badge-green">Auto-Pay</span>`
                              : `<span class="badge badge-blue">Manual</span>`;
                          return `<tr>
                            <td>
                              <div style="display:flex;align-items:center;gap:8px;font-weight:600">
                                <span style="width:9px;height:9px;border-radius:50%;background:${esc(sb.color_hex || tc)};flex-shrink:0"></span>
                                <span>${esc(sb.name)}</span>
                              </div>
                              <div class="muted" style="font-size:11.5px">${esc(sb.category)}${sb.vendor && sb.vendor !== sb.name ? ` • ${esc(sb.vendor)}` : ""}${sb.is_variable ? " • Variable" : ""}${sb.split_count > 1 ? ` • Split ÷${sb.split_count}` : ""}</div>
                            </td>
                            <td><span class="badge" style="background:${tc}22;color:${tc}">${esc((sb.sub_type || "sub").replace(/_/g, " "))}</span></td>
                            <td style="font-size:12.5px">${esc(sb.account_name)}</td>
                            <td class="muted" style="font-size:12.5px">${esc(sb.frequency_label)}</td>
                            <td>${dueBadge}</td>
                            <td class="right num"><strong>${money(sb.effective_charge)}</strong>${sb.is_variable_avg ? `<div class="muted" style="font-size:10.5px"><span class="badge badge-amber" style="font-size:9px;padding:1px 5px">Avg</span> of ${sb.avg_sample_count} bill${sb.avg_sample_count === 1 ? "" : "s"}</div>` : sb.is_variable ? `<div class="muted" style="font-size:10.5px"><span class="badge badge-neutral" style="font-size:9px;padding:1px 5px">Var Est.</span></div>` : ""}${sb.charge_mode === "share" && sb.split_count > 1 ? `<div class="muted" style="font-size:10.5px">of ${money(sb.amount)}</div>` : ""}</td>
                            <td class="right num muted">${money(sb.monthly_cost)}</td>
                            <td>${stBadge}</td>
                            <td class="right" style="white-space:nowrap">
                              <button type="button" class="icon-pick-btn" data-pick-icon="subscriptions:${sb.id}" data-cur-icon="${esc(sb.icon || "")}" title="Change icon" style="margin-right:4px">${formatIcon(sb.icon, "↻")}</button>
                              ${sb.status === "active" || sb.status === "trial" ? `<button class="btn btn-ghost btn-sm" data-charge-sub="${sb.id}" title="Charge & log transaction now" style="margin-right:4px">Pay</button>` : ""}
                              <button class="link-btn" data-toggle-sub="${sb.id}" style="margin-right:6px">${sb.status === "paused" ? "Resume" : "Pause"}</button>
                              <button class="link-btn" data-edit-sub="${sb.id}" style="margin-right:6px">Edit</button>
                              <button class="link-btn danger" data-del-sub="${sb.id}">×</button>
                            </td>
                          </tr>`;
                        })
                        .join("")}
                    </tbody>
                  </table>
                </div>`
              : `<div class="empty-state">No recurring items match this filter. Click <strong>+ Add Sub / Bill</strong> to track one!</div>`
          }
        </div>
        `
          : tab === "metrics"
          ? `
        <div class="card mb-16">
          <div class="card-header" style="flex-wrap:wrap;gap:8px">
            <div><div class="card-title">12-Month Projected Recurring Outflow</div><div class="card-subtitle">Includes annual, quarterly, monthly &amp; weekly renewals landing in each month</div></div>
            ${chartTypePills("chart_type_subs_forecast", "bar")}
          </div>
          <div class="chart-box" style="height:240px"><canvas id="chart-sub-proj"></canvas></div>
        </div>
        <div class="grid g-2">
          <div class="card">
            <div class="card-header"><div class="card-title">Monthly Cost by Category</div></div>
            ${(data.category_breakdown || [])
              .map(
                (c, idx) => `<div style="margin-bottom:10px">
                  <div style="display:flex;justify-content:space-between;font-size:12.5px;margin-bottom:4px">
                    <strong>${esc(c.label)}</strong>
                    <span class="num">${money(c.value)}/mo (${c.pct}%)</span>
                  </div>
                  <div class="progress-bar"><div class="progress-fill" style="width:${c.pct}%;background:${["#ec4899","#ff5000","#3b82f6","#00c805","#a78bfa","#f5b942","#14b8a6"][idx % 7]}"></div></div>
                </div>`
              )
              .join("") || `<div class="muted">No active subscriptions yet.</div>`}
          </div>
          <div class="card">
            <div class="card-header"><div class="card-title">Breakdown by Type</div></div>
            ${(data.type_breakdown || [])
              .map((t) => {
                const col = typeColors[t.key] || "#ec4899";
                return `<div style="margin-bottom:12px">
                  <div style="display:flex;justify-content:space-between;font-size:12.5px;margin-bottom:4px">
                    <span><span style="display:inline-block;width:8px;height:8px;border-radius:50%;background:${col};margin-right:6px"></span><strong>${esc(t.label)}</strong></span>
                    <span class="num">${money(t.value)}/mo (${money(t.value * 12)}/yr)</span>
                  </div>
                  <div class="progress-bar"><div class="progress-fill" style="width:${t.pct}%;background:${col}"></div></div>
                </div>`;
              })
              .join("") || `<div class="muted">No active subscriptions yet.</div>`}
          </div>
        </div>
        `
          : `
        <div class="card">
          <div class="card-header">
            <div><div class="card-title">Auto-Pay &amp; Manual Charge History</div><div class="card-subtitle">Every posted recurring charge automatically links into your Transactions ledger &amp; account balance</div></div>
          </div>
          ${
            charges.length
              ? `<div class="table-wrap">
                  <table>
                    <thead><tr><th>Date</th><th>Subscription / Bill</th><th>Account</th><th>Source</th><th class="right">Amount</th></tr></thead>
                    <tbody>
                      ${charges
                        .map(
                          (c) => `<tr>
                            <td class="muted num">${esc(c.charge_date)}</td>
                            <td><span style="display:inline-block;width:8px;height:8px;border-radius:50%;background:${esc(c.color_hex || "#ec4899")};margin-right:6px"></span><strong>${esc(c.sub_name || "Deleted item")}</strong><div class="muted" style="font-size:11px">${esc(c.category || "")}${c.transaction_id ? ` • Tx #${c.transaction_id}` : ""}</div></td>
                            <td>${esc(c.account_name || "—")}</td>
                            <td><span class="badge ${c.source === "auto" ? "badge-green" : "badge-blue"}">${c.source === "auto" ? "Auto-Pay" : "Manual"}</span></td>
                            <td class="right num neg"><strong>-${money(c.amount)}</strong></td>
                          </tr>`
                        )
                        .join("")}
                    </tbody>
                  </table>
                </div>`
              : `<div class="empty-state">No charges posted yet. Due auto-pay items run automatically, or hit <strong>Pay</strong> on any row!</div>`
          }
        </div>
        `
      }
    `;
  }

  /* =====================================================
   * 20. CREDIT MONITORING (Manual Bureau Tracking & Util)
   * ===================================================== */
  function renderCredit(data, state) {
    const s = data.summary || {};
    const b = data.bureaus || {};
    const pt = data.paydown_targets || {};
    const cards = data.cards || [];
    const scores = data.scores || [];
    const lf = data.latest_factors;
    const bureauSel = state.creditBureau || "average";

    return `
      <div class="card mb-16">
        <div class="card-header" style="margin-bottom:0;flex-wrap:wrap;gap:10px">
          <div>
            <div class="card-title">Credit Score Monitoring (Manual)</div>
            <div class="card-subtitle">Track Experian, Equifax &amp; TransUnion scores over time + live utilization pulled from your credit card accounts</div>
          </div>
          <button class="btn btn-primary btn-sm" data-action="add-credit">+ Log Score</button>
        </div>
      </div>

      ${s.is_stale ? `<div class="card mb-16" style="border-color:rgba(245,185,66,0.45);background:var(--amber-soft);padding:12px 16px;font-size:12.5px"><strong>⏰ Check-in reminder:</strong> ${s.latest_date ? `Last bureau score was logged ${s.days_since_update} days ago (target: every ${s.checkin_interval_days} days).` : "Log your first credit score from Experian, Credit Karma, Discover, or your bank app!"}</div>` : ""}

      <div class="grid g-4 mb-16">
        <div class="bureau-card">
          <div class="kpi-label"><span>Average Score</span><span class="badge" style="background:${esc(s.band_color)}22;color:${esc(s.band_color)}">${esc(s.band)}</span></div>
          <div class="score-big" style="color:${esc(s.band_color)};margin:6px 0">${s.avg_score ?? "—"}</div>
          <div class="muted" style="font-size:12px">${s.points_to_target !== null ? `${s.points_to_target} pts to ${s.target_score} goal` : `Goal: ${s.target_score}`} • Spread: ${s.spread} pts</div>
        </div>
        ${["experian", "equifax", "transunion"].map((k) => {
          const br = b[k] || {};
          return `<div class="bureau-card">
            <div class="kpi-label"><span>${esc(br.label || k)}</span>${br.score ? `<span class="badge ${br.delta > 0 ? "badge-green" : br.delta < 0 ? "badge-red" : "badge-neutral"}">${br.delta > 0 ? "+" : ""}${br.delta}</span>` : ""}</div>
            <div class="score-big" style="color:${esc(br.color || "#656f78")};margin:6px 0">${br.score ?? "—"}</div>
            <div class="muted" style="font-size:11.5px">${br.score ? `${esc(br.model)} • ${esc(br.date)}` : "Not yet logged"}</div>
          </div>`;
        }).join("")}
      </div>

      <div class="grid g-2 mb-16">
        <div class="card">
          <div class="card-header" style="flex-wrap:wrap;gap:8px">
            <div class="card-title">Score Trend Over Time</div>
            <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap">
              <div class="subtabs">
                ${[["average", "Avg"], ["experian", "Experian"], ["equifax", "Equifax"], ["transunion", "TransUnion"]]
                  .map(([k, lbl]) => `<button class="subtab-btn ${bureauSel === k ? "active" : ""}" data-credit-bureau="${k}">${lbl}</button>`)
                  .join("")}
              </div>
              ${chartTypePills("chart_type_credit", "line")}
            </div>
          </div>
          <div class="chart-box" style="height:230px"><canvas id="chart-credit-trend"></canvas></div>
        </div>

        <div class="card">
          <div class="card-header">
            <div><div class="card-title">Live Utilization &amp; Paydown Simulator</div><div class="card-subtitle">Synced automatically from your active Credit Card accounts</div></div>
            <span class="badge ${s.live_util_pct <= 10 ? "badge-green" : s.live_util_pct <= 30 ? "badge-amber" : "badge-red"}">${s.live_util_pct}% used</span>
          </div>
          <div style="display:flex;justify-content:space-between;font-size:12.5px;margin-bottom:6px">
            <span>Balance: <strong class="num">${money(s.total_cc_balance)}</strong></span>
            <span>Limit: <strong class="num">${money(s.total_cc_limit)}</strong></span>
          </div>
          <div class="progress-bar" style="height:10px;margin-bottom:14px"><div class="progress-fill" style="width:${Math.min(100, s.live_util_pct)}%;background:${s.live_util_pct <= 10 ? "var(--green)" : s.live_util_pct <= 30 ? "#f5b942" : "var(--red)"}"></div></div>
          <div class="grid g-3" style="gap:8px;margin-bottom:14px">
            <div class="analyst-stat"><div class="k">To hit 30%</div><div class="v">${pt.to_30 > 0 ? money(pt.to_30) : "✓ Done"}</div></div>
            <div class="analyst-stat"><div class="k">To hit 10%</div><div class="v">${pt.to_10 > 0 ? money(pt.to_10) : "✓ Done"}</div></div>
            <div class="analyst-stat"><div class="k">To hit 1%</div><div class="v">${pt.to_1 > 0 ? money(pt.to_1) : "✓ Done"}</div></div>
          </div>
          ${cards.map((c) => `<div class="list-row"><div><div class="list-title">${esc(c.name)}</div><div class="list-sub">${money(c.balance)} / ${money(c.credit_limit)} • APR ${c.apr || 0}%</div></div><strong class="num ${c.util_pct <= 10 ? "pos" : c.util_pct > 30 ? "neg" : ""}">${c.util_pct}%</strong></div>`).join("") || `<div class="muted" style="font-size:12.5px">Add credit cards in Accounts &amp; Debts to see live utilization.</div>`}
        </div>
      </div>

      ${lf ? `<div class="card mb-16">
        <div class="card-header"><div class="card-title">Latest Credit Factors (${esc(lf.date)})</div></div>
        <div class="analyst-stat-grid">
          <div class="analyst-stat"><div class="k">Payment History</div><div class="v pos">${lf.payment_history_pct !== null ? `${lf.payment_history_pct}%` : "—"}</div></div>
          <div class="analyst-stat"><div class="k">Hard Inquiries</div><div class="v">${lf.hard_inquiries ?? "—"}</div></div>
          <div class="analyst-stat"><div class="k">Open Accounts</div><div class="v">${lf.open_accounts ?? "—"}</div></div>
          <div class="analyst-stat"><div class="k">Oldest Account</div><div class="v">${lf.oldest_age_months ? `${Math.floor(lf.oldest_age_months / 12)}y ${lf.oldest_age_months % 12}m` : "—"}</div></div>
          <div class="analyst-stat"><div class="k">Derogatory Marks</div><div class="v ${(lf.derogatory_marks || 0) > 0 ? "neg" : "pos"}">${lf.derogatory_marks ?? 0}</div></div>
        </div>
      </div>` : ""}

      <div class="card">
        <div class="card-header"><div class="card-title">Score History (${scores.length})</div></div>
        ${scores.length ? `<div class="table-wrap"><table>
          <thead><tr><th>Date</th><th>Bureau</th><th class="right">Score</th><th>Model</th><th>Source</th><th class="right">Util %</th><th>Notes</th><th></th></tr></thead>
          <tbody>
            ${scores.map((r) => {
              const bcol = r.score >= 740 ? "var(--green)" : r.score >= 670 ? "#38bdf8" : r.score >= 580 ? "#f5b942" : "var(--red)";
              return `<tr>
                <td class="muted num">${esc(r.date)}</td>
                <td><strong style="text-transform:capitalize">${esc(r.bureau)}</strong></td>
                <td class="right num"><strong style="color:${bcol};font-size:15px">${r.score}</strong></td>
                <td class="muted">${esc(r.model)}</td>
                <td class="muted">${esc(r.source || "—")}</td>
                <td class="right num muted">${r.utilization_pct !== null ? `${r.utilization_pct}%` : "—"}</td>
                <td class="muted" style="font-size:12px">${esc(r.notes || "")}</td>
                <td class="right" style="white-space:nowrap">
                  <button class="link-btn" data-edit-credit="${r.id}" style="margin-right:6px">Edit</button>
                  <button class="link-btn danger" data-del-credit="${r.id}">×</button>
                </td>
              </tr>`;
            }).join("")}
          </tbody>
        </table></div>` : `<div class="empty-state">No credit scores logged yet. Click <strong>+ Log Score</strong> to start tracking!</div>`}
      </div>
    `;
  }

  /* =====================================================
   * 21. MY DAY AT A GLANCE (Calm Daily Sheet)
   * ===================================================== */
  function renderMyDay(data) {
    const s = data.summary || {};
    return `
      <div class="hub-banner" style="margin-bottom:16px">
        <div>
          <div class="hub-greeting">☀ ${esc(data.day_label)}</div>
          <div class="hub-sub">${s.items_left} item(s) due or scheduled today${s.overdue_count ? ` • <strong class="neg">${s.overdue_count} overdue</strong>` : " • Nothing overdue 🎉"}</div>
        </div>
        <div class="hub-quick-actions">
          <button class="btn btn-primary btn-sm" data-nav="daily_checkin">✓ Start Daily Check-In</button>
          <button class="btn btn-ghost btn-sm" data-nav="email">✉ Mail${data.email_telemetry && data.email_telemetry.total_unread > 0 ? ` (${data.email_telemetry.total_unread})` : ""}</button>
          ${data.routines_summary && data.routines_summary.due_today > 0 ? `<button class="btn btn-ghost btn-sm" data-nav="routines">🔁 Routines (${data.routines_summary.completed_today}/${data.routines_summary.due_today})</button>` : ""}
          <button class="btn btn-ghost btn-sm" data-action="add-tx">+ Transaction</button>
          <button class="btn btn-ghost btn-sm" data-nav="calendar">📅 Calendar</button>
        </div>
      </div>

      ${data.email_telemetry && data.email_telemetry.account_count > 0 ? `
        <div class="mail-privacy-bar" style="margin-bottom:16px">
          <span>✉ <strong>Mail (Live RAM)</strong>: ${data.email_telemetry.unlocked_count > 0
            ? `<strong class="${data.email_telemetry.total_unread > 0 ? "pos" : ""}">${data.email_telemetry.total_unread} unread</strong> across ${data.email_telemetry.unlocked_count}/${data.email_telemetry.account_count} unlocked account(s)`
            : `Locked (${data.email_telemetry.account_count} account(s) configured) — unlock in Mail to check inbox`}</span>
          <button type="button" class="btn btn-ghost btn-sm" data-nav="email">${data.email_telemetry.unlocked_count > 0 ? "Open Inbox →" : "Unlock Mail →"}</button>
        </div>
      ` : ""}

      ${data.spark_reminder && data.spark_reminder.enabled && data.spark_reminder.due_today ? `
        <div class="mail-privacy-bar" style="margin-bottom:16px;border-left:4px solid var(--amber)">
          <span>⚡ <strong>Spark Reminder:</strong> ${esc(data.spark_reminder.message)} <span class="muted">(${esc(data.spark_reminder.schedule)} • configure in Settings → Taxes &amp; Work)</span></span>
          <button type="button" class="btn btn-primary btn-sm" data-nav="spark">+ Log Spark</button>
        </div>
      ` : ""}

      ${data.routines_summary && data.routines_summary.due_today > 0 ? `
        <div class="mail-privacy-bar" style="margin-bottom:16px">
          <span style="display:flex;align-items:center;gap:10px;flex-wrap:wrap">
            <span>🔁 <strong>Routines Today</strong>: <strong class="${data.routines_summary.pct === 100 ? "pos" : ""}">${data.routines_summary.completed_today}/${data.routines_summary.due_today}</strong> completed (${data.routines_summary.pct}%)</span>
            <span class="progress-track" style="width:120px;height:6px;display:inline-block"><span class="progress-fill" style="width:${data.routines_summary.pct}%;background:var(--green)"></span></span>
          </span>
          <button type="button" class="btn btn-ghost btn-sm" data-nav="routines">Open Routines →</button>
        </div>
      ` : ""}

      <div class="grid g-4 mb-16">
        <div class="kpi-card"><div class="kpi-label">Items Left Today</div><div class="kpi-value num ${s.overdue_count > 0 ? "neg" : ""}">${s.items_left}</div><div class="kpi-meta">${s.overdue_count} overdue</div></div>
        <div class="kpi-card"><div class="kpi-label">Today's Spending</div><div class="kpi-value neg num">${money(s.today_spending)}</div><div class="kpi-meta">${s.tx_count} transaction(s) logged</div></div>
        <div class="kpi-card"><div class="kpi-label">Today's Income</div><div class="kpi-value pos num">${money(s.today_income)}</div><div class="kpi-meta">Net: ${money(s.today_net, true)}</div></div>
        <div class="kpi-card"><div class="kpi-label">Activity Logged</div><div class="kpi-value num">${s.activity_count}</div><div class="kpi-meta">${data.wellness_today ? "Wellness checked in ✓" : "No wellness log yet"}</div></div>
      </div>

      <div class="grid g-2 mb-16">
        <div class="card">
          <div class="card-header"><div class="card-title">↻ Bills, Subscriptions &amp; Debt Due</div><button class="link-btn" data-nav="subscriptions">All →</button></div>
          ${data.bills_due.length ? data.bills_due.map((b) => `<div class="list-row">
            <div><div class="list-title">${esc(b.title)}</div><div class="list-sub">${esc(b.account)} • ${b.auto_deduct ? "Auto-Pay" : "Manual"}${b.overdue ? ` • <span class="neg">${Math.abs(b.days_until)}d overdue</span>` : " • Due today"}</div></div>
            <div style="display:flex;align-items:center;gap:8px"><strong class="num neg">${money(b.amount)}</strong>${b.kind === "subscription" ? `<button class="btn btn-ghost btn-sm" data-quick-pay-sub="${b.id}">Pay</button>` : `<button class="btn btn-ghost btn-sm" data-nav="accounts">Open</button>`}</div>
          </div>`).join("") : `<div class="muted" style="font-size:13px">No bills or subscriptions due today!</div>`}
        </div>

        <div class="card">
          <div class="card-header"><div class="card-title">◴ Work Shifts Today</div><button class="link-btn" data-nav="work_schedule">Schedule →</button></div>
          ${data.shifts_today.length ? data.shifts_today.map((sh) => `<div class="list-row">
            <div class="list-left"><span style="width:9px;height:9px;border-radius:50%;background:${esc(sh.job_color)}"></span><div><div class="list-title">${esc(sh.job_name)}</div><div class="list-sub">${esc(sh.start_time)}–${esc(sh.end_time)} (${sh.hours}h) • ${esc(sh.status)}</div></div></div>
            <strong class="num pos">${money(sh.est_gross)}</strong>
          </div>`).join("") : `<div class="muted" style="font-size:13px">No work shifts scheduled today.</div>`}
          ${data.shifts_tomorrow.length ? `<div class="muted" style="font-size:11.5px;margin-top:10px;padding-top:8px;border-top:1px solid var(--border-subtle)">Tomorrow (${esc(data.tomorrow_label)}): ${data.shifts_tomorrow.map((s) => `${esc(s.job_name)} ${esc(s.start_time)}–${esc(s.end_time)}`).join(", ")}</div>` : ""}
        </div>

        <div class="card">
          <div class="card-header"><div class="card-title">☑ Assignments Due</div><button class="link-btn" data-nav="assignments">All →</button></div>
          ${data.assignments_due.length ? data.assignments_due.map((a) => `<div class="list-row">
            <div class="list-left"><input type="checkbox" data-toggle-assign="${a.id}" style="width:16px;height:16px;accent-color:var(--green);cursor:pointer" /><div><div class="list-title">${esc(a.title)}</div><div class="list-sub">${esc(a.course_code)} • ${esc(a.priority)} priority</div></div></div>
            <span class="badge ${a.is_overdue ? "badge-red" : "badge-amber"}">${a.is_overdue ? `${Math.abs(a.days_left)}d late` : "Today"}</span>
          </div>`).join("") : `<div class="muted" style="font-size:13px">No assignments due today!</div>`}
          ${data.assignments_tomorrow.length ? `<div class="muted" style="font-size:11.5px;margin-top:10px;padding-top:8px;border-top:1px solid var(--border-subtle)">Tomorrow: ${data.assignments_tomorrow.map((a) => esc(a.title)).join(", ")}</div>` : ""}
        </div>

        <div class="card">
          <div class="card-header"><div class="card-title">◷ Appointments, Upkeep &amp; Auto</div><button class="link-btn" data-nav="schedule">Schedule →</button></div>
          ${[
            ...data.appointments.map((ap) => `<div class="list-row"><div><div class="list-title">📅 ${esc(ap.title)}</div><div class="list-sub">${esc(ap.date)} ${esc(ap.time || "")} ${esc(ap.location || "")}</div></div><span class="badge badge-blue">${ap.days_until === 0 ? "Today" : `in ${ap.days_until}d`}</span></div>`),
            ...data.upkeep_due.map((u) => `<div class="list-row"><div><div class="list-title">🧹 ${esc(u.title)}</div><div class="list-sub">${esc(u.interval_label)}</div></div><span class="badge badge-red">${u.days_left < 0 ? `${Math.abs(u.days_left)}d late` : "Today"}</span></div>`),
            ...data.vehicle_alerts.map((v) => `<div class="list-row"><div><div class="list-title">🚗 ${esc(v.vehicle_name)}: ${esc(v.name)}</div><div class="list-sub">Vehicle maintenance overdue</div></div><span class="badge badge-red">Overdue</span></div>`),
          ].join("") || `<div class="muted" style="font-size:13px">All caught up on appointments, upkeep &amp; vehicles!</div>`}
        </div>
      </div>

      <div class="grid g-2">
        <div class="card">
          <div class="card-header"><div class="card-title">⇄ Today's Transactions (${data.transactions_today.length})</div><button class="btn btn-ghost btn-sm" data-action="add-tx">+ Add</button></div>
          ${data.transactions_today.length ? data.transactions_today.map((t) => `<div class="list-row"><div><div class="list-title">${esc(t.merchant || t.description)}</div><div class="list-sub">${esc(t.category)} • ${esc(t.account_name || "No account")}</div></div><strong class="num ${t.type === "income" || t.type === "deposit" || t.type === "refund" ? "pos" : "neg"}">${t.type === "income" || t.type === "deposit" || t.type === "refund" ? "+" : "-"}${money(t.amount)}</strong></div>`).join("") : `<div class="muted" style="font-size:13px">No transactions logged yet today.</div>`}
        </div>
        <div class="card">
          <div class="card-header"><div class="card-title">♥ Today's Movement &amp; Wellness</div><button class="btn btn-ghost btn-sm" data-action="add-workout">+ Workout</button></div>
          ${[
            ...data.runs_today.map((r) => `<div class="list-row"><div><div class="list-title">🏃 ${esc(r.title)}</div><div class="list-sub">${esc(r.pace_str)} • ${esc(r.duration_str)}</div></div><strong class="num">${r.distance_mi.toFixed(2)} mi</strong></div>`),
            ...data.workouts_today.map((w) => `<div class="list-row"><div><div class="list-title">💪 ${esc(w.title)}</div><div class="list-sub">${esc(w.workout_type)} • ${esc(w.intensity)}</div></div><strong class="num">${w.duration_mins}m</strong></div>`),
          ].join("") || `<div class="muted" style="font-size:13px">No workouts or runs logged yet today.</div>`}
        </div>
      </div>
    `;
  }

  /* =====================================================
   * 22. DAILY CHECK-IN (Fast End-of-Day Logging Hub)
   * ===================================================== */
  function renderDailyCheckin(data, state) {
    const c = data.checkin || {};
    const w = data.wellness || {};
    const g = data.goals || {};
    const ch = data.checks || {};
    const md = data.my_day || {};
    const accounts = state.accounts || [];
    const cats = (state.meta && state.meta.categories) || ["Groceries", "Dining & Fast Food", "Gas & Fuel", "Shopping & Retail", "Other"];

    return `
      <div class="card mb-16">
        <div class="card-header" style="margin-bottom:10px;flex-wrap:wrap;gap:10px">
          <div>
            <div class="card-title">✓ Daily Check-In — ${esc(data.day_label)}</div>
            <div class="card-subtitle">Just got home? Wrap up spending, wellness, workouts, bills &amp; reflection in one fast stop</div>
          </div>
          <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap">
            <input type="date" id="checkin-date-picker" value="${esc(data.date)}" class="input" style="width:auto" />
            <span class="badge badge-green">🔥 ${data.streak_days}d streak</span>
            <span class="badge ${data.completion_pct === 100 ? "badge-green" : "badge-blue"}">${data.completion_pct}% complete</span>
            ${data.completed_today
              ? `<span class="badge badge-green">✓ Done Today</span>`
              : data.blink_overridden
                ? `<button type="button" class="btn btn-ghost btn-sm" data-checkin-override="0" title="Re-enable orange sidebar blink for today">🔔 Muted — Re-enable Blink</button>`
                : `<button type="button" class="btn btn-ghost btn-sm" data-checkin-override="1" style="border-color:rgba(255,136,0,0.5);color:#ffb052" title="Stop the orange sidebar blink for today without marking complete">🔕 Override Blink Today</button>`}
          </div>
        </div>
        <div class="progress-bar" style="height:8px;margin-bottom:12px"><div class="progress-fill" style="width:${data.completion_pct}%;background:var(--green)"></div></div>
        <div class="checkin-checklist">
          ${[
            ["wellness", "Wellness & Habits"],
            ["transactions", "Transactions"],
            ["activity", "Workout / Run"],
            ["bills", "Due Bills"],
            ["assignments", "Assignments"],
            ["reflection", "Reflection"],
          ].map(([k, lbl]) => `<div class="checkin-step ${ch[k] ? "done" : ""}"><span class="dot">${ch[k] ? "✓" : "•"}</span><span>${lbl}</span></div>`).join("")}
        </div>
      </div>

      <div class="grid g-2 mb-16">
        <!-- Quick Transaction Logger -->
        <div class="card">
          <div class="card-header">
            <div class="card-title">1. Quick Transaction Log (${md.transactions_today.length} today)</div>
            <span class="muted num" style="font-size:12px">Net: ${money(md.summary.today_net, true)}</span>
          </div>
          <form id="checkin-tx-form" class="form-grid" style="margin-bottom:12px">
            <div class="form-field"><label>What / Merchant</label><input name="merchant" placeholder="e.g. Chipotle, Shell Gas" required /></div>
            <div class="form-field"><label>Amount (\$)</label><input type="number" step="0.01" min="0.01" name="amount" placeholder="12.50" required /></div>
            <div class="form-field"><label>Type</label>
              <select name="type"><option value="expense">Expense</option><option value="income">Income</option><option value="payment">Payment</option><option value="deposit">Deposit</option></select>
            </div>
            <div class="form-field"><label>Category</label>
              <select name="category">${cats.map((ct) => `<option value="${esc(ct)}">${esc(ct)}</option>`).join("")}</select>
            </div>
            <div class="form-field"><label>Account</label>
              <select name="account_id"><option value="">— Optional —</option>${accounts.map((a) => `<option value="${a.id}">${esc(a.name)}</option>`).join("")}</select>
            </div>
            <div class="form-field" style="display:flex;align-items:flex-end">
              <button type="submit" class="btn btn-primary btn-sm" style="width:100%;justify-content:center">+ Log Transaction</button>
            </div>
          </form>
          ${md.transactions_today.slice(0, 5).map((t) => `<div class="list-row"><div><div class="list-title">${esc(t.merchant || t.description)}</div><div class="list-sub">${esc(t.category)} • ${esc(t.account_name || "—")}</div></div><strong class="num ${t.type === "income" || t.type === "deposit" ? "pos" : "neg"}">${t.type === "income" || t.type === "deposit" ? "+" : "-"}${money(t.amount)}</strong></div>`).join("")}
        </div>

        <!-- Quick Actions: Workout / Run / Bills / Assignments -->
        <div class="card">
          <div class="card-header"><div class="card-title">2. Activity, Bills &amp; Tasks</div></div>
          <div style="display:flex;gap:8px;flex-wrap:wrap;margin-bottom:14px">
            <button class="btn btn-ghost btn-sm" data-action="add-workout">+ Log Workout</button>
            <button class="btn btn-ghost btn-sm" data-action="add-run">+ Log Run</button>
            <button class="btn btn-ghost btn-sm" data-action="add-spark">+ Spark Entry</button>
            <button class="btn btn-ghost btn-sm" data-action="add-note">+ Quick Note</button>
          </div>
          ${md.bills_due.length ? `<div style="margin-bottom:10px"><div class="muted" style="font-size:11.5px;font-weight:700;margin-bottom:4px">DUE BILLS / SUBS</div>${md.bills_due.map((b) => `<div class="list-row"><span>${esc(b.title)} <strong class="num neg">${money(b.amount)}</strong></span>${b.kind === "subscription" ? `<button class="btn btn-ghost btn-sm" data-quick-pay-sub="${b.id}">Pay</button>` : `<button class="btn btn-ghost btn-sm" data-nav="accounts">Pay</button>`}</div>`).join("")}</div>` : `<div class="muted" style="font-size:12.5px;margin-bottom:10px">✓ No bills or subscriptions due today.</div>`}
          ${md.assignments_due.length ? `<div><div class="muted" style="font-size:11.5px;font-weight:700;margin-bottom:4px">DUE ASSIGNMENTS</div>${md.assignments_due.map((a) => `<div class="list-row"><div class="list-left"><input type="checkbox" data-toggle-assign="${a.id}" style="width:16px;height:16px;accent-color:var(--green);cursor:pointer" /><span>${esc(a.title)}</span></div><span class="badge badge-red">${a.is_overdue ? "Late" : "Today"}</span></div>`).join("")}</div>` : `<div class="muted" style="font-size:12.5px">✓ No assignments due today.</div>`}
        </div>
      </div>

      <!-- Unified Wellness + Reflection Form -->
      <div class="card mb-16">
        <div class="card-header">
          <div><div class="card-title">3. Wellness, Habits &amp; Evening Reflection</div><div class="card-subtitle">Goals: ${g.water_oz} oz water • ${Number(g.steps).toLocaleString()} steps • ${g.sleep_hrs}h sleep</div></div>
        </div>
        <form id="checkin-save-form" class="form-grid">
          <div class="form-field"><label>${(new Date().getHours() >= 12 && (w.sleep_hours == null || w.sleep_hours === "")) ? "Sleep — last night (hrs)" : "Sleep (hrs)"}</label><input type="number" step="0.25" name="sleep_hours" value="${w.sleep_hours ?? ""}" placeholder="${g.sleep_hrs}" /></div>
          <div class="form-field"><label>Water (oz)</label><input type="number" name="water_oz" value="${w.water_oz ?? ""}" placeholder="${g.water_oz}" /></div>
          <div class="form-field"><label>Steps</label><input type="number" name="steps" value="${w.steps ?? ""}" placeholder="${g.steps}" /></div>
          <div class="form-field"><label>Weight (lbs, optional)</label><input type="number" step="0.1" name="weight_lbs" value="${w.weight_lbs ?? ""}" /></div>
          <div class="form-field"><label>Energy (1–5)</label><input type="number" min="1" max="5" name="energy" value="${w.energy ?? ""}" /></div>
          <div class="form-field"><label>Mood (1–5)</label><input type="number" min="1" max="5" name="mood" value="${w.mood ?? ""}" /></div>
          <div class="form-field"><label>Soreness (1–5)</label><input type="number" min="1" max="5" name="soreness" value="${w.soreness ?? ""}" /></div>
          <div class="form-field"><label>Overall Day Vibe</label>
            <select name="mood_label">
              ${["", "great", "good", "okay", "stressed", "tired"].map((v) => `<option value="${v}" ${c.mood_label === v ? "selected" : ""}>${v ? v[0].toUpperCase() + v.slice(1) : "— Pick —"}</option>`).join("")}
            </select>
          </div>
          <div class="form-field full"><label>Highlight / Win of the Day</label><input name="highlight" value="${esc(c.highlight || "")}" placeholder="What went well today?" /></div>
          <div class="form-field full"><label>Quick Reflection / Notes</label><textarea name="reflection" rows="2" placeholder="Anything to remember for tomorrow?">${esc(c.reflection || "")}</textarea></div>
          <div class="form-field full" style="background:var(--surface-2);border:1px solid var(--border-subtle);border-radius:9px;padding:9px 12px">
            ${(() => {
              const ss = data.shift_summary || {};
              const knownLbl = ss.has_scheduled
                ? `${esc(ss.job_name || "Shift")}: ${esc(ss.scheduled_start)}–${esc(ss.scheduled_end)} (${ss.scheduled_hours}h)`
                : "No shift scheduled today";
              return `
                <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:6px;margin-bottom:6px">
                  <span style="font-size:11.5px;font-weight:700;color:var(--text-secondary)">Actual Shift Time Worked <span class="muted" style="font-weight:400">(optional — uses known shift data if blank)</span></span>
                  <span class="muted" style="font-size:11px">${ss.used_fallback ? `Using: <strong>${knownLbl}</strong>` : `Override active: <strong>${ss.effective_hours}h</strong>`}</span>
                </div>
                <div class="grid g-3" style="gap:8px">
                  <input type="time" name="actual_shift_start" value="${esc(ss.actual_start || "")}" title="Actual start time (optional)" />
                  <input type="time" name="actual_shift_end" value="${esc(ss.actual_end || "")}" title="Actual end time (optional)" />
                  <input type="number" step="0.25" min="0" max="24" name="actual_shift_hours" value="${ss.actual_hours ?? ""}" placeholder="${ss.has_scheduled ? `Hours (${ss.scheduled_hours}h sched.)` : "Actual hours (opt.)"}" />
                </div>
              `;
            })()}
          </div>
          <div class="form-field full" style="display:flex;gap:18px;flex-wrap:wrap">
            <label class="checkbox-row"><input type="checkbox" name="tx_reviewed" ${c.tx_reviewed ? "checked" : ""} /> Reviewed today's spending</label>
            <label class="checkbox-row"><input type="checkbox" name="bills_reviewed" ${c.bills_reviewed ? "checked" : ""} /> Checked due bills</label>
            <label class="checkbox-row"><input type="checkbox" name="assignments_reviewed" ${c.assignments_reviewed ? "checked" : ""} /> Checked school/tasks</label>
          </div>
          <div class="form-field full" style="display:flex;justify-content:flex-end;gap:8px">
            <button type="submit" class="btn btn-ghost">Save Progress</button>
            <button type="submit" data-complete="1" class="btn btn-primary">✓ Complete Check-In</button>
          </div>
        </form>
      </div>

      ${(data.history || []).length ? `<div class="card">
        <div class="card-header"><div class="card-title">Recent Check-Ins (Last 14)</div></div>
        <div class="table-wrap"><table>
          <thead><tr><th>Date</th><th>Vibe</th><th>Highlight</th><th>Reflection</th><th>Status</th></tr></thead>
          <tbody>
            ${data.history.map((h) => `<tr>
              <td class="muted num">${esc(h.date)}</td>
              <td style="text-transform:capitalize">${esc(h.mood_label || "—")}</td>
              <td><strong>${esc(h.highlight || "—")}</strong></td>
              <td class="muted" style="font-size:12px">${esc((h.reflection || "").slice(0, 80))}</td>
              <td>${h.completed_at ? `<span class="badge badge-green">Done</span>` : `<span class="badge badge-neutral">Draft</span>`}</td>
            </tr>`).join("")}
          </tbody>
        </table></div>
      </div>` : ""}
    `;
  }

  /* =====================================================
   * 23. DATA ANALYST DEEP-DIVE PANEL
   * ===================================================== */
  function renderAnalystPanel(report) {
    if (!report) return "";
    const ts = report.tx_stats || {};
    const rt = report.ratios || {};
    const hm = report.hub_metrics || {};
    const wp = report.weekday_pattern || [];
    const maxWd = Math.max(1, ...wp.map((x) => x.total || 0));

    return `
      <div class="analyst-banner">
        <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;margin-bottom:12px">
          <div>
            <div style="font-size:14.5px;font-weight:800;color:#38bdf8">📊 Data Analyst Mode — ${esc(report.range)} Deep Telemetry (${report.days_span}d window)</div>
            <div class="muted" style="font-size:12px">Distribution statistics, volatility, liquidity ratios, merchant concentration (HHI), debt payoff matrix &amp; cross-hub correlations</div>
          </div>
          <span class="badge" style="background:rgba(56,189,248,0.18);color:#38bdf8">n = ${ts.spend_count} spend / ${ts.income_count} income</span>
        </div>

        <div class="analyst-stat-grid mb-16">
          <div class="analyst-stat"><div class="k">Mean / Median Tx</div><div class="v">${money(ts.mean_tx)}</div><div class="s">Med ${money(ts.median_tx)} • IQR ${money(ts.iqr_tx)}</div></div>
          <div class="analyst-stat"><div class="k">P75 / P90 / P95</div><div class="v">${money(ts.p90_tx)}</div><div class="s">P75 ${money(ts.p75_tx)} • P95 ${money(ts.p95_tx)}</div></div>
          <div class="analyst-stat"><div class="k">Spend StdDev / Max</div><div class="v">${money(ts.stddev_tx)}</div><div class="s">Max tx ${money(ts.max_tx)}</div></div>
          <div class="analyst-stat"><div class="k">Zero-Spend Days</div><div class="v pos">${ts.zero_spend_pct}%</div><div class="s">${ts.zero_spend_days} of ${report.days_span} days</div></div>
          <div class="analyst-stat"><div class="k">Cash Runway</div><div class="v ${rt.runway_months >= 3 ? "pos" : "neg"}">${rt.runway_months} mo</div><div class="s">Burn ${money(ts.monthly_burn_est)}/mo</div></div>
          <div class="analyst-stat"><div class="k">Savings Rate</div><div class="v ${ts.savings_rate_pct >= 15 ? "pos" : ts.savings_rate_pct < 0 ? "neg" : ""}">${ts.savings_rate_pct}%</div><div class="s">Income CV ${ts.income_cv_pct}%</div></div>
          <div class="analyst-stat"><div class="k">Merchant HHI</div><div class="v">${ts.merchant_hhi}</div><div class="s">Top 5 share ${ts.top5_merchant_share_pct}%</div></div>
          <div class="analyst-stat"><div class="k">Debt-to-Assets</div><div class="v">${rt.debt_to_assets_pct}%</div><div class="s">W-APR ${rt.weighted_apr}% • ${money(rt.monthly_interest_est)}/mo int</div></div>
          <div class="analyst-stat"><div class="k">Sub Drag % Inc</div><div class="v">${ts.subscription_drag_pct}%</div><div class="s">${money(hm.sub_daily_cost)}/day recurring</div></div>
          <div class="analyst-stat"><div class="k">Run Pace CV</div><div class="v">${hm.run_pace_cv_pct}%</div><div class="s">${hm.run_elev_per_mi} ft/mi • ${hm.run_weekly_streak}w streak</div></div>
          <div class="analyst-stat"><div class="k">Sleep / Mood / Steps</div><div class="v">${hm.wellness_avg_sleep}h</div><div class="s">Mood ${hm.wellness_avg_mood}/5 • ${Number(hm.wellness_avg_steps).toLocaleString()}</div></div>
          <div class="analyst-stat"><div class="k">Credit &amp; Util</div><div class="v">${rt.credit_avg_score ?? "—"}</div><div class="s">Util ${rt.credit_util_pct}% • Check-in ${hm.checkin_streak_days}d</div></div>
        </div>

        <div class="grid g-2" style="gap:12px">
          <div class="card" style="padding:12px">
            <div style="font-size:12.5px;font-weight:700;margin-bottom:8px">Weekday Spending Profile</div>
            ${wp.map((d) => `<div style="display:grid;grid-template-columns:36px 1fr 78px 54px;align-items:center;gap:8px;font-size:11.5px;margin-bottom:5px">
              <span class="muted">${d.day}</span>
              <div style="height:8px;background:var(--surface-2);border-radius:5px;overflow:hidden"><div style="height:100%;width:${((d.total / maxWd) * 100).toFixed(0)}%;background:#38bdf8;border-radius:5px"></div></div>
              <span class="right num">${money(d.total)}</span>
              <span class="right num muted">${d.count} tx</span>
            </div>`).join("")}
          </div>

          <div class="card" style="padding:12px">
            <div style="font-size:12.5px;font-weight:700;margin-bottom:8px">Debt Avalanche Priority (Highest APR First)</div>
            ${(report.debt_avalanche || []).length ? `<div class="table-wrap"><table>
              <thead><tr><th>Account</th><th class="right">Balance</th><th class="right">APR</th><th class="right">Est Int/mo</th></tr></thead>
              <tbody>${report.debt_avalanche.slice(0, 6).map((d) => `<tr><td>${esc(d.name)}</td><td class="right num">${money(d.balance)}</td><td class="right num ${d.apr >= 15 ? "neg" : ""}">${d.apr}%</td><td class="right num muted">${money(d.est_interest_mo)}</td></tr>`).join("")}</tbody>
            </table></div>` : `<div class="muted" style="font-size:12px">No active debt balances!</div>`}
          </div>
        </div>

        <div class="grid g-2" style="gap:12px;margin-top:12px">
          <div class="card" style="padding:12px">
            <div style="font-size:12.5px;font-weight:700;margin-bottom:8px">6-Month Cashflow Velocity</div>
            <div class="table-wrap"><table>
              <thead><tr><th>Month</th><th class="right">Income</th><th class="right">Spend</th><th class="right">Net</th><th class="right">Save %</th></tr></thead>
              <tbody>${(report.monthly_velocity || []).map((m) => `<tr><td class="muted">${esc(m.label)}</td><td class="right num pos">${money(m.income)}</td><td class="right num neg">${money(m.spend)}</td><td class="right num ${m.net >= 0 ? "pos" : "neg"}">${money(m.net, true)}</td><td class="right num">${m.savings_rate}%</td></tr>`).join("")}</tbody>
            </table></div>
          </div>

          <div class="card" style="padding:12px">
            <div style="font-size:12.5px;font-weight:700;margin-bottom:8px">Statistical Outliers (z &gt; 2.0)</div>
            ${(report.outliers || []).length ? `<div class="table-wrap"><table>
              <thead><tr><th>Date</th><th>Merchant</th><th class="right">Amount</th><th class="right">z</th></tr></thead>
              <tbody>${report.outliers.slice(0, 6).map((o) => `<tr><td class="muted num">${esc(o.date)}</td><td>${esc(o.merchant)}</td><td class="right num neg">${money(o.amount)}</td><td class="right num">${o.z_score}σ</td></tr>`).join("")}</tbody>
            </table></div>` : `<div class="muted" style="font-size:12px">No spending outliers detected in this window.</div>`}
          </div>
        </div>
      </div>
    `;
  }

  /* =====================================================
   * 24. CHANGELOG (All Previous Updates)
   * ===================================================== */
  function renderChangelog(data, state) {
    const allEntries = data.entries || [];
    const normChannel = (e) => e.channel || (/-beta/i.test(e.version || "") || e.version === "1.23.A" || /^\[BETA\]/i.test(e.title || "") ? "beta" : "release");
    const filter = (state && state.changelogFilter) || "all";
    const relCount = allEntries.filter((e) => normChannel(e) === "release").length;
    const betaCount = allEntries.filter((e) => normChannel(e) === "beta").length;
    const entries = filter === "all" ? allEntries : allEntries.filter((e) => normChannel(e) === filter);
    return `
      <div class="card mb-16">
        <div class="card-header" style="margin-bottom:0;flex-wrap:wrap;gap:10px">
          <div>
            <div class="card-title">LifeLedger Release History</div>
            <div class="card-subtitle">Every major release &amp; beta milestone, from initial launch through v${esc(data.app_version)}</div>
          </div>
          <div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap">
            <div class="subtabs" style="gap:4px">
              <button type="button" class="subtab-btn ${filter === "all" ? "active" : ""}" data-cl-filter="all">All (${allEntries.length})</button>
              <button type="button" class="subtab-btn ${filter === "release" ? "active" : ""}" data-cl-filter="release">Releases (${relCount})</button>
              <button type="button" class="subtab-btn ${filter === "beta" ? "active" : ""}" data-cl-filter="beta">Betas (${betaCount})</button>
            </div>
            <span class="badge badge-green">Current: v${esc(data.app_version)}</span>
          </div>
        </div>
      </div>

      ${entries.length
        ? entries
            .map((e, i) => {
              const ch = normChannel(e);
              const isLatest = filter === "all" ? i === 0 : e.version === data.app_version;
              return `<div class="card mb-16" style="border-left:3px solid ${isLatest ? "var(--green)" : ch === "beta" ? "#f5b942" : "var(--border)"}">
                <div class="card-header" style="margin-bottom:8px">
                  <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap">
                    <span class="badge ${isLatest ? "badge-green" : ch === "beta" ? "badge-amber" : "badge-blue"}" style="font-family:var(--mono)">v${esc(e.version)}</span>
                    <span class="badge ${ch === "beta" ? "badge-amber" : "badge-neutral"}" style="font-size:10px;text-transform:uppercase">${ch === "beta" ? "Beta" : "Release"}</span>
                    <strong style="font-size:15px">${esc(e.title)}</strong>
                  </div>
                  <span class="muted num" style="font-size:12px">${esc(e.date)}</span>
                </div>
                <ul style="padding-left:18px;display:grid;gap:5px;font-size:13px;color:var(--text-secondary)">
                  ${e.highlights.map((h) => `<li>${esc(h)}</li>`).join("")}
                </ul>
              </div>`;
            })
            .join("")
        : `<div class="card"><div class="empty-state">No changelog entries match this filter.</div></div>`}
    `;
  }

  /* =====================================================
   * MODULE MODE STRIP (Advanced & Data Analyst across EVERY view)
   * ===================================================== */
  function renderModuleModeStrip(view, data, state) {
    const mode = (state && state.mode) || "basic";
    if (!data || mode === "basic") return "";
    if (mode === "simple") {
      const hints = {
        running: "Track your runs, miles, and personal bests here. Tap + Add Entry whenever you finish a run.",
        disc_golf: "Log your disc golf rounds and discs in your bag — green means under par!",
        wellness: "Check your daily steps, workouts, sleep, and mood at a glance.",
        spark: "Keep track of weekly Walmart Spark pay, tips, and tax-deductible miles.",
        paystubs: "Record your paychecks from each job to see how much you bring home.",
        taxes: "See your estimated taxes and key filing dates in plain numbers.",
        school: "Track your classes, tuition costs, scholarships, and loans by semester.",
        assignments: "Check off your upcoming homework and projects as you finish them.",
        vehicles: "Keep an eye on your car's mileage, oil changes, and service history.",
        schedule: "Keep track of appointments and repeating home or license reminders.",
        notes: "Jot down quick notes organized into folders.",
        subscriptions: "See recurring bills and subscriptions before they charge your account.",
        credit: "Log your credit scores over time to watch them climb.",
        investments: "Track your savings, IRA, and stock investments simply.",
        goals: "Watch your progress toward things you are saving for.",
        accounts: "See all your bank balances, cards, and loans in one clean list.",
        transactions: "Review money coming in and going out.",
        reminders: "Check off your to-do list for today and upcoming days.",
        shopping: "Check off groceries and household items — switch on Simple Checklist to hide prices.",
        planner: "Organize your day in simple time blocks linked to your calendar and reminders.",
        routines: "Check off daily chores, habits, and workout steps one by one.",
        medications: "Tap Taken or Skipped to track your daily medications and supplements.",
        k401: "Watch your retirement savings grow over time.",
        mail: "Read and reply to your emails with zero local email storage.",
        tax_center: "Follow your step-by-step checklist when filing taxes each year.",
      };
      const txt = hints[view];
      if (!txt) return "";
      return `<div class="mode-strip simple-hint-strip"><span class="simple-hint-icon">💡</span><span>${esc(txt)}</span></div>`;
    }
    const isAnalyst = mode === "analyst";
    const stat = (k, v, cls = "") => `<div class="analyst-stat"><div class="k">${esc(k)}</div><div class="v ${cls}">${esc(v)}</div></div>`;
    const wrap = (title, stats, extra = "") => `
      <div class="mode-strip ${isAnalyst ? "analyst" : "advanced"}">
        <div class="mode-strip-title">
          <span>${isAnalyst ? "📊 Data Analyst Telemetry" : "⚙ Advanced Mode Metrics"} • ${esc(title)}</span>
          <span class="badge ${isAnalyst ? "badge-blue" : "badge-neutral"}">${isAnalyst ? "Analyst" : "Advanced"}</span>
        </div>
        <div class="analyst-stat-grid">${stats.join("")}</div>
        ${extra}
      </div>`;

    if (view === "running") {
      const s = data.summary || {};
      const a = data.analyst || {};
      const runs = data.runs || [];
      const hrRuns = runs.filter((r) => r.avg_hr);
      const avgCad = s.avg_cadence || Math.round(runs.filter((r) => r.cadence_spm).reduce((t, r) => t + r.cadence_spm, 0) / Math.max(1, runs.filter((r) => r.cadence_spm).length));
      const calMi = s.total_miles > 0 ? Math.round((runs.reduce((t, r) => t + Number(r.calories || 0), 0)) / s.total_miles) : 0;
      const elevPerRun = s.total_runs > 0 ? Math.round((s.total_elevation_ft || 0) / s.total_runs) : 0;
      const surf = data.surface_breakdown || [];
      const shoeProj = (data.shoes || []).filter((sh) => sh.status === "active").map((sh) => `${esc(sh.name)}: ${sh.miles_left} mi left (${Math.round(sh.wear_pct)}% used)`).join(" • ");
      if (!isAnalyst) {
        const surfHtml = surf.length
          ? `<div class="table-wrap mt-12"><table><thead><tr><th>Surface</th><th class="right">Runs</th><th class="right">Miles</th><th class="right">Avg Pace</th><th class="right">Elev (ft)</th></tr></thead><tbody>${surf.map((sf) => `<tr><td><strong>${esc(sf.surface)}</strong></td><td class="right num">${sf.runs}</td><td class="right num">${sf.miles} mi</td><td class="right num">${esc(sf.avg_pace_str)}</td><td class="right num">${Math.round(sf.elev_ft)}</td></tr>`).join("")}</tbody></table></div>`
          : "";
        return wrap(
          "Running Log",
          [
            stat("Avg Heart Rate", s.avg_hr ? `${s.avg_hr} bpm (${hrRuns.length} runs)` : "—"),
            stat("Avg Cadence", avgCad ? `${avgCad} spm` : "—"),
            stat("Elev / Run", `${elevPerRun} ft`),
            stat("Est. Cal / Mi", calMi ? `${calMi} cal/mi` : "—"),
            stat("GPS Tracks", `${s.gps_runs || 0} / ${s.total_runs || 0}`),
          ],
          `${surfHtml}${shoeProj ? `<div class="muted mt-12" style="font-size:11.5px"><strong>Shoe wear:</strong> ${shoeProj}</div>` : ""}`
        );
      }
      const rg = data.riegel;
      const riegelHtml = rg
        ? `<div class="mt-12" style="padding-top:10px;border-top:1px solid var(--border-subtle);display:flex;flex-wrap:wrap;gap:14px;align-items:center;font-size:12px">
            <span class="muted"><strong>Riegel Race Predictions</strong> (from ${esc(rg.source)}):</span>
            <span>5K: <strong class="num pos">${esc(rg.pred_5k)}</strong></span>
            <span>10K: <strong class="num">${esc(rg.pred_10k)}</strong></span>
            <span>Half: <strong class="num">${esc(rg.pred_half)}</strong></span>
            <span>Marathon: <strong class="num">${esc(rg.pred_marathon)}</strong></span>
          </div>`
        : "";
      const acwrVal = a.acwr || 0;
      const acwrCls = acwrVal > 1.5 ? "neg" : acwrVal >= 0.8 && acwrVal <= 1.3 ? "pos" : "";
      return wrap(
        "Running Log",
        [
          stat("ACWR (7d/28d)", acwrVal ? `${acwrVal}x` : "—", acwrCls),
          stat("7d / Chronic Wk", `${a.miles_7d || 0} / ${a.chronic_weekly_mi || 0} mi`),
          stat("Pace CV%", `${a.pace_cv_pct || 0}%`),
          stat("Elev / Mile", `${a.elev_per_mi || 0} ft/mi`),
          stat("Negative Splits", `${a.negative_split_pct || 0}%`),
          stat("Cardiac Eff.", a.cardiac_eff_m_per_beat ? `${a.cardiac_eff_m_per_beat} m/bt` : "—"),
          stat("4-Wk Volume Δ", `${a.volume_4w_delta_pct > 0 ? "+" : ""}${a.volume_4w_delta_pct || 0}%`, (a.volume_4w_delta_pct || 0) >= 0 ? "pos" : "neg"),
          stat("Avg Cal / Mi", calMi ? `${calMi}` : "—"),
        ],
        riegelHtml
      );
    }

    if (view === "wellness") {
      const s = data.summary || {};
      const wkFreq = (s.minutes_30d ? (data.workouts || []).filter((w) => w.date >= new Date(Date.now() - 30 * 86400000).toISOString().slice(0, 10)).length / 4.28 : 0).toFixed(1);
      const minPerDay = ((s.minutes_30d || 0) / 30).toFixed(1);
      if (!isAnalyst) {
        return wrap("Wellness", [
          stat("Avg Energy", s.avg_energy ? `${s.avg_energy}/5` : "—"),
          stat("Avg Mood", s.avg_mood ? `${s.avg_mood}/5` : "—"),
          stat("30d Distance", `${s.distance_30d || 0} mi`),
          stat("30d Calories", `${(s.calories_30d || 0).toLocaleString()} cal`),
        ]);
      }
      const sleepGoal = Number(_chartPrefs.checkin_sleep_goal_hrs || 7.5);
      const waterGoal = Number(_chartPrefs.checkin_water_goal_oz || 80);
      const stepGoal = Number(_chartPrefs.checkin_steps_goal || 8000);
      return wrap("Wellness", [
        stat("Active Min / Day", `${minPerDay}m`),
        stat("Workouts / Wk", `${wkFreq}`),
        stat("Weight Δ", `${s.weight_delta > 0 ? "+" : ""}${s.weight_delta || 0} lb`, (s.weight_delta || 0) <= 0 ? "pos" : ""),
        stat("Sleep vs Goal", `${Math.round(((s.avg_sleep || 0) / Math.max(1, sleepGoal)) * 100)}%`),
        stat("Water vs Goal", `${Math.round(((s.avg_water_oz || 0) / Math.max(1, waterGoal)) * 100)}%`),
        stat("Steps vs Goal", `${Math.round(((s.avg_steps || 0) / Math.max(1, stepGoal)) * 100)}%`),
      ]);
    }

    if (view === "disc_golf") {
      const s = data.summary || {};
      const bag = data.bag_analytics || {};
      const rds = Math.max(1, s.rounds_played || 0);
      const me = (data.leaderboard || []).find((p) => p.is_me);
      const winRate = me && me.rounds ? `${Math.round((me.wins / me.rounds) * 100)}%` : "—";
      const speeds = (bag.speed_buckets || []).filter((b) => b.value > 0).length;
      if (!isAnalyst) {
        return wrap("Disc Golf", [
          stat("Birdies / Round", (s.total_birdies / rds).toFixed(2)),
          stat("Aces Total", `${s.total_aces || 0}`),
          stat("OBs / Round", (s.total_obs / rds).toFixed(2)),
          stat("Bag Est. Value", money(bag.total_bag_value || 0)),
        ]);
      }
      const scores = (data.trend || []).map((t) => t.to_par);
      const spread = scores.length >= 2 ? `${Math.min(...scores)} to ${Math.max(...scores)}` : "—";
      const stableCount = (bag.stability || []).reduce((acc, x) => acc + (x.value || 0), 0) || 1;
      const underPct = Math.round((((bag.stability || []).find((x) => x.label.startsWith("Under")) || {}).value || 0) / stableCount * 100);
      return wrap("Disc Golf", [
        stat("Win Rate vs Field", winRate),
        stat("Score Spread (+/-)", spread),
        stat("Speed Buckets Filled", `${speeds} / ${(bag.speed_buckets || []).length}`),
        stat("Understable Share", `${underPct}%`),
        stat("Avg Disc Weight", `${bag.avg_weight_g || 0}g`),
        stat("Courses Played", `${s.unique_courses || 0}`),
      ]);
    }

    if (view === "subscriptions") {
      const s = data.summary || {};
      const annualAuto = s.active_count ? money(s.monthly_burn * 12) : "$0.00";
      return wrap("Subscriptions & Bills", isAnalyst ? [
        stat("Daily Burn Rate", money((s.monthly_burn || 0) / 30)),
        stat("Annualized Run Rate", annualAuto),
        stat("Auto-Pay Share", `${Math.round(((s.auto_pay_count || 0) / Math.max(1, (s.active_count || 0) + (s.trial_count || 0))) * 100)}%`),
        stat("Paused Annual Savings", money((s.paused_savings_mo || 0) * 12), "pos"),
        stat("Paid YTD", money(s.auto_paid_ytd || 0)),
      ] : [
        stat("Auto-Pay Items", `${s.auto_pay_count || 0}`),
        stat("Trials Active", `${s.trial_count || 0}`),
        stat("Due 30 Days", money(s.due_30d_total || 0)),
        stat("Paused Savings/mo", money(s.paused_savings_mo || 0), "pos"),
      ]);
    }

    if (view === "credit") {
      const s = data.summary || {};
      return wrap("Credit Monitoring", isAnalyst ? [
        stat("Available Credit", money(s.available_credit || 0), "pos"),
        stat("Utilization", `${s.live_util_pct || 0}%`, (s.live_util_pct || 0) <= 10 ? "pos" : (s.live_util_pct || 0) > 30 ? "neg" : ""),
        stat("Bureau Spread", `${s.spread || 0} pts`),
        stat("Points to Goal", s.points_to_target !== null && s.points_to_target !== undefined ? `${s.points_to_target}` : "—"),
        stat("Days Since Check", s.days_since_update !== null && s.days_since_update !== undefined ? `${s.days_since_update}d` : "—"),
      ] : [
        stat("Credit Limit Total", money(s.total_cc_limit || 0)),
        stat("Card Balance", money(s.total_cc_balance || 0)),
        stat("Check-In Interval", `${s.checkin_interval_days || 30}d`),
        stat("Logged Entries", `${s.total_entries || 0}`),
      ]);
    }

    if (view === "vehicles") {
      const s = data.summary || {};
      return wrap("Garage & Maintenance", [
        stat("Total Vehicles", `${s.vehicle_count || 0}`),
        stat("Logged Spend", money(s.total_spent || 0)),
        stat("Overdue Items", `${s.overdue_count || 0}`, (s.overdue_count || 0) > 0 ? "neg" : "pos"),
        stat("Due Soon", `${s.due_soon_count || 0}`, (s.due_soon_count || 0) > 0 ? "neg" : ""),
      ]);
    }

    if (view === "school") {
      const s = data.summary || {};
      return wrap("School & Semesters", isAnalyst ? [
        stat("Free Aid %", `${s.free_aid_pct || 0}%`, "pos"),
        stat("Unsynced Future Loans", money(s.unsynced_future_loans || 0)),
        stat("Avg Loan APR", `${s.avg_loan_apr || 0}%`),
        stat("Est. 10yr Payment", `${money(s.est_10yr_monthly_payment || 0)}/mo`),
        stat("Cost / Credit", s.total_credits ? money((s.total_degree_cost || 0) / s.total_credits) : "—"),
      ] : [
        stat("Total Credits", `${s.total_credits || 0}`),
        stat("Degree Cost", money(s.total_degree_cost || 0)),
        stat("Out of Pocket", money(s.total_out_of_pocket || 0)),
        stat("Proj. Grad Debt", money(s.projected_graduation_debt || 0), "neg"),
      ]);
    }

    if (view === "assignments") {
      const s = data.summary || {};
      return wrap("Assignments", [
        stat("Completion Rate", `${s.completion_pct || 0}%`, "pos"),
        stat("Overdue", `${s.overdue || 0}`, (s.overdue || 0) > 0 ? "neg" : "pos"),
        stat("Due Today", `${s.due_today || 0}`),
        stat("Next 7 Days", `${s.due_this_week || 0}`),
      ]);
    }

    if (view === "work_schedule") {
      const s = data.summary || {};
      return wrap("Work Schedule", isAnalyst ? [
        stat("This Wk Est. Net", money(s.this_week_net_est || 0), "pos"),
        stat("Next 14d Hours", `${s.next_14d_hours || 0}h`),
        stat("Next 14d Est. Net", money(s.next_14d_net_est || 0)),
        stat("This Mo Gross", money(s.this_month_gross || 0)),
        stat("Eff. Hourly Gross", s.this_month_hours ? `${money((s.this_month_gross || 0) / s.this_month_hours)}/hr` : "—"),
      ] : [
        stat("This Wk Hours", `${s.this_week_hours || 0}h`),
        stat("This Wk Gross", money(s.this_week_gross || 0)),
        stat("Scheduled Shifts", `${s.scheduled_count || 0}`),
        stat("Completed Shifts", `${s.completed_count || 0}`),
      ]);
    }

    if (view === "spark") {
      const s = data.summary || {};
      return wrap("Walmart Spark", isAnalyst ? [
        stat("Net Hourly (after gas)", `${money(s.avg_net_hourly || 0)}/hr`, "pos"),
        stat("Gross / Hour", `${money((s.total_hours || 0) > 0 ? (s.total_gross || 0) / s.total_hours : 0)}/hr`),
        stat("Gross / Mile", money(s.avg_per_mile || 0)),
        stat("Tip Share", `${s.tip_pct || 0}%`),
        stat("IRS Deduction", money(s.mileage_deduction || 0)),
        stat("Actual Expenses", money(s.actual_expenses || 0)),
        stat("Deduct. Spread", money((s.mileage_deduction || 0) - (s.actual_expenses || 0))),
        stat("Eff. Gas / Mi", money((s.total_miles || 0) > 0 ? (s.gas_expense || 0) / s.total_miles : 0)),
        stat("Optimal Method", s.better_deduction_method || "mileage"),
        stat("SE Tax Reserve", money(s.estimated_se_tax || 0), "neg"),
      ] : [
        stat("Gross / Mile", money(s.avg_per_mile || 0)),
        stat("Trips Logged", `${s.trips_count || 0}`),
        stat("Gas Expense", money(s.gas_expense || 0)),
        stat("Est. SE Tax", money(s.estimated_se_tax || 0), "neg"),
      ]);
    }

    if (view === "paystubs") {
      const s = data.summary || {};
      return wrap("Jobs & Paystubs", isAnalyst ? [
        stat("Eff. Tax Rate", `${s.effective_tax_rate || 0}%`),
        stat("Proj. Annual Gross", money(s.projected_annual_gross || 0)),
        stat("Proj. Annual Net", money(s.projected_annual_net || 0), "pos"),
        stat("YTD Overtime Hrs", `${s.ytd_overtime_hours || 0}h`),
        stat("Avg Hourly Net", `${money(s.avg_hourly_net || 0)}/hr`),
      ] : [
        stat("YTD Hours", `${s.ytd_hours || 0}h`),
        stat("YTD Taxes", money(s.ytd_total_taxes || 0), "neg"),
        stat("Avg Biweekly Gross", money(s.avg_biweekly_gross || 0)),
        stat("YTD Bonus", money(s.ytd_bonus || 0)),
      ]);
    }

    if (view === "taxes") {
      const t = data.totals || {};
      const fed = data.federal || {};
      return wrap("Taxes", [
        stat("Filing Status", data.filing_status || "single"),
        stat("State Rate", `${data.state_tax_rate_pct || 0}%`),
        stat("Eff. Fed Rate", `${fed.effective_rate_pct !== undefined ? fed.effective_rate_pct : (t.effective_rate_pct || 0)}%`),
        stat("Total Tax Burden", money(t.total_tax_liability || t.total_tax || 0), "neg"),
      ]);
    }

    if (view === "investments") {
      const s = data.summary || {};
      return wrap("IRAs & Stocks", isAnalyst ? [
        stat("Unrealized Gain", `${money(s.unrealized_gain || 0, true)} (${pct(s.unrealized_gain_pct || 0, true)})`, (s.unrealized_gain || 0) >= 0 ? "pos" : "neg"),
        stat("Cost Basis", money(s.total_cost_basis || 0)),
        stat("Total Market Val", money((s.invested_market_value || 0) + (s.cash_uninvested || 0))),
        stat("Invested Ratio", `${Math.round(((s.invested_market_value || 0) / Math.max(1, (s.invested_market_value || 0) + (s.cash_uninvested || 0))) * 100)}%`),
        stat("Cash Drag", money(s.cash_uninvested || 0)),
        stat("Est. Annual Divs", money(s.estimated_annual_dividends || 0)),
        stat("Est. Monthly Divs", money((s.estimated_annual_dividends || 0) / 12)),
        stat("Dividend Yield", `${s.dividend_yield_pct || 0}%`),
      ] : [
        stat("1D Change", money(s.day_change || 0, true), (s.day_change || 0) >= 0 ? "pos" : "neg"),
        stat("Invested Value", money(s.invested_market_value || 0)),
        stat("Cash Balance", money(s.cash_uninvested || 0)),
        stat("Annual Divs", money(s.estimated_annual_dividends || 0)),
      ]);
    }

    if (view === "goals") {
      const s = data.summary || {};
      return wrap("Goals", [
        stat("Overall Progress", `${s.overall_pct || 0}%`, "pos"),
        stat("Remaining Target", money(Math.max(0, (s.total_target || 0) - (s.total_saved || 0)))),
        stat("Active Goals", `${s.active_goals || 0}`),
        stat("Completed", `${s.completed_goals || 0}`, "pos"),
      ]);
    }

    if (view === "schedule") {
      const s = data.summary || {};
      return wrap("Schedule & Upkeep", [
        stat("Upkeep Items", `${s.upkeep_count || 0}`),
        stat("Overdue Chores", `${s.overdue_upkeep || 0}`, (s.overdue_upkeep || 0) > 0 ? "neg" : "pos"),
        stat("Due Soon", `${s.due_soon_upkeep || 0}`),
        stat("Appts Next 7d", `${s.appointments_next_7d || 0}`),
      ]);
    }

    return "";
  }

  /* =====================================================
   * 16. ENCRYPTED SAFE & VAULT + PASSWORD MANAGER
   * ===================================================== */
  const SAFE_KINDS = [
    ["all", "All Items", "🔐"],
    ["warranty", "Warranties & Receipts", "🧾"],
    ["document", "Documents & PDFs", "📄"],
    ["id_policy", "IDs & Policies", "🪪"],
    ["secure_note", "Secure Notes", "📝"],
    ["recovery", "Recovery Codes", "🛟"],
  ];
  const SAFE_KIND_META = Object.fromEntries(SAFE_KINDS.filter(([k]) => k !== "all").map(([k, l, ic]) => [k, { label: l, icon: ic }]));

  const PW_CATEGORIES = [
    ["all", "All"],
    ["finance", "Finance & Banks"],
    ["email", "Email & Cloud"],
    ["shopping", "Shopping"],
    ["school_work", "School & Work"],
    ["social", "Social & Gaming"],
    ["other", "Other"],
  ];

  function _fmtBytes(n) {
    const b = Number(n || 0);
    if (b >= 1024 * 1024) return `${(b / (1024 * 1024)).toFixed(2)} MB`;
    if (b >= 1024) return `${(b / 1024).toFixed(1)} KB`;
    return `${b} B`;
  }

  function _daysUntil(isoDate) {
    if (!isoDate) return null;
    const p = String(isoDate).split("-").map(Number);
    if (p.length !== 3 || !p[0]) return null;
    const target = new Date(p[0], p[1] - 1, p[2]);
    const now = new Date();
    const todayMid = new Date(now.getFullYear(), now.getMonth(), now.getDate());
    return Math.round((target - todayMid) / 86400000);
  }

  function renderVaultSecurityFooter(status, cryptoSupported = true) {
    if (!cryptoSupported) {
      return `<div class="vault-security-banner danger">
        <span style="font-size:16px">⚠️</span>
        <div><strong>Not Secured by a PIN:</strong> Web Crypto API is unavailable in this browser context. Items in Safe &amp; Vault and Passwords <strong>cannot be encrypted</strong> here. Open the app via the desktop Electron window or <code>http://127.0.0.1</code> to enable AES-256-GCM encryption.</div>
      </div>`;
    }
    const cfg = status && status.config;
    if (!cfg) {
      return `<div class="vault-security-banner">
        <span style="font-size:15px">ℹ️</span>
        <div><strong>Zero-Knowledge Encryption Ready:</strong> Once you set a master passphrase (or PIN), every document, PDF, note, warranty, and password is encrypted inside your browser with <strong>AES-256-GCM + PBKDF2-SHA256 (210,000 iterations)</strong> before it ever touches SQLite. Your secret is never stored.</div>
      </div>`;
    }
    if (cfg.secret_kind === "pin") {
      return `<div class="vault-security-banner warn">
        <span style="font-size:16px">⚠️</span>
        <div><strong>PIN Warning:</strong> Your vault is encrypted with AES-256-GCM, <strong>but short numeric PINs are NOT strongly secure</strong> against offline brute-force if someone copies your <code>pulse_finance.db</code> file. Open <strong>Vault Settings</strong> to upgrade to a 10+ character master passphrase for strong protection. Auto-lock: <strong>${cfg.auto_lock_mins > 0 ? `${cfg.auto_lock_mins} min` : "Off"}</strong>.</div>
      </div>`;
    }
    return `<div class="vault-security-banner secure">
      <span style="font-size:16px">🛡️</span>
      <div><strong>End-to-End Encrypted Locally:</strong> AES-256-GCM • PBKDF2-SHA256 (${Number(cfg.kdf_iterations || 210000).toLocaleString()} iterations) • Zero-knowledge storage (even titles, filenames &amp; PDFs are encrypted ciphertext in SQLite). Your passphrase lives only in RAM while unlocked (auto-lock: <strong>${cfg.auto_lock_mins > 0 ? `${cfg.auto_lock_mins} min` : "Off"}</strong>). <em>Lost passphrases cannot be recovered.</em></div>
    </div>`;
  }

  function renderVaultLockScreen(status, state, scopeLabel) {
    const cryptoOk = typeof window !== "undefined" && window.PulseVaultCrypto ? window.PulseVaultCrypto.isSupported() : true;
    const initialized = Boolean(status && status.initialized);
    const cfg = (status && status.config) || {};
    const safeCnt = (status && status.safe_count) || 0;
    const pwCnt = (status && status.password_count) || 0;
    const fileCnt = (status && status.file_count) || 0;

    if (!cryptoOk) {
      return `<div class="vault-lock-card">
        <div class="vault-lock-icon warn">⚠️</div>
        <h2 style="font-size:20px;font-weight:800;margin-bottom:6px">${esc(scopeLabel)} — Encryption Unavailable</h2>
        <p class="muted" style="font-size:13px">Your browser context disabled <code>window.crypto.subtle</code>, so data cannot be secured by a PIN or passphrase here. Launch via the standalone app or <code>http://127.0.0.1</code>.</p>
      </div>${renderVaultSecurityFooter(status, false)}`;
    }

    if (!initialized) {
      const hasAcctKey = typeof window !== "undefined" && window.PulseSyncCrypto && window.PulseSyncCrypto.getRuntimeKey && Boolean(window.PulseSyncCrypto.getRuntimeKey());
      return `
        <div class="vault-lock-card">
          <div class="vault-lock-icon">🔐</div>
          <h2 style="font-size:21px;font-weight:800;margin-bottom:6px">Set Up Your Encrypted Vault</h2>
          <p class="muted" style="font-size:12.5px;margin-bottom:14px;line-height:1.5">
            One lock protects both <strong>Safe &amp; Vault</strong> (PDFs, warranties, IDs, secure notes) and <strong>Passwords</strong>.
            Encrypted locally with AES-256-GCM before saving — we <strong>never</strong> store your passphrase.
          </p>
          <form id="vault-setup-form" style="text-align:left;display:flex;flex-direction:column;gap:11px">
            ${hasAcctKey ? `
              <div class="form-field" style="background:rgba(59,130,246,0.08);border:1px solid rgba(59,130,246,0.35);border-radius:10px;padding:10px;display:flex;flex-direction:column;gap:6px">
                <label class="checkbox-row"><input type="radio" name="key_source" value="account_dek" checked /> <span><strong>🔗 Link to Online Account Key</strong> (no separate Vault password — unlocks automatically when signed in!)</span></label>
                <label class="checkbox-row"><input type="radio" name="key_source" value="passphrase" /> <span><strong>🔑 Separate Master Passphrase or 4+ digit PIN</strong></span></label>
              </div>
            ` : `<input type="hidden" name="key_source" value="passphrase" />`}
            <div class="form-field ${hasAcctKey ? "hidden" : ""}" id="vault-setup-secret-wrap">
              <label>Master Passphrase (10+ recommended) or Short PIN (4+ chars)</label>
              <input type="password" name="secret" id="vault-setup-secret" placeholder="e.g. River-Lantern-Copper-42 (or 4+ digit PIN)" autocomplete="new-password" ${hasAcctKey ? "" : "required"} minlength="4" />
              <div class="vault-strength-bar"><div class="vault-strength-fill weak" id="vault-setup-meter" style="width:0%"></div></div>
              <div id="vault-setup-feedback" class="muted" style="font-size:11px;margin-top:4px">Enter a passphrase or PIN to see its strength. Short PINs work with a fair warning.</div>
            </div>
            <div class="form-field ${hasAcctKey ? "hidden" : ""}" id="vault-setup-confirm-wrap">
              <label>Confirm Passphrase / PIN</label>
              <input type="password" name="confirm" id="vault-setup-confirm" placeholder="Re-enter to confirm" autocomplete="new-password" ${hasAcctKey ? "" : "required"} minlength="4" />
            </div>
            <label class="checkbox-row ${hasAcctKey ? "hidden" : ""}" id="vault-setup-remember-wrap" style="font-size:12px">
              <input type="checkbox" name="remember_key" id="vault-setup-remember" />
              <span>Remember key on this computer (non-extractable local key — works even without a sync account)</span>
            </label>
            <div class="grid g-2">
              <div class="form-field">
                <label>Auto-Lock After</label>
                <select name="auto_lock_mins">
                  <option value="5">5 minutes</option>
                  <option value="15" selected>15 minutes</option>
                  <option value="30">30 minutes</option>
                  <option value="60">1 hour</option>
                  <option value="0">Never (manual lock)</option>
                </select>
              </div>
              <div class="form-field">
                <label>Optional Hint (stored unencrypted)</label>
                <input name="hint" placeholder="Do NOT write your secret here" maxlength="120" />
              </div>
            </div>
            <button type="submit" class="btn btn-primary" style="width:100%;justify-content:center;margin-top:4px">🔐 Create Encrypted Vault</button>
          </form>
        </div>
        ${renderVaultSecurityFooter(status, true)}
      `;
    }

    return `
      <div class="vault-lock-card">
        <div class="vault-lock-icon ${cfg.secret_kind === "pin" ? "warn" : ""}">🔒</div>
        <h2 style="font-size:21px;font-weight:800;margin-bottom:4px">${esc(scopeLabel)} is Locked</h2>
        <p class="muted" style="font-size:12.5px;margin-bottom:14px">
          ${safeCnt} safe item${safeCnt === 1 ? "" : "s"} (${fileCnt} encrypted file${fileCnt === 1 ? "" : "s"}) • ${pwCnt} password${pwCnt === 1 ? "" : "s"}
        </p>
        ${cfg.secret_kind === "account_dek" ? `
          <div class="vault-security-banner secure" style="text-align:left;margin-bottom:12px">
            <span>🔗</span>
            <div><strong>Linked to Online Account Key.</strong> Unlock your Online Account (<strong>Settings → Online Account</strong>) to automatically open this Vault with zero extra password.</div>
          </div>
          <button type="button" class="btn btn-primary" id="btn-vault-open-acct" style="width:100%;justify-content:center">Unlock Online Account →</button>
        ` : `
          <form id="vault-unlock-form" style="text-align:left;display:flex;flex-direction:column;gap:10px">
            <div class="form-field">
              <label>Enter ${cfg.secret_kind === "pin" ? "Vault PIN" : "Master Passphrase"}</label>
              <input type="password" name="secret" id="vault-unlock-secret" placeholder="${cfg.secret_kind === "pin" ? "Enter your PIN" : "Enter your master passphrase"}" autocomplete="current-password" required />
              ${cfg.hint ? `<div class="muted" style="font-size:11px;margin-top:4px">Hint: ${esc(cfg.hint)}</div>` : ""}
            </div>
            <div id="vault-unlock-err" class="neg" style="font-size:12px;display:none"></div>
            <label class="checkbox-row" style="font-size:12px">
              <input type="checkbox" name="remember_key" id="vault-remember-cb" />
              <span>Remember key on this computer (no passphrase next time; works even with no sync account)</span>
            </label>
            <button type="submit" class="btn btn-primary" id="btn-vault-unlock" style="width:100%;justify-content:center">🔓 Unlock Vault</button>
          </form>
        `}
        <div style="margin-top:16px;padding-top:12px;border-top:1px solid var(--border-subtle);display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;font-size:11.5px">
          <span class="muted">Zero-knowledge encrypted</span>
          <span style="display:flex;gap:12px;align-items:center">
            <button type="button" class="link-btn" id="btn-vault-forget-key">Forget saved key</button>
            <button type="button" class="link-btn danger" data-action="vault-reset">Forgot secret / Reset Vault</button>
          </span>
        </div>
      </div>
      ${renderVaultSecurityFooter(status, true)}
    `;
  }

  function renderSafeVault(status, items, state) {
    const cryptoOk = typeof window !== "undefined" && window.PulseVaultCrypto ? window.PulseVaultCrypto.isSupported() : true;
    const unlocked = typeof window !== "undefined" && window.PulseVaultCrypto ? window.PulseVaultCrypto.isUnlocked() : false;
    if (!cryptoOk || !status || !status.initialized || !unlocked) {
      return renderVaultLockScreen(status, state, "Safe & Vault");
    }

    const vTab = state.vaultTab || "safe";
    const warnDays = Math.max(7, Math.min(365, Number((state.meta && state.meta.settings && state.meta.settings.vault_warn_days) || 60)));
    const cfg = (status && status.config) || {};
    const filterKind = state.vaultFilterKind || "all";
    const search = (state.vaultSearch || "").trim().toLowerCase();
    const list = (items || []).filter((it) => {
      if (filterKind !== "all" && it.item_kind !== filterKind) return false;
      if (search) {
        const d = it.data || {};
        const blob = `${d.title || ""} ${d.merchant || ""} ${d.serial || ""} ${d.policy_num || ""} ${d.tags || ""} ${d.notes || ""} ${d.file_name || ""}`.toLowerCase();
        if (!blob.includes(search)) return false;
      }
      return true;
    });

    const totalFiles = (items || []).filter((x) => x.has_file).length;
    const totalBytes = (items || []).reduce((a, x) => a + Number(x.file_size_bytes || 0), 0);
    let expiringSoon = 0;
    let expired = 0;
    (items || []).forEach((it) => {
      const exp = it.data && it.data.expiry_date;
      const du = _daysUntil(exp);
      if (du !== null) {
        if (du < 0) expired++;
        else if (du <= warnDays) expiringSoon++;
      }
    });

    const kindCounts = { all: (items || []).length };
    (items || []).forEach((it) => { kindCounts[it.item_kind] = (kindCounts[it.item_kind] || 0) + 1; });

    const settingsPanel = `
      <div class="grid g-2 mb-16">
        <div class="card">
          <div class="card-header">
            <div>
              <div class="card-title">Safe &amp; Vault Preferences</div>
              <div class="card-subtitle">Auto-lock, clipboard clear &amp; expiry warnings</div>
            </div>
          </div>
          <form id="vs-inline-prefs-form" class="form-grid">
            <div class="form-field">
              <label>Auto-Lock Timer</label>
              <select name="auto_lock_mins">
                ${[5, 15, 30, 60, 0].map((m) => `<option value="${m}" ${Number(cfg.auto_lock_mins ?? 15) === m ? "selected" : ""}>${m === 0 ? "Never (manual lock)" : `${m} minutes`}</option>`).join("")}
              </select>
            </div>
            <div class="form-field">
              <label>Warranty Warning Window</label>
              <select name="vault_warn_days">
                ${[14, 30, 60, 90, 120].map((d) => `<option value="${d}" ${warnDays === d ? "selected" : ""}>${d} days before expiry</option>`).join("")}
              </select>
            </div>
            <div class="form-field">
              <label>Password Clipboard Clear</label>
              <select name="vault_clip_clear_sec">
                ${[[15, "15 seconds"], [30, "30 seconds"], [60, "60 seconds"], [0, "Off (manual clear)"]].map(([v, l]) => `<option value="${v}" ${String((state.meta && state.meta.settings && state.meta.settings.vault_clip_clear_sec) || "30") === String(v) ? "selected" : ""}>${l}</option>`).join("")}
              </select>
            </div>
            <div class="form-field">
              <label>Optional Hint (unencrypted)</label>
              <input name="hint" value="${esc(cfg.hint || "")}" maxlength="120" placeholder="Never write your secret here" />
            </div>
            <div class="form-field full" style="display:flex;justify-content:flex-end;gap:8px">
              <button type="submit" class="btn btn-primary btn-sm">Save Vault Settings</button>
            </div>
          </form>
        </div>

        <div class="card">
          <div class="card-header">
            <div>
              <div class="card-title">Security, Re-Key &amp; Encrypted Backup</div>
              <div class="card-subtitle">Change your passphrase/PIN or export ciphertext</div>
            </div>
          </div>
          <div class="list-row"><span class="muted">Encryption</span><strong class="num">AES-256-GCM • PBKDF2-SHA256</strong></div>
          <div class="list-row"><span class="muted">Iterations</span><strong class="num">${Number(cfg.kdf_iterations || 210000).toLocaleString()}</strong></div>
          <div class="list-row"><span class="muted">Secret Type</span><strong>${cfg.secret_kind === "pin" ? `<span class="badge badge-amber">Numeric PIN (weak offline)</span>` : `<span class="badge badge-green">Master Passphrase</span>`}</strong></div>
          <div style="display:flex;flex-wrap:wrap;gap:8px;margin-top:12px">
            <button type="button" class="btn btn-primary btn-sm" data-action="vault-settings">🔄 Change Passphrase / PIN</button>
            <a class="btn btn-ghost btn-sm" href="/api/vault/export-encrypted" download>⬇ Export Encrypted Backup</a>
            <button type="button" class="btn btn-ghost btn-sm" data-action="vault-lock">🔒 Lock Now</button>
            <button type="button" class="btn btn-ghost btn-sm" style="color:var(--red);border-color:rgba(255,80,0,0.4)" data-action="vault-reset">Wipe Vault</button>
          </div>
        </div>
      </div>
    `;

    return `
      <div class="card mb-16" style="padding:12px 16px">
        <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px">
          <div class="subtabs">
            <button type="button" class="subtab-btn ${vTab === "safe" ? "active" : ""}" data-vault-tab="safe">🔐 Safe Items (${(items || []).length})</button>
            <button type="button" class="subtab-btn ${vTab === "settings" ? "active" : ""}" data-vault-tab="settings">⚙ Vault Settings</button>
          </div>
          <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center">
            <button type="button" class="btn btn-primary btn-sm" data-action="add-vault-item">+ Add to Safe</button>
            <button type="button" class="btn btn-ghost btn-sm" data-action="vault-lock">🔒 Lock</button>
          </div>
        </div>
      </div>

      ${vTab === "settings" ? settingsPanel : `
      <div class="grid g-4 mb-16">
        <div class="kpi-card">
          <div class="kpi-label"><span>Items in Safe</span><span class="badge badge-green">AES-256</span></div>
          <div class="kpi-value num">${(items || []).length}</div>
          <div class="kpi-meta">All titles &amp; payloads encrypted</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label"><span>Encrypted PDFs &amp; Files</span></div>
          <div class="kpi-value num">${totalFiles}</div>
          <div class="kpi-meta">${_fmtBytes(totalBytes)} original size</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label"><span>Expiring Soon (≤ ${warnDays}d)</span></div>
          <div class="kpi-value num ${expiringSoon > 0 ? "warn" : ""}">${expiringSoon}</div>
          <div class="kpi-meta">Warranties, IDs &amp; policies</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label"><span>Expired</span></div>
          <div class="kpi-value num ${expired > 0 ? "neg" : ""}">${expired}</div>
          <div class="kpi-meta">Review renewals or archive</div>
        </div>
      </div>

      <div class="card mb-16">
        <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px;margin-bottom:10px">
          <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center;flex:1;min-width:240px">
            <input id="vault-search-input" value="${esc(state.vaultSearch || "")}" placeholder="Search titles, merchants, serials, tags, filenames..." style="max-width:340px" />
          </div>
          <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center">
            <button type="button" class="btn btn-ghost btn-sm" data-vault-tab="settings">⚙ Settings</button>
          </div>
        </div>
        <div style="display:flex;flex-wrap:wrap;gap:6px">
          ${SAFE_KINDS.map(([k, lbl, ic]) => `
            <button type="button" class="btn ${filterKind === k ? "btn-primary" : "btn-ghost"} btn-sm" data-vault-filter="${k}" style="font-size:11.5px;padding:4px 10px">
              ${ic} ${esc(lbl)} (${kindCounts[k] || 0})
            </button>
          `).join("")}
        </div>
      </div>

      ${list.length
        ? `<div class="vault-item-grid">
            ${list.map((it) => {
              const d = it.data || {};
              const meta = SAFE_KIND_META[it.item_kind] || { label: it.item_kind, icon: "🔐" };
              const du = _daysUntil(d.expiry_date);
              let expBadge = "";
              if (du !== null) {
                if (du < 0) expBadge = `<span class="badge badge-red">Expired ${Math.abs(du)}d ago</span>`;
                else if (du <= warnDays) expBadge = `<span class="badge badge-amber">Expires in ${du}d</span>`;
                else expBadge = `<span class="badge badge-green">Valid • ${du}d left</span>`;
              }
              return `<div class="vault-item-card">
                <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:8px">
                  <div style="min-width:0">
                    <div style="font-weight:800;font-size:14px;display:flex;align-items:center;gap:6px">
                      <span>${meta.icon}</span>
                      <span style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${esc(d.title || "Untitled item")}</span>
                    </div>
                    <div class="muted" style="font-size:11.5px">${esc(meta.label)}${d.merchant ? ` • ${esc(d.merchant)}` : ""}</div>
                  </div>
                  ${expBadge}
                </div>
                ${d.price ? `<div class="num" style="font-size:12px;color:var(--text-secondary)">Value: <strong>${money(Number(d.price) || 0)}</strong>${d.purchase_date ? ` • Bought ${esc(d.purchase_date)}` : ""}</div>` : d.purchase_date ? `<div class="muted" style="font-size:11.5px">Date: ${esc(d.purchase_date)}</div>` : ""}
                ${d.serial || d.policy_num ? `<div class="pw-mono muted" style="font-size:11px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${d.serial ? `S/N: ${esc(d.serial)}` : ""}${d.serial && d.policy_num ? " • " : ""}${d.policy_num ? `#${esc(d.policy_num)}` : ""}</div>` : ""}
                ${it.has_file ? `<div style="font-size:11.5px;color:var(--blue);display:flex;align-items:center;gap:5px"><span>📎</span><span style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${esc(d.file_name || "Encrypted attachment")}</span><span class="muted">(${_fmtBytes(it.file_size_bytes)})</span></div>` : ""}
                ${d.tags ? `<div style="display:flex;flex-wrap:wrap;gap:4px">${String(d.tags).split(",").map((t) => t.trim()).filter(Boolean).slice(0, 4).map((t) => `<span class="badge badge-neutral" style="font-size:10px">${esc(t)}</span>`).join("")}</div>` : ""}
                <div style="display:flex;justify-content:space-between;align-items:center;margin-top:auto;padding-top:6px;border-top:1px solid var(--border-subtle)">
                  <button type="button" class="link-btn" data-view-vault-item="${it.id}">Open / Decrypt →</button>
                  <div style="display:flex;gap:8px">
                    <button type="button" class="link-btn" data-edit-vault-item="${it.id}">Edit</button>
                    <button type="button" class="link-btn danger" data-del-vault-item="${it.id}">Delete</button>
                  </div>
                </div>
              </div>`;
            }).join("")}
          </div>`
        : `<div class="card"><div class="empty-state">No safe items match your filter. Click <strong>+ Add to Safe</strong> to store encrypted PDFs, warranties, receipts, IDs, or recovery codes.</div></div>`}
      `}

      ${renderVaultSecurityFooter(status, true)}
    `;
  }

  function renderPasswords(status, items, state) {
    const cryptoOk = typeof window !== "undefined" && window.PulseVaultCrypto ? window.PulseVaultCrypto.isSupported() : true;
    const unlocked = typeof window !== "undefined" && window.PulseVaultCrypto ? window.PulseVaultCrypto.isUnlocked() : false;
    if (!cryptoOk || !status || !status.initialized || !unlocked) {
      return renderVaultLockScreen(status, state, "Passwords");
    }

    const cat = state.pwCategory || "all";
    const search = (state.pwSearch || "").trim().toLowerCase();
    const revealed = state.pwRevealed || {};

    // Client-side security health & missing-fields audit (runs 100% in RAM!)
    const VC = window.PulseVaultCrypto;
    const getMiss = (d) => {
      if (VC && typeof VC.getMissingLoginFields === "function") return VC.getMissingLoginFields(d);
      const m = [];
      if (!String(d.title || "").trim()) m.push("Name");
      if (!String(d.username || "").trim()) m.push("Username/Email");
      if (!String(d.password || "").trim()) m.push("Password");
      if (!String(d.url || "").trim()) m.push("Website/App");
      return m;
    };

    const pwCounts = {};
    let weakCount = 0;
    let twoFaCount = 0;
    let missingCount = 0;
    const enriched = (items || []).map((it) => {
      const d = it.data || {};
      const pw = String(d.password || "");
      if (pw) pwCounts[pw] = (pwCounts[pw] || 0) + 1;
      const sc = VC ? VC.scorePassword(pw) : { level: "fair", label: "—" };
      if (sc.level === "weak" || sc.level === "fair") weakCount++;
      if (d.has_2fa) twoFaCount++;
      const missing = getMiss(d);
      if (missing.length) missingCount++;
      return { it, d, pw, sc, missing };
    });
    const reusedCount = enriched.filter((x) => x.pw && pwCounts[x.pw] > 1).length;

    const list = enriched.filter(({ d, missing }) => {
      if (cat === "missing" && missing.length === 0) return false;
      else if (cat !== "all" && cat !== "missing" && (d.category || "other") !== cat) return false;
      if (search) {
        const blob = `${d.title || ""} ${d.url || ""} ${d.username || ""} ${d.category || ""} ${d.notes || ""}`.toLowerCase();
        if (!blob.includes(search)) return false;
      }
      return true;
    });

    return `
      <div class="grid g-4 mb-16">
        <div class="kpi-card">
          <div class="kpi-label"><span>Saved Logins</span><span class="badge badge-green">AES-256</span></div>
          <div class="kpi-value num">${(items || []).length}</div>
          <div class="kpi-meta">2FA enabled on ${twoFaCount}</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label"><span>Missing Info</span></div>
          <div class="kpi-value num ${missingCount > 0 ? "warn" : "pos"}">${missingCount}</div>
          <div class="kpi-meta">No name, user, pw, or URL</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label"><span>Weak / Fair</span></div>
          <div class="kpi-value num ${weakCount > 0 ? "neg" : "pos"}">${weakCount}</div>
          <div class="kpi-meta">Audited in RAM only</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label"><span>Reused Passwords</span></div>
          <div class="kpi-value num ${reusedCount > 0 ? "warn" : "pos"}">${reusedCount}</div>
          <div class="kpi-meta">Use unique logins everywhere</div>
        </div>
      </div>

      <div class="card mb-16">
        <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px;margin-bottom:10px">
          <input id="pw-search-input" value="${esc(state.pwSearch || "")}" placeholder="Search site, username, URL, or notes..." style="max-width:340px" />
          <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center">
            <button type="button" class="btn btn-ghost btn-sm" data-action="import-passwords">⇪ Import</button>
            <button type="button" class="btn btn-ghost btn-sm" data-action="pw-generator">🎲 Generator</button>
            <button type="button" class="btn btn-primary btn-sm" data-action="add-password">+ Add Login</button>
            <button type="button" class="btn btn-ghost btn-sm" data-action="vault-settings">⚙ Vault Settings</button>
            <button type="button" class="btn btn-ghost btn-sm" data-action="vault-lock">🔒 Lock</button>
          </div>
        </div>
        <div style="display:flex;flex-wrap:wrap;gap:6px">
          ${PW_CATEGORIES.map(([k, lbl]) => `
            <button type="button" class="btn ${cat === k ? "btn-primary" : "btn-ghost"} btn-sm" data-pw-cat="${k}" style="font-size:11.5px;padding:4px 10px">${esc(lbl)}</button>
          `).join("")}
          <button type="button" class="btn ${cat === "missing" ? "btn-primary" : "btn-ghost"} btn-sm" data-pw-cat="missing" style="font-size:11.5px;padding:4px 10px${missingCount > 0 && cat !== "missing" ? ";border-color:rgba(245,185,66,0.55);color:#f5b942" : ""}">⚠ Missing Info (${missingCount})</button>
        </div>
      </div>

      <div class="card">
        ${list.length
          ? `<div class="table-wrap"><table>
              <thead>
                <tr><th>Site / Service</th><th>Username / Email</th><th>Password</th><th>Health</th><th class="right">Actions</th></tr>
              </thead>
              <tbody>
                ${list.map(({ it, d, pw, sc, missing }) => {
                  const isRev = Boolean(revealed[it.id]);
                  const isReused = pw && pwCounts[pw] > 1;
                  const safeUrl = d.url && /^https?:\/\//i.test(d.url) ? d.url : d.url ? `https://${d.url}` : "";
                  return `<tr>
                    <td>
                      <div style="font-weight:700">${d.title ? esc(d.title) : `<span style="color:#f5b942">(No Name)</span>`} ${d.has_2fa ? `<span class="badge badge-green" style="font-size:9.5px;padding:1px 5px">2FA</span>` : ""}</div>
                      ${safeUrl ? `<a href="${esc(safeUrl)}" target="_blank" rel="noopener noreferrer" class="muted" style="font-size:11px;text-decoration:none">${esc(d.url)}</a>` : `<span style="font-size:11px;color:#f5b942">Missing website/app</span>`}
                      ${missing.length ? `<div style="margin-top:3px;display:flex;flex-wrap:wrap;gap:3px">${missing.map((m) => `<span class="badge badge-amber" style="font-size:9.5px;padding:1px 5px">Missing: ${esc(m)}</span>`).join("")}</div>` : ""}
                    </td>
                    <td>
                      <div style="display:flex;align-items:center;gap:6px">
                        <span class="pw-mono" style="font-size:12px">${d.username ? esc(d.username) : `<span style="color:#f5b942">— missing</span>`}</span>
                        ${d.username ? `<button type="button" class="link-btn" style="font-size:11px" data-copy-pw-user="${it.id}">Copy</button>` : ""}
                      </div>
                    </td>
                    <td>
                      <div style="display:flex;align-items:center;gap:6px">
                        ${pw
                          ? `<span class="pw-mono" style="font-size:12.5px">${isRev ? esc(pw) : "••••••••••••"}</span>
                             <button type="button" class="link-btn" style="font-size:11px" data-toggle-pw-reveal="${it.id}">${isRev ? "Hide" : "Show"}</button>
                             <button type="button" class="btn btn-ghost btn-sm" style="padding:2px 8px;font-size:11px" data-copy-pw-val="${it.id}">Copy</button>`
                          : `<span style="font-size:11.5px;color:#f5b942">— missing</span>`}
                      </div>
                    </td>
                    <td>
                      <span class="badge ${sc.level === "strong" || sc.level === "good" ? "badge-green" : sc.level === "fair" ? "badge-amber" : "badge-red"}" style="font-size:10px">${esc(sc.label)}</span>
                      ${isReused ? `<span class="badge badge-amber" style="font-size:10px;margin-left:3px">Reused</span>` : ""}
                    </td>
                    <td class="right" style="white-space:nowrap">
                      <button type="button" class="link-btn" data-edit-pw="${it.id}" style="margin-right:8px">Edit</button>
                      <button type="button" class="link-btn danger" data-del-pw="${it.id}">Delete</button>
                    </td>
                  </tr>`;
                }).join("")}
              </tbody>
            </table></div>`
          : `<div class="empty-state">No passwords match your filter. Click <strong>+ Add Login</strong> or <strong>⇪ Import</strong> from Bitwarden, 1Password, Apple, Chrome, Firefox, LastPass, or KeePass.</div>`}
      </div>

      ${renderVaultSecurityFooter(status, true)}
    `;
  }

  /* =====================================================
   * 17. FULL-FEATURED REMINDERS HUB
   * ===================================================== */
  const REM_SOURCES = [
    ["assignments", "rem_show_assignments", "📚 Assignments"],
    ["bills", "rem_show_bills", "💳 Bills / Pay-in-4"],
    ["subscriptions", "rem_show_subscriptions", "↻ Subscriptions"],
    ["upkeep", "rem_show_upkeep", "🧹 Upkeep"],
    ["appointments", "rem_show_appointments", "◷ Appointments"],
    ["vehicles", "rem_show_vehicles", "🚗 Vehicle Maint."],
    ["shifts", "rem_show_shifts", "💼 Work Shifts"],
    ["goals", "rem_show_goals", "◎ Goals"],
    ["calendar", "rem_show_calendar", "📅 Calendar Feeds"],
    ["spark_odo", "rem_show_spark_odo", "📸 Spark Dec 31"],
  ];

  const REM_PRIO_META = {
    0: { label: "None", cls: "badge-neutral", sym: "" },
    1: { label: "Low", cls: "badge-neutral", sym: "!" },
    2: { label: "Medium", cls: "badge-blue", sym: "!!" },
    3: { label: "High", cls: "badge-amber", sym: "!!!" },
    4: { label: "Urgent", cls: "badge-red", sym: "!!!!" },
  };

  function renderReminders(data, state) {
    const mode = state.mode || "basic";
    const smart = state.remSmart || "today"; // today | scheduled | flagged | all | inbox | completed | list:<id>
    const search = (state.remSearch || "").trim().toLowerCase();
    const tagFilter = state.remTag || "";
    const sortBy = state.remSort || "due_date";
    const sc = data.smart_counts || {};
    const srcCounts = data.source_counts || {};
    const toggles = data.toggles || {};
    const lists = data.lists || [];
    const analyst = data.analyst || {};

    const pool = smart === "completed"
      ? (data.items || []).filter((x) => x.is_completed)
      : [
          ...(data.items || []).filter((x) => !x.is_completed),
          ...(data.external_items || []),
        ];

    const filtered = pool.filter((it) => {
      if (smart === "today") {
        if (!it.due_date || it.due_date > data.today) return false;
      } else if (smart === "scheduled") {
        if (!it.due_date) return false;
      } else if (smart === "flagged") {
        if (!it.is_flagged) return false;
      } else if (smart === "inbox") {
        if (it.is_external || it.due_date) return false;
      } else if (String(smart).startsWith("list:")) {
        const lid = Number(String(smart).slice(5));
        if (it.is_external || Number(it.list_id) !== lid) return false;
      }
      if (tagFilter && !(it.tags_list || []).includes(tagFilter)) return false;
      if (search) {
        const blob = `${it.title || ""} ${it.notes || ""} ${(it.tags_list || []).join(" ")} ${it.location || ""} ${it.source_label || ""}`.toLowerCase();
        if (!blob.includes(search)) return false;
      }
      return true;
    });

    filtered.sort((a, b) => {
      if (sortBy === "priority") return (Number(b.priority) - Number(a.priority)) || String(a.due_date || "9999").localeCompare(String(b.due_date || "9999"));
      if (sortBy === "title") return String(a.title || "").localeCompare(String(b.title || ""));
      if (sortBy === "list") return String(a.source_label || "").localeCompare(String(b.source_label || ""));
      if (sortBy === "newest") return String(b.created_at || "").localeCompare(String(a.created_at || ""));
      return String(a.due_date || "9999-99-99").localeCompare(String(b.due_date || "9999-99-99")) || (Number(b.priority) - Number(a.priority));
    });

    const renderRow = (it) => {
      const pr = REM_PRIO_META[Number(it.priority) || 0] || REM_PRIO_META[0];
      const dueTxt = it.due_date
        ? (it.due_date === data.today ? "Today" : it.due_date === data.tomorrow ? "Tomorrow" : it.is_overdue ? `${Math.abs(it.days_left)}d late` : it.due_date)
        : "";
      const safeUrl = it.url && /^https?:\/\//i.test(it.url) ? it.url : "";
      return `<div class="rem-row ${it.is_completed ? "done" : ""}">
        <div style="display:flex;gap:10px;align-items:flex-start;min-width:0;flex:1">
          ${it.is_external
            ? `<span style="width:20px;height:20px;display:grid;place-items:center;font-size:13px;flex-shrink:0;margin-top:2px" title="Synced from ${esc(it.source_label)}">${esc(it.source_icon || "📌")}</span>`
            : `<button type="button" class="rem-check ${it.is_completed ? "checked" : `p${it.priority || 0}`}" data-rem-toggle="${it.id}" title="Complete reminder">${it.is_completed ? "✓" : ""}</button>`}
          <div style="min-width:0;flex:1">
            <div style="font-weight:700;font-size:13.5px;${it.is_completed ? "text-decoration:line-through;" : ""}display:flex;align-items:center;gap:6px;flex-wrap:wrap">
              <span>${esc(it.title)}</span>
              ${pr.sym && !it.is_completed ? `<span class="badge ${pr.cls}" style="font-size:9.5px;padding:1px 5px">${pr.sym} ${esc(pr.label)}</span>` : ""}
              ${it.is_flagged && !it.is_completed ? `<span style="color:#f59e0b;font-size:12px" title="Flagged">⚑</span>` : ""}
              ${it.is_external ? `<span class="badge badge-neutral" style="font-size:9.5px;padding:1px 6px;border-left:2px solid ${esc(it.source_color || "#60a5fa")}">${esc(it.source_label)}</span>` : `<span class="badge badge-neutral" style="font-size:9.5px;padding:1px 6px;border-left:2px solid ${esc(it.source_color || "#3b82f6")}">${esc(it.source_icon || "")} ${esc(it.source_label)}</span>`}
            </div>
            ${it.notes ? `<div class="muted" style="font-size:11.5px;margin-top:2px">${esc(it.notes)}</div>` : ""}
            <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin-top:4px;font-size:11px">
              ${dueTxt ? `<span class="${it.is_overdue && !it.is_completed ? "neg" : it.due_date === data.today ? "pos" : "muted"} num" style="font-weight:700">📅 ${esc(dueTxt)}${it.due_time ? ` ${esc(it.due_time)}` : ""}</span>` : ""}
              ${it.repeat_rule ? `<span class="muted">↻ ${esc(it.repeat_rule)}</span>` : ""}
              ${it.subtasks_total > 0 ? `<span class="badge badge-neutral" style="font-size:10px;padding:1px 6px">✓ ${it.subtasks_done}/${it.subtasks_total} subtasks</span>` : ""}
              ${mode !== "basic" && it.est_minutes ? `<span class="muted">⏱ ${it.est_minutes}m</span>` : ""}
              ${mode !== "basic" && it.location ? `<span class="muted">📍 ${esc(it.location)}</span>` : ""}
              ${mode !== "basic" && safeUrl ? `<a href="${esc(safeUrl)}" target="_blank" rel="noopener noreferrer" class="link-btn" style="font-size:11px">🔗 Link</a>` : ""}
              ${(it.tags_list || []).map((t) => `<button type="button" class="badge badge-neutral" style="font-size:9.5px;padding:1px 5px;cursor:pointer;border:1px solid var(--border)" data-rem-tag="${esc(t)}">#${esc(t)}</button>`).join("")}
            </div>
          </div>
        </div>
        <div style="display:flex;gap:6px;align-items:center;flex-shrink:0;flex-wrap:wrap">
          ${it.is_external
            ? `<button type="button" class="link-btn" data-nav="${esc(it.nav || "overview")}">Open →</button>`
            : `
              <button type="button" class="link-btn" style="color:${it.is_flagged ? "#f59e0b" : "var(--text-muted)"}" data-rem-flag="${it.id}" title="Flag / Unflag">⚑</button>
              ${mode !== "basic" && !it.is_completed ? `<button type="button" class="btn btn-ghost btn-sm" style="padding:2px 7px;font-size:10.5px" data-rem-snooze="${it.id}" data-snooze-days="1" title="Snooze to tomorrow">+1d</button>` : ""}
              ${!it.is_external ? `<button type="button" class="icon-pick-btn" data-pick-icon="reminders:${it.id}" data-cur-icon="${esc(it.icon || "")}" title="Change icon">${formatIcon(it.icon, "☑")}</button>` : ""}
              ${mode !== "basic" && !it.is_completed ? `<button type="button" class="btn btn-ghost btn-sm" style="padding:2px 7px;font-size:10.5px" data-rem-snooze="${it.id}" data-snooze-days="7" title="Snooze 1 week">+1w</button>` : ""}
              <button type="button" class="link-btn" data-rem-edit="${it.id}">Edit</button>
              <button type="button" class="link-btn danger" data-rem-del="${it.id}">×</button>
            `}
        </div>
      </div>`;
    };

    const maxLoad = Math.max(1, ...(analyst.upcoming_7d || []).map((d) => d.count || 0));
    const analystPanel = mode === "analyst" ? `
      <div class="card mb-16" style="border-left:3px solid var(--blue)">
        <div class="card-header">
          <div>
            <div class="card-title">📊 Reminders Productivity Telemetry</div>
            <div class="card-subtitle">Completion rate, velocity, overdue risk &amp; 7-day workload distribution</div>
          </div>
        </div>
        <div class="grid g-4 mb-16">
          <div class="kpi-card" style="background:var(--surface-2)">
            <div class="kpi-label">Completion Rate</div>
            <div class="kpi-value num pos">${analyst.completion_rate_pct || 0}%</div>
            <div class="kpi-meta">${analyst.completed_total || 0} of ${analyst.total_native || 0} reminders</div>
          </div>
          <div class="kpi-card" style="background:var(--surface-2)">
            <div class="kpi-label">Done (7d / 30d)</div>
            <div class="kpi-value num">${analyst.completed_7d || 0} / ${analyst.completed_30d || 0}</div>
            <div class="kpi-meta">Avg ${analyst.avg_days_to_complete || 0}d to complete</div>
          </div>
          <div class="kpi-card" style="background:var(--surface-2)">
            <div class="kpi-label">Overdue Now</div>
            <div class="kpi-value num ${(analyst.overdue_count || 0) > 0 ? "neg" : "pos"}">${analyst.overdue_count || 0}</div>
            <div class="kpi-meta">Across all enabled sources</div>
          </div>
          <div class="kpi-card" style="background:var(--surface-2)">
            <div class="kpi-label">Est. Focus Today</div>
            <div class="kpi-value num">${analyst.est_minutes_today || 0} min</div>
            <div class="kpi-meta">${((analyst.est_minutes_today || 0) / 60).toFixed(1)} hrs scheduled</div>
          </div>
        </div>
        <div class="grid g-2">
          <div>
            <div style="font-size:11.5px;font-weight:700;color:var(--text-muted);margin-bottom:8px;text-transform:uppercase">7-Day Due Workload</div>
            <div style="display:flex;align-items:flex-end;gap:8px;height:110px;padding:8px;background:var(--surface-2);border-radius:10px;border:1px solid var(--border-subtle)">
              ${(analyst.upcoming_7d || []).map((d) => `
                <div style="flex:1;display:flex;flex-direction:column;align-items:center;gap:4px;height:100%;justify-content:flex-end">
                  <span class="num muted" style="font-size:10px">${d.count}</span>
                  <div style="width:100%;height:${Math.max(4, Math.round((d.count / maxLoad) * 72))}px;background:var(--green);border-radius:5px 5px 2px 2px;opacity:${d.count ? "0.9" : "0.2"}" title="${d.label}: ${d.count} item(s), ${d.minutes}m"></div>
                  <span class="muted" style="font-size:9.5px;white-space:nowrap">${esc(d.label)}</span>
                </div>
              `).join("")}
            </div>
          </div>
          <div>
            <div style="font-size:11.5px;font-weight:700;color:var(--text-muted);margin-bottom:8px;text-transform:uppercase">Active Tasks by List</div>
            <div style="background:var(--surface-2);border-radius:10px;border:1px solid var(--border-subtle);padding:8px 12px">
              ${Object.entries(analyst.by_list || {}).length
                ? Object.entries(analyst.by_list).map(([k, v]) => `<div class="list-row" style="padding:5px 0"><span class="secondary">${esc(k)}</span><strong class="num">${v}</strong></div>`).join("")
                : `<div class="muted" style="font-size:12px;padding:10px 0">No active native tasks yet.</div>`}
            </div>
          </div>
        </div>
      </div>
    ` : "";

    return `
      ${analystPanel}
      <div class="rem-layout">
        <div style="display:flex;flex-direction:column;gap:12px">
          <div class="card" style="padding:12px">
            <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px">
              <strong style="font-size:12px;text-transform:uppercase;color:var(--text-muted)">Smart Lists</strong>
            </div>
            <div class="rem-smart-grid">
              ${[
                ["today", "📅", "Today", sc.today || 0],
                ["scheduled", "🗓", "Scheduled", sc.scheduled || 0],
                ["flagged", "⚑", "Flagged", sc.flagged || 0],
                ["all", "📋", "All", sc.all || 0],
                ["inbox", "📥", "Inbox", sc.inbox || 0],
                ["completed", "✓", "Done", sc.completed || 0],
              ].map(([k, ic, lbl, cnt]) => `
                <button type="button" class="rem-smart-btn ${smart === k ? "active" : ""}" data-rem-smart="${k}">
                  <div class="top"><span>${ic}</span><span class="cnt">${cnt}</span></div>
                  <div class="lbl">${lbl}</div>
                </button>
              `).join("")}
            </div>

            <div style="display:flex;justify-content:space-between;align-items:center;margin:10px 0 6px">
              <strong style="font-size:11.5px;text-transform:uppercase;color:var(--text-muted)">My Lists</strong>
              <button type="button" class="link-btn" style="font-size:11px" data-action="add-rem-list">+ New List</button>
            </div>
            <div style="display:flex;flex-direction:column;gap:3px">
              ${lists.map((l) => `
                <button type="button" class="nav-item ${smart === `list:${l.id}` ? "active" : ""}" style="padding:6px 8px;font-size:12.5px;justify-content:space-between" data-rem-smart="list:${l.id}">
                  <span style="display:flex;align-items:center;gap:7px"><span>${esc(l.icon || "📋")}</span><span>${esc(l.name)}</span></span>
                  <span class="num muted" style="font-size:11.5px">${l.active_count || 0}</span>
                </button>
              `).join("")}
            </div>
          </div>

          <div class="card" style="padding:12px">
            <div style="font-size:11.5px;font-weight:700;text-transform:uppercase;color:var(--text-muted);margin-bottom:8px">Include Hub Sources</div>
            <div style="display:flex;flex-wrap:wrap;gap:5px">
              ${REM_SOURCES.map(([sk, prefKey, lbl]) => {
                const on = Boolean(toggles[sk]);
                const cnt = srcCounts[sk] || 0;
                return `<button type="button" class="rem-src-chip ${on ? "on" : ""}" data-rem-src-toggle="${prefKey}" data-rem-src-next="${on ? "false" : "true"}" title="Toggle ${esc(lbl)} in Reminders">
                  <span>${esc(lbl)}</span>
                  <span class="num muted" style="font-size:10px">${cnt}</span>
                </button>`;
              }).join("")}
            </div>
          </div>
        </div>

        <div style="display:flex;flex-direction:column;gap:12px;min-width:0">
          <div class="card" style="padding:12px 14px">
            <form id="rem-quick-add-form" style="display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin-bottom:10px">
              <input name="quick" id="rem-quick-input" placeholder="Quick add (e.g. Call dentist tomorrow !high #health)..." style="flex:1;min-width:220px" required autocomplete="off" />
              <select name="list_id" style="max-width:140px">
                <option value="">Inbox</option>
                ${lists.map((l) => `<option value="${l.id}" ${smart === `list:${l.id}` ? "selected" : ""}>${esc(l.icon)} ${esc(l.name)}</option>`).join("")}
              </select>
              <button type="submit" class="btn btn-primary btn-sm">+ Add</button>
              <button type="button" class="btn btn-ghost btn-sm" data-action="add-reminder">Detailed…</button>
              <button type="button" class="btn btn-ghost btn-sm" data-nav="planner">🗓 Planner →</button>
            </form>
            <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center;justify-content:space-between">
              <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center">
                <input id="rem-search-input" value="${esc(state.remSearch || "")}" placeholder="Search reminders..." style="max-width:210px;padding:5px 10px;font-size:12px" />
                <select id="rem-sort-sel" style="padding:5px 9px;font-size:12px">
                  ${[["due_date", "Sort: Due Date"], ["priority", "Sort: Priority"], ["list", "Sort: Source/List"], ["title", "Sort: Title"], ["newest", "Sort: Newest"]].map(([v, l]) => `<option value="${v}" ${sortBy === v ? "selected" : ""}>${l}</option>`).join("")}
                </select>
                ${tagFilter ? `<button type="button" class="btn btn-ghost btn-sm" data-rem-tag="">#${esc(tagFilter)} ×</button>` : ""}
              </div>
              ${smart === "completed" && (sc.completed || 0) > 0 ? `<button type="button" class="btn btn-danger btn-sm" data-action="rem-clear-completed">Clear Completed</button>` : `<span class="muted" style="font-size:11.5px">${filtered.length} item${filtered.length === 1 ? "" : "s"}</span>`}
            </div>
            ${(data.tags || []).length && mode !== "basic" ? `
              <div style="display:flex;flex-wrap:wrap;gap:4px;margin-top:8px">
                ${(data.tags || []).map((t) => `<button type="button" class="badge ${tagFilter === t ? "badge-green" : "badge-neutral"}" style="font-size:10px;cursor:pointer;border:1px solid var(--border)" data-rem-tag="${tagFilter === t ? "" : esc(t)}">#${esc(t)}</button>`).join("")}
              </div>
            ` : ""}
          </div>

          <div class="card" style="padding:0;overflow:hidden">
            ${filtered.length
              ? (() => {
                const groups = [];
                const map = new Map();
                const pushTo = (key, label, cls, item) => {
                  if (!map.has(key)) { const g = { key, label, cls, items: [] }; map.set(key, g); groups.push(g); }
                  map.get(key).items.push(item);
                };
                filtered.forEach((it) => {
                  if (smart === "completed") {
                    pushTo("done", "Completed", "", it);
                  } else if (sortBy === "priority") {
                    const pr = Number(it.priority) || 0;
                    const labels = { 4: ["urgent", "Urgent", "overdue"], 3: ["high", "High Priority", ""], 2: ["med", "Medium Priority", ""], 1: ["low", "Low Priority", ""], 0: ["none", "No Priority", ""] };
                    const [k, l, c] = labels[pr] || labels[0];
                    pushTo(k, l, c, it);
                  } else if (sortBy === "list") {
                    const lbl = it.source_label || "Inbox";
                    pushTo(lbl, `${it.source_icon || ""} ${lbl}`.trim(), "", it);
                  } else {
                    if (!it.due_date) pushTo("nodue", "No Due Date", "", it);
                    else if (it.is_overdue) pushTo("overdue", "Overdue", "overdue", it);
                    else if (it.due_date === data.today) pushTo("today", "Today", "today", it);
                    else if (it.due_date === data.tomorrow) pushTo("tomorrow", "Tomorrow", "tomorrow", it);
                    else if (it.days_left !== null && it.days_left <= 7) pushTo("week", "Next 7 Days", "", it);
                    else pushTo("later", "Later", "", it);
                  }
                });
                const order = { overdue: 0, today: 1, tomorrow: 2, week: 3, later: 4, nodue: 5, urgent: 0, high: 1, med: 2, low: 3, none: 4 };
                groups.sort((a, b) => (order[a.key] ?? 50) - (order[b.key] ?? 50) || a.label.localeCompare(b.label));
                return groups.map((g) => `<div class="rem-sec-hdr ${g.cls}"><span>${esc(g.label)}</span><span class="num">${g.items.length}</span></div>${g.items.map(renderRow).join("")}`).join("");
              })()
              : `<div class="empty-state" style="padding:36px 16px">No reminders in this view. Use the quick-add bar above or toggle Hub Sources on the left.</div>`}
          </div>
        </div>
      </div>
    `;
  }

  /* =====================================================
   * 18. TAX CENTER (One-Stop Tax Filing Hub — BETA)
   * ===================================================== */
  function renderTaxCenter(data, state) {
    const yr = data.tax_year;
    const est = data.tax_estimate || {};
    const sp = data.spark_summary || {};
    const sch = data.school || {};
    const inv = data.investments || {};
    const ded = data.deductible_transactions || {};
    const rm = data.return_meta || {};
    const dlTxt = data.days_to_deadline > 0
      ? `${data.days_to_deadline}d until Apr 15, ${yr + 1}`
      : data.days_to_deadline === 0 ? "Deadline Today!" : `${Math.abs(data.days_to_deadline)}d past Apr 15, ${yr + 1}`;

    // Group checklist by category
    const grouped = {};
    (data.checklist || []).forEach((it) => {
      if (!grouped[it.group]) grouped[it.group] = [];
      grouped[it.group].push(it);
    });

    return `
      <div class="card mb-16" style="border-left:4px solid ${data.is_tax_season ? "#f5b942" : "var(--green)"}">
        <div class="card-header" style="flex-wrap:wrap;gap:10px;margin-bottom:10px">
          <div>
            <div class="card-title">🗂 Tax Center — ${yr} Filing Hub${data.is_tax_season ? ` <span class="tax-season-flash" style="margin-left:6px">Tax Season!</span>` : ""}</div>
            <div class="card-subtitle">One-stop checklist &amp; numbers for actually filing your ${yr} return (W-2, Spark 1099-NEC, School 1098-T, Investments &amp; Deductions)</div>
          </div>
          <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center">
            <select id="tc-year-sel" style="padding:5px 9px;font-size:12px">
              ${[yr - 1, yr, yr + 1].map((y) => `<option value="${y}" ${y === yr ? "selected" : ""}>Tax Year ${y}</option>`).join("")}
            </select>
            <button type="button" class="btn btn-ghost btn-sm" id="tc-print-btn">🖨 Print / Save PDF</button>
            <button type="button" class="btn btn-ghost btn-sm" id="tc-export-json">⇩ Filing Summary (.json)</button>
            <button type="button" class="btn btn-primary btn-sm" data-nav="taxes">📊 Tax Estimator</button>
          </div>
        </div>
        <div class="progress-bar" style="height:9px;margin-bottom:6px"><div class="progress-fill" style="width:${data.readiness_pct || 0}%;background:${data.readiness_pct === 100 ? "var(--green)" : "var(--blue)"}"></div></div>
        <div style="display:flex;justify-content:space-between;flex-wrap:wrap;gap:8px;font-size:12px">
          <span><strong>${data.done_count || 0} / ${data.total_count || 0}</strong> filing steps complete (<strong>${data.readiness_pct || 0}%</strong> ready)</span>
          <span class="muted num">${esc(dlTxt)}</span>
        </div>
      </div>

      <div class="grid g-4 mb-16">
        <div class="kpi-card">
          <div class="kpi-label"><span>W-2 Gross Logged</span><span class="badge badge-blue">${(data.w2_jobs || []).length} job(s)</span></div>
          <div class="kpi-value num">${money((data.w2_summary || {}).ytd_gross || 0)}</div>
          <div class="kpi-meta">Taxes withheld: ${money((data.w2_summary || {}).ytd_total_taxes || 0)}</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label"><span>Spark 1099-NEC Gross</span><span class="badge badge-amber">Sch. C</span></div>
          <div class="kpi-value num">${money(sp.gross_pay || 0)}</div>
          <div class="kpi-meta">${(sp.mileage || 0).toLocaleString()} mi • Best: ${esc(sp.better_deduction_method || "mileage")}</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label"><span>School Qualified (1098-T)</span><span class="badge badge-purple">${(sch.semesters || []).length} term(s)</span></div>
          <div class="kpi-value num">${money(sch.qualified_out_of_pocket || 0)}</div>
          <div class="kpi-meta">Tuition/books minus aid</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label"><span>Est. Federal Position</span></div>
          <div class="kpi-value num ${(est.federal_refund_or_owed || 0) >= 0 ? "pos" : "neg"}">${money(Math.abs(est.federal_refund_or_owed || 0))}</div>
          <div class="kpi-meta">${(est.federal_refund_or_owed || 0) >= 0 ? "Est. Refund" : "Est. Owed"} (see Estimator)</div>
        </div>
      </div>

      <div class="grid g-main-side mb-16">
        <div class="card">
          <div class="card-header">
            <div class="card-title">✅ Filing Action Checklist (${yr})</div>
            <button type="button" class="btn btn-ghost btn-sm" data-nav="safe_vault">🔐 Store PDFs in Safe &amp; Vault</button>
          </div>
          ${Object.entries(grouped).map(([grp, list]) => `
            <div style="margin-bottom:14px">
              <div style="font-size:11px;font-weight:800;text-transform:uppercase;letter-spacing:0.05em;color:var(--text-muted);margin-bottom:6px">${esc(grp)}</div>
              ${list.map((it) => `
                <div class="list-row" style="padding:8px 0">
                  <div class="list-left" style="align-items:flex-start">
                    <input type="checkbox" data-tc-check="${esc(it.id)}" ${it.done ? "checked" : ""} ${it.auto_done ? "disabled" : ""} style="width:17px;height:17px;margin-top:2px;accent-color:var(--green);cursor:pointer" />
                    <div style="min-width:0">
                      <div class="list-title" style="${it.done ? "text-decoration:line-through;opacity:0.65" : ""}">${esc(it.label)}</div>
                      <div class="list-sub">${esc(it.sub || "")}</div>
                    </div>
                  </div>
                  <button type="button" class="link-btn" data-nav="${esc(it.nav || "overview")}">Open →</button>
                </div>
              `).join("")}
            </div>
          `).join("")}
        </div>

        <div style="display:flex;flex-direction:column;gap:14px">
          <div class="card">
            <div class="card-header"><div class="card-title">Return Status Tracker (${yr})</div></div>
            <form id="tc-meta-form" class="form-grid">
              <div class="form-field full">
                <label>Filing Status</label>
                <select name="status">
                  ${["Not Started", "Gathering Docs", "Ready to File", "Filed", "Accepted", "Extension Filed"].map((st) => `<option value="${st}" ${rm.status === st ? "selected" : ""}>${st}</option>`).join("")}
                </select>
              </div>
              <div class="form-field">
                <label>Federal Refund / Owed</label>
                <input name="fed_result" value="${esc(rm.fed_result || "")}" placeholder="+$420" />
              </div>
              <div class="form-field">
                <label>State Refund / Owed</label>
                <input name="state_result" value="${esc(rm.state_result || "")}" placeholder="$0" />
              </div>
              <div class="form-field">
                <label>Date Filed</label>
                <input type="date" name="filed_date" value="${esc(rm.filed_date || "")}" />
              </div>
              <div class="form-field">
                <label>Tax Service / CPA</label>
                <input name="provider" value="${esc(rm.provider || "")}" placeholder="FreeTaxUSA, IRS..." />
              </div>
              <div class="form-field full">
                <label>Filing Notes / Confirmation #</label>
                <textarea name="notes" rows="2" placeholder="Optional e-file confirmation #...">${esc(rm.notes || "")}</textarea>
              </div>
              <div class="form-field full" style="display:flex;justify-content:flex-end">
                <button type="submit" class="btn btn-primary btn-sm">Save Status</button>
              </div>
            </form>
          </div>

          <div class="card">
            <div class="card-header"><div class="card-title">Key Tax Dates (${yr + 1})</div></div>
            ${(data.key_dates || []).map((kd) => `<div class="list-row" style="padding:6px 0"><span class="num muted" style="min-width:86px;font-size:11.5px">${esc(kd.date)}</span><span style="font-size:12px">${esc(kd.label)}</span></div>`).join("")}
          </div>
        </div>
      </div>

      <div class="grid g-2">
        <div class="card">
          <div class="card-header">
            <div class="card-title">School / 1098-T &amp; Investments Summary</div>
          </div>
          <div class="list-row"><span class="secondary">Tuition &amp; Required Fees</span><strong class="num">${money(sch.tuition_fees || 0)}</strong></div>
          <div class="list-row"><span class="secondary">Books &amp; Course Supplies</span><strong class="num">${money(sch.books_supplies || 0)}</strong></div>
          <div class="list-row"><span class="secondary">Scholarships &amp; Grants</span><strong class="num pos">-${money(sch.grants_scholarships || 0)}</strong></div>
          <div class="list-row"><span class="secondary">Qualified Out-of-Pocket</span><strong class="num">${money(sch.qualified_out_of_pocket || 0)}</strong></div>
          <div class="list-row"><span class="secondary">Roth IRA Contributions (${yr})</span><strong class="num">${money(inv.roth_ira || 0)}</strong></div>
          <div class="list-row"><span class="secondary">Traditional IRA Contributions (${yr})</span><strong class="num">${money(inv.traditional_ira || 0)}</strong></div>
        </div>

        <div class="card">
          <div class="card-header">
            <div class="card-title">Tax-Deductible Transactions (${ded.count || 0})</div>
            <strong class="num pos">${money(ded.total || 0)}</strong>
          </div>
          ${(ded.by_category || []).length
            ? (ded.by_category || []).map((c) => `<div class="list-row" style="padding:6px 0"><span class="secondary">${esc(c.category)} (${c.count})</span><strong class="num">${money(c.total)}</strong></div>`).join("")
            : `<div class="muted" style="font-size:12px;padding:12px 0">No transactions tagged as tax-deductible for ${yr}. Tag expenses on the Transactions page to gather them here automatically.</div>`}
        </div>
      </div>
    `;
  }

  /* =====================================================
   * v2.0.A-beta — THEME PRESETS, LAYOUT PRESETS & SIMPLE LAUNCHER
   * ===================================================== */
  const THEME_PRESETS = [
    {
      id: "dark", name: "Clean", badge: "Default", defaultMode: "dark",
      desc: "Balanced neutral workspace built for everyday clarity in Light & Dark modes.",
      previewBg: "#0b0f14", previewSide: "#0d1012", previewCard: "#181d22", previewText: "#f5f7f8",
      swatchBg: "#0d1012", accent: "#00c805", danger: "#ff5000",
      lightPreview: { previewBg: "#f2f5f8", previewSide: "#ffffff", previewCard: "#ffffff", previewText: "#0f1419", swatchBg: "#f6f8fa", accent: "#00a804", danger: "#e04400" },
    },
    {
      id: "robinhood", name: "Robinhood", badge: "Popular", defaultMode: "dark",
      desc: "Crisp OLED black (or pure white Light) with tight typography & electric green.",
      previewBg: "#000000", previewSide: "#080b09", previewCard: "#101412", previewText: "#f7faf8",
      swatchBg: "#000000", accent: "#00c805", danger: "#ff5000",
      lightPreview: { previewBg: "#f8faf9", previewSide: "#ffffff", previewCard: "#ffffff", previewText: "#06100a", swatchBg: "#ffffff", accent: "#00a804", danger: "#e04600" },
    },
    {
      id: "apple_frosted", name: "Apple Frosted", badge: "Glass", defaultMode: "light",
      desc: "Translucent iOS/macOS frosted glass over pastel light or smoked aurora dark mesh.",
      previewBg: "linear-gradient(135deg,#0f2648,#2b1745,#0e2d25)", previewSide: "rgba(20,25,38,0.62)", previewCard: "rgba(40,46,66,0.72)", previewText: "#f5f7ff",
      swatchBg: "#0b0e18", accent: "#30d158", danger: "#ff453a",
      lightPreview: { previewBg: "linear-gradient(135deg,#cde4ff,#e8d9ff,#c5f4e6)", previewSide: "rgba(255,255,255,0.62)", previewCard: "rgba(255,255,255,0.78)", previewText: "#141923", swatchBg: "#e8eef7", accent: "#0071e3", danger: "#ff3b30" },
    },
    {
      id: "midnight", name: "Midnight Slate", badge: "", defaultMode: "dark",
      desc: "Deep sapphire slate (or airy sky-white Light) with sky-blue highlights.",
      previewBg: "#080d1a", previewSide: "#0e1629", previewCard: "#16233f", previewText: "#eef3ff",
      swatchBg: "#080d1a", accent: "#38bdf8", danger: "#fb7185",
      lightPreview: { previewBg: "#eef3fb", previewSide: "#f8faff", previewCard: "#ffffff", previewText: "#0c1a33", swatchBg: "#eef3fb", accent: "#0284c7", danger: "#e11d48" },
    },
    {
      id: "nord", name: "Nord Calm", badge: "", defaultMode: "dark",
      desc: "Arctic palette with frost-blue accents — available in Snow Storm Light & Polar Night Dark.",
      previewBg: "#242933", previewSide: "#2e3440", previewCard: "#3b4252", previewText: "#eceff4",
      swatchBg: "#2e3440", accent: "#88c0d0", danger: "#bf616a",
      lightPreview: { previewBg: "#e5e9f0", previewSide: "#eceff4", previewCard: "#ffffff", previewText: "#2e3440", swatchBg: "#eceff4", accent: "#5e81ac", danger: "#bf616a" },
    },
    {
      id: "catppuccin", name: "Catppuccin", badge: "Popular", defaultMode: "dark",
      desc: "Cozy Mocha Dark & Latte Light pastel palette with mint gains & soft rose losses.",
      previewBg: "#1e1e2e", previewSide: "#181825", previewCard: "#252538", previewText: "#cdd6f4",
      swatchBg: "#1e1e2e", accent: "#a6e3a1", danger: "#f38ba8",
      lightPreview: { previewBg: "#eff1f5", previewSide: "#e6e9ef", previewCard: "#ffffff", previewText: "#4c4f69", swatchBg: "#eff1f5", accent: "#40a02b", danger: "#d20f39" },
    },
    {
      id: "tokyo_night", name: "Tokyo Night", badge: "", defaultMode: "dark",
      desc: "Japanese neon-night indigo & bright Day light edition with electric blue accents.",
      previewBg: "#1a1b26", previewSide: "#16161e", previewCard: "#212333", previewText: "#c0caf5",
      swatchBg: "#1a1b26", accent: "#7aa2f7", danger: "#f7768e",
      lightPreview: { previewBg: "#e1e2e7", previewSide: "#e9e9ed", previewCard: "#f5f5f7", previewText: "#343b58", swatchBg: "#e1e2e7", accent: "#2e7de9", danger: "#f52a65" },
    },
    {
      id: "dracula", name: "Dracula", badge: "", defaultMode: "dark",
      desc: "High-contrast slate with neon mint & purple (plus clean lavender Light edition).",
      previewBg: "#21222c", previewSide: "#191a21", previewCard: "#282a36", previewText: "#f8f8f2",
      swatchBg: "#282a36", accent: "#50fa7b", danger: "#ff5555",
      lightPreview: { previewBg: "#f5f4f8", previewSide: "#eceaf3", previewCard: "#ffffff", previewText: "#282a36", swatchBg: "#f5f4f8", accent: "#1ea84f", danger: "#d93838" },
    },
    {
      id: "gruvbox", name: "Gruvbox Warm", badge: "Retro", defaultMode: "dark",
      desc: "Earthy retro espresso Dark & creamy parchment Light with olive green accents.",
      previewBg: "#1d2021", previewSide: "#17191a", previewCard: "#282828", previewText: "#ebdbb2",
      swatchBg: "#282828", accent: "#b8bb26", danger: "#fb4934",
      lightPreview: { previewBg: "#fbf1c7", previewSide: "#f2e5bc", previewCard: "#fff9e3", previewText: "#3c3836", swatchBg: "#fbf1c7", accent: "#79740e", danger: "#cc241d" },
    },
    {
      id: "solarized_dark", name: "Solarized", badge: "", defaultMode: "dark",
      desc: "Precision teal-slate Dark & warm Solarized Cream Light for low-glare reading.",
      previewBg: "#002b36", previewSide: "#00222b", previewCard: "#073642", previewText: "#eee8d5",
      swatchBg: "#002b36", accent: "#2aa198", danger: "#dc322f",
      lightPreview: { previewBg: "#fdf6e3", previewSide: "#eee8d5", previewCard: "#fffaf0", previewText: "#073642", swatchBg: "#fdf6e3", accent: "#2aa198", danger: "#dc322f" },
    },
    {
      id: "forest_sage", name: "Forest Sage", badge: "", defaultMode: "dark",
      desc: "Deep evergreen woodland Dark & airy mint-sage Light with emerald highlights.",
      previewBg: "#0b1410", previewSide: "#08100c", previewCard: "#122019", previewText: "#e9f5ee",
      swatchBg: "#0b1410", accent: "#4ade80", danger: "#fb7185",
      lightPreview: { previewBg: "#eef6f0", previewSide: "#e3efe6", previewCard: "#fbfffc", previewText: "#102619", swatchBg: "#eef6f0", accent: "#16a34a", danger: "#e11d48" },
    },
    {
      id: "sunset_synth", name: "Synthwave Sunset", badge: "Vibrant", defaultMode: "dark",
      desc: "Midnight violet neon Dark & pastel magenta-rose Light with electric pink accents.",
      previewBg: "linear-gradient(135deg,#120b1f,#2b1055)", previewSide: "#0d0717", previewCard: "#1d1230", previewText: "#fdf2f8",
      swatchBg: "#120b1f", accent: "#f472b6", danger: "#fb7185",
      lightPreview: { previewBg: "#fdf2fa", previewSide: "#f8e4f5", previewCard: "#ffffff", previewText: "#2a0d36", swatchBg: "#fdf2fa", accent: "#db2777", danger: "#e11d48" },
    },
    {
      id: "paper_sepia", name: "Paper Sepia", badge: "", defaultMode: "light",
      desc: "Warm cream notebook paper Light & cozy sepia leather Dark.",
      previewBg: "#1e1913", previewSide: "#251f17", previewCard: "#2c241b", previewText: "#f3eadc",
      swatchBg: "#1e1913", accent: "#58b384", danger: "#e57a65",
      lightPreview: { previewBg: "#f4ede0", previewSide: "#fbf6ec", previewCard: "#fffaf0", previewText: "#2e2418", swatchBg: "#f4ede0", accent: "#2d6a4f", danger: "#b53d2a" },
    },
    {
      id: "everforest", name: "Everforest", badge: "", defaultMode: "dark",
      desc: "Earthy woodland slate Dark & sunlit moss parchment Light.",
      previewBg: "#232a2e", previewSide: "#283035", previewCard: "#2d353b", previewText: "#d3c6aa",
      swatchBg: "#232a2e", accent: "#a7c080", danger: "#e67e80",
      lightPreview: { previewBg: "#f4f0e4", previewSide: "#ebe5d5", previewCard: "#fdfaf2", previewText: "#2f3832", swatchBg: "#f4f0e4", accent: "#6b8e23", danger: "#d45b5e" },
    },
    {
      id: "rose_pine", name: "Rosé Pine", badge: "", defaultMode: "dark",
      desc: "Velvet dusk plum Dark & Dawn cream Light with calm seafoam & rose accents.",
      previewBg: "#191724", previewSide: "#1c1929", previewCard: "#1f1d2e", previewText: "#e0def4",
      swatchBg: "#191724", accent: "#9ccfd8", danger: "#eb6f92",
      lightPreview: { previewBg: "#faf4ed", previewSide: "#f2e9e1", previewCard: "#fffaf3", previewText: "#575279", swatchBg: "#faf4ed", accent: "#286983", danger: "#b4637a" },
    },
    {
      id: "ayu_mirage", name: "Ayu Mirage", badge: "", defaultMode: "dark",
      desc: "Cool blue-slate Dark & crisp white Light paired with honey-gold highlights.",
      previewBg: "#1f2430", previewSide: "#212734", previewCard: "#242936", previewText: "#cccac2",
      swatchBg: "#1f2430", accent: "#ffcc66", danger: "#f28779",
      lightPreview: { previewBg: "#f8f9fa", previewSide: "#f0f2f5", previewCard: "#ffffff", previewText: "#27303f", swatchBg: "#f8f9fa", accent: "#d97706", danger: "#e05245" },
    },
    {
      id: "ocean_breeze", name: "Ocean Breeze", badge: "", defaultMode: "light",
      desc: "Airy coastal white Light & deep abyssal ocean Dark with sky-blue highlights.",
      previewBg: "#081824", previewSide: "#0d2232", previewCard: "#122c40", previewText: "#e6f4fc",
      swatchBg: "#081824", accent: "#38bdf8", danger: "#fb7185",
      lightPreview: { previewBg: "#f0f7fb", previewSide: "#f7fbfe", previewCard: "#ffffff", previewText: "#0f293d", swatchBg: "#f0f7fb", accent: "#0284c7", danger: "#e11d48" },
    },
    {
      id: "espresso", name: "Espresso Warm", badge: "", defaultMode: "dark",
      desc: "Roasted coffee Dark & steamed oat-latte Light with warm caramel accents.",
      previewBg: "#1a1410", previewSide: "#201813", previewCard: "#241c16", previewText: "#f3e8dc",
      swatchBg: "#1a1410", accent: "#d4a373", danger: "#e07a5f",
      lightPreview: { previewBg: "#f5efe8", previewSide: "#ece3d8", previewCard: "#fcf8f3", previewText: "#2b1e16", swatchBg: "#f5efe8", accent: "#9c6644", danger: "#c24c36" },
    },
    {
      id: "cyber_mint", name: "Cyberpunk Mint", badge: "Vibrant", defaultMode: "dark",
      desc: "Deep indigo-black Dark & crisp mint-ice Light lit with electric cyan & magenta.",
      previewBg: "#080b12", previewSide: "#0c101b", previewCard: "#0f1522", previewText: "#e6fff9",
      swatchBg: "#080b12", accent: "#00f5d4", danger: "#ff3864",
      lightPreview: { previewBg: "#ecfbf8", previewSide: "#def7f2", previewCard: "#ffffff", previewText: "#062624", swatchBg: "#ecfbf8", accent: "#009c88", danger: "#e11d48" },
    },
    /* --- Windows Era Themes (each with authentic Light & Dark modes) --- */
    {
      id: "win11", group: "windows", name: "Windows 11", badge: "New", defaultMode: "light",
      desc: "Fluent Mica translucency, soft rounded corners & signature #0067C0 / #60CDFF accents.",
      previewBg: "linear-gradient(135deg,#1b2434,#202020)", previewSide: "rgba(30,34,42,0.85)", previewCard: "rgba(43,43,43,0.92)", previewText: "#ffffff",
      swatchBg: "#202020", accent: "#60cdff", danger: "#ff99a4",
      lightPreview: { previewBg: "linear-gradient(135deg,#dde8f8,#f3f3f3)", previewSide: "#edf1f7", previewCard: "#ffffff", previewText: "#1b1b1b", swatchBg: "#f3f3f3", accent: "#0067c0", danger: "#c42b1c" },
    },
    {
      id: "win10", group: "windows", name: "Windows 10", badge: "New", defaultMode: "dark",
      desc: "Sharp modern Fluent flat design with 2px corners, crisp borders & classic #0078D4 blue.",
      previewBg: "#111111", previewSide: "#191919", previewCard: "#1f1f1f", previewText: "#ffffff",
      swatchBg: "#111111", accent: "#0078d4", danger: "#e81123",
      lightPreview: { previewBg: "#f2f2f2", previewSide: "#e6e6e6", previewCard: "#ffffff", previewText: "#111111", swatchBg: "#f2f2f2", accent: "#0078d4", danger: "#e81123" },
    },
    {
      id: "win8", group: "windows", name: "Windows 8", badge: "New", defaultMode: "dark",
      desc: "Bold flat Metro tiles with 0px corners, vibrant teal/cyan accents & vivid Start screen.",
      previewBg: "linear-gradient(135deg,#180052,#2d004d,#004e8c)", previewSide: "#11003a", previewCard: "#252525", previewText: "#ffffff",
      swatchBg: "#180052", accent: "#00aba9", danger: "#e51400",
      lightPreview: { previewBg: "#f4f4f4", previewSide: "#0072c6", previewCard: "#ffffff", previewText: "#1b1b1b", swatchBg: "#f4f4f4", accent: "#00aba9", danger: "#e51400" },
    },
    {
      id: "win7", group: "windows", name: "Windows 7 Aero", badge: "New", defaultMode: "light",
      desc: "Glossy Aero glass panels, Harmony sky-blue wallpaper & midnight smoked-glass Dark mode.",
      previewBg: "linear-gradient(160deg,#071422,#0e2842,#071626)", previewSide: "rgba(16,46,76,0.9)", previewCard: "rgba(24,54,84,0.88)", previewText: "#eaf4ff",
      swatchBg: "#0b1c2e", accent: "#4da6ff", danger: "#ff6b6b",
      lightPreview: { previewBg: "linear-gradient(160deg,#b8ddf7,#6cb4ec,#c8e6fb)", previewSide: "rgba(212,236,255,0.88)", previewCard: "#f7fbff", previewText: "#0f2438", swatchBg: "#d9eaf7", accent: "#1f77c5", danger: "#cc2b2b" },
    },
    {
      id: "vista", group: "windows", name: "Windows Vista Aero", badge: "Retro", defaultMode: "light",
      desc: "Classic 2007 Frutiger Aero glass wallpaper, glossy blue orb buttons & Segoe UI.",
      previewBg: "linear-gradient(160deg,#04121f,#09263c,#051624)", previewSide: "rgba(10,38,60,0.92)", previewCard: "rgba(18,48,72,0.88)", previewText: "#e8f6ff",
      swatchBg: "#051624", accent: "#38b6ff", danger: "#ff6b6b",
      lightPreview: { previewBg: "linear-gradient(155deg,#07304d,#1b7ea1,#35b39e)", previewSide: "rgba(18,74,112,0.78)", previewCard: "linear-gradient(180deg,#f0faff,#cbe7f7)", previewText: "#0b2234", swatchBg: "#10557c", accent: "#1d8ee6", danger: "#cc2929" },
    },
    {
      id: "winxp", group: "windows", name: "Windows XP Luna", badge: "New", defaultMode: "light",
      desc: "Iconic royal-blue Luna bars, warm beige desktop, olive Start-green buttons & dark Luna mode.",
      previewBg: "#151c29", previewSide: "#1b3878", previewCard: "#1e2738", previewText: "#f2f5ff",
      swatchBg: "#142b61", accent: "#5cb846", danger: "#ff5c5c",
      lightPreview: { previewBg: "#ece9d8", previewSide: "#6375d6", previewCard: "#ffffff", previewText: "#111111", swatchBg: "#ece9d8", accent: "#3c9a2e", danger: "#cc0000" },
    },
    {
      id: "win98", group: "windows", name: "Windows 98 Classic", badge: "New", defaultMode: "light",
      desc: "Authentic 3D beveled borders, teal desktop, classic gray chrome & retro dark CRT edition.",
      previewBg: "#082929", previewSide: "#282a2e", previewCard: "#2d3035", previewText: "#f0f2f0",
      swatchBg: "#082929", accent: "#20b2aa", danger: "#ff6666",
      lightPreview: { previewBg: "#008080", previewSide: "#c0c0c0", previewCard: "#c0c0c0", previewText: "#000000", swatchBg: "#c0c0c0", accent: "#000080", danger: "#aa0000" },
    },
    {
      id: "custom", name: "Custom Palette", badge: "Builder", defaultMode: "dark",
      desc: "Your personalized hex colors from the Advanced Theme Builder below.",
      previewBg: "linear-gradient(135deg,#0b0f14,#1a222d)", previewSide: "rgba(255,255,255,0.08)", previewCard: "var(--surface)", previewText: "var(--text)",
      swatchBg: "var(--bg)", accent: "var(--green)", danger: "var(--red)",
    },
  ];

  const LAYOUT_PRESETS = [
    {
      id: "sidebar", name: "Classic Sidebar", badge: "Default",
      desc: "Full persistent navigation tree on the left with spacious multi-column content.",
      wire: `<div style="width:24%;background:var(--surface-2);border-radius:6px"></div><div style="flex:1;display:flex;flex-direction:column;gap:5px"><div style="height:16%;background:var(--surface-2);border-radius:5px"></div><div style="flex:1;background:var(--green-soft);border:1px solid var(--green);border-radius:6px"></div></div>`,
    },
    {
      id: "simple", name: "Simplified / Kid Mode", badge: "New",
      desc: "iPhone-style big vibrant app tiles with zero clutter and a 1-tap ← Home Apps button.",
      wire: `<div style="flex:1;display:grid;grid-template-columns:repeat(4,1fr);gap:6px;padding:6px;align-content:center">${["#00c805","#0a84ff","#ff9500","#af52de","#ff3b30","#30d158","#14b8a6","#f5b942"].map((c) => `<div style="height:26px;border-radius:8px;background:${c}"></div>`).join("")}</div>`,
    },
    {
      id: "topbar", name: "Top Navigation Bar", badge: "",
      desc: "Replaces the left sidebar with a sleek horizontal ribbon for wide full-screen pages.",
      wire: `<div style="flex:1;display:flex;flex-direction:column;gap:5px"><div style="height:18%;background:var(--surface-2);border-radius:5px"></div><div style="height:14%;background:var(--green-soft);border:1px solid var(--green);border-radius:5px"></div><div style="flex:1;background:var(--surface-2);border-radius:6px"></div></div>`,
    },
    {
      id: "dock", name: "Floating Bottom Dock", badge: "macOS",
      desc: "Full-width workspace with a translucent hovering icon dock pinned at the bottom.",
      wire: `<div style="flex:1;display:flex;flex-direction:column;gap:6px;align-items:center"><div style="width:100%;flex:1;background:var(--surface-2);border-radius:6px"></div><div style="width:68%;height:20%;background:var(--green-soft);border:1px solid var(--green);border-radius:999px"></div></div>`,
    },
    {
      id: "compact_rail", name: "Compact Icon Rail", badge: "",
      desc: "Slim 72px icon-only rail on the left — maximum width for wide charts & tables.",
      wire: `<div style="width:11%;background:var(--green-soft);border:1px solid var(--green);border-radius:6px"></div><div style="flex:1;display:flex;flex-direction:column;gap:5px"><div style="height:16%;background:var(--surface-2);border-radius:5px"></div><div style="flex:1;background:var(--surface-2);border-radius:6px"></div></div>`,
    },
    {
      id: "focus", name: "Zen Focus Mode", badge: "",
      desc: "Hides the sidebar into a slide-out ☰ menu for calm, distraction-free reading & budgeting.",
      wire: `<div style="flex:1;display:flex;flex-direction:column;align-items:center;gap:6px;padding:4px"><div style="width:100%;height:14%;background:var(--surface-2);border-radius:5px"></div><div style="width:74%;flex:1;background:var(--green-soft);border:1px solid var(--green);border-radius:6px"></div></div>`,
    },
    {
      id: "airy", name: "Airy Spacious", badge: "New",
      desc: "Extra card padding, generous whitespace, and rounded calm spacing throughout.",
      wire: `<div style="width:20%;background:var(--surface-2);border-radius:6px"></div><div style="flex:1;display:flex;flex-direction:column;gap:8px;padding:4px"><div style="flex:1;background:var(--surface-2);border-radius:10px"></div><div style="flex:1;background:var(--green-soft);border:1px solid var(--green);border-radius:10px"></div></div>`,
    },
    {
      id: "editorial", name: "Wide Editorial", badge: "New",
      desc: "Single-column centered reading layout — super easy to scan top to bottom.",
      wire: `<div style="flex:1;display:flex;flex-direction:column;align-items:center;gap:6px;padding:4px"><div style="width:66%;flex:1;background:var(--surface-2);border-radius:8px"></div><div style="width:66%;flex:1;background:var(--green-soft);border:1px solid var(--green);border-radius:8px"></div></div>`,
    },
  ];

  const SIMPLE_APPS = [
    { view: "complete_overview", label: "Life Hub", icon: "✦", grad: "linear-gradient(135deg,#00c805,#009944)" },
    { view: "my_day", label: "My Day", icon: "☀", grad: "linear-gradient(135deg,#ffb703,#fb8500)", sec: "my_day" },
    { view: "daily_checkin", label: "Check-In", icon: "✓", grad: "linear-gradient(135deg,#10b981,#047857)", sec: "daily_checkin" },
    { view: "calendar", label: "Calendar", icon: "📅", grad: "linear-gradient(135deg,#ff453a,#d70015)", sec: "calendar" },
    { view: "planner", label: "Planner", icon: "🗓", grad: "linear-gradient(135deg,#10b981,#0284c7)", sec: "planner" },
    { view: "reminders", label: "Reminders", icon: "☑", grad: "linear-gradient(135deg,#0a84ff,#0051c7)", sec: "reminders" },
    { view: "routines", label: "Routines", icon: "🔁", grad: "linear-gradient(135deg,#10b981,#0d9488)", sec: "routines" },
    { view: "shopping", label: "Shopping List", icon: "🛒", grad: "linear-gradient(135deg,#00c805,#059669)", sec: "shopping" },
    { view: "email", label: "Mail", icon: "✉", grad: "linear-gradient(135deg,#0ea5e9,#2563eb)", sec: "email" },
    { view: "overview", label: "Money", icon: "◈", grad: "linear-gradient(135deg,#22c55e,#15803d)" },
    { view: "transactions", label: "Spending", icon: "⇄", grad: "linear-gradient(135deg,#3b82f6,#1d4ed8)" },
    { view: "subscriptions", label: "Bills", icon: "↻", grad: "linear-gradient(135deg,#8b5cf6,#6d28d9)", sec: "subscriptions" },
    { view: "accounts", label: "Accounts", icon: "▤", grad: "linear-gradient(135deg,#06b6d4,#0e7490)" },
    { view: "goals", label: "Goals", icon: "◎", grad: "linear-gradient(135deg,#ec4899,#be185d)", sec: "goals" },
    { view: "spark", label: "Spark", icon: "⚡", grad: "linear-gradient(135deg,#f59e0b,#d97706)", sec: "spark" },
    { view: "paystubs", label: "Work Pay", icon: "◫", grad: "linear-gradient(135deg,#14b8a6,#0f766e)", sec: "paystubs" },
    { view: "tax_center", label: "Taxes", icon: "§", grad: "linear-gradient(135deg,#64748b,#334155)", sec: "taxes" },
    { view: "school", label: "School", icon: "🎓", grad: "linear-gradient(135deg,#6366f1,#4338ca)", sec: "school" },
    { view: "assignments", label: "Homework", icon: "📝", grad: "linear-gradient(135deg,#f97316,#c2410c)", sec: "assignments" },
    { view: "vehicles", label: "Cars", icon: "🚗", grad: "linear-gradient(135deg,#ef4444,#b91c1c)", sec: "vehicles" },
    { view: "notes", label: "Notes", icon: "✎", grad: "linear-gradient(135deg,#eab308,#ca8a04)", sec: "notes" },
    { view: "safe_vault", label: "Safe", icon: "🔐", grad: "linear-gradient(135deg,#0f766e,#115e59)", sec: "safe_vault" },
    { view: "passwords", label: "Passwords", icon: "🔑", grad: "linear-gradient(135deg,#475569,#1e293b)", sec: "passwords" },
    { view: "disc_golf", label: "Disc Golf", icon: "🥏", grad: "linear-gradient(135deg,#84cc16,#4d7c0f)", sec: "disc_golf" },
    { view: "wellness", label: "Health", icon: "♥", grad: "linear-gradient(135deg,#f43f5e,#be123c)", sec: "wellness" },
    { view: "medications", label: "Meds", icon: "💊", grad: "linear-gradient(135deg,#0a84ff,#5e5ce6)", sec: "medications" },
    { view: "running", label: "Running", icon: "🏃", grad: "linear-gradient(135deg,#fc4c02,#c23b00)", sec: "running" },
    { view: "settings", label: "Themes", icon: "🎨", grad: "linear-gradient(135deg,#a855f7,#7e22ce)", settingsTab: "themes" },
    { view: "settings", label: "Settings", icon: "⚙", grad: "linear-gradient(135deg,#6b7280,#374151)", settingsTab: "general" },
    { view: "help", label: "Help", icon: "❓", grad: "linear-gradient(135deg,#0ea5e9,#0369a1)" },
  ];

  const SIMPLE_DIVISIONS = [
    { label: "Daily Hub & Tasks", views: ["complete_overview", "my_day", "daily_checkin", "calendar", "planner", "reminders", "routines", "shopping", "email"] },
    { label: "Finance & Wealth", views: ["overview", "transactions", "subscriptions", "accounts", "goals"] },
    { label: "Disc Golf & Running", views: ["disc_golf", "running"] },
    { label: "Health & Wellness", views: ["wellness", "medications"] },
    { label: "Work & School", views: ["spark", "paystubs", "tax_center", "school", "assignments"] },
    { label: "Life, Cars & Vault", views: ["vehicles", "notes", "safe_vault", "passwords"] },
    { label: "Settings & Full Archive", views: ["settings", "everything", "help"] },
  ];

  function renderSimpleLauncher(state, disabledSet) {
    const dis = disabledSet || new Set();
    const apps = SIMPLE_APPS.filter((a) => !a.sec || !dis.has(a.sec));
    const h = new Date().getHours();
    const greet = h < 12 ? "Good morning" : h < 18 ? "Good afternoon" : "Good evening";
    const renderTile = (a) => `
      <button type="button" class="simple-app-tile" data-simple-open="${esc(a.view)}" ${a.settingsTab ? `data-simple-stab="${esc(a.settingsTab)}"` : ""}>
        <div class="simple-app-icon" style="background:${a.grad}">${a.icon}</div>
        <div class="simple-app-label">${esc(a.label)}</div>
      </button>`;
    const groupedHtml = SIMPLE_DIVISIONS.map((div) => {
      const items = div.views.map((vw) => apps.find((a) => a.view === vw && (!a.settingsTab || a.settingsTab === "general"))).filter(Boolean);
      if (div.label === "Settings & Full Archive") {
        const themesTile = apps.find((a) => a.view === "settings" && a.settingsTab === "themes");
        if (themesTile) items.splice(1, 0, themesTile);
        if (settings.dev_everything_tab_enabled === "true" && !dis.has("everything")) items.push({ view: "everything", label: "Everything", icon: "∞", grad: "linear-gradient(135deg,#8b5cf6,#6d28d9)" });
      }
      if (!items.length) return "";
      return `
        <div style="margin-bottom:22px">
          <div style="font-size:12px;font-weight:800;letter-spacing:0.06em;text-transform:uppercase;color:var(--text-muted);margin:0 0 10px 4px">${esc(div.label)}</div>
          <div class="simple-grid" style="margin-top:0">${items.map(renderTile).join("")}</div>
        </div>`;
    }).join("");
    return `
      <div class="simple-hero">
        <h2>${greet} 👋</h2>
        <div class="muted" style="font-size:14px">Choose a division below — switch layouts anytime inside <strong>Themes</strong> or <strong>Settings</strong></div>
      </div>
      ${groupedHtml}
    `;
  }

  /* =====================================================
   * v2.0.C-beta — BUILT-IN ICON LIBRARY (100+) & RENDERER
   * ===================================================== */
  const BUILTIN_ICONS = [
    { name: "Money & Finance", icons: ["💵", "💰", "💳", "🏦", "💎", "🪙", "📈", "📉", "📊", "🧾", "💸", "🤑", "🏧", "💲", "🔐", "🎯"] },
    { name: "Work & Income", icons: ["💼", "⚡", "🍔", "🚚", "📦", "🛠", "💻", "📱", "🧑‍💻", "⏰", "🌴", "🏥", "🧾", "🏢", "🤝", "📋"] },
    { name: "School & Study", icons: ["🎓", "📚", "📖", "📝", "✏️", "🧪", "🔬", "🧮", "🖥️", "📐", "🎨", "🎵", "🧠", "🏆", "📌", "🗓️"] },
    { name: "Life & Home", icons: ["🏠", "🔑", "🛒", "🍕", "☕", "🍽️", "🧺", "🧹", "💡", "💧", "📶", "📺", "🐶", "🐱", "🌱", "🎁"] },
    { name: "Fitness & Hobbies", icons: ["🏃", "🥏", "🏋️", "🚴", "🏊", "⚽", "🏀", "🎾", "🧘", "❤️", "🔥", "⏱️", "🥾", "⛰️", "🎮", "📷"] },
    { name: "Cars & Travel", icons: ["🚗", "🚙", "🛻", "🏍️", "⛽", "🛞", "🔧", "🛢️", "🧼", "✈️", "🧳", "🗺️", "🏨", "🅿️", "🚦", "🛣️"] },
    { name: "Reminders & Flags", icons: ["☑", "⭐", "🚩", "🔔", "❗", "✨", "💡", "📅", "🔄", "🛡️", "🔒", "📂", "🏷", "⚙️", "🧩", "❤️‍🔥"] },
  ];

  function formatIcon(icon, fallback = "•") {
    const ic = String(icon || "").trim();
    if (!ic) return fallback;
    if (ic.startsWith("/api/icons/") || ic.startsWith("http://") || ic.startsWith("https://")) {
      return `<img class="custom-icon-img" src="${esc(ic)}" alt="icon" />`;
    }
    return esc(ic);
  }

  function renderPlanner(data, state) {
    const mode = (state && state.mode) || "basic";
    const pView = (state && state.plannerView) || data.view_mode || "week";
    const stats = data.stats || {};
    const dn = data.daily_note || {};
    const sel = data.selected_day || { date: data.focus_date, timed: [], all_day: [] };
    const weekDays = data.week_days || [];
    const agendaDays = data.agenda_days || [];
    const inbox = data.inbox || { reminders: [], assignments: [], overdue_count: 0 };

    const kindBadge = (k) => {
      const m = {
        timeblock: "Block", focus: "Focus", routine: "Routine", task: "Task",
        shift: "Shift", bill: "Bill", subscription: "Sub", payday: "Payday",
        assignment: "School", reminder: "Reminder", appointment: "Appt",
        upkeep: "Upkeep", wellness: "Workout", running: "Run", disc_golf: "Disc Golf", external: "Synced",
      };
      return m[k] || k;
    };

    const renderItemCard = (it, compact = false) => {
      const canToggle = it.source === "planner" || it.source === "reminder";
      const timeTxt = it.start_time ? `${esc(it.start_time)}${it.end_time ? "–" + esc(it.end_time) : ""}` : "";
      return `<div class="planner-item ${it.is_done ? "is-done" : ""}" style="border-left-color:${esc(it.color || "#00c805")}">
        <div class="planner-item-top">
          ${canToggle ? `<input type="checkbox" ${it.is_done ? "checked" : ""} data-planner-toggle="${it.source}:${it.id}" style="width:14px;height:14px;accent-color:var(--green);margin-top:1px;flex-shrink:0;cursor:pointer" />` : `<span style="width:7px;height:7px;border-radius:50%;background:${esc(it.color || "#3b82f6")};margin-top:5px;flex-shrink:0"></span>`}
          <span class="planner-item-title">${esc(it.title)}</span>
          ${it.source === "planner" ? `<button type="button" class="link-btn danger" data-del-planner-block="${it.id}" style="font-size:11px;padding:0 2px" title="Delete block">×</button>` : ""}
        </div>
        <div class="planner-item-meta">
          ${timeTxt ? `<span><strong>${timeTxt}</strong></span>` : ""}
          <span>${esc(kindBadge(it.kind))}</span>
          ${it.amount ? `<span class="${it.kind === "payday" || it.kind === "shift" ? "pos" : "neg"}">${money(it.amount)}</span>` : ""}
          ${!compact && it.nav && it.source !== "planner" ? `<button type="button" class="link-btn" data-nav="${esc(it.nav)}" style="font-size:10px;padding:0">Open →</button>` : ""}
        </div>
      </div>`;
    };

    const hours = [];
    for (let h = 6; h <= 22; h++) hours.push(h);
    const fmtHour = (h) => (h === 12 ? "12 PM" : h > 12 ? `${h - 12} PM` : `${h} AM`);
    const itemHour = (st) => {
      if (!st || !st.includes(":")) return null;
      const hh = parseInt(st.split(":")[0], 10);
      return Number.isFinite(hh) ? hh : null;
    };

    const dayViewHtml = `
      <div class="grid g-main-side" style="gap:16px;align-items:start">
        <div class="card">
          <div class="card-header" style="flex-wrap:wrap;gap:8px">
            <div>
              <div class="card-title">🗓 ${esc(sel.weekday || "")} ${esc(sel.month_short || "")} ${esc(sel.day_num || "")} <span class="muted" style="font-weight:500;font-size:12px">(${esc(sel.date || "")})</span></div>
              <div class="card-subtitle">Click any hour slot to drop in a custom focus block or task • Live-linked to Calendar, Reminders &amp; Shifts</div>
            </div>
            <button type="button" class="btn btn-primary btn-sm" data-planner-add-date="${esc(sel.date)}">+ Add Block</button>
          </div>
          ${sel.all_day && sel.all_day.length ? `
            <div style="margin-bottom:12px">
              <div class="muted" style="font-size:10.5px;font-weight:700;text-transform:uppercase;letter-spacing:0.06em;margin-bottom:6px">All-Day / Due Today (${sel.all_day.length})</div>
              <div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(210px,1fr));gap:7px">
                ${sel.all_day.map((it) => renderItemCard(it)).join("")}
              </div>
            </div>
          ` : ""}
          <div class="planner-timeline">
            ${hours.map((h) => {
              const hhStr = String(h).padStart(2, "0") + ":00";
              const slotItems = (sel.timed || []).filter((it) => {
                const ih = itemHour(it.start_time);
                return ih === h || (h === 6 && ih !== null && ih < 6) || (h === 22 && ih !== null && ih > 22);
              });
              return `<div class="planner-hour-row">
                <div class="planner-hour-lbl">${fmtHour(h)}</div>
                <div class="planner-hour-slot" data-planner-slot="${esc(sel.date)}|${hhStr}" title="Click to add a block at ${fmtHour(h)}">
                  ${slotItems.length ? slotItems.map((it) => renderItemCard(it)).join("") : `<span class="muted" style="font-size:10.5px;opacity:0.42">+ ${fmtHour(h)}</span>`}
                </div>
              </div>`;
            }).join("")}
          </div>
        </div>

        <div style="display:flex;flex-direction:column;gap:14px">
          <div class="card">
            <div class="card-header" style="margin-bottom:10px">
              <div>
                <div class="card-title">🎯 Daily Focus &amp; Top 3</div>
                <div class="card-subtitle">Set your intention for ${esc(sel.date)}</div>
              </div>
            </div>
            <form id="planner-daily-form" style="display:flex;flex-direction:column;gap:9px">
              <input type="hidden" name="note_date" value="${esc(sel.date)}" />
              <div class="form-field">
                <label>Daily Theme / Word</label>
                <input type="text" name="theme_word" placeholder="e.g. Deep focus, Catch up, Rest..." value="${esc(dn.theme_word || "")}" />
              </div>
              <div class="planner-top3-row">
                <input type="checkbox" name="top1_done" ${dn.top1_done ? "checked" : ""} />
                <input type="text" name="top1" placeholder="#1 Priority for today..." value="${esc(dn.top1 || "")}" />
              </div>
              <div class="planner-top3-row">
                <input type="checkbox" name="top2_done" ${dn.top2_done ? "checked" : ""} />
                <input type="text" name="top2" placeholder="#2 Priority..." value="${esc(dn.top2 || "")}" />
              </div>
              <div class="planner-top3-row">
                <input type="checkbox" name="top3_done" ${dn.top3_done ? "checked" : ""} />
                <input type="text" name="top3" placeholder="#3 Priority..." value="${esc(dn.top3 || "")}" />
              </div>
              ${mode === "advanced" || mode === "analyst" ? `
                <div class="form-field">
                  <label>Brain Dump / Notes</label>
                  <textarea name="brain_dump" rows="3" placeholder="Quick thoughts, errands, or follow-ups...">${esc(dn.brain_dump || "")}</textarea>
                </div>
              ` : ""}
              <button type="submit" class="btn btn-primary btn-sm" style="align-self:flex-end">Save Focus Sheet</button>
            </form>
          </div>

          <div class="card">
            <div class="card-header" style="margin-bottom:8px">
              <div>
                <div class="card-title">📥 Unscheduled / Overdue Inbox</div>
                <div class="card-subtitle">${inbox.reminders.length} reminders • ${inbox.assignments.length} assignments</div>
              </div>
              ${inbox.overdue_count ? `<span class="badge badge-red">${inbox.overdue_count} overdue</span>` : ""}
            </div>
            <div style="display:flex;flex-direction:column;gap:6px;max-height:280px;overflow-y:auto">
              ${inbox.reminders.map((r) => `
                <div class="list-row" style="padding:7px 9px;background:var(--surface-2);border-radius:8px">
                  <div style="min-width:0;flex:1">
                    <div style="font-weight:600;font-size:12px">${esc(r.title)}</div>
                    <div class="muted" style="font-size:10.5px">${r.is_overdue ? `<span class="neg">Overdue ${esc(r.due_date)}</span>` : r.due_date ? esc(r.due_date) : "Undated"} • ${esc(r.list_name || "Inbox")}</div>
                  </div>
                  <button type="button" class="btn btn-ghost btn-sm" style="padding:2px 8px;font-size:10.5px" data-plan-inbox="${esc(r.title)}" data-plan-kind="reminder" data-plan-id="${r.id}" data-plan-date="${esc(sel.date)}">Plan →</button>
                </div>
              `).join("")}
              ${inbox.assignments.slice(0, 8).map((a) => `
                <div class="list-row" style="padding:7px 9px;background:var(--surface-2);border-radius:8px">
                  <div style="min-width:0;flex:1">
                    <div style="font-weight:600;font-size:12px">${esc(a.title)}</div>
                    <div class="muted" style="font-size:10.5px">${a.is_overdue ? `<span class="neg">Overdue ${esc(a.due_date)}</span>` : `Due ${esc(a.due_date || "TBD")}`} • ${esc(a.course || "School")}</div>
                  </div>
                  <button type="button" class="btn btn-ghost btn-sm" style="padding:2px 8px;font-size:10.5px" data-plan-inbox="${esc(a.title)}" data-plan-kind="assignment" data-plan-id="${a.id}" data-plan-date="${esc(sel.date)}">Plan →</button>
                </div>
              `).join("")}
              ${!inbox.reminders.length && !inbox.assignments.length ? `<div class="muted" style="font-size:12px">Inbox is clear — everything is scheduled!</div>` : ""}
            </div>
          </div>
        </div>
      </div>
    `;

    const weekViewHtml = `
      <div class="planner-week-grid mb-16">
        ${weekDays.map((d) => {
          const allItems = [...(d.timed || []), ...(d.all_day || [])];
          return `<div class="planner-day-col ${d.is_today ? "is-today" : ""} ${d.is_selected ? "is-selected" : ""}">
            <div class="planner-day-hdr" data-planner-focus="${esc(d.date)}" title="Open day planner for ${esc(d.date)}">
              <div>
                <div class="pd-day">${esc(d.weekday)} ${esc(d.month_short)}</div>
                <div class="pd-num">${d.day_num}</div>
              </div>
              <div style="text-align:right">
                <div class="muted" style="font-size:10px">${d.total_items} items</div>
                ${d.total_hours > 0 ? `<div style="font-size:10px;font-weight:700;color:var(--green)">${d.total_hours}h</div>` : ""}
              </div>
            </div>
            <div style="display:flex;flex-direction:column;gap:6px;flex:1">
              ${allItems.length ? allItems.map((it) => renderItemCard(it, true)).join("") : `<div class="muted" style="font-size:11px;font-style:italic;padding:8px 2px">Free day</div>`}
            </div>
            <button type="button" class="btn btn-ghost btn-sm" style="width:100%;font-size:11px;padding:4px 8px" data-planner-add-date="${esc(d.date)}">+ Block</button>
          </div>`;
        }).join("")}
      </div>
    `;

    const agendaViewHtml = `
      <div class="card">
        <div class="card-header">
          <div>
            <div class="card-title">14-Day Unified Agenda</div>
            <div class="card-subtitle">Every scheduled block, shift, bill, reminder, assignment, workout &amp; synced event</div>
          </div>
          <button type="button" class="btn btn-primary btn-sm" data-planner-add-date="${esc(sel.date)}">+ Add Block</button>
        </div>
        <div style="display:flex;flex-direction:column;gap:12px">
          ${agendaDays.map((d) => {
            const allItems = [...(d.timed || []), ...(d.all_day || [])];
            if (!allItems.length && !d.is_today) return "";
            return `<div style="border-bottom:1px solid var(--border-subtle);padding-bottom:10px">
              <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px">
                <button type="button" class="link-btn" data-planner-focus="${esc(d.date)}" style="font-size:13px;font-weight:700;color:${d.is_today ? "var(--green)" : "var(--text)"}">${esc(d.weekday)}, ${esc(d.month_short)} ${d.day_num}${d.is_today ? " • Today" : ""}</button>
                <span class="muted" style="font-size:11px">${allItems.length} item(s)${d.bills_due > 0 ? ` • ${money(d.bills_due)} bills` : ""}</span>
              </div>
              <div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(250px,1fr));gap:7px">
                ${allItems.length ? allItems.map((it) => renderItemCard(it)).join("") : `<span class="muted" style="font-size:12px">Nothing planned yet.</span>`}
              </div>
            </div>`;
          }).join("")}
        </div>
      </div>
    `;

    return `
      <div class="card mb-16">
        <div class="card-header" style="margin-bottom:0;flex-wrap:wrap;gap:10px">
          <div class="subtabs">
            <button type="button" class="subtab-btn ${pView === "day" ? "active" : ""}" data-planner-view="day">Day Timeline</button>
            <button type="button" class="subtab-btn ${pView === "week" ? "active" : ""}" data-planner-view="week">Weekly Board</button>
            <button type="button" class="subtab-btn ${pView === "agenda" ? "active" : ""}" data-planner-view="agenda">14-Day Agenda</button>
          </div>
          <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap">
            <button type="button" class="btn btn-ghost btn-sm" data-planner-nav="-1">‹ Prev</button>
            <button type="button" class="btn btn-ghost btn-sm" data-planner-nav="0">Today</button>
            <button type="button" class="btn btn-ghost btn-sm" data-planner-nav="1">Next ›</button>
            <button type="button" class="btn btn-ghost btn-sm" data-nav="calendar">📅 Calendar</button>
            <button type="button" class="btn btn-ghost btn-sm" data-nav="reminders">☑ Reminders</button>
            <button type="button" class="btn btn-primary btn-sm" data-action="add-planner-block">+ Time Block</button>
          </div>
        </div>
      </div>

      ${mode !== "simple" ? `
        <div class="grid g-4 mb-16">
          <div class="kpi-card">
            <div class="kpi-label">Week Range</div>
            <div class="kpi-value" style="font-size:18px">${esc((data.week_start || "").slice(5))} → ${esc((data.week_end || "").slice(5))}</div>
            <div class="kpi-meta">${stats.week_blocks || 0} custom blocks planned</div>
          </div>
          <div class="kpi-card">
            <div class="kpi-label">Planned Focus Hours</div>
            <div class="kpi-value pos num">${stats.week_focus_hours || 0}h</div>
            <div class="kpi-meta">Shift hours: ${stats.week_shift_hours || 0}h (${stats.focus_ratio_pct || 0}% focus)</div>
          </div>
          <div class="kpi-card">
            <div class="kpi-label">Bills &amp; Subs Due</div>
            <div class="kpi-value ${(stats.week_bills_due || 0) > 0 ? "neg" : ""} num">${money(stats.week_bills_due || 0)}</div>
            <div class="kpi-meta">Overdue inbox: ${inbox.overdue_count || 0} item(s)</div>
          </div>
          <div class="kpi-card">
            <div class="kpi-label">${mode === "analyst" ? "Peak Load / Completion" : "Completion Rate"}</div>
            <div class="kpi-value num">${stats.week_completion_pct || 0}%</div>
            <div class="kpi-meta">${stats.week_done || 0}/${stats.week_actionable || 0} done${mode === "analyst" ? ` • Peak: ${esc(stats.peak_day || "—")}` : ""}</div>
          </div>
        </div>
      ` : ""}

      ${pView === "day" ? dayViewHtml : pView === "agenda" ? agendaViewHtml : weekViewHtml}
    `;
  }

  const SIDEBAR_ITEMS_META = [
    { key: "complete_overview", icon: "✦", defaultLabel: "Life Hub Overview", group: "Hub" },
    { key: "my_day", icon: "☀", defaultLabel: "My Day", group: "Hub" },
    { key: "daily_checkin", icon: "✓", defaultLabel: "Daily Check-In", group: "Hub" },
    { key: "planner", icon: "🗓", defaultLabel: "Planner", group: "Hub" },
    { key: "calendar", icon: "📅", defaultLabel: "Calendar", group: "Hub" },
    { key: "reminders", icon: "☑", defaultLabel: "Reminders", group: "Hub" },
    { key: "routines", icon: "🔁", defaultLabel: "Routines", group: "Hub" },
    { key: "shopping", icon: "🛒", defaultLabel: "Shopping List", group: "Hub" },
    { key: "email", icon: "✉", defaultLabel: "Mail", group: "Hub" },
    { key: "overview", icon: "◈", defaultLabel: "Finance Dashboard", group: "Hub" },
    { key: "metrics", icon: "∿", defaultLabel: "Metrics & Trends", group: "Finance" },
    { key: "transactions", icon: "⇄", defaultLabel: "Transactions", group: "Finance" },
    { key: "subscriptions", icon: "↻", defaultLabel: "Subscriptions & Bills", group: "Finance" },
    { key: "accounts", icon: "▤", defaultLabel: "Accounts & Debts", group: "Finance" },
    { key: "credit", icon: "★", defaultLabel: "Credit Monitoring", group: "Finance" },
    { key: "investments", icon: "↗", defaultLabel: "IRAs & Stocks", group: "Finance" },
    { key: "goals", icon: "◎", defaultLabel: "Goals", group: "Finance" },
    { key: "spark", icon: "⚡", defaultLabel: "Walmart Spark", group: "Income" },
    { key: "paystubs", icon: "◫", defaultLabel: "Jobs & Paystubs", group: "Income" },
    { key: "work_schedule", icon: "◴", defaultLabel: "Work Schedule", group: "Income" },
    { key: "tree:taxes", icon: "§", defaultLabel: "Taxes", group: "Income" },
    { key: "school", icon: "🎓", defaultLabel: "School & Semesters", group: "School" },
    { key: "assignments", icon: "☑", defaultLabel: "Assignments", group: "School" },
    { key: "vehicles", icon: "🚗", defaultLabel: "Vehicles", group: "Life & Assets" },
    { key: "schedule", icon: "◷", defaultLabel: "Schedule & Upkeep", group: "Life & Assets" },
    { key: "notes", icon: "✎", defaultLabel: "Notes", group: "Life & Assets" },
    { key: "safe_vault", icon: "🔐", defaultLabel: "Safe & Vault", group: "Life & Assets" },
    { key: "passwords", icon: "🔑", defaultLabel: "Passwords", group: "Life & Assets" },
    { key: "tree:disc_golf", icon: "◎", defaultLabel: "Disc Golf", group: "Hobbies & Health" },
    { key: "tree:wellness", icon: "♥", defaultLabel: "Wellness", group: "Hobbies & Health" },
    { key: "medications", icon: "💊", defaultLabel: "Medications", group: "Hobbies & Health" },
    { key: "tree:running", icon: "🏃", defaultLabel: "Running Log", group: "Hobbies & Health" },
    { key: "settings", icon: "⚙", defaultLabel: "Settings & Rules", group: "System" },
    { key: "help", icon: "?", defaultLabel: "Help & Guide", group: "System" },
    { key: "changelog", icon: "≡", defaultLabel: "Changelog", group: "System" },
  ];

  function renderMedications(data, state) {
    const mode = (state && state.mode) || "basic";
    const mTab = (state && state.medTab) || "today";
    const stats = data.stats || {};
    const due = data.due_today || [];
    const meds = data.medications || [];
    const logs = data.recent_logs || [];
    const series = data.daily_series || [];

    const activeSched = meds.filter((m) => m.is_active && ["daily", "weekly", "interval"].includes(m.schedule_type));
    const activePrn = meds.filter((m) => m.is_active && m.schedule_type === "as_needed");
    const oneTimeMeds = meds.filter((m) => m.schedule_type === "one_time");
    const archivedMeds = meds.filter((m) => !m.is_active && m.schedule_type !== "one_time");
    const lowMeds = meds.filter((m) => m.is_low_supply);

    const schedLabel = (m) => {
      const t = m.schedule_type;
      if (t === "daily") return `Daily • ${(m.times || []).join(", ")}`;
      if (t === "weekly") {
        const dn = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
        return `Weekly (${(m.days || []).map((i) => dn[i] || i).join(",")}) • ${(m.times || []).join(", ")}`;
      }
      if (t === "interval") return `Every ${m.interval_hours || 24}h`;
      if (t === "as_needed") return "As Needed (PRN)";
      if (t === "one_time") return `One-Time${m.start_date ? " • " + m.start_date : ""}`;
      return t;
    };

    const formIcon = (f) => ({
      tablet: "💊", capsule: "💊", liquid: "🧴", injection: "💉", inhaler: "🌬",
      patch: "🩹", drops: "💧", cream: "🧴", gummy: "🍬", other: "⚗",
    }[f] || "💊");

    const medCard = (m) => `
      <div class="med-card" style="--med-color:${esc(m.color_hex || "#0a84ff")}">
        <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:10px">
          <div style="display:flex;gap:10px;align-items:center;min-width:0">
            <div class="med-pill-badge" style="--med-color:${esc(m.color_hex || "#0a84ff")}">${esc(m.icon || formIcon(m.form))}</div>
            <div style="min-width:0">
              <div style="font-weight:700;font-size:14.5px;display:flex;align-items:center;gap:6px;flex-wrap:wrap">
                <span>${esc(m.name)}</span>
                ${m.is_low_supply ? `<span class="badge badge-red" style="font-size:9.5px">Low Supply</span>` : ""}
              </div>
              <div class="muted" style="font-size:11.5px">${esc(m.dosage_display || m.form)} • ${esc(m.med_type)}</div>
            </div>
          </div>
          <div style="display:flex;gap:6px;flex-shrink:0">
            <button type="button" class="btn btn-primary btn-sm" style="padding:4px 9px;font-size:11px" data-med-quick-take="${m.id}">✓ Take</button>
            <button type="button" class="link-btn" data-edit-med="${m.id}">Edit</button>
            <button type="button" class="link-btn danger" data-del-med="${m.id}">×</button>
          </div>
        </div>
        <div style="font-size:12px;color:var(--text-secondary);display:flex;gap:6px;flex-wrap:wrap;align-items:center">
          <span class="badge badge-neutral">${esc(schedLabel(m))}</span>
          ${m.take_with_food ? `<span class="badge badge-amber">🍽 With food</span>` : ""}
          ${m.adherence_30d !== null && m.adherence_30d !== undefined ? `<span class="badge ${m.adherence_30d >= 85 ? "badge-green" : m.adherence_30d >= 60 ? "badge-amber" : "badge-red"}">${m.adherence_30d}% (30d)</span>` : ""}
        </div>
        ${(m.pills_remaining !== null && m.pills_remaining !== undefined) ? `
          <div style="font-size:11.5px;display:flex;justify-content:space-between;align-items:center">
            <span class="${m.is_low_supply ? "neg" : "muted"}">Supply: <strong>${m.pills_remaining}</strong> left${m.days_supply ? ` (~${m.days_supply} days)` : ""}</span>
            ${m.refill_qty ? `<span class="muted">Refill qty: ${m.refill_qty}</span>` : ""}
          </div>
        ` : ""}
        ${(mode === "advanced" || mode === "analyst") ? `
          <div class="muted" style="font-size:11px;line-height:1.45;border-top:1px solid var(--border-subtle);padding-top:7px">
            ${m.purpose ? `<div><strong>Purpose:</strong> ${esc(m.purpose)}</div>` : ""}
            ${m.prescriber ? `<div><strong>Prescriber:</strong> ${esc(m.prescriber)}${m.pharmacy ? ` • ${esc(m.pharmacy)}` : ""}</div>` : ""}
            ${m.rx_number ? `<div><strong>Rx #:</strong> ${esc(m.rx_number)}</div>` : ""}
            ${m.side_effects ? `<div><strong>Side effects:</strong> ${esc(m.side_effects)}</div>` : ""}
            ${m.notes ? `<div>${esc(m.notes)}</div>` : ""}
          </div>
        ` : ""}
      </div>
    `;

    const todayHtml = `
      <div class="card mb-16">
        <div class="card-header" style="flex-wrap:wrap;gap:8px">
          <div>
            <div class="card-title">Today's Medications (${esc(data.focus_date || data.today)})</div>
            <div class="card-subtitle">${due.length ? "Tap Take to log each scheduled dose — or Skip if missed" : "No scheduled doses for this date. Add a daily med or log a one-time dose!"}</div>
          </div>
          <div style="display:flex;gap:8px;flex-wrap:wrap">
            ${due.some((x) => x.status === "pending") ? `<button type="button" class="btn btn-primary btn-sm" id="btn-med-log-all">✓ Log All Due</button>` : ""}
            <button type="button" class="btn btn-ghost btn-sm" data-action="log-onetime-med">⚡ Log One-Time / PRN</button>
          </div>
        </div>
        <div style="display:flex;flex-direction:column;gap:9px">
          ${due.length ? due.map((it) => `
            <div class="med-dose-row ${it.status === "taken" ? "is-taken" : it.status === "skipped" ? "is-skipped" : ""}" style="--med-color:${esc(it.color_hex)}">
              <div style="display:flex;gap:12px;align-items:center;min-width:0;flex:1">
                <div class="med-pill-badge" style="--med-color:${esc(it.color_hex)}">${esc(it.icon || formIcon(it.form))}</div>
                <div style="min-width:0">
                  <div style="font-weight:700;font-size:14.5px;display:flex;align-items:center;gap:7px;flex-wrap:wrap">
                    <span>${esc(it.name)}</span>
                    ${it.dosage_display ? `<span class="badge badge-neutral" style="font-size:10px">${esc(it.dosage_display)}</span>` : ""}
                    ${it.take_with_food ? `<span class="badge badge-amber" style="font-size:9.5px">With food</span>` : ""}
                    ${it.is_low_supply ? `<span class="badge badge-red" style="font-size:9.5px">Low (${it.pills_remaining} left)</span>` : ""}
                  </div>
                  <div class="muted" style="font-size:12px">
                    ${esc(it.slot_label)}${it.purpose ? ` • ${esc(it.purpose)}` : ""}
                    ${it.status === "taken" ? ` • <strong class="pos">Taken ${it.logged_time ? "at " + esc(it.logged_time) : ""}</strong>` : it.status === "skipped" ? ` • <strong class="neg">Skipped</strong>` : ""}
                  </div>
                </div>
              </div>
              <div style="display:flex;gap:6px;flex-shrink:0;flex-wrap:wrap">
                ${it.status === "pending"
                  ? `<button type="button" class="btn btn-primary btn-sm" data-med-take="${it.med_id}|${esc(it.scheduled_slot)}">✓ Take</button>
                     <button type="button" class="btn btn-ghost btn-sm" data-med-skip="${it.med_id}|${esc(it.scheduled_slot)}">Skip</button>`
                  : `<button type="button" class="btn btn-ghost btn-sm" data-med-undo="${it.log_id}">↺ Undo</button>`}
              </div>
            </div>
          `).join("") : `<div class="muted" style="padding:14px 4px;font-size:13px">No daily or scheduled medications due today. Click <strong>+ Add Medication</strong> to start tracking like Apple Health.</div>`}
        </div>
      </div>

      ${activePrn.length ? `
        <div class="card mb-16">
          <div class="card-header">
            <div>
              <div class="card-title">As Needed (PRN) Quick Log</div>
              <div class="card-subtitle">Tap to record a dose whenever you take it</div>
            </div>
          </div>
          <div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(230px,1fr));gap:10px">
            ${activePrn.map((m) => `
              <div class="med-dose-row" style="--med-color:${esc(m.color_hex)};padding:11px 13px">
                <div style="display:flex;gap:9px;align-items:center;min-width:0">
                  <span style="font-size:19px">${esc(m.icon || "💊")}</span>
                  <div style="min-width:0">
                    <div style="font-weight:700;font-size:13px">${esc(m.name)}</div>
                    <div class="muted" style="font-size:11px">${esc(m.dosage_display || m.form)}${m.logs_30d ? ` • ${m.logs_30d}x/30d` : ""}</div>
                  </div>
                </div>
                <button type="button" class="btn btn-primary btn-sm" style="padding:4px 10px;font-size:11.5px" data-med-quick-take="${m.id}">+ Log</button>
              </div>
            `).join("")}
          </div>
        </div>
      ` : ""}
    `;

    const allMedsHtml = `
      ${lowMeds.length ? `
        <div class="vault-security-banner warn mb-16" style="margin-top:0">
          <span>⚠️</span>
          <div><strong>Refill Reminder:</strong> ${lowMeds.map((m) => `${esc(m.name)} (${m.pills_remaining} left)`).join(", ")}</div>
        </div>
      ` : ""}
      <h3 style="font-size:14.5px;margin-bottom:10px">Scheduled &amp; Daily (${activeSched.length})</h3>
      <div class="med-grid mb-16">
        ${activeSched.length ? activeSched.map(medCard).join("") : `<div class="card muted">No daily/scheduled medications yet.</div>`}
      </div>
      <h3 style="font-size:14.5px;margin-bottom:10px">As Needed / PRN (${activePrn.length})</h3>
      <div class="med-grid mb-16">
        ${activePrn.length ? activePrn.map(medCard).join("") : `<div class="card muted">No as-needed medications added.</div>`}
      </div>
      <h3 style="font-size:14.5px;margin-bottom:10px">One-Time &amp; Short-Course (${oneTimeMeds.length})</h3>
      <div class="med-grid mb-16">
        ${oneTimeMeds.length ? oneTimeMeds.map(medCard).join("") : `<div class="card muted">No one-time doses logged yet.</div>`}
      </div>
      ${archivedMeds.length ? `
        <h3 style="font-size:14.5px;margin-bottom:10px">Paused / Archived (${archivedMeds.length})</h3>
        <div class="med-grid">${archivedMeds.map(medCard).join("")}</div>
      ` : ""}
    `;

    const logHtml = `
      <div class="card">
        <div class="card-header">
          <div>
            <div class="card-title">Dose History (Last 30 Days)</div>
            <div class="card-subtitle">${logs.length} recorded event(s) — click Undo to revert a mistake and restore supply count</div>
          </div>
          <button type="button" class="btn btn-ghost btn-sm" data-action="log-onetime-med">⚡ Log One-Time / PRN</button>
        </div>
        ${logs.length ? `<div class="table-wrap"><table>
          <thead><tr><th>Date</th><th>Time</th><th>Medication</th><th>Schedule</th><th>Status</th><th>Notes</th><th class="right">Action</th></tr></thead>
          <tbody>
            ${logs.map((lg) => `<tr>
              <td class="num">${esc(lg.log_date)}</td>
              <td class="num muted">${esc(lg.log_time || "—")}</td>
              <td><strong>${esc(lg.icon || "💊")} ${esc(lg.med_name)}</strong> ${lg.dosage_amount ? `<span class="muted">${lg.dosage_amount}${esc(lg.dosage_unit || "")}</span>` : ""}</td>
              <td><span class="badge badge-neutral">${esc(lg.schedule_type)}</span></td>
              <td><span class="badge ${lg.status === "taken" ? "badge-green" : "badge-red"}">${esc(lg.status)}</span></td>
              <td class="muted">${esc(lg.dose_taken || lg.notes || "—")}</td>
              <td class="right"><button type="button" class="link-btn danger" data-med-undo="${lg.id}">Undo</button></td>
            </tr>`).join("")}
          </tbody>
        </table></div>` : `<div class="muted" style="font-size:12.5px">No doses logged in the last 30 days.</div>`}
      </div>
    `;

    const analyticsHtml = `
      <div class="card mb-16">
        <div class="card-header">
          <div>
            <div class="card-title">30-Day Adherence Trend</div>
            <div class="card-subtitle">Daily percentage of scheduled doses taken (green = 100%, amber = partial, red = missed)</div>
          </div>
          <span class="badge badge-green">30d avg: ${stats.adherence_30d || 0}%</span>
        </div>
        <div class="med-bar-chart">
          ${series.map((pt) => {
            const h = pt.due === 0 ? 10 : Math.max(8, Math.round(pt.pct));
            const cls = pt.due === 0 ? "none" : pt.pct >= 100 ? "" : pt.pct > 0 ? "partial" : "miss";
            return `<div class="med-bar-col" title="${pt.date}: ${pt.taken}/${pt.due} taken (${pt.pct}%)">
              <div class="med-bar-fill ${cls}" style="height:${h}%"></div>
            </div>`;
          }).join("")}
        </div>
        <div style="display:flex;justify-content:space-between;font-size:10.5px;color:var(--text-muted);margin-top:5px">
          <span>${series[0] ? esc(series[0].label) : ""}</span>
          <span>15 days ago</span>
          <span>Today</span>
        </div>
      </div>

      <div class="card">
        <div class="card-header"><div class="card-title">Per-Medication Adherence &amp; Supply Runway</div></div>
        ${activeSched.length ? `<div class="table-wrap"><table>
          <thead><tr><th>Medication</th><th>Schedule</th><th class="right">Taken / Due (30d)</th><th class="right">Adherence</th><th class="right">Supply Left</th><th class="right">Est. Days</th></tr></thead>
          <tbody>
            ${activeSched.map((m) => `<tr>
              <td><strong>${esc(m.icon || "💊")} ${esc(m.name)}</strong> <span class="muted">${esc(m.dosage_display || "")}</span></td>
              <td class="muted">${esc(schedLabel(m))}</td>
              <td class="right num">${m.taken_30d}/${m.due_30d}</td>
              <td class="right num ${m.adherence_30d >= 85 ? "pos" : m.adherence_30d >= 60 ? "" : "neg"}"><strong>${m.adherence_30d !== null ? m.adherence_30d + "%" : "—"}</strong></td>
              <td class="right num ${m.is_low_supply ? "neg" : ""}">${m.pills_remaining !== null && m.pills_remaining !== undefined ? m.pills_remaining : "—"}</td>
              <td class="right num muted">${m.days_supply !== null && m.days_supply !== undefined ? `~${m.days_supply}d` : "—"}</td>
            </tr>`).join("")}
          </tbody>
        </table></div>` : `<div class="muted" style="font-size:12.5px">Add a daily/weekly medication to see adherence analytics.</div>`}
      </div>
    `;

    return `
      <div class="med-hero-card">
        <div style="display:flex;align-items:center;gap:16px">
          <div class="med-ring" style="--med-pct:${stats.total_due_today ? stats.pct_today : 100}">
            <span>${stats.total_due_today ? `${Math.round(stats.pct_today)}%` : "✓"}</span>
          </div>
          <div>
            <div style="font-size:18px;font-weight:800;letter-spacing:-0.02em">
              ${stats.total_due_today ? `${stats.taken_today} of ${stats.total_due_today} doses taken` : "All clear today"}
            </div>
            <div class="muted" style="font-size:12.5px">
              ${stats.streak_days ? `🔥 ${stats.streak_days}-day streak` : "Start your daily streak"} • ${stats.active_count || 0} active med(s)${stats.low_supply_count ? ` • <span class="neg">${stats.low_supply_count} low supply</span>` : ""}
            </div>
          </div>
        </div>
        <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center">
          <button type="button" class="btn btn-ghost btn-sm" data-med-nav="-1">‹ Prev Day</button>
          <button type="button" class="btn btn-ghost btn-sm" data-med-nav="0">Today</button>
          <button type="button" class="btn btn-ghost btn-sm" data-med-nav="1">Next ›</button>
          <button type="button" class="btn btn-ghost btn-sm" data-action="log-onetime-med">⚡ One-Time Dose</button>
          <button type="button" class="btn btn-primary btn-sm" data-action="add-medication">+ Add Medication</button>
        </div>
      </div>

      ${mode !== "simple" ? `
        <div class="grid g-4 mb-16">
          <div class="kpi-card">
            <div class="kpi-label">7-Day Adherence</div>
            <div class="kpi-value ${(stats.adherence_7d || 0) >= 85 ? "pos" : ""} num">${stats.adherence_7d || 0}%</div>
            <div class="kpi-meta">30-day avg: ${stats.adherence_30d || 0}%</div>
          </div>
          <div class="kpi-card">
            <div class="kpi-label">Current Streak</div>
            <div class="kpi-value pos num">${stats.streak_days || 0}d</div>
            <div class="kpi-meta">Skipped (30d): ${stats.skipped_30d || 0}</div>
          </div>
          <div class="kpi-card">
            <div class="kpi-label">PRN / One-Time (30d)</div>
            <div class="kpi-value num">${stats.prn_logs_30d || 0}</div>
            <div class="kpi-meta">${stats.as_needed_count || 0} PRN • ${stats.one_time_count || 0} one-time</div>
          </div>
          <div class="kpi-card">
            <div class="kpi-label">Low Supply Alerts</div>
            <div class="kpi-value ${(stats.low_supply_count || 0) > 0 ? "neg" : "pos"} num">${stats.low_supply_count || 0}</div>
            <div class="kpi-meta">Refill warnings active</div>
          </div>
        </div>
      ` : ""}

      <div class="card mb-16" style="padding:10px 14px">
        <div class="subtabs">
          <button type="button" class="subtab-btn ${mTab === "today" ? "active" : ""}" data-med-tab="today">Today (${due.length})</button>
          <button type="button" class="subtab-btn ${mTab === "meds" ? "active" : ""}" data-med-tab="meds">All Medications (${meds.length})</button>
          <button type="button" class="subtab-btn ${mTab === "log" ? "active" : ""}" data-med-tab="log">History Log (${logs.length})</button>
          ${mode === "advanced" || mode === "analyst" ? `<button type="button" class="subtab-btn ${mTab === "analytics" ? "active" : ""}" data-med-tab="analytics">Adherence Analytics</button>` : ""}
        </div>
      </div>

      ${mTab === "meds" ? allMedsHtml : mTab === "log" ? logHtml : mTab === "analytics" ? analyticsHtml : todayHtml}
    `;
  }

  function renderHelp(state) {
    const meta = (state && state.meta) || {};
    const appVer = meta.app_version || "2.6.5";
    const q = ((state && state.helpSearch) || "").trim();
    const cards = [
      {
        id: "start",
        title: "🚀 Getting Started & First-Time Setup",
        tags: "install download start fresh linux windows cachyos kde plasma python electron run.sh run.bat preset",
        steps: [
          `<strong>How it works:</strong> LifeLedger runs <strong>100% locally on your computer</strong> — there is no cloud account, no subscription, and no internet required. Everything saves in one private database file: <span class="help-code">data/pulse_finance.db</span>.`,
          `<strong>Start Fresh Presets:</strong> Click <strong>Start fresh</strong> at the bottom of the left sidebar anytime to clear the sample demo data and pick one of 5 presets: <em>Blank Clean Slate</em>, <em>Finance Only</em>, <em>College Student</em>, <em>Gig Driver &amp; Hustler</em>, or <em>Minimalist / Easy Mode</em>.`,
          `<strong>Installing on Windows:</strong> Easiest option: download <span class="help-code">LifeLedger-Setup.exe</span> from GitHub Releases and run it (no admin rights needed, adds Desktop &amp; Start Menu shortcuts). <em>Portable option:</em> unzip <span class="help-code">lifeledger-portable.zip</span> and double-click <span class="help-code">run.bat</span>. Make sure <strong>Python 3.12+</strong> is installed with <em>&ldquo;Add python.exe to PATH&rdquo;</em> checked.`,
          `<strong>Installing on Linux (CachyOS / Arch / Ubuntu):</strong> Easiest option: download <span class="help-code">LifeLedger-x86_64.AppImage</span> from GitHub Releases, make it executable (<span class="help-code">chmod +x</span> or Properties → Is Executable), and double-click it (data saves in <span class="help-code">~/.local/share/lifeledger/data</span>). <em>Portable option:</em> unzip <span class="help-code">lifeledger-portable.zip</span>, run <span class="help-code">chmod +x run.sh install-shortcut.sh</span> once, then <span class="help-code">./run.sh</span>.`,
        ],
        actions: [
          `<button type="button" class="btn btn-primary btn-sm" data-help-settings="general">⚙ Open General Settings</button>`,
          `<button type="button" class="btn btn-ghost btn-sm" data-help-settings="sections">🗂 Show / Hide Sections</button>`,
        ],
      },
      {
        id: "shortcuts",
        title: "📌 Desktop Shortcuts & Taskbar Pinning",
        tags: "shortcut pin taskbar dock icon logo catppuccin wayland kde plasma windows blank",
        steps: [
          `<strong>Fastest way:</strong> Open <strong>Settings → System → Advanced &amp; Server</strong> and click <strong>Create Desktop Shortcut</strong>. Or before first launch, run <span class="help-code">Create Shortcut (Linux KDE Plasma).sh</span> or double-click <span class="help-code">Create Shortcut (Windows).bat</span>.`,
          `<strong>Linux / KDE Plasma (Catppuccin &amp; all icon themes):</strong> LifeLedger installs its icons into your standard <span class="help-code">~/.local/share/icons/hicolor/</span> folder and refreshes KDE's menu cache automatically so the icon never goes blank when closed.`,
          `<strong>If you pinned an old blank icon:</strong> Right-click → <strong>Unpin</strong> the old blank icon, re-run the shortcut creator once, launch <strong>LifeLedger</strong> from your app menu, then right-click → <strong>Pin to Task Manager</strong>.`,
          `<strong>Windows:</strong> The shortcut creator adds LifeLedger to both your Desktop and Start Menu so taskbar pinning keeps the proper window icon.`,
        ],
        actions: [
          `<button type="button" class="btn btn-primary btn-sm" data-help-settings="advanced">🛠 Open Advanced &amp; Shortcuts</button>`,
        ],
      },
      {
        id: "garmin",
        title: "⌚ Garmin Connect Setup (Auto-Sync Runs & Wellness)",
        tags: "garmin connect watch running wellness sync mfa 2fa windows linux python setup-garmin auto",
        steps: [
          `<strong>One-time helper (optional):</strong> Garmin auto-sync uses a small Python library (<span class="help-code">garminconnect</span>) that isn't bundled by default so LifeLedger stays zero-dependency. Run <span class="help-code">setup-garmin.bat</span> (Windows) or <span class="help-code">setup-garmin.sh</span> (Linux) inside your LifeLedger folder once.`,
          `<strong>Connect in Settings:</strong> Go to <strong>Settings → Finance &amp; Tools → Integrations</strong>, enter your Garmin Connect email &amp; password (stored locally on your PC), and click <strong>Test / Sync Now</strong>. If you use 2FA/MFA, enter the code when prompted.`,
          `<strong>Daily Auto-Sync:</strong> Toggle <strong>Auto-sync Garmin Connect once per day</strong> on. You can also choose whether to pull daily steps &amp; sleep into <strong>Wellness</strong> alongside runs.`,
          `<strong>Prefer no password / offline?</strong> Export any <strong>.GPX</strong>, <strong>.TCX</strong>, or <strong>.FIT</strong> file from Garmin Connect or Strava and drop it into <strong>Settings → Imports → Running Log</strong>!`,
        ],
        actions: [
          `<button type="button" class="btn btn-primary btn-sm" data-help-settings="integrations">🔗 Open Garmin Integrations</button>`,
          `<button type="button" class="btn btn-ghost btn-sm" data-goto-import="imp-sec-running">⇪ Import GPX / TCX File</button>`,
        ],
      },
      {
        id: "imports",
        title: "⇪ All Imports Guide (Banks, Disc Golf, Spark & More)",
        tags: "import csv ofx json bank bhfcu credit union statement merchant cleaner udisc stride spark calendar ics icloud google passwords bitwarden chrome",
        steps: [
          `<strong>Bank &amp; Credit Union CSV / OFX / JSON:</strong> Open <strong>Settings → Imports → Finance</strong>. The importer auto-detects header rows (great for BHFCU/credit union exports with extra top lines!), cleans messy names like <span class="help-code">1234-WALMART-01</span> into readable merchants, lets you pick which account it belongs to, and skips duplicates automatically.`,
          `<strong>Category Auto-Rules:</strong> After importing, visit <strong>Settings → Categories</strong> to add keyword chips (like <span class="help-code">costco</span> or <span class="help-code">spotify</span>) right inside each category card so future imports auto-tag themselves.`,
          `<strong>Running Log (GPS):</strong> Import <span class="help-code">.gpx</span>, <span class="help-code">.tcx</span>, or <span class="help-code">.fit</span> files with full-width maps, elevation &amp; splits.`,
          `<strong>Disc Golf (UDisc CSV):</strong> Export your scorecards from UDisc and import directly — creates rounds &amp; multi-player scores automatically.`,
          `<strong>Stride Mileage / Spark Earnings CSV:</strong> Import Stride drive CSVs (auto-grouped by Mon–Sun week into Walmart Spark) or ONE Pay / gig earnings CSVs.`,
          `<strong>Calendar Feeds (iCloud / Google / .ics):</strong> Paste any public/secret <span class="help-code">.ics</span> calendar URL (in Apple iCloud or Google Calendar Settings → Secret address in iCal format) inside <strong>Calendar → Feeds &amp; Sync</strong>.`,
          `<strong>Passwords CSV:</strong> Import from Chrome, Bitwarden, Apple Passwords, or 1Password right inside the <strong>Passwords</strong> page (encrypted client-side with your vault lock).`,
        ],
        actions: [
          `<button type="button" class="btn btn-primary btn-sm" data-help-settings="imports">⇪ Open All Imports</button>`,
          `<button type="button" class="btn btn-ghost btn-sm" data-help-settings="categories">🏷 Categories &amp; Auto-Rules</button>`,
          `<button type="button" class="btn btn-ghost btn-sm" data-nav="passwords">🔑 Passwords</button>`,
          `<button type="button" class="btn btn-ghost btn-sm" data-nav="calendar">📅 Calendar Feeds</button>`,
        ],
      },
      {
        id: "integrations",
        title: "🔔 Notifications, Background Mode & Stock Prices",
        tags: "notifications push alert autostart background login yahoo stock crypto price quiet hours",
        steps: [
          `<strong>Daily Stock &amp; Crypto Prices:</strong> Turn on <strong>Auto-fetch stock/crypto prices once/day</strong> inside <strong>Settings → Taxes &amp; Work</strong> (uses free public Yahoo Finance data — no API key needed!).`,
          `<strong>Desktop Push Notifications:</strong> Go to <strong>Settings → Finance &amp; Tools → Notifications</strong> to turn on alerts for bills/subscriptions due, assignments, reminders, Daily Check-In, Spark Dec 31 odometer photo, and vehicle maintenance — complete with quiet hours.`,
          `<strong>Run Silently in Background at Login:</strong> Inside Notifications settings, toggle <strong>Background Autostart</strong> on for Linux KDE Plasma or Windows so alerts &amp; auto-backups run even before you open the window. You can also launch manually with <span class="help-code">python3 app.py --no-browser</span>.`,
        ],
        actions: [
          `<button type="button" class="btn btn-primary btn-sm" data-help-settings="notifications">🔔 Open Notifications</button>`,
          `<button type="button" class="btn btn-ghost btn-sm" data-help-settings="income">↗ Stock &amp; Tax Settings</button>`,
        ],
      },
      {
        id: "backups",
        title: "💾 Backups, Cloud Sync & Moving to a New PC",
        tags: "backup export json restore cloud google drive dropbox onedrive sample_data delete reset blank",
        steps: [
          `<strong>Save to Cloud (Manual):</strong> Click <strong>⇩ Export Backup (.json)</strong> at the bottom of the sidebar anytime and save that single file to Google Drive, OneDrive, Dropbox, or a USB drive. Restore it on any Linux or Windows PC from <strong>Settings → Security &amp; Data → Backups</strong>.`,
          `<strong>Automatic Scheduled Backups:</strong> Inside <strong>Settings → Backups</strong>, enable auto-backups (every 6h to weekly), choose how many snapshots to keep, or point them at a cloud-synced folder!`,
          `<strong>If <span class="help-code">data/</span> is ever deleted:</strong> LifeLedger automatically rebuilds a fresh blank template database on next launch — nothing crashes.`,
          `<strong>Remove Sample Data Forever:</strong> Once you're using your own data, you can permanently delete the <span class="help-code">sample_data/</span> folder in <strong>Settings → Advanced &amp; Server</strong>.`,
        ],
        actions: [
          `<button type="button" class="btn btn-primary btn-sm" data-help-settings="backups">💾 Open Backups</button>`,
          `<a class="btn btn-ghost btn-sm" href="/api/export/backup.json">⇩ Export Backup Now</a>`,
        ],
      },
      {
        id: "updates",
        title: "🔄 How to Update Safely (GitHub, ZIP Installs & Rollbacks)",
        tags: "update github sync beta main rollback zip legacy connect archive",
        steps: [
          `<strong>Downloaded from a ZIP?</strong> You no longer need to re-clone! Open <strong>Settings → System → Updates</strong> and choose either:<br/>• <strong>1-Click Connect to GitHub</strong> (auto-protects <span class="help-code">data/</span> and unlocks branch switching + commit rollback forever), <em>or</em><br/>• <strong>Direct Cloud Update</strong> (downloads the latest <span class="help-code">main</span> or <span class="help-code">Beta</span> straight from GitHub — works even without Git installed!).`,
          `<strong>main vs Beta:</strong> <strong>main</strong> is the tested stable release. <strong>Beta</strong> has early new features and may occasionally change or have minor bugs — switch back anytime!`,
          `<strong>Legacy Drop-In ZIP Updater:</strong> Prefer downloading <span class="help-code">lifeledger-portable.zip</span> manually from GitHub Releases? Just drag and drop it inside <strong>Settings → Updates</strong> — it automatically skips <span class="help-code">data/</span>, <span class="help-code">*.db</span>, and <span class="help-code">*.log</span>.`,
          `<strong>Rollback Caution:</strong> Rolling back to any <strong>pre-1.23 commit</strong> may make the built-in updater unstable and require dropping in a newer ZIP to recover. Your <span class="help-code">data/</span> folder always stays safe.`,
        ],
        actions: [
          `<button type="button" class="btn btn-primary btn-sm" data-help-settings="updates">🔄 Open Updates</button>`,
          `<button type="button" class="btn btn-ghost btn-sm" data-nav="changelog">≡ View Changelog</button>`,
        ],
      },
      {
        id: "bank_sync",
        title: "🏦 Free Automatic Bank Sync (Plaid Free Tier — Replaces Teller.io)",
        tags: "plaid bank sync automatic free trial client_id secret proxy stateless transactions transfer credit card payment pending posted teller deprecated",
        steps: [
          `<strong>Why Plaid (and Why Each Person Uses Their Own Key)?</strong> Teller.io discontinued its developer API &amp; public signups. <strong>Plaid's Free Trial Plan</strong> is <strong>$0/mo</strong>, requires no credit card and <strong>no mTLS certificate files</strong>, and supports up to <strong>10 live US/Canada banks per Plaid developer account</strong> (Chase, BofA, Wells Fargo, Capital One, Amex, Citi, Discover, Fidelity &amp; more). With each person using their own free key, <strong>6 friends = 60 free live banks</strong>!`,
          `<strong>1. Sign Up Free (Starts in Sandbox):</strong> Go to <code>https://dashboard.plaid.com/signup</code> (no credit card). Choosing <em>Personal use</em> drops you into <strong>Sandbox</strong> (fake test data) first — that's normal; Plaid doesn't ask about the Trial during signup.`,
          `<strong>2. Unlock Real Banks (Free Trial Plan):</strong> While signed in, visit <strong><code>https://dashboard.plaid.com/trial-plan</code></strong> (or click <em>Get Free Trial</em> / <em>Request Production Access</em> on the Dashboard home). Approval in the US/Canada is usually automated in under a minute.`,
          `<strong>3. Copy the <code>production</code> Secret:</strong> Open <strong>Developers → Keys</strong> → copy your <strong><code>client_id</code></strong> and your <strong><code>production</code></strong> <strong><code>secret</code></strong> (<em>NOT</em> the <code>sandbox</code> secret!). <strong>⚠ Cap note:</strong> calling <code>/item/remove</code> does <strong>not</strong> reset the 10-Item Trial count — use <code>sandbox</code> if you're just testing.`,
          `<strong>4. Mode A (Direct) or Mode B (Stateless Relay — ON by Default on Server):</strong> On Desktop, paste your keys in <strong>Settings → Bank Sync → Mode A</strong> (strictly local). On Mobile (<code>/m/</code>), paste your own free keys in <strong>Mobile Settings → Bank Sync</strong> (relayed in RAM only, never stored/logged, 0 host quota used). Optional: if the admin granted you <em>Shared Plaid Key</em> permission, Mode B can borrow the host's key instead.`,
          `<strong>3. Connect &amp; Map:</strong> Click <strong>＋ Add a Bank</strong> → sign in via Plaid's official bank OAuth popup → click <strong>+ Add Missing</strong> to auto-create &amp; map checking, savings, and credit card accounts. Incremental <code>/transactions/sync</code> handles pending → posted and auto-links <strong>⇄ Transfers</strong>!`,
          `<strong>100% Free Unlimited Fallback:</strong> Manual CSV / OFX / QFX import always works with unlimited banks &amp; zero third-party services.`,
        ],
        actions: [
          `<button type="button" class="btn btn-primary btn-sm" data-open-settings="bank_sync">🏦 Open Bank Sync</button>`,
        ],
      },
      {
        id: "mail",
        title: "✉ Zero-Storage Live Mail (IMAP/SMTP & App Passwords)",
        tags: "mail email imap smtp gmail icloud outlook yahoo fastmail proton bridge app password zero storage",
        steps: [
          `<strong>Zero Disk Storage Guarantee:</strong> Emails, headers, bodies, and attachments are <strong>never written to SQLite, backups, or disk</strong>. LifeLedger fetches them live over TLS and keeps only a bounded 90-second RAM cache.`,
          `<strong>Encrypted Credentials Only:</strong> Email account passwords are encrypted client-side with <span class="help-code">AES-256-GCM</span> using your Mail Master Passphrase (or choose <em>Session Only</em> to never save even an encrypted password). Encrypted creds automatically sync double-encrypted when E2EE Cloud Sync is enabled.`,
          `<strong>App Passwords Required:</strong> Gmail, iCloud, and Yahoo require an <strong>App-Specific Password</strong> (not your regular login password). Click <em>How to Create an App Password</em> inside the Mail tab for step-by-step links: Gmail (<code>myaccount.google.com/apppasswords</code>), iCloud (<code>account.apple.com</code>), Yahoo (<code>login.yahoo.com/account/security</code>), Outlook (<code>account.live.com/proofs/AppPassword</code>), Fastmail, Zoho, and Proton Mail Bridge.`,
          `<strong>Hub Tie-Ins:</strong> From any open email, turn it directly into a <strong>Reminder</strong>, <strong>Calendar Appointment</strong>, <strong>Note</strong>, <strong>Assignment</strong>, <strong>Transaction</strong> (auto-fills detected amounts!), or <strong>Subscription</strong>.`,
        ],
        actions: [
          `<button type="button" class="btn btn-primary btn-sm" data-nav="email">✉ Open Mail</button>`,
        ],
      },
      {
        id: "security",
        title: "🔐 Security, Safe & Vault, Passwords & Lockdown Ledger",
        tags: "security encrypt vault safe password manager lockdown ledger pin passphrase aes-256 zero knowledge",
        steps: [
          `<strong>100% Local Privacy:</strong> Your transactions, notes, health logs, medications, and files never leave your computer unless you explicitly enable an external sync (like Garmin, Yahoo stock prices, or .ics calendars).`,
          `<strong>Zero-Knowledge Encryption:</strong> <strong>Safe &amp; Vault</strong>, <strong>Passwords</strong>, and <strong>Lockdown Ledger</strong> encrypt data right in your browser using <span class="help-code">AES-256-GCM</span> + <span class="help-code">PBKDF2-SHA256</span>. Your passphrase never touches the disk.`,
          `<strong>Golden Rule:</strong> Because there is no remote server or &ldquo;forgot password&rdquo; reset, <strong>write your passphrase somewhere safe offline</strong>. Forgotten passphrases cannot be recovered.`,
        ],
        actions: [
          `<button type="button" class="btn btn-primary btn-sm" data-help-settings="vault">🔐 Safe &amp; Vault Settings</button>`,
          `<button type="button" class="btn btn-ghost btn-sm" data-help-settings="lockdown">🛡 Lockdown Ledger</button>`,
        ],
      },
      {
        id: "tips",
        title: "⌨ Customization, Depth Modes & Keyboard Shortcuts",
        tags: "theme layout simple basic advanced analyst mode customize sidebar color rename icon ctrl+b f12 ctrl+r shortcut",
        steps: [
          `<strong>4 Depth Modes (top bar):</strong> Switch anytime between <strong>Simple</strong> (calm, large buttons), <strong>Basic</strong> (everyday clean view), <strong>Advanced</strong> (extra fields &amp; controls), and <strong>Analyst</strong> (deep stats &amp; charts). Hide unused modes inside <strong>Settings → Customize UI</strong>.`,
          `<strong>Make It Yours:</strong> Pick from <strong>9 Themes</strong> (Robinhood, Apple Frosted, Windows Vista Aero, Dark/Light &amp; Custom Hex), <strong>6 Layouts</strong> (including Simplified / Kid Mode), <strong>Sidebar Colors &amp; Custom Names</strong>, and upload custom <strong>Icons</strong>.`,
          `<strong>Handy Shortcuts:</strong> <span class="help-code">Ctrl+B</span> slides the sidebar in/out • Click any sidebar header to collapse/expand it • <span class="help-code">Ctrl+R</span> / <span class="help-code">F5</span> reloads • <span class="help-code">F12</span> opens DevTools.`,
          `<strong>Internal Transfers:</strong> Use the dedicated <strong>⇄ Transfer</strong> button on Accounts &amp; Transactions so moving money between checking/savings/cards never inflates spending or income!`,
        ],
        actions: [
          `<button type="button" class="btn btn-primary btn-sm" data-help-settings="themes">🎨 Themes</button>`,
          `<button type="button" class="btn btn-ghost btn-sm" data-help-settings="layouts">🧩 Layouts</button>`,
          `<button type="button" class="btn btn-ghost btn-sm" data-help-settings="sidebar_style">🎨 Sidebar Colors</button>`,
          `<button type="button" class="btn btn-ghost btn-sm" data-help-settings="developer">🧪 Developer Mode</button>`,
        ],
      },
    ];

    return `
      <div class="help-hero">
        <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:14px;flex-wrap:wrap">
          <div>
            <div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap">
              <h2 style="font-size:21px;font-weight:800;letter-spacing:-0.02em">LifeLedger — Help, Setup &amp; About</h2>
              <span class="badge badge-green">v${esc(appVer)}</span>
              <span class="badge badge-neutral">Schema v19 • 53 tables</span>
            </div>
            <p class="muted" style="font-size:12.8px;margin-top:4px;max-width:740px">
              Everything important from the README — right inside the app, in plain English. Use the jump buttons on each card to configure Garmin, imports, shortcuts, backups, and updates without digging through files.
            </p>
          </div>
          <div style="display:flex;gap:8px;flex-wrap:wrap">
            <button type="button" class="btn btn-primary btn-sm" data-help-settings="imports">⇪ Imports</button>
            <button type="button" class="btn btn-ghost btn-sm" data-help-settings="integrations">⌚ Garmin</button>
            <button type="button" class="btn btn-ghost btn-sm" data-help-settings="updates">🔄 Updates</button>
            <button type="button" class="btn btn-ghost btn-sm" data-nav="changelog">≡ Changelog</button>
          </div>
        </div>
        <div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap">
          <input type="search" id="help-search" placeholder="Search guides (e.g. garmin, csv, windows, taskbar, backup, vault, transfer)…" value="${esc(q)}" style="flex:1;min-width:240px;max-width:520px" autocomplete="off" />
          <span class="muted" id="help-count" style="font-size:12px">${cards.length} guides</span>
        </div>
        <div class="muted" style="font-size:11.5px;border-top:1px solid var(--border-subtle);padding-top:9px">
          <strong>Disclaimer:</strong> Personal project built for fun and personal use for myself and friends. Artificial intelligence was used during development. Local-only SQLite • Zero external Python/npm dependencies • Repo: <code>github.com/dylabp/Finance_Manager</code>
        </div>
      </div>

      <div class="help-grid" id="help-grid">
        ${cards.map((c) => `
          <div class="help-card" data-help-card data-help-hay="${esc((c.title + " " + c.tags + " " + c.steps.join(" ")).toLowerCase())}">
            <h3>${c.title}</h3>
            <ol class="help-steps">
              ${c.steps.map((s) => `<li>${s}</li>`).join("")}
            </ol>
            <div class="help-actions">${c.actions.join("")}</div>
          </div>
        `).join("")}
      </div>
    `;
  }

  function render401k(data, mode, state) {
    const d = data || {};
    const m = mode || "basic";
    const isSimple = m === "simple";
    const isAdv = m === "advanced" || m === "analyst";
    const isAnalyst = m === "analyst";
    const holdings = d.holdings || [];
    const contribs = d.contributions || [];
    const alloc = d.allocation || [];
    const proj = d.projections || [];

    return `
      <div class="card-header" style="padding:0 0 12px;flex-wrap:wrap;gap:10px">
        <div class="muted" style="font-size:12.5px">
          ${d.year || new Date().getFullYear()} IRS Limit: <strong class="num">${money(d.irs_limit_effective || 23500)}</strong>
          ${d.catchup_bonus > 0 ? `<span class="badge badge-blue">+$7,500 Catch-Up</span>` : ""}
          • Employer Match: <strong>${esc(d.match_pct || 100)}% up to ${esc(d.match_cap_pct || 4)}%</strong>
        </div>
        <div style="display:flex;gap:8px;flex-wrap:wrap">
          <button type="button" class="btn btn-primary btn-sm" id="btn-k401-add-contrib">+ Log Contribution</button>
          ${isAdv ? `<button type="button" class="btn btn-ghost btn-sm" id="btn-k401-add-holding">+ Add Fund</button>` : ""}
          ${isAdv ? `<button type="button" class="btn btn-ghost btn-sm" id="btn-k401-import">⇪ Import CSV / JSON</button>` : ""}
          ${isAnalyst ? `<a class="btn btn-ghost btn-sm" href="/api/export/401k.csv">⇩ Export CSV</a>` : ""}
        </div>
      </div>

      <div class="grid g-4 mb-16">
        <div class="kpi-card">
          <div class="kpi-label">401(k) Balance</div>
          <div class="kpi-value num">${money(d.balance || 0)}</div>
          <div class="kpi-sub">Vested: <strong>${money(d.vested_balance || 0)}</strong> (${esc(d.vesting_pct || 100)}%)</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">YTD Employee Contributed</div>
          <div class="kpi-value num">${money(d.ytd_employee_total || 0)}</div>
          <div class="kpi-sub">${esc(d.limit_pct || 0)}% of ${money(d.irs_limit_effective || 23500)} limit</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">YTD Employer Match</div>
          <div class="kpi-value num pos">+${money(d.ytd_employer_total || 0)}</div>
          <div class="kpi-sub">${d.money_left_on_table > 0 ? `<span class="neg">Missing ${money(d.money_left_on_table)}/yr</span>` : `<span class="pos">Full match captured ✓</span>`}</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">Projected at Age ${esc(d.target_age || 65)}</div>
          <div class="kpi-value num">${money(d.projected_retirement_base || 0)}</div>
          <div class="kpi-sub">Est. 4% income: <strong>${money(d.monthly_4pct_income || 0)}/mo</strong></div>
        </div>
      </div>

      <div class="card mb-16">
        <div class="card-header">
          <div>
            <div class="card-title">IRS Annual Contribution Progress (${esc(d.year || new Date().getFullYear())})</div>
            <div class="card-subtitle">${money(d.remaining_limit || 0)} remaining • ~${money(d.req_per_paycheck_to_max || 0)}/paycheck over ${esc(d.paychecks_left || 1)} paychecks left to max out</div>
          </div>
          <span class="badge ${d.limit_pct >= 100 ? "badge-green" : "badge-blue"}">${esc(d.limit_pct || 0)}%</span>
        </div>
        <div class="progress-track" style="height:12px;border-radius:99px;background:var(--surface-2);overflow:hidden">
          <div style="height:100%;width:${Math.min(100, Number(d.limit_pct || 0))}%;background:var(--green);border-radius:99px"></div>
        </div>
        ${!isSimple ? `
        <div style="display:flex;gap:18px;flex-wrap:wrap;margin-top:10px;font-size:12px">
          <span>Pre-Tax YTD: <strong class="num">${money(d.ytd_pretax || 0)}</strong></span>
          <span>Roth 401(k) YTD: <strong class="num">${money(d.ytd_roth || 0)}</strong></span>
          <span>Employer Match YTD: <strong class="num pos">${money(d.ytd_match || 0)}</strong></span>
          <span>Est. Tax Saved (Pre-Tax): <strong class="num pos">${money(d.ytd_tax_savings_est || 0)}</strong></span>
        </div>` : ""}
      </div>

      <div class="card mb-16">
        <div class="card-header">
          <div>
            <div class="card-title">Compound Growth Projection (Age ${esc(d.age || 24)} → ${esc(d.target_age || 65)})</div>
            <div class="card-subtitle">${isAnalyst ? "3 Scenarios: Conservative / Base / Aggressive" : `Base projection at ${esc(d.expected_return || 7)}% annual return`} • ${money(d.planned_total_annual || 0)}/yr total inflow</div>
          </div>
        </div>
        <canvas id="chart-k401-growth" class="chart-canvas" style="height:260px"></canvas>
      </div>

      ${isAdv ? `
      <div class="grid g-2 mb-16">
        <div class="card">
          <div class="card-header">
            <div>
              <div class="card-title">Employer Match Optimizer &amp; Plan Settings</div>
              <div class="card-subtitle">Change salary, deferral %, match formula &amp; vesting anytime</div>
            </div>
          </div>
          <form id="k401-settings-form" class="form-grid">
            <div class="form-field"><label>Annual Salary (\$)</label><input type="number" step="100" name="k401_annual_salary" value="${esc(d.annual_salary)}" /></div>
            <div class="form-field"><label>Your Deferral (%)</label><input type="number" step="0.5" min="0" max="100" name="k401_employee_pct" value="${esc(d.employee_pct)}" /></div>
            <div class="form-field"><label>Employer Match Rate (%)</label><input type="number" step="5" min="0" max="200" name="k401_match_pct" value="${esc(d.match_pct)}" /></div>
            <div class="form-field"><label>Match Cap (% of Salary)</label><input type="number" step="0.5" min="0" max="100" name="k401_match_cap_pct" value="${esc(d.match_cap_pct)}" /></div>
            <div class="form-field"><label>IRS Limit Base (\$)</label><input type="number" step="500" name="k401_irs_limit" value="${esc(d.irs_limit_base)}" /></div>
            <div class="form-field"><label>Vesting (%)</label><input type="number" step="5" min="0" max="100" name="k401_vesting_pct" value="${esc(d.vesting_pct)}" /></div>
            <div class="form-field"><label>Current Age</label><input type="number" min="16" max="85" name="k401_age" value="${esc(d.age)}" /></div>
            <div class="form-field"><label>Target Retire Age</label><input type="number" min="25" max="90" name="k401_target_age" value="${esc(d.target_age)}" /></div>
            <div class="form-field"><label>Expected Return (%)</label><input type="number" step="0.1" min="0" max="18" name="k401_expected_return" value="${esc(d.expected_return)}" /></div>
            <div class="form-field"><label>Marginal Tax Bracket (%)</label><input type="number" step="1" min="0" max="50" name="k401_tax_bracket" value="${esc(d.tax_bracket)}" /></div>
            <div class="form-field full" style="display:flex;flex-direction:row;justify-content:flex-end">
              <button type="submit" class="btn btn-primary btn-sm">Save Plan Parameters</button>
            </div>
          </form>
        </div>

        <div class="card">
          <div class="card-header">
            <div>
              <div class="card-title">Fee Drag &amp; Expense Ratio Analyzer</div>
              <div class="card-subtitle">Compares your weighted ER against a 0.03% low-cost index baseline</div>
            </div>
            <span class="badge ${d.weighted_expense_ratio <= 0.12 ? "badge-green" : d.weighted_expense_ratio <= 0.4 ? "badge-amber" : "badge-red"}">${esc(d.weighted_expense_ratio)}% ER</span>
          </div>
          <div class="list-row"><span class="secondary">Annual Fee Cost (Current Balance)</span><strong class="num neg">${money(d.annual_fee_dollars || 0)}/yr</strong></div>
          <div class="list-row"><span class="secondary">20-Year Compounded Fee Drag</span><strong class="num neg">${money(d.fee_drag_20y || 0)}</strong></div>
          <div class="list-row"><span class="secondary">30-Year Compounded Fee Drag</span><strong class="num neg">${money(d.fee_drag_30y || 0)}</strong></div>
          <div class="list-row"><span class="secondary">Annual Match Captured / Max</span><strong class="num">${money(d.captured_match_annual || 0)} / ${money(d.max_match_annual || 0)}</strong></div>
          <div class="list-row"><span class="secondary">Unvested Employer Balance</span><strong class="num">${money(d.unvested_balance || 0)}</strong></div>
          ${alloc.length ? `
          <div style="font-size:11.5px;font-weight:700;color:var(--text-secondary);margin:12px 0 6px">Asset Allocation${isAnalyst ? " &amp; Drift vs Target" : ""}</div>
          ${alloc.map((a) => `
            <div style="display:flex;justify-content:space-between;font-size:12px;padding:3px 0">
              <span>${esc(a.asset_class)}</span>
              <span class="num"><strong>${esc(a.actual_pct)}%</strong>${isAnalyst && a.target_pct > 0 ? ` <span class="muted">(tgt ${esc(a.target_pct)}%, ${a.drift_pct >= 0 ? "+" : ""}${esc(a.drift_pct)}%)</span>` : ""} • ${money(a.balance)}</span>
            </div>
          `).join("")}` : ""}
        </div>
      </div>

      <div class="card mb-16">
        <div class="card-header">
          <div>
            <div class="card-title">401(k) Funds &amp; Holdings (${holdings.length})</div>
            <div class="card-subtitle">Total holdings: ${money(d.holdings_total || 0)} • Import from Fidelity, Vanguard, Schwab, Empower CSV</div>
          </div>
          <button type="button" class="btn btn-ghost btn-sm" id="btn-k401-add-holding-2">+ Add Fund</button>
        </div>
        ${holdings.length ? `<div class="table-wrap"><table>
          <thead><tr><th>Ticker</th><th>Fund Name</th><th>Asset Class</th><th class="right">Shares</th><th class="right">ER %</th><th class="right">Balance</th><th class="right">Action</th></tr></thead>
          <tbody>
            ${holdings.map((h) => `<tr>
              <td><strong>${esc(h.ticker)}</strong></td>
              <td>${esc(h.name || "")}</td>
              <td><span class="badge badge-neutral" style="font-size:10px">${esc(h.asset_class)}</span></td>
              <td class="right num">${Number(h.shares || 0).toFixed(3)}</td>
              <td class="right num">${Number(h.expense_ratio || 0).toFixed(2)}%</td>
              <td class="right num"><strong>${money(h.balance || 0)}</strong></td>
              <td class="right"><button type="button" class="link-btn danger" data-del-k401-holding="${esc(h.id)}">×</button></td>
            </tr>`).join("")}
          </tbody>
        </table></div>` : `<div class="empty-state" style="padding:16px">No funds logged yet. Add funds manually or click <strong>⇪ Import CSV / JSON</strong> above.</div>`}
      </div>
      ` : ""}

      <div class="card">
        <div class="card-header">
          <div>
            <div class="card-title">Contribution History (${contribs.length})</div>
            <div class="card-subtitle">Pre-tax, Roth 401(k), employer match, profit-share &amp; fees</div>
          </div>
        </div>
        ${contribs.length ? `<div class="table-wrap"><table>
          <thead><tr><th>Date</th><th class="right">Pre-Tax</th><th class="right">Roth</th><th class="right">Employer Match</th><th class="right">Total</th><th class="right">Action</th></tr></thead>
          <tbody>
            ${contribs.map((c) => {
              const tot = Number(c.employee_pretax || 0) + Number(c.employee_roth || 0) + Number(c.employer_match || 0) + Number(c.employer_profit_share || 0);
              return `<tr>
                <td class="num">${esc(c.date)}</td>
                <td class="right num">${money(c.employee_pretax || 0)}</td>
                <td class="right num">${money(c.employee_roth || 0)}</td>
                <td class="right num pos">+${money(Number(c.employer_match || 0) + Number(c.employer_profit_share || 0))}</td>
                <td class="right num"><strong>${money(tot)}</strong></td>
                <td class="right"><button type="button" class="link-btn danger" data-del-k401-contrib="${esc(c.id)}">×</button></td>
              </tr>`;
            }).join("")}
          </tbody>
        </table></div>` : `<div class="empty-state" style="padding:16px">No contributions logged yet. Click <strong>+ Log Contribution</strong> to start tracking.</div>`}
      </div>

      ${isAnalyst && proj.length ? `
      <div class="card mt-16">
        <div class="card-header">
          <div>
            <div class="card-title">3-Scenario Retirement Projection Milestones</div>
            <div class="card-subtitle">Conservative (${Math.max(1, Number(d.expected_return || 7) - 2)}%) • Base (${esc(d.expected_return || 7)}%) • Aggressive (${Number(d.expected_return || 7) + 2}%)</div>
          </div>
        </div>
        <div class="table-wrap"><table>
          <thead><tr><th>Year</th><th>Age</th><th class="right">Conservative</th><th class="right">Base Case</th><th class="right">Aggressive</th></tr></thead>
          <tbody>
            ${proj.filter((_, idx) => idx === 0 || idx % 5 === 0 || idx === proj.length - 1).map((p) => `<tr>
              <td class="num">${esc(p.year)}</td>
              <td class="num">${esc(p.age)}</td>
              <td class="right num">${money(p.conservative)}</td>
              <td class="right num"><strong>${money(p.base)}</strong></td>
              <td class="right num pos">${money(p.aggressive)}</td>
            </tr>`).join("")}
          </tbody>
        </table></div>
      </div>` : ""}
    `;
  }

  /* =====================================================
   * ZERO-STORAGE LIVE MAIL CLIENT (ALPHA v2.6.0)
   * ===================================================== */
  function _mailFmtDate(iso) {
    if (!iso) return "";
    try {
      const d = new Date(iso);
      if (Number.isNaN(d.getTime())) return String(iso).slice(0, 16);
      const now = new Date();
      if (d.toDateString() === now.toDateString()) {
        return d.toLocaleTimeString([], { hour: "numeric", minute: "2-digit" });
      }
      return d.toLocaleDateString([], { month: "short", day: "numeric" });
    } catch { return ""; }
  }

  function _mailFmtSize(bytes) {
    const b = Number(bytes) || 0;
    if (b < 1024) return `${b} B`;
    if (b < 1024 * 1024) return `${(b / 1024).toFixed(1)} KB`;
    return `${(b / (1024 * 1024)).toFixed(2)} MB`;
  }

  function _mailSenderName(raw) {
    const s = String(raw || "").replace(/"/g, "").trim();
    const m = s.match(/^([^<]+)</);
    if (m && m[1].trim()) return m[1].trim();
    return s.replace(/[<>]/g, "") || "Unknown";
  }

  function _mailFolderIcon(role) {
    return ({ inbox: "📥", starred: "★", sent: "📤", drafts: "📝", archive: "🗄", spam: "⚠", trash: "🗑", custom: "📁" })[role] || "📁";
  }

  function _mailAvatarColor(raw) {
    const palette = ["#0ea5e9", "#8b5cf6", "#10b981", "#f59e0b", "#ef4444", "#ec4899", "#14b8a6", "#6366f1", "#f97316"];
    const s = String(raw || "?");
    let h = 0;
    for (let i = 0; i < s.length; i++) h = (h * 31 + s.charCodeAt(i)) >>> 0;
    return palette[h % palette.length];
  }

  function _mailInitials(name) {
    const clean = String(name || "?").replace(/[^A-Za-z0-9 ]+/g, " ").trim();
    if (!clean) return "?";
    const parts = clean.split(/\s+/);
    return parts.length >= 2 ? (parts[0][0] + parts[1][0]).toUpperCase() : clean.slice(0, 2).toUpperCase();
  }

  function _mailNormSubject(subj) {
    return String(subj || "").replace(/^(?:\s*(?:re|fwd|fw)\s*:\s*)+/i, "").trim().toLowerCase() || "(no subject)";
  }

  function _mailDateGroupLabel(tsSec) {
    if (!tsSec) return "Undated";
    const now = new Date();
    const startToday = new Date(now.getFullYear(), now.getMonth(), now.getDate()).getTime() / 1000;
    if (tsSec >= startToday) return "Today";
    if (tsSec >= startToday - 86400) return "Yesterday";
    if (tsSec >= startToday - 7 * 86400) return "This Week";
    if (tsSec >= startToday - 30 * 86400) return "This Month";
    return "Older";
  }

  function _mailSortList(list, sortKey) {
    const arr = [...(list || [])];
    const s = sortKey || "date_desc";
    const cmpStr = (a, b) => String(a || "").localeCompare(String(b || ""), undefined, { sensitivity: "base" });
    arr.sort((a, b) => {
      if (s === "date_asc") return (a.date_ts || 0) - (b.date_ts || 0);
      if (s === "from_asc") return cmpStr(_mailSenderName(a.from), _mailSenderName(b.from)) || (b.date_ts || 0) - (a.date_ts || 0);
      if (s === "from_desc") return cmpStr(_mailSenderName(b.from), _mailSenderName(a.from)) || (b.date_ts || 0) - (a.date_ts || 0);
      if (s === "subject_asc") return cmpStr(a.subject, b.subject) || (b.date_ts || 0) - (a.date_ts || 0);
      if (s === "subject_desc") return cmpStr(b.subject, a.subject) || (b.date_ts || 0) - (a.date_ts || 0);
      if (s === "size_desc") return (b.size_bytes || 0) - (a.size_bytes || 0);
      if (s === "size_asc") return (a.size_bytes || 0) - (b.size_bytes || 0);
      if (s === "unread_first") return (a.seen ? 1 : 0) - (b.seen ? 1 : 0) || (b.date_ts || 0) - (a.date_ts || 0);
      if (s === "starred_first") return (b.flagged ? 1 : 0) - (a.flagged ? 1 : 0) || (b.date_ts || 0) - (a.date_ts || 0);
      if (s === "attach_first") return (b.has_attachments ? 1 : 0) - (a.has_attachments ? 1 : 0) || (b.date_ts || 0) - (a.date_ts || 0);
      return (b.date_ts || 0) - (a.date_ts || 0);
    });
    return arr;
  }

  function _mailBuildSrcDoc(htmlStr, allowRemote, zoomPct = 100) {
    const cspImg = allowRemote ? "data: https: http:" : "data:";
    const cspFont = allowRemote ? "data: https: http:" : "data:";
    const z = Math.max(75, Math.min(150, Number(zoomPct) || 100));
    const zoomCss = z !== 100 ? `html{zoom:${z}%;}` : "";
    const hasDocTag = /<html[\s>]/i.test(htmlStr || "");
    const baseStyle = `<style>${zoomCss}img{max-width:100%;height:auto;}table{max-width:100%;}pre{white-space:pre-wrap;word-break:break-word;}body{margin:12px;word-break:break-word;overflow-wrap:anywhere;}</style>`;
    const cspMeta = `<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; img-src ${cspImg}; font-src ${cspFont};">`;
    if (hasDocTag) {
      let doc = String(htmlStr || "");
      if (/<head[^>]*>/i.test(doc)) {
        doc = doc.replace(/<head[^>]*>/i, (m) => `${m}${cspMeta}${baseStyle}`);
      } else {
        doc = doc.replace(/<html[^>]*>/i, (m) => `${m}<head>${cspMeta}${baseStyle}</head>`);
      }
      return doc;
    }
    return `<!doctype html><html><head>${cspMeta}<style>body{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;font-size:13.5px;line-height:1.52;color:#111827;background:#ffffff;margin:14px;word-break:break-word;overflow-wrap:anywhere;}a{color:#2563eb;}table{max-width:100%;border-collapse:collapse;}img{max-width:100%;height:auto;}pre{white-space:pre-wrap;}${zoomCss}</style></head><body>${htmlStr || ""}</body></html>`;
  }

  function renderEmail(em, mode, settings) {
    const accounts = em.accounts || [];
    const presets = em.providerPresets || {};
    const tel = em.telemetry || {};
    const unlockedIds = new Set(tel.unlocked_account_ids || []);
    const unlockedAccs = accounts.filter((a) => unlockedIds.has(Number(a.id)));
    const enabledCount = accounts.filter((a) => Number(a.is_enabled) !== 0).length;
    const savedCredCount = accounts.filter((a) => a.has_saved_creds).length;
    const pollMins = Number((settings && settings.email_poll_mins) || 0);
    const activeAccId = em.accountId || "all";
    const activeFolder = em.folder || "INBOX";
    const folders = em.foldersByAccount[activeAccId] || [];
    const msgs = em.messages || [];
    const selMsg = em.selectedMessage || null;
    const selectedKeys = em.selectedKeys || new Set();
    const isSimple = mode === "simple";
    const isAdv = mode === "advanced" || mode === "analyst";
    const isAnalyst = mode === "analyst";
    const totalUnread = Number(tel.total_unread || 0);
    const s = settings || {};
    const layout = em.layout || s.email_layout || "3-pane";
    const sortKey = em.sort || s.email_sort || "date_desc";
    const groupBy = em.groupBy || s.email_group_by || "none";
    const readerTheme = em.readerTheme || s.email_reader_theme || "light";
    const readerZoom = Number(em.readerZoom || s.email_reader_zoom || 100);
    const showAvatars = s.email_show_avatars !== "false";
    const showSize = s.email_show_size !== "false";
    const allowLinks = s.email_allow_links !== "false";
    const threadMode = Boolean(em.threadGrouping != null ? em.threadGrouping : s.email_thread_grouping === "true");
    const activeFolderObj = folders.find((f) => f.name === activeFolder);
    const isTrashOrSpam = activeFolderObj && (activeFolderObj.role === "trash" || activeFolderObj.role === "spam");
    const iframeSandbox = allowLinks ? "allow-popups allow-popups-to-escape-sandbox" : "";

    const privacyBar = `
      <div class="mail-privacy-bar">
        <div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap">
          <span class="badge badge-green" style="font-size:10px">ZERO DISK STORAGE</span>
          <span class="muted"><strong>${unlockedAccs.length}/${enabledCount}</strong> unlocked • RAM cache: <strong>${tel.ram_cache_entries || 0}</strong> (${tel.cache_ttl_sec || 90}s TTL) • Auto-poll: <strong>${pollMins > 0 ? `${pollMins}m` : "Off"}</strong></span>
          <span class="badge badge-green" style="font-size:9.5px">v2.6.5</span>
        </div>
        <div style="display:flex;gap:6px;flex-wrap:wrap">
          <button type="button" class="btn btn-ghost btn-sm" data-mail-act="clear-cache" title="Wipe all cached headers and messages from RAM">🧹 Clear RAM</button>
          ${unlockedAccs.length > 0 ? `<button type="button" class="btn btn-ghost btn-sm" data-mail-act="lock-all">🔒 Lock</button>` : ""}
          ${savedCredCount > 0 && unlockedAccs.length < savedCredCount ? `<button type="button" class="btn btn-primary btn-sm" data-mail-act="unlock-prompt">🔓 Unlock</button>` : ""}
          <button type="button" class="btn btn-ghost btn-sm" data-mail-act="accounts">⚙ Accounts (${accounts.length})</button>
          <button type="button" class="btn btn-ghost btn-sm" data-mail-act="open-settings" title="Open full Mail Settings tab">🛠 Settings</button>
          ${unlockedAccs.length > 0 ? `<button type="button" class="btn btn-primary btn-sm" data-mail-act="compose">✉ Compose</button>` : ""}
        </div>
      </div>
    `;

    // No accounts yet -> onboarding setup card
    if (!accounts.length) {
      return `
        ${privacyBar}
        <div class="card" style="max-width:860px;margin:16px auto;text-align:center;padding:28px 24px">
          <div style="font-size:42px;margin-bottom:8px">✉</div>
          <h2 style="font-size:21px;font-weight:800;margin-bottom:6px">Zero-Storage Live Mail Client</h2>
          <p class="muted" style="max-width:600px;margin:0 auto 18px;font-size:13.5px;line-height:1.55">
            Connect multiple IMAP/SMTP accounts in one unified inbox. <strong>No emails, bodies, or attachments are ever saved to your database or disk</strong> — only your encrypted account credentials (optional) live in <code>email_accounts</code> so they can sync safely via E2EE Cloud Sync.
          </p>
          <div style="display:flex;flex-wrap:wrap;justify-content:center;gap:8px;margin-bottom:20px">
            ${Object.entries(presets).slice(0, 7).map(([, p]) => `<span class="badge badge-neutral">${esc(p.label.split(" / ")[0])}</span>`).join("")}
          </div>
          <div style="display:flex;gap:8px;justify-content:center;flex-wrap:wrap">
            <button type="button" class="btn btn-primary" data-mail-act="add-account">+ Connect Your First Email Account</button>
            <button type="button" class="btn btn-ghost" data-mail-act="app-pw-guide">🔑 How to Create an App Password</button>
          </div>
          <div class="muted" style="font-size:11.5px;margin-top:14px">
            Tip: Gmail, iCloud &amp; Yahoo require an <strong>App Password</strong>. Outlook personal accounts may require OAuth2. Proton Mail works with local <strong>Proton Bridge</strong>.
          </div>
        </div>
      `;
    }

    // Accounts exist but none unlocked -> unlock screen
    if (!unlockedAccs.length) {
      return `
        ${privacyBar}
        <div class="card" style="max-width:620px;margin:20px auto;padding:26px">
          <div style="display:flex;align-items:center;gap:12px;margin-bottom:12px">
            <span style="font-size:30px">🔒</span>
            <div>
              <h2 style="font-size:18px;font-weight:800">Mail Is Locked</h2>
              <div class="muted" style="font-size:12.5px">${accounts.length} account(s) configured • Passwords stay encrypted at rest &amp; clear from RAM on exit or Lock.</div>
            </div>
          </div>
          <div style="display:flex;flex-direction:column;gap:8px;margin-bottom:16px">
            ${accounts.map((a) => `
              <div class="list-row" style="padding:9px 11px;border:1px solid var(--border-subtle);border-radius:10px">
                <div style="display:flex;align-items:center;gap:9px;min-width:0">
                  <span class="mail-acc-dot" style="background:${esc(a.color_hex || "#3b82f6")}"></span>
                  <div style="min-width:0">
                    <div class="list-title">${esc(a.label)}</div>
                    <div class="list-sub">${esc(a.email_address)} • ${esc(a.provider)} • ${a.has_saved_creds ? "Encrypted password saved" : "Session-only (not saved)"}</div>
                  </div>
                </div>
                <button type="button" class="btn btn-ghost btn-sm" data-mail-unlock-one="${a.id}">Unlock</button>
              </div>
            `).join("")}
          </div>
          <div style="display:flex;gap:8px;flex-wrap:wrap;justify-content:flex-end">
            <button type="button" class="btn btn-ghost btn-sm" data-mail-act="accounts">Manage Accounts</button>
            ${savedCredCount > 0 ? `<button type="button" class="btn btn-primary btn-sm" data-mail-act="unlock-prompt">🔓 Unlock All with Master Passphrase</button>` : `<button type="button" class="btn btn-primary btn-sm" data-mail-act="add-account">+ Add Account</button>`}
          </div>
        </div>
      `;
    }

    // Analyst Telemetry Strip (computed purely in RAM)
    let analystHtml = "";
    if (isAnalyst) {
      const nowSec = Date.now() / 1000;
      const unreadLoaded = msgs.filter((m) => !m.seen).length;
      const unreadRatio = msgs.length ? Math.round((unreadLoaded / msgs.length) * 100) : 0;
      const under24 = msgs.filter((m) => m.date_ts && nowSec - m.date_ts < 86400).length;
      const d1to7 = msgs.filter((m) => m.date_ts && nowSec - m.date_ts >= 86400 && nowSec - m.date_ts < 7 * 86400).length;
      const over7 = msgs.filter((m) => m.date_ts && nowSec - m.date_ts >= 7 * 86400).length;
      const totalBytes = msgs.reduce((s, m) => s + (Number(m.size_bytes) || 0), 0);
      const senderCounts = {};
      msgs.forEach((m) => {
        const k = _mailSenderName(m.from);
        senderCounts[k] = (senderCounts[k] || 0) + 1;
      });
      const topSenders = Object.entries(senderCounts).sort((a, b) => b[1] - a[1]).slice(0, 4);
      const perAccTel = tel.unread_by_account || {};
      analystHtml = `
        <div class="grid g-4 mb-12">
          <div class="kpi-card">
            <div class="kpi-label">RAM Storage / Disk</div>
            <div class="kpi-value num pos">0 B</div>
            <div class="kpi-meta">${tel.ram_cache_entries || 0} RAM cache entries • ${tel.cache_ttl_sec || 90}s TTL</div>
          </div>
          <div class="kpi-card">
            <div class="kpi-label">Loaded Unread Ratio</div>
            <div class="kpi-value num">${unreadRatio}%</div>
            <div class="kpi-meta">${unreadLoaded}/${msgs.length} in view • ${totalUnread} total inbox unread</div>
          </div>
          <div class="kpi-card">
            <div class="kpi-label">Inbox Aging (Loaded)</div>
            <div class="kpi-value num" style="font-size:17px">${under24} / ${d1to7} / ${over7}</div>
            <div class="kpi-meta">&lt;24h / 1–7d / &gt;7d • Fetch ${_mailFmtSize(totalBytes)}</div>
          </div>
          <div class="kpi-card">
            <div class="kpi-label">Last Fetch Latency</div>
            <div class="kpi-value num">${em.lastLatencyMs || 0} ms</div>
            <div class="kpi-meta">${unlockedAccs.map((a) => {
              const info = perAccTel[a.id];
              return info ? `${esc(a.label)}: ${info.latency_ms || 0}ms` : esc(a.label);
            }).join(" • ")}</div>
          </div>
        </div>
        ${topSenders.length ? `
          <div class="mail-privacy-bar" style="margin-bottom:12px">
            <span><strong>Top Senders (in RAM):</strong> ${topSenders.map(([n, c]) => `<span class="badge badge-neutral" style="margin-left:5px">${esc(n)} (${c})</span>`).join("")}</span>
            <span class="muted">Zero message telemetry persists to disk</span>
          </div>
        ` : ""}
      `;
    }

    const totalMatched = Number(em.total || 0);
    const offset = Number(em.offset || 0);
    const limit = Number(em.limit || 40);
    const canPrev = offset > 0;
    const canNext = offset + limit < totalMatched;

    // Apply client-side attachment filter + live multi-field search + sorting + optional subject threading + grouping
    const liveQ = String(em.liveSearch !== undefined ? em.liveSearch : (em.search || "")).trim().toLowerCase();
    const filteredMsgs = msgs.filter((m) => {
      if (em.filter === "attachments" && !m.has_attachments) return false;
      if (!liveQ) return true;
      const flags = [m.seen ? "read" : "unread", m.flagged ? "starred flagged" : "", m.has_attachments ? "attachment attach file" : "", m.answered ? "replied" : ""].join(" ");
      const hay = [m.from, m.to, m.subject, m.snippet, m.preview, m.body_text, m.folder, m.account_label, m.date, flags].filter(Boolean).join(" ").toLowerCase();
      return liveQ.split(/\s+/).every((tok) => hay.includes(tok));
    });
    const sortedMsgs = _mailSortList(filteredMsgs, sortKey);
    let displayMsgs = sortedMsgs;
    const threadCounts = {};
    if (threadMode) {
      const seenSubj = new Set();
      sortedMsgs.forEach((m) => {
        const k = _mailNormSubject(m.subject);
        threadCounts[k] = (threadCounts[k] || 0) + 1;
      });
      displayMsgs = sortedMsgs.filter((m) => {
        const k = _mailNormSubject(m.subject);
        if (seenSubj.has(k)) return false;
        seenSubj.add(k);
        return true;
      });
    }

    const renderRow = (m) => {
      const mk = `${m.account_id}:${m.folder}:${m.uid}`;
      const isSel = selMsg && selMsg.account_id === m.account_id && selMsg.folder === m.folder && selMsg.uid === m.uid;
      const sName = _mailSenderName(m.from);
      const tCnt = threadMode ? (threadCounts[_mailNormSubject(m.subject)] || 1) : 1;
      return `
        <div class="mail-msg-row ${m.seen ? "" : "unread"} ${isSel ? "selected" : ""}" data-mail-open="${esc(mk)}">
          ${isAdv ? `<input type="checkbox" class="mail-row-cb" data-mail-sel="${esc(mk)}" ${selectedKeys.has(mk) ? "checked" : ""} style="margin-top:3px;flex-shrink:0;accent-color:var(--green)" />` : ""}
          <button type="button" class="mail-star-btn ${m.flagged ? "on" : ""}" data-mail-star="${esc(mk)}|${m.flagged ? "0" : "1"}" title="Star / unstar">${m.flagged ? "★" : "☆"}</button>
          ${showAvatars && !isSimple ? `<span class="mail-avatar" style="background:${_mailAvatarColor(sName)}">${esc(_mailInitials(sName))}</span>` : ""}
          <div class="mail-msg-main">
            <div class="mail-msg-top">
              <span class="mail-msg-from">${esc(sName)}</span>
              <span class="mail-msg-date">${esc(_mailFmtDate(m.date))}</span>
            </div>
            <div class="mail-msg-subj">${m.has_attachments ? `<span title="Has attachment">📎</span> ` : ""}${esc(m.subject || "(No subject)")}${tCnt > 1 ? ` <span class="mail-thread-pill">${tCnt}</span>` : ""}</div>
            <div class="mail-msg-meta">
              ${activeAccId === "all" ? `<span class="mail-acc-dot" style="background:${esc(m.account_color || "#3b82f6")};width:7px;height:7px"></span><span>${esc(m.account_label || "")}</span>` : ""}
              ${m.answered ? `<span class="badge badge-neutral" style="font-size:9px;padding:0 4px">Replied</span>` : ""}
              ${showSize && m.size_bytes && layout !== "compact" ? `<span>${esc(_mailFmtSize(m.size_bytes))}</span>` : ""}
            </div>
          </div>
        </div>
      `;
    };

    let listRowsHtml = "";
    if (em.loadingList) {
      listRowsHtml = `<div class="muted" style="padding:28px;text-align:center">Syncing live headers over TLS…</div>`;
    } else if (!displayMsgs.length) {
      listRowsHtml = `<div class="muted" style="padding:28px;text-align:center">No messages matched in <strong>${esc(activeFolder)}</strong>.</div>`;
    } else if (groupBy === "none") {
      listRowsHtml = displayMsgs.map(renderRow).join("");
    } else {
      const grpMap = new Map();
      displayMsgs.forEach((m) => {
        const gKey = groupBy === "date" ? _mailDateGroupLabel(m.date_ts)
          : groupBy === "sender" ? _mailSenderName(m.from)
          : (m.account_label || "Account");
        if (!grpMap.has(gKey)) grpMap.set(gKey, []);
        grpMap.get(gKey).push(m);
      });
      const dateOrder = ["Today", "Yesterday", "This Week", "This Month", "Older", "Undated"];
      const entries = Array.from(grpMap.entries());
      if (groupBy === "date") {
        entries.sort((a, b) => {
          const ia = dateOrder.indexOf(a[0]);
          const ib = dateOrder.indexOf(b[0]);
          return (ia === -1 ? 99 : ia) - (ib === -1 ? 99 : ib);
        });
      }
      listRowsHtml = entries.map(([gName, items]) => `
        <div class="mail-group-header"><span>${esc(gName)}</span><span>${items.length}</span></div>
        ${items.map(renderRow).join("")}
      `).join("");
    }

    // Reader Pane
    let readerHtml = "";
    if (em.loadingMsg) {
      readerHtml = `<div class="muted" style="padding:40px;text-align:center">Fetching message live from server…</div>`;
    } else if (!selMsg) {
      readerHtml = `
        <div class="muted" style="padding:48px 24px;text-align:center;margin:auto">
          <div style="font-size:32px;margin-bottom:8px">📭</div>
          <div style="font-weight:700;margin-bottom:4px">Select an email to read</div>
          <div style="font-size:12px">Opened messages are fetched live over TLS, sanitized, and displayed in a sandboxed frame.</div>
        </div>
      `;
    } else {
      const hasHtml = Boolean(selMsg.body_html);
      const showHtml = hasHtml && em.renderMode !== "plain";
      const hints = selMsg.hints || {};
      const atts = selMsg.attachments || [];
      const unsub = selMsg.unsubscribe || {};
      const selAccFolders = em.foldersByAccount[selMsg.account_id] || folders || [];
      const frameCls = `mail-reader-frame${readerTheme === "dim" ? " theme-dim" : readerTheme === "dark" ? " theme-dark" : ""}${em.readerExpanded ? " expanded" : ""}`;
      readerHtml = `
        <div class="mail-pane-head" style="flex-wrap:wrap;gap:6px">
          <div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap">
            ${(isSimple || layout === "list" || layout === "cards") ? `<button type="button" class="btn btn-ghost btn-sm" data-mail-act="close-msg">← Back</button>` : ""}
            <button type="button" class="btn btn-primary btn-sm" data-mail-act="reply">↩ Reply</button>
            <button type="button" class="btn btn-ghost btn-sm" data-mail-act="reply-all">↩↩ All</button>
            <button type="button" class="btn btn-ghost btn-sm" data-mail-act="forward">↪ Forward</button>
          </div>
          <div style="display:flex;align-items:center;gap:5px;flex-wrap:wrap">
            <button type="button" class="btn btn-ghost btn-sm" data-mail-msg-act="toggle-read">${selMsg.seen ? "Unread" : "Read"}</button>
            <button type="button" class="btn btn-ghost btn-sm" data-mail-msg-act="${selMsg.flagged ? "unstar" : "star"}">${selMsg.flagged ? "★" : "☆"}</button>
            <button type="button" class="btn btn-ghost btn-sm" data-mail-msg-act="archive">🗄 Archive</button>
            ${selAccFolders.length > 1 ? `<select id="mail-move-sel" style="height:28px;font-size:11.5px;padding:2px 6px;border-radius:7px" title="Move email to folder"><option value="">Move to…</option>${selAccFolders.filter((f) => f.name !== selMsg.folder).map((f) => `<option value="${esc(f.name)}">${esc(f.name)}</option>`).join("")}</select>` : ""}
            <button type="button" class="btn btn-danger btn-sm" data-mail-msg-act="trash">🗑</button>
          </div>
        </div>
        <div class="mail-reader-body">
          <div>
            <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:10px;flex-wrap:wrap;margin-bottom:4px">
              <h3 style="font-size:18px;font-weight:800;line-height:1.3;margin:0">${esc(selMsg.subject || "(No subject)")}</h3>
              <div style="display:flex;gap:5px;flex-wrap:wrap">
                ${unsub.url ? `<a class="btn btn-ghost btn-sm" style="padding:2px 8px;font-size:10.5px" href="${esc(unsub.url)}" target="_blank" rel="noopener noreferrer">🚫 Unsubscribe</a>` : ""}
                <a class="btn btn-ghost btn-sm" style="padding:2px 8px;font-size:10.5px" href="/api/email/raw?account_id=${encodeURIComponent(selMsg.account_id)}&folder=${encodeURIComponent(selMsg.folder)}&uid=${encodeURIComponent(selMsg.uid)}" download>⬇ .eml</a>
                <button type="button" class="btn btn-ghost btn-sm" style="padding:2px 8px;font-size:10.5px" data-mail-act="print">🖨 Print</button>
              </div>
            </div>
            <div style="display:flex;justify-content:space-between;flex-wrap:wrap;gap:6px;font-size:12.5px">
              <div><strong>From:</strong> ${esc(selMsg.from || "")}</div>
              <div class="muted">${esc(selMsg.date ? (Number.isNaN(new Date(selMsg.date).getTime()) ? selMsg.date : new Date(selMsg.date).toLocaleString([], { month: "short", day: "numeric", year: "numeric", hour: "numeric", minute: "2-digit" })) : "")} • ${selMsg.latency_ms || 0} ms</div>
            </div>
            <div class="muted" style="font-size:12px;margin-top:2px"><strong>To:</strong> ${esc(selMsg.to || "")}${selMsg.cc ? ` • <strong>Cc:</strong> ${esc(selMsg.cc)}` : ""} • <span class="badge badge-neutral" style="font-size:9.5px">${esc(selMsg.account_label || "")}</span>${selMsg.inline_images_count ? ` • <span class="badge badge-green" style="font-size:9.5px">${selMsg.inline_images_count} inline img</span>` : ""}</div>
          </div>

          <div class="mail-hub-bar">
            <span class="muted" style="font-size:11px;font-weight:700;margin-right:3px">Send to Hub:</span>
            <button type="button" class="btn btn-ghost btn-sm" style="padding:4px 8px;font-size:11.5px" data-mail-hub="reminder">☑ Reminder</button>
            <button type="button" class="btn btn-ghost btn-sm" style="padding:4px 8px;font-size:11.5px" data-mail-hub="calendar">📅 Calendar</button>
            <button type="button" class="btn btn-ghost btn-sm" style="padding:4px 8px;font-size:11.5px" data-mail-hub="note">✎ Note</button>
            <button type="button" class="btn btn-ghost btn-sm" style="padding:4px 8px;font-size:11.5px" data-mail-hub="assignment">📝 Assignment</button>
            <button type="button" class="btn btn-ghost btn-sm" style="padding:4px 8px;font-size:11.5px" data-mail-hub="tx">⇄ Transaction${hints.amount ? ` (${money(hints.amount)})` : ""}</button>
            <button type="button" class="btn btn-ghost btn-sm" style="padding:4px 8px;font-size:11.5px" data-mail-hub="sub">↻ Track Sub</button>
          </div>

          ${atts.length ? `
            <div class="mail-att-list">
              ${atts.map((at) => `<a class="mail-att-chip" href="/api/email/attachment?account_id=${encodeURIComponent(selMsg.account_id)}&folder=${encodeURIComponent(selMsg.folder)}&uid=${encodeURIComponent(selMsg.uid)}&part=${encodeURIComponent(at.index)}" download="${esc(at.filename)}">📎 <strong>${esc(at.filename)}</strong> <span class="muted">(${esc(_mailFmtSize(at.size_bytes))})</span></a>`).join("")}
            </div>
          ` : ""}

          ${hasHtml ? `
            <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap;font-size:11.5px">
              <div style="display:flex;gap:5px;flex-wrap:wrap;align-items:center">
                <button type="button" class="btn btn-sm ${showHtml ? "btn-primary" : "btn-ghost"}" style="padding:3px 9px;font-size:11px" data-mail-view="html">HTML</button>
                <button type="button" class="btn btn-sm ${!showHtml ? "btn-primary" : "btn-ghost"}" style="padding:3px 9px;font-size:11px" data-mail-view="plain">Plain Text</button>
                ${showHtml ? `
                  <select id="mail-reader-theme-sel" style="height:26px;font-size:11px;padding:1px 6px;border-radius:6px" title="Reader paper theme">
                    <option value="light" ${readerTheme === "light" ? "selected" : ""}>☀ Light Paper</option>
                    <option value="dim" ${readerTheme === "dim" ? "selected" : ""}>🌤 Dim</option>
                    <option value="dark" ${readerTheme === "dark" ? "selected" : ""}>🌙 Dark</option>
                  </select>
                  <select id="mail-reader-zoom-sel" style="height:26px;font-size:11px;padding:1px 6px;border-radius:6px" title="Zoom">
                    ${["90", "100", "115", "130"].map((z) => `<option value="${z}" ${String(readerZoom) === z ? "selected" : ""}>${z}%</option>`).join("")}
                  </select>
                  <button type="button" class="btn btn-ghost btn-sm" style="padding:3px 8px;font-size:11px" data-mail-act="toggle-expand">${em.readerExpanded ? "⤡ Compact" : "⤢ Tall"}</button>
                ` : ""}
              </div>
              ${showHtml ? `<button type="button" class="btn btn-ghost btn-sm" style="padding:3px 9px;font-size:11px" data-mail-act="toggle-remote-img">${em.allowRemoteImages ? "🛡 Hide Remote Images" : "🖼 Load Remote Images"}</button>` : ""}
            </div>
          ` : ""}

          ${showHtml
            ? `<iframe class="${frameCls}" sandbox="${iframeSandbox}" referrerpolicy="no-referrer" srcdoc="${esc(_mailBuildSrcDoc(selMsg.body_html, em.allowRemoteImages, readerZoom))}"></iframe>`
            : `<pre class="mail-plain-body">${esc(selMsg.body_text || "(Empty message)")}</pre>`}

          ${isAdv && (selMsg.headers || []).length ? `
            <details style="margin-top:4px;font-size:11.5px">
              <summary class="muted" style="cursor:pointer;font-weight:700">Raw Message Headers (${selMsg.headers.length})</summary>
              <div style="margin-top:6px;padding:8px 10px;border-radius:8px;background:var(--surface-2);border:1px solid var(--border-subtle);max-height:200px;overflow:auto;font-family:var(--mono);font-size:10.5px">
                ${selMsg.headers.map((h) => `<div><strong>${esc(h.name)}:</strong> ${esc(h.value)}</div>`).join("")}
              </div>
            </details>
          ` : ""}
        </div>
      `;
    }

    const errorsBanner = (em.errors || []).length
      ? `<div class="vault-security-banner warn" style="margin-bottom:10px"><span>⚠</span><div>${em.errors.map((er) => `<strong>${esc(er.label)}:</strong> ${esc(er.error)}`).join(" • ")}</div></div>`
      : "";

    const toolbarHtml = `
      <div class="mail-topbar">
        <div class="mail-toolbar" style="flex:1;min-width:260px">
          <input type="search" id="mail-search-input" value="${esc(em.liveSearch !== undefined ? em.liveSearch : (em.search || ""))}" placeholder="Instant filter or Enter for server search (/)…" style="flex:1;min-width:170px;max-width:300px" />
          <button type="button" class="btn btn-ghost btn-sm" id="btn-mail-search" title="Search full mailbox on IMAP server">Search Server</button>
          ${liveQ ? `<button type="button" class="btn btn-ghost btn-sm" id="btn-mail-search-clear" title="Clear search">×</button><span class="mail-search-count" id="mail-search-count">${displayMsgs.length} shown</span>` : `<span class="mail-search-count" id="mail-search-count"></span>`}
          <div class="subtab-bar" style="margin:0">
            ${[["all", "All"], ["unread", "Unread"], ["starred", "Starred"], ["attachments", "📎"]].map(([k, l]) => `<button type="button" class="subtab-btn ${(em.filter || "all") === k ? "active" : ""}" data-mail-filter="${k}" title="${k === "attachments" ? "With attachments" : l}">${l}</button>`).join("")}
          </div>
        </div>
        <div class="mail-sort-row">
          <select id="mail-sort-sel" style="height:30px;font-size:11.5px;padding:2px 7px;border-radius:8px" title="Sort messages">
            ${[
              ["date_desc", "Newest First"],
              ["date_asc", "Oldest First"],
              ["from_asc", "Sender A→Z"],
              ["from_desc", "Sender Z→A"],
              ["subject_asc", "Subject A→Z"],
              ["subject_desc", "Subject Z→A"],
              ["unread_first", "Unread First"],
              ["starred_first", "Starred First"],
              ["attach_first", "Attachments First"],
              ["size_desc", "Largest First"],
              ["size_asc", "Smallest First"],
            ].map(([v, l]) => `<option value="${v}" ${sortKey === v ? "selected" : ""}>↕ ${l}</option>`).join("")}
          </select>
          ${!isSimple ? `
            <select id="mail-group-sel" style="height:30px;font-size:11.5px;padding:2px 7px;border-radius:8px" title="Group messages">
              ${[["none", "No Group"], ["date", "By Date"], ["sender", "By Sender"], ["account", "By Account"]].map(([v, l]) => `<option value="${v}" ${groupBy === v ? "selected" : ""}>${l}</option>`).join("")}
            </select>
            <select id="mail-layout-sel" style="height:30px;font-size:11.5px;padding:2px 7px;border-radius:8px" title="Mail layout">
              ${[["3-pane", "3-Pane"], ["vertical", "Split Bottom"], ["list", "Inbox List"], ["compact", "Compact"], ["cards", "Cards"]].map(([v, l]) => `<option value="${v}" ${layout === v ? "selected" : ""}>▤ ${l}</option>`).join("")}
            </select>
          ` : ""}
          ${isAdv ? `<button type="button" class="btn btn-sm ${threadMode ? "btn-primary" : "btn-ghost"}" style="padding:4px 8px;font-size:11px" data-mail-act="toggle-threads" title="Group replies with matching subject">🧵 Threads</button>` : ""}
          <button type="button" class="btn btn-ghost btn-sm" style="padding:4px 8px;font-size:11px" data-mail-act="export" title="Download folder or full account mail offline (.mbox / .zip)">⬇ Export</button>
          <button type="button" class="btn btn-ghost btn-sm" data-mail-act="refresh" title="Refresh live from IMAP">↻</button>
        </div>
      </div>
    `;

    // Simple mode: clean single-column list OR full reader
    if (isSimple) {
      return `
        ${privacyBar}
        ${errorsBanner}
        ${selMsg
          ? `<div class="mail-pane" style="min-height:520px">${readerHtml}</div>`
          : `
            ${toolbarHtml}
            <div class="mail-pane">
              <div class="mail-pane-head">
                <span>Inbox ${totalUnread ? `<span class="badge badge-blue">${totalUnread} unread</span>` : ""}</span>
                <span class="muted">${totalMatched} message(s)</span>
              </div>
              <div class="mail-list-body">${listRowsHtml}</div>
              <div class="mail-pager">
                <button type="button" class="btn btn-ghost btn-sm" data-mail-page="-1" ${canPrev ? "" : "disabled"}>← Newer</button>
                <span class="muted">${totalMatched ? `${offset + 1}–${Math.min(offset + msgs.length, totalMatched)} of ${totalMatched}` : "0"}</span>
                <button type="button" class="btn btn-ghost btn-sm" data-mail-page="1" ${canNext ? "" : "disabled"}>Older →</button>
              </div>
            </div>
          `}
      `;
    }

    return `
      ${privacyBar}
      ${analystHtml}
      ${errorsBanner}
      ${toolbarHtml}
      <div class="mail-shell layout-${esc(layout)}${selMsg ? " has-open-msg" : ""}">
        <div class="mail-pane mail-folders">
          <div class="mail-pane-head">
            <span>Accounts &amp; Folders</span>
            ${isAdv && activeAccId !== "all" ? `<button type="button" class="btn btn-ghost btn-sm" style="padding:2px 6px;font-size:11px" data-mail-act="new-folder" title="Create folder">+</button>` : ""}
          </div>
          <div class="mail-folders-body">
            <button type="button" class="mail-acc-chip ${activeAccId === "all" ? "active" : ""}" data-mail-acc="all">
              <span>🌐</span><span style="flex:1">Unified Inbox</span>
              ${totalUnread > 0 ? `<span class="badge badge-blue" style="font-size:9.5px;padding:1px 5px">${totalUnread}</span>` : ""}
            </button>
            <div class="muted" style="font-size:10px;text-transform:uppercase;letter-spacing:0.06em;padding:8px 8px 3px">Connected</div>
            ${accounts.map((a) => {
              const isUn = unlockedIds.has(Number(a.id));
              const uCnt = (tel.unread_by_account && tel.unread_by_account[a.id] && tel.unread_by_account[a.id].unread) || 0;
              return `<button type="button" class="mail-acc-chip ${String(activeAccId) === String(a.id) ? "active" : ""}" data-mail-acc="${a.id}">
                <span class="mail-acc-dot" style="background:${esc(a.color_hex || "#3b82f6")}"></span>
                <span style="flex:1;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">${esc(a.label)}</span>
                ${!isUn ? `<span title="Locked">🔒</span>` : uCnt > 0 ? `<span class="badge badge-neutral" style="font-size:9.5px;padding:1px 5px">${uCnt}</span>` : ""}
              </button>`;
            }).join("")}
            ${activeAccId !== "all" && folders.length ? `
              <div class="muted" style="font-size:10px;text-transform:uppercase;letter-spacing:0.06em;padding:10px 8px 3px">Folders</div>
              ${folders.map((f) => `
                <button type="button" class="mail-folder-btn ${activeFolder === f.name ? "active" : ""}" data-mail-folder="${esc(f.name)}">
                  <span style="white-space:nowrap;overflow:hidden;text-overflow:ellipsis">${_mailFolderIcon(f.role)} ${esc(f.name)}</span>
                  ${f.unread > 0 ? `<span class="badge badge-blue" style="font-size:9.5px;padding:1px 5px">${f.unread}</span>` : ""}
                </button>
              `).join("")}
            ` : ""}
          </div>
        </div>

        <div class="mail-pane mail-list">
          <div class="mail-pane-head" style="gap:6px">
            <div style="display:flex;align-items:center;gap:6px;min-width:0">
              ${isAdv && displayMsgs.length ? `<input type="checkbox" id="chk-mail-select-all" ${displayMsgs.length && selectedKeys.size >= displayMsgs.length ? "checked" : ""} title="Select all in view" style="accent-color:var(--green)" />` : ""}
              <span style="white-space:nowrap;overflow:hidden;text-overflow:ellipsis">${activeAccId === "all" ? "Unified Inbox" : esc(activeFolder)}</span>
            </div>
            <div style="display:flex;align-items:center;gap:6px;flex-shrink:0">
              ${isTrashOrSpam && activeAccId !== "all" ? `<button type="button" class="btn btn-danger btn-sm" style="padding:2px 6px;font-size:10px" data-mail-act="empty-folder">Empty</button>` : ""}
              <span class="muted">${displayMsgs.length}${displayMsgs.length !== totalMatched ? `/${totalMatched}` : ""} msg</span>
            </div>
          </div>
          ${isAdv && selectedKeys.size > 0 ? `
            <div class="mail-bulk-bar">
              <strong>${selectedKeys.size} sel</strong>
              <button type="button" class="btn btn-ghost btn-sm" style="padding:2px 6px;font-size:10.5px" data-mail-bulk="mark_read">Read</button>
              <button type="button" class="btn btn-ghost btn-sm" style="padding:2px 6px;font-size:10.5px" data-mail-bulk="mark_unread">Unread</button>
              <button type="button" class="btn btn-ghost btn-sm" style="padding:2px 6px;font-size:10.5px" data-mail-bulk="star">★</button>
              <button type="button" class="btn btn-ghost btn-sm" style="padding:2px 6px;font-size:10.5px" data-mail-bulk="archive">Archive</button>
              <button type="button" class="btn btn-ghost btn-sm" style="padding:2px 6px;font-size:10.5px" data-mail-bulk="export-mbox" title="Download selected messages as .mbox">⬇ .mbox</button>
              <button type="button" class="btn btn-ghost btn-sm" style="padding:2px 6px;font-size:10.5px" data-mail-bulk="export-zip" title="Download selected messages as .zip of .eml files">⬇ .zip</button>
              <button type="button" class="btn btn-danger btn-sm" style="padding:2px 6px;font-size:10.5px" data-mail-bulk="trash">Trash</button>
              <button type="button" class="btn btn-ghost btn-sm" style="padding:2px 6px;font-size:10.5px" data-mail-bulk="clear">✕</button>
            </div>
          ` : ""}
          <div class="mail-list-body">${listRowsHtml}</div>
          <div class="mail-pager">
            <button type="button" class="btn btn-ghost btn-sm" data-mail-page="-1" ${canPrev ? "" : "disabled"}>← Newer</button>
            <span class="muted">${totalMatched ? `${offset + 1}–${Math.min(offset + msgs.length, totalMatched)} of ${totalMatched}` : "0"}</span>
            <button type="button" class="btn btn-ghost btn-sm" data-mail-page="1" ${canNext ? "" : "disabled"}>Older →</button>
          </div>
        </div>

        <div class="mail-pane mail-reader">
          ${readerHtml}
        </div>
      </div>
    `;
  }

  /* =====================================================
   * ROUTINES MODULE (Chores, Workouts & Daily Habits)
   * ===================================================== */
  const RT_CAT_META = {
    morning: ["Morning", "☀"],
    evening: ["Evening", "🌙"],
    chores: ["Chores", "🧹"],
    workout: ["Workout", "🏋"],
    study: ["Study", "📚"],
    cleaning: ["Cleaning", "✨"],
    self_care: ["Self-Care", "🧘"],
    pet: ["Pet Care", "🐾"],
    daily: ["Daily", "🔁"],
    custom: ["Custom", "◈"],
  };
  const RT_DAY_SHORT = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
  const RT_TOD_META = {
    morning: ["☀ Morning", 0],
    afternoon: ["🌤 Afternoon", 1],
    evening: ["🌙 Evening", 2],
    anytime: ["🕒 Anytime", 3],
  };

  function _rtFreqLabel(r) {
    const f = (r.frequency || "daily").toLowerCase();
    if (f === "daily") return "Every day";
    if (f === "weekdays") return "Weekdays (Mon–Fri)";
    if (f === "weekends") return "Weekends (Sat–Sun)";
    if (f === "weekly" || f === "custom_days") {
      const ds = (r.days || []).map((i) => RT_DAY_SHORT[i] || "").filter(Boolean);
      return ds.length ? ds.join(", ") : "Custom";
    }
    return f;
  }

  function _rtFmtTimer(sec) {
    const s = Math.max(0, Math.floor(Number(sec) || 0));
    const m = Math.floor(s / 60);
    const rem = s % 60;
    return `${String(m).padStart(2, "0")}:${String(rem).padStart(2, "0")}`;
  }

  function renderShopping(data, state) {
    const d = data || { lists: [], items: [], accounts: [], aisles: [], summary: {} };
    const mode = state.mode || "basic";
    const isSimple = mode === "simple";
    const isAdv = mode === "advanced" || mode === "analyst";
    const isAnalyst = mode === "analyst";
    const lists = d.lists || [];
    const activeId = state.shoppingListId ? Number(state.shoppingListId) : (lists[0] ? Number(lists[0].id) : 0);
    const activeList = lists.find((l) => Number(l.id) === activeId) || lists[0] || null;
    const allItems = (d.items || []).filter((it) => !activeList || Number(it.list_id) === Number(activeList.id));
    const q = (state.shoppingSearch || "").trim().toLowerCase();
    const items = allItems.filter((it) => !q || `${it.name} ${it.aisle} ${it.store} ${it.notes}`.toLowerCase().includes(q));
    const openIts = items.filter((x) => !x.is_checked);
    const chkIts = items.filter((x) => x.is_checked);
    const sum = d.summary || {};

    // Group open items by aisle
    const byAisle = {};
    openIts.forEach((it) => {
      const a = it.aisle || "Other";
      (byAisle[a] = byAisle[a] || []).push(it);
    });
    const aisleKeys = Object.keys(byAisle).sort();

    const itemRow = (it) => {
      const qtyTxt = Number(it.quantity || 1) !== 1 || it.unit ? `${it.quantity}${it.unit ? " " + it.unit : "×"}` : "";
      const estVal = Number(it.est_price || 0) * Math.max(1, Number(it.quantity || 1));
      return `
        <div class="list-row" style="padding:${isSimple ? "12px 10px" : "8px 10px"};border-bottom:1px solid var(--border-subtle);align-items:center;gap:10px">
          <input type="checkbox" data-shop-toggle="${it.id}" ${it.is_checked ? "checked" : ""} style="width:19px;height:19px;accent-color:var(--green);color-scheme:dark;cursor:pointer;flex-shrink:0" />
          <div style="flex:1;min-width:0;${it.is_checked ? "text-decoration:line-through;opacity:0.58" : ""}">
            <div style="font-weight:600;font-size:${isSimple ? "15.5px" : "13.5px"}">${esc(it.name)} ${it.priority === "high" ? `<span class="badge badge-red">High</span>` : ""}</div>
            ${!isSimple ? `<div class="muted" style="font-size:11.5px">${[qtyTxt, it.store, it.notes].filter(Boolean).map(esc).join(" • ")}</div>` : ""}
          </div>
          ${estVal > 0 ? `<strong class="num" style="font-size:12.5px">${money(estVal)}</strong>` : ""}
          ${isAdv ? `
            <div style="display:flex;gap:4px">
              <button type="button" class="btn btn-ghost btn-sm" style="padding:3px 7px;font-size:11px" data-shop-rem="${it.id}" title="Send to Reminder">☑</button>
              <button type="button" class="btn btn-ghost btn-sm" style="padding:3px 7px;font-size:11px" data-shop-note="${it.id}" title="Save to Notes">✎</button>
              <button type="button" class="btn btn-ghost btn-sm" style="padding:3px 7px;font-size:11px" data-shop-edit="${it.id}" title="Edit">✏</button>
            </div>
          ` : ""}
          <button type="button" class="btn btn-ghost btn-sm" style="padding:3px 7px;font-size:11px;color:#f87171" data-shop-del="${it.id}" title="Delete">✕</button>
        </div>
      `;
    };

    const analystHtml = isAnalyst ? `
      <div class="grid g-2 mb-16">
        <div class="card">
          <div class="card-title">Spend Estimate by Aisle</div>
          ${(sum.by_aisle || []).length ? (sum.by_aisle || []).map((a) => `
            <div class="list-row"><span>${esc(a.aisle)} <span class="muted">(${a.open} open / ${a.checked} done)</span></span><strong class="num">${money(a.est_total)}</strong></div>
          `).join("") : `<div class="muted">No items yet.</div>`}
        </div>
        <div class="card">
          <div class="card-title">Breakdown by Store</div>
          ${(sum.by_store || []).length ? (sum.by_store || []).map((s) => `
            <div class="list-row"><span>${esc(s.store)} <span class="muted">(${s.open} open)</span></span><strong class="num">${money(s.est_total)}</strong></div>
          `).join("") : `<div class="muted">Assign stores to items for store breakdowns.</div>`}
        </div>
      </div>
    ` : "";

    return `
      ${!isSimple ? `
      <div class="grid g-4 mb-16">
        <div class="kpi-card"><div class="kpi-label">Open Items</div><div class="kpi-value num">${sum.open_count || 0}</div><div class="kpi-meta">${lists.length} list(s) active</div></div>
        <div class="kpi-card"><div class="kpi-label">Checked Off</div><div class="kpi-value num pos">${sum.checked_count || 0}</div><div class="kpi-meta">${sum.completion_pct || 0}% complete</div></div>
        <div class="kpi-card"><div class="kpi-label">Est. Open Total</div><div class="kpi-value num">${money(sum.est_open_total || 0)}</div><div class="kpi-meta">Unchecked cart estimate</div></div>
        <div class="kpi-card"><div class="kpi-label">Est. Checked Total</div><div class="kpi-value num pos">${money(sum.est_checked_total || 0)}</div><div class="kpi-meta">Ready for Expense checkout</div></div>
      </div>` : ""}

      <div class="card mb-16">
        <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px;margin-bottom:10px">
          <div style="display:flex;gap:6px;flex-wrap:wrap">
            ${lists.map((l) => `
              <button type="button" class="btn ${activeList && Number(l.id) === Number(activeList.id) ? "btn-primary" : "btn-ghost"} btn-sm" data-shop-list="${l.id}">
                ${esc(l.icon || "🛒")} ${esc(l.name)} <span class="badge" style="margin-left:4px">${l.open_count || 0}</span>
              </button>
            `).join("")}
            <button type="button" class="btn btn-ghost btn-sm" id="btn-shop-new-list">+ New List</button>
          </div>
          <div style="display:flex;gap:6px;flex-wrap:wrap">
            ${activeList && chkIts.length ? `<button type="button" class="btn btn-primary btn-sm" id="btn-shop-checkout">💳 Log Checked → Expense</button>` : ""}
            ${activeList && chkIts.length ? `<button type="button" class="btn btn-ghost btn-sm" id="btn-shop-clear">🧹 Clear Checked</button>` : ""}
            ${activeList && lists.length > 1 ? `<button type="button" class="btn btn-danger btn-sm" id="btn-shop-del-list" data-list-id="${activeList.id}">Delete List</button>` : ""}
          </div>
        </div>

        <form id="shop-quick-form" style="display:flex;gap:8px;flex-wrap:wrap;align-items:center">
          <input type="text" id="shop-quick-input" placeholder='Quick add (e.g. "2 gal Milk", "Apples", "3 pk Batteries")...' style="flex:1;min-width:220px" required />
          ${!isSimple ? `<input type="number" step="0.01" min="0" id="shop-quick-price" placeholder="Est. $" style="width:92px" />` : ""}
          <button type="submit" class="btn btn-primary">+ Add</button>
          ${!isSimple ? `<button type="button" class="btn btn-ghost" id="btn-shop-add-modal">Detailed Add</button>` : ""}
        </form>
        ${!isSimple ? `<div style="margin-top:8px"><input type="text" id="shop-search-input" value="${esc(state.shoppingSearch || "")}" placeholder="Filter items by name, aisle, store, or notes..." style="max-width:340px" /></div>` : ""}
      </div>

      ${analystHtml}

      <div class="card mb-16">
        <div class="card-title">${activeList ? `${esc(activeList.icon || "🛒")} ${esc(activeList.name)}` : "Shopping List"} ${activeList && activeList.store ? `<span class="badge badge-neutral">${esc(activeList.store)}</span>` : ""}</div>
        ${aisleKeys.length ? aisleKeys.map((aisle) => `
          <div style="margin-top:12px">
            <div style="font-size:11px;font-weight:800;text-transform:uppercase;letter-spacing:0.06em;color:var(--text-muted);padding:4px 10px;background:var(--surface-2);border-radius:7px;margin-bottom:4px">${esc(aisle)} (${byAisle[aisle].length})</div>
            ${byAisle[aisle].map(itemRow).join("")}
          </div>
        `).join("") : `<div class="muted" style="padding:18px;text-align:center">List is empty — add items above (smart qty parsing like <code>2 gal Milk</code> supported!).</div>`}
      </div>

      ${chkIts.length ? `
        <div class="card">
          <div class="card-title">Checked Off (${chkIts.length})</div>
          ${chkIts.map(itemRow).join("")}
        </div>
      ` : ""}
    `;
  }

  function renderRoutines(data, state) {
    const d = data || {};
    const mode = (state && state.mode) || "basic";
    const isSimple = mode === "simple";
    const isAdv = mode === "advanced" || mode === "analyst";
    const isAnalyst = mode === "analyst";
    const rTab = (state && state.rtTab) || "today";
    const catFilter = (state && state.rtCat) || "all";
    const routines = d.routines || [];
    const templates = d.templates || [];
    const sum = d.summary || {};
    const timers = (state && state.rtTimers) || {};

    const matchCat = (r) => catFilter === "all" || (r.category || "custom") === catFilter;
    const dueToday = routines.filter((r) => r.is_due_today && matchCat(r));
    const allFiltered = routines.filter(matchCat);

    const headerBar = `
      <div class="hub-banner" style="margin-bottom:14px">
        <div style="min-width:0">
          <div class="hub-greeting">🔁 ${esc(d.day_label || "Routines")}</div>
          <div class="hub-sub">${sum.completed_today || 0}/${sum.due_today || 0} routine(s) done (${sum.today_pct || 0}%) • ${sum.active_count || 0} active${sum.best_active_streak ? ` • Best streak: <strong>${sum.best_active_streak}d 🔥</strong>` : ""}</div>
          <div class="progress-track" style="height:7px;max-width:340px;margin-top:8px"><div class="progress-fill" style="width:${sum.today_pct || 0}%;background:var(--green)"></div></div>
        </div>
        <div class="hub-quick-actions">
          <button type="button" class="btn btn-ghost btn-sm" data-rt-date="-1">← Prev</button>
          <button type="button" class="btn btn-ghost btn-sm" data-rt-date="today">Today</button>
          <button type="button" class="btn btn-ghost btn-sm" data-rt-date="1">Next →</button>
          <button type="button" class="btn btn-primary btn-sm" data-rt-act="add">+ New Routine</button>
        </div>
      </div>
    `;

    const kpiStrip = isSimple ? "" : `
      <div class="grid g-4 mb-14">
        <div class="kpi-card"><div class="kpi-label">Today's Progress</div><div class="kpi-value num ${sum.today_pct === 100 && sum.due_today > 0 ? "pos" : ""}">${sum.completed_today || 0}/${sum.due_today || 0}</div><div class="kpi-meta">${sum.today_pct || 0}% complete • ${sum.in_progress_today || 0} in progress</div></div>
        <div class="kpi-card"><div class="kpi-label">7-Day Adherence</div><div class="kpi-value num">${sum.adherence_7d_pct || 0}%</div><div class="kpi-meta">30-day: ${sum.adherence_30d_pct || 0}%</div></div>
        <div class="kpi-card"><div class="kpi-label">Best Active Streak</div><div class="kpi-value num">${sum.best_active_streak || 0}d</div><div class="kpi-meta">Scheduled days completed in a row</div></div>
        <div class="kpi-card"><div class="kpi-label">Time Invested</div><div class="kpi-value num">${sum.minutes_7d || 0}m</div><div class="kpi-meta">Last 7d • ${sum.minutes_30d || 0}m in 30d</div></div>
      </div>
    `;

    const tabsAndCats = `
      <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px;margin-bottom:12px">
        <div class="subtab-bar" style="margin:0">
          <button type="button" class="subtab-btn ${rTab === "today" ? "active" : ""}" data-rt-tab="today">Today (${sum.due_today || 0})</button>
          <button type="button" class="subtab-btn ${rTab === "all" ? "active" : ""}" data-rt-tab="all">All Routines (${routines.length})</button>
          ${isAdv ? `<button type="button" class="subtab-btn ${rTab === "history" ? "active" : ""}" data-rt-tab="history">History &amp; Trends</button>` : ""}
        </div>
        ${!isSimple ? `
          <div style="display:flex;gap:5px;flex-wrap:wrap">
            <button type="button" class="btn btn-sm ${catFilter === "all" ? "btn-primary" : "btn-ghost"}" style="padding:3px 9px;font-size:11px" data-rt-cat="all">All</button>
            ${Object.entries(RT_CAT_META).filter(([k]) => k === "chores" || k === "workout" || k === "morning" || k === "evening" || k === "study" || routines.some((r) => r.category === k)).map(([k, [lbl, ico]]) => `
              <button type="button" class="btn btn-sm ${catFilter === k ? "btn-primary" : "btn-ghost"}" style="padding:3px 9px;font-size:11px" data-rt-cat="${k}">${ico} ${lbl}</button>
            `).join("")}
          </div>
        ` : ""}
      </div>
    `;

    const templatesCard = `
      <div class="card mb-16">
        <div class="card-header"><div><div class="card-title">✨ Starter Routine Templates</div><div class="card-subtitle">Add ready-made routines in 1 click, then customize any step, sets/reps, or schedule</div></div></div>
        <div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(220px,1fr));gap:10px">
          ${templates.map((t) => `
            <div style="padding:12px;border-radius:11px;background:var(--surface-2);border:1px solid var(--border-subtle);display:flex;flex-direction:column;gap:6px">
              <div style="display:flex;align-items:center;gap:8px"><span style="font-size:18px">${esc(t.icon)}</span><strong style="font-size:13px">${esc(t.name)}</strong></div>
              <div class="muted" style="font-size:11.5px;flex:1">${esc(t.description)}</div>
              <div style="display:flex;justify-content:space-between;align-items:center;font-size:11px" class="muted">
                <span>${t.step_count} steps • ~${t.target_minutes}m</span>
                <button type="button" class="btn btn-primary btn-sm" style="padding:3px 9px;font-size:11px" data-rt-tpl="${esc(t.key)}">+ Add</button>
              </div>
            </div>
          `).join("")}
        </div>
      </div>
    `;

    const renderRoutineCard = (r) => {
      const lg = r.today_log || {};
      const compSet = new Set(lg.completed_steps || []);
      const isDone = lg.status === "completed";
      const isSkip = lg.status === "skipped";
      const tm = timers[r.id] || { secs: 0, running: false };
      const cMeta = RT_CAT_META[r.category] || ["Custom", "◈"];
      return `
        <div class="rt-card ${isDone ? "is-done" : ""} ${isSkip ? "is-skipped" : ""}" data-rt-card="${r.id}">
          <div class="rt-card-top">
            <div class="rt-title-row">
              <span class="rt-icon-badge" style="background:${esc(r.color_hex || "#10b981")}22;color:${esc(r.color_hex || "#10b981")}">${esc(r.icon || cMeta[1])}</span>
              <div style="min-width:0">
                <div style="font-weight:800;font-size:14.5px;display:flex;align-items:center;gap:6px;flex-wrap:wrap">
                  <span>${esc(r.name)}</span>
                  ${isDone ? `<span class="badge badge-green" style="font-size:9.5px">Done ✓</span>` : isSkip ? `<span class="badge badge-neutral" style="font-size:9.5px">Skipped</span>` : ""}
                </div>
                <div class="muted" style="font-size:11.5px">${esc(cMeta[0])}${r.scheduled_time ? ` • ${esc(r.scheduled_time)}` : ""}${r.target_minutes ? ` • ~${r.target_minutes}m` : ""}${!isSimple && r.current_streak > 0 ? ` • 🔥 ${r.current_streak}d` : ""}</div>
              </div>
            </div>
            <div style="display:flex;gap:4px;align-items:center;flex-shrink:0">
              ${!isSimple ? `<span class="rt-timer-pill ${tm.running ? "running" : ""}" data-rt-timer-disp="${r.id}">${_rtFmtTimer(tm.secs)}</span><button type="button" class="btn btn-ghost btn-sm" style="padding:3px 7px;font-size:11px" data-rt-timer="${r.id}" title="Start / Pause timer">${tm.running ? "⏸" : "▶"}</button>` : ""}
              <button type="button" class="btn btn-ghost btn-sm" style="padding:3px 7px;font-size:11px" data-rt-edit="${r.id}" title="Edit routine">✎</button>
            </div>
          </div>

          ${r.steps && r.steps.length ? `
            <div class="rt-steps">
              ${r.steps.map((st) => {
                const ck = compSet.has(Number(st.id)) || isDone;
                return `<label class="rt-step-row ${ck ? "checked" : ""}">
                  <input type="checkbox" class="rt-step-cb" data-rt-step="${r.id}|${st.id}" ${ck ? "checked" : ""} />
                  <div style="min-width:0;flex:1">
                    <div class="rt-step-title">${esc(st.title)}${!st.is_required ? ` <span class="muted" style="font-size:10px">(opt)</span>` : ""}</div>
                    ${isAdv && st.detail ? `<div class="muted" style="font-size:11px">${esc(st.detail)}</div>` : ""}
                  </div>
                  <div class="rt-step-meta">
                    ${st.sets_reps ? `<span class="badge badge-neutral" style="font-size:9.5px">${esc(st.sets_reps)}</span>` : ""}
                    ${st.duration_mins ? `<span>${st.duration_mins}m</span>` : ""}
                  </div>
                </label>`;
              }).join("")}
            </div>
          ` : r.description ? `<div class="muted" style="font-size:12.5px">${esc(r.description)}</div>` : ""}

          <div style="display:flex;align-items:center;gap:8px;margin-top:auto">
            <div class="progress-track" style="height:6px;flex:1"><div class="progress-fill" style="width:${lg.pct || 0}%;background:${esc(r.color_hex || "var(--green)")}"></div></div>
            <span class="num muted" style="font-size:11px;min-width:34px;text-align:right">${lg.pct || 0}%</span>
          </div>

          <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:6px;padding-top:6px;border-top:1px solid var(--border-subtle)">
            <div style="display:flex;gap:5px;flex-wrap:wrap">
              ${!isDone
                ? `<button type="button" class="btn btn-primary btn-sm" style="padding:4px 10px;font-size:11.5px" data-rt-complete="${r.id}|completed">✓ Complete</button>`
                : `<button type="button" class="btn btn-ghost btn-sm" style="padding:4px 9px;font-size:11.5px" data-rt-complete="${r.id}|reset">↺ Undo</button>`}
              ${!isDone && !isSkip ? `<button type="button" class="btn btn-ghost btn-sm" style="padding:4px 8px;font-size:11.5px" data-rt-complete="${r.id}|skipped">Skip</button>` : ""}
            </div>
            ${isAdv ? `<button type="button" class="btn btn-ghost btn-sm" style="padding:4px 8px;font-size:11.5px" data-rt-log="${r.id}">⏱ Log${lg.duration_mins ? ` (${lg.duration_mins}m)` : ""}${lg.effort_rating ? ` ★${lg.effort_rating}` : ""}</button>` : ""}
          </div>
        </div>
      `;
    };

    let bodyHtml = "";
    if (!routines.length) {
      bodyHtml = `
        <div class="card mb-16" style="text-align:center;padding:24px">
          <div style="font-size:38px;margin-bottom:6px">🔁</div>
          <h3 style="font-size:18px;font-weight:800;margin-bottom:6px">Build Your Daily Routines</h3>
          <p class="muted" style="max-width:520px;margin:0 auto 14px;font-size:13px">Track morning/evening resets, home chores, workout routines with sets &amp; reps, study blocks, cleaning, or anything repeatable — with streaks and adherence stats.</p>
          <button type="button" class="btn btn-primary" data-rt-act="add">+ Create Custom Routine</button>
        </div>
        ${templatesCard}
      `;
    } else if (rTab === "today") {
      if (!dueToday.length) {
        bodyHtml = `<div class="card" style="padding:26px;text-align:center"><div class="muted" style="font-size:13.5px">No routines scheduled for <strong>${esc(d.day_label)}</strong>${catFilter !== "all" ? ` in <strong>${esc(catFilter)}</strong>` : ""}. Check <strong>All Routines</strong> or add a new one!</div></div>`;
      } else {
        const grouped = {};
        dueToday.forEach((r) => {
          const tod = r.time_of_day || "anytime";
          (grouped[tod] = grouped[tod] || []).push(r);
        });
        const orderedKeys = Object.keys(grouped).sort((a, b) => ((RT_TOD_META[a] || ["", 9])[1]) - ((RT_TOD_META[b] || ["", 9])[1]));
        bodyHtml = orderedKeys.map((tod) => {
          const lbl = (RT_TOD_META[tod] || [tod])[0];
          const items = grouped[tod];
          const dCnt = items.filter((x) => (x.today_log && x.today_log.status === "completed")).length;
          return `
            <div class="rt-group-hdr"><span>${esc(lbl)}</span><span>${dCnt}/${items.length} done</span></div>
            <div class="rt-grid mb-12">${items.map(renderRoutineCard).join("")}</div>
          `;
        }).join("");
      }
    } else if (rTab === "all") {
      bodyHtml = `
        <div class="rt-grid mb-16">
          ${allFiltered.map((r) => {
            const cMeta = RT_CAT_META[r.category] || ["Custom", "◈"];
            return `
              <div class="rt-card ${r.is_active ? "" : "is-skipped"}">
                <div class="rt-card-top">
                  <div class="rt-title-row">
                    <span class="rt-icon-badge" style="background:${esc(r.color_hex || "#10b981")}22;color:${esc(r.color_hex || "#10b981")}">${esc(r.icon || cMeta[1])}</span>
                    <div>
                      <div style="font-weight:800;font-size:14.5px">${esc(r.name)} ${r.is_active ? "" : `<span class="badge badge-neutral" style="font-size:9px">Paused</span>`}</div>
                      <div class="muted" style="font-size:11.5px">${esc(cMeta[0])} • ${esc(_rtFreqLabel(r))}${r.scheduled_time ? ` @ ${esc(r.scheduled_time)}` : ""}</div>
                    </div>
                  </div>
                  <span class="badge badge-neutral">${(r.steps || []).length} steps</span>
                </div>
                ${r.description ? `<div class="muted" style="font-size:12.5px">${esc(r.description)}</div>` : ""}
                <div style="display:flex;gap:12px;font-size:11.5px;flex-wrap:wrap" class="muted">
                  <span>Streak: <strong style="color:var(--text)">${r.current_streak || 0}d</strong> (best ${r.best_streak || 0}d)</span>
                  <span>30d: <strong style="color:var(--text)">${r.adherence_30d || 0}%</strong></span>
                  ${r.avg_duration_mins ? `<span>Avg: <strong style="color:var(--text)">${r.avg_duration_mins}m</strong></span>` : ""}
                </div>
                <div style="display:flex;gap:6px;flex-wrap:wrap;padding-top:6px;border-top:1px solid var(--border-subtle)">
                  <button type="button" class="btn btn-primary btn-sm" style="padding:3px 9px;font-size:11px" data-rt-edit="${r.id}">✎ Edit</button>
                  <button type="button" class="btn btn-ghost btn-sm" style="padding:3px 9px;font-size:11px" data-rt-toggle-active="${r.id}|${r.is_active ? "0" : "1"}">${r.is_active ? "⏸ Pause" : "▶ Resume"}</button>
                  ${isAdv ? `<button type="button" class="btn btn-ghost btn-sm" style="padding:3px 9px;font-size:11px" data-rt-dup="${r.id}">⧉ Duplicate</button>` : ""}
                  <button type="button" class="btn btn-danger btn-sm" style="padding:3px 9px;font-size:11px;margin-left:auto" data-rt-del="${r.id}">Delete</button>
                </div>
              </div>
            `;
          }).join("")}
        </div>
        ${templatesCard}
      `;
    } else if (rTab === "history") {
      const hm = d.heatmap_30d || [];
      const dow = d.dow_stats || [];
      const cats = d.category_breakdown || [];
      const bn = d.step_bottlenecks || [];
      bodyHtml = `
        <div class="card mb-16">
          <div class="card-header"><div class="card-title">📅 30-Day Routine Heatmap</div><span class="muted" style="font-size:11.5px">Darker green = higher daily completion %</span></div>
          <div class="rt-heatmap">
            ${hm.map((c) => {
              const bg = c.due === 0 ? "var(--surface-2)" : c.pct === 0 ? "rgba(239,68,68,0.16)" : c.pct < 50 ? "rgba(0,200,5,0.2)" : c.pct < 100 ? "rgba(0,200,5,0.48)" : "var(--green)";
              const fg = c.pct === 100 ? "#041104" : "var(--text-secondary)";
              return `<div class="rt-hm-cell" style="background:${bg};color:${fg}" title="${esc(c.date)}: ${c.completed}/${c.due} (${c.pct}%)">${esc(c.date.slice(8))}</div>`;
            }).join("")}
          </div>
        </div>
        <div class="grid g-2 mb-16">
          <div class="card">
            <div class="card-header"><div class="card-title">📊 Completion by Day of Week</div></div>
            <div class="rt-dow-bars">
              ${dow.map((dw) => `
                <div class="rt-dow-col" title="${dw.day}: ${dw.done}/${dw.due} (${dw.pct}%)">
                  <span class="muted" style="font-size:10px">${dw.pct}%</span>
                  <div class="rt-dow-bar" style="height:${Math.max(4, Math.round((dw.pct / 100) * 86))}px"></div>
                  <strong style="font-size:11px">${dw.day}</strong>
                </div>
              `).join("")}
            </div>
          </div>
          <div class="card">
            <div class="card-header"><div class="card-title">🏷 Category Breakdown (30d)</div></div>
            ${cats.length ? `<div class="table-wrap"><table><thead><tr><th>Category</th><th class="right">Routines</th><th class="right">Adherence</th><th class="right">Time</th></tr></thead><tbody>
              ${cats.map((c) => `<tr><td>${esc((RT_CAT_META[c.category] || [c.category, "◈"])[1])} ${esc((RT_CAT_META[c.category] || [c.category])[0])}</td><td class="right num">${c.count}</td><td class="right num"><strong>${c.adherence_30d}%</strong></td><td class="right num">${c.minutes_30d}m</td></tr>`).join("")}
            </tbody></table></div>` : `<div class="muted" style="font-size:12.5px">No active routines yet.</div>`}
          </div>
        </div>
        ${isAnalyst ? `
          <div class="card">
            <div class="card-header"><div class="card-title">🔬 Most-Skipped Step Bottlenecks</div><span class="muted" style="font-size:11.5px">Analyst mode • steps below 80% over logged days</span></div>
            ${bn.length ? bn.map((b) => `<div class="list-row"><div><div class="list-title">${esc(b.routine_icon)} ${esc(b.step_title)}</div><div class="list-sub">${esc(b.routine_name)} • ${b.hits}/${b.logged_days} logged days</div></div><span class="badge ${b.completion_rate < 50 ? "badge-red" : "badge-amber"}">${b.completion_rate}%</span></div>`).join("") : `<div class="muted" style="font-size:12.5px">No bottleneck steps detected yet — keep checking off routines!</div>`}
          </div>
        ` : ""}
      `;
    }

    return `${headerBar}${kpiStrip}${tabsAndCats}${bodyHtml}`;
  }

  /* =====================================================
   * ANGER MANAGEMENT & COOLDOWN SUITE (v3.7.0 — Dev-gated)
   * ===================================================== */
  function renderAngerManagement(data, settings, state) {
    const s = settings || {};
    const logs = (data && data.logs) || [];
    const sum = (data && data.summary) || {};
    const linked = (data && data.linked) || {};
    const well = linked.wellness_today || null;
    const chk = linked.latest_checkin || null;
    const hunterOn = s.hunter_tracker_enabled === "true";
    const filtTrig = String((state && state.angerFilterTrigger) || "all");
    const filtRows = filtTrig === "all" ? logs : logs.filter((r) => String(r.trigger_category || "other") === filtTrig);
    const weekly = sum.weekly_counts || [];
    const maxWk = Math.max(1, ...weekly.map((w) => Number(w.count || 0)));
    const trigLabels = {
      work: "💼 Work",
      traffic: "🚗 Traffic / Driving",
      finance: "💸 Finance / Bills",
      disc_golf: "🥏 Disc Golf (Tree Kick)",
      school: "🎓 School / Exams",
      family: "🏠 Family / Friends",
      online: "📱 Online / Tech",
      sleep: "😴 Tired / Hangry",
      hunter: "🕵️ Hunter Being Late",
      other: "⚡ Other",
    };
    const intColor = (v) => {
      const n = Number(v || 0);
      if (n >= 8) return "badge-red";
      if (n >= 5) return "badge-amber";
      return "badge-green";
    };
    return `
      <div class="card mb-16" style="border-left:4px solid var(--green)">
        <div class="card-header" style="flex-wrap:wrap;gap:10px">
          <div>
            <div class="card-title">🧘 Anger Management &amp; Cooldown Center <span class="badge badge-neutral" style="font-size:9.5px">Dev-Enabled</span></div>
            <div class="card-subtitle">Actually helpful calm-down tools, guided breathing, trigger tracking, cognitive reframes &amp; wellness links</div>
          </div>
          <div style="display:flex;gap:8px;flex-wrap:wrap">
            <button type="button" class="btn btn-primary btn-sm" id="btn-anger-add">+ Log Incident / Trigger</button>
            <button type="button" class="btn btn-ghost btn-sm" data-nav="wellness">♥ Wellness</button>
            <button type="button" class="btn btn-ghost btn-sm" data-nav="notes">✎ Notes</button>
            <button type="button" class="btn btn-ghost btn-sm" data-nav="reminders">☑ Reminders</button>
            ${hunterOn ? `<button type="button" class="btn btn-ghost btn-sm" data-nav="hunter" style="color:var(--amber)">🕵️ Check Hunter</button>` : ""}
          </div>
        </div>
        <div class="grid g-4">
          <div class="kpi-card">
            <div class="kpi-label">Incidents Logged</div>
            <div class="kpi-value num">${esc(sum.total_incidents || 0)}</div>
            <div class="kpi-meta">${esc(sum.today_count || 0)} today</div>
          </div>
          <div class="kpi-card">
            <div class="kpi-label">Days Since High (7+)</div>
            <div class="kpi-value num pos">${sum.days_since_high == null ? "—" : `${esc(sum.days_since_high)}d`}</div>
            <div class="kpi-meta">${sum.days_since_high == null ? "No 7+ incidents yet" : "Keep the calm streak going"}</div>
          </div>
          <div class="kpi-card">
            <div class="kpi-label">Avg Before → After</div>
            <div class="kpi-value num">${sum.total_incidents ? `${esc(sum.avg_before)} → ${esc(sum.avg_after || "—")}` : "—"}</div>
            <div class="kpi-meta">${sum.avg_drop ? `Avg drop: −${esc(sum.avg_drop)} pts` : "Log after-score to track relief"}</div>
          </div>
          <div class="kpi-card">
            <div class="kpi-label">Top Trigger / Best Tool</div>
            <div class="kpi-value" style="font-size:15px">${sum.top_trigger ? esc(trigLabels[sum.top_trigger] || sum.top_trigger) : "None yet"}</div>
            <div class="kpi-meta">${sum.best_coping ? `Best: ${esc(sum.best_coping)} (−${esc(sum.best_coping_drop)})` : "Use coping tools to measure"}</div>
          </div>
        </div>
      </div>

      <div class="grid g-2 mb-16">
        <!-- Guided Breathing & Cooldown Timer -->
        <div class="card">
          <div class="card-header" style="flex-wrap:wrap;gap:8px">
            <div>
              <div class="card-title">🌬 Guided Breathing &amp; Cooldown Timer</div>
              <div class="card-subtitle">Pause before reacting — follow the visual ring</div>
            </div>
            <select id="anger-breath-mode" style="height:30px;font-size:12px">
              <option value="box">Box Breathing (4-4-4-4)</option>
              <option value="478">4-7-8 Deep Calm</option>
              <option value="pause60">60-Second Reply Pause</option>
            </select>
          </div>
          <div class="breath-ring-wrap">
            <div class="breath-ring" id="anger-breath-ring">
              <div class="breath-phase" id="anger-breath-phase">Ready</div>
              <div class="breath-secs" id="anger-breath-secs">4</div>
            </div>
            <div class="muted" id="anger-breath-sub" style="font-size:12px;text-align:center">Press Start to guide your breathing for 4 calm cycles.</div>
            <div style="display:flex;gap:8px;flex-wrap:wrap">
              <button type="button" class="btn btn-primary btn-sm" id="btn-anger-breath-start">▶ Start</button>
              <button type="button" class="btn btn-ghost btn-sm" id="btn-anger-breath-reset">↺ Reset</button>
            </div>
          </div>
        </div>

        <!-- Reframe Prompts, 5-4-3-2-1 Grounding & Linked Wellness -->
        <div class="card">
          <div class="card-header"><div class="card-title">🧭 Quick Grounding &amp; Linked Context</div></div>
          <div style="background:var(--surface-2);border:1px solid var(--border-subtle);border-radius:10px;padding:10px 12px;margin-bottom:10px;font-size:12.5px">
            <strong>Linked Wellness Today:</strong>
            ${well
              ? `Sleep: <strong>${esc(well.sleep_hours ?? "—")}h</strong> • Energy: <strong>${esc(well.energy ?? "—")}/5</strong> • Mood: <strong>${esc(well.mood ?? "—")}/5</strong> • Water: <strong>${esc(well.water_oz ?? "—")} oz</strong>`
              : `<span class="muted">No wellness check-in logged today yet.</span> <button type="button" class="link-btn" data-nav="wellness">Log Wellness →</button>`}
            ${chk ? `<div class="muted" style="font-size:11.5px;margin-top:4px">Latest Daily Check-In (${esc(chk.date)}): <em>${esc(chk.mood_label || "—")}</em> — ${esc(chk.highlight || "")}</div>` : ""}
          </div>
          <div style="font-size:12px;font-weight:700;margin-bottom:6px">5-4-3-2-1 Grounding Checklist</div>
          <div style="display:flex;flex-direction:column;gap:5px;font-size:12px;margin-bottom:12px">
            <label class="checkbox-row"><input type="checkbox" /> <strong>5</strong> things you can see right now</label>
            <label class="checkbox-row"><input type="checkbox" /> <strong>4</strong> things you can physically touch</label>
            <label class="checkbox-row"><input type="checkbox" /> <strong>3</strong> sounds you can hear</label>
            <label class="checkbox-row"><input type="checkbox" /> <strong>2</strong> things you can smell</label>
            <label class="checkbox-row"><input type="checkbox" /> <strong>1</strong> calm next step you control</label>
          </div>
          <div style="display:flex;gap:6px;flex-wrap:wrap">
            <button type="button" class="btn btn-ghost btn-sm" id="btn-anger-reframe">💡 Random Reframe Prompt</button>
            <button type="button" class="btn btn-ghost btn-sm" id="btn-anger-quick-reminder">☑ Add Cooldown Reminder</button>
          </div>
          <div id="anger-reframe-out" class="muted mt-8" style="font-size:12px;font-style:italic"></div>
        </div>
      </div>

      <!-- 8-Week Trend -->
      <div class="card mb-16">
        <div class="card-header">
          <div class="card-title">📊 Last 8 Weeks — Incident Trend</div>
          <span class="muted" style="font-size:11.5px">Lower bars = calmer weeks</span>
        </div>
        <div class="mini-bar-chart">
          ${weekly.map((w) => {
            const h = w.count > 0 ? Math.max(10, Math.round((Number(w.count) / maxWk) * 86)) : 3;
            return `<div class="mini-bar-col" title="${esc(w.label)}: ${esc(w.count)} incident(s)">
              <span class="num muted" style="font-size:10px">${w.count || ""}</span>
              <div class="mini-bar-fill" style="height:${h}px;background:${w.count >= 4 ? "var(--red)" : w.count >= 2 ? "var(--amber)" : w.count === 1 ? "var(--blue)" : "var(--border)"}"></div>
              <span class="mini-bar-lbl">${esc(w.label)}</span>
            </div>`;
          }).join("")}
        </div>
      </div>

      <!-- Incident Log Table -->
      <div class="card">
        <div class="card-header" style="flex-wrap:wrap;gap:8px">
          <div class="card-title">📝 Trigger &amp; Cooldown Log (${filtRows.length})</div>
          <select id="anger-filter-trigger" style="height:30px;font-size:12px">
            <option value="all" ${filtTrig === "all" ? "selected" : ""}>All Triggers</option>
            ${Object.entries(trigLabels).map(([k, l]) => `<option value="${k}" ${filtTrig === k ? "selected" : ""}>${esc(l)}</option>`).join("")}
          </select>
        </div>
        ${filtRows.length
          ? `<div class="table-wrap"><table>
              <thead><tr><th>When</th><th>Trigger</th><th>Situation</th><th>Intensity</th><th>Coping Strategy</th><th class="right">Actions</th></tr></thead>
              <tbody>
                ${filtRows.map((r) => `<tr>
                  <td class="num" style="white-space:nowrap">${esc(r.date)}<div class="muted" style="font-size:10.5px">${esc(r.time || "")}${r.duration_mins ? ` • ${r.duration_mins}m` : ""}</div></td>
                  <td><span class="badge badge-neutral">${esc(trigLabels[r.trigger_category] || r.trigger_category || "Other")}</span></td>
                  <td style="max-width:260px"><strong>${esc(r.situation || "(No description)")}</strong>${r.physical_cues ? `<div class="muted" style="font-size:11px">Cues: ${esc(r.physical_cues)}</div>` : ""}${r.notes ? `<div class="muted" style="font-size:11px">${esc(r.notes)}</div>` : ""}</td>
                  <td style="white-space:nowrap"><span class="badge ${intColor(r.intensity_before)}">${esc(r.intensity_before)}/10</span>${r.intensity_after != null ? ` → <span class="badge ${intColor(r.intensity_after)}">${esc(r.intensity_after)}/10</span>` : ""}</td>
                  <td class="muted" style="font-size:12px">${esc(r.coping_strategy || "—")}</td>
                  <td class="right" style="white-space:nowrap">
                    <button type="button" class="link-btn" data-anger-note="${r.id}" title="Save reflection to Notes">✎ Note</button>
                    <button type="button" class="link-btn" style="margin-left:6px" data-anger-edit="${r.id}">Edit</button>
                    <button type="button" class="link-btn danger" style="margin-left:6px" data-anger-del="${r.id}">Del</button>
                  </td>
                </tr>`).join("")}
              </tbody>
            </table></div>`
          : `<div class="empty-state">No incidents logged yet — either you're super zen or haven't clicked <strong>+ Log Incident / Trigger</strong> yet.</div>`}
      </div>
    `;
  }

  /* =====================================================
   * HUNTER TRACKER (v3.7.0 — Pure Joke, Dev-Only)
   * ===================================================== */
  function renderHunterTracker(data, settings, state) {
    const s = settings || {};
    const allLogs = (data && data.logs) || [];
    const sum = (data && data.summary) || {};
    const curStatus = (data && data.status) || s.hunter_current_status || 'Definitely "5 minutes away"';
    const curNote = (data && data.custom_note) || s.hunter_custom_note || "";
    const curCat = (state && state.hunterCatFilter) || "all";
    const angerOn = s.anger_mgmt_enabled === "true";
    const etaGuess = Number((state && state.hunterEtaInput) ?? 5);
    const realLow = Math.max(12, Math.round(etaGuess * 3.5 + 10));
    const realHigh = Math.max(25, Math.round(etaGuess * 5.2 + 22));
    const CATS = [
      ["late", "⏰", "5 Min Away / Late", "badge-amber"],
      ["spark", "⚡", "Spark Shift", "badge-blue"],
      ["electrician", "🔌", "Electrician School", "badge-purple"],
      ["crashout", "🤬", "Crashout / Freakout", "badge-red"],
      ["smoke", "🌿", "Smoke Sesh / Baked", "badge-green"],
      ["party", "🍺", "Drinks / Party", "badge-amber"],
      ["unhinged", "🤪", "Unhinged Lore", "badge-red"],
      ["showed_up", "🏆", "Showed Up (RARE)", "badge-green"],
    ];
    const catMap = Object.fromEntries(CATS.map(([k, i, l, b]) => [k, { ico: i, lbl: l, badge: b }]));
    const cc = sum.category_counts || {};
    const logs = curCat === "all" ? allLogs : allLogs.filter((r) => (r.category || "late") === curCat);
    const topCatInfo = catMap[sum.top_category || "late"] || catMap.late;
    const STATUS_OPTS = [
      'Definitely "5 minutes away"',
      "Doing a Spark Run (Allegedly)",
      "In Electrician School (Barely Awake)",
      "Full Crashout / Freakout Mode",
      "Baked on the Couch",
      "Drinks / Party Mode",
      "Unhinged Side Quest",
      "Eating Taco Bell (Allegedly)",
      "Playing Games / In Queue",
      "MIA — Last Seen 3 Hours Ago",
      "Actually On Time (HISTORIC EVENT)",
    ];
    return `
      <div class="hunter-banner mb-16">
        <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:12px;flex-wrap:wrap">
          <div>
            <div style="font-size:18px;font-weight:800">🕵️ Hunter Tracker <span class="badge badge-amber" style="font-size:10px;vertical-align:middle">FRIEND LORE • DEV TAB</span></div>
            <div class="muted" style="font-size:12.5px;margin-top:3px">Full telemetry on Hunter's side quests: Spark shifts, electrician school, crashouts, smoke/party logs, ETA lies &amp; unhinged lore.</div>
          </div>
          <div style="display:flex;gap:8px;flex-wrap:wrap">
            <button type="button" class="btn btn-primary btn-sm" id="btn-hunter-add">+ Log Event</button>
            <button type="button" class="btn btn-ghost btn-sm" id="btn-hunter-back-dev">← Dev Mode</button>
            ${angerOn ? `<button type="button" class="btn btn-ghost btn-sm" data-nav="anger" style="color:var(--green)">🧘 Anger Management</button>` : ""}
          </div>
        </div>
      </div>

      <div class="grid g-4 mb-16">
        <div class="kpi-card">
          <div class="kpi-label">Total Lore Entries</div>
          <div class="kpi-value num">${esc(sum.sightings || 0)}</div>
          <div class="kpi-meta">${esc(sum.showed_count || 0)} showed up (${esc(sum.show_up_rate || 0)}%)</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">Avg Chaos / Rage</div>
          <div class="kpi-value num" style="color:${Number(sum.avg_chaos || 0) >= 7 ? "var(--red)" : "var(--amber)"}">${esc(sum.avg_chaos || 0)}/10</div>
          <div class="kpi-meta">${esc(sum.crashouts || 0)} crashout(s) • Peak ${esc(sum.max_chaos || 0)}/10</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">Avg "5 Min" Delay</div>
          <div class="kpi-value num" style="color:var(--amber)">${esc(sum.avg_delay_mins || 0)}m</div>
          <div class="kpi-meta">${esc(sum.total_five_min_lies || 0)} certified "5 min" lies</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">Top Category</div>
          <div class="kpi-value" style="font-size:15px">${topCatInfo.ico} ${esc(topCatInfo.lbl)}</div>
          <div class="kpi-meta">Top excuse: ${esc(sum.top_excuse || "—")}</div>
        </div>
      </div>

      <div class="card mb-16" style="padding:12px 14px">
        <div style="font-size:12px;font-weight:700;margin-bottom:8px;color:var(--text-secondary)">⚡ Quick 1-Tap Log</div>
        <div style="display:flex;gap:6px;flex-wrap:wrap">
          <button type="button" class="btn btn-ghost btn-sm" data-hunter-quick="late">⏰ +1 "5 mins away"</button>
          <button type="button" class="btn btn-ghost btn-sm" data-hunter-quick="spark">⚡ +1 Spark Shift</button>
          <button type="button" class="btn btn-ghost btn-sm" data-hunter-quick="electrician">🔌 +1 Electrician School</button>
          <button type="button" class="btn btn-ghost btn-sm" data-hunter-quick="crashout">🤬 +1 Crashout / Freakout</button>
          <button type="button" class="btn btn-ghost btn-sm" data-hunter-quick="smoke">🌿 +1 Smoke Sesh</button>
          <button type="button" class="btn btn-ghost btn-sm" data-hunter-quick="party">🍺 +1 Drinks / Party</button>
          <button type="button" class="btn btn-ghost btn-sm" data-hunter-quick="unhinged">🤪 +1 Unhinged Lore</button>
          <button type="button" class="btn btn-primary btn-sm" data-hunter-quick="showed_up">🏆 +1 Showed Up!</button>
        </div>
      </div>

      <div class="grid g-2 mb-16">
        <div class="card">
          <div class="card-header"><div class="card-title">📡 Live Hunter Status</div></div>
          <div class="form-field mb-12">
            <label>Current Status</label>
            <select id="hunter-status-sel">
              ${STATUS_OPTS.map((opt) => `<option value="${esc(opt)}" ${curStatus === opt ? "selected" : ""}>${esc(opt)}</option>`).join("")}
            </select>
          </div>
          <div class="form-field mb-12">
            <label>Field Intel Note</label>
            <input id="hunter-status-note" value="${esc(curNote)}" placeholder="e.g. Says he's leaving Spark / trade school soon…" />
          </div>
          <div style="display:flex;gap:8px;flex-wrap:wrap">
            <button type="button" class="btn btn-primary btn-sm" id="btn-hunter-save-status">Update Status</button>
          </div>
        </div>

        <div class="card">
          <div class="card-header"><div class="card-title">🧮 Scientific ETA Predictor &amp; Lore Generator</div></div>
          <div class="form-field mb-12">
            <label>Minutes Hunter claims he is away: <strong id="hunter-eta-raw">${etaGuess}</strong> min</label>
            <input type="range" id="hunter-eta-slider" min="1" max="45" value="${etaGuess}" style="width:100%" />
          </div>
          <div style="background:var(--surface-2);border:1px solid var(--border-subtle);border-radius:10px;padding:10px 12px;margin-bottom:12px">
            <div class="muted" style="font-size:11px">Estimated Actual Arrival Window</div>
            <div style="font-size:20px;font-weight:800;color:var(--amber)" id="hunter-eta-result">${realLow}–${realHigh} minutes</div>
          </div>
          <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap">
            <button type="button" class="btn btn-ghost btn-sm" id="btn-hunter-excuse">🎲 Random Excuse / Quote</button>
            <span class="muted" id="hunter-excuse-out" style="font-size:12px;font-style:italic"></span>
          </div>
        </div>
      </div>

      <div class="card">
        <div class="card-header" style="flex-wrap:wrap;gap:8px">
          <div class="card-title">📜 Official Hunter Lore Log (${logs.length}${curCat !== "all" ? ` / ${allLogs.length}` : ""})</div>
          <div class="subtab-bar" style="margin:0;flex-wrap:wrap">
            <button type="button" class="subtab-btn ${curCat === "all" ? "active" : ""}" data-hunter-cat-filter="all">All (${allLogs.length})</button>
            ${CATS.map(([k, i, l]) => `<button type="button" class="subtab-btn ${curCat === k ? "active" : ""}" data-hunter-cat-filter="${k}">${i} ${esc(l.split(" ")[0])} (${cc[k] || 0})</button>`).join("")}
          </div>
        </div>
        ${logs.length
          ? `<div class="table-wrap"><table>
              <thead><tr><th>When</th><th>Category</th><th>Event / Activity</th><th>Location</th><th>Excuse / Trigger</th><th>Chaos / Delay</th><th class="right">Actions</th></tr></thead>
              <tbody>
                ${logs.map((r) => {
                  const ci = catMap[r.category || "late"] || catMap.late;
                  const ch = Number(r.chaos_level ?? 5);
                  return `<tr>
                    <td class="num" style="white-space:nowrap">${esc(r.date)}<div class="muted" style="font-size:10.5px">${esc(r.time || "")}</div></td>
                    <td style="white-space:nowrap"><span class="badge ${ci.badge}" style="font-size:9.5px">${ci.ico} ${esc(ci.lbl)}</span></td>
                    <td><strong>${esc(r.activity)}</strong> ${r.actually_showed ? `<span class="badge badge-green" style="font-size:9px">Showed Up!</span>` : ""}${r.notes ? `<div class="muted" style="font-size:11px">${esc(r.notes)}</div>` : ""}</td>
                    <td class="muted">${esc(r.location || "—")}</td>
                    <td class="muted" style="font-size:12px">${esc(r.excuse || "—")}</td>
                    <td class="num" style="white-space:nowrap"><strong>${ch}/10</strong> chaos<div class="muted" style="font-size:10.5px">${esc(r.promised_mins || 0)}m → ${esc(r.actual_delay_mins || 0)}m • Lore ${esc(r.lore_rating || 5)}/10</div></td>
                    <td class="right"><button type="button" class="link-btn danger" data-hunter-del="${r.id}">Del</button></td>
                  </tr>`;
                }).join("")}
              </tbody>
            </table></div>`
          : `<div class="empty-state">No matching Hunter lore logged yet. Hit a <strong>1-Tap Log</strong> button above or click <strong>+ Log Event</strong>!</div>`}
      </div>
    `;
  }

  /* =====================================================
   * EVERYTHING — Full Top-to-Bottom Data Archive (v3.8.0)
   * ===================================================== */
  const EVERYTHING_GROUPS = [
    { group: "Finance & Accounts", items: [
      ["accounts", "🏦", "Accounts & Debts"],
      ["transactions", "⇄", "Transactions"],
      ["budgets", "📊", "Budgets"],
      ["categories", "🏷", "Categories"],
      ["category_rules", "⚙", "Auto-Categorization Rules"],
      ["balance_snapshots", "📸", "Balance Snapshots"],
      ["goals", "◎", "Savings Goals"],
    ]},
    { group: "Bills, Subscriptions & Credit", items: [
      ["subscriptions", "↻", "Subscriptions & Bills"],
      ["subscription_charges", "💳", "Subscription Charges"],
      ["credit_scores", "★", "Credit Scores"],
    ]},
    { group: "Investing & Retirement", items: [
      ["holdings", "↗", "Stock & ETF Holdings"],
      ["holding_price_history", "📉", "Price History"],
      ["ira_contributions", "🏛", "IRA Contributions"],
      ["four01k_contributions", "🪴", "401(k) Contributions"],
      ["four01k_holdings", "📦", "401(k) Holdings"],
    ]},
    { group: "Work, Paystubs & Gig Income", items: [
      ["jobs", "💼", "Jobs"],
      ["work_shifts", "◴", "Work Shifts"],
      ["work_time_off", "🏖", "Time Off / PTO"],
      ["paystubs", "◫", "Paystubs"],
      ["spark_entries", "⚡", "Walmart Spark / Stride Weeks"],
    ]},
    { group: "School & Academics", items: [
      ["school_semesters", "🎓", "Semesters"],
      ["school_courses", "📚", "Courses"],
      ["assignments", "📝", "Assignments"],
      ["school_items", "🎒", "School Costs & Items"],
      ["school_aid", "💰", "Financial Aid & Scholarships"],
    ]},
    { group: "Vehicles & Home", items: [
      ["vehicles", "🚗", "Vehicles"],
      ["vehicle_odometer_logs", "⏲", "Odometer Logs"],
      ["vehicle_maintenance", "🔧", "Maintenance Schedules"],
      ["vehicle_records", "📄", "Service Records"],
      ["upkeep_items", "🏠", "Home Upkeep"],
    ]},
    { group: "Planning, Calendar, Tasks & Shopping", items: [
      ["planner_blocks", "🗓", "Planner Blocks"],
      ["planner_daily", "📋", "Planner Daily Notes"],
      ["appointments", "📅", "Appointments"],
      ["calendar_feeds", "🔗", "Calendar Feeds"],
      ["external_events", "📆", "Synced Calendar Events"],
      ["reminders", "☑", "Reminders"],
      ["reminder_lists", "📑", "Reminder Lists"],
      ["shopping_lists", "🛒", "Shopping Lists"],
      ["shopping_items", "🧺", "Shopping Items"],
      ["daily_checkins", "✓", "Daily Check-Ins"],
      ["notes", "✎", "Notes"],
      ["note_folders", "📁", "Note Folders"],
    ]},
    { group: "Health, Routines & Wellness", items: [
      ["routines", "🔁", "Routines"],
      ["routine_steps", "🪜", "Routine Steps"],
      ["routine_logs", "📊", "Routine Logs"],
      ["medications", "💊", "Medications"],
      ["medication_logs", "✓", "Medication Logs"],
      ["wellness_daily", "♥", "Wellness Daily Logs"],
      ["wellness_workouts", "💪", "Workouts"],
    ]},
    { group: "Disc Golf, Running & People", items: [
      ["saved_people", "👥", "People / Teammates Presets"],
      ["disc_golf_courses", "📍", "Disc Golf Course Presets"],
      ["disc_golf_rounds", "🥏", "Disc Golf Rounds"],
      ["disc_golf_scores", "🎯", "Disc Golf Hole Scores"],
      ["disc_golf_discs", "🎒", "Disc Bag"],
      ["runs", "🏃", "Runs"],
      ["running_shoes", "👟", "Running Shoes"],
      ["personal_best_overrides", "🏆", "Personal Best Overrides"],
    ]},
    { group: "System & Logs", items: [
      ["import_logs", "⇪", "Import Logs"],
      ["record_locks", "🔒", "Protected / Locked Records"],
      ["settings", "⚙", "Settings"],
    ]},
  ];

  function renderEverything(data, state) {
    const tables = (data && data.tables) || {};
    const q = String((state && state.everythingSearch) || "").trim().toLowerCase();
    const groups = [...EVERYTHING_GROUPS];
    if (data && data.anger_enabled) groups.push({ group: "Anger Management (Dev)", items: [["anger_logs", "🧘", "Anger Logs"]] });
    if (data && data.hunter_enabled) groups.push({ group: "Hunter Tracker (Dev)", items: [["hunter_logs", "🎯", "Hunter Logs"]] });

    const fmtCell = (v) => {
      if (v === null || v === undefined || v === "") return "—";
      if (typeof v === "object") return JSON.stringify(v);
      const s = String(v);
      return s.length > 220 ? s.slice(0, 220) + "…" : s;
    };

    const hiddenCols = new Set(["track_json", "splits_json", "password_enc", "ciphertext", "encrypted_blob", "is_demo"]);

    const sectionHtml = groups.map((g) => {
      const gid = "ev-sec-" + g.group.toLowerCase().replace(/[^a-z0-9]+/g, "-");
      const subBlocks = g.items.map(([tblName, ico, lbl]) => {
        const raw = Array.isArray(tables[tblName]) ? tables[tblName] : [];
        const rows = q
          ? raw.filter((r) => lbl.toLowerCase().includes(q) || g.group.toLowerCase().includes(q) || JSON.stringify(r).toLowerCase().includes(q))
          : raw;
        if (!rows.length) return "";
        const cols = [];
        const colSeen = new Set();
        rows.slice(0, 50).forEach((r) => {
          Object.keys(r || {}).forEach((k) => {
            if (!hiddenCols.has(k) && !colSeen.has(k) && cols.length < 14) {
              colSeen.add(k); cols.push(k);
            }
          });
        });
        return `
          <div class="mb-16">
            <div style="display:flex;justify-content:space-between;align-items:center;margin:10px 0 6px;padding-bottom:4px;border-bottom:1px solid var(--border)">
              <strong style="font-size:14px">${ico} ${esc(lbl)}</strong>
              <span class="badge badge-green">${rows.length} row${rows.length === 1 ? "" : "s"}</span>
            </div>
            <div class="table-wrap" style="max-height:none">
              <table>
                <thead><tr>${cols.map((c) => `<th>${esc(c)}</th>`).join("")}</tr></thead>
                <tbody>
                  ${rows.map((r) => `<tr>${cols.map((c) => `<td style="max-width:260px;word-break:break-word;font-size:12px">${esc(fmtCell(r[c]))}</td>`).join("")}</tr>`).join("")}
                </tbody>
              </table>
            </div>
          </div>`;
      }).join("");
      if (!subBlocks.trim()) return "";
      return `
        <div class="card mb-16" id="${gid}" style="scroll-margin-top:80px">
          <div class="card-header"><div class="card-title">${esc(g.group)}</div></div>
          ${subBlocks}
        </div>`;
    }).join("");

    const totalVisibleTables = Object.values(tables).filter((arr) => Array.isArray(arr) && arr.length > 0).length;

    return `
      <div class="card-hero mb-16">
        <div class="card-header" style="flex-wrap:wrap;gap:10px">
          <div>
            <div class="rh-eyebrow">Full Database Archive — Top to Bottom</div>
            <div class="rh-value">${Number(data.total_records || 0).toLocaleString()} <span style="font-size:18px;color:var(--text-muted)">total records</span></div>
            <div class="muted" style="font-size:12.5px">v${esc(data.app_version || "3.8.0")} • ${totalVisibleTables} populated tables • Encrypted vault items (${data.vault_encrypted_count || 0}) &amp; IMAP passwords stay excluded for safety.</div>
          </div>
          <div style="display:flex;gap:8px;flex-wrap:wrap">
            <a class="btn btn-ghost btn-sm" href="/api/export/backup.json">⇩ Export Full JSON</a>
            <button type="button" class="btn btn-ghost btn-sm" id="btn-ev-print-desk">🖨 Print Page</button>
          </div>
        </div>
        <div style="display:flex;gap:10px;align-items:center;flex-wrap:wrap;margin-top:10px">
          <input id="ev-desk-search" placeholder="Search everything across all tables (merchant, course, person, note, date…)" value="${esc((state && state.everythingSearch) || "")}" style="flex:1;min-width:260px" />
          ${q ? `<button type="button" class="btn btn-ghost btn-sm" id="btn-ev-clear-search">Clear</button>` : ""}
        </div>
        <div style="display:flex;gap:6px;flex-wrap:wrap;margin-top:10px">
          ${groups.map((g) => {
            const gid = "ev-sec-" + g.group.toLowerCase().replace(/[^a-z0-9]+/g, "-");
            const cnt = g.items.reduce((s, [t]) => s + (Array.isArray(tables[t]) ? tables[t].length : 0), 0);
            if (!cnt) return "";
            return `<button type="button" class="btn btn-ghost btn-sm" data-ev-desk-jump="${gid}">${esc(g.group)} (${cnt})</button>`;
          }).join("")}
        </div>
      </div>
      ${sectionHtml || `<div class="card"><div class="empty-state">No records match "${esc(q)}".</div></div>`}
    `;
  }

  return {
    BUILTIN_ICONS,
    SIDEBAR_ITEMS_META,
    formatIcon,
    THEME_PRESETS,
    LAYOUT_PRESETS,
    SIMPLE_APPS,
    renderSimpleLauncher,
    setChartPrefs,
    renderModuleModeStrip,
    renderCompleteOverview,
    renderOverview,
    renderTransactions,
    renderMetrics,
    renderAccounts,
    renderGoals,
    renderSchool,
    renderSpark,
    renderPaystubs,
    renderTaxes,
    renderInvestments,
    render401k,
    renderSettings,
    renderNotes,
    renderVehicles,
    renderSchedule,
    renderAssignments,
    renderWorkSchedule,
    renderCalendar,
    renderPlanner,
    renderMedications,
    renderHelp,
    renderDiscGolf,
    renderWellness,
    renderRunning,
    renderSubscriptions,
    renderCredit,
    renderMyDay,
    renderDailyCheckin,
    renderAnalystPanel,
    renderChangelog,
    renderSafeVault,
    renderPasswords,
    renderVaultSecurityFooter,
    renderReminders,
    renderRoutines,
    renderShopping,
    renderEmail,
    renderTaxCenter,
    renderAngerManagement,
    renderHunterTracker,
    renderEverything,
    money,
    pct,
    esc,
  };
})();
