/**
 * LifeLedger Desktop — Workout Plans Module
 * Supports structured weekly splits, CSV/PDF/text import (best-effort PDF text extraction),
 * Experimental Intensity Scale (auto RPE/effort heuristic), assigning plans to Routines,
 * and 1-click logging into Wellness Workouts.
 */
(function () {
  const esc = (s) =>
    String(s ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");

  const TYPES = ["strength", "hypertrophy", "cardio", "hiit", "running", "calisthenics", "mobility", "hybrid", "sports", "other"];

  let _activePdfBlobUrl = "";
  function _b64ToPdfBlobUrl(b64) {
    if (_activePdfBlobUrl) { try { URL.revokeObjectURL(_activePdfBlobUrl); } catch {} _activePdfBlobUrl = ""; }
    if (!b64) return "";
    const raw = String(b64).split(",").pop().trim();
    const bin = atob(raw);
    const bytes = new Uint8Array(bin.length);
    for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
    const blob = new Blob([bytes], { type: "application/pdf" });
    _activePdfBlobUrl = URL.createObjectURL(blob);
    return _activePdfBlobUrl;
  }

  function renderView(wpData, state) {
    const plans = (wpData && wpData.plans) || [];
    const selId = state.wpSelectedId && plans.some((p) => String(p.id) === String(state.wpSelectedId))
      ? state.wpSelectedId
      : (plans[0] ? plans[0].id : null);
    state.wpSelectedId = selId;
    const sel = plans.find((p) => String(p.id) === String(selId)) || null;
    const hasPdf = Boolean(sel && sel.source_pdf_base64);
    const showPdf = Boolean(hasPdf && state.wpShowPdf);

    let body = "";
    if (!sel) {
      body = `
        <div class="card" style="text-align:center;padding:34px 20px">
          <div style="font-size:32px;margin-bottom:8px">📋</div>
          <div class="card-title" style="justify-content:center">No Workout Plans Yet</div>
          <div class="muted" style="max-width:460px;margin:6px auto 16px;font-size:13px">
            Create a structured weekly plan, or import a <strong>CSV</strong>, <strong>PDF</strong> (like a Gemini-generated starter plan), or pasted text. Assign plans directly to your <strong>Routines &amp; Schedule</strong>!
          </div>
          <div style="display:flex;gap:10px;justify-content:center;flex-wrap:wrap">
            <button type="button" class="btn btn-primary" id="btn-wp-import-empty">⇪ Import CSV / PDF / Text</button>
            <button type="button" class="btn btn-ghost" id="btn-wp-new-empty">+ Create Blank Plan</button>
          </div>
        </div>`;
    } else {
      const items = sel.items || [];
      const dayGroups = new Map();
      items.forEach((it) => {
        const k = it.day_label || "Day 1";
        if (!dayGroups.has(k)) dayGroups.set(k, []);
        dayGroups.get(k).push(it);
      });
      const rt = sel.routine || null;
      body = `
        <div class="card mb-16">
          <div class="card-header" style="flex-wrap:wrap;gap:10px">
            <div>
              <div class="card-title" style="display:flex;align-items:center;gap:8px;flex-wrap:wrap">
                <span>${esc(sel.name)}</span>
                <span class="badge badge-blue">${esc(sel.workout_type || "strength")}</span>
                <span class="badge badge-neutral">${sel.days_per_week || dayGroups.size || 3}× / wk</span>
                ${sel.intensity_mode ? `<span class="badge badge-amber" title="Experimental Intensity Scale active">🧪 Intensity Scale</span>` : ""}
                ${rt ? `<span class="badge badge-green">🔁 Linked Routine</span>` : ""}
                ${sel.source_kind === "pdf" ? `<span class="badge badge-neutral">📄 PDF Import</span>` : sel.source_kind === "csv" ? `<span class="badge badge-neutral">📊 CSV Import</span>` : ""}
              </div>
              <div class="card-subtitle">
                ${sel.goal ? `${esc(sel.goal)} • ` : ""}${sel.schedule_days ? `Schedule: ${esc(sel.schedule_days)} • ` : ""}${items.length} exercise(s) across ${dayGroups.size} day(s)
              </div>
            </div>
            <div style="display:flex;gap:8px;flex-wrap:wrap">
              ${hasPdf ? `<button type="button" class="btn btn-ghost btn-sm" id="btn-wp-toggle-pdf">${showPdf ? "Hide PDF" : "📄 Show PDF Alongside"}</button>` : ""}
              ${hasPdf ? `<button type="button" class="btn btn-ghost btn-sm" id="btn-wp-dl-pdf">⬇ PDF</button>` : ""}
              <button type="button" class="btn btn-primary btn-sm" id="btn-wp-add-item">+ Exercise</button>
              <button type="button" class="btn btn-ghost btn-sm" id="btn-wp-assign-rt">${rt ? "🔁 Sync Routine" : "🔁 Assign to Routine"}</button>
              <button type="button" class="btn btn-ghost btn-sm" id="btn-wp-edit">Edit</button>
              <button type="button" class="btn btn-ghost btn-sm" style="color:var(--red)" id="btn-wp-del">Delete</button>
            </div>
          </div>
          <div style="${showPdf ? "display:grid;grid-template-columns:1.15fr 0.85fr;gap:14px;align-items:start" : ""}">
          <div>
          ${dayGroups.size ? Array.from(dayGroups.entries()).map(([dayLbl, list]) => `
            <div style="margin-top:12px;border:1px solid var(--border-subtle);border-radius:10px;padding:12px;background:var(--surface-2)">
              <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;margin-bottom:8px;flex-wrap:wrap">
                <strong>${esc(dayLbl)} <span class="muted" style="font-weight:400;font-size:12px">(${list.length} exercises)</span></strong>
                <button type="button" class="btn btn-primary btn-sm" data-wp-log-day="${esc(dayLbl)}">✓ Log This Day</button>
              </div>
              <div class="table-wrap"><table>
                <thead><tr><th>Exercise</th><th>Type</th><th>Sets / Reps</th><th>Time / Rest</th><th>Weight</th><th>Intensity <span class="muted" style="font-weight:400">(Exp.)</span></th><th class="right">Actions</th></tr></thead>
                <tbody>
                  ${list.map((it) => `<tr>
                    <td><strong>${esc(it.exercise)}</strong>${it.notes ? `<div class="muted" style="font-size:11px">${esc(it.notes)}</div>` : ""}</td>
                    <td><span class="badge badge-neutral" style="font-size:10px">${esc(it.workout_type || sel.workout_type || "strength")}</span></td>
                    <td class="num">${it.sets || it.reps ? `${it.sets ? it.sets + " × " : ""}${esc(it.reps || "—")}` : "—"}</td>
                    <td class="num muted">${it.duration_mins ? `${it.duration_mins}m` : ""}${it.duration_mins && it.rest_sec ? " • " : ""}${it.rest_sec ? `${it.rest_sec}s rest` : (!it.duration_mins ? "—" : "")}</td>
                    <td class="num">${esc(it.target_weight || "—")}</td>
                    <td>${it.intensity_scale ? `<span class="badge badge-amber" style="font-size:10px">${esc(it.intensity_scale)}</span>` : `<span class="muted">—</span>`}</td>
                    <td class="right" style="white-space:nowrap">
                      <button type="button" class="link-btn" data-wp-edit-item="${it.id}">Edit</button>
                      <span class="muted"> · </span>
                      <button type="button" class="link-btn danger" data-wp-del-item="${it.id}">×</button>
                    </td>
                  </tr>`).join("")}
                </tbody>
              </table></div>
            </div>
          `).join("") : `<div class="muted" style="padding:14px 4px;font-size:13px">No exercises added yet — click <strong>+ Exercise</strong> to build your split.</div>`}
          ${sel.raw_import_text ? `
            <details style="margin-top:14px;border:1px solid var(--border-subtle);border-radius:10px;padding:10px 12px;background:var(--surface-2)">
              <summary style="cursor:pointer;font-weight:600;font-size:12.5px">📄 Saved Source / Reference Plan Text ${sel.source_filename ? `(${esc(sel.source_filename)})` : ""}</summary>
              <pre style="white-space:pre-wrap;font-size:11.5px;margin:8px 0 0;max-height:280px;overflow:auto;color:var(--text-secondary)">${esc(sel.raw_import_text)}</pre>
            </details>
          ` : ""}
          </div>
          ${showPdf ? `
            <div style="border:1px solid var(--border-subtle);border-radius:10px;overflow:hidden;background:var(--surface-2);position:sticky;top:12px">
              <div style="display:flex;justify-content:space-between;align-items:center;padding:8px 10px;border-bottom:1px solid var(--border-subtle);font-size:12px">
                <strong>📄 ${esc(sel.source_filename || "Original PDF")}</strong>
                <button type="button" class="link-btn danger" id="btn-wp-rm-pdf" style="font-size:11px">Remove PDF</button>
              </div>
              <iframe id="wp-pdf-frame" title="Workout Plan PDF" style="width:100%;height:70vh;border:0;background:#fff"></iframe>
            </div>
          ` : ""}
          </div>
        </div>`;
    }

    return `
      <div class="card mb-16">
        <div class="card-header" style="margin-bottom:0;flex-wrap:wrap;gap:10px">
          <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap">
            <strong style="font-size:14.5px">📋 Workout Plans</strong>
            ${plans.map((p) => `<button type="button" class="subtab-btn ${String(p.id) === String(selId) ? "active" : ""}" data-wp-sel="${p.id}">${esc(p.name)}</button>`).join("")}
          </div>
          <div style="display:flex;gap:8px;flex-wrap:wrap">
            <button type="button" class="btn btn-primary btn-sm" id="btn-wp-import">⇪ Import CSV / PDF / Text</button>
            <button type="button" class="btn btn-ghost btn-sm" id="btn-wp-new">+ New Plan</button>
          </div>
        </div>
      </div>
      ${body}`;
  }

  function wireEvents({ wpData, state, api, toast, openModal, closeModal, renderCurrentView }) {
    const plans = (wpData && wpData.plans) || [];
    const sel = plans.find((p) => String(p.id) === String(state.wpSelectedId)) || null;

    document.querySelectorAll("[data-wp-sel]").forEach((b) => {
      b.onclick = () => { state.wpSelectedId = Number(b.dataset.wpSel); renderCurrentView(); };
    });

    const openPlanModal = (existing = null) => {
      const p = existing || { workout_type: "strength", difficulty: "beginner", days_per_week: 3, schedule_days: "Mon, Wed, Fri", intensity_mode: "rpe" };
      openModal(existing ? `Edit Plan: ${p.name}` : "New Workout Plan", `
        <form id="wp-plan-form" class="form-grid">
          <div class="form-field full"><label>Plan Name</label><input name="name" required value="${esc(p.name || "")}" placeholder="e.g. Starter 3-Day Full Body" /></div>
          <div class="form-field"><label>Workout Type</label><select name="workout_type">${TYPES.map((t) => `<option value="${t}" ${(p.workout_type || "strength") === t ? "selected" : ""}>${t[0].toUpperCase() + t.slice(1)}</option>`).join("")}</select></div>
          <div class="form-field"><label>Days / Week</label><input type="number" min="1" max="7" name="days_per_week" value="${esc(p.days_per_week || 3)}" /></div>
          <div class="form-field"><label>Schedule Days</label><input name="schedule_days" value="${esc(p.schedule_days || "")}" placeholder="Mon, Wed, Fri" /></div>
          <div class="form-field"><label>Difficulty</label><select name="difficulty">${["beginner", "intermediate", "advanced"].map((d) => `<option value="${d}" ${(p.difficulty || "beginner") === d ? "selected" : ""}>${d[0].toUpperCase() + d.slice(1)}</option>`).join("")}</select></div>
          <div class="form-field full"><label>Goal (optional)</label><input name="goal" value="${esc(p.goal || "")}" placeholder="e.g. Build baseline strength & consistency" /></div>
          <div class="form-field full"><label class="checkbox-row"><input type="checkbox" name="intensity_on" ${p.intensity_mode ? "checked" : ""} /> 🧪 Experimental: Enable Intensity Scale (auto-estimates RPE/effort from reps &amp; duration)</label></div>
          <div class="form-field full"><label>Notes</label><textarea name="notes" rows="2">${esc(p.notes || "")}</textarea></div>
          <div class="modal-actions full">
            <button type="button" class="btn btn-ghost" id="wp-cancel">Cancel</button>
            <button type="submit" class="btn btn-primary">${existing ? "Save Changes" : "Create Plan"}</button>
          </div>
        </form>
      `, true, { skipAutoMode: true });
      document.getElementById("wp-cancel").onclick = closeModal;
      document.getElementById("wp-plan-form").onsubmit = async (e) => {
        e.preventDefault();
        const f = e.target;
        const res = await api("/api/workout-plans", {
          method: "POST",
          body: JSON.stringify({
            id: existing ? existing.id : undefined,
            name: f.name.value.trim(),
            workout_type: f.workout_type.value,
            days_per_week: Number(f.days_per_week.value || 3),
            schedule_days: f.schedule_days.value.trim(),
            difficulty: f.difficulty.value,
            goal: f.goal.value.trim(),
            intensity_mode: f.intensity_on.checked ? "rpe" : "",
            notes: f.notes.value.trim(),
            source_kind: existing ? existing.source_kind : "manual",
            source_filename: existing ? existing.source_filename : "",
            raw_import_text: existing ? existing.raw_import_text : "",
          }),
        });
        if (res.plan && res.plan.id) state.wpSelectedId = res.plan.id;
        closeModal();
        toast(existing ? "Plan updated!" : "Workout plan created!");
        renderCurrentView();
      };
    };

    const openImportModal = () => {
      let parsedItems = [];
      let rawExtracted = "";
      let sourceKind = "text";
      let sourceFilename = "";
      let pdfBase64 = "";
      const drawPreview = (note = "") => {
        const box = document.getElementById("wp-imp-preview");
        if (!box) return;
        box.innerHTML = `
          ${note ? `<div class="muted" style="font-size:12px;margin-bottom:8px">${esc(note)}</div>` : ""}
          ${parsedItems.length ? `
            <div style="font-size:12px;font-weight:700;margin-bottom:6px">Detected Exercises (${parsedItems.length}) — edit or remove any row:</div>
            <div style="max-height:220px;overflow:auto;border:1px solid var(--border-subtle);border-radius:8px;padding:6px">
              ${parsedItems.map((it, idx) => `
                <div style="display:grid;grid-template-columns:100px 1.4fr 55px 80px 95px 28px;gap:5px;align-items:center;margin-bottom:5px">
                  <input value="${esc(it.day_label)}" data-wpi="${idx}|day_label" style="font-size:11.5px;padding:4px" />
                  <input value="${esc(it.exercise)}" data-wpi="${idx}|exercise" style="font-size:11.5px;padding:4px" />
                  <input type="number" value="${it.sets || ""}" placeholder="Sets" data-wpi="${idx}|sets" style="font-size:11.5px;padding:4px" />
                  <input value="${esc(it.reps || "")}" placeholder="Reps/s" data-wpi="${idx}|reps" style="font-size:11.5px;padding:4px" />
                  <input value="${esc(it.intensity_scale || "")}" placeholder="RPE" data-wpi="${idx}|intensity_scale" style="font-size:11.5px;padding:4px" />
                  <button type="button" class="link-btn danger" data-wpi-rm="${idx}">×</button>
                </div>`).join("")}
            </div>
          ` : `<div class="muted" style="font-size:12px">Upload a CSV or PDF (or paste text) and click <strong>Parse Preview</strong>. Even if a PDF doesn't auto-parse perfectly, its text is still saved inside the plan for reference!</div>`}
        `;
        box.querySelectorAll("[data-wpi]").forEach((inp) => {
          inp.oninput = () => {
            const [i, k] = inp.dataset.wpi.split("|");
            if (parsedItems[Number(i)]) parsedItems[Number(i)][k] = k === "sets" ? Number(inp.value || 0) : inp.value;
          };
        });
        box.querySelectorAll("[data-wpi-rm]").forEach((btn) => {
          btn.onclick = () => { parsedItems.splice(Number(btn.dataset.wpiRm), 1); drawPreview(); };
        });
      };

      openModal("⇪ Import Workout Plan (CSV / PDF / Text)", `
        <form id="wp-imp-form" class="form-grid">
          <div class="form-field"><label>Plan Name</label><input name="name" id="wp-imp-name" required placeholder="e.g. Gemini Starter Plan" /></div>
          <div class="form-field"><label>Schedule Days</label><input name="schedule_days" value="Mon, Wed, Fri" placeholder="Mon, Wed, Fri" /></div>
          <div class="form-field full">
            <label>Upload CSV or PDF <span class="muted" style="font-weight:400">(supports multi-line tables &amp; text-based PDFs)</span></label>
            <input type="file" id="wp-imp-file" accept=".csv,.pdf,.txt,text/csv,application/pdf,text/plain" />
            <label class="checkbox-row hidden" id="wp-imp-keeppdf-wrap" style="margin-top:6px;font-size:12px">
              <input type="checkbox" id="wp-imp-keeppdf" checked />
              <span>📄 Attach original PDF to view alongside plan <span id="wp-imp-pdfsize" class="muted"></span> <span style="color:var(--amber,#f5b942)">(uses extra sync server space)</span></span>
            </label>
          </div>
          <div class="form-field full">
            <label>Or Paste Plan Text (e.g. from Gemini)</label>
            <textarea id="wp-imp-text" rows="5" placeholder="Day 1 - Push&#10;- Bench Press: 4x8-10 @ RPE 8&#10;- Overhead Press: 3x10&#10;Day 2 - Pull&#10;- Rows: 3x12&#10;- Plank: 3x45s"></textarea>
          </div>
          <div class="form-field full" style="display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap">
            <label class="checkbox-row"><input type="checkbox" id="wp-imp-autoint" checked /> 🧪 Experimental: Auto-estimate Intensity Scale (RPE) from reps/time</label>
            <button type="button" class="btn btn-ghost btn-sm" id="btn-wp-parse">Parse Preview</button>
          </div>
          <div class="form-field full" id="wp-imp-preview"></div>
          <div class="modal-actions full">
            <button type="button" class="btn btn-ghost" id="wp-imp-cancel">Cancel</button>
            <button type="submit" class="btn btn-primary">Save Workout Plan</button>
          </div>
        </form>
      `, true, { skipAutoMode: true });
      drawPreview();
      document.getElementById("wp-imp-cancel").onclick = closeModal;

      document.getElementById("wp-imp-file").onchange = async (ev) => {
        const file = ev.target.files && ev.target.files[0];
        if (!file) return;
        sourceFilename = file.name || "";
        const nmInp = document.getElementById("wp-imp-name");
        if (nmInp && !nmInp.value.trim()) nmInp.value = sourceFilename.replace(/\.(pdf|csv|txt)$/i, "");
        const autoInt = Boolean(document.getElementById("wp-imp-autoint")?.checked);
        try {
          let payload;
          if (/\.pdf$/i.test(file.name) || file.type === "application/pdf") {
            const b64 = await new Promise((res, rej) => {
              const r = new FileReader();
              r.onload = () => res(String(r.result || ""));
              r.onerror = () => rej(new Error("Could not read PDF."));
              r.readAsDataURL(file);
            });
            pdfBase64 = b64;
            const keepWrap = document.getElementById("wp-imp-keeppdf-wrap");
            const szEl = document.getElementById("wp-imp-pdfsize");
            if (keepWrap) keepWrap.classList.remove("hidden");
            const kb = Math.round((file.size || 0) / 1024);
            if (szEl) szEl.textContent = `(~${kb >= 1024 ? (kb / 1024).toFixed(1) + " MB" : kb + " KB"})`;
            if (b64.length > 3_600_000) {
              const cb = document.getElementById("wp-imp-keeppdf");
              if (cb) { cb.checked = false; cb.disabled = true; }
              if (szEl) szEl.textContent = `(~${(kb / 1024).toFixed(1)} MB — too large to attach, text import only)`;
            }
            payload = { filename: sourceFilename, pdf_base64: b64, auto_intensity: autoInt };
          } else {
            const txt = await file.text();
            document.getElementById("wp-imp-text").value = txt;
            payload = /\.csv$/i.test(file.name)
              ? { filename: sourceFilename, csv_text: txt, auto_intensity: autoInt }
              : { filename: sourceFilename, text: txt, auto_intensity: autoInt };
          }
          const resp = await api("/api/workout-plans/parse-import", { method: "POST", body: JSON.stringify(payload) });
          parsedItems = resp.items || [];
          rawExtracted = resp.extracted_text || "";
          sourceKind = resp.source_kind || "text";
          if (rawExtracted && sourceKind === "pdf") {
            document.getElementById("wp-imp-text").value = rawExtracted;
          }
          drawPreview(resp.note || "");
        } catch (err) {
          toast(err.message || "Could not parse file.", true);
        }
      };

      document.getElementById("btn-wp-parse").onclick = async () => {
        const txt = document.getElementById("wp-imp-text").value || "";
        const autoInt = Boolean(document.getElementById("wp-imp-autoint")?.checked);
        const isCsv = /^[^,\n]+,[^,\n]+,/.test(txt.trim().split("\n")[0] || "");
        try {
          const resp = await api("/api/workout-plans/parse-import", {
            method: "POST",
            body: JSON.stringify(isCsv ? { filename: sourceFilename, csv_text: txt, auto_intensity: autoInt } : { filename: sourceFilename, text: txt, auto_intensity: autoInt }),
          });
          parsedItems = resp.items || [];
          rawExtracted = resp.extracted_text || txt;
          if (!sourceKind || sourceKind === "text") sourceKind = resp.source_kind || "text";
          drawPreview(resp.note || "");
        } catch (err) {
          toast(err.message, true);
        }
      };

      document.getElementById("wp-imp-form").onsubmit = async (e) => {
        e.preventDefault();
        const f = e.target;
        const autoInt = Boolean(document.getElementById("wp-imp-autoint")?.checked);
        const fallbackTxt = document.getElementById("wp-imp-text").value || "";
        const keepPdf = Boolean(document.getElementById("wp-imp-keeppdf")?.checked && pdfBase64 && pdfBase64.length <= 3_600_000);
        try {
          const res = await api("/api/workout-plans", {
            method: "POST",
            body: JSON.stringify({
              name: f.name.value.trim(),
              schedule_days: f.schedule_days.value.trim(),
              workout_type: "strength",
              intensity_mode: autoInt ? "rpe" : "",
              auto_intensity: autoInt,
              source_kind: sourceKind,
              source_filename: sourceFilename,
              raw_import_text: rawExtracted || fallbackTxt,
              source_pdf_base64: keepPdf ? pdfBase64 : "",
              items: parsedItems,
            }),
          });
          if (res.plan && res.plan.id) { state.wpSelectedId = res.plan.id; if (keepPdf) state.wpShowPdf = true; }
          closeModal();
          toast(`Saved plan with ${parsedItems.length} exercise(s)!`);
          renderCurrentView();
        } catch (err) {
          toast(err.message, true);
        }
      };
    };

    const openItemModal = (existing = null) => {
      if (!sel) return;
      const it = existing || { day_label: (sel.day_labels && sel.day_labels[0]) || "Day 1", workout_type: sel.workout_type || "strength", sets: 3, reps: "10" };
      openModal(existing ? "Edit Exercise" : "Add Exercise to Plan", `
        <form id="wp-item-form" class="form-grid">
          <div class="form-field"><label>Day / Split Label</label><input name="day_label" value="${esc(it.day_label || "Day 1")}" placeholder="Monday / Push Day" /></div>
          <div class="form-field"><label>Type</label><select name="workout_type">${TYPES.map((t) => `<option value="${t}" ${(it.workout_type || "strength") === t ? "selected" : ""}>${t[0].toUpperCase() + t.slice(1)}</option>`).join("")}</select></div>
          <div class="form-field full"><label>Exercise / Movement</label><input name="exercise" required value="${esc(it.exercise || "")}" placeholder="e.g. Goblet Squat, Incline Walk" /></div>
          <div class="form-field"><label>Sets</label><input type="number" name="sets" value="${it.sets || ""}" /></div>
          <div class="form-field"><label>Reps (or 45s / AMRAP)</label><input name="reps" value="${esc(it.reps || "")}" placeholder="8-12" /></div>
          <div class="form-field"><label>Duration (mins, opt.)</label><input type="number" step="0.5" name="duration_mins" value="${it.duration_mins || ""}" /></div>
          <div class="form-field"><label>Rest (seconds, opt.)</label><input type="number" name="rest_sec" value="${it.rest_sec || ""}" placeholder="60" /></div>
          <div class="form-field"><label>Target Weight (opt.)</label><input name="target_weight" value="${esc(it.target_weight || "")}" placeholder="e.g. 135 lb / BW" /></div>
          <div class="form-field"><label>Intensity Scale (Exp., opt.)</label><input name="intensity_scale" value="${esc(it.intensity_scale || "")}" placeholder="Auto if blank (e.g. RPE 8)" /></div>
          <div class="form-field full"><label>Notes</label><input name="notes" value="${esc(it.notes || "")}" /></div>
          <div class="modal-actions full">
            <button type="button" class="btn btn-ghost" id="wpi-cancel">Cancel</button>
            <button type="submit" class="btn btn-primary">${existing ? "Save" : "Add"}</button>
          </div>
        </form>
      `, true, { skipAutoMode: true });
      document.getElementById("wpi-cancel").onclick = closeModal;
      document.getElementById("wp-item-form").onsubmit = async (e) => {
        e.preventDefault();
        const f = e.target;
        await api(`/api/workout-plans/${sel.id}/items`, {
          method: "POST",
          body: JSON.stringify({
            id: existing ? existing.id : undefined,
            day_label: f.day_label.value.trim(),
            workout_type: f.workout_type.value,
            exercise: f.exercise.value.trim(),
            sets: Number(f.sets.value || 0),
            reps: f.reps.value.trim(),
            duration_mins: Number(f.duration_mins.value || 0),
            rest_sec: Number(f.rest_sec.value || 0),
            target_weight: f.target_weight.value.trim(),
            intensity_scale: f.intensity_scale.value.trim(),
            notes: f.notes.value.trim(),
          }),
        });
        closeModal();
        toast(existing ? "Exercise updated!" : "Exercise added!");
        renderCurrentView();
      };
    };

    // Unique ids: the empty-state card has its own "-empty" copies of the header buttons.
    ["btn-wp-new", "btn-wp-new-empty"].forEach((id) => {
      const b = document.getElementById(id);
      if (b) b.onclick = () => openPlanModal(null);
    });
    const pdfFrame = document.getElementById("wp-pdf-frame");
    if (pdfFrame && sel && sel.source_pdf_base64) {
      try { pdfFrame.src = _b64ToPdfBlobUrl(sel.source_pdf_base64); } catch {}
    }
    const togPdfBtn = document.getElementById("btn-wp-toggle-pdf");
    if (togPdfBtn) togPdfBtn.onclick = () => { state.wpShowPdf = !state.wpShowPdf; renderCurrentView(); };
    const dlPdfBtn = document.getElementById("btn-wp-dl-pdf");
    if (dlPdfBtn && sel && sel.source_pdf_base64) dlPdfBtn.onclick = () => {
      const url = _b64ToPdfBlobUrl(sel.source_pdf_base64);
      const a = document.createElement("a");
      a.href = url;
      a.download = sel.source_filename || "workout-plan.pdf";
      a.click();
    };
    const rmPdfBtn = document.getElementById("btn-wp-rm-pdf");
    if (rmPdfBtn && sel) rmPdfBtn.onclick = async () => {
      if (!confirm("Remove attached PDF file to free sync space? (Parsed exercises and reference text stay saved!)")) return;
      await api("/api/workout-plans", { method: "POST", body: JSON.stringify({ ...sel, source_pdf_base64: "" }) });
      state.wpShowPdf = false;
      toast("Attached PDF removed.");
      renderCurrentView();
    };
    ["btn-wp-import", "btn-wp-import-empty"].forEach((id) => {
      const b = document.getElementById(id);
      if (b) b.onclick = openImportModal;
    });
    const editBtn = document.getElementById("btn-wp-edit");
    if (editBtn && sel) editBtn.onclick = () => openPlanModal(sel);
    const addItBtn = document.getElementById("btn-wp-add-item");
    if (addItBtn && sel) addItBtn.onclick = () => openItemModal(null);
    const delBtn = document.getElementById("btn-wp-del");
    if (delBtn && sel) delBtn.onclick = async () => {
      if (!confirm(`Delete workout plan "${sel.name}"?`)) return;
      await api(`/api/workout-plans/${sel.id}/delete`, { method: "POST", body: "{}" });
      state.wpSelectedId = null;
      toast("Workout plan deleted.");
      renderCurrentView();
    };
    const rtBtn = document.getElementById("btn-wp-assign-rt");
    if (rtBtn && sel) rtBtn.onclick = () => {
      openModal("🔁 Assign Plan to Routine / Schedule", `
        <form id="wp-rt-form" class="form-grid">
          <div class="form-field"><label>Time of Day</label><select name="time_of_day"><option value="morning">Morning</option><option value="afternoon">Afternoon</option><option value="evening">Evening</option><option value="anytime">Anytime</option></select></div>
          <div class="form-field"><label>Scheduled Time (optional)</label><input type="time" name="scheduled_time" value="${esc((sel.routine && sel.routine.scheduled_time) || "")}" /></div>
          <div class="form-field full muted" style="font-size:12px">Creates or updates a <strong>fitness Routine</strong> using your plan's scheduled days and exercises so it appears in <strong>Routines</strong> and <strong>Daily Check-In</strong>!</div>
          <div class="modal-actions full">
            <button type="button" class="btn btn-ghost" id="wprt-cancel">Cancel</button>
            <button type="submit" class="btn btn-primary">Assign to Routine</button>
          </div>
        </form>
      `, false, { skipAutoMode: true });
      document.getElementById("wprt-cancel").onclick = closeModal;
      document.getElementById("wp-rt-form").onsubmit = async (e) => {
        e.preventDefault();
        const f = e.target;
        const r = await api(`/api/workout-plans/${sel.id}/assign-routine`, {
          method: "POST",
          body: JSON.stringify({ time_of_day: f.time_of_day.value, scheduled_time: f.scheduled_time.value }),
        });
        closeModal();
        toast(`Assigned to Routine (${r.steps_added} steps)!`);
        renderCurrentView();
      };
    };

    document.querySelectorAll("[data-wp-edit-item]").forEach((b) => {
      b.onclick = () => {
        const hit = (sel && sel.items || []).find((x) => String(x.id) === b.dataset.wpEditItem);
        if (hit) openItemModal(hit);
      };
    });
    document.querySelectorAll("[data-wp-del-item]").forEach((b) => {
      b.onclick = async () => {
        await api(`/api/workout-plans/items/${b.dataset.wpDelItem}/delete`, { method: "POST", body: "{}" });
        toast("Exercise removed.");
        renderCurrentView();
      };
    });
    document.querySelectorAll("[data-wp-log-day]").forEach((b) => {
      b.onclick = async () => {
        const res = await api(`/api/workout-plans/${sel.id}/log-day`, {
          method: "POST",
          body: JSON.stringify({ day_label: b.dataset.wpLogDay }),
        });
        toast(`Logged "${res.title}" to Workouts! 💪`);
      };
    });
  }

  window.LifeLedgerWorkoutPlans = { renderView, wireEvents };
})();
