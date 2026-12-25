/* =====================================================================
 * LifeLedger Supplements Tracker (Desktop Module)
 * Completely separate from Medications. Powered by the offline
 * LifeLedgerSupplementCatalog database (64+ supplements including
 * Sodium Bicarbonate / Bicarb, Beetroot, Electrolytes, Creatine, etc.).
 * ===================================================================== */
window.LifeLedgerSupplements = (function () {
  "use strict";

  const TIMING_LABELS = {
    morning: "🌅 Morning",
    pre_run: "🏃 Pre-Run",
    post_run: "🧊 Post-Run",
    midday: "☀️ Midday",
    evening: "🌆 Evening",
    bedtime: "🌙 Bedtime",
    as_needed: "⚡ As Needed",
  };

  const esc = (s) =>
    String(s == null ? "" : s)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");

  function renderView(data, state) {
    const d = data || { supplements: [], logs: [], today_logs: [], summary: {} };
    const sum = d.summary || {};
    const allSupps = d.supplements || [];
    const logs = d.logs || [];
    const subtab = (state && state.suppSubtab) || "stack";
    const timingFilter = (state && state.suppTimingFilter) || "all";
    const dbQuery = (state && state.suppDbQuery) || "";
    const dbCat = (state && state.suppDbCat) || "All";
    const catObj = window.LifeLedgerSupplementCatalog;
    const dbCount = catObj ? catObj.count : 0;

    const shownSupps = timingFilter === "all"
      ? allSupps
      : allSupps.filter((s) => (s.timing_slot || "morning") === timingFilter);

    const header = `
      <div class="card mb-16" style="border-left:4px solid #10b981">
        <div class="card-header" style="flex-wrap:wrap;gap:10px;margin-bottom:10px">
          <div>
            <div class="card-title">🧪 Supplements Tracker <span class="badge badge-green">Separate from Meds</span></div>
            <div class="card-subtitle">Track running &amp; performance supplements (Bicarb, Beetroot, Electrolytes, Creatine), vitamins &amp; daily stacks with timing, servings &amp; GI notes.</div>
          </div>
          <div style="display:flex;gap:8px;flex-wrap:wrap">
            <button type="button" class="btn btn-ghost btn-sm" data-supp-subtab="database">📚 Browse Database (${dbCount})</button>
            <button type="button" class="btn btn-primary btn-sm" id="btn-supp-add">+ Add Supplement</button>
          </div>
        </div>
        <div class="grid g-4 mb-12">
          <div class="kpi-card">
            <div class="kpi-label">Active Stack</div>
            <div class="kpi-value num">${esc(sum.active_count || 0)}</div>
            <div class="kpi-meta">${allSupps.length} total saved</div>
          </div>
          <div class="kpi-card">
            <div class="kpi-label">Daily Taken Today</div>
            <div class="kpi-value num" style="color:var(--green)">${esc(sum.daily_taken || 0)}/${esc(sum.daily_due || 0)}</div>
            <div class="kpi-meta">${esc(sum.taken_today_total || 0)} total log(s) today</div>
          </div>
          <div class="kpi-card">
            <div class="kpi-label">Streak</div>
            <div class="kpi-value num">${esc(sum.streak_days || 0)}d</div>
            <div class="kpi-meta">Consecutive days logged</div>
          </div>
          <div class="kpi-card">
            <div class="kpi-label">Low Stock</div>
            <div class="kpi-value num" style="color:${(sum.low_stock_count || 0) > 0 ? "var(--amber)" : "var(--text-primary)"}">${esc(sum.low_stock_count || 0)}</div>
            <div class="kpi-meta">${(sum.low_stock || []).length ? esc(sum.low_stock.slice(0, 2).join(", ")) : "All stocked (≤5 left alerts)"}</div>
          </div>
        </div>
        <div class="subtab-bar" style="margin:0;flex-wrap:wrap">
          <button type="button" class="subtab-btn ${subtab === "stack" ? "active" : ""}" data-supp-subtab="stack">✅ Today &amp; Stack (${allSupps.length})</button>
          <button type="button" class="subtab-btn ${subtab === "database" ? "active" : ""}" data-supp-subtab="database">📚 Database (${dbCount})</button>
          <button type="button" class="subtab-btn ${subtab === "history" ? "active" : ""}" data-supp-subtab="history">📜 Log History (${logs.length})</button>
        </div>
      </div>`;

    let body = "";
    if (subtab === "database") {
      const cats = ["All", ...((catObj && catObj.CATEGORIES) || [])];
      const results = catObj ? catObj.search(dbQuery, dbCat, 100) : [];
      body = `
        <div class="card">
          <div class="card-header" style="flex-wrap:wrap;gap:8px">
            <div>
              <div class="card-title">📚 Offline Supplement Database (${results.length} / ${dbCount})</div>
              <div class="card-subtitle">100% offline &amp; private. Reference doses &amp; timing only — NOT medical advice. Always test race supplements like Bicarb in training first.</div>
            </div>
            <input type="search" id="supp-db-search" value="${esc(dbQuery)}" placeholder="Search bicarb, beetroot, creatine, sleep…" style="min-width:260px" />
          </div>
          <div class="subtab-bar" style="margin-bottom:12px;flex-wrap:wrap">
            ${cats.map((c) => `<button type="button" class="subtab-btn ${dbCat === c ? "active" : ""}" data-supp-db-cat="${esc(c)}">${esc(c)}</button>`).join("")}
          </div>
          ${results.length
            ? `<div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:10px">
                ${results.map((it) => `
                  <div class="kpi-card" style="display:flex;flex-direction:column;gap:6px;padding:12px">
                    <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:8px">
                      <div>
                        <strong style="font-size:13.5px">${esc(it.name)}</strong>
                        <div class="muted" style="font-size:11px">${esc(it.aliases)}</div>
                      </div>
                      <span class="badge badge-neutral" style="font-size:9.5px;white-space:nowrap">${esc(it.category)}</span>
                    </div>
                    <div style="font-size:12px"><strong>Typical:</strong> ${esc(it.commonDoses)} • <span class="muted">${esc(it.form)}</span></div>
                    <div style="font-size:11.5px"><strong>Timing:</strong> ${esc(it.timing)}</div>
                    <div style="font-size:11.5px;color:var(--text-secondary)">${esc(it.useFor)}</div>
                    ${it.caution ? `<div style="font-size:10.5px;color:var(--amber)">⚠ ${esc(it.caution)}</div>` : ""}
                    <button type="button" class="btn btn-primary btn-sm" style="align-self:flex-start;margin-top:2px" data-supp-add-cat="${esc(it.id)}">+ Add to My Stack</button>
                  </div>`).join("")}
              </div>`
            : `<div class="empty-state">No supplements matched “${esc(dbQuery)}”. You can still add a custom supplement anytime!</div>`}
        </div>`;
    } else if (subtab === "history") {
      body = `
        <div class="card">
          <div class="card-header"><div class="card-title">📜 Supplement Log History (${logs.length})</div></div>
          ${logs.length
            ? `<div class="table-wrap"><table>
                <thead><tr><th>When</th><th>Supplement</th><th>Dose</th><th>Context</th><th>GI / Side Effects</th><th>Notes</th><th class="right">Undo</th></tr></thead>
                <tbody>
                  ${logs.map((l) => `<tr>
                    <td class="num" style="white-space:nowrap">${esc(l.date)}<div class="muted" style="font-size:10.5px">${esc(l.time || "")}</div></td>
                    <td><strong>${esc(l.supplement_name || "Deleted")}</strong>${l.supplement_category ? `<div class="muted" style="font-size:10.5px">${esc(l.supplement_category)}</div>` : ""}</td>
                    <td class="num">${esc(l.dose_taken || l.default_dosage || "—")}</td>
                    <td>${l.context ? `<span class="badge badge-neutral" style="font-size:10px">${esc(l.context)}</span>` : `<span class="muted">${esc(TIMING_LABELS[l.timing_slot] || l.timing_slot || "—")}</span>`}</td>
                    <td style="font-size:11.5px;color:${l.side_effects ? "var(--amber)" : "var(--text-muted)"}">${esc(l.side_effects || "None")}</td>
                    <td class="muted" style="font-size:11.5px">${esc(l.notes || "—")}</td>
                    <td class="right"><button type="button" class="link-btn danger" data-supp-log-del="${l.id}">Undo</button></td>
                  </tr>`).join("")}
                </tbody>
              </table></div>`
            : `<div class="empty-state">No supplement logs yet. Click <strong>✓ Take</strong> on any supplement in your stack!</div>`}
        </div>`;
    } else {
      body = `
        <div class="card">
          <div class="card-header" style="flex-wrap:wrap;gap:8px">
            <div class="card-title">✅ My Supplement Stack (${shownSupps.length})</div>
            <div class="subtab-bar" style="margin:0;flex-wrap:wrap">
              <button type="button" class="subtab-btn ${timingFilter === "all" ? "active" : ""}" data-supp-tf="all">All</button>
              ${Object.entries(TIMING_LABELS).map(([k, lbl]) => `<button type="button" class="subtab-btn ${timingFilter === k ? "active" : ""}" data-supp-tf="${k}">${esc(lbl)}</button>`).join("")}
            </div>
          </div>
          ${shownSupps.length
            ? `<div style="display:flex;flex-direction:column;gap:8px">
                ${shownSupps.map((s) => {
                  const low = s.servings_remaining != null && Number(s.servings_remaining) <= 5;
                  const inactive = Number(s.is_active ?? 1) !== 1;
                  return `<div class="kpi-card" style="display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap;opacity:${inactive ? 0.55 : 1};border-left:3px solid ${s.taken_today ? "var(--green)" : "var(--border-subtle)"}">
                    <div style="flex:1;min-width:220px">
                      <div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap">
                        <strong style="font-size:14px">${esc(s.name)}</strong>
                        ${s.dosage ? `<span class="badge badge-neutral">${esc(s.dosage)}${s.unit ? " " + esc(s.unit) : ""}</span>` : ""}
                        <span class="badge badge-blue" style="font-size:9.5px">${esc(TIMING_LABELS[s.timing_slot] || s.timing_slot || "morning")}</span>
                        ${s.taken_today ? `<span class="badge badge-green" style="font-size:9.5px">Taken Today${s.today_count > 1 ? ` ×${s.today_count}` : ""} ✓</span>` : ""}
                        ${low ? `<span class="badge badge-amber" style="font-size:9.5px">⚠ ${esc(s.servings_remaining)} left</span>` : ""}
                        ${inactive ? `<span class="badge badge-neutral" style="font-size:9.5px">Paused</span>` : ""}
                      </div>
                      <div class="muted" style="font-size:11.5px;margin-top:3px">
                        ${esc(s.category || "Supplement")}${s.brand ? ` • ${esc(s.brand)}` : ""}${s.frequency ? ` • ${esc(String(s.frequency).replace(/_/g, " "))}` : ""}${s.servings_remaining != null ? ` • ${esc(s.servings_remaining)}${s.servings_total ? "/" + esc(s.servings_total) : ""} servings left` : ""}
                      </div>
                      ${s.protocol_notes ? `<div style="font-size:11.5px;margin-top:2px;color:var(--text-secondary)">📋 ${esc(s.protocol_notes)}</div>` : ""}
                    </div>
                    <div style="display:flex;gap:6px;flex-wrap:wrap">
                      <button type="button" class="btn btn-primary btn-sm" data-supp-take="${s.id}">✓ Take</button>
                      <button type="button" class="btn btn-ghost btn-sm" data-supp-log-detail="${s.id}">+ Log w/ Notes</button>
                      <button type="button" class="btn btn-ghost btn-sm" data-supp-edit="${s.id}">Edit</button>
                      <button type="button" class="link-btn danger" data-supp-del="${s.id}">Del</button>
                    </div>
                  </div>`;
                }).join("")}
              </div>`
            : `<div class="empty-state">Your supplement stack is empty! Click <strong>📚 Browse Database (${dbCount})</strong> to add <strong>Sodium Bicarbonate (Bicarb)</strong>, <strong>Beetroot</strong>, <strong>Electrolytes</strong>, <strong>Creatine</strong>, and more — or click <strong>+ Add Supplement</strong>.</div>`}
        </div>`;
    }

    return `${header}${body}`;
  }

  function wireEvents(ctx) {
    const { data, state, api, toast, openModal, closeModal, renderCurrentView } = ctx;
    const allSupps = (data && data.supplements) || [];

    const openSuppModal = (existing = null, fromCatalog = null) => {
      const s = existing || {};
      const c = fromCatalog || {};
      const initName = s.name || c.name || "";
      const initCat = s.category || c.category || "Running & Endurance";
      const initForm = s.form || c.form || "Powder";
      const initDose = s.dosage || (c.commonDoses ? String(c.commonDoses).split(",")[0].trim() : "");
      const initProtocol = s.protocol_notes || (c.timing ? `${c.timing}${c.caution ? " — " + c.caution : ""}` : "");
      const initPurpose = s.purpose || c.useFor || "";
      const cats = (window.LifeLedgerSupplementCatalog && window.LifeLedgerSupplementCatalog.CATEGORIES) || [
        "Running & Endurance", "Hydration & Electrolytes", "Strength & Recovery", "Vitamins & Minerals", "Heart, Joint & Gut", "Sleep, Focus & Stress", "Other",
      ];
      openModal(existing ? "Edit Supplement" : (fromCatalog ? `Add ${c.name}` : "Add Supplement"), `
        <form id="supp-form" class="form-grid">
          <div class="form-field full"><label>Supplement Name</label><input name="name" required value="${esc(initName)}" placeholder="e.g. Sodium Bicarbonate (Bicarb), Creatine…" /></div>
          <div class="form-field"><label>Brand (optional)</label><input name="brand" value="${esc(s.brand || "")}" placeholder="Maurten, LMNT, Thorne…" /></div>
          <div class="form-field"><label>Category</label>
            <select name="category">
              ${cats.map((k) => `<option value="${esc(k)}" ${initCat === k ? "selected" : ""}>${esc(k)}</option>`).join("")}
              <option value="Other" ${initCat === "Other" ? "selected" : ""}>Other</option>
            </select>
          </div>
          <div class="form-field"><label>Dose</label><input name="dosage" value="${esc(initDose)}" placeholder="e.g. 15 g, 5 g, 500 mg" /></div>
          <div class="form-field"><label>Form</label><input name="form" value="${esc(initForm)}" placeholder="Powder, Hydrogel, Capsule…" /></div>
          <div class="form-field"><label>Timing</label>
            <select name="timing_slot">
              ${Object.entries(TIMING_LABELS).map(([k, l]) => `<option value="${k}" ${(s.timing_slot || (initCat === "Running & Endurance" ? "pre_run" : "morning")) === k ? "selected" : ""}>${esc(l)}</option>`).join("")}
            </select>
          </div>
          <div class="form-field"><label>Schedule</label>
            <select name="frequency">
              ${[["daily", "Daily"], ["run_days", "Run Days"], ["workout_days", "Workout Days"], ["as_needed", "As Needed / Race Day"]].map(([k, l]) => `<option value="${k}" ${(s.frequency || (initCat === "Running & Endurance" ? "run_days" : "daily")) === k ? "selected" : ""}>${l}</option>`).join("")}
            </select>
          </div>
          <div class="form-field"><label>Servings Left (optional)</label><input type="number" step="0.5" min="0" name="servings_remaining" value="${s.servings_remaining ?? ""}" placeholder="30" /></div>
          <div class="form-field"><label>Total Servings</label><input type="number" step="0.5" min="0" name="servings_total" value="${s.servings_total ?? ""}" placeholder="30" /></div>
          <div class="form-field full"><label>Purpose / Goal</label><input name="purpose" value="${esc(initPurpose)}" placeholder="Buffering acid for 5K/10K, recovery, sleep…" /></div>
          <div class="form-field full"><label>Protocol / Timing Notes</label><textarea name="protocol_notes" rows="2" placeholder="e.g. 60–90 min pre-run with carbs & water">${esc(initProtocol)}</textarea></div>
          <div class="form-field full"><label class="checkbox-row"><input type="checkbox" name="is_active" ${Number(s.is_active ?? 1) === 1 ? "checked" : ""} /> Active in my stack</label></div>
          <div class="form-field full" style="display:flex;justify-content:flex-end;gap:8px">
            <button type="button" class="btn btn-ghost btn-sm" id="supp-cancel">Cancel</button>
            <button type="submit" class="btn btn-primary btn-sm">${existing ? "Save Changes" : "Add Supplement"}</button>
          </div>
        </form>
      `, false);
      document.getElementById("supp-cancel").onclick = closeModal;
      document.getElementById("supp-form").onsubmit = async (ev) => {
        ev.preventDefault();
        const f = ev.target;
        const payload = {
          name: f.name.value.trim(),
          brand: f.brand.value.trim(),
          category: f.category.value,
          dosage: f.dosage.value.trim(),
          form: f.form.value.trim(),
          timing_slot: f.timing_slot.value,
          frequency: f.frequency.value,
          servings_remaining: f.servings_remaining.value,
          servings_total: f.servings_total.value,
          purpose: f.purpose.value.trim(),
          protocol_notes: f.protocol_notes.value.trim(),
          is_active: f.is_active.checked,
        };
        if (existing) {
          await api(`/api/supplements/${existing.id}`, { method: "PUT", body: JSON.stringify(payload) });
          toast("Supplement updated!");
        } else {
          await api("/api/supplements", { method: "POST", body: JSON.stringify(payload) });
          state.suppSubtab = "stack";
          toast(`🧪 Added ${payload.name}!`);
        }
        closeModal();
        renderCurrentView();
      };
    };

    const openLogModal = (supp) => {
      openModal(`Log ${supp.name}`, `
        <form id="supp-log-form" class="form-grid">
          <div class="form-field"><label>Date</label><input type="date" name="date" value="${new Date().toISOString().slice(0, 10)}" required /></div>
          <div class="form-field"><label>Time</label><input type="time" name="time" value="${new Date().toTimeString().slice(0, 5)}" /></div>
          <div class="form-field"><label>Dose Taken</label><input name="dose_taken" value="${esc(supp.dosage || "")}" placeholder="e.g. 15 g" /></div>
          <div class="form-field"><label>Context</label>
            <select name="context">
              <option value="Pre-Run">🏃 Pre-Run</option>
              <option value="Race Day">🏁 Race Day</option>
              <option value="Post-Workout">🧊 Post-Workout</option>
              <option value="With Meal">🍽 With Meal</option>
              <option value="Before Bed">🌙 Before Bed</option>
              <option value="Daily Stack">✅ Daily Stack</option>
            </select>
          </div>
          <div class="form-field full"><label>GI Tolerance / Side Effects (optional)</label><input name="side_effects" placeholder="e.g. None! Or mild stomach bloat, tingles…" /></div>
          <div class="form-field full"><label>Notes</label><textarea name="notes" rows="2" placeholder="How did it feel during your run/workout?"></textarea></div>
          <div class="form-field full" style="display:flex;justify-content:flex-end;gap:8px">
            <button type="button" class="btn btn-ghost btn-sm" id="sl-cancel">Cancel</button>
            <button type="submit" class="btn btn-primary btn-sm">✓ Save Log</button>
          </div>
        </form>
      `, false);
      document.getElementById("sl-cancel").onclick = closeModal;
      document.getElementById("supp-log-form").onsubmit = async (ev) => {
        ev.preventDefault();
        const f = ev.target;
        await api("/api/supplements/log", {
          method: "POST",
          body: JSON.stringify({
            supplement_id: supp.id,
            date: f.date.value,
            time: f.time.value,
            dose_taken: f.dose_taken.value.trim(),
            context: f.context.value,
            side_effects: f.side_effects.value.trim(),
            notes: f.notes.value.trim(),
          }),
        });
        closeModal();
        toast(`✓ Logged ${supp.name}!`);
        renderCurrentView();
      };
    };

    const addBtn = document.getElementById("btn-supp-add");
    if (addBtn) addBtn.onclick = () => openSuppModal();

    document.querySelectorAll("[data-supp-subtab]").forEach((b) => {
      b.onclick = () => { state.suppSubtab = b.dataset.suppSubtab; renderCurrentView(); };
    });
    document.querySelectorAll("[data-supp-tf]").forEach((b) => {
      b.onclick = () => { state.suppTimingFilter = b.dataset.suppTf; renderCurrentView(); };
    });
    document.querySelectorAll("[data-supp-db-cat]").forEach((b) => {
      b.onclick = () => { state.suppDbCat = b.dataset.suppDbCat; renderCurrentView(); };
    });
    const dbSearch = document.getElementById("supp-db-search");
    if (dbSearch) {
      dbSearch.oninput = () => {
        state.suppDbQuery = dbSearch.value;
        const pos = dbSearch.selectionStart;
        renderCurrentView();
        setTimeout(() => {
          const el = document.getElementById("supp-db-search");
          if (el) { el.focus(); try { el.setSelectionRange(pos, pos); } catch {} }
        }, 20);
      };
    }
    document.querySelectorAll("[data-supp-add-cat]").forEach((b) => {
      b.onclick = () => {
        const it = window.LifeLedgerSupplementCatalog && window.LifeLedgerSupplementCatalog.getById(b.dataset.suppAddCat);
        if (it) openSuppModal(null, it);
      };
    });
    document.querySelectorAll("[data-supp-take]").forEach((b) => {
      b.onclick = async () => {
        const s = allSupps.find((x) => Number(x.id) === Number(b.dataset.suppTake));
        if (!s) return;
        await api("/api/supplements/log", { method: "POST", body: JSON.stringify({ supplement_id: s.id, dose_taken: s.dosage || "" }) });
        toast(`✓ Took ${s.name}!`);
        renderCurrentView();
      };
    });
    document.querySelectorAll("[data-supp-log-detail]").forEach((b) => {
      b.onclick = () => {
        const s = allSupps.find((x) => Number(x.id) === Number(b.dataset.suppLogDetail));
        if (s) openLogModal(s);
      };
    });
    document.querySelectorAll("[data-supp-edit]").forEach((b) => {
      b.onclick = () => {
        const s = allSupps.find((x) => Number(x.id) === Number(b.dataset.suppEdit));
        if (s) openSuppModal(s);
      };
    });
    document.querySelectorAll("[data-supp-del]").forEach((b) => {
      b.onclick = async () => {
        await api(`/api/supplements/${b.dataset.suppDel}`, { method: "DELETE" });
        toast("Supplement removed.");
        renderCurrentView();
      };
    });
    document.querySelectorAll("[data-supp-log-del]").forEach((b) => {
      b.onclick = async () => {
        await api(`/api/supplements/log/${b.dataset.suppLogDel}`, { method: "DELETE" });
        toast("↩ Log undone (serving restored).");
        renderCurrentView();
      };
    });
  }

  return { renderView, wireEvents };
})();
