/* =====================================================================
 * LifeLedger Desktop — Cycle & Period Tracker (cycle_tracker.js)
 *
 * Strictly opt-in (`feature_cycle_tracker_enabled == 'true'`, OFF by default).
 * 100% local-first SQLite + E2EE sync compatible. Ties directly into
 * Reminders, Calendar, Daily Check-In, and Medications / IUD tracking.
 * ===================================================================== */
window.CycleTrackerView = (function () {
  "use strict";

  const SYMPTOMS = [
    "Cramps", "Bloating", "Headache", "Fatigue", "Back pain", "Breast tenderness",
    "Acne", "Nausea", "Mood swings", "Cravings", "Insomnia", "Hot flashes",
    "Spotting", "Dizziness", "Pelvic pressure", "Clear skin",
  ];
  const MOODS = [
    ["happy", "😊 Happy"], ["calm", "😌 Calm"], ["energetic", "⚡ Energetic"],
    ["neutral", "😐 Neutral"], ["irritable", "😤 Irritable"], ["anxious", "😰 Anxious"],
    ["sad", "😢 Sad"], ["stressed", "😩 Stressed"], ["overwhelmed", "😵 Overwhelmed"],
  ];
  const PHASE_META = {
    menstrual: { label: "Menstrual Phase", color: "#ef4444", emoji: "🩸" },
    follicular: { label: "Follicular Phase", color: "#3b82f6", emoji: "🌱" },
    fertile: { label: "Fertile / Ovulation Window", color: "#10b981", emoji: "✨" },
    luteal: { label: "Luteal Phase", color: "#8b5cf6", emoji: "🌙" },
    unknown: { label: "Log your first period day to start predictions", color: "#6b7280", emoji: "🌸" },
  };
  const METHODS = [
    ["iud_hormonal", "Hormonal IUD"], ["iud_copper", "Copper IUD"], ["implant", "Arm Implant"],
    ["pill", "Birth Control Pill"], ["ring", "Vaginal Ring"], ["patch", "Patch"],
    ["injection", "Injection / Shot"], ["condom", "Condom"], ["other", "Other"],
  ];

  function esc(s) {
    return String(s === null || s === undefined ? "" : s)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;").replace(/'/g, "&#39;");
  }

  function ensureLocal(state) {
    if (!state.cycleUi) {
      const now = new Date();
      state.cycleUi = {
        selectedDate: `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}-${String(now.getDate()).padStart(2, "0")}`,
        calYear: now.getFullYear(),
        calMonth: now.getMonth(),
        showContraForm: false,
        editingContra: null,
      };
    }
    return state.cycleUi;
  }

  function _daysInMonth(y, m) {
    return new Date(y, m + 1, 0).getDate();
  }

  function render(data, state, medsList = []) {
    const ui = ensureLocal(state);
    const d = data || {};
    const pm = PHASE_META[d.phase || "unknown"] || PHASE_META.unknown;
    const logs = Array.isArray(d.logs) ? d.logs : [];
    const byDate = {};
    for (const lg of logs) byDate[String(lg.date || "").slice(0, 10)] = lg;
    const selDate = ui.selectedDate || d.today;
    const sel = byDate[selDate] || { date: selDate, period_flow: "none", symptoms: [], mood: "", pain_level: 0, energy_level: "", sleep_hours: "", bbt: "", cervical_mucus: "none", lh_test: "none", pregnancy_test: "none", intimacy_logged: 0, intimacy_count: 1, intimacy_protection: "none", intimacy_notes: "", notes: "" };
    const selSyms = new Set(sel.symptoms || []);

    // Build month calendar
    const y = ui.calYear;
    const m = ui.calMonth;
    const firstDow = new Date(y, m, 1).getDay();
    const dim = _daysInMonth(y, m);
    const monthLbl = new Date(y, m, 1).toLocaleString("en-US", { month: "long", year: "numeric" });
    const calCells = [];
    for (let i = 0; i < firstDow; i++) calCells.push(`<div></div>`);
    for (let day = 1; day <= dim; day++) {
      const ds = `${y}-${String(m + 1).padStart(2, "0")}-${String(day).padStart(2, "0")}`;
      const lg = byDate[ds];
      const isPer = lg && (lg.is_period_day || ["light", "medium", "heavy"].includes(String(lg.period_flow || "")));
      const isSpot = lg && lg.period_flow === "spotting";
      const isInt = lg && lg.intimacy_logged;
      const isPredPer = d.next_period_date && ds === d.next_period_date;
      const isFert = d.fertile_start && d.fertile_end && ds >= d.fertile_start && ds <= d.fertile_end;
      const isOv = d.ovulation_date && ds === d.ovulation_date;
      const isSel = ds === selDate;
      const isToday = ds === d.today;
      let bg = "var(--surface-2)";
      if (isPer) bg = "rgba(239,68,68,0.28)";
      else if (isSpot) bg = "rgba(239,68,68,0.12)";
      else if (isOv) bg = "rgba(16,185,129,0.28)";
      else if (isFert) bg = "rgba(16,185,129,0.12)";
      else if (isPredPer) bg = "rgba(239,68,68,0.10)";
      calCells.push(`
        <button type="button" data-cy-pick-date="${ds}" style="padding:7px 4px;border-radius:9px;border:${isSel ? "2px solid var(--accent)" : isPredPer ? "1px dashed #ef4444" : "1px solid var(--border-subtle)"};background:${bg};color:var(--text-primary);cursor:pointer;display:flex;flex-direction:column;align-items:center;gap:2px;min-height:46px">
          <span style="font-size:12px;font-weight:${isToday ? "800" : "600"}">${day}</span>
          <span style="font-size:9px;line-height:1">${isPer ? "🩸" : isSpot ? "•" : isOv ? "✨" : ""}${isInt ? "❤️" : ""}</span>
        </button>
      `);
    }

    const contra = Array.isArray(d.contraception) ? d.contraception : [];
    const linkedMeds = Array.isArray(d.linked_medications) ? d.linked_medications : [];
    const presets = d.presets || {};
    const ec = ui.editingContra || {};

    return `
      <div class="card-hero mb-16" style="border-left:4px solid ${pm.color}">
        <div class="card-header" style="flex-wrap:wrap;gap:10px">
          <div>
            <div class="rh-eyebrow">Private Local-First Cycle &amp; Period Tracker • E2EE Sync Ready</div>
            <div class="rh-value" style="display:flex;align-items:center;gap:10px;flex-wrap:wrap">
              <span>${pm.emoji} ${d.current_cycle_day ? `Cycle Day ${d.current_cycle_day}` : "Cycle Tracker"}</span>
              <span class="badge" style="background:${pm.color}22;color:${pm.color};border:1px solid ${pm.color}55">${esc(pm.label)}</span>
            </div>
            <div class="muted" style="font-size:12px">
              ${d.next_period_date ? `Next predicted period: <strong>${esc(d.next_period_date)}</strong> (${d.days_until_period >= 0 ? `in ${d.days_until_period} day(s)` : `${Math.abs(d.days_until_period)}d ago`})` : "Log period days on the calendar to enable predictions"}
              ${d.ovulation_date ? ` • Fertile window: ${esc(d.fertile_start)} → ${esc(d.fertile_end)}` : ""}
            </div>
          </div>
          <div style="display:flex;gap:8px;flex-wrap:wrap">
            <button type="button" class="btn btn-primary btn-sm" id="btn-cy-sync-rem">🔔 Sync Reminders</button>
            <button type="button" class="btn btn-ghost btn-sm" id="btn-cy-toggle-discreet">${d.discreet_mode ? "🙈 Discreet Alerts: ON" : "👁 Explicit Alerts: ON"}</button>
            <button type="button" class="btn btn-ghost btn-sm" id="btn-cy-export-csv">⇩ Export CSV</button>
          </div>
        </div>
        <div class="kpi-grid mt-12">
          <div class="kpi-card"><div class="kpi-label">Avg Cycle</div><div class="kpi-value">${esc(d.avg_cycle_length || 28)}d</div></div>
          <div class="kpi-card"><div class="kpi-label">Avg Period</div><div class="kpi-value">${esc(d.avg_period_days || 5)}d</div></div>
          <div class="kpi-card"><div class="kpi-label">Intimacy (90d)</div><div class="kpi-value">${esc((d.intimacy_90d && d.intimacy_90d.total) || 0)}</div><div class="kpi-sub">${esc((d.intimacy_90d && d.intimacy_90d.protected) || 0)} protected</div></div>
          <div class="kpi-card"><div class="kpi-label">Linked Meds</div><div class="kpi-value">${linkedMeds.filter((x) => x.taken_today).length}/${linkedMeds.length}</div><div class="kpi-sub">taken today</div></div>
        </div>
      </div>

      <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(340px,1fr));gap:16px;margin-bottom:16px">
        <!-- Calendar -->
        <div class="card">
          <div class="card-header">
            <button type="button" class="btn btn-ghost btn-sm" id="btn-cy-prev-m">‹</button>
            <div class="card-title">${esc(monthLbl)}</div>
            <button type="button" class="btn btn-ghost btn-sm" id="btn-cy-next-m">›</button>
          </div>
          <div style="display:grid;grid-template-columns:repeat(7,1fr);gap:4px;text-align:center;font-size:10.5px;margin-bottom:4px" class="muted">
            ${["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"].map((w) => `<div>${w}</div>`).join("")}
          </div>
          <div style="display:grid;grid-template-columns:repeat(7,1fr);gap:4px">${calCells.join("")}</div>
          <div class="muted mt-8" style="font-size:11px;display:flex;gap:10px;flex-wrap:wrap">
            <span>🩸 Period</span><span>• Spotting</span><span>✨ Ovulation</span><span>❤️ Intimacy</span><span>Dashed = Predicted</span>
          </div>
        </div>

        <!-- Daily Full Logger -->
        <form class="card" id="cy-day-form">
          <div class="card-header"><div class="card-title">📝 Log for ${esc(selDate)}</div></div>
          <input type="hidden" name="date" value="${esc(selDate)}" />
          <div class="form-grid">
            <div class="form-field">
              <label>Period Flow</label>
              <select name="period_flow">
                ${[["none", "None"], ["spotting", "Spotting"], ["light", "Light"], ["medium", "Medium"], ["heavy", "Heavy"]].map(([v, l]) => `<option value="${v}" ${(sel.period_flow || "none") === v ? "selected" : ""}>${l}</option>`).join("")}
              </select>
            </div>
            <div class="form-field">
              <label>Mood</label>
              <select name="mood"><option value="">—</option>${MOODS.map(([v, l]) => `<option value="${v}" ${sel.mood === v ? "selected" : ""}>${l}</option>`).join("")}</select>
            </div>
            <div class="form-field">
              <label>Pain / Cramps (0–10)</label>
              <input type="number" name="pain_level" min="0" max="10" value="${esc(sel.pain_level != null ? sel.pain_level : 0)}" />
            </div>
            <div class="form-field">
              <label>Energy (1–5)</label>
              <input type="number" name="energy_level" min="1" max="5" value="${esc(sel.energy_level || "")}" placeholder="—" />
            </div>
            <div class="form-field">
              <label>Sleep (hrs)</label>
              <input type="number" step="0.1" name="sleep_hours" value="${esc(sel.sleep_hours || "")}" placeholder="7.5" />
            </div>
            <div class="form-field">
              <label>BBT (Basal Temp)</label>
              <input type="number" step="0.01" name="bbt" value="${esc(sel.bbt || "")}" placeholder="97.80" />
            </div>
            <div class="form-field">
              <label>Cervical Mucus</label>
              <select name="cervical_mucus">
                ${[["none", "—"], ["dry", "Dry"], ["sticky", "Sticky"], ["creamy", "Creamy"], ["watery", "Watery"], ["egg_white", "Egg White (Fertile)"]].map(([v, l]) => `<option value="${v}" ${(sel.cervical_mucus || "none") === v ? "selected" : ""}>${l}</option>`).join("")}
              </select>
            </div>
            <div class="form-field">
              <label>LH / Ovulation Test</label>
              <select name="lh_test">
                ${[["none", "—"], ["negative", "Negative"], ["high", "High"], ["peak", "Peak"]].map(([v, l]) => `<option value="${v}" ${(sel.lh_test || "none") === v ? "selected" : ""}>${l}</option>`).join("")}
              </select>
            </div>
            <div class="form-field">
              <label>Pregnancy Test</label>
              <select name="pregnancy_test">
                ${[["none", "—"], ["negative", "Negative"], ["faint", "Faint Line"], ["positive", "Positive"]].map(([v, l]) => `<option value="${v}" ${(sel.pregnancy_test || "none") === v ? "selected" : ""}>${l}</option>`).join("")}
              </select>
            </div>
            <div class="form-field full">
              <label>Symptoms</label>
              <div style="display:flex;gap:5px;flex-wrap:wrap">
                ${SYMPTOMS.map((s) => `<label style="display:inline-flex;align-items:center;gap:4px;font-size:11.5px;padding:3px 7px;border-radius:999px;border:1px solid var(--border-subtle);background:${selSyms.has(s) ? "rgba(239,68,68,0.16)" : "var(--surface-2)"};cursor:pointer"><input type="checkbox" name="symptoms" value="${esc(s)}" ${selSyms.has(s) ? "checked" : ""} />${esc(s)}</label>`).join("")}
              </div>
            </div>
            <div class="form-field full" style="background:var(--surface-2);border:1px solid var(--border-subtle);border-radius:10px;padding:10px">
              <label class="checkbox-row" style="font-weight:700;margin-bottom:6px"><input type="checkbox" name="intimacy_logged" ${sel.intimacy_logged ? "checked" : ""} /> ❤️ Log Intimacy / Sex</label>
              <div class="form-grid">
                <div class="form-field"><label>Protection / Method</label><select name="intimacy_protection">
                  ${[["none", "Unprotected / None"], ["condom", "Condom"], ["pull_out", "Pull-out"], ["iud", "IUD"], ["pill", "Pill"], ["implant", "Implant"], ["ring", "Ring"], ["patch", "Patch"], ["other", "Other"]].map(([v, l]) => `<option value="${v}" ${(sel.intimacy_protection || "none") === v ? "selected" : ""}>${l}</option>`).join("")}
                </select></div>
                <div class="form-field"><label>Times</label><input type="number" name="intimacy_count" min="1" max="20" value="${esc(sel.intimacy_count || 1)}" /></div>
                <div class="form-field full"><label>Private Notes (optional)</label><input type="text" name="intimacy_notes" value="${esc(sel.intimacy_notes || "")}" placeholder="Optional details (stored locally / E2EE only)" /></div>
              </div>
            </div>
            <div class="form-field full"><label>Daily Notes</label><textarea name="notes" rows="2" placeholder="Discharge, spotting, stress, meds taken for cramps…">${esc(sel.notes || "")}</textarea></div>
            <div class="form-field full" style="display:flex;justify-content:flex-end"><button type="submit" class="btn btn-primary btn-sm">💾 Save Day Log</button></div>
          </div>
        </form>
      </div>

      <!-- IUD & Contraception -->
      <div class="card mb-16">
        <div class="card-header">
          <div><div class="card-title">🩹 IUD, Implant &amp; Contraception Tracking</div><div class="card-subtitle">Auto-tracks string-check intervals, expiration/replacement reminders, and links directly to your Medications list.</div></div>
          <button type="button" class="btn btn-primary btn-sm" id="btn-cy-add-contra">＋ Add / Track Method</button>
        </div>
        ${contra.length ? `
          <div class="table-wrap mb-12"><table>
            <thead><tr><th>Method / Brand</th><th>Started</th><th>Expires / Due</th><th>String Check</th><th>Linked Med</th><th class="right">Actions</th></tr></thead>
            <tbody>
              ${contra.map((c) => `<tr>
                <td><strong>${esc(c.brand || c.method)}</strong><div class="muted" style="font-size:10.5px">${esc(c.method)} • ${c.days_active != null ? `${c.days_active}d active` : ""}</div></td>
                <td class="num muted">${esc(c.start_date)}</td>
                <td class="num">${esc(c.expiration_date || "—")}${c.days_until_expiry != null ? `<div class="muted" style="font-size:10.5px">${c.days_until_expiry >= 0 ? `${c.days_until_expiry}d left` : "Overdue!"}</div>` : ""}</td>
                <td>${c.next_string_check_date ? `<span class="badge ${c.string_check_overdue ? "badge-red" : "badge-green"}">${esc(c.next_string_check_date)}</span>` : "—"}</td>
                <td>${c.linked_med_name ? `<span class="badge ${c.linked_med_taken_today ? "badge-green" : "badge-amber"}">${esc(c.linked_med_name)}${c.linked_med_taken_today ? " ✓" : ""}</span>` : "—"}</td>
                <td class="right" style="white-space:nowrap">
                  ${c.string_check_interval_days > 0 ? `<button type="button" class="link-btn" data-cy-chk-iud="${c.id}">Check Today</button> · ` : ""}
                  <button type="button" class="link-btn danger" data-cy-del-contra="${c.id}">Delete</button>
                </td>
              </tr>`).join("")}
            </tbody>
          </table></div>
        ` : `<div class="muted mb-12" style="font-size:12px">No IUD, implant, pill, or contraception tracked yet.</div>`}

        ${ui.showContraForm ? `
          <form id="cy-contra-form" style="background:var(--surface-2);border:1px solid var(--border);border-radius:11px;padding:12px">
            <div style="display:flex;gap:6px;flex-wrap:wrap;margin-bottom:8px;align-items:center">
              <span class="muted" style="font-size:11px">Presets:</span>
              ${Object.keys(presets).map((pn) => `<button type="button" class="btn btn-ghost btn-sm" style="padding:2px 7px;font-size:11px" data-cy-preset="${esc(pn)}">${esc(pn)}</button>`).join("")}
            </div>
            <div class="form-grid">
              <div class="form-field"><label>Method</label><select name="method" id="cy-c-method">${METHODS.map(([v, l]) => `<option value="${v}" ${(ec.method || "iud_hormonal") === v ? "selected" : ""}>${l}</option>`).join("")}</select></div>
              <div class="form-field"><label>Brand / Name</label><input type="text" name="brand" id="cy-c-brand" value="${esc(ec.brand || "")}" placeholder="e.g. Mirena, Kyleena, Paragard" /></div>
              <div class="form-field"><label>Start / Insertion Date</label><input type="date" name="start_date" id="cy-c-start" value="${esc(ec.start_date || d.today)}" required /></div>
              <div class="form-field"><label>Expiration / Renewal Date</label><input type="date" name="expiration_date" id="cy-c-exp" value="${esc(ec.expiration_date || "")}" /></div>
              <div class="form-field"><label>String Check Every (days, 0=off)</label><input type="number" name="string_check_interval_days" id="cy-c-sc" value="${esc(ec.string_check_interval_days != null ? ec.string_check_interval_days : 30)}" min="0" /></div>
              <div class="form-field"><label>Link to Medication (optional)</label><select name="linked_med_id"><option value="">— None —</option>${medsList.map((md) => `<option value="${md.id}">${esc(md.name)}</option>`).join("")}</select></div>
              <div class="form-field full"><label>Notes</label><input type="text" name="notes" value="${esc(ec.notes || "")}" placeholder="Doctor, placement notes, lot #" /></div>
              <div class="form-field full" style="display:flex;justify-content:flex-end;gap:8px">
                <button type="button" class="btn btn-ghost btn-sm" id="btn-cy-cancel-contra">Cancel</button>
                <button type="submit" class="btn btn-primary btn-sm">Save &amp; Sync Reminders</button>
              </div>
            </div>
          </form>
        ` : ""}
      </div>

      <!-- Medications Tie-In + History -->
      <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:16px">
        <div class="card">
          <div class="card-header">
            <div class="card-title">💊 Linked Cycle Medications</div>
            <button type="button" class="btn btn-ghost btn-sm" id="btn-cy-open-meds">Open Meds →</button>
          </div>
          ${linkedMeds.length ? linkedMeds.map((lm) => `
            <div style="display:flex;justify-content:space-between;align-items:center;padding:6px 0;border-top:1px solid var(--border-subtle)">
              <div><strong>${esc(lm.name)}</strong><div class="muted" style="font-size:11px">${esc(lm.dosage || "")}${lm.is_contraception_link ? " • Contraception" : ""}</div></div>
              <span class="badge ${lm.taken_today ? "badge-green" : "badge-amber"}">${lm.taken_today ? "Taken ✓" : "Due Today"}</span>
            </div>
          `).join("") : `<div class="muted" style="font-size:12px">No cycle-related meds linked yet (birth control, iron, magnesium, ibuprofen, etc. auto-appear here).</div>`}
        </div>
        <div class="card">
          <div class="card-header"><div class="card-title">📊 Cycle History &amp; Top Symptoms</div></div>
          ${(d.top_symptoms || []).length ? `<div style="display:flex;gap:6px;flex-wrap:wrap;margin-bottom:10px">${d.top_symptoms.map((s) => `<span class="badge badge-neutral">${esc(s.name)} (${s.count})</span>`).join("")}</div>` : ""}
          <div class="table-wrap"><table>
            <thead><tr><th>Start</th><th>End</th><th class="right">Period</th><th class="right">Cycle</th></tr></thead>
            <tbody>
              ${(d.cycle_history || []).length ? d.cycle_history.map((c) => `<tr><td class="num">${esc(c.start_date)}</td><td class="num muted">${esc(c.end_date)}</td><td class="right num">${c.period_days}d</td><td class="right num">${c.cycle_length ? `${c.cycle_length}d` : "—"}</td></tr>`).join("") : `<tr><td colspan="4" class="muted">Log period days to build history.</td></tr>`}
            </tbody>
          </table></div>
        </div>
      </div>
    `;
  }

  function bind(ctx) {
    const { state, api, toast, reload, gotoMeds } = ctx;
    const ui = ensureLocal(state);
    const data = state.lastData.cycle || {};

    document.querySelectorAll("[data-cy-pick-date]").forEach((b) => {
      b.onclick = () => { ui.selectedDate = b.dataset.cyPickDate; reload(false); };
    });
    const pm = document.getElementById("btn-cy-prev-m");
    if (pm) pm.onclick = () => { ui.calMonth--; if (ui.calMonth < 0) { ui.calMonth = 11; ui.calYear--; } reload(false); };
    const nm = document.getElementById("btn-cy-next-m");
    if (nm) nm.onclick = () => { ui.calMonth++; if (ui.calMonth > 11) { ui.calMonth = 0; ui.calYear++; } reload(false); };

    const df = document.getElementById("cy-day-form");
    if (df) {
      df.onsubmit = async (e) => {
        e.preventDefault();
        const fd = new FormData(df);
        const payload = {
          date: String(fd.get("date") || ""),
          period_flow: String(fd.get("period_flow") || "none"),
          mood: String(fd.get("mood") || ""),
          pain_level: Number(fd.get("pain_level") || 0),
          energy_level: fd.get("energy_level") || null,
          sleep_hours: fd.get("sleep_hours") || null,
          bbt: fd.get("bbt") || null,
          cervical_mucus: String(fd.get("cervical_mucus") || "none"),
          lh_test: String(fd.get("lh_test") || "none"),
          pregnancy_test: String(fd.get("pregnancy_test") || "none"),
          symptoms: fd.getAll("symptoms").map(String),
          intimacy_logged: Boolean(fd.get("intimacy_logged")),
          intimacy_count: Number(fd.get("intimacy_count") || 1),
          intimacy_protection: String(fd.get("intimacy_protection") || "none"),
          intimacy_notes: String(fd.get("intimacy_notes") || ""),
          notes: String(fd.get("notes") || ""),
        };
        try {
          const res = await api("/api/cycle/log", { method: "POST", body: JSON.stringify(payload) });
          state.lastData.cycle = res.summary;
          toast("Saved cycle log ✓");
          reload(false);
        } catch (err) { toast(err.message, true); }
      };
    }

    const syncBtn = document.getElementById("btn-cy-sync-rem");
    if (syncBtn) syncBtn.onclick = async () => {
      try {
        const res = await api("/api/cycle/sync-reminders", { method: "POST", body: "{}" });
        toast(`Synced ${res.created || 0} cycle & contraception reminder(s) ✓`);
      } catch (err) { toast(err.message, true); }
    };
    const disBtn = document.getElementById("btn-cy-toggle-discreet");
    if (disBtn) disBtn.onclick = async () => {
      const next = data.discreet_mode ? "false" : "true";
      await api("/api/settings", { method: "PUT", body: JSON.stringify({ cycle_privacy_discreet: next }) });
      await api("/api/cycle/sync-reminders", { method: "POST", body: "{}" }).catch(() => {});
      toast(next === "true" ? "Discreet reminder titles ON" : "Explicit reminder titles ON");
      reload(true);
    };
    const addC = document.getElementById("btn-cy-add-contra");
    if (addC) addC.onclick = () => { ui.showContraForm = true; ui.editingContra = null; reload(false); };
    const canC = document.getElementById("btn-cy-cancel-contra");
    if (canC) canC.onclick = () => { ui.showContraForm = false; reload(false); };
    document.querySelectorAll("[data-cy-preset]").forEach((b) => {
      b.onclick = () => {
        const p = (data.presets || {})[b.dataset.cyPreset];
        if (!p) return;
        const ms = document.getElementById("cy-c-method");
        const br = document.getElementById("cy-c-brand");
        const st = document.getElementById("cy-c-start");
        const ex = document.getElementById("cy-c-exp");
        const sc = document.getElementById("cy-c-sc");
        if (ms) ms.value = p.method;
        if (br) br.value = b.dataset.cyPreset;
        if (sc) sc.value = p.string_check_days || 0;
        if (st && ex && st.value && p.days) {
          const dt = new Date(st.value + "T12:00:00");
          dt.setDate(dt.getDate() + Number(p.days));
          ex.value = `${dt.getFullYear()}-${String(dt.getMonth() + 1).padStart(2, "0")}-${String(dt.getDate()).padStart(2, "0")}`;
        }
      };
    });
    const cf = document.getElementById("cy-contra-form");
    if (cf) {
      cf.onsubmit = async (e) => {
        e.preventDefault();
        const fd = new FormData(cf);
        const payload = {
          method: String(fd.get("method") || "iud_hormonal"),
          brand: String(fd.get("brand") || ""),
          start_date: String(fd.get("start_date") || ""),
          expiration_date: String(fd.get("expiration_date") || ""),
          string_check_interval_days: Number(fd.get("string_check_interval_days") || 0),
          linked_med_id: fd.get("linked_med_id") || null,
          notes: String(fd.get("notes") || ""),
        };
        try {
          const res = await api("/api/cycle/contraception", { method: "POST", body: JSON.stringify(payload) });
          state.lastData.cycle = res.summary;
          ui.showContraForm = false;
          toast("Saved contraception & synced reminders ✓");
          reload(false);
        } catch (err) { toast(err.message, true); }
      };
    }
    document.querySelectorAll("[data-cy-chk-iud]").forEach((b) => {
      b.onclick = async () => {
        const res = await api(`/api/cycle/contraception/${b.dataset.cyChkIud}/string-check`, { method: "POST", body: "{}" });
        state.lastData.cycle = res.summary;
        toast("Logged string check today ✓");
        reload(false);
      };
    });
    document.querySelectorAll("[data-cy-del-contra]").forEach((b) => {
      b.onclick = async () => {
        if (!confirm("Remove this contraception record?")) return;
        const res = await api(`/api/cycle/contraception/${b.dataset.cyDelContra}/delete`, { method: "POST", body: "{}" });
        state.lastData.cycle = res.summary;
        reload(false);
      };
    });
    const om = document.getElementById("btn-cy-open-meds");
    if (om) om.onclick = gotoMeds;
    const exp = document.getElementById("btn-cy-export-csv");
    if (exp) exp.onclick = () => {
      const logs = data.logs || [];
      const csvEsc = (v) => { const s = String(v == null ? "" : v); return /[",\n\r]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s; };
      const hdr = ["date", "period_flow", "mood", "pain_level", "energy_level", "sleep_hours", "bbt", "cervical_mucus", "lh_test", "pregnancy_test", "intimacy_logged", "intimacy_protection", "symptoms", "notes"];
      const lines = [hdr.join(","), ...logs.map((r) => hdr.map((k) => csvEsc(k === "symptoms" ? (r.symptoms || []).join("; ") : r[k])).join(","))];
      const url = URL.createObjectURL(new Blob([lines.join("\n")], { type: "text/csv;charset=utf-8" }));
      const a = document.createElement("a"); a.href = url; a.download = "lifeledger-cycle-logs.csv";
      document.body.appendChild(a); a.click(); a.remove();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    };
  }

  return { render, bind };
})();
