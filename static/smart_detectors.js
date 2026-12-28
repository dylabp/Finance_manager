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

      const dupHtml = show("duplicates")
        ? `<div class="card" style="margin-bottom:14px">
            <div class="card-header">
              <div>
                <div class="card-title">👯 Possible Duplicate Transactions <span class="badge badge-neutral">${(r.duplicates || []).length}</span></div>
                <div class="muted" style="font-size:11.5px">Same account, amount and shop on the same or next day (up to 2 days apart when they came from different places). A charge that was pending and then posted is not counted. LifeLedger <strong>never</strong> merges on its own, and every merge can be undone.</div>
              </div>
            </div>
            ${
              (r.duplicates || []).length
                ? `<div style="display:flex;flex-direction:column;gap:8px">
                  ${r.duplicates
                    .map(
                      (d) => {
                        const v = window.LL_DETECT ? window.LL_DETECT.dupVerdict(d.tx_a, d.tx_b, d.days_apart) : null;
                        const row = (lbl, t) => `<tr><td><strong>${lbl}</strong></td><td>${esc(t.date)}</td><td>${esc(t.merchant || t.description)}</td><td>${esc(window.LL_DETECT ? window.LL_DETECT.sourceLabel(t.source) : t.source)}</td></tr>`;
                        return `<div style="padding:12px;background:var(--surface-2);border:1px solid var(--border-subtle);border-radius:10px">
                          <div style="display:flex;justify-content:space-between;gap:8px;flex-wrap:wrap;align-items:center"><div style="font-weight:800;font-size:14px">${money(d.amount)}</div>${v ? `<span class="badge ${v.tone === "likely" ? "badge-amber" : "badge-neutral"}">${esc(v.title)}</span>` : ""}</div>
                          ${v ? `<div style="font-size:12.5px;margin:6px 0">${esc(v.text)}</div>` : ""}
                          <table class="data-table" style="font-size:12px;margin:6px 0"><thead><tr><th></th><th>Date</th><th>Shop</th><th>Came from</th></tr></thead><tbody>${row("First", d.tx_a)}${row("Second", d.tx_b)}</tbody></table>
                          <div style="display:flex;gap:6px;flex-wrap:wrap">
                            <button type="button" class="btn btn-ghost btn-sm" style="color:var(--red)" data-sd-merge-keep="${d.tx_a.id}" data-sd-merge-rm="${d.tx_b.id}" title="Keeps the first, fills in any category or notes it was missing from the second, and removes the second. You can undo it.">Merge into one</button>
                            <button type="button" class="btn btn-ghost btn-sm" data-sd-dismiss-kind="duplicate" data-sd-dismiss-fp="${esc(d.fingerprint)}">They're different, keep both</button>
                          </div>
                        </div>`;
                      }
                    )
                    .join("")}
                </div>`
                : `<div class="muted" style="font-size:12.5px;padding:6px 0">No suspected duplicate transactions found.</div>`
            }
            ${(r._merges || []).length ? `<div style="margin-top:12px;border-top:1px solid var(--border-subtle);padding-top:10px">
              <div style="font-weight:700;font-size:12.5px;margin-bottom:6px">Recently merged</div>
              ${r._merges.map((m) => `<div style="display:flex;justify-content:space-between;align-items:center;gap:8px;font-size:12.5px;padding:3px 0"><span>${esc(m.date || "")} • ${esc(m.merchant || "Transaction")} • ${m.amount != null ? "$" + Number(m.amount).toFixed(2) : ""}</span><button type="button" class="btn btn-ghost btn-sm" data-sd-undo="${m.id}">Undo</button></div>`).join("")}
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

      const catHtml = show("categories")
        ? `<div class="card" style="margin-bottom:14px">
            <div class="card-header" style="display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:10px">
              <div>
                <div class="card-title">🏷️ Auto-Categorize Uncategorized Transactions <span class="badge badge-neutral">${(r.category_suggestions || []).length}</span></div>
                <div class="muted" style="font-size:11.5px">Uses your own category rules &amp; past merchant history. Only touches blank / <em>Other</em> / <em>Uncategorized</em> rows without manual override.</div>
              </div>
              <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center">
                <label class="checkbox-row" style="font-size:12px;margin:0"><input type="checkbox" id="chk-sd-autocat-sync" ${autoCatOn ? "checked" : ""} /> Auto-apply high-confidence on bank sync</label>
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

      container.innerHTML = `
        <div class="card" style="margin-bottom:14px">
          <div style="display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:10px">
            <div>
              <div class="card-title">🛰️ Smart Detectors &amp; Automations <span class="badge badge-green">v7.0 Release</span></div>
              <div class="muted" style="font-size:12px">Scanned <strong>${r.transactions_scanned}</strong> transactions at ${esc(String(r.scanned_at || "").replace("T", " "))}. All scanning is read-only — nothing changes unless you approve it or opt in to safe post-sync auto-categorize.</div>
            </div>
            <div style="display:flex;gap:8px;flex-wrap:wrap">
              ${r.dismissed_count ? `<button type="button" class="btn btn-ghost btn-sm" id="btn-sd-restore-dis">↺ Restore Dismissed (${r.dismissed_count})</button>` : ""}
              <button type="button" class="btn btn-ghost btn-sm" id="btn-sd-clean-merch">🧹 Clean Merchant Names</button>
              <button type="button" class="btn btn-primary btn-sm" id="btn-sd-rescan">↻ Scan Now</button>
            </div>
          </div>
          ${introTxt ? `<div class="muted" style="font-size:12.5px;margin-top:10px;max-width:75ch">${esc(introTxt)}</div>` : ""}
          <div style="display:flex;flex-wrap:wrap;gap:6px;margin-top:12px">
            ${tabs.map(([k, lbl]) => `<button type="button" class="btn ${activeTab === k ? "btn-primary" : "btn-ghost"} btn-sm" data-sd-tab="${k}">${esc(lbl)}</button>`).join("")}
          </div>
          ${tabWhat ? `<div style="font-size:12.5px;margin-top:10px;padding:8px 10px;border-radius:8px;background:var(--surface-2)"><strong>What this looks for:</strong> ${esc(tabWhat)}</div>` : ""}
        </div>
        ${recurringHtml}${dupHtml}${anomHtml}${catHtml}${cfHtml}${lifeHtml}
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
