/* LifeLedger Stylized Semester Prep Wizard & Full Syllabus Importer (Desktop)
 *
 * Exports `window.LifeLedgerSchoolWizard`:
 *   - openSemesterWizard({ api, toast, openModal, closeModal, state, onDone, prefillTerm })
 *   - openSyllabusImporterModal({ api, toast, openModal, closeModal, state, onDone, semesterId, courseId })
 *   - openSemesterNotifySettingsModal({ api, toast, openModal, closeModal, state, onDone })
 */
(function (global) {
  "use strict";

  const esc = (s) =>
    String(s ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");

  const TERM_DEFAULTS = {
    Spring: { start: "01-13", end: "05-08" },
    Summer: { start: "05-18", end: "08-07" },
    Fall: { start: "08-24", end: "12-12" },
    Winter: { start: "01-05", end: "01-24" },
  };

  function guessTerm(today = new Date()) {
    const m = today.getMonth() + 1;
    const y = today.getFullYear();
    if (m <= 2) return { term: "Spring", year: y };
    if (m <= 5) return { term: "Summer", year: y };
    if (m <= 9) return { term: "Fall", year: y };
    return { term: "Spring", year: y + 1 };
  }

  function fileToBase64(file) {
    return new Promise((resolve, reject) => {
      const fr = new FileReader();
      fr.onload = () => resolve(String(fr.result || ""));
      fr.onerror = () => reject(new Error("Could not read file."));
      fr.readAsDataURL(file);
    });
  }

  function renderStepper(step) {
    const steps = [
      ["1", "Term & Dates", "📅"],
      ["2", "Add Classes", "📚"],
      ["3", "Syllabi & Due Dates", "📄"],
      ["4", "Alerts & Launch", "🚀"],
    ];
    return `<div class="swz-stepper">
      ${steps.map(([num, lbl, ico], idx) => {
        const i = idx + 1;
        const cls = i === step ? "active" : i < step ? "done" : "";
        return `<button type="button" class="swz-step ${cls}" data-swz-jump="${i}">
          <span class="swz-step-num">${i < step ? "✓" : ico}</span>
          <span class="swz-step-lbl">${lbl}</span>
        </button>`;
      }).join("")}
    </div>`;
  }

  function assignmentRowsHtml(items, prefix) {
    if (!items.length) {
      return `<div class="muted" style="font-size:12px;padding:10px;text-align:center">No assignments yet — drop a syllabus above or click <strong>+ Add Row</strong>.</div>`;
    }
    const types = ["homework", "exam", "quiz", "project", "paper", "lab", "reading", "discussion"];
    return `<div class="table-wrap" style="max-height:260px;overflow:auto;border:1px solid var(--border-subtle);border-radius:10px">
      <table class="swz-tbl">
        <thead><tr><th style="width:28px"></th><th>Assignment Title</th><th>Type</th><th>Due Date</th><th>Time</th><th class="right">% Wt</th><th style="width:28px"></th></tr></thead>
        <tbody>
          ${items.map((it, idx) => `<tr>
            <td><input type="checkbox" ${it.selected !== false ? "checked" : ""} data-${prefix}-sel="${idx}" /></td>
            <td><input type="text" value="${esc(it.title || "")}" data-${prefix}-fld="${idx}|title" class="swz-inp" /></td>
            <td><select data-${prefix}-fld="${idx}|assignment_type" class="swz-inp">${types.map((t) => `<option value="${t}" ${(it.assignment_type || "homework") === t ? "selected" : ""}>${t}</option>`).join("")}</select></td>
            <td><input type="date" value="${esc(it.due_date || "")}" data-${prefix}-fld="${idx}|due_date" class="swz-inp" /></td>
            <td><input type="time" value="${esc(it.due_time || "")}" data-${prefix}-fld="${idx}|due_time" class="swz-inp" /></td>
            <td class="right"><input type="number" step="0.5" min="0" max="100" value="${it.weight_pct != null ? esc(it.weight_pct) : ""}" data-${prefix}-fld="${idx}|weight_pct" class="swz-inp" style="width:58px;text-align:right" /></td>
            <td><button type="button" class="link-btn danger" data-${prefix}-del="${idx}">×</button></td>
          </tr>`).join("")}
        </tbody>
      </table>
    </div>`;
  }

  function bindAssignmentTable(items, prefix, rerender) {
    document.querySelectorAll(`[data-${prefix}-sel]`).forEach((cb) => {
      cb.onchange = () => { items[Number(cb.dataset[`${prefix}Sel`])].selected = cb.checked; };
    });
    document.querySelectorAll(`[data-${prefix}-fld]`).forEach((inp) => {
      inp.onchange = () => {
        const [idxS, fld] = inp.dataset[`${prefix}Fld`].split("|");
        const it = items[Number(idxS)];
        if (!it) return;
        it[fld] = fld === "weight_pct" ? (inp.value === "" ? null : Number(inp.value)) : inp.value;
      };
    });
    document.querySelectorAll(`[data-${prefix}-del]`).forEach((btn) => {
      btn.onclick = () => { items.splice(Number(btn.dataset[`${prefix}Del`]), 1); rerender(); };
    });
  }

  async function openSyllabusImporterModal(ctx) {
    const { api, toast, openModal, closeModal, state, onDone, semesterId = "", courseId = "" } = ctx;
    const schoolData = (state.lastData && state.lastData.school) || (await api("/api/school").catch(() => ({})));
    const semesters = schoolData.semesters || [];
    const defG = guessTerm();
    let selSemId = String(semesterId || (semesters[0] && semesters[0].id) || "");
    let selCourseId = String(courseId || "");
    let courseMeta = { code: "", name: "", credits: 3, instructor: "", email: "", room: "", schedule: "", office_hours: "", book_cost: 0 };
    let gradeWeights = [];
    let items = [];
    let warnings = [];
    let pasteText = "";
    let busy = false;
    let allowDups = false;

    const curCourses = () => {
      const s = semesters.find((x) => String(x.id) === String(selSemId));
      return (s && s.courses) || [];
    };

    const runParse = async (fileObj = null) => {
      busy = true;
      render();
      try {
        const sem = semesters.find((x) => String(x.id) === String(selSemId));
        const payload = {
          text: pasteText,
          default_year: (sem && sem.year) || defG.year,
          term: (sem && sem.term) || defG.term,
          start_date: (sem && sem.start_date) || "",
        };
        if (fileObj) {
          payload.filename = fileObj.name;
          payload.data_b64 = await fileToBase64(fileObj);
        }
        const res = await api("/api/school/syllabus/parse", { method: "POST", body: JSON.stringify(payload) });
        if (res.course) {
          courseMeta = Object.assign({}, courseMeta, Object.fromEntries(Object.entries(res.course).filter(([, v]) => v !== "" && v !== null && v !== 0)));
          if (!courseMeta.credits) courseMeta.credits = 3;
        }
        gradeWeights = Array.isArray(res.grade_weights) ? res.grade_weights : [];
        items = (res.items || []).map((x) => Object.assign({ selected: true }, x));
        warnings = Array.isArray(res.warnings) ? res.warnings : [];
        if (items.length) toast(`Detected ${items.length} assignment(s) from syllabus ✓`);
        else toast("Parsed syllabus — review or add items manually.");
      } catch (err) {
        toast(err.message || "Could not parse syllabus.", true);
      } finally {
        busy = false;
        render();
      }
    };

    const render = () => {
      const courses = curCourses();
      const html = `
        <div class="swz-hero">
          <div class="swz-hero-ico">📄</div>
          <div>
            <div class="swz-hero-title">Full Syllabus Importer</div>
            <div class="swz-hero-sub">Drop a <strong>PDF, Canvas .ICS, CSV, TXT, or MD</strong> syllabus — or paste raw text. Auto-extracts course info, grade weights, exams, homework &amp; due dates!</div>
          </div>
        </div>
        <div class="grid g-2 mb-12" style="gap:10px">
          <div class="form-field">
            <label>Target Semester</label>
            <select id="syi-sem">
              ${semesters.map((s) => `<option value="${s.id}" ${String(selSemId) === String(s.id) ? "selected" : ""}>${esc(s.name)}</option>`).join("")}
              <option value="__new__" ${selSemId === "__new__" || !semesters.length ? "selected" : ""}>+ Create ${esc(defG.term)} ${defG.year} Semester</option>
            </select>
          </div>
          <div class="form-field">
            <label>Target Class</label>
            <select id="syi-course">
              <option value="">+ Auto-create / Match by Course Code</option>
              ${courses.map((c) => `<option value="${c.id}" ${String(selCourseId) === String(c.id) ? "selected" : ""}>${esc((c.code ? c.code + " — " : "") + c.name)}</option>`).join("")}
            </select>
          </div>
        </div>
        <div class="swz-dropzone mb-12" id="syi-drop">
          <div style="font-size:24px;margin-bottom:4px">⇪</div>
          <div style="font-weight:700">${busy ? "Parsing syllabus…" : "Drop syllabus file here, or click to browse"}</div>
          <div class="muted" style="font-size:11.5px;margin-top:2px">Supports <code>.pdf</code>, <code>.ics</code> (Canvas/Blackboard/D2L), <code>.csv</code>, <code>.txt</code>, <code>.md</code></div>
          <input type="file" id="syi-file" accept=".pdf,.ics,.csv,.txt,.md,text/plain,text/csv,application/pdf,text/calendar" class="hidden" />
        </div>
        <div class="form-field mb-12">
          <label>Or paste syllabus text / course schedule</label>
          <textarea id="syi-text" rows="3" placeholder="Paste your syllabus header, grading breakdown, or schedule table here…">${esc(pasteText)}</textarea>
          <div style="display:flex;justify-content:flex-end;margin-top:6px">
            <button type="button" class="btn btn-ghost btn-sm" id="btn-syi-parse" ${busy ? "disabled" : ""}>${busy ? "Parsing…" : "✨ Extract from Text"}</button>
          </div>
        </div>
        ${warnings.length ? `<div class="vault-security-banner warn mb-12" style="margin-top:0"><span>ℹ️</span><div>${warnings.map(esc).join("<br/>")}</div></div>` : ""}
        <div class="grid g-4 mb-12" style="gap:8px">
          <div class="form-field"><label>Course Code</label><input id="syi-code" value="${esc(courseMeta.code || "")}" placeholder="CS 101" /></div>
          <div class="form-field" style="grid-column:span 2"><label>Course Name</label><input id="syi-name" value="${esc(courseMeta.name || "")}" placeholder="Intro to Computer Science" /></div>
          <div class="form-field"><label>Credits</label><input type="number" step="0.5" id="syi-credits" value="${esc(courseMeta.credits ?? 3)}" /></div>
        </div>
        ${gradeWeights.length ? `<div class="mb-12" style="display:flex;flex-wrap:wrap;gap:6px;align-items:center"><span class="muted" style="font-size:11.5px;font-weight:700">Grades:</span>${gradeWeights.map((g) => `<span class="badge badge-blue">${esc(g.label)}: ${esc(g.weight_pct)}%</span>`).join("")}</div>` : ""}
        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px;flex-wrap:wrap;gap:8px">
          <div style="font-weight:700;font-size:13px">Detected Assignments (${items.filter((x) => x.selected !== false).length}/${items.length} selected)</div>
          <div style="display:flex;gap:8px;align-items:center">
            <label class="checkbox-row" style="font-size:11.5px"><input type="checkbox" id="syi-dups" ${allowDups ? "checked" : ""} /> Allow duplicates</label>
            <button type="button" class="btn btn-ghost btn-sm" id="btn-syi-addrow">+ Add Row</button>
          </div>
        </div>
        ${assignmentRowsHtml(items, "syi")}
        <div class="modal-actions mt-12">
          <button type="button" class="btn btn-ghost" id="btn-syi-cancel">Cancel</button>
          <button type="button" class="btn btn-primary" id="btn-syi-commit">✓ Import Course &amp; ${items.filter((x) => x.selected !== false).length} Assignment(s)</button>
        </div>
      `;
      openModal("📄 Full Syllabus Importer", html, true, { skipAutoMode: true, skipDraft: true });
      const semEl = document.getElementById("syi-sem");
      if (semEl) semEl.onchange = () => { selSemId = semEl.value; selCourseId = ""; render(); };
      const crEl = document.getElementById("syi-course");
      if (crEl) crEl.onchange = () => { selCourseId = crEl.value; };
      const txtEl = document.getElementById("syi-text");
      if (txtEl) txtEl.oninput = () => { pasteText = txtEl.value; };
      document.getElementById("syi-code").oninput = (e) => { courseMeta.code = e.target.value; };
      document.getElementById("syi-name").oninput = (e) => { courseMeta.name = e.target.value; };
      document.getElementById("syi-credits").oninput = (e) => { courseMeta.credits = Number(e.target.value || 3); };
      document.getElementById("syi-dups").onchange = (e) => { allowDups = e.target.checked; };
      document.getElementById("btn-syi-parse").onclick = () => runParse(null);
      document.getElementById("btn-syi-addrow").onclick = () => { items.push({ selected: true, title: "New Assignment", assignment_type: "homework", priority: "medium", due_date: "", due_time: "23:59", weight_pct: null }); render(); };
      document.getElementById("btn-syi-cancel").onclick = closeModal;

      const drop = document.getElementById("syi-drop");
      const fi = document.getElementById("syi-file");
      if (drop && fi) {
        drop.onclick = () => fi.click();
        fi.onchange = () => { if (fi.files && fi.files[0]) runParse(fi.files[0]); };
        drop.ondragover = (e) => { e.preventDefault(); drop.classList.add("dragover"); };
        drop.ondragleave = () => drop.classList.remove("dragover");
        drop.ondrop = (e) => { e.preventDefault(); drop.classList.remove("dragover"); if (e.dataTransfer.files && e.dataTransfer.files[0]) runParse(e.dataTransfer.files[0]); };
      }
      bindAssignmentTable(items, "syi", render);

      document.getElementById("btn-syi-commit").onclick = async () => {
        try {
          const payload = {
            semester_id: selSemId && selSemId !== "__new__" ? Number(selSemId) : null,
            new_semester: (!selSemId || selSemId === "__new__") ? { term: defG.term, year: defG.year, name: `${defG.term} ${defG.year}`, status: "active" } : null,
            allow_duplicates: allowDups,
            courses: [{
              course_id: selCourseId ? Number(selCourseId) : null,
              course: courseMeta,
              grade_weights: gradeWeights,
              items: items.filter((x) => x.selected !== false),
            }],
          };
          const res = await api("/api/school/syllabus/import", { method: "POST", body: JSON.stringify(payload) });
          closeModal();
          toast(`Imported ${res.courses_created} new class(es) & ${res.assignments_added} assignment(s) ✓${res.assignments_skipped ? ` (${res.assignments_skipped} duplicate skipped)` : ""}`);
          if (onDone) await onDone();
        } catch (err) {
          toast(err.message || "Import failed.", true);
        }
      };
    };
    render();
  }

  async function openSemesterNotifySettingsModal(ctx) {
    const { api, toast, openModal, closeModal, state, onDone } = ctx;
    const st = (state.meta && state.meta.settings) || {};
    const status = await api("/api/school/semester-notify-status").catch(() => ({ term_dates: TERM_DEFAULTS }));
    const td = status.term_dates || TERM_DEFAULTS;
    const html = `
      <div class="swz-hero">
        <div class="swz-hero-ico">🔔</div>
        <div>
          <div class="swz-hero-title">Beginning-of-Semester Alerts</div>
          <div class="swz-hero-sub">Get a friendly nudge before each term begins to add classes, import syllabi, and prep deadlines. Customizable or disable anytime!</div>
        </div>
      </div>
      <form id="sem-notify-form" style="display:flex;flex-direction:column;gap:12px">
        <label class="checkbox-row" style="font-size:13.5px;font-weight:700"><input type="checkbox" name="enabled" ${st.school_sem_notify_enabled !== "false" ? "checked" : ""} /> Enable automatic beginning-of-semester prep notifications</label>
        <div class="grid g-2" style="gap:10px">
          <div class="form-field">
            <label>Notify How Many Days Before Start?</label>
            <select name="days_before">
              ${[3, 7, 14, 21, 30, 45].map((d) => `<option value="${d}" ${String(st.school_sem_notify_days_before || "14") === String(d) ? "selected" : ""}>${d} days before</option>`).join("")}
            </select>
          </div>
          <div class="form-field">
            <label>Preferred Alert Time</label>
            <input type="time" name="notify_time" value="${esc(st.school_sem_notify_time || "09:00")}" />
          </div>
        </div>
        <div class="muted" style="font-size:11.5px;font-weight:700;margin-top:4px">Default Term Start Dates (MM-DD) — used if no planned semester exists yet:</div>
        <div class="grid g-4" style="gap:8px">
          ${["Spring", "Summer", "Fall", "Winter"].map((t) => `<div class="form-field"><label>${t}</label><input type="text" name="dt_${t}" value="${esc(td[t] || TERM_DEFAULTS[t])}" placeholder="MM-DD" /></div>`).join("")}
        </div>
        <div class="modal-actions">
          <button type="button" class="btn btn-ghost" id="btn-snt-cancel">Cancel</button>
          <button type="submit" class="btn btn-primary">Save Notification Settings</button>
        </div>
      </form>`;
    openModal("🔔 Semester Prep Notifications", html, false, { skipAutoMode: true, skipDraft: true });
    document.getElementById("btn-snt-cancel").onclick = closeModal;
    document.getElementById("sem-notify-form").onsubmit = async (e) => {
      e.preventDefault();
      const f = e.target;
      const customDates = {};
      ["Spring", "Summer", "Fall", "Winter"].forEach((t) => {
        const val = String(f[`dt_${t}`].value || "").trim();
        if (/^\d{2}-\d{2}$/.test(val)) customDates[t] = val;
      });
      const patch = {
        school_sem_notify_enabled: f.enabled.checked ? "true" : "false",
        school_sem_notify_days_before: String(f.days_before.value || "14"),
        school_sem_notify_time: String(f.notify_time.value || "09:00"),
        school_sem_notify_dates_json: JSON.stringify(customDates),
        school_sem_notify_dismissed: "",
      };
      try {
        state.meta.settings = await api("/api/settings", { method: "PUT", body: JSON.stringify(patch) });
        closeModal();
        toast(f.enabled.checked ? "Semester prep notifications saved ✓" : "Semester prep notifications disabled.");
        if (onDone) await onDone();
      } catch (err) { toast(err.message, true); }
    };
  }

  async function openSemesterWizard(ctx) {
    const { api, toast, openModal, closeModal, state, onDone, prefillTerm = null } = ctx;
    const st = (state.meta && state.meta.settings) || {};
    const schoolData = (state.lastData && state.lastData.school) || (await api("/api/school").catch(() => ({})));
    const existingSems = schoolData.semesters || [];
    const g = prefillTerm ? { term: prefillTerm.term || "Fall", year: prefillTerm.year || new Date().getFullYear() } : guessTerm();
    const defDates = TERM_DEFAULTS[g.term] || TERM_DEFAULTS.Fall;

    let step = 1;
    let useExistingId = prefillTerm && prefillTerm.semester_id ? String(prefillTerm.semester_id) : "";
    const sem = {
      term: g.term,
      year: g.year,
      name: `${g.term} ${g.year}`,
      school_name: (existingSems[0] && existingSems[0].school_name) || "",
      status: "active",
      start_date: (prefillTerm && prefillTerm.start_date) || `${g.year}-${defDates.start}`,
      end_date: `${g.year}-${defDates.end}`,
      payment_due_date: "",
      notes: "",
    };
    const classes = [
      { code: "", name: "", credits: 3, book_cost: 0, instructor: "", room: "", schedule: "", grade_weights: [], items: [] },
    ];
    let activeClassIdx = 0;
    let sylBusy = false;
    let sylPaste = "";
    const notif = {
      enabled: st.school_sem_notify_enabled !== "false",
      days_before: String(st.school_sem_notify_days_before || "14"),
      time: String(st.school_sem_notify_time || "09:00"),
      add_kickoff_rem: true,
      add_payment_rem: true,
      add_weekly_review: true,
    };

    const parseSyllabusIntoClass = async (fileObj = null) => {
      const cls = classes[activeClassIdx];
      if (!cls) return;
      sylBusy = true;
      render();
      try {
        const payload = { text: sylPaste, default_year: sem.year, term: sem.term, start_date: sem.start_date };
        if (fileObj) { payload.filename = fileObj.name; payload.data_b64 = await fileToBase64(fileObj); }
        const res = await api("/api/school/syllabus/parse", { method: "POST", body: JSON.stringify(payload) });
        if (res.course) {
          if (res.course.code && !cls.code) cls.code = res.course.code;
          if (res.course.name && !cls.name) cls.name = res.course.name;
          if (res.course.credits) cls.credits = res.course.credits;
          if (res.course.instructor) cls.instructor = res.course.instructor;
          if (res.course.room) cls.room = res.course.room;
          if (res.course.schedule) {
            cls.schedule = res.course.schedule;
            const p = parseScheduleToFields(res.course.schedule);
            if (p.meeting_days && !cls.meeting_days) cls.meeting_days = p.meeting_days;
            if (p.start_time && !cls.start_time) cls.start_time = p.start_time;
            if (p.end_time && !cls.end_time) cls.end_time = p.end_time;
            if (p.is_online) cls.is_online = true;
          }
          if (res.course.book_cost) cls.book_cost = res.course.book_cost;
        }
        cls.grade_weights = Array.isArray(res.grade_weights) ? res.grade_weights : [];
        cls.items = (res.items || []).map((x) => Object.assign({ selected: true }, x));
        sylPaste = "";
        toast(`Parsed ${cls.items.length} assignment(s) for ${cls.code || cls.name || "class"} ✓`);
      } catch (err) {
        toast(err.message || "Syllabus parse error.", true);
      } finally {
        sylBusy = false;
        render();
      }
    };

    let _lastRenderedStep = 0;
    const render = () => {
      const totCr = classes.reduce((a, c) => a + (Number(c.credits) || 0), 0);
      const totBooks = classes.reduce((a, c) => a + (Number(c.book_cost) || 0), 0);
      const totAssign = classes.reduce((a, c) => a + (c.items || []).filter((x) => x.selected !== false).length, 0);
      const curCls = classes[activeClassIdx] || classes[0];

      let body = "";
      if (step === 1) {
        body = `
          <div class="form-field mb-12">
            <label>Set up a new semester or add to an existing one</label>
            <select id="swz-existing-sem">
              <option value="" ${!useExistingId ? "selected" : ""}>✨ Create New Semester (${esc(sem.term)} ${esc(sem.year)})</option>
              ${existingSems.map((s) => `<option value="${s.id}" ${String(useExistingId) === String(s.id) ? "selected" : ""}>Add classes to: ${esc(s.name)} (${s.courses ? s.courses.length : 0} classes)</option>`).join("")}
            </select>
          </div>
          ${!useExistingId ? `
            <div class="grid g-2 mb-12" style="gap:10px">
              <div class="form-field"><label>Term</label>
                <select id="swz-term">${["Spring", "Summer", "Fall", "Winter"].map((t) => `<option value="${t}" ${sem.term === t ? "selected" : ""}>${t}</option>`).join("")}</select>
              </div>
              <div class="form-field"><label>Year</label><input type="number" id="swz-year" value="${esc(sem.year)}" /></div>
              <div class="form-field"><label>Display Name</label><input id="swz-name" value="${esc(sem.name)}" placeholder="Fall 2026" /></div>
              <div class="form-field"><label>School / College</label><input id="swz-school" value="${esc(sem.school_name)}" placeholder="Optional" /></div>
              <div class="form-field"><label>Start Date</label><input type="date" id="swz-start" value="${esc(sem.start_date)}" /></div>
              <div class="form-field"><label>End Date</label><input type="date" id="swz-end" value="${esc(sem.end_date)}" /></div>
              <div class="form-field"><label>Tuition Payment Due Date</label><input type="date" id="swz-paydue" value="${esc(sem.payment_due_date)}" /></div>
              <div class="form-field"><label>Status</label>
                <select id="swz-status"><option value="active" ${sem.status === "active" ? "selected" : ""}>Active (Current Term)</option><option value="planned" ${sem.status === "planned" ? "selected" : ""}>Planned (Upcoming)</option></select>
              </div>
            </div>
          ` : `<div class="vault-security-banner secure" style="margin-top:0"><span>✓</span><div>Classes, syllabi &amp; assignments will be added directly into your selected semester without duplicating it.</div></div>`}
        `;
      } else if (step === 2) {
        body = `
          <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px;flex-wrap:wrap;gap:8px">
            <div style="display:flex;gap:6px;flex-wrap:wrap">
              <span class="badge badge-blue">${classes.length} Class${classes.length === 1 ? "" : "es"}</span>
              <span class="badge badge-green">${totCr.toFixed(1)} Credits</span>
              <span class="badge badge-neutral">Books: $${totBooks.toFixed(0)}</span>
            </div>
            <button type="button" class="btn btn-primary btn-sm" id="btn-swz-add-cls">+ Add Class</button>
          </div>
          <div style="display:flex;flex-direction:column;gap:8px;max-height:330px;overflow-y:auto">
            ${classes.map((c, idx) => {
              const dSet = new Set(String(c.meeting_days || "").split(",").map((x) => x.trim()).filter(Boolean));
              const isOnl = Boolean(c.is_online);
              const fmtPreview = () => {
                if (isOnl) return "Online / Async — No fixed class time";
                if (!dSet.size) return "Pick days below to add this class to your Calendar";
                const dTxt = Array.from(dSet).join(", ");
                const tTxt = c.start_time ? `${fmtTime12(c.start_time)}${c.end_time ? ` – ${fmtTime12(c.end_time)}` : ""}` : "time not set";
                return `${dTxt} • ${tTxt} • Shows on Calendar ✓`;
              };
              return `<div class="swz-cls-card">
                <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px">
                  <strong style="font-size:12.5px">Class ${idx + 1}${c.code ? ` • ${esc(c.code)}` : ""}</strong>
                  ${classes.length > 1 ? `<button type="button" class="link-btn danger" data-swz-del-cls="${idx}">Remove</button>` : ""}
                </div>
                <div class="grid g-4" style="gap:8px">
                  <div class="form-field"><label>Code</label><input data-swz-cls="${idx}|code" value="${esc(c.code)}" placeholder="MATH 201" /></div>
                  <div class="form-field" style="grid-column:span 2"><label>Course Name</label><input data-swz-cls="${idx}|name" value="${esc(c.name)}" placeholder="Calculus II" /></div>
                  <div class="form-field"><label>Credits</label><input type="number" step="0.5" data-swz-cls="${idx}|credits" value="${esc(c.credits)}" /></div>
                  <div class="form-field"><label>Instructor</label><input data-swz-cls="${idx}|instructor" value="${esc(c.instructor)}" placeholder="Dr. Smith" /></div>
                  <div class="form-field"><label>Room / Link</label><input data-swz-cls="${idx}|room" value="${esc(c.room)}" placeholder="Hall 204" /></div>
                  <div class="form-field"><label>Books ($)</label><input type="number" step="1" data-swz-cls="${idx}|book_cost" value="${esc(c.book_cost || 0)}" /></div>
                  <div class="form-field" style="grid-column:1/-1;background:var(--surface-2);border:1px solid var(--border);border-radius:10px;padding:8px 10px">
                    <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;margin-bottom:6px">
                      <label style="margin:0;font-weight:700;font-size:11.5px">Class Schedule (Syncs to Calendar)</label>
                      <div style="display:flex;gap:5px;flex-wrap:wrap">
                        <button type="button" class="btn btn-ghost btn-sm" style="padding:2px 7px;font-size:10.5px" data-swz-sched-pre="${idx}|Mon,Wed,Fri">M/W/F</button>
                        <button type="button" class="btn btn-ghost btn-sm" style="padding:2px 7px;font-size:10.5px" data-swz-sched-pre="${idx}|Tue,Thu">Tu/Th</button>
                        <button type="button" class="btn ${isOnl ? "btn-primary" : "btn-ghost"} btn-sm" style="padding:2px 7px;font-size:10.5px" data-swz-online="${idx}">${isOnl ? "✓ Online / Async" : "Online / Async"}</button>
                      </div>
                    </div>
                    ${!isOnl ? `<div style="display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap">
                      <div style="display:flex;gap:4px;flex-wrap:wrap">
                        ${["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"].map((d) => `<button type="button" class="btn ${dSet.has(d) ? "btn-primary" : "btn-ghost"} btn-sm" style="padding:3px 8px;font-size:11px;min-width:40px" data-swz-day="${idx}|${d}">${d}</button>`).join("")}
                      </div>
                      <div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap">
                        <input type="time" data-swz-cls="${idx}|start_time" value="${esc(c.start_time || "")}" style="width:118px;padding:4px 7px;font-size:12px" title="Start time" />
                        <span class="muted" style="font-size:11.5px">to</span>
                        <input type="time" data-swz-cls="${idx}|end_time" value="${esc(c.end_time || "")}" style="width:118px;padding:4px 7px;font-size:12px" title="End time" />
                      </div>
                    </div>` : ""}
                    <div class="muted" style="font-size:11px;margin-top:5px">${esc(fmtPreview())}</div>
                  </div>
                </div>
              </div>`;
            }).join("")}
          </div>`;
      } else if (step === 3) {
        body = `
          <div style="display:flex;gap:6px;flex-wrap:wrap;margin-bottom:10px">
            ${classes.map((c, idx) => `<button type="button" class="btn ${idx === activeClassIdx ? "btn-primary" : "btn-ghost"} btn-sm" data-swz-pick-cls="${idx}">${esc(c.code || c.name || `Class ${idx + 1}`)} ${(c.items || []).length ? `(${c.items.length})` : ""}</button>`).join("")}
          </div>
          <div class="swz-dropzone mb-10" id="swz-syl-drop">
            <div style="font-weight:700">${sylBusy ? "Parsing syllabus…" : `Drop syllabus for ${esc(curCls.code || curCls.name || `Class ${activeClassIdx + 1}`)}`}</div>
            <div class="muted" style="font-size:11.5px">Supports <code>.pdf</code>, <code>.ics</code> (Canvas/Blackboard), <code>.csv</code>, <code>.txt</code>, <code>.md</code></div>
            <input type="file" id="swz-syl-file" accept=".pdf,.ics,.csv,.txt,.md,text/plain,text/csv,application/pdf,text/calendar" class="hidden" />
          </div>
          <div class="form-field mb-10">
            <textarea id="swz-syl-paste" rows="2" placeholder="Or paste syllabus text / schedule here and click Extract…">${esc(sylPaste)}</textarea>
            <div style="display:flex;justify-content:space-between;align-items:center;margin-top:6px">
              <button type="button" class="btn btn-ghost btn-sm" id="btn-swz-add-assign">+ Add Assignment Row</button>
              <button type="button" class="btn btn-ghost btn-sm" id="btn-swz-extract" ${sylBusy ? "disabled" : ""}>✨ Extract Syllabus</button>
            </div>
          </div>
          ${curCls.grade_weights && curCls.grade_weights.length ? `<div class="mb-8" style="display:flex;gap:6px;flex-wrap:wrap">${curCls.grade_weights.map((gw) => `<span class="badge badge-blue">${esc(gw.label)} ${esc(gw.weight_pct)}%</span>`).join("")}</div>` : ""}
          ${assignmentRowsHtml(curCls.items, "swz")}
        `;
      } else {
        body = `
          <div class="swz-summary-grid mb-12">
            <div class="swz-sum-tile"><span>Term</span><strong>${esc(useExistingId ? "Existing Term" : sem.name)}</strong></div>
            <div class="swz-sum-tile"><span>Classes</span><strong>${classes.filter((c) => c.name || c.code).length}</strong></div>
            <div class="swz-sum-tile"><span>Credits</span><strong>${totCr.toFixed(1)}</strong></div>
            <div class="swz-sum-tile"><span>Assignments</span><strong>${totAssign}</strong></div>
          </div>
          <div class="swz-cls-card mb-12">
            <div style="font-weight:700;font-size:13px;margin-bottom:8px">🔔 Beginning-of-Semester Notifications</div>
            <label class="checkbox-row mb-8"><input type="checkbox" id="swz-notif-en" ${notif.enabled ? "checked" : ""} /> <strong>Auto-notify me before future semesters begin</strong> (disable anytime in School settings)</label>
            <div class="grid g-2" style="gap:10px">
              <div class="form-field"><label>Lead Time</label>
                <select id="swz-notif-days">${[3, 7, 14, 21, 30].map((d) => `<option value="${d}" ${notif.days_before === String(d) ? "selected" : ""}>${d} days before term starts</option>`).join("")}</select>
              </div>
              <div class="form-field"><label>Alert Time</label><input type="time" id="swz-notif-time" value="${esc(notif.time)}" /></div>
            </div>
          </div>
          <div class="swz-cls-card">
            <div style="font-weight:700;font-size:13px;margin-bottom:8px">✨ Auto-Create Semester Prep Reminders</div>
            <div style="display:flex;flex-direction:column;gap:8px">
              <label class="checkbox-row"><input type="checkbox" id="swz-rem-kickoff" ${notif.add_kickoff_rem ? "checked" : ""} /> 📚 <strong>First Day Kickoff</strong> — check syllabi, textbooks &amp; room locations on start date</label>
              <label class="checkbox-row"><input type="checkbox" id="swz-rem-pay" ${notif.add_payment_rem ? "checked" : ""} /> 💳 <strong>Tuition / Payment Check</strong> — reminder 5 days before tuition due date</label>
              <label class="checkbox-row"><input type="checkbox" id="swz-rem-weekly" ${notif.add_weekly_review ? "checked" : ""} /> 🗓 <strong>Weekly Study Planning</strong> — recurring weekly check-in for upcoming deadlines</label>
            </div>
          </div>
        `;
      }

      const html = `
        <div class="swz-hero">
          <div class="swz-hero-ico">🎓</div>
          <div>
            <div class="swz-hero-title">Semester Prep Setup Wizard</div>
            <div class="swz-hero-sub">Set up your classes, import all your syllabi, and turn on smart start-of-semester alerts in minutes.</div>
          </div>
        </div>
        ${renderStepper(step)}
        <div class="swz-body">${body}</div>
        <div class="swz-footer">
          <button type="button" class="btn btn-ghost" id="btn-swz-prev">${step === 1 ? "Cancel" : "← Back"}</button>
          <div style="display:flex;gap:8px">
            ${step < 4
              ? `<button type="button" class="btn btn-primary" id="btn-swz-next">Continue →</button>`
              : `<button type="button" class="btn btn-primary" id="btn-swz-launch">🚀 Launch Semester</button>`}
          </div>
        </div>`;
      // Keep the scroll position when a click only changes something inside the current step (weekday pills, toggles, ...).
      const _root = () => document.getElementById("modal-body") && (document.getElementById("modal-body").closest(".modal, #modal, .modal-overlay") || document.getElementById("modal-body").parentElement);
      const _r0 = _root();
      const _saved = [];
      if (_r0 && _lastRenderedStep === step) _r0.querySelectorAll("*").forEach((el, n) => { if (el.scrollTop > 0) _saved.push([n, el.scrollTop]); });
      const _mb0 = document.getElementById("modal-body");
      const _mbTop = _mb0 && _lastRenderedStep === step ? _mb0.scrollTop : 0;
      _lastRenderedStep = step;
      openModal("🎓 Semester Setup Wizard", html, true, { skipAutoMode: true, skipDraft: true });
      const _r1 = _root();
      if (_r1) { const all = _r1.querySelectorAll("*"); _saved.forEach(([n, top]) => { if (all[n]) all[n].scrollTop = top; }); }
      if (_mbTop > 0) { const mb2 = document.getElementById("modal-body"); if (mb2) mb2.scrollTop = _mbTop; }

      document.querySelectorAll("[data-swz-jump]").forEach((b) => {
        b.onclick = () => { step = Number(b.dataset.swzJump); render(); };
      });
      document.getElementById("btn-swz-prev").onclick = () => { if (step === 1) closeModal(); else { step -= 1; render(); } };
      const nxt = document.getElementById("btn-swz-next");
      if (nxt) nxt.onclick = () => { step += 1; render(); };

      if (step === 1) {
        document.getElementById("swz-existing-sem").onchange = (e) => { useExistingId = e.target.value; render(); };
        if (!useExistingId) {
          document.getElementById("swz-term").onchange = (e) => {
            sem.term = e.target.value;
            sem.name = `${sem.term} ${sem.year}`;
            const dd = TERM_DEFAULTS[sem.term] || TERM_DEFAULTS.Fall;
            sem.start_date = `${sem.year}-${dd.start}`;
            sem.end_date = `${sem.year}-${dd.end}`;
            render();
          };
          document.getElementById("swz-year").oninput = (e) => { sem.year = Number(e.target.value || sem.year); sem.name = `${sem.term} ${sem.year}`; };
          document.getElementById("swz-name").oninput = (e) => { sem.name = e.target.value; };
          document.getElementById("swz-school").oninput = (e) => { sem.school_name = e.target.value; };
          document.getElementById("swz-start").onchange = (e) => { sem.start_date = e.target.value; };
          document.getElementById("swz-end").onchange = (e) => { sem.end_date = e.target.value; };
          document.getElementById("swz-paydue").onchange = (e) => { sem.payment_due_date = e.target.value; };
          document.getElementById("swz-status").onchange = (e) => { sem.status = e.target.value; };
        }
      } else if (step === 2) {
        document.getElementById("btn-swz-add-cls").onclick = () => {
          classes.push({ code: "", name: "", credits: 3, book_cost: 0, instructor: "", room: "", schedule: "", meeting_days: "", start_time: "", end_time: "", is_online: false, grade_weights: [], items: [] });
          render();
        };
        document.querySelectorAll("[data-swz-del-cls]").forEach((b) => {
          b.onclick = () => { classes.splice(Number(b.dataset.swzDelCls), 1); activeClassIdx = Math.max(0, Math.min(activeClassIdx, classes.length - 1)); render(); };
        });
        document.querySelectorAll("[data-swz-day]").forEach((b) => {
          b.onclick = () => {
            const [i, d] = b.dataset.swzDay.split("|");
            const cls = classes[Number(i)];
            cls.is_online = false;
            const order = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
            const set = new Set(String(cls.meeting_days || "").split(",").map((x) => x.trim()).filter(Boolean));
            if (set.has(d)) set.delete(d); else set.add(d);
            cls.meeting_days = order.filter((x) => set.has(x)).join(",");
            render();
          };
        });
        document.querySelectorAll("[data-swz-sched-pre]").forEach((b) => {
          b.onclick = () => {
            const [i, days] = b.dataset.swzSchedPre.split("|");
            const cls = classes[Number(i)];
            cls.is_online = false;
            cls.meeting_days = days;
            render();
          };
        });
        document.querySelectorAll("[data-swz-online]").forEach((b) => {
          b.onclick = () => {
            const cls = classes[Number(b.dataset.swzOnline)];
            cls.is_online = !cls.is_online;
            render();
          };
        });
        document.querySelectorAll("[data-swz-cls]").forEach((inp) => {
          inp.oninput = () => {
            const [i, k] = inp.dataset.swzCls.split("|");
            classes[Number(i)][k] = (k === "credits" || k === "book_cost") ? Number(inp.value || 0) : inp.value;
          };
          if (inp.type === "time") {
            inp.onchange = () => {
              const [i, k] = inp.dataset.swzCls.split("|");
              classes[Number(i)][k] = inp.value;
              render();
            };
          }
        });
      } else if (step === 3) {
        document.querySelectorAll("[data-swz-pick-cls]").forEach((b) => {
          b.onclick = () => { activeClassIdx = Number(b.dataset.swzPickCls); render(); };
        });
        const drop = document.getElementById("swz-syl-drop");
        const fi = document.getElementById("swz-syl-file");
        if (drop && fi) {
          drop.onclick = () => fi.click();
          fi.onchange = () => { if (fi.files && fi.files[0]) parseSyllabusIntoClass(fi.files[0]); };
          drop.ondragover = (e) => { e.preventDefault(); drop.classList.add("dragover"); };
          drop.ondragleave = () => drop.classList.remove("dragover");
          drop.ondrop = (e) => { e.preventDefault(); drop.classList.remove("dragover"); if (e.dataTransfer.files && e.dataTransfer.files[0]) parseSyllabusIntoClass(e.dataTransfer.files[0]); };
        }
        document.getElementById("swz-syl-paste").oninput = (e) => { sylPaste = e.target.value; };
        document.getElementById("btn-swz-extract").onclick = () => parseSyllabusIntoClass(null);
        document.getElementById("btn-swz-add-assign").onclick = () => {
          curCls.items.push({ selected: true, title: "New Assignment", assignment_type: "homework", priority: "medium", due_date: "", due_time: "23:59", weight_pct: null });
          render();
        };
        bindAssignmentTable(curCls.items, "swz", render);
      } else {
        document.getElementById("swz-notif-en").onchange = (e) => { notif.enabled = e.target.checked; };
        document.getElementById("swz-notif-days").onchange = (e) => { notif.days_before = e.target.value; };
        document.getElementById("swz-notif-time").onchange = (e) => { notif.time = e.target.value; };
        document.getElementById("swz-rem-kickoff").onchange = (e) => { notif.add_kickoff_rem = e.target.checked; };
        document.getElementById("swz-rem-pay").onchange = (e) => { notif.add_payment_rem = e.target.checked; };
        document.getElementById("swz-rem-weekly").onchange = (e) => { notif.add_weekly_review = e.target.checked; };
        document.getElementById("btn-swz-launch").onclick = async () => {
          const validClasses = classes.filter((c) => (c.name && c.name.trim()) || (c.code && c.code.trim()) || (c.items && c.items.length));
          const reminders = [];
          const semTitle = useExistingId ? ((existingSems.find((x) => String(x.id) === String(useExistingId)) || {}).name || "Semester") : sem.name;
          if (notif.add_kickoff_rem && sem.start_date) {
            reminders.push({ title: `🎓 ${semTitle} Starts Today!`, notes: "Double-check room locations, textbooks & syllabi.", due_date: sem.start_date, due_time: notif.time, priority: 2 });
          }
          if (notif.add_payment_rem && sem.payment_due_date) {
            const pd = new Date(sem.payment_due_date + "T12:00:00");
            pd.setDate(pd.getDate() - 5);
            reminders.push({ title: `💳 ${semTitle} Tuition Due Soon`, notes: `Payment due ${sem.payment_due_date}.`, due_date: pd.toISOString().slice(0, 10), due_time: notif.time, priority: 2 });
          }
          if (notif.add_weekly_review) {
            reminders.push({ title: `🗓 Weekly ${semTitle} Planning Check-In`, notes: "Review upcoming assignments, exams & study blocks.", due_date: sem.start_date || new Date().toISOString().slice(0, 10), due_time: "18:00", repeat_rule: "weekly", priority: 1 });
          }
          try {
            state.meta.settings = await api("/api/settings", {
              method: "PUT",
              body: JSON.stringify({
                school_sem_notify_enabled: notif.enabled ? "true" : "false",
                school_sem_notify_days_before: notif.days_before,
                school_sem_notify_time: notif.time,
                school_sem_notify_dismissed: prefillTerm && prefillTerm.key ? prefillTerm.key : "",
              }),
            });
            const res = await api("/api/school/syllabus/import", {
              method: "POST",
              body: JSON.stringify({
                semester_id: useExistingId ? Number(useExistingId) : null,
                new_semester: useExistingId ? null : sem,
                courses: validClasses.map((c) => ({ course: c, grade_weights: c.grade_weights || [], items: (c.items || []).filter((x) => x.selected !== false) })),
                reminders,
              }),
            });
            closeModal();
            toast(`🚀 ${semTitle} ready! ${res.courses_created} class(es), ${res.assignments_added} assignment(s), ${res.reminders_created} reminder(s) added.`);
            if (onDone) await onDone();
          } catch (err) {
            toast(err.message || "Could not launch semester.", true);
          }
        };
      }
    };
    render();
  }

  function fmtTime12(hhmm) {
    const s = String(hhmm || "").trim();
    const m = s.match(/^(\d{1,2}):(\d{2})$/);
    if (!m) return s;
    const h = Number(m[1]);
    return `${h % 12 || 12}:${m[2]} ${h >= 12 ? "PM" : "AM"}`;
  }

  function parseScheduleToFields(raw) {
    const txt = String(raw || "").trim();
    if (!txt) return { meeting_days: "", start_time: "", end_time: "", is_online: false };
    if (/\bonline\b|\basync/i.test(txt)) return { meeting_days: "", start_time: "", end_time: "", is_online: true };
    const to24 = (t, fbMer) => {
      const s = String(t || "").trim().toUpperCase();
      const m24 = s.match(/^(\d{1,2}):(\d{2})$/);
      if (m24) {
        let hh = Number(m24[1]);
        if (fbMer === "PM" && hh >= 1 && hh < 12) hh += 12;
        else if (fbMer === "AM" && hh === 12) hh = 0;
        return `${String(hh).padStart(2, "0")}:${m24[2]}`;
      }
      const m12 = s.match(/^(\d{1,2})(?::(\d{2}))?\s*(AM|PM)$/);
      if (!m12) return "";
      let hh = Number(m12[1]); const mm = m12[2] || "00";
      if (m12[3] === "PM" && hh < 12) hh += 12;
      if (m12[3] === "AM" && hh === 12) hh = 0;
      return `${String(hh).padStart(2, "0")}:${mm}`;
    };
    const order = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
    const found = new Set();
    const fullMap = { mon: "Mon", mo: "Mon", monday: "Mon", tue: "Tue", tu: "Tue", tues: "Tue", tuesday: "Tue", wed: "Wed", we: "Wed", wednesday: "Wed", thu: "Thu", th: "Thu", thur: "Thu", thurs: "Thu", thursday: "Thu", fri: "Fri", fr: "Fri", friday: "Fri", sat: "Sat", sa: "Sat", saturday: "Sat", sun: "Sun", su: "Sun", sunday: "Sun" };
    const m = txt.match(/^\s*([A-Za-z/, ]+?)(?:\s+(\d{1,2}(?::\d{2})?\s*(?:AM|PM)?)(?:\s*[-–to]+\s*(\d{1,2}(?::\d{2})?\s*(?:AM|PM)?))?)?$/i);
    let st = "", en = "";
    if (m) {
      const dPart = m[1].trim();
      if (/^[MTWRFSUmtwrfsu]+$/.test(dPart)) {
        const cm = { M: "Mon", T: "Tue", W: "Wed", R: "Thu", F: "Fri", S: "Sat", U: "Sun" };
        dPart.toUpperCase().split("").forEach((ch) => { if (cm[ch]) found.add(cm[ch]); });
      } else {
        dPart.split(/[\s,/]+/).forEach((tok) => { const k = tok.toLowerCase(); if (fullMap[k]) found.add(fullMap[k]); });
      }
      const endMerMatch = String(m[3] || "").match(/(AM|PM)/i);
      const fbMer = endMerMatch ? endMerMatch[1].toUpperCase() : "";
      st = to24(m[2] || "", fbMer);
      en = to24(m[3] || "", "");
    }
    return { meeting_days: order.filter((d) => found.has(d)).join(","), start_time: st, end_time: en, is_online: false };
  }

  global.LifeLedgerSchoolWizard = {
    openSemesterWizard,
    openSyllabusImporterModal,
    openSemesterNotifySettingsModal,
    parseScheduleToFields,
    fmtTime12,
  };
})(window);
