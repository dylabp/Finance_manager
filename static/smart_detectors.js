/* LifeLedger Experimental Smart Detectors & Non-Destructive Automations View.
 * Strictly opt-in (hidden unless `exp_smart_detectors_enabled === "true"`).
 */
(function () {
  "use strict";

  const esc = (s) =>
    String(s ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  const money = (v) =>
    "$" +
    Number(v || 0).toLocaleString("en-US", {
      minimumFractionDigits: 2,
      maximumFractionDigits: 2,
    });

  let activeTab = "all";
  let lastReport = null;

  function badgeHtml(sev) {
    if (sev === "high") return `<span class="badge badge-red">High</span>`;
    if (sev === "warn") return `<span class="badge badge-amber">Heads up</span>`;
    return `<span class="badge badge-green">Info</span>`;
  }

  function renderView(container, ctx) {
    const { api, toast, state, refreshSettings, onGotoView } = ctx;
    container.innerHTML = `<div class="card"><div class="muted">Scanning local database for patterns, recurring bills, duplicates &amp; alerts…</div></div>`;

    const autoCatOn =
      state && state.meta && state.meta.settings && state.meta.settings.exp_auto_categorize_on_sync === "true";

    async function load() {
      try {
        lastReport = await api("/api/detectors");
        try { lastReport._merges = (await api("/api/detectors/merges")).merges || []; } catch (_) { lastReport._merges = []; }
        try { lastReport._runs = (await api("/api/detectors/automations/runs")).runs || []; } catch (_) { lastReport._runs = []; }
        draw();
      } catch (err) {
        container.innerHTML = `<div class="card"><div style="color:var(--red)">Failed to run Smart Detectors: ${esc(err.message)}</div></div>`;
      }
    }

    function draw() {
      const r = lastReport;
      if (!r) return;
      const sum = r.summary || {};
      const T = (window.LL_DETECT && window.LL_DETECT.KINDS) || {};
      const nm = (k, fb) => (T[k] ? `${T[k].icon} ${T[k].name}` : fb);
      const tabs = [
        ["all", `Everything (${sum.total || 0})`],
        ["recurring", `${nm("recurring", "Bills & Subs")} (${sum.recurring_bills || 0})`],
        ["duplicates", `${nm("duplicates", "Duplicates")} (${sum.duplicates || 0})`],
        ["anomalies", `${nm("anomalies", "Fees & Spikes")} (${sum.anomalies || 0})`],
        ...((r.cash_advance_mode || "review") === "off" ? [] : [["cash", `${nm("cash", "Cash advances")} (${sum.cash_advances || 0})`]]),
        ["categories", `${nm("categories", "Auto-Categorize")} (${sum.category_suggestions || 0})`],
        ["cashflow", `${nm("cashflow", "Income & Cashflow")} (${(sum.income_streams || 0) + (sum.cashflow_alerts || 0)})`],
        ["life", `${nm("life", "Life & Health")} (${sum.life_alerts || 0})`],
      ];
      const introTxt = (window.LL_DETECT && window.LL_DETECT.intro) || "";
      const tabWhat = activeTab !== "all" && T[activeTab] ? T[activeTab].what : "";

      const show = (t) => activeTab === "all" || activeTab === t;

      const recurringHtml = show("recurring")
        ? `<div class="card" style="margin-bottom:14px">
            <div class="card-header">
              <div>
                <div class="card-title">🔄 Detected Recurring Bills &amp; Subscriptions <span class="badge badge-neutral">${(r.recurring_bills || []).length}</span></div>
                <div class="muted" style="font-size:11.5px">Found from synced &amp; imported expense cadence not yet tracked in Bills/Subscriptions. Nothing is added until you click <strong>+ Track</strong>.</div>
              </div>
            </div>
            ${
              (r.recurring_bills || []).length
                ? `<div style="display:flex;flex-direction:column;gap:8px">
                  ${r.recurring_bills
                    .map(
                      (b, idx) => `<div style="display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:10px;padding:10px 12px;background:var(--surface-2);border:1px solid var(--border-subtle);border-radius:10px">
                        <div style="min-width:220px;flex:1">
                          <div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap">
                            <strong>${esc(b.name)}</strong>
                            <span class="badge badge-neutral">${esc(b.frequency)}</span>
                            ${b.is_variable ? `<span class="badge badge-amber">Variable</span>` : ""}
                            <span class="badge ${b.confidence === "high" ? "badge-green" : "badge-neutral"}">${esc(b.confidence)}</span>
                          </div>
                          <div class="muted" style="font-size:11.5px;margin-top:3px">
                            ${b.occurrences} charges • Avg ${money(b.amount)} (${money(b.monthly_est)}/mo) • Last ${esc(b.last_date)} • Next est. ${esc(b.next_due_date)} • ${esc(b.category)}
                          </div>
                        </div>
                        <div style="display:flex;gap:6px;flex-wrap:wrap">
                          <button type="button" class="btn btn-primary btn-sm" data-sd-add-sub="${idx}">+ Track Bill</button>
                          <button type="button" class="btn btn-ghost btn-sm" data-sd-dismiss-kind="recurring_bill" data-sd-dismiss-fp="${esc(b.fingerprint)}">Dismiss</button>
                        </div>
                      </div>`
                    )
                    .join("")}
                </div>`
                : `<div class="muted" style="font-size:12.5px;padding:6px 0">No untracked recurring bills or subscriptions detected right now.</div>`
            }
          </div>`
        : "";

      const L = window.LL_DETECT;
      const roleChip = (role) => ({
        keep: `<span class="badge badge-green">Keep</span>`,
        remove: `<span class="badge badge-red">Extra copy</span>`,
        real: `<span class="badge badge-neutral">Real purchase</span>`,
        check: `<span class="badge badge-amber">Check</span>`,
      }[role] || "");
      const clusterCard = (c) => {
        const v = L && L.clusterVerdict ? L.clusterVerdict(c) : { tone: "maybe", title: "Possible duplicate", text: c.reason || "" };
        const firstId = c.rows[0] && c.rows[0].id;
        const rowsHtml = c.rows
          .map((t, i) => `<tr><td>${roleChip(t.role)}</td><td>${esc(t.date)}</td><td>${esc(t.merchant || t.description)}</td><td>${esc(L ? L.sourceLabel(t.source) : t.source)}</td>
            <td>${c.status === "unsure" && i > 0 && t.role === "check" ? `<button type="button" class="btn btn-ghost btn-sm" style="color:var(--red)" data-sd-merge-keep="${firstId}" data-sd-merge-rm="${t.id}" title="Removes this row and keeps the first one, filling in any category or notes it was missing. You can undo it.">Merge into first</button>` : ""}</td></tr>`)
          .join("");
        const mergeArg = encodeURIComponent(JSON.stringify(c.merges.map((m) => [m.keep_id, m.remove_id])));
        const ids = encodeURIComponent(JSON.stringify(c.rows.map((t) => t.id)));
        return `<div style="padding:12px;background:var(--surface-2);border:1px solid var(--border-subtle);border-radius:10px">
          <div style="display:flex;justify-content:space-between;gap:8px;flex-wrap:wrap;align-items:center">
            <div style="font-weight:800;font-size:14px">${c.count} × ${money(c.amount)} <span class="muted" style="font-weight:500">${esc(c.merchant)} • ${esc(c.first_date)}${c.last_date !== c.first_date ? ` → ${esc(c.last_date)}` : ""}</span></div>
            <span class="badge ${v.tone === "likely" ? "badge-amber" : v.tone === "fine" ? "badge-green" : "badge-neutral"}">${esc(v.title)}</span>
          </div>
          <div style="font-size:12.5px;margin:6px 0">${esc(v.text)}</div>
          <table class="data-table" style="font-size:12px;margin:6px 0"><thead><tr><th></th><th>Date</th><th>Shop</th><th>Came from</th><th></th></tr></thead><tbody>${rowsHtml}</tbody></table>
          <div style="display:flex;gap:6px;flex-wrap:wrap">
            ${c.merges.length ? `<button type="button" class="btn btn-primary btn-sm" data-sd-merge-all="${mergeArg}" title="Removes the extra cop${c.merges.length === 1 ? "y" : "ies"} and keeps the bank's row. You can undo it.">Merge the extra cop${c.merges.length === 1 ? "y" : "ies"}</button>` : ""}
            <button type="button" class="btn btn-ghost btn-sm" data-sd-dismiss-cluster="${ids}">They're different, keep all</button>
          </div>
        </div>`;
      };
      const dupClusters = r.duplicate_clusters || [];
      const sepClusters = r.separate_clusters || [];
      const mergesAll = r._merges || [];
      const dupHtml = show("duplicates")
        ? `<div class="card" style="margin-bottom:14px">
            <div class="card-header">
              <div>
                <div class="card-title">👯 Possible Duplicate Transactions <span class="badge badge-neutral">${dupClusters.length}</span></div>
                <div class="muted" style="font-size:11.5px">Groups of charges with the same account, amount and shop within a few days. Charges your bank listed separately (each has its own bank id) are treated as real repeat purchases and moved to the quiet list below. Nothing is merged unless you click it or turn on <strong>Automations</strong> above, and every merge can be undone.</div>
              </div>
            </div>
            ${
              dupClusters.length
                ? `<div style="display:flex;flex-direction:column;gap:8px">${dupClusters.map(clusterCard).join("")}</div>`
                : `<div class="muted" style="font-size:12.5px;padding:6px 0">Nothing needs a look right now.</div>`
            }
            ${sepClusters.length ? `<details style="margin-top:12px;border-top:1px solid var(--border-subtle);padding-top:10px">
              <summary style="cursor:pointer;font-weight:700;font-size:12.5px">Looks like separate purchases (${sepClusters.length}) <span class="muted" style="font-weight:400">— no action needed</span></summary>
              <div style="display:flex;flex-direction:column;gap:6px;margin-top:8px">
                ${sepClusters.map((c) => `<div style="font-size:12.5px;padding:7px 10px;background:var(--surface-2);border:1px solid var(--border-subtle);border-radius:9px">
                  <strong>${c.count} × ${money(c.amount)}</strong> ${esc(c.merchant)} <span class="muted">• ${esc(c.first_date)}${c.last_date !== c.first_date ? ` → ${esc(c.last_date)}` : ""}</span>
                  <div class="muted" style="font-size:11.5px">${esc(c.reason)}</div>
                </div>`).join("")}
              </div>
            </details>` : ""}
            ${mergesAll.length ? `<div style="margin-top:12px;border-top:1px solid var(--border-subtle);padding-top:10px">
              <div style="font-weight:700;font-size:12.5px;margin-bottom:6px">Recently merged</div>
              ${mergesAll.map((m) => `<div style="display:flex;justify-content:space-between;align-items:center;gap:8px;font-size:12.5px;padding:3px 0"><span>${esc(m.date || "")} • ${esc(m.merchant || "Transaction")} • ${m.amount != null ? "$" + Number(m.amount).toFixed(2) : ""}${m.auto ? ` <span class="badge badge-neutral" title="${esc(m.reason || "Merged automatically")}">auto</span>` : ""}</span><button type="button" class="btn btn-ghost btn-sm" data-sd-undo="${m.id}">Undo</button></div>`).join("")}
            </div>` : ""}
          </div>`
        : "";

      const anomHtml = show("anomalies")
        ? `<div class="card" style="margin-bottom:14px">
            <div class="card-header">
              <div>
                <div class="card-title">🚨 Fees, Price Hikes &amp; Unusual Charges <span class="badge badge-neutral">${(r.anomalies || []).length}</span></div>
                <div class="muted" style="font-size:11.5px">Detects bank/overdraft/ATM/late fees, recurring charge increases (≥10% &amp; ≥$2), and unusually high merchant spikes (≥2.5×).</div>
              </div>
            </div>
            ${
              (r.anomalies || []).length
                ? `<div style="display:flex;flex-direction:column;gap:8px">
                  ${r.anomalies
                    .map(
                      (a) => `<div style="display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:10px;padding:10px 12px;background:var(--surface-2);border:1px solid var(--border-subtle);border-radius:10px">
                        <div style="flex:1;min-width:220px">
                          <div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap">${badgeHtml(a.severity)} <strong>${esc(a.title)}</strong></div>
                          <div class="muted" style="font-size:11.5px;margin-top:3px">${esc(a.detail)}</div>
                        </div>
                        <button type="button" class="btn btn-ghost btn-sm" data-sd-dismiss-kind="anomaly" data-sd-dismiss-fp="${esc(a.fingerprint)}">Dismiss</button>
                      </div>`
                    )
                    .join("")}
                </div>`
                : `<div class="muted" style="font-size:12.5px;padding:6px 0">No fees, price hikes, or spending spikes detected.</div>`
            }
          </div>`
        : "";

      const cashMode = r.cash_advance_mode || "review";
      const cashList = r.cash_advances || [];
      const cashKinds = (L && L.cashKinds) || {};
      const cashHighN = cashList.filter((f) => f.confidence === "high").length;
      const cashHtml = show("cash") && cashMode !== "off"
        ? `<div class="card" style="margin-bottom:14px">
            <div class="card-header" style="display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:10px">
              <div>
                <div class="card-title">💳 Cash Advances <span class="badge badge-neutral">${cashList.length}</span></div>
                <div class="muted" style="font-size:11.5px;max-width:75ch">Borrowed cash from a credit card or an advance app. Marking one keeps it out of your income and spending totals (the fee and interest still count as spending), and a card-to-bank advance stays linked as a transfer. Cards usually start charging interest on day one.</div>
              </div>
              ${cashHighN > 1 ? `<button type="button" class="btn btn-primary btn-sm" id="btn-sd-ca-all">Mark all ${cashHighN} high-confidence</button>` : ""}
            </div>
            ${cashList.length
              ? `<div style="display:flex;flex-direction:column;gap:8px">${cashList.map((f) => `<div style="display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:10px;padding:10px 12px;background:var(--surface-2);border:1px solid var(--border-subtle);border-radius:10px">
                  <div style="flex:1;min-width:240px">
                    <div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap"><span class="badge ${f.confidence === "high" ? "badge-green" : "badge-amber"}">${f.confidence === "high" ? "Confident" : "Worth a look"}</span> <strong>${esc(f.title)}</strong> <span class="badge badge-neutral">${esc(cashKinds[f.subtype] || f.subtype)}</span></div>
                    <div class="muted" style="font-size:11.5px;margin-top:3px">${esc(f.date)}${f.account_name ? " · " + esc(f.account_name) : ""} · ${money(f.amount)}${(f.fee_ids || []).length && !/^fee/.test(f.subtype) ? ` · ${f.fee_ids.length} linked fee${f.fee_ids.length === 1 ? "" : "s"}` : ""}${f.repayment_id ? " · paid back" : ""}${(f.create || []).length ? ` · ${money(f.create.reduce((s, c) => s + Number(c.amount || 0), 0))} extra counted as a fee` : ""}</div>
                    <div class="muted" style="font-size:11.5px;margin-top:2px">${esc(f.reason)}</div>
                  </div>
                  <div style="display:flex;gap:6px;flex-wrap:wrap">
                    <button type="button" class="btn btn-primary btn-sm" data-sd-ca-apply="${esc(f.fingerprint)}">Mark as cash advance</button>
                    <button type="button" class="btn btn-ghost btn-sm" data-sd-ca-no="${esc(f.fingerprint)}">Not a cash advance</button>
                  </div>
                </div>`).join("")}</div>`
              : `<div class="muted" style="font-size:12.5px;padding:6px 0">No cash advances found. If you take one (a card advance to your bank, or an app like EarnIn), it will show up here after your next bank sync.</div>`}
          </div>`
        : "";

      const catHtml = show("categories")
        ? `<div class="card" style="margin-bottom:14px">
            <div class="card-header" style="display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:10px">
              <div>
                <div class="card-title">🏷️ Auto-Categorize Uncategorized Transactions <span class="badge badge-neutral">${(r.category_suggestions || []).length}</span></div>
                <div class="muted" style="font-size:11.5px">Uses your own category rules &amp; past merchant history. Only touches blank / <em>Other</em> / <em>Uncategorized</em> rows without manual override.</div>
              </div>
              <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center">
                ${(r.category_suggestions || []).some((s) => s.confidence === "high") ? `<button type="button" class="btn btn-primary btn-sm" id="btn-sd-apply-high">Apply All High-Conf</button>` : ""}
              </div>
            </div>
            ${
              (r.category_suggestions || []).length
                ? `<div style="display:flex;flex-direction:column;gap:6px">
                  ${r.category_suggestions
                    .slice(0, 40)
                    .map(
                      (s) => `<div style="display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:8px;padding:8px 11px;background:var(--surface-2);border:1px solid var(--border-subtle);border-radius:9px">
                        <div style="flex:1;min-width:200px">
                          <strong>${esc(s.merchant || s.description)}</strong>
                          <span class="muted" style="font-size:11.5px"> • ${esc(s.date)} • ${money(s.amount)}</span>
                          <div class="muted" style="font-size:11.5px">${esc(s.current_category)} → <strong style="color:var(--green)">${esc(s.suggested_category)}</strong> <span class="badge ${s.confidence === "high" ? "badge-green" : "badge-neutral"}">${esc(s.confidence)}</span> • ${esc(s.reason)}</div>
                        </div>
                        <div style="display:flex;gap:6px">
                          <button type="button" class="btn btn-primary btn-sm" data-sd-apply-one="${s.transaction_id}">Apply</button>
                          <button type="button" class="btn btn-ghost btn-sm" data-sd-dismiss-kind="cat_suggest" data-sd-dismiss-fp="${esc(s.fingerprint)}">Ignore</button>
                        </div>
                      </div>`
                    )
                    .join("")}
                </div>`
                : `<div class="muted" style="font-size:12.5px;padding:6px 0">Everything looks cleanly categorized (or not enough merchant history yet).</div>`
            }
          </div>`
        : "";

      const cfHtml = show("cashflow")
        ? `<div class="card" style="margin-bottom:14px">
            <div class="card-header">
              <div>
                <div class="card-title">💰 Cashflow Cushion &amp; Detected Income Streams</div>
                <div class="muted" style="font-size:11.5px">Upcoming 14-day bill coverage warnings plus recurring paycheck/gig payout detection.</div>
              </div>
            </div>
            ${(r.cashflow_alerts || [])
              .map(
                (c) => `<div style="display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:10px;padding:10px 12px;margin-bottom:8px;background:var(--surface-2);border:1px solid var(--border-subtle);border-radius:10px">
                  <div style="flex:1;min-width:220px">
                    <div style="display:flex;align-items:center;gap:6px">${badgeHtml(c.severity)} <strong>${esc(c.title)}</strong></div>
                    <div class="muted" style="font-size:11.5px;margin-top:2px">${esc(c.detail)}</div>
                  </div>
                  <div style="display:flex;gap:6px">
                    <button type="button" class="btn btn-ghost btn-sm" data-sd-remind-title="${esc(c.title)}" data-sd-remind-due="${esc(c.due_date || "")}" data-sd-remind-notes="${esc(c.detail)}">+ Reminder</button>
                    <button type="button" class="btn btn-ghost btn-sm" data-sd-dismiss-kind="cashflow" data-sd-dismiss-fp="${esc(c.fingerprint)}">Dismiss</button>
                  </div>
                </div>`
              )
              .join("")}
            ${
              (r.income_streams || []).length
                ? `<div style="display:flex;flex-direction:column;gap:8px;margin-top:6px">
                  ${r.income_streams
                    .map(
                      (inc) => `<div style="display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:10px;padding:10px 12px;background:var(--surface-2);border:1px solid var(--border-subtle);border-radius:10px">
                        <div>
                          <strong>💵 ${esc(inc.name)}</strong> <span class="badge badge-green">${esc(inc.frequency)}</span>
                          <div class="muted" style="font-size:11.5px;margin-top:2px">Avg ${money(inc.amount)} (~${money(inc.monthly_est)}/mo) • ${inc.occurrences} deposits • Next expected ${esc(inc.next_due_date)}</div>
                        </div>
                        <button type="button" class="btn btn-ghost btn-sm" data-sd-dismiss-kind="income_stream" data-sd-dismiss-fp="${esc(inc.fingerprint)}">Dismiss</button>
                      </div>`
                    )
                    .join("")}
                </div>`
                : !(r.cashflow_alerts || []).length
                ? `<div class="muted" style="font-size:12.5px;padding:6px 0">No cashflow shortfalls or untracked recurring paychecks detected.</div>`
                : ""
            }
          </div>`
        : "";

      const lifeHtml = show("life")
        ? `<div class="card" style="margin-bottom:14px">
            <div class="card-header">
              <div>
                <div class="card-title">🧠 Cross-App Detectors (Credit, Budgets, Goals, Vehicles, Meds, Running &amp; Sync) <span class="badge badge-neutral">${(r.life_alerts || []).length}</span></div>
                <div class="muted" style="font-size:11.5px">Safe read-only watchers across LifeLedger modules. Turn any alert into a Reminder with one click.</div>
              </div>
            </div>
            ${
              (r.life_alerts || []).length
                ? `<div style="display:flex;flex-direction:column;gap:8px">
                  ${r.life_alerts
                    .map(
                      (la) => `<div style="display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:10px;padding:10px 12px;background:var(--surface-2);border:1px solid var(--border-subtle);border-radius:10px">
                        <div style="flex:1;min-width:220px">
                          <div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap">${badgeHtml(la.severity)} <strong>${esc(la.title)}</strong> <span class="badge badge-neutral">${esc(la.subtype)}</span></div>
                          <div class="muted" style="font-size:11.5px;margin-top:2px">${esc(la.detail)}</div>
                        </div>
                        <div style="display:flex;gap:6px;flex-wrap:wrap">
                          ${la.view ? `<button type="button" class="btn btn-ghost btn-sm" data-goto-view="${esc(la.view)}">Open →</button>` : ""}
                          <button type="button" class="btn btn-ghost btn-sm" data-sd-remind-title="${esc(la.title)}" data-sd-remind-due="${esc(la.due_date || "")}" data-sd-remind-notes="${esc(la.detail)}">+ Reminder</button>
                          <button type="button" class="btn btn-ghost btn-sm" data-sd-dismiss-kind="life" data-sd-dismiss-fp="${esc(la.fingerprint)}">Dismiss</button>
                        </div>
                      </div>`
                    )
                    .join("")}
                </div>`
                : `<div class="muted" style="font-size:12.5px;padding:6px 0">All clear across credit cards, budgets, goals, vehicles, medications, shoes &amp; bank links!</div>`
            }
          </div>`
        : "";

      const dupMode = r.dup_auto_mode || "off";
      const cfg = (state && state.meta && state.meta.settings) || {};
      const autoBillsOn = cfg.exp_auto_track_bills === "true";
      const autoAlertsOn = cfg.exp_auto_alert_reminders === "true";
      const runs = (r._runs || []).slice(0, 5);
      const fmtRun = (x) => String(x.started_at || "").replace("T", " ").slice(0, 16);
      const automationsHtml = `<div class="card" style="margin-bottom:14px">
          <div class="card-header" style="display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:10px">
            <div>
              <div class="card-title">⚙️ Automations</div>
              <div class="muted" style="font-size:11.5px">Let Smart Detectors do the routine clean-up after each bank sync. Each one is off until you turn it on, shows you a preview first, and every change can be undone.</div>
            </div>
            ${dupMode === "auto" || autoBillsOn || autoAlertsOn || cashMode === "auto" ? `<button type="button" class="btn btn-ghost btn-sm" id="btn-sd-run-now" title="Run every automation that is on, right now">Run now</button>` : ""}
          </div>
          <div style="display:flex;flex-direction:column;gap:12px">
            <div style="padding:10px 12px;background:var(--surface-2);border:1px solid var(--border-subtle);border-radius:10px">
              <div style="display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:10px">
                <div style="min-width:240px;flex:1">
                  <strong>👯 Duplicate transactions</strong>
                  <div class="muted" style="font-size:11.5px;margin-top:2px">${esc((L && L.dupModes && L.dupModes[dupMode]) || "")}</div>
                </div>
                <div style="display:flex;gap:6px;flex-wrap:wrap;align-items:center">
                  <select id="sel-sd-dupmode" class="input" style="max-width:260px">
                    <option value="off" ${dupMode === "off" ? "selected" : ""}>Off — just show me</option>
                    <option value="review" ${dupMode === "review" ? "selected" : ""}>Sort them, I'll approve</option>
                    <option value="auto" ${dupMode === "auto" ? "selected" : ""}>Auto-merge the certain ones</option>
                  </select>
                  <button type="button" class="btn btn-ghost btn-sm" id="btn-sd-preview">Preview</button>
                </div>
              </div>
            </div>
            <div style="padding:10px 12px;background:var(--surface-2);border:1px solid var(--border-subtle);border-radius:10px">
              <div style="display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:10px">
                <div style="min-width:240px;flex:1">
                  <strong>💳 Cash advances</strong>
                  <div class="muted" style="font-size:11.5px;margin-top:2px">${esc((L && L.cashModes && L.cashModes[cashMode]) || "")}</div>
                </div>
                <select id="sel-sd-cashmode" class="input" style="max-width:260px">
                  <option value="off" ${cashMode === "off" ? "selected" : ""}>Off — don't look</option>
                  <option value="review" ${cashMode === "review" ? "selected" : ""}>List them, I'll approve</option>
                  <option value="auto" ${cashMode === "auto" ? "selected" : ""}>Mark the clear-cut card ones</option>
                </select>
              </div>
              ${cashMode !== "off" ? `<div style="display:flex;flex-wrap:wrap;gap:6px;align-items:center;margin-top:8px">
                <input id="inp-sd-cashkw" class="input" style="flex:1;min-width:220px" placeholder="Your bank's wording for advances, comma separated (optional)" value="${esc(cfg.cash_advance_keywords || "")}" />
                <button type="button" class="btn btn-ghost btn-sm" id="btn-sd-cashkw">Save wording</button>
              </div>` : ""}
            </div>
            <div style="padding:10px 12px;background:var(--surface-2);border:1px solid var(--border-subtle);border-radius:10px;display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:10px">
              <label class="checkbox-row" style="margin:0;min-width:240px;flex:1"><input type="checkbox" id="chk-sd-auto-bills" ${autoBillsOn ? "checked" : ""} /> <span><strong>🔄 Track recurring bills automatically</strong><br/><span class="muted" style="font-size:11.5px">Only charges that repeat on a steady schedule at the same amount (3+ times). They are added to Bills &amp; Subscriptions with a note, and you can undo it.</span></span></label>
              <button type="button" class="btn btn-ghost btn-sm" data-sd-preview-kind="bills">Preview</button>
            </div>
            <div style="padding:10px 12px;background:var(--surface-2);border:1px solid var(--border-subtle);border-radius:10px;display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:10px">
              <label class="checkbox-row" style="margin:0;min-width:240px;flex:1"><input type="checkbox" id="chk-sd-auto-alerts" ${autoAlertsOn ? "checked" : ""} /> <span><strong>🔔 Make reminders for serious alerts</strong><br/><span class="muted" style="font-size:11.5px">Big bank fees, a balance that won't cover upcoming bills, and other high-priority alerts become Reminders. Never repeated, and you can undo it.</span></span></label>
              <button type="button" class="btn btn-ghost btn-sm" data-sd-preview-kind="alerts">Preview</button>
            </div>
            <label class="checkbox-row" style="font-size:12.5px;margin:0"><input type="checkbox" id="chk-sd-autocat-sync" ${autoCatOn ? "checked" : ""} /> 🏷️ Auto-apply high-confidence categories on bank sync <span class="muted">(only blank / “Other” rows you haven't edited)</span></label>
            ${runs.length ? `<div style="margin-top:2px;border-top:1px solid var(--border-subtle);padding-top:8px">
                <div style="font-weight:700;font-size:12px;margin-bottom:4px">Automation history</div>
                ${runs.map((x) => `<div style="display:flex;justify-content:space-between;align-items:center;gap:8px;font-size:12.5px;padding:2px 0"><span>${esc(fmtRun(x))} • ${x.kind === "bills" ? `tracked ${x.count} bill${x.count === 1 ? "" : "s"}` : x.kind === "alerts" ? `created ${x.count} reminder${x.count === 1 ? "" : "s"}` : x.kind === "cash_advance" ? (x.trigger === "repair" ? `fixed ${x.count} cash advance${x.count === 1 ? "" : "s"} labelled as card payments` : `marked ${x.count} cash advance${x.count === 1 ? "" : "s"}`) : `merged ${x.count} duplicate${x.count === 1 ? "" : "s"}`}${x.undone ? ` <span class="badge badge-neutral">undone</span>` : ""}</span>${x.undone ? "" : `<button type="button" class="btn btn-ghost btn-sm" data-sd-undo-run="${esc(x.run_id)}">Undo this run</button>`}</div>`).join("")}
              </div>` : ""}
          </div>
        </div>`;

      container.innerHTML = `
        <div class="card" style="margin-bottom:14px">
          <div style="display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:10px">
            <div>
              <div class="card-title">🛰️ Smart Detectors &amp; Automations <span class="badge badge-green">v7.0 Release</span></div>
              <div class="muted" style="font-size:12px">Scanned <strong>${r.transactions_scanned}</strong> transactions at ${esc(String(r.scanned_at || "").replace("T", " "))}. Scanning is read-only. Nothing changes unless you approve it or turn on an automation, and every automatic change can be undone.</div>
            </div>
            <div style="display:flex;gap:8px;flex-wrap:wrap">
              ${r.dismissed_count ? `<button type="button" class="btn btn-ghost btn-sm" id="btn-sd-restore-dis">↺ Restore Dismissed (${r.dismissed_count})</button>` : ""}
              <button type="button" class="btn btn-ghost btn-sm" id="btn-sd-clean-merch">🧹 Clean Merchant Names</button>
              <button type="button" class="btn btn-primary btn-sm" id="btn-sd-rescan">↻ Scan Now</button>
            </div>
          </div>
          ${introTxt ? `<div class="muted" style="font-size:12.5px;margin-top:10px;max-width:75ch">${esc(introTxt)}</div>` : ""}
          <div style="display:flex;flex-wrap:wrap;gap:6px;margin-top:12px">
            <div class="subtabs">${tabs.map(([k, lbl]) => `<button type="button" class="subtab-btn ${activeTab === k ? "active" : ""}" data-sd-tab="${k}">${esc(lbl)}</button>`).join("")}</div>
          </div>
          ${tabWhat ? `<div style="font-size:12.5px;margin-top:10px;padding:8px 10px;border-radius:8px;background:var(--surface-2)"><strong>What this looks for:</strong> ${esc(tabWhat)}</div>` : ""}
        </div>
        ${automationsHtml}${recurringHtml}${dupHtml}${anomHtml}${cashHtml}${catHtml}${cfHtml}${lifeHtml}
      `;

      container.querySelectorAll("[data-sd-tab]").forEach((b) => {
        b.onclick = () => {
          activeTab = b.dataset.sdTab;
          draw();
        };
      });
      const rescan = container.querySelector("#btn-sd-rescan");
      if (rescan) rescan.onclick = load;

      const cleanMerch = container.querySelector("#btn-sd-clean-merch");
      if (cleanMerch) {
        cleanMerch.onclick = async () => {
          if (!confirm("Clean raw OFX/bank timestamp prefixes (e.g. '20261130000000[-7:MST]*-16.98*15**Withdrawal PAYPAL' → 'PayPal') from existing transactions?\n\nManual edits are skipped and raw descriptions stay intact.")) return;
          cleanMerch.disabled = true;
          try {
            const res = await api("/api/transactions/clean-merchants", { method: "POST", body: JSON.stringify({ clean_categories: true }) });
            toast(`Cleaned ${res.updated_merchants || 0} merchant name(s)${res.updated_categories ? ` & ${res.updated_categories} category label(s)` : ""}!`);
            load();
          } catch (err) {
            toast(err.message || "Clean failed.", true);
          } finally {
            cleanMerch.disabled = false;
          }
        };
      }

      container.querySelectorAll("[data-goto-view]").forEach((btn) => {
        btn.onclick = () => {
          if (onGotoView) onGotoView(btn.dataset.gotoView);
        };
      });

      const restDis = container.querySelector("#btn-sd-restore-dis");
      if (restDis) {
        restDis.onclick = async () => {
          await api("/api/detectors/clear-dismissals", { method: "POST", body: "{}" });
          toast("Dismissed detections restored.");
          load();
        };
      }

      const autoChk = container.querySelector("#chk-sd-autocat-sync");
      if (autoChk) {
        autoChk.onchange = async () => {
          const nv = autoChk.checked ? "true" : "false";
          await api("/api/settings", { method: "PUT", body: JSON.stringify({ exp_auto_categorize_on_sync: nv }) });
          if (state && state.meta && state.meta.settings) state.meta.settings.exp_auto_categorize_on_sync = nv;
          if (refreshSettings) refreshSettings();
          toast(nv === "true" ? "Auto-categorize on sync enabled (high-confidence only)." : "Auto-categorize on sync turned off.");
        };
      }

      container.querySelectorAll("[data-sd-dismiss-fp]").forEach((btn) => {
        btn.onclick = async () => {
          await api("/api/detectors/dismiss", {
            method: "POST",
            body: JSON.stringify({ kind: btn.dataset.sdDismissKind, fingerprint: btn.dataset.sdDismissFp }),
          });
          toast("Dismissed.");
          load();
        };
      });

      container.querySelectorAll("[data-sd-add-sub]").forEach((btn) => {
        btn.onclick = async () => {
          const item = (r.recurring_bills || [])[Number(btn.dataset.sdAddSub)];
          if (!item) return;
          const sugDate = String(item.next_due_date || new Date().toISOString().slice(0, 10)).slice(0, 10);
          const sugDay = Number(sugDate.slice(8, 10)) || "";
          const backdrop = document.getElementById("modal-backdrop");
          const titleEl = document.getElementById("modal-title");
          const bodyEl = document.getElementById("modal-body");
          if (backdrop && titleEl && bodyEl) {
            titleEl.textContent = `Set Due Date — ${item.name}`;
            bodyEl.innerHTML = `<form id="sd-due-confirm-form" class="form-grid">
              <div class="form-field full" style="background:rgba(56,189,248,0.08);border:1px solid rgba(56,189,248,0.3);border-radius:10px;padding:10px 12px;font-size:12.5px">
                Recognized recurring bill: <strong>${esc(item.name)}</strong> (${money(item.amount || 0)} • ${esc(item.frequency || "monthly")}).<br/>
                Set the real due date below — <strong>if you pay early, it will be marked Paid early and won't shift this due date.</strong>
              </div>
              <div class="form-field"><label>Next Due Date</label><input type="date" name="next_due_date" id="sd-due-date-inp" value="${esc(sugDate)}" required /></div>
              <div class="form-field"><label>Anchored Due Day (1–31)</label><input type="number" min="1" max="31" name="due_day" id="sd-due-day-inp" value="${esc(sugDay)}" placeholder="e.g. 25" /></div>
              <div class="modal-actions full">
                <button type="button" class="btn btn-ghost" id="sd-due-cancel">Cancel</button>
                <button type="submit" class="btn btn-primary">Confirm &amp; Track Bill</button>
              </div>
            </form>`;
            backdrop.classList.remove("hidden");
            const dInp = document.getElementById("sd-due-date-inp");
            const ddInp = document.getElementById("sd-due-day-inp");
            if (dInp && ddInp) {
              dInp.onchange = () => {
                if (dInp.value && dInp.value.length >= 10) ddInp.value = String(Number(dInp.value.slice(8, 10)) || "");
              };
            }
            document.getElementById("sd-due-cancel").onclick = () => backdrop.classList.add("hidden");
            document.getElementById("sd-due-confirm-form").onsubmit = async (ev) => {
              ev.preventDefault();
              const payload = {
                ...item,
                next_due_date: dInp ? dInp.value : sugDate,
                due_day: ddInp && ddInp.value ? Number(ddInp.value) : null,
                due_date_confirmed: true,
              };
              try {
                await api("/api/detectors/accept-subscription", { method: "POST", body: JSON.stringify(payload) });
                backdrop.classList.add("hidden");
                toast(`Added "${item.name}" — due day anchored${payload.due_day ? ` on the ${payload.due_day}` : ""}!`);
                load();
              } catch (err) {
                toast(err.message, true);
              }
            };
          } else {
            try {
              await api("/api/detectors/accept-subscription", { method: "POST", body: JSON.stringify({ ...item, due_date_confirmed: false }) });
              toast(`Added "${item.name}" — remember to confirm its due date in Subscriptions!`);
              load();
            } catch (err) {
              toast(err.message, true);
            }
          }
        };
      });

      container.querySelectorAll("[data-sd-merge-keep]").forEach((btn) => {
        btn.onclick = async () => {
          try {
            await api("/api/detectors/merge", { method: "POST", body: JSON.stringify({ kept_id: Number(btn.dataset.sdMergeKeep), removed_id: Number(btn.dataset.sdMergeRm) }) });
            toast("Merged into one. You can undo it under Recently merged.");
            load();
          } catch (err) {
            toast(err.message, true);
          }
        };
      });
      container.querySelectorAll("[data-sd-merge-all]").forEach((btn) => {
        btn.onclick = async () => {
          let pairs = [];
          try { pairs = JSON.parse(decodeURIComponent(btn.dataset.sdMergeAll || "[]")); } catch (_) { pairs = []; }
          btn.disabled = true;
          let done = 0;
          try {
            for (const [k, rm] of pairs) {
              await api("/api/detectors/merge", { method: "POST", body: JSON.stringify({ kept_id: Number(k), removed_id: Number(rm) }) });
              done += 1;
            }
            toast(`Merged ${done}. You can undo it under Recently merged.`);
          } catch (err) {
            toast(done ? `Merged ${done}, then stopped: ${err.message}` : err.message, true);
          }
          load();
        };
      });
      container.querySelectorAll("[data-sd-dismiss-cluster]").forEach((btn) => {
        btn.onclick = async () => {
          let ids = [];
          try { ids = JSON.parse(decodeURIComponent(btn.dataset.sdDismissCluster || "[]")); } catch (_) { ids = []; }
          try {
            await api("/api/detectors/dismiss-cluster", { method: "POST", body: JSON.stringify({ ids, note: "different" }) });
            toast("Got it, keeping all of them.");
            load();
          } catch (err) {
            toast(err.message, true);
          }
        };
      });

      // ---- Cash advances ----
      const caApply = async (body, okMsg) => {
        try {
          const res = await api("/api/detectors/cash-advances/apply", { method: "POST", body: JSON.stringify(body) });
          toast(res && res.count ? `${okMsg(res.count)} You can undo it under Automation history.` : "Nothing changed (those rows are protected or already marked).", !(res && res.count));
          load();
        } catch (err) { toast(err.message, true); }
      };
      container.querySelectorAll("[data-sd-ca-apply]").forEach((b) => { b.onclick = () => caApply({ fingerprints: [b.dataset.sdCaApply] }, () => "Marked as a cash advance."); });
      const caAll = container.querySelector("#btn-sd-ca-all");
      if (caAll) caAll.onclick = () => caApply({ min_confidence: "high" }, (n) => `Marked ${n} cash advance${n === 1 ? "" : "s"}.`);
      container.querySelectorAll("[data-sd-ca-no]").forEach((b) => {
        b.onclick = async () => {
          try {
            await api("/api/detectors/dismiss", { method: "POST", body: JSON.stringify({ kind: "cash_advance", fingerprint: b.dataset.sdCaNo, note: "not a cash advance" }) });
            toast("Got it, this one is not a cash advance.");
            load();
          } catch (err) { toast(err.message, true); }
        };
      });
      const cashSel = container.querySelector("#sel-sd-cashmode");
      if (cashSel) {
        cashSel.onchange = async () => {
          const nv = cashSel.value;
          await api("/api/settings", { method: "PUT", body: JSON.stringify({ exp_cash_advance_mode: nv }) });
          if (state && state.meta && state.meta.settings) state.meta.settings.exp_cash_advance_mode = nv;
          if (refreshSettings) refreshSettings();
          toast(nv === "auto" ? "Clear-cut card cash advances will be marked after each sync." : nv === "review" ? "Cash advances will be listed for you to approve." : "Cash advance detection is off.");
          load();
        };
      }
      const cashKw = container.querySelector("#btn-sd-cashkw");
      if (cashKw) {
        cashKw.onclick = async () => {
          const v = (container.querySelector("#inp-sd-cashkw") || {}).value || "";
          await api("/api/settings", { method: "PUT", body: JSON.stringify({ cash_advance_keywords: v.trim() }) });
          if (state && state.meta && state.meta.settings) state.meta.settings.cash_advance_keywords = v.trim();
          toast("Saved. Rescanning…");
          load();
        };
      }

      // ---- Automations card ----
      const showPreview = async (enableAfter) => {
        const backdrop = document.getElementById("modal-backdrop");
        const titleEl = document.getElementById("modal-title");
        const bodyEl = document.getElementById("modal-body");
        let pv;
        try { pv = await api("/api/detectors/automations/preview"); } catch (err) { toast(err.message, true); return false; }
        const c = pv.counts || {};
        if (!(backdrop && titleEl && bodyEl)) {
          return enableAfter ? confirm(`Turn on automatic merging?\n\nIt would merge ${c.would_merge || 0}, treat ${c.looks_separate || 0} group(s) as separate purchases and leave ${c.needs_review || 0} for you.`) : true;
        }
        titleEl.textContent = enableAfter ? "Turn on automatic duplicate merging?" : "What the duplicate automation would do";
        const list = (pv.would_merge || []).slice(0, 15).map((m) => `<tr><td>${esc(m.remove.date)}</td><td>${esc(m.merchant)}</td><td>${money(m.amount)}</td><td>${esc(L ? L.sourceLabel(m.remove.source) : m.remove.source)} copy removed, ${esc(L ? L.sourceLabel(m.keep.source) : m.keep.source)} row kept</td></tr>`).join("");
        bodyEl.innerHTML = `<div style="font-size:13px;line-height:1.5">
          <p><strong>${c.would_merge || 0}</strong> certain duplicate${c.would_merge === 1 ? "" : "s"} would be merged (the last ${pv.window_days} days only, at most ${pv.max_per_run} per run${c.over_cap ? `; ${c.over_cap} would wait for the next run` : ""}).<br/>
          <strong>${c.looks_separate || 0}</strong> group${c.looks_separate === 1 ? " looks" : "s look"} like real separate purchases and would be left alone.<br/>
          <strong>${c.needs_review || 0}</strong> ${c.needs_review === 1 ? "needs" : "need"} your eye because LifeLedger can't tell.</p>
          ${list ? `<table class="data-table" style="font-size:12px"><thead><tr><th>Date</th><th>Shop</th><th>Amount</th><th>What happens</th></tr></thead><tbody>${list}</tbody></table>` : `<div class="muted">Nothing to merge right now.</div>`}
          <p class="muted" style="font-size:12px">Nothing is deleted for good: each merge keeps a copy you can restore, and “Undo this run” brings a whole run back.</p>
        </div>
        <div class="modal-actions" style="margin-top:12px">
          <button type="button" class="btn btn-ghost" id="sd-pv-cancel">${enableAfter ? "Cancel" : "Close"}</button>
          ${enableAfter ? `<button type="button" class="btn btn-primary" id="sd-pv-ok">Turn on auto-merge</button>` : ""}
        </div>`;
        backdrop.classList.remove("hidden");
        return new Promise((resolve) => {
          document.getElementById("sd-pv-cancel").onclick = () => { backdrop.classList.add("hidden"); resolve(false); };
          const ok = document.getElementById("sd-pv-ok");
          if (ok) ok.onclick = () => { backdrop.classList.add("hidden"); resolve(true); };
        });
      };
      const modeSel = container.querySelector("#sel-sd-dupmode");
      if (modeSel) {
        modeSel.onchange = async () => {
          const nv = modeSel.value;
          if (nv === "auto" && !(await showPreview(true))) { modeSel.value = dupMode; return; }
          await api("/api/settings", { method: "PUT", body: JSON.stringify({ exp_dup_auto_mode: nv }) });
          if (state && state.meta && state.meta.settings) state.meta.settings.exp_dup_auto_mode = nv;
          if (refreshSettings) refreshSettings();
          toast(nv === "auto" ? "Automatic duplicate merging is on." : nv === "review" ? "Duplicates will be sorted for you to approve." : "Duplicate automation is off.");
          load();
        };
      }
      const kindPreview = async (kind, enable) => {
        const backdrop = document.getElementById("modal-backdrop");
        const titleEl = document.getElementById("modal-title");
        const bodyEl = document.getElementById("modal-body");
        let pv;
        try { pv = await api(`/api/detectors/automations/preview?kind=${kind}`); } catch (err) { toast(err.message, true); return false; }
        const isBills = kind === "bills";
        const items = isBills ? pv.would_track || [] : pv.would_remind || [];
        const over = (pv.counts && pv.counts.over_cap) || 0;
        const list = items.map((x) => isBills
          ? `<tr><td>${esc(x.name)}</td><td>${esc(x.frequency)}</td><td>${money(x.amount)}</td><td>${x.occurrences} charges, next ~${esc(x.next_due_date)}</td></tr>`
          : `<tr><td>${esc(x.title)}</td><td>${esc(x.due_date)}</td><td>${esc(x.detail)}</td></tr>`).join("");
        const head = isBills ? "<th>Bill</th><th>How often</th><th>Amount</th><th>Evidence</th>" : "<th>Reminder</th><th>Due</th><th>Why</th>";
        const msg = isBills
          ? `${items.length} recurring charge${items.length === 1 ? "" : "s"} would be added to Bills &amp; Subscriptions${over ? ` (${over} more would wait for the next sync)` : ""}.`
          : `${items.length} serious alert${items.length === 1 ? "" : "s"} would become Reminders${over ? ` (${over} more would wait for the next sync)` : ""}.`;
        if (!(backdrop && titleEl && bodyEl)) return enable ? confirm(msg.replace(/&amp;/g, "&")) : true;
        titleEl.textContent = enable ? (isBills ? "Track recurring bills automatically?" : "Make reminders for serious alerts?") : (isBills ? "Bills the automation would add" : "Reminders the automation would create");
        bodyEl.innerHTML = `<div style="font-size:13px;line-height:1.5"><p>${msg}</p>
          ${list ? `<table class="data-table" style="font-size:12px"><thead><tr>${head}</tr></thead><tbody>${list}</tbody></table>` : `<div class="muted">Nothing right now.</div>`}
          <p class="muted" style="font-size:12px">Each run is listed under Automation history with an <strong>Undo this run</strong> button.${isBills ? " Undo only removes bills you haven't edited and that have no payments logged." : " Undo only removes reminders you haven't completed or renamed."}</p></div>
          <div class="modal-actions" style="margin-top:12px"><button type="button" class="btn btn-ghost" id="sd-pv-cancel">${enable ? "Cancel" : "Close"}</button>${enable ? `<button type="button" class="btn btn-primary" id="sd-pv-ok">Turn on</button>` : ""}</div>`;
        backdrop.classList.remove("hidden");
        return new Promise((resolve) => {
          document.getElementById("sd-pv-cancel").onclick = () => { backdrop.classList.add("hidden"); resolve(false); };
          const ok = document.getElementById("sd-pv-ok");
          if (ok) ok.onclick = () => { backdrop.classList.add("hidden"); resolve(true); };
        });
      };
      container.querySelectorAll("[data-sd-preview-kind]").forEach((b) => { b.onclick = () => kindPreview(b.dataset.sdPreviewKind, false); });
      [["#chk-sd-auto-bills", "bills", "exp_auto_track_bills", "Recurring bills will be tracked automatically.", "Automatic bill tracking is off."],
       ["#chk-sd-auto-alerts", "alerts", "exp_auto_alert_reminders", "Serious alerts will become Reminders.", "Automatic alert reminders are off."]].forEach(([sel, kind, key, onMsg, offMsg]) => {
        const chk = container.querySelector(sel);
        if (!chk) return;
        chk.onchange = async () => {
          if (chk.checked && !(await kindPreview(kind, true))) { chk.checked = false; return; }
          const nv = chk.checked ? "true" : "false";
          await api("/api/settings", { method: "PUT", body: JSON.stringify({ [key]: nv }) });
          if (state && state.meta && state.meta.settings) state.meta.settings[key] = nv;
          if (refreshSettings) refreshSettings();
          toast(chk.checked ? onMsg : offMsg);
        };
      });
      const pvBtn = container.querySelector("#btn-sd-preview");
      if (pvBtn) pvBtn.onclick = () => showPreview(false);
      const runNow = container.querySelector("#btn-sd-run-now");
      if (runNow) {
        runNow.onclick = async () => {
          runNow.disabled = true;
          try {
            const res = await api("/api/detectors/automations/run", { method: "POST", body: "{}" });
            const bits = [res.merged ? `merged ${res.merged} duplicate${res.merged === 1 ? "" : "s"}` : "", res.bills_tracked ? `tracked ${res.bills_tracked} bill${res.bills_tracked === 1 ? "" : "s"}` : "", res.reminders_created ? `made ${res.reminders_created} reminder${res.reminders_created === 1 ? "" : "s"}` : ""].filter(Boolean);
            toast(bits.length ? `Done: ${bits.join(", ")}. You can undo each run below.` : "Nothing certain to do right now.");
          } catch (err) {
            toast(err.message, true);
          }
          load();
        };
      }
      container.querySelectorAll("[data-sd-undo-run]").forEach((btn) => {
        btn.onclick = async () => {
          try {
            const res = await api("/api/detectors/automations/undo-run", { method: "POST", body: JSON.stringify({ run_id: btn.dataset.sdUndoRun }) });
            toast(`Restored ${res.restored || 0} transaction${res.restored === 1 ? "" : "s"}. They won't be merged again.`);
          } catch (err) {
            toast(err.message, true);
          }
          load();
        };
      });

      container.querySelectorAll("[data-sd-undo]").forEach((btn) => {
        btn.onclick = async () => {
          try {
            await api("/api/detectors/merge/undo", { method: "POST", body: JSON.stringify({ log_id: Number(btn.dataset.sdUndo) }) });
            toast("Merge undone. Both transactions are back.");
            load();
          } catch (err) {
            toast(err.message, true);
          }
        };
      });

      container.querySelectorAll("[data-sd-apply-one]").forEach((btn) => {
        btn.onclick = async () => {
          const tid = Number(btn.dataset.sdApplyOne);
          const res = await api("/api/detectors/apply-categories", {
            method: "POST",
            body: JSON.stringify({ tx_ids: [tid], min_confidence: "medium" }),
          });
          toast(res.updated ? "Category applied!" : "Skipped (already categorized or overridden).");
          load();
        };
      });

      const applyHigh = container.querySelector("#btn-sd-apply-high");
      if (applyHigh) {
        applyHigh.onclick = async () => {
          const res = await api("/api/detectors/apply-categories", {
            method: "POST",
            body: JSON.stringify({ min_confidence: "high" }),
          });
          toast(`Categorized ${res.updated || 0} transaction(s)!`);
          load();
        };
      }

      container.querySelectorAll("[data-sd-remind-title]").forEach((btn) => {
        btn.onclick = async () => {
          const res = await api("/api/detectors/create-reminder", {
            method: "POST",
            body: JSON.stringify({
              title: btn.dataset.sdRemindTitle,
              due_date: btn.dataset.sdRemindDue || "",
              notes: btn.dataset.sdRemindNotes || "",
            }),
          });
          toast(res.duplicate ? "Reminder already exists!" : "Reminder created!");
        };
      });
    }

    load();
  }

  window.SmartDetectorsView = { render: renderView };
})();
