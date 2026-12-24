/* LifeLedger SPA Controller */

(function () {
  const V = window.PulseViews;
  const C = window.PulseCharts;
  const esc = V.esc;
  const money = V.money;

  const state = {
    view: "complete_overview",
    mode: "basic",
    range: "3M",
    txTab: "ledger",
    selectedJobId: "",
    selectedSemesterId: "",
    notesFolder: "",
    notesAccount: "",
    notesSearch: "",
    activeNoteId: "",
    selectedVehicleId: "",
    vehicleTab: "maintenance",
    vehicleRecSearch: "",
    vehicleRecCat: "",
    scheduleTab: "upkeep",
    settingsTab: "general",
    settingsSearch: "",
    helpSearch: "",
    devModeAcknowledged: false,
    devDbTable: "accounts",
    changelogFilter: "all",
    themeAdvancedOpen: false,
    simpleHome: true,
    assignFilters: { sort: "due_date", status: "active", course: "", priority: "", search: "" },
    assignGroupByClass: false,
    calYear: new Date().getFullYear(),
    calMonth: new Date().getMonth() + 1,
    calSelectedDay: "",
    calSelectedEvent: "",
    calFilterKinds: null,
    calPreset: "ALL",
    calHideEmpty: false,
    calShowCashflow: false,
    calTab: "month",
    plannerDate: "",
    plannerView: "week",
    medTab: "today",
    medDate: "",
    vaultStatus: null,
    vaultSafeItems: [],
    vaultPwItems: [],
    vaultFilterKind: "all",
    vaultTab: "safe",
    vaultSearch: "",
    remSmart: "today",
    remSearch: "",
    remTag: "",
    remSort: "due_date",
    pwCategory: "all",
    pwSearch: "",
    pwRevealed: {},
    dgTab: "metrics",
    dgBagFilter: "in_bag",
    wellnessTab: "metrics",
    wellnessMetric: "weight",
    runTab: "metrics",
    runTypeFilter: "",
    runAddMode: "basic",
    runImportPreview: null,
    subTab: "list",
    subFilter: "all",
    creditBureau: "average",
    checkinDate: "",
    garminMfaPending: null,
    openTrees: { disc_golf: false, wellness: false, running: false, taxes: false },
    taxCenterYear: "",
    rtTab: "today",
    rtCat: "all",
    rtDate: "",
    rtTimers: {},
    txFilters: { search: "", account_id: "", category: "", type: "", date_from: "", date_to: "" },
    meta: { account_types: {}, categories: [], settings: {} },
    accounts: [],
    jobs: [],
    importPreview: null,
    sync: {
      config: {},
      me: null,
      keystore: null,
      keystoreExists: false,
      revisions: [],
      backups: [],
      maxBackups: 3,
      devices: [],
      adminOverview: null,
      adminUsers: [],
      adminAudit: [],
      adminSettings: null,
      adminUpdater: null,
      adminUpdaterBranch: "master",
      adminMailProxy: null,
      adminMobileBlocked: null,
      health: null,
      authMode: "login",
      regVaultMode: "two_password",
      pendingMessage: "",
      lastError: "",
      busy: false,
    },
    email: {
      accounts: [],
      providerPresets: {},
      telemetry: {},
      accountId: "all",
      folder: "INBOX",
      foldersByAccount: {},
      search: "",
      filter: "all",
      offset: 0,
      limit: 40,
      total: 0,
      messages: [],
      errors: [],
      selectedMessage: null,
      selectedKeys: new Set(),
      renderMode: "html",
      allowRemoteImages: false,
      markReadOnOpen: true,
      layout: "",
      sort: "",
      groupBy: "",
      readerTheme: "",
      readerZoom: 0,
      readerExpanded: false,
      threadGrouping: null,
      loadingList: false,
      loadingMsg: false,
      lastLatencyMs: 0,
      lastUnreadTotal: 0,
    },
    lastData: {},
  };

  const TITLES = {
    complete_overview: ["Life Hub", () => "Personal hub — finance, work, school, health & hobbies in one place"],
    my_day: ["My Day at a Glance", () => "Everything due, scheduled & overdue today in one calm view"],
    daily_checkin: ["Daily Check-In", () => "Quick end-of-day log for spending, wellness, activity & reflection"],
    overview: ["Finance Dashboard", () => (state.mode === "basic" ? "Weekly pay, spending & bills at a glance" : state.mode === "analyst" ? "Full balance sheet, velocity & deep analyst metrics" : "Total net worth & wealth snapshot")],
    metrics: ["Metrics & Trends", () => "Interactive analytics of earning, spending & cash flow"],
    transactions: ["Transactions", () => "Individual ledger & CSV / OFX / JSON file importer"],
    subscriptions: ["Subscriptions & Bills", () => "Auto-renewals, recurring bills & automatic account pulls"],
    credit: ["Credit Monitoring", () => "Manual Equifax, Experian & TransUnion tracking + utilization targets"],
    accounts: ["Accounts & Debts", () => "Checking, savings, deposits, credit cards, Pay in 4s & loans"],
    goals: ["Goals", () => "Custom savings goals, fun items & target pace calculator"],
    school: ["School & Semesters", () => "Past & future terms, itemized costs, scholarships & linked student loans"],
    assignments: ["Assignments", () => "Track homework, exams & projects by class, priority & due date"],
    investments: ["IRAs & Stocks", () => "Retirement limits, stock positions & portfolio allocation"],
    k401: ["401(k) & Retirement", () => "Employer match optimizer, vesting, fee drag, projections & CSV import"],
    spark: ["Walmart Spark", () => "Weekly gross pay, tips, mileage & tax deduction tracker"],
    paystubs: ["Jobs & Paystubs", () => "Manage multiple jobs, hourly/salary pay rates & W-2 paystubs"],
    work_schedule: ["Work Schedule", () => "Assign shifts, build repeating schedules & preview estimated pay"],
    taxes: ["Tax Estimator", () => "In-depth 2026 federal, self-employment & state tax estimate"],
    tax_center: ["Tax Center", () => "One-stop filing hub for W-2, Spark 1099-NEC, School 1098-T, Investments & Deductions"],
    settings: ["Settings & Rules", () => "Cloud JSON backup, goals, budgets, tax profile & auto-rules"],
    help: ["Help & Guide", () => "Setup guides, Garmin, imports, shortcuts, backups & about LifeLedger"],
    notes: ["Notes", () => "Simple notes with folders, tags & linked accounts"],
    safe_vault: ["Safe & Vault", () => "Zero-knowledge encrypted virtual safe for PDFs, warranties, IDs & recovery notes"],
    passwords: ["Passwords", () => "Zero-knowledge local password manager & generator sharing your vault lock"],
    vehicles: ["Vehicles & Maintenance", () => "Multi-vehicle garage, repeating maintenance & AutoZone-style service records"],
    schedule: ["Schedule & Upkeep", () => "Recurring deep-cleaning & renewals plus upcoming appointments"],
    calendar: ["Calendar", () => "Master schedule combining shifts, paydays, bills, school, hobbies & synced iCloud/Google/.ics calendars"],
    planner: ["Planner", () => "Day blocks, weekly board & agenda linked to your hub"],
    reminders: ["Reminders", () => "Apple Reminders & Todoist-style tasks with toggleable hub due feeds"],
    routines: ["Routines", () => "Daily chores, workouts, morning/evening resets, study blocks & streaks"],
    shopping: ["Shopping List", () => "Multi-store grocery & shopping lists with aisle grouping & expense checkout"],
    email: ["Mail", () => "Zero-storage live IMAP/SMTP inbox • 5 layouts & smart sorting"],
    disc_golf: ["Disc Golf", () => "In-depth round metrics, multi-player scorecards & your disc bag"],
    wellness: ["Wellness", () => "Daily workouts, streaks, sleep, weight, water, steps & mood trends"],
    medications: ["Medications", () => "Apple Health-style meds, supplements, daily/PRN/one-time doses & refills"],
    running: ["Running Log", () => "Offline Strava-style runs, Garmin GPX/TCX import, splits, PRs & shoe mileage"],
    changelog: ["Changelog", () => "Every LifeLedger release, beta & alpha from v1.0.0 to v3.8.0"],
    everything: ["Everything — Full Archive", () => "Complete top-to-bottom scrollable view of every table & record in LifeLedger"],
  };

  let _autoSyncTimer = null;
  function scheduleAutoSyncIfEnabled(url, method) {
    const m = String(method || "GET").toUpperCase();
    if (!["POST", "PUT", "DELETE"].includes(m)) return;
    if (/^\/api\/(sync|system|updates|backups|dev)\//.test(url)) return;
    if (url === "/api/notifications/test" || url === "/api/vault/export-encrypted") return;
    const cfg = state.sync && state.sync.config;
    if (!cfg || !cfg.has_token || !cfg.auto_sync) return;
    if (!window.PulseSyncCrypto || !window.PulseSyncCrypto.isUnlocked()) return;
    clearTimeout(_autoSyncTimer);
    _autoSyncTimer = setTimeout(() => {
      pushEncryptedSnapshot({ silent: true }).catch(() => {});
    }, 3000);
  }

  async function api(url, opts = {}) {
    const res = await fetch(url, {
      headers: { "Content-Type": "application/json", ...(opts.headers || {}) },
      ...opts,
    });
    const text = await res.text();
    let json = {};
    try {
      json = text ? JSON.parse(text) : {};
    } catch {
      json = { error: text };
    }
    if (!res.ok) throw new Error(json.error || `HTTP ${res.status}`);
    scheduleAutoSyncIfEnabled(url, opts.method || "GET");
    return json;
  }

  function reportClientError(context, err) {
    const msg = err && err.message ? err.message : String(err || "Unknown error");
    const stack = err && err.stack ? String(err.stack) : "";
    try {
      console.error(`[${context}]`, err);
    } catch (_) {}
    try {
      fetch("/api/system/client-error", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ context, message: msg, stack }),
      }).catch(() => {});
    } catch (_) {}
  }

  window.addEventListener("error", (ev) => {
    reportClientError("window.error", ev.error || ev.message);
    try { toast(`UI error: ${ev.message}`, true); } catch (_) {}
  });
  window.addEventListener("unhandledrejection", (ev) => {
    reportClientError("unhandledrejection", ev.reason);
    try {
      const m = ev.reason && ev.reason.message ? ev.reason.message : String(ev.reason);
      if (m && !m.includes("Failed to fetch")) toast(`UI error: ${m}`, true);
    } catch (_) {}
  });

  function toast(msg, isErr = false) {
    const el = document.createElement("div");
    el.className = `toast ${isErr ? "error" : ""}`;
    el.textContent = msg;
    document.getElementById("toast-container").appendChild(el);
    setTimeout(() => el.remove(), 3400);
  }

  /* ---------- Universal Temporary Form Draft Auto-Save (24h localStorage TTL, zero server upload) ---------- */
  const DRAFT_PREFIX = "ll_draft_v1_";
  const DRAFT_TTL_MS = 24 * 60 * 60 * 1000;
  let _lastModalSubmit = { id: "", ts: 0 };
  let _restoringDraft = false;

  function _isDraftEligibleForm(form, titleText = "") {
    if (!form || !form.id || form.dataset.noDraft === "1") return false;
    if (form.closest(".auth-screen")) return false;
    if (form.querySelector('input[type="password"]')) return false;
    if (/auth|login|register|unlock|recover|2fa|totp|otp|passkey|reset|wipe|del-acct|mail-acc|plaid-keys|plaid-paste|teller|search|import|sql/i.test(form.id)) return false;
    const t = String(titleText || document.getElementById("modal-title")?.textContent || "").trim();
    if (/^(edit|✎|delete|confirm|remove|unlock|lock|verify)/i.test(t)) return false;
    return true;
  }

  function _readFormDraft(formId) {
    try {
      const raw = localStorage.getItem(DRAFT_PREFIX + formId);
      if (!raw) return null;
      const obj = JSON.parse(raw);
      if (!obj || !obj.values || !obj.ts || (Date.now() - obj.ts > DRAFT_TTL_MS)) {
        localStorage.removeItem(DRAFT_PREFIX + formId);
        return null;
      }
      return obj;
    } catch { return null; }
  }

  function _clearFormDraft(formId) {
    if (!formId) return;
    try { localStorage.removeItem(DRAFT_PREFIX + formId); } catch {}
  }

  function _saveFormDraft(form) {
    if (_restoringDraft || !form || !_isDraftEligibleForm(form)) return;
    const values = {};
    let hasAny = false;
    form.querySelectorAll("input, select, textarea").forEach((el) => {
      if (!el.name || el.type === "password" || el.type === "file" || el.type === "hidden" || el.type === "submit" || el.type === "button") return;
      if (el.type === "checkbox") {
        values[el.name] = { __cb: true, checked: Boolean(el.checked) };
      } else if (el.type === "radio") {
        if (el.checked) values[el.name] = { __rd: true, value: el.value };
      } else {
        values[el.name] = el.value;
        if (String(el.value || "").trim() !== "" && el.tagName !== "SELECT") hasAny = true;
      }
    });
    if (hasAny || Object.keys(values).some((k) => values[k] && (values[k].__cb || values[k].__rd))) {
      try { localStorage.setItem(DRAFT_PREFIX + form.id, JSON.stringify({ values, ts: Date.now() })); } catch {}
    }
  }

  function _fmtDraftAge(ts) {
    const mins = Math.max(0, Math.round((Date.now() - Number(ts || 0)) / 60000));
    if (mins < 1) return "just now";
    if (mins < 60) return `${mins}m ago`;
    const hrs = Math.round(mins / 60);
    return `${hrs}h ago`;
  }

  function _restoreFormDraft(form, titleText = "") {
    if (!_isDraftEligibleForm(form, titleText)) return;
    const draft = _readFormDraft(form.id);
    if (!draft) return;
    const vals = draft.values || {};
    const keys = Object.keys(vals);
    if (!keys.length) return;
    // Skip banner if nothing meaningfully differs from defaults
    let changed = false;
    _restoringDraft = true;
    try {
      // 1) Restore `type` FIRST so smart dynamic forms reveal matching fields before restoring the rest
      if (vals.type !== undefined) {
        const tyEl = form.querySelector('[name="type"]');
        if (tyEl && typeof vals.type === "string" && tyEl.value !== vals.type) {
          tyEl.value = vals.type;
          tyEl.dispatchEvent(new Event("change", { bubbles: true }));
          changed = true;
        }
      }
      // 2) Restore remaining fields
      keys.forEach((k) => {
        if (k === "type") return;
        const v = vals[k];
        if (v && v.__cb) {
          const cb = form.querySelector(`input[type="checkbox"][name="${k.replace(/"/g, "")}"]`);
          if (cb && cb.checked !== Boolean(v.checked)) { cb.checked = Boolean(v.checked); changed = true; }
        } else if (v && v.__rd) {
          const rd = form.querySelector(`input[type="radio"][name="${k.replace(/"/g, "")}"][value="${String(v.value).replace(/"/g, "")}"]`);
          if (rd && !rd.checked) { rd.checked = true; rd.dispatchEvent(new Event("change", { bubbles: true })); changed = true; }
        } else {
          const el = form.querySelector(`[name="${k.replace(/"/g, "")}"]`);
          if (el && el.type !== "password" && el.type !== "file" && el.type !== "hidden" && el.value !== String(v ?? "")) {
            el.value = String(v ?? "");
            if (el.tagName === "SELECT") el.dispatchEvent(new Event("change", { bubbles: true }));
            changed = true;
          }
        }
      });
    } finally {
      _restoringDraft = false;
    }
    if (!changed) return;
    const oldBanner = form.querySelector(".draft-restore-banner");
    if (oldBanner) oldBanner.remove();
    const banner = document.createElement("div");
    banner.className = "draft-restore-banner";
    banner.style.cssText = "grid-column:1 / -1;display:flex;align-items:center;justify-content:space-between;gap:8px;padding:7px 11px;border-radius:8px;background:rgba(245,158,11,0.14);border:1px solid rgba(245,158,11,0.42);font-size:12px;margin-bottom:4px";
    banner.innerHTML = `<span>📝 Restored unsaved draft (${V.esc(_fmtDraftAge(draft.ts))})</span><button type="button" class="link-btn danger" data-discard-draft="1">Discard draft</button>`;
    form.insertBefore(banner, form.firstChild);
    banner.querySelector("[data-discard-draft]").onclick = () => {
      _clearFormDraft(form.id);
      form.reset();
      const tyEl = form.querySelector('[name="type"]');
      if (tyEl) tyEl.dispatchEvent(new Event("change", { bubbles: true }));
      banner.remove();
      toast("Unsaved draft discarded.");
    };
  }

  document.addEventListener("input", (e) => {
    const f = e.target && e.target.closest && e.target.closest("#modal-body form");
    if (f) _saveFormDraft(f);
  }, true);
  document.addEventListener("change", (e) => {
    const f = e.target && e.target.closest && e.target.closest("#modal-body form");
    if (f) _saveFormDraft(f);
  }, true);
  document.addEventListener("submit", (e) => {
    const f = e.target && e.target.closest && e.target.closest("#modal-body form");
    if (f && f.id) _lastModalSubmit = { id: f.id, ts: Date.now() };
  }, true);

  function openModal(title, html, wide = false, opts = {}) {
    document.getElementById("modal-title").textContent = title;
    const bodyEl = document.getElementById("modal-body");
    bodyEl.innerHTML = html;
    document.getElementById("modal").classList.toggle("wide", wide);

    // Universal Basic / Advanced toggle for every add/edit modal form (unless modal supplies its own)
    if (!opts.skipAutoMode && !bodyEl.querySelector("#run-mode-basic")) {
      const form = bodyEl.querySelector("form");
      if (form) {
        const allFields = Array.from(form.querySelectorAll(".form-field, .form-row"));
        let advFields = allFields.filter((el) => el.classList.contains("adv-only"));
        // Smart fallback: if modal didn't explicitly tag .adv-only, hide optional fields beyond first 4 essentials
        if (!advFields.length && allFields.length >= 6) {
          let kept = 0;
          allFields.forEach((el) => {
            const hasRequired = Boolean(el.querySelector("[required]"));
            const isAction = el.classList.contains("modal-actions");
            const isDynamic = el.classList.contains("keep-basic") || Boolean(el.querySelector("#dg-players-list, button"));
            if (isAction || isDynamic) return;
            if (hasRequired || kept < 4) {
              kept++;
            } else {
              el.classList.add("adv-only");
              advFields.push(el);
            }
          });
        }
        if (advFields.length > 0 || form.querySelector("[data-tx-field], [data-acc-field], [data-vault-field]")) {
          let mode = form.dataset.defaultModalMode || (state.mode === "basic" ? "basic" : "advanced");
          const bar = document.createElement("div");
          bar.className = "modal-mode-bar";
          bar.innerHTML = `
            <div class="subtabs">
              <button type="button" class="subtab-btn" data-modal-mode="basic">Basic</button>
              <button type="button" class="subtab-btn" data-modal-mode="advanced">Advanced</button>
              <button type="button" class="subtab-btn" data-modal-mode="all" title="Keep every field open regardless of type">+</button>
            </div>
            <span class="modal-mode-hint"></span>
          `;
          form.parentNode.insertBefore(bar, form);
          const applyMode = (m) => {
            mode = m;
            form.dataset.modalMode = m;
            form.classList.toggle("modal-mode-basic", m === "basic");
            form.classList.toggle("modal-mode-all", m === "all");
            bar.querySelectorAll("[data-modal-mode]").forEach((btn) => {
              btn.classList.toggle("active", btn.dataset.modalMode === m);
            });
            bar.querySelector(".modal-mode-hint").textContent =
              m === "all"
                ? "All fields open (ignoring type)"
                : m === "basic"
                  ? "Type-smart basic fields"
                  : "Type-smart advanced fields";
            form.dispatchEvent(new CustomEvent("ll-modal-mode", { detail: { mode: m } }));
          };
          bar.querySelectorAll("[data-modal-mode]").forEach((btn) => {
            btn.onclick = () => applyMode(btn.dataset.modalMode);
          });
          applyMode(mode);
        }
      }
    }

    // Restore any unsaved draft AFTER caller attaches its own change/submit listeners
    const modalForm = bodyEl.querySelector("form");
    if (modalForm && !opts.skipDraft) {
      queueMicrotask(() => {
        if (document.body.contains(modalForm)) _restoreFormDraft(modalForm, title);
      });
    }

    document.getElementById("modal-backdrop").classList.remove("hidden");
  }

  function closeModal() {
    const f = document.querySelector("#modal-body form");
    if (f && f.id && _lastModalSubmit.id === f.id && (Date.now() - _lastModalSubmit.ts) < 15000) {
      _clearFormDraft(f.id);
      _lastModalSubmit = { id: "", ts: 0 };
    }
    document.getElementById("modal-backdrop").classList.add("hidden");
  }

  function todayISO() {
    return new Date().toISOString().slice(0, 10);
  }

  function mondayISO() {
    const d = new Date();
    const day = d.getDay();
    const diff = d.getDate() - day + (day === 0 ? -6 : 1);
    d.setDate(diff);
    return d.toISOString().slice(0, 10);
  }

  function formToObj(form) {
    const fd = new FormData(form);
    const out = {};
    for (const [k, v] of fd.entries()) out[k] = v;
    form.querySelectorAll('input[type="checkbox"]').forEach((cb) => {
      out[cb.name] = cb.checked;
    });
    return out;
  }

  function getDisabledSections() {
    const raw = state.meta.settings.disabled_sections || "";
    return new Set(raw.split(",").map((x) => x.trim()).filter(Boolean));
  }

  function _hexToRgb(hex) {
    const m = /^#?([0-9a-f]{6})$/i.exec(String(hex || "").trim());
    if (!m) return null;
    const n = parseInt(m[1], 16);
    return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
  }
  function _mixHex(hexA, hexB, t) {
    const a = _hexToRgb(hexA), b = _hexToRgb(hexB);
    if (!a || !b) return hexA;
    const ch = (i) => Math.round(a[i] + (b[i] - a[i]) * t);
    return "#" + [ch(0), ch(1), ch(2)].map((x) => x.toString(16).padStart(2, "0")).join("");
  }
  function _isLightHex(hex) {
    const rgb = _hexToRgb(hex);
    if (!rgb) return false;
    return (0.299 * rgb[0] + 0.587 * rgb[1] + 0.114 * rgb[2]) > 150;
  }

  function redrawCurrentCharts() {
    if (state.view === "complete_overview" && state.lastData.complete_overview) drawCompleteOverviewCharts(state.lastData.complete_overview);
    if (state.view === "overview" && state.lastData.overview) drawOverviewCharts(state.lastData.overview);
    if (state.view === "metrics" && state.lastData.metrics) drawMetricsCharts(state.lastData.metrics);
    if (state.view === "spark" && state.lastData.spark) drawSparkCharts(state.lastData.spark);
    if (state.view === "paystubs" && state.lastData.paystubs) drawPaystubCharts(state.lastData.paystubs);
    if (state.view === "school" && state.lastData.school) drawSchoolCharts(state.lastData.school);
    if (state.view === "investments" && state.lastData.investments) drawInvestmentCharts(state.lastData.investments);
    if (state.view === "running" && state.lastData.running) drawRunningCharts(state.lastData.running);
    if (state.view === "wellness" && state.lastData.wellness) drawWellnessCharts(state.lastData.wellness);
    if (state.view === "disc_golf" && state.lastData.disc_golf) drawDiscGolfCharts(state.lastData.disc_golf);
    if (state.view === "subscriptions" && state.lastData.subscriptions) drawSubscriptionCharts(state.lastData.subscriptions);
    if (state.view === "credit" && state.lastData.credit) drawCreditCharts(state.lastData.credit);
  }

  const CUSTOM_VAR_KEYS = [
    "--bg", "--bg-elevated", "--surface", "--surface-2", "--surface-hover",
    "--border", "--border-subtle", "--text", "--text-secondary", "--text-muted",
    "--green", "--green-soft", "--green-glow", "--red", "--red-soft",
    "--accent-fg", "--custom-topbar-bg", "--custom-sidebar-bg", "--custom-card-bg",
  ];

  const LIGHT_DEFAULT_THEMES = new Set([
    "apple_frosted", "vista", "paper_sepia", "ocean_breeze", "win11", "win7", "winxp", "win98",
  ]);
  function resolveThemeAndMode(rawTheme, rawMode) {
    let theme = rawTheme || "dark";
    let inferredMode = null;
    if (theme === "light") { theme = "dark"; inferredMode = "light"; }
    else if (theme === "apple_frosted_dark") { theme = "apple_frosted"; inferredMode = "dark"; }
    const mode = (rawMode === "light" || rawMode === "dark")
      ? rawMode
      : inferredMode || (LIGHT_DEFAULT_THEMES.has(theme) ? "light" : "dark");
    return { theme, mode };
  }
  function getThemeDisplayName(themeId) {
    const list = (window.PulseViews && window.PulseViews.THEME_PRESETS) || [];
    const hit = list.find((t) => t.id === themeId);
    return hit ? hit.name : String(themeId || "Clean").replace(/_/g, " ");
  }

  function applyThemeAndLayout(s, disabled) {
    const root = document.documentElement;
    const { theme, mode } = resolveThemeAndMode(s.theme, s.theme_mode);
    const layout = s.layout_mode || "sidebar";
    const btnShape = s.theme_btn_shape || "pill";
    const cardRadius = Math.max(0, Math.min(28, Number(s.theme_card_radius || 14)));
    const uiBlur = Math.max(0, Math.min(32, Number(s.theme_blur_strength || 16)));
    const fontFam = s.theme_font_family || "system";
    const borderStyle = s.theme_border_style || "subtle";
    const density = s.theme_density || "normal";

    root.setAttribute("data-theme", theme);
    root.setAttribute("data-polarity", mode);
    const themeBtn = document.getElementById("btn-theme");
    if (themeBtn) {
      const nextMode = mode === "dark" ? "light" : "dark";
      const tName = getThemeDisplayName(theme);
      themeBtn.textContent = mode === "dark" ? "☀" : "☾";
      themeBtn.title = `Switch ${tName} to ${nextMode === "light" ? "Light" : "Dark"} mode`;
      themeBtn.setAttribute("aria-label", themeBtn.title);
    }
    root.setAttribute("data-layout", layout);
    root.setAttribute("data-simple-home", state.simpleHome ? "true" : "false");
    root.setAttribute("data-btn-shape", btnShape);
    root.setAttribute("data-ui-font", fontFam);
    root.setAttribute("data-border-style", borderStyle);
    root.setAttribute("data-ui-density", density);
    root.style.setProperty("--radius", `${cardRadius}px`);
    root.style.setProperty("--radius-sm", `${Math.max(2, Math.round(cardRadius * 0.65))}px`);
    root.style.setProperty("--ui-blur", `${uiBlur}px`);

    // UI Clutter, Chrome & Accessibility attributes (v2.0.B-beta)
    const fScale = Math.max(90, Math.min(130, Number(s.ui_font_scale || 100))) / 100;
    root.style.setProperty("--ui-font-scale", String(fScale));
    const attrBool = (attr, key, defTrue = true) => {
      const val = defTrue ? s[key] !== "false" : s[key] === "true";
      root.setAttribute(attr, val ? "true" : "false");
    };
    attrBool("data-show-mode-toggle", "ui_show_mode_toggle", true);
    attrBool("data-show-themes-btn", "ui_show_themes_btn", true);
    attrBool("data-show-theme-cycle", "ui_show_theme_cycle_btn", true);
    attrBool("data-show-import-btn", "ui_show_import_btn", true);
    attrBool("data-show-add-btn", "ui_show_add_btn", true);
    attrBool("data-show-subtitle", "ui_show_subtitle", true);
    attrBool("data-show-nav-sections", "ui_show_nav_sections", true);
    attrBool("data-show-nav-zones", "ui_show_nav_zones", true);
    attrBool("data-show-footer-backup", "ui_show_footer_backup", true);
    attrBool("data-show-footer-privacy", "ui_show_footer_privacy", true);
    attrBool("data-show-simple-greeting", "ui_show_simple_greeting", true);
    attrBool("data-high-contrast-focus", "ui_high_contrast_focus", false);
    attrBool("data-reduce-motion", "ui_reduce_motion", false);
    attrBool("data-simple-hints", "ui_simple_hints", true);
    attrBool("data-simple-hide-charts", "ui_simple_hide_charts", false);

    if (theme === "custom") {
      const bg = /^#[0-9a-f]{6}$/i.test(s.theme_custom_bg || "") ? s.theme_custom_bg : "#0b0f14";
      const surf = /^#[0-9a-f]{6}$/i.test(s.theme_custom_surface || "") ? s.theme_custom_surface : "#141a22";
      const txt = /^#[0-9a-f]{6}$/i.test(s.theme_custom_text || "") ? s.theme_custom_text : "#f3f6fa";
      const acc = /^#[0-9a-f]{6}$/i.test(s.theme_custom_accent || "") ? s.theme_custom_accent : "#00c805";
      const dng = /^#[0-9a-f]{6}$/i.test(s.theme_custom_danger || "") ? s.theme_custom_danger : "#ff5000";
      const brd = /^#[0-9a-f]{6}$/i.test(s.theme_custom_border || "") ? s.theme_custom_border : "#25303d";
      const bgRgb = _hexToRgb(bg) || [11, 15, 20];
      const accRgb = _hexToRgb(acc) || [0, 200, 5];
      const dngRgb = _hexToRgb(dng) || [255, 80, 0];
      const lightCanvas = _isLightHex(bg);
      const elev = _mixHex(bg, surf, 0.55);
      root.style.setProperty("--bg", bg);
      root.style.setProperty("--bg-elevated", elev);
      root.style.setProperty("--surface", surf);
      root.style.setProperty("--surface-2", _mixHex(surf, txt, lightCanvas ? 0.06 : 0.08));
      root.style.setProperty("--surface-hover", _mixHex(surf, txt, lightCanvas ? 0.11 : 0.14));
      root.style.setProperty("--border", brd);
      root.style.setProperty("--border-subtle", _mixHex(brd, bg, 0.45));
      root.style.setProperty("--text", txt);
      root.style.setProperty("--text-secondary", _mixHex(txt, bg, 0.34));
      root.style.setProperty("--text-muted", _mixHex(txt, bg, 0.55));
      root.style.setProperty("--green", acc);
      root.style.setProperty("--green-soft", `rgba(${accRgb[0]},${accRgb[1]},${accRgb[2]},0.16)`);
      root.style.setProperty("--green-glow", `rgba(${accRgb[0]},${accRgb[1]},${accRgb[2]},0.32)`);
      root.style.setProperty("--red", dng);
      root.style.setProperty("--red-soft", `rgba(${dngRgb[0]},${dngRgb[1]},${dngRgb[2]},0.16)`);
      root.style.setProperty("--accent-fg", _isLightHex(acc) ? "#041104" : "#ffffff");
      root.style.setProperty("--custom-topbar-bg", `rgba(${bgRgb[0]},${bgRgb[1]},${bgRgb[2]},0.82)`);
      root.style.setProperty("--custom-sidebar-bg", elev);
      root.style.setProperty("--custom-card-bg", surf);
    } else {
      CUSTOM_VAR_KEYS.forEach((k) => root.style.removeProperty(k));
    }

    // ---- v3.4.0: Limitless Appearance Engine ----
    const maxW = String(s.ui_content_max_w || "1420px");
    root.style.setProperty("--ui-content-max-w", maxW === "100%" ? "none" : maxW);
    const sbW = Math.max(196, Math.min(340, Number(s.ui_sidebar_w || 244)));
    root.style.setProperty("--ui-sidebar-w", `${sbW}px`);
    const shMap = {
      none: "none",
      soft: "0 8px 24px rgba(0,0,0,0.24)",
      deep: "0 18px 42px rgba(0,0,0,0.48)",
      glow: "0 0 0 1px var(--green-soft), 0 12px 32px var(--green-glow)",
    };
    root.style.setProperty("--ui-card-shadow", shMap[s.ui_shadow_style || "none"] || "none");
    const cOp = Math.max(45, Math.min(100, Number(s.ui_card_opacity || 100)));
    document.body.classList.toggle("ll-has-card-opacity", cOp < 100);
    if (cOp < 100) {
      root.style.setProperty("--card-bg", `color-mix(in srgb, var(--surface) ${cOp}%, transparent)`);
    } else if (theme !== "custom") {
      root.style.removeProperty("--card-bg");
    }
    const bgImg = String(s.ui_bg_image || "").trim();
    document.body.classList.toggle("ll-has-bg-img", Boolean(bgImg));
    if (bgImg) {
      const cssBg = (bgImg.includes("gradient(") || bgImg.includes("url(")) ? bgImg : `url("${bgImg.replace(/"/g, "")}")`;
      root.style.setProperty("--app-bg-image", cssBg);
    } else {
      root.style.removeProperty("--app-bg-image");
    }
    let userCssEl = document.getElementById("ll-user-custom-css");
    const rawUserCss = String(s.ui_custom_css || "");
    if (rawUserCss.trim()) {
      if (!userCssEl) {
        userCssEl = document.createElement("style");
        userCssEl.id = "ll-user-custom-css";
        document.head.appendChild(userCssEl);
      }
      userCssEl.textContent = rawUserCss;
    } else if (userCssEl) {
      userCssEl.remove();
    }

    // ---- v3.5.0: Custom Layout Editor CSS variables ----
    const cols = String(s.ui_grid_cols || "auto");
    if (cols && cols !== "auto") root.setAttribute("data-custom-cols", cols);
    else root.removeAttribute("data-custom-cols");
    const cGap = Math.max(4, Math.min(36, Number(s.ui_card_gap || 16)));
    const cPad = Math.max(6, Math.min(34, Number(s.ui_card_pad || 18)));
    root.style.setProperty("--ui-card-gap", `${cGap}px`);
    root.style.setProperty("--ui-card-pad", `${cPad}px`);

    // Build Topbar Ribbon & Floating Dock & Simple Mode Home Grid
    const dis = disabled || getDisabledSections();
    const navItems = (V.SIMPLE_APPS || []).filter((a) => !a.sec || !dis.has(a.sec));
    const topNav = document.getElementById("topbar-nav");
    if (topNav) {
      topNav.classList.toggle("hidden", layout !== "topbar");
      if (layout === "topbar") {
        topNav.innerHTML = navItems.map((a) => {
          const isAct = a.view === state.view && (!a.settingsTab || a.settingsTab === state.settingsTab);
          return `<button type="button" class="topbar-nav-pill ${isAct ? "active" : ""}" data-alt-nav="${esc(a.view)}" ${a.settingsTab ? `data-alt-stab="${esc(a.settingsTab)}"` : ""}><span>${a.icon}</span><span>${esc(a.label)}</span></button>`;
        }).join("");
        topNav.querySelectorAll("[data-alt-nav]").forEach((b) => {
          b.onclick = (ev) => {
            ev.preventDefault();
            ev.stopPropagation();
            state.view = b.dataset.altNav;
            if (b.dataset.altStab) state.settingsTab = b.dataset.altStab;
            state.simpleHome = false;
            renderCurrentView();
          };
        });
      }
    }
    const dockBar = document.getElementById("dock-bar");
    if (dockBar) {
      dockBar.classList.toggle("hidden", layout !== "dock");
      if (layout === "dock") {
        const dockItems = navItems.slice(0, 14).concat(navItems.filter((x) => x.label === "Themes" || x.label === "Settings"));
        const seen = new Set();
        const uniq = dockItems.filter((x) => { const k = `${x.view}:${x.settingsTab || ""}`; if (seen.has(k)) return false; seen.add(k); return true; });
        dockBar.innerHTML = uniq.map((a, idx) => {
          const isAct = a.view === state.view && (!a.settingsTab || a.settingsTab === state.settingsTab);
          const sep = idx === 12 ? `<div class="dock-sep"></div>` : "";
          return `${sep}<button type="button" class="dock-btn ${isAct ? "active" : ""}" title="${esc(a.label)}" data-alt-nav="${esc(a.view)}" ${a.settingsTab ? `data-alt-stab="${esc(a.settingsTab)}"` : ""}>${a.icon}</button>`;
        }).join("");
        dockBar.querySelectorAll("[data-alt-nav]").forEach((b) => {
          b.onclick = (ev) => {
            ev.preventDefault();
            ev.stopPropagation();
            state.view = b.dataset.altNav;
            if (b.dataset.altStab) state.settingsTab = b.dataset.altStab;
            state.simpleHome = false;
            renderCurrentView();
          };
        });
      }
    }
    const launcher = document.getElementById("simple-launcher");
    if (launcher && V.renderSimpleLauncher) {
      const showLauncher = layout === "simple" && state.simpleHome;
      launcher.classList.toggle("hidden", !showLauncher);
      if (showLauncher) {
        launcher.innerHTML = V.renderSimpleLauncher(state, dis);
        launcher.querySelectorAll("[data-simple-open]").forEach((tile) => {
          tile.onclick = () => {
            state.simpleHome = false;
            state.view = tile.dataset.simpleOpen;
            if (tile.dataset.simpleStab) state.settingsTab = tile.dataset.simpleStab;
            renderCurrentView();
          };
        });
      }
    }
  }

  function applySidebarCustomStyling(s) {
    let sbMap = {};
    try { sbMap = JSON.parse((s && s.sidebar_custom_json) || "{}") || {}; } catch { sbMap = {}; }
    const styleBtn = (btn, key) => {
      const cfg = sbMap[key] || {};
      const color = /^#[0-9a-fA-F]{6}$/.test(cfg.color || "") ? cfg.color : "";
      if (color) {
        btn.classList.add("nav-custom-color");
        btn.style.setProperty("--nav-accent", color);
      } else {
        btn.classList.remove("nav-custom-color");
        btn.style.removeProperty("--nav-accent");
      }
      // Find label span safely (skip .nav-icon, .nav-tree-caret & status .badge pills)
      const labelSpan = Array.from(btn.children).find((el) => el.tagName === "SPAN" && !el.classList.contains("nav-icon") && !el.classList.contains("nav-tree-caret") && !el.classList.contains("badge"));
      if (labelSpan) {
        const flashEl = labelSpan.querySelector("#tax-season-flash");
        if (!labelSpan.dataset.origLabel) {
          labelSpan.dataset.origLabel = flashEl ? labelSpan.childNodes[0].nodeValue : labelSpan.textContent;
        }
        const targetText = (cfg.label && cfg.label.trim()) ? cfg.label.trim() : labelSpan.dataset.origLabel;
        if (flashEl && labelSpan.childNodes[0]) {
          labelSpan.childNodes[0].nodeValue = targetText;
        } else {
          labelSpan.textContent = targetText;
        }
      }
    };
    document.querySelectorAll("#sidebar .nav-item[data-view]").forEach((btn) => styleBtn(btn, btn.dataset.view));
    document.querySelectorAll("#sidebar .nav-tree-toggle[data-tree-toggle]").forEach((btn) => styleBtn(btn, "tree:" + btn.dataset.treeToggle));
    applySidebarOrder(s);
  }

  function applySidebarOrder(s) {
    let sbOrder = {};
    try { sbOrder = JSON.parse((s && s.sidebar_order_json) || "{}") || {}; } catch { sbOrder = {}; }
    const order = Array.isArray(sbOrder.items) ? sbOrder.items : [];
    if (!order.length) return;
    const navList = document.getElementById("nav-list");
    if (!navList) return;
    // Reorder .nav-item buttons ONLY within their own .nav-section slice so groups & headers never break!
    const children = Array.from(navList.children);
    let slice = [];
    const flush = () => {
      const movable = slice.filter((el) => el.classList.contains("nav-item") && el.dataset.view);
      if (movable.length < 2) { slice = []; return; }
      const anchor = slice[slice.length - 1].nextSibling;
      const sorted = [...movable].sort((a, b) => {
        const ia = order.indexOf(a.dataset.view);
        const ib = order.indexOf(b.dataset.view);
        if (ia === -1 && ib === -1) return 0;
        if (ia === -1) return 1;
        if (ib === -1) return -1;
        return ia - ib;
      });
      // Keep non-movable items (trees) after sorted plain items within the same section
      const rest = slice.filter((el) => !movable.includes(el));
      [...sorted, ...rest].forEach((el) => navList.insertBefore(el, anchor));
      slice = [];
    };
    children.forEach((el) => {
      if (el.classList.contains("nav-section") || el.classList.contains("nav-zone-label") || el.classList.contains("nav-zone-divider")) {
        flush();
      } else {
        slice.push(el);
      }
    });
    flush();
  }

  function renderSettingsPreserveScroll(html) {
    const content = document.getElementById("content");
    if (!content) return;
    const prevNav = content.querySelector(".settings-nav");
    const savedScroll = prevNav ? prevNav.scrollTop : 0;
    content.innerHTML = html;
    const nextNav = content.querySelector(".settings-nav");
    if (nextNav && savedScroll > 0) nextNav.scrollTop = savedScroll;
  }

  function updateChrome() {
    const disabled = getDisabledSections();
    const stAll = (state.meta && state.meta.settings) || {};
    if (stAll.feature_mail_enabled === "false") disabled.add("email");
    if (stAll.feature_vault_enabled === "false") disabled.add("safe_vault");
    if (stAll.dev_everything_tab_enabled !== "true") disabled.add("everything");
    // Redirect gracefully if current view was disabled
    if (disabled.has(state.view)) {
      state.view = "complete_overview";
    }
    const syncBtnSidebar = document.getElementById("btn-sidebar-sync");
    if (syncBtnSidebar) {
      syncBtnSidebar.classList.toggle("hidden", stAll.feature_sync_enabled === "false");
    }
    const hubNavBtn = document.getElementById("nav-personal-hub");
    if (hubNavBtn && stAll.feature_hub_viewer_enabled === "false") {
      hubNavBtn.classList.add("hidden");
    }
    // Hide/show section-gated nav buttons & footer calendar button
    document.querySelectorAll("[data-section-key]").forEach((el) => {
      el.classList.toggle("hidden", disabled.has(el.dataset.sectionKey));
    });
    // Fitness Navigation Mode: combined | separate | workouts_only | running_only (v4.1.0)
    const fitMode = String(stAll.fitness_nav_mode || "combined");
    const wellOn = !disabled.has("wellness");
    const runOn = !disabled.has("running");
    const fitCombEl = document.getElementById("nav-fitness-combined");
    const fitWorkSep = document.getElementById("nav-workouts-separate");
    const fitRunSep = document.getElementById("nav-running-separate");
    if (fitCombEl) fitCombEl.classList.toggle("hidden", !(fitMode === "combined" && (wellOn || runOn)));
    if (fitWorkSep) fitWorkSep.classList.toggle("hidden", !(wellOn && (fitMode === "separate" || fitMode === "workouts_only")));
    if (fitRunSep) fitRunSep.classList.toggle("hidden", !(runOn && (fitMode === "separate" || fitMode === "running_only")));
    // Hide section group headers whose following buttons are all hidden
    document.querySelectorAll("[data-nav-group]").forEach((hdr) => {
      let next = hdr.nextElementSibling;
      let anyVisible = false;
      while (next && !next.classList.contains("nav-section")) {
        if (!next.classList.contains("hidden")) anyVisible = true;
        next = next.nextElementSibling;
      }
      hdr.classList.toggle("hidden", !anyVisible);
    });

    document.querySelectorAll(".nav-item").forEach((b) => {
      const subMatch = b.dataset.subtab ? (b.dataset.view === state.view && ((b.dataset.view === "wellness" && b.dataset.subtab === state.wellnessTab) || (b.dataset.view === "running" && b.dataset.subtab === state.runTab))) : (b.dataset.view === state.view);
      b.classList.toggle("active", subMatch);
    });
    // Sync collapsible tree open states & active child highlight
    Object.entries(state.openTrees || {}).forEach(([k, isOpen]) => {
      document.querySelector(`[data-tree-toggle="${k}"]`)?.classList.toggle("open", !!isOpen);
      document.querySelector(`[data-tree-children="${k}"]`)?.classList.toggle("open", !!isOpen);
    });
    document.querySelectorAll(".nav-tree-child").forEach((c) => {
      const subMatch =
        (c.dataset.view === "disc_golf" && state.view === "disc_golf" && c.dataset.subtab === state.dgTab) ||
        (c.dataset.view === "wellness" && state.view === "wellness" && c.dataset.subtab === state.wellnessTab) ||
        (c.dataset.view === "running" && state.view === "running" && c.dataset.subtab === state.runTab);
      c.classList.toggle("active", subMatch);
    });
    // Show/hide individual depth modes & ensure active mode is always enabled (v2.0.B-beta)
    const modeKeys = {
      simple: state.meta.settings.mode_show_simple !== "false",
      basic: state.meta.settings.mode_show_basic !== "false",
      advanced: state.meta.settings.mode_show_advanced !== "false",
      analyst: state.meta.settings.mode_show_analyst !== "false",
    };
    const enabledModes = Object.keys(modeKeys).filter((k) => modeKeys[k]);
    if (!enabledModes.length) {
      modeKeys.basic = true;
      enabledModes.push("basic");
    }
    if (!enabledModes.includes(state.mode)) {
      state.mode = enabledModes[0];
    }
    document.querySelectorAll(".mode-btn[data-mode]").forEach((b) => {
      const m = b.dataset.mode;
      b.classList.toggle("hidden", !modeKeys[m]);
      b.classList.toggle("active", m === state.mode);
    });
    const tDef = TITLES[state.view] || ["LifeLedger", () => ""];
    const inSimpleHome = (state.meta.settings.layout_mode || "sidebar") === "simple" && state.simpleHome;
    const title = inSimpleHome ? "Home Apps" : (typeof tDef[0] === "function" ? tDef[0]() : tDef[0]);
    document.getElementById("page-title").textContent = title;
    document.getElementById("page-subtitle").textContent = inSimpleHome ? "Tap any big app tile to open it" : tDef[1]();
    document.getElementById("nav-job-label").textContent = "Jobs & Paystubs";
    applySidebarCustomStyling(state.meta.settings);
    applyThemeAndLayout(state.meta.settings, disabled);
    document.documentElement.setAttribute("data-mode", state.mode || "basic");
    document.body.classList.toggle("analyst-compact", state.mode === "analyst" && (state.meta.settings.analyst_density || "compact") !== "comfortable");
    if (C && C.setGlobalPrefs) C.setGlobalPrefs(state.meta.settings);
    if (V && V.setChartPrefs) V.setChartPrefs(state.meta.settings);
    const demoBadge = document.getElementById("demo-badge");
    demoBadge.classList.toggle("hidden", state.meta.settings.is_demo_active !== "true");
    const hhNavEl = document.getElementById("nav-household-btn");
    if (hhNavEl) {
      hhNavEl.classList.toggle("hidden", state.meta.settings.feature_joint_enabled === "false");
    }
    const ciNavBtn = document.querySelector('.nav-item[data-view="daily_checkin"]');
    if (ciNavBtn) {
      ciNavBtn.classList.toggle("checkin-blink", Boolean(state.meta && state.meta.checkin_needs_attention));
    }
    const taxFlashEl = document.getElementById("tax-season-flash");
    if (taxFlashEl) {
      taxFlashEl.classList.toggle("hidden", !(state.meta && state.meta.tax_season_flash));
    }
    const ldOv = document.getElementById("lockdown-overlay");
    if (ldOv) {
      const ldActive = Boolean(state.meta && state.meta.lockdown_active);
      const ldEnabled = (state.meta && state.meta.settings && state.meta.settings.feature_lockdown_enabled) !== "false";
      ldOv.classList.toggle("hidden", !ldActive || (!ldEnabled && !ldActive));
    }
    if (typeof updateSidebarMailBadge === "function") updateSidebarMailBadge();
  }

  async function loadMeta() {
    state.meta = await api("/api/meta");
    state.mode = state.meta.settings.mode || "basic";
    const accRes = await api("/api/accounts");
    state.accounts = accRes.accounts;
    updateChrome();
  }

  let _renderSeq = 0;
  let _contentInteractSeq = 0;
  document.addEventListener("pointerdown", (ev) => {
    const c = document.getElementById("content");
    if (c && ev.target && c.contains(ev.target)) _contentInteractSeq++;
  }, true);
  document.addEventListener("focusin", (ev) => {
    const c = document.getElementById("content");
    if (c && ev.target && c.contains(ev.target) && /^(INPUT|TEXTAREA|SELECT)$/.test(ev.target.tagName)) _contentInteractSeq++;
  }, true);
  async function renderCurrentView() {
    const _mySeq = ++_renderSeq;
    const _myInteract = _contentInteractSeq;
    updateChrome();
    const content = document.getElementById("content");
    try {
      if (state.view === "complete_overview") {
        const [data, analyst] = await Promise.all([
          api(`/api/complete-overview?range=${encodeURIComponent(state.range)}`),
          state.mode === "analyst" ? api(`/api/analyst?range=${encodeURIComponent(state.range)}`) : Promise.resolve(null),
        ]);
        state.lastData.complete_overview = data;
        content.innerHTML = (analyst ? V.renderAnalystPanel(analyst) : "") + V.renderCompleteOverview(data);
        requestAnimationFrame(() => drawCompleteOverviewCharts(data));
      } else if (state.view === "overview") {
        const [data, analyst] = await Promise.all([
          api(`/api/dashboard?range=${encodeURIComponent(state.range)}`),
          state.mode === "analyst" ? api(`/api/analyst?range=${encodeURIComponent(state.range)}`) : Promise.resolve(null),
        ]);
        state.lastData.overview = data;
        state.accounts = data.accounts;
        content.innerHTML = (analyst ? V.renderAnalystPanel(analyst) : "") + V.renderOverview(data, state);
        requestAnimationFrame(() => drawOverviewCharts(data));
      } else if (state.view === "metrics") {
        const [data, analyst] = await Promise.all([
          api(`/api/metrics?range=${encodeURIComponent(state.range)}`),
          state.mode === "analyst" ? api(`/api/analyst?range=${encodeURIComponent(state.range)}`) : Promise.resolve(null),
        ]);
        state.lastData.metrics = data;
        content.innerHTML = (analyst ? V.renderAnalystPanel(analyst) : "") + V.renderMetrics(data);
        requestAnimationFrame(() => drawMetricsCharts(data));
      } else if (state.view === "transactions") {
        const params = new URLSearchParams();
        Object.entries(state.txFilters).forEach(([k, v]) => {
          if (v) params.set(k, v);
        });
        const [txData, accData] = await Promise.all([
          api(`/api/transactions?${params.toString()}`),
          api("/api/accounts"),
        ]);
        state.accounts = accData.accounts;
        state.lastData.transactions = txData.transactions;
        content.innerHTML = V.renderTransactions(txData, state.accounts, state.meta.categories, state);
        bindTransactionViewEvents();
      } else if (state.view === "accounts") {
        const data = await api("/api/accounts");
        state.accounts = data.accounts;
        state.lastData.accounts = data;
        content.innerHTML = V.renderAccounts(data);
      } else if (state.view === "goals") {
        const [data, accRes] = await Promise.all([api("/api/goals"), api("/api/accounts")]);
        state.accounts = accRes.accounts;
        state.lastData.goals = data;
        content.innerHTML = V.renderModuleModeStrip("goals", data, state) + V.renderGoals(data);
      } else if (state.view === "school") {
        const [data, accRes] = await Promise.all([api("/api/school"), api("/api/accounts")]);
        state.accounts = accRes.accounts;
        state.lastData.school = data;
        content.innerHTML = V.renderModuleModeStrip("school", data, state) + V.renderSchool(data, state);
        requestAnimationFrame(() => drawSchoolCharts(data));
      } else if (state.view === "spark") {
        const yr = state.meta.settings.tax_year || new Date().getFullYear();
        const data = await api(`/api/spark?year=${yr}`);
        state.lastData.spark = data;
        content.innerHTML = V.renderModuleModeStrip("spark", data, state) + V.renderSpark(data);
        requestAnimationFrame(() => drawSparkCharts(data));
      } else if (state.view === "paystubs") {
        const yr = state.meta.settings.tax_year || new Date().getFullYear();
        const jParam = state.selectedJobId ? `&job_id=${state.selectedJobId}` : "";
        const [data, accRes] = await Promise.all([api(`/api/paystubs?year=${yr}${jParam}`), api("/api/accounts")]);
        state.accounts = accRes.accounts;
        state.jobs = data.jobs || [];
        state.lastData.paystubs = data;
        content.innerHTML = V.renderModuleModeStrip("paystubs", data, state) + V.renderPaystubs(data);
        requestAnimationFrame(() => drawPaystubCharts(data));
      } else if (state.view === "taxes") {
        const yr = state.meta.settings.tax_year || new Date().getFullYear();
        const data = await api(`/api/taxes?year=${yr}`);
        state.lastData.taxes = data;
        content.innerHTML = V.renderModuleModeStrip("taxes", data, state) + V.renderTaxes(data);
      } else if (state.view === "investments") {
        const yr = state.meta.settings.tax_year || new Date().getFullYear();
        const data = await api(`/api/investments?year=${yr}`);
        state.lastData.investments = data;
        content.innerHTML = V.renderModuleModeStrip("investments", data, state) + V.renderInvestments(data);
        requestAnimationFrame(() => drawInvestmentCharts(data));
      } else if (state.view === "k401") {
        const data = await api("/api/401k");
        state.lastData.k401 = data;
        content.innerHTML = V.renderModuleModeStrip("k401", data, state) + V.render401k(data, state.mode, state);
        bind401kEvents(data);
        requestAnimationFrame(() => draw401kCharts(data));
      } else if (state.view === "settings") {
        // Render instantly from cache if available while refreshing fresh data
        const cached = state.lastData.settingsBundle;
        if (cached) {
          content.innerHTML = V.renderSettings(cached.settings, cached.rules, cached.budgets, state.meta.categories, cached.logs, cached.diag, state, cached.categoryObjs || []);
          bindSettingsEvents();
        }
        const [settings, rulesRes, budgetsRes, logsRes, diagRes, catsRes, backupsRes, gitRes, depsRes, ldRes, notifRes, iconsRes, syncCfgRes, emailStatRes, locksRes, jointRes] = await Promise.all([
          api("/api/settings"),
          api("/api/rules"),
          api("/api/budgets"),
          api("/api/import/logs"),
          api("/api/system/diagnostics"),
          api("/api/categories"),
          api("/api/backups").catch(() => null),
          api("/api/updates/git-status").catch(() => null),
          api("/api/system/dependencies").catch(() => null),
          api("/api/lockdown/status").catch(() => null),
          api("/api/notifications/status").catch(() => null),
          api("/api/icons").catch(() => null),
          api("/api/sync/config").catch(() => null),
          api("/api/email/status").catch(() => null),
          api("/api/locks").catch(() => null),
          api("/api/joint").catch(() => null),
        ]);
        if (_mySeq !== _renderSeq || state.view !== "settings") return;
        if (emailStatRes) {
          state.email.accounts = emailStatRes.accounts || [];
          state.email.providerPresets = emailStatRes.provider_presets || {};
          state.email.telemetry = emailStatRes.telemetry || {};
          updateSidebarMailBadge(emailStatRes.telemetry);
        }
        if (backupsRes) state.lastData.backups = backupsRes;
        if (gitRes) state.lastData.gitStatus = gitRes;
        if (depsRes) state.lastData.systemDeps = depsRes;
        if (ldRes) state.lastData.lockdown = ldRes;
        if (locksRes) state.lastData.locks = locksRes;
        if (jointRes) state.lastData.joint = jointRes;
        if (notifRes) state.lastData.notifStatus = notifRes;
        if (syncCfgRes) {
          state.sync.config = syncCfgRes;
          updateSidebarSyncBtn();
          if ((state.settingsTab === "sync" || state.settingsTab === "online_account" || state.settingsTab === "lockdown") && syncCfgRes.has_token) {
            loadSyncState({ includeRemote: true, rerender: true }).catch(() => {});
          }
          if (state.settingsTab === "bank_sync") {
            loadTellerState({ rerender: true }).catch(() => {});
          }
          if (state.settingsTab === "joint" && syncCfgRes.has_token && (settings.feature_sync_enabled !== "false")) {
            syncRelay("GET", "/sync/v1/links").then((lr) => {
              if (lr && lr.ok) {
                state.lastData.syncLinks = (lr.data && lr.data.links) || [];
                if (state.view === "settings" && state.settingsTab === "joint" && state.lastData.settingsBundle) {
                  const c = state.lastData.settingsBundle;
                  renderSettingsPreserveScroll(V.renderSettings(c.settings, c.rules, c.budgets, state.meta.categories, c.logs, c.diag, state, c.categoryObjs || []));
                  bindSettingsEvents();
                  bindDirectContentButtons();
                }
              }
            }).catch(() => {});
          }
          if (state.settingsTab === "storage") {
            loadStorageState({ includeSync: Boolean(syncCfgRes.has_token), rerender: true }).catch(() => {});
          }
        }
        if (iconsRes) {
          state.lastData.customIcons = iconsRes.icons || [];
          state.lastData.customIconsDir = iconsRes.dir || "data/custom_icons";
        }
        const categoryObjs = (catsRes && catsRes.categories) || [];
        state.meta.settings = settings;
        state.meta.categories = categoryObjs.map((c) => c.name);
        state.lastData.settingsBundle = {
          settings,
          rules: rulesRes.rules || [],
          budgets: budgetsRes.budgets || [],
          logs: logsRes.logs || [],
          diag: diagRes || {},
          categoryObjs,
        };
        updateChrome();
        const _ae = document.activeElement;
        const _editingInside = Boolean(_ae && content.contains(_ae) && /^(INPUT|TEXTAREA|SELECT)$/.test(_ae.tagName));
        const _userTouched = _contentInteractSeq !== _myInteract;
        if (_mySeq === _renderSeq && state.view === "settings" && !_editingInside && !_userTouched) {
          content.innerHTML = V.renderSettings(settings, rulesRes.rules || [], budgetsRes.budgets || [], state.meta.categories, logsRes.logs || [], diagRes || {}, state, categoryObjs);
          bindSettingsEvents();
        }
      } else if (state.view === "notes") {
        const params = new URLSearchParams();
        if (state.notesFolder) params.set("folder_id", state.notesFolder);
        if (state.notesAccount) params.set("account_id", state.notesAccount);
        if (state.notesSearch) params.set("search", state.notesSearch);
        const [data, accRes] = await Promise.all([api(`/api/notes?${params.toString()}`), api("/api/accounts")]);
        state.accounts = accRes.accounts;
        state.lastData.notes = data;
        content.innerHTML = V.renderNotes(data, state.accounts, state);
        bindNotesEvents();
      } else if (state.view === "vehicles") {
        const [data, accRes] = await Promise.all([api("/api/vehicles"), api("/api/accounts")]);
        state.accounts = accRes.accounts;
        state.lastData.vehicles = data;
        content.innerHTML = V.renderModuleModeStrip("vehicles", data, state) + V.renderVehicles(data, state);
        bindVehicleEvents();
      } else if (state.view === "schedule") {
        const data = await api("/api/schedule");
        state.lastData.schedule = data;
        content.innerHTML = V.renderModuleModeStrip("schedule", data, state) + V.renderSchedule(data, state);
      } else if (state.view === "assignments") {
        const p = new URLSearchParams();
        Object.entries(state.assignFilters).forEach(([k, v]) => { if (v) p.set(k, v); });
        const data = await api(`/api/assignments?${p.toString()}`);
        state.lastData.assignments = data;
        content.innerHTML = V.renderModuleModeStrip("assignments", data, state) + V.renderAssignments(data, state);
        bindAssignmentEvents();
      } else if (state.view === "work_schedule") {
        const data = await api("/api/shifts");
        state.jobs = data.jobs || [];
        state.lastData.work_schedule = data;
        content.innerHTML = V.renderModuleModeStrip("work_schedule", data, state) + V.renderWorkSchedule(data);
      } else if (state.view === "safe_vault") {
        await loadVaultView("safe_vault", content);
      } else if (state.view === "passwords") {
        await loadVaultView("passwords", content);
      } else if (state.view === "tax_center") {
        const yq = state.taxCenterYear ? `?year=${encodeURIComponent(state.taxCenterYear)}` : "";
        const data = await api(`/api/tax-center${yq}`);
        state.taxCenterYear = String(data.tax_year);
        state.lastData.tax_center = data;
        content.innerHTML = V.renderTaxCenter(data, state);
        bindTaxCenterEvents(data);
      } else if (state.view === "reminders") {
        const data = await api("/api/reminders");
        state.lastData.reminders = data;
        content.innerHTML = V.renderReminders(data, state);
        bindRemindersEvents();
      } else if (state.view === "routines") {
        await loadAndRenderRoutines();
      } else if (state.view === "shopping") {
        await loadAndRenderShopping();
      } else if (state.view === "email") {
        await loadAndRenderEmail();
      } else if (state.view === "calendar") {
        const data = await api(`/api/calendar?year=${state.calYear}&month=${state.calMonth}`);
        state.calYear = data.year;
        state.calMonth = data.month;
        state.lastData.calendar = data;
        content.innerHTML = V.renderCalendar(data, state);
        bindCalendarEvents();
      } else if (state.view === "planner") {
        const pDate = state.plannerDate || "";
        const pView = state.plannerView || "week";
        const data = await api(`/api/planner?date=${encodeURIComponent(pDate)}&view=${encodeURIComponent(pView)}`);
        state.plannerDate = data.focus_date;
        state.lastData.planner = data;
        content.innerHTML = V.renderPlanner(data, state);
        bindPlannerEvents();
      } else if (state.view === "disc_golf") {
        const data = await api("/api/disc-golf");
        state.lastData.disc_golf = data;
        content.innerHTML = V.renderModuleModeStrip("disc_golf", data, state) + V.renderDiscGolf(data, state);
        requestAnimationFrame(() => drawDiscGolfCharts(data));
      } else if (state.view === "wellness") {
        const data = await api("/api/wellness");
        state.lastData.wellness = data;
        content.innerHTML = V.renderModuleModeStrip("wellness", data, state) + V.renderWellness(data, state);
        requestAnimationFrame(() => drawWellnessCharts(data));
      } else if (state.view === "medications") {
        const md = state.medDate || "";
        const data = await api(`/api/medications${md ? "?date=" + encodeURIComponent(md) : ""}`);
        state.medDate = data.focus_date;
        state.lastData.medications = data;
        content.innerHTML = V.renderMedications(data, state);
        bindMedicationsEvents();
      } else if (state.view === "anger") {
        if ((state.meta.settings && state.meta.settings.anger_mgmt_enabled) !== "true") {
          content.innerHTML = `<div class="card"><div class="card-title">🧘 Anger Management is Disabled</div><div class="muted mt-8">Enable this tab in <strong>Settings → Developer Mode</strong> first.</div></div>`;
        } else {
          const data = await api("/api/anger");
          state.lastData.anger = data;
          content.innerHTML = V.renderAngerManagement(data, state.meta.settings || {}, state);
          bindAngerEvents();
        }
      } else if (state.view === "everything") {
        const data = await api("/api/everything");
        state.lastData.everything = data;
        content.innerHTML = V.renderEverything(data, state);
        bindEverythingEvents();
      } else if (state.view === "hunter") {
        if ((state.meta.settings && state.meta.settings.hunter_tracker_enabled) !== "true") {
          content.innerHTML = `<div class="card"><div class="card-title">🕵️ Hunter Tracker is Disabled</div><div class="muted mt-8">This joke tab is strictly Dev-Only. Enable it in <strong>Settings → Developer Mode</strong>.</div></div>`;
        } else {
          const data = await api("/api/hunter");
          state.lastData.hunter = data;
          content.innerHTML = V.renderHunterTracker(data, state.meta.settings || {}, state);
          bindHunterEvents();
        }
      } else if (state.view === "running") {
        const wks = Math.max(1, Math.min(52, Number(state.runWeeklyWeeks || state.meta.settings.running_weekly_weeks || 12)));
        const data = await api(`/api/running?weeks=${wks}`);
        state.runWeeklyWeeks = data.weekly_weeks || wks;
        state.lastData.running = data;
        content.innerHTML = V.renderModuleModeStrip("running", data, state) + V.renderRunning(data, state);
        requestAnimationFrame(() => {
          drawRunningCharts(data);
          wireGpsImportUI();
        });
      } else if (state.view === "subscriptions") {
        const data = await api("/api/subscriptions");
        state.lastData.subscriptions = data;
        content.innerHTML = V.renderModuleModeStrip("subscriptions", data, state) + V.renderSubscriptions(data, state);
        requestAnimationFrame(() => {
          drawSubscriptionCharts(data);
          wireSubscriptionUI();
        });
      } else if (state.view === "credit") {
        const data = await api("/api/credit");
        state.lastData.credit = data;
        content.innerHTML = V.renderModuleModeStrip("credit", data, state) + V.renderCredit(data, state);
        requestAnimationFrame(() => drawCreditCharts(data));
      } else if (state.view === "my_day") {
        const data = await api("/api/my-day");
        state.lastData.my_day = data;
        content.innerHTML = V.renderMyDay(data);
      } else if (state.view === "daily_checkin") {
        const qs = state.checkinDate ? `?date=${encodeURIComponent(state.checkinDate)}` : "";
        const data = await api(`/api/daily-checkin${qs}`);
        state.lastData.daily_checkin = data;
        content.innerHTML = V.renderDailyCheckin(data, state);
        requestAnimationFrame(() => wireDailyCheckinUI(data));
      } else if (state.view === "help") {
        content.innerHTML = V.renderHelp(state);
        bindHelpEvents();
      } else if (state.view === "changelog") {
        const data = await api("/api/changelog");
        state.lastData.changelog = data;
        const paintChangelog = () => {
          content.innerHTML = V.renderChangelog(state.lastData.changelog, state);
          document.querySelectorAll("[data-cl-filter]").forEach((btn) => {
            btn.onclick = () => {
              state.changelogFilter = btn.dataset.clFilter || "all";
              paintChangelog();
            };
          });
        };
        paintChangelog();
      }
    } catch (err) {
      content.innerHTML = `<div class="card"><div class="neg"><strong>Error loading view:</strong> ${V.esc(err.message)}</div></div>`;
    } finally {
      injectDesktopWizardBanner(content);
      bindDirectContentButtons();
    }
  }

  /* ---------- Interactive Robinhood Charts ---------- */
  function bindHeroHover(valEl, deltaEl, defaultVal, defaultDelta, defaultPct, defaultLabel) {
    return (pt, baseline) => {
      if (!valEl || !deltaEl) return;
      if (!pt) {
        const pos = defaultDelta >= 0;
        valEl.textContent = V.money(defaultVal);
        deltaEl.innerHTML = `<span class="${pos ? "pos" : "neg"}">${V.money(defaultDelta, true)} (${V.pct(defaultPct, true)})</span><span class="rh-delta-label">${defaultLabel}</span>`;
      } else {
        const d = pt.value - baseline;
        const p = Math.abs(baseline) > 0.01 ? (d / Math.abs(baseline)) * 100 : 0;
        const pos = d >= 0;
        valEl.textContent = V.money(pt.value);
        deltaEl.innerHTML = `<span class="${pos ? "pos" : "neg"}">${V.money(d, true)} (${V.pct(p, true)})</span><span class="rh-delta-label">${pt.date || pt.label}</span>`;
      }
    };
  }

  function drawCompleteOverviewCharts(data) {
    const el = document.getElementById("co-nw-chart");
    if (!el || !data.finance) return;
    const nw = data.finance.net_worth;
    C.drawRobinhoodLine(el, {
      height: 195,
      points: nw.series,
      onHover: bindHeroHover(
        document.getElementById("co-hero-val"),
        document.getElementById("co-hero-delta"),
        nw.current,
        nw.delta,
        nw.delta_pct,
        `${data.range} • Hover to scrub`
      ),
    });
  }

  function drawOverviewCharts(data) {
    const nw = data.net_worth;
    C.drawRobinhoodLine(document.getElementById("hero-nw-chart"), {
      height: 235,
      points: nw.series,
      onHover: bindHeroHover(
        document.getElementById("hero-value"),
        document.getElementById("hero-delta"),
        nw.current,
        nw.delta,
        nw.delta_pct,
        `${data.range} • Hover chart to scrub`
      ),
    });

    const wCanvas = document.getElementById("weekly-bars-chart");
    if (wCanvas && data.weekly_history) {
      C.drawBarChart(wCanvas, {
        height: 215,
        labels: data.weekly_history.map((w) => w.label),
        series: [
          { name: "Pay", values: data.weekly_history.map((w) => w.income), color: "#00c805" },
          { name: "Spending", values: data.weekly_history.map((w) => w.spending), color: "#ff5000" },
        ],
        tooltipEl: document.getElementById("weekly-bars-tip"),
      });
    }
  }

  function drawMetricsCharts(m) {
    const nw = m.net_worth_series;
    const nwStart = nw.length ? nw[0].value : 0;
    const nwEnd = nw.length ? nw[nw.length - 1].value : 0;
    const nwDelta = nwEnd - nwStart;
    const nwPct = Math.abs(nwStart) > 0.01 ? (nwDelta / Math.abs(nwStart)) * 100 : 0;

    C.drawRobinhoodLine(document.getElementById("metrics-nw-chart"), {
      height: 235,
      points: nw,
      onHover: bindHeroHover(
        document.getElementById("metrics-hero-val"),
        document.getElementById("metrics-hero-delta"),
        nwEnd,
        nwDelta,
        nwPct,
        `${m.range} • ${m.granularity} buckets`
      ),
    });

    C.drawBarChart(document.getElementById("metrics-cashflow-bars"), {
      height: 220,
      valueFormat: "money",
      chartType: state.meta.settings.chart_type_cashflow || "bar",
      labels: m.cashflow_series.map((x) => x.label),
      series: [
        { name: "Income", values: m.cashflow_series.map((x) => x.income), color: "#00c805" },
        { name: "Spending", values: m.cashflow_series.map((x) => x.spending), color: "#ff5000" },
      ],
      tooltipEl: document.getElementById("metrics-bars-tip"),
    });

    C.drawRobinhoodLine(document.getElementById("metrics-cum-line"), {
      height: 220,
      points: m.cashflow_series.map((x) => ({ label: x.label, date: x.date, value: x.cumulative_net })),
    });
  }

  function drawSparkCharts(data) {
    const s = data.summary;
    const valEl = document.getElementById("spark-hero-val");
    const deltaEl = document.getElementById("spark-hero-delta");
    C.drawRobinhoodLine(document.getElementById("spark-trend-chart"), {
      height: 235,
      points: data.trend,
      color: "#00c805",
      onHover: (pt) => {
        if (!valEl || !deltaEl) return;
        if (!pt) {
          valEl.innerHTML = `${V.money(s.avg_weekly_gross)}<span style="font-size:15px;color:var(--text-muted);font-weight:500"> /wk avg</span>`;
          deltaEl.innerHTML = `<span class="pos">${s.weeks_logged} weeks logged</span><span class="rh-delta-label">Hover to inspect weekly gross, tips &amp; $/hr</span>`;
        } else {
          valEl.textContent = V.money(pt.value);
          deltaEl.innerHTML = `<span class="pos">${V.money(pt.tips)} tips • ${pt.mileage} mi</span><span class="rh-delta-label">${pt.label} • ${V.money(pt.hourly)}/hr • ${V.money(pt.pay_per_mile)}/mi</span>`;
        }
      },
    });

    const recent = data.trend.slice(-8);
    C.drawBarChart(document.getElementById("spark-bars-chart"), {
      height: 195,
      labels: recent.map((x) => x.label),
      series: [
        { name: "Base+Bonus", values: recent.map((x) => x.base), color: "#3b82f6" },
        { name: "Tips", values: recent.map((x) => x.tips), color: "#00c805" },
      ],
      tooltipEl: document.getElementById("spark-bars-tip"),
    });
  }

  function drawPaystubCharts(data) {
    const s = data.summary;
    const valEl = document.getElementById("paystub-hero-val");
    const deltaEl = document.getElementById("paystub-hero-delta");
    C.drawRobinhoodLine(document.getElementById("paystub-trend-chart"), {
      height: 225,
      points: data.trend,
      color: "#3b82f6",
      onHover: (pt) => {
        if (!valEl || !deltaEl) return;
        if (!pt) {
          valEl.innerHTML = `${V.money(s.avg_biweekly_net)}<span style="font-size:15px;color:var(--text-muted);font-weight:500"> /check avg</span>`;
          deltaEl.innerHTML = `<span class="pos">${V.money(s.avg_hourly_net)}/hr take-home</span><span class="rh-delta-label">${V.money(s.avg_hourly_gross)}/hr gross</span>`;
        } else {
          valEl.textContent = V.money(pt.value);
          deltaEl.innerHTML = `<span class="pos">Gross ${V.money(pt.gross)}</span><span class="rh-delta-label">${pt.date} • ${pt.hours} hrs • Taxes ${V.money(pt.taxes)}</span>`;
        }
      },
    });
  }

  /* ---------- Household / Joint Owner Picker Helpers (v3.18.0) ---------- */
  function _getJointMembers() {
    if (state.meta && Array.isArray(state.meta.joint_members)) return state.meta.joint_members;
    if (state.lastData && state.lastData.joint && Array.isArray(state.lastData.joint.members)) return state.lastData.joint.members;
    return [];
  }
  function _isJointModuleEnabled(tableName) {
    const st = (state.meta && state.meta.settings) || {};
    if (st.feature_joint_enabled === "false") return false;
    const raw = String(st.joint_enabled_modules || "jobs,accounts,transactions,subscriptions,goals,shopping_lists,reminders,routines,vehicles,notes");
    const set = new Set(raw.split(",").map((s) => s.trim()).filter(Boolean));
    return set.has(tableName);
  }
  function buildJointAssignField(tableName, existingId = null) {
    const mems = _getJointMembers();
    if (mems.length < 2 || !_isJointModuleEnabled(tableName)) return "";
    const cur = (existingId != null && state.meta && state.meta.joint_scopes_map)
      ? state.meta.joint_scopes_map[`${tableName}:${existingId}`]
      : null;
    let curVal = "";
    if (cur) {
      if (cur.scope === "member" && cur.member_id != null) curVal = `member:${cur.member_id}`;
      else curVal = cur.scope || "";
    }
    return `<div class="form-field full">
      <label>👥 Assign To / Owner (Household)</label>
      <select name="joint_assign">
        <option value="" ${curVal === "" ? "selected" : ""}>— Default / Unassigned —</option>
        <option value="joint" ${curVal === "joint" ? "selected" : ""}>👥 Joint / Shared (50/50 or default split)</option>
        <option value="personal" ${curVal === "personal" ? "selected" : ""}>👤 Personal Only</option>
        ${mems.map((m) => `<option value="member:${m.id}" ${curVal === `member:${m.id}` ? "selected" : ""}>${V.esc(m.emoji || "👤")} ${V.esc(m.name)} (${V.esc(m.role || "Member")})</option>`).join("")}
      </select>
    </div>`;
  }
  async function applyJointAssignFromForm(formEl, tableName, recordId) {
    const sel = formEl && formEl.querySelector ? formEl.querySelector('select[name="joint_assign"]') : null;
    if (!sel || !recordId) return;
    const val = sel.value;
    try {
      if (!val) {
        await api("/api/joint/scope/clear", { method: "POST", body: JSON.stringify({ table_name: tableName, record_id: Number(recordId) }) });
        if (state.meta && state.meta.joint_scopes_map) delete state.meta.joint_scopes_map[`${tableName}:${recordId}`];
      } else if (val.startsWith("member:")) {
        const member_id = Number(val.slice(7));
        const res = await api("/api/joint/scope", { method: "POST", body: JSON.stringify({ table_name: tableName, record_id: Number(recordId), scope: "member", member_id }) });
        if (state.meta && state.meta.joint_scopes_map && res.scope) state.meta.joint_scopes_map[`${tableName}:${recordId}`] = res.scope;
      } else {
        const res = await api("/api/joint/scope", { method: "POST", body: JSON.stringify({ table_name: tableName, record_id: Number(recordId), scope: val }) });
        if (state.meta && state.meta.joint_scopes_map && res.scope) state.meta.joint_scopes_map[`${tableName}:${recordId}`] = res.scope;
      }
    } catch {}
  }

  function parseCreditAlertText(rawText) {
    const txt = String(rawText || "");
    const scoreMatches = txt.match(/\b([3-8]\d{2})\b/g) || [];
    const score = scoreMatches.map(Number).find((n) => n >= 300 && n <= 850) || null;
    const low = txt.toLowerCase();
    const bureau = low.includes("transunion") ? "transunion" : low.includes("equifax") ? "equifax" : low.includes("experian") ? "experian" : "experian";
    const model = low.includes("vantage") ? "VantageScore 3.0" : (low.includes("fico 9") ? "FICO 9" : "FICO 8");
    const dateM = txt.match(/\b(\d{4}-\d{2}-\d{2})\b/);
    const dt = dateM ? dateM[1] : todayISO();
    const deltaM = txt.match(/\(([+-]\d{1,3})\)/);
    return { score, bureau, model, date: dt, delta: deltaM ? deltaM[1] : "" };
  }

  function openCreditSyncHelperModal() {
    const html = `<form id="credit-helper-form" class="form-grid" data-no-draft="1">
      <div class="form-field full" style="background:rgba(245,158,11,0.1);border:1px solid rgba(245,158,11,0.35);border-radius:10px;padding:10px 12px;font-size:12px;line-height:1.45">
        <strong>Why no direct live bureau API?</strong> Equifax, Experian, and TransUnion do not offer free personal APIs to individuals due to FCRA permissible-purpose laws, business vetting, and per-pull fees (Plaid's free Trial Plan also excludes Consumer Report / Check). Use the free local helpers below instead!
      </div>
      <div class="form-field full">
        <label>Paste Credit Alert Email / SMS Text (auto-detects Bureau, Score &amp; Model)</label>
        <textarea name="alert_text" rows="3" placeholder="e.g. Your Experian FICO Score is 742 (+8) as of 2026-12-23"></textarea>
      </div>
      <div class="form-field full" style="display:flex;gap:8px;flex-wrap:wrap">
        <button type="button" class="btn btn-primary btn-sm" id="btn-ch-parse">⚡ Parse Alert &amp; Save Score</button>
        <button type="button" class="btn btn-ghost btn-sm" id="btn-ch-remind">🔔 Set Monthly Check Reminder</button>
      </div>
      <div class="form-field full">
        <label>Bulk Import CSV Lines (<code>date,bureau,score,model</code>)</label>
        <textarea name="csv_lines" rows="3" placeholder="2026-11-01,experian,735,FICO 8&#10;2026-12-01,transunion,741,VantageScore 3.0"></textarea>
      </div>
      <div class="form-field full" style="display:flex;gap:8px;flex-wrap:wrap;justify-content:space-between;align-items:center">
        <button type="button" class="btn btn-ghost btn-sm" id="btn-ch-csv">⇪ Import CSV Lines</button>
        <span class="muted" style="font-size:11.5px">Free official weekly reports: <a href="https://www.annualcreditreport.com" target="_blank" rel="noopener">AnnualCreditReport.com</a></span>
      </div>
      <div class="modal-actions full">
        <button type="button" class="btn btn-ghost" onclick="document.getElementById('modal-backdrop').classList.add('hidden')">Close</button>
      </div>
    </form>`;
    openModal("★ Credit Monitoring Helper (Dev Beta)", html, false, { skipDraft: true, skipAutoMode: true });
    document.getElementById("btn-ch-parse").onclick = async () => {
      const f = document.getElementById("credit-helper-form");
      const parsed = parseCreditAlertText(f.alert_text.value);
      if (!parsed.score) { toast("Could not find a valid credit score (300–850) in the pasted text.", true); return; }
      try {
        await api("/api/credit", {
          method: "POST",
          body: JSON.stringify({
            date: parsed.date,
            bureau: parsed.bureau,
            score: parsed.score,
            model: parsed.model,
            source: "Alert Text Parser",
            notes: parsed.delta ? `Change: ${parsed.delta}` : "",
          }),
        });
        toast(`Saved ${parsed.bureau.toUpperCase()} ${parsed.score} (${parsed.model}) ✓`);
        f.alert_text.value = "";
        await renderCurrentView();
      } catch (err) { toast(err.message, true); }
    };
    document.getElementById("btn-ch-csv").onclick = async () => {
      const f = document.getElementById("credit-helper-form");
      const lines = String(f.csv_lines.value || "").split(/\r?\n/).map((l) => l.trim()).filter(Boolean);
      let added = 0;
      for (const ln of lines) {
        const parts = ln.split(",").map((s) => s.trim());
        if (parts.length < 3) continue;
        const sc = parseInt(parts[2], 10);
        if (Number.isNaN(sc) || sc < 300 || sc > 850) continue;
        try {
          await api("/api/credit", {
            method: "POST",
            body: JSON.stringify({
              date: parts[0] || todayISO(),
              bureau: (parts[1] || "experian").toLowerCase(),
              score: sc,
              model: parts[3] || "FICO 8",
              source: "CSV Quick Import",
            }),
          });
          added += 1;
        } catch {}
      }
      if (added) { toast(`Imported ${added} credit score snapshot(s) ✓`); f.csv_lines.value = ""; await renderCurrentView(); }
      else toast("No valid rows found (expected: YYYY-MM-DD,bureau,score,model).", true);
    };
    document.getElementById("btn-ch-remind").onclick = async () => {
      try {
        const d = new Date();
        d.setMonth(d.getMonth() + 1);
        const due = d.toISOString().slice(0, 10);
        await api("/api/reminders", {
          method: "POST",
          body: JSON.stringify({ title: "Check free credit score (Experian / Credit Karma / AnnualCreditReport.com)", due_date: due, category: "Finance", recurrence: "monthly", notes: "Paste the alert into Credit Monitoring Helper to log it." }),
        });
        toast("Monthly credit check reminder created 🔔");
      } catch (err) { toast(err.message, true); }
    };
  }

  /* ---------- Modals for Adding / Editing ---------- */
  function openTransactionModal(existing = null) {
    const settings = (state.meta && state.meta.settings) || {};
    const devAll = settings.dev_show_all_form_fields === "true";
    const isAdvMode = ["advanced", "analyst"].includes(String(settings.mode || "basic").toLowerCase());
    const tx = existing || { date: todayISO(), type: "expense", category: "Groceries", status: "cleared", account_id: state.accounts[0]?.id || "" };
    const isSyncedTx = Boolean(existing && (["plaid", "teller", "csv", "ofx", "qfx"].includes(String(existing.source || "").toLowerCase()) || existing.external_id || Number(existing.manual_override) === 1));
    const html = `<form id="tx-modal-form" class="form-grid">
      <div class="form-field">
        <label>Type</label>
        <select name="type" id="tx-mod-type">
          ${["expense", "income", "payment", "transfer", "investment", "deposit", "refund"].map((t) => `<option value="${t}" ${tx.type === t ? "selected" : ""}>${t}</option>`).join("")}
        </select>
      </div>
      <div class="form-field">
        <label>Amount ($)</label>
        <input type="number" step="0.01" name="amount" value="${V.esc(tx.amount ?? "")}" placeholder="0.00" required />
      </div>
      <div class="form-field">
        <label>Date</label>
        <input type="date" name="date" value="${V.esc(tx.date)}" required />
      </div>
      <div class="form-field" data-tx-field="account_id">
        <label id="tx-mod-acc-lbl">Account</label>
        <select name="account_id">
          <option value="">— No account —</option>
          ${state.accounts.map((a) => `<option value="${a.id}" ${String(tx.account_id) === String(a.id) ? "selected" : ""}>${V.esc(a.name)}</option>`).join("")}
        </select>
      </div>
      <div class="form-field hidden" data-tx-field="to_account_id">
        <label>To Account</label>
        <select name="to_account_id">
          <option value="">— Select destination —</option>
          ${state.accounts.map((a) => `<option value="${a.id}" ${String(tx.to_account_id) === String(a.id) ? "selected" : ""}>${V.esc(a.name)}</option>`).join("")}
        </select>
      </div>
      <div class="form-field full">
        <label>Description</label>
        <input name="description" value="${V.esc(tx.description || "")}" placeholder="e.g. Walmart groceries, Maverik gas, Paycheck..." required />
      </div>
      <div class="form-field" data-tx-field="category">
        <label>Category</label>
        <select name="category">
          ${state.meta.categories.map((c) => `<option ${tx.category === c ? "selected" : ""}>${V.esc(c)}</option>`).join("")}
        </select>
      </div>
      <div class="form-field" data-tx-field="status">
        <label>Status</label>
        <select name="status">
          <option value="cleared" ${tx.status === "cleared" ? "selected" : ""}>Cleared</option>
          <option value="pending" ${tx.status === "pending" ? "selected" : ""}>Pending</option>
          <option value="posted" ${tx.status === "posted" ? "selected" : ""}>Posted</option>
        </select>
      </div>
      <div class="form-field full" data-tx-field="notes">
        <label>Notes (optional)</label>
        <input name="notes" value="${V.esc(tx.notes || "")}" />
      </div>
      <div class="form-field" data-tx-field="is_tax_deductible">
        <label class="checkbox-row"><input type="checkbox" name="is_tax_deductible" ${tx.is_tax_deductible ? "checked" : ""} /> Tax deductible (1099 / business)</label>
      </div>
      ${!existing ? `<div class="form-field"><label class="checkbox-row"><input type="checkbox" name="update_balance" checked /> Update account balance</label></div>` : ""}
      ${isSyncedTx ? `<div class="form-field full"><label class="checkbox-row"><input type="checkbox" name="manual_override" checked /> 🔒 Protect from auto-sync overwrite (keeps your edits if bank re-syncs)</label></div>` : ""}
      ${buildJointAssignField("transactions", existing ? existing.id : null)}
      <div class="modal-actions full">
        <button type="button" class="btn btn-ghost" onclick="document.getElementById('modal-backdrop').classList.add('hidden')">Cancel</button>
        <button type="submit" class="btn btn-primary">${existing ? "Save Changes" : "Add Transaction"}</button>
      </div>
    </form>`;
    openModal(existing ? "Edit Transaction" : "Add Transaction", html);
    const formEl = document.getElementById("tx-modal-form");
    const typeSel = document.getElementById("tx-mod-type");
    const accLbl = document.getElementById("tx-mod-acc-lbl");
    const setTxVis = (key, show) => {
      const wrap = formEl.querySelector(`[data-tx-field="${key}"]`);
      if (wrap) wrap.classList.toggle("hidden", !show);
    };
    const applyTxFieldVis = () => {
      const mMode = formEl.dataset.modalMode || (isAdvMode ? "advanced" : "basic");
      const showAll = devAll || mMode === "all";
      const advOn = mMode === "advanced" || showAll;
      const ty = typeSel.value;
      const isTr = ty === "transfer";
      if (accLbl) {
        accLbl.textContent = isTr ? "From Account" : (ty === "income" || ty === "deposit" ? "Deposit To" : (ty === "payment" ? "Payment Account" : (ty === "investment" ? "Investment / Source Account" : "Account")));
      }
      setTxVis("to_account_id", isTr || showAll);
      setTxVis("category", !isTr || showAll);
      setTxVis("status", advOn || Boolean(existing && tx.status && tx.status !== "cleared"));
      setTxVis("notes", advOn || Boolean(existing && tx.notes));
      setTxVis("is_tax_deductible", showAll || ((advOn || Boolean(existing && tx.is_tax_deductible)) && ["expense", "refund"].includes(ty)));
    };
    typeSel.addEventListener("change", applyTxFieldVis);
    formEl.addEventListener("ll-modal-mode", applyTxFieldVis);
    applyTxFieldVis();
    formEl.onsubmit = async (e) => {
      e.preventDefault();
      const payload = formToObj(e.target);
      delete payload.joint_assign;
      if (!devAll) {
        formEl.querySelectorAll("[data-tx-field].hidden input, [data-tx-field].hidden select").forEach((inp) => {
          if (inp.name) delete payload[inp.name];
        });
      }
      if (payload.type === "transfer" && !payload.category) payload.category = "Transfer";
      if (payload.type === "transfer" && !existing && (!payload.account_id || !payload.to_account_id || String(payload.account_id) === String(payload.to_account_id))) {
        toast("Pick two different accounts for a transfer.", true);
        return;
      }
      try {
        let savedId = existing ? existing.id : null;
        if (existing) await api(`/api/transactions/${existing.id}`, { method: "PUT", body: JSON.stringify(payload) });
        else {
          const created = await api("/api/transactions", { method: "POST", body: JSON.stringify(payload) });
          savedId = created && created.id;
        }
        if (savedId) await applyJointAssignFromForm(e.target, "transactions", savedId);
        closeModal();
        toast(existing ? (isSyncedTx && payload.manual_override !== false ? "Transaction updated & protected from sync 🔒" : "Transaction updated") : "Transaction added");
        await renderCurrentView();
      } catch (err) {
        toast(err.message, true);
      }
    };
  }

  function openAccountModal(existing = null) {
    const settings = (state.meta && state.meta.settings) || {};
    const devAll = settings.dev_show_all_form_fields === "true";
    const isAdvMode = ["advanced", "analyst"].includes(String(settings.mode || "basic").toLowerCase());
    const a = existing || { type: "checking", balance: 0, installments_total: null, installments_paid: null };
    const types = Object.entries(state.meta.account_types);
    const html = `<form id="acc-modal-form" class="form-grid">
      <div class="form-field">
        <label>Account Type</label>
        <select name="type" id="acc-mod-type">
          ${types.map(([k, v]) => `<option value="${k}" ${a.type === k ? "selected" : ""}>${V.esc(v.label)}</option>`).join("")}
        </select>
      </div>
      <div class="form-field">
        <label>Account Name</label>
        <input name="name" value="${V.esc(a.name || "")}" placeholder="e.g. Main Checking, Klarna Laptop" required />
      </div>
      <div class="form-field" data-acc-field="institution">
        <label id="acc-mod-inst-lbl">Institution / Provider</label>
        <input name="institution" value="${V.esc(a.institution || "")}" placeholder="SoFi, Discover, Nelnet, Fidelity..." />
      </div>
      <div class="form-field">
        <label id="acc-mod-bal-lbl">Current Balance ($)</label>
        <input type="number" step="0.01" name="balance" value="${V.esc(a.balance ?? 0)}" required />
      </div>
      <div class="form-field" data-acc-field="credit_limit">
        <label>Credit Limit ($)</label>
        <input type="number" step="0.01" name="credit_limit" value="${V.esc(a.credit_limit ?? "")}" placeholder="e.g. 5000" />
      </div>
      <div class="form-field" data-acc-field="original_amount">
        <label id="acc-mod-orig-lbl">Original Loan ($ optional)</label>
        <input type="number" step="0.01" name="original_amount" value="${V.esc(a.original_amount ?? "")}" />
      </div>
      <div class="form-field" data-acc-field="apr">
        <label>APR % (optional)</label>
        <input type="number" step="0.01" name="apr" value="${V.esc(a.apr ?? "")}" />
      </div>
      <div class="form-field" data-acc-field="monthly_payment">
        <label id="acc-mod-pmt-lbl">Monthly Payment ($)</label>
        <input type="number" step="0.01" name="monthly_payment" value="${V.esc(a.monthly_payment ?? "")}" />
      </div>
      <div class="form-field" data-acc-field="due_day">
        <label>Due Day (1–31)</label>
        <input type="number" min="1" max="31" name="due_day" value="${V.esc(a.due_day ?? "")}" />
      </div>
      <div class="form-field" data-acc-field="next_due_date">
        <label>Next Due Date (Pay in 4)</label>
        <input type="date" name="next_due_date" value="${V.esc(a.next_due_date || "")}" />
      </div>
      <div class="form-field" data-acc-field="installments">
        <label>Installments Paid / Total (Pay in 4)</label>
        <div style="display:flex;gap:8px">
          <input type="number" name="installments_paid" value="${V.esc(a.installments_paid ?? "")}" placeholder="Paid (0)" style="width:50%" />
          <input type="number" name="installments_total" value="${V.esc(a.installments_total ?? (a.type === "pay_in_4" ? 4 : ""))}" placeholder="Total (4)" style="width:50%" />
        </div>
      </div>
      <div class="form-field" data-acc-field="target_amount">
        <label>Savings Goal Target ($ optional)</label>
        <input type="number" step="0.01" name="target_amount" value="${V.esc(a.target_amount ?? "")}" />
      </div>
      <div class="form-field full" data-acc-field="notes">
        <label>Notes / Last 4 digits</label>
        <input name="notes" value="${V.esc(a.notes || "")}" />
      </div>
      ${existing ? `<div class="form-field full"><label class="checkbox-row"><input type="checkbox" name="balance_locked" id="acc-mod-bal-lock" ${a.balance_locked ? "checked" : ""} /> 🔒 Lock balance from auto-sync overwrites ${a.teller_synced ? "(auto-locks if you edit this synced balance)" : ""}</label></div>` : ""}
      ${buildJointAssignField("accounts", existing ? existing.id : null)}
      <div class="modal-actions full">
        <button type="button" class="btn btn-ghost" onclick="document.getElementById('modal-backdrop').classList.add('hidden')">Cancel</button>
        <button type="submit" class="btn btn-primary">${existing ? "Save Account" : "Add Account"}</button>
      </div>
    </form>`;
    openModal(existing ? "Edit Account / Debt" : "Add Account / Debt", html);
    const formEl = document.getElementById("acc-modal-form");
    const typeSel = document.getElementById("acc-mod-type");
    const setAccVis = (key, show) => {
      const wrap = formEl.querySelector(`[data-acc-field="${key}"]`);
      if (wrap) wrap.classList.toggle("hidden", !show);
    };
    const applyAccFieldVis = () => {
      const mMode = formEl.dataset.modalMode || (isAdvMode ? "advanced" : "basic");
      const showAll = devAll || mMode === "all";
      const advOn = mMode === "advanced" || showAll;
      const ty = typeSel.value;
      const isDebt = ["credit_card", "pay_in_4", "student_loan", "car_loan", "loan"].includes(ty);
      const isInv = ["roth_ira", "traditional_ira", "brokerage", "401k", "crypto"].includes(ty);
      const isLoan = ["student_loan", "car_loan", "loan"].includes(ty);
      const isP4 = ty === "pay_in_4";
      const isCC = ty === "credit_card";
      const isSav = ty === "savings";
      const isCash = ty === "cash";
      document.getElementById("acc-mod-bal-lbl").textContent = isDebt ? "Amount Owed ($)" : (isInv ? "Current Value ($)" : "Current Balance ($)");
      document.getElementById("acc-mod-inst-lbl").textContent = isP4 ? "Provider (Klarna, Afterpay, Affirm…)" : (isLoan ? "Lender / Institution" : (isInv ? "Broker / Platform" : "Institution / Bank"));
      document.getElementById("acc-mod-orig-lbl").textContent = isP4 ? "Total Purchase Amount ($)" : "Original Loan Amount ($)";
      document.getElementById("acc-mod-pmt-lbl").textContent = isP4 ? "Installment Payment ($)" : (isCC ? "Minimum / Monthly Payment ($)" : "Monthly Payment ($)");
      setAccVis("institution", showAll || !isCash);
      setAccVis("credit_limit", showAll || isCC);
      setAccVis("original_amount", showAll || isP4 || (isLoan && advOn));
      setAccVis("apr", showAll || ((isCC || isLoan) && advOn));
      setAccVis("monthly_payment", showAll || isP4 || isLoan || (isCC && advOn));
      setAccVis("due_day", showAll || isCC || isLoan);
      setAccVis("next_due_date", showAll || isP4);
      setAccVis("installments", showAll || isP4);
      setAccVis("target_amount", showAll || isSav);
      setAccVis("notes", advOn || isCash || Boolean(existing && a.notes));
    };
    typeSel.addEventListener("change", applyAccFieldVis);
    formEl.addEventListener("ll-modal-mode", applyAccFieldVis);
    applyAccFieldVis();
    const balInp = formEl.querySelector('input[name="balance"]');
    const lockChk = document.getElementById("acc-mod-bal-lock");
    if (existing && a.teller_synced && balInp && lockChk) {
      balInp.addEventListener("input", () => {
        if (Math.abs(Number(balInp.value || 0) - Number(a.balance || 0)) >= 0.005) lockChk.checked = true;
      });
    }
    formEl.onsubmit = async (e) => {
      e.preventDefault();
      const payload = formToObj(e.target);
      delete payload.joint_assign;
      if (!devAll) {
        formEl.querySelectorAll("[data-acc-field].hidden input, [data-acc-field].hidden select").forEach((inp) => {
          if (inp.name) delete payload[inp.name];
        });
      }
      try {
        let savedId = existing ? existing.id : null;
        let res = null;
        if (existing) res = await api(`/api/accounts/${existing.id}`, { method: "PUT", body: JSON.stringify(payload) });
        else {
          res = await api("/api/accounts", { method: "POST", body: JSON.stringify(payload) });
          savedId = res && res.id;
        }
        if (savedId) await applyJointAssignFromForm(e.target, "accounts", savedId);
        closeModal();
        toast(existing ? (res && res.auto_locked ? "Account saved & balance locked from bank sync 🔒" : "Account updated") : "Account added");
        await renderCurrentView();
      } catch (err) {
        toast(err.message, true);
      }
    };
  }

  function getDesktopGigPlatforms() {
    const DEFAULTS = [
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
    try {
      const raw = state.meta && state.meta.settings && state.meta.settings.gig_platforms_json;
      const arr = raw ? JSON.parse(raw) : [];
      if (Array.isArray(arr) && arr.length) return arr;
    } catch {}
    return DEFAULTS;
  }

  function openSparkModal(defaultPlatform = "") {
    const ws = mondayISO();
    const allPlats = getDesktopGigPlatforms();
    const enabledPlats = allPlats.filter((p) => p.enabled);
    const pickList = enabledPlats.length ? enabledPlats : allPlats.slice(0, 1);
    const selId = defaultPlatform || (pickList[0] && pickList[0].id) || "spark";
    const html = `<form id="spark-modal-form" class="form-grid">
      <div class="form-field full">
        <label>Gig Platform</label>
        <select name="platform">
          ${pickList.map((p) => `<option value="${V.esc(p.id)}" ${p.id === selId ? "selected" : ""}>${V.esc(p.emoji || "🚗")} ${V.esc(p.name)}</option>`).join("")}
        </select>
      </div>
      <div class="form-field">
        <label>Week Start / Date</label>
        <input type="date" name="week_start" value="${ws}" required />
      </div>
      <div class="form-field">
        <label>Week End (Sunday)</label>
        <input type="date" name="week_end" value="${todayISO()}" required />
      </div>
      <div class="form-field">
        <label>Base / Delivery Pay ($)</label>
        <input type="number" step="0.01" name="base_pay" placeholder="220.00" required />
      </div>
      <div class="form-field">
        <label>Customer Tips ($)</label>
        <input type="number" step="0.01" name="tips" placeholder="95.00" value="0" />
      </div>
      <div class="form-field">
        <label>Incentives / Bonuses ($)</label>
        <input type="number" step="0.01" name="incentives" value="0" />
      </div>
      <div class="form-field">
        <label>Total Mileage (mi)</label>
        <input type="number" step="0.1" name="mileage" placeholder="180.0" required />
      </div>
      <div class="form-field">
        <label>Hours Worked</label>
        <input type="number" step="0.1" name="hours_worked" placeholder="14.0" />
      </div>
      <div class="form-field">
        <label>Trips Completed</label>
        <input type="number" name="trips_count" placeholder="16" value="0" />
      </div>
      <div class="form-field">
        <label>Gas Expense ($)</label>
        <input type="number" step="0.01" name="gas_expense" value="0" />
      </div>
      <div class="form-field">
        <label>Other Spark Expenses ($)</label>
        <input type="number" step="0.01" name="other_expenses" value="0" />
      </div>
      <div class="form-field full">
        <label>Deposit Account</label>
        <select name="deposit_account_id">
          ${state.accounts.filter((a) => ["checking", "deposit", "savings"].includes(a.type)).map((a) => `<option value="${a.id}">${V.esc(a.name)}</option>`).join("")}
        </select>
      </div>
      <div class="form-field full">
        <label>Notes (optional)</label>
        <input name="notes" placeholder="Busy weekend, weather incentive, etc." />
      </div>
      <div class="form-field full">
        <label class="checkbox-row"><input type="checkbox" name="also_log_transaction" checked /> Also add payout to Transactions ledger &amp; account balance</label>
      </div>
      <div class="modal-actions full">
        <button type="button" class="btn btn-ghost" onclick="document.getElementById('modal-backdrop').classList.add('hidden')">Cancel</button>
        <button type="submit" class="btn btn-primary">Save Spark Week</button>
      </div>
    </form>`;
    openModal("Log Walmart Spark Week", html);
    document.getElementById("spark-modal-form").onsubmit = async (e) => {
      e.preventDefault();
      try {
        await api("/api/spark", { method: "POST", body: JSON.stringify(formToObj(e.target)) });
        closeModal();
        toast("Spark week saved & tax estimate updated!");
        await renderCurrentView();
      } catch (err) {
        toast(err.message, true);
      }
    };
  }

  function openJobModal(existing = null) {
    const j = existing || {
      pay_type: "hourly",
      hourly_rate: 16.5,
      salary_annual: 0,
      overtime_multiplier: 1.5,
      pay_frequency: "biweekly",
      default_hours: 60,
      color: "#3b82f6",
      is_active: 1,
    };
    const cashAccs = state.accounts.filter((a) => ["checking", "savings", "deposit"].includes(a.type));
    const html = `<form id="job-modal-form" class="form-grid">
      <div class="form-field">
        <label>Employer / Job Name</label>
        <input name="name" value="${V.esc(j.name || "")}" placeholder="e.g. McDonald's, Target, Freelance" required />
      </div>
      <div class="form-field">
        <label>Role / Position</label>
        <input name="role" value="${V.esc(j.role || "")}" placeholder="Crew Member, Cashier, Tech..." />
      </div>
      <div class="form-field">
        <label>Pay Type</label>
        <select name="pay_type">
          <option value="hourly" ${j.pay_type === "hourly" ? "selected" : ""}>Hourly</option>
          <option value="salary" ${j.pay_type === "salary" ? "selected" : ""}>Salary</option>
        </select>
      </div>
      <div class="form-field">
        <label>Pay Frequency</label>
        <select name="pay_frequency">
          ${["weekly", "biweekly", "semimonthly", "monthly"].map((f) => `<option value="${f}" ${j.pay_frequency === f ? "selected" : ""}>${f}</option>`).join("")}
        </select>
      </div>
      <div class="form-field">
        <label>Hourly Pay Rate ($/hr)</label>
        <input type="number" step="0.01" name="hourly_rate" value="${V.esc(j.hourly_rate ?? 0)}" />
      </div>
      <div class="form-field">
        <label>Annual Salary ($ — if salary)</label>
        <input type="number" step="100" name="salary_annual" value="${V.esc(j.salary_annual ?? 0)}" />
      </div>
      <div class="form-field">
        <label>Default Hours per Pay Period</label>
        <input type="number" step="0.5" name="default_hours" value="${V.esc(j.default_hours ?? 60)}" />
      </div>
      <div class="form-field">
        <label>Overtime Multiplier</label>
        <input type="number" step="0.1" name="overtime_multiplier" value="${V.esc(j.overtime_multiplier ?? 1.5)}" />
      </div>
      <div class="form-field">
        <label>Direct Deposit Account</label>
        <select name="deposit_account_id">
          <option value="">— Choose account —</option>
          ${cashAccs.map((a) => `<option value="${a.id}" ${String(j.deposit_account_id) === String(a.id) ? "selected" : ""}>${V.esc(a.name)}</option>`).join("")}
        </select>
      </div>
      <div class="form-field">
        <label>Accent Color</label>
        <input type="color" name="color" value="${V.esc(j.color || "#3b82f6")}" style="height:38px;padding:3px" />
      </div>
      <div class="form-field full">
        <label>Notes</label>
        <input name="notes" value="${V.esc(j.notes || "")}" placeholder="Shift notes, raise date, etc." />
      </div>
      <div class="form-field full">
        <label class="checkbox-row"><input type="checkbox" name="is_active" ${j.is_active !== 0 ? "checked" : ""} /> Active job (include in projected annual income)</label>
      </div>
      ${buildJointAssignField("jobs", existing ? existing.id : null)}
      <div class="modal-actions full">
        <button type="button" class="btn btn-ghost" onclick="document.getElementById('modal-backdrop').classList.add('hidden')">Cancel</button>
        <button type="submit" class="btn btn-primary">${existing ? "Save Job" : "Add Job"}</button>
      </div>
    </form>`;
    openModal(existing ? `Edit Job — ${j.name}` : "Add New Job", html);
    document.getElementById("job-modal-form").onsubmit = async (e) => {
      e.preventDefault();
      const payload = formToObj(e.target);
      delete payload.joint_assign;
      try {
        let savedId = existing ? existing.id : null;
        if (existing) await api(`/api/jobs/${existing.id}`, { method: "PUT", body: JSON.stringify(payload) });
        else {
          const created = await api("/api/jobs", { method: "POST", body: JSON.stringify(payload) });
          savedId = created && created.id;
        }
        if (savedId) await applyJointAssignFromForm(e.target, "jobs", savedId);
        closeModal();
        toast(existing ? "Job updated!" : "Job added!");
        await renderCurrentView();
      } catch (err) {
        toast(err.message, true);
      }
    };
  }

  function openMakePaymentModal(acc) {
    const cashAccs = state.accounts.filter((a) => ["checking", "savings", "cash"].includes(a.type));
    const defaultAmt = acc.monthly_payment && acc.monthly_payment > 0 ? Math.min(acc.monthly_payment, acc.balance) : acc.balance;
    const html = `<form id="pay-modal-form" class="form-grid">
      <div class="form-field full">
        <div class="alert-banner">
          <div>Paying <strong>${V.esc(acc.name)}</strong> (${V.esc(acc.type_label)}) • Current balance owed: <strong class="neg num">${V.money(acc.balance)}</strong></div>
        </div>
      </div>
      <div class="form-field">
        <label>Payment Amount ($)</label>
        <input type="number" step="0.01" name="amount" value="${Number(defaultAmt || 0).toFixed(2)}" required />
      </div>
      <div class="form-field">
        <label>Payment Date</label>
        <input type="date" name="date" value="${todayISO()}" required />
      </div>
      <div class="form-field full">
        <label>Pay From Account</label>
        <select name="from_account_id">
          <option value="">— Just reduce balance (don't deduct cash) —</option>
          ${cashAccs.map((a) => `<option value="${a.id}">${V.esc(a.name)} (${V.money(a.balance)})</option>`).join("")}
        </select>
      </div>
      ${
        acc.type === "pay_in_4"
          ? `<div class="form-field full"><label class="checkbox-row"><input type="checkbox" name="mark_installment" checked /> Advance installment progress (${acc.installments_paid || 0} → ${Math.min(acc.installments_total || 4, (acc.installments_paid || 0) + 1)}/${acc.installments_total || 4})</label></div>`
          : ""
      }
      <div class="form-field full">
        <label>Notes (optional)</label>
        <input name="notes" placeholder="Monthly payment, extra principal, etc." />
      </div>
      <div class="modal-actions full">
        <button type="button" class="btn btn-ghost" onclick="document.getElementById('modal-backdrop').classList.add('hidden')">Cancel</button>
        <button type="submit" class="btn btn-primary">Submit Payment</button>
      </div>
    </form>`;
    openModal(`Make Payment — ${acc.name}`, html);
    document.getElementById("pay-modal-form").onsubmit = async (e) => {
      e.preventDefault();
      try {
        const res = await api(`/api/accounts/${acc.id}/make-payment`, {
          method: "PUT",
          body: JSON.stringify(formToObj(e.target)),
        });
        closeModal();
        toast(`Paid ${V.money(res.amount_paid)}! New balance: ${V.money(res.new_balance)}`);
        await renderCurrentView();
      } catch (err) {
        toast(err.message, true);
      }
    };
  }

  function drawInvestmentCharts(data) {
    const el = document.getElementById("inv-history-chart");
    if (!el) return;
    const pts = data.history_series || [];
    const s = data.summary;
    const valEl = document.getElementById("inv-hero-val");
    const deltaEl = document.getElementById("inv-hero-delta");
    const ps = data.price_status || {};
    C.drawRobinhoodLine(el, {
      height: 215,
      points: pts,
      onHover: (pt, baseline) => {
        if (!valEl || !deltaEl) return;
        if (!pt) {
          const dPos = (s.day_change || 0) >= 0;
          valEl.textContent = V.money(s.invested_market_value);
          deltaEl.innerHTML = `<span class="${dPos ? "pos" : "neg"}">${V.money(s.day_change || 0, true)} (${V.pct(s.day_change_pct || 0, true)})</span><span class="rh-delta-label">1D • ${ps.last_price_date ? `Last snapshot ${ps.last_price_date}` : "No snapshots yet"}</span>`;
        } else {
          const d = pt.value - baseline;
          const p = Math.abs(baseline) > 0.01 ? (d / Math.abs(baseline)) * 100 : 0;
          valEl.textContent = V.money(pt.value);
          deltaEl.innerHTML = `<span class="${d >= 0 ? "pos" : "neg"}">${V.money(d, true)} (${V.pct(p, true)})</span><span class="rh-delta-label">${pt.date}</span>`;
        }
      },
    });
  }

  function openPriceSnapshotModal() {
    const holdings = state.lastData.investments?.holdings || [];
    if (!holdings.length) {
      toast("Add a holding first before logging prices", true);
      return;
    }
    const html = `<form id="snap-form">
      <div class="form-field mb-12" style="max-width:220px">
        <label>Snapshot Date (e.g. weekly check-in)</label>
        <input type="date" name="date" id="snap-date" value="${todayISO()}" required />
      </div>
      <div class="table-wrap">
        <table>
          <thead><tr><th>Symbol</th><th class="right">Shares</th><th class="right">Current / New Price ($)</th></tr></thead>
          <tbody>
            ${holdings
              .map(
                (h) => `<tr>
                  <td><strong>${V.esc(h.symbol)}</strong><div class="list-sub">${V.esc(h.account_name)}</div></td>
                  <td class="right"><input type="number" step="0.000001" data-snap-shares="${h.id}" value="${h.shares}" style="width:110px;text-align:right" /></td>
                  <td class="right"><input type="number" step="0.01" data-snap-price="${h.id}" data-snap-sym="${V.esc(h.symbol)}" value="${h.current_price}" style="width:120px;text-align:right" required /></td>
                </tr>`
              )
              .join("")}
          </tbody>
        </table>
      </div>
      <div class="muted mt-12" style="font-size:12px">Saves a historical snapshot for every symbol so your portfolio gain/loss curve stays accurate even offline.</div>
      <div class="modal-actions">
        <button type="button" class="btn btn-ghost" onclick="document.getElementById('modal-backdrop').classList.add('hidden')">Cancel</button>
        <button type="submit" class="btn btn-primary">Save Price Snapshot</button>
      </div>
    </form>`;
    openModal("Log Stock / Crypto Prices & Shares", html, true);
    document.getElementById("snap-form").onsubmit = async (e) => {
      e.preventDefault();
      const date = document.getElementById("snap-date").value;
      const items = holdings.map((h) => ({
        holding_id: h.id,
        symbol: h.symbol,
        shares: document.querySelector(`[data-snap-shares="${h.id}"]`).value,
        price: document.querySelector(`[data-snap-price="${h.id}"]`).value,
      }));
      try {
        const res = await api("/api/investments/log-snapshot", { method: "POST", body: JSON.stringify({ date, items }) });
        closeModal();
        toast(`Saved ${res.saved} price snapshots for ${res.date}!`);
        await renderCurrentView();
      } catch (err) {
        toast(err.message, true);
      }
    };
  }

  function drawSchoolCharts(data) {
    const el = document.getElementById("school-bars-chart");
    if (!el || !data.chart_series || !data.chart_series.length) return;
    C.drawBarChart(el, {
      height: 215,
      labels: data.chart_series.map((x) => x.label),
      series: [
        { name: "Cost", values: data.chart_series.map((x) => x.costs), color: "#ff5000" },
        { name: "Free Aid", values: data.chart_series.map((x) => x.free_aid), color: "#00c805" },
        { name: "Loans", values: data.chart_series.map((x) => x.loans), color: "#f5b942" },
      ],
      tooltipEl: document.getElementById("school-bars-tip"),
    });
  }

  function openSemesterModal(existing = null) {
    const curYr = new Date().getFullYear();
    const sem = existing || { term: "Spring", year: curYr + 1, credits: 15, status: "planned", school_name: "" };
    const html = `<form id="sem-modal-form" class="form-grid">
      <div class="form-field">
        <label>Term</label>
        <select name="term" id="sem-term">
          ${["Fall", "Spring", "Summer", "Winter"].map((t) => `<option ${sem.term === t ? "selected" : ""}>${t}</option>`).join("")}
        </select>
      </div>
      <div class="form-field">
        <label>Year</label>
        <input type="number" name="year" id="sem-year" value="${V.esc(sem.year)}" required />
      </div>
      <div class="form-field">
        <label>Display Name</label>
        <input name="name" id="sem-name" value="${V.esc(sem.name || `${sem.term} ${sem.year}`)}" placeholder="e.g. Spring 2027" required />
      </div>
      <div class="form-field">
        <label>Status</label>
        <select name="status">
          ${["planned", "enrolled", "in_progress", "completed"].map((st) => `<option value="${st}" ${sem.status === st ? "selected" : ""}>${st.replace("_", " ")}</option>`).join("")}
        </select>
      </div>
      <div class="form-field">
        <label>School Name</label>
        <input name="school_name" value="${V.esc(sem.school_name || "")}" placeholder="University / College" />
      </div>
      <div class="form-field">
        <label>Planned Credits</label>
        <input type="number" step="0.5" name="credits" value="${V.esc(sem.credits)}" />
      </div>
      <div class="form-field">
        <label>Start Date (optional)</label>
        <input type="date" name="start_date" value="${V.esc(sem.start_date || "")}" />
      </div>
      <div class="form-field">
        <label>Tuition Due Date (optional)</label>
        <input type="date" name="payment_due_date" value="${V.esc(sem.payment_due_date || "")}" />
      </div>
      <div class="form-field full">
        <label>Notes (optional)</label>
        <input name="notes" value="${V.esc(sem.notes || "")}" />
      </div>
      <div class="modal-actions full">
        <button type="button" class="btn btn-ghost" onclick="document.getElementById('modal-backdrop').classList.add('hidden')">Cancel</button>
        <button type="submit" class="btn btn-primary">${existing ? "Save Semester" : "Add Semester"}</button>
      </div>
    </form>`;
    openModal(existing ? `Edit ${sem.name}` : "Add Semester", html);
    const syncName = () => {
      if (!existing) document.getElementById("sem-name").value = `${document.getElementById("sem-term").value} ${document.getElementById("sem-year").value}`;
    };
    document.getElementById("sem-term").onchange = syncName;
    document.getElementById("sem-year").oninput = syncName;
    document.getElementById("sem-modal-form").onsubmit = async (e) => {
      e.preventDefault();
      try {
        if (existing) await api(`/api/school/semesters/${existing.id}`, { method: "PUT", body: JSON.stringify(formToObj(e.target)) });
        else await api("/api/school/semesters", { method: "POST", body: JSON.stringify(formToObj(e.target)) });
        closeModal();
        toast(existing ? "Semester updated!" : "Semester added!");
        await renderCurrentView();
      } catch (err) {
        toast(err.message, true);
      }
    };
  }

  function openSchoolItemModal(semesterId) {
    const html = `<form id="school-item-form" class="form-grid">
      <input type="hidden" name="semester_id" value="${semesterId}" />
      <div class="form-field">
        <label>Category</label>
        <select name="category">
          ${["tuition", "fees", "books", "housing", "meal_plan", "parking", "supplies", "tech", "other"].map((c) => `<option value="${c}">${c.replace("_", " ")}</option>`).join("")}
        </select>
      </div>
      <div class="form-field">
        <label>Amount ($)</label>
        <input type="number" step="0.01" name="amount" placeholder="0.00" required />
      </div>
      <div class="form-field full">
        <label>Description</label>
        <input name="description" placeholder="e.g. Tuition (15 credits), Lab fee, Calc textbook" required />
      </div>
      <div class="form-field full">
        <label>Notes (optional)</label>
        <input name="notes" />
      </div>
      <div class="form-field full">
        <label class="checkbox-row"><input type="checkbox" name="is_paid" /> Already paid</label>
      </div>
      <div class="modal-actions full">
        <button type="button" class="btn btn-ghost" onclick="document.getElementById('modal-backdrop').classList.add('hidden')">Cancel</button>
        <button type="submit" class="btn btn-primary">Add Cost Item</button>
      </div>
    </form>`;
    openModal("Add Itemized School Cost", html);
    document.getElementById("school-item-form").onsubmit = async (e) => {
      e.preventDefault();
      try {
        await api("/api/school/items", { method: "POST", body: JSON.stringify(formToObj(e.target)) });
        closeModal();
        toast("Cost item added!");
        await renderCurrentView();
      } catch (err) {
        toast(err.message, true);
      }
    };
  }

  function openSchoolAidModal(semesterId) {
    const loanAccs = state.accounts.filter((a) => ["student_loan", "loan"].includes(a.type));
    const cashAccs = state.accounts.filter((a) => ["checking", "savings"].includes(a.type));
    const linkOpts = [
      ...loanAccs.map((a) => `<option value="${a.id}">[Loan] ${V.esc(a.name)} (${V.money(a.balance)})</option>`),
      ...cashAccs.map((a) => `<option value="${a.id}">[Cash] ${V.esc(a.name)}</option>`),
    ].join("");
    const html = `<form id="school-aid-form" class="form-grid">
      <input type="hidden" name="semester_id" value="${semesterId}" />
      <div class="form-field">
        <label>Aid / Loan Type</label>
        <select name="aid_type" id="sa-type">
          <option value="scholarship">Scholarship (free)</option>
          <option value="grant">Grant / Pell (free)</option>
          <option value="waiver">Tuition Waiver (free)</option>
          <option value="federal_subsidized">Federal Subsidized Loan</option>
          <option value="federal_unsubsidized">Federal Unsubsidized Loan</option>
          <option value="private_loan">Private Student Loan</option>
          <option value="parent_plus">Parent PLUS Loan</option>
          <option value="cash_payment">Cash / Out-of-Pocket</option>
          <option value="family_529">529 / Family Payment</option>
          <option value="work_study">Work-Study</option>
        </select>
      </div>
      <div class="form-field">
        <label>Amount ($)</label>
        <input type="number" step="0.01" name="amount" placeholder="0.00" required />
      </div>
      <div class="form-field full">
        <label>Name / Description</label>
        <input name="name" placeholder="e.g. Pell Grant, Merit Scholarship, Direct Sub Loan" required />
      </div>
      <div class="form-field">
        <label>Status</label>
        <select name="status">
          <option value="accepted">Accepted</option>
          <option value="pending">Pending</option>
          <option value="disbursed">Disbursed</option>
          <option value="projected">Projected (Future)</option>
          <option value="declined">Declined</option>
        </select>
      </div>
      <div class="form-field">
        <label>Interest Rate % (for loans)</label>
        <input type="number" step="0.01" name="interest_rate" placeholder="e.g. 4.99" />
      </div>
      <div class="form-field">
        <label>Link to Loan / Account</label>
        <select name="linked_account_id">
          <option value="">— None —</option>
          ${linkOpts}
        </select>
      </div>
      <div class="form-field">
        <label>Disbursement Date (optional)</label>
        <input type="date" name="disbursement_date" />
      </div>
      <div class="form-field full">
        <label class="checkbox-row"><input type="checkbox" name="sync_to_loan" /> Immediately add this loan amount to the linked loan account balance</label>
      </div>
      <div class="form-field full">
        <label>Notes (optional)</label>
        <input name="notes" />
      </div>
      <div class="modal-actions full">
        <button type="button" class="btn btn-ghost" onclick="document.getElementById('modal-backdrop').classList.add('hidden')">Cancel</button>
        <button type="submit" class="btn btn-primary">Save Aid / Loan</button>
      </div>
    </form>`;
    openModal("Add Scholarship, Aid, or Loan", html);
    document.getElementById("school-aid-form").onsubmit = async (e) => {
      e.preventDefault();
      try {
        const res = await api("/api/school/aid", { method: "POST", body: JSON.stringify(formToObj(e.target)) });
        closeModal();
        toast(res.synced ? "Loan added & rolled into linked loan account!" : "Aid / loan added!");
        await renderCurrentView();
      } catch (err) {
        toast(err.message, true);
      }
    };
  }

  function openCourseModal(semesterId) {
    const html = `<form id="school-course-form" class="form-grid">
      <input type="hidden" name="semester_id" value="${semesterId}" />
      <div class="form-field">
        <label>Course Code</label>
        <input name="code" placeholder="e.g. CS 2420" />
      </div>
      <div class="form-field">
        <label>Credits</label>
        <input type="number" step="0.5" name="credits" value="3" required />
      </div>
      <div class="form-field full">
        <label>Course Name</label>
        <input name="name" placeholder="Data Structures & Algorithms" required />
      </div>
      <div class="form-field">
        <label>Grade (optional — for GPA)</label>
        <select name="grade">
          <option value="IP">In Progress (IP)</option>
          ${["A+", "A", "A-", "B+", "B", "B-", "C+", "C", "C-", "D+", "D", "D-", "F", ""].map((g) => `<option value="${g}">${g || "None"}</option>`).join("")}
        </select>
      </div>
      <div class="form-field">
        <label>Est. Book Cost ($)</label>
        <input type="number" step="0.01" name="book_cost" value="0" />
      </div>
      <div class="modal-actions full">
        <button type="button" class="btn btn-ghost" onclick="document.getElementById('modal-backdrop').classList.add('hidden')">Cancel</button>
        <button type="submit" class="btn btn-primary">Add Course</button>
      </div>
    </form>`;
    openModal("Add Course", html);
    document.getElementById("school-course-form").onsubmit = async (e) => {
      e.preventDefault();
      try {
        await api("/api/school/courses", { method: "POST", body: JSON.stringify(formToObj(e.target)) });
        closeModal();
        toast("Course added!");
        await renderCurrentView();
      } catch (err) {
        toast(err.message, true);
      }
    };
  }

  function bindNotesEvents() {
    const ed = document.getElementById("note-editor-form");
    if (ed) {
      ed.onsubmit = async (e) => {
        e.preventDefault();
        const payload = formToObj(ed);
        try {
          await api(`/api/notes/${payload.id}`, { method: "PUT", body: JSON.stringify(payload) });
          toast("Note saved!");
          renderCurrentView();
        } catch (err) {
          toast(err.message, true);
        }
      };
    }
    const fsBtn = document.getElementById("btn-note-fullscreen");
    if (fsBtn) {
      fsBtn.onclick = () => {
        state.noteFullScreen = !state.noteFullScreen;
        const card = document.getElementById("note-editor-card");
        if (card) card.classList.toggle("is-fullscreen", state.noteFullScreen);
        fsBtn.textContent = state.noteFullScreen ? "✕ Exit Full Screen" : "⛶ Full Screen";
        const ta = document.getElementById("note-content-ta");
        if (ta && state.noteFullScreen) setTimeout(() => ta.focus(), 40);
      };
    }
    const noteTa = document.getElementById("note-content-ta");
    const wcEl = document.getElementById("note-word-count");
    if (noteTa && wcEl) {
      noteTa.oninput = () => {
        const cnt = (noteTa.value.trim().match(/\S+/g) || []).length;
        wcEl.textContent = `${cnt} word${cnt === 1 ? "" : "s"}`;
      };
    }
    const af = document.getElementById("notes-account-filter");
    if (af) {
      af.onchange = () => {
        state.notesAccount = af.value;
        renderCurrentView();
      };
    }
    const srch = document.getElementById("notes-search");
    let tmr;
    if (srch) {
      srch.oninput = () => {
        clearTimeout(tmr);
        tmr = setTimeout(() => {
          state.notesSearch = srch.value;
          renderCurrentView();
        }, 280);
      };
    }
  }

  function bindVehicleEvents() {
    const vs = document.getElementById("vrec-search");
    let tmr;
    if (vs) {
      vs.oninput = () => {
        clearTimeout(tmr);
        tmr = setTimeout(() => {
          state.vehicleRecSearch = vs.value;
          renderCurrentView();
        }, 220);
      };
    }
    const vc = document.getElementById("vrec-cat");
    if (vc) {
      vc.onchange = () => {
        state.vehicleRecCat = vc.value;
        renderCurrentView();
      };
    }
  }

  function openVehicleModal(existing = null) {
    const v = existing || { year: new Date().getFullYear(), fuel_type: "87 Octane Gas", odometer: 0 };
    const loans = state.accounts.filter((a) => ["car_loan", "loan"].includes(a.type));
    const html = `<form id="veh-modal-form" class="form-grid">
      <div class="form-field">
        <label>Vehicle Nickname</label>
        <input name="name" value="${V.esc(v.name || "")}" placeholder="e.g. Daily Civic, Weekend Truck" required />
      </div>
      <div class="form-field">
        <label>Current Odometer (mi)</label>
        <input type="number" name="odometer" value="${V.esc(v.odometer ?? 0)}" required />
      </div>
      <div class="form-field">
        <label>Year</label>
        <input type="number" name="year" value="${V.esc(v.year || "")}" placeholder="2020" />
      </div>
      <div class="form-field">
        <label>Make</label>
        <input name="make" value="${V.esc(v.make || "")}" placeholder="Honda, Toyota, Ford..." />
      </div>
      <div class="form-field">
        <label>Model</label>
        <input name="model" value="${V.esc(v.model || "")}" placeholder="Civic Hatchback" />
      </div>
      <div class="form-field">
        <label>Trim</label>
        <input name="trim" value="${V.esc(v.trim || "")}" placeholder="Sport, EX, LX..." />
      </div>
      <div class="form-field">
        <label>VIN</label>
        <input name="vin" value="${V.esc(v.vin || "")}" placeholder="17-character VIN" />
      </div>
      <div class="form-field">
        <label>License Plate</label>
        <input name="license_plate" value="${V.esc(v.license_plate || "")}" />
      </div>
      <div class="form-field">
        <label>Color</label>
        <input name="color" value="${V.esc(v.color || "")}" />
      </div>
      <div class="form-field">
        <label>Fuel Type</label>
        <input name="fuel_type" value="${V.esc(v.fuel_type || "Gasoline")}" />
      </div>
      <div class="form-field">
        <label>Oil Spec (weight / qt)</label>
        <input name="oil_spec" value="${V.esc(v.oil_spec || "")}" placeholder="0W-20 Full Synth (3.7 qt)" />
      </div>
      <div class="form-field">
        <label>Tire Size</label>
        <input name="tire_size" value="${V.esc(v.tire_size || "")}" placeholder="235/40R18" />
      </div>
      <div class="form-field">
        <label>Registration Due</label>
        <input type="date" name="registration_due" value="${V.esc(v.registration_due || "")}" />
      </div>
      <div class="form-field">
        <label>Linked Car Loan (optional)</label>
        <select name="linked_loan_id">
          <option value="">— Paid off / None —</option>
          ${loans.map((a) => `<option value="${a.id}" ${String(v.linked_loan_id) === String(a.id) ? "selected" : ""}>${V.esc(a.name)} (${V.money(a.balance)})</option>`).join("")}
        </select>
      </div>
      <div class="form-field full">
        <label>Insurance Info / Notes</label>
        <input name="insurance_info" value="${V.esc(v.insurance_info || "")}" placeholder="Provider, policy #, deductible..." />
      </div>
      <div class="modal-actions full">
        <button type="button" class="btn btn-ghost" onclick="document.getElementById('modal-backdrop').classList.add('hidden')">Cancel</button>
        <button type="submit" class="btn btn-primary">${existing ? "Save Vehicle" : "Add Vehicle"}</button>
      </div>
    </form>`;
    openModal(existing ? `Edit ${v.name}` : "Add Vehicle", html, true);
    document.getElementById("veh-modal-form").onsubmit = async (e) => {
      e.preventDefault();
      try {
        if (existing) await api(`/api/vehicles/${existing.id}`, { method: "PUT", body: JSON.stringify(formToObj(e.target)) });
        else {
          const r = await api("/api/vehicles", { method: "POST", body: JSON.stringify(formToObj(e.target)) });
          state.selectedVehicleId = r.id;
        }
        closeModal();
        toast(existing ? "Vehicle updated!" : "Vehicle added!");
        await renderCurrentView();
      } catch (err) {
        toast(err.message, true);
      }
    };
  }

  function openOdometerModal(vehicle) {
    const html = `<form id="odo-form" class="form-grid">
      <input type="hidden" name="vehicle_id" value="${vehicle.id}" />
      <div class="form-field">
        <label>New Odometer Reading (mi)</label>
        <input type="number" name="odometer" value="${vehicle.odometer}" required />
      </div>
      <div class="form-field">
        <label>Date</label>
        <input type="date" name="date" value="${todayISO()}" required />
      </div>
      <div class="form-field full">
        <label>Notes (optional)</label>
        <input name="notes" placeholder="Spark week check, road trip, oil change..." />
      </div>
      <div class="modal-actions full">
        <button type="button" class="btn btn-ghost" onclick="document.getElementById('modal-backdrop').classList.add('hidden')">Cancel</button>
        <button type="submit" class="btn btn-primary">Save Odometer</button>
      </div>
    </form>`;
    openModal(`Update Odometer — ${vehicle.name}`, html);
    document.getElementById("odo-form").onsubmit = async (e) => {
      e.preventDefault();
      try {
        await api("/api/vehicles/odometer", { method: "POST", body: JSON.stringify(formToObj(e.target)) });
        closeModal();
        toast("Odometer updated!");
        await renderCurrentView();
      } catch (err) {
        toast(err.message, true);
      }
    };
  }

  function openMaintModal(vehicleId, currentOdo) {
    const html = `<form id="maint-form" class="form-grid">
      <input type="hidden" name="vehicle_id" value="${vehicleId}" />
      <div class="form-field">
        <label>Maintenance Item</label>
        <input name="name" placeholder="e.g. Oil Change, Tire Rotation, Spark Plugs" required />
      </div>
      <div class="form-field">
        <label>Category</label>
        <select name="category">
          ${["oil", "tires", "brakes", "fluids", "filters", "battery", "belts", "inspection", "registration", "other"].map((c) => `<option value="${c}">${c}</option>`).join("")}
        </select>
      </div>
      <div class="form-field">
        <label>Repeat Every X Miles (optional)</label>
        <input type="number" name="interval_miles" placeholder="5000" />
      </div>
      <div class="form-field">
        <label>Repeat Every X Months (optional)</label>
        <input type="number" name="interval_months" placeholder="6" />
      </div>
      <div class="form-field">
        <label>Last Done Date</label>
        <input type="date" name="last_done_date" value="${todayISO()}" />
      </div>
      <div class="form-field">
        <label>Last Done Odometer (mi)</label>
        <input type="number" name="last_done_miles" value="${currentOdo}" />
      </div>
      <div class="form-field">
        <label>Estimated Cost ($)</label>
        <input type="number" step="0.01" name="est_cost" value="0" />
      </div>
      <div class="form-field">
        <label>Notes / Part #</label>
        <input name="notes" placeholder="Oil filter #, torque spec..." />
      </div>
      <div class="modal-actions full">
        <button type="button" class="btn btn-ghost" onclick="document.getElementById('modal-backdrop').classList.add('hidden')">Cancel</button>
        <button type="submit" class="btn btn-primary">Add Maintenance Item</button>
      </div>
    </form>`;
    openModal("Add Repeating Maintenance Item", html);
    document.getElementById("maint-form").onsubmit = async (e) => {
      e.preventDefault();
      try {
        await api("/api/vehicles/maintenance", { method: "POST", body: JSON.stringify(formToObj(e.target)) });
        closeModal();
        toast("Maintenance item added!");
        await renderCurrentView();
      } catch (err) {
        toast(err.message, true);
      }
    };
  }

  function openCompleteMaintModal(item, vehicle) {
    const html = `<form id="complete-maint-form" class="form-grid">
      <div class="form-field">
        <label>Date Completed</label>
        <input type="date" name="date" value="${todayISO()}" required />
      </div>
      <div class="form-field">
        <label>Odometer at Service (mi)</label>
        <input type="number" name="odometer" value="${vehicle.odometer}" required />
      </div>
      <div class="form-field">
        <label>Actual Cost ($)</label>
        <input type="number" step="0.01" name="cost" value="${Number(item.est_cost || 0).toFixed(2)}" />
      </div>
      <div class="form-field">
        <label>Shop / Store / DIY</label>
        <input name="shop_or_store" placeholder="AutoZone / DIY / Shop" />
      </div>
      <div class="form-field full">
        <label>Notes / Part Numbers</label>
        <input name="notes" value="${V.esc(item.notes || "")}" />
      </div>
      <div class="form-field full">
        <label class="checkbox-row"><input type="checkbox" name="save_record" checked /> Save to Service Records history</label>
      </div>
      <div class="form-field full">
        <label class="checkbox-row"><input type="checkbox" name="also_log_expense" /> Also log as an Expense transaction</label>
      </div>
      <div class="form-field">
        <label>Expense Account (if logging)</label>
        <select name="expense_account_id">
          ${state.accounts.filter((a) => ["checking", "credit_card", "cash"].includes(a.type)).map((a) => `<option value="${a.id}">${V.esc(a.name)}</option>`).join("")}
        </select>
      </div>
      <div class="form-field" style="justify-content:flex-end">
        <label class="checkbox-row"><input type="checkbox" name="is_tax_deductible" /> Tax deductible (Spark)</label>
      </div>
      <div class="modal-actions full">
        <button type="button" class="btn btn-ghost" onclick="document.getElementById('modal-backdrop').classList.add('hidden')">Cancel</button>
        <button type="submit" class="btn btn-primary">✓ Mark Done &amp; Reset Timer</button>
      </div>
    </form>`;
    openModal(`Check Off — ${item.name}`, html);
    document.getElementById("complete-maint-form").onsubmit = async (e) => {
      e.preventDefault();
      try {
        await api(`/api/vehicles/maintenance/${item.id}/complete`, { method: "PUT", body: JSON.stringify(formToObj(e.target)) });
        closeModal();
        toast(`${item.name} checked off & saved!`);
        await renderCurrentView();
      } catch (err) {
        toast(err.message, true);
      }
    };
  }

  function openVehicleRecordModal(vehicleId, currentOdo) {
    const html = `<form id="vrec-form" class="form-grid">
      <input type="hidden" name="vehicle_id" value="${vehicleId}" />
      <div class="form-field">
        <label>Title (anything!)</label>
        <input name="title" placeholder="e.g. Duralast Battery, Oil Change, Recall Fix" required />
      </div>
      <div class="form-field">
        <label>Category</label>
        <select name="category">
          ${["oil_change", "repair", "part_purchase", "tires", "brakes", "battery", "fluids", "filters", "body_paint", "recall", "registration", "insurance", "inspection", "wash_detail", "other"].map((c) => `<option value="${c}">${c.replace(/_/g, " ")}</option>`).join("")}
        </select>
      </div>
      <div class="form-field">
        <label>Date</label>
        <input type="date" name="date" value="${todayISO()}" required />
      </div>
      <div class="form-field">
        <label>Odometer (mi)</label>
        <input type="number" name="odometer" value="${currentOdo}" />
      </div>
      <div class="form-field">
        <label>Shop / Store / DIY</label>
        <input name="shop_or_store" placeholder="AutoZone, Discount Tire, DIY..." />
      </div>
      <div class="form-field">
        <label>Cost ($)</label>
        <input type="number" step="0.01" name="cost" value="0" />
      </div>
      <div class="form-field">
        <label>Part Number(s)</label>
        <input name="part_numbers" placeholder="e.g. M1-110A, 51R-DLG" />
      </div>
      <div class="form-field">
        <label>Warranty Info</label>
        <input name="warranty_info" placeholder="e.g. 3-year free replacement" />
      </div>
      <div class="form-field full">
        <label>Notes</label>
        <input name="notes" placeholder="Receipt details, torque specs, observations..." />
      </div>
      <div class="form-field full">
        <label class="checkbox-row"><input type="checkbox" name="also_log_expense" /> Also log cost as an Expense transaction</label>
      </div>
      <div class="form-field">
        <label>Account (if logging expense)</label>
        <select name="expense_account_id">
          ${state.accounts.filter((a) => ["checking", "credit_card", "cash"].includes(a.type)).map((a) => `<option value="${a.id}">${V.esc(a.name)}</option>`).join("")}
        </select>
      </div>
      <div class="form-field" style="justify-content:flex-end">
        <label class="checkbox-row"><input type="checkbox" name="is_tax_deductible" /> Tax deductible (Spark)</label>
      </div>
      <div class="modal-actions full">
        <button type="button" class="btn btn-ghost" onclick="document.getElementById('modal-backdrop').classList.add('hidden')">Cancel</button>
        <button type="submit" class="btn btn-primary">Save Record</button>
      </div>
    </form>`;
    openModal("Add Service Record / Part", html);
    document.getElementById("vrec-form").onsubmit = async (e) => {
      e.preventDefault();
      try {
        await api("/api/vehicles/records", { method: "POST", body: JSON.stringify(formToObj(e.target)) });
        closeModal();
        toast("Service record saved!");
        await renderCurrentView();
      } catch (err) {
        toast(err.message, true);
      }
    };
  }

  function bindAssignmentEvents() {
    const srch = document.getElementById("assign-search");
    let tmr;
    if (srch) {
      srch.oninput = () => {
        clearTimeout(tmr);
        tmr = setTimeout(() => { state.assignFilters.search = srch.value; renderCurrentView(); }, 250);
      };
    }
    [["assign-status", "status"], ["assign-course", "course"], ["assign-priority", "priority"], ["assign-sort", "sort"]].forEach(([id, key]) => {
      const el = document.getElementById(id);
      if (el) el.onchange = () => { state.assignFilters[key] = el.value; renderCurrentView(); };
    });
    const grpBtn = document.getElementById("btn-assign-group");
    if (grpBtn) grpBtn.onclick = () => { state.assignGroupByClass = !state.assignGroupByClass; renderCurrentView(); };
  }

  function openAssignmentModal(existing = null) {
    const courses = state.lastData.assignments?.courses || [];
    const a = existing || { assignment_type: "homework", priority: "medium", status: "todo", due_date: todayISO(), due_time: "23:59" };
    const html = `<form id="assign-modal-form" class="form-grid">
      <div class="form-field full">
        <label>Assignment Title</label>
        <input name="title" value="${V.esc(a.title || "")}" placeholder="e.g. Chapter 6 Homework, Midterm Exam" required />
      </div>
      <div class="form-field">
        <label>Class / Course</label>
        <select name="course_id" id="as-course">
          <option value="">Custom / General</option>
          ${courses.map((c) => `<option value="${c.id}" ${String(a.course_id) === String(c.id) ? "selected" : ""}>${V.esc(c.code || c.name)} — ${V.esc(c.name)}</option>`).join("")}
        </select>
      </div>
      <div class="form-field">
        <label>Class Label (if custom)</label>
        <input name="course_label" value="${V.esc(a.course_label || "")}" placeholder="e.g. CS 2420" />
      </div>
      <div class="form-field">
        <label>Type</label>
        <select name="assignment_type">
          ${["homework", "exam", "quiz", "project", "lab", "paper", "reading", "other"].map((t) => `<option value="${t}" ${a.assignment_type === t ? "selected" : ""}>${t}</option>`).join("")}
        </select>
      </div>
      <div class="form-field">
        <label>Priority</label>
        <select name="priority">
          <option value="high" ${a.priority === "high" ? "selected" : ""}>High</option>
          <option value="medium" ${a.priority === "medium" ? "selected" : ""}>Medium</option>
          <option value="low" ${a.priority === "low" ? "selected" : ""}>Low</option>
        </select>
      </div>
      <div class="form-field">
        <label>Due Date</label>
        <input type="date" name="due_date" value="${V.esc(a.due_date || "")}" />
      </div>
      <div class="form-field">
        <label>Due Time (optional)</label>
        <input type="time" name="due_time" value="${V.esc(a.due_time || "")}" />
      </div>
      <div class="form-field">
        <label>Est. Minutes (optional)</label>
        <input type="number" name="est_minutes" value="${V.esc(a.est_minutes ?? "")}" placeholder="60" />
      </div>
      <div class="form-field">
        <label>Grade Weight % (optional)</label>
        <input type="number" step="0.5" name="weight_pct" value="${V.esc(a.weight_pct ?? "")}" placeholder="10" />
      </div>
      <div class="form-field">
        <label>Status</label>
        <select name="status">
          <option value="todo" ${a.status === "todo" ? "selected" : ""}>To Do</option>
          <option value="in_progress" ${a.status === "in_progress" ? "selected" : ""}>In Progress</option>
          <option value="completed" ${a.status === "completed" ? "selected" : ""}>Completed</option>
        </select>
      </div>
      <div class="form-field">
        <label>Grade Received (optional)</label>
        <input name="grade_received" value="${V.esc(a.grade_received || "")}" placeholder="95% / A" />
      </div>
      <div class="form-field full">
        <label>Notes</label>
        <input name="notes" value="${V.esc(a.notes || "")}" placeholder="Rubric notes, Canvas link, group members..." />
      </div>
      <div class="modal-actions full">
        <button type="button" class="btn btn-ghost" onclick="document.getElementById('modal-backdrop').classList.add('hidden')">Cancel</button>
        <button type="submit" class="btn btn-primary">${existing ? "Save Changes" : "Add Assignment"}</button>
      </div>
    </form>`;
    openModal(existing ? "Edit Assignment" : "Add Assignment", html);
    document.getElementById("assign-modal-form").onsubmit = async (e) => {
      e.preventDefault();
      try {
        if (existing) await api(`/api/assignments/${existing.id}`, { method: "PUT", body: JSON.stringify(formToObj(e.target)) });
        else await api("/api/assignments", { method: "POST", body: JSON.stringify(formToObj(e.target)) });
        closeModal();
        toast(existing ? "Assignment updated!" : "Assignment added!");
        await renderCurrentView();
      } catch (err) {
        toast(err.message, true);
      }
    };
  }

  async function openShiftModal() {
    if (!state.jobs.length) {
      const jr = await api("/api/jobs");
      state.jobs = jr.jobs || [];
    }
    const defJob = state.jobs[0] || null;
    const html = `<form id="shift-modal-form" class="form-grid">
      <div class="form-field">
        <label>Job</label>
        <select name="job_id" id="sh-job">
          ${state.jobs.map((j) => `<option value="${j.id}">${V.esc(j.name)} (${V.money(j.hourly_rate)}/hr)</option>`).join("")}
          <option value="">Custom Shift</option>
        </select>
      </div>
      <div class="form-field">
        <label>Hourly Rate ($/hr)</label>
        <input type="number" step="0.01" name="hourly_rate" id="sh-rate" value="${defJob ? defJob.hourly_rate : 16.5}" />
      </div>
      <div class="form-field">
        <label>Start Date</label>
        <input type="date" name="date" value="${todayISO()}" required />
      </div>
      <div class="form-field">
        <label>Unpaid Break (mins)</label>
        <input type="number" name="unpaid_break_mins" id="sh-break" value="30" />
      </div>
      <div class="form-field">
        <label>Start Time</label>
        <input type="time" name="start_time" id="sh-start" value="16:00" required />
      </div>
      <div class="form-field">
        <label>End Time</label>
        <input type="time" name="end_time" id="sh-end" value="21:30" required />
      </div>
      <div class="form-field full">
        <div class="alert-banner" id="sh-live-pay">Shift preview: <strong>5.00 hrs</strong> • Est. Gross <strong>$82.50</strong></div>
      </div>
      <div class="form-field full">
        <label class="checkbox-row"><input type="checkbox" name="repeat_weekly" id="sh-repeat" /> Repeat weekly schedule (assign multiple days &amp; weeks)</label>
      </div>
      <div id="sh-repeat-box" class="form-field full hidden" style="background:var(--surface-2);border:1px solid var(--border);border-radius:10px;padding:12px">
        <label style="margin-bottom:8px;display:block">Repeat on Days:</label>
        <div style="display:flex;gap:10px;flex-wrap:wrap;margin-bottom:10px">
          ${[["0", "Mon"], ["1", "Tue"], ["2", "Wed"], ["3", "Thu"], ["4", "Fri"], ["5", "Sat"], ["6", "Sun"]]
            .map(([v, l]) => `<label class="checkbox-row"><input type="checkbox" class="sh-day-cb" value="${v}" /> ${l}</label>`)
            .join("")}
        </div>
        <div class="form-field" style="max-width:180px">
          <label>For How Many Weeks?</label>
          <input type="number" min="1" max="26" name="repeat_weeks" value="4" />
        </div>
      </div>
      <div class="form-field full">
        <label>Notes (optional)</label>
        <input name="notes" placeholder="Opening shift, closing, covering for..." />
      </div>
      <div class="modal-actions full">
        <button type="button" class="btn btn-ghost" onclick="document.getElementById('modal-backdrop').classList.add('hidden')">Cancel</button>
        <button type="submit" class="btn btn-primary">Save Shift(s)</button>
      </div>
    </form>`;
    openModal("Add Work Shift / Repeating Schedule", html);

    const calcPay = () => {
      const [sh, sm] = (document.getElementById("sh-start").value || "16:00").split(":").map(Number);
      const [eh, em] = (document.getElementById("sh-end").value || "21:30").split(":").map(Number);
      let mins = (eh * 60 + em) - (sh * 60 + sm);
      if (mins <= 0) mins += 1440;
      mins = Math.max(0, mins - Number(document.getElementById("sh-break").value || 0));
      const hrs = mins / 60;
      const rate = Number(document.getElementById("sh-rate").value || 0);
      const gross = hrs * rate;
      document.getElementById("sh-live-pay").innerHTML = `<span>Preview: <strong>${hrs.toFixed(2)} hrs</strong> × ${V.money(rate)}/hr = <strong class="pos">Est. Gross ${V.money(gross)}</strong> <span class="muted">(~${V.money(gross * 0.785)} net)</span></span>`;
    };
    document.getElementById("sh-job").onchange = (e) => {
      const j = state.jobs.find((x) => String(x.id) === e.target.value);
      if (j) document.getElementById("sh-rate").value = j.hourly_rate || 0;
      calcPay();
    };
    ["sh-rate", "sh-start", "sh-end", "sh-break"].forEach((id) => { document.getElementById(id).oninput = calcPay; });
    document.getElementById("sh-repeat").onchange = (e) => {
      document.getElementById("sh-repeat-box").classList.toggle("hidden", !e.target.checked);
    };
    calcPay();

    document.getElementById("shift-modal-form").onsubmit = async (e) => {
      e.preventDefault();
      const payload = formToObj(e.target);
      if (payload.repeat_weekly) {
        payload.repeat_days = Array.from(document.querySelectorAll(".sh-day-cb:checked")).map((cb) => Number(cb.value));
        if (!payload.repeat_days.length) {
          toast("Pick at least one weekday to repeat on!", true);
          return;
        }
      }
      try {
        const res = await api("/api/shifts", { method: "POST", body: JSON.stringify(payload) });
        closeModal();
        toast(`Saved ${res.created} shift${res.created === 1 ? "" : "s"}!`);
        await renderCurrentView();
      } catch (err) {
        toast(err.message, true);
      }
    };
  }

  function drawDiscGolfCharts(data) {
    const el = document.getElementById("dg-score-chart");
    if (!el || !data.trend) return;
    const s = data.summary;
    const parTxt = (v) => (v === 0 ? "E" : v > 0 ? `+${v}` : `${v}`);
    const valEl = document.getElementById("dg-hero-val");
    const deltaEl = document.getElementById("dg-hero-delta");
    C.drawRobinhoodLine(el, {
      height: 210,
      points: data.trend,
      color: "#a78bfa",
      valueFormat: "integer",
      showYAxis: true,
      chartType: state.meta.settings.chart_type_disc_golf || "line",
      onHover: (pt) => {
        if (!valEl || !deltaEl) return;
        if (!pt) {
          valEl.textContent = `${s.avg_score || "—"} avg`;
          deltaEl.innerHTML = `<span class="${s.avg_to_par <= 0 ? "pos" : "neg"}">${parTxt(s.avg_to_par)} avg to par</span><span class="rh-delta-label">Hover to inspect each round</span>`;
        } else {
          valEl.textContent = `${pt.value} (${parTxt(pt.to_par)})`;
          deltaEl.innerHTML = `<span class="${pt.to_par <= 0 ? "pos" : "neg"}">${V.esc(pt.course)} • Par ${pt.par}</span><span class="rh-delta-label">${pt.date}</span>`;
        }
      },
    });
  }

  function drawWellnessCharts(data) {
    const metric = state.wellnessMetric || "weight";
    const pts = (data.trends && data.trends[metric]) || [];
    const el = document.getElementById("well-trend-chart");
    if (el) {
      const valEl = document.getElementById("well-hero-val");
      const deltaEl = document.getElementById("well-hero-delta");
      const unit = metric === "weight" ? " lb" : metric === "sleep" ? "h" : metric === "water" ? " oz" : "";
      C.drawRobinhoodLine(el, {
        height: 205,
        points: pts,
        color: metric === "weight" ? "#3b82f6" : metric === "sleep" ? "#a78bfa" : "#00c805",
        valueFormat: metric === "weight" || metric === "sleep" ? "number" : "integer",
        unit,
        showYAxis: true,
        onHover: (pt) => {
          if (!valEl || !deltaEl) return;
          if (pt) {
            valEl.textContent = `${Number(pt.value).toLocaleString()}${unit}`;
            deltaEl.innerHTML = `<span class="rh-delta-label">${pt.date}</span>`;
          }
        },
      });
    }
    const barsEl = document.getElementById("well-bars-chart");
    if (barsEl && data.weekly_bars) {
      C.drawBarChart(barsEl, {
        height: 195,
        valueFormat: "minutes",
        chartType: state.meta.settings.chart_type_wellness_minutes || "bar",
        labels: data.weekly_bars.map((x) => x.label),
        series: [{ name: "Minutes", values: data.weekly_bars.map((x) => x.value), color: "#00c805" }],
        tooltipEl: document.getElementById("well-bars-tip"),
      });
    }
  }

  function parseDurationInput(raw) {
    const s = String(raw || "").trim();
    if (!s) return 0;
    if (/^\d+$/.test(s)) return parseInt(s, 10) * 60; // single number => minutes
    const parts = s.split(":").map((x) => parseFloat(x));
    if (parts.some((n) => Number.isNaN(n) || n < 0)) return 0;
    if (parts.length === 2) return Math.round(parts[0] * 60 + parts[1]);
    if (parts.length === 3) return Math.round(parts[0] * 3600 + parts[1] * 60 + parts[2]);
    return 0;
  }

  function fmtDurShort(sec) {
    const s = Math.max(0, Math.round(sec || 0));
    const h = Math.floor(s / 3600);
    const m = Math.floor((s % 3600) / 60);
    const ss = s % 60;
    return h > 0 ? `${h}:${String(m).padStart(2, "0")}:${String(ss).padStart(2, "0")}` : `${m}:${String(ss).padStart(2, "0")}`;
  }

  function fmtPaceShort(sec) {
    if (!sec || sec <= 0) return "—";
    const p = Math.round(sec);
    return `${Math.floor(p / 60)}:${String(p % 60).padStart(2, "0")}/mi`;
  }

  function _lerpColor(c1, c2, t) {
    const f = Math.max(0, Math.min(1, t));
    const r = Math.round(c1[0] + (c2[0] - c1[0]) * f);
    const g = Math.round(c1[1] + (c2[1] - c1[1]) * f);
    const b = Math.round(c1[2] + (c2[2] - c1[2]) * f);
    return `rgb(${r},${g},${b})`;
  }

  function _metricColor(mode, val, minV, maxV) {
    if (val == null || Number.isNaN(val)) return "#ff5000";
    const t = Math.max(0, Math.min(1, (val - minV) / Math.max(1e-5, maxV - minV)));
    if (mode === "pace") {
      // Lower sec/mi = faster = green -> amber -> red
      return t < 0.5 ? _lerpColor([0, 200, 5], [245, 185, 66], t * 2) : _lerpColor([245, 185, 66], [239, 68, 68], (t - 0.5) * 2);
    }
    if (mode === "elev") {
      return t < 0.5 ? _lerpColor([59, 130, 246], [167, 139, 250], t * 2) : _lerpColor([167, 139, 250], [255, 80, 0], (t - 0.5) * 2);
    }
    if (mode === "hr") {
      return t < 0.5 ? _lerpColor([56, 189, 248], [245, 185, 66], t * 2) : _lerpColor([245, 185, 66], [239, 68, 68], (t - 0.5) * 2);
    }
    return "#ff5000";
  }

  function _calcTrackGrades(pts) {
    const out = pts.map(() => 0);
    for (let i = 1; i < pts.length; i++) {
      const e0 = pts[i - 1][2], e1 = pts[i][2];
      const d0 = pts[i - 1][3], d1 = pts[i][3];
      if (e0 != null && e1 != null && d0 != null && d1 != null) {
        const ddFt = (d1 - d0) * 5280;
        if (ddFt > 15) {
          out[i] = Math.max(-25, Math.min(25, ((e1 - e0) / ddFt) * 100));
        } else {
          out[i] = out[i - 1];
        }
      }
    }
    // Light 3-point moving average to remove GPS elevation jitter
    return out.map((g, i) => {
      const lo = Math.max(0, i - 1), hi = Math.min(out.length - 1, i + 1);
      let s = 0, c = 0;
      for (let j = lo; j <= hi; j++) { s += out[j]; c++; }
      return Number((s / c).toFixed(1));
    });
  }

  const _mapViewState = new WeakMap();

  function drawRouteMap(canvas, track, opts = {}) {
    if (!canvas) return;
    const rawPts = (track || []).filter((p) => Array.isArray(p) && p[0] != null && p[1] != null);
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    const width = Math.max(240, canvas.parentElement ? canvas.parentElement.clientWidth : 640);
    const height = opts.height || 340;
    canvas.width = Math.floor(width * dpr);
    canvas.height = Math.floor(height * dpr);
    canvas.style.width = width + "px";
    canvas.style.height = height + "px";
    const ctx = canvas.getContext("2d");
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);

    const isLight = document.documentElement.getAttribute("data-polarity") === "light";
    if (rawPts.length < 2) {
      if (C && C.attachZoomToolbar) C.attachZoomToolbar(canvas, false);
      ctx.fillStyle = isLight ? "#f4f6f8" : "#11161a";
      ctx.fillRect(0, 0, width, height);
      ctx.fillStyle = isLight ? "#656f78" : "#8b949e";
      ctx.font = "12.5px Inter, sans-serif";
      ctx.textAlign = "center";
      ctx.fillText("No GPS route data for this run", width / 2, height / 2);
      return;
    }

    let vState = _mapViewState.get(canvas);
    if (!vState || vState.count !== rawPts.length) {
      vState = { count: rawPts.length, zoom: 1, panX: 0, panY: 0, hoverIdx: -1 };
      _mapViewState.set(canvas, vState);
    }
    if (opts.hoverIdx !== undefined) vState.hoverIdx = opts.hoverIdx;

    const colorMode = opts.colorMode || "route";
    const highlightRange = opts.highlightRange || null;
    const lats = rawPts.map((p) => p[0]);
    const lons = rawPts.map((p) => p[1]);
    const minLat = Math.min(...lats), maxLat = Math.max(...lats);
    const minLon = Math.min(...lons), maxLon = Math.max(...lons);
    const midLat = (minLat + maxLat) / 2;
    const cosLat = Math.cos((midLat * Math.PI) / 180) || 1;
    const spanLon = Math.max(1e-5, (maxLon - minLon) * cosLat);
    const spanLat = Math.max(1e-5, maxLat - minLat);
    const pad = 28;
    const baseScale = Math.min((width - pad * 2) / spanLon, (height - pad * 2) / spanLat);

    // Precompute metric range for coloring
    let mVals = [];
    if (colorMode === "pace") mVals = rawPts.map((p) => p[5]).filter((v) => v != null && v > 120 && v < 1500);
    else if (colorMode === "elev") mVals = rawPts.map((p) => p[2]).filter((v) => v != null);
    else if (colorMode === "hr") mVals = rawPts.map((p) => p[4]).filter((v) => v != null && v > 40);
    const mMin = mVals.length ? Math.min(...mVals) : 0;
    const mMax = mVals.length ? Math.max(...mVals) : 1;

    // Precompute mile markers
    const mileMarks = [];
    let nextM = 1;
    for (let i = 0; i < rawPts.length; i++) {
      const d = Number(rawPts[i][3] || 0);
      if (d >= nextM) {
        mileMarks.push({ mile: nextM, idx: i });
        nextM++;
      }
    }

    function toXY(lat, lon) {
      const scale = baseScale * vState.zoom;
      const cx = (minLon + maxLon) / 2;
      const cy = (minLat + maxLat) / 2;
      return [
        width / 2 + (lon - cx) * cosLat * scale + vState.panX,
        height / 2 + (cy - lat) * scale + vState.panY,
      ];
    }

    function paint() {
      ctx.fillStyle = isLight ? "#f4f6f8" : "#11161a";
      ctx.fillRect(0, 0, width, height);

      // Subtle offline grid scaled slightly with zoom
      const gStep = Math.max(18, Math.min(64, 32 * (vState.zoom % 2 === 0 ? 1 : 1)));
      ctx.strokeStyle = isLight ? "rgba(0,0,0,0.06)" : "rgba(255,255,255,0.045)";
      ctx.lineWidth = 1;
      for (let x = ((vState.panX % gStep) + gStep) % gStep; x < width; x += gStep) {
        ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x, height); ctx.stroke();
      }
      for (let y = ((vState.panY % gStep) + gStep) % gStep; y < height; y += gStep) {
        ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(width, y); ctx.stroke();
      }

      const xy = rawPts.map((p) => toXY(p[0], p[1]));

      // Soft outer glow
      ctx.save();
      ctx.beginPath();
      xy.forEach(([x, y], i) => (i === 0 ? ctx.moveTo(x, y) : ctx.lineTo(x, y)));
      ctx.strokeStyle = isLight ? "rgba(255,80,0,0.12)" : "rgba(255,80,0,0.16)";
      ctx.lineWidth = Math.min(14, 7 + vState.zoom * 0.7);
      ctx.lineJoin = "round";
      ctx.lineCap = "round";
      ctx.stroke();
      ctx.restore();

      // Segments (with optional color-by-metric + zoom-range highlight dimming)
      ctx.lineCap = "round";
      ctx.lineJoin = "round";
      const hasRange = Array.isArray(highlightRange) && (highlightRange[0] > 0 || highlightRange[1] < rawPts.length - 1);
      for (let i = 1; i < xy.length; i++) {
        const inRange = !hasRange || (i >= highlightRange[0] && i <= highlightRange[1]);
        const p = rawPts[i];
        const metricVal = colorMode === "pace" ? p[5] : colorMode === "elev" ? p[2] : colorMode === "hr" ? p[4] : null;
        const col = colorMode === "route" || !mVals.length ? "#ff5000" : _metricColor(colorMode, metricVal, mMin, mMax);
        ctx.save();
        ctx.globalAlpha = inRange ? 1 : 0.22;
        ctx.strokeStyle = col;
        ctx.lineWidth = inRange ? 3.2 : 2;
        ctx.beginPath();
        ctx.moveTo(xy[i - 1][0], xy[i - 1][1]);
        ctx.lineTo(xy[i][0], xy[i][1]);
        ctx.stroke();
        ctx.restore();
      }

      // Mile markers
      mileMarks.forEach((mm) => {
        const [mx, my] = xy[mm.idx];
        if (mx < -10 || mx > width + 10 || my < -10 || my > height + 10) return;
        ctx.beginPath();
        ctx.arc(mx, my, 8, 0, Math.PI * 2);
        ctx.fillStyle = isLight ? "#1f2937" : "#0b0e11";
        ctx.fill();
        ctx.lineWidth = 1.5;
        ctx.strokeStyle = "#fff";
        ctx.stroke();
        ctx.fillStyle = "#fff";
        ctx.font = "bold 9px Inter, sans-serif";
        ctx.textAlign = "center";
        ctx.textBaseline = "middle";
        ctx.fillText(String(mm.mile), mx, my + 0.5);
      });
      ctx.textBaseline = "alphabetic";

      // Start (green) & Finish (orange/white)
      const [sx, sy] = xy[0];
      const [ex, ey] = xy[xy.length - 1];
      ctx.beginPath(); ctx.arc(ex, ey, 6, 0, Math.PI * 2); ctx.fillStyle = "#ff5000"; ctx.fill();
      ctx.lineWidth = 2; ctx.strokeStyle = "#fff"; ctx.stroke();
      ctx.beginPath(); ctx.arc(sx, sy, 6, 0, Math.PI * 2); ctx.fillStyle = "#00c805"; ctx.fill();
      ctx.lineWidth = 2; ctx.strokeStyle = "#fff"; ctx.stroke();

      // Synchronized hover dot
      if (vState.hoverIdx >= 0 && vState.hoverIdx < xy.length) {
        const [hx, hy] = xy[vState.hoverIdx];
        ctx.beginPath();
        ctx.arc(hx, hy, 11, 0, Math.PI * 2);
        ctx.fillStyle = "rgba(56, 189, 248, 0.28)";
        ctx.fill();
        ctx.beginPath();
        ctx.arc(hx, hy, 5.5, 0, Math.PI * 2);
        ctx.fillStyle = "#38bdf8";
        ctx.fill();
        ctx.lineWidth = 2;
        ctx.strokeStyle = "#fff";
        ctx.stroke();
      }

      // Legend & coords footer
      ctx.fillStyle = isLight ? "#4b5563" : "#9ca3af";
      ctx.font = "10.5px Inter, sans-serif";
      ctx.textAlign = "left";
      const modeLbl = colorMode === "route" ? "Route" : colorMode === "pace" ? `Pace (${fmtPaceShort(mMin)}→${fmtPaceShort(mMax)})` : colorMode === "elev" ? `Elev (${Math.round(mMin)}→${Math.round(mMax)} ft)` : mVals.length ? `HR (${Math.round(mMin)}→${Math.round(mMax)} bpm)` : "Route";
      ctx.fillText(`Offline GPS • ${modeLbl}`, 10, height - 9);
      ctx.textAlign = "right";
      ctx.fillText("🟢 Start  🟠 Finish  •  Mile Markers", width - 10, height - 9);
    }

    function syncBar() {
      if (!C || !C.attachZoomToolbar) return;
      const badge = vState.zoom > 1.02 || Math.abs(vState.panX) > 2 || Math.abs(vState.panY) > 2 ? `${vState.zoom.toFixed(1)}×` : "";
      C.attachZoomToolbar(
        canvas,
        true,
        () => { vState.zoom = Math.min(14, vState.zoom * 1.45); syncBar(); paint(); },
        () => { vState.zoom = Math.max(1, vState.zoom / 1.45); if (vState.zoom === 1) { vState.panX = 0; vState.panY = 0; } syncBar(); paint(); },
        () => { vState.zoom = 1; vState.panX = 0; vState.panY = 0; syncBar(); paint(); },
        badge
      );
    }

    canvas._paintRoute = (hiIdx, hiRange) => {
      if (hiIdx !== undefined) vState.hoverIdx = hiIdx;
      if (hiRange !== undefined) opts.highlightRange = hiRange;
      paint();
    };
    syncBar();
    paint();

    let drag = null;
    canvas.style.cursor = "grab";
    canvas.onmousedown = (e) => {
      drag = { x: e.clientX, y: e.clientY, px: vState.panX, py: vState.panY, moved: false };
      canvas.style.cursor = "grabbing";
    };
    canvas.onmousemove = (e) => {
      if (drag) {
        const dx = e.clientX - drag.x, dy = e.clientY - drag.y;
        if (Math.abs(dx) + Math.abs(dy) > 3) drag.moved = true;
        vState.panX = drag.px + dx;
        vState.panY = drag.py + dy;
        syncBar();
        paint();
        return;
      }
      const rect = canvas.getBoundingClientRect();
      const mx = e.clientX - rect.left, my = e.clientY - rect.top;
      let best = -1, bestD = 26 * 26;
      for (let i = 0; i < rawPts.length; i++) {
        const [px, py] = toXY(rawPts[i][0], rawPts[i][1]);
        const d2 = (px - mx) * (px - mx) + (py - my) * (py - my);
        if (d2 < bestD) { bestD = d2; best = i; }
      }
      if (best !== vState.hoverIdx) {
        vState.hoverIdx = best;
        paint();
        if (opts.onHoverIndex) opts.onHoverIndex(best);
      }
    };
    canvas.onmouseup = () => { drag = null; canvas.style.cursor = "grab"; };
    canvas.onmouseleave = () => {
      drag = null;
      canvas.style.cursor = "grab";
      if (vState.hoverIdx !== -1) {
        vState.hoverIdx = -1;
        paint();
        if (opts.onHoverIndex) opts.onHoverIndex(-1);
      }
    };
    canvas.onwheel = (e) => {
      e.preventDefault();
      const rect = canvas.getBoundingClientRect();
      const mx = e.clientX - rect.left - width / 2;
      const my = e.clientY - rect.top - height / 2;
      const prevZ = vState.zoom;
      const nextZ = Math.max(1, Math.min(14, prevZ * (e.deltaY < 0 ? 1.28 : 0.78)));
      const ratio = nextZ / prevZ;
      vState.panX = mx - (mx - vState.panX) * ratio;
      vState.panY = my - (my - vState.panY) * ratio;
      vState.zoom = nextZ;
      if (nextZ === 1) { vState.panX = 0; vState.panY = 0; }
      syncBar();
      paint();
    };
    canvas.ondblclick = () => {
      vState.zoom = 1; vState.panX = 0; vState.panY = 0;
      syncBar();
      paint();
    };
  }

  function drawElevProfile(canvas, track, opts = {}) {
    if (!canvas) return;
    const pts = (track || []).filter((p) => Array.isArray(p) && p[2] != null);
    const grades = _calcTrackGrades(pts);
    const stream = pts.map((p, i) => ({
      label: `${Number(p[3] != null ? p[3] : i).toFixed(2)} mi`,
      value: Number(p[2]),
      dist: Number(p[3] != null ? p[3] : i),
      grade: grades[i],
      hr: p[4],
      pace: p[5],
    }));
    C.drawRobinhoodLine(canvas, {
      height: opts.height || 220,
      points: stream,
      color: "#ff5000",
      valueFormat: "integer",
      unit: " ft",
      showYAxis: true,
      chartType: "area",
      enableZoom: true,
      externalHoverIdx: opts.externalHoverIdx,
      tooltipEl: opts.tooltipEl,
      onHoverIndex: opts.onHoverIndex,
      onZoomChange: opts.onZoomChange,
      tooltipExtra: (pt) => {
        const parts = [`Grade ${pt.grade > 0 ? "+" : ""}${pt.grade}%`];
        if (pt.pace) parts.push(fmtPaceShort(pt.pace));
        if (pt.hr) parts.push(`${pt.hr} bpm`);
        return parts.join(" • ");
      },
    });
  }

  function drawRunningCharts(data) {
    const runChartType = state.meta.settings.chart_type_running_mileage || "bar";
    const wkEl = document.getElementById("chart-run-weekly");
    if (wkEl && data.weekly_bars) {
      C.drawBarChart(wkEl, {
        height: 210,
        valueFormat: "miles",
        chartType: runChartType,
        tooltipEl: document.getElementById("run-weekly-tip"),
        labels: data.weekly_bars.map((x) => x.label),
        series: [{ name: "Miles", values: data.weekly_bars.map((x) => x.value), color: "#ff5000" }],
      });
    }
    const moEl = document.getElementById("chart-run-monthly");
    if (moEl && data.monthly_bars) {
      C.drawBarChart(moEl, {
        height: 190,
        valueFormat: "miles",
        chartType: runChartType,
        labels: data.monthly_bars.map((x) => x.label),
        series: [{ name: "Miles", values: data.monthly_bars.map((x) => x.value), color: "#3b82f6" }],
      });
    }
    const paceEl = document.getElementById("chart-run-pace");
    if (paceEl && data.pace_trend) {
      const avgP = data.pace_trend.length ? data.pace_trend.reduce((s, x) => s + Number(x.value || 0), 0) / data.pace_trend.length : undefined;
      C.drawRobinhoodLine(paceEl, {
        height: 210,
        points: data.pace_trend,
        color: "#00c805",
        valueFormat: "pace",
        invertTrend: true,
        invertAxis: true,
        showYAxis: true,
        refValue: avgP,
        refColor: "#f5b942",
        refLabel: avgP ? `Avg ${fmtPaceShort(avgP)}` : "",
        chartType: state.meta.settings.chart_type_running_pace || "line",
      });
    }
    if (state.runTab === "import" && state.runImportPreview) {
      const mapEl = document.getElementById("chart-run-import-map");
      const elevEl = document.getElementById("chart-run-import-elev");
      const track = state.runImportPreview.track || [];
      let impMode = state.importMapMode || "route";
      const renderImp = (range = null, hiIdx = -1) => {
        if (mapEl) drawRouteMap(mapEl, track, { height: 320, colorMode: impMode, highlightRange: range, hoverIdx: hiIdx, onHoverIndex: (idx) => { if (elevEl) drawElevProfile(elevEl, track, { height: 220, externalHoverIdx: idx, onHoverIndex: (i) => { if (mapEl && mapEl._paintRoute) mapEl._paintRoute(i); }, onZoomChange: (s, e) => { if (mapEl && mapEl._paintRoute) mapEl._paintRoute(undefined, [s, e]); } }); } });
      };
      renderImp();
      if (elevEl) {
        drawElevProfile(elevEl, track, {
          height: 220,
          onHoverIndex: (idx) => { if (mapEl && mapEl._paintRoute) mapEl._paintRoute(idx); },
          onZoomChange: (s, e) => { if (mapEl && mapEl._paintRoute) mapEl._paintRoute(undefined, [s, e]); },
        });
      }
      document.querySelectorAll("[data-imp-map-mode]").forEach((btn) => {
        btn.onclick = () => {
          impMode = btn.dataset.impMapMode;
          state.importMapMode = impMode;
          document.querySelectorAll("[data-imp-map-mode]").forEach((b) => b.classList.toggle("active", b.dataset.impMapMode === impMode));
          renderImp();
        };
      });
    }
  }

  function wireGpsImportUI() {
    // Garmin Connect direct sync actions (top bar button + Import tab card)
    const runGarminSync = async (btn) => {
      if (btn) { btn.disabled = true; btn.textContent = "⟳ Syncing..."; }
      try {
        const res = await api("/api/running/garmin/sync", { method: "POST", body: "{}" });
        if (res.ok) toast(res.status || "Garmin sync complete!");
        else toast(res.error || res.status || "Garmin sync failed", true);
        renderCurrentView();
      } catch (err) {
        toast(err.message, true);
        if (btn) { btn.disabled = false; btn.textContent = "⟳ Sync Garmin Now"; }
      }
    };
    const topSync = document.getElementById("btn-garmin-sync-top");
    if (topSync) topSync.onclick = () => runGarminSync(topSync);
    const nowSync = document.getElementById("btn-garmin-sync-now");
    if (nowSync) nowSync.onclick = () => runGarminSync(nowSync);

    const connForm = document.getElementById("garmin-connect-form");
    if (connForm) {
      connForm.onsubmit = async (e) => {
        e.preventDefault();
        const fd = formToObj(e.target);
        const btn = connForm.querySelector("button[type='submit']");
        if (btn) { btn.disabled = true; btn.textContent = "Connecting..."; }
        try {
          const res = await api("/api/running/garmin/connect", { method: "POST", body: JSON.stringify(fd) });
          if (res.needs_mfa) {
            state.garminMfaPending = { email: res.email, message: res.message };
            toast("Enter your Garmin MFA verification code");
          } else {
            state.garminMfaPending = null;
            toast("Connected to Garmin Connect!");
          }
          renderCurrentView();
        } catch (err) {
          toast(err.message, true);
          if (btn) { btn.disabled = false; btn.textContent = "Connect Garmin Account"; }
        }
      };
    }

    const cancelMfa = document.getElementById("btn-garmin-cancel-mfa");
    if (cancelMfa) {
      cancelMfa.onclick = () => {
        state.garminMfaPending = null;
        renderCurrentView();
      };
    }

    const discBtn = document.getElementById("btn-garmin-disconnect");
    if (discBtn) {
      discBtn.onclick = async () => {
        if (!confirm("Disconnect Garmin Connect and delete saved local OAuth tokens?")) return;
        await api("/api/running/garmin/disconnect", { method: "POST", body: "{}" });
        state.garminMfaPending = null;
        toast("Garmin Connect disconnected");
        renderCurrentView();
      };
    }

    const saveGarminOpts = async () => {
      const payload = {
        auto_sync: Boolean(document.getElementById("garmin-opt-auto")?.checked),
        sync_wellness: Boolean(document.getElementById("garmin-opt-wellness")?.checked),
        lookback_days: Number(document.getElementById("garmin-opt-days")?.value || 14),
        default_shoe_id: document.getElementById("garmin-opt-shoe")?.value || "",
      };
      await api("/api/running/garmin/settings", { method: "POST", body: JSON.stringify(payload) });
      toast("Garmin sync preferences saved");
    };
    ["garmin-opt-auto", "garmin-opt-wellness", "garmin-opt-days", "garmin-opt-shoe"].forEach((id) => {
      const el = document.getElementById(id);
      if (el) el.onchange = saveGarminOpts;
    });

    const dz = document.getElementById("gps-dropzone");
    const inp = document.getElementById("gps-file-input");
    if (dz && inp) {
      const handleFile = async (file) => {
        if (!file) return;
        const ext = (file.name.split(".").pop() || "").toLowerCase();
        if (ext === "fit") {
          toast("Binary .FIT files aren't supported directly — in Garmin Connect web, click Export to GPX or TCX!", true);
          return;
        }
        try {
          const text = await file.text();
          const res = await api("/api/running/import-preview", {
            method: "POST",
            body: JSON.stringify({ filename: file.name, content: text }),
          });
          state.runImportPreview = res;
          toast(`Parsed ${res.distance_mi.toFixed(2)} mi (${res.points_parsed} points)`);
          renderCurrentView();
        } catch (err) {
          toast(err.message, true);
        }
      };
      dz.onclick = () => inp.click();
      inp.onchange = (e) => handleFile(e.target.files[0]);
      dz.ondragover = (e) => { e.preventDefault(); dz.style.borderColor = "#ff5000"; };
      dz.ondragleave = () => { dz.style.borderColor = "var(--border)"; };
      dz.ondrop = (e) => {
        e.preventDefault();
        dz.style.borderColor = "var(--border)";
        handleFile(e.dataTransfer.files[0]);
      };
    }

    const cancelBtn = document.getElementById("btn-cancel-gps-import");
    if (cancelBtn) {
      cancelBtn.onclick = () => {
        state.runImportPreview = null;
        renderCurrentView();
      };
    }

    const commitForm = document.getElementById("gps-commit-form");
    if (commitForm && state.runImportPreview) {
      commitForm.onsubmit = async (e) => {
        e.preventDefault();
        const fd = formToObj(e.target);
        const allowDup = Boolean(document.getElementById("gps-allow-dup")?.checked);
        const p = state.runImportPreview;
        try {
          await api("/api/running/import-commit", {
            method: "POST",
            body: JSON.stringify({
              ...p,
              title: fd.title,
              date: fd.date,
              run_type: fd.run_type,
              shoe_id: fd.shoe_id || null,
              surface: fd.surface,
              location: fd.location,
              weather: fd.weather,
              effort_rpe: fd.effort_rpe || null,
              notes: fd.notes,
              allow_duplicate: allowDup,
            }),
          });
          state.runImportPreview = null;
          state.runTab = "activities";
          toast("GPS run saved to your Running Log!");
          renderCurrentView();
        } catch (err) {
          toast(err.message, true);
        }
      };
    }
  }

  function drawCreditCharts(data) {
    const el = document.getElementById("chart-credit-trend");
    if (!el || !data.trends) return;
    const key = state.creditBureau || "average";
    const pts = data.trends[key] || [];
    const colMap = { average: "#38bdf8", experian: "#00c805", equifax: "#ff5000", transunion: "#a78bfa" };
    C.drawRobinhoodLine(el, {
      height: 220,
      points: pts,
      color: colMap[key] || "#38bdf8",
      valueFormat: "score",
      showYAxis: true,
      chartType: state.meta.settings.chart_type_credit || "line",
    });
  }

  function openCreditModal(existing = null) {
    const c = existing || { date: todayISO(), bureau: "experian", model: "FICO 8", source: "" };
    const html = `<form id="credit-form" class="form-grid">
      <div class="form-field"><label>Date</label><input type="date" name="date" value="${V.esc(c.date || todayISO())}" required /></div>
      <div class="form-field"><label>Bureau</label>
        <select name="bureau">
          <option value="experian" ${c.bureau === "experian" ? "selected" : ""}>Experian</option>
          <option value="equifax" ${c.bureau === "equifax" ? "selected" : ""}>Equifax</option>
          <option value="transunion" ${c.bureau === "transunion" ? "selected" : ""}>TransUnion</option>
          <option value="other" ${c.bureau === "other" ? "selected" : ""}>Other</option>
        </select>
      </div>
      <div class="form-field"><label>Score (300–850)</label><input type="number" min="300" max="850" name="score" value="${c.score ?? ""}" placeholder="725" required /></div>
      <div class="form-field"><label>Source / App</label><input name="source" value="${V.esc(c.source || "")}" placeholder="Experian, Credit Karma, Discover..." /></div>
      <div class="form-field adv-only"><label>Scoring Model</label>
        <select name="model">
          ${["FICO 8", "FICO 9", "VantageScore 3.0", "VantageScore 4.0", "Other"].map((m) => `<option value="${m}" ${c.model === m ? "selected" : ""}>${m}</option>`).join("")}
        </select>
      </div>
      <div class="form-field adv-only"><label>Reported Utilization (%)</label><input type="number" step="0.1" name="utilization_pct" value="${c.utilization_pct ?? ""}" /></div>
      <div class="form-field adv-only"><label>Hard Inquiries</label><input type="number" min="0" name="hard_inquiries" value="${c.hard_inquiries ?? ""}" /></div>
      <div class="form-field adv-only"><label>Open Accounts</label><input type="number" min="0" name="open_accounts" value="${c.open_accounts ?? ""}" /></div>
      <div class="form-field adv-only"><label>Oldest Account Age (months)</label><input type="number" min="0" name="oldest_age_months" value="${c.oldest_age_months ?? ""}" /></div>
      <div class="form-field adv-only"><label>Payment History (%)</label><input type="number" step="0.1" min="0" max="100" name="payment_history_pct" value="${c.payment_history_pct ?? ""}" /></div>
      <div class="form-field adv-only"><label>Derogatory Marks</label><input type="number" min="0" name="derogatory_marks" value="${c.derogatory_marks ?? ""}" /></div>
      <div class="form-field full adv-only"><label>Notes</label><textarea name="notes" rows="2" placeholder="Paid down card, new inquiry dropped off...">${V.esc(c.notes || "")}</textarea></div>
      <div class="modal-actions full">
        <button type="button" class="btn btn-ghost" onclick="document.getElementById('modal-backdrop').classList.add('hidden')">Cancel</button>
        <button type="submit" class="btn btn-primary">${existing ? "Save Score" : "Log Score"}</button>
      </div>
    </form>`;
    openModal(existing ? "Edit Credit Score" : "Log Credit Score", html);
    document.getElementById("credit-form").onsubmit = async (e) => {
      e.preventDefault();
      try {
        if (existing) {
          await api(`/api/credit/${existing.id}`, { method: "PUT", body: JSON.stringify(formToObj(e.target)) });
          toast("Credit score updated!");
        } else {
          await api("/api/credit", { method: "POST", body: JSON.stringify(formToObj(e.target)) });
          toast("Credit score logged!");
        }
        closeModal();
        renderCurrentView();
      } catch (err) {
        toast(err.message, true);
      }
    };
  }

  function wireDailyCheckinUI(data) {
    const dp = document.getElementById("checkin-date-picker");
    if (dp) {
      dp.onchange = () => {
        state.checkinDate = dp.value;
        renderCurrentView();
      };
    }
    const txForm = document.getElementById("checkin-tx-form");
    if (txForm) {
      txForm.onsubmit = async (e) => {
        e.preventDefault();
        const fd = formToObj(e.target);
        try {
          await api("/api/transactions", {
            method: "POST",
            body: JSON.stringify({
              date: data.date,
              merchant: fd.merchant,
              description: fd.merchant,
              amount: Number(fd.amount),
              type: fd.type,
              category: fd.category,
              account_id: fd.account_id || null,
              status: "cleared",
            }),
          });
          toast("Transaction logged!");
          renderCurrentView();
        } catch (err) {
          toast(err.message, true);
        }
      };
    }
    const ciForm = document.getElementById("checkin-save-form");
    if (ciForm) {
      let markDone = false;
      ciForm.querySelectorAll("button[type='submit']").forEach((b) => {
        b.onclick = () => { markDone = b.dataset.complete === "1"; };
      });
      ciForm.onsubmit = async (e) => {
        e.preventDefault();
        const fd = formToObj(e.target);
        fd.date = data.date;
        fd.mark_complete = markDone;
        try {
          const res = await api("/api/daily-checkin", { method: "POST", body: JSON.stringify(fd) });
          if (res.checkin && res.checkin.is_today) {
            state.meta.checkin_needs_attention = Boolean(res.checkin.needs_attention);
            updateChrome();
          }
          toast(markDone ? "Daily Check-In completed! Streak updated 🔥" : "Check-in progress saved");
          renderCurrentView();
        } catch (err) {
          toast(err.message, true);
        }
      };
    }
  }

  function drawSubscriptionCharts(data) {
    const el = document.getElementById("chart-sub-proj");
    if (el && data.monthly_projection) {
      C.drawBarChart(el, {
        height: 225,
        valueFormat: "money",
        chartType: state.meta.settings.chart_type_subs_forecast || "bar",
        labels: data.monthly_projection.map((x) => x.label),
        series: [{ name: "Projected ($)", values: data.monthly_projection.map((x) => x.value), color: "#ec4899" }],
      });
    }
  }

  function wireSubscriptionUI() {
    const procBtn = document.getElementById("btn-process-due-subs");
    if (procBtn) {
      procBtn.onclick = async () => {
        procBtn.disabled = true;
        procBtn.textContent = "↻ Processing...";
        try {
          const res = await api("/api/subscriptions/process-due", { method: "POST", body: "{}" });
          toast(
            res.charged_count > 0
              ? `Auto-paid ${res.charged_count} due item(s) (${V.money(res.total_amount)})`
              : "All caught up — no auto-pay items due today!"
          );
          renderCurrentView();
        } catch (err) {
          toast(err.message, true);
          procBtn.disabled = false;
          procBtn.textContent = "↻ Process Due Now";
        }
      };
    }
    const autoGlobal = document.getElementById("sub-auto-global");
    if (autoGlobal) {
      autoGlobal.onchange = async () => {
        await api("/api/settings", { method: "POST", body: JSON.stringify({ auto_process_subscriptions: autoGlobal.checked ? "true" : "false" }) });
        state.meta.settings.auto_process_subscriptions = autoGlobal.checked ? "true" : "false";
        toast(autoGlobal.checked ? "Auto-pay processing enabled" : "Auto-pay processing paused");
      };
    }
  }

  function openSubscriptionModal(existing = null) {
    const s = existing || {
      sub_type: "subscription",
      category: "Phone & Subscriptions",
      frequency: "monthly",
      custom_days: 30,
      next_due_date: todayISO(),
      auto_deduct: 1,
      status: "active",
      split_count: 1,
      charge_mode: "full",
      reminder_days: 3,
      color_hex: "#ec4899",
      tx_type: "expense",
    };
    const accounts = state.accounts || [];
    const cats = state.meta.categories || ["Phone & Subscriptions", "Rent & Housing", "Utilities & Internet", "Entertainment", "Auto & Maintenance", "Health & Medical", "Other"];
    const html = `<form id="sub-form" class="form-grid">
      <div class="form-field"><label>Name</label><input name="name" value="${V.esc(s.name || "")}" placeholder="e.g. Spotify, Rent, Car Insurance" required /></div>
      <div class="form-field"><label id="sub-amt-lbl">${s.is_variable ? "Estimated Amount ($ optional — auto-averaged after first bill)" : "Amount ($)"}</label><input type="number" step="0.01" min="0" name="amount" id="sub-amt-inp" value="${s.is_variable && s.base_amount != null ? s.base_amount : (s.amount ?? "")}" placeholder="${s.is_variable ? "Auto-avg from history" : "15.99"}" ${s.is_variable ? "" : "required"} /></div>
      <div class="form-field full" style="display:flex;align-items:center;padding-top:2px">
        <label style="display:flex;align-items:center;gap:8px;cursor:pointer;margin:0">
          <input type="checkbox" name="is_variable" id="sub-var-chk" ${s.is_variable ? "checked" : ""} style="width:16px;height:16px;accent-color:var(--green)" />
          <span><strong>Variable bill</strong> (amount changes each due date — displays average of previous bills)</span>
        </label>
      </div>
      <div class="form-field"><label>Frequency</label>
        <select name="frequency" id="sub-freq-sel">
          ${[
            ["weekly", "Weekly"],
            ["biweekly", "Biweekly"],
            ["monthly", "Monthly"],
            ["quarterly", "Quarterly (3 mo)"],
            ["semiannual", "Every 6 months"],
            ["annual", "Yearly"],
            ["custom_days", "Custom (days)"],
          ]
            .map(([k, lbl]) => `<option value="${k}" ${s.frequency === k ? "selected" : ""}>${lbl}</option>`)
            .join("")}
        </select>
      </div>
      <div class="form-field"><label>Next Due Date</label><input type="date" name="next_due_date" value="${V.esc(s.next_due_date || todayISO())}" required /></div>
      <div class="form-field"><label>Pull From Account</label>
        <select name="account_id">
          <option value="">— Select account —</option>
          ${accounts.map((a) => `<option value="${a.id}" ${String(s.account_id || "") === String(a.id) ? "selected" : ""}>${V.esc(a.name)} (${V.esc(a.type.replace(/_/g, " "))})</option>`).join("")}
        </select>
      </div>
      <div class="form-field" style="display:flex;align-items:center;padding-top:18px">
        <label style="display:flex;align-items:center;gap:8px;cursor:pointer;margin:0">
          <input type="checkbox" name="auto_deduct" ${s.auto_deduct ? "checked" : ""} style="width:16px;height:16px;accent-color:var(--green)" />
          <span><strong>Auto-pull</strong> when due</span>
        </label>
      </div>

      <!-- Advanced Fields -->
      <div class="form-field adv-only"><label>Type</label>
        <select name="sub_type">
          <option value="subscription" ${s.sub_type === "subscription" ? "selected" : ""}>Subscription</option>
          <option value="bill" ${s.sub_type === "bill" ? "selected" : ""}>Recurring Bill</option>
          <option value="auto_renewal" ${s.sub_type === "auto_renewal" ? "selected" : ""}>Auto-Renewal</option>
          <option value="membership" ${s.sub_type === "membership" ? "selected" : ""}>Membership</option>
        </select>
      </div>
      <div class="form-field adv-only"><label>Category</label>
        <select name="category">
          ${cats.map((c) => `<option value="${V.esc(c)}" ${s.category === c ? "selected" : ""}>${V.esc(c)}</option>`).join("")}
        </select>
      </div>
      <div class="form-field adv-only"><label>Vendor / Merchant</label><input name="vendor" value="${V.esc(s.vendor || "")}" placeholder="Optional merchant label" /></div>
      <div class="form-field adv-only"><label>Status</label>
        <select name="status">
          <option value="active" ${s.status === "active" ? "selected" : ""}>Active</option>
          <option value="trial" ${s.status === "trial" ? "selected" : ""}>Free / Intro Trial</option>
          <option value="paused" ${s.status === "paused" ? "selected" : ""}>Paused</option>
          <option value="cancelled" ${s.status === "cancelled" ? "selected" : ""}>Cancelled</option>
        </select>
      </div>
      <div class="form-field adv-only"><label>Custom Interval (days)</label><input type="number" min="1" name="custom_days" value="${s.custom_days || 30}" /></div>
      <div class="form-field adv-only"><label>Reminder Days Before</label><input type="number" min="0" name="reminder_days" value="${s.reminder_days ?? 3}" /></div>
      <div class="form-field adv-only"><label>Split Between (# people)</label><input type="number" min="1" name="split_count" value="${s.split_count || 1}" /></div>
      <div class="form-field adv-only"><label>How Much Counts in Budget</label>
        <select name="charge_mode">
          <option value="full" ${s.charge_mode !== "share" ? "selected" : ""}>Full bill amount (entire charge counts)</option>
          <option value="share" ${s.charge_mode === "share" ? "selected" : ""}>Only your share (bill ÷ # people)</option>
        </select>
        <div class="muted" style="font-size:10.5px;margin-top:3px">For split bills, choose whether to budget the full bill or just your portion.</div>
      </div>
      <div class="form-field adv-only"><label>Trial End Date (optional)</label><input type="date" name="trial_end_date" value="${V.esc(s.trial_end_date || "")}" /></div>
      <div class="form-field adv-only"><label>Intro / Trial Price ($)</label><input type="number" step="0.01" min="0" name="intro_amount" value="${s.intro_amount ?? ""}" placeholder="0.00" /></div>
      <div class="form-field adv-only"><label>Color Tag</label><input type="color" name="color_hex" value="${V.esc(s.color_hex || "#ec4899")}" style="height:38px;padding:2px" /></div>
      <div class="form-field full adv-only"><label>Cancel / Manage URL (optional)</label><input name="cancel_url" value="${V.esc(s.cancel_url || "")}" placeholder="https://..." /></div>
      <div class="form-field full adv-only"><label>Notes</label><textarea name="notes" rows="2" placeholder="Account login hint, renewal reminder, split details...">${V.esc(s.notes || "")}</textarea></div>
      <div class="modal-actions full">
        <button type="button" class="btn btn-ghost" onclick="document.getElementById('modal-backdrop').classList.add('hidden')">Cancel</button>
        <button type="submit" class="btn btn-primary">${existing ? "Save Changes" : "Add Sub / Bill"}</button>
      </div>
    </form>`;
    openModal(existing ? `Edit ${s.name}` : "Add Subscription / Bill", html);
    const varChk = document.getElementById("sub-var-chk");
    const amtLbl = document.getElementById("sub-amt-lbl");
    const amtInp = document.getElementById("sub-amt-inp");
    if (varChk && amtLbl && amtInp) {
      varChk.onchange = () => {
        const on = varChk.checked;
        amtLbl.textContent = on ? "Estimated Amount ($ optional — auto-averaged after first bill)" : "Amount ($)";
        amtInp.placeholder = on ? "Auto-avg from history" : "15.99";
        amtInp.required = !on;
      };
    }
    document.getElementById("sub-form").onsubmit = async (e) => {
      e.preventDefault();
      const payload = formToObj(e.target);
      try {
        if (existing) {
          await api(`/api/subscriptions/${existing.id}`, { method: "PUT", body: JSON.stringify(payload) });
          toast("Subscription updated!");
        } else {
          await api("/api/subscriptions", { method: "POST", body: JSON.stringify(payload) });
          toast("Subscription / bill added!");
        }
        closeModal();
        renderCurrentView();
      } catch (err) {
        toast(err.message, true);
      }
    };
  }

  function openChargeSubModal(sub) {
    if (!sub) return;
    const html = `<form id="charge-sub-form" class="form-grid">
      ${sub.is_variable ? `<div class="form-field full" style="background:rgba(245,158,11,0.1);border:1px solid rgba(245,158,11,0.35);border-radius:8px;padding:8px 10px;font-size:12px">⚡ <strong>Variable Bill:</strong> Enter what this bill actually was.${sub.is_variable_avg ? ` Previous average: <strong>${V.money(sub.avg_amount)}</strong> (${sub.avg_sample_count} bill${sub.avg_sample_count === 1 ? "" : "s"}).` : " Future averages will update automatically after you log this bill."}</div>` : ""}
      <div class="form-field"><label>${sub.is_variable ? "Actual Bill Amount ($)" : "Amount ($)"}</label><input type="number" step="0.01" min="0" name="amount" value="${sub.effective_charge}" required /></div>
      <div class="form-field"><label>Charge Date</label><input type="date" name="charge_date" value="${todayISO()}" required /></div>
      <div class="form-field full adv-only"><label>Notes (optional)</label><input name="notes" placeholder="e.g. Variable utility reading, manual payment" /></div>
      <div class="form-field full adv-only">
        <label style="display:flex;align-items:center;gap:8px;cursor:pointer">
          <input type="checkbox" name="advance_due" checked style="width:16px;height:16px;accent-color:var(--green)" />
          <span>Advance next due date (${V.esc(sub.frequency_label)})</span>
        </label>
      </div>
      <div class="modal-actions full">
        <button type="button" class="btn btn-ghost" onclick="document.getElementById('modal-backdrop').classList.add('hidden')">Cancel</button>
        <button type="submit" class="btn btn-primary">Post Charge &amp; Update Account</button>
      </div>
    </form>`;
    openModal(`Pay / Charge: ${sub.name}`, html);
    document.getElementById("charge-sub-form").onsubmit = async (e) => {
      e.preventDefault();
      try {
        const res = await api(`/api/subscriptions/${sub.id}/charge`, { method: "POST", body: JSON.stringify(formToObj(e.target)) });
        closeModal();
        toast(`Posted ${V.money(res.amount)} for ${res.name}`);
        renderCurrentView();
      } catch (err) {
        toast(err.message, true);
      }
    };
  }

  function openRunModal(existing = null) {
    const shoes = ((state.lastData.running && state.lastData.running.shoes) || []).filter((s) => s.status === "active" || (existing && s.id === existing.shoe_id));
    let mode = existing && (existing.source === "manual_advanced" || existing.elevation_gain_ft > 0 || existing.avg_hr) ? "advanced" : (state.runAddMode || "basic");
    const r = existing || { date: todayISO(), run_type: "easy", surface: "road", distance_mi: "", duration_str: "30:00" };
    const durVal = existing ? fmtDurShort(existing.duration_sec) : (r.duration_str || "30:00");
    const elapVal = existing && existing.elapsed_sec ? fmtDurShort(existing.elapsed_sec) : "";

    let selectedTeammates = existing && Array.isArray(existing.teammates) ? [...existing.teammates] : [];
    const runBuddies = ((state.lastData.running && state.lastData.running.saved_people) || []).filter((p) => !p.is_me);

    const renderForm = () => {
      const html = `
        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:14px">
          <div class="subtabs">
            <button type="button" class="subtab-btn ${mode === "basic" ? "active" : ""}" id="run-mode-basic">Basic</button>
            <button type="button" class="subtab-btn ${mode === "advanced" ? "active" : ""}" id="run-mode-adv">Advanced</button>
          </div>
          <span class="badge" id="run-live-pace" style="background:rgba(255,80,0,0.16);color:#ff5000">Pace: —</span>
        </div>
        <form id="run-form" class="form-grid">
          <div class="form-field full"><label>Run Title</label><input name="title" value="${V.esc(r.title || "")}" placeholder="e.g. Morning Loop, Tempo 5K, Long Run" required /></div>
          <div class="form-field"><label>Date</label><input type="date" name="date" value="${V.esc(r.date || todayISO())}" required /></div>
          <div class="form-field"><label>Run Type</label>
            <select name="run_type">
              ${["easy", "long", "tempo", "intervals", "race", "trail", "recovery", "treadmill"].map((t) => `<option value="${t}" ${r.run_type === t ? "selected" : ""}>${t[0].toUpperCase() + t.slice(1)}</option>`).join("")}
            </select>
          </div>
          <div class="form-field"><label>Distance (miles)</label><input type="number" step="0.01" min="0.01" name="distance_mi" value="${r.distance_mi || ""}" placeholder="3.10" required /></div>
          <div class="form-field"><label>Moving Time (mm:ss or hh:mm:ss)</label><input name="duration_input" value="${V.esc(durVal)}" placeholder="28:30" required /></div>
          <div class="form-field full">
            <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:4px">
              <label>Ran With (optional buddies)</label>
              <button type="button" class="link-btn" id="btn-run-manage-buddies">+ Manage Buddies</button>
            </div>
            <div style="display:flex;gap:6px;flex-wrap:wrap">
              ${runBuddies.length ? runBuddies.map((b) => {
                const on = selectedTeammates.some((x) => String(x).toLowerCase() === String(b.name).toLowerCase());
                return `<button type="button" class="btn ${on ? "btn-primary" : "btn-ghost"} btn-sm" data-run-buddy="${V.esc(b.name)}">${V.esc(b.name)}</button>`;
              }).join("") : `<span class="muted" style="font-size:12px">Click "+ Manage Buddies" to save teammates once and tag them on runs.</span>`}
            </div>
          </div>
          ${
            mode === "advanced"
              ? `
            <div class="form-field"><label>Start Time (optional)</label><input type="time" name="start_time" value="${V.esc(r.start_time || "")}" /></div>
            <div class="form-field"><label>Elapsed Time (mm:ss, optional)</label><input name="elapsed_input" value="${V.esc(elapVal)}" placeholder="30:15" /></div>
            <div class="form-field"><label>Elevation Gain (ft)</label><input type="number" name="elevation_gain_ft" value="${r.elevation_gain_ft || ""}" placeholder="180" /></div>
            <div class="form-field"><label>Avg HR (bpm)</label><input type="number" name="avg_hr" value="${r.avg_hr || ""}" placeholder="152" /></div>
            <div class="form-field"><label>Max HR (bpm)</label><input type="number" name="max_hr" value="${r.max_hr || ""}" placeholder="174" /></div>
            <div class="form-field"><label>Avg Cadence (spm)</label><input type="number" name="avg_cadence" value="${r.avg_cadence || ""}" placeholder="172" /></div>
            <div class="form-field"><label>Calories</label><input type="number" name="calories" value="${r.calories || ""}" placeholder="Auto" /></div>
            <div class="form-field"><label>Effort RPE (1–10)</label><input type="number" min="1" max="10" name="effort_rpe" value="${r.effort_rpe || ""}" placeholder="6" /></div>
            <div class="form-field"><label>Shoe</label>
              <select name="shoe_id">
                <option value="">— None —</option>
                ${shoes.map((sh) => `<option value="${sh.id}" ${String(r.shoe_id || "") === String(sh.id) ? "selected" : ""}>${V.esc(sh.name)}</option>`).join("")}
              </select>
            </div>
            <div class="form-field"><label>Surface</label>
              <select name="surface">
                ${["road", "trail", "track", "treadmill", "mixed"].map((sf) => `<option value="${sf}" ${(r.surface || "road") === sf ? "selected" : ""}>${sf[0].toUpperCase() + sf.slice(1)}</option>`).join("")}
              </select>
            </div>
            <div class="form-field"><label>Weather</label><input name="weather" value="${V.esc(r.weather || "")}" placeholder="e.g. 58°F Clear" /></div>
            <div class="form-field"><label>Location / Route</label><input name="location" value="${V.esc(r.location || "")}" placeholder="Park, trail..." /></div>
            <div class="form-field full"><label>Notes</label><textarea name="notes" rows="2" placeholder="Splits, how legs felt...">${V.esc(r.notes || "")}</textarea></div>
            `
              : `
            <div class="form-field full"><label>Notes (optional)</label><input name="notes" value="${V.esc(r.notes || "")}" placeholder="Quick note about this run..." /></div>
            `
          }
          <div class="modal-actions full">
            <button type="button" class="btn btn-ghost" onclick="document.getElementById('modal-backdrop').classList.add('hidden')">Cancel</button>
            <button type="submit" class="btn btn-primary">${existing ? "Save Changes" : "Log Run"}</button>
          </div>
        </form>
      `;
      openModal(existing ? "Edit Run" : "Log Run", html);

      const form = document.getElementById("run-form");
      const updatePace = () => {
        const d = parseFloat(form.distance_mi.value || "0");
        const s = parseDurationInput(form.duration_input.value);
        document.getElementById("run-live-pace").textContent = d > 0 && s > 0 ? `Pace: ${fmtPaceShort(s / d)}` : "Pace: —";
      };
      form.distance_mi.oninput = updatePace;
      form.duration_input.oninput = updatePace;
      updatePace();

      const preserveAndSwitch = (nextMode) => {
        Object.assign(r, formToObj(form));
        mode = nextMode;
        state.runAddMode = nextMode;
        renderForm();
      };
      document.getElementById("run-mode-basic").onclick = () => preserveAndSwitch("basic");
      document.getElementById("run-mode-adv").onclick = () => preserveAndSwitch("advanced");
      const mbBtn = document.getElementById("btn-run-manage-buddies");
      if (mbBtn) mbBtn.onclick = () => openPeopleManagerModal("running");
      form.querySelectorAll("[data-run-buddy]").forEach((b) => {
        b.onclick = () => {
          Object.assign(r, formToObj(form));
          const nm = b.dataset.runBuddy;
          const idx = selectedTeammates.findIndex((x) => String(x).toLowerCase() === nm.toLowerCase());
          if (idx >= 0) selectedTeammates.splice(idx, 1); else selectedTeammates.push(nm);
          renderForm();
        };
      });

      form.onsubmit = async (e) => {
        e.preventDefault();
        const fd = formToObj(form);
        const durSec = parseDurationInput(fd.duration_input);
        const distMi = parseFloat(fd.distance_mi || "0");
        if (durSec <= 0 || distMi <= 0) {
          toast("Enter a valid distance and duration (e.g. 28:30)", true);
          return;
        }
        const elapSec = fd.elapsed_input ? parseDurationInput(fd.elapsed_input) : null;
        const payload = {
          date: fd.date,
          start_time: fd.start_time || "",
          title: fd.title,
          run_type: fd.run_type,
          distance_mi: distMi,
          duration_sec: durSec,
          elapsed_sec: elapSec || null,
          elevation_gain_ft: fd.elevation_gain_ft || 0,
          avg_hr: fd.avg_hr || null,
          max_hr: fd.max_hr || null,
          avg_cadence: fd.avg_cadence || null,
          calories: fd.calories || null,
          effort_rpe: fd.effort_rpe || null,
          shoe_id: fd.shoe_id || null,
          surface: fd.surface || "road",
          weather: fd.weather || "",
          location: fd.location || "",
          teammates: selectedTeammates,
          notes: fd.notes || "",
          source: existing ? existing.source : mode === "advanced" ? "manual_advanced" : "manual_basic",
        };
        try {
          if (existing) {
            await api(`/api/running/runs/${existing.id}`, { method: "PUT", body: JSON.stringify(payload) });
            toast("Run updated!");
          } else {
            await api("/api/running/runs", { method: "POST", body: JSON.stringify(payload) });
            toast("Run logged!");
          }
          closeModal();
          renderCurrentView();
        } catch (err) {
          toast(err.message, true);
        }
      };
    };
    renderForm();
  }

  function openRunDetailModal(run) {
    if (!run) return;
    let detailMode = state.mode === "basic" ? "basic" : "advanced";
    let mapMode = "route";
    const track = Array.isArray(run.track) ? run.track : [];
    const splits = run.splits || [];
    const avgPace = run.pace_sec_per_mi || (run.distance_mi > 0 ? run.duration_sec / run.distance_mi : 0);
    const paces = splits.map((s) => Number(s.pace_sec || 0)).filter((x) => x > 0);
    const minP = paces.length ? Math.min(...paces) : (avgPace || 480);
    const maxP = paces.length ? Math.max(...paces) : (avgPace || 600);
    const pSpan = Math.max(15, maxP - minP);

    // Precompute Strava/Garmin pro telemetry from track & splits
    const grades = _calcTrackGrades(track);
    const eles = track.map((p) => p[2]).filter((v) => v != null).map(Number);
    let elevLossFt = 0;
    for (let i = 1; i < track.length; i++) {
      if (track[i - 1][2] != null && track[i][2] != null) {
        const de = Number(track[i][2]) - Number(track[i - 1][2]);
        if (de < -2.6) elevLossFt += Math.abs(de);
      }
    }
    const maxGrade = grades.length ? Math.max(...grades) : 0;
    const minGrade = grades.length ? Math.min(...grades) : 0;
    const hrPts = track.map((p) => p[4]).filter((v) => v != null && v > 40).map(Number);
    const maxHrEst = Math.max(run.max_hr || 0, hrPts.length ? Math.max(...hrPts) : 0, 185);
    const effHr = run.avg_hr || (hrPts.length ? Math.round(hrPts.reduce((a, b) => a + b, 0) / hrPts.length) : 0);
    const stoppedSec = Math.max(0, (run.elapsed_sec || run.duration_sec || 0) - (run.duration_sec || 0));
    const moveEffPct = (run.elapsed_sec || 0) > 0 ? Math.round(((run.duration_sec || 0) / run.elapsed_sec) * 100) : 100;
    const elevPerMi = run.distance_mi > 0 ? Math.round((run.elevation_gain_ft || 0) / run.distance_mi) : 0;
    const calPerMi = run.distance_mi > 0 && run.calories ? Math.round(run.calories / run.distance_mi) : 0;
    const strideM = (run.avg_cadence && avgPace > 0) ? (1609.344 / ((avgPace / 60) * run.avg_cadence)) : 0;
    const cardiacEff = (effHr > 0 && run.duration_sec > 0 && run.distance_mi > 0)
      ? ((run.distance_mi * 1609.344) / ((run.duration_sec / 60) * effHr))
      : 0;
    // Grade-Adjusted Pace (Minetti-simplified proxy using elev gain/loss per mile)
    const netSlopeFactor = run.distance_mi > 0 ? (((run.elevation_gain_ft || 0) * 0.00055) - (elevLossFt * 0.00025)) / run.distance_mi : 0;
    const gapPace = avgPace > 0 ? avgPace / Math.max(0.82, Math.min(1.35, 1 + netSlopeFactor)) : 0;

    // Split variance & negative split
    let splitCv = 0, negSplitDelta = null;
    if (paces.length >= 2) {
      const mean = paces.reduce((a, b) => a + b, 0) / paces.length;
      const sd = Math.sqrt(paces.reduce((a, b) => a + (b - mean) ** 2, 0) / paces.length);
      splitCv = mean > 0 ? (sd / mean) * 100 : 0;
      const mid = Math.floor(paces.length / 2);
      const h1 = paces.slice(0, mid).reduce((a, b) => a + b, 0) / Math.max(1, mid);
      const h2 = paces.slice(mid).reduce((a, b) => a + b, 0) / Math.max(1, paces.length - mid);
      negSplitDelta = h2 - h1; // negative = faster 2nd half!
    }

    // HR Zone distribution (Z1-Z5 relative to estimated max HR)
    const zBounds = [
      { name: "Z1 Recovery", min: 0, max: Math.round(maxHrEst * 0.60), color: "#94a3b8", bg: "rgba(148,163,184,0.09)" },
      { name: "Z2 Aerobic", min: Math.round(maxHrEst * 0.60), max: Math.round(maxHrEst * 0.70), color: "#3b82f6", bg: "rgba(59,130,246,0.10)" },
      { name: "Z3 Tempo", min: Math.round(maxHrEst * 0.70), max: Math.round(maxHrEst * 0.80), color: "#00c805", bg: "rgba(0,200,5,0.10)" },
      { name: "Z4 Threshold", min: Math.round(maxHrEst * 0.80), max: Math.round(maxHrEst * 0.90), color: "#f5b942", bg: "rgba(245,185,66,0.10)" },
      { name: "Z5 VO₂ Max", min: Math.round(maxHrEst * 0.90), max: 250, color: "#ef4444", bg: "rgba(239,68,68,0.10)" },
    ];
    const zCounts = [0, 0, 0, 0, 0];
    hrPts.forEach((h) => {
      const zi = zBounds.findIndex((z, i) => i === 4 ? true : h < z.max);
      zCounts[Math.max(0, zi)]++;
    });
    const zLabelFor = (h) => {
      if (!h) return "—";
      const i = zBounds.findIndex((z, idx) => idx === 4 ? true : h < z.max);
      return `Z${i + 1}`;
    };

    const hasPaceStream = track.some((p) => p[5] != null && p[5] > 120 && p[5] < 1500);
    const hasHrStream = hrPts.length >= 3;
    const hasElevStream = eles.length >= 2;

    const renderView = () => {
      const isAdv = detailMode === "advanced";
      let cumSec = 0;
      const html = `
        <div>
          <div class="detail-mode-tabs">
            <div class="subtabs">
              <button type="button" class="subtab-btn ${!isAdv ? "active" : ""}" id="run-det-basic">Basic</button>
              <button type="button" class="subtab-btn ${isAdv ? "active" : ""}" id="run-det-adv">Advanced (Strava / Garmin)</button>
            </div>
            <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap">
              <span class="muted" style="font-size:12px">${V.esc(run.date)}${run.start_time ? ` at ${V.esc(run.start_time)}` : ""}${run.location ? ` • ${V.esc(run.location)}` : ""}${run.weather ? ` • ${V.esc(run.weather)}` : ""}</span>
              <button type="button" class="btn btn-ghost btn-sm" id="btn-detail-edit-run">Edit</button>
              <button type="button" class="btn btn-ghost btn-sm danger" id="btn-detail-del-run">Delete</button>
            </div>
          </div>

          <div class="grid g-4 mb-16" style="gap:10px">
            <div class="kpi-card" style="padding:10px 12px"><div class="kpi-label">Distance</div><div class="kpi-value num" style="font-size:20px">${run.distance_mi.toFixed(2)} mi</div><div class="kpi-meta">${V.esc((run.run_type || "easy").toUpperCase())} • ${V.esc(run.surface || "road")}</div></div>
            <div class="kpi-card" style="padding:10px 12px"><div class="kpi-label">Moving Time</div><div class="kpi-value num" style="font-size:20px">${V.esc(run.duration_str)}</div><div class="kpi-meta">Elapsed ${V.esc(run.elapsed_str || run.duration_str)}${stoppedSec > 5 ? ` (${fmtDurShort(stoppedSec)} paused)` : ""}</div></div>
            <div class="kpi-card" style="padding:10px 12px"><div class="kpi-label">Avg Pace</div><div class="kpi-value num" style="font-size:20px;color:#ff5000">${V.esc(run.pace_str)}</div><div class="kpi-meta">${gapPace ? `Est. GAP ${fmtPaceShort(gapPace)}` : (run.shoe_name ? V.esc(run.shoe_name) : "—")}</div></div>
            <div class="kpi-card" style="padding:10px 12px"><div class="kpi-label">Elevation Gain</div><div class="kpi-value num" style="font-size:20px">${Math.round(run.elevation_gain_ft || 0)} ft</div><div class="kpi-meta">${elevLossFt ? `Loss ${Math.round(elevLossFt)} ft • ` : ""}${elevPerMi} ft/mi</div></div>
          </div>

          ${
            isAdv
              ? `<div class="analyst-stat-grid mb-16">
                  <div class="analyst-stat"><div class="k">Best Split</div><div class="v pos">${paces.length ? fmtPaceShort(minP) : "—"}</div></div>
                  <div class="analyst-stat"><div class="k">Pace CV%</div><div class="v">${splitCv ? `${splitCv.toFixed(1)}%` : "—"}</div></div>
                  <div class="analyst-stat"><div class="k">Avg / Max HR</div><div class="v">${effHr ? `${effHr} / ${run.max_hr || maxHrEst} bpm` : "—"}</div></div>
                  <div class="analyst-stat"><div class="k">Cardiac Eff.</div><div class="v">${cardiacEff ? `${cardiacEff.toFixed(2)} m/bt` : "—"}</div></div>
                  <div class="analyst-stat"><div class="k">Avg Cadence</div><div class="v">${run.avg_cadence ? `${run.avg_cadence} spm` : "—"}</div></div>
                  <div class="analyst-stat"><div class="k">Est. Stride</div><div class="v">${strideM ? `${strideM.toFixed(2)} m` : "—"}</div></div>
                  <div class="analyst-stat"><div class="k">Calories / Mi</div><div class="v">${run.calories ? `${run.calories} (${calPerMi}/mi)` : "—"}</div></div>
                  <div class="analyst-stat"><div class="k">Grade Range</div><div class="v">${minGrade.toFixed(1)}% / +${maxGrade.toFixed(1)}%</div></div>
                  <div class="analyst-stat"><div class="k">Moving Eff.</div><div class="v">${moveEffPct}%</div></div>
                  <div class="analyst-stat"><div class="k">Split Trend</div><div class="v ${negSplitDelta !== null && negSplitDelta <= 0 ? "pos" : ""}">${negSplitDelta === null ? "—" : `${negSplitDelta <= 0 ? "Neg" : "Pos"} ${negSplitDelta > 0 ? "+" : ""}${Math.round(negSplitDelta)}s/mi`}</div></div>
                  <div class="analyst-stat"><div class="k">Effort RPE</div><div class="v">${run.effort_rpe ? `${run.effort_rpe}/10` : "—"}</div></div>
                  <div class="analyst-stat"><div class="k">Shoe</div><div class="v" style="font-size:12px">${V.esc(run.shoe_name || "—")}</div></div>
                </div>`
              : `<div style="display:flex;gap:16px;flex-wrap:wrap;font-size:12.5px;margin-bottom:14px;padding:10px 12px;border:1px solid var(--border);border-radius:10px">
                  ${run.avg_hr ? `<span><strong>HR:</strong> ${run.avg_hr}${run.max_hr ? ` / ${run.max_hr}` : ""} bpm</span>` : ""}
                  ${run.avg_cadence ? `<span><strong>Cadence:</strong> ${run.avg_cadence} spm</span>` : ""}
                  ${run.calories ? `<span><strong>Calories:</strong> ${run.calories}</span>` : ""}
                  ${run.effort_rpe ? `<span><strong>RPE:</strong> ${run.effort_rpe}/10</span>` : ""}
                  ${run.shoe_name ? `<span><strong>Shoe:</strong> ${V.esc(run.shoe_name)}</span>` : ""}
                  <span><strong>Source:</strong> ${V.esc((run.source || "manual").toUpperCase())}</span>
                </div>`
          }

          ${
            run.has_gps
              ? `<div class="telemetry-live-bar" id="detail-live-readout">Hover or zoom the GPS map or any telemetry chart below to inspect distance, elevation, grade %, pace &amp; HR in sync.</div>
                 <div class="telemetry-panel">
                   <div class="telemetry-hdr">
                     <div>
                       <div class="telemetry-title">GPS Route Map (Full Width)</div>
                       <div class="telemetry-sub">Scroll to zoom (up to 14×) • Drag to pan • Double-click to reset • Zooming any chart highlights that segment here</div>
                     </div>
                     <div class="chart-type-pills" id="detail-map-color-pills">
                       <button type="button" class="chart-type-btn ${mapMode === "route" ? "active" : ""}" data-det-map-mode="route">Route</button>
                       <button type="button" class="chart-type-btn ${mapMode === "pace" ? "active" : ""}" data-det-map-mode="pace">Pace</button>
                       <button type="button" class="chart-type-btn ${mapMode === "elev" ? "active" : ""}" data-det-map-mode="elev">Elev</button>
                       <button type="button" class="chart-type-btn ${mapMode === "hr" ? "active" : ""}" data-det-map-mode="hr">HR</button>
                     </div>
                   </div>
                   <div class="chart-box" style="height:340px"><canvas id="detail-run-map"></canvas></div>
                 </div>`
              : ""
          }

          ${
            hasElevStream
              ? `<div class="telemetry-panel">
                  <div class="telemetry-hdr">
                    <div>
                      <div class="telemetry-title">Elevation Profile (Full Width)</div>
                      <div class="telemetry-sub">Min ${Math.round(Math.min(...eles))} ft • Max ${Math.round(Math.max(...eles))} ft • Scroll to zoom • Drag to pan</div>
                    </div>
                  </div>
                  <div class="chart-box" style="height:220px"><canvas id="detail-run-elev"></canvas><div class="chart-tooltip" id="detail-elev-tip"></div></div>
                </div>`
              : ""
          }

          ${
            isAdv && hasPaceStream
              ? `<div class="telemetry-panel">
                  <div class="telemetry-hdr">
                    <div>
                      <div class="telemetry-title">Pace Stream (min/mi — Faster = Higher)</div>
                      <div class="telemetry-sub">Dashed yellow line shows average pace (${fmtPaceShort(avgPace)}) • Zoom &amp; pan to inspect surges</div>
                    </div>
                  </div>
                  <div class="chart-box" style="height:200px"><canvas id="detail-run-pace"></canvas><div class="chart-tooltip" id="detail-pace-tip"></div></div>
                </div>`
              : ""
          }

          ${
            isAdv && hasHrStream
              ? `<div class="telemetry-panel">
                  <div class="telemetry-hdr">
                    <div>
                      <div class="telemetry-title">Heart Rate Stream &amp; Zones (bpm)</div>
                      <div class="telemetry-sub">Color-banded Z1–Z5 based on ${maxHrEst} bpm max HR</div>
                    </div>
                  </div>
                  <div class="chart-box" style="height:200px"><canvas id="detail-run-hr"></canvas><div class="chart-tooltip" id="detail-hr-tip"></div></div>
                </div>`
              : ""
          }

          ${
            isAdv && hasElevStream
              ? `<div class="telemetry-panel">
                  <div class="telemetry-hdr">
                    <div>
                      <div class="telemetry-title">Grade % Profile (Uphill vs. Downhill)</div>
                      <div class="telemetry-sub">Orange = uphill climb • Green = downhill descent</div>
                    </div>
                  </div>
                  <div class="chart-box" style="height:170px"><canvas id="detail-run-grade"></canvas><div class="chart-tooltip" id="detail-grade-tip"></div></div>
                </div>`
              : ""
          }

          ${
            isAdv && hasHrStream
              ? `<div class="telemetry-panel">
                  <div class="telemetry-title" style="margin-bottom:10px">Heart Rate Zone Distribution</div>
                  ${zBounds.map((z, i) => {
                    const share = hrPts.length ? (zCounts[i] / hrPts.length) * 100 : 0;
                    return `<div class="hr-zone-row">
                      <span style="color:${z.color};font-weight:700">${z.name}</span>
                      <div class="hr-zone-track"><div class="hr-zone-fill" style="width:${share.toFixed(1)}%;background:${z.color}"></div></div>
                      <span class="right num muted">${share.toFixed(1)}%</span>
                      <span class="right num muted">${zCounts[i]} pts</span>
                    </div>`;
                  }).join("")}
                </div>`
              : ""
          }

          ${
            splits.length
              ? `<div class="telemetry-panel">
                  <div class="telemetry-title" style="margin-bottom:10px">Per-Mile Splits Analysis</div>
                  ${isAdv
                    ? `<div class="table-wrap"><table>
                        <thead><tr><th>Mile</th><th class="right">Pace</th><th>Speed Bar</th><th class="right">Δ vs Avg</th><th class="right">Cum Time</th><th class="right">Elev Δ</th><th class="right">Avg HR</th><th class="right">Zone</th></tr></thead>
                        <tbody>${splits.map((sp) => {
                          const dMi = Number(sp.distance_mi || 1);
                          cumSec += Number(sp.pace_sec || 0) * dMi;
                          const diff = avgPace > 0 ? Math.round(Number(sp.pace_sec || 0) - avgPace) : 0;
                          const pctFast = 25 + ((maxP - Number(sp.pace_sec || maxP)) / pSpan) * 75;
                          return `<tr>
                            <td class="num"><strong>${sp.mile}</strong>${dMi < 0.99 ? ` <span class="muted">(${dMi.toFixed(2)})</span>` : ""}</td>
                            <td class="right num" style="color:#ff5000;font-weight:700">${fmtPaceShort(sp.pace_sec)}</td>
                            <td style="min-width:120px"><div style="height:10px;background:rgba(255,255,255,0.06);border-radius:6px;overflow:hidden"><div style="height:100%;width:${Math.max(12, Math.min(100, pctFast)).toFixed(0)}%;background:#ff5000;border-radius:6px"></div></div></td>
                            <td class="right num ${diff <= 0 ? "pos" : "neg"}">${diff > 0 ? "+" : ""}${diff}s</td>
                            <td class="right num muted">${fmtDurShort(cumSec)}</td>
                            <td class="right num muted">${sp.elev_ft > 0 ? "+" : ""}${Math.round(sp.elev_ft || 0)} ft</td>
                            <td class="right num muted">${sp.avg_hr ? `${sp.avg_hr} bpm` : "—"}</td>
                            <td class="right"><span class="badge badge-neutral">${zLabelFor(sp.avg_hr)}</span></td>
                          </tr>`;
                        }).join("")}</tbody>
                      </table></div>`
                    : `<div style="display:flex;flex-direction:column;gap:6px">
                        ${splits.map((sp) => {
                          const pctFast = 35 + ((maxP - Number(sp.pace_sec || maxP)) / pSpan) * 65;
                          return `<div style="display:grid;grid-template-columns:46px 64px 1fr 56px 56px;align-items:center;gap:8px;font-size:12px">
                            <span class="muted num">Mi ${sp.mile}</span>
                            <span class="num" style="font-weight:600;color:#ff5000">${fmtPaceShort(sp.pace_sec)}</span>
                            <div style="height:10px;background:rgba(255,255,255,0.06);border-radius:6px;overflow:hidden"><div style="height:100%;width:${Math.max(15, Math.min(100, pctFast)).toFixed(0)}%;background:#ff5000;border-radius:6px"></div></div>
                            <span class="right num muted">${sp.elev_ft > 0 ? "+" : ""}${Math.round(sp.elev_ft || 0)} ft</span>
                            <span class="right num muted">${sp.avg_hr ? `${sp.avg_hr}♡` : "—"}</span>
                          </div>`;
                        }).join("")}
                      </div>`
                  }
                </div>`
              : ""
          }
          ${run.notes ? `<div style="padding:10px 12px;border-radius:8px;background:var(--surface-2);font-size:12.5px"><strong>Notes:</strong> ${V.esc(run.notes)}</div>` : ""}
        </div>`;

      openModal(run.title, html, true, { skipAutoMode: true });

      document.getElementById("run-det-basic").onclick = () => { if (detailMode !== "basic") { detailMode = "basic"; renderView(); } };
      document.getElementById("run-det-adv").onclick = () => { if (detailMode !== "advanced") { detailMode = "advanced"; renderView(); } };
      document.getElementById("btn-detail-edit-run").onclick = () => openRunModal(run);
      document.getElementById("btn-detail-del-run").onclick = async () => {
        if (!confirm("Delete this run?")) return;
        await api(`/api/running/runs/${run.id}`, { method: "DELETE" });
        closeModal();
        toast("Run deleted");
        renderCurrentView();
      };

      const readout = document.getElementById("detail-live-readout");
      const updateReadout = (idx) => {
        if (!readout) return;
        if (idx < 0 || idx >= track.length) {
          readout.textContent = "Hover or zoom the GPS map or any telemetry chart below to inspect distance, elevation, grade %, pace & HR in sync.";
          return;
        }
        const p = track[idx];
        const parts = [`Dist: ${Number(p[3] || 0).toFixed(2)} mi`];
        if (p[2] != null) parts.push(`Elev: ${Math.round(p[2])} ft`);
        parts.push(`Grade: ${grades[idx] > 0 ? "+" : ""}${grades[idx]}%`);
        if (p[5] != null && p[5] < 1500) parts.push(`Pace: ${fmtPaceShort(p[5])}`);
        if (p[4] != null) parts.push(`HR: ${p[4]} bpm (${zLabelFor(p[4])})`);
        readout.textContent = parts.join("   |   ");
      };

      requestAnimationFrame(() => {
        const mapEl = document.getElementById("detail-run-map");
        const elevEl = document.getElementById("detail-run-elev");
        const paceEl = document.getElementById("detail-run-pace");
        const hrEl = document.getElementById("detail-run-hr");
        const gradeEl = document.getElementById("detail-run-grade");

        const onAnyHover = (idx) => {
          updateReadout(idx);
          if (mapEl && mapEl._paintRoute) mapEl._paintRoute(idx);
        };
        const onAnyZoom = (s, e) => {
          if (mapEl && mapEl._paintRoute) mapEl._paintRoute(undefined, [s, e]);
        };

        if (mapEl) {
          const drawMap = () => drawRouteMap(mapEl, track, { height: 340, colorMode: mapMode, onHoverIndex: (idx) => updateReadout(idx) });
          drawMap();
          document.querySelectorAll("[data-det-map-mode]").forEach((btn) => {
            btn.onclick = () => {
              mapMode = btn.dataset.detMapMode;
              document.querySelectorAll("[data-det-map-mode]").forEach((b) => b.classList.toggle("active", b.dataset.detMapMode === mapMode));
              drawMap();
            };
          });
        }
        if (elevEl) {
          drawElevProfile(elevEl, track, { height: 220, tooltipEl: document.getElementById("detail-elev-tip"), onHoverIndex: onAnyHover, onZoomChange: onAnyZoom });
        }
        if (paceEl && isAdv && hasPaceStream) {
          const pacePts = track.map((p, i) => ({
            label: `${Number(p[3] || 0).toFixed(2)} mi`,
            value: p[5] && p[5] > 120 && p[5] < 1500 ? Number(p[5]) : (avgPace || 540),
          }));
          C.drawRobinhoodLine(paceEl, {
            height: 200,
            points: pacePts,
            color: "#00c805",
            valueFormat: "pace",
            invertAxis: true,
            invertTrend: true,
            showYAxis: true,
            chartType: "line",
            refValue: avgPace || undefined,
            refColor: "#f5b942",
            refLabel: avgPace ? `Avg ${fmtPaceShort(avgPace)}` : "",
            tooltipEl: document.getElementById("detail-pace-tip"),
            onHoverIndex: onAnyHover,
            onZoomChange: onAnyZoom,
          });
        }
        if (hrEl && isAdv && hasHrStream) {
          const hrStream = track.map((p) => ({
            label: `${Number(p[3] || 0).toFixed(2)} mi`,
            value: p[4] ? Number(p[4]) : effHr,
          }));
          C.drawRobinhoodLine(hrEl, {
            height: 200,
            points: hrStream,
            color: "#ef4444",
            valueFormat: "integer",
            unit: " bpm",
            showYAxis: true,
            chartType: "line",
            bands: zBounds.map((z) => ({ min: z.min, max: z.max, color: z.bg })),
            tooltipEl: document.getElementById("detail-hr-tip"),
            onHoverIndex: onAnyHover,
            onZoomChange: onAnyZoom,
          });
        }
        if (gradeEl && isAdv && hasElevStream) {
          const gStep = Math.max(1, Math.floor(track.length / 48));
          const gLabels = [], gVals = [], gCols = [];
          for (let i = 0; i < track.length; i += gStep) {
            gLabels.push(`${Number(track[i][3] || 0).toFixed(1)} mi`);
            const gv = grades[i];
            gVals.push(Math.abs(gv));
            gCols.push(gv >= 0 ? "#ff5000" : "#00c805");
          }
          C.drawBarChart(gradeEl, {
            height: 170,
            labels: gLabels,
            series: [{ name: "Grade", values: gVals, color: "#ff5000", colors: gCols }],
            valueFormat: "percent",
            chartType: "bar",
            tooltipEl: document.getElementById("detail-grade-tip"),
            onHoverIndex: (li) => onAnyHover(li >= 0 ? Math.min(track.length - 1, li * gStep) : -1),
          });
        }
      });
    };

    renderView();
  }

  function openDiscRoundDetailModal(rd) {
    if (!rd) return;
    let dMode = state.mode === "basic" ? "basic" : "advanced";
    const parTxt = (v) => (v === 0 ? "E" : v > 0 ? `+${v}` : `${v}`);
    const parList = (rd.hole_pars || "").split(",").map((x) => parseInt(x.trim(), 10)).filter((n) => n > 0);
    const hasHoles = (rd.scores || []).some((sc) => (sc.hole_scores || "").trim().length > 0);
    const hCount = Math.max(rd.holes_count || 0, ...rd.scores.map((sc) => (sc.hole_scores || "").split(",").filter((x) => x.trim()).length), 1);
    const parOf = (i) => (i < parList.length ? parList[i] : 3);
    const colors = ["#00c805", "#3b82f6", "#a78bfa", "#f5b942", "#ff5000", "#14b8a6"];

    const renderView = () => {
      const isAdv = dMode === "advanced";
      const me = (rd.scores || []).find((s) => s.is_me) || rd.scores[0];
      const meHoles = me ? (me.hole_scores || "").split(",").map((x) => parseInt(x.trim(), 10)).filter((n) => !Number.isNaN(n) && n > 0) : [];

      let bounceBackPct = "—", bogeyFreeStreak = 0, front9 = "—", back9 = "—", par3Avg = "—", par4Avg = "—", hardest = "—", easiest = "—";
      const dist = { ace: 0, eagle: 0, birdie: 0, par: 0, bogey: 0, dbl: 0 };
      if (meHoles.length) {
        let curBf = 0, bbOpp = 0, bbHit = 0;
        const p3 = [], p4 = [], hDiffs = [];
        meHoles.forEach((v, i) => {
          const p = parOf(i);
          const d = v - p;
          hDiffs.push({ hole: i + 1, diff: d, par: p, val: v });
          if (v === 1) dist.ace++;
          else if (d <= -2) dist.eagle++;
          else if (d === -1) dist.birdie++;
          else if (d === 0) dist.par++;
          else if (d === 1) dist.bogey++;
          else dist.dbl++;
          if (d <= 0) { curBf++; bogeyFreeStreak = Math.max(bogeyFreeStreak, curBf); } else curBf = 0;
          if (i > 0 && meHoles[i - 1] > parOf(i - 1)) { bbOpp++; if (d <= 0) bbHit++; }
          if (p === 3) p3.push(v); else p4.push(v);
        });
        if (bbOpp) bounceBackPct = `${Math.round((bbHit / bbOpp) * 100)}%`;
        front9 = meHoles.slice(0, 9).reduce((a, b) => a + b, 0);
        if (meHoles.length >= 18) back9 = meHoles.slice(9, 18).reduce((a, b) => a + b, 0);
        if (p3.length) par3Avg = (p3.reduce((a, b) => a + b, 0) / p3.length).toFixed(2);
        if (p4.length) par4Avg = (p4.reduce((a, b) => a + b, 0) / p4.length).toFixed(2);
        const sortedH = [...hDiffs].sort((a, b) => b.diff - a.diff);
        hardest = `H${sortedH[0].hole} (${sortedH[0].val}/${sortedH[0].par})`;
        easiest = `H${sortedH[sortedH.length - 1].hole} (${sortedH[sortedH.length - 1].val}/${sortedH[sortedH.length - 1].par})`;
      }

      const html = `
        <div>
          <div class="detail-mode-tabs">
            <div class="subtabs">
              <button type="button" class="subtab-btn ${!isAdv ? "active" : ""}" id="dg-det-basic">Basic</button>
              <button type="button" class="subtab-btn ${isAdv ? "active" : ""}" id="dg-det-adv">Advanced Analytics</button>
            </div>
            <div style="display:flex;gap:8px;align-items:center">
              <span class="muted" style="font-size:12px">${V.esc(rd.date)} • ${rd.holes_count} holes (Par ${rd.course_par})${rd.weather ? ` • ${V.esc(rd.weather)}` : ""}${rd.wind ? ` • Wind: ${V.esc(rd.wind)}` : ""}</span>
              <button type="button" class="btn btn-ghost btn-sm" id="dg-det-edit">Edit</button>
            </div>
          </div>

          <div class="table-wrap mb-16">
            <table>
              <thead><tr><th>Player</th><th class="right">Score</th><th class="right">+/-</th><th class="right">Ace</th><th class="right">Bird</th><th class="right">Par</th><th class="right">Bog</th><th class="right">OB</th></tr></thead>
              <tbody>
                ${(rd.scores || []).map((sc, i) => `<tr>
                  <td><span style="display:inline-block;width:8px;height:8px;border-radius:50%;background:${colors[i % colors.length]};margin-right:6px"></span><strong>${V.esc(sc.player_name)}</strong> ${sc.is_me ? `<span class="badge badge-green">You</span>` : ""}</td>
                  <td class="right num"><strong>${sc.total_score}</strong></td>
                  <td class="right num ${sc.to_par <= 0 ? "pos" : "neg"}"><strong>${parTxt(sc.to_par)}</strong></td>
                  <td class="right num">${sc.aces || 0}</td>
                  <td class="right num">${sc.birdies || 0}</td>
                  <td class="right num muted">${sc.pars || 0}</td>
                  <td class="right num muted">${sc.bogeys || 0}</td>
                  <td class="right num muted">${sc.ob_strokes || 0}</td>
                </tr>`).join("")}
              </tbody>
            </table>
          </div>

          ${isAdv && hasHoles ? `
            <div class="analyst-stat-grid mb-16">
              <div class="analyst-stat"><div class="k">Front / Back 9</div><div class="v">${front9} / ${back9}</div></div>
              <div class="analyst-stat"><div class="k">Bogey-Free Streak</div><div class="v pos">${bogeyFreeStreak} holes</div></div>
              <div class="analyst-stat"><div class="k">Bounce-Back %</div><div class="v">${bounceBackPct}</div></div>
              <div class="analyst-stat"><div class="k">Par 3 / Par 4+ Avg</div><div class="v">${par3Avg} / ${par4Avg}</div></div>
              <div class="analyst-stat"><div class="k">Hardest Hole</div><div class="v neg">${hardest}</div></div>
              <div class="analyst-stat"><div class="k">Best Hole</div><div class="v pos">${easiest}</div></div>
            </div>
            <div class="telemetry-panel">
              <div class="telemetry-hdr">
                <div>
                  <div class="telemetry-title">Cumulative +/- to Par (Hole by Hole)</div>
                  <div class="telemetry-sub">Zoom &amp; pan to inspect stretches • Lower line = better</div>
                </div>
              </div>
              <div class="chart-box" style="height:230px"><canvas id="dg-det-traj"></canvas></div>
            </div>
            <div class="telemetry-panel">
              <div class="telemetry-title" style="margin-bottom:10px">Scoring Distribution (${V.esc(me ? me.player_name : "You")})</div>
              ${[
                ["Ace", dist.ace, "#a78bfa"],
                ["Eagle-", dist.eagle, "#00e676"],
                ["Birdie", dist.birdie, "#00c805"],
                ["Par", dist.par, "#94a3b8"],
                ["Bogey", dist.bogey, "#f5b942"],
                ["Double+", dist.dbl, "#ef4444"],
              ].map(([lbl, cnt, col]) => {
                const pct = meHoles.length ? (cnt / meHoles.length) * 100 : 0;
                return `<div class="hr-zone-row">
                  <span style="color:${col};font-weight:700">${lbl}</span>
                  <div class="hr-zone-track"><div class="hr-zone-fill" style="width:${pct.toFixed(1)}%;background:${col}"></div></div>
                  <span class="right num muted">${pct.toFixed(0)}%</span>
                  <span class="right num muted">${cnt}</span>
                </div>`;
              }).join("")}
            </div>
          ` : (isAdv && !hasHoles ? `<div class="card muted" style="font-size:12.5px">Switch this round to <strong>By Hole (Scorecard)</strong> in Edit to unlock hole-by-hole trajectories, bounce-back rates &amp; scoring distributions!</div>` : "")}
          ${rd.notes ? `<div style="padding:10px 12px;border-radius:8px;background:var(--surface-2);font-size:12.5px;margin-top:12px"><strong>Notes:</strong> ${V.esc(rd.notes)}</div>` : ""}
        </div>`;

      openModal(`${rd.course_name} • ${rd.layout}`, html, true, { skipAutoMode: true });
      document.getElementById("dg-det-basic").onclick = () => { if (dMode !== "basic") { dMode = "basic"; renderView(); } };
      document.getElementById("dg-det-adv").onclick = () => { if (dMode !== "advanced") { dMode = "advanced"; renderView(); } };
      document.getElementById("dg-det-edit").onclick = () => openDiscRoundModal(rd);

      if (isAdv && hasHoles) {
        requestAnimationFrame(() => {
          const el = document.getElementById("dg-det-traj");
          if (!el) return;
          const pts = Array.from({ length: hCount }, (_, i) => ({ label: `H${i + 1}`, value: 0 }));
          const multiSeries = (rd.scores || []).map((sc, pIdx) => {
            const vals = (sc.hole_scores || "").split(",").map((x) => parseInt(x.trim(), 10));
            let cum = 0;
            const seriesVals = Array.from({ length: hCount }, (_, hi) => {
              const v = vals[hi];
              if (!Number.isNaN(v) && v > 0) cum += v - parOf(hi);
              return cum;
            });
            return { name: sc.player_name, values: seriesVals, color: colors[pIdx % colors.length] };
          });
          C.drawRobinhoodLine(el, {
            height: 230,
            points: pts,
            multiSeries,
            showYAxis: true,
            valueFormat: "integer",
            smooth: false,
            enableZoom: true,
          });
        });
      }
    };
    renderView();
  }

  function openWorkoutDetailModal(w, allWorkouts = []) {
    if (!w) return;
    let wMode = state.mode === "basic" ? "basic" : "advanced";
    const sameType = allWorkouts.filter((x) => x.workout_type === w.workout_type && x.id !== w.id);
    const avgDur = sameType.length ? sameType.reduce((a, b) => a + Number(b.duration_mins || 0), 0) / sameType.length : Number(w.duration_mins || 0);
    const avgCal = sameType.length ? sameType.reduce((a, b) => a + Number(b.calories || 0), 0) / sameType.length : Number(w.calories || 0);
    const calPerMin = w.duration_mins > 0 && w.calories ? (w.calories / w.duration_mins).toFixed(1) : "—";
    const calPerMi = w.distance_mi > 0 && w.calories ? Math.round(w.calories / w.distance_mi) : "—";
    const paceStr = w.distance_mi > 0 && w.duration_mins > 0 ? fmtPaceShort((w.duration_mins * 60) / w.distance_mi) : "—";

    const renderView = () => {
      const isAdv = wMode === "advanced";
      const html = `
        <div>
          <div class="detail-mode-tabs">
            <div class="subtabs">
              <button type="button" class="subtab-btn ${!isAdv ? "active" : ""}" id="wk-det-basic">Basic</button>
              <button type="button" class="subtab-btn ${isAdv ? "active" : ""}" id="wk-det-adv">Advanced</button>
            </div>
            <span class="muted" style="font-size:12px">${V.esc(w.date)} • ${V.esc((w.workout_type || "").replace(/_/g, " "))} • ${V.esc(w.intensity || "")}</span>
          </div>
          <div class="grid g-4 mb-16" style="gap:10px">
            <div class="kpi-card" style="padding:10px 12px"><div class="kpi-label">Duration</div><div class="kpi-value num">${w.duration_mins} min</div></div>
            <div class="kpi-card" style="padding:10px 12px"><div class="kpi-label">Calories</div><div class="kpi-value num">${w.calories || "—"}</div></div>
            <div class="kpi-card" style="padding:10px 12px"><div class="kpi-label">Distance</div><div class="kpi-value num">${w.distance_mi ? `${w.distance_mi} mi` : "—"}</div></div>
            <div class="kpi-card" style="padding:10px 12px"><div class="kpi-label">Mood After</div><div class="kpi-value num">${w.mood_after ? `${w.mood_after}/5` : "—"}</div></div>
          </div>
          ${isAdv ? `
            <div class="analyst-stat-grid mb-16">
              <div class="analyst-stat"><div class="k">Burn Rate</div><div class="v">${calPerMin === "—" ? "—" : `${calPerMin} cal/min`}</div></div>
              <div class="analyst-stat"><div class="k">Energy / Mile</div><div class="v">${calPerMi === "—" ? "—" : `${calPerMi} cal/mi`}</div></div>
              <div class="analyst-stat"><div class="k">Avg Pace</div><div class="v">${paceStr}</div></div>
              <div class="analyst-stat"><div class="k">vs Type Avg Dur</div><div class="v ${w.duration_mins >= avgDur ? "pos" : ""}">${w.duration_mins >= avgDur ? "+" : ""}${Math.round(w.duration_mins - avgDur)} min</div></div>
            </div>
            <div class="telemetry-panel">
              <div class="telemetry-title" style="margin-bottom:8px">This Workout vs. Average ${V.esc((w.workout_type || "").replace(/_/g, " "))}</div>
              <div class="chart-box" style="height:190px"><canvas id="wk-det-cmp"></canvas></div>
            </div>
          ` : ""}
          ${w.exercises ? `<div class="telemetry-panel"><div class="telemetry-title" style="margin-bottom:6px">Exercises / Details</div><div style="font-size:13px;white-space:pre-wrap">${V.esc(w.exercises)}</div></div>` : ""}
          ${w.notes ? `<div style="padding:10px 12px;border-radius:8px;background:var(--surface-2);font-size:12.5px"><strong>Notes:</strong> ${V.esc(w.notes)}</div>` : ""}
        </div>`;

      openModal(w.title, html, isAdv, { skipAutoMode: true });
      document.getElementById("wk-det-basic").onclick = () => { if (wMode !== "basic") { wMode = "basic"; renderView(); } };
      document.getElementById("wk-det-adv").onclick = () => { if (wMode !== "advanced") { wMode = "advanced"; renderView(); } };

      if (isAdv) {
        requestAnimationFrame(() => {
          const el = document.getElementById("wk-det-cmp");
          if (!el) return;
          C.drawBarChart(el, {
            height: 190,
            labels: ["Duration (min)", "Calories (÷10)"],
            series: [
              { name: "This Workout", values: [Number(w.duration_mins || 0), Math.round(Number(w.calories || 0) / 10)], color: "#00c805" },
              { name: "Type Average", values: [Math.round(avgDur), Math.round(avgCal / 10)], color: "#3b82f6" },
            ],
            valueFormat: "integer",
            chartType: "bar",
          });
        });
      }
    };
    renderView();
  }

  function openShoeModal(existing = null) {
    const s = existing || { color_hex: "#ff5000", initial_miles: 0, max_miles: 400, status: "active" };
    const html = `<form id="shoe-form" class="form-grid">
      <div class="form-field"><label>Shoe Name / Model</label><input name="name" value="${V.esc(s.name || "")}" placeholder="e.g. Hoka Clifton 9" required /></div>
      <div class="form-field"><label>Brand</label><input name="brand" value="${V.esc(s.brand || "")}" placeholder="Hoka, Saucony, Nike..." /></div>
      <div class="form-field"><label>Initial Miles (before logging here)</label><input type="number" step="0.1" name="initial_miles" value="${s.initial_miles || 0}" /></div>
      <div class="form-field"><label>Max Target Miles</label><input type="number" step="1" name="max_miles" value="${s.max_miles || 400}" required /></div>
      <div class="form-field"><label>Color Tag</label><input type="color" name="color_hex" value="${V.esc(s.color_hex || "#ff5000")}" style="height:38px;padding:2px" /></div>
      <div class="form-field"><label>Status</label>
        <select name="status">
          <option value="active" ${s.status === "active" ? "selected" : ""}>Active</option>
          <option value="retired" ${s.status === "retired" ? "selected" : ""}>Retired</option>
        </select>
      </div>
      <div class="form-field full"><label>Notes</label><input name="notes" value="${V.esc(s.notes || "")}" placeholder="Daily trainer, speedwork, race day..." /></div>
      <div class="modal-actions full">
        <button type="button" class="btn btn-ghost" onclick="document.getElementById('modal-backdrop').classList.add('hidden')">Cancel</button>
        <button type="submit" class="btn btn-primary">${existing ? "Save Shoe" : "Add Shoe"}</button>
      </div>
    </form>`;
    openModal(existing ? "Edit Shoe" : "Add Running Shoe", html);
    document.getElementById("shoe-form").onsubmit = async (e) => {
      e.preventDefault();
      try {
        if (existing) {
          await api(`/api/running/shoes/${existing.id}`, { method: "PUT", body: JSON.stringify(formToObj(e.target)) });
          toast("Shoe updated!");
        } else {
          await api("/api/running/shoes", { method: "POST", body: JSON.stringify(formToObj(e.target)) });
          toast("Shoe added!");
        }
        closeModal();
        renderCurrentView();
      } catch (err) {
        toast(err.message, true);
      }
    };
  }

  function openDiscModal(existing = null) {
    const d = existing || { category: "midrange", status: "in_bag", speed: 5, glide: 4, turn: -1, fade: 1, weight_g: 175, color_hex: "#3b82f6", aces: 0 };
    const html = `<form id="disc-form" class="form-grid">
      <div class="form-field"><label>Disc Name / Mold</label><input name="name" value="${V.esc(d.name || "")}" placeholder="e.g. Buzzz, Destroyer, Zone" required /></div>
      <div class="form-field"><label>Brand</label><input name="brand" value="${V.esc(d.brand || "")}" placeholder="Innova, Discraft, MVP..." /></div>
      <div class="form-field"><label>Plastic</label><input name="plastic" value="${V.esc(d.plastic || "")}" placeholder="Star, ESP, Champion, Z..." /></div>
      <div class="form-field"><label>Category</label>
        <select name="category">
          ${["distance_driver", "fairway_driver", "midrange", "approach", "putter"].map((c) => `<option value="${c}" ${d.category === c ? "selected" : ""}>${c.replace(/_/g, " ")}</option>`).join("")}
        </select>
      </div>
      <div class="form-field"><label>Weight (grams)</label><input type="number" name="weight_g" value="${V.esc(d.weight_g ?? 175)}" /></div>
      <div class="form-field"><label>Status</label>
        <select name="status">
          ${["in_bag", "backup", "lost", "sold", "retired"].map((st) => `<option value="${st}" ${d.status === st ? "selected" : ""}>${st.replace(/_/g, " ")}</option>`).join("")}
        </select>
      </div>
      <div class="form-field full"><label>Flight Numbers (Speed | Glide | Turn | Fade)</label>
        <div style="display:grid;grid-template-columns:repeat(4,1fr);gap:8px">
          <input type="number" step="0.5" name="speed" value="${d.speed}" placeholder="Speed" />
          <input type="number" step="0.5" name="glide" value="${d.glide}" placeholder="Glide" />
          <input type="number" step="0.5" name="turn" value="${d.turn}" placeholder="Turn" />
          <input type="number" step="0.5" name="fade" value="${d.fade}" placeholder="Fade" />
        </div>
      </div>
      <div class="form-field full">
        <label>Stability Override <span class="muted" style="font-weight:400">(optional — use if beat-in or numbers don't match how it flies)</span></label>
        <select name="stability_override">
          <option value="" ${!d.stability_override ? "selected" : ""}>Auto (from Turn + Fade${d.auto_stability ? `: ${V.esc(d.auto_stability)}` : ""})</option>
          <option value="Overstable" ${d.stability_override === "Overstable" ? "selected" : ""}>Overstable</option>
          <option value="Stable / Neutral" ${d.stability_override === "Stable / Neutral" ? "selected" : ""}>Stable / Neutral</option>
          <option value="Understable" ${d.stability_override === "Understable" ? "selected" : ""}>Understable</option>
        </select>
      </div>
      <div class="form-field"><label>Disc Color</label><input type="color" name="color_hex" value="${V.esc(d.color_hex || "#3b82f6")}" style="height:38px;padding:3px" /></div>
      <div class="form-field"><label>Aces with Disc / Price ($)</label>
        <div style="display:flex;gap:8px">
          <input type="number" name="aces" value="${d.aces || 0}" placeholder="Aces" style="width:45%" />
          <input type="number" step="0.01" name="price" value="${V.esc(d.price ?? "")}" placeholder="$18.99" style="width:55%" />
        </div>
      </div>
      <div class="form-field full"><label>Notes</label><input name="notes" value="${V.esc(d.notes || "")}" placeholder="Beat-in flippy, ace hole, ink info..." /></div>
      <div class="modal-actions full">
        <button type="button" class="btn btn-ghost" onclick="document.getElementById('modal-backdrop').classList.add('hidden')">Cancel</button>
        <button type="submit" class="btn btn-primary">${existing ? "Save Disc" : "Add to Bag"}</button>
      </div>
    </form>`;
    openModal(existing ? `Edit ${d.name}` : "Add Disc to My Bag", html);
    document.getElementById("disc-form").onsubmit = async (e) => {
      e.preventDefault();
      try {
        if (existing) await api(`/api/disc-golf/discs/${existing.id}`, { method: "PUT", body: JSON.stringify(formToObj(e.target)) });
        else await api("/api/disc-golf/discs", { method: "POST", body: JSON.stringify(formToObj(e.target)) });
        closeModal();
        toast(existing ? "Disc updated!" : "Disc added to bag!");
        state.dgTab = "bag";
        renderCurrentView();
      } catch (err) {
        toast(err.message, true);
      }
    };
  }

  function openUdiscImportModal() {
    let preview = null;
    const render = () => {
      const html = `
        <div>
          <div class="dropzone" id="udisc-dropzone" style="padding:24px;text-align:center;border:2px dashed var(--border);border-radius:12px;cursor:pointer;margin-bottom:14px">
            <div style="font-size:26px;margin-bottom:6px">🥏</div>
            <div style="font-weight:700;margin-bottom:4px">Drop your UDisc CSV export here, or click to browse</div>
            <div class="muted" style="font-size:12px">In UDisc: <strong>Scorecards → ⋮ / Export → Export to CSV</strong>. Automatically groups multi-player rounds, exact hole pars &amp; birdies/aces/bogeys!</div>
            <input type="file" id="udisc-file-input" accept=".csv,text/csv" class="hidden" />
          </div>
          ${preview ? `
            <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px;margin-bottom:12px;padding:10px 12px;border-radius:10px;background:var(--surface-2);border:1px solid var(--border)">
              <div style="font-size:12.5px">
                <strong>${preview.round_count} round(s)</strong> parsed across <strong>${(preview.players || []).length} player(s)</strong>
                ${preview.duplicate_count ? ` • <span style="color:#f5b942"><strong>${preview.duplicate_count} duplicate(s)</strong> skipped unless enabled</span>` : ""}
              </div>
              <div style="display:flex;gap:12px;align-items:center;flex-wrap:wrap">
                <label style="font-size:12px;display:flex;align-items:center;gap:6px">
                  <span>Which player is you?</span>
                  <select id="udisc-me-select" style="padding:4px 8px">
                    ${(preview.players || []).map((p) => `<option value="${V.esc(p)}" ${p === preview.auto_me_player ? "selected" : ""}>${V.esc(p)}</option>`).join("")}
                  </select>
                </label>
                <label class="checkbox-row" style="font-size:12px">
                  <input type="checkbox" id="udisc-allow-dup" /> Import duplicates too
                </label>
              </div>
            </div>
            <div class="table-wrap" style="max-height:280px;overflow:auto;margin-bottom:14px">
              <table>
                <thead><tr><th>Date</th><th>Course</th><th>Layout</th><th class="right">Holes / Par</th><th>Players</th><th>Status</th></tr></thead>
                <tbody>
                  ${(preview.rounds || []).map((rd) => `<tr>
                    <td class="muted num">${V.esc(rd.date)}</td>
                    <td><strong>${V.esc(rd.course_name)}</strong></td>
                    <td class="muted">${V.esc(rd.layout)}</td>
                    <td class="right num">${rd.holes_count}h / P${rd.course_par}</td>
                    <td style="font-size:12px">${(rd.scores || []).map((sc) => `${V.esc(sc.player_name)} (${sc.total_score})`).join(", ")}</td>
                    <td>${rd.is_duplicate ? `<span class="badge badge-amber">Duplicate</span>` : `<span class="badge badge-green">New</span>`}</td>
                  </tr>`).join("")}
                </tbody>
              </table>
            </div>
            <div class="modal-actions">
              <button type="button" class="btn btn-ghost" onclick="document.getElementById('modal-backdrop').classList.add('hidden')">Cancel</button>
              <button type="button" class="btn btn-primary" id="btn-udisc-commit">Import ${(preview.rounds || []).length - (preview.duplicate_count || 0)} New Round(s)</button>
            </div>
          ` : `<div class="modal-actions"><button type="button" class="btn btn-ghost" onclick="document.getElementById('modal-backdrop').classList.add('hidden')">Close</button></div>`}
        </div>`;

      openModal("Import UDisc CSV Scorecards", html, true, { skipAutoMode: true });
      const dz = document.getElementById("udisc-dropzone");
      const inp = document.getElementById("udisc-file-input");
      const handleFile = async (file) => {
        if (!file) return;
        try {
          const text = await file.text();
          preview = await api("/api/disc-golf/import-udisc-preview", { method: "POST", body: JSON.stringify({ content: text }) });
          render();
        } catch (err) {
          toast(`UDisc import error: ${err.message}`, true);
        }
      };
      if (dz && inp) {
        dz.onclick = () => inp.click();
        inp.onchange = () => handleFile(inp.files[0]);
        dz.ondragover = (e) => { e.preventDefault(); dz.classList.add("dragover"); };
        dz.ondragleave = () => dz.classList.remove("dragover");
        dz.ondrop = (e) => { e.preventDefault(); dz.classList.remove("dragover"); handleFile(e.dataTransfer.files[0]); };
      }
      const allowDup = document.getElementById("udisc-allow-dup");
      const commitBtn = document.getElementById("btn-udisc-commit");
      if (allowDup && commitBtn) {
        allowDup.onchange = () => {
          const cnt = allowDup.checked ? (preview.rounds || []).length : ((preview.rounds || []).length - (preview.duplicate_count || 0));
          commitBtn.textContent = `Import ${cnt} Round(s)`;
        };
      }
      if (commitBtn) {
        commitBtn.onclick = async () => {
          commitBtn.disabled = true;
          commitBtn.textContent = "Importing...";
          try {
            const res = await api("/api/disc-golf/import-udisc-commit", {
              method: "POST",
              body: JSON.stringify({
                rounds: preview.rounds || [],
                allow_duplicates: Boolean(allowDup && allowDup.checked),
                me_player: document.getElementById("udisc-me-select")?.value || "",
              }),
            });
            closeModal();
            toast(`Imported ${res.imported_rounds} round(s)${res.skipped_duplicates ? ` (${res.skipped_duplicates} dup skipped)` : ""}!`);
            state.dgTab = "rounds";
            renderCurrentView();
          } catch (err) {
            toast(err.message, true);
            commitBtn.disabled = false;
          }
        };
      }
    };
    render();
  }

  function openPbOverrideModal(domain, item) {
    if (!item) return;
    const isRunTime = domain === "running" && item.target_mi;
    const placeholder = isRunTime
      ? (item.target_mi >= 13 ? "e.g. 1:34:20" : item.target_mi >= 1 ? "e.g. 19:42" : "e.g. 1:05")
      : (domain === "disc_golf" ? "e.g. -6 (48) or 48" : "e.g. 18.4 mi or 1,240 ft");
    const html = `<form id="pb-override-form" class="form-grid">
      <div class="form-field full">
        <label>${V.esc(item.label)} — Override Value</label>
        <input name="display_value" value="${V.esc(item.display_value || "")}" placeholder="${placeholder}" required />
        ${isRunTime ? `<span class="muted" style="font-size:11px;margin-top:3px">Tip: enter time like <code>m:ss</code> or <code>h:mm:ss</code> to auto-calculate pace per mile!</span>` : ""}
      </div>
      <div class="form-field">
        <label>Date (optional)</label>
        <input type="date" name="date" value="${V.esc(item.date || todayISO())}" />
      </div>
      <div class="form-field">
        <label>${domain === "disc_golf" ? "Course / Event" : "Race / Run Name"}</label>
        <input name="title" value="${V.esc(item.is_override ? (item.title || "") : "")}" placeholder="${domain === "disc_golf" ? "e.g. Creekside Main 18" : "e.g. Local 5K Race"}" />
      </div>
      <div class="form-field full">
        <label>Notes (optional)</label>
        <input name="notes" value="${V.esc(item.notes || "")}" placeholder="Course conditions, shoes, wind, verified race chip time..." />
      </div>
      ${item.auto_label ? `<div class="form-field full"><div class="muted" style="font-size:12px">Auto-detected from your logged data: <strong>${V.esc(item.auto_label)}</strong></div></div>` : ""}
      <div class="modal-actions full" style="justify-content:space-between">
        <div>${item.is_override && item.override_id ? `<button type="button" class="btn btn-danger btn-sm" id="btn-pb-modal-revert">Revert to Auto</button>` : ""}</div>
        <div style="display:flex;gap:8px">
          <button type="button" class="btn btn-ghost" onclick="document.getElementById('modal-backdrop').classList.add('hidden')">Cancel</button>
          <button type="submit" class="btn btn-primary">Save Override</button>
        </div>
      </div>
    </form>`;
    openModal(`Set Personal Best: ${item.label}`, html, false, { skipAutoMode: true });
    const revBtn = document.getElementById("btn-pb-modal-revert");
    if (revBtn) {
      revBtn.onclick = async () => {
        await api(`/api/personal-bests/${item.override_id}`, { method: "DELETE" });
        closeModal();
        toast("Reverted to auto-detected personal best!");
        renderCurrentView();
      };
    }
    document.getElementById("pb-override-form").onsubmit = async (e) => {
      e.preventDefault();
      try {
        const body = formToObj(e.target);
        await api("/api/personal-bests", {
          method: "POST",
          body: JSON.stringify({ ...body, domain, metric_key: item.key }),
        });
        closeModal();
        toast(`Saved manual PB for ${item.label}!`);
        renderCurrentView();
      } catch (err) {
        toast(err.message, true);
      }
    };
  }

  function openDiscRoundModal(existing = null) {
    const existingHasHoles = Boolean(existing && (existing.scores || []).some((sc) => (sc.hole_scores || "").trim().length > 0));
    let scoreMode = existingHasHoles ? "holes" : "quick";
    let holesCount = Math.max(1, Number((existing && existing.holes_count) || 18));

    const parseInts = (str, len, fill) => {
      const arr = String(str || "").split(",").map((x) => parseInt(x.trim(), 10)).filter((n) => !Number.isNaN(n) && n > 0);
      while (arr.length < len) arr.push(fill);
      return arr.slice(0, len);
    };

    let holePars = existing && existing.hole_pars
      ? parseInts(existing.hole_pars, holesCount, 3)
      : Array.from({ length: holesCount }, () => 3);
    let customPars = Boolean(existingHasHoles && holePars.some((p) => p !== 3));

    const playersState = existing && (existing.scores || []).length
      ? existing.scores.map((sc) => ({
          name: sc.player_name || "",
          is_me: Boolean(sc.is_me),
          total_score: Number(sc.total_score || holePars.reduce((a, b) => a + b, 0)),
          aces: Number(sc.aces || 0),
          birdies: Number(sc.birdies || 0),
          pars: Number(sc.pars || 0),
          bogeys: Number(sc.bogeys || 0),
          ob_strokes: Number(sc.ob_strokes || 0),
          hole_scores: sc.hole_scores ? parseInts(sc.hole_scores, holesCount, 3) : [...holePars],
        }))
      : [{
          name: "You",
          is_me: true,
          total_score: holesCount * 3,
          aces: 0,
          birdies: 0,
          pars: 0,
          bogeys: 0,
          ob_strokes: 0,
          hole_scores: Array.from({ length: holesCount }, () => 3),
        }];

    const holeColorCls = (val, par) => {
      const v = parseInt(val, 10);
      if (!v || Number.isNaN(v)) return "";
      if (v === 1) return "dg-sc-ace";
      const d = v - par;
      if (d <= -2) return "dg-sc-eagle";
      if (d === -1) return "dg-sc-birdie";
      if (d === 0) return "dg-sc-par";
      if (d === 1) return "dg-sc-bogey";
      return "dg-sc-dbl";
    };

    const formMeta = {
      course_name: (existing && existing.course_name) || "",
      layout: (existing && existing.layout) || "Main 18",
      date: (existing && existing.date) || todayISO(),
      holes_count: holesCount,
      course_par: (existing && existing.course_par) || holePars.reduce((a, b) => a + b, 0),
      weather: (existing && existing.weather) || "",
      wind: (existing && existing.wind) || "",
      notes: (existing && existing.notes) || "",
    };

    const captureCurrent = () => {
      const form = document.getElementById("dg-round-form");
      if (!form) return;
      const fd = formToObj(form);
      formMeta.course_name = fd.course_name || "";
      formMeta.layout = fd.layout || "Main 18";
      formMeta.date = fd.date || todayISO();
      formMeta.weather = fd.weather || "";
      formMeta.wind = fd.wind || "";
      formMeta.notes = fd.notes || "";
      formMeta.course_par = Number(fd.course_par || holesCount * 3);
      if (scoreMode === "quick") {
        const rows = Array.from(form.querySelectorAll(".dg-player-row"));
        if (rows.length) {
          playersState.length = 0;
          rows.forEach((r, idx) => {
            const prevHs = (r._holeScores && r._holeScores.length) ? r._holeScores : [...holePars];
            playersState.push({
              name: r.querySelector(".p-name").value,
              is_me: r.querySelector(".p-me").checked,
              total_score: Number(r.querySelector(".p-tot").value || formMeta.course_par),
              aces: Number(r.querySelector(".p-ace")?.value || 0),
              birdies: Number(r.querySelector(".p-bird").value || 0),
              pars: Number(r.querySelector(".p-par").value || 0),
              bogeys: Number(r.querySelector(".p-bog").value || 0),
              ob_strokes: Number(r.querySelector(".p-ob").value || 0),
              hole_scores: prevHs,
            });
          });
        }
      } else {
        if (customPars) {
          form.querySelectorAll(".dg-par-inp").forEach((inp) => {
            const i = Number(inp.dataset.holeIdx);
            holePars[i] = Math.max(1, parseInt(inp.value, 10) || 3);
          });
        } else {
          holePars = Array.from({ length: holesCount }, () => 3);
        }
        form.querySelectorAll(".dg-sc-player-row").forEach((row) => {
          const pIdx = Number(row.dataset.pIdx);
          const p = playersState[pIdx];
          if (!p) return;
          p.name = row.querySelector(".p-name").value;
          p.is_me = row.querySelector(".p-me").checked;
          p.ob_strokes = Number(row.querySelector(".p-ob")?.value || 0);
          row.querySelectorAll(".dg-hole-inp").forEach((hi) => {
            const hIdx = Number(hi.dataset.holeIdx);
            p.hole_scores[hIdx] = Math.max(1, parseInt(hi.value, 10) || holePars[hIdx] || 3);
          });
        });
      }
    };

    const resizeHoles = (nextCount) => {
      const n = Math.max(1, Math.min(36, parseInt(nextCount, 10) || 18));
      while (holePars.length < n) holePars.push(3);
      holePars = holePars.slice(0, n);
      playersState.forEach((p) => {
        while (p.hole_scores.length < n) p.hole_scores.push(holePars[p.hole_scores.length] || 3);
        p.hole_scores = p.hole_scores.slice(0, n);
      });
      holesCount = n;
      formMeta.holes_count = n;
      formMeta.course_par = holePars.reduce((a, b) => a + b, 0);
    };

    const renderRoundModal = () => {
      const effectivePars = customPars ? holePars : Array.from({ length: holesCount }, () => 3);
      const totalPar = effectivePars.reduce((a, b) => a + b, 0);
      const holeNums = Array.from({ length: holesCount }, (_, i) => i + 1);
      const scoringBody = scoreMode === "quick"
        ? `<div class="muted" style="font-size:11.5px;margin-bottom:6px">Columns: Player • Total • Me • Aces • Birdies • Pars • Bogeys • OB</div>
           <div id="dg-players-list" style="display:grid;gap:8px"></div>`
        : `<div style="display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:8px;margin-bottom:8px">
             <label class="checkbox-row" style="font-size:12px">
               <input type="checkbox" id="dg-custom-pars" ${customPars ? "checked" : ""} />
               Customize hole pars (Par 4/5/etc.)
             </label>
             <span class="muted" style="font-size:11.5px">${customPars ? "Edit any Par box below" : "All holes set to Par 3"}</span>
           </div>
           <div class="dg-sc-wrap">
             <table class="dg-sc-table">
               <thead>
                 <tr>
                   <th class="dg-sc-name">Hole</th>
                   ${holeNums.map((n) => `<th class="muted num">${n}</th>`).join("")}
                   <th>OB</th>
                   <th>Tot</th>
                   <th>+/-</th>
                   <th>Stats</th>
                   <th></th>
                 </tr>
                 <tr>
                   <th class="dg-sc-name muted">Par</th>
                   ${holeNums
                     .map((_, i) =>
                       customPars
                         ? `<th><input type="number" min="2" max="6" class="dg-sc-input dg-par-inp" data-hole-idx="${i}" value="${effectivePars[i]}" /></th>`
                         : `<th class="muted num" style="font-weight:600">3</th>`
                     )
                     .join("")}
                   <th class="muted">—</th>
                   <th class="num" id="dg-total-par">${totalPar}</th>
                   <th></th>
                   <th class="muted" style="font-size:10px">A/B/P/Bg</th>
                   <th></th>
                 </tr>
               </thead>
               <tbody id="dg-hole-tbody">
                 ${playersState.map((p, pIdx) => `
                   <tr class="dg-sc-player-row" data-p-idx="${pIdx}">
                     <td class="dg-sc-name">
                       <div style="display:flex;flex-direction:column;gap:3px">
                         <input class="p-name" placeholder="Player" value="${V.esc(p.name)}" style="padding:4px 6px;font-size:12px" required />
                         <label style="font-size:10.5px;display:flex;gap:4px;align-items:center"><input type="checkbox" class="p-me" ${p.is_me ? "checked" : ""} /> Me</label>
                       </div>
                     </td>
                     ${holeNums.map((_, hIdx) => {
                       const v = p.hole_scores[hIdx] ?? effectivePars[hIdx] ?? 3;
                       return `<td><input type="number" min="1" max="15" class="dg-sc-input dg-hole-inp ${holeColorCls(v, effectivePars[hIdx])}" data-p-idx="${pIdx}" data-hole-idx="${hIdx}" value="${v}" /></td>`;
                     }).join("")}
                     <td><input type="number" min="0" class="dg-sc-input p-ob" value="${p.ob_strokes || 0}" style="width:38px!important" /></td>
                     <td class="num"><strong class="p-live-tot">—</strong></td>
                     <td class="num"><strong class="p-live-par">—</strong></td>
                     <td class="num muted p-live-stats" style="font-size:11px">—</td>
                     <td>${playersState.length > 1 ? `<button type="button" class="link-btn danger" data-rm-dg-p="${pIdx}">×</button>` : ""}</td>
                   </tr>`).join("")}
               </tbody>
             </table>
           </div>
           <div style="display:flex;gap:10px;flex-wrap:wrap;margin-top:8px;font-size:11px" class="muted">
             <span class="dg-sc-cell dg-sc-ace" style="padding:0 6px">Ace</span>
             <span class="dg-sc-cell dg-sc-eagle" style="padding:0 6px">Eagle-</span>
             <span class="dg-sc-cell dg-sc-birdie" style="padding:0 6px">Birdie</span>
             <span class="dg-sc-cell dg-sc-par" style="padding:0 6px;border:1px solid var(--border)">Par</span>
             <span class="dg-sc-cell dg-sc-bogey" style="padding:0 6px">Bogey</span>
             <span class="dg-sc-cell dg-sc-dbl" style="padding:0 6px">Double+</span>
           </div>`;

      const html = `
        <div class="modal-mode-bar" style="margin-bottom:12px">
          <div class="subtabs">
            <button type="button" class="subtab-btn ${scoreMode === "quick" ? "active" : ""}" id="dg-score-mode-quick">Quick Totals</button>
            <button type="button" class="subtab-btn ${scoreMode === "holes" ? "active" : ""}" id="dg-score-mode-holes">By Hole (Scorecard)</button>
          </div>
          <span class="modal-mode-hint">${scoreMode === "holes" ? "Live totals, birdies, pars, bogeys & aces" : "Enter final totals per player"}</span>
        </div>
        <form id="dg-round-form" class="form-grid">
          ${(() => {
            const dgData = state.lastData.disc_golf || {};
            const cPresets = dgData.course_presets || [];
            const pPresets = dgData.saved_people || [];
            return `
              <div class="form-field full keep-basic">
                <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:4px">
                  <label>Quick Course &amp; Teammate Presets</label>
                  <div style="display:flex;gap:10px">
                    <button type="button" class="link-btn" id="btn-dg-modal-courses">📍 Manage Courses</button>
                    <button type="button" class="link-btn" id="btn-dg-modal-people">👥 Manage People</button>
                  </div>
                </div>
                ${cPresets.length ? `<div style="display:flex;gap:6px;flex-wrap:wrap;margin-bottom:6px">${cPresets.map((c, idx) => `<button type="button" class="btn btn-ghost btn-sm" data-dg-pick-course="${idx}">📍 ${V.esc(c.name)} (${c.holes_count}h / P${c.course_par})</button>`).join("")}</div>` : ""}
                ${pPresets.length ? `<div style="display:flex;gap:6px;flex-wrap:wrap">${pPresets.map((p) => {
                  const inR = playersState.some((pl) => String(pl.name || "").trim().toLowerCase() === String(p.name).toLowerCase());
                  return `<button type="button" class="btn ${inR ? "btn-primary" : "btn-ghost"} btn-sm" data-dg-pick-person="${V.esc(p.name)}" data-dg-pick-me="${p.is_me ? 1 : 0}">👤 ${V.esc(p.name)}${p.is_me ? " ★" : ""}</button>`;
                }).join("")}</div>` : `<span class="muted" style="font-size:11.5px">Save courses &amp; regular teammates once for 1-click rounds!</span>`}
              </div>`;
          })()}
          <div class="form-field"><label>Course Name</label><input name="course_name" value="${V.esc(formMeta.course_name)}" placeholder="e.g. Creekside Park" required /></div>
          <div class="form-field"><label>Layout</label><input name="layout" value="${V.esc(formMeta.layout)}" /></div>
          <div class="form-field"><label>Date</label><input type="date" name="date" value="${V.esc(formMeta.date)}" required /></div>
          <div class="form-field"><label>Holes / Course Par</label>
            <div style="display:flex;gap:8px">
              <input type="number" min="1" max="36" id="dg-holes-count" name="holes_count" value="${holesCount}" style="width:50%" />
              <input type="number" id="dg-course-par" name="course_par" value="${scoreMode === "holes" ? totalPar : formMeta.course_par}" ${scoreMode === "holes" ? "readonly" : ""} style="width:50%" />
            </div>
          </div>
          <div class="form-field"><label>Weather</label><input name="weather" value="${V.esc(formMeta.weather)}" placeholder="Sunny 68°F" /></div>
          <div class="form-field"><label>Wind</label><input name="wind" value="${V.esc(formMeta.wind)}" placeholder="Calm / 10 mph" /></div>
          <div class="form-field full keep-basic">
            <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px">
              <label>Players &amp; Scores</label>
              <button type="button" class="link-btn" id="btn-add-dg-player">+ Add Player</button>
            </div>
            ${scoringBody}
          </div>
          <div class="form-field full"><label>Notes</label><input name="notes" value="${V.esc(formMeta.notes)}" placeholder="Best shots, disc notes, course conditions..." /></div>
          <div class="modal-actions full">
            <button type="button" class="btn btn-ghost" onclick="document.getElementById('modal-backdrop').classList.add('hidden')">Cancel</button>
            <button type="submit" class="btn btn-primary">${existing ? "Save Changes" : "Save Round"}</button>
          </div>
        </form>`;

      openModal(existing ? "Edit Disc Golf Round" : "Log Multi-Player Disc Golf Round", html, true, { skipAutoMode: true });

      const form = document.getElementById("dg-round-form");
      const mCBtn = document.getElementById("btn-dg-modal-courses");
      if (mCBtn) mCBtn.onclick = () => openCourseManagerModal();
      const mPBtn = document.getElementById("btn-dg-modal-people");
      if (mPBtn) mPBtn.onclick = () => openPeopleManagerModal("disc_golf");
      form.querySelectorAll("[data-dg-pick-course]").forEach((b) => {
        b.onclick = () => {
          captureCurrent();
          const c = ((state.lastData.disc_golf && state.lastData.disc_golf.course_presets) || [])[Number(b.dataset.dgPickCourse)];
          if (!c) return;
          formMeta.course_name = c.name;
          formMeta.layout = c.layout || "Main 18";
          holesCount = Number(c.holes_count || 18);
          if (c.hole_pars) {
            const ps = c.hole_pars.split(",").map((x) => parseInt(x.trim(), 10)).filter((n) => n > 0);
            holePars = Array.from({ length: holesCount }, (_, i) => ps[i] || 3);
            customPars = holePars.some((x) => x !== 3);
          } else {
            holePars = Array.from({ length: holesCount }, () => 3);
          }
          formMeta.course_par = Number(c.course_par || holePars.reduce((a, x) => a + x, 0));
          playersState.forEach((p) => { p.hole_scores = [...holePars]; p.total_score = formMeta.course_par; });
          renderRoundModal();
        };
      });
      form.querySelectorAll("[data-dg-pick-person]").forEach((b) => {
        b.onclick = () => {
          captureCurrent();
          const nm = b.dataset.dgPickPerson;
          const idx = playersState.findIndex((p) => String(p.name || "").trim().toLowerCase() === nm.toLowerCase());
          if (idx >= 0) {
            if (playersState.length > 1) playersState.splice(idx, 1);
          } else {
            playersState.push({ name: nm, is_me: b.dataset.dgPickMe === "1", total_score: formMeta.course_par, aces: 0, birdies: 0, pars: 0, bogeys: 0, ob_strokes: 0, hole_scores: [...holePars] });
          }
          renderRoundModal();
        };
      });

      document.getElementById("dg-score-mode-quick").onclick = () => {
        if (scoreMode === "quick") return;
        captureCurrent();
        scoreMode = "quick";
        renderRoundModal();
      };
      document.getElementById("dg-score-mode-holes").onclick = () => {
        if (scoreMode === "holes") return;
        captureCurrent();
        scoreMode = "holes";
        renderRoundModal();
      };

      const holesInp = document.getElementById("dg-holes-count");
      if (holesInp) {
        holesInp.onchange = () => {
          captureCurrent();
          resizeHoles(holesInp.value);
          renderRoundModal();
        };
      }
      const customParCb = document.getElementById("dg-custom-pars");
      if (customParCb) {
        customParCb.onchange = () => {
          captureCurrent();
          customPars = customParCb.checked;
          if (!customPars) {
            holePars = Array.from({ length: holesCount }, () => 3);
            formMeta.course_par = holesCount * 3;
          }
          renderRoundModal();
        };
      }

      const updateLiveTotals = () => {
        if (scoreMode !== "holes") return;
        const activePars = customPars ? holePars : Array.from({ length: holesCount }, () => 3);
        const tPar = activePars.reduce((a, b) => a + b, 0);
        const parEl = document.getElementById("dg-total-par");
        if (parEl) parEl.textContent = String(tPar);
        const cParInp = document.getElementById("dg-course-par");
        if (cParInp) cParInp.value = String(tPar);
        form.querySelectorAll(".dg-sc-player-row").forEach((row) => {
          let tot = 0, aces = 0, bird = 0, parC = 0, bog = 0;
          row.querySelectorAll(".dg-hole-inp").forEach((hi) => {
            const hIdx = Number(hi.dataset.holeIdx);
            const hp = activePars[hIdx] || 3;
            const v = Math.max(1, parseInt(hi.value, 10) || hp);
            tot += v;
            if (v === 1) aces++;
            else if (v < hp) bird++;
            else if (v === hp) parC++;
            else bog++;
            hi.className = `dg-sc-input dg-hole-inp ${holeColorCls(v, hp)}`;
          });
          const diff = tot - tPar;
          row.querySelector(".p-live-tot").textContent = String(tot);
          const pEl = row.querySelector(".p-live-par");
          pEl.textContent = diff === 0 ? "E" : diff > 0 ? `+${diff}` : String(diff);
          pEl.className = `p-live-par ${diff <= 0 ? "pos" : "neg"}`;
          row.querySelector(".p-live-stats").textContent = `${aces}/${bird}/${parC}/${bog}`;
        });
      };

      if (scoreMode === "quick") {
        const listEl = document.getElementById("dg-players-list");
        const addQuickRow = (p) => {
          const row = document.createElement("div");
          row.className = "dg-player-row";
          row._holeScores = p.hole_scores;
          row.style.cssText = "display:grid;grid-template-columns:1.5fr 66px 52px 52px 54px 52px 52px 52px 26px;gap:6px;align-items:center";
          row.innerHTML = `
            <input class="p-name" placeholder="Player" value="${V.esc(p.name)}" required />
            <input type="number" class="p-tot" placeholder="Score" value="${p.total_score}" title="Total Score" required />
            <label style="font-size:11px;display:flex;gap:3px;align-items:center"><input type="checkbox" class="p-me" ${p.is_me ? "checked" : ""} /> Me</label>
            <input type="number" class="p-ace" placeholder="Ace" value="${p.aces || 0}" title="Aces" />
            <input type="number" class="p-bird" placeholder="Bird" value="${p.birdies || 0}" title="Birdies" />
            <input type="number" class="p-par" placeholder="Par" value="${p.pars || 0}" title="Pars" />
            <input type="number" class="p-bog" placeholder="Bog" value="${p.bogeys || 0}" title="Bogeys" />
            <input type="number" class="p-ob" placeholder="OB" value="${p.ob_strokes || 0}" title="OB strokes" />
            <button type="button" class="link-btn danger" onclick="this.parentElement.remove()">×</button>
          `;
          listEl.appendChild(row);
        };
        playersState.forEach(addQuickRow);
        document.getElementById("btn-add-dg-player").onclick = () =>
          addQuickRow({ name: "", is_me: false, total_score: formMeta.course_par, aces: 0, birdies: 0, pars: 0, bogeys: 0, ob_strokes: 0, hole_scores: [...holePars] });
      } else {
        form.querySelectorAll(".dg-par-inp").forEach((inp) => {
          inp.oninput = () => {
            const i = Number(inp.dataset.holeIdx);
            holePars[i] = Math.max(1, parseInt(inp.value, 10) || 3);
            updateLiveTotals();
          };
        });
        form.querySelectorAll(".dg-hole-inp").forEach((hi) => {
          hi.oninput = updateLiveTotals;
        });
        form.querySelectorAll("[data-rm-dg-p]").forEach((btn) => {
          btn.onclick = () => {
            captureCurrent();
            playersState.splice(Number(btn.dataset.rmDgP), 1);
            renderRoundModal();
          };
        });
        document.getElementById("btn-add-dg-player").onclick = () => {
          captureCurrent();
          playersState.push({
            name: "",
            is_me: false,
            total_score: holePars.reduce((a, b) => a + b, 0),
            aces: 0, birdies: 0, pars: 0, bogeys: 0, ob_strokes: 0,
            hole_scores: [...holePars],
          });
          renderRoundModal();
        };
        updateLiveTotals();
      }

      form.onsubmit = async (e) => {
        e.preventDefault();
        captureCurrent();
        const submitPars = customPars ? holePars : Array.from({ length: holesCount }, () => 3);
        const payload = {
          course_name: formMeta.course_name.trim(),
          layout: formMeta.layout.trim() || "Main 18",
          date: formMeta.date,
          holes_count: holesCount,
          course_par: scoreMode === "holes" ? submitPars.reduce((a, b) => a + b, 0) : formMeta.course_par,
          hole_pars: scoreMode === "holes" ? submitPars.join(",") : "",
          weather: formMeta.weather.trim(),
          wind: formMeta.wind.trim(),
          notes: formMeta.notes.trim(),
          scores: playersState
            .filter((p) => (p.name || "").trim())
            .map((p) => {
              if (scoreMode === "holes") {
                const hs = p.hole_scores.slice(0, holesCount);
                const tot = hs.reduce((a, b) => a + b, 0);
                return {
                  player_name: p.name.trim(),
                  is_me: p.is_me,
                  total_score: tot,
                  hole_scores: hs.join(","),
                  aces: hs.filter((x) => x === 1).length,
                  birdies: hs.filter((x, i) => x > 1 && x < (holePars[i] || 3)).length,
                  pars: hs.filter((x, i) => x === (holePars[i] || 3)).length,
                  bogeys: hs.filter((x, i) => x > (holePars[i] || 3)).length,
                  ob_strokes: p.ob_strokes || 0,
                };
              }
              return {
                player_name: p.name.trim(),
                is_me: p.is_me,
                total_score: p.total_score,
                hole_scores: "",
                aces: p.aces || 0,
                birdies: p.birdies || 0,
                pars: p.pars || 0,
                bogeys: p.bogeys || 0,
                ob_strokes: p.ob_strokes || 0,
              };
            }),
        };
        try {
          if (existing) {
            await api(`/api/disc-golf/rounds/${existing.id}`, { method: "PUT", body: JSON.stringify(payload) });
            toast("Round updated!");
          } else {
            await api("/api/disc-golf/rounds", { method: "POST", body: JSON.stringify(payload) });
            toast("Round saved!");
          }
          closeModal();
          state.dgTab = "rounds";
          renderCurrentView();
        } catch (err) {
          toast(err.message, true);
        }
      };
    };

    renderRoundModal();
  }

  function openWorkoutModal() {
    const html = `<form id="workout-form" class="form-grid">
      <div class="form-field full"><label>Workout Title</label><input name="title" placeholder="e.g. Upper Body Push, 5K Run, Disc Golf Hike" required /></div>
      <div class="form-field"><label>Type</label>
        <select name="workout_type">
          ${["strength", "run", "walk", "cardio", "hiit", "bike", "yoga", "disc_golf", "sports", "stretch", "other"].map((t) => `<option value="${t}">${t.replace(/_/g, " ")}</option>`).join("")}
        </select>
      </div>
      <div class="form-field"><label>Date</label><input type="date" name="date" value="${todayISO()}" required /></div>
      <div class="form-field"><label>Duration (minutes)</label><input type="number" name="duration_mins" value="45" required /></div>
      <div class="form-field"><label>Intensity</label>
        <select name="intensity"><option value="low">low</option><option value="moderate" selected>moderate</option><option value="high">high</option><option value="max">max</option></select>
      </div>
      <div class="form-field"><label>Est. Calories Burned (optional)</label><input type="number" name="calories" placeholder="300" /></div>
      <div class="form-field"><label>Distance (mi, optional)</label><input type="number" step="0.1" name="distance_mi" placeholder="3.1" /></div>
      <div class="form-field"><label>Mood After (1–5)</label><input type="number" min="1" max="5" name="mood_after" value="4" /></div>
      <div class="form-field"><label>Exercises / Sets / Reps</label><input name="exercises" placeholder="Bench 4×8, Rows 4×10..." /></div>
      <div class="form-field full"><label>Notes</label><input name="notes" /></div>
      <div class="modal-actions full">
        <button type="button" class="btn btn-ghost" onclick="document.getElementById('modal-backdrop').classList.add('hidden')">Cancel</button>
        <button type="submit" class="btn btn-primary">Save Workout</button>
      </div>
    </form>`;
    openModal("Log Workout", html);
    document.getElementById("workout-form").onsubmit = async (e) => {
      e.preventDefault();
      try {
        await api("/api/wellness/workouts", { method: "POST", body: JSON.stringify(formToObj(e.target)) });
        closeModal();
        toast("Workout logged!");
        renderCurrentView();
      } catch (err) {
        toast(err.message, true);
      }
    };
  }

  function openDailyWellnessModal() {
    const html = `<form id="well-daily-form" class="form-grid">
      <div class="form-field"><label>Date</label><input type="date" name="date" value="${todayISO()}" required /></div>
      <div class="form-field"><label>Weight (lbs)</label><input type="number" step="0.1" name="weight_lbs" placeholder="175.0" /></div>
      <div class="form-field"><label>Sleep (hours)</label><input type="number" step="0.1" name="sleep_hours" placeholder="7.5" /></div>
      <div class="form-field"><label>Water (oz)</label><input type="number" name="water_oz" placeholder="80" /></div>
      <div class="form-field"><label>Steps</label><input type="number" name="steps" placeholder="8500" /></div>
      <div class="form-field"><label>Energy (1–5)</label><input type="number" min="1" max="5" name="energy" placeholder="4" /></div>
      <div class="form-field"><label>Mood (1–5)</label><input type="number" min="1" max="5" name="mood" placeholder="4" /></div>
      <div class="form-field"><label>Soreness (1–5)</label><input type="number" min="1" max="5" name="soreness" placeholder="2" /></div>
      <div class="form-field full"><label>Notes</label><input name="notes" placeholder="Felt rested, sore legs, etc." /></div>
      <div class="modal-actions full">
        <button type="button" class="btn btn-ghost" onclick="document.getElementById('modal-backdrop').classList.add('hidden')">Cancel</button>
        <button type="submit" class="btn btn-primary">Save Check-In</button>
      </div>
    </form>`;
    openModal("Daily Wellness Check-In", html);
    document.getElementById("well-daily-form").onsubmit = async (e) => {
      e.preventDefault();
      try {
        await api("/api/wellness/daily", { method: "POST", body: JSON.stringify(formToObj(e.target)) });
        closeModal();
        toast("Daily check-in saved!");
        renderCurrentView();
      } catch (err) {
        toast(err.message, true);
      }
    };
  }

  function openUpkeepModal() {
    const html = `<form id="upkeep-form" class="form-grid">
      <div class="form-field full">
        <label>Task / Renewal Title</label>
        <input name="title" placeholder="e.g. Deep Clean Fridge, License Renewal, Replace Air Filter" required />
      </div>
      <div class="form-field">
        <label>Category</label>
        <select name="category">
          ${["cleaning", "renewal", "health", "home", "car", "tech", "finance", "pet", "other"].map((c) => `<option value="${c}">${c}</option>`).join("")}
        </select>
      </div>
      <div class="form-field">
        <label>Est. Cost ($ optional)</label>
        <input type="number" step="0.01" name="est_cost" value="0" />
      </div>
      <div class="form-field">
        <label>Repeat Every</label>
        <div style="display:flex;gap:8px">
          <input type="number" min="1" name="interval_value" value="3" style="width:85px" required />
          <select name="interval_unit" style="flex:1">
            <option value="days">days</option>
            <option value="weeks">weeks</option>
            <option value="months" selected>months</option>
            <option value="years">years</option>
          </select>
        </div>
      </div>
      <div class="form-field">
        <label>Last Done Date</label>
        <input type="date" name="last_done_date" value="${todayISO()}" />
      </div>
      <div class="form-field">
        <label>Next Due Date (auto-calc if blank)</label>
        <input type="date" name="next_due_date" />
      </div>
      <div class="form-field full">
        <label>Notes (optional)</label>
        <input name="notes" placeholder="Checklist, supplies needed, renewal URL/docs..." />
      </div>
      <div class="modal-actions full">
        <button type="button" class="btn btn-ghost" onclick="document.getElementById('modal-backdrop').classList.add('hidden')">Cancel</button>
        <button type="submit" class="btn btn-primary">Add Upkeep Item</button>
      </div>
    </form>`;
    openModal("Add Recurring Upkeep / Renewal", html);
    document.getElementById("upkeep-form").onsubmit = async (e) => {
      e.preventDefault();
      try {
        await api("/api/upkeep", { method: "POST", body: JSON.stringify(formToObj(e.target)) });
        closeModal();
        toast("Upkeep item added!");
        await renderCurrentView();
      } catch (err) {
        toast(err.message, true);
      }
    };
  }

  function openAppointmentModal() {
    const html = `<form id="appt-form" class="form-grid">
      <div class="form-field full">
        <label>Appointment Title</label>
        <input name="title" placeholder="e.g. Dentist Cleaning, DMV Renewal, Academic Advisor" required />
      </div>
      <div class="form-field">
        <label>Date</label>
        <input type="date" name="date" value="${todayISO()}" required />
      </div>
      <div class="form-field">
        <label>Time (optional)</label>
        <input type="time" name="time" />
      </div>
      <div class="form-field">
        <label>Category</label>
        <select name="category">
          ${["personal", "medical", "dental", "auto", "school", "work", "dmv", "financial", "other"].map((c) => `<option value="${c}">${c}</option>`).join("")}
        </select>
      </div>
      <div class="form-field">
        <label>Location (optional)</label>
        <input name="location" placeholder="Clinic, office, address..." />
      </div>
      <div class="form-field full">
        <label>Phone / Contact (optional)</label>
        <input name="contact_info" placeholder="555-0142 or email" />
      </div>
      <div class="form-field full">
        <label>Notes (optional)</label>
        <input name="notes" placeholder="Bring ID, insurance card, questions to ask..." />
      </div>
      <div class="modal-actions full">
        <button type="button" class="btn btn-ghost" onclick="document.getElementById('modal-backdrop').classList.add('hidden')">Cancel</button>
        <button type="submit" class="btn btn-primary">Save Appointment</button>
      </div>
    </form>`;
    openModal("Add Appointment", html);
    document.getElementById("appt-form").onsubmit = async (e) => {
      e.preventDefault();
      try {
        await api("/api/appointments", { method: "POST", body: JSON.stringify(formToObj(e.target)) });
        closeModal();
        toast("Appointment added!");
        state.scheduleTab = "appointments";
        await renderCurrentView();
      } catch (err) {
        toast(err.message, true);
      }
    };
  }

  function openGoalModal(existing = null) {
    const g = existing || { category: "item", target_amount: 500, current_amount: 0, icon: "🎯", color: "#00c805" };
    const icons = ["🎯", "🎮", "🚗", "🏔️", "🛡️", "💻", "📱", "💳", "✈️", "🏠", "🎓", "👟"];
    const html = `<form id="goal-modal-form" class="form-grid">
      <div class="form-field">
        <label>Goal Name</label>
        <input name="name" value="${V.esc(g.name || "")}" placeholder="e.g. New GPU, Vacation, Emergency Fund" required />
      </div>
      <div class="form-field">
        <label>Category</label>
        <select name="category">
          ${["item", "emergency", "travel", "vehicle", "debt_payoff", "investing", "fun", "other"].map((c) => `<option value="${c}" ${g.category === c ? "selected" : ""}>${c.replace(/_/g, " ")}</option>`).join("")}
        </select>
      </div>
      <div class="form-field">
        <label>Target Amount ($)</label>
        <input type="number" step="0.01" name="target_amount" value="${V.esc(g.target_amount)}" required />
      </div>
      <div class="form-field">
        <label>Saved So Far ($)</label>
        <input type="number" step="0.01" name="current_amount" value="${V.esc(g.current_amount)}" required />
      </div>
      <div class="form-field">
        <label>Target Date (optional — computes $/wk pace)</label>
        <input type="date" name="target_date" value="${V.esc(g.target_date || "")}" />
      </div>
      <div class="form-field">
        <label>Linked Account (optional)</label>
        <select name="linked_account_id">
          <option value="">— None —</option>
          ${state.accounts.map((a) => `<option value="${a.id}" ${String(g.linked_account_id) === String(a.id) ? "selected" : ""}>${V.esc(a.name)}</option>`).join("")}
        </select>
      </div>
      <div class="form-field">
        <label>Icon (emoji)</label>
        <div style="display:flex;gap:6px;align-items:center">
          <input name="icon" id="goal-icon-input" value="${V.esc(g.icon || "🎯")}" style="width:62px;text-align:center;font-size:18px" />
          <div style="display:flex;gap:3px;flex-wrap:wrap">
            ${icons.slice(0, 7).map((ic) => `<button type="button" class="btn btn-ghost btn-sm" style="padding:3px 6px" onclick="document.getElementById('goal-icon-input').value='${ic}'">${ic}</button>`).join("")}
          </div>
        </div>
      </div>
      <div class="form-field">
        <label>Accent Color</label>
        <input type="color" name="color" value="${V.esc(g.color || "#00c805")}" style="height:38px;padding:3px" />
      </div>
      <div class="form-field full">
        <label>Notes (optional)</label>
        <input name="notes" value="${V.esc(g.notes || "")}" placeholder="Why this goal matters or funding plan" />
      </div>
      <div class="modal-actions full">
        <button type="button" class="btn btn-ghost" onclick="document.getElementById('modal-backdrop').classList.add('hidden')">Cancel</button>
        <button type="submit" class="btn btn-primary">${existing ? "Save Goal" : "Create Goal"}</button>
      </div>
    </form>`;
    openModal(existing ? "Edit Goal" : "Create New Goal", html);
    document.getElementById("goal-modal-form").onsubmit = async (e) => {
      e.preventDefault();
      try {
        if (existing) await api(`/api/goals/${existing.id}`, { method: "PUT", body: JSON.stringify(formToObj(e.target)) });
        else await api("/api/goals", { method: "POST", body: JSON.stringify(formToObj(e.target)) });
        closeModal();
        toast(existing ? "Goal updated!" : "Goal created!");
        await renderCurrentView();
      } catch (err) {
        toast(err.message, true);
      }
    };
  }

  async function openPaystubModal() {
    if (!state.jobs.length) {
      const jr = await api("/api/jobs");
      state.jobs = jr.jobs || [];
    }
    const defaultJob = state.jobs.find((j) => String(j.id) === String(state.selectedJobId)) || state.jobs[0] || null;
    const emp = defaultJob ? defaultJob.name : state.meta.settings.employer_name || "McDonald's";
    const defRate = defaultJob ? defaultJob.hourly_rate : 16.5;
    const defHours = defaultJob ? defaultJob.default_hours : 60;
    const end = todayISO();
    const startD = new Date();
    startD.setDate(startD.getDate() - 13);
    const start = startD.toISOString().slice(0, 10);

    const html = `<form id="paystub-modal-form" class="form-grid">
      <div class="form-field">
        <label>Select Job</label>
        <select name="job_id" id="ps-job-select">
          <option value="">Custom / Manual</option>
          ${state.jobs.map((j) => `<option value="${j.id}" ${defaultJob && j.id === defaultJob.id ? "selected" : ""}>${V.esc(j.name)} (${j.pay_type === "salary" ? V.money(j.salary_annual) + "/yr" : V.money(j.hourly_rate) + "/hr"})</option>`).join("")}
        </select>
      </div>
      <div class="form-field">
        <label>Employer Name</label>
        <input name="employer" id="ps-employer" value="${V.esc(emp)}" required />
      </div>
      <div class="form-field">
        <label>Pay Date</label>
        <input type="date" name="pay_date" value="${end}" required />
      </div>
      <div class="form-field">
        <label>Deposit Account</label>
        <select name="deposit_account_id" id="ps-deposit-acc">
          ${state.accounts.filter((a) => ["checking", "savings", "deposit"].includes(a.type)).map((a) => `<option value="${a.id}" ${defaultJob && String(defaultJob.deposit_account_id) === String(a.id) ? "selected" : ""}>${V.esc(a.name)}</option>`).join("")}
        </select>
      </div>
      <div class="form-field">
        <label>Period Start</label>
        <input type="date" name="pay_period_start" value="${start}" required />
      </div>
      <div class="form-field">
        <label>Period End</label>
        <input type="date" name="pay_period_end" value="${end}" required />
      </div>
      <div class="form-field">
        <label>Regular Hours</label>
        <input type="number" step="0.1" name="regular_hours" id="ps-reg-h" value="${defHours}" />
      </div>
      <div class="form-field">
        <label>Hourly Rate ($)</label>
        <input type="number" step="0.01" name="regular_rate" id="ps-reg-r" value="${defRate}" />
      </div>
      <div class="form-field">
        <label>Overtime Hours</label>
        <input type="number" step="0.1" name="overtime_hours" id="ps-ot-h" value="0" />
      </div>
      <div class="form-field">
        <label>Bonus / Extra ($)</label>
        <input type="number" step="0.01" name="bonus_pay" id="ps-bonus" value="0" />
      </div>
      <div class="form-field">
        <label>Federal Tax Withheld ($)</label>
        <input type="number" step="0.01" name="federal_tax" id="ps-fed" value="0" />
      </div>
      <div class="form-field">
        <label>State Tax Withheld ($)</label>
        <input type="number" step="0.01" name="state_tax" id="ps-state" value="0" />
      </div>
      <div class="form-field">
        <label>Social Security Withheld ($)</label>
        <input type="number" step="0.01" name="social_security" id="ps-ss" value="0" />
      </div>
      <div class="form-field">
        <label>Medicare Withheld ($)</label>
        <input type="number" step="0.01" name="medicare" id="ps-med" value="0" />
      </div>
      <div class="form-field">
        <label>Other Deductions ($)</label>
        <input type="number" step="0.01" name="other_deductions" id="ps-other" value="0" />
      </div>
      <div class="form-field">
        <label>Gross Pay Override (optional)</label>
        <input type="number" step="0.01" name="gross_pay" id="ps-gross" placeholder="Auto-calc" />
      </div>
      <div class="form-field full">
        <div class="alert-banner" id="ps-live-preview">
          <span>Auto-calc preview: <strong>Gross $0.00</strong> • Net <strong>$0.00</strong></span>
        </div>
      </div>
      <div class="form-field full">
        <label class="checkbox-row"><input type="checkbox" name="also_log_transaction" checked /> Also add net deposit to Transactions ledger &amp; account balance</label>
      </div>
      <div class="modal-actions full">
        <button type="button" class="btn btn-ghost" onclick="document.getElementById('modal-backdrop').classList.add('hidden')">Cancel</button>
        <button type="submit" class="btn btn-primary">Save Paystub</button>
      </div>
    </form>`;
    openModal("Add Paystub", html);

    const updatePreview = () => {
      const selJob = state.jobs.find((j) => String(j.id) === document.getElementById("ps-job-select").value);
      const mult = selJob ? Number(selJob.overtime_multiplier || 1.5) : 1.5;
      const rh = Number(document.getElementById("ps-reg-h").value || 0);
      const rr = Number(document.getElementById("ps-reg-r").value || 0);
      const oh = Number(document.getElementById("ps-ot-h").value || 0);
      const bo = Number(document.getElementById("ps-bonus").value || 0);
      const gOverride = Number(document.getElementById("ps-gross").value || 0);
      const gross = gOverride > 0 ? gOverride : rh * rr + oh * rr * mult + bo;
      const ded = ["ps-fed", "ps-state", "ps-ss", "ps-med", "ps-other"].reduce((a, id) => a + Number(document.getElementById(id).value || 0), 0);
      const net = Math.max(0, gross - ded);
      document.getElementById("ps-live-preview").innerHTML = `<span>Preview: <strong>Gross ${V.money(gross)}</strong> − Taxes/Ded ${V.money(ded)} = <strong class="pos">Net ${V.money(net)}</strong></span>`;
    };

    document.getElementById("ps-job-select").onchange = (e) => {
      const j = state.jobs.find((x) => String(x.id) === e.target.value);
      if (j) {
        document.getElementById("ps-employer").value = j.name;
        document.getElementById("ps-reg-r").value = j.hourly_rate || 0;
        document.getElementById("ps-reg-h").value = j.default_hours || 60;
        if (j.deposit_account_id) document.getElementById("ps-deposit-acc").value = j.deposit_account_id;
      }
      updatePreview();
    };
    ["ps-reg-h", "ps-reg-r", "ps-ot-h", "ps-bonus", "ps-gross", "ps-fed", "ps-state", "ps-ss", "ps-med", "ps-other"].forEach((id) => {
      document.getElementById(id).oninput = updatePreview;
    });
    updatePreview();

    document.getElementById("paystub-modal-form").onsubmit = async (e) => {
      e.preventDefault();
      try {
        await api("/api/paystubs", { method: "POST", body: JSON.stringify(formToObj(e.target)) });
        closeModal();
        toast("Paystub saved & Taxes updated!");
        await renderCurrentView();
      } catch (err) {
        toast(err.message, true);
      }
    };
  }

  function openHoldingModal(existing = null) {
    const h = existing || { asset_type: "etf", shares: 1, avg_cost: 0, current_price: 0, annual_dividend: 0 };
    const invAccs = state.accounts.filter((a) => ["roth_ira", "traditional_ira", "brokerage", "401k", "crypto"].includes(a.type));
    const html = `<form id="holding-modal-form" class="form-grid">
      <div class="form-field">
        <label>Investment Account</label>
        <select name="account_id" required>
          ${invAccs.map((a) => `<option value="${a.id}" ${String(h.account_id) === String(a.id) ? "selected" : ""}>${V.esc(a.name)}</option>`).join("")}
        </select>
      </div>
      <div class="form-field">
        <label>Asset Type</label>
        <select name="asset_type">
          ${["stock", "etf", "index_fund", "bond", "crypto", "cash"].map((t) => `<option value="${t}" ${h.asset_type === t ? "selected" : ""}>${t}</option>`).join("")}
        </select>
      </div>
      <div class="form-field">
        <label>Ticker Symbol</label>
        <input name="symbol" value="${V.esc(h.symbol || "")}" placeholder="VOO, NVDA, BTC..." required />
      </div>
      <div class="form-field">
        <label>Name</label>
        <input name="name" value="${V.esc(h.name || "")}" placeholder="Vanguard S&P 500 ETF" />
      </div>
      <div class="form-field">
        <label>Shares / Quantity</label>
        <input type="number" step="0.000001" name="shares" value="${V.esc(h.shares)}" required />
      </div>
      <div class="form-field">
        <label>Avg Cost Basis ($/share)</label>
        <input type="number" step="0.01" name="avg_cost" value="${V.esc(h.avg_cost)}" required />
      </div>
      <div class="form-field">
        <label>Current Price ($/share)</label>
        <input type="number" step="0.01" name="current_price" value="${V.esc(h.current_price)}" required />
      </div>
      <div class="form-field">
        <label>Est. Annual Dividend ($)</label>
        <input type="number" step="0.01" name="annual_dividend" value="${V.esc(h.annual_dividend || 0)}" />
      </div>
      <div class="modal-actions full">
        <button type="button" class="btn btn-ghost" onclick="document.getElementById('modal-backdrop').classList.add('hidden')">Cancel</button>
        <button type="submit" class="btn btn-primary">${existing ? "Update Position" : "Add Position"}</button>
      </div>
    </form>`;
    openModal(existing ? "Edit Position" : "Add Stock / ETF / IRA Position", html);
    document.getElementById("holding-modal-form").onsubmit = async (e) => {
      e.preventDefault();
      try {
        if (existing) await api(`/api/holdings/${existing.id}`, { method: "PUT", body: JSON.stringify(formToObj(e.target)) });
        else await api("/api/holdings", { method: "POST", body: JSON.stringify(formToObj(e.target)) });
        closeModal();
        toast(existing ? "Position updated" : "Position added");
        await renderCurrentView();
      } catch (err) {
        toast(err.message, true);
      }
    };
  }

  function openIraModal() {
    const iraAccs = state.accounts.filter((a) => ["roth_ira", "traditional_ira"].includes(a.type));
    const html = `<form id="ira-modal-form" class="form-grid">
      <div class="form-field">
        <label>IRA Account</label>
        <select name="account_id">${iraAccs.map((a) => `<option value="${a.id}">${V.esc(a.name)}</option>`).join("")}</select>
      </div>
      <div class="form-field">
        <label>Type</label>
        <select name="contribution_type"><option value="roth">Roth IRA</option><option value="traditional">Traditional IRA (tax deductible)</option></select>
      </div>
      <div class="form-field">
        <label>Date</label>
        <input type="date" name="date" value="${todayISO()}" required />
      </div>
      <div class="form-field">
        <label>Amount ($)</label>
        <input type="number" step="0.01" name="amount" placeholder="250.00" required />
      </div>
      <div class="form-field full">
        <label>Notes</label>
        <input name="notes" placeholder="Monthly deposit" />
      </div>
      <div class="modal-actions full">
        <button type="button" class="btn btn-ghost" onclick="document.getElementById('modal-backdrop').classList.add('hidden')">Cancel</button>
        <button type="submit" class="btn btn-primary">Log Contribution</button>
      </div>
    </form>`;
    openModal("Log IRA Contribution", html);
    document.getElementById("ira-modal-form").onsubmit = async (e) => {
      e.preventDefault();
      try {
        await api("/api/ira-contributions", { method: "POST", body: JSON.stringify(formToObj(e.target)) });
        closeModal();
        toast("IRA contribution logged!");
        await renderCurrentView();
      } catch (err) {
        toast(err.message, true);
      }
    };
  }

  /* ---------- Transaction View & Importer Events ---------- */
  function bindTransactionViewEvents() {
    const search = document.getElementById("tx-search");
    let debounce;
    if (search) {
      search.oninput = () => {
        clearTimeout(debounce);
        debounce = setTimeout(() => {
          state.txFilters.search = search.value;
          renderCurrentView();
        }, 280);
      };
    }
    ["tx-account", "tx-category", "tx-type", "tx-status", "tx-from", "tx-to"].forEach((id) => {
      const el = document.getElementById(id);
      if (el) {
        el.onchange = () => {
          const map = { "tx-account": "account_id", "tx-category": "category", "tx-type": "type", "tx-status": "status", "tx-from": "date_from", "tx-to": "date_to" };
          state.txFilters[map[id]] = el.value;
          renderCurrentView();
        };
      }
    });
    const matchBtn = document.getElementById("btn-tx-match-transfers");
    if (matchBtn) {
      matchBtn.onclick = async () => {
        matchBtn.disabled = true;
        try {
          const res = await api("/api/transactions/match-transfers", { method: "POST", body: "{}" });
          const n = Number(res.matched_pairs || 0);
          toast(n ? `Matched ${n} transfer / credit card payment pair(s)!` : "No new unambiguous transfer pairs found.");
          renderCurrentView();
        } catch (err) { toast(err.message, true); }
        finally { matchBtn.disabled = false; }
      };
    }
    const clr = document.getElementById("tx-filter-clear");
    if (clr) {
      clr.onclick = () => {
        state.txFilters = { search: "", account_id: "", category: "", type: "", status: "", date_from: "", date_to: "" };
        renderCurrentView();
      };
    }

    // Importer drag/drop
    const dz = document.getElementById("import-dropzone");
    const fi = document.getElementById("import-file-input");
    if (dz && fi) {
      dz.onclick = () => fi.click();
      dz.ondragover = (e) => { e.preventDefault(); dz.classList.add("dragover"); };
      dz.ondragleave = () => dz.classList.remove("dragover");
      dz.ondrop = (e) => {
        e.preventDefault();
        dz.classList.remove("dragover");
        if (e.dataTransfer.files[0]) handleImportFile(e.dataTransfer.files[0]);
      };
      fi.onchange = () => { if (fi.files[0]) handleImportFile(fi.files[0]); };
    }

    const clrPrev = document.getElementById("import-clear-preview");
    if (clrPrev) {
      clrPrev.onclick = () => {
        state.importPreview = null;
        renderCurrentView();
      };
    }

    // Basic / Advanced toggle inside Finance Import Panel
    document.querySelectorAll("[data-imp-mode]").forEach((btn) => {
      btn.onclick = () => {
        state.importUiMode = btn.dataset.impMode;
        renderCurrentView();
      };
    });

    const pasteBtn = document.getElementById("import-paste-btn");
    if (pasteBtn) {
      pasteBtn.onclick = async () => {
        const txt = (document.getElementById("import-paste-text")?.value || "").trim();
        if (!txt) { toast("Paste some CSV rows first!", true); return; }
        await handleImportRaw(txt, "pasted.csv");
      };
    }

    const gatherImportOpts = () => {
      const hr = document.getElementById("imp-opt-header-row")?.value;
      return {
        clean_names: document.getElementById("import-clean-names") ? document.getElementById("import-clean-names").checked : (state.importOpts ? state.importOpts.clean_names !== false : true),
        title_case: document.getElementById("imp-opt-titlecase") ? document.getElementById("imp-opt-titlecase").checked : (state.importOpts ? state.importOpts.title_case !== false : true),
        header_row: hr ? Number(hr) : undefined,
        delimiter: document.getElementById("imp-opt-delim")?.value || (state.importOpts && state.importOpts.delimiter) || "auto",
        date_from: document.getElementById("imp-opt-date-from")?.value || "",
        date_to: document.getElementById("imp-opt-date-to")?.value || "",
        skip_patterns: document.getElementById("imp-opt-skip")?.value || "",
        custom_strip_regex: document.getElementById("imp-opt-regex")?.value || "",
        default_category: document.getElementById("imp-opt-defcat")?.value || "",
        account_id: document.getElementById("import-account-id")?.value || state.importAccountId || "",
      };
    };

    const accSel = document.getElementById("import-account-id");
    if (accSel && state.importPreview) {
      accSel.onchange = () => {
        state.importAccountId = accSel.value;
        rePreviewImport(state.importPreview.mapping, Boolean(state.importPreview.invert), gatherImportOpts());
      };
    }

    const cleanCb = document.getElementById("import-clean-names");
    if (cleanCb && state.importPreview) {
      cleanCb.onchange = () => rePreviewImport(state.importPreview.mapping, Boolean(state.importPreview.invert), gatherImportOpts());
    }

    const applyOptBtn = document.getElementById("imp-opt-apply-btn");
    if (applyOptBtn && state.importPreview) {
      applyOptBtn.onclick = () => rePreviewImport(state.importPreview.mapping, Boolean(state.importPreview.invert), gatherImportOpts());
    }

    const invertCb = document.getElementById("import-invert-sign");
    if (invertCb && state.importPreview) {
      invertCb.onchange = () => rePreviewImport(state.importPreview.mapping, invertCb.checked, gatherImportOpts());
    }

    document.querySelectorAll(".import-map-select").forEach((sel) => {
      sel.onchange = () => {
        const newMap = { ...state.importPreview.mapping };
        newMap[sel.dataset.mapField] = sel.value;
        rePreviewImport(newMap, Boolean(state.importPreview.invert), gatherImportOpts());
      };
    });

    // Per-row include toggle, toggle-all, inline merchant & category edits
    const updateCommitLabel = () => {
      const btn = document.getElementById("import-commit-btn");
      if (!btn || !state.importPreview) return;
      const cnt = (state.importPreview.rows || []).filter((r) => r.include !== false).length;
      btn.textContent = `Import ${cnt} Selected`;
    };
    const togAll = document.getElementById("imp-toggle-all");
    if (togAll && state.importPreview) {
      togAll.onchange = () => {
        const v = togAll.checked;
        (state.importPreview.rows || []).forEach((r) => { r.include = v; });
        document.querySelectorAll(".imp-row-cb").forEach((cb) => {
          cb.checked = v;
          cb.closest("tr")?.style && (cb.closest("tr").style.opacity = v ? "1" : "0.48");
        });
        updateCommitLabel();
      };
    }
    document.querySelectorAll(".imp-row-cb").forEach((cb) => {
      cb.onchange = () => {
        const idx = Number(cb.dataset.rowIdx);
        if (state.importPreview && state.importPreview.rows[idx]) {
          state.importPreview.rows[idx].include = cb.checked;
          if (cb.closest("tr")) cb.closest("tr").style.opacity = cb.checked ? "1" : "0.48";
          updateCommitLabel();
        }
      };
    });
    document.querySelectorAll(".imp-merch-inp").forEach((inp) => {
      inp.onchange = () => {
        const idx = Number(inp.dataset.rowIdx);
        if (state.importPreview && state.importPreview.rows[idx]) {
          state.importPreview.rows[idx].merchant = inp.value;
        }
      };
    });
    document.querySelectorAll(".imp-cat-sel").forEach((sel) => {
      sel.onchange = () => {
        const idx = Number(sel.dataset.rowIdx);
        if (state.importPreview && state.importPreview.rows[idx]) {
          state.importPreview.rows[idx].category = sel.value;
        }
      };
    });

    const commitBtn = document.getElementById("import-commit-btn");
    if (commitBtn && state.importPreview) {
      commitBtn.onclick = async () => {
        const accId = document.getElementById("import-account-id").value;
        const skipDups = document.getElementById("import-skip-dups").checked;
        const updateBal = Boolean(document.getElementById("import-update-balance")?.checked);
        try {
          const res = await api("/api/import/commit", {
            method: "POST",
            body: JSON.stringify({
              rows: state.importPreview.rows,
              account_id: accId || null,
              filename: state.importPreview.filename,
              format: state.importPreview.format,
              skip_duplicates: skipDups,
              update_balance: updateBal,
            }),
          });
          toast(`Imported ${res.imported} transactions (${res.skipped_duplicates} dup skipped${res.excluded ? `, ${res.excluded} excluded` : ""})`);
          state.importPreview = null;
          state.importAccountId = "";
          state.txTab = "ledger";
          await renderCurrentView();
        } catch (err) {
          toast(err.message, true);
        }
      };
    }
  }

  async function handleImportRaw(content, filename) {
    try {
      const opts = state.importOpts || { clean_names: true, title_case: true };
      const prev = await api("/api/import/preview", {
        method: "POST",
        body: JSON.stringify({ content, filename, invert_sign: false, options: opts }),
      });
      state.importAccountId = prev.suggested_account && prev.suggested_account.account_id ? String(prev.suggested_account.account_id) : "";
      state.importPreview = { ...prev, rawContent: content, invert: false };
      renderCurrentView();
    } catch (err) {
      toast(`Could not parse file: ${err.message}`, true);
    }
  }

  async function handleImportFile(file) {
    const content = await file.text();
    await handleImportRaw(content, file.name);
  }

  async function rePreviewImport(mapping, invert, opts = null) {
    if (!state.importPreview) return;
    const useOpts = opts || state.importOpts || { clean_names: true, title_case: true };
    state.importOpts = useOpts;
    try {
      const prev = await api("/api/import/preview", {
        method: "POST",
        body: JSON.stringify({
          content: state.importPreview.rawContent,
          filename: state.importPreview.filename,
          mapping,
          invert_sign: invert,
          account_id: useOpts.account_id || state.importAccountId || undefined,
          options: useOpts,
        }),
      });
      state.importPreview = { ...prev, rawContent: state.importPreview.rawContent, invert };
      renderCurrentView();
    } catch (err) {
      toast(err.message, true);
    }
  }

  function triggerServerRestart() {
    toast("Restarting LifeLedger server...");
    api("/api/system/restart", { method: "POST", body: "{}" }).catch(() => {});
    let attempts = 0;
    const poll = setInterval(async () => {
      attempts++;
      try {
        const r = await fetch("/api/meta", { cache: "no-store" });
        if (r.ok) {
          clearInterval(poll);
          toast("Server is back online — reloading!");
          setTimeout(() => window.location.reload(), 250);
        }
      } catch {}
      if (attempts > 30) {
        clearInterval(poll);
        toast("Server took too long to restart. Check data/pulse-finance.log or run ./run.sh.", true);
      }
    }, 500);
  }

  function openCategoryModal(existing = null) {
    const c = existing || { icon: "🏷", color_hex: "#3b82f6", cat_group: "spending", is_fixed: 0, weekly_budget: "", notes: "" };
    const html = `<form id="category-modal-form" class="form-grid">
      <div class="form-field full">
        <label>Category Name</label>
        <input name="name" value="${V.esc(c.name || "")}" placeholder="e.g. Coffee Runs, Pet Care, Gaming" required />
      </div>
      <div class="form-field">
        <label>Icon (emoji)</label>
        <input name="icon" value="${V.esc(c.icon || "🏷")}" maxlength="8" />
      </div>
      <div class="form-field">
        <label>Color</label>
        <input type="color" name="color_hex" value="${V.esc(c.color_hex || "#3b82f6")}" style="height:38px;padding:2px" />
      </div>
      <div class="form-field">
        <label>Group</label>
        <select name="cat_group">
          ${[
            ["spending", "Spending"],
            ["bills", "Bills & Fixed"],
            ["income", "Income"],
            ["transfers", "Transfers & Debt"],
            ["investing", "Investing"],
            ["life", "Life & Misc"],
          ].map(([k, lbl]) => `<option value="${k}" ${c.cat_group === k ? "selected" : ""}>${lbl}</option>`).join("")}
        </select>
      </div>
      <div class="form-field">
        <label>Weekly Budget ($, optional)</label>
        <input type="number" step="5" min="0" name="weekly_budget" value="${c.weekly_budget ?? ""}" placeholder="50" />
      </div>
      <div class="form-field full">
        <label class="checkbox-row"><input type="checkbox" name="is_fixed" ${c.is_fixed ? "checked" : ""} /> Fixed recurring expense (rent, bills, loan minimums)</label>
      </div>
      <div class="form-field full">
        <label>Notes (optional)</label>
        <input name="notes" value="${V.esc(c.notes || "")}" placeholder="What belongs in this category..." />
      </div>
      <div class="modal-actions full">
        <button type="button" class="btn btn-ghost" onclick="document.getElementById('modal-backdrop').classList.add('hidden')">Cancel</button>
        <button type="submit" class="btn btn-primary">${existing ? "Save Category" : "Create Category"}</button>
      </div>
    </form>`;
    openModal(existing ? `Edit Category: ${existing.name}` : "Add Custom Category", html, false, { skipAutoMode: true });
    document.getElementById("category-modal-form").onsubmit = async (e) => {
      e.preventDefault();
      try {
        const body = formToObj(e.target);
        if (existing) await api(`/api/categories/${existing.id}`, { method: "PUT", body: JSON.stringify(body) });
        else await api("/api/categories", { method: "POST", body: JSON.stringify(body) });
        closeModal();
        await loadMeta();
        toast(existing ? "Category updated!" : "Category created!");
        renderCurrentView();
      } catch (err) {
        toast(err.message, true);
      }
    };
  }

  function openDesktopInterfaceWizard() {
    const s = state.meta.settings || {};
    const curTM = resolveThemeAndMode(s.theme, s.theme_mode);
    const curHh = s.feature_joint_enabled === "false" ? "off" : (s.household_mode || "local");
    const themeList = (window.PulseViews && window.PulseViews.THEME_PRESETS) || [];
    const layoutOpts = [
      ["sidebar", "Classic Sidebar (Default)"],
      ["topbar", "Top Ribbon Bar"],
      ["dock", "Floating Bottom Dock"],
      ["focus", "Focus Minimal"],
      ["airy", "Airy Spacious"],
      ["editorial", "Editorial Single-Column"],
    ];
    openModal("🧭 Redo Interface Setup", `
      <div class="muted mb-12" style="font-size:12.5px;line-height:1.45">
        Quickly re-pick your layout, depth, theme &amp; household setup anytime. <strong>All of your accounts, transactions, bills, and history stay 100% untouched.</strong>
      </div>
      <form id="desk-iface-wiz-form" class="form-grid">
        <div class="form-field full"><label>1. Experience Depth</label>
          <select name="mode">
            <option value="simple" ${state.mode === "simple" ? "selected" : ""}>Simple — Big tiles, calm essentials</option>
            <option value="basic" ${state.mode === "basic" ? "selected" : ""}>Basic — Clean everyday view (Recommended)</option>
            <option value="advanced" ${state.mode === "advanced" ? "selected" : ""}>Advanced — All fields &amp; extra controls</option>
            <option value="analyst" ${state.mode === "analyst" ? "selected" : ""}>Analyst — Maximum charts &amp; metrics</option>
          </select>
        </div>
        <div class="form-field full"><label>2. Hub Modules Preset</label>
          <select name="hub_preset">
            <option value="keep">Keep my current modules ON/OFF</option>
            <option value="all">✦ Everything On</option>
            <option value="everyday">☀ Everyday Life</option>
            <option value="finance">💰 Finance Only</option>
            <option value="student">🎓 Student + Finance</option>
            <option value="private_local">🛡 Private Local Only (Sync Off)</option>
          </select>
        </div>
        <div class="form-field"><label>3. Theme</label>
          <select name="theme">
            ${themeList.map((t) => `<option value="${esc(t.id)}" ${curTM.theme === t.id ? "selected" : ""}>${esc(t.name)}${t.group === "windows" ? " (Windows)" : ""}</option>`).join("")}
          </select>
        </div>
        <div class="form-field"><label>Light / Dark Mode</label>
          <select name="theme_mode">
            <option value="dark" ${curTM.mode === "dark" ? "selected" : ""}>☾ Dark</option>
            <option value="light" ${curTM.mode === "light" ? "selected" : ""}>☀ Light</option>
          </select>
        </div>
        <div class="form-field"><label>4. Navigation Layout</label>
          <select name="layout_mode">
            ${layoutOpts.map(([k, lbl]) => `<option value="${k}" ${(s.layout_mode || "sidebar") === k ? "selected" : ""}>${esc(lbl)}</option>`).join("")}
          </select>
        </div>
        <div class="form-field"><label>5. Household Mode</label>
          <select name="household_mode">
            <option value="off" ${curHh === "off" ? "selected" : ""}>Solo (Household Off)</option>
            <option value="local" ${curHh === "local" ? "selected" : ""}>Local Members (Same Account)</option>
            <option value="online" ${curHh === "online" ? "selected" : ""}>Online Linked (Same Server)</option>
            <option value="both" ${curHh === "both" ? "selected" : ""}>Both Local + Online Linked</option>
          </select>
        </div>
        <div class="modal-actions full">
          <button type="button" class="btn btn-ghost" onclick="document.getElementById('modal-backdrop').classList.add('hidden')">Cancel</button>
          <button type="submit" class="btn btn-primary">Apply Interface Setup</button>
        </div>
      </form>
    `);
    document.getElementById("desk-iface-wiz-form").onsubmit = async (ev) => {
      ev.preventDefault();
      const f = formToObj(ev.target);
      const patch = {
        mode: f.mode || "basic",
        theme: f.theme || "dark",
        theme_mode: f.theme_mode === "light" ? "light" : "dark",
        layout_mode: f.layout_mode || "sidebar",
        household_mode: f.household_mode || "local",
        feature_joint_enabled: f.household_mode === "off" ? "false" : "true",
      };
      if (f.hub_preset === "private_local") patch.feature_sync_enabled = "false";
      if (f.hub_preset === "all") {
        patch.feature_sync_enabled = "true";
        patch.disabled_sections = "";
      }
      try {
        await api("/api/settings", { method: "PUT", body: JSON.stringify(patch) });
        state.mode = patch.mode;
        Object.assign(state.meta.settings, patch);
        if (state.lastData.settingsBundle && state.lastData.settingsBundle.settings) {
          Object.assign(state.lastData.settingsBundle.settings, patch);
        }
        closeModal();
        updateChrome();
        redrawCurrentCharts();
        if (f.hub_preset && f.hub_preset !== "keep" && f.hub_preset !== "all" && f.hub_preset !== "private_local") {
          const pBtn = document.querySelector(`[data-master-preset="${f.hub_preset}"]`);
          if (pBtn) pBtn.click();
        } else {
          rerenderSettingsCached();
        }
        toast(`Interface setup applied (${patch.mode} • ${getThemeDisplayName(patch.theme)} ${patch.theme_mode}) ✓`);
      } catch (err) { toast(err.message, true); }
    };
  }

  const DESKTOP_VIEW_TO_WIZARD = {
    email: "mail",
    accounts: "finance",
    transactions: "finance",
    subscriptions: "bills",
    goals: "goals",
    investments: "investments",
    k401: "investments",
    paystubs: "taxes",
    taxes: "taxes",
    tax_center: "taxes",
    credit: "credit",
    daily_checkin: "checkin",
    my_day: "checkin",
    routines: "routines",
    reminders: "routines",
    calendar: "calendar",
    planner: "calendar",
    notes: "notes",
    vehicles: "vehicles",
    my_data: "analytics",
    wellness: "medications",
    metrics: "workouts",
    spark: "gig",
    work_schedule: "gig",
    running: "running",
    disc_golf: "disc_golf",
    shopping: "shopping",
    safe_vault: "vault",
    passwords: "vault",
    school: "school",
    assignments: "school",
    household: "household",
  };
  const _fwAutoSeenThisSession = new Set();
  const DESKTOP_SETTINGS_TO_WIZARD = {
    mail: "mail",
    bank_sync: "bank_sync",
    gig_work: "gig",
    notifications: "checkin",
    lockdown: "lockdown",
    joint: "household",
    sync: "sync",
    themes: "appearance",
  };

  function getActiveDesktopWizardId() {
    if (state.view === "settings") return DESKTOP_SETTINGS_TO_WIZARD[state.settingsTab] || null;
    return DESKTOP_VIEW_TO_WIZARD[state.view] || null;
  }

  function applySectionVisualPrefs(contentEl) {
    const FW = window.LifeLedgerFeatureWizards;
    if (!FW || !contentEl) return;
    const s = (state.meta && state.meta.settings) || {};
    const wid = getActiveDesktopWizardId();
    if (!wid || state.view === "settings") {
      contentEl.removeAttribute("data-section-layout");
      contentEl.removeAttribute("data-section-density");
      contentEl.removeAttribute("data-section-accent");
      contentEl.style.removeProperty("--section-accent");
      contentEl.style.removeProperty("--section-accent-soft");
    } else {
      const sk = FW.secKeys(wid);
      const lay = s[sk.layout] || "";
      const den = s[sk.density] || "";
      const acc = s[sk.accent] || "";
      if (lay) contentEl.setAttribute("data-section-layout", lay);
      else contentEl.removeAttribute("data-section-layout");
      if (den) contentEl.setAttribute("data-section-density", den);
      else contentEl.removeAttribute("data-section-density");
      if (/^#[0-9a-f]{6}$/i.test(acc)) {
        contentEl.setAttribute("data-section-accent", "1");
        contentEl.style.setProperty("--section-accent", acc);
        contentEl.style.setProperty("--section-accent-soft", FW.hexToRgba(acc, 0.16));
      } else {
        contentEl.removeAttribute("data-section-accent");
        contentEl.style.removeProperty("--section-accent");
        contentEl.style.removeProperty("--section-accent-soft");
      }
    }
    // Tint sidebar nav items whose mapped section has a custom accent color
    document.querySelectorAll(".sidebar .nav-item[data-view]").forEach((btn) => {
      const vw = DESKTOP_VIEW_TO_WIZARD[btn.dataset.view];
      if (!vw) return;
      const acc = s[FW.secKeys(vw).accent] || "";
      if (/^#[0-9a-f]{6}$/i.test(acc)) btn.style.setProperty("--nav-accent", acc);
    });
  }

  function injectDesktopWizardBanner(contentEl) {
    applySectionVisualPrefs(contentEl);
    const FW = window.LifeLedgerFeatureWizards;
    if (!FW || !contentEl) return;
    if (contentEl.querySelector("[data-fw-banner-host]")) return;
    const wid = getActiveDesktopWizardId();
    if (!wid) return;
    const s = (state.meta && state.meta.settings) || {};
    if (FW.isDone(wid, (k) => s[k])) return;
    const wrap = document.createElement("div");
    wrap.setAttribute("data-fw-banner-host", wid);
    wrap.innerHTML = FW.renderBannerHtml(wid, { isMobile: false });
    if (state.view === "settings") {
      const target = contentEl.querySelector(".settings-main") || contentEl;
      target.prepend(wrap);
    } else {
      contentEl.prepend(wrap);
    }
    // One-time non-blocking auto-prompt on first visit to each individual feature since update (default ON; toggleable in Advanced!)
    const autoOn = s.wizard_auto_prompt_enabled !== "false";
    const isIndividualView = state.view !== "settings" && state.view !== "overview" && state.view !== "complete_overview" && state.view !== "help" && state.view !== "changelog";
    if (autoOn && isIndividualView && !_fwAutoSeenThisSession.has(wid)) {
      const modalOpen = Boolean(document.querySelector(".modal-backdrop:not(.hidden), #modal:not(.hidden)"));
      if (!modalOpen) {
        _fwAutoSeenThisSession.add(wid);
        setTimeout(() => {
          if (getActiveDesktopWizardId() === wid && !FW.isDone(wid, (k) => (state.meta.settings || {})[k])) {
            openFeatureWizardModal(wid, { fromAutoPrompt: true });
          }
        }, 120);
      }
    }
  }

  async function skipFeatureWizard(featureId) {
    const FW = window.LifeLedgerFeatureWizards;
    const w = FW && FW.getWizard(featureId);
    if (!w) return;
    const patch = { [FW.secKeys(featureId).done]: "1" };
    try {
      await api("/api/settings", { method: "PUT", body: JSON.stringify(patch) });
      state.meta.settings = { ...(state.meta.settings || {}), ...patch };
      document.querySelectorAll(`[data-fw-banner-host="${featureId}"]`).forEach((n) => n.remove());
      toast(`${w.title} skipped — defaults kept. Re-run anytime in Settings → Region & Setup Studio.`);
    } catch (err) { toast(err.message, true); }
  }

  function wireInteractivePickers(rootEl, draft, onChange) {
    rootEl.querySelectorAll("[data-fw-pick]").forEach((btn) => {
      btn.onclick = () => {
        const key = btn.dataset.fwPick;
        const val = btn.dataset.fwVal;
        draft[key] = val;
        const hid = rootEl.querySelector(`input[name="${key}"]`);
        if (hid) hid.value = val;
        rootEl.querySelectorAll(`[data-fw-pick="${key}"]`).forEach((b) => b.classList.toggle("active", b === btn));
        if (onChange) onChange(key, val);
      };
    });
    rootEl.querySelectorAll("[data-fw-color-for]").forEach((inp) => {
      inp.oninput = () => {
        const key = inp.dataset.fwColorFor;
        draft[key] = inp.value;
        const hid = rootEl.querySelector(`input[name="${key}"]`);
        if (hid) hid.value = inp.value;
        rootEl.querySelectorAll(`[data-fw-pick="${key}"]`).forEach((b) => b.classList.remove("active"));
        if (inp.parentElement) inp.parentElement.classList.add("active");
        if (onChange) onChange(key, inp.value);
      };
    });
  }

  function openFeatureWizardModal(featureId, { fromAutoPrompt = false } = {}) {
    const FW = window.LifeLedgerFeatureWizards;
    const w = FW && FW.getWizard(featureId);
    if (!w) return;
    const s = (state.meta && state.meta.settings) || {};
    const draft = FW.getDefaultDraft(featureId, (k, def) => (s[k] != null && s[k] !== "" ? s[k] : def), { isMobile: false });
    let stepIdx = 0;

    const renderStep = () => {
      const steps = w.steps;
      const st = steps[stepIdx];
      const pct = Math.round(((stepIdx + 1) / steps.length) * 100);
      const isLast = stepIdx === steps.length - 1;
      const html = `
        <div id="fw-step-root">
          ${fromAutoPrompt && stepIdx === 0 ? `<div class="vault-security-banner secure" style="margin:0 0 10px;font-size:12px"><span>✨</span><div><strong>First time opening ${V.esc(w.title)} since update!</strong> Take ${steps.length} quick steps to pick layout, colors, reminders &amp; options. <strong>Never overwrites existing data.</strong> (Turn off auto-prompts anytime in Settings → Advanced.)</div></div>` : ""}
          <div class="fw-progress-track"><div class="fw-progress-fill" style="width:${pct}%"></div></div>
          <div class="fw-stepper">
            ${steps.map((x, i) => `<button type="button" class="fw-step-dot ${i === stepIdx ? "active" : i < stepIdx ? "done" : ""}" data-fw-goto="${i}">${i + 1}. ${V.esc(x.title)}</button>`).join("")}
          </div>
          <div style="margin-bottom:10px">
            <div style="font-weight:800;font-size:14.5px">${V.esc(w.icon)} ${V.esc(st.title)}</div>
            <div class="muted" style="font-size:12px">${V.esc(st.desc)}</div>
          </div>
          ${st.kind === "style" ? `<div id="fw-live-prev-host">${FW.renderPreviewHtml(featureId, draft)}</div>` : ""}
          <form id="fw-step-form" class="form-grid" style="gap:10px">
            ${(st.fields || []).map((f) => FW.renderFieldHtml(f, { isMobile: false, getVal: (k, def) => (draft[k] !== undefined ? draft[k] : def) })).join("")}
          </form>
          <div class="modal-actions" style="justify-content:space-between;margin-top:14px">
            <button type="button" class="btn btn-ghost btn-sm" id="fw-btn-skip">Don't Ask Again</button>
            <div style="display:flex;gap:8px">
              ${stepIdx > 0 ? `<button type="button" class="btn btn-ghost" id="fw-btn-prev">‹ Back</button>` : `<button type="button" class="btn btn-ghost" id="fw-btn-cancel">${fromAutoPrompt ? "Remind Later" : "Cancel"}</button>`}
              <button type="button" class="btn btn-primary" id="fw-btn-next">${isLast ? "✓ Save & Apply Live" : "Next ›"}</button>
            </div>
          </div>
        </div>
      `;
      openModal(`${w.icon} Guided Setup — ${w.title}`, html, false, { skipAutoMode: true });
      const rootEl = document.getElementById("fw-step-root");
      const formEl = document.getElementById("fw-step-form");
      wireInteractivePickers(rootEl, draft, () => {
        const ph = document.getElementById("fw-live-prev-host");
        if (ph) ph.innerHTML = FW.renderPreviewHtml(featureId, draft);
      });
      rootEl.querySelectorAll("[data-fw-goto]").forEach((b) => {
        b.onclick = () => { FW.captureStepInputs(st, formEl, draft, { isMobile: false }); stepIdx = Number(b.dataset.fwGoto); renderStep(); };
      });
      const cBtn = document.getElementById("fw-btn-cancel");
      if (cBtn) cBtn.onclick = closeModal;
      const pBtn = document.getElementById("fw-btn-prev");
      if (pBtn) pBtn.onclick = () => { FW.captureStepInputs(st, formEl, draft, { isMobile: false }); stepIdx = Math.max(0, stepIdx - 1); renderStep(); };
      document.getElementById("fw-btn-skip").onclick = async () => { closeModal(); await skipFeatureWizard(featureId); };
      document.getElementById("fw-btn-next").onclick = async () => {
        FW.captureStepInputs(st, formEl, draft, { isMobile: false });
        if (!isLast) { stepIdx++; renderStep(); return; }
        const patch = { ...draft, [FW.secKeys(featureId).done]: "1" };
        try {
          await api("/api/settings", { method: "PUT", body: JSON.stringify(patch) });
          state.meta.settings = { ...(state.meta.settings || {}), ...patch };
          if (state.lastData.settingsBundle) state.lastData.settingsBundle.settings = { ...(state.lastData.settingsBundle.settings || {}), ...patch };
          closeModal();
          toast(`${w.title} configured & applied live! ✓`);
          renderCurrentView();
        } catch (err) { toast(err.message, true); }
      };
    };
    renderStep();
  }

  function openFullSetupStudioModal() {
    const FW = window.LifeLedgerFeatureWizards;
    if (!FW) return;
    const s = (state.meta && state.meta.settings) || {};
    const ws = FW.listWizards("desktop");
    const stepTitles = ["Goals", "Region & Units", "Global Look", "Reminders", "Per-Section", "Review"];
    let stepIdx = 0;
    const enabled = new Set(ws.map((w) => w.id));
    const draft = {
      region_preset: s.region_preset || "us",
      currency_symbol: s.currency_symbol || "$",
      currency_pos: s.currency_pos || "before",
      number_format: s.number_format || "1,234.56",
      date_format: s.date_format || "YYYY-MM-DD",
      time_format: s.time_format || "12h",
      week_start: s.week_start || "sunday",
      distance_unit: s.distance_unit || "mi",
      weight_unit: s.weight_unit || "lb",
      temp_unit: s.temp_unit || "F",
      user_timezone: s.user_timezone || (Intl.DateTimeFormat().resolvedOptions().timeZone || ""),
      default_depth: state.mode || "basic",
      theme_mode: s.theme_mode || "dark",
      focus_level: s.focus_level || "3",
      checkin_schedule: s.checkin_schedule || "evening",
      notif_enabled: s.notif_enabled !== "false" ? "true" : "false",
    };
    ws.forEach((w) => {
      const sk = FW.secKeys(w.id);
      draft[sk.layout] = s[sk.layout] || w.defaultLayout || "airy_cards";
      draft[sk.accent] = s[sk.accent] !== undefined ? s[sk.accent] : (w.defaultAccent || "");
      draft[sk.remind] = s[sk.remind] !== undefined ? s[sk.remind] : "false";
    });

    const captureCurrent = (rootEl) => {
      if (!rootEl) return;
      rootEl.querySelectorAll("[name]").forEach((inp) => {
        if (inp.type === "checkbox") draft[inp.name] = inp.checked ? "true" : "false";
        else draft[inp.name] = String(inp.value || "");
      });
    };

    const renderTour = () => {
      const pct = Math.round(((stepIdx + 1) / stepTitles.length) * 100);
      const isLast = stepIdx === stepTitles.length - 1;
      let body = "";
      if (stepIdx === 0) {
        body = `
          <div class="muted" style="font-size:12.5px;margin-bottom:8px">Pick a starter goal preset or toggle individual life sections below. Nothing deletes existing data.</div>
          <div class="fw-goal-grid">
            ${FW.GOAL_PRESETS.map((gp) => `<button type="button" class="fw-goal-chip" data-tour-goal="${V.esc(gp.id)}">${V.esc(gp.icon)} ${V.esc(gp.label)}</button>`).join("")}
          </div>
          <div class="fw-hub-grid" style="max-height:240px;overflow-y:auto">
            ${ws.map((w) => `<label class="checkbox-row" style="padding:7px 9px;background:var(--surface-2);border-radius:8px;font-size:12px"><input type="checkbox" data-tour-sec="${V.esc(w.id)}" ${enabled.has(w.id) ? "checked" : ""} /> <span>${V.esc(w.icon)} <strong>${V.esc(w.title)}</strong></span></label>`).join("")}
          </div>`;
      } else if (stepIdx === 1) {
        body = `<form class="form-grid" id="tour-reg-form">${FW.REGIONAL_FIELDS.map((f) => FW.renderFieldHtml(f, { isMobile: false, getVal: (k, def) => (draft[k] !== undefined ? draft[k] : def) })).join("")}</form>`;
      } else if (stepIdx === 2) {
        body = `
          <div class="form-grid">
            <div class="form-field full"><label>Global Data Depth</label><select name="default_depth">${[["simple", "Simple (easy & kid-friendly)"], ["basic", "Basic (recommended)"], ["advanced", "Advanced (all tools)"], ["analyst", "Analyst (max charts & data)"]].map(([v, l]) => `<option value="${v}" ${draft.default_depth === v ? "selected" : ""}>${l}</option>`).join("")}</select></div>
            <div class="form-field full"><label>Light / Dark Polarity</label><select name="theme_mode"><option value="dark" ${draft.theme_mode === "dark" ? "selected" : ""}>Dark</option><option value="light" ${draft.theme_mode === "light" ? "selected" : ""}>Light</option></select></div>
            <div class="form-field full"><label>Global Focus Level (interactivity &amp; reminders)</label><select name="focus_level">${[["1", "1 — Silent"], ["2", "2 — Calm"], ["3", "3 — Balanced"], ["4", "4 — Active"], ["5", "5 — High Focus"]].map(([v, l]) => `<option value="${v}" ${String(draft.focus_level) === v ? "selected" : ""}>${l}</option>`).join("")}</select></div>
          </div>`;
      } else if (stepIdx === 3) {
        body = `
          <div class="form-grid">
            <div class="form-field full"><label class="checkbox-row"><input type="checkbox" name="notif_enabled" ${draft.notif_enabled === "true" ? "checked" : ""} /> <span><strong>Enable notifications &amp; reminders globally</strong></span></label></div>
            <div class="form-field full"><label>Default Daily Check-In schedule</label><select name="checkin_schedule">${[["morning", "Morning (asks last night's sleep)"], ["lunch", "Midday / Lunch"], ["evening", "Evening (end-of-day recap)"], ["split", "Morning + Evening split"]].map(([v, l]) => `<option value="${v}" ${draft.checkin_schedule === v ? "selected" : ""}>${l}</option>`).join("")}</select></div>
          </div>`;
      } else if (stepIdx === 4) {
        const activeWs = ws.filter((w) => enabled.has(w.id));
        body = `<div class="muted" style="font-size:12px;margin-bottom:8px">Customize each enabled section's layout, accent color &amp; reminder right here (or open its full 5-step wizard later):</div>
          <div style="display:flex;flex-direction:column;gap:8px;max-height:330px;overflow-y:auto">
            ${activeWs.map((w) => {
              const sk = FW.secKeys(w.id);
              return `<div class="fw-hub-card" style="padding:9px 11px">
                <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap">
                  <strong>${V.esc(w.icon)} ${V.esc(w.title)}</strong>
                  <div style="display:flex;gap:6px;align-items:center;flex-wrap:wrap">
                    <select name="${V.esc(sk.layout)}" style="font-size:11.5px;padding:3px 6px">${FW.SECTION_LAYOUTS.map((l) => `<option value="${l.id}" ${draft[sk.layout] === l.id ? "selected" : ""}>${V.esc(l.label)}</option>`).join("")}</select>
                    <input type="color" name="${V.esc(sk.accent)}" value="${V.esc(/^#[0-9a-f]{6}$/i.test(draft[sk.accent] || "") ? draft[sk.accent] : (w.defaultAccent || "#3b82f6"))}" title="Section accent color" style="width:28px;height:26px;padding:0;border:none;cursor:pointer" />
                    <label class="checkbox-row" style="font-size:11px"><input type="checkbox" name="${V.esc(sk.remind)}" ${draft[sk.remind] === "true" || draft[sk.remind] === "1" ? "checked" : ""} /> Alerts</label>
                  </div>
                </div>
              </div>`;
            }).join("")}
          </div>`;
      } else {
        body = `
          <div class="card" style="background:var(--surface-2);padding:12px;margin:0;font-size:12.5px">
            <div class="list-row"><span class="secondary">Sections Enabled</span><strong>${enabled.size} / ${ws.length}</strong></div>
            <div class="list-row"><span class="secondary">Region / Units</span><strong>${V.esc(draft.currency_symbol)} • ${V.esc(draft.date_format)} • ${V.esc(draft.time_format)} • ${V.esc(draft.distance_unit)}/${V.esc(draft.weight_unit)}/°${V.esc(draft.temp_unit)}</strong></div>
            <div class="list-row"><span class="secondary">Global Look &amp; Focus</span><strong>${V.esc(draft.default_depth)} • ${V.esc(draft.theme_mode)} • Focus ${V.esc(draft.focus_level)}/5</strong></div>
            <div class="list-row"><span class="secondary">Check-In &amp; Alerts</span><strong>${V.esc(draft.checkin_schedule)} • Alerts ${draft.notif_enabled === "true" ? "ON" : "OFF"}</strong></div>
          </div>
          <div class="muted" style="font-size:11.5px;margin-top:8px">Applying saves your choices immediately without touching or deleting any existing records. You can tweak any single feature anytime with its own 5-step wizard!</div>`;
      }

      const html = `
        <div id="fw-tour-root">
          <div class="fw-progress-track"><div class="fw-progress-fill" style="width:${pct}%"></div></div>
          <div class="fw-stepper">${stepTitles.map((lbl, i) => `<button type="button" class="fw-step-dot ${i === stepIdx ? "active" : i < stepIdx ? "done" : ""}" data-tour-goto="${i}">${i + 1}. ${lbl}</button>`).join("")}</div>
          ${body}
          <div class="modal-actions" style="justify-content:space-between;margin-top:14px">
            ${stepIdx > 0 ? `<button type="button" class="btn btn-ghost" id="tour-prev">‹ Back</button>` : `<button type="button" class="btn btn-ghost" id="tour-cancel">Close</button>`}
            <button type="button" class="btn btn-primary" id="tour-next">${isLast ? "✓ Finish & Apply Studio" : "Next ›"}</button>
          </div>
        </div>`;
      openModal("🧭 LifeLedger Guided Setup Studio", html, true, { skipAutoMode: true });
      const rootEl = document.getElementById("fw-tour-root");
      const rpSel = rootEl.querySelector('select[name="region_preset"]');
      if (rpSel) rpSel.onchange = () => {
        const p = FW.REGIONAL_PRESETS[rpSel.value];
        if (!p) return;
        Object.entries(p).forEach(([k, v]) => {
          if (k === "label") return;
          draft[k] = v;
          const el = rootEl.querySelector(`[name="${k}"]`);
          if (el) el.value = v;
        });
      };
      rootEl.querySelectorAll("[data-tour-goal]").forEach((b) => {
        b.onclick = () => {
          const gp = FW.GOAL_PRESETS.find((x) => x.id === b.dataset.tourGoal);
          if (!gp) return;
          enabled.clear();
          gp.sections.forEach((id) => enabled.add(id));
          renderTour();
        };
      });
      rootEl.querySelectorAll("[data-tour-sec]").forEach((cb) => {
        cb.onchange = () => { if (cb.checked) enabled.add(cb.dataset.tourSec); else enabled.delete(cb.dataset.tourSec); };
      });
      rootEl.querySelectorAll("[data-tour-goto]").forEach((b) => {
        b.onclick = () => { captureCurrent(rootEl); stepIdx = Number(b.dataset.tourGoto); renderTour(); };
      });
      const cBtn = document.getElementById("tour-cancel");
      if (cBtn) cBtn.onclick = closeModal;
      const pBtn = document.getElementById("tour-prev");
      if (pBtn) pBtn.onclick = () => { captureCurrent(rootEl); stepIdx = Math.max(0, stepIdx - 1); renderTour(); };
      document.getElementById("tour-next").onclick = async () => {
        captureCurrent(rootEl);
        if (!isLast) { stepIdx++; renderTour(); return; }
        const patch = { ...draft, full_studio_completed: "1" };
        ws.forEach((w) => {
          patch[FW.secKeys(w.id).enabled] = enabled.has(w.id) ? "true" : "false";
          if (enabled.has(w.id)) patch[FW.secKeys(w.id).done] = "1";
        });
        try {
          await api("/api/settings", { method: "PUT", body: JSON.stringify(patch) });
          state.meta.settings = { ...(state.meta.settings || {}), ...patch };
          state.mode = patch.default_depth || state.mode;
          if (typeof applyTheme === "function") applyTheme();
          closeModal();
          toast("Guided Setup Studio applied live across all sections! ✓");
          renderCurrentView();
        } catch (err) { toast(err.message, true); }
      };
    };
    renderTour();
  }

  function bindSettingsEvents() {
    const toggleAdvBtn = document.getElementById("btn-toggle-adv-settings");
    if (toggleAdvBtn) {
      toggleAdvBtn.onclick = () => { state.showAllSettings = !state.showAllSettings; renderCurrentView(); };
    }
    // Deep live search filter for the grouped Settings sidebar (matches tab name, group, toggles, keywords & integrations)
    const setSearch = document.getElementById("settings-nav-search");
    const applySettingsFilter = () => {
      const q = (state.settingsSearch || "").trim().toLowerCase();
      const terms = q ? q.split(/\s+/).filter(Boolean) : [];
      let totalVisible = 0;
      document.querySelectorAll(".settings-nav-group").forEach((grp) => {
        let any = false;
        grp.querySelectorAll("[data-settings-tab]").forEach((btn) => {
          const isAdv = btn.dataset.settingsIsAdv === "1";
          const lbl = (btn.dataset.settingsLabel || btn.textContent || "").toLowerCase();
          const kwsRaw = btn.dataset.settingsKeywords || "";
          const kwsList = kwsRaw ? kwsRaw.split(",").map((s) => s.trim()).filter(Boolean) : [];
          const hay = lbl + " " + kwsRaw;
          let show = true;
          let matchedKws = [];
          if (!q) {
            if (isAdv && !(state.mode === "advanced" || state.mode === "analyst" || state.showAllSettings) && state.settingsTab !== btn.dataset.settingsTab) {
              show = false;
            }
          } else {
            show = terms.every((t) => hay.includes(t));
            if (show) {
              matchedKws = kwsList.filter((kw) => terms.some((t) => kw.includes(t))).slice(0, 3);
            }
          }
          const matchEl = btn.querySelector(".settings-nav-match");
          if (matchEl) {
            if (matchedKws.length && q) {
              matchEl.textContent = "Matches: " + matchedKws.join(", ");
              matchEl.classList.remove("hidden");
            } else {
              matchEl.textContent = "";
              matchEl.classList.add("hidden");
            }
          }
          btn.classList.toggle("hidden", !show);
          if (show) { any = true; totalVisible += 1; }
        });
        grp.classList.toggle("hidden", !any);
      });
      const emptyEl = document.getElementById("settings-nav-empty");
      if (emptyEl) {
        emptyEl.classList.toggle("hidden", totalVisible > 0 || !q);
        if (q && !totalVisible) emptyEl.textContent = `No settings matched "${state.settingsSearch.trim()}".`;
      }
    };
    if (setSearch) {
      setSearch.oninput = () => {
        const hadQ = Boolean((state.settingsSearch || "").trim());
        state.settingsSearch = setSearch.value;
        const hasQ = Boolean(setSearch.value.trim());
        // Re-render once when entering search mode so Advanced tabs are mounted & searchable
        if (hasQ && !hadQ && !(state.mode === "advanced" || state.mode === "analyst" || state.showAllSettings)) {
          const pos = setSearch.selectionStart || setSearch.value.length;
          rerenderSettingsCached();
          const nx = document.getElementById("settings-nav-search");
          if (nx) { nx.focus(); try { nx.setSelectionRange(pos, pos); } catch {} }
          return;
        }
        applySettingsFilter();
      };
      applySettingsFilter();
    }

    // Direct click binding on Settings tabs (instant switch + guaranteed fallback + Developer Mode warning gate)
    const openDevModeWithWarning = (proceed) => {
      if (state.devModeAcknowledged) return proceed();
      const html = `
        <div style="display:flex;flex-direction:column;gap:14px">
          <div class="vault-security-banner danger" style="margin:0">
            <span style="font-size:22px">⚠️</span>
            <div>
              <strong>Enter Developer Mode?</strong><br/>
              Developer Mode exposes low-level tools including the live SQLite Database Inspector, SQL query runner, important file paths, notification overrides, and system utilities.
            </div>
          </div>
          <div style="font-size:13px;line-height:1.55;color:var(--text-secondary)">
            • Features in this section are intended for debugging and testing and <strong>could break app behavior or settings</strong> if misused.<br/>
            • The Database Inspector and SQL Runner are strictly <strong>read-only</strong>, so they cannot delete your records.<br/>
            • Consider saving a quick backup in <strong>Security &amp; Data → Backups</strong> before testing system toggles.
          </div>
          <div style="display:flex;justify-content:flex-end;gap:8px;flex-wrap:wrap">
            <button type="button" class="btn btn-ghost btn-sm" id="dev-warn-cancel">Cancel</button>
            <button type="button" class="btn btn-danger btn-sm" id="dev-warn-enter">⚠️ I Understand — Open Developer Mode</button>
          </div>
        </div>
      `;
      openModal("Developer Mode Warning", html, false);
      document.getElementById("dev-warn-cancel").onclick = closeModal;
      document.getElementById("dev-warn-enter").onclick = () => {
        state.devModeAcknowledged = true;
        closeModal();
        proceed();
      };
    };

    const aboutSearch = document.getElementById("desk-about-search");
    if (aboutSearch) {
      aboutSearch.oninput = () => {
        const pos = aboutSearch.selectionStart || aboutSearch.value.length;
        state.aboutSearch = aboutSearch.value;
        const c = state.lastData.settingsBundle;
        if (c) {
          document.getElementById("content").innerHTML = V.renderSettings(c.settings, c.rules, c.budgets, state.meta.categories, c.logs, c.diag, state, c.categoryObjs || []);
          bindSettingsEvents();
          const next = document.getElementById("desk-about-search");
          if (next) { next.focus(); try { next.setSelectionRange(pos, pos); } catch {} }
        }
      };
    }
    const studioBtn = document.getElementById("btn-launch-full-studio");
    if (studioBtn) studioBtn.onclick = openFullSetupStudioModal;
    ["chk-fw-autoprompt", "chk-adv-fw-autoprompt"].forEach((id) => {
      const cb = document.getElementById(id);
      if (cb) cb.onchange = async () => {
        const patch = { wizard_auto_prompt_enabled: cb.checked ? "true" : "false" };
        try {
          await api("/api/settings", { method: "PUT", body: JSON.stringify(patch) });
          state.meta.settings = { ...(state.meta.settings || {}), ...patch };
          if (state.lastData.settingsBundle) state.lastData.settingsBundle.settings = { ...(state.lastData.settingsBundle.settings || {}), ...patch };
          toast(cb.checked ? "First-visit setup walkthroughs turned ON ✓" : "Auto-prompt setup walkthroughs disabled.");
        } catch (err) { toast(err.message, true); }
      };
    });
    ["btn-fw-mark-all", "btn-adv-fw-mark-all"].forEach((id) => {
      const b = document.getElementById(id);
      if (b) b.onclick = async () => {
        const FW = window.LifeLedgerFeatureWizards;
        if (!FW) return;
        const patch = FW.markAllDonePatch("desktop");
        try {
          await api("/api/settings", { method: "PUT", body: JSON.stringify(patch) });
          state.meta.settings = { ...(state.meta.settings || {}), ...patch };
          if (state.lastData.settingsBundle) state.lastData.settingsBundle.settings = { ...(state.lastData.settingsBundle.settings || {}), ...patch };
          toast("Marked all feature setups as seen ✓");
          rerenderSettingsCached();
        } catch (err) { toast(err.message, true); }
      };
    });
    ["btn-fw-reset-all", "btn-adv-fw-reset-all"].forEach((id) => {
      const b = document.getElementById(id);
      if (b) b.onclick = async () => {
        const FW = window.LifeLedgerFeatureWizards;
        if (!FW) return;
        const patch = FW.resetAllDonePatch("desktop");
        _fwAutoSeenThisSession.clear();
        try {
          await api("/api/settings", { method: "PUT", body: JSON.stringify(patch) });
          state.meta.settings = { ...(state.meta.settings || {}), ...patch };
          if (state.lastData.settingsBundle) state.lastData.settingsBundle.settings = { ...(state.lastData.settingsBundle.settings || {}), ...patch };
          toast("Reset all feature walkthroughs — you'll be prompted cleanly on each section ✓");
          rerenderSettingsCached();
        } catch (err) { toast(err.message, true); }
      };
    });
    const regForm = document.getElementById("desk-region-form");
    if (regForm) {
      const rp = regForm.querySelector('select[name="region_preset"]');
      if (rp) rp.onchange = () => {
        const FW = window.LifeLedgerFeatureWizards;
        const p = FW && FW.REGIONAL_PRESETS[rp.value];
        if (!p) return;
        Object.entries(p).forEach(([k, v]) => {
          if (k === "label") return;
          const el = regForm.querySelector(`[name="${k}"]`);
          if (el) el.value = v;
        });
      };
      regForm.onsubmit = async (e) => {
        e.preventDefault();
        try {
          const patch = formToObj(regForm);
          await api("/api/settings", { method: "PUT", body: JSON.stringify(patch) });
          state.meta.settings = { ...(state.meta.settings || {}), ...patch };
          if (state.lastData.settingsBundle) state.lastData.settingsBundle.settings = { ...(state.lastData.settingsBundle.settings || {}), ...patch };
          toast("Regional, locale & unit settings saved! ✓");
        } catch (err) { toast(err.message, true); }
      };
    }

    document.querySelectorAll("[data-settings-tab]").forEach((btn) => {
      btn.onclick = (e) => {
        e.preventDefault();
        e.stopPropagation();
        const nextTab = btn.dataset.settingsTab;
        if (!nextTab) return;
        const doSwitch = () => {
          state.view = "settings";
          state.settingsTab = nextTab;
          const cached = state.lastData.settingsBundle;
          if (cached) {
            renderSettingsPreserveScroll(V.renderSettings(cached.settings, cached.rules, cached.budgets, state.meta.categories, cached.logs, cached.diag, state, cached.categoryObjs || []));
            injectDesktopWizardBanner(document.getElementById("content"));
            bindSettingsEvents();
            bindDirectContentButtons();
          } else {
            renderCurrentView();
          }
        };
        if (nextTab === "developer" && !state.devModeAcknowledged) openDevModeWithWarning(doSwitch);
        else {
          doSwitch();
          if (nextTab === "sync") loadSyncState({ includeRemote: true, rerender: true }).catch(() => {});
          if (nextTab === "bank_sync") loadTellerState({ rerender: true }).catch(() => {});
          if (nextTab === "storage") loadStorageState({ includeSync: true, rerender: true }).catch(() => {});
          if (nextTab === "joint") loadJointState({ rerender: true }).catch(() => {});
        }
      };
    });

    const svPrefs = document.getElementById("settings-vault-prefs-form");
    if (svPrefs) {
      svPrefs.onsubmit = async (e) => {
        e.preventDefault();
        try {
          const f = formToObj(svPrefs);
          await api("/api/settings", {
            method: "PUT",
            body: JSON.stringify({
              vault_warn_days: String(f.vault_warn_days || "60"),
              vault_clip_clear_sec: String(f.vault_clip_clear_sec ?? "30"),
            }),
          });
          state.meta.settings.vault_warn_days = String(f.vault_warn_days || "60");
          state.meta.settings.vault_clip_clear_sec = String(f.vault_clip_clear_sec ?? "30");
          if (state.lastData.settingsBundle && state.lastData.settingsBundle.settings) {
            state.lastData.settingsBundle.settings.vault_warn_days = String(f.vault_warn_days || "60");
            state.lastData.settingsBundle.settings.vault_clip_clear_sec = String(f.vault_clip_clear_sec ?? "30");
          }
          toast("Safe & Vault preferences saved!");
        } catch (err) {
          toast(err.message, true);
        }
      };
    }

    const applyRulesBtn = document.getElementById("btn-apply-all-rules");
    if (applyRulesBtn) {
      applyRulesBtn.onclick = async () => {
        applyRulesBtn.disabled = true;
        applyRulesBtn.textContent = "↻ Applying...";
        try {
          const res = await api("/api/rules/apply-all", { method: "POST", body: "{}" });
          toast(`Applied rules: updated ${res.updated_count} of ${res.scanned_count} transaction(s)!`);
          renderCurrentView();
        } catch (err) {
          toast(err.message, true);
          applyRulesBtn.disabled = false;
          applyRulesBtn.textContent = "↻ Apply All Rules Retroactively";
        }
      };
    }

    const secForm = document.getElementById("sections-toggle-form");
    if (secForm) {
      const saveSections = async (showToast = true) => {
        const disabled = Array.from(secForm.querySelectorAll(".section-enable-cb"))
          .filter((cb) => !cb.checked)
          .map((cb) => cb.value);
        try {
          state.meta.settings = await api("/api/settings", {
            method: "PUT",
            body: JSON.stringify({ disabled_sections: disabled.join(",") }),
          });
          if (state.lastData.settingsBundle) state.lastData.settingsBundle.settings = state.meta.settings;
          updateChrome();
          if (showToast) toast(disabled.length ? `Saved! ${disabled.length} section(s) hidden (data preserved).` : "All sections enabled!");
        } catch (err) {
          toast(err.message, true);
        }
      };
      secForm.querySelectorAll(".section-enable-cb").forEach((cb) => {
        cb.onchange = () => {
          const row = cb.closest(".section-card-row");
          if (row) row.classList.toggle("is-disabled", !cb.checked);
          saveSections(true);
        };
      });
      secForm.onsubmit = async (e) => {
        e.preventDefault();
        await saveSections(true);
      };
      document.querySelectorAll("[data-section-preset]").forEach((btn) => {
        btn.onclick = async () => {
          const preset = btn.dataset.sectionPreset;
          const financeOnlyOff = new Set(["school", "assignments", "vehicles", "schedule", "notes", "spark", "work_schedule", "disc_golf", "wellness", "running", "daily_checkin"]);
          const studentOff = new Set(["vehicles", "schedule", "notes", "spark", "disc_golf"]);
          secForm.querySelectorAll(".section-enable-cb").forEach((cb) => {
            if (preset === "all") cb.checked = true;
            else if (preset === "finance_only") cb.checked = !financeOnlyOff.has(cb.value);
            else if (preset === "student") cb.checked = !studentOff.has(cb.value);
            const row = cb.closest(".section-card-row");
            if (row) row.classList.toggle("is-disabled", !cb.checked);
          });
          await saveSections(true);
        };
      });
    }

    const sForm = document.getElementById("settings-form");
    if (sForm) {
      sForm.onsubmit = async (e) => {
        e.preventDefault();
        try {
          state.meta.settings = await api("/api/settings", { method: "POST", body: JSON.stringify(formToObj(e.target)) });
          await loadMeta();
          if (state.lastData.settingsBundle) state.lastData.settingsBundle.settings = state.meta.settings;
          if (state.meta.settings.mode) state.mode = state.meta.settings.mode;
          updateChrome();
          toast("Settings saved!");
        } catch (err) {
          toast(err.message, true);
        }
      };
    }

    const advForm = document.getElementById("advanced-settings-form");
    if (advForm) {
      advForm.onsubmit = async (e) => {
        e.preventDefault();
        try {
          state.meta.settings = await api("/api/settings", { method: "POST", body: JSON.stringify(formToObj(e.target)) });
          if (state.lastData.settingsBundle) state.lastData.settingsBundle.settings = state.meta.settings;
          if (state.meta.settings.mode) state.mode = state.meta.settings.mode;
          updateChrome();
          toast("Advanced settings applied!");
        } catch (err) {
          toast(err.message, true);
        }
      };
    }

    const syncAllCalsBtn = document.getElementById("btn-settings-sync-cals");
    if (syncAllCalsBtn) {
      syncAllCalsBtn.onclick = async () => {
        syncAllCalsBtn.disabled = true;
        syncAllCalsBtn.textContent = "↻ Syncing...";
        try {
          const res = await api("/api/calendar/feeds/sync-all", { method: "POST", body: "{}" });
          toast(`Synced ${res.synced_feeds} feed(s) (${res.total_events} events)${res.failed_feeds ? `, ${res.failed_feeds} failed` : ""}!`);
        } catch (err) {
          toast(err.message, true);
        } finally {
          syncAllCalsBtn.disabled = false;
          syncAllCalsBtn.textContent = "↻ Sync All Feeds";
        }
      };
    }

    const bForm = document.getElementById("budget-add-form");
    if (bForm) {
      bForm.onsubmit = async (e) => {
        e.preventDefault();
        await api("/api/budgets", { method: "POST", body: JSON.stringify(formToObj(e.target)) });
        toast("Budget updated");
        renderCurrentView();
      };
    }

    const rForm = document.getElementById("rule-add-form");
    if (rForm) {
      rForm.onsubmit = async (e) => {
        e.preventDefault();
        try {
          const payload = formToObj(e.target);
          await api("/api/rules", { method: "POST", body: JSON.stringify(payload) });
          const rulesRes = await api("/api/rules");
          if (state.lastData.settingsBundle) state.lastData.settingsBundle.rules = rulesRes.rules || [];
          toast(`Rule "${payload.pattern}" → ${payload.category} added!`);
          rerenderSettingsCached();
        } catch (err) { toast(err.message, true); }
      };
    }

    // Inline keyword rule add & chip delete inside overhauled Category Cards
    document.querySelectorAll(".cat-inline-rule-form").forEach((fm) => {
      fm.onsubmit = async (e) => {
        e.preventDefault();
        const cat = fm.dataset.inlineRuleCat;
        const pat = (fm.querySelector('input[name="pattern"]')?.value || "").trim();
        if (!cat || !pat) return;
        try {
          await api("/api/rules", { method: "POST", body: JSON.stringify({ pattern: pat, category: cat }) });
          const rulesRes = await api("/api/rules");
          if (state.lastData.settingsBundle) state.lastData.settingsBundle.rules = rulesRes.rules || [];
          toast(`Added rule "${pat}" → ${cat}!`);
          rerenderSettingsCached();
        } catch (err) { toast(err.message, true); }
      };
    });
    document.querySelectorAll("[data-del-rule-chip]").forEach((btn) => {
      btn.onclick = async () => {
        const rid = btn.dataset.delRuleChip;
        try {
          await api(`/api/rules/${rid}`, { method: "DELETE" });
          const rulesRes = await api("/api/rules");
          if (state.lastData.settingsBundle) state.lastData.settingsBundle.rules = rulesRes.rules || [];
          toast("Rule removed.");
          rerenderSettingsCached();
        } catch (err) { toast(err.message, true); }
      };
    });

    const restoreBtn = document.getElementById("btn-restore-backup");
    const restoreInput = document.getElementById("restore-backup-input");
    if (restoreBtn && restoreInput) {
      restoreBtn.onclick = () => restoreInput.click();
      restoreInput.onchange = async () => {
        const f = restoreInput.files[0];
        if (!f) return;
        if (!confirm(`Restore backup from "${f.name}"? This replaces your current local data with the backup.`)) {
          restoreInput.value = "";
          return;
        }
        try {
          const parsed = JSON.parse(await f.text());
          const res = await api("/api/backup/restore", { method: "POST", body: JSON.stringify(parsed) });
          await loadMeta();
          toast(`Backup restored (${res.total_records} records)!`);
          renderCurrentView();
        } catch (err) {
          toast(`Restore failed: ${err.message}`, true);
        } finally {
          restoreInput.value = "";
        }
      };
    }

    const loadDemo = document.getElementById("btn-load-demo");
    if (loadDemo) {
      loadDemo.onclick = async () => {
        if (!confirm("Replace current data with realistic sample data?")) return;
        await api("/api/data/seed-demo", { method: "POST" });
        await loadMeta();
        toast("Sample data loaded");
        renderCurrentView();
      };
    }

    const wipeBtn = document.getElementById("btn-wipe-data");
    if (wipeBtn) {
      wipeBtn.onclick = () => openStartFreshModal();
    }

    const restartBtn = document.getElementById("btn-restart-server");
    if (restartBtn) {
      restartBtn.onclick = () => {
        if (!confirm("Restart the local LifeLedger server now?")) return;
        triggerServerRestart();
      };
    }

    // Dedicated Lockdown Ledger Tab Handlers
    const ldSecret = document.getElementById("ld-secret-inp");
    if (ldSecret) {
      ldSecret.oninput = () => updateStrengthUi(ldSecret.value, "ld-secret-meter", "ld-secret-fb");
    }
    const ldPresetAll = document.getElementById("ld-preset-all");
    if (ldPresetAll) {
      ldPresetAll.onclick = () => document.querySelectorAll(".ld-scope-cb").forEach((cb) => { cb.checked = true; });
    }
    const ldPresetMoney = document.getElementById("ld-preset-money");
    if (ldPresetMoney) {
      ldPresetMoney.onclick = () => {
        const moneyOnly = new Set(["finance", "income"]);
        document.querySelectorAll(".ld-scope-cb").forEach((cb) => { cb.checked = moneyOnly.has(cb.value); });
      };
    }
    // Master Feature Switches & Module Presets (v4.0.0)
    const _applyMasterUpdate = async (updates, msg) => {
      try {
        await api("/api/settings", { method: "PUT", body: JSON.stringify(updates) });
        Object.assign(state.meta.settings, updates);
        if (state.lastData.settingsBundle && state.lastData.settingsBundle.settings) {
          Object.assign(state.lastData.settingsBundle.settings, updates);
        }
        updateChrome();
        toast(msg);
        renderCurrentView();
      } catch (err) { toast(err.message, true); }
    };
    document.querySelectorAll(".master-feature-cb").forEach((cb) => {
      cb.onchange = () => {
        const key = cb.dataset.masterKey;
        const val = cb.checked ? "true" : "false";
        _applyMasterUpdate({ [key]: val }, cb.checked ? "Feature enabled ✓" : "Feature hidden everywhere (data kept safe)");
      };
    });
    document.querySelectorAll(".master-sec-cb").forEach((cb) => {
      cb.onchange = () => {
        const sec = cb.dataset.masterSec;
        const cur = new Set(String(state.meta.settings.disabled_sections || "").split(",").map((s) => s.trim()).filter(Boolean));
        if (cb.checked) cur.delete(sec);
        else cur.add(sec);
        _applyMasterUpdate({ disabled_sections: [...cur].join(",") }, cb.checked ? "Module enabled ✓" : "Module hidden everywhere (data kept safe)");
      };
    });
    const ALL_MASTER_SEC_KEYS = ["my_day","daily_checkin","planner","calendar","reminders","routines","shopping","notes","metrics","subscriptions","credit","investments","k401","goals","spark","paystubs","work_schedule","taxes","school","assignments","vehicles","schedule","passwords","medications","wellness","running","disc_golf","everything"];
    document.querySelectorAll("[data-master-preset]").forEach((btn) => {
      btn.onclick = () => {
        const p = btn.dataset.masterPreset;
        const allFeatOn = {
          feature_sync_enabled: "true", feature_lockdown_enabled: "true", feature_vault_enabled: "true",
          feature_joint_enabled: "true", feature_mail_enabled: "true", feature_hub_viewer_enabled: "true",
          feature_notifications_enabled: "true", feature_dev_mode_enabled: "true",
        };
        let keep = new Set(ALL_MASTER_SEC_KEYS);
        let feat = { ...allFeatOn };
        let label = "All features enabled ✓";
        if (p === "finance") {
          keep = new Set(["my_day","metrics","subscriptions","credit","investments","k401","goals","paystubs","taxes"]);
          feat = { ...allFeatOn, feature_mail_enabled: "false", feature_hub_viewer_enabled: "false", feature_dev_mode_enabled: "false" };
          label = "Finance Only preset applied 💰";
        } else if (p === "everyday") {
          keep = new Set(["my_day","daily_checkin","planner","calendar","reminders","routines","shopping","notes","subscriptions","goals","paystubs","vehicles","schedule","medications","wellness"]);
          feat = { ...allFeatOn, feature_hub_viewer_enabled: "false", feature_dev_mode_enabled: "false" };
          label = "Everyday Life preset applied ☀";
        } else if (p === "student") {
          keep = new Set(["my_day","daily_checkin","planner","calendar","reminders","notes","subscriptions","goals","paystubs","work_schedule","taxes","school","assignments"]);
          feat = { ...allFeatOn, feature_hub_viewer_enabled: "false", feature_dev_mode_enabled: "false" };
          label = "Student + Finance preset applied 🎓";
        } else if (p === "private_local") {
          feat = { ...allFeatOn, feature_sync_enabled: "false", feature_mail_enabled: "false", feature_hub_viewer_enabled: "false", feature_dev_mode_enabled: "false" };
          label = "Private Local Only preset applied 🛡";
        }
        const disabled = ALL_MASTER_SEC_KEYS.filter((k) => !keep.has(k));
        _applyMasterUpdate({ ...feat, disabled_sections: disabled.join(",") }, label);
      };
    });

    // Bank Sync (Teller.io) bindings
    bindTellerSettingsEvents();

    // Household & Joint Accounts bindings
    const hhNavBtn = document.getElementById("nav-household-btn");
    if (hhNavBtn) hhNavBtn.classList.toggle("hidden", state.meta.settings.feature_joint_enabled === "false");
    document.querySelectorAll("[data-hh-mode]").forEach((btn) => {
      btn.onclick = async () => {
        const mode = btn.dataset.hhMode;
        const enabled = mode === "off" ? "false" : "true";
        const patch = { household_mode: mode, feature_joint_enabled: enabled };
        try {
          await api("/api/settings", { method: "PUT", body: JSON.stringify(patch) });
          Object.assign(state.meta.settings, patch);
          if (state.lastData.settingsBundle && state.lastData.settingsBundle.settings) {
            Object.assign(state.lastData.settingsBundle.settings, patch);
          }
          if (hhNavBtn) hhNavBtn.classList.toggle("hidden", enabled === "false");
          toast(mode === "off" ? "Household disabled (Solo mode) ✓" : `Household mode: ${mode} ✓`);
          await loadJointState({ rerender: true });
        } catch (err) { toast(err.message, true); }
      };
    });
    ["btn-desktop-redo-setup", "btn-desktop-redo-setup-themes"].forEach((id) => {
      const el = document.getElementById(id);
      if (el) el.onclick = openDesktopInterfaceWizard;
    });
    const jRefresh = document.getElementById("btn-joint-refresh");
    if (jRefresh) jRefresh.onclick = () => loadJointState({ rerender: true });
    const jScopeMod = document.getElementById("joint-scope-module");
    if (jScopeMod) jScopeMod.onchange = async () => {
      state.jointPickerTable = jScopeMod.value;
      try {
        const res = await api(`/api/joint/records?table=${encodeURIComponent(jScopeMod.value)}`);
        if (!state.lastData.jointPickerRecords) state.lastData.jointPickerRecords = {};
        state.lastData.jointPickerRecords[jScopeMod.value] = (res && res.records) || [];
      } catch {}
      rerenderSettingsCached();
    };
    const jScopeKind = document.getElementById("joint-scope-kind");
    const jScopeMemWrap = document.getElementById("joint-scope-mem-wrap");
    if (jScopeKind && jScopeMemWrap) {
      const syncMemVis = () => { jScopeMemWrap.style.display = jScopeKind.value === "member" ? "" : "none"; };
      jScopeKind.onchange = syncMemVis;
      syncMemVis();
    }
    const jAddMem = document.getElementById("joint-add-member-form");
    if (jAddMem) jAddMem.onsubmit = async (e) => {
      e.preventDefault();
      try {
        const res = await api("/api/joint/members", { method: "POST", body: JSON.stringify(formToObj(jAddMem)) });
        if (res.summary) {
          state.lastData.joint = res.summary;
          if (state.meta) state.meta.joint_members = res.summary.members || [];
        }
        toast("Added household member 👥");
        rerenderSettingsCached();
      } catch (err) { toast(err.message, true); }
    };
    document.querySelectorAll("[data-joint-edit-mem]").forEach((b) => {
      b.onclick = () => {
        const j = (state.lastData && state.lastData.joint) || { members: [] };
        const m = (j.members || []).find((x) => String(x.id) === String(b.dataset.jointEditMem));
        if (!m) return;
        openModal(`Edit Member — ${esc(m.name)}`, `
          <form id="joint-edit-mem-form" class="form-grid">
            <div class="form-field"><label>Icon</label><input class="input" name="emoji" value="${esc(m.emoji || "👤")}" /></div>
            <div class="form-field"><label>Name</label><input class="input" name="name" required value="${esc(m.name)}" /></div>
            <div class="form-field"><label>Role</label><select class="input" name="role">${["Owner", "Partner", "Family", "Roommate"].map((r) => `<option ${m.role === r ? "selected" : ""}>${r}</option>`).join("")}</select></div>
            <div class="form-field"><label>Default Split %</label><input class="input" type="number" min="0" max="100" step="1" name="default_split_pct" value="${esc(m.default_split_pct ?? 50)}" /></div>
            <div class="form-field"><label>Color</label><input type="color" name="color" value="${esc(m.color || "#3b82f6")}" style="height:38px;padding:2px;width:100%" /></div>
            <label class="checkbox-row full"><input type="checkbox" name="is_primary" value="1" ${m.is_primary ? "checked" : ""} /> Primary person (You)</label>
            <div class="modal-actions full">
              <button type="button" class="btn btn-ghost" onclick="document.getElementById('modal-backdrop').classList.add('hidden')">Cancel</button>
              <button type="submit" class="btn btn-primary">Save Member</button>
            </div>
          </form>
        `);
        document.getElementById("joint-edit-mem-form").onsubmit = async (ev) => {
          ev.preventDefault();
          const data = formToObj(ev.target);
          data.is_primary = Boolean(ev.target.querySelector('[name="is_primary"]')?.checked);
          try {
            const res = await api(`/api/joint/members/${m.id}`, { method: "PUT", body: JSON.stringify(data) });
            if (res.summary) {
              state.lastData.joint = res.summary;
              if (state.meta) state.meta.joint_members = res.summary.members || [];
            }
            closeModal();
            toast("Member updated ✓");
            rerenderSettingsCached();
          } catch (err) { toast(err.message, true); }
        };
      };
    });
    document.querySelectorAll("[data-joint-del-mem]").forEach((b) => {
      b.onclick = async () => {
        if (!confirm("Remove this household member and their personal tags?")) return;
        const res = await api(`/api/joint/members/${b.dataset.jointDelMem}`, { method: "DELETE" });
        if (res.summary) {
          state.lastData.joint = res.summary;
          if (state.meta) state.meta.joint_members = res.summary.members || [];
        }
        toast("Member removed.");
        renderCurrentView();
      };
    });
    const jModsForm = document.getElementById("joint-modules-form");
    if (jModsForm) jModsForm.onsubmit = async (e) => {
      e.preventDefault();
      const picked = [...jModsForm.querySelectorAll(".joint-mod-cb:checked")].map((cb) => cb.value);
      const val = picked.join(",");
      try {
        await api("/api/settings", { method: "PUT", body: JSON.stringify({ joint_enabled_modules: val }) });
        state.meta.settings.joint_enabled_modules = val;
        if (state.lastData.settingsBundle && state.lastData.settingsBundle.settings) {
          state.lastData.settingsBundle.settings.joint_enabled_modules = val;
        }
        toast(`Saved ${picked.length} module(s) for household assignment ✓`);
        renderCurrentView();
      } catch (err) { toast(err.message, true); }
    };
    const jModsCore = document.getElementById("btn-joint-mods-core");
    if (jModsCore) jModsCore.onclick = () => {
      const core = new Set(["jobs", "accounts", "transactions", "subscriptions", "goals"]);
      document.querySelectorAll(".joint-mod-cb").forEach((cb) => { cb.checked = core.has(cb.value); });
    };
    const jModsAll = document.getElementById("btn-joint-mods-all");
    if (jModsAll) jModsAll.onclick = () => {
      document.querySelectorAll(".joint-mod-cb").forEach((cb) => { cb.checked = true; });
    };
    const jLinksRefresh = document.getElementById("btn-joint-links-refresh");
    if (jLinksRefresh) jLinksRefresh.onclick = async () => {
      try {
        const res = await syncRelay("GET", "/sync/v1/links");
        if (!res.ok) throw new Error((res.data && res.data.error) || "Update Life_Ledger_Server to v1.7.0+ for linked accounts.");
        state.lastData.syncLinks = (res.data && res.data.links) || [];
        renderCurrentView();
      } catch (err) { toast(err.message, true); }
    };
    const jLinkReq = document.getElementById("joint-link-req-form");
    if (jLinkReq) jLinkReq.onsubmit = async (e) => {
      e.preventDefault();
      try {
        const username = (jLinkReq.querySelector('[name="username"]')?.value || "").trim();
        const res = await syncRelay("POST", "/sync/v1/links/request", { username, scopes: ["finance", "shopping", "reminders"] });
        if (!res.ok) throw new Error((res.data && res.data.error) || "Could not send link request.");
        toast("Link request sent! 🔗");
        const listRes = await syncRelay("GET", "/sync/v1/links").catch(() => null);
        if (listRes && listRes.ok) state.lastData.syncLinks = (listRes.data && listRes.data.links) || [];
        renderCurrentView();
      } catch (err) { toast(err.message, true); }
    };
    document.querySelectorAll("[data-joint-link-act]").forEach((b) => {
      b.onclick = async () => {
        const [act, id] = b.dataset.jointLinkAct.split("|");
        try {
          const res = await syncRelay("POST", `/sync/v1/links/${id}/${act}`, {});
          if (!res.ok) throw new Error((res.data && res.data.error) || `Could not ${act} link.`);
          toast(`Link ${act}ed.`);
          const listRes = await syncRelay("GET", "/sync/v1/links").catch(() => null);
          if (listRes && listRes.ok) state.lastData.syncLinks = (listRes.data && listRes.data.links) || [];
          renderCurrentView();
        } catch (err) { toast(err.message, true); }
      };
    });
    const jScopeForm = document.getElementById("joint-scope-form");
    if (jScopeForm) jScopeForm.onsubmit = async (e) => {
      e.preventDefault();
      try {
        const res = await api("/api/joint/scope", { method: "POST", body: JSON.stringify(formToObj(jScopeForm)) });
        if (res.summary) state.lastData.joint = res.summary;
        toast("Saved joint/shared tag ✓");
        renderCurrentView();
      } catch (err) { toast(err.message, true); }
    };
    document.querySelectorAll("[data-joint-clr]").forEach((b) => {
      b.onclick = async () => {
        const [table_name, record_id] = b.dataset.jointClr.split("|");
        const res = await api("/api/joint/scope/clear", { method: "POST", body: JSON.stringify({ table_name, record_id: Number(record_id) }) });
        if (res.summary) state.lastData.joint = res.summary;
        toast("Removed shared tag.");
        renderCurrentView();
      };
    });

    // Protected Data ("Prevent Overwrites") bindings
    const protRefresh = document.getElementById("btn-prot-refresh");
    if (protRefresh) protRefresh.onclick = () => renderCurrentView();
    const protScope = document.getElementById("prot-add-scope");
    if (protScope) {
      protScope.onchange = () => {
        const isDate = protScope.value === "date";
        const dw = document.getElementById("prot-add-date-wrap");
        const iw = document.getElementById("prot-add-id-wrap");
        if (dw) dw.classList.toggle("hidden", !isDate);
        if (iw) iw.classList.toggle("hidden", isDate);
      };
    }
    const protRulesForm = document.getElementById("prot-rules-form");
    if (protRulesForm) {
      protRulesForm.onsubmit = async (e) => {
        e.preventDefault();
        const locked_tables = {};
        protRulesForm.querySelectorAll(".prot-tbl-cb").forEach((cb) => {
          if (cb.checked) locked_tables[cb.value] = true;
        });
        const res = await api("/api/locks/settings", {
          method: "PUT",
          body: JSON.stringify({
            auto_protect_actual_shifts: Boolean(document.getElementById("prot-auto-shifts")?.checked),
            auto_protect_imported_tx: Boolean(document.getElementById("prot-auto-tx")?.checked),
            auto_protect_imported_activity: Boolean(document.getElementById("prot-auto-act")?.checked),
            locked_tables,
          }),
        });
        if (state.lastData.locks) state.lastData.locks.settings = res.settings || {};
        toast("Saved Protected Data rules ✓");
      };
    }
    const protAddForm = document.getElementById("prot-add-form");
    if (protAddForm) {
      protAddForm.onsubmit = async (e) => {
        e.preventDefault();
        const f = formToObj(protAddForm);
        try {
          await api("/api/locks", { method: "POST", body: JSON.stringify(f) });
          toast("Locked & protected against overwrites 🔒");
          renderCurrentView();
        } catch (err) {
          toast(err.message || "Could not lock item.", true);
        }
      };
    }
    document.querySelectorAll("[data-prot-unlock]").forEach((btn) => {
      btn.onclick = async () => {
        await api(`/api/locks/${btn.dataset.protUnlock}`, { method: "DELETE" });
        toast("Unlocked 🔓");
        renderCurrentView();
      };
    });

    const ldScopesForm = document.getElementById("lockdown-scopes-form");
    if (ldScopesForm) {
      ldScopesForm.onsubmit = async (e) => {
        e.preventDefault();
        const picked = Array.from(ldScopesForm.querySelectorAll(".ld-scope-cb")).filter((cb) => cb.checked).map((cb) => cb.value);
        if (!picked.length) { toast("Select at least one data group to encrypt.", true); return; }
        state.meta.settings = await api("/api/settings", { method: "PUT", body: JSON.stringify({ lockdown_scopes: picked.join(",") }) });
        if (state.lastData.lockdown) state.lastData.lockdown.scopes = picked;
        toast(`Saved lockdown scope (${picked.length} groups).`);
      };
    }
    const ldForgetBtn = document.getElementById("btn-ld-forget-key");
    if (ldForgetBtn) {
      ldForgetBtn.onclick = async () => {
        if (window.LifeLedgerDeviceKeys) await window.LifeLedgerDeviceKeys.clearLockdownKey();
        toast("Saved Lockdown unlock key cleared from this computer.");
      };
    }
    const ldEngageForm = document.getElementById("lockdown-engage-form");
    if (ldEngageForm) {
      const ldPassWrap = document.getElementById("ld-custom-pass-wrap");
      const ldSecInp = document.getElementById("ld-secret-inp");
      const ldConfInp = document.getElementById("ld-confirm-inp");
      ldEngageForm.querySelectorAll('input[name="key_source"]').forEach((rb) => {
        rb.onchange = () => {
          const useAcct = rb.value === "account_dek" && rb.checked;
          if (ldPassWrap) ldPassWrap.style.display = useAcct ? "none" : "flex";
          if (ldSecInp) ldSecInp.required = !useAcct;
          if (ldConfInp) ldConfInp.required = !useAcct;
        };
      });
      ldEngageForm.onsubmit = async (e) => {
        e.preventDefault();
        const VC = window.PulseVaultCrypto;
        if (!VC || !VC.isSupported()) { toast("Web Crypto is unavailable in this context.", true); return; }
        const f = formToObj(ldEngageForm);
        const useAcct = f.key_source === "account_dek";
        if (!useAcct && f.secret !== f.confirm) { toast("Passphrase / PIN entries do not match.", true); return; }
        if (!useAcct && !confirmShortPinWarning(f.secret, "Lockdown Ledger")) return;
        const picked = Array.from(document.querySelectorAll(".ld-scope-cb")).filter((cb) => cb.checked).map((cb) => cb.value);
        if (!picked.length) { toast("Select at least one data group to lock down.", true); return; }
        const confirmMsg = useAcct
          ? `Encrypt & lock down ${picked.length} data group(s) using your Online Account Vault Key?\n\nLockdown will auto-unlock whenever your Mode A Online Account is signed in & unlocked.`
          : `Encrypt & lock down ${picked.length} data group(s) now?\n\nPlaintext rows for selected sections will be scrubbed from SQLite until unlocked with your passphrase. Forgotten passphrases CANNOT be recovered!`;
        if (!confirm(confirmMsg)) return;
        const rememberCb = document.getElementById("ld-remember-engage");
        const remember = Boolean(rememberCb && rememberCb.checked);
        const btn = document.getElementById("btn-engage-lockdown");
        btn.disabled = true;
        btn.textContent = "Encrypting ledger...";
        try {
          const pt = await api(`/api/lockdown/export?scopes=${encodeURIComponent(picked.join(","))}`);
          let enc;
          if (useAcct) {
            const SC = window.PulseSyncCrypto;
            const handle = SC && SC.getRuntimeKey ? SC.getRuntimeKey() : null;
            if (!handle || !handle.dek || !VC.encryptLockdownWithKey) {
              throw new Error("Unlock your Online Account vault key first before engaging linked Lockdown.");
            }
            enc = await VC.encryptLockdownWithKey(handle.dek, pt, picked, { user_id: handle.user_id });
          } else {
            enc = await VC.encryptLockdownPayload(f.secret, pt, picked);
          }
          const res = await api("/api/lockdown/engage", { method: "POST", body: JSON.stringify(enc) });
          if (useAcct) {
            if (window.LifeLedgerDeviceKeys) await window.LifeLedgerDeviceKeys.clearLockdownKey();
          } else if (remember && window.LifeLedgerDeviceKeys && VC.deriveLockdownKey) {
            const lk = await VC.deriveLockdownKey(f.secret, enc);
            await window.LifeLedgerDeviceKeys.setLockdownKey(lk, enc.kdf_salt, res.locked_at || "");
          } else if (window.LifeLedgerDeviceKeys) {
            await window.LifeLedgerDeviceKeys.clearLockdownKey();
          }
          await loadMeta();
          toast(`Lockdown engaged! Encrypted ${res.scrubbed_rows} rows (${res.size_kb} KB)${useAcct ? " • Linked to Online Account key" : ""}.`);
          bindLockdownUnlockForm();
        } catch (err) {
          toast(err.message, true);
          btn.disabled = false;
          btn.textContent = "🔒 Encrypt & Engage Lockdown";
        }
      };
    }

    // Dedicated Backups Tab Handlers
    const abForm = document.getElementById("auto-backup-form");
    if (abForm) {
      abForm.onsubmit = async (e) => {
        e.preventDefault();
        try {
          const f = formToObj(abForm);
          const enabled = Boolean(abForm.querySelector('[name="auto_backup_enabled"]').checked);
          const payload = {
            auto_backup_enabled: enabled ? "true" : "false",
            auto_backup_interval_hours: String(f.auto_backup_interval_hours || "24"),
            auto_backup_keep_count: String(f.auto_backup_keep_count || "10"),
            auto_backup_dir: String(f.auto_backup_dir || "").trim(),
          };
          state.meta.settings = await api("/api/settings", { method: "PUT", body: JSON.stringify(payload) });
          state.lastData.backups = await api("/api/backups");
          if (state.lastData.settingsBundle) state.lastData.settingsBundle.settings = state.meta.settings;
          toast("Auto-backup settings saved!");
          renderCurrentView();
        } catch (err) {
          toast(err.message, true);
        }
      };
    }

    const runBkBtn = document.getElementById("btn-run-backup-now");
    if (runBkBtn) {
      runBkBtn.onclick = async () => {
        runBkBtn.disabled = true;
        runBkBtn.textContent = "Backing up...";
        try {
          const res = await api("/api/backups/run", { method: "POST", body: JSON.stringify({ reason: "manual" }) });
          state.lastData.backups = await api("/api/backups");
          toast(res.status || "Backup saved!");
          renderCurrentView();
        } catch (err) {
          toast(err.message, true);
          runBkBtn.disabled = false;
          runBkBtn.textContent = "↻ Backup Now";
        }
      };
    }

    const refBkBtn = document.getElementById("btn-refresh-backups");
    if (refBkBtn) {
      refBkBtn.onclick = async () => {
        state.lastData.backups = await api("/api/backups");
        const cached = state.lastData.settingsBundle;
        if (cached) {
          document.getElementById("content").innerHTML = V.renderSettings(cached.settings, cached.rules, cached.budgets, state.meta.categories, cached.logs, cached.diag, state, cached.categoryObjs || []);
          bindSettingsEvents();
          bindDirectContentButtons();
        }
      };
    }

    document.querySelectorAll("[data-restore-local-backup]").forEach((btn) => {
      btn.onclick = async () => {
        const fname = btn.dataset.restoreLocalBackup;
        if (!confirm(`Restore backup "${fname}"? Current data will be replaced with this snapshot.`)) return;
        try {
          const res = await api(`/api/backups/restore/${encodeURIComponent(fname)}`, { method: "POST", body: "{}" });
          await loadMeta();
          toast(`Restored ${res.total_records || 0} records from ${fname}!`);
          renderCurrentView();
        } catch (err) {
          toast(err.message, true);
        }
      };
    });

    document.querySelectorAll("[data-del-local-backup]").forEach((btn) => {
      btn.onclick = async () => {
        const fname = btn.dataset.delLocalBackup;
        if (!confirm(`Delete backup "${fname}"?`)) return;
        try {
          await api(`/api/backups/${encodeURIComponent(fname)}`, { method: "DELETE" });
          state.lastData.backups = await api("/api/backups");
          toast(`Deleted ${fname}`);
          const cached = state.lastData.settingsBundle;
          if (cached) {
            document.getElementById("content").innerHTML = V.renderSettings(cached.settings, cached.rules, cached.budgets, state.meta.categories, cached.logs, cached.diag, state, cached.categoryObjs || []);
            bindSettingsEvents();
            bindDirectContentButtons();
          }
        } catch (err) {
          toast(err.message, true);
        }
      };
    });

    // Dedicated Updates Tab (GitHub main/Beta sync & commit rollback)
    // (rerenderSettingsCached is defined at module scope so Bank Sync / Plaid / Teller helpers can call it safely.)

    // Starter Category & Auto-Rule Packs (Clean / Basic / Advanced / Max)
    document.querySelectorAll("[data-cat-pack]").forEach((btn) => {
      btn.onclick = async () => {
        const pid = btn.dataset.catPack;
        if (!confirm(`Load the "${pid}" category & auto-rule pack?\n\nExisting categories and custom rules will be kept — only missing ones are added.`)) return;
        try {
          const res = await api("/api/system/apply-category-pack", { method: "POST", body: JSON.stringify({ pack_id: pid, replace: false }) });
          await loadMeta();
          const [rulesRes, catsRes] = await Promise.all([api("/api/rules"), api("/api/categories")]);
          if (state.lastData.settingsBundle) {
            state.lastData.settingsBundle.rules = rulesRes.rules || [];
            state.lastData.settingsBundle.categoryObjs = catsRes.categories || [];
          }
          toast(`Added ${res.added_categories} categories & ${res.added_rules} auto-rules!`);
          rerenderSettingsCached();
        } catch (err) {
          toast(err.message, true);
        }
      };
    });

    // Safe Menu Reordering (Settings groups + Main Sidebar items)
    document.querySelectorAll("[data-sg-move]").forEach((btn) => {
      btn.onclick = async () => {
        const [idxS, dirS] = btn.dataset.sgMove.split("|");
        const idx = Number(idxS), dir = Number(dirS);
        const rows = Array.from(document.querySelectorAll("#sg-order-list [data-sg-key]")).map((el) => el.dataset.sgKey);
        const swap = idx + dir;
        if (swap < 0 || swap >= rows.length) return;
        [rows[idx], rows[swap]] = [rows[swap], rows[idx]];
        const raw = JSON.stringify(rows);
        await api("/api/settings", { method: "PUT", body: JSON.stringify({ settings_group_order_json: raw }) });
        state.meta.settings.settings_group_order_json = raw;
        if (state.lastData.settingsBundle) state.lastData.settingsBundle.settings.settings_group_order_json = raw;
        rerenderSettingsCached();
      };
    });
    document.querySelectorAll("[data-sbo-move]").forEach((btn) => {
      btn.onclick = async () => {
        const [idxS, dirS] = btn.dataset.sboMove.split("|");
        const idx = Number(idxS), dir = Number(dirS);
        const rows = Array.from(document.querySelectorAll("#sb-order-list [data-sbo-key]")).map((el) => el.dataset.sboKey);
        const swap = idx + dir;
        if (swap < 0 || swap >= rows.length) return;
        [rows[idx], rows[swap]] = [rows[swap], rows[idx]];
        const raw = JSON.stringify({ items: rows });
        await api("/api/settings", { method: "PUT", body: JSON.stringify({ sidebar_order_json: raw }) });
        state.meta.settings.sidebar_order_json = raw;
        if (state.lastData.settingsBundle) state.lastData.settingsBundle.settings.sidebar_order_json = raw;
        applySidebarOrder(state.meta.settings);
        rerenderSettingsCached();
      };
    });
    const ordResetBtn = document.getElementById("btn-order-reset");
    if (ordResetBtn) {
      ordResetBtn.onclick = async () => {
        await api("/api/settings", { method: "PUT", body: JSON.stringify({ settings_group_order_json: "[]", sidebar_order_json: "{}" }) });
        state.meta.settings.settings_group_order_json = "[]";
        state.meta.settings.sidebar_order_json = "{}";
        if (state.lastData.settingsBundle) {
          state.lastData.settingsBundle.settings.settings_group_order_json = "[]";
          state.lastData.settingsBundle.settings.sidebar_order_json = "{}";
        }
        toast("Menu order reset! Refresh to restore original DOM order.");
        rerenderSettingsCached();
      };
    }

    const gitCheckBtn = document.getElementById("btn-git-check");
    const updPopupChk = document.getElementById("chk-update-popup");
    if (updPopupChk) {
      updPopupChk.onchange = async () => {
        const val = updPopupChk.checked ? "true" : "false";
        await api("/api/settings", { method: "PUT", body: JSON.stringify({ update_popup_enabled: val }) });
        state.meta.settings.update_popup_enabled = val;
        if (state.lastData.settingsBundle && state.lastData.settingsBundle.settings) {
          state.lastData.settingsBundle.settings.update_popup_enabled = val;
        }
        toast(updPopupChk.checked ? "Startup update pop-up enabled." : "Startup update pop-up disabled.");
      };
    }
    const autoUpd10mChk = document.getElementById("chk-auto-update-10m");
    if (autoUpd10mChk) {
      autoUpd10mChk.onchange = async () => {
        const val = autoUpd10mChk.checked ? "true" : "false";
        await api("/api/settings", { method: "PUT", body: JSON.stringify({ auto_update_check_10m: val }) });
        state.meta.settings.auto_update_check_10m = val;
        if (state.lastData.settingsBundle && state.lastData.settingsBundle.settings) {
          state.lastData.settingsBundle.settings.auto_update_check_10m = val;
        }
        scheduleAutoUpdateCheck10m();
        toast(autoUpd10mChk.checked ? "Auto-checking for updates every 10 minutes." : "10-minute auto update check disabled.");
      };
    }
    const devOpenHub = document.getElementById("btn-dev-open-hub");
    if (devOpenHub) {
      devOpenHub.onclick = () => openPersonalHubWindow(document.getElementById("dev-hub-url")?.value);
    }
    const getHubLinks = () => {
      try {
        const parsed = JSON.parse((state.meta.settings && state.meta.settings.personal_hub_links_json) || "[]");
        if (Array.isArray(parsed) && parsed.length) return parsed;
      } catch {}
      return [
        { label: "PizzaHouse Hub", url: "https://hub.pizzahouse.games", icon: "🌐" },
        { label: "MC World Map", url: "https://map.pizzahouse.games", icon: "🗺️" },
      ];
    };
    const saveHubLinks = async (links) => {
      const jsonStr = JSON.stringify(links);
      await api("/api/settings", { method: "PUT", body: JSON.stringify({ personal_hub_links_json: jsonStr }) });
      state.meta.settings.personal_hub_links_json = jsonStr;
      rerenderSettingsCached();
    };
    document.querySelectorAll("[data-hub-open]").forEach((b) => {
      b.onclick = () => openPersonalHubWindow(b.dataset.hubOpen);
    });
    document.querySelectorAll("[data-hub-del]").forEach((b) => {
      b.onclick = async () => {
        const idx = Number(b.dataset.hubDel);
        const list = getHubLinks().filter((_, i) => i !== idx);
        await saveHubLinks(list);
        toast("Removed hub link.");
      };
    });
    const devAddHubLink = document.getElementById("btn-dev-add-hub-link");
    if (devAddHubLink) {
      devAddHubLink.onclick = async () => {
        const icon = (document.getElementById("dev-hub-add-icon")?.value || "").trim() || "🗺️";
        const label = (document.getElementById("dev-hub-add-label")?.value || "").trim();
        const url = (document.getElementById("dev-hub-add-url")?.value || "").trim();
        if (!/^https?:\/\//i.test(url)) { toast("URL must start with https:// or http://", true); return; }
        const list = getHubLinks();
        list.push({ icon, label: label || url.replace(/^https?:\/\//i, ""), url });
        await saveHubLinks(list);
        toast("Added quick link ✓");
      };
    }
    const devSaveHub = document.getElementById("btn-dev-save-hub");
    if (devSaveHub) {
      devSaveHub.onclick = async () => {
        const url = (document.getElementById("dev-hub-url")?.value || "").trim() || "https://hub.pizzahouse.games";
        await api("/api/settings", { method: "PUT", body: JSON.stringify({ personal_hub_url: url }) });
        state.meta.settings.personal_hub_url = url;
        toast("Personal Hub URL saved!");
      };
    }
    const devHubSb = document.getElementById("chk-dev-hub-sidebar");
    if (devHubSb) {
      devHubSb.onchange = async () => {
        const val = devHubSb.checked ? "true" : "false";
        await api("/api/settings", { method: "PUT", body: JSON.stringify({ personal_hub_sidebar: val }) });
        state.meta.settings.personal_hub_sidebar = val;
        updatePersonalHubSidebar();
        toast(devHubSb.checked ? "Personal Hub added to sidebar." : "Personal Hub hidden from sidebar.");
      };
    }
    const devAngerChk = document.getElementById("chk-dev-anger-enabled");
    if (devAngerChk) {
      devAngerChk.onchange = async () => {
        const val = devAngerChk.checked ? "true" : "false";
        await api("/api/settings", { method: "PUT", body: JSON.stringify({ anger_mgmt_enabled: val }) });
        state.meta.settings.anger_mgmt_enabled = val;
        if (state.lastData.settingsBundle && state.lastData.settingsBundle.settings) state.lastData.settingsBundle.settings.anger_mgmt_enabled = val;
        updateDevTabsSidebar();
        toast(devAngerChk.checked ? "Anger Management tab enabled!" : "Anger Management tab disabled.");
        rerenderSettingsCached();
      };
    }
    const devHunterChk = document.getElementById("chk-dev-hunter-enabled");
    if (devHunterChk) {
      devHunterChk.onchange = async () => {
        const val = devHunterChk.checked ? "true" : "false";
        await api("/api/settings", { method: "PUT", body: JSON.stringify({ hunter_tracker_enabled: val }) });
        state.meta.settings.hunter_tracker_enabled = val;
        if (state.lastData.settingsBundle && state.lastData.settingsBundle.settings) state.lastData.settingsBundle.settings.hunter_tracker_enabled = val;
        toast(devHunterChk.checked ? "Hunter Tracker tab enabled in sidebar!" : "Hunter Tracker disabled.");
        updateDevTabsSidebar();
        rerenderSettingsCached();
      };
    }
    const devPullSampleBtn = document.getElementById("btn-dev-pull-sample");
    const devLoadPacksBtn = document.getElementById("btn-dev-load-packs");
    if (devLoadPacksBtn) {
      devLoadPacksBtn.onclick = async () => {
        const host = document.getElementById("dev-sample-packs-host");
        devLoadPacksBtn.disabled = true;
        devLoadPacksBtn.textContent = "Fetching…";
        try {
          const data = await api("/api/dev/sample-packs");
          const packs = data.packs || [];
          host.innerHTML = packs.map((p) => `
            <div class="card" style="padding:10px 12px;margin:0;display:flex;flex-direction:column;gap:5px">
              <div style="display:flex;justify-content:space-between;align-items:center;gap:6px"><strong>${esc(p.icon)} ${esc(p.name)}</strong><span class="badge badge-neutral">${esc(p.recommended_mode)}</span></div>
              <div class="muted" style="font-size:11px;line-height:1.35">${esc(p.description)}</div>
              <button type="button" class="btn btn-ghost btn-sm" data-apply-pack="${esc(p.id)}" data-pack-name="${esc(p.name)}">Load Pack (${esc(data.source || "github")})</button>
            </div>`).join("");
          host.querySelectorAll("[data-apply-pack]").forEach((btn) => {
            btn.onclick = async () => {
              if (!confirm(`Load "${btn.dataset.packName}" sample pack? A safety backup will be taken first.`)) return;
              btn.disabled = true;
              btn.textContent = "Loading…";
              try {
                const res = await api("/api/dev/sample-packs/apply", { method: "POST", body: JSON.stringify({ pack_id: btn.dataset.applyPack }) });
                toast(res.message || "Sample pack loaded!");
              } catch (e) {
                toast("Pack failed: " + e.message, true);
              } finally {
                btn.disabled = false;
                btn.textContent = "Load Pack";
              }
            };
          });
        } catch (err) {
          host.innerHTML = `<div class="muted" style="font-size:12px">Could not fetch sample packs: ${esc(err.message)}</div>`;
        } finally {
          devLoadPacksBtn.disabled = false;
          devLoadPacksBtn.textContent = "⬇ Load Packs from GitHub";
        }
      };
    }
    if (devPullSampleBtn) {
      devPullSampleBtn.onclick = async () => {
        devPullSampleBtn.disabled = true;
        const orig = devPullSampleBtn.textContent;
        devPullSampleBtn.textContent = "Pulling from repo…";
        try {
          const res = await api("/api/dev/pull-sample-data", { method: "POST", body: "{}" });
          toast(res.message || "Sample data pulled from repo!");
          const diag = await api("/api/system/diagnostics").catch(() => null);
          if (diag && state.lastData.settingsBundle) state.lastData.settingsBundle.diag = diag;
          rerenderSettingsCached();
        } catch (err) {
          toast(`Pull failed: ${err.message}`, true);
        } finally {
          devPullSampleBtn.disabled = false;
          devPullSampleBtn.textContent = orig;
        }
      };
    }
    const devFreshBtn = document.getElementById("btn-dev-fresh-install");
    if (devFreshBtn) {
      devFreshBtn.onclick = () => {
        const hasSample = !(state.lastData.settingsBundle && state.lastData.settingsBundle.diag && state.lastData.settingsBundle.diag.has_sample_data === false);
        const html = `
          <form id="dev-fresh-form" style="display:flex;flex-direction:column;gap:12px">
            <div class="vault-security-banner danger" style="margin-top:0">
              <span>⚠️</span>
              <div><strong>Reset to Fresh Install?</strong><br/>This replaces all current accounts, transactions, logs, notes, and settings with the default fresh-install sample dataset (pulled from <code>github.com/dylabp/Finance_Manager</code>).</div>
            </div>
            <label class="checkbox-row" style="font-size:12.5px"><input type="checkbox" name="create_backup" checked /> <span>Create an automatic safety backup before wiping (recommended)</span></label>
            <label class="checkbox-row" style="font-size:12.5px"><input type="checkbox" name="pull_from_repo" ${hasSample ? "" : "checked"} /> <span>Re-pull fresh <code>sample_data/seed.py</code> from GitHub repo (falls back to local/git if offline)</span></label>
            <label class="checkbox-row" style="font-size:12.5px"><input type="checkbox" name="clear_sync" /> <span>Also disconnect local Sync session &amp; clear browser <code>localStorage</code></span></label>
            <div class="form-field">
              <label>Type <code>FRESH_INSTALL</code> to confirm:</label>
              <input name="confirm" placeholder="FRESH_INSTALL" required autocomplete="off" />
            </div>
            <div style="display:flex;justify-content:flex-end;gap:8px">
              <button type="button" class="btn btn-ghost btn-sm" id="fi-cancel">Cancel</button>
              <button type="submit" class="btn btn-danger btn-sm">♻️ Reset to Fresh Install</button>
            </div>
          </form>
        `;
        openModal("Reset to Fresh Install (Sample Data)", html, false);
        document.getElementById("fi-cancel").onclick = closeModal;
        document.getElementById("dev-fresh-form").onsubmit = async (e) => {
          e.preventDefault();
          const f = formToObj(e.target);
          if (f.confirm !== "FRESH_INSTALL") {
            toast("Please type FRESH_INSTALL exactly.", true);
            return;
          }
          const btn = e.target.querySelector("button[type='submit']");
          btn.disabled = true;
          btn.textContent = "Resetting…";
          try {
            const res = await api("/api/dev/fresh-install", {
              method: "POST",
              body: JSON.stringify({
                confirm: "FRESH_INSTALL",
                create_backup: Boolean(e.target.create_backup.checked),
                pull_from_repo: Boolean(e.target.pull_from_repo.checked),
                clear_sync: Boolean(e.target.clear_sync.checked),
              }),
            });
            if (e.target.clear_sync.checked) {
              try { localStorage.clear(); } catch {}
              try { sessionStorage.clear(); } catch {}
            }
            closeModal();
            toast(`${res.message}${res.backup_file ? ` (backup: ${res.backup_file})` : ""}`);
            setTimeout(() => window.location.reload(), 650);
          } catch (err) {
            toast(`Reset failed: ${err.message}`, true);
            btn.disabled = false;
            btn.textContent = "♻️ Reset to Fresh Install";
          }
        };
      };
    }

    // ---- Storage & Sync Data Tab Handlers (v3.6.0) ----
    const storRefresh = document.getElementById("btn-stor-refresh");
    if (storRefresh) {
      storRefresh.onclick = async () => {
        storRefresh.disabled = true;
        storRefresh.textContent = "Scanning…";
        try {
          await loadStorageState({ includeSync: true, rerender: true });
          toast("Storage & Sync data refreshed!");
        } catch (err) { toast(err.message, true); }
      };
    }
    const doVacuum = async (btn) => {
      if (btn) btn.disabled = true;
      try {
        const res = await api("/api/storage/vacuum", { method: "POST", body: "{}" });
        toast(res.message || "Database compacted!");
        await loadStorageState({ includeSync: false, rerender: true });
      } catch (err) { toast(err.message, true); }
      finally { if (btn) btn.disabled = false; }
    };
    const storVac1 = document.getElementById("btn-stor-vacuum");
    if (storVac1) storVac1.onclick = () => doVacuum(storVac1);
    const storVac2 = document.getElementById("btn-stor-vacuum-2");
    if (storVac2) storVac2.onclick = () => doVacuum(storVac2);

    const storClearLog = document.getElementById("btn-stor-clear-log");
    if (storClearLog) storClearLog.onclick = async () => {
      if (!confirm("Clear the local server log file (data/pulse-finance.log)?")) return;
      try {
        const res = await api("/api/storage/truncate-log", { method: "POST", body: "{}" });
        toast(res.message || "Log cleared.");
        await loadStorageState({ includeSync: false, rerender: true });
      } catch (err) { toast(err.message, true); }
    };
    const storClearGarmin = document.getElementById("btn-stor-clear-garmin");
    if (storClearGarmin) storClearGarmin.onclick = async () => {
      if (!confirm("Delete cached Garmin session tokens? You'll need to sign in again next time you sync Garmin.")) return;
      try {
        const res = await api("/api/storage/clear-garmin-tokens", { method: "POST", body: "{}" });
        toast(res.message || "Garmin tokens cleared.");
        await loadStorageState({ includeSync: false, rerender: true });
      } catch (err) { toast(err.message, true); }
    };
    const storPullSample = document.getElementById("btn-stor-pull-sample");
    if (storPullSample) storPullSample.onclick = async () => {
      storPullSample.disabled = true;
      try {
        const res = await api("/api/dev/pull-sample-data", { method: "POST", body: "{}" });
        toast(res.message || "Sample data pulled!");
        await loadStorageState({ includeSync: false, rerender: true });
      } catch (err) { toast(err.message, true); }
      finally { storPullSample.disabled = false; }
    };
    const storDelSample = document.getElementById("btn-stor-del-sample");
    if (storDelSample) storDelSample.onclick = () => {
      const alt = document.getElementById("btn-delete-sample-data");
      if (alt) { alt.click(); return; }
      const html = `
        <form id="stor-del-sample-form" style="display:flex;flex-direction:column;gap:12px">
          <div class="vault-security-banner warn" style="margin-top:0"><span>⚠️</span><div>Permanently deletes <code>sample_data/</code> from disk. Your real data is untouched, and you can pull it back anytime from Developer Mode.</div></div>
          <div class="form-field"><label>Type <code>DELETE_SAMPLE_DATA</code> to confirm:</label><input name="confirm" required autocomplete="off" placeholder="DELETE_SAMPLE_DATA" /></div>
          <div style="display:flex;justify-content:flex-end;gap:8px"><button type="button" class="btn btn-ghost btn-sm" id="sds-cancel">Cancel</button><button type="submit" class="btn btn-danger btn-sm">Delete Folder</button></div>
        </form>`;
      openModal("Delete sample_data/", html, false);
      document.getElementById("sds-cancel").onclick = closeModal;
      document.getElementById("stor-del-sample-form").onsubmit = async (e) => {
        e.preventDefault();
        const f = formToObj(e.target);
        if (f.confirm !== "DELETE_SAMPLE_DATA") return toast("Type DELETE_SAMPLE_DATA exactly.", true);
        try {
          const res = await api("/api/system/delete-sample-data", { method: "POST", body: JSON.stringify({ confirm: "DELETE_SAMPLE_DATA" }) });
          closeModal();
          toast(res.message || "sample_data/ deleted.");
          await loadStorageState({ includeSync: false, rerender: true });
        } catch (err) { toast(err.message, true); }
      };
    };
    const storBackupNow = document.getElementById("btn-stor-backup-now");
    if (storBackupNow) storBackupNow.onclick = async () => {
      storBackupNow.disabled = true;
      try {
        const res = await api("/api/backups/run", { method: "POST", body: JSON.stringify({ reason: "manual-storage" }) });
        toast(res.filename ? `Created ${res.filename}` : "Backup created!");
        await loadStorageState({ includeSync: false, rerender: true });
      } catch (err) { toast(err.message, true); }
      finally { storBackupNow.disabled = false; }
    };
    const storPruneBackups = document.getElementById("btn-stor-prune-backups");
    if (storPruneBackups) storPruneBackups.onclick = async () => {
      if (!confirm("Delete all older local backups and keep only the 3 most recent?")) return;
      try {
        const res = await api("/api/storage/delete-backups", { method: "POST", body: JSON.stringify({ confirm: "DELETE_BACKUPS", keep_latest: 3 }) });
        toast(res.message || "Pruned old backups.");
        await loadStorageState({ includeSync: false, rerender: true });
      } catch (err) { toast(err.message, true); }
    };
    const storDelAllBackups = document.getElementById("btn-stor-del-all-backups");
    if (storDelAllBackups) storDelAllBackups.onclick = async () => {
      if (!confirm("Permanently delete ALL local backup JSON files? Your live database stays untouched.")) return;
      try {
        const res = await api("/api/storage/delete-backups", { method: "POST", body: JSON.stringify({ confirm: "DELETE_BACKUPS", keep_latest: 0 }) });
        toast(res.message || "Deleted local backups.");
        await loadStorageState({ includeSync: false, rerender: true });
      } catch (err) { toast(err.message, true); }
    };
    document.querySelectorAll("[data-stor-del-backup]").forEach((btn) => {
      btn.onclick = async () => {
        const fn = btn.dataset.storDelBackup;
        if (!confirm(`Delete backup file "${fn}"?`)) return;
        try {
          await api(`/api/backups/${encodeURIComponent(fn)}`, { method: "DELETE" });
          toast(`Deleted ${fn}`);
          await loadStorageState({ includeSync: false, rerender: true });
        } catch (err) { toast(err.message, true); }
      };
    });
    document.querySelectorAll("[data-stor-del-icon]").forEach((btn) => {
      btn.onclick = async () => {
        const fn = btn.dataset.storDelIcon;
        if (!confirm(`Delete custom icon "${fn}"?`)) return;
        try {
          await api("/api/storage/delete-icon", { method: "POST", body: JSON.stringify({ filename: fn }) });
          toast(`Deleted icon ${fn}`);
          await loadStorageState({ includeSync: false, rerender: true });
        } catch (err) { toast(err.message, true); }
      };
    });
    const storTblSearch = document.getElementById("stor-table-search");
    if (storTblSearch) {
      storTblSearch.oninput = () => {
        state.storageTableSearch = storTblSearch.value;
        const pos = storTblSearch.selectionStart;
        rerenderSettingsCached();
        const el = document.getElementById("stor-table-search");
        if (el) { el.focus(); try { el.setSelectionRange(pos, pos); } catch {} }
      };
    }
    document.querySelectorAll("[data-stor-clear-table]").forEach((btn) => {
      btn.onclick = async () => {
        const tbl = btn.dataset.storClearTable;
        const typed = prompt(`Permanently clear ALL rows from SQLite table "${tbl}"?\n\nType ${tbl} to confirm:`);
        if (typed !== tbl) return;
        try {
          const res = await api("/api/storage/clear-table", { method: "POST", body: JSON.stringify({ table: tbl, confirm: tbl }) });
          toast(res.message || `Cleared ${tbl}.`);
          await loadStorageState({ includeSync: false, rerender: true });
        } catch (err) { toast(err.message, true); }
      };
    });
    document.querySelectorAll("[data-stor-del-ls]").forEach((btn) => {
      btn.onclick = async () => {
        const k = btn.dataset.storDelLs;
        if (!confirm(`Delete localStorage key "${k}"?`)) return;
        try { localStorage.removeItem(k); } catch {}
        state.lastData.browserStorage = await inspectBrowserStorage();
        rerenderSettingsCached();
        toast(`Removed "${k}".`);
      };
    });
    const storClearSs = document.getElementById("btn-stor-clear-ss");
    if (storClearSs) storClearSs.onclick = async () => {
      try { sessionStorage.clear(); } catch {}
      state.lastData.browserStorage = await inspectBrowserStorage();
      rerenderSettingsCached();
      toast("sessionStorage cleared.");
    };
    const storClearLs = document.getElementById("btn-stor-clear-ls");
    if (storClearLs) storClearLs.onclick = async () => {
      if (!confirm("Clear ALL browser localStorage keys for LifeLedger? (Local database data is NOT affected.)")) return;
      try { localStorage.clear(); } catch {}
      state.lastData.browserStorage = await inspectBrowserStorage();
      rerenderSettingsCached();
      toast("localStorage cleared.");
    };
    const storClearCaches = document.getElementById("btn-stor-clear-caches");
    if (storClearCaches) storClearCaches.onclick = async () => {
      if (!confirm("Delete all Service Worker offline shell caches? They will rebuild cleanly on next load.")) return;
      try {
        if (window.caches) {
          const keys = await caches.keys();
          await Promise.all(keys.map((k) => caches.delete(k)));
        }
      } catch {}
      state.lastData.browserStorage = await inspectBrowserStorage();
      rerenderSettingsCached();
      toast("Service Worker caches cleared.");
    };
    const storSyncRef = document.getElementById("btn-stor-sync-refresh");
    if (storSyncRef) storSyncRef.onclick = async () => {
      storSyncRef.disabled = true;
      try {
        await loadSyncState({ includeRemote: true, rerender: true });
        toast("Sync storage refreshed!");
      } catch (err) { toast(err.message, true); }
      finally { storSyncRef.disabled = false; }
    };
    document.querySelectorAll("[data-stor-dl-rev]").forEach((btn) => {
      btn.onclick = async () => {
        const rev = btn.dataset.storDlRev;
        try {
          const res = await syncRelay("GET", `/sync/v1/blobs/${encodeURIComponent(rev)}`);
          if (!res.ok) throw new Error((res.data && res.data.error) || `HTTP ${res.status}`);
          downloadJsonFile(`lifeledger-sync-rev-${rev}.encrypted.json`, res.data);
          toast(`Downloaded encrypted revision r${rev}.`);
        } catch (err) { toast(err.message, true); }
      };
    });
    document.querySelectorAll("[data-stor-dl-syncbak]").forEach((btn) => {
      btn.onclick = async () => {
        const bid = btn.dataset.storDlSyncbak;
        try {
          const res = await syncRelay("GET", `/sync/v1/backups/${encodeURIComponent(bid)}`);
          if (!res.ok) throw new Error((res.data && res.data.error) || `HTTP ${res.status}`);
          downloadJsonFile(`lifeledger-cloud-backup-${bid}.encrypted.json`, res.data);
          toast(`Downloaded encrypted cloud backup #${bid}.`);
        } catch (err) { toast(err.message, true); }
      };
    });
    document.querySelectorAll("[data-stor-del-syncbak]").forEach((btn) => {
      btn.onclick = async () => {
        const bid = btn.dataset.storDelSyncbak;
        if (!confirm(`Delete encrypted cloud backup #${bid} from the sync server?`)) return;
        try {
          const res = await syncRelay("DELETE", `/sync/v1/backups/${encodeURIComponent(bid)}`);
          if (!res.ok) throw new Error((res.data && res.data.error) || `HTTP ${res.status}`);
          await loadSyncState({ includeRemote: true, rerender: true });
          toast(`Deleted cloud backup #${bid}.`);
        } catch (err) { toast(err.message, true); }
      };
    });
    document.querySelectorAll("[data-stor-revoke-dev]").forEach((btn) => {
      btn.onclick = async () => {
        const sid = btn.dataset.storRevokeDev;
        if (!confirm("Revoke this device session on the sync server?")) return;
        try {
          const res = await syncRelay("POST", `/sync/v1/devices/${encodeURIComponent(sid)}/revoke`, {});
          if (!res.ok) throw new Error((res.data && res.data.error) || `HTTP ${res.status}`);
          await loadSyncState({ includeRemote: true, rerender: true });
          toast("Device session revoked.");
        } catch (err) { toast(err.message, true); }
      };
    });

    const devShutBtn = document.getElementById("btn-dev-shutdown");
    if (devShutBtn) {
      devShutBtn.onclick = async () => {
        if (!confirm("Shut down LifeLedger completely?\n\nThis stops the app window, local Python backend, and background server process. Your separate Life_Ledger_Server sync host and all data stay completely safe.")) return;
        devShutBtn.disabled = true;
        devShutBtn.textContent = "Shutting down...";
        try {
          await api("/api/system/shutdown", { method: "POST", body: "{}" });
        } catch {}
        document.body.innerHTML = `<div style="display:flex;flex-direction:column;align-items:center;justify-content:center;min-height:100vh;gap:10px;background:var(--bg);color:var(--text);font-family:system-ui,sans-serif">
          <div style="font-size:38px">⏻</div>
          <h2 style="margin:0">LifeLedger has shut down</h2>
          <p style="margin:0;color:#8fa0b2;font-size:13px">The local backend and server process have stopped cleanly. You can close this window.</p>
        </div>`;
        setTimeout(() => { try { window.close(); } catch {} }, 400);
      };
    }
    if (gitCheckBtn) {
      gitCheckBtn.onclick = async () => {
        gitCheckBtn.disabled = true;
        gitCheckBtn.textContent = "Checking GitHub...";
        try {
          state.lastData.gitStatus = await api("/api/updates/git-status?fetch=1");
          toast(state.lastData.gitStatus.fetch_error ? `Fetch issue: ${state.lastData.gitStatus.fetch_error}` : "Checked github.com/dylabp/Finance_Manager!");
          rerenderSettingsCached();
        } catch (err) {
          toast(err.message, true);
          gitCheckBtn.disabled = false;
          gitCheckBtn.textContent = "↻ Check for Updates";
        }
      };
    }

    const gitCleanBtn = document.getElementById("btn-git-clean");
    if (gitCleanBtn) {
      gitCleanBtn.onclick = async () => {
        if (!confirm("Reset local tracked code files to match git HEAD?\n\nThis clears false 'uncommitted edits' warnings caused by copying files over a git clone. Your data/ folder and database will NOT be touched, and an automatic safety backup runs first.")) return;
        gitCleanBtn.disabled = true;
        gitCleanBtn.textContent = "Resetting...";
        try {
          const res = await api("/api/updates/git-clean", { method: "POST", body: "{}" });
          toast(res.message || "Local code reset cleanly!");
          state.lastData.gitStatus = await api("/api/updates/git-status?fetch=1");
          rerenderSettingsCached();
        } catch (err) {
          toast(err.message, true);
          gitCleanBtn.disabled = false;
          gitCleanBtn.textContent = "🔄 Reset Local Code & Keep data/";
        }
      };
    }

    const depsRecheckBtn = document.getElementById("btn-deps-recheck");
    if (depsRecheckBtn) {
      depsRecheckBtn.onclick = async () => {
        depsRecheckBtn.disabled = true;
        depsRecheckBtn.textContent = "Checking…";
        try {
          state.lastData.systemDeps = await api("/api/system/dependencies");
          state.lastData.gitStatus = await api("/api/updates/git-status").catch(() => state.lastData.gitStatus);
          toast("Dependency status refreshed ✓");
          rerenderSettingsCached();
        } catch (err) { toast(err.message, true); }
      };
    }
    const depsAllBtn = document.getElementById("btn-deps-install-all");
    if (depsAllBtn) {
      depsAllBtn.onclick = async () => {
        const msgEl = document.getElementById("desk-deps-msg");
        depsAllBtn.disabled = true;
        depsAllBtn.textContent = "Installing…";
        if (msgEl) msgEl.textContent = "Installing missing dependencies… (may take 30–120 seconds)";
        try {
          const res = await api("/api/system/dependencies/install", { method: "POST", body: JSON.stringify({ target: "all" }) });
          if (res.status) state.lastData.systemDeps = res.status;
          state.lastData.gitStatus = await api("/api/updates/git-status").catch(() => state.lastData.gitStatus);
          toast(res.message || "Finished.", !res.ok);
          rerenderSettingsCached();
          const m2 = document.getElementById("desk-deps-msg");
          if (m2) m2.textContent = res.message || "";
        } catch (err) { toast(err.message, true); if (msgEl) msgEl.textContent = err.message; }
      };
    }
    document.querySelectorAll("[data-desk-dep-install]").forEach((btn) => {
      btn.onclick = async () => {
        const tgt = btn.dataset.deskDepInstall;
        const msgEl = document.getElementById("desk-deps-msg");
        btn.disabled = true;
        btn.textContent = "Installing…";
        if (msgEl) msgEl.textContent = `Installing ${tgt}…`;
        try {
          const res = await api("/api/system/dependencies/install", { method: "POST", body: JSON.stringify({ target: tgt }) });
          if (res.status) state.lastData.systemDeps = res.status;
          state.lastData.gitStatus = await api("/api/updates/git-status").catch(() => state.lastData.gitStatus);
          toast(res.message || "Finished.", !res.ok);
          rerenderSettingsCached();
          const m2 = document.getElementById("desk-deps-msg");
          if (m2) m2.textContent = res.message || "";
        } catch (err) { toast(err.message, true); }
      };
    });

    const gitInstallBtn = document.getElementById("btn-git-install");
    if (gitInstallBtn) {
      gitInstallBtn.onclick = async () => {
        const stEl = document.getElementById("git-install-status");
        gitInstallBtn.disabled = true;
        gitInstallBtn.textContent = "Installing Git via winget…";
        if (stEl) stEl.textContent = "Downloading and installing Git.Git (may take 30–90 seconds)…";
        try {
          const res = await api("/api/updates/install-git", { method: "POST", body: "{}" });
          toast(res.message || "Git install finished.", !res.ok);
          if (stEl) stEl.textContent = res.message || "";
          state.lastData.gitStatus = await api("/api/updates/git-status");
          if (state.lastData.gitStatus && state.lastData.gitStatus.git_available) rerenderSettingsCached();
        } catch (err) {
          toast(err.message, true);
          if (stEl) stEl.textContent = err.message;
        } finally {
          gitInstallBtn.disabled = false;
          gitInstallBtn.textContent = "⬇ Auto-Install Git (Windows)";
        }
      };
    }
    const gitRecheckBtn = document.getElementById("btn-git-recheck");
    if (gitRecheckBtn) {
      gitRecheckBtn.onclick = async () => {
        gitRecheckBtn.disabled = true;
        gitRecheckBtn.textContent = "Checking…";
        try {
          state.lastData.gitStatus = await api("/api/updates/git-status?fetch=1");
          rerenderSettingsCached();
          toast(state.lastData.gitStatus.git_available ? "Git CLI detected! ✓" : "Git CLI still not found — finish installing or restart LifeLedger.");
        } catch (err) { toast(err.message, true); }
        finally { gitRecheckBtn.disabled = false; gitRecheckBtn.textContent = "↻ Re-Check Git"; }
      };
    }

    // 1-Click Connect unzipped ZIP install to GitHub (Beta 2.1.C / ALPHA 2.3.A)
    document.querySelectorAll("[data-git-init]").forEach((btn) => {
      btn.onclick = async () => {
        const br = btn.dataset.gitInit;
        const isAlphaBr = br === "ALPHA" || br === "ALPHA-CROSSPLAT";
        const warnExtra = isAlphaBr
          ? "\n\n☢️ EXTREMELY UNSTABLE ALPHA WARNING: ALPHA (v2.6.0-alpha) contains experimental Live Mail, cross-platform & E2EE sync code and may break unexpectedly!"
          : br === "Beta"
          ? "\n\nNote: Beta is unstable and may contain work-in-progress features."
          : "";
        if (!confirm(`Connect this unzipped folder to GitHub (${br} branch)?${warnExtra}\n\nAn automatic safety backup runs first. Your data/ folder, databases & logs will NOT be touched.`)) return;
        const orig = btn.textContent;
        btn.disabled = true;
        btn.textContent = "Connecting...";
        try {
          const res = await api("/api/updates/git-init", { method: "POST", body: JSON.stringify({ branch: br, allow_beta: br === "Beta", allow_alpha: isAlphaBr }) });
          toast(res.message || "Connected to GitHub!");
          state.lastData.gitStatus = await api("/api/updates/git-status");
          rerenderSettingsCached();
          if (confirm(`${res.message}\n\nRestart the server now to load the synced code?`)) triggerServerRestart();
        } catch (err) {
          toast(err.message, true);
          btn.disabled = false;
          btn.textContent = orig;
        }
      };
    });

    // Direct Cloud GitHub ZIP Sync (works with or without git CLI)
    document.querySelectorAll("[data-gh-zip]").forEach((btn) => {
      btn.onclick = async () => {
        const br = btn.dataset.ghZip;
        const isAlphaBr = br === "ALPHA" || br === "ALPHA-CROSSPLAT";
        const warnExtra = isAlphaBr
          ? "\n\n☢️ EXTREMELY UNSTABLE ALPHA WARNING: ALPHA (v2.6.0-alpha) contains experimental Live Mail, cross-platform & E2EE sync code and may break unexpectedly!"
          : br === "Beta"
          ? "\n\nNote: Beta is unstable and may contain work-in-progress features."
          : "";
        if (!confirm(`Download & install the latest "${br}" branch directly from GitHub?${warnExtra}\n\nAn automatic safety backup runs first. Your data/ folder will NOT be touched.`)) return;
        const orig = btn.textContent;
        btn.disabled = true;
        btn.textContent = "Downloading...";
        try {
          const res = await api("/api/updates/github-zip-sync", { method: "POST", body: JSON.stringify({ branch: br, allow_beta: br === "Beta", allow_alpha: isAlphaBr }) });
          toast(res.message || "Updated from GitHub!");
          rerenderSettingsCached();
          if (confirm(`${res.message}\n\nRestart the server now to load the updated version?`)) triggerServerRestart();
        } catch (err) {
          toast(err.message, true);
          btn.disabled = false;
          btn.textContent = orig;
        }
      };
    });

    document.querySelectorAll("[data-git-pull]").forEach((btn) => {
      btn.onclick = async () => {
        const br = btn.dataset.gitPull;
        const isDirty = Boolean(state.lastData.gitStatus && state.lastData.gitStatus.dirty);
        if (!confirm(`Update "${br}" to the latest commit from GitHub?\n\n${isDirty ? "Local code differences detected — they will be reset to match GitHub.\n" : ""}An automatic safety backup will be saved first. Your data/ folder will NOT be touched.`)) return;
        btn.disabled = true;
        btn.textContent = "Updating...";
        try {
          const res = await api("/api/updates/git-pull", { method: "POST", body: JSON.stringify({ branch: br, force_clean: isDirty }) });
          toast(res.message || "Updated!");
          state.lastData.gitStatus = await api("/api/updates/git-status");
          rerenderSettingsCached();
          if (confirm(`${res.message}\n\nRestart the server now to apply updates?`)) triggerServerRestart();
        } catch (err) {
          toast(err.message, true);
          btn.disabled = false;
          btn.textContent = (br === "ALPHA" || br === "ALPHA-CROSSPLAT") ? "⬇ Update ALPHA" : `⬇ Update ${br}`;
        }
      };
    });

    document.querySelectorAll("[data-git-switch]").forEach((btn) => {
      btn.onclick = async () => {
        const br = btn.dataset.gitSwitch;
        const origLabel = btn.textContent;
        const isDirty = Boolean(state.lastData.gitStatus && state.lastData.gitStatus.dirty);
        const isAlphaBr = br === "ALPHA" || br === "ALPHA-CROSSPLAT";
        const msg = isAlphaBr
          ? `☢️ EXTREMELY UNSTABLE ALPHA WARNING\n\nYou are switching to ALPHA (v2.6.0-alpha), which contains experimental Live Mail, cross-platform & E2EE sync code that may break or change rapidly.\n\n${isDirty ? "Local code differences detected — they will be reset cleanly.\n" : ""}An automatic backup will be saved first and your data/ folder stays untouched. Switch to ALPHA?`
          : br === "Beta"
          ? `⚠️ UNSTABLE BETA WARNING\n\nYou are switching to the Beta branch, which may contain unfinished features or bugs.\n\n${isDirty ? "Local code differences detected — they will be reset cleanly.\n" : ""}An automatic backup will be saved first and your data/ folder stays untouched. Switch to Beta?`
          : `Switch to the stable "main" branch?\n\n${isDirty ? "Local code differences detected — they will be reset cleanly.\n" : ""}An automatic backup will be saved first and your data/ folder stays untouched.`;
        if (!confirm(msg)) return;
        btn.disabled = true;
        btn.textContent = `Switching to ${br}...`;
        try {
          const res = await api("/api/updates/git-switch", { method: "POST", body: JSON.stringify({ branch: br, allow_beta: br === "Beta", allow_alpha: isAlphaBr, force_clean: isDirty }) });
          toast(res.message || `Switched to ${br}`);
          state.lastData.gitStatus = await api("/api/updates/git-status");
          rerenderSettingsCached();
          if (confirm(`${res.message}\n\nRestart the server now?`)) triggerServerRestart();
        } catch (err) {
          toast(err.message, true);
          btn.disabled = false;
          btn.textContent = origLabel;
        }
      };
    });

    bindSyncSettingsEvents(rerenderSettingsCached);

    // Settings -> Mail tab bindings (v2.6.1-alpha)
    const msAddAcc = document.getElementById("btn-ms-add-acc");
    if (msAddAcc) msAddAcc.onclick = async () => { await refreshEmailStatus().catch(() => {}); openEmailAccountFormModal(null); };
    const msManAcc = document.getElementById("btn-ms-manage-acc");
    if (msManAcc) msManAcc.onclick = () => openEmailAccountsModal();
    const msClearRam = document.getElementById("btn-ms-clear-ram");
    const msClrLocal = document.getElementById("btn-ms-clear-local-mail");
    if (msClrLocal) {
      msClrLocal.onclick = async () => {
        if (!confirm("Delete all locally cached emails from SQLite? Your email provider inbox is untouched.")) return;
        const r = await api("/api/email/local-cache/clear", { method: "POST", body: "{}" });
        toast(`Cleared ${r.deleted || 0} cached email(s) from local DB.`);
      };
    }
    if (msClearRam) msClearRam.onclick = async () => {
      const r = await api("/api/email/cache/clear", { method: "POST", body: "{}" });
      toast(`Cleared ${r.cleared_entries || 0} cached entries from RAM.`);
      await refreshEmailStatus().catch(() => {});
      rerenderSettingsCached();
    };
    const msLockAll = document.getElementById("btn-ms-lock-all");
    if (msLockAll) msLockAll.onclick = async () => {
      await api("/api/email/session/lock", { method: "POST", body: "{}" });
      if (window.PulseMailCrypto) window.PulseMailCrypto.lock();
      state.email.messages = [];
      state.email.selectedMessage = null;
      toast("Mail locked & RAM wiped.");
      await refreshEmailStatus().catch(() => {});
      rerenderSettingsCached();
    };
    const msExportMail = document.getElementById("btn-ms-export-mail");
    if (msExportMail) msExportMail.onclick = async () => {
      await refreshEmailStatus().catch(() => {});
      openEmailExportModal();
    };
    document.querySelectorAll("[data-ms-layout-card]").forEach((card) => {
      card.onclick = () => {
        document.querySelectorAll("[data-ms-layout-card]").forEach((c) => c.classList.remove("active"));
        card.classList.add("active");
        const r = card.querySelector("input[type='radio']");
        if (r) r.checked = true;
      };
    });
    const msForm = document.getElementById("mail-settings-tab-form");
    if (msForm) {
      msForm.onsubmit = async (e) => {
        e.preventDefault();
        const fd = new FormData(msForm);
        const payload = {
          email_layout: String(fd.get("email_layout") || "3-pane"),
          email_sort: String(fd.get("email_sort") || "date_desc"),
          email_group_by: String(fd.get("email_group_by") || "none"),
          email_per_page: String(fd.get("email_per_page") || "40"),
          email_reader_theme: String(fd.get("email_reader_theme") || "light"),
          email_reader_zoom: String(fd.get("email_reader_zoom") || "100"),
          email_poll_mins: String(fd.get("email_poll_mins") || "0"),
          email_always_bcc: String(fd.get("email_always_bcc") || "").trim(),
          email_show_avatars: fd.get("email_show_avatars") ? "true" : "false",
          email_show_size: fd.get("email_show_size") ? "true" : "false",
          email_thread_grouping: fd.get("email_thread_grouping") ? "true" : "false",
          email_default_block_images: fd.get("email_auto_load_images") ? "false" : "true",
          email_allow_links: fd.get("email_allow_links") ? "true" : "false",
          email_mark_read_open: fd.get("email_mark_read_open") ? "true" : "false",
          email_notif_enabled: fd.get("email_notif_enabled") ? "true" : "false",
          email_warn_no_subject: fd.get("email_warn_no_subject") ? "true" : "false",
          email_shortcuts_enabled: fd.get("email_shortcuts_enabled") ? "true" : "false",
          mail_local_store: fd.get("mail_local_store") ? "true" : "false",
        };
        if (payload.email_notif_enabled === "true" && "Notification" in window && Notification.permission === "default") {
          try { await Notification.requestPermission(); } catch {}
        }
        await api("/api/settings", { method: "PUT", body: JSON.stringify(payload) });
        Object.assign(state.meta.settings, payload);
        if (state.lastData.settingsBundle && state.lastData.settingsBundle.settings) {
          Object.assign(state.lastData.settingsBundle.settings, payload);
        }
        // Apply immediately to live mail state
        state.email.layout = payload.email_layout;
        state.email.sort = payload.email_sort;
        state.email.groupBy = payload.email_group_by;
        state.email.limit = Number(payload.email_per_page) || 40;
        state.email.readerTheme = payload.email_reader_theme;
        state.email.readerZoom = Number(payload.email_reader_zoom) || 100;
        state.email.threadGrouping = payload.email_thread_grouping === "true";
        state.email.markReadOnOpen = payload.email_mark_read_open === "true";
        state.email.allowRemoteImages = payload.email_default_block_images === "false";
        scheduleEmailPoll();
        toast("Mail settings saved!");
      };
    }

    document.querySelectorAll("[data-git-rollback]").forEach((btn) => {
      btn.onclick = () => {
        const sha = btn.dataset.gitRollback;
        const shortSha = btn.dataset.gitShort || sha.slice(0, 7);
        const subject = btn.dataset.gitSubject || "";
        const isWarn = btn.dataset.gitWarn === "1";
        const isDirty = Boolean(state.lastData.gitStatus && state.lastData.gitStatus.dirty);
        const runRollback = async () => {
          btn.disabled = true;
          btn.textContent = "Rolling back...";
          try {
            const res = await api("/api/updates/git-checkout", { method: "POST", body: JSON.stringify({ sha, force_clean: isDirty }) });
            toast(res.message || `Backtracked to ${shortSha}`);
            state.lastData.gitStatus = await api("/api/updates/git-status");
            rerenderSettingsCached();
            if (confirm(`${res.message}\n\nRestart the server now?`)) triggerServerRestart();
          } catch (err) {
            toast(err.message, true);
            btn.disabled = false;
            btn.textContent = "↩ Rollback";
          }
        };
        if (isWarn) {
          const html = `
            <div style="display:flex;flex-direction:column;gap:14px">
              <div class="vault-security-banner danger" style="margin:0">
                <span style="font-size:20px">⚠️</span>
                <div>
                  <strong>Pre-1.23 Rollback Warning</strong><br/>
                  Backtracking to <strong><code>${esc(shortSha)}</code></strong> ${subject ? `(${esc(subject)})` : ""} may leave the built-in GitHub updater unstable or missing newer recovery fixes.
                </div>
              </div>
              <div style="font-size:13px;line-height:1.55;color:var(--text-secondary)">
                • To return to the newest version later, you may need to apply a <strong><code>lifeledger-portable.zip</code></strong> update from GitHub Releases or do a clean reinstall.<br/>
                • Your <strong><code>data/</code> folder, database, and backups remain completely safe</strong> (an automatic safety backup runs before rolling back).
                ${isDirty ? `<br/>• Local code edits were detected and will be reset cleanly.` : ""}
              </div>
              <div style="display:flex;justify-content:flex-end;gap:8px;flex-wrap:wrap">
                <button type="button" class="btn btn-ghost btn-sm" id="rb-warn-cancel">Cancel</button>
                <button type="button" class="btn btn-danger btn-sm" id="rb-warn-go">↩ Yes, Roll Back to ${esc(shortSha)}</button>
              </div>
            </div>
          `;
          openModal("Rollback Stability Warning", html, false);
          document.getElementById("rb-warn-cancel").onclick = closeModal;
          document.getElementById("rb-warn-go").onclick = () => { closeModal(); runRollback(); };
        } else {
          if (confirm(`Backtrack app code to commit ${shortSha}${subject ? ` (${subject})` : ""}?\n\n${isDirty ? "Local code differences detected — they will be reset cleanly.\n" : ""}An automatic safety backup will be saved first and your data/ folder stays untouched.`)) {
            runRollback();
          }
        }
      };
    });

    // Settings -> Icons uploader & delete (v2.0.C-beta)
    const upIconBtn = document.getElementById("btn-upload-custom-icon");
    const upIconInp = document.getElementById("custom-icon-upload-input");
    if (upIconBtn && upIconInp) {
      upIconBtn.onclick = () => upIconInp.click();
      upIconInp.onchange = async () => {
        const files = [...(upIconInp.files || [])];
        if (!files.length) return;
        let added = 0;
        for (const f of files) {
          if (f.size > 512 * 1024) {
            toast(`${f.name} is over 512 KB max size.`, true);
            continue;
          }
          const b64 = await new Promise((resolve, reject) => {
            const r = new FileReader();
            r.onload = () => resolve(r.result);
            r.onerror = reject;
            r.readAsDataURL(f);
          });
          try {
            await api("/api/icons/upload", { method: "POST", body: JSON.stringify({ filename: f.name, data_base64: b64 }) });
            added += 1;
          } catch (err) {
            toast(`${f.name}: ${err.message}`, true);
          }
        }
        upIconInp.value = "";
        if (added > 0) {
          const icRes = await api("/api/icons").catch(() => null);
          if (icRes) {
            state.lastData.customIcons = icRes.icons || [];
            state.lastData.customIconsDir = icRes.dir || "data/custom_icons";
          }
          rerenderSettingsCached();
          toast(`Uploaded ${added} custom icon${added === 1 ? "" : "s"}!`);
        }
      };
    }
    document.querySelectorAll("[data-del-custom-icon]").forEach((btn) => {
      btn.onclick = async () => {
        const fn = btn.dataset.delCustomIcon;
        if (!confirm(`Delete custom icon "${fn}"?`)) return;
        try {
          await api(`/api/icons/${encodeURIComponent(fn)}`, { method: "DELETE" });
          const icRes = await api("/api/icons").catch(() => null);
          if (icRes) state.lastData.customIcons = icRes.icons || [];
          rerenderSettingsCached();
          toast(`Deleted ${fn}`);
        } catch (err) { toast(err.message, true); }
      };
    });

    const FOCUS_META_JS = {
      "1": ["🔕", "Silent", "Badges only — no pop-ups or nudges."],
      "2": ["🌙", "Calm", "Essentials only (key reminders & Spark odo). Max once/day."],
      "3": ["⚖️", "Balanced", "Normal daily bills, assignments, reminders & check-in alerts."],
      "4": ["⚡", "Active", "Repeats unfinished alerts every 30 min during waking hours."],
      "5": ["🔥", "High Focus", "Most interactive — repeats every 15 min & starts check-in nudges early."],
    };
    document.querySelectorAll("[data-focus-lvl]").forEach((btn) => {
      btn.onclick = () => {
        const lvl = btn.dataset.focusLvl;
        const inp = document.getElementById("focus-lvl-input");
        if (inp) inp.value = lvl;
        document.querySelectorAll("[data-focus-lvl]").forEach((b) => b.classList.toggle("active", b.dataset.focusLvl === lvl));
        const fm = FOCUS_META_JS[lvl] || FOCUS_META_JS["3"];
        const prev = document.getElementById("focus-lvl-preview");
        if (prev) prev.innerHTML = `${fm[0]} <strong>Level ${lvl} — ${fm[1]}:</strong> ${fm[2]}`;
      };
    });

    const gigLogBtn = document.getElementById("btn-gig-log-now");
    if (gigLogBtn) gigLogBtn.onclick = () => openSparkModal();
    const saveGigList = async (list, presetName) => {
      const payload = { gig_platforms_json: JSON.stringify(list) };
      if (presetName !== undefined) payload.gig_active_preset = presetName;
      state.meta.settings = await api("/api/settings", { method: "PUT", body: JSON.stringify(payload) });
      if (state.lastData.settingsBundle) state.lastData.settingsBundle.settings = state.meta.settings;
      toast("Gig platform settings saved!");
      rerenderSettingsCached();
    };
    const GIG_PACK_MAP = {
      spark_only: ["spark"],
      food_delivery: ["doordash", "uber_eats", "grubhub"],
      grocery_delivery: ["spark", "instacart", "shipt"],
      rideshare: ["uber", "lyft"],
      multi_app: ["spark", "doordash", "instacart", "uber_eats", "stride"],
      none: [],
    };
    document.querySelectorAll("[data-gig-preset]").forEach((btn) => {
      btn.onclick = () => {
        const pid = btn.dataset.gigPreset;
        const allow = new Set(GIG_PACK_MAP[pid] || []);
        const next = getDesktopGigPlatforms().map((p) => ({ ...p, enabled: allow.has(p.id) }));
        saveGigList(next, pid).catch((err) => toast(err.message, true));
      };
    });
    const gigSaveBtn = document.getElementById("btn-gig-save");
    if (gigSaveBtn) {
      gigSaveBtn.onclick = () => {
        const next = getDesktopGigPlatforms().map((p) => ({ ...p }));
        document.querySelectorAll("[data-gig-idx]").forEach((el) => {
          const i = Number(el.dataset.gigIdx);
          if (!next[i]) return;
          if (el.dataset.gigCday !== undefined) {
            const d = Number(el.dataset.gigCday);
            const s = new Set((next[i].custom_days || []).map(Number));
            if (el.checked) s.add(d); else s.delete(d);
            next[i].custom_days = Array.from(s).sort((a, b) => a - b);
            return;
          }
          const f = el.dataset.gigField;
          if (!f) return;
          if (el.type === "checkbox") next[i][f] = el.checked;
          else if (f === "weekly_day") next[i][f] = Number(el.value || 0);
          else next[i][f] = el.value;
        });
        saveGigList(next, "custom").catch((err) => toast(err.message, true));
      };
    }
    document.querySelectorAll("[data-gig-field='schedule']").forEach((sel) => {
      sel.onchange = () => {
        const i = Number(sel.dataset.gigIdx);
        const next = getDesktopGigPlatforms().map((p) => ({ ...p }));
        if (next[i]) { next[i].schedule = sel.value; saveGigList(next, "custom").catch(() => {}); }
      };
    });
    document.querySelectorAll("[data-gig-del]").forEach((btn) => {
      btn.onclick = () => {
        const i = Number(btn.dataset.gigDel);
        const next = getDesktopGigPlatforms().filter((_, idx) => idx !== i);
        saveGigList(next, "custom").catch((err) => toast(err.message, true));
      };
    });
    const gigAddForm = document.getElementById("gig-add-custom-form");
    if (gigAddForm) {
      gigAddForm.onsubmit = (e) => {
        e.preventDefault();
        const f = formToObj(gigAddForm);
        const name = (f.name || "").trim();
        if (!name) return;
        const slug = name.toLowerCase().replace(/[^a-z0-9]+/g, "_").replace(/^_|_$/g, "").slice(0, 32) || ("custom_" + Date.now());
        const next = getDesktopGigPlatforms().map((p) => ({ ...p }));
        next.push({
          id: slug, name, emoji: (f.emoji || "🚚").trim() || "🚚", color: "#0ea5e9",
          enabled: true, schedule: f.schedule || "weekly", weekly_day: 0, custom_days: [0, 5, 6],
          reminder_time: f.reminder_time || "19:00",
          track_miles: true, track_pay: true, track_tips: true, track_hours: true, track_trips: true,
          is_custom: true,
        });
        saveGigList(next, "custom").catch((err) => toast(err.message, true));
      };
    }

    const notifForm = document.getElementById("notif-settings-form");
    if (notifForm) {
      notifForm.onsubmit = async (e) => {
        e.preventDefault();
        const els = e.target.elements;
        const payload = {
          notif_enabled: els.notif_enabled?.checked ? "true" : "false",
          focus_level: els.focus_level?.value || "3",
          notif_bills: els.notif_bills?.checked ? "true" : "false",
          notif_assignments: els.notif_assignments?.checked ? "true" : "false",
          notif_reminders: els.notif_reminders?.checked ? "true" : "false",
          notif_checkin: els.notif_checkin?.checked ? "true" : "false",
          notif_gig: els.notif_gig?.checked ? "true" : "false",
          notif_routines: els.notif_routines?.checked ? "true" : "false",
          notif_workouts: els.notif_workouts?.checked ? "true" : "false",
          notif_shopping: els.notif_shopping?.checked ? "true" : "false",
          notif_spark_odo: els.notif_spark_odo?.checked ? "true" : "false",
          notif_vehicles: els.notif_vehicles?.checked ? "true" : "false",
          notif_quiet_start: els.notif_quiet_start?.value || "22:00",
          notif_quiet_end: els.notif_quiet_end?.value || "07:30",
          notif_check_interval_mins: els.notif_check_interval_mins?.value || "30",
        };
        try {
          state.meta.settings = await api("/api/settings", { method: "PUT", body: JSON.stringify(payload) });
          if (state.lastData.settingsBundle) state.lastData.settingsBundle.settings = state.meta.settings;
          state.lastData.notifStatus = await api("/api/notifications/status").catch(() => state.lastData.notifStatus);
          toast("Notification settings saved!");
          rerenderSettingsCached();
        } catch (err) {
          toast(err.message, true);
        }
      };
    }

    const notifTestBtn = document.getElementById("btn-notif-test");
    if (notifTestBtn) {
      notifTestBtn.onclick = async () => {
        notifTestBtn.disabled = true;
        try {
          const res = await api("/api/notifications/test", { method: "POST", body: "{}" });
          state.lastData.notifStatus = await api("/api/notifications/status").catch(() => state.lastData.notifStatus);
          rerenderSettingsCached();
          if (res.ok) toast(`Test notification sent via ${res.method || "OS"}!`);
          else toast(res.error || `Notification logged (backend: ${res.method || "unavailable"}).`, true);
        } catch (err) {
          toast(err.message, true);
        } finally {
          notifTestBtn.disabled = false;
        }
      };
    }

    const notifCheckBtn = document.getElementById("btn-notif-check");
    if (notifCheckBtn) {
      notifCheckBtn.onclick = async () => {
        notifCheckBtn.disabled = true;
        try {
          const res = await api("/api/notifications/check-now", { method: "POST", body: "{}" });
          state.lastData.notifStatus = await api("/api/notifications/status").catch(() => state.lastData.notifStatus);
          rerenderSettingsCached();
          const sentCount = typeof res.sent === "number" ? res.sent : (Array.isArray(res.sent) ? res.sent.length : 0);
          toast(res.message || `Checked notifications — ${sentCount} alert${sentCount === 1 ? "" : "s"} sent.`);
        } catch (err) {
          toast(err.message, true);
        } finally {
          notifCheckBtn.disabled = false;
        }
      };
    }

    const autostartBtn = document.getElementById("btn-toggle-autostart");
    if (autostartBtn) {
      autostartBtn.onclick = async () => {
        const nextEnabled = autostartBtn.dataset.nextAutostart === "true";
        autostartBtn.disabled = true;
        try {
          const res = await api("/api/system/autostart", { method: "POST", body: JSON.stringify({ enabled: nextEnabled }) });
          state.lastData.notifStatus = await api("/api/notifications/status").catch(() => state.lastData.notifStatus);
          rerenderSettingsCached();
          toast(res.message || (nextEnabled ? "Background autostart enabled!" : "Background autostart disabled."));
        } catch (err) {
          toast(err.message, true);
        } finally {
          autostartBtn.disabled = false;
        }
      };
    }

    // Developer Mode Testing Lab controls
    // Themes & Layouts tab controls (v2.0.A-beta)
    const saveThemePrefs = async (patch, redrawCharts = false) => {
      Object.assign(state.meta.settings, patch);
      if (state.lastData.settingsBundle) state.lastData.settingsBundle.settings = state.meta.settings;
      applyThemeAndLayout(state.meta.settings);
      try {
        state.meta.settings = await api("/api/settings", { method: "PUT", body: JSON.stringify(patch) });
        if (state.lastData.settingsBundle) state.lastData.settingsBundle.settings = state.meta.settings;
        applyThemeAndLayout(state.meta.settings);
        if (redrawCharts) redrawCurrentCharts();
      } catch (err) {
        toast(err.message, true);
      }
    };

    document.querySelectorAll("[data-select-theme-mode]").forEach((btn) => {
      btn.onclick = async (ev) => {
        ev.stopPropagation();
        const [tid, mode] = btn.dataset.selectThemeMode.split(":");
        await saveThemePrefs({ theme: tid, theme_mode: mode }, true);
        rerenderSettingsCached();
        toast(`${getThemeDisplayName(tid)} — ${mode === "light" ? "Light" : "Dark"} mode`);
      };
    });

    document.querySelectorAll("[data-gallery-mode]").forEach((btn) => {
      btn.onclick = async () => {
        const mode = btn.dataset.galleryMode;
        const { theme } = resolveThemeAndMode(state.meta.settings.theme, state.meta.settings.theme_mode);
        const patch = { theme, theme_mode: mode };
        if (theme === "custom") {
          const isBgLight = _isLightHex(state.meta.settings.theme_custom_bg || "#0b0f14");
          if ((mode === "light" && !isBgLight) || (mode === "dark" && isBgLight)) {
            patch.theme_custom_bg = mode === "light" ? "#f4f6f9" : "#0b0f14";
            patch.theme_custom_surface = mode === "light" ? "#ffffff" : "#141a22";
            patch.theme_custom_text = mode === "light" ? "#0f1419" : "#f3f6fa";
            patch.theme_custom_border = mode === "light" ? "#d5dde7" : "#25303d";
          }
        }
        await saveThemePrefs(patch, true);
        rerenderSettingsCached();
        toast(`${getThemeDisplayName(theme)} — ${mode === "light" ? "Light" : "Dark"} mode`);
      };
    });

    document.querySelectorAll("[data-select-theme]").forEach((card) => {
      const activate = async () => {
        const tid = card.dataset.selectTheme;
        const cur = resolveThemeAndMode(state.meta.settings.theme, state.meta.settings.theme_mode);
        const nextMode = cur.theme === tid ? (cur.mode === "dark" ? "light" : "dark") : cur.mode;
        await saveThemePrefs({ theme: tid, theme_mode: nextMode }, true);
        rerenderSettingsCached();
        toast(`${getThemeDisplayName(tid)} — ${nextMode === "light" ? "Light" : "Dark"} mode`);
      };
      card.onclick = (ev) => {
        if (ev.target.closest("[data-select-theme-mode]")) return;
        activate();
      };
      card.onkeydown = (ev) => {
        if (ev.key === "Enter" || ev.key === " ") {
          if (ev.target.closest("[data-select-theme-mode]")) return;
          ev.preventDefault();
          activate();
        }
      };
    });

    const toggleAdvTheme = document.getElementById("btn-toggle-theme-adv");
    if (toggleAdvTheme) {
      toggleAdvTheme.onclick = () => {
        state.themeAdvancedOpen = !state.themeAdvancedOpen;
        rerenderSettingsCached();
      };
    }

    const applyCustomBtn = document.getElementById("btn-apply-custom-theme");
    if (applyCustomBtn) {
      applyCustomBtn.onclick = async () => {
        const patch = { theme: "custom" };
        document.querySelectorAll("[data-custom-hex]").forEach((inp) => {
          if (/^#[0-9a-f]{6}$/i.test(inp.value.trim())) patch[inp.dataset.customHex] = inp.value.trim();
        });
        await saveThemePrefs(patch, true);
        rerenderSettingsCached();
        toast("Custom theme palette activated!");
      };
    }

    const resetThemeBtn = document.getElementById("btn-reset-theme");
    if (resetThemeBtn) {
      resetThemeBtn.onclick = async () => {
        await saveThemePrefs({
          theme: "dark",
          theme_mode: "dark",
          theme_custom_bg: "#0b0f14",
          theme_custom_surface: "#141a22",
          theme_custom_text: "#f3f6fa",
          theme_custom_accent: "#00c805",
          theme_custom_danger: "#ff5000",
          theme_custom_border: "#25303d",
          theme_btn_shape: "pill",
          theme_card_radius: "14",
          theme_font_family: "system",
          theme_blur_strength: "16",
          theme_border_style: "subtle",
          theme_density: "normal",
        }, true);
        rerenderSettingsCached();
        toast("Theme & styling reset to defaults.");
      };
    }

    document.querySelectorAll("[data-custom-color]").forEach((inp) => {
      const key = inp.dataset.customColor;
      const hexInp = document.querySelector(`[data-custom-hex="${key}"]`);
      inp.oninput = () => {
        if (hexInp) hexInp.value = inp.value;
        state.meta.settings.theme = "custom";
        state.meta.settings[key] = inp.value;
        applyThemeAndLayout(state.meta.settings);
      };
      inp.onchange = () => saveThemePrefs({ theme: "custom", [key]: inp.value });
    });
    document.querySelectorAll("[data-custom-hex]").forEach((inp) => {
      const key = inp.dataset.customHex;
      const colInp = document.querySelector(`[data-custom-color="${key}"]`);
      inp.onchange = () => {
        let v = inp.value.trim();
        if (!v.startsWith("#")) v = "#" + v;
        if (/^#[0-9a-f]{6}$/i.test(v)) {
          inp.value = v;
          if (colInp) colInp.value = v;
          saveThemePrefs({ theme: "custom", [key]: v });
        } else {
          toast("Enter a valid 6-digit hex color like #00c805", true);
        }
      };
    });

    document.querySelectorAll("#content button[data-btn-shape]").forEach((btn) => {
      btn.onclick = async () => {
        await saveThemePrefs({ theme_btn_shape: btn.dataset.btnShape });
        rerenderSettingsCached();
      };
    });

    const rngRad = document.getElementById("rng-card-radius");
    if (rngRad) {
      rngRad.oninput = () => {
        const lbl = document.getElementById("lbl-card-radius");
        if (lbl) lbl.textContent = `${rngRad.value}px`;
        state.meta.settings.theme_card_radius = rngRad.value;
        applyThemeAndLayout(state.meta.settings);
      };
      rngRad.onchange = () => saveThemePrefs({ theme_card_radius: rngRad.value });
    }
    const rngBlur = document.getElementById("rng-ui-blur");
    if (rngBlur) {
      rngBlur.oninput = () => {
        const lbl = document.getElementById("lbl-ui-blur");
        if (lbl) lbl.textContent = `${rngBlur.value}px`;
        state.meta.settings.theme_blur_strength = rngBlur.value;
        applyThemeAndLayout(state.meta.settings);
      };
      rngBlur.onchange = () => saveThemePrefs({ theme_blur_strength: rngBlur.value });
    }
    const selFont = document.getElementById("sel-ui-font");
    if (selFont) selFont.onchange = () => saveThemePrefs({ theme_font_family: selFont.value });
    const selBorder = document.getElementById("sel-border-style");
    if (selBorder) selBorder.onchange = () => saveThemePrefs({ theme_border_style: selBorder.value });
    const selDens = document.getElementById("sel-ui-density");
    if (selDens) selDens.onchange = () => saveThemePrefs({ theme_density: selDens.value });

    document.querySelectorAll("[data-select-layout]").forEach((btn) => {
      btn.onclick = async () => {
        const lm = btn.dataset.selectLayout;
        state.simpleHome = false;
        await saveThemePrefs({ layout_mode: lm });
        rerenderSettingsCached();
        toast(`Layout switched to ${btn.querySelector("strong")?.textContent || lm}!`);
      };
    });
    const launchSimpleBtn = document.getElementById("btn-launch-simple-home");
    if (launchSimpleBtn) {
      launchSimpleBtn.onclick = async () => {
        state.simpleHome = true;
        await saveThemePrefs({ layout_mode: "simple" });
        updateChrome();
        toast("Simple Mode Home opened!");
      };
    }

    // Customize UI & Accessibility controls (v2.0.B-beta)
    const CLUTTER_PRESETS = {
      accessible: {
        mode: "simple",
        mode_show_simple: "true", mode_show_basic: "true", mode_show_advanced: "false", mode_show_analyst: "false",
        ui_show_mode_toggle: "true", ui_show_themes_btn: "false", ui_show_theme_cycle_btn: "false",
        ui_show_import_btn: "false", ui_show_add_btn: "true", ui_show_subtitle: "true",
        ui_show_nav_sections: "false", ui_show_nav_zones: "false", ui_show_footer_backup: "false", ui_show_footer_privacy: "false",
        ui_show_simple_greeting: "true", ui_font_scale: "115", ui_high_contrast_focus: "true",
        ui_reduce_motion: "true", ui_simple_hints: "true", ui_simple_hide_charts: "false", theme_density: "cozy",
      },
      minimal: {
        mode: "basic",
        mode_show_simple: "true", mode_show_basic: "true", mode_show_advanced: "false", mode_show_analyst: "false",
        ui_show_mode_toggle: "false", ui_show_themes_btn: "true", ui_show_theme_cycle_btn: "false",
        ui_show_import_btn: "false", ui_show_add_btn: "true", ui_show_subtitle: "false",
        ui_show_nav_sections: "false", ui_show_nav_zones: "false", ui_show_footer_backup: "false", ui_show_footer_privacy: "false",
        ui_show_simple_greeting: "false", ui_font_scale: "100", ui_high_contrast_focus: "false",
        ui_reduce_motion: "false", ui_simple_hints: "false", ui_simple_hide_charts: "false", theme_density: "normal",
      },
      balanced: {
        mode_show_simple: "true", mode_show_basic: "true", mode_show_advanced: "true", mode_show_analyst: "true",
        ui_show_mode_toggle: "true", ui_show_themes_btn: "true", ui_show_theme_cycle_btn: "true",
        ui_show_import_btn: "true", ui_show_add_btn: "true", ui_show_subtitle: "true",
        ui_show_nav_sections: "true", ui_show_nav_zones: "true", ui_show_footer_backup: "true", ui_show_footer_privacy: "true",
        ui_show_simple_greeting: "true", ui_font_scale: "100", ui_high_contrast_focus: "false",
        ui_reduce_motion: "false", ui_simple_hints: "true", ui_simple_hide_charts: "false", theme_density: "normal",
      },
      power: {
        mode: "analyst",
        mode_show_simple: "true", mode_show_basic: "true", mode_show_advanced: "true", mode_show_analyst: "true",
        ui_show_mode_toggle: "true", ui_show_themes_btn: "true", ui_show_theme_cycle_btn: "true",
        ui_show_import_btn: "true", ui_show_add_btn: "true", ui_show_subtitle: "true",
        ui_show_nav_sections: "true", ui_show_nav_zones: "true", ui_show_footer_backup: "true", ui_show_footer_privacy: "true",
        ui_show_simple_greeting: "true", ui_font_scale: "95", ui_high_contrast_focus: "false",
        ui_reduce_motion: "false", ui_simple_hints: "false", ui_simple_hide_charts: "false", theme_density: "compact",
      },
    };
    document.querySelectorAll("[data-clutter-preset]").forEach((btn) => {
      btn.onclick = async () => {
        const p = CLUTTER_PRESETS[btn.dataset.clutterPreset];
        if (!p) return;
        if (p.mode) state.mode = p.mode;
        await saveThemePrefs(p);
        updateChrome();
        rerenderSettingsCached();
        toast(`Applied "${btn.querySelector("strong")?.textContent || btn.dataset.clutterPreset}" preset!`);
      };
    });
    const resetCustBtn = document.getElementById("btn-reset-customize");
    if (resetCustBtn) {
      resetCustBtn.onclick = async () => {
        await saveThemePrefs(CLUTTER_PRESETS.balanced);
        updateChrome();
        rerenderSettingsCached();
        toast("UI customization reset to Balanced defaults.");
      };
    }
    // Sidebar Colors & Custom Labels editor (Beta 2.1.B)
    const sbGrid = document.getElementById("sb-cust-grid");
    if (sbGrid) {
      const collectSbMap = () => {
        const out = {};
        sbGrid.querySelectorAll("[data-sb-row]").forEach((row) => {
          const k = row.dataset.sbRow;
          const lbl = (row.querySelector("[data-sb-label]")?.value || "").trim();
          const stTxt = (row.querySelector("[data-sb-state]")?.textContent || "").trim();
          const color = /^#[0-9a-fA-F]{6}$/.test(stTxt) ? stTxt : "";
          if (lbl || color) {
            out[k] = {};
            if (lbl) out[k].label = lbl;
            if (color) out[k].color = color;
          }
        });
        return out;
      };
      const saveSbMap = async (mapObj, msg) => {
        const raw = JSON.stringify(mapObj);
        state.meta.settings.sidebar_custom_json = raw;
        if (state.lastData.settingsBundle) state.lastData.settingsBundle.settings.sidebar_custom_json = raw;
        applySidebarCustomStyling(state.meta.settings);
        try {
          await api("/api/settings", { method: "PUT", body: JSON.stringify({ sidebar_custom_json: raw }) });
          if (msg) toast(msg);
        } catch (err) {
          toast(err.message, true);
        }
      };
      sbGrid.querySelectorAll("[data-sb-color]").forEach((inp) => {
        inp.oninput = () => {
          const k = inp.dataset.sbColor;
          const row = sbGrid.querySelector(`[data-sb-row="${k}"]`);
          const st = sbGrid.querySelector(`[data-sb-state="${k}"]`);
          if (st) st.textContent = inp.value;
          if (row) row.style.borderLeft = `3px solid ${inp.value}`;
          state.meta.settings.sidebar_custom_json = JSON.stringify(collectSbMap());
          applySidebarCustomStyling(state.meta.settings);
        };
        inp.onchange = () => saveSbMap(collectSbMap(), "Sidebar color updated!");
      });
      sbGrid.querySelectorAll("[data-sb-swatch]").forEach((sw) => {
        sw.onclick = () => {
          const [k, col] = (sw.dataset.sbSwatch || "").split("|");
          const cInp = sbGrid.querySelector(`[data-sb-color="${k}"]`);
          const st = sbGrid.querySelector(`[data-sb-state="${k}"]`);
          const row = sbGrid.querySelector(`[data-sb-row="${k}"]`);
          if (cInp) cInp.value = col;
          if (st) st.textContent = col;
          if (row) row.style.borderLeft = `3px solid ${col}`;
          saveSbMap(collectSbMap(), "Sidebar color updated!");
        };
      });
      sbGrid.querySelectorAll("[data-sb-clear]").forEach((btn) => {
        btn.onclick = async () => {
          const k = btn.dataset.sbClear;
          const lInp = sbGrid.querySelector(`[data-sb-label="${k}"]`);
          const st = sbGrid.querySelector(`[data-sb-state="${k}"]`);
          const row = sbGrid.querySelector(`[data-sb-row="${k}"]`);
          if (lInp) lInp.value = "";
          if (st) st.textContent = "Default";
          if (row) row.style.borderLeft = "";
          await saveSbMap(collectSbMap(), "Reset button to default.");
        };
      });
      const saveAllBtn = document.getElementById("btn-sb-save-all");
      if (saveAllBtn) {
        saveAllBtn.onclick = () => saveSbMap(collectSbMap(), "Saved all sidebar colors & names!");
      }
      const resetAllBtn = document.getElementById("btn-sb-reset-all");
      if (resetAllBtn) {
        resetAllBtn.onclick = async () => {
          await saveSbMap({}, "Reset all sidebar buttons to defaults!");
          rerenderSettingsCached();
        };
      }
    }

    // ---- v3.4.0: Limitless Appearance Engine bindings ----
    const limSave = document.getElementById("btn-save-limitless");
    const sbWRng = document.getElementById("rng-sidebar-w");
    const opRng = document.getElementById("rng-card-opacity");
    if (sbWRng) sbWRng.oninput = () => {
      const l = document.getElementById("lbl-sidebar-w");
      if (l) l.textContent = `${sbWRng.value}px`;
      state.meta.settings.ui_sidebar_w = sbWRng.value;
      applyThemeAndLayout(state.meta.settings);
    };
    if (opRng) opRng.oninput = () => {
      const l = document.getElementById("lbl-card-opacity");
      if (l) l.textContent = `${opRng.value}%`;
      state.meta.settings.ui_card_opacity = opRng.value;
      applyThemeAndLayout(state.meta.settings);
    };
    if (limSave) limSave.onclick = async () => {
      const payload = {
        ui_content_max_w: document.getElementById("sel-max-w")?.value || "1420px",
        ui_sidebar_w: sbWRng?.value || "244",
        ui_shadow_style: document.getElementById("sel-shadow-style")?.value || "none",
        ui_card_opacity: opRng?.value || "100",
        ui_bg_image: document.getElementById("inp-bg-image")?.value || "",
        ui_custom_css: document.getElementById("txt-custom-css")?.value || "",
      };
      await saveThemePrefs(payload);
      toast("Saved Limitless Appearance styles ✨");
    };
    const limReset = document.getElementById("btn-reset-limitless");
    if (limReset) limReset.onclick = async () => {
      await saveThemePrefs({
        ui_content_max_w: "1420px", ui_sidebar_w: "244", ui_shadow_style: "none",
        ui_card_opacity: "100", ui_bg_image: "", ui_custom_css: "",
      });
      toast("Limitless styles reset to defaults.");
      rerenderSettingsCached();
    };
    const expTheme = document.getElementById("btn-export-theme");
    if (expTheme) expTheme.onclick = () => {
      const s = state.meta.settings || {};
      const keys = Object.keys(s).filter((k) => k.startsWith("theme_") || k.startsWith("ui_") || k === "theme" || k === "layout_mode" || k.startsWith("mode_show_"));
      const profile = { app: "LifeLedger", type: "theme_profile_v1", exported_at: new Date().toISOString(), settings: {} };
      keys.forEach((k) => { profile.settings[k] = s[k]; });
      const blob = new Blob([JSON.stringify(profile, null, 2)], { type: "application/json" });
      const a = document.createElement("a");
      a.href = URL.createObjectURL(blob);
      a.download = `lifeledger-theme-${(s.theme || "custom")}.json`;
      a.click();
      setTimeout(() => URL.revokeObjectURL(a.href), 1500);
      toast("Exported theme profile JSON ✓");
    };
    const impTheme = document.getElementById("inp-import-theme");
    if (impTheme) impTheme.onchange = async () => {
      const file = impTheme.files && impTheme.files[0];
      if (!file) return;
      try {
        const parsed = JSON.parse(await file.text());
        const cfg = (parsed && parsed.settings && typeof parsed.settings === "object") ? parsed.settings : parsed;
        const clean = {};
        Object.keys(cfg || {}).forEach((k) => {
          if (k.startsWith("theme_") || k.startsWith("ui_") || k === "theme" || k === "layout_mode" || k.startsWith("mode_show_")) {
            clean[k] = String(cfg[k] ?? "");
          }
        });
        if (!Object.keys(clean).length) throw new Error("No theme settings found in file.");
        await saveThemePrefs(clean);
        toast(`Imported ${Object.keys(clean).length} theme setting(s) ✨`);
        rerenderSettingsCached();
      } catch (err) {
        toast("Theme import failed: " + ((err && err.message) || err), true);
      } finally {
        impTheme.value = "";
      }
    };

    // ---- v3.5.0: Saved Custom Theme & Layout Libraries ----
    const THEME_KEYS = (k) => k.startsWith("theme_") || k.startsWith("ui_") || k === "theme" || k === "layout_mode" || k.startsWith("mode_show_");
    const getSavedThemes = () => { try { const a = JSON.parse(state.meta.settings.saved_custom_themes_json || "[]"); return Array.isArray(a) ? a : []; } catch { return []; } };
    const getSavedLayouts = () => { try { const a = JSON.parse(state.meta.settings.saved_custom_layouts_json || "[]"); return Array.isArray(a) ? a : []; } catch { return []; } };
    const btnSaveNamedTh = document.getElementById("btn-save-named-theme");
    if (btnSaveNamedTh) btnSaveNamedTh.onclick = async () => {
      const name = (document.getElementById("inp-save-theme-name")?.value || "").trim();
      if (!name) { toast("Enter a name for your custom theme.", true); return; }
      const snap = {};
      Object.keys(state.meta.settings || {}).forEach((k) => { if (THEME_KEYS(k)) snap[k] = state.meta.settings[k]; });
      const list = getSavedThemes();
      list.push({ name, settings: snap });
      await saveThemePrefs({ saved_custom_themes_json: JSON.stringify(list) });
      toast(`Saved custom theme "${name}" 🎨`);
      rerenderSettingsCached();
    };
    document.querySelectorAll("[data-load-custom-theme]").forEach((b) => {
      b.onclick = async () => {
        const item = getSavedThemes()[Number(b.dataset.loadCustomTheme)];
        if (!item || !item.settings) return;
        await saveThemePrefs(item.settings);
        toast(`Applied theme "${item.name}" ✨`);
        rerenderSettingsCached();
      };
    });
    document.querySelectorAll("[data-del-custom-theme]").forEach((b) => {
      b.onclick = async () => {
        const list = getSavedThemes().filter((_, i) => i !== Number(b.dataset.delCustomTheme));
        await saveThemePrefs({ saved_custom_themes_json: JSON.stringify(list) });
        toast("Deleted custom theme.");
        rerenderSettingsCached();
      };
    });
    const selLyCols = document.getElementById("sel-ly-cols");
    if (selLyCols) selLyCols.onchange = () => saveThemePrefs({ ui_grid_cols: selLyCols.value });
    const rngGap = document.getElementById("rng-ly-gap");
    if (rngGap) {
      rngGap.oninput = () => { const l = document.getElementById("lbl-ly-gap"); if (l) l.textContent = `${rngGap.value}px`; state.meta.settings.ui_card_gap = rngGap.value; applyThemeAndLayout(state.meta.settings); };
      rngGap.onchange = () => saveThemePrefs({ ui_card_gap: rngGap.value });
    }
    const rngPad = document.getElementById("rng-ly-pad");
    if (rngPad) {
      rngPad.oninput = () => { const l = document.getElementById("lbl-ly-pad"); if (l) l.textContent = `${rngPad.value}px`; state.meta.settings.ui_card_pad = rngPad.value; applyThemeAndLayout(state.meta.settings); };
      rngPad.onchange = () => saveThemePrefs({ ui_card_pad: rngPad.value });
    }
    const btnResetLy = document.getElementById("btn-reset-custom-layout");
    if (btnResetLy) btnResetLy.onclick = async () => {
      await saveThemePrefs({ ui_grid_cols: "auto", ui_card_gap: "16", ui_card_pad: "18" });
      toast("Layout overrides reset.");
      rerenderSettingsCached();
    };
    const btnSaveNamedLy = document.getElementById("btn-save-named-layout");
    if (btnSaveNamedLy) btnSaveNamedLy.onclick = async () => {
      const name = (document.getElementById("inp-save-layout-name")?.value || "").trim();
      if (!name) { toast("Enter a name for your custom layout.", true); return; }
      const snap = {
        layout_mode: state.meta.settings.layout_mode || "sidebar",
        ui_grid_cols: state.meta.settings.ui_grid_cols || "auto",
        ui_card_gap: state.meta.settings.ui_card_gap || "16",
        ui_card_pad: state.meta.settings.ui_card_pad || "18",
        ui_content_max_w: state.meta.settings.ui_content_max_w || "1420px",
        ui_sidebar_w: state.meta.settings.ui_sidebar_w || "244",
      };
      const list = getSavedLayouts();
      list.push({ name, settings: snap });
      await saveThemePrefs({ saved_custom_layouts_json: JSON.stringify(list) });
      toast(`Saved custom layout "${name}" 🧩`);
      rerenderSettingsCached();
    };
    document.querySelectorAll("[data-load-custom-layout]").forEach((b) => {
      b.onclick = async () => {
        const item = getSavedLayouts()[Number(b.dataset.loadCustomLayout)];
        if (!item || !item.settings) return;
        await saveThemePrefs(item.settings);
        toast(`Applied layout "${item.name}" 🧩`);
        rerenderSettingsCached();
      };
    });
    document.querySelectorAll("[data-del-custom-layout]").forEach((b) => {
      b.onclick = async () => {
        const list = getSavedLayouts().filter((_, i) => i !== Number(b.dataset.delCustomLayout));
        await saveThemePrefs({ saved_custom_layouts_json: JSON.stringify(list) });
        toast("Deleted custom layout.");
        rerenderSettingsCached();
      };
    });

    const custForm = document.getElementById("customize-ui-form");
    if (custForm) {
      custForm.querySelectorAll('input[type="checkbox"]').forEach((chk) => {
        chk.onchange = async () => {
          // Guard: prevent disabling ALL 4 depth modes
          if (chk.dataset.modeToggleKey && !chk.checked) {
            const others = [...custForm.querySelectorAll("input[data-mode-toggle-key]")].filter((c) => c !== chk && c.checked);
            if (!others.length) {
              chk.checked = true;
              toast("Keep at least one depth mode enabled!", true);
              return;
            }
          }
          await saveThemePrefs({ [chk.name]: chk.checked ? "true" : "false" });
          updateChrome();
          if (chk.dataset.modeToggleKey) rerenderSettingsCached();
        };
      });
      const scaleRng = document.getElementById("rng-font-scale");
      if (scaleRng) {
        scaleRng.oninput = () => {
          const lbl = document.getElementById("lbl-font-scale");
          if (lbl) lbl.textContent = `${scaleRng.value}%`;
          state.meta.settings.ui_font_scale = scaleRng.value;
          applyThemeAndLayout(state.meta.settings);
        };
        scaleRng.onchange = () => saveThemePrefs({ ui_font_scale: scaleRng.value });
      }
    }

    const devNotifTest = document.getElementById("btn-dev-notif-test");
    if (devNotifTest && notifTestBtn !== devNotifTest) {
      devNotifTest.onclick = async () => {
        devNotifTest.disabled = true;
        try {
          const res = await api("/api/notifications/test", { method: "POST", body: "{}" });
          state.lastData.notifStatus = await api("/api/notifications/status").catch(() => state.lastData.notifStatus);
          rerenderSettingsCached();
          if (res.ok) toast(`Test notification sent via ${res.method || "OS"}!`);
          else toast(res.error || `Notification logged (backend: ${res.method || "unavailable"}).`, true);
        } catch (err) { toast(err.message, true); }
        finally { devNotifTest.disabled = false; }
      };
    }
    const devNotifCheck = document.getElementById("btn-dev-notif-check");
    if (devNotifCheck) {
      devNotifCheck.onclick = async () => {
        devNotifCheck.disabled = true;
        try {
          const res = await api("/api/notifications/check-now", { method: "POST", body: "{}" });
          state.lastData.notifStatus = await api("/api/notifications/status").catch(() => state.lastData.notifStatus);
          rerenderSettingsCached();
          toast(`Scan complete — ${res.sent || 0} alert(s) sent (queued: ${res.queued_total || 0}).`);
        } catch (err) { toast(err.message, true); }
        finally { devNotifCheck.disabled = false; }
      };
    }
    const devNotifClear = document.getElementById("btn-dev-notif-clear");
    if (devNotifClear) {
      devNotifClear.onclick = async () => {
        try {
          const res = await api("/api/notifications/clear-dedup", { method: "POST", body: "{}" });
          toast(res.message || "Cleared today's dedup keys.");
        } catch (err) { toast(err.message, true); }
      };
    }
    const devAutoBtn = document.getElementById("btn-dev-autostart");
    if (devAutoBtn) {
      devAutoBtn.onclick = async () => {
        const nextEnabled = devAutoBtn.dataset.nextAutostart === "true";
        devAutoBtn.disabled = true;
        try {
          const res = await api("/api/system/autostart", { method: "POST", body: JSON.stringify({ enabled: nextEnabled }) });
          state.lastData.notifStatus = await api("/api/notifications/status").catch(() => state.lastData.notifStatus);
          rerenderSettingsCached();
          toast(res.message || (nextEnabled ? "Autostart enabled!" : "Autostart disabled."));
        } catch (err) { toast(err.message, true); }
        finally { devAutoBtn.disabled = false; }
      };
    }
    const devAllFields = document.getElementById("btn-dev-all-fields");
    if (devAllFields) {
      devAllFields.onclick = async () => {
        const nv = devAllFields.dataset.nextVal || "true";
        try {
          state.meta.settings = await api("/api/settings", { method: "PUT", body: JSON.stringify({ dev_show_all_form_fields: nv }) });
          if (state.lastData.settingsBundle) state.lastData.settingsBundle.settings = state.meta.settings;
          rerenderSettingsCached();
          toast(nv === "true" ? "Showing all form fields on every account & transaction type." : "Smart context-aware form fields restored.");
        } catch (err) { toast(err.message, true); }
      };
    }
    const devSyncOverwrite = document.getElementById("btn-dev-sync-overwrite");
    if (devSyncOverwrite) {
      devSyncOverwrite.onclick = async () => {
        const nv = devSyncOverwrite.dataset.nextVal || "true";
        try {
          state.meta.settings = await api("/api/settings", { method: "PUT", body: JSON.stringify({ dev_sync_allow_overwrite_manual: nv }) });
          if (state.lastData.settingsBundle) state.lastData.settingsBundle.settings = state.meta.settings;
          rerenderSettingsCached();
          toast(nv === "true" ? "Warning: Bank sync can now overwrite manual balance/transaction edits." : "Manual balance/transaction edits protected from bank sync 🔒.");
        } catch (err) { toast(err.message, true); }
      };
    }
    const devCreditToggle = document.getElementById("btn-dev-credit-helper");
    if (devCreditToggle) {
      devCreditToggle.onclick = async () => {
        const nv = devCreditToggle.dataset.nextVal || "true";
        try {
          state.meta.settings = await api("/api/settings", { method: "PUT", body: JSON.stringify({ dev_credit_sync_helper_enabled: nv }) });
          if (state.lastData.settingsBundle) state.lastData.settingsBundle.settings = state.meta.settings;
          rerenderSettingsCached();
          toast(nv === "true" ? "Credit Monitoring Helper enabled (Dev Beta)!" : "Credit Monitoring Helper hidden.");
        } catch (err) { toast(err.message, true); }
      };
    }
    const devCreditOpen = document.getElementById("btn-dev-credit-open");
    if (devCreditOpen) devCreditOpen.onclick = openCreditSyncHelperModal;
    const devEvBtn = document.getElementById("btn-dev-everything-tab");
    if (devEvBtn) {
      devEvBtn.onclick = async () => {
        const nv = devEvBtn.dataset.nextVal || "true";
        try {
          state.meta.settings = await api("/api/settings", { method: "PUT", body: JSON.stringify({ dev_everything_tab_enabled: nv }) });
          if (state.lastData.settingsBundle) state.lastData.settingsBundle.settings = state.meta.settings;
          updateChrome();
          rerenderSettingsCached();
          toast(nv === "true" ? "Everything Archive tab shown in sidebar." : "Everything Archive tab hidden (Developer Mode).");
        } catch (err) { toast(err.message, true); }
      };
    }
    const devAuto10Btn = document.getElementById("btn-dev-auto-upd-10m");
    if (devAuto10Btn) {
      devAuto10Btn.onclick = async () => {
        const nv = devAuto10Btn.dataset.nextVal || "true";
        try {
          state.meta.settings = await api("/api/settings", { method: "PUT", body: JSON.stringify({ auto_update_check_10m: nv }) });
          if (state.lastData.settingsBundle) state.lastData.settingsBundle.settings = state.meta.settings;
          scheduleAutoUpdateCheck10m();
          rerenderSettingsCached();
          toast(nv === "true" ? "Auto-checking for updates every 10 minutes." : "10-minute auto update check disabled.");
        } catch (err) { toast(err.message, true); }
      };
    }
    document.querySelectorAll("[data-goto-view]").forEach((b) => {
      b.onclick = () => { state.view = b.dataset.gotoView; renderCurrentView(); };
    });
    const devTaxFlash = document.getElementById("btn-dev-tax-flash");
    if (devTaxFlash) {
      devTaxFlash.onclick = async () => {
        const nv = devTaxFlash.dataset.nextVal || "true";
        try {
          state.meta.settings = await api("/api/settings", { method: "PUT", body: JSON.stringify({ tax_season_force_show: nv }) });
          if (state.lastData.settingsBundle) state.lastData.settingsBundle.settings = state.meta.settings;
          updateChrome();
          rerenderSettingsCached();
          toast(nv === "true" ? "Tax Season flash preview ON!" : "Tax Season flash preview OFF.");
        } catch (err) { toast(err.message, true); }
      };
    }
    const devResetBlink = document.getElementById("btn-dev-reset-blink");
    if (devResetBlink) {
      devResetBlink.onclick = async () => {
        try {
          const now = new Date();
          const localDay = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}-${String(now.getDate()).padStart(2, "0")}`;
          await api("/api/daily-checkin", { method: "POST", body: JSON.stringify({ date: localDay, blink_overridden: false }) });
          if (state.lastData.daily_checkin) state.lastData.daily_checkin.blink_overridden = false;
          state.meta = await api("/api/meta");
          updateChrome();
          toast("Today's Daily Check-In blink override reset!");
        } catch (err) { toast(err.message, true); }
      };
    }
    const devBackupBtn = document.getElementById("btn-dev-backup-now");
    if (devBackupBtn) {
      devBackupBtn.onclick = async () => {
        devBackupBtn.disabled = true;
        try {
          const res = await api("/api/backups/run", { method: "POST", body: JSON.stringify({ reason: "dev-test" }) });
          state.lastData.backups = await api("/api/backups").catch(() => state.lastData.backups);
          toast(res.filename ? `Backup created: ${res.filename}` : "Backup snapshot created!");
        } catch (err) { toast(err.message, true); }
        finally { devBackupBtn.disabled = false; }
      };
    }
    const devCopyDiag = document.getElementById("btn-dev-copy-diag");
    if (devCopyDiag) {
      devCopyDiag.onclick = async () => {
        try {
          const payload = JSON.stringify({
            diagnostics: (state.lastData.settingsBundle && state.lastData.settingsBundle.diag) || {},
            notifications: state.lastData.notifStatus || {},
            lockdown: state.lastData.lockdown || {},
            git: state.lastData.gitStatus || {},
            selfCheck: state.lastData.selfCheck || null,
          }, null, 2);
          await navigator.clipboard.writeText(payload);
          toast("Diagnostics JSON copied to clipboard!");
        } catch (err) { toast(`Copy failed: ${err.message}`, true); }
      };
    }
    const devHardReload = document.getElementById("btn-dev-hard-reload");
    if (devHardReload) {
      devHardReload.onclick = () => window.location.reload();
    }
    const devSelfCheck = document.getElementById("btn-dev-self-check");
    if (devSelfCheck) {
      devSelfCheck.onclick = async () => {
        devSelfCheck.disabled = true;
        devSelfCheck.textContent = "Running…";
        try {
          const res = await api("/api/system/self-check");
          state.lastData.selfCheck = res;
          rerenderSettingsCached();
          toast(`Self-check: ${res.passed}/${res.total} passed`, !res.ok);
        } catch (err) { toast(err.message, true); }
        finally { devSelfCheck.disabled = false; devSelfCheck.textContent = "▶ Run Self-Check"; }
      };
    }

    // Expanded Developer Mode tools: DB Inspector, Read-Only SQL, Files, Settings JSON, Re-Lock
    const devRelockBtn = document.getElementById("btn-dev-relock");
    if (devRelockBtn) {
      devRelockBtn.onclick = () => {
        state.devModeAcknowledged = false;
        state.settingsTab = "general";
        rerenderSettingsCached();
        toast("Developer Mode warning re-locked.");
      };
    }
    const devSettingsJson = document.getElementById("btn-dev-settings-json");
    if (devSettingsJson) {
      devSettingsJson.onclick = () => {
        const raw = JSON.stringify(state.meta.settings || {}, null, 2);
        openModal("Active Settings JSON", `<pre style="background:var(--bg);border:1px solid var(--border);border-radius:10px;padding:12px;font-family:var(--mono);font-size:11.5px;max-height:60vh;overflow:auto;white-space:pre-wrap">${esc(raw)}</pre>`, true);
      };
    }
    const devDbRef = document.getElementById("btn-dev-db-refresh");
    const devDbSel = document.getElementById("dev-db-table-select");
    const devDbOut = document.getElementById("dev-db-output");
    const devFilesOut = document.getElementById("dev-files-output");
    const loadDevTables = async () => {
      try {
        const res = await api("/api/dev/db-tables");
        state.lastData.devDbTables = res.tables || [];
        if (devDbSel) {
          devDbSel.innerHTML = (res.tables || []).map((t) => `<option value="${esc(t.name)}" ${(state.devDbTable || "accounts") === t.name ? "selected" : ""}>${esc(t.name)} (${t.rows} rows, ${t.cols} cols)</option>`).join("");
        }
        toast(`Loaded ${res.total_tables} tables (${res.total_rows} total rows)`);
      } catch (err) { toast(err.message, true); }
    };
    const browseDevTable = async (offset = 0) => {
      const tname = (devDbSel && devDbSel.value) || state.devDbTable || "accounts";
      state.devDbTable = tname;
      if (!devDbOut) return;
      devDbOut.innerHTML = `<div class="muted" style="font-size:12px">Loading ${esc(tname)}…</div>`;
      try {
        const res = await api(`/api/dev/db-table/${encodeURIComponent(tname)}?limit=25&offset=${offset}`);
        const cols = (res.columns || []).map((c) => c.name);
        const rows = res.rows || [];
        devDbOut.innerHTML = `
          <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;margin-bottom:8px;font-size:12px">
            <span><strong><code>${esc(res.table)}</code></strong> — showing ${rows.length ? offset + 1 : 0}–${offset + rows.length} of ${res.total} rows</span>
            <div style="display:flex;gap:6px">
              <button type="button" class="btn btn-ghost btn-sm" id="dev-db-prev" ${offset <= 0 ? "disabled" : ""}>‹ Prev</button>
              <button type="button" class="btn btn-ghost btn-sm" id="dev-db-next" ${offset + res.limit >= res.total ? "disabled" : ""}>Next ›</button>
            </div>
          </div>
          <div class="table-wrap" style="max-height:320px;overflow:auto;border:1px solid var(--border-subtle);border-radius:10px">
            <table>
              <thead><tr>${cols.map((c) => `<th>${esc(c)}</th>`).join("")}</tr></thead>
              <tbody>${rows.length ? rows.map((r) => `<tr>${cols.map((c) => `<td style="font-size:11.5px;max-width:240px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${esc(r[c] === null || r[c] === undefined ? "NULL" : String(r[c]))}</td>`).join("")}</tr>`).join("") : `<tr><td colspan="${cols.length}" class="muted">Table is empty.</td></tr>`}</tbody>
            </table>
          </div>
        `;
        const prev = document.getElementById("dev-db-prev");
        const next = document.getElementById("dev-db-next");
        if (prev) prev.onclick = () => browseDevTable(Math.max(0, offset - 25));
        if (next) next.onclick = () => browseDevTable(offset + 25);
      } catch (err) { devDbOut.innerHTML = `<div class="neg" style="font-size:12px">${esc(err.message)}</div>`; }
    };
    if (devDbRef) devDbRef.onclick = loadDevTables;
    if (devDbSel) devDbSel.onchange = () => { state.devDbTable = devDbSel.value; };
    const devDbBrowse = document.getElementById("btn-dev-db-browse");
    if (devDbBrowse) devDbBrowse.onclick = () => browseDevTable(0);
    const devDbSchema = document.getElementById("btn-dev-db-schema");
    if (devDbSchema && devDbOut) {
      devDbSchema.onclick = async () => {
        const tname = (devDbSel && devDbSel.value) || state.devDbTable || "accounts";
        state.devDbTable = tname;
        try {
          const res = await api(`/api/dev/db-table/${encodeURIComponent(tname)}?limit=1&offset=0`);
          devDbOut.innerHTML = `<div class="table-wrap"><table><thead><tr><th>CID</th><th>Column</th><th>Type</th><th>NotNull</th><th>Default</th><th>PK</th></tr></thead><tbody>${(res.columns || []).map((c) => `<tr><td class="num">${c.cid}</td><td><code>${esc(c.name)}</code></td><td>${esc(c.type || "")}</td><td>${c.notnull ? "YES" : "NO"}</td><td><code>${esc(c.dflt_value === null ? "—" : String(c.dflt_value))}</code></td><td>${c.pk ? "★" : ""}</td></tr>`).join("")}</tbody></table></div>`;
        } catch (err) { devDbOut.innerHTML = `<div class="neg">${esc(err.message)}</div>`; }
      };
    }
    const devSqlInp = document.getElementById("dev-sql-input");
    const devSqlOut = document.getElementById("dev-sql-output");
    const devSqlRun = document.getElementById("btn-dev-sql-run");
    document.querySelectorAll("[data-dev-sql-preset]").forEach((b) => {
      b.onclick = () => { if (devSqlInp) devSqlInp.value = b.dataset.devSqlPreset; };
    });
    if (devSqlRun && devSqlInp && devSqlOut) {
      devSqlRun.onclick = async () => {
        devSqlRun.disabled = true;
        try {
          const res = await api("/api/dev/sql", { method: "POST", body: JSON.stringify({ sql: devSqlInp.value }) });
          devSqlOut.innerHTML = `
            <div class="muted" style="font-size:11.5px;margin-bottom:6px">${res.row_count} row(s)${res.capped ? " (capped at 200)" : ""} • ${res.elapsed_ms} ms</div>
            <div class="table-wrap" style="max-height:280px;overflow:auto;border:1px solid var(--border-subtle);border-radius:10px">
              <table>
                <thead><tr>${(res.columns || []).map((c) => `<th>${esc(c)}</th>`).join("")}</tr></thead>
                <tbody>${(res.rows || []).map((r) => `<tr>${r.map((v) => `<td style="font-size:11.5px;max-width:240px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${esc(v === null || v === undefined ? "NULL" : String(v))}</td>`).join("")}</tr>`).join("")}</tbody>
              </table>
            </div>
          `;
        } catch (err) {
          devSqlOut.innerHTML = `<div class="neg" style="font-size:12px">${esc(err.message)}</div>`;
        } finally { devSqlRun.disabled = false; }
      };
    }
    const devFilesBtn = document.getElementById("btn-dev-files-refresh");
    if (devFilesBtn && devFilesOut) {
      devFilesBtn.onclick = async () => {
        try {
          const res = await api("/api/dev/important-files");
          state.lastData.devFiles = res.files || [];
          rerenderSettingsCached();
          toast("Important files refreshed!");
        } catch (err) { toast(err.message, true); }
      };
    }
    if (state.settingsTab === "developer" && !(state.lastData.devDbTables || []).length) {
      loadDevTables();
    }

    const resetSetBtn = document.getElementById("btn-reset-settings");
    if (resetSetBtn) {
      resetSetBtn.onclick = async () => {
        if (!confirm("Reset all preferences to defaults? Your accounts, transactions, notes, vehicles, school & goals will NOT be deleted.")) return;
        state.meta.settings = await api("/api/system/reset-settings", { method: "POST", body: "{}" });
        updateChrome();
        toast("Preferences reset to defaults!");
        renderCurrentView();
      };
    }

    const mkShortcutBtn = document.getElementById("btn-create-shortcut");
    if (mkShortcutBtn) {
      mkShortcutBtn.onclick = async () => {
        mkShortcutBtn.disabled = true;
        const orig = mkShortcutBtn.textContent;
        mkShortcutBtn.textContent = "Creating...";
        try {
          const res = await api("/api/system/create-shortcut", { method: "POST", body: "{}" });
          const where = (res.created || []).join(" • ");
          toast(`${res.message || "Desktop shortcut created!"}${where ? " (" + where + ")" : ""}`);
        } catch (err) {
          toast(`Shortcut error: ${err.message}`, true);
        } finally {
          mkShortcutBtn.disabled = false;
          mkShortcutBtn.textContent = orig;
        }
      };
    }

    const delSampleBtn = document.getElementById("btn-delete-sample-data");
    if (delSampleBtn) {
      delSampleBtn.onclick = () => {
        const html = `
          <form id="del-sample-form" style="display:flex;flex-direction:column;gap:12px">
            <div class="vault-security-banner warn" style="margin-top:0">
              <span>⚠️</span>
              <div>This permanently deletes the entire <code>sample_data/</code> folder from disk. Your real <code>data/</code> folder and records are <strong>NOT touched</strong>. Even if you delete <code>data/</code> later, the app will automatically rebuild a clean blank database template.</div>
            </div>
            <div class="form-field">
              <label>Type <code>DELETE_SAMPLE_DATA</code> to confirm:</label>
              <input name="confirm" placeholder="DELETE_SAMPLE_DATA" required autocomplete="off" />
            </div>
            <div style="display:flex;justify-content:flex-end;gap:8px">
              <button type="button" class="btn btn-ghost btn-sm" id="ds-cancel">Cancel</button>
              <button type="submit" class="btn btn-primary btn-sm" style="background:var(--red);border-color:var(--red)">Permanently Delete Folder</button>
            </div>
          </form>
        `;
        openModal("Permanently Delete sample_data/", html, false);
        document.getElementById("ds-cancel").onclick = closeModal;
        document.getElementById("del-sample-form").onsubmit = async (e) => {
          e.preventDefault();
          const f = formToObj(e.target);
          if (f.confirm !== "DELETE_SAMPLE_DATA") {
            toast("Please type DELETE_SAMPLE_DATA exactly.", true);
            return;
          }
          try {
            const res = await api("/api/system/delete-sample-data", {
              method: "POST",
              body: JSON.stringify({ confirm: "DELETE_SAMPLE_DATA" }),
            });
            closeModal();
            toast(res.message || "sample_data/ permanently deleted.");
            renderCurrentView();
          } catch (err) {
            toast(err.message, true);
          }
        };
      };
    }

    // Safe Drop-In ZIP Updater
    const updDz = document.getElementById("update-dropzone");
    const updInput = document.getElementById("update-zip-input");
    const handleZipUpdate = async (file) => {
      if (!file || !file.name.toLowerCase().endsWith(".zip")) {
        toast("Please select a .zip file (e.g. lifeledger-portable.zip)", true);
        return;
      }
      if (!confirm(`Install update from "${file.name}"?\n\nYour data/ folder, SQLite database, and logs will be KEPT SAFE and untouched.`)) {
        return;
      }
      toast("Applying update...");
      try {
        const reader = new FileReader();
        reader.onload = async () => {
          try {
            const res = await api("/api/system/update-from-zip", {
              method: "POST",
              body: JSON.stringify({ zip_base64: reader.result }),
            });
            toast(`Updated ${res.updated_count} files (protected ${res.skipped_protected.length} data files)!`);
            if (confirm(`Update complete (${res.updated_count} app files replaced; data/ untouched).\n\nRestart server now to load the new version?`)) {
              triggerServerRestart();
            } else {
              renderCurrentView();
            }
          } catch (err) {
            toast(`Update failed: ${err.message}`, true);
          }
        };
        reader.readAsDataURL(file);
      } catch (err) {
        toast(`Could not read zip: ${err.message}`, true);
      }
    };

    if (updDz && updInput) {
      updDz.onclick = () => updInput.click();
      updDz.ondragover = (e) => { e.preventDefault(); updDz.classList.add("dragover"); };
      updDz.ondragleave = () => updDz.classList.remove("dragover");
      updDz.ondrop = (e) => {
        e.preventDefault();
        updDz.classList.remove("dragover");
        if (e.dataTransfer.files[0]) handleZipUpdate(e.dataTransfer.files[0]);
      };
      updInput.onchange = () => {
        if (updInput.files[0]) handleZipUpdate(updInput.files[0]);
        updInput.value = "";
      };
    }
  }

  /* ---------- Zero-Knowledge Safe & Vault + Password Manager Controller ---------- */
  let _vaultLockTimer = null;
  let _vaultClipboardTimer = null;
  let _vaultActiveBlobUrls = [];

  function revokeVaultBlobs() {
    while (_vaultActiveBlobUrls.length) {
      try { URL.revokeObjectURL(_vaultActiveBlobUrls.pop()); } catch {}
    }
  }

  function vaultTouchTimer() {
    if (_vaultLockTimer) { clearTimeout(_vaultLockTimer); _vaultLockTimer = null; }
    const VC = window.PulseVaultCrypto;
    if (!VC || !VC.isUnlocked()) return;
    const mins = Number((state.vaultStatus && state.vaultStatus.config && state.vaultStatus.config.auto_lock_mins) ?? 15);
    if (mins > 0) {
      _vaultLockTimer = setTimeout(() => vaultLockNow(false), mins * 60 * 1000);
    }
  }

  function vaultLockNow(manual = true) {
    if (_vaultLockTimer) { clearTimeout(_vaultLockTimer); _vaultLockTimer = null; }
    if (window.PulseVaultCrypto) window.PulseVaultCrypto.lock();
    state.vaultSafeItems = [];
    state.vaultPwItems = [];
    state.pwRevealed = {};
    revokeVaultBlobs();
    toast(manual ? "Vault locked & key cleared from memory." : "Vault auto-locked after inactivity.");
    if (state.view === "safe_vault" || state.view === "passwords") {
      renderCurrentView();
    }
  }

  async function copyWithAutoClear(text, label, isSecret = false) {
    try {
      await navigator.clipboard.writeText(String(text));
    } catch {
      const ta = document.createElement("textarea");
      ta.value = String(text);
      document.body.appendChild(ta);
      ta.select();
      document.execCommand("copy");
      ta.remove();
    }
    if (isSecret) {
      if (_vaultClipboardTimer) clearTimeout(_vaultClipboardTimer);
      const sec = Number((state.meta && state.meta.settings && state.meta.settings.vault_clip_clear_sec) ?? 30);
      if (sec > 0) {
        toast(`${label} copied! Will attempt clipboard clear in ${sec}s.`);
        _vaultClipboardTimer = setTimeout(async () => {
          try { await navigator.clipboard.writeText(""); } catch {}
        }, sec * 1000);
      } else {
        toast(`${label} copied.`);
      }
    } else {
      toast(`${label} copied.`);
    }
  }

  async function vaultDecryptScope(scope) {
    const VC = window.PulseVaultCrypto;
    const res = await api(`/api/vault/items?scope=${encodeURIComponent(scope)}`);
    const out = [];
    for (const row of res.items || []) {
      try {
        const data = await VC.decryptJson(row.iv, row.ciphertext);
        out.push({ ...row, data });
      } catch {
        out.push({ ...row, data: { title: "⚠️ Unable to decrypt item", notes: "Ciphertext verification failed." } });
      }
    }
    return out;
  }

  function rerenderVaultCached() {
    const content = document.getElementById("content");
    if (!content) return;
    if (state.view === "safe_vault") {
      content.innerHTML = V.renderSafeVault(state.vaultStatus, state.vaultSafeItems, state);
    } else if (state.view === "passwords") {
      content.innerHTML = V.renderPasswords(state.vaultStatus, state.vaultPwItems, state);
    }
    bindVaultEvents();
    bindDirectContentButtons();
  }

  function confirmShortPinWarning(secret, label = "this lock") {
    const s = String(secret || "");
    const digitsOnly = /^\d+$/.test(s);
    if (s.length < 8 || (digitsOnly && s.length < 10)) {
      return window.confirm(
        `⚠ Short PIN / Weak Secret Warning (${s.length} chars)\n\n` +
        `You're setting a short ${digitsOnly ? "numeric PIN" : "passphrase"} for ${label}. ` +
        `Your data is still encrypted with AES-256-GCM, BUT anyone who copies your database or backup file could brute-force a short PIN offline.\n\n` +
        `Use a 10+ character passphrase (or link to your Online Account key) for strong protection. Continue with this short PIN anyway?`
      );
    }
    return true;
  }

  async function tryAutoUnlockVault(statusObj = null) {
    const VC = window.PulseVaultCrypto;
    const SC = window.PulseSyncCrypto;
    const DK = window.LifeLedgerDeviceKeys;
    if (!VC || !VC.isSupported() || VC.isUnlocked()) return false;
    try {
      const status = statusObj || await api("/api/vault/status");
      if (!status || !status.initialized || !status.config) return false;
      const cfg = status.config;
      if (cfg.secret_kind === "account_dek") {
        const handle = SC && SC.getRuntimeKey ? SC.getRuntimeKey() : null;
        if (handle && handle.dek && VC.unlockWithAccountKey) {
          await VC.unlockWithAccountKey(handle.dek, cfg);
          return true;
        }
        return false;
      }
      if (DK && DK.getVaultKey && VC.restoreWithKey) {
        const saved = await DK.getVaultKey();
        if (saved && saved.key && (!saved.kdf_salt || !cfg.kdf_salt || saved.kdf_salt === cfg.kdf_salt)) {
          await VC.restoreWithKey(saved.key, cfg);
          return true;
        }
      }
    } catch {}
    return false;
  }

  async function tryAutoUnlockMail() {
    const MC = window.PulseMailCrypto;
    const SC = window.PulseSyncCrypto;
    const DK = window.LifeLedgerDeviceKeys;
    if (!MC) return false;
    try {
      const data = await api("/api/email/accounts");
      const accs = (data && data.accounts) || [];
      if (!accs.length) return false;
      const acctHandle = SC && SC.getRuntimeKey ? SC.getRuntimeKey() : null;
      const savedKeys = DK && DK.getMailKeys ? await DK.getMailKeys() : {};
      const creds = [];
      for (const a of accs) {
        if (a.unlocked || !a.has_saved_creds) continue;
        try {
          const isLinked = MC.isAccountLinked ? MC.isAccountLinked(a) : (a.cred_enc_mode === "account_dek" || String(a.cred_salt || "").startsWith("account_dek:"));
          if (isLinked && acctHandle && acctHandle.dek && MC.decryptSecretWithAccountKey) {
            const plain = await MC.decryptSecretWithAccountKey(a, acctHandle.dek);
            creds.push({ account_id: a.id, password: plain });
          } else if (!isLinked && a.cred_salt && savedKeys[a.cred_salt] && savedKeys[a.cred_salt].key && MC.decryptSecretWithKey) {
            const plain = await MC.decryptSecretWithKey(a, savedKeys[a.cred_salt].key);
            MC.setSessionSaltKey(a.cred_salt, savedKeys[a.cred_salt].key);
            creds.push({ account_id: a.id, password: plain });
          }
        } catch {}
      }
      if (!creds.length) return false;
      await api("/api/email/session/unlock", { method: "POST", body: JSON.stringify({ credentials: creds }) });
      return true;
    } catch {
      return false;
    }
  }

  async function loadVaultView(viewName, content) {
    const status = await api("/api/vault/status");
    state.vaultStatus = status;
    const VC = window.PulseVaultCrypto;
    if (VC && VC.isSupported() && status.initialized && !VC.isUnlocked()) {
      await tryAutoUnlockVault(status);
    }
    if (VC && VC.isSupported() && status.initialized && VC.isUnlocked()) {
      vaultTouchTimer();
      const scope = viewName === "passwords" ? "password" : "safe";
      const items = await vaultDecryptScope(scope);
      if (scope === "password") state.vaultPwItems = items;
      else state.vaultSafeItems = items;
    }
    if (viewName === "passwords") {
      content.innerHTML = V.renderPasswords(status, state.vaultPwItems, state);
    } else {
      content.innerHTML = V.renderSafeVault(status, state.vaultSafeItems, state);
    }
    bindVaultEvents();
  }

  function updateStrengthUi(secret, meterId, feedbackId) {
    const VC = window.PulseVaultCrypto;
    const meter = document.getElementById(meterId);
    const fb = document.getElementById(feedbackId);
    if (!VC || !meter || !fb) return;
    if (!secret) {
      meter.style.width = "0%";
      fb.textContent = "Enter a passphrase or PIN to see its strength.";
      fb.className = "muted";
      return;
    }
    const cls = VC.classifySecret(secret);
    const pct = cls.level === "strong" ? 100 : cls.level === "fair" ? 62 : 28;
    meter.className = `vault-strength-fill ${cls.level}`;
    meter.style.width = `${pct}%`;
    fb.textContent = `${cls.label} (~${cls.entropy} bits)${cls.warning ? " — " + cls.warning : ""}`;
    fb.className = cls.level === "strong" ? "pos" : cls.level === "fair" ? "warn" : "neg";
  }

  function bindVaultEvents() {
    const setupSecret = document.getElementById("vault-setup-secret");
    if (setupSecret) {
      setupSecret.oninput = () => updateStrengthUi(setupSecret.value, "vault-setup-meter", "vault-setup-feedback");
    }

    const setupForm = document.getElementById("vault-setup-form");
    if (setupForm) {
      setupForm.querySelectorAll('input[name="key_source"]').forEach((r) => {
        r.onchange = () => {
          const useAcct = setupForm.querySelector('input[name="key_source"]:checked')?.value === "account_dek";
          const sw = document.getElementById("vault-setup-secret-wrap");
          const cw = document.getElementById("vault-setup-confirm-wrap");
          const rw = document.getElementById("vault-setup-remember-wrap");
          const si = document.getElementById("vault-setup-secret");
          const ci = document.getElementById("vault-setup-confirm");
          if (sw) sw.classList.toggle("hidden", useAcct);
          if (cw) cw.classList.toggle("hidden", useAcct);
          if (rw) rw.classList.toggle("hidden", useAcct);
          if (si) si.required = !useAcct;
          if (ci) ci.required = !useAcct;
        };
      });
      setupForm.onsubmit = async (e) => {
        e.preventDefault();
        const f = formToObj(setupForm);
        const useAcct = f.key_source === "account_dek";
        if (!useAcct) {
          if (f.secret !== f.confirm) {
            toast("Passphrase / PIN entries do not match.", true);
            return;
          }
          if (!confirmShortPinWarning(f.secret, "Safe & Password Vault")) return;
        }
        const btn = setupForm.querySelector('button[type="submit"]');
        if (btn) { btn.disabled = true; btn.textContent = useAcct ? "Linking Online Account key..." : "Deriving key (AES-256)..."; }
        try {
          let cfg;
          if (useAcct) {
            const handle = window.PulseSyncCrypto && window.PulseSyncCrypto.getRuntimeKey ? window.PulseSyncCrypto.getRuntimeKey() : null;
            if (!handle || !handle.dek) throw new Error("Unlock your Online Account first before linking.");
            cfg = await window.PulseVaultCrypto.setupWithAccountKey(handle.dek, {
              auto_lock_mins: Number(f.auto_lock_mins ?? 15),
              hint: f.hint || "",
              user_id: handle.user_id,
            });
          } else {
            cfg = await window.PulseVaultCrypto.setup(f.secret, {
              auto_lock_mins: Number(f.auto_lock_mins ?? 15),
              hint: f.hint || "",
            });
          }
          await api("/api/vault/setup", { method: "POST", body: JSON.stringify(cfg) });
          if (!useAcct && window.LifeLedgerDeviceKeys) {
            const remCb = document.getElementById("vault-setup-remember");
            const kh = window.PulseVaultCrypto.getKeyHandle && window.PulseVaultCrypto.getKeyHandle();
            if (remCb && remCb.checked && kh && kh.key) {
              await window.LifeLedgerDeviceKeys.setVaultKey(kh.key, cfg.kdf_salt, cfg.secret_kind);
            } else {
              await window.LifeLedgerDeviceKeys.clearVaultKey();
            }
          }
          toast(useAcct ? "Vault linked to your Online Account key & unlocked! 🔗" : "Encrypted vault created & unlocked!");
          renderCurrentView();
        } catch (err) {
          toast(err.message, true);
          if (btn) { btn.disabled = false; btn.textContent = "🔐 Create Encrypted Vault"; }
        }
      };
    }
    const openAcctBtn = document.getElementById("btn-vault-open-acct");
    if (openAcctBtn) openAcctBtn.onclick = () => { state.view = "settings"; state.settingsTab = "online_account"; renderCurrentView(); };

    const unlockForm = document.getElementById("vault-unlock-form");
    if (unlockForm) {
      const inp = document.getElementById("vault-unlock-secret");
      if (inp) setTimeout(() => inp.focus(), 30);
      unlockForm.onsubmit = async (e) => {
        e.preventDefault();
        const f = formToObj(unlockForm);
        const errEl = document.getElementById("vault-unlock-err");
        const btn = document.getElementById("btn-vault-unlock");
        if (errEl) errEl.style.display = "none";
        if (btn) { btn.disabled = true; btn.textContent = "Decrypting..."; }
        try {
          const vCfg = state.vaultStatus && state.vaultStatus.config;
          await window.PulseVaultCrypto.unlock(f.secret, vCfg);
          if (window.LifeLedgerDeviceKeys) {
            const remCb = document.getElementById("vault-remember-cb");
            const kh = window.PulseVaultCrypto.getKeyHandle && window.PulseVaultCrypto.getKeyHandle();
            if (remCb && remCb.checked && kh && kh.key) {
              await window.LifeLedgerDeviceKeys.setVaultKey(kh.key, vCfg && vCfg.kdf_salt, vCfg && vCfg.secret_kind);
            } else {
              await window.LifeLedgerDeviceKeys.clearVaultKey();
            }
          }
          vaultTouchTimer();
          toast("Vault unlocked!");
          renderCurrentView();
        } catch (err) {
          if (errEl) { errEl.textContent = err.message; errEl.style.display = "block"; }
          if (btn) { btn.disabled = false; btn.textContent = "🔓 Unlock Vault"; }
        }
      };
    }
    const forgetVaultKeyBtn = document.getElementById("btn-vault-forget-key");
    if (forgetVaultKeyBtn) {
      forgetVaultKeyBtn.onclick = async () => {
        if (window.LifeLedgerDeviceKeys && window.LifeLedgerDeviceKeys.clearVaultKey) await window.LifeLedgerDeviceKeys.clearVaultKey();
        toast("Cleared saved local Vault key from this computer.");
      };
    }

    const vSearch = document.getElementById("vault-search-input");
    if (vSearch) {
      vSearch.oninput = () => {
        const pos = vSearch.selectionStart;
        state.vaultSearch = vSearch.value;
        rerenderVaultCached();
        const el = document.getElementById("vault-search-input");
        if (el) { el.focus(); try { el.setSelectionRange(pos, pos); } catch {} }
      };
    }

    const pwSearch = document.getElementById("pw-search-input");
    if (pwSearch) {
      pwSearch.oninput = () => {
        const pos = pwSearch.selectionStart;
        state.pwSearch = pwSearch.value;
        rerenderVaultCached();
        const el = document.getElementById("pw-search-input");
        if (el) { el.focus(); try { el.setSelectionRange(pos, pos); } catch {} }
      };
    }

    const vsInline = document.getElementById("vs-inline-prefs-form");
    if (vsInline) {
      vsInline.onsubmit = async (e) => {
        e.preventDefault();
        try {
          const f = formToObj(vsInline);
          const vRes = await api("/api/vault/settings", {
            method: "PUT",
            body: JSON.stringify({ auto_lock_mins: Number(f.auto_lock_mins ?? 15), hint: f.hint || "" }),
          });
          await api("/api/settings", {
            method: "PUT",
            body: JSON.stringify({
              vault_warn_days: String(f.vault_warn_days || "60"),
              vault_clip_clear_sec: String(f.vault_clip_clear_sec ?? "30"),
            }),
          });
          state.vaultStatus.config = vRes.config;
          state.meta.settings.vault_warn_days = String(f.vault_warn_days || "60");
          state.meta.settings.vault_clip_clear_sec = String(f.vault_clip_clear_sec ?? "30");
          vaultTouchTimer();
          toast("Safe & Vault settings saved!");
          rerenderVaultCached();
        } catch (err) {
          toast(err.message, true);
        }
      };
    }
  }

  function openVaultItemModal(existing = null) {
    const VC = window.PulseVaultCrypto;
    if (!VC || !VC.isUnlocked()) { toast("Unlock the vault first.", true); return; }
    vaultTouchTimer();
    const d = (existing && existing.data) || {};
    const curKind = (existing && existing.item_kind) || "warranty";
    let pendingFile = null;
    let removeExistingFile = false;

    const html = `
      <form id="vault-item-form" class="form-grid">
        <div class="form-field">
          <label>Type / Category *</label>
          <select name="item_kind" id="vault-kind-sel">
            <option value="warranty" ${curKind === "warranty" ? "selected" : ""}>🧾 Warranty / Receipt</option>
            <option value="document" ${curKind === "document" ? "selected" : ""}>📄 Document / PDF</option>
            <option value="id_policy" ${curKind === "id_policy" ? "selected" : ""}>🪪 ID / Insurance Policy</option>
            <option value="secure_note" ${curKind === "secure_note" ? "selected" : ""}>📝 Secure Note</option>
            <option value="recovery" ${curKind === "recovery" ? "selected" : ""}>🛟 Recovery Codes / Keys</option>
          </select>
        </div>
        <div class="form-field">
          <label>Title / Item Name *</label>
          <input name="title" value="${esc(d.title || "")}" placeholder="e.g. MacBook Pro Warranty, Passport Scan" required />
        </div>
        <div class="form-field" data-vault-field="purchase_date">
          <label id="vault-pdate-lbl">Purchase / Issue Date</label>
          <input type="date" name="purchase_date" value="${esc(d.purchase_date || "")}" />
        </div>
        <div class="form-field" data-vault-field="expiry_date">
          <label>Expiration / Renewal Date</label>
          <input type="date" name="expiry_date" value="${esc(d.expiry_date || "")}" />
        </div>
        <div class="form-field full" data-vault-field="attachment">
          <label>Encrypted Attachment (PDF, PNG, JPG, TXT — max 15 MB)</label>
          <div id="vault-file-drop" style="border:2px dashed var(--border);border-radius:10px;padding:14px;text-align:center;cursor:pointer;background:var(--surface-2)">
            <div id="vault-file-label" style="font-size:12.5px;font-weight:600">
              ${existing && existing.has_file ? `📎 Current: ${esc(d.file_name || "Encrypted attachment")} (click to replace)` : "Click or drop a PDF / receipt photo here to encrypt locally"}
            </div>
            <input type="file" id="vault-file-input" accept=".pdf,.png,.jpg,.jpeg,.webp,.txt,.csv,.doc,.docx" class="hidden" />
          </div>
          ${existing && existing.has_file ? `<label style="display:flex;align-items:center;gap:6px;margin-top:6px;font-size:11.5px;font-weight:600"><input type="checkbox" id="vault-remove-file" /> Remove existing attachment</label>` : ""}
        </div>

        <div class="form-field" data-vault-field="merchant">
          <label id="vault-merch-lbl">Merchant / Provider</label>
          <input name="merchant" value="${esc(d.merchant || "")}" placeholder="Best Buy, State Farm..." />
        </div>
        <div class="form-field" data-vault-field="price">
          <label>Purchase Value ($)</label>
          <input type="number" step="0.01" name="price" value="${esc(d.price || "")}" placeholder="0.00" />
        </div>
        <div class="form-field" data-vault-field="serial">
          <label>Serial # / Model</label>
          <input name="serial" value="${esc(d.serial || "")}" placeholder="Optional" />
        </div>
        <div class="form-field" data-vault-field="policy_num">
          <label>Policy / Order #</label>
          <input name="policy_num" value="${esc(d.policy_num || "")}" placeholder="Optional" />
        </div>
        <div class="form-field adv-only" data-vault-field="tags">
          <label>Tags (comma-separated)</label>
          <input name="tags" value="${esc(d.tags || "")}" placeholder="home, auto, electronics" />
        </div>

        <div class="form-field full">
          <label id="vault-notes-lbl">Encrypted Notes / Recovery Codes</label>
          <textarea name="notes" rows="5" class="pw-mono" style="font-size:12.5px" placeholder="Stored completely encrypted in SQLite...">${esc(d.notes || "")}</textarea>
        </div>

        <div class="form-field full" style="display:flex;justify-content:flex-end;gap:8px;margin-top:6px">
          <button type="button" class="btn btn-ghost" id="vault-modal-cancel">Cancel</button>
          <button type="submit" class="btn btn-primary" id="vault-item-save">${existing ? "Save Encrypted Changes" : "🔐 Encrypt & Save"}</button>
        </div>
      </form>
    `;

    openModal(existing ? "Edit Encrypted Safe Item" : "Add to Safe & Vault", html, true, { modes: true, defaultMode: "basic" });
    document.getElementById("vault-modal-cancel").onclick = closeModal;
    const vForm = document.getElementById("vault-item-form");
    const vKindSel = document.getElementById("vault-kind-sel");
    const setVVis = (k, show) => { const el = vForm.querySelector(`[data-vault-field="${k}"]`); if (el) el.classList.toggle("hidden", !show); };
    const applyVaultFieldVis = () => {
      const mMode = vForm.dataset.modalMode || "basic";
      const allOpen = mMode === "all";
      const advOn = mMode === "advanced" || allOpen;
      const kd = vKindSel.value;
      const mLbl = document.getElementById("vault-merch-lbl");
      const nLbl = document.getElementById("vault-notes-lbl");
      const pLbl = document.getElementById("vault-pdate-lbl");
      if (mLbl) mLbl.textContent = kd === "recovery" ? "Service / Account" : kd === "id_policy" ? "Issuer / Insurer" : "Merchant / Provider";
      if (nLbl) nLbl.textContent = kd === "recovery" ? "Recovery Codes / Backup Keys" : kd === "secure_note" ? "Encrypted Note" : "Encrypted Notes";
      if (pLbl) pLbl.textContent = kd === "warranty" ? "Purchase Date" : "Issue Date";
      setVVis("purchase_date", allOpen || ["warranty", "document", "id_policy"].includes(kd));
      setVVis("expiry_date", allOpen || ["warranty", "document", "id_policy"].includes(kd));
      setVVis("attachment", allOpen || ["warranty", "document", "id_policy", "recovery"].includes(kd));
      setVVis("merchant", allOpen || (advOn ? kd !== "secure_note" : ["warranty", "id_policy", "recovery"].includes(kd)));
      setVVis("price", allOpen || (kd === "warranty" && advOn));
      setVVis("serial", allOpen || (kd === "warranty" && advOn));
      setVVis("policy_num", allOpen || kd === "id_policy" || (kd === "warranty" && advOn));
      setVVis("tags", allOpen || advOn);
    };
    vKindSel.addEventListener("change", applyVaultFieldVis);
    vForm.addEventListener("ll-modal-mode", applyVaultFieldVis);
    applyVaultFieldVis();

    const dz = document.getElementById("vault-file-drop");
    const fi = document.getElementById("vault-file-input");
    const fl = document.getElementById("vault-file-label");
    const remCb = document.getElementById("vault-remove-file");
    const acceptFile = (file) => {
      if (!file) return;
      if (file.size > 15 * 1024 * 1024) {
        toast("File exceeds 15 MB limit.", true);
        return;
      }
      pendingFile = file;
      fl.textContent = `📎 Ready to encrypt: ${file.name} (${(file.size / 1024).toFixed(1)} KB)`;
      if (remCb) remCb.checked = false;
    };
    dz.onclick = () => fi.click();
    fi.onchange = () => acceptFile(fi.files[0]);
    dz.ondragover = (e) => { e.preventDefault(); dz.style.borderColor = "var(--green)"; };
    dz.ondragleave = () => { dz.style.borderColor = "var(--border)"; };
    dz.ondrop = (e) => { e.preventDefault(); dz.style.borderColor = "var(--border)"; acceptFile(e.dataTransfer.files[0]); };

    document.getElementById("vault-item-form").onsubmit = async (e) => {
      e.preventDefault();
      const saveBtn = document.getElementById("vault-item-save");
      saveBtn.disabled = true;
      saveBtn.textContent = "Encrypting...";
      try {
        const f = formToObj(e.target);
        removeExistingFile = Boolean(remCb && remCb.checked);
        const payload = {
          title: f.title || "Untitled",
          purchase_date: f.purchase_date || "",
          expiry_date: f.expiry_date || "",
          merchant: f.merchant || "",
          price: f.price || "",
          serial: f.serial || "",
          policy_num: f.policy_num || "",
          tags: f.tags || "",
          notes: f.notes || "",
          file_name: pendingFile ? pendingFile.name : removeExistingFile ? "" : (d.file_name || ""),
          file_mime: pendingFile ? (pendingFile.type || "application/octet-stream") : removeExistingFile ? "" : (d.file_mime || ""),
        };
        const encMeta = await VC.encryptJson(payload);
        let encFile = null;
        if (pendingFile) {
          const buf = await pendingFile.arrayBuffer();
          const fe = await VC.encryptBytes(buf);
          encFile = { iv: fe.iv, data_ct: fe.data_ct, size_bytes: buf.byteLength };
        }
        const body = {
          vault_scope: "safe",
          item_kind: f.item_kind || "warranty",
          iv: encMeta.iv,
          ciphertext: encMeta.ciphertext,
          remove_file: removeExistingFile,
        };
        if (encFile) body.file = encFile;
        if (existing) {
          await api(`/api/vault/items/${existing.id}`, { method: "PUT", body: JSON.stringify(body) });
        } else {
          await api("/api/vault/items", { method: "POST", body: JSON.stringify(body) });
        }
        closeModal();
        toast(existing ? "Encrypted item updated!" : "Encrypted & saved to safe!");
        renderCurrentView();
      } catch (err) {
        toast(err.message, true);
        saveBtn.disabled = false;
        saveBtn.textContent = existing ? "Save Encrypted Changes" : "🔐 Encrypt & Save";
      }
    };
  }

  async function openVaultViewModal(item) {
    const VC = window.PulseVaultCrypto;
    if (!VC || !VC.isUnlocked()) { toast("Unlock the vault first.", true); return; }
    vaultTouchTimer();
    const d = item.data || {};
    revokeVaultBlobs();

    const html = `
      <div style="display:flex;flex-direction:column;gap:12px">
        <div class="grid g-2">
          ${d.merchant ? `<div class="list-row"><span class="muted">Merchant / Provider</span><strong>${esc(d.merchant)}</strong></div>` : ""}
          ${d.price ? `<div class="list-row"><span class="muted">Value</span><strong class="num">${money(Number(d.price) || 0)}</strong></div>` : ""}
          ${d.purchase_date ? `<div class="list-row"><span class="muted">Purchase / Issue Date</span><strong class="num">${esc(d.purchase_date)}</strong></div>` : ""}
          ${d.expiry_date ? `<div class="list-row"><span class="muted">Expiration / Renewal</span><strong class="num">${esc(d.expiry_date)}</strong></div>` : ""}
          ${d.serial ? `<div class="list-row"><span class="muted">Serial / Model</span><strong class="pw-mono">${esc(d.serial)}</strong></div>` : ""}
          ${d.policy_num ? `<div class="list-row"><span class="muted">Policy / Order #</span><strong class="pw-mono">${esc(d.policy_num)}</strong></div>` : ""}
        </div>
        ${d.notes ? `
          <div style="background:var(--surface-2);border:1px solid var(--border-subtle);border-radius:10px;padding:12px">
            <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px">
              <span class="muted" style="font-size:11px;font-weight:700;text-transform:uppercase">Encrypted Notes</span>
              <button type="button" class="link-btn" id="vault-copy-note" style="font-size:11px">Copy Note</button>
            </div>
            <pre class="pw-mono" style="white-space:pre-wrap;margin:0;font-size:12px;line-height:1.5">${esc(d.notes)}</pre>
          </div>
        ` : ""}
        ${item.has_file && item.file_id ? `
          <div style="background:var(--surface-2);border:1px solid var(--border-subtle);border-radius:10px;padding:12px">
            <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;flex-wrap:wrap;gap:8px">
              <strong>📎 ${esc(d.file_name || "Encrypted attachment")}</strong>
              <button type="button" class="btn btn-primary btn-sm" id="vault-dl-file" disabled>Decrypting...</button>
            </div>
            <div id="vault-file-preview" class="muted" style="font-size:12px;text-align:center;padding:16px">Decrypting attachment inside your browser...</div>
          </div>
        ` : ""}
        <div style="display:flex;justify-content:space-between;align-items:center;padding-top:8px;border-top:1px solid var(--border-subtle)">
          <button type="button" class="btn btn-ghost btn-sm" id="vault-view-edit">Edit Item</button>
          <button type="button" class="btn btn-primary btn-sm" id="vault-view-close">Close</button>
        </div>
      </div>
    `;

    openModal(d.title || "Safe Item", html, true);
    document.getElementById("vault-view-close").onclick = () => { revokeVaultBlobs(); closeModal(); };
    document.getElementById("vault-view-edit").onclick = () => { revokeVaultBlobs(); openVaultItemModal(item); };
    const cn = document.getElementById("vault-copy-note");
    if (cn) cn.onclick = () => copyWithAutoClear(d.notes, "Note", true);

    if (item.has_file && item.file_id) {
      try {
        const fRes = await api(`/api/vault/files/${item.file_id}`);
        const bytes = await VC.decryptBytes(fRes.iv, fRes.data_ct);
        const mime = d.file_mime || "application/octet-stream";
        const fname = d.file_name || "safe-document";
        const blob = new Blob([bytes], { type: mime });
        const url = URL.createObjectURL(blob);
        _vaultActiveBlobUrls.push(url);

        const dl = document.getElementById("vault-dl-file");
        if (dl) {
          dl.disabled = false;
          dl.textContent = "⬇ Download Decrypted";
          dl.onclick = () => {
            const a = document.createElement("a");
            a.href = url;
            a.download = fname;
            document.body.appendChild(a);
            a.click();
            a.remove();
          };
        }

        const prev = document.getElementById("vault-file-preview");
        if (prev) {
          if (mime === "application/pdf" || /\.pdf$/i.test(fname)) {
            prev.innerHTML = `<iframe class="vault-pdf-frame" src="${url}"></iframe>`;
          } else if (mime.startsWith("image/") || /\.(png|jpe?g|webp|gif)$/i.test(fname)) {
            prev.innerHTML = `<img class="vault-img-preview" src="${url}" alt="${esc(fname)}" />`;
          } else if (mime.startsWith("text/") || /\.(txt|csv)$/i.test(fname)) {
            const txt = new TextDecoder().decode(bytes.slice(0, 60000));
            prev.innerHTML = `<pre class="pw-mono" style="text-align:left;white-space:pre-wrap;max-height:360px;overflow:auto;font-size:11.5px">${esc(txt)}</pre>`;
          } else {
            prev.textContent = `Decrypted ${fname} (${(bytes.byteLength / 1024).toFixed(1)} KB) — click Download above to open.`;
          }
        }
      } catch (err) {
        const prev = document.getElementById("vault-file-preview");
        if (prev) prev.innerHTML = `<span class="neg">Failed to decrypt attachment: ${esc(err.message)}</span>`;
      }
    }
  }

  function openPasswordModal(existing = null) {
    const VC = window.PulseVaultCrypto;
    if (!VC || !VC.isUnlocked()) { toast("Unlock the vault first.", true); return; }
    vaultTouchTimer();
    const d = (existing && existing.data) || {};
    const html = `
      <form id="pw-item-form" class="form-grid">
        <div class="form-field">
          <label>Site / Service Name *</label>
          <input name="title" value="${esc(d.title || "")}" placeholder="e.g. Gmail, BHFCU Bank" required />
        </div>
        <div class="form-field">
          <label>Category</label>
          <select name="category">
            <option value="finance" ${d.category === "finance" ? "selected" : ""}>Finance & Banks</option>
            <option value="email" ${d.category === "email" ? "selected" : ""}>Email & Cloud</option>
            <option value="shopping" ${d.category === "shopping" ? "selected" : ""}>Shopping</option>
            <option value="school_work" ${d.category === "school_work" ? "selected" : ""}>School & Work</option>
            <option value="social" ${d.category === "social" ? "selected" : ""}>Social & Gaming</option>
            <option value="other" ${!d.category || d.category === "other" ? "selected" : ""}>Other</option>
          </select>
        </div>
        <div class="form-field">
          <label>Username / Email</label>
          <input name="username" value="${esc(d.username || "")}" placeholder="you@example.com" autocomplete="off" />
        </div>
        <div class="form-field">
          <label>Website URL</label>
          <input name="url" value="${esc(d.url || "")}" placeholder="https://..." />
        </div>
        <div class="form-field full">
          <label style="display:flex;justify-content:space-between;align-items:center">
            <span>Password *</span>
            <button type="button" class="link-btn" id="pw-inline-gen" style="font-size:11.5px">🎲 Generate Strong</button>
          </label>
          <div style="display:flex;gap:6px">
            <input type="text" name="password" id="pw-form-val" class="pw-mono" value="${esc(d.password || "")}" placeholder="Click Generate or type password" required autocomplete="new-password" />
            <button type="button" class="btn btn-ghost btn-sm" id="pw-form-copy">Copy</button>
          </div>
          <div class="vault-strength-bar"><div class="vault-strength-fill weak" id="pw-form-meter" style="width:0%"></div></div>
          <div class="muted" id="pw-form-fb" style="font-size:11px;margin-top:3px"></div>
        </div>
        <div class="form-field full">
          <label style="display:flex;align-items:center;gap:8px;font-weight:600">
            <input type="checkbox" name="has_2fa" ${d.has_2fa ? "checked" : ""} />
            2FA / Multi-Factor Authentication Enabled
          </label>
        </div>
        <div class="form-field full adv-only">
          <label>Encrypted Notes / 2FA Recovery Codes / Security Questions</label>
          <textarea name="notes" rows="4" class="pw-mono" style="font-size:12px" placeholder="Optional encrypted backup codes or notes...">${esc(d.notes || "")}</textarea>
        </div>
        <div class="form-field full" style="display:flex;justify-content:flex-end;gap:8px;margin-top:6px">
          <button type="button" class="btn btn-ghost" id="pw-modal-cancel">Cancel</button>
          <button type="submit" class="btn btn-primary">${existing ? "Save Encrypted Login" : "🔐 Encrypt & Save"}</button>
        </div>
      </form>
    `;

    openModal(existing ? "Edit Saved Login" : "Add Password Login", html, true, { modes: true, defaultMode: "basic" });
    document.getElementById("pw-modal-cancel").onclick = closeModal;
    const pwInp = document.getElementById("pw-form-val");
    const refreshMeter = () => {
      const sc = VC.scorePassword(pwInp.value);
      const m = document.getElementById("pw-form-meter");
      const fb = document.getElementById("pw-form-fb");
      if (m) { m.className = `vault-strength-fill ${sc.level}`; m.style.width = `${sc.pct}%`; }
      if (fb) fb.textContent = `${sc.label} (~${sc.entropy} bits of entropy)`;
    };
    pwInp.oninput = refreshMeter;
    refreshMeter();

    document.getElementById("pw-inline-gen").onclick = () => {
      pwInp.value = VC.generatePassword({ length: 22, upper: true, lower: true, numbers: true, symbols: true });
      refreshMeter();
    };
    document.getElementById("pw-form-copy").onclick = () => copyWithAutoClear(pwInp.value, "Password", true);

    document.getElementById("pw-item-form").onsubmit = async (e) => {
      e.preventDefault();
      try {
        const f = formToObj(e.target);
        const payload = {
          title: f.title || "Untitled",
          category: f.category || "other",
          username: f.username || "",
          url: f.url || "",
          password: f.password || "",
          has_2fa: Boolean(e.target.querySelector('[name="has_2fa"]').checked),
          notes: f.notes || "",
        };
        const enc = await VC.encryptJson(payload);
        const body = { vault_scope: "password", item_kind: "password", iv: enc.iv, ciphertext: enc.ciphertext };
        if (existing) {
          await api(`/api/vault/items/${existing.id}`, { method: "PUT", body: JSON.stringify(body) });
        } else {
          await api("/api/vault/items", { method: "POST", body: JSON.stringify(body) });
        }
        closeModal();
        toast(existing ? "Login updated & re-encrypted!" : "Login encrypted & saved!");
        renderCurrentView();
      } catch (err) {
        toast(err.message, true);
      }
    };
  }

  function openPasswordGeneratorModal() {
    const VC = window.PulseVaultCrypto;
    const html = `
      <div style="display:flex;flex-direction:column;gap:12px">
        <div style="display:flex;gap:8px">
          <input type="text" id="pwg-out" class="pw-mono" readonly style="font-size:15px;font-weight:700" />
          <button type="button" class="btn btn-primary btn-sm" id="pwg-copy">Copy</button>
          <button type="button" class="btn btn-ghost btn-sm" id="pwg-regen">↻</button>
        </div>
        <div class="vault-strength-bar"><div class="vault-strength-fill strong" id="pwg-meter" style="width:100%"></div></div>
        <div id="pwg-fb" class="muted" style="font-size:11.5px"></div>
        <div class="subtabs">
          <button type="button" class="subtab-btn active" id="pwg-mode-rand">Random Characters</button>
          <button type="button" class="subtab-btn" id="pwg-mode-mem">Memorable Passphrase</button>
        </div>
        <div id="pwg-rand-opts" class="form-grid">
          <div class="form-field full">
            <label>Length: <strong id="pwg-len-lbl">22</strong></label>
            <input type="range" id="pwg-len" min="8" max="64" value="22" />
          </div>
          <label style="display:flex;gap:6px;align-items:center"><input type="checkbox" id="pwg-upper" checked /> Uppercase</label>
          <label style="display:flex;gap:6px;align-items:center"><input type="checkbox" id="pwg-lower" checked /> Lowercase</label>
          <label style="display:flex;gap:6px;align-items:center"><input type="checkbox" id="pwg-num" checked /> Numbers</label>
          <label style="display:flex;gap:6px;align-items:center"><input type="checkbox" id="pwg-sym" checked /> Symbols</label>
        </div>
        <div id="pwg-mem-opts" class="form-grid hidden">
          <div class="form-field full">
            <label>Word Count: <strong id="pwg-words-lbl">4</strong></label>
            <input type="range" id="pwg-words" min="3" max="8" value="4" />
          </div>
          <div class="form-field">
            <label>Separator</label>
            <select id="pwg-sep"><option value="-">Dash (-)</option><option value=".">Dot (.)</option><option value="_">Underscore (_)</option></select>
          </div>
          <label style="display:flex;gap:6px;align-items:center;align-self:end"><input type="checkbox" id="pwg-mem-num" checked /> Add 2-digit number</label>
        </div>
      </div>
    `;
    openModal("🎲 Cryptographic Password Generator", html, false);
    let mem = false;
    const regen = () => {
      const out = document.getElementById("pwg-out");
      const val = mem
        ? VC.generatePassword({ memorable: true, words: Number(document.getElementById("pwg-words").value), separator: document.getElementById("pwg-sep").value, numbers: document.getElementById("pwg-mem-num").checked })
        : VC.generatePassword({ length: Number(document.getElementById("pwg-len").value), upper: document.getElementById("pwg-upper").checked, lower: document.getElementById("pwg-lower").checked, numbers: document.getElementById("pwg-num").checked, symbols: document.getElementById("pwg-sym").checked });
      out.value = val;
      const sc = VC.scorePassword(val);
      document.getElementById("pwg-meter").className = `vault-strength-fill ${sc.level}`;
      document.getElementById("pwg-meter").style.width = `${sc.pct}%`;
      document.getElementById("pwg-fb").textContent = `${sc.label} (~${sc.entropy} bits via crypto.getRandomValues)`;
    };
    document.getElementById("pwg-mode-rand").onclick = () => {
      mem = false;
      document.getElementById("pwg-mode-rand").classList.add("active");
      document.getElementById("pwg-mode-mem").classList.remove("active");
      document.getElementById("pwg-rand-opts").classList.remove("hidden");
      document.getElementById("pwg-mem-opts").classList.add("hidden");
      regen();
    };
    document.getElementById("pwg-mode-mem").onclick = () => {
      mem = true;
      document.getElementById("pwg-mode-mem").classList.add("active");
      document.getElementById("pwg-mode-rand").classList.remove("active");
      document.getElementById("pwg-mem-opts").classList.remove("hidden");
      document.getElementById("pwg-rand-opts").classList.add("hidden");
      regen();
    };
    document.getElementById("pwg-len").oninput = (e) => { document.getElementById("pwg-len-lbl").textContent = e.target.value; regen(); };
    document.getElementById("pwg-words").oninput = (e) => { document.getElementById("pwg-words-lbl").textContent = e.target.value; regen(); };
    ["pwg-upper", "pwg-lower", "pwg-num", "pwg-sym", "pwg-sep", "pwg-mem-num"].forEach((id) => {
      document.getElementById(id).onchange = regen;
    });
    document.getElementById("pwg-regen").onclick = regen;
    document.getElementById("pwg-copy").onclick = () => copyWithAutoClear(document.getElementById("pwg-out").value, "Generated password", true);
    regen();
  }

  function openVaultSettingsModal() {
    const VC = window.PulseVaultCrypto;
    const cfg = (state.vaultStatus && state.vaultStatus.config) || {};
    const html = `
      <div style="display:flex;flex-direction:column;gap:14px">
        <form id="vs-prefs-form" class="form-grid">
          <div class="form-field">
            <label>Auto-Lock Timer</label>
            <select name="auto_lock_mins">
              ${[5, 15, 30, 60, 0].map((m) => `<option value="${m}" ${Number(cfg.auto_lock_mins ?? 15) === m ? "selected" : ""}>${m === 0 ? "Never (manual lock)" : `${m} minutes`}</option>`).join("")}
            </select>
          </div>
          <div class="form-field">
            <label>Hint (unencrypted)</label>
            <input name="hint" value="${esc(cfg.hint || "")}" maxlength="120" placeholder="Never write your secret here" />
          </div>
          <div class="form-field full" style="display:flex;justify-content:flex-end">
            <button type="submit" class="btn btn-primary btn-sm">Save Preferences</button>
          </div>
        </form>

        <div style="border-top:1px solid var(--border-subtle);padding-top:12px">
          <h3 style="font-size:14px;font-weight:700;margin-bottom:8px">Change Lock Mode / Passphrase / PIN (Zero-Knowledge Re-Key)</h3>
          <form id="vs-rekey-form" class="form-grid">
            ${(window.PulseSyncCrypto && window.PulseSyncCrypto.getRuntimeKey && window.PulseSyncCrypto.getRuntimeKey()) ? `
              <div class="form-field full" style="background:rgba(59,130,246,0.08);border:1px solid rgba(59,130,246,0.35);border-radius:10px;padding:9px 10px;display:flex;flex-direction:column;gap:5px">
                <label class="checkbox-row"><input type="radio" name="key_source" value="account_dek" ${cfg.secret_kind === "account_dek" ? "checked" : ""} /> <strong>🔗 Link to Online Account Key</strong> (no separate Vault password)</label>
                <label class="checkbox-row"><input type="radio" name="key_source" value="passphrase" ${cfg.secret_kind !== "account_dek" ? "checked" : ""} /> <strong>🔑 Separate Master Passphrase or 4+ digit PIN</strong></label>
              </div>
            ` : `<input type="hidden" name="key_source" value="passphrase" />`}
            <div class="form-field ${cfg.secret_kind === "account_dek" && window.PulseSyncCrypto && window.PulseSyncCrypto.getRuntimeKey && window.PulseSyncCrypto.getRuntimeKey() ? "hidden" : ""}" id="vs-rk-s-wrap">
              <label>New Passphrase / PIN (4+ chars)</label>
              <input type="password" name="secret" id="vs-new-secret" minlength="4" ${cfg.secret_kind === "account_dek" ? "" : "required"} autocomplete="new-password" />
              <div class="vault-strength-bar"><div class="vault-strength-fill weak" id="vs-rekey-meter" style="width:0%"></div></div>
              <div id="vs-rekey-fb" class="muted" style="font-size:11px;margin-top:3px">Short PINs allowed with a fair warning.</div>
            </div>
            <div class="form-field ${cfg.secret_kind === "account_dek" && window.PulseSyncCrypto && window.PulseSyncCrypto.getRuntimeKey && window.PulseSyncCrypto.getRuntimeKey() ? "hidden" : ""}" id="vs-rk-c-wrap">
              <label>Confirm New Secret</label>
              <input type="password" name="confirm" id="vs-new-confirm" minlength="4" ${cfg.secret_kind === "account_dek" ? "" : "required"} autocomplete="new-password" />
            </div>
            <div class="form-field full" style="display:flex;justify-content:flex-end">
              <button type="submit" class="btn btn-ghost btn-sm" id="vs-rekey-btn">🔄 Re-Encrypt Entire Vault</button>
            </div>
          </form>
        </div>

        <div style="border-top:1px solid var(--border-subtle);padding-top:12px;display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px">
          <a class="btn btn-ghost btn-sm" href="/api/vault/export-encrypted" download>⬇ Export Encrypted Backup (.json)</a>
          <button type="button" class="btn btn-ghost btn-sm" style="color:var(--red);border-color:rgba(255,80,0,0.4)" id="vs-reset-btn">Wipe / Reset Vault</button>
        </div>
      </div>
    `;
    openModal("⚙ Vault Settings & Security", html, true);

    const ns = document.getElementById("vs-new-secret");
    ns.oninput = () => updateStrengthUi(ns.value, "vs-rekey-meter", "vs-rekey-fb");
    document.getElementById("vs-reset-btn").onclick = openVaultResetModal;

    document.getElementById("vs-prefs-form").onsubmit = async (e) => {
      e.preventDefault();
      try {
        const f = formToObj(e.target);
        const res = await api("/api/vault/settings", { method: "PUT", body: JSON.stringify({ auto_lock_mins: Number(f.auto_lock_mins), hint: f.hint || "" }) });
        state.vaultStatus.config = res.config;
        vaultTouchTimer();
        toast("Vault preferences saved.");
        rerenderVaultCached();
      } catch (err) {
        toast(err.message, true);
      }
    };

    const rkForm = document.getElementById("vs-rekey-form");
    rkForm.querySelectorAll('input[name="key_source"]').forEach((r) => {
      r.onchange = () => {
        const useAcct = rkForm.querySelector('input[name="key_source"]:checked')?.value === "account_dek";
        const sw = document.getElementById("vs-rk-s-wrap");
        const cw = document.getElementById("vs-rk-c-wrap");
        const si = document.getElementById("vs-new-secret");
        const ci = document.getElementById("vs-new-confirm");
        if (sw) sw.classList.toggle("hidden", useAcct);
        if (cw) cw.classList.toggle("hidden", useAcct);
        if (si) si.required = !useAcct;
        if (ci) ci.required = !useAcct;
      };
    });
    rkForm.onsubmit = async (e) => {
      e.preventDefault();
      const f = formToObj(e.target);
      const useAcct = f.key_source === "account_dek";
      if (!useAcct) {
        if (f.secret !== f.confirm) { toast("New entries do not match.", true); return; }
        if (!confirmShortPinWarning(f.secret, "Safe & Password Vault")) return;
      }
      const btn = document.getElementById("vs-rekey-btn");
      btn.disabled = true;
      btn.textContent = "Re-encrypting all items...";
      try {
        const allRes = await api("/api/vault/items?scope=all");
        const decItems = [];
        const decFiles = [];
        for (const row of allRes.items || []) {
          const payload = await VC.decryptJson(row.iv, row.ciphertext);
          decItems.push({ id: row.id, payload });
          if (row.has_file && row.file_id) {
            const fRes = await api(`/api/vault/files/${row.file_id}`);
            const bytes = await VC.decryptBytes(fRes.iv, fRes.data_ct);
            decFiles.push({ id: row.file_id, bytes });
          }
        }
        const hintVal = document.querySelector('#vs-prefs-form [name="hint"]').value || "";
        let rk;
        if (useAcct) {
          const handle = window.PulseSyncCrypto && window.PulseSyncCrypto.getRuntimeKey ? window.PulseSyncCrypto.getRuntimeKey() : null;
          if (!handle || !handle.dek) throw new Error("Unlock your Online Account first.");
          rk = await VC.prepareRekeyWithAccountKey(handle.dek, hintVal, decItems, decFiles, { user_id: handle.user_id });
        } else {
          rk = await VC.prepareRekey(f.secret, hintVal, decItems, decFiles);
        }
        const res = await api("/api/vault/rekey", { method: "POST", body: JSON.stringify(rk.payload) });
        VC.applyRekeyedKey(rk.newKey, rk.newKind);
        state.vaultStatus.config = res.config;
        closeModal();
        toast(useAcct ? `Linked Vault to Online Account (${res.rekeyed_items} item(s)) 🔗` : `Re-encrypted ${res.rekeyed_items} item(s) & ${res.rekeyed_files} file(s)!`);
        renderCurrentView();
      } catch (err) {
        toast(err.message, true);
        btn.disabled = false;
        btn.textContent = "🔄 Re-Encrypt Entire Vault";
      }
    };
  }

  function openVaultResetModal() {
    const html = `
      <form id="vault-reset-form" style="display:flex;flex-direction:column;gap:12px">
        <div class="vault-security-banner danger" style="margin-top:0">
          <span>⚠️</span>
          <div>Because this vault uses zero-knowledge encryption, <strong>forgotten passphrases cannot be recovered</strong>. Resetting permanently deletes all encrypted Safe &amp; Vault documents, PDFs, notes, and saved passwords.</div>
        </div>
        <div class="form-field">
          <label>Type <code>DELETE_VAULT</code> to confirm permanent wipe:</label>
          <input name="confirm" placeholder="DELETE_VAULT" required autocomplete="off" />
        </div>
        <div style="display:flex;justify-content:flex-end;gap:8px">
          <button type="button" class="btn btn-ghost" id="vr-cancel">Cancel</button>
          <button type="submit" class="btn btn-primary" style="background:var(--red);border-color:var(--red)">Permanently Reset Vault</button>
        </div>
      </form>
    `;
    openModal("Reset Encrypted Vault", html, false);
    document.getElementById("vr-cancel").onclick = closeModal;
    document.getElementById("vault-reset-form").onsubmit = async (e) => {
      e.preventDefault();
      const f = formToObj(e.target);
      if (f.confirm !== "DELETE_VAULT") { toast("Please type DELETE_VAULT exactly.", true); return; }
      try {
        await api("/api/vault/reset", { method: "POST", body: JSON.stringify({ confirm: "DELETE_VAULT" }) });
        if (window.LifeLedgerDeviceKeys && window.LifeLedgerDeviceKeys.clearVaultKey) await window.LifeLedgerDeviceKeys.clearVaultKey();
        vaultLockNow(true);
        closeModal();
        toast("Vault wiped cleanly.");
        renderCurrentView();
      } catch (err) {
        toast(err.message, true);
      }
    };
  }

  function openPasswordImportModal() {
    const VC = window.PulseVaultCrypto;
    if (!VC || !VC.isSupported()) {
      toast("Web Crypto is unavailable — cannot encrypt imported passwords.", true);
      return;
    }
    if (!VC.isUnlocked()) {
      toast("Please unlock your Safe & Vault / Passwords first so imported logins can be encrypted.", true);
      state.view = "passwords";
      renderCurrentView();
      return;
    }
    vaultTouchTimer();

    let rawText = "";
    let fileName = "";
    let parsed = null;
    let colOverrides = null;

    const existingKeys = new Set(
      (state.vaultPwItems || []).map((it) => {
        const d = it.data || {};
        return `${String(d.title || "").trim().toLowerCase()}|${String(d.username || "").trim().toLowerCase()}|${String(d.url || "").trim().toLowerCase()}`;
      })
    );

    const html = `
      <div style="display:flex;flex-direction:column;gap:12px">
        <div class="vault-security-banner secure" style="margin-top:0">
          <span>🛡️</span>
          <div><strong>100% Local &amp; Zero-Knowledge:</strong> Your CSV/JSON export is parsed right inside your browser, encrypted with <strong>AES-256-GCM</strong>, and sent to SQLite strictly as ciphertext. Supports <strong>Bitwarden (JSON/CSV), 1Password, Apple/iCloud Passwords, Chrome/Edge/Brave, Firefox, LastPass, KeePassXC, Dashlane, Proton Pass</strong> &amp; generic CSV.</div>
        </div>

        <div id="pwi-dropzone" style="border:2px dashed var(--border);border-radius:11px;padding:18px;text-align:center;cursor:pointer;background:var(--surface-2)">
          <div style="font-size:20px;margin-bottom:4px">⇪</div>
          <div id="pwi-drop-lbl" style="font-weight:700;font-size:13px">Drop a password export (.csv or .json) here, or click to browse</div>
          <div class="muted" style="font-size:11.5px;margin-top:2px">Remember to securely delete the unencrypted export file from your Downloads folder afterward!</div>
          <input type="file" id="pwi-file-input" accept=".csv,.json,text/csv,application/json" class="hidden" />
        </div>

        <div class="adv-only">
          <div class="form-field">
            <label>Or paste CSV / JSON text directly</label>
            <textarea id="pwi-paste" rows="4" class="pw-mono" style="font-size:11.5px" placeholder="name,url,username,password,note&#10;GitHub,https://github.com,dylan,my-secret,"></textarea>
            <div style="margin-top:6px;display:flex;justify-content:flex-end">
              <button type="button" class="btn btn-ghost btn-sm" id="pwi-parse-paste">Preview Pasted Text</button>
            </div>
          </div>
          <div id="pwi-col-map" class="hidden" style="margin-top:8px"></div>
        </div>

        <div id="pwi-preview"></div>

        <div style="display:flex;justify-content:space-between;align-items:center;gap:10px;padding-top:8px;border-top:1px solid var(--border-subtle);flex-wrap:wrap">
          <label style="display:flex;align-items:center;gap:7px;font-size:12px;font-weight:600">
            <input type="checkbox" id="pwi-skip-dups" checked />
            Skip duplicate logins already in vault
          </label>
          <div style="display:flex;gap:8px">
            <button type="button" class="btn btn-ghost btn-sm" id="pwi-cancel">Cancel</button>
            <button type="button" class="btn btn-primary btn-sm" id="pwi-commit" disabled>🔐 Encrypt &amp; Import</button>
          </div>
        </div>
      </div>
    `;

    openModal("⇪ Import Passwords from Other Managers", html, true, { modes: true, defaultMode: "basic" });
    document.getElementById("pwi-cancel").onclick = closeModal;

    const previewEl = document.getElementById("pwi-preview");
    const commitBtn = document.getElementById("pwi-commit");
    const colMapEl = document.getElementById("pwi-col-map");
    const skipDupsCb = document.getElementById("pwi-skip-dups");

    const rowKey = (r) => `${String(r.title || "").trim().toLowerCase()}|${String(r.username || "").trim().toLowerCase()}|${String(r.url || "").trim().toLowerCase()}`;

    const renderPreview = () => {
      if (!parsed) {
        previewEl.innerHTML = "";
        commitBtn.disabled = true;
        return;
      }
      const skipDups = Boolean(skipDupsCb.checked);
      let dupCount = 0;
      let missCount = 0;
      const toImport = [];
      parsed.rows.forEach((r) => {
        const isDup = existingKeys.has(rowKey(r));
        if (isDup) dupCount++;
        if (r.missing && r.missing.length) missCount++;
        if (!(skipDups && isDup)) toImport.push(r);
      });

      if (parsed.headers && parsed.headers.length && colMapEl) {
        colMapEl.classList.remove("hidden");
        const optsHtml = (selectedIdx) =>
          `<option value="-1" ${selectedIdx < 0 ? "selected" : ""}>(None)</option>` +
          parsed.headers.map((h, i) => `<option value="${i}" ${selectedIdx === i ? "selected" : ""}>${esc(h || `Column ${i + 1}`)}</option>`).join("");
        colMapEl.innerHTML = `
          <div style="font-size:11.5px;font-weight:700;margin-bottom:6px;color:var(--text-secondary)">Column Mapping Override</div>
          <div class="grid g-3">
            ${[["title", "Name / Title"], ["url", "Website / URL"], ["username", "Username / Email"], ["password", "Password"], ["notes", "Notes"], ["totp", "2FA / TOTP"]].map(([k, lbl]) => `
              <div class="form-field"><label>${lbl}</label><select data-pwi-map="${k}">${optsHtml(parsed.mapping[k] ?? -1)}</select></div>
            `).join("")}
          </div>`;
        colMapEl.querySelectorAll("[data-pwi-map]").forEach((sel) => {
          sel.onchange = () => {
            colOverrides = { ...(colOverrides || {}) };
            colOverrides[sel.dataset.pwiMap] = Number(sel.value);
            try {
              parsed = VC.parsePasswordImport(rawText, fileName, colOverrides);
              renderPreview();
            } catch (err) {
              toast(err.message, true);
            }
          };
        });
      }

      commitBtn.disabled = toImport.length === 0;
      commitBtn.textContent = `🔐 Encrypt & Import ${toImport.length} Login${toImport.length === 1 ? "" : "s"}`;

      previewEl.innerHTML = `
        <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin-bottom:8px">
          <span class="badge badge-blue">Detected: ${esc(parsed.format)}</span>
          <span class="badge badge-green">${toImport.length} to import</span>
          ${dupCount > 0 ? `<span class="badge badge-neutral">${dupCount} duplicate${dupCount === 1 ? "" : "s"}</span>` : ""}
          ${missCount > 0 ? `<span class="badge badge-amber">⚠ ${missCount} missing info (flagged after import)</span>` : ""}
        </div>
        <div class="table-wrap" style="max-height:240px;overflow:auto;border:1px solid var(--border-subtle);border-radius:9px">
          <table>
            <thead><tr><th>Name</th><th>Website / App</th><th>Username / Email</th><th>Password</th><th>Status</th></tr></thead>
            <tbody>
              ${parsed.rows.slice(0, 60).map((r) => {
                const isDup = existingKeys.has(rowKey(r));
                return `<tr style="${isDup && skipDups ? "opacity:0.45" : ""}">
                  <td>${r.title ? `<strong>${esc(r.title)}</strong>` : `<span style="color:#f5b942">Missing</span>`}</td>
                  <td class="muted" style="font-size:11.5px;max-width:170px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${r.url ? esc(r.url) : `<span style="color:#f5b942">Missing</span>`}</td>
                  <td class="pw-mono" style="font-size:11.5px">${r.username ? esc(r.username) : `<span style="color:#f5b942">Missing</span>`}</td>
                  <td class="pw-mono" style="font-size:11.5px">${r.password ? "••••••••" : `<span style="color:#f5b942">Missing</span>`}</td>
                  <td>
                    ${isDup ? `<span class="badge badge-neutral" style="font-size:10px">Dup</span>` : `<span class="badge badge-green" style="font-size:10px">New</span>`}
                    ${r.missing && r.missing.length ? `<span class="badge badge-amber" style="font-size:10px;margin-left:3px">Missing ${r.missing.length}</span>` : ""}
                  </td>
                </tr>`;
              }).join("")}
            </tbody>
          </table>
        </div>
        ${parsed.rows.length > 60 ? `<div class="muted" style="font-size:11px;margin-top:4px">Showing first 60 of ${parsed.rows.length} entries.</div>` : ""}
      `;
    };

    const loadRaw = (txt, name) => {
      rawText = txt;
      fileName = name || "";
      colOverrides = null;
      try {
        parsed = VC.parsePasswordImport(rawText, fileName, null);
        renderPreview();
      } catch (err) {
        parsed = null;
        previewEl.innerHTML = `<div class="vault-security-banner danger" style="margin-top:0"><span>⚠️</span><div>${esc(err.message)}</div></div>`;
        commitBtn.disabled = true;
      }
    };

    skipDupsCb.onchange = renderPreview;

    const dz = document.getElementById("pwi-dropzone");
    const fi = document.getElementById("pwi-file-input");
    const dlbl = document.getElementById("pwi-drop-lbl");
    const accept = async (file) => {
      if (!file) return;
      const content = await file.text();
      dlbl.textContent = `Loaded: ${file.name} (${(file.size / 1024).toFixed(1)} KB)`;
      loadRaw(content, file.name);
    };
    dz.onclick = () => fi.click();
    fi.onchange = () => accept(fi.files[0]);
    dz.ondragover = (e) => { e.preventDefault(); dz.style.borderColor = "var(--green)"; };
    dz.ondragleave = () => { dz.style.borderColor = "var(--border)"; };
    dz.ondrop = (e) => { e.preventDefault(); dz.style.borderColor = "var(--border)"; accept(e.dataTransfer.files[0]); };

    document.getElementById("pwi-parse-paste").onclick = () => {
      loadRaw(document.getElementById("pwi-paste").value, "pasted.csv");
    };

    commitBtn.onclick = async () => {
      if (!parsed) return;
      const skipDups = Boolean(skipDupsCb.checked);
      const batch = parsed.rows.filter((r) => !(skipDups && existingKeys.has(rowKey(r))));
      if (!batch.length) return;
      commitBtn.disabled = true;
      let done = 0;
      let failed = 0;
      for (const r of batch) {
        commitBtn.textContent = `Encrypting ${done + 1}/${batch.length}...`;
        try {
          const enc = await VC.encryptJson({
            title: r.title || "",
            category: r.category || "other",
            username: r.username || "",
            url: r.url || "",
            password: r.password || "",
            has_2fa: Boolean(r.has_2fa),
            notes: r.notes || "",
          });
          await api("/api/vault/items", {
            method: "POST",
            body: JSON.stringify({ vault_scope: "password", item_kind: "password", iv: enc.iv, ciphertext: enc.ciphertext }),
          });
          done++;
        } catch {
          failed++;
        }
      }
      closeModal();
      toast(`Encrypted & imported ${done} login(s)${failed ? ` (${failed} failed)` : ""}! Remember to delete the unencrypted export file.`);
      state.view = "passwords";
      renderCurrentView();
    };
  }

  async function openStartFreshModal() {
    await loadMeta();
    const hasSample = Boolean(state.meta && state.meta.has_sample_data !== false);
    const STARTER_PRESETS = [
      {
        id: "blank", icon: "✨", title: "Blank Clean Slate",
        desc: "All sections visible, classic sidebar, Basic mode — start totally fresh.",
        settings: { disabled_sections: "", layout_mode: "sidebar", mode: "basic", default_start_view: "complete_overview" },
      },
      {
        id: "finance_only", icon: "💰", title: "Finance Only",
        desc: "Pure money tracker: hides school, cars, hobbies, Spark & wellness.",
        settings: { disabled_sections: "school,assignments,vehicles,schedule,notes,spark,work_schedule,disc_golf,wellness,running,daily_checkin,planner", layout_mode: "sidebar", mode: "basic", default_start_view: "overview" },
      },
      {
        id: "student", icon: "🎓", title: "College Student",
        desc: "Finance + School, Assignments, Planner, Calendar, Reminders & Jobs.",
        settings: { disabled_sections: "spark,vehicles,disc_golf", layout_mode: "sidebar", mode: "basic", default_start_view: "planner" },
      },
      {
        id: "gig_driver", icon: "⚡", title: "Gig Driver & Hustler",
        desc: "Spark mileage, Tax Center, Vehicles, Planner, Bills & Finance.",
        settings: { disabled_sections: "school,assignments,disc_golf", layout_mode: "sidebar", mode: "basic", default_start_view: "spark" },
      },
      {
        id: "minimal_easy", icon: "🧩", title: "Minimalist / Easy Mode",
        desc: "Big iPhone-style app tiles, calm Simple mode & only core essentials.",
        settings: { disabled_sections: "spark,work_schedule,taxes,school,assignments,vehicles,schedule,notes,safe_vault,passwords,disc_golf,wellness,running,credit,metrics", layout_mode: "simple", mode: "simple", default_start_view: "complete_overview" },
      },
    ];
    let pickedPreset = "blank";
    let pickedCatPack = "advanced";
    const CAT_PACKS_UI = [
      { id: "clean", title: "Clean Slate", desc: "4 core categories, 0 rules" },
      { id: "basic", title: "Basic", desc: "17 cats, ~38 rules" },
      { id: "advanced", title: "Advanced", desc: "32 cats, ~105 rules" },
      { id: "max", title: "Max Power", desc: "56 cats, ~190 rules" },
    ];
    const html = `
      <div id="sf-step-1" style="display:flex;flex-direction:column;gap:14px">
        <div class="vault-security-banner warn" style="margin-top:0">
          <span>🧹</span>
          <div><strong>Start Fresh &amp; Full Setup Wizard:</strong> Clears all accounts, transactions, Spark logs, paystubs, goals, school, notes, vehicles, workouts, runs, planner blocks, 401(k), and sample records. Restarting the server will <strong>never</strong> switch back to sample data.</div>
        </div>
        <div>
          <div style="font-size:12px;font-weight:700;margin-bottom:8px">1. Choose your hub preset:</div>
          <div class="sf-preset-grid" id="sf-preset-grid">
            ${STARTER_PRESETS.map((p) => `
              <button type="button" class="sf-preset-card ${p.id === pickedPreset ? "active" : ""}" data-sf-preset="${p.id}">
                <span class="sf-p-title"><span>${p.icon}</span><span>${esc(p.title)}</span></span>
                <span class="sf-p-desc">${esc(p.desc)}</span>
              </button>
            `).join("")}
          </div>
        </div>
        <div>
          <div style="font-size:12px;font-weight:700;margin-bottom:8px">2. Choose your Categories &amp; Auto-Rules pack:</div>
          <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(145px,1fr));gap:8px">
            ${CAT_PACKS_UI.map((cp) => `
              <button type="button" class="sf-preset-card ${cp.id === pickedCatPack ? "active" : ""}" data-sf-catpack="${cp.id}">
                <span class="sf-p-title"><span>${esc(cp.title)}</span></span>
                <span class="sf-p-desc">${esc(cp.desc)}</span>
              </button>
            `).join("")}
          </div>
        </div>
        <div style="display:flex;justify-content:flex-end;gap:8px;flex-wrap:wrap">
          <button type="button" class="btn btn-ghost btn-sm" id="sf-cancel">Cancel</button>
          <button type="button" class="btn btn-danger btn-sm" id="sf-confirm-clear">✕ Clear All Data &amp; Apply Setup</button>
        </div>
      </div>

      <div id="sf-step-2" class="hidden" style="display:flex;flex-direction:column;gap:14px">
        <div class="vault-security-banner secure" style="margin-top:0">
          <span>✅</span>
          <div><strong>Data cleared!</strong> Your preset is active and your database will stay clean even after full server restarts.</div>
        </div>

        ${hasSample ? `
          <div id="sf-sample-box" style="background:var(--surface-2);border:1px solid var(--border);border-radius:10px;padding:12px">
            <div style="font-weight:700;font-size:13px;margin-bottom:4px">Permanently delete the <code>sample_data/</code> folder?</div>
            <div class="muted" style="font-size:11.5px;margin-bottom:10px">Removes the optional demo dataset from disk permanently. Even if you delete <code>data/</code> later, LifeLedger will rebuild a clean blank template.</div>
            <div style="display:flex;gap:8px;flex-wrap:wrap">
              <button type="button" class="btn btn-danger btn-sm" id="sf-del-sample">🗑 Permanently Delete sample_data/</button>
              <button type="button" class="btn btn-ghost btn-sm" id="sf-keep-sample">Keep for now</button>
            </div>
          </div>
        ` : ""}

        <div style="background:var(--surface-2);border:1px solid var(--border);border-radius:10px;padding:12px">
          <div style="font-weight:700;font-size:13px;margin-bottom:4px">Do you have existing data to import?</div>
          <div class="muted" style="font-size:11.5px;margin-bottom:10px">You can jump straight into restoring a LifeLedger backup or importing bank/activity files now.</div>
          <div style="display:flex;gap:8px;flex-wrap:wrap">
            <button type="button" class="btn btn-primary btn-sm" id="sf-goto-backup">⇪ Restore Backup (.json)</button>
            <button type="button" class="btn btn-ghost btn-sm" id="sf-goto-imports">⇄ Import CSV / OFX / GPS / UDisc</button>
            <button type="button" class="btn btn-ghost btn-sm" id="sf-finish">Open my hub →</button>
          </div>
        </div>
      </div>
    `;

    openModal("Start Fresh — Setup Presets", html, true);
    const step1 = document.getElementById("sf-step-1");
    const step2 = document.getElementById("sf-step-2");
    step2.style.display = "none";

    document.querySelectorAll("[data-sf-preset]").forEach((btn) => {
      btn.onclick = () => {
        pickedPreset = btn.dataset.sfPreset;
        document.querySelectorAll("[data-sf-preset]").forEach((b) => b.classList.toggle("active", b.dataset.sfPreset === pickedPreset));
      };
    });
    document.querySelectorAll("[data-sf-catpack]").forEach((btn) => {
      btn.onclick = () => {
        pickedCatPack = btn.dataset.sfCatpack;
        document.querySelectorAll("[data-sf-catpack]").forEach((b) => b.classList.toggle("active", b.dataset.sfCatpack === pickedCatPack));
      };
    });

    document.getElementById("sf-cancel").onclick = closeModal;
    document.getElementById("sf-confirm-clear").onclick = async () => {
      const btn = document.getElementById("sf-confirm-clear");
      btn.disabled = true;
      btn.textContent = "Applying...";
      try {
        await api("/api/data/clear", { method: "POST" });
        await api("/api/system/apply-category-pack", { method: "POST", body: JSON.stringify({ pack_id: pickedCatPack, replace: true }) });
        const presetObj = STARTER_PRESETS.find((p) => p.id === pickedPreset) || STARTER_PRESETS[0];
        await api("/api/settings", { method: "PUT", body: JSON.stringify(presetObj.settings) });
        if (presetObj.settings.layout_mode === "simple") state.simpleHome = true;
        else state.simpleHome = false;
        await loadMeta();
        step1.style.display = "none";
        step2.classList.remove("hidden");
        step2.style.display = "flex";
        toast(`Started fresh with "${presetObj.title}" preset!`);
        renderCurrentView();
      } catch (err) {
        toast(err.message, true);
        btn.disabled = false;
        btn.textContent = "✕ Clear All Data & Apply Preset";
      }
    };

    const delBtn = document.getElementById("sf-del-sample");
    const keepBtn = document.getElementById("sf-keep-sample");
    const sampleBox = document.getElementById("sf-sample-box");
    if (delBtn && sampleBox) {
      delBtn.onclick = async () => {
        delBtn.disabled = true;
        delBtn.textContent = "Deleting...";
        try {
          const res = await api("/api/system/delete-sample-data", {
            method: "POST",
            body: JSON.stringify({ confirm: "DELETE_SAMPLE_DATA" }),
          });
          await loadMeta();
          sampleBox.innerHTML = `<div class="pos" style="font-size:12.5px;font-weight:700">✓ ${esc(res.message || "sample_data/ permanently deleted.")}</div>`;
          toast("sample_data/ permanently deleted!");
          renderCurrentView();
        } catch (err) {
          toast(err.message, true);
          delBtn.disabled = false;
          delBtn.textContent = "🗑 Permanently Delete sample_data/";
        }
      };
    }
    if (keepBtn && sampleBox) {
      keepBtn.onclick = () => { sampleBox.style.display = "none"; };
    }

    document.getElementById("sf-goto-backup").onclick = () => {
      closeModal();
      state.view = "settings";
      state.settingsTab = "backups";
      renderCurrentView();
    };
    document.getElementById("sf-goto-imports").onclick = () => {
      closeModal();
      state.view = "settings";
      state.settingsTab = "imports";
      renderCurrentView();
    };
    document.getElementById("sf-finish").onclick = () => {
      closeModal();
      const sv = (state.meta && state.meta.settings && state.meta.settings.default_start_view) || "complete_overview";
      state.view = sv;
      renderCurrentView();
    };
  }

  /* ---------- Internal Transfer Modal & Planner Controller (Beta 2.1.A) ---------- */
  async function openTransferModal(defaultFromId = null) {
    if (!state.accounts || !state.accounts.length) {
      try {
        const res = await api("/api/accounts");
        state.accounts = res.accounts || [];
      } catch {}
    }
    if (!state.accounts || state.accounts.length < 2) {
      toast("Add at least 2 accounts to make an internal transfer.", true);
      return;
    }
    const today = new Date().toISOString().slice(0, 10);
    const fromDef = defaultFromId ? String(defaultFromId) : String(state.accounts[0].id);
    const toDefObj = state.accounts.find((a) => String(a.id) !== fromDef) || state.accounts[1];
    const accOpts = (selId) => state.accounts.map((a) =>
      `<option value="${a.id}" ${String(a.id) === String(selId) ? "selected" : ""}>${esc(a.name)} (${a.is_liability ? "owed " : ""}${money(a.balance)})</option>`
    ).join("");
    openModal("⇄ Internal Account Transfer", `
      <form id="transfer-modal-form" class="form-grid">
        <div class="form-field full">
          <div class="muted" style="font-size:12px">Atomically moves funds between two accounts without inflating your spending or income totals.</div>
        </div>
        <div class="form-field">
          <label>From Account</label>
          <select name="from_account_id" id="tr-from-sel" required>${accOpts(fromDef)}</select>
        </div>
        <div class="form-field">
          <label>To Account</label>
          <select name="to_account_id" id="tr-to-sel" required>${accOpts(toDefObj.id)}</select>
        </div>
        <div class="form-field">
          <label>Amount (\$)</label>
          <input type="number" step="0.01" min="0.01" name="amount" id="tr-amt-inp" placeholder="0.00" required />
        </div>
        <div class="form-field">
          <label>Date</label>
          <input type="date" name="date" value="${today}" required />
        </div>
        <div class="form-field full">
          <label>Description / Memo (optional)</label>
          <input type="text" name="description" placeholder="e.g. Monthly savings transfer" />
        </div>
        <div class="form-field full">
          <label>Notes (optional)</label>
          <input type="text" name="notes" placeholder="Confirmation # or extra details" />
        </div>
        <div class="form-field full" style="display:flex;justify-content:flex-end;gap:8px;margin-top:6px">
          <button type="button" class="btn btn-ghost" onclick="document.getElementById('modal-backdrop').classList.add('hidden')">Cancel</button>
          <button type="submit" class="btn btn-primary">⇄ Transfer Funds</button>
        </div>
      </form>
    `, false);
    setTimeout(() => { const el = document.getElementById("tr-amt-inp"); if (el) el.focus(); }, 30);
    document.getElementById("transfer-modal-form").onsubmit = async (e) => {
      e.preventDefault();
      try {
        const f = formToObj(e.target);
        if (f.from_account_id === f.to_account_id) {
          toast("Pick two different accounts for a transfer.", true);
          return;
        }
        const res = await api("/api/transfers", { method: "POST", body: JSON.stringify(f) });
        closeModal();
        toast(`Transferred ${money(res.amount)}: ${res.from_name} → ${res.to_name}`);
        await loadMeta();
        renderCurrentView();
      } catch (err) {
        toast(err.message, true);
      }
    };
  }

  function openPlannerBlockModal(defaults = {}) {
    const dDate = defaults.block_date || state.plannerDate || new Date().toISOString().slice(0, 10);
    const dStart = defaults.start_time || "";
    const dEnd = defaults.end_time || (dStart ? `${String(Math.min(23, parseInt(dStart.split(":")[0], 10) + 1)).padStart(2, "0")}:00` : "");
    openModal("Add Planner Time Block", `
      <form id="planner-block-form" class="form-grid">
        <div class="form-field full">
          <label>Title</label>
          <input type="text" name="title" value="${esc(defaults.title || "")}" placeholder="e.g. Study CS 2420, Gym, Oil change, Deep work" required />
        </div>
        <div class="form-field">
          <label>Date</label>
          <input type="date" name="block_date" value="${esc(dDate)}" required />
        </div>
        <div class="form-field">
          <label>Block Type</label>
          <select name="block_type">
            <option value="timeblock">Time Block</option>
            <option value="focus">Deep Focus</option>
            <option value="routine">Routine</option>
            <option value="task">All-Day Task</option>
          </select>
        </div>
        <div class="form-field">
          <label>Start Time (optional)</label>
          <input type="time" name="start_time" value="${esc(dStart)}" />
        </div>
        <div class="form-field">
          <label>End Time (optional)</label>
          <input type="time" name="end_time" value="${esc(dEnd)}" />
        </div>
        <div class="form-field">
          <label>Category</label>
          <select name="category">
            <option value="focus">Focus / Deep Work</option>
            <option value="school">School</option>
            <option value="work">Work</option>
            <option value="finance">Finance</option>
            <option value="health">Health / Fitness</option>
            <option value="errands">Errands / Life</option>
            <option value="personal">Personal / Fun</option>
          </select>
        </div>
        <div class="form-field">
          <label>Accent Color</label>
          <input type="color" name="color_hex" value="${esc(defaults.color_hex || "#00c805")}" style="height:38px;padding:3px" />
        </div>
        <input type="hidden" name="linked_type" value="${esc(defaults.linked_type || "")}" />
        <input type="hidden" name="linked_id" value="${esc(defaults.linked_id || "")}" />
        <div class="form-field full">
          <label>Notes (optional)</label>
          <textarea name="notes" rows="2" placeholder="Goals, checklist, or links..."></textarea>
        </div>
        <div class="form-field full" style="display:flex;justify-content:flex-end;gap:8px;margin-top:6px">
          <button type="button" class="btn btn-ghost" onclick="document.getElementById('modal-backdrop').classList.add('hidden')">Cancel</button>
          <button type="submit" class="btn btn-primary">+ Save Block</button>
        </div>
      </form>
    `, false);
    document.getElementById("planner-block-form").onsubmit = async (e) => {
      e.preventDefault();
      try {
        await api("/api/planner/blocks", { method: "POST", body: JSON.stringify(formToObj(e.target)) });
        closeModal();
        toast("Time block added to Planner!");
        renderCurrentView();
      } catch (err) {
        toast(err.message, true);
      }
    };
  }

  function localTodayStr() {
    const d = new Date();
    return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
  }

  /* ---------- Apple Health-Style Medications Controller (Beta 2.1.B) ---------- */
  function openMedicationModal(existing = null) {
    const m = existing || {};
    const timesStr = Array.isArray(m.times) ? m.times.join(", ") : "08:00";
    const today = localTodayStr();
    openModal(existing ? `Edit ${m.name}` : "Add Medication / Supplement", `
      <form id="med-modal-form" class="form-grid">
        <div class="form-field full">
          <label>Medication / Supplement Name</label>
          <input type="text" name="name" value="${esc(m.name || "")}" placeholder="e.g. Ibuprofen, Vitamin D3, Lisinopril" required />
        </div>
        <div class="form-field">
          <label>Type</label>
          <select name="med_type">
            ${[["prescription", "Prescription"], ["otc", "OTC (Over-the-Counter)"], ["supplement", "Supplement"], ["vitamin", "Vitamin"]].map(([v, l]) => `<option value="${v}" ${(m.med_type || "prescription") === v ? "selected" : ""}>${l}</option>`).join("")}
          </select>
        </div>
        <div class="form-field">
          <label>Form</label>
          <select name="form">
            ${["tablet", "capsule", "liquid", "gummy", "injection", "inhaler", "patch", "drops", "cream", "other"].map((f) => `<option value="${f}" ${(m.form || "tablet") === f ? "selected" : ""}>${f[0].toUpperCase() + f.slice(1)}</option>`).join("")}
          </select>
        </div>
        <div class="form-field">
          <label>Dosage Amount</label>
          <input type="number" step="any" name="dosage_amount" value="${m.dosage_amount !== null && m.dosage_amount !== undefined ? m.dosage_amount : ""}" placeholder="e.g. 200" />
        </div>
        <div class="form-field">
          <label>Unit</label>
          <select name="dosage_unit">
            ${["mg", "mcg", "g", "mL", "IU", "pill", "puff", "drop", "unit"].map((u) => `<option value="${u}" ${(m.dosage_unit || "mg") === u ? "selected" : ""}>${u}</option>`).join("")}
          </select>
        </div>
        <div class="form-field">
          <label>Schedule</label>
          <select name="schedule_type" id="med-sched-sel">
            <option value="daily" ${(m.schedule_type || "daily") === "daily" ? "selected" : ""}>Daily (scheduled times)</option>
            <option value="weekly" ${m.schedule_type === "weekly" ? "selected" : ""}>Specific Days of Week</option>
            <option value="interval" ${m.schedule_type === "interval" ? "selected" : ""}>Every N Hours</option>
            <option value="as_needed" ${m.schedule_type === "as_needed" ? "selected" : ""}>As Needed (PRN)</option>
            <option value="one_time" ${m.schedule_type === "one_time" ? "selected" : ""}>One-Time Dose</option>
          </select>
        </div>
        <div class="form-field">
          <label>Time(s) (24h, comma-sep)</label>
          <input type="text" name="times" id="med-times-inp" value="${esc(timesStr)}" placeholder="08:00, 20:00" />
          <div style="display:flex;gap:5px;flex-wrap:wrap;margin-top:5px">
            ${[["08:00", "8 AM"], ["08:00, 20:00", "2× AM+PM"], ["09:00, 21:00", "2× 9/9"], ["08:00, 14:00, 20:00", "3× Daily"], ["21:00", "Bedtime"]].map(([val, lbl]) => `<button type="button" class="btn btn-ghost btn-sm" style="padding:2px 7px;font-size:10.5px" data-med-time-preset="${val}">${lbl}</button>`).join("")}
          </div>
        </div>
        <div class="form-field">
          <label>Start Date</label>
          <input type="date" name="start_date" value="${esc(m.start_date || today)}" />
        </div>
        <div class="form-field">
          <label>End Date (optional)</label>
          <input type="date" name="end_date" value="${esc(m.end_date || "")}" />
        </div>
        <div class="form-field">
          <label>Color Code</label>
          <input type="color" name="color_hex" value="${esc(m.color_hex || "#0a84ff")}" style="height:38px;padding:3px" />
        </div>
        <div class="form-field">
          <label>Icon (emoji)</label>
          <input type="text" name="icon" value="${esc(m.icon || "💊")}" maxlength="4" />
        </div>
        <div class="form-field">
          <label>Supply Remaining (pills/doses)</label>
          <input type="number" step="any" name="pills_remaining" value="${m.pills_remaining !== null && m.pills_remaining !== undefined ? m.pills_remaining : ""}" placeholder="e.g. 30" />
        </div>
        <div class="form-field">
          <label>Low-Supply Alert At</label>
          <input type="number" step="any" name="refill_remind_at" value="${m.refill_remind_at !== null && m.refill_remind_at !== undefined ? m.refill_remind_at : 7}" />
        </div>
        <div class="form-field">
          <label>Purpose (optional)</label>
          <input type="text" name="purpose" value="${esc(m.purpose || "")}" placeholder="e.g. Headache, Daily vitamin" />
        </div>
        <div class="form-field">
          <label>Prescriber / Pharmacy (optional)</label>
          <input type="text" name="prescriber" value="${esc(m.prescriber || "")}" placeholder="Dr. Smith" />
        </div>
        <div class="form-field full">
          <label class="checkbox-row"><input type="checkbox" name="take_with_food" ${m.take_with_food ? "checked" : ""} /> Take with food / meal</label>
        </div>
        <div class="form-field full">
          <label>Notes / Side Effects (optional)</label>
          <textarea name="notes" rows="2" placeholder="Instructions, Rx #, side effects...">${esc(m.notes || "")}</textarea>
        </div>
        <div class="form-field full" style="display:flex;justify-content:flex-end;gap:8px;margin-top:6px">
          <button type="button" class="btn btn-ghost" onclick="document.getElementById('modal-backdrop').classList.add('hidden')">Cancel</button>
          <button type="submit" class="btn btn-primary">${existing ? "Save Changes" : "+ Add Medication"}</button>
        </div>
      </form>
    `, true);
    document.querySelectorAll("[data-med-time-preset]").forEach((btn) => {
      btn.onclick = () => {
        const inp = document.getElementById("med-times-inp");
        if (inp) inp.value = btn.dataset.medTimePreset;
      };
    });
    document.getElementById("med-modal-form").onsubmit = async (e) => {
      e.preventDefault();
      try {
        const f = formToObj(e.target);
        f.take_with_food = Boolean(e.target.querySelector('[name="take_with_food"]')?.checked);
        if (existing) await api(`/api/medications/${existing.id}`, { method: "PUT", body: JSON.stringify(f) });
        else await api("/api/medications", { method: "POST", body: JSON.stringify(f) });
        closeModal();
        toast(existing ? "Medication updated!" : "Medication added!");
        renderCurrentView();
      } catch (err) {
        toast(err.message, true);
      }
    };
  }

  function openOneTimeMedModal() {
    const today = localTodayStr();
    const nowT = new Date().toTimeString().slice(0, 5);
    const meds = (state.lastData.medications && state.lastData.medications.medications) || [];
    openModal("⚡ Log One-Time / As-Needed Dose", `
      <form id="med-onetime-form" class="form-grid">
        <div class="form-field full">
          <label>Pick Existing Med (or leave blank to create a new One-Time med)</label>
          <select name="existing_id" id="ot-existing-sel">
            <option value="">+ New One-Time Medication...</option>
            ${meds.map((m) => `<option value="${m.id}">${esc(m.icon || "💊")} ${esc(m.name)} (${esc(m.dosage_display || m.form)})</option>`).join("")}
          </select>
        </div>
        <div class="form-field full" id="ot-new-name-wrap">
          <label>Medication Name</label>
          <input type="text" name="name" id="ot-name-inp" placeholder="e.g. Tylenol, Advil, Allergy pill" />
        </div>
        <div class="form-field">
          <label>Dose Taken</label>
          <input type="text" name="dose_taken" placeholder="e.g. 400 mg (2 tablets)" />
        </div>
        <div class="form-field">
          <label>Date</label>
          <input type="date" name="log_date" value="${today}" required />
        </div>
        <div class="form-field">
          <label>Time</label>
          <input type="time" name="log_time" value="${nowT}" required />
        </div>
        <div class="form-field">
          <label>Reason / Notes (optional)</label>
          <input type="text" name="notes" placeholder="e.g. Headache, soreness" />
        </div>
        <div class="form-field full" style="display:flex;justify-content:flex-end;gap:8px;margin-top:6px">
          <button type="button" class="btn btn-ghost" onclick="document.getElementById('modal-backdrop').classList.add('hidden')">Cancel</button>
          <button type="submit" class="btn btn-primary">✓ Log Dose Now</button>
        </div>
      </form>
    `, false);
    const sel = document.getElementById("ot-existing-sel");
    const nw = document.getElementById("ot-new-name-wrap");
    sel.onchange = () => { nw.style.display = sel.value ? "none" : "flex"; };
    document.getElementById("med-onetime-form").onsubmit = async (e) => {
      e.preventDefault();
      try {
        const f = formToObj(e.target);
        let mid = f.existing_id ? Number(f.existing_id) : null;
        if (!mid) {
          if (!f.name || !f.name.trim()) { toast("Enter a medication name.", true); return; }
          const created = await api("/api/medications", {
            method: "POST",
            body: JSON.stringify({
              name: f.name.trim(), med_type: "otc", form: "tablet",
              schedule_type: "one_time", start_date: f.log_date, times: [f.log_time],
              color_hex: "#a78bfa", icon: "💊", purpose: f.notes || "One-time dose",
            }),
          });
          mid = created.id;
        }
        await api(`/api/medications/${mid}/log`, {
          method: "POST",
          body: JSON.stringify({
            status: "taken", log_date: f.log_date, log_time: f.log_time,
            dose_taken: f.dose_taken || "", notes: f.notes || "",
          }),
        });
        closeModal();
        toast("Dose logged!");
        renderCurrentView();
      } catch (err) {
        toast(err.message, true);
      }
    };
  }

  function bindHelpEvents() {
    const inp = document.getElementById("help-search");
    const cnt = document.getElementById("help-count");
    const apply = () => {
      const q = (state.helpSearch || "").trim().toLowerCase();
      let shown = 0;
      document.querySelectorAll("[data-help-card]").forEach((card) => {
        const ok = !q || (card.dataset.helpHay || "").includes(q);
        card.classList.toggle("hidden", !ok);
        if (ok) shown++;
      });
      if (cnt) cnt.textContent = q ? `${shown} matching guide${shown === 1 ? "" : "s"}` : `${shown} guides`;
    };
    if (inp) {
      inp.oninput = () => {
        state.helpSearch = inp.value;
        apply();
      };
      apply();
    }
    document.querySelectorAll("[data-help-settings]").forEach((btn) => {
      btn.onclick = () => {
        state.view = "settings";
        state.settingsTab = btn.dataset.helpSettings || "general";
        renderCurrentView();
      };
    });
    document.querySelectorAll("[data-help-card] [data-nav], .help-hero [data-nav]").forEach((btn) => {
      btn.onclick = () => {
        state.view = btn.dataset.nav;
        renderCurrentView();
      };
    });
    document.querySelectorAll("[data-help-card] [data-goto-import]").forEach((btn) => {
      btn.onclick = async () => {
        const targetId = btn.dataset.gotoImport;
        state.view = "settings";
        state.settingsTab = "imports";
        await renderCurrentView();
        requestAnimationFrame(() => {
          const el = document.getElementById(targetId);
          if (el) el.scrollIntoView({ behavior: "smooth", block: "center" });
        });
      };
    });
  }

  function bindMedicationsEvents() {
    const md = state.medDate || localTodayStr();
    document.querySelectorAll("[data-med-tab]").forEach((b) => {
      b.onclick = () => {
        state.medTab = b.dataset.medTab;
        const cached = state.lastData.medications;
        if (cached) {
          document.getElementById("content").innerHTML = V.renderMedications(cached, state);
          bindMedicationsEvents();
          bindDirectContentButtons();
        } else renderCurrentView();
      };
    });
    document.querySelectorAll("[data-med-nav]").forEach((b) => {
      b.onclick = () => {
        const dir = Number(b.dataset.medNav);
        if (dir === 0) state.medDate = "";
        else {
          const cur = new Date(md + "T12:00:00");
          cur.setDate(cur.getDate() + dir);
          state.medDate = cur.toISOString().slice(0, 10);
        }
        renderCurrentView();
      };
    });
    document.querySelectorAll("[data-med-take]").forEach((b) => {
      b.onclick = async () => {
        const [mid, slot] = (b.dataset.medTake || "").split("|");
        await api(`/api/medications/${mid}/log`, { method: "POST", body: JSON.stringify({ status: "taken", log_date: md, scheduled_slot: slot || "" }) });
        toast("Marked taken!");
        renderCurrentView();
      };
    });
    document.querySelectorAll("[data-med-skip]").forEach((b) => {
      b.onclick = async () => {
        const [mid, slot] = (b.dataset.medSkip || "").split("|");
        await api(`/api/medications/${mid}/log`, { method: "POST", body: JSON.stringify({ status: "skipped", log_date: md, scheduled_slot: slot || "" }) });
        toast("Marked skipped.");
        renderCurrentView();
      };
    });
    document.querySelectorAll("[data-med-quick-take]").forEach((b) => {
      b.onclick = async () => {
        await api(`/api/medications/${b.dataset.medQuickTake}/log`, { method: "POST", body: JSON.stringify({ status: "taken", log_date: md }) });
        toast("Dose logged!");
        renderCurrentView();
      };
    });
    document.querySelectorAll("[data-med-undo]").forEach((b) => {
      b.onclick = async () => {
        await api(`/api/medications/logs/${b.dataset.medUndo}`, { method: "DELETE" });
        toast("Dose undone (supply restored).");
        renderCurrentView();
      };
    });
    const logAllBtn = document.getElementById("btn-med-log-all");
    if (logAllBtn) {
      logAllBtn.onclick = async () => {
        const due = (state.lastData.medications && state.lastData.medications.due_today) || [];
        const pend = due.filter((x) => x.status === "pending");
        for (const it of pend) {
          await api(`/api/medications/${it.med_id}/log`, { method: "POST", body: JSON.stringify({ status: "taken", log_date: md, scheduled_slot: it.scheduled_slot || "" }) });
        }
        toast(`Logged ${pend.length} dose(s)!`);
        renderCurrentView();
      };
    }
    document.querySelectorAll("[data-edit-med]").forEach((b) => {
      b.onclick = () => {
        const meds = (state.lastData.medications && state.lastData.medications.medications) || [];
        const item = meds.find((x) => String(x.id) === b.dataset.editMed);
        if (item) openMedicationModal(item);
      };
    });
    document.querySelectorAll("[data-del-med]").forEach((b) => {
      b.onclick = async () => {
        if (!confirm("Delete this medication and all its dose logs?")) return;
        await api(`/api/medications/${b.dataset.delMed}`, { method: "DELETE" });
        toast("Medication deleted.");
        renderCurrentView();
      };
    });
  }

  function bindPlannerEvents() {
    document.querySelectorAll("[data-planner-view]").forEach((btn) => {
      btn.onclick = () => {
        state.plannerView = btn.dataset.plannerView;
        renderCurrentView();
      };
    });
    document.querySelectorAll("[data-planner-nav]").forEach((btn) => {
      btn.onclick = () => {
        const dir = Number(btn.dataset.plannerNav);
        if (dir === 0) {
          state.plannerDate = "";
        } else {
          const cur = state.plannerDate ? new Date(state.plannerDate + "T12:00:00") : new Date();
          const step = state.plannerView === "day" ? 1 : state.plannerView === "agenda" ? 14 : 7;
          cur.setDate(cur.getDate() + dir * step);
          state.plannerDate = cur.toISOString().slice(0, 10);
        }
        renderCurrentView();
      };
    });
    document.querySelectorAll("[data-planner-focus]").forEach((el) => {
      el.onclick = () => {
        state.plannerDate = el.dataset.plannerFocus;
        state.plannerView = "day";
        renderCurrentView();
      };
    });
    document.querySelectorAll("[data-planner-add-date]").forEach((btn) => {
      btn.onclick = (e) => {
        e.stopPropagation();
        openPlannerBlockModal({ block_date: btn.dataset.plannerAddDate });
      };
    });
    document.querySelectorAll("[data-planner-slot]").forEach((slot) => {
      slot.onclick = (e) => {
        if (e.target.closest(".planner-item, button, input")) return;
        const [dtStr, tmStr] = (slot.dataset.plannerSlot || "").split("|");
        openPlannerBlockModal({ block_date: dtStr, start_time: tmStr });
      };
    });
    document.querySelectorAll("[data-plan-inbox]").forEach((btn) => {
      btn.onclick = () => {
        openPlannerBlockModal({
          title: btn.dataset.planInbox,
          linked_type: btn.dataset.planKind || "",
          linked_id: btn.dataset.planId || "",
          block_date: btn.dataset.planDate || state.plannerDate,
          color_hex: btn.dataset.planKind === "assignment" ? "#a78bfa" : "#0a84ff",
        });
      };
    });
    document.querySelectorAll("[data-planner-toggle]").forEach((cb) => {
      cb.onchange = async () => {
        const [src, id] = (cb.dataset.plannerToggle || "").split(":");
        try {
          if (src === "planner") await api(`/api/planner/blocks/${id}/toggle`, { method: "POST", body: "{}" });
          else if (src === "reminder") await api(`/api/reminders/${id}/toggle`, { method: "POST", body: "{}" });
          renderCurrentView();
        } catch (err) {
          toast(err.message, true);
        }
      };
    });
    document.querySelectorAll("[data-del-planner-block]").forEach((btn) => {
      btn.onclick = async (e) => {
        e.stopPropagation();
        try {
          await api(`/api/planner/blocks/${btn.dataset.delPlannerBlock}`, { method: "DELETE" });
          toast("Block removed.");
          renderCurrentView();
        } catch (err) {
          toast(err.message, true);
        }
      };
    });
    const dForm = document.getElementById("planner-daily-form");
    if (dForm) {
      dForm.onsubmit = async (e) => {
        e.preventDefault();
        try {
          const payload = {
            note_date: dForm.note_date.value,
            theme_word: dForm.theme_word.value,
            top1: dForm.top1.value, top1_done: dForm.top1_done.checked,
            top2: dForm.top2.value, top2_done: dForm.top2_done.checked,
            top3: dForm.top3.value, top3_done: dForm.top3_done.checked,
            brain_dump: dForm.brain_dump ? dForm.brain_dump.value : "",
          };
          await api("/api/planner/daily", { method: "PUT", body: JSON.stringify(payload) });
          toast("Daily focus sheet saved!");
        } catch (err) {
          toast(err.message, true);
        }
      };
    }
  }

  function bindLockdownUnlockForm() {
    const ovOnlineBtn = document.getElementById("btn-lockdown-online-unlock");
    if (ovOnlineBtn) {
      ovOnlineBtn.onclick = async () => {
        const unlockedNow = await tryAutoUnlockLockdown();
        if (unlockedNow) { renderCurrentView(); return; }
        if (state.sync && state.sync.config && state.sync.config.has_token) {
          openQuickUnlockSyncModal(async () => {
            const ok = await tryAutoUnlockLockdown();
            if (ok) renderCurrentView();
          });
        } else {
          toast("No signed-in Online Account yet — enter your Lockdown passphrase above.", true);
        }
      };
    }
    const form = document.getElementById("lockdown-unlock-form");
    if (!form) return;
    form.onsubmit = async (e) => {
      e.preventDefault();
      const VC = window.PulseVaultCrypto;
      const errEl = document.getElementById("lockdown-unlock-err");
      const btn = document.getElementById("btn-lockdown-unlock");
      if (errEl) errEl.style.display = "none";
      btn.disabled = true;
      btn.textContent = "Decrypting ledger...";
      try {
        const blob = await api("/api/lockdown/blob");
        const secret = form.querySelector('[name="secret"]').value;
        const rememberCb = document.getElementById("lockdown-remember-cb");
        const remember = Boolean(rememberCb && rememberCb.checked);
        const pt = await VC.decryptLockdownPayload(secret, blob);
        if (remember && window.LifeLedgerDeviceKeys && VC.deriveLockdownKey) {
          const lk = await VC.deriveLockdownKey(secret, blob);
          await window.LifeLedgerDeviceKeys.setLockdownKey(lk, blob.kdf_salt, blob.locked_at || "");
          try { localStorage.setItem("ll_desk_stay_asked", "1"); } catch {}
        } else if (window.LifeLedgerDeviceKeys) {
          await window.LifeLedgerDeviceKeys.clearLockdownKey();
        }
        const res = await api("/api/lockdown/unlock", { method: "POST", body: JSON.stringify({ payload: pt }) });
        form.reset();
        await loadMeta();
        toast(`Ledger unlocked! Restored ${res.restored_rows} rows.`);
        renderCurrentView();
      } catch (err) {
        if (errEl) { errEl.textContent = err.message; errEl.style.display = "block"; }
      } finally {
        btn.disabled = false;
        btn.textContent = "🔓 Decrypt & Unlock Ledger";
      }
    };
  }

  async function tryAutoUnlockLockdown() {
    if (!(state.meta && state.meta.lockdown_active)) return false;
    const DK = window.LifeLedgerDeviceKeys;
    const VC = window.PulseVaultCrypto;
    const SC = window.PulseSyncCrypto;
    if (!VC || !VC.decryptLockdownWithKey) return false;
    try {
      const blob = await api("/api/lockdown/blob");
      // 1. Account-linked Lockdown Ledger (Mode A Single-Password auto-unlock)
      if (blob && blob.key_source === "account_dek") {
        const handle = SC && SC.getRuntimeKey ? SC.getRuntimeKey() : null;
        if (handle && handle.dek) {
          const pt = await VC.decryptLockdownWithKey(handle.dek, blob);
          const res = await api("/api/lockdown/unlock", { method: "POST", body: JSON.stringify({ payload: pt }) });
          await loadMeta();
          toast(`Lockdown auto-unlocked with Online Account key (${res.restored_rows} rows).`);
          return true;
        }
        return false;
      }
      // 2. Separate Master Passphrase Lockdown (Mode B / Local-only) — only if user saved device key handle
      if (!DK) return false;
      const saved = await DK.getLockdownKey();
      if (!saved || !saved.key) return false;
      if (saved.kdf_salt && blob.kdf_salt && saved.kdf_salt !== blob.kdf_salt) return false;
      const pt = await VC.decryptLockdownWithKey(saved.key, blob);
      const res = await api("/api/lockdown/unlock", { method: "POST", body: JSON.stringify({ payload: pt }) });
      await loadMeta();
      toast(`Lockdown auto-unlocked using saved device key (${res.restored_rows} rows).`);
      return true;
    } catch {
      return false;
    }
  }

  async function tryRestoreDesktopSyncKey() {
    const DK = window.LifeLedgerDeviceKeys;
    const SC = window.PulseSyncCrypto;
    if (!DK || !SC || !SC.restoreRuntimeKey) return false;
    try {
      const handle = await DK.getSyncKey();
      if (handle && handle.dek) {
        return SC.restoreRuntimeKey(handle);
      }
    } catch {}
    return false;
  }

  function bindTaxCenterEvents(data) {
    const yrSel = document.getElementById("tc-year-sel");
    if (yrSel) {
      yrSel.onchange = () => {
        state.taxCenterYear = yrSel.value;
        renderCurrentView();
      };
    }
    const prBtn = document.getElementById("tc-print-btn");
    if (prBtn) prBtn.onclick = () => window.print();
    const expBtn = document.getElementById("tc-export-json");
    if (expBtn) {
      expBtn.onclick = () => {
        const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
        const url = URL.createObjectURL(blob);
        const a = document.createElement("a");
        a.href = url;
        a.download = `lifeledger-tax-filing-summary-${data.tax_year}.json`;
        document.body.appendChild(a);
        a.click();
        a.remove();
        setTimeout(() => URL.revokeObjectURL(url), 1000);
      };
    }
    document.querySelectorAll("[data-tc-check]").forEach((cb) => {
      cb.onchange = async () => {
        const key = `tax_center_checked_${data.tax_year}`;
        const ids = Array.from(document.querySelectorAll("[data-tc-check]")).filter((el) => el.checked).map((el) => el.dataset.tcCheck);
        await api("/api/settings", { method: "PUT", body: JSON.stringify({ [key]: JSON.stringify(ids) }) });
        state.meta.settings[key] = JSON.stringify(ids);
        renderCurrentView();
      };
    });
    const mForm = document.getElementById("tc-meta-form");
    if (mForm) {
      mForm.onsubmit = async (e) => {
        e.preventDefault();
        const key = `tax_center_meta_${data.tax_year}`;
        const f = formToObj(mForm);
        await api("/api/settings", { method: "PUT", body: JSON.stringify({ [key]: JSON.stringify(f) }) });
        state.meta.settings[key] = JSON.stringify(f);
        toast(`Saved ${data.tax_year} return status!`);
      };
    }
  }

  /* ---------- Reminders & Stride Mileage Importer ---------- */
  function rerenderRemindersCached() {
    if (state.lastData.reminders) {
      document.getElementById("content").innerHTML = V.renderReminders(state.lastData.reminders, state);
      bindRemindersEvents();
      bindDirectContentButtons();
    } else {
      renderCurrentView();
    }
  }

  function parseQuickReminder(text) {
    let t = String(text || "").trim();
    let due_date = "";
    let priority = 0;
    const tags = [];
    // Extract #tags
    t = t.replace(/(^|\s)#([a-zA-Z0-9_-]+)/g, (_, sp, tag) => { tags.push(tag.toLowerCase()); return sp; });
    // Extract !priority
    t = t.replace(/\b!(urgent|p1)\b/i, () => { priority = 4; return ""; });
    t = t.replace(/\b!(high|p2)\b/i, () => { priority = 3; return ""; });
    t = t.replace(/\b!(med|medium|p3)\b/i, () => { priority = 2; return ""; });
    t = t.replace(/\b!(low|p4)\b/i, () => { priority = 1; return ""; });
    // Extract today / tomorrow
    if (/\btoday\b/i.test(t)) { due_date = todayISO(); t = t.replace(/\btoday\b/i, ""); }
    else if (/\btomorrow\b/i.test(t)) { due_date = shiftIsoDate(todayISO(), 1); t = t.replace(/\btomorrow\b/i, ""); }
    return { title: t.replace(/\s{2,}/g, " ").trim(), due_date, priority, tags: tags.join(", ") };
  }

  function bindRemindersEvents() {
    const qForm = document.getElementById("rem-quick-add-form");
    if (qForm) {
      qForm.onsubmit = async (e) => {
        e.preventDefault();
        const f = formToObj(qForm);
        const parsed = parseQuickReminder(f.quick);
        if (!parsed.title) return;
        const body = {
          title: parsed.title,
          list_id: f.list_id || null,
          due_date: parsed.due_date || (state.remSmart === "today" ? todayISO() : ""),
          priority: parsed.priority,
          tags: parsed.tags,
        };
        await api("/api/reminders", { method: "POST", body: JSON.stringify(body) });
        toast("Reminder added!");
        renderCurrentView();
      };
    }
    const rSearch = document.getElementById("rem-search-input");
    if (rSearch) {
      rSearch.oninput = () => {
        const pos = rSearch.selectionStart;
        state.remSearch = rSearch.value;
        rerenderRemindersCached();
        const el = document.getElementById("rem-search-input");
        if (el) { el.focus(); try { el.setSelectionRange(pos, pos); } catch {} }
      };
    }
    const rSort = document.getElementById("rem-sort-sel");
    if (rSort) {
      rSort.onchange = () => { state.remSort = rSort.value; rerenderRemindersCached(); };
    }
  }

  function openRemListModal() {
    const html = `
      <form id="rem-list-form" class="form-grid">
        <div class="form-field">
          <label>List Name *</label>
          <input name="name" placeholder="e.g. Fitness, Errands, Packing" required maxlength="50" />
        </div>
        <div class="form-field">
          <label>Icon (emoji)</label>
          <input name="icon" value="📋" maxlength="4" />
        </div>
        <div class="form-field full">
          <label>Color</label>
          <input type="color" name="color_hex" value="#3b82f6" style="height:38px;width:90px;padding:2px" />
        </div>
        <div class="form-field full" style="display:flex;justify-content:flex-end;gap:8px">
          <button type="button" class="btn btn-ghost btn-sm" id="rl-cancel">Cancel</button>
          <button type="submit" class="btn btn-primary btn-sm">Create List</button>
        </div>
      </form>
    `;
    openModal("New Reminder List", html, false);
    document.getElementById("rl-cancel").onclick = closeModal;
    document.getElementById("rem-list-form").onsubmit = async (e) => {
      e.preventDefault();
      const f = formToObj(e.target);
      await api("/api/reminder-lists", { method: "POST", body: JSON.stringify(f) });
      closeModal();
      toast("Reminder list created!");
      renderCurrentView();
    };
  }

  function openReminderModal(existing = null) {
    const lists = (state.lastData.reminders && state.lastData.reminders.lists) || [];
    const r = existing || {};
    let subtasks = Array.isArray(r.subtasks) ? r.subtasks.map((s) => ({ ...s })) : [];

    const html = `
      <form id="rem-item-form" class="form-grid">
        <div class="form-field full">
          <label>Title *</label>
          <input name="title" value="${esc(r.title || "")}" placeholder="What do you need to remember?" required />
        </div>
        <div class="form-field">
          <label>List</label>
          <select name="list_id">
            <option value="">Inbox</option>
            ${lists.map((l) => `<option value="${l.id}" ${Number(r.list_id) === Number(l.id) ? "selected" : ""}>${esc(l.icon)} ${esc(l.name)}</option>`).join("")}
          </select>
        </div>
        <div class="form-field">
          <label>Priority</label>
          <select name="priority">
            <option value="0" ${Number(r.priority || 0) === 0 ? "selected" : ""}>None</option>
            <option value="1" ${Number(r.priority) === 1 ? "selected" : ""}>Low (!)</option>
            <option value="2" ${Number(r.priority) === 2 ? "selected" : ""}>Medium (!!)</option>
            <option value="3" ${Number(r.priority) === 3 ? "selected" : ""}>High (!!!)</option>
            <option value="4" ${Number(r.priority) === 4 ? "selected" : ""}>Urgent (!!!!)</option>
          </select>
        </div>
        <div class="form-field">
          <label>Due Date</label>
          <input type="date" name="due_date" value="${esc(r.due_date || "")}" />
        </div>
        <div class="form-field">
          <label>Due Time</label>
          <input type="time" name="due_time" value="${esc(r.due_time || "")}" />
        </div>
        <div class="form-field">
          <label>Repeat</label>
          <select name="repeat_rule">
            ${[["", "Does not repeat"], ["daily", "Daily"], ["weekdays", "Weekdays (Mon–Fri)"], ["weekly", "Weekly"], ["biweekly", "Every 2 weeks"], ["monthly", "Monthly"], ["yearly", "Yearly"]].map(([v, l]) => `<option value="${v}" ${(r.repeat_rule || "") === v ? "selected" : ""}>${l}</option>`).join("")}
          </select>
        </div>
        <div class="form-field" style="align-self:end">
          <label style="display:flex;align-items:center;gap:8px;font-weight:700">
            <input type="checkbox" name="is_flagged" ${r.is_flagged ? "checked" : ""} /> ⚑ Flagged / Starred
          </label>
        </div>
        <div class="form-field adv-only">
          <label>Tags (comma-separated)</label>
          <input name="tags" value="${esc(r.tags || "")}" placeholder="errands, quick, phone" />
        </div>
        <div class="form-field adv-only">
          <label>Est. Minutes</label>
          <input type="number" name="est_minutes" value="${esc(r.est_minutes || "")}" placeholder="15" />
        </div>
        <div class="form-field adv-only">
          <label>Location</label>
          <input name="location" value="${esc(r.location || "")}" placeholder="Optional" />
        </div>
        <div class="form-field adv-only">
          <label>Link / URL</label>
          <input name="url" value="${esc(r.url || "")}" placeholder="https://..." />
        </div>
        <div class="form-field full">
          <label>Subtasks</label>
          <div id="rem-subtasks-wrap" style="display:flex;flex-direction:column;gap:5px;margin-bottom:6px"></div>
          <div style="display:flex;gap:6px">
            <input type="text" id="rem-subtask-new" placeholder="Add a subtask step..." />
            <button type="button" class="btn btn-ghost btn-sm" id="rem-subtask-add">+ Add</button>
          </div>
        </div>
        <div class="form-field full">
          <label>Notes</label>
          <textarea name="notes" rows="3" placeholder="Optional details...">${esc(r.notes || "")}</textarea>
        </div>
        <div class="form-field full" style="display:flex;justify-content:flex-end;gap:8px">
          <button type="button" class="btn btn-ghost btn-sm" id="rm-cancel">Cancel</button>
          <button type="submit" class="btn btn-primary btn-sm">${existing ? "Save Changes" : "Add Reminder"}</button>
        </div>
      </form>
    `;
    openModal(existing ? "Edit Reminder" : "New Reminder", html, true, { modes: true, defaultMode: "basic" });
    document.getElementById("rm-cancel").onclick = closeModal;

    const stWrap = document.getElementById("rem-subtasks-wrap");
    const renderSubs = () => {
      stWrap.innerHTML = subtasks.map((st, idx) => `
        <div style="display:flex;align-items:center;gap:8px;padding:4px 8px;background:var(--surface-2);border-radius:7px">
          <input type="checkbox" data-st-toggle="${idx}" ${st.done ? "checked" : ""} />
          <span style="flex:1;font-size:12.5px;${st.done ? "text-decoration:line-through;opacity:0.6" : ""}">${esc(st.title)}</span>
          <button type="button" class="link-btn danger" data-st-del="${idx}">×</button>
        </div>
      `).join("");
      stWrap.querySelectorAll("[data-st-toggle]").forEach((cb) => {
        cb.onchange = () => { subtasks[Number(cb.dataset.stToggle)].done = cb.checked; renderSubs(); };
      });
      stWrap.querySelectorAll("[data-st-del]").forEach((btn) => {
        btn.onclick = () => { subtasks.splice(Number(btn.dataset.stDel), 1); renderSubs(); };
      });
    };
    renderSubs();
    document.getElementById("rem-subtask-add").onclick = () => {
      const inp = document.getElementById("rem-subtask-new");
      const val = inp.value.trim();
      if (!val) return;
      subtasks.push({ id: String(Date.now()), title: val, done: false });
      inp.value = "";
      renderSubs();
    };

    document.getElementById("rem-item-form").onsubmit = async (e) => {
      e.preventDefault();
      const f = formToObj(e.target);
      const payload = {
        ...f,
        is_flagged: Boolean(e.target.querySelector('[name="is_flagged"]').checked),
        subtasks,
      };
      if (existing) await api(`/api/reminders/${existing.id}`, { method: "PUT", body: JSON.stringify(payload) });
      else await api("/api/reminders", { method: "POST", body: JSON.stringify(payload) });
      closeModal();
      toast(existing ? "Reminder updated!" : "Reminder added!");
      renderCurrentView();
    };
  }

  function openStrideImportModal() {
    let rawText = "";
    let preview = null;
    const html = `
      <div style="display:flex;flex-direction:column;gap:12px">
        <div class="vault-security-banner warn" style="margin-top:0">
          <span>🧪</span>
          <div><strong>Beta Feature:</strong> Import <strong>Stride Mileage Tracker</strong> CSV exports (automatically grouped into Mon–Sun weeks for Walmart Spark), Stride Income/Expense CSVs, or custom Spark/ONE Pay earnings CSVs.</div>
        </div>
        <div id="stride-dz" style="border:2px dashed var(--border);border-radius:11px;padding:18px;text-align:center;cursor:pointer;background:var(--surface-2)">
          <div style="font-size:20px;margin-bottom:4px">⇪</div>
          <div id="stride-dz-lbl" style="font-weight:700;font-size:13px">Drop a Stride / Spark CSV file here, or click to browse</div>
          <input type="file" id="stride-file-inp" accept=".csv,.txt,text/csv" class="hidden" />
        </div>
        <div class="grid g-2">
          <div class="form-field">
            <label>Filter Purpose (Stride)</label>
            <select id="stride-purpose-filter">
              <option value="all">All drives / rows</option>
              <option value="business">Business only (skip Personal/Commute)</option>
            </select>
          </div>
          <div class="form-field">
            <label>If Week Already Exists in Spark</label>
            <select id="stride-merge-mode">
              <option value="add">Add onto existing week</option>
              <option value="replace_miles">Replace mileage only (keep pay)</option>
              <option value="skip_existing">Skip existing weeks</option>
            </select>
          </div>
        </div>
        <div id="stride-preview"></div>
        <div style="display:flex;justify-content:flex-end;gap:8px;padding-top:8px;border-top:1px solid var(--border-subtle)">
          <button type="button" class="btn btn-ghost btn-sm" id="stride-cancel">Cancel</button>
          <button type="button" class="btn btn-primary btn-sm" id="stride-commit" disabled>Import Weeks into Spark</button>
        </div>
      </div>
    `;
    openModal("⇪ Import Stride Mileage / Spark CSV", html, true);
    document.getElementById("stride-cancel").onclick = closeModal;

    const prevEl = document.getElementById("stride-preview");
    const commitBtn = document.getElementById("stride-commit");
    const runPreview = async () => {
      if (!rawText) return;
      try {
        preview = await api("/api/spark/import-stride-preview", {
          method: "POST",
          body: JSON.stringify({ content: rawText, filter_purpose: document.getElementById("stride-purpose-filter").value }),
        });
        commitBtn.disabled = !(preview.weeks && preview.weeks.length);
        commitBtn.textContent = `Import ${preview.weeks.length} Week${preview.weeks.length === 1 ? "" : "s"}`;
        prevEl.innerHTML = `
          <div style="display:flex;gap:8px;flex-wrap:wrap;margin-bottom:8px">
            <span class="badge badge-blue">Detected: ${esc(preview.format)}</span>
            <span class="badge badge-green">${preview.rows_parsed} rows → ${preview.weeks.length} week(s)</span>
            <span class="badge badge-amber">${preview.total_miles} mi total</span>
            ${preview.total_earnings > 0 ? `<span class="badge badge-green">${money(preview.total_earnings)} earnings</span>` : ""}
            ${preview.existing_weeks_count > 0 ? `<span class="badge badge-neutral">${preview.existing_weeks_count} already in Spark</span>` : ""}
          </div>
          <div class="table-wrap" style="max-height:220px;overflow:auto;border:1px solid var(--border-subtle);border-radius:9px">
            <table>
              <thead><tr><th>Week (Mon–Sun)</th><th class="right">Drives</th><th class="right">Miles</th><th class="right">Earnings</th><th>Status</th></tr></thead>
              <tbody>
                ${preview.weeks.map((w) => `<tr>
                  <td class="num">${esc(w.week_start)} → ${esc(w.week_end)}</td>
                  <td class="right num">${w.row_count}</td>
                  <td class="right num"><strong>${w.mileage}</strong> mi</td>
                  <td class="right num">${money(w.base_pay + w.tips + w.incentives)}</td>
                  <td>${w.exists ? `<span class="badge badge-amber" style="font-size:10px">Exists (${w.existing_miles} mi)</span>` : `<span class="badge badge-green" style="font-size:10px">New</span>`}</td>
                </tr>`).join("")}
              </tbody>
            </table>
          </div>
        `;
      } catch (err) {
        prevEl.innerHTML = `<div class="vault-security-banner danger" style="margin-top:0"><span>⚠️</span><div>${esc(err.message)}</div></div>`;
        commitBtn.disabled = true;
      }
    };

    document.getElementById("stride-purpose-filter").onchange = runPreview;
    const dz = document.getElementById("stride-dz");
    const fi = document.getElementById("stride-file-inp");
    const lbl = document.getElementById("stride-dz-lbl");
    const accept = async (file) => {
      if (!file) return;
      rawText = await file.text();
      lbl.textContent = `Loaded: ${file.name} (${(file.size / 1024).toFixed(1)} KB)`;
      runPreview();
    };
    dz.onclick = () => fi.click();
    fi.onchange = () => accept(fi.files[0]);
    dz.ondragover = (e) => { e.preventDefault(); dz.style.borderColor = "var(--green)"; };
    dz.ondragleave = () => { dz.style.borderColor = "var(--border)"; };
    dz.ondrop = (e) => { e.preventDefault(); dz.style.borderColor = "var(--border)"; accept(e.dataTransfer.files[0]); };

    commitBtn.onclick = async () => {
      if (!preview || !preview.weeks.length) return;
      commitBtn.disabled = true;
      commitBtn.textContent = "Importing...";
      try {
        const res = await api("/api/spark/import-stride-commit", {
          method: "POST",
          body: JSON.stringify({
            weeks: preview.weeks,
            mode: document.getElementById("stride-merge-mode").value,
            source_label: preview.format,
          }),
        });
        closeModal();
        toast(`Imported ${res.inserted_weeks} new & updated ${res.updated_weeks} week(s) (${res.total_miles} mi)!`);
        state.view = "spark";
        renderCurrentView();
      } catch (err) {
        toast(err.message, true);
        commitBtn.disabled = false;
      }
    };
  }

  function openNoteFolderModal() {
    const html = `
      <form id="note-folder-form" class="form-grid">
        <div class="form-field full">
          <label>Folder Name *</label>
          <input name="name" id="nf-name-input" placeholder="e.g. School, Receipts, Ideas" required maxlength="60" />
        </div>
        <div class="form-field full">
          <label>Color</label>
          <input type="color" name="color" value="#3b82f6" style="height:38px;padding:2px;width:90px" />
        </div>
        <div class="form-field full" style="display:flex;justify-content:flex-end;gap:8px">
          <button type="button" class="btn btn-ghost btn-sm" id="nf-cancel">Cancel</button>
          <button type="submit" class="btn btn-primary btn-sm">Create Folder</button>
        </div>
      </form>
    `;
    openModal("New Note Folder", html, false);
    document.getElementById("nf-cancel").onclick = closeModal;
    setTimeout(() => { const el = document.getElementById("nf-name-input"); if (el) el.focus(); }, 30);
    document.getElementById("note-folder-form").onsubmit = async (e) => {
      e.preventDefault();
      const f = formToObj(e.target);
      const name = String(f.name || "").trim();
      if (!name) return;
      try {
        await api("/api/note-folders", { method: "POST", body: JSON.stringify({ name, color: f.color || "#3b82f6" }) });
        closeModal();
        toast("Folder created!");
        renderCurrentView();
      } catch (err) {
        toast(err.message, true);
      }
    };
  }

  function openGoalContribModal(goal, sign) {
    const isAdd = sign > 0;
    const html = `
      <form id="goal-contrib-form" class="form-grid">
        <div class="form-field full">
          <label>${isAdd ? "Amount to Add ($)" : "Amount to Withdraw ($)"}</label>
          <input type="number" step="0.01" min="0.01" name="amount" id="gc-amt-input" value="25" required />
        </div>
        <div class="form-field full" style="display:flex;justify-content:flex-end;gap:8px">
          <button type="button" class="btn btn-ghost btn-sm" id="gc-cancel">Cancel</button>
          <button type="submit" class="btn btn-primary btn-sm">${isAdd ? "Add Funds" : "Withdraw"}</button>
        </div>
      </form>
    `;
    openModal(`${isAdd ? "Add Funds to" : "Withdraw from"} ${goal?.name || "Goal"}`, html, false);
    document.getElementById("gc-cancel").onclick = closeModal;
    setTimeout(() => { const el = document.getElementById("gc-amt-input"); if (el) { el.focus(); el.select(); } }, 30);
    document.getElementById("goal-contrib-form").onsubmit = async (e) => {
      e.preventDefault();
      const f = formToObj(e.target);
      const amt = Math.abs(parseFloat(f.amount));
      if (!amt || isNaN(amt)) return;
      try {
        await api(`/api/goals/${goal.id}/contribute`, { method: "PUT", body: JSON.stringify({ amount: sign * amt }) });
        closeModal();
        toast(isAdd ? `Added ${money(amt)} to goal!` : `Withdrew ${money(amt)} from goal`);
        renderCurrentView();
      } catch (err) {
        toast(err.message, true);
      }
    };
  }

  function rerenderCalendarCached() {
    if (state.lastData.calendar) {
      document.getElementById("content").innerHTML = V.renderCalendar(state.lastData.calendar, state);
      bindCalendarEvents();
      bindDirectContentButtons();
    } else {
      renderCurrentView();
    }
  }

  function shiftIsoDate(iso, deltaDays) {
    const p = String(iso || todayISO()).split("-").map(Number);
    const dt = p.length === 3 && p[0] ? new Date(p[0], p[1] - 1, p[2]) : new Date();
    dt.setDate(dt.getDate() + deltaDays);
    return `${dt.getFullYear()}-${String(dt.getMonth() + 1).padStart(2, "0")}-${String(dt.getDate()).padStart(2, "0")}`;
  }

  const CAL_PRESET_KINDS = {
    ALL: null,
    money: ["shift", "payday", "bill", "subscription", "credit"],
    fitness: ["running", "wellness", "disc_golf"],
    life: ["assignment", "school", "appointment", "upkeep", "vehicle", "goal", "external"],
  };

  function bindCalendarEvents() {
    const cfToggle = document.getElementById("cal-cashflow-toggle");
    if (cfToggle) {
      cfToggle.onchange = () => {
        state.calShowCashflow = Boolean(cfToggle.checked);
        rerenderCalendarCached();
      };
    }

    const syncAll = async (btn) => {
      if (btn) { btn.disabled = true; btn.textContent = "↻ Syncing..."; }
      try {
        const res = await api("/api/calendar/feeds/sync-all", { method: "POST", body: "{}" });
        toast(`Synced ${res.synced_feeds} calendar(s) (${res.total_events} events)${res.failed_feeds ? `, ${res.failed_feeds} failed` : ""}`);
        renderCurrentView();
      } catch (err) {
        toast(err.message, true);
        if (btn) { btn.disabled = false; btn.textContent = "↻ Sync All"; }
      }
    };
    const s1 = document.getElementById("btn-cal-sync-all");
    if (s1) s1.onclick = () => syncAll(s1);
    const s2 = document.getElementById("btn-cal-sync-all-2");
    if (s2) s2.onclick = () => syncAll(s2);

    const fForm = document.getElementById("cal-feed-add-form");
    if (fForm) {
      fForm.onsubmit = async (e) => {
        e.preventDefault();
        const btn = fForm.querySelector('button[type="submit"]');
        if (btn) { btn.disabled = true; btn.textContent = "Syncing..."; }
        try {
          const res = await api("/api/calendar/feeds", { method: "POST", body: JSON.stringify(formToObj(fForm)) });
          toast(res.status || "Calendar feed added!");
          renderCurrentView();
        } catch (err) {
          toast(err.message, true);
          if (btn) { btn.disabled = false; btn.textContent = "+ Add & Sync Feed"; }
        }
      };
    }

    const dz = document.getElementById("ics-dropzone");
    const inp = document.getElementById("ics-file-input");
    const handleIcs = async (file) => {
      if (!file) return;
      try {
        const content = await file.text();
        const res = await api("/api/calendar/feeds/import-ics", {
          method: "POST",
          body: JSON.stringify({ content, name: file.name.replace(/\.ics$/i, "") }),
        });
        toast(`Imported ${res.event_count} event(s) from ${res.name}!`);
        renderCurrentView();
      } catch (err) {
        toast(`ICS import failed: ${err.message}`, true);
      }
    };
    if (dz && inp) {
      dz.onclick = () => inp.click();
      inp.onchange = () => handleIcs(inp.files[0]);
      dz.ondragover = (e) => { e.preventDefault(); dz.classList.add("dragover"); };
      dz.ondragleave = () => dz.classList.remove("dragover");
      dz.ondrop = (e) => { e.preventDefault(); dz.classList.remove("dragover"); handleIcs(e.dataTransfer.files[0]); };
    }
  }

  function openTimeOffModal(existing = null) {
    const jobs = state.jobs || (state.lastData.work_schedule && state.lastData.work_schedule.jobs) || [];
    const today = new Date().toISOString().slice(0, 10);
    const to = existing || { job_id: "", start_date: today, end_date: today, time_off_type: "PTO", status: "pending", paid_hours: 0, hourly_rate: "", notes: "" };
    const html = `
      <form id="time-off-form" class="form-grid">
        <div class="form-field">
          <label>Job (or All Jobs)</label>
          <select name="job_id">
            <option value="">All Jobs</option>
            ${jobs.map((j) => `<option value="${j.id}" ${String(to.job_id || "") === String(j.id) ? "selected" : ""}>${esc(j.name)} (${money(j.hourly_rate)}/hr)</option>`).join("")}
          </select>
        </div>
        <div class="form-field">
          <label>Type</label>
          <select name="time_off_type">
            ${["PTO", "Vacation", "Sick", "Personal", "Unpaid", "Holiday", "Requested"].map((t) => `<option value="${t}" ${to.time_off_type === t ? "selected" : ""}>${t}</option>`).join("")}
          </select>
        </div>
        <div class="form-field">
          <label>Start Date</label>
          <input type="date" name="start_date" value="${esc(to.start_date)}" required />
        </div>
        <div class="form-field">
          <label>End Date</label>
          <input type="date" name="end_date" value="${esc(to.end_date)}" required />
        </div>
        <div class="form-field">
          <label>Status</label>
          <select name="status">
            ${[["pending", "Pending"], ["approved", "Approved (Overrides Schedule)"], ["declined", "Declined"], ["cancelled", "Cancelled"]].map(([v, l]) => `<option value="${v}" ${to.status === v ? "selected" : ""}>${l}</option>`).join("")}
          </select>
        </div>
        <div class="form-field">
          <label>Paid Hours (PTO / Sick — 0 if unpaid)</label>
          <input type="number" step="0.25" min="0" name="paid_hours" value="${esc(to.paid_hours || 0)}" />
        </div>
        <div class="form-field full">
          <label>Notes</label>
          <input type="text" name="notes" placeholder="e.g. Family trip, doctor visit..." value="${esc(to.notes || "")}" />
        </div>
        <div class="form-field full" style="display:flex;justify-content:flex-end;gap:8px">
          <button type="button" class="btn btn-ghost btn-sm" id="to-cancel">Cancel</button>
          <button type="submit" class="btn btn-primary btn-sm">${existing ? "Save Changes" : "Save Time Off"}</button>
        </div>
      </form>
    `;
    openModal(existing ? "Edit Time Off Request" : "🌴 Request Time Off", html, false);
    document.getElementById("to-cancel").onclick = closeModal;
    document.getElementById("time-off-form").onsubmit = async (e) => {
      e.preventDefault();
      try {
        const f = formToObj(e.target);
        if (existing) await api(`/api/time-off/${existing.id}`, { method: "PUT", body: JSON.stringify(f) });
        else await api("/api/time-off", { method: "POST", body: JSON.stringify(f) });
        closeModal();
        toast(existing ? "Time off updated!" : "Time off saved!");
        renderCurrentView();
      } catch (err) { toast(err.message, true); }
    };
  }

  async function openIconPickerModal(table, id, curIcon = "") {
    let customIcons = state.lastData.customIcons || [];
    try {
      const res = await api("/api/icons");
      customIcons = res.icons || [];
      state.lastData.customIcons = customIcons;
    } catch {}
    const save = async (iconVal) => {
      try {
        await api("/api/icon", { method: "PUT", body: JSON.stringify({ table, id: Number(id), icon: iconVal }) });
        closeModal();
        toast(iconVal ? "Icon updated!" : "Icon cleared!");
        renderCurrentView();
      } catch (err) { toast(err.message, true); }
    };
    const customHtml = customIcons.length
      ? `<div style="margin-bottom:14px"><div class="muted" style="font-size:11px;font-weight:700;margin-bottom:6px">Your Custom Uploaded Icons</div><div class="icon-grid">${customIcons.map((ic) => `<button type="button" class="icon-choice ${curIcon === ic.url ? "active" : ""}" data-ip-val="${esc(ic.url)}" title="${esc(ic.filename)}"><img src="${esc(ic.url)}" alt="${esc(ic.filename)}" /></button>`).join("")}</div></div>`
      : `<div class="muted" style="font-size:11.5px;margin-bottom:12px">Upload custom PNG/SVG icons anytime in <strong>Settings → Appearance → Icons</strong>.</div>`;
    const builtHtml = (V.BUILTIN_ICONS || []).map((grp) => `
      <div style="margin-bottom:12px">
        <div class="muted" style="font-size:11px;font-weight:700;margin-bottom:5px">${esc(grp.name)}</div>
        <div class="icon-grid">${grp.icons.map((emo) => `<button type="button" class="icon-choice ${curIcon === emo ? "active" : ""}" data-ip-val="${esc(emo)}">${emo}</button>`).join("")}</div>
      </div>
    `).join("");
    openModal("Choose Icon", `
      <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;margin-bottom:12px;flex-wrap:wrap">
        <span class="muted" style="font-size:12px">Pick a built-in emoji or custom uploaded icon</span>
        <button type="button" class="btn btn-ghost btn-sm" id="ip-clear-btn">Clear Icon</button>
      </div>
      ${customHtml}
      ${builtHtml}
    `, true);
    document.getElementById("ip-clear-btn").onclick = () => save("");
    document.querySelectorAll("[data-ip-val]").forEach((b) => {
      b.onclick = () => save(b.dataset.ipVal);
    });
  }

  /* ---------- Global Delegated Events + Direct Button Binding ---------- */
  const DIRECT_BTN_SELECTOR = [
    "[data-action]",
    "[data-settings-tab]",
    "[data-dg-tab]",
    "[data-dg-bag-filter]",
    "[data-run-tab]",
    "[data-run-filter]",
    "[data-run-weeks]",
    "[data-well-tab]",
    "[data-well-metric]",
    "[data-sub-tab]",
    "[data-sub-filter]",
    "[data-veh-tab]",
    "[data-sched-tab]",
    "[data-credit-bureau]",
    "[data-tx-tab]",
    "[data-range]",
    "[data-edit-disc]",
    "[data-edit-dg-round]",
    "[data-view-dg-round]",
    "[data-view-workout]",
    "[data-edit-pb]",
    "[data-revert-pb]",
    "[data-edit-run]",
    "[data-view-run]",
    "[data-edit-shoe]",
    "[data-toggle-shoe]",
    "[data-edit-vehicle]",
    "[data-select-vehicle]",
    "[data-complete-maint]",
    "[data-add-maint]",
    "[data-add-vrec]",
    "[data-update-odo]",
    "[data-make-payment]",
    "[data-pay-installment]",
    "[data-edit-sub]",
    "[data-charge-sub]",
    "[data-toggle-sub]",
    "[data-quick-pay-sub]",
    "[data-edit-credit]",
    "[data-toggle-assign]",
    "[data-edit-assign]",
    "[data-assign-course-pill]",
    "[data-complete-upkeep]",
    "[data-appt-status]",
    "[data-cal-nav]",
    "[data-cal-tab]",
    "[data-cal-day]",
    "[data-cal-ev-key]",
    "[data-cal-kind]",
    "[data-cal-preset]",
    "[data-cal-hide-empty]",
    "[data-spark-odo-toggle]",
    "[data-checkin-override]",
    "[data-rem-smart]",
    "[data-rem-src-toggle]",
    "[data-rem-toggle]",
    "[data-rem-flag]",
    "[data-rem-snooze]",
    "[data-rem-edit]",
    "[data-rem-del]",
    "[data-rem-tag]",
    "[data-vault-tab]",
    "[data-vault-filter]",
    "[data-view-vault-item]",
    "[data-edit-vault-item]",
    "[data-del-vault-item]",
    "[data-pw-cat]",
    "[data-copy-pw-user]",
    "[data-copy-pw-val]",
    "[data-toggle-pw-reveal]",
    "[data-edit-pw]",
    "[data-del-pw]",
    "[data-goto-import]",
    "[data-open-importer]",
    "[data-sync-cal-feed]",
    "[data-toggle-cal-feed]",
    "[data-del-cal-feed]",
    "[data-chart-setting]",
    "[data-edit-cat]",
    "[data-del-cat]",
    "[data-rule-for-cat]",
    "[data-pick-icon]",
    "[data-to-status]",
    "[data-edit-to]",
    "[data-del-to]",
    "[data-transfer-from]",
  ].join(", ");

  function bindDirectContentButtons() {
    const content = document.getElementById("content");
    if (!content) return;
    content.querySelectorAll(DIRECT_BTN_SELECTOR).forEach((btn) => {
      if (!btn.onclick) btn.onclick = handleDelegatedClick;
    });
  }

  async function handleDelegatedClick(rawEvent) {
    if (rawEvent && rawEvent.__pulseHandled) return;
    const rawTarget = rawEvent && rawEvent.target;
    const targetEl = rawTarget && typeof rawTarget.closest === "function" ? rawTarget : (rawTarget && rawTarget.parentElement) || null;
    if (!targetEl) return;
    // Never hijack clicks inside form text controls or their labels (prevents focus loss on mouseup in Electron/Wayland)
    const _tag = targetEl.tagName;
    if (_tag === "TEXTAREA" || _tag === "SELECT" || _tag === "OPTION" || _tag === "LABEL") return;
    if (_tag === "INPUT") {
      const _it = (targetEl.type || "text").toLowerCase();
      if (_it !== "checkbox" && _it !== "radio" && _it !== "button" && _it !== "submit") return;
    }
    if (rawEvent) rawEvent.__pulseHandled = true;
    const e = {
      target: targetEl,
      preventDefault: () => rawEvent.preventDefault && rawEvent.preventDefault(),
      stopPropagation: () => rawEvent.stopPropagation && rawEvent.stopPropagation(),
    };
    try {
    // Collapsible sidebar tree toggle
    const treeToggle = e.target.closest("[data-tree-toggle]");
    if (treeToggle) {
      const k = treeToggle.dataset.treeToggle;
      state.openTrees[k] = !state.openTrees[k];
      updateChrome();
      return;
    }

    const navBtn = e.target.closest("[data-view], [data-nav]");
    if (navBtn) {
      e.preventDefault();
      state.simpleHome = false;
      state.view = navBtn.dataset.view || navBtn.dataset.nav;
      if (state.view === "household") {
        state.view = "settings";
        state.settingsTab = "joint";
        loadJointState({ rerender: true }).catch(() => {});
      }
      if (state.view === "my_data") {
        state.view = "settings";
        state.settingsTab = "storage";
        loadStorageState({ includeSync: true, rerender: true }).catch(() => {});
      }
      if (state.view === "settings" && navBtn.dataset.settingsTab) {
        state.settingsTab = navBtn.dataset.settingsTab;
      }
      if (state.view === "tax_center" || state.view === "taxes") {
        state.openTrees.taxes = true;
      }
      if (navBtn.dataset.subtab) {
        if (state.view === "disc_golf") {
          state.dgTab = navBtn.dataset.subtab;
          state.openTrees.disc_golf = true;
        } else if (state.view === "wellness") {
          state.wellnessTab = navBtn.dataset.subtab;
          state.openTrees.wellness = true;
          state.openTrees.fitness = true;
        } else if (state.view === "running") {
          state.runTab = navBtn.dataset.subtab;
          state.openTrees.running = true;
          state.openTrees.fitness = true;
        }
      }
      document.getElementById("sidebar").classList.remove("open");
      renderCurrentView();
      return;
    }

    const modeBtn = e.target.closest(".mode-btn[data-mode]");
    if (modeBtn) {
      state.mode = modeBtn.dataset.mode;
      await api("/api/settings", { method: "POST", body: JSON.stringify({ mode: state.mode }) });
      state.meta.settings.mode = state.mode;
      renderCurrentView();
      return;
    }

    const tfBtn = e.target.closest("[data-range]");
    if (tfBtn) {
      state.range = tfBtn.dataset.range;
      renderCurrentView();
      return;
    }

    const txTabBtn = e.target.closest("[data-tx-tab]");
    if (txTabBtn) {
      state.txTab = txTabBtn.dataset.txTab;
      renderCurrentView();
      return;
    }

    const chartPill = e.target.closest("[data-chart-setting]");
    if (chartPill) {
      e.preventDefault();
      const sKey = chartPill.dataset.chartSetting;
      const sVal = chartPill.dataset.chartVal;
      if (sKey && sVal) {
        state.meta.settings[sKey] = sVal;
        if (V && V.setChartPrefs) V.setChartPrefs(state.meta.settings);
        const group = chartPill.closest(".chart-type-pills");
        if (group) group.querySelectorAll(".chart-type-btn").forEach((b) => b.classList.toggle("active", b.dataset.chartVal === sVal));
        api("/api/settings", { method: "POST", body: JSON.stringify({ [sKey]: sVal }) }).catch((err) => toast(err.message, true));
        if (state.view === "running" && state.lastData.running) drawRunningCharts(state.lastData.running);
        else if (state.view === "wellness" && state.lastData.wellness) drawWellnessCharts(state.lastData.wellness);
        else if (state.view === "disc_golf" && state.lastData.disc_golf) drawDiscGolfCharts(state.lastData.disc_golf);
        else if (state.view === "subscriptions" && state.lastData.subscriptions) drawSubscriptionCharts(state.lastData.subscriptions);
        else if (state.view === "metrics" && state.lastData.metrics) drawMetricsCharts(state.lastData.metrics);
        else if (state.view === "credit" && state.lastData.credit) drawCreditCharts(state.lastData.credit);
      }
      return;
    }

    const editCatBtn = e.target.closest("[data-edit-cat]");
    if (editCatBtn) {
      const cat = ((state.lastData.settingsBundle && state.lastData.settingsBundle.categoryObjs) || []).find((x) => String(x.id) === editCatBtn.dataset.editCat);
      if (cat) openCategoryModal(cat);
      return;
    }

    const delCatBtn = e.target.closest("[data-del-cat]");
    if (delCatBtn) {
      if (!confirm("Delete this category? Existing transactions will keep their text label.")) return;
      await api("/api/categories/" + delCatBtn.dataset.delCat, { method: "DELETE" });
      await loadMeta();
      toast("Category deleted");
      renderCurrentView();
      return;
    }

    const ruleForCat = e.target.closest("[data-rule-for-cat]");
    if (ruleForCat) {
      const sel = document.querySelector('#rule-add-form select[name="category"]');
      const pat = document.querySelector('#rule-add-form input[name="pattern"]');
      if (sel) sel.value = ruleForCat.dataset.ruleForCat;
      if (pat) {
        pat.scrollIntoView({ behavior: "smooth", block: "center" });
        pat.focus();
      }
      return;
    }

    const gotoImp = e.target.closest("[data-goto-import]");
    if (gotoImp) {
      const targetId = gotoImp.dataset.gotoImport;
      state.view = "settings";
      state.settingsTab = "imports";
      await renderCurrentView();
      if (targetId) {
        requestAnimationFrame(() => {
          const el = document.getElementById(targetId);
          if (el) {
            el.scrollIntoView({ behavior: "smooth", block: "center" });
            el.style.boxShadow = "0 0 0 2px var(--green)";
            setTimeout(() => { el.style.boxShadow = ""; }, 1800);
          }
        });
      }
      return;
    }

    const openImp = e.target.closest("[data-open-importer]");
    if (openImp) {
      const kind = openImp.dataset.openImporter;
      if (kind === "finance") { state.view = "transactions"; state.txTab = "import"; renderCurrentView(); }
      else if (kind === "running") { state.view = "running"; state.runTab = "import"; renderCurrentView(); }
      else if (kind === "calendar") { state.view = "calendar"; state.calTab = "feeds"; renderCurrentView(); }
      return;
    }

    const calTabBtn = e.target.closest("[data-cal-tab]");
    if (calTabBtn) {
      state.calTab = calTabBtn.dataset.calTab;
      if ((state.calTab === "week" || state.calTab === "day") && !state.calSelectedDay) {
        const d = state.lastData.calendar;
        const mPref = `${state.calYear}-${String(state.calMonth).padStart(2, "0")}`;
        state.calSelectedDay = d && String(d.today || "").startsWith(mPref) ? d.today : `${mPref}-01`;
      }
      rerenderCalendarCached();
      return;
    }

    const syncFeedBtn = e.target.closest("[data-sync-cal-feed]");
    if (syncFeedBtn) {
      const fid = syncFeedBtn.dataset.syncCalFeed;
      syncFeedBtn.disabled = true;
      syncFeedBtn.textContent = "↻ ...";
      try {
        const res = await api(`/api/calendar/feeds/${fid}/sync`, { method: "POST", body: "{}" });
        toast(res.status || `Synced ${res.event_count} events`);
        renderCurrentView();
      } catch (err) {
        toast(err.message, true);
        syncFeedBtn.disabled = false;
        syncFeedBtn.textContent = "↻ Sync";
      }
      return;
    }

    const togFeedBtn = e.target.closest("[data-toggle-cal-feed]");
    if (togFeedBtn) {
      const fid = Number(togFeedBtn.dataset.toggleCalFeed);
      const fd = ((state.lastData.calendar && state.lastData.calendar.feeds) || []).find((x) => x.id === fid);
      if (fd) {
        await api(`/api/calendar/feeds/${fid}`, { method: "PUT", body: JSON.stringify({ ...fd, is_enabled: !fd.is_enabled }) });
        toast(fd.is_enabled ? "Calendar hidden" : "Calendar visible");
        renderCurrentView();
      }
      return;
    }

    const delFeedBtn = e.target.closest("[data-del-cal-feed]");
    if (delFeedBtn) {
      if (!confirm("Remove this calendar feed and its synced events?")) return;
      await api(`/api/calendar/feeds/${delFeedBtn.dataset.delCalFeed}`, { method: "DELETE" });
      toast("Calendar feed removed");
      renderCurrentView();
      return;
    }

    const fwOpenBtn = e.target && e.target.closest ? e.target.closest("[data-fw-open]") : null;
    if (fwOpenBtn) { e.preventDefault(); openFeatureWizardModal(fwOpenBtn.dataset.fwOpen); return; }
    const fwSkipBtn = e.target && e.target.closest ? e.target.closest("[data-fw-skip]") : null;
    if (fwSkipBtn) { e.preventDefault(); skipFeatureWizard(fwSkipBtn.dataset.fwSkip); return; }

    const setTabBtn = e.target && e.target.closest ? e.target.closest("[data-settings-tab]") : null;
    if (setTabBtn) {
      e.preventDefault();
      const nextSt = setTabBtn.dataset.settingsTab;
      state.view = "settings";
      state.settingsTab = nextSt;
      const cached = state.lastData.settingsBundle;
      if (cached) {
        document.getElementById("content").innerHTML = V.renderSettings(cached.settings, cached.rules, cached.budgets, state.meta.categories, cached.logs, cached.diag, state, cached.categoryObjs || []);
        bindSettingsEvents();
      } else {
        renderCurrentView();
      }
      if (nextSt === "joint") loadJointState({ rerender: true }).catch(() => {});
      if (nextSt === "storage") loadStorageState({ includeSync: true, rerender: true }).catch(() => {});
      if (nextSt === "sync" || nextSt === "online_account") loadSyncState({ includeRemote: true, rerender: true }).catch(() => {});
      return;
    }

    const act = e.target.closest("[data-action]");
    if (act) {
      const a = act.dataset.action;
      if (a === "add-tx") openTransactionModal();
      else if (a === "transfer-funds") openTransferModal();
      else if (a === "add-planner-block") openPlannerBlockModal({ block_date: state.plannerDate || new Date().toISOString().slice(0, 10) });
      else if (a === "add-medication") openMedicationModal(null);
      else if (a === "log-onetime-med") openOneTimeMedModal();
      else if (a === "add-sub") openSubscriptionModal();
      else if (a === "add-credit") openCreditModal();
      else if (a === "add-account") openAccountModal();
      else if (a === "add-spark") openSparkModal();
      else if (a === "import-stride") openStrideImportModal();
      else if (a === "add-reminder") openReminderModal(null);
      else if (a === "add-rem-list") openRemListModal();
      else if (a === "rem-clear-completed") {
        await api("/api/reminders/clear-completed", { method: "POST", body: "{}" });
        toast("Cleared completed reminders.");
        renderCurrentView();
      }
      else if (a === "add-paystub") openPaystubModal();
      else if (a === "add-job") openJobModal();
      else if (a === "add-goal") openGoalModal();
      else if (a === "add-semester") openSemesterModal();
      else if (a === "add-vehicle") openVehicleModal();
      else if (a === "add-upkeep") openUpkeepModal();
      else if (a === "add-appointment") openAppointmentModal();
      else if (a === "add-assignment") openAssignmentModal();
      else if (a === "add-shift") openShiftModal();
      else if (a === "add-time-off") openTimeOffModal();
      else if (a === "add-disc") openDiscModal();
      else if (a === "import-udisc") openUdiscImportModal();
      else if (a === "add-cal-feed") { state.view = "calendar"; state.calTab = "feeds"; renderCurrentView(); }
      else if (a === "add-vault-item") openVaultItemModal(null);
      else if (a === "add-password") openPasswordModal(null);
      else if (a === "import-passwords") openPasswordImportModal();
      else if (a === "pw-generator") openPasswordGeneratorModal();
      else if (a === "vault-settings") openVaultSettingsModal();
      else if (a === "vault-lock") vaultLockNow(true);
      else if (a === "vault-reset") openVaultResetModal();
      else if (a === "add-category") openCategoryModal();
      else if (a === "add-dg-round") openDiscRoundModal();
      else if (a === "manage-dg-courses") openCourseManagerModal();
      else if (a === "manage-dg-people") openPeopleManagerModal("disc_golf");
      else if (a === "manage-run-people") openPeopleManagerModal("running");
      else if (a === "add-workout") openWorkoutModal();
      else if (a === "add-daily-wellness") openDailyWellnessModal();
      else if (a === "add-run") openRunModal();
      else if (a === "add-shoe") openShoeModal();
      else if (a === "add-note") {
        const res = await api("/api/notes", {
          method: "POST",
          body: JSON.stringify({
            title: "New Note",
            content: "",
            folder_id: state.notesFolder && state.notesFolder !== "unfiled" ? state.notesFolder : null,
            linked_account_id: state.notesAccount || null,
          }),
        });
        state.activeNoteId = res.id;
        renderCurrentView();
      } else if (a === "add-note-folder") {
        openNoteFolderModal();
      }
      else if (a === "add-holding") openHoldingModal();
      else if (a === "log-price-snapshot") openPriceSnapshotModal();
      else if (a === "refresh-prices") {
        toast("Refreshing live prices...");
        try {
          const res = await api("/api/investments/refresh-prices", { method: "POST", body: JSON.stringify({ force: true }) });
          if (res.updated_count > 0) {
            toast(`Updated ${res.updated_count} live prices (${res.failed.length} failed)`);
          } else if (res.failed && res.failed.length) {
            toast(`Offline or unavailable (${res.failed.length} failed) — use "+ Log Prices / Shares" manually`, true);
          } else {
            toast("Prices already up to date!");
          }
          renderCurrentView();
        } catch (err) {
          toast(`Refresh failed: ${err.message}`, true);
        }
      }
      else if (a === "add-ira") openIraModal();
      else if (a === "switch-advanced") {
        state.mode = "advanced";
        await api("/api/settings", { method: "POST", body: JSON.stringify({ mode: "advanced" }) });
        state.meta.settings.mode = "advanced";
        state.view = "transactions";
        renderCurrentView();
      }
      return;
    }

    // Make Payment button (Credit Cards, Car Loans, Student Loans, Loans, Pay in 4s)
    const payBtn = e.target.closest("[data-make-payment]");
    if (payBtn) {
      const acc = state.accounts.find((x) => String(x.id) === payBtn.dataset.makePayment);
      if (acc) openMakePaymentModal(acc);
      return;
    }

    // Pay next Pay-in-4 installment (from Overview widget)
    const payInst = e.target.closest("[data-pay-installment]");
    if (payInst) {
      const acc = state.accounts.find((x) => String(x.id) === payInst.dataset.payInstallment);
      if (acc) openMakePaymentModal(acc);
      return;
    }

    // Select job filter card (ignore if clicking Edit/Del inside)
    const editJob = e.target.closest("[data-edit-job]");
    if (editJob) {
      e.stopPropagation();
      const j = state.jobs.find((x) => String(x.id) === editJob.dataset.editJob);
      if (j) openJobModal(j);
      return;
    }
    const selJob = e.target.closest("[data-select-job]");
    if (selJob && !e.target.closest("[data-del-job]")) {
      state.selectedJobId = selJob.dataset.selectJob || "";
      renderCurrentView();
      return;
    }

    // Assignments actions
    const togAssign = e.target.closest("[data-toggle-assign]");
    if (togAssign) {
      await api(`/api/assignments/${togAssign.dataset.toggleAssign}/toggle`, { method: "PUT", body: "{}" });
      renderCurrentView();
      return;
    }
    const editAssign = e.target.closest("[data-edit-assign]");
    if (editAssign) {
      const it = (state.lastData.assignments?.assignments || []).find((x) => String(x.id) === editAssign.dataset.editAssign);
      if (it) openAssignmentModal(it);
      return;
    }
    const coursePill = e.target.closest("[data-assign-course-pill]");
    if (coursePill) {
      const c = coursePill.dataset.assignCoursePill;
      state.assignFilters.course = state.assignFilters.course === c ? "" : c;
      renderCurrentView();
      return;
    }

    // Work Schedule actions
    const pickIcBtn = e.target.closest("[data-pick-icon]");
    if (pickIcBtn) {
      e.preventDefault();
      e.stopPropagation();
      const [tbl, id] = String(pickIcBtn.dataset.pickIcon || "").split(":");
      if (tbl && id) openIconPickerModal(tbl, id, pickIcBtn.dataset.curIcon || "");
      return;
    }
    const toStatBtn = e.target.closest("[data-to-status]");
    if (toStatBtn) {
      await api(`/api/time-off/${toStatBtn.dataset.toStatus}`, { method: "PUT", body: JSON.stringify({ status: toStatBtn.dataset.status }) });
      toast(`Time off marked ${toStatBtn.dataset.status}!`);
      renderCurrentView();
      return;
    }
    const editToBtn = e.target.closest("[data-edit-to]");
    if (editToBtn) {
      const item = ((state.lastData.work_schedule && state.lastData.work_schedule.time_off) || []).find((x) => String(x.id) === editToBtn.dataset.editTo);
      if (item) openTimeOffModal(item);
      return;
    }
    const delToBtn = e.target.closest("[data-del-to]");
    if (delToBtn) {
      if (!confirm("Delete this time off request?")) return;
      await api(`/api/time-off/${delToBtn.dataset.delTo}`, { method: "DELETE" });
      toast("Time off deleted.");
      renderCurrentView();
      return;
    }
    const shStat = e.target.closest("[data-shift-status]");
    if (shStat) {
      await api(`/api/shifts/${shStat.dataset.shiftStatus}/status`, { method: "PUT", body: JSON.stringify({ status: shStat.dataset.status }) });
      toast("Shift marked completed!");
      renderCurrentView();
      return;
    }
    const delSeries = e.target.closest("[data-del-shift-series]");
    if (delSeries) {
      if (!confirm("Delete ALL shifts in this repeating schedule?")) return;
      const res = await api(`/api/shifts/series/${encodeURIComponent(delSeries.dataset.delShiftSeries)}`, { method: "DELETE" });
      toast(`Deleted ${res.deleted} shifts in series`);
      renderCurrentView();
      return;
    }

    // Disc Golf & Wellness sub-tabs / filters
    const dgTab = e.target.closest("[data-dg-tab]");
    if (dgTab) { state.dgTab = dgTab.dataset.dgTab; renderCurrentView(); return; }
    const dgBagF = e.target.closest("[data-dg-bag-filter]");
    if (dgBagF) { state.dgBagFilter = dgBagF.dataset.dgBagFilter; renderCurrentView(); return; }
    const editDisc = e.target.closest("[data-edit-disc]");
    if (editDisc) {
      const it = (state.lastData.disc_golf?.discs || []).find((x) => String(x.id) === editDisc.dataset.editDisc);
      if (it) openDiscModal(it);
      return;
    }
    const editRound = e.target.closest("[data-edit-dg-round]");
    if (editRound) {
      const rd = (state.lastData.disc_golf?.rounds || []).find((x) => String(x.id) === editRound.dataset.editDgRound);
      if (rd) openDiscRoundModal(rd);
      return;
    }
    const wellTab = e.target.closest("[data-well-tab]");
    if (wellTab) { state.wellnessTab = wellTab.dataset.wellTab; renderCurrentView(); return; }
    const wellMet = e.target.closest("[data-well-metric]");
    if (wellMet) { state.wellnessMetric = wellMet.dataset.wellMetric; renderCurrentView(); return; }

    // Credit Monitoring actions
    const crBur = e.target.closest("[data-credit-bureau]");
    if (crBur) { state.creditBureau = crBur.dataset.creditBureau; renderCurrentView(); return; }
    const editCr = e.target.closest("[data-edit-credit]");
    if (editCr) {
      const cid = Number(editCr.dataset.editCredit);
      const item = ((state.lastData.credit && state.lastData.credit.scores) || []).find((x) => x.id === cid);
      if (item) openCreditModal(item);
      return;
    }
    const quickPaySub = e.target.closest("[data-quick-pay-sub]");
    if (quickPaySub) {
      const sid = Number(quickPaySub.dataset.quickPaySub);
      const res = await api(`/api/subscriptions/${sid}/charge`, { method: "POST", body: JSON.stringify({ advance_due: true }) }).catch((err) => { toast(err.message, true); return null; });
      if (res && res.ok) {
        toast(`Paid ${V.money(res.amount)} for ${res.name}`);
        renderCurrentView();
      }
      return;
    }

    // Subscriptions & Bills actions
    const subTabBtn = e.target.closest("[data-sub-tab]");
    if (subTabBtn) { state.subTab = subTabBtn.dataset.subTab; renderCurrentView(); return; }
    const subFiltBtn = e.target.closest("[data-sub-filter]");
    if (subFiltBtn) { state.subFilter = subFiltBtn.dataset.subFilter; renderCurrentView(); return; }
    const editSubBtn = e.target.closest("[data-edit-sub]");
    if (editSubBtn) {
      const sid = Number(editSubBtn.dataset.editSub);
      const sb = ((state.lastData.subscriptions && state.lastData.subscriptions.subscriptions) || []).find((x) => x.id === sid);
      if (sb) openSubscriptionModal(sb);
      return;
    }
    const chargeSubBtn = e.target.closest("[data-charge-sub]");
    if (chargeSubBtn) {
      const sid = Number(chargeSubBtn.dataset.chargeSub);
      const sb = ((state.lastData.subscriptions && state.lastData.subscriptions.subscriptions) || []).find((x) => x.id === sid);
      if (sb) openChargeSubModal(sb);
      return;
    }
    const toggleSubBtn = e.target.closest("[data-toggle-sub]");
    if (toggleSubBtn) {
      const sid = Number(toggleSubBtn.dataset.toggleSub);
      const sb = ((state.lastData.subscriptions && state.lastData.subscriptions.subscriptions) || []).find((x) => x.id === sid);
      if (sb) {
        const nextStatus = sb.status === "paused" ? "active" : "paused";
        await api(`/api/subscriptions/${sid}`, { method: "PUT", body: JSON.stringify({ ...sb, status: nextStatus }) });
        toast(nextStatus === "paused" ? "Subscription paused" : "Subscription resumed");
        renderCurrentView();
      }
      return;
    }

    // Running Log actions
    const runTabBtn = e.target.closest("[data-run-tab]");
    if (runTabBtn) { state.runTab = runTabBtn.dataset.runTab; renderCurrentView(); return; }
    const runWksBtn = e.target.closest("[data-run-weeks]");
    if (runWksBtn) {
      const wks = Math.max(1, Math.min(52, Number(runWksBtn.dataset.runWeeks) || 12));
      state.runWeeklyWeeks = wks;
      state.meta.settings.running_weekly_weeks = String(wks);
      api("/api/settings", { method: "POST", body: JSON.stringify({ running_weekly_weeks: String(wks) }) }).catch(() => {});
      renderCurrentView();
      return;
    }
    const runFiltBtn = e.target.closest("[data-run-filter]");
    if (runFiltBtn) { state.runTypeFilter = runFiltBtn.dataset.runFilter; renderCurrentView(); return; }
    const editPbBtn = e.target.closest("[data-edit-pb]");
    if (editPbBtn) {
      const [domain, key] = String(editPbBtn.dataset.editPb || "").split(":");
      const list = domain === "disc_golf"
        ? (state.lastData.disc_golf && state.lastData.disc_golf.personal_bests) || []
        : (state.lastData.running && state.lastData.running.personal_bests) || [];
      const item = list.find((x) => x.key === key);
      if (item) openPbOverrideModal(domain, item);
      return;
    }
    const revPbBtn = e.target.closest("[data-revert-pb]");
    if (revPbBtn) {
      if (!confirm("Revert this personal best back to auto-detection?")) return;
      await api(`/api/personal-bests/${revPbBtn.dataset.revertPb}`, { method: "DELETE" });
      toast("Reverted to auto-detected personal best!");
      renderCurrentView();
      return;
    }
    const viewDgBtn = e.target.closest("[data-view-dg-round]");
    if (viewDgBtn) {
      const rid = Number(viewDgBtn.dataset.viewDgRound);
      const rd = ((state.lastData.disc_golf && state.lastData.disc_golf.rounds) || []).find((x) => x.id === rid);
      if (rd) openDiscRoundDetailModal(rd);
      return;
    }
    const viewWkBtn = e.target.closest("[data-view-workout]");
    if (viewWkBtn) {
      const wid = Number(viewWkBtn.dataset.viewWorkout);
      const allW = (state.lastData.wellness && state.lastData.wellness.workouts) || [];
      const wk = allW.find((x) => x.id === wid);
      if (wk) openWorkoutDetailModal(wk, allW);
      return;
    }
    const viewRunBtn = e.target.closest("[data-view-run]");
    if (viewRunBtn) {
      const rid = Number(viewRunBtn.dataset.viewRun);
      const it = ((state.lastData.running && state.lastData.running.runs) || []).find((x) => x.id === rid);
      if (it) openRunDetailModal(it);
      return;
    }
    const editRunBtn = e.target.closest("[data-edit-run]");
    if (editRunBtn) {
      const rid = Number(editRunBtn.dataset.editRun);
      const it = ((state.lastData.running && state.lastData.running.runs) || []).find((x) => x.id === rid);
      if (it) openRunModal(it);
      return;
    }
    const editShoeBtn = e.target.closest("[data-edit-shoe]");
    if (editShoeBtn) {
      const sid = Number(editShoeBtn.dataset.editShoe);
      const sh = ((state.lastData.running && state.lastData.running.shoes) || []).find((x) => x.id === sid);
      if (sh) openShoeModal(sh);
      return;
    }
    const toggleShoeBtn = e.target.closest("[data-toggle-shoe]");
    if (toggleShoeBtn) {
      const sid = Number(toggleShoeBtn.dataset.toggleShoe);
      const sh = ((state.lastData.running && state.lastData.running.shoes) || []).find((x) => x.id === sid);
      if (sh) {
        const nextStatus = sh.status === "retired" ? "active" : "retired";
        await api(`/api/running/shoes/${sid}`, { method: "PUT", body: JSON.stringify({ ...sh, status: nextStatus }) });
        toast(nextStatus === "retired" ? "Shoe retired" : "Shoe reactivated");
        renderCurrentView();
      }
      return;
    }

    // Calendar Summary actions
    const sparkOdoBtn = e.target.closest("[data-spark-odo-toggle]");
    if (sparkOdoBtn) {
      const val = String(sparkOdoBtn.dataset.sparkOdoToggle || "");
      await api("/api/settings", { method: "PUT", body: JSON.stringify({ spark_odo_reminder_done_year: val }) });
      state.meta.settings.spark_odo_reminder_done_year = val;
      toast(val ? `Marked Dec 31, ${val} odometer photo recorded!` : "Odometer reminder re-enabled.");
      renderCurrentView();
      return;
    }
    const ciOvrBtn = e.target.closest("[data-checkin-override]");
    if (ciOvrBtn) {
      const curD = (state.lastData.daily_checkin && state.lastData.daily_checkin.date) || todayISO();
      const nextVal = ciOvrBtn.dataset.checkinOverride === "1" ? 1 : 0;
      const res = await api("/api/daily-checkin", { method: "POST", body: JSON.stringify({ date: curD, blink_overridden: nextVal }) });
      if (res.checkin && res.checkin.is_today) {
        state.meta.checkin_needs_attention = Boolean(res.checkin.needs_attention);
        updateChrome();
      }
      toast(nextVal ? "Daily Check-In blink muted for today." : "Daily Check-In blink re-enabled.");
      renderCurrentView();
      return;
    }
    const remSmartBtn = e.target.closest("[data-rem-smart]");
    if (remSmartBtn) {
      state.remSmart = remSmartBtn.dataset.remSmart;
      rerenderRemindersCached();
      return;
    }
    const remSrcBtn = e.target.closest("[data-rem-src-toggle]");
    if (remSrcBtn) {
      const k = remSrcBtn.dataset.remSrcToggle;
      const v = remSrcBtn.dataset.remSrcNext;
      await api("/api/settings", { method: "PUT", body: JSON.stringify({ [k]: v }) });
      state.meta.settings[k] = v;
      renderCurrentView();
      return;
    }
    const remTog = e.target.closest("[data-rem-toggle]");
    if (remTog) {
      const res = await api(`/api/reminders/${remTog.dataset.remToggle}/toggle`, { method: "PUT", body: "{}" });
      toast(res.spawned_id ? "Completed! Next recurring occurrence scheduled." : res.is_completed ? "Reminder completed!" : "Reminder reopened.");
      renderCurrentView();
      return;
    }
    const remFlag = e.target.closest("[data-rem-flag]");
    if (remFlag) {
      const id = Number(remFlag.dataset.remFlag);
      const it = ((state.lastData.reminders && state.lastData.reminders.items) || []).find((x) => Number(x.id) === id);
      if (it) {
        await api(`/api/reminders/${id}`, { method: "PUT", body: JSON.stringify({ is_flagged: it.is_flagged ? 0 : 1 }) });
        renderCurrentView();
      }
      return;
    }
    const remSnz = e.target.closest("[data-rem-snooze]");
    if (remSnz) {
      const id = Number(remSnz.dataset.remSnooze);
      const days = Number(remSnz.dataset.snoozeDays || 1);
      const it = ((state.lastData.reminders && state.lastData.reminders.items) || []).find((x) => Number(x.id) === id);
      const base = (it && it.due_date && it.due_date >= todayISO()) ? it.due_date : todayISO();
      const nextD = shiftIsoDate(base, days);
      await api(`/api/reminders/${id}`, { method: "PUT", body: JSON.stringify({ due_date: nextD }) });
      toast(`Snoozed to ${nextD}`);
      renderCurrentView();
      return;
    }
    const remEdit = e.target.closest("[data-rem-edit]");
    if (remEdit) {
      const id = Number(remEdit.dataset.remEdit);
      const it = ((state.lastData.reminders && state.lastData.reminders.items) || []).find((x) => Number(x.id) === id);
      if (it) openReminderModal(it);
      return;
    }
    const remDel = e.target.closest("[data-rem-del]");
    if (remDel) {
      await api(`/api/reminders/${remDel.dataset.remDel}`, { method: "DELETE" });
      toast("Reminder deleted.");
      renderCurrentView();
      return;
    }
    const remTagBtn = e.target.closest("[data-rem-tag]");
    if (remTagBtn) {
      state.remTag = remTagBtn.dataset.remTag || "";
      rerenderRemindersCached();
      return;
    }
    const vTabBtn = e.target.closest("[data-vault-tab]");
    if (vTabBtn) {
      vaultTouchTimer();
      state.vaultTab = vTabBtn.dataset.vaultTab;
      rerenderVaultCached();
      return;
    }
    const vFilter = e.target.closest("[data-vault-filter]");
    if (vFilter) {
      vaultTouchTimer();
      state.vaultFilterKind = vFilter.dataset.vaultFilter;
      rerenderVaultCached();
      return;
    }
    const vView = e.target.closest("[data-view-vault-item]");
    if (vView) {
      vaultTouchTimer();
      const it = (state.vaultSafeItems || []).find((x) => Number(x.id) === Number(vView.dataset.viewVaultItem));
      if (it) openVaultViewModal(it);
      return;
    }
    const vEdit = e.target.closest("[data-edit-vault-item]");
    if (vEdit) {
      vaultTouchTimer();
      const it = (state.vaultSafeItems || []).find((x) => Number(x.id) === Number(vEdit.dataset.editVaultItem));
      if (it) openVaultItemModal(it);
      return;
    }
    const vDel = e.target.closest("[data-del-vault-item]");
    if (vDel) {
      if (!confirm("Permanently delete this encrypted item (and any attached PDF/file) from your safe?")) return;
      await api(`/api/vault/items/${vDel.dataset.delVaultItem}`, { method: "DELETE" });
      toast("Deleted from safe.");
      renderCurrentView();
      return;
    }
    const pwCat = e.target.closest("[data-pw-cat]");
    if (pwCat) {
      vaultTouchTimer();
      state.pwCategory = pwCat.dataset.pwCat;
      rerenderVaultCached();
      return;
    }
    const pwRev = e.target.closest("[data-toggle-pw-reveal]");
    if (pwRev) {
      vaultTouchTimer();
      const id = pwRev.dataset.togglePwReveal;
      state.pwRevealed[id] = !state.pwRevealed[id];
      rerenderVaultCached();
      return;
    }
    const pwCopyU = e.target.closest("[data-copy-pw-user]");
    if (pwCopyU) {
      vaultTouchTimer();
      const it = (state.vaultPwItems || []).find((x) => Number(x.id) === Number(pwCopyU.dataset.copyPwUser));
      if (it && it.data && it.data.username) copyWithAutoClear(it.data.username, "Username", false);
      return;
    }
    const pwCopyV = e.target.closest("[data-copy-pw-val]");
    if (pwCopyV) {
      vaultTouchTimer();
      const it = (state.vaultPwItems || []).find((x) => Number(x.id) === Number(pwCopyV.dataset.copyPwVal));
      if (it && it.data && it.data.password) copyWithAutoClear(it.data.password, "Password", true);
      return;
    }
    const pwEdit = e.target.closest("[data-edit-pw]");
    if (pwEdit) {
      vaultTouchTimer();
      const it = (state.vaultPwItems || []).find((x) => Number(x.id) === Number(pwEdit.dataset.editPw));
      if (it) openPasswordModal(it);
      return;
    }
    const pwDel = e.target.closest("[data-del-pw]");
    if (pwDel) {
      if (!confirm("Permanently delete this login from your Password Manager?")) return;
      await api(`/api/vault/items/${pwDel.dataset.delPw}`, { method: "DELETE" });
      toast("Deleted password entry.");
      renderCurrentView();
      return;
    }

    const calNav = e.target.closest("[data-cal-nav]");
    if (calNav) {
      const delta = Number(calNav.dataset.calNav);
      state.calSelectedEvent = "";
      const calTab = state.calTab || "month";
      if (delta === 0) {
        const t = todayISO();
        const tp = t.split("-").map(Number);
        const needFetch = state.calYear !== tp[0] || state.calMonth !== tp[1];
        state.calYear = tp[0];
        state.calMonth = tp[1];
        state.calSelectedDay = t;
        if (needFetch) renderCurrentView();
        else rerenderCalendarCached();
      } else if (calTab === "week" || calTab === "day") {
        const step = calTab === "week" ? delta * 7 : delta;
        const mPref = `${state.calYear}-${String(state.calMonth).padStart(2, "0")}`;
        const d = state.lastData.calendar;
        const baseDay = state.calSelectedDay || (d && String(d.today || "").startsWith(mPref) ? d.today : `${mPref}-01`);
        const nextIso = shiftIsoDate(baseDay, step);
        const np = nextIso.split("-").map(Number);
        const needFetch = np[0] !== state.calYear || np[1] !== state.calMonth;
        state.calSelectedDay = nextIso;
        state.calYear = np[0];
        state.calMonth = np[1];
        if (needFetch) renderCurrentView();
        else rerenderCalendarCached();
      } else {
        state.calMonth += delta;
        if (state.calMonth < 1) { state.calYear--; state.calMonth = 12; }
        if (state.calMonth > 12) { state.calYear++; state.calMonth = 1; }
        state.calSelectedDay = `${state.calYear}-${String(state.calMonth).padStart(2, "0")}-01`;
        renderCurrentView();
      }
      return;
    }
    const calEvEl = e.target.closest("[data-cal-ev-key]");
    if (calEvEl) {
      const key = calEvEl.dataset.calEvKey;
      const evDay = String(key || "").split("::")[0];
      state.calSelectedEvent = key;
      if (evDay) {
        const ep = evDay.split("-").map(Number);
        const needFetch = ep.length === 3 && (ep[0] !== state.calYear || ep[1] !== state.calMonth);
        state.calSelectedDay = evDay;
        if (needFetch) {
          state.calYear = ep[0];
          state.calMonth = ep[1];
          renderCurrentView();
          return;
        }
      }
      rerenderCalendarCached();
      return;
    }
    const calDay = e.target.closest("[data-cal-day]");
    if (calDay) {
      const nextDay = calDay.dataset.calDay;
      const dp = String(nextDay || "").split("-").map(Number);
      state.calSelectedDay = nextDay;
      state.calSelectedEvent = "";
      if (dp.length === 3 && (dp[0] !== state.calYear || dp[1] !== state.calMonth)) {
        state.calYear = dp[0];
        state.calMonth = dp[1];
        renderCurrentView();
      } else {
        rerenderCalendarCached();
      }
      return;
    }
    const calPresetBtn = e.target.closest("[data-cal-preset]");
    if (calPresetBtn) {
      const pk = calPresetBtn.dataset.calPreset;
      state.calPreset = pk;
      state.calFilterKinds = CAL_PRESET_KINDS[pk] ? [...CAL_PRESET_KINDS[pk]] : null;
      state.calSelectedEvent = "";
      rerenderCalendarCached();
      return;
    }
    const calHideEmptyBtn = e.target.closest("[data-cal-hide-empty]");
    if (calHideEmptyBtn) {
      state.calHideEmpty = !state.calHideEmpty;
      rerenderCalendarCached();
      return;
    }
    const calKind = e.target.closest("[data-cal-kind]");
    if (calKind) {
      const k = calKind.dataset.calKind;
      if (k === "ALL") {
        state.calFilterKinds = null;
        state.calPreset = "ALL";
      } else {
        const cur = state.calFilterKinds ? [...state.calFilterKinds] : [];
        const idx = cur.indexOf(k);
        if (idx >= 0) cur.splice(idx, 1);
        else cur.push(k);
        state.calFilterKinds = cur.length ? cur : null;
        state.calPreset = state.calFilterKinds ? "custom" : "ALL";
      }
      state.calSelectedEvent = "";
      rerenderCalendarCached();
      return;
    }

    // Schedule & Upkeep actions
    const schedTab = e.target.closest("[data-sched-tab]");
    if (schedTab) {
      state.scheduleTab = schedTab.dataset.schedTab;
      renderCurrentView();
      return;
    }
    const compUp = e.target.closest("[data-complete-upkeep]");
    if (compUp) {
      const res = await api(`/api/upkeep/${compUp.dataset.completeUpkeep}/complete`, { method: "PUT", body: "{}" });
      toast(`Marked done! Next due: ${res.next_due_date}`);
      renderCurrentView();
      return;
    }
    const apptSt = e.target.closest("[data-appt-status]");
    if (apptSt) {
      await api(`/api/appointments/${apptSt.dataset.apptStatus}/status`, { method: "PUT", body: JSON.stringify({ status: apptSt.dataset.status }) });
      toast("Appointment updated!");
      renderCurrentView();
      return;
    }

    // Notes actions
    const nFolder = e.target.closest("[data-note-folder]");
    if (nFolder) {
      state.notesFolder = nFolder.dataset.noteFolder || "";
      state.activeNoteId = "";
      renderCurrentView();
      return;
    }
    const selNote = e.target.closest("[data-select-note]");
    if (selNote) {
      state.activeNoteId = selNote.dataset.selectNote;
      renderCurrentView();
      return;
    }

    // Vehicle actions
    const editVeh = e.target.closest("[data-edit-vehicle]");
    if (editVeh) {
      e.stopPropagation();
      const v = (state.lastData.vehicles?.vehicles || []).find((x) => String(x.id) === editVeh.dataset.editVehicle);
      if (v) openVehicleModal(v);
      return;
    }
    const selVeh = e.target.closest("[data-select-vehicle]");
    if (selVeh && !e.target.closest("[data-del-vehicle]")) {
      state.selectedVehicleId = selVeh.dataset.selectVehicle;
      renderCurrentView();
      return;
    }
    const vehTabBtn = e.target.closest("[data-veh-tab]");
    if (vehTabBtn) {
      state.vehicleTab = vehTabBtn.dataset.vehTab;
      renderCurrentView();
      return;
    }
    const updOdo = e.target.closest("[data-update-odo]");
    if (updOdo) {
      const v = (state.lastData.vehicles?.vehicles || []).find((x) => String(x.id) === updOdo.dataset.updateOdo);
      if (v) openOdometerModal(v);
      return;
    }
    const addMaint = e.target.closest("[data-add-maint]");
    if (addMaint) {
      const v = (state.lastData.vehicles?.vehicles || []).find((x) => String(x.id) === addMaint.dataset.addMaint);
      if (v) openMaintModal(v.id, v.odometer);
      return;
    }
    const compMaint = e.target.closest("[data-complete-maint]");
    if (compMaint) {
      const vehs = state.lastData.vehicles?.vehicles || [];
      for (const v of vehs) {
        const it = (v.maintenance || []).find((m) => String(m.id) === compMaint.dataset.completeMaint);
        if (it) {
          openCompleteMaintModal(it, v);
          break;
        }
      }
      return;
    }
    const addVRec = e.target.closest("[data-add-vrec]");
    if (addVRec) {
      const v = (state.lastData.vehicles?.vehicles || []).find((x) => String(x.id) === addVRec.dataset.addVrec);
      if (v) openVehicleRecordModal(v.id, v.odometer);
      return;
    }

    // School actions
    const selSem = e.target.closest("[data-select-sem]");
    if (selSem) {
      state.selectedSemesterId = selSem.dataset.selectSem || "";
      renderCurrentView();
      return;
    }
    const editSem = e.target.closest("[data-edit-sem]");
    if (editSem) {
      const sem = (state.lastData.school?.semesters || []).find((x) => String(x.id) === editSem.dataset.editSem);
      if (sem) openSemesterModal(sem);
      return;
    }
    const addSchoolItem = e.target.closest("[data-add-school-item]");
    if (addSchoolItem) {
      openSchoolItemModal(addSchoolItem.dataset.addSchoolItem);
      return;
    }
    const addSchoolAid = e.target.closest("[data-add-school-aid]");
    if (addSchoolAid) {
      openSchoolAidModal(addSchoolAid.dataset.addSchoolAid);
      return;
    }
    const addCourse = e.target.closest("[data-add-course]");
    if (addCourse) {
      openCourseModal(addCourse.dataset.addCourse);
      return;
    }
    const togglePaid = e.target.closest("[data-toggle-paid]");
    if (togglePaid) {
      await api(`/api/school/items/${togglePaid.dataset.togglePaid}/toggle-paid`, { method: "PUT", body: "{}" });
      renderCurrentView();
      return;
    }
    const syncLoan = e.target.closest("[data-sync-loan]");
    if (syncLoan) {
      if (!confirm("Add this semester loan amount directly to the linked loan account balance?")) return;
      try {
        const res = await api(`/api/school/aid/${syncLoan.dataset.syncLoan}/sync-loan`, { method: "PUT", body: "{}" });
        toast(`Synced to ${res.loan_name}! New balance: ${V.money(res.new_balance)}`);
        renderCurrentView();
      } catch (err) {
        toast(err.message, true);
      }
      return;
    }

    // Goal contribute (+ Add Funds / - Withdraw)
    const contribGoal = e.target.closest("[data-contrib-goal]");
    if (contribGoal) {
      const gid = contribGoal.dataset.contribGoal;
      const sign = Number(contribGoal.dataset.contribSign || 1);
      const goal = (state.lastData.goals?.goals || []).find((x) => String(x.id) === gid);
      if (goal) openGoalContribModal(goal, sign);
      return;
    }

    // Edit buttons
    const editGoal = e.target.closest("[data-edit-goal]");
    if (editGoal) {
      const item = (state.lastData.goals?.goals || []).find((x) => String(x.id) === editGoal.dataset.editGoal);
      if (item) openGoalModal(item);
      return;
    }
    const accSyncBtn = e.target.closest("#btn-acc-sync-banks");
    if (accSyncBtn) {
      accSyncBtn.disabled = true;
      accSyncBtn.textContent = "Syncing…";
      api("/api/teller/sync", { method: "POST", body: "{}" })
        .then(async (res) => {
          const ov = res.skipped_csv_overlaps ? `, ${res.skipped_csv_overlaps} CSV overlap(s) skipped` : "";
          toast(`Synced: +${res.imported || 0} new, ${res.updated || 0} posted, ${res.matched_transfers || 0} transfer(s)${ov}.`);
          if (res.sync_needed) await maybePushTellerSyncChanges();
          renderCurrentView();
        })
        .catch((err) => toast(err.message, true))
        .finally(() => { accSyncBtn.disabled = false; accSyncBtn.textContent = "↻ Sync Banks"; });
      return;
    }
    const editTx = e.target.closest("[data-edit-tx]");
    if (editTx) {
      const item = (state.lastData.transactions || []).find((x) => String(x.id) === editTx.dataset.editTx);
      if (item) openTransactionModal(item);
      return;
    }
    const unlinkTx = e.target.closest("[data-unlink-tx]");
    if (unlinkTx) {
      const tid = unlinkTx.dataset.unlinkTx;
      api(`/api/transactions/${tid}/unlink-transfer`, { method: "POST", body: "{}" })
        .then(() => { toast("Transfer pair unlinked."); renderCurrentView(); })
        .catch((err) => toast(err.message, true));
      return;
    }
    const linkTx = e.target.closest("[data-link-tx]");
    if (linkTx) {
      openLinkTransferModal(Number(linkTx.dataset.linkTx));
      return;
    }
    const editAcc = e.target.closest("[data-edit-acc]");
    if (editAcc) {
      const item = state.accounts.find((x) => String(x.id) === editAcc.dataset.editAcc);
      if (item) openAccountModal(item);
      return;
    }
    const trFrom = e.target.closest("[data-transfer-from]");
    if (trFrom) {
      openTransferModal(Number(trFrom.dataset.transferFrom));
      return;
    }
    const editHold = e.target.closest("[data-edit-holding]");
    if (editHold) {
      const item = (state.lastData.investments?.holdings || []).find((x) => String(x.id) === editHold.dataset.editHolding);
      if (item) openHoldingModal(item);
      return;
    }

    // Delete buttons
    const delMap = [
      ["data-del-tx", "delTx", "/api/transactions/", "Transaction"],
      ["data-del-sub", "delSub", "/api/subscriptions/", "Subscription / bill"],
      ["data-del-credit", "delCredit", "/api/credit/", "Credit score"],
      ["data-del-acc", "delAcc", "/api/accounts/", "Account"],
      ["data-del-goal", "delGoal", "/api/goals/", "Goal"],
      ["data-del-sem", "delSem", "/api/school/semesters/", "Semester"],
      ["data-del-school-item", "delSchoolItem", "/api/school/items/", "Cost item"],
      ["data-del-school-aid", "delSchoolAid", "/api/school/aid/", "Aid/Loan item"],
      ["data-del-course", "delCourse", "/api/school/courses/", "Course"],
      ["data-del-note-folder", "delNoteFolder", "/api/note-folders/", "Folder"],
      ["data-del-note", "delNote", "/api/notes/", "Note"],
      ["data-del-vehicle", "delVehicle", "/api/vehicles/", "Vehicle"],
      ["data-del-maint", "delMaint", "/api/vehicles/maintenance/", "Maintenance item"],
      ["data-del-vrec", "delVrec", "/api/vehicles/records/", "Service record"],
      ["data-del-upkeep", "delUpkeep", "/api/upkeep/", "Upkeep item"],
      ["data-del-appt", "delAppt", "/api/appointments/", "Appointment"],
      ["data-del-assign", "delAssign", "/api/assignments/", "Assignment"],
      ["data-del-shift", "delShift", "/api/shifts/", "Shift"],
      ["data-del-disc", "delDisc", "/api/disc-golf/discs/", "Disc"],
      ["data-del-dg-round", "delDgRound", "/api/disc-golf/rounds/", "Round"],
      ["data-del-workout", "delWorkout", "/api/wellness/workouts/", "Workout"],
      ["data-del-daily", "delDaily", "/api/wellness/daily/", "Daily log"],
      ["data-del-run", "delRun", "/api/running/runs/", "Run"],
      ["data-del-shoe", "delShoe", "/api/running/shoes/", "Shoe"],
      ["data-del-job", "delJob", "/api/jobs/", "Job"],
      ["data-del-spark", "delSpark", "/api/spark/", "Spark week"],
      ["data-del-paystub", "delPaystub", "/api/paystubs/", "Paystub"],
      ["data-del-holding", "delHolding", "/api/holdings/", "Position"],
      ["data-del-ira", "delIra", "/api/ira-contributions/", "Contribution"],
      ["data-del-rule", "delRule", "/api/rules/", "Rule"],
      ["data-del-budget", "delBudget", "/api/budgets/", "Budget"],
    ];
    for (const [attr, key, prefix, label] of delMap) {
      const btn = e.target.closest(`[${attr}]`);
      if (btn) {
        if (!confirm(`Delete this ${label.toLowerCase()}?`)) return;
        await api(prefix + btn.dataset[key], { method: "DELETE" });
        toast(`${label} deleted`);
        renderCurrentView();
        return;
      }
    }
    } catch (err) {
      reportClientError("click", err);
      toast(`Button error: ${err && err.message ? err.message : err}`, true);
    }
  }

  document.addEventListener("click", handleDelegatedClick);
  document.querySelectorAll("#sidebar [data-view], #sidebar [data-tree-toggle]").forEach((btn) => {
    btn.onclick = handleDelegatedClick;
  });

  // Topbar controls
  document.getElementById("btn-quick-add").onclick = () => {
    if (state.view === "spark") openSparkModal();
    else if (state.view === "paystubs") openPaystubModal();
    else if (state.view === "accounts") openAccountModal();
    else if (state.view === "goals") openGoalModal();
    else if (state.view === "school") openSemesterModal();
    else if (state.view === "vehicles") openVehicleModal();
    else if (state.view === "schedule") (state.scheduleTab === "appointments" ? openAppointmentModal() : openUpkeepModal());
    else if (state.view === "assignments") openAssignmentModal();
    else if (state.view === "work_schedule") openShiftModal();
    else if (state.view === "disc_golf") (state.dgTab === "bag" ? openDiscModal() : openDiscRoundModal());
    else if (state.view === "wellness") openWorkoutModal();
    else if (state.view === "running") (state.runTab === "shoes" ? openShoeModal() : openRunModal());
    else if (state.view === "subscriptions") openSubscriptionModal();
    else if (state.view === "credit") openCreditModal();
    else if (state.view === "notes") document.querySelector("[data-action='add-note']")?.click();
    else if (state.view === "investments") openHoldingModal();
    else if (state.view === "k401") open401kContribModal();
    else if (state.view === "routines") openRoutineModal(null);
    else if (state.view === "shopping") openShoppingItemModal(null);
    else if (state.view === "email") openEmailComposeModal();
    else openTransactionModal();
  };
  document.getElementById("btn-quick-import").onclick = () => {
    const map = { running: "imp-sec-running", disc_golf: "imp-sec-discgolf", calendar: "imp-sec-calendar" };
    const secId = map[state.view] || "imp-sec-finance";
    state.view = "settings";
    state.settingsTab = "imports";
    renderCurrentView().then(() => {
      const el = document.getElementById(secId);
      if (el) el.scrollIntoView({ behavior: "smooth", block: "center" });
    });
  };
  const btnOpenThemes = document.getElementById("btn-open-themes");
  if (btnOpenThemes) {
    btnOpenThemes.onclick = () => {
      state.simpleHome = false;
      state.view = "settings";
      state.settingsTab = "themes";
      renderCurrentView();
    };
  }
  const btnSimpleHome = document.getElementById("btn-simple-home");
  if (btnSimpleHome) {
    btnSimpleHome.onclick = () => {
      state.simpleHome = true;
      updateChrome();
    };
  }
  document.getElementById("btn-theme").onclick = async () => {
    const cur = resolveThemeAndMode(state.meta.settings.theme, state.meta.settings.theme_mode);
    const nextMode = cur.mode === "dark" ? "light" : "dark";
    const patch = { theme: cur.theme, theme_mode: nextMode };
    if (cur.theme === "custom") {
      const isBgLight = _isLightHex(state.meta.settings.theme_custom_bg || "#0b0f14");
      if ((nextMode === "light" && !isBgLight) || (nextMode === "dark" && isBgLight)) {
        patch.theme_custom_bg = nextMode === "light" ? "#f4f6f9" : "#0b0f14";
        patch.theme_custom_surface = nextMode === "light" ? "#ffffff" : "#141a22";
        patch.theme_custom_text = nextMode === "light" ? "#0f1419" : "#f3f6fa";
        patch.theme_custom_border = nextMode === "light" ? "#d5dde7" : "#25303d";
      }
    }
    Object.assign(state.meta.settings, patch);
    updateChrome();
    redrawCurrentCharts();
    try {
      await api("/api/settings", { method: "PUT", body: JSON.stringify(patch) });
    } catch (err) {
      toast(err.message, true);
    }
    toast(`${getThemeDisplayName(cur.theme)} — ${nextMode === "light" ? "Light" : "Dark"} mode`);
  };
  bindLockdownUnlockForm();
  document.getElementById("btn-clear-demo").onclick = () => {
    openStartFreshModal();
  };
  // Collapsible Sidebar Headers & Slide-In/Out Sidebar Toggle (Beta 2.1.A)
  function initSidebarControls() {
    const toggleSidebar = () => {
      const layout = document.documentElement.getAttribute("data-layout") || "sidebar";
      if (window.innerWidth <= 900 || layout === "focus") {
        document.getElementById("sidebar").classList.toggle("open");
      } else {
        const next = !document.documentElement.classList.contains("sidebar-collapsed");
        document.documentElement.classList.toggle("sidebar-collapsed", next);
        try { localStorage.setItem("ll_sidebar_collapsed", next ? "1" : "0"); } catch {}
      }
    };
    try {
      if (localStorage.getItem("ll_sidebar_collapsed") === "1" && window.innerWidth > 900) {
        document.documentElement.classList.add("sidebar-collapsed");
      }
    } catch {}
    document.getElementById("mobile-menu-btn").onclick = toggleSidebar;
    document.addEventListener("keydown", (ev) => {
      if ((ev.ctrlKey || ev.metaKey) && ev.key.toLowerCase() === "b" && !/^(INPUT|TEXTAREA|SELECT)$/.test((ev.target && ev.target.tagName) || "")) {
        ev.preventDefault();
        toggleSidebar();
      }
    });

    let collapsed = new Set();
    try {
      const raw = JSON.parse(localStorage.getItem("ll_collapsed_nav_sections") || "[]");
      if (Array.isArray(raw)) collapsed = new Set(raw);
    } catch {}

    const applyHeader = (hdr, isCol) => {
      hdr.classList.toggle("collapsed", isCol);
      let el = hdr.nextElementSibling;
      while (el && !el.classList.contains("nav-section") && !el.classList.contains("nav-zone-divider") && !el.classList.contains("nav-zone-label")) {
        el.classList.toggle("nav-section-hidden", isCol);
        el = el.nextElementSibling;
      }
    };
    document.querySelectorAll("#sidebar .nav-section").forEach((hdr) => {
      const key = (hdr.textContent || "").trim();
      if (!key) return;
      if (collapsed.has(key)) applyHeader(hdr, true);
      hdr.onclick = () => {
        const next = !hdr.classList.contains("collapsed");
        applyHeader(hdr, next);
        if (next) collapsed.add(key);
        else collapsed.delete(key);
        try { localStorage.setItem("ll_collapsed_nav_sections", JSON.stringify(Array.from(collapsed))); } catch {}
      };
    });
  }
  initSidebarControls();
  document.getElementById("modal-close").onclick = closeModal;
  document.getElementById("modal-backdrop").onclick = (e) => {
    if (e.target.id === "modal-backdrop") closeModal();
  };

  // Responsive chart redraw on resize
  let resizeTimer;
  window.addEventListener("resize", () => {
    clearTimeout(resizeTimer);
    resizeTimer = setTimeout(() => {
      if (state.view === "complete_overview" && state.lastData.complete_overview) drawCompleteOverviewCharts(state.lastData.complete_overview);
      if (state.view === "overview" && state.lastData.overview) drawOverviewCharts(state.lastData.overview);
      if (state.view === "metrics" && state.lastData.metrics) drawMetricsCharts(state.lastData.metrics);
      if (state.view === "spark" && state.lastData.spark) drawSparkCharts(state.lastData.spark);
      if (state.view === "paystubs" && state.lastData.paystubs) drawPaystubCharts(state.lastData.paystubs);
      if (state.view === "school" && state.lastData.school) drawSchoolCharts(state.lastData.school);
      if (state.view === "investments" && state.lastData.investments) drawInvestmentCharts(state.lastData.investments);
      if (state.view === "k401" && state.lastData.k401) draw401kCharts(state.lastData.k401);
      if (state.view === "running" && state.lastData.running) drawRunningCharts(state.lastData.running);
      if (state.view === "wellness" && state.lastData.wellness) drawWellnessCharts(state.lastData.wellness);
      if (state.view === "disc_golf" && state.lastData.disc_golf) drawDiscGolfCharts(state.lastData.disc_golf);
      if (state.view === "subscriptions" && state.lastData.subscriptions) drawSubscriptionCharts(state.lastData.subscriptions);
      if (state.view === "credit" && state.lastData.credit) drawCreditCharts(state.lastData.credit);
    }, 120);
  });

  function downloadJsonFile(filename, data) {
    const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  async function inspectBrowserStorage() {
    const localKeys = [];
    let localBytes = 0;
    try {
      for (let i = 0; i < localStorage.length; i++) {
        const key = localStorage.key(i);
        const val = localStorage.getItem(key) || "";
        const bytes = (key.length + val.length) * 2;
        localBytes += bytes;
        localKeys.push({ key, bytes, preview: val.slice(0, 80) });
      }
      localKeys.sort((a, b) => b.bytes - a.bytes);
    } catch {}
    let sessionBytes = 0;
    try {
      for (let i = 0; i < sessionStorage.length; i++) {
        const key = sessionStorage.key(i);
        const val = sessionStorage.getItem(key) || "";
        sessionBytes += (key.length + val.length) * 2;
      }
    } catch {}
    const cachesList = [];
    try {
      if (window.caches) {
        const names = await caches.keys();
        for (const name of names) {
          const c = await caches.open(name);
          const keys = await c.keys();
          cachesList.push({ name, entries: keys.length });
        }
      }
    } catch {}
    let estimate = null;
    try {
      if (navigator.storage && navigator.storage.estimate) {
        estimate = await navigator.storage.estimate();
      }
    } catch {}
    return { localKeys, localBytes, sessionBytes, caches: cachesList, estimate };
  }

  async function loadJointState({ rerender = false } = {}) {
    try {
      const res = await api("/api/joint");
      state.lastData.joint = res;
      if (state.meta) state.meta.joint_members = (res && res.members) || [];
      const tbl = state.jointPickerTable || ((res && res.tables && res.tables[0] && res.tables[0].table) || "accounts");
      state.jointPickerTable = tbl;
      const rRes = await api(`/api/joint/records?table=${encodeURIComponent(tbl)}`).catch(() => null);
      if (!state.lastData.jointPickerRecords) state.lastData.jointPickerRecords = {};
      state.lastData.jointPickerRecords[tbl] = (rRes && rRes.records) || [];
    } catch {}
    if (state.sync && state.sync.config && state.sync.config.has_token) {
      try {
        const lr = await syncRelay("GET", "/sync/v1/links");
        if (lr && lr.ok) state.lastData.syncLinks = (lr.data && lr.data.links) || [];
      } catch {}
    }
    if (rerender && state.view === "settings" && state.settingsTab === "joint" && state.lastData.settingsBundle) {
      const c = state.lastData.settingsBundle;
      renderSettingsPreserveScroll(V.renderSettings(c.settings, c.rules, c.budgets, state.meta.categories, c.logs, c.diag, state, c.categoryObjs || []));
      bindSettingsEvents();
    }
  }

  async function loadStorageState({ includeSync = true, rerender = false } = {}) {
    const [ov, br] = await Promise.all([
      api("/api/storage/overview").catch(() => null),
      inspectBrowserStorage(),
    ]);
    if (ov) state.lastData.storageOverview = ov;
    state.lastData.browserStorage = br;
    if (includeSync) {
      await loadSyncState({ includeRemote: true, rerender: false }).catch(() => {});
    }
    if (rerender && state.view === "settings" && state.settingsTab === "storage" && state.lastData.settingsBundle) {
      const c = state.lastData.settingsBundle;
      renderSettingsPreserveScroll(V.renderSettings(c.settings, c.rules, c.budgets, state.meta.categories, c.logs, c.diag, state, c.categoryObjs || []));
      bindSettingsEvents();
    }
  }

  function openEmailExportModal(defaultAccId = null, defaultFolder = null) {
    const em = state.email || {};
    const unlockedAccs = (em.accounts || []).filter((a) => a.unlocked);
    if (!unlockedAccs.length) {
      toast("Unlock at least one Mail account first to export emails offline.", true);
      if (state.view !== "email") {
        state.view = "email";
        renderCurrentView();
      }
      return;
    }
    const selAccId = (defaultAccId && unlockedAccs.some((a) => String(a.id) === String(defaultAccId)))
      ? Number(defaultAccId)
      : (em.accountId && em.accountId !== "all" && unlockedAccs.some((a) => String(a.id) === String(em.accountId)))
        ? Number(em.accountId)
        : Number(unlockedAccs[0].id);
    const buildFolderOpts = (aid) => {
      const fls = (em.foldersByAccount && em.foldersByAccount[aid]) || [];
      const base = [
        `<option value="__ALL__">📦 ALL Folders (excl. Trash & Spam) → .zip</option>`,
        `<option value="INBOX" ${(defaultFolder || em.folder || "INBOX") === "INBOX" ? "selected" : ""}>📥 INBOX</option>`,
      ];
      fls.filter((f) => f.name !== "INBOX").forEach((f) => {
        base.push(`<option value="${V.esc(f.name)}" ${(defaultFolder || em.folder) === f.name ? "selected" : ""}>${V.esc(f.name)}</option>`);
      });
      return base.join("");
    };
    const html = `
      <form id="mail-export-form" style="display:flex;flex-direction:column;gap:12px">
        <div class="vault-security-banner secure" style="margin-top:0">
          <span>💾</span>
          <div><strong>Offline Mail Download (Read-Only)</strong><br/>Uses IMAP <code>BODY.PEEK[]</code> so read/unread flags never change. Files download directly to your computer — LifeLedger keeps <strong>0 B</strong> of mail on disk.</div>
        </div>
        <div class="form-field">
          <label>Account</label>
          <select name="account_id" id="me-acc-sel">
            ${unlockedAccs.map((a) => `<option value="${a.id}" ${Number(a.id) === selAccId ? "selected" : ""}>${V.esc(a.label)} (${V.esc(a.email_address)})</option>`).join("")}
          </select>
        </div>
        <div class="form-field">
          <label>Folder / Scope</label>
          <select name="folder" id="me-folder-sel">${buildFolderOpts(selAccId)}</select>
        </div>
        <div class="grid g-2">
          <div class="form-field">
            <label>Format</label>
            <select name="format" id="me-fmt-sel">
              <option value="mbox">.mbox (Thunderbird / Apple Mail)</option>
              <option value="zip">.zip (Individual .eml + manifest.json)</option>
            </select>
          </div>
          <div class="form-field">
            <label>Max Messages per Folder</label>
            <select name="limit">
              <option value="50">Latest 50</option>
              <option value="200" selected>Latest 200</option>
              <option value="500">Latest 500</option>
              <option value="1000">Latest 1,000</option>
              <option value="0">All (up to 2,000)</option>
            </select>
          </div>
        </div>
        <label class="checkbox-row" style="font-size:12px"><input type="checkbox" name="include_trash_spam" /> Include Trash &amp; Spam (when exporting ALL folders)</label>
        <div style="display:flex;justify-content:flex-end;gap:8px">
          <button type="button" class="btn btn-ghost btn-sm" id="me-cancel">Cancel</button>
          <button type="submit" class="btn btn-primary btn-sm">⬇ Download Offline Archive</button>
        </div>
      </form>
    `;
    openModal("Download Mail Offline", html, false);
    document.getElementById("me-cancel").onclick = closeModal;
    const accSel = document.getElementById("me-acc-sel");
    const folSel = document.getElementById("me-folder-sel");
    const fmtSel = document.getElementById("me-fmt-sel");
    accSel.onchange = () => { folSel.innerHTML = buildFolderOpts(Number(accSel.value)); };
    folSel.onchange = () => {
      if (folSel.value === "__ALL__") { fmtSel.value = "zip"; fmtSel.disabled = true; }
      else fmtSel.disabled = false;
    };
    document.getElementById("mail-export-form").onsubmit = (e) => {
      e.preventDefault();
      const f = formToObj(e.target);
      const fmt = f.folder === "__ALL__" ? "zip" : (f.format || "mbox");
      const qs = new URLSearchParams({
        account_id: String(f.account_id),
        folder: String(f.folder || "INBOX"),
        format: fmt,
        limit: String(f.limit ?? "200"),
        include_trash_spam: e.target.include_trash_spam.checked ? "1" : "0",
      });
      const a = document.createElement("a");
      a.href = `/api/email/export?${qs.toString()}`;
      a.download = "";
      document.body.appendChild(a);
      a.click();
      a.remove();
      toast("Preparing offline mail download in the background…");
      closeModal();
    };
  }

  // =========================================================
  // Zero-Knowledge E2EE Sync Controller (ALPHA 2.3.A)
  // =========================================================
  async function syncRelay(method, path, body = null, serverUrlOverride = null) {
    const payload = { method, path };
    if (body !== null && body !== undefined) payload.body = body;
    if (serverUrlOverride) payload.server_url = serverUrlOverride;
    return api("/api/sync/relay", { method: "POST", body: JSON.stringify(payload) });
  }

  function updateSidebarSyncBtn() {
    const dot = document.getElementById("sidebar-sync-dot");
    const lbl = document.getElementById("sidebar-sync-label");
    if (!dot || !lbl) return;
    const sy = state.sync || {};
    const cfg = sy.config || {};
    const unlocked = Boolean(window.PulseSyncCrypto && window.PulseSyncCrypto.isUnlocked());
    dot.className = "sync-dot";
    if (sy.busy) {
      dot.classList.add("busy");
      lbl.textContent = "Syncing";
    } else if (sy.lastError && cfg.has_token) {
      dot.classList.add("err");
      lbl.textContent = "Error";
    } else if (!cfg.has_token || !cfg.server_url) {
      dot.classList.add("off");
      lbl.textContent = "Off";
    } else if (!unlocked) {
      dot.classList.add("locked");
      lbl.textContent = "Locked";
    } else {
      dot.classList.add("ready");
      lbl.textContent = cfg.last_rev ? `r${cfg.last_rev}` : "Ready";
    }
  }

  async function loadSyncState({ includeRemote = true, rerender = false } = {}) {
    try {
      const cfg = await api("/api/sync/config");
      state.sync.config = cfg;
      state.sync.lastError = "";
      if (includeRemote && cfg.has_token && cfg.server_url) {
        const meRes = await syncRelay("GET", "/sync/v1/me");
        if (meRes.status === 401) {
          state.sync.config = await api("/api/sync/config");
          state.sync.me = null;
          state.sync.keystore = null;
          state.sync.keystoreExists = false;
          state.sync.revisions = [];
          state.sync.devices = [];
          state.sync.adminOverview = null;
          state.sync.adminUsers = [];
          state.sync.adminAudit = [];
          if (window.PulseSyncCrypto) window.PulseSyncCrypto.lock();
          state.sync.lastError = "Your device session was revoked or expired. Please sign in again.";
        } else if (meRes.ok) {
          state.sync.me = meRes.data;
          state.sync.config.user_role = meRes.data.role || state.sync.config.user_role;
          state.sync.config.user_status = meRes.data.status || state.sync.config.user_status;
          const [ksRes, blobsRes, bakRes, devRes] = await Promise.all([
            syncRelay("GET", "/sync/v1/keystore").catch(() => null),
            syncRelay("GET", "/sync/v1/blobs").catch(() => null),
            syncRelay("GET", "/sync/v1/backups").catch(() => null),
            syncRelay("GET", "/sync/v1/devices").catch(() => null),
          ]);
          if (ksRes && ksRes.ok) {
            state.sync.keystoreExists = Boolean(ksRes.data.exists);
            state.sync.keystore = ksRes.data.keystore || null;
          }
          if (blobsRes && blobsRes.ok) {
            state.sync.revisions = blobsRes.data.revisions || [];
          }
          if (bakRes && bakRes.ok) {
            state.sync.backups = bakRes.data.backups || [];
            if (bakRes.data.max_backups != null) state.sync.maxBackups = Number(bakRes.data.max_backups);
          }
          if (devRes && devRes.ok) {
            state.sync.devices = devRes.data.devices || [];
          }
          if (meRes.data.role === "admin") {
            const reqBr = state.sync.adminUpdaterBranch || "master";
            const [ovRes, uRes, aRes, sRes, upRes, mpRes, mbRes] = await Promise.all([
              syncRelay("GET", "/sync/v1/admin/overview").catch(() => null),
              syncRelay("GET", "/sync/v1/admin/users").catch(() => null),
              syncRelay("GET", "/sync/v1/admin/audit").catch(() => null),
              syncRelay("GET", "/sync/v1/admin/settings").catch(() => null),
              syncRelay("GET", `/sync/v1/admin/updates/status?branch=${encodeURIComponent(reqBr)}`).catch(() => null),
              syncRelay("GET", "/sync/v1/admin/mail-proxy").catch(() => null),
              syncRelay("GET", "/sync/v1/admin/mobile-access").catch(() => null),
            ]);
            if (ovRes && ovRes.ok) state.sync.adminOverview = ovRes.data;
            if (uRes && uRes.ok) state.sync.adminUsers = uRes.data.users || [];
            if (aRes && aRes.ok) state.sync.adminAudit = aRes.data.events || [];
            if (sRes && sRes.ok && sRes.data.settings) state.sync.adminSettings = sRes.data.settings;
            if (upRes && upRes.ok) state.sync.adminUpdater = upRes.data;
            if (mpRes && mpRes.ok) state.sync.adminMailProxy = mpRes.data;
            if (mbRes && mbRes.ok) state.sync.adminMobileBlocked = Boolean(mbRes.data.mobile_blocked);
          } else {
            state.sync.adminOverview = null;
            state.sync.adminUsers = [];
            state.sync.adminAudit = [];
            state.sync.adminSettings = null;
            state.sync.adminUpdater = null;
            state.sync.adminMailProxy = null;
            state.sync.adminMobileBlocked = null;
          }
        }
      } else if (!cfg.has_token) {
        state.sync.me = null;
        state.sync.revisions = [];
        state.sync.devices = [];
        state.sync.adminOverview = null;
        state.sync.adminUsers = [];
        state.sync.adminAudit = [];
      }
    } catch (err) {
      state.sync.lastError = err.message || String(err);
    }
    updateSidebarSyncBtn();
    if (rerender && state.view === "settings" && ["sync", "online_account", "lockdown", "storage"].includes(state.settingsTab)) {
      const content = document.getElementById("content");
      const ae = document.activeElement;
      const editing = Boolean(ae && content && content.contains(ae) && /^(INPUT|TEXTAREA|SELECT)$/.test(ae.tagName));
      if (!editing && state.lastData.settingsBundle) {
        const c = state.lastData.settingsBundle;
        renderSettingsPreserveScroll(V.renderSettings(c.settings, c.rules, c.budgets, state.meta.categories, c.logs, c.diag, state, c.categoryObjs || []));
        bindSettingsEvents();
        bindDirectContentButtons();
      }
    }
  }

  function openRecoveryKeyModal(recoveryKey) {
    const html = `
      <div style="display:flex;flex-direction:column;gap:12px">
        <div class="vault-security-banner warn" style="margin:0">
          <span>⚠️</span>
          <div><strong>Save this 32-character Recovery Key right now!</strong> It is shown <strong>only once</strong>. Your sync server cannot decrypt your vault if you lose it.</div>
        </div>
        <div class="recovery-key-box" id="sync-recovery-display" style="font-family:monospace;font-size:15px;letter-spacing:0.06em;text-align:center">${esc(recoveryKey)}</div>
        <div style="display:flex;gap:8px;justify-content:flex-end;flex-wrap:wrap">
          <button type="button" class="btn btn-ghost btn-sm" id="btn-copy-recovery">📋 Copy Recovery Key</button>
          <button type="button" class="btn btn-primary btn-sm" id="btn-recovery-saved">I Have Saved It Safely</button>
        </div>
      </div>
    `;
    openModal("Your 32-Character Recovery Key", html, false, { skipAutoMode: true });
    document.getElementById("btn-copy-recovery").onclick = async () => {
      try {
        await navigator.clipboard.writeText(recoveryKey);
        toast("Recovery key copied!");
      } catch {
        toast("Select and copy the key manually.", true);
      }
    };
    document.getElementById("btn-recovery-saved").onclick = closeModal;
  }

  function openRecoverPassphraseModal(rerenderCb) {
    const isSingle = (state.sync.me && state.sync.me.auth_mode) === "single_password";
    const html = `
      <form id="sync-recover-form" class="form-grid">
        <div class="form-field full">
          <label>32-Character Recovery Key (or legacy 24-word phrase)</label>
          <textarea name="recovery_key" rows="3" required placeholder="XXXX-XXXX-XXXX-XXXX-XXXX-XXXX-XXXX-XXXX (or legacy words)"></textarea>
        </div>
        <div class="form-field full">
          <label>${isSingle ? "New Password (Login + Vault Unlock, min 8 chars)" : "New Sync Encryption Passphrase (min 10 chars)"}</label>
          <input type="password" name="new_passphrase" required minlength="${isSingle ? 8 : 10}" autocomplete="new-password" />
        </div>
        <div class="form-field full muted" style="font-size:11.5px;line-height:1.4">
          ${isSingle
            ? "Unwraps your existing DEK locally with your Recovery Key, derives new linked HKDF keys, and atomically updates both your server login credential and wrapped keystore."
            : "Unwraps your existing DEK locally and re-wraps it with a new Master Passphrase without touching your encrypted data."}
        </div>
        <div class="form-field full" style="display:flex;justify-content:flex-end;gap:8px">
          <button type="button" class="btn btn-ghost btn-sm" onclick="document.getElementById('modal-close').click()">Cancel</button>
          <button type="submit" class="btn btn-primary btn-sm">Recover &amp; Re-wrap Key</button>
        </div>
      </form>
    `;
    openModal("Recover Sync Encryption Key", html, false, { skipAutoMode: true });
    document.getElementById("sync-recover-form").onsubmit = async (e) => {
      e.preventDefault();
      try {
        if (!state.sync.keystore) throw new Error("No keystore loaded yet.");
        const f = formToObj(e.target);
        const uid = state.sync.me ? state.sync.me.user_id : state.sync.config.user_id;
        if (isSingle) {
          const newSalt = window.PulseSyncCrypto.generateAuthSalt();
          const newIters = window.PulseSyncCrypto.PBKDF2_ITERS;
          const derived = await window.PulseSyncCrypto.deriveLinkedKeys(f.new_passphrase, newSalt, newIters);
          const updatedKs = await window.PulseSyncCrypto.recoverAndRewrapWithVaultKey(f.recovery_key, derived.vault_key, newSalt, newIters, state.sync.keystore, uid);
          const res = await syncRelay("POST", "/sync/v1/me/recovery-update-auth", {
            new_auth_hash: derived.auth_hash,
            new_auth_salt: newSalt,
            new_auth_iters: newIters,
            keystore: updatedKs,
          });
          if (!res.ok) throw new Error((res.data && res.data.error) || "Failed to update linked login & keystore.");
          state.sync.keystore = updatedKs;
          if (state.sync.me) {
            state.sync.me.auth_salt = newSalt;
            state.sync.me.auth_iters = newIters;
          }
          toast("Password & vault key recovered and unlocked!");
        } else {
          const updatedKs = await window.PulseSyncCrypto.recoverAndRewrap(f.recovery_key, f.new_passphrase, state.sync.keystore, uid);
          const putRes = await syncRelay("PUT", "/sync/v1/keystore", updatedKs);
          if (!putRes.ok) throw new Error((putRes.data && putRes.data.error) || "Failed to update keystore.");
          state.sync.keystore = updatedKs;
          toast("Encryption key recovered & unlocked!");
        }
        closeModal();
        updateSidebarSyncBtn();
        if (rerenderCb) rerenderCb();
      } catch (err) {
        toast(err.message, true);
      }
    };
  }

  function openBackupCodesModal(codes) {
    const formatted = (codes || []).join("\n");
    openModal(
      "Save Your 8 One-Time Backup Codes",
      `<div style="display:flex;flex-direction:column;gap:12px">
        <div class="vault-security-banner warn" style="margin:0">
          <span>⚠️</span>
          <div><strong>Save these 8 single-use backup codes now!</strong> They are stored hashed on the server and will <strong>not be shown again</strong>.</div>
        </div>
        <pre class="recovery-key-box" style="font-family:monospace;font-size:14px;text-align:center;line-height:1.7">${esc(formatted)}</pre>
        <div style="display:flex;gap:8px;justify-content:flex-end;flex-wrap:wrap">
          <button type="button" class="btn btn-ghost btn-sm" id="btn-copy-bcs">📋 Copy Codes</button>
          <button type="button" class="btn btn-primary btn-sm" id="btn-close-bcs">I Saved Them</button>
        </div>
      </div>`,
      false,
      { skipAutoMode: true }
    );
    document.getElementById("btn-copy-bcs").onclick = async () => {
      try { await navigator.clipboard.writeText(formatted); toast("Backup codes copied!"); } catch { toast("Copy manually.", true); }
    };
    document.getElementById("btn-close-bcs").onclick = closeModal;
  }

  async function openTotpSetupModal(rerenderCb) {
    try {
      const res = await syncRelay("POST", "/sync/v1/me/2fa/totp/setup", {});
      if (!res.ok) throw new Error((res.data && res.data.error) || "Could not start TOTP setup.");
      const { secret, qr_svg_data_uri } = res.data;
      openModal(
        "Set Up Authenticator App (TOTP)",
        `<form id="sync-totp-enable-form" class="form-grid">
          <div class="form-field full" style="display:flex;flex-direction:column;align-items:center;gap:10px">
            <img src="${esc(qr_svg_data_uri)}" alt="TOTP QR Code" width="180" height="180" style="border-radius:10px;background:#fff;padding:6px" />
            <div class="muted" style="font-size:11.5px;text-align:center">Scan with Google Authenticator, Apple Passwords, Authy, or 1Password — or enter manually:</div>
            <code style="font-size:13px;letter-spacing:0.08em;user-select:all">${esc(secret)}</code>
          </div>
          <div class="form-field full"><label>Confirm 6-Digit Code</label><input type="text" name="code" required inputmode="numeric" maxlength="6" autocomplete="one-time-code" placeholder="123456" /></div>
          <div class="form-field full"><button type="submit" class="btn btn-primary btn-sm" style="width:100%;justify-content:center">Activate TOTP 2FA</button></div>
        </form>`,
        false,
        { skipAutoMode: true }
      );
      document.getElementById("sync-totp-enable-form").onsubmit = async (e) => {
        e.preventDefault();
        try {
          const en = await syncRelay("POST", "/sync/v1/me/2fa/totp/enable", { code: e.target.code.value.trim() });
          if (!en.ok) throw new Error((en.data && en.data.error) || "Verification failed.");
          closeModal();
          toast("Authenticator App (TOTP) 2FA enabled!");
          await loadSyncState({ includeRemote: true, rerender: true });
          if (en.data.backup_codes && en.data.backup_codes.length) openBackupCodesModal(en.data.backup_codes);
          else if (rerenderCb) rerenderCb();
        } catch (err) { toast(err.message, true); }
      };
    } catch (err) { toast(err.message, true); }
  }

  function open2FALoginModal(challenge, rerenderCb) {
    const methods = Array.isArray(challenge.methods) ? challenge.methods : ["totp"];
    const defMethod = methods[0] || "totp";
    openModal(
      "Two-Factor Verification Required",
      `<form id="sync-2fa-verify-form" class="form-grid">
        <div class="muted form-field full" style="font-size:12px">Signing in as <strong>${esc(challenge.user?.username || "")}</strong>${challenge.email_hint ? ` • ${esc(challenge.email_hint)}` : ""}. Your vault key stays strictly in RAM until verification succeeds.</div>
        <div class="form-field full">
          <label>Verification Method</label>
          <select name="method" id="sync-2fa-method">
            ${methods.includes("totp") ? `<option value="totp" ${defMethod === "totp" ? "selected" : ""}>Authenticator App (6-digit TOTP)</option>` : ""}
            ${methods.includes("email") ? `<option value="email" ${defMethod === "email" ? "selected" : ""}>Email OTP (6-digit code)</option>` : ""}
            ${methods.includes("backup") ? `<option value="backup" ${defMethod === "backup" ? "selected" : ""}>Single-Use Backup Code (XXXX-XXXX)</option>` : ""}
          </select>
        </div>
        <div class="form-field full" id="sync-2fa-send-row" style="${defMethod === "email" ? "" : "display:none"}">
          <button type="button" class="btn btn-ghost btn-sm" id="btn-sync-2fa-send-email">✉ Send / Resend Email Code</button>
        </div>
        <div class="form-field full"><label>Verification Code</label><input type="text" name="code" required autocomplete="one-time-code" placeholder="123456 or XXXX-XXXX" /></div>
        <div class="form-field full" style="display:flex;justify-content:flex-end;gap:8px">
          <button type="button" class="btn btn-ghost btn-sm" id="btn-sync-2fa-cancel">Cancel</button>
          <button type="submit" class="btn btn-primary btn-sm">Verify &amp; Sign In</button>
        </div>
      </form>`,
      false,
      { skipAutoMode: true }
    );
    const msel = document.getElementById("sync-2fa-method");
    const srow = document.getElementById("sync-2fa-send-row");
    msel.onchange = () => { srow.style.display = msel.value === "email" ? "" : "none"; };
    const sbtn = document.getElementById("btn-sync-2fa-send-email");
    if (sbtn) {
      sbtn.onclick = async () => {
        try {
          const r = await syncRelay("POST", "/sync/v1/auth/2fa/send-email-otp", { pending_token: challenge.pending_token });
          if (!r.ok) throw new Error((r.data && r.data.error) || "Could not send code.");
          toast(r.data.message || "Code sent!");
        } catch (err) { toast(err.message, true); }
      };
    }
    document.getElementById("btn-sync-2fa-cancel").onclick = () => {
      window.PulseSyncCrypto.clearPendingVaultKey();
      closeModal();
    };
    document.getElementById("sync-2fa-verify-form").onsubmit = async (e) => {
      e.preventDefault();
      try {
        const f = formToObj(e.target);
        const vr = await syncRelay("POST", "/sync/v1/auth/2fa/verify", {
          pending_token: challenge.pending_token,
          method: f.method,
          code: (f.code || "").trim(),
        });
        if (!vr.ok) throw new Error((vr.data && vr.data.error) || "2FA verification failed.");
        const userInfo = vr.data.user || {};
        const pvk = window.PulseSyncCrypto.getPendingVaultKey();
        window.PulseSyncCrypto.clearPendingVaultKey();
        closeModal();
        toast(`Verified & signed in as ${userInfo.username || ""}!`);
        await loadSyncState({ includeRemote: true, rerender: false });
        let newRecKey = "";
        if (pvk && userInfo.auth_mode === "single_password") {
          if (state.sync.keystoreExists && state.sync.keystore) {
            await window.PulseSyncCrypto.unlockWithVaultKey(pvk, state.sync.keystore, userInfo.user_id);
            await tryAutoUnlockLockdown();
            toast("Vault unlocked automatically after 2FA!");
          } else {
            const created = await window.PulseSyncCrypto.createKeystoreWithVaultKey(pvk, userInfo.user_id, null, userInfo.auth_salt, userInfo.auth_iters);
            const putRes = await syncRelay("PUT", "/sync/v1/keystore", created.keystore);
            if (!putRes.ok) throw new Error((putRes.data && putRes.data.error) || "Failed to create keystore.");
            state.sync.keystore = created.keystore;
            state.sync.keystoreExists = true;
            newRecKey = created.recoveryKey;
          }
        }
        updateSidebarSyncBtn();
        if (rerenderCb) rerenderCb();
        if (newRecKey) openRecoveryKeyModal(newRecKey);
      } catch (err) { toast(err.message, true); }
    };
  }

  async function openEmailPasswordResetModal() {
    const urlIn = (document.getElementById("sync-server-url")?.value || state.sync.config.server_url || "").trim();
    if (!urlIn) return toast("Save your Sync Server URL first.", true);
    let smtpOn = true;
    try {
      const cap = await syncRelay("GET", "/sync/v1/auth/capabilities", null, urlIn);
      if (cap.ok && cap.data) smtpOn = Boolean(cap.data.smtp_enabled);
    } catch {}
    openModal(
      "Forgot Password? (Email Reset)",
      `<div style="display:flex;flex-direction:column;gap:12px">
        <div class="vault-security-banner warn" style="margin:0;font-size:12px;line-height:1.45">
          <span>⚠️</span>
          <div>Resetting your password via email restores account login, but does NOT decrypt your existing vault. To keep your data, enter your Recovery Key after resetting; otherwise you will need to wipe and recreate your vault.</div>
        </div>
        ${!smtpOn ? `<div class="muted" style="font-size:12px">Email password reset is currently unavailable because SMTP is not configured on this server. Ask the server admin or use an already-unlocked device with your Recovery Key.</div>` : `
          <form id="sync-pr-req-form" class="form-grid">
            <div class="form-field full"><label>Username or Email Address</label><input type="text" name="identifier" required placeholder="dylan or you@example.com" /></div>
            <div class="form-field full"><button type="submit" class="btn btn-primary btn-sm" style="width:100%;justify-content:center">Send 15-Minute Reset Email</button></div>
          </form>
          <hr style="border:none;border-top:1px solid var(--border-subtle);margin:4px 0" />
          <form id="sync-pr-conf-form" class="form-grid">
            <div class="form-field full"><label>Have a Reset Token? Paste it here</label><input type="text" name="token" required minlength="20" placeholder="Single-use reset token from email" /></div>
            <div class="form-field full"><label>New Account Password (min 8 chars)</label><input type="password" name="new_password" required minlength="8" autocomplete="new-password" /></div>
            <div class="form-field full"><button type="submit" class="btn btn-ghost btn-sm" style="width:100%;justify-content:center">Confirm Password Reset &amp; Revoke Sessions</button></div>
          </form>
        `}
      </div>`,
      false,
      { skipAutoMode: true }
    );
    const rf = document.getElementById("sync-pr-req-form");
    if (rf) rf.onsubmit = async (e) => {
      e.preventDefault();
      try {
        const res = await syncRelay("POST", "/sync/v1/auth/password-reset/request", { identifier: e.target.identifier.value.trim() }, urlIn);
        if (!res.ok) throw new Error((res.data && res.data.error) || "Reset request failed.");
        toast(res.data.message || "If matching, reset email sent!");
      } catch (err) { toast(err.message, true); }
    };
    const cf = document.getElementById("sync-pr-conf-form");
    if (cf) cf.onsubmit = async (e) => {
      e.preventDefault();
      try {
        const tok = e.target.token.value.trim();
        const np = e.target.new_password.value;
        const insp = await syncRelay("GET", `/sync/v1/auth/password-reset/inspect?token=${encodeURIComponent(tok)}`, null, urlIn);
        if (!insp.ok || !insp.data.valid) throw new Error((insp.data && insp.data.error) || "Invalid or expired reset token.");
        const body = { token: tok };
        if (insp.data.auth_mode === "single_password") {
          const ns = window.PulseSyncCrypto.generateAuthSalt();
          const d = await window.PulseSyncCrypto.deriveLinkedKeys(np, ns, window.PulseSyncCrypto.PBKDF2_ITERS);
          body.new_auth_hash = d.auth_hash;
          body.new_auth_salt = ns;
          body.new_auth_iters = window.PulseSyncCrypto.PBKDF2_ITERS;
        } else {
          body.new_password = np;
        }
        const res = await syncRelay("POST", "/sync/v1/auth/password-reset/confirm", body, urlIn);
        if (!res.ok) throw new Error((res.data && res.data.error) || "Could not complete password reset.");
        closeModal();
        toast("Password reset! Sign in now and enter your Recovery Key to keep your existing vault.");
      } catch (err) { toast(err.message, true); }
    };
  }

  function openSwitchAuthModeModal(rerenderCb) {
    const me = state.sync.me || {};
    const curMode = me.auth_mode === "single_password" ? "single_password" : "two_password";
    const targetMode = curMode === "single_password" ? "two_password" : "single_password";
    const html = `
      <form id="sync-switch-mode-form" class="form-grid">
        <div class="form-field full">
          <div class="vault-security-banner ${targetMode === "single_password" ? "warn" : "secure"}" style="margin:0;font-size:12px;line-height:1.45">
            <span>${targetMode === "single_password" ? "⚠️" : "🛡"}</span>
            <div>${targetMode === "single_password"
              ? "<strong>Switching to Mode A — Single-Password Mode:</strong> Convenient one-step login &amp; unlock. Risk: if your login password is compromised, your vault is too (2FA strongly recommended). Email resets still cannot recover your vault without your Recovery Key."
              : "<strong>Switching to Mode B — Two-Password Mode:</strong> Separates your server login password from your local-only Master Passkey. Strongest defense if your login password is ever exposed or reset."}</div>
          </div>
        </div>
        ${curMode === "single_password" ? `
          <div class="form-field full"><label>Current Single Password</label><input type="password" name="cur_password" required autocomplete="current-password" /></div>
        ` : `
          <div class="form-field"><label>Current Account Login Password</label><input type="password" name="cur_password" required autocomplete="current-password" /></div>
          <div class="form-field"><label>Current Master Passphrase</label><input type="password" name="cur_passkey" required autocomplete="current-password" /></div>
        `}
        ${targetMode === "single_password" ? `
          <div class="form-field full"><label>New Single Password (min 8 chars, 10+ recommended)</label><input type="password" name="new_password" required minlength="8" autocomplete="new-password" /></div>
          <div class="form-field full"><label>Confirm New Password</label><input type="password" name="new_password_confirm" required minlength="8" autocomplete="new-password" /></div>
        ` : `
          <div class="form-field"><label>New Account Login Password (min 8 chars)</label><input type="password" name="new_password" required minlength="8" autocomplete="new-password" /></div>
          <div class="form-field"><label>New Master Passphrase / PIN (10+ rec, 4+ min)</label><input type="password" name="new_passkey" required minlength="4" autocomplete="new-password" /></div>
        `}
        <div class="form-field full" style="display:flex;justify-content:flex-end;gap:8px">
          <button type="button" class="btn btn-ghost btn-sm" onclick="document.getElementById('modal-close').click()">Cancel</button>
          <button type="submit" class="btn btn-primary btn-sm">⇄ Switch to ${targetMode === "single_password" ? "Single-Password Mode" : "Two-Password Mode"}</button>
        </div>
      </form>
    `;
    openModal(`Switch to ${targetMode === "single_password" ? "Single-Password Mode (Mode A)" : "Two-Password Mode (Mode B)"}`, html, false, { skipAutoMode: true });
    document.getElementById("sync-switch-mode-form").onsubmit = async (e) => {
      e.preventDefault();
      try {
        const f = formToObj(e.target);
        if (targetMode === "single_password" && f.new_password !== f.new_password_confirm) {
          throw new Error("New passwords do not match.");
        }
        const uid = me.user_id || state.sync.config.user_id;
        let curVaultKey = null;
        let payload = { target_mode: targetMode };
        if (curMode === "single_password") {
          const curDerived = await window.PulseSyncCrypto.deriveLinkedKeys(f.cur_password, me.auth_salt, me.auth_iters);
          payload.current_auth_hash = curDerived.auth_hash;
          curVaultKey = curDerived.vault_key;
        } else {
          payload.current_password = f.cur_password;
        }
        let newDerived = null;
        let newSalt = "";
        let newIters = window.PulseSyncCrypto.PBKDF2_ITERS;
        if (targetMode === "single_password") {
          newSalt = window.PulseSyncCrypto.generateAuthSalt();
          newDerived = await window.PulseSyncCrypto.deriveLinkedKeys(f.new_password, newSalt, newIters);
          payload.new_auth_hash = newDerived.auth_hash;
          payload.new_auth_salt = newSalt;
          payload.new_auth_iters = newIters;
        } else {
          payload.new_password = f.new_password;
        }
        const updatedKs = await window.PulseSyncCrypto.rewrapCurrentKeystore({
          currentMode: curMode,
          currentPasskey: f.cur_passkey,
          currentVaultKey: curVaultKey,
          targetMode,
          newVaultKey: newDerived ? newDerived.vault_key : null,
          newPassphrase: f.new_passkey,
          newSaltB64: newSalt,
          newIters,
          keystore: state.sync.keystore,
          userId: uid,
        });
        payload.keystore = updatedKs;
        const res = await syncRelay("POST", "/sync/v1/me/auth-mode", payload);
        if (!res.ok) throw new Error((res.data && res.data.error) || "Failed to switch password mode.");
        state.sync.keystore = updatedKs;
        if (state.sync.me) {
          state.sync.me.auth_mode = targetMode;
          state.sync.me.auth_salt = newSalt;
          state.sync.me.auth_iters = newIters;
        }
        closeModal();
        toast(`Switched to ${targetMode === "single_password" ? "Mode A — Single-Password Mode" : "Mode B — Two-Password Mode"}!`);
        updateSidebarSyncBtn();
        if (rerenderCb) rerenderCb();
      } catch (err) {
        toast(err.message, true);
      }
    };
  }

  function openChangePassphraseModal(rerenderCb) {
    const html = `
      <form id="sync-chpass-form" class="form-grid">
        <div class="form-field full">
          <label>Current Sync Passphrase</label>
          <input type="password" name="cur_passphrase" required autocomplete="current-password" />
        </div>
        <div class="form-field full">
          <label>New Sync Passphrase / PIN (10+ rec, 4+ min)</label>
          <input type="password" name="new_passphrase" required minlength="4" autocomplete="new-password" />
        </div>
        <div class="form-field full" style="display:flex;justify-content:flex-end;gap:8px">
          <button type="button" class="btn btn-ghost btn-sm" onclick="document.getElementById('modal-close').click()">Cancel</button>
          <button type="submit" class="btn btn-primary btn-sm">Update Passphrase</button>
        </div>
      </form>
    `;
    openModal("Change Sync Encryption Passphrase", html, false, { skipAutoMode: true });
    document.getElementById("sync-chpass-form").onsubmit = async (e) => {
      e.preventDefault();
      try {
        const f = formToObj(e.target);
        const uid = state.sync.me ? state.sync.me.user_id : state.sync.config.user_id;
        const updatedKs = await window.PulseSyncCrypto.changePassphrase(f.cur_passphrase, f.new_passphrase, state.sync.keystore, uid);
        const putRes = await syncRelay("PUT", "/sync/v1/keystore", updatedKs);
        if (!putRes.ok) throw new Error((putRes.data && putRes.data.error) || "Failed to update keystore.");
        state.sync.keystore = updatedKs;
        closeModal();
        toast("Sync encryption passphrase updated!");
        if (rerenderCb) rerenderCb();
      } catch (err) {
        toast(err.message, true);
      }
    };
  }

  function _fmtDeskSyncVal(field, val) {
    if (field === "ciphertext" || field === "password") return "(encrypted)";
    const s = String(val);
    return s.length > 48 ? s.slice(0, 48) + "…" : s;
  }

  function openDesktopSyncLogModal() {
    let log = [];
    try { const arr = JSON.parse(localStorage.getItem("ll_desk_sync_log") || "[]"); if (Array.isArray(arr)) log = arr; } catch {}
    const html = `
      <div style="display:flex;flex-direction:column;gap:10px">
        <div class="muted" style="font-size:12px">Smart sync auto-merges non-conflicting changes, saves a local <code>pre-sync</code> backup in <code>data/backups/</code> before overwriting, and records every important override below.</div>
        ${log.length ? `<div style="display:flex;flex-direction:column;gap:8px;max-height:55vh;overflow-y:auto">
          ${log.slice(0, 25).map((e) => {
            const badge = e.action === "auto_merged" ? "Auto-merged" : e.action === "user_auto_merged" ? "Merged" : "Prompted";
            const ov = Array.isArray(e.overrides) ? e.overrides : [];
            return `<div class="card" style="padding:10px 12px;margin:0;background:var(--surface-2);font-size:12px">
              <div class="list-row" style="padding:0 0 4px"><strong>${esc(badge)} (rev ${esc(e.localRev)} ↔ rev ${esc(e.remoteRev)})</strong><span class="muted">${esc(String(e.at || "").slice(0, 16).replace("T", " "))}</span></div>
              <div class="muted">${esc(e.summary || "—")}${e.backup_file ? ` • backup: <code>${esc(e.backup_file)}</code>` : ""}</div>
              ${ov.slice(0, 6).map((o) => `<div style="margin-top:4px;padding-top:4px;border-top:1px solid var(--border)"><strong>${esc(o.table)}: ${esc(o.label)}</strong> <span class="muted">(kept ${esc(o.winner)})</span>${(o.diffs || []).map((d) => `<div class="muted">${esc(d.field)}: local <code>${esc(_fmtDeskSyncVal(d.field, d.local))}</code> vs srv <code>${esc(_fmtDeskSyncVal(d.field, d.remote))}</code></div>`).join("")}</div>`).join("")}
            </div>`;
          }).join("")}
        </div>` : `<div class="empty-state" style="padding:18px">No auto-merges or overrides logged yet on this computer.</div>`}
        <div style="display:flex;justify-content:flex-end;gap:8px">
          ${log.length ? `<button type="button" class="btn btn-danger btn-sm" id="btn-desk-sync-log-clear">Clear Log</button>` : ""}
          <button type="button" class="btn btn-primary btn-sm" id="btn-desk-sync-log-close">Close</button>
        </div>
      </div>
    `;
    openModal("Sync Change Log", html, false, { skipAutoMode: true });
    document.getElementById("btn-desk-sync-log-close").onclick = closeModal;
    const clr = document.getElementById("btn-desk-sync-log-clear");
    if (clr) clr.onclick = () => { try { localStorage.removeItem("ll_desk_sync_log"); } catch {} closeModal(); toast("Sync change log cleared ✓"); };
  }

  function openSyncConflictModal(remoteRev) {
    const localRev = Number((state.sync.config && state.sync.config.last_rev) || 0);
    const lastSync = (state.sync.config && state.sync.config.last_sync_at) || "—";
    const devName = (state.sync.config && state.sync.config.device_name) || "This Computer";
    const mp = state.sync && state.sync.lastMergePreview;
    const ambList = (mp && Array.isArray(mp.importantOverrides)) ? mp.importantOverrides.filter((o) => o.ambiguous) : [];
    const html = `
      <div style="display:flex;flex-direction:column;gap:12px">
        <div class="vault-security-banner warn" style="margin:0">
          <span>⚠️</span>
          <div><strong>${ambList.length ? `${ambList.length} Encrypted Vault Clash(es) Need Review` : "Sync Revision Conflict Detected"}</strong><br/>Normal edits and financial changes auto-merge silently to the Sync Log with an automatic backup in <code>data/backups/</code>.</div>
        </div>
        ${ambList.length ? `<div class="card" style="padding:10px 12px;margin:0;background:var(--surface-2);max-height:180px;overflow-y:auto;font-size:12px">
          ${ambList.slice(0, 8).map((o) => `<div style="margin-bottom:6px"><strong>${esc(o.table)}: ${esc(o.label)}</strong>${o.diffs.map((d) => `<div class="muted">${esc(d.field)}: local <code>${esc(_fmtDeskSyncVal(d.field, d.local))}</code> vs server <code>${esc(_fmtDeskSyncVal(d.field, d.remote))}</code></div>`).join("")}</div>`).join("")}
        </div>` : `<div class="card" style="padding:10px 12px;margin:0;background:var(--surface-2)">
          <div class="list-row"><span class="secondary">This Device (${esc(devName)})</span><strong class="num">rev ${esc(localRev)}</strong></div>
          <div class="list-row"><span class="secondary">Server Latest Snapshot</span><strong class="num">rev ${esc(remoteRev)}</strong></div>
          <div class="list-row"><span class="secondary">Last Synced</span><span class="mono" style="font-size:11.5px">${esc(String(lastSync).slice(0, 19).replace("T", " "))}</span></div>
        </div>`}
        <div class="muted" style="font-size:12px;line-height:1.45">Field diffs appear only while unlocked (encrypted fields remain redacted). Pulling or auto-merging always saves a local <code>pre-sync</code> backup first and logs every override.</div>
        <div id="sync-conflict-diff" class="hidden"></div>
        <div style="display:flex;flex-direction:column;gap:8px">
          ${mp ? `<button type="button" class="btn btn-primary btn-sm" id="btn-conflict-auto-merge">✨ Keep Newer &amp; Auto-Merge (backup overridden)</button>` : ""}
          <button type="button" class="btn ${mp ? "btn-ghost" : "btn-primary"} btn-sm" id="btn-conflict-use-remote">⇩ Keep Server (rev ${esc(remoteRev)}) — backup local first</button>
          <button type="button" class="btn btn-ghost btn-sm" id="btn-conflict-keep-local">⇧ Keep This Device &amp; Overwrite Server (creates rev ${esc(remoteRev + 1)})</button>
          <button type="button" class="btn btn-ghost btn-sm" id="btn-conflict-inspect">🔍 Unlock &amp; Compare Record Counts</button>
          <button type="button" class="btn btn-ghost btn-sm" id="btn-conflict-save-both">💾 Save Both (download local JSON + pull rev ${esc(remoteRev)})</button>
        </div>
      </div>
    `;
    openModal("Resolve Encrypted Vault Conflict", html, false, { skipAutoMode: true });
    const autoBtn = document.getElementById("btn-conflict-auto-merge");
    if (autoBtn && mp) {
      autoBtn.onclick = async () => {
        closeModal();
        try {
          const applied = await api("/api/sync/apply-snapshot", { method: "POST", body: JSON.stringify({ snapshot: mp.merged }) });
          pushDesktopSyncLog({ remoteRev, localRev, action: "user_auto_merged", backup_file: applied && applied.backup_file, summary: mp.summary, overrides: mp.importantOverrides });
          state.sync.lastMergePreview = null;
          await loadMeta();
          await pushEncryptedSnapshot({ baseRevOverride: remoteRev, silent: true });
          toast(`Auto-merged (${mp.summary}) — backup saved in data/backups/! ✓`);
        } catch (err) { toast(err.message, true); }
      };
    }
    document.getElementById("btn-conflict-inspect").onclick = () => {
      const box = document.getElementById("sync-conflict-diff");
      box.classList.remove("hidden");
      box.innerHTML = `<form id="sync-cf-pw-form" style="display:flex;gap:8px;align-items:center"><input type="password" id="sync-cf-pw" placeholder="Enter sync encryption passphrase…" required style="flex:1" /><button type="submit" class="btn btn-primary btn-sm">Compare</button></form>`;
      document.getElementById("sync-cf-pw-form").onsubmit = async (e) => {
        e.preventDefault();
        try {
          const uid = state.sync.me ? state.sync.me.user_id : state.sync.config.user_id;
          await window.PulseSyncCrypto.unlockWithPassphrase(document.getElementById("sync-cf-pw").value, state.sync.keystore, uid);
          const remRes = await syncRelay("GET", "/sync/v1/blobs/latest");
          const remSnap = await window.PulseSyncCrypto.decryptBlob(remRes.data.blob, { user_id: uid, blob_type: "snapshot" });
          const locSnap = await api("/api/sync/export-snapshot");
          const lt = (locSnap && locSnap.tables) || {};
          const rt = (remSnap && remSnap.tables) || {};
          const keys = [...new Set([...Object.keys(lt), ...Object.keys(rt)])].sort();
          const diffs = keys.map((k) => [k, (lt[k] || []).length, (rt[k] || []).length]).filter(([, a, b]) => a !== b);
          box.innerHTML = diffs.length
            ? `<div class="card" style="padding:10px;margin:0;font-size:12px"><strong>Record Count Diff (Local vs Server)</strong>${diffs.map(([k, a, b]) => `<div class="list-row"><span>${esc(k)}</span><span>${a} vs <strong>${b}</strong></span></div>`).join("")}</div>`
            : `<div class="vault-security-banner secure" style="margin:0;font-size:12px">Table row counts match — differences are edits inside existing rows.</div>`;
        } catch (err) {
          box.innerHTML = `<div class="vault-security-banner danger" style="margin:0;font-size:12px">${esc(err.message)}</div>`;
        }
      };
    };
    document.getElementById("btn-conflict-use-remote").onclick = async () => {
      closeModal();
      await pullEncryptedSnapshot(remoteRev);
    };
    document.getElementById("btn-conflict-keep-local").onclick = async () => {
      closeModal();
      await pushEncryptedSnapshot({ baseRevOverride: remoteRev });
    };
    document.getElementById("btn-conflict-save-both").onclick = async () => {
      try {
        const a = document.createElement("a");
        a.href = "/api/export/backup.json";
        a.download = `lifeledger-local-conflict-${localTodayStr()}.json`;
        document.body.appendChild(a);
        a.click();
        a.remove();
      } catch {}
      closeModal();
      await pullEncryptedSnapshot(remoteRev);
    };
  }

  function _setSnapSetting(snap, key, value) {
    if (!snap || !snap.tables) return;
    if (!Array.isArray(snap.tables.settings)) snap.tables.settings = [];
    const arr = snap.tables.settings;
    const idx = arr.findIndex((r) => r && r.key === key);
    if (value === null || value === undefined) {
      if (idx >= 0) arr.splice(idx, 1);
      return;
    }
    const str = String(value);
    if (idx >= 0) arr[idx].value = str;
    else arr.push({ key, value: str });
  }
  function _getSnapSetting(snap, key) {
    const arr = snap && snap.tables && Array.isArray(snap.tables.settings) ? snap.tables.settings : [];
    const hit = arr.find((r) => r && r.key === key);
    return hit ? String(hit.value || "") : "";
  }
  async function attachPlaidBundleIfEnabled(snapshot) {
    const s = (state.meta && state.meta.settings) || {};
    if (s.plaid_sync_keys_e2ee !== "true") {
      _setSnapSetting(snapshot, "plaid_e2ee_bundle", null);
      return;
    }
    try {
      const res = await api("/api/plaid/export-bundle");
      if (res && res.enabled && res.bundle) {
        _setSnapSetting(snapshot, "plaid_e2ee_bundle", JSON.stringify(res.bundle));
      }
    } catch {}
  }
  async function applyRemotePlaidBundleIfEnabled(remoteSnap) {
    const s = (state.meta && state.meta.settings) || {};
    const remoteFlag = _getSnapSetting(remoteSnap, "plaid_sync_keys_e2ee");
    const enabled = s.plaid_sync_keys_e2ee === "true" || remoteFlag === "true" || remoteFlag === "1";
    if (!enabled) return;
    const raw = _getSnapSetting(remoteSnap, "plaid_e2ee_bundle");
    if (!raw) return;
    try {
      const bundle = JSON.parse(raw);
      await api("/api/plaid/import-bundle", { method: "POST", body: JSON.stringify({ bundle }) });
    } catch {}
  }

  async function pushEncryptedSnapshot({ baseRevOverride = null, silent = false } = {}) {
    if (!window.PulseSyncCrypto || !window.PulseSyncCrypto.isUnlocked()) {
      if (!silent) toast("Unlock your sync encryption key first.", true);
      return;
    }
    state.sync.busy = true;
    state.sync.lastError = "";
    updateSidebarSyncBtn();
    try {
      const cfg = state.sync.config;
      const uid = state.sync.me ? state.sync.me.user_id : cfg.user_id;
      const baseRev = baseRevOverride !== null ? Number(baseRevOverride) : Number(cfg.last_rev || 0);
      const snapshot = await api("/api/sync/export-snapshot");
      await attachPlaidBundleIfEnabled(snapshot);
      const keyEpoch = Number((state.sync.keystore && state.sync.keystore.key_epoch) || 1);
      const enc = await window.PulseSyncCrypto.encryptBlob(snapshot, {
        user_id: uid,
        key_epoch: keyEpoch,
        blob_type: "snapshot",
        rev: baseRev + 1,
      });
      const res = await syncRelay("POST", "/sync/v1/blobs", {
        base_rev: baseRev,
        key_epoch: enc.key_epoch,
        schema_version: Number(snapshot.schema_version || 19),
        iv: enc.iv,
        aad: enc.aad,
        ciphertext: enc.ciphertext,
        ciphertext_sha256: enc.ciphertext_sha256,
      });
      if (res.status === 409) {
        state.sync.busy = false;
        updateSidebarSyncBtn();
        if (baseRevOverride === null) {
          await runSmartSync({ silent });
          return;
        }
        if (!silent) openSyncConflictModal(Number((res.data && res.data.latest_rev) || 0));
        return;
      }
      if (!res.ok) throw new Error((res.data && res.data.error) || `Sync push failed (HTTP ${res.status})`);
      const newRev = Number(res.data.rev || baseRev + 1);
      const ts = res.data.created_at || new Date().toISOString().slice(0, 19);
      state.sync.config = await api("/api/sync/config", {
        method: "POST",
        body: JSON.stringify({ last_rev: newRev, last_sync_at: ts, last_sync_status: `Pushed rev ${newRev} (${Math.round((res.data.size_bytes || 0) / 1024)} KB encrypted)` }),
      });
      if (!silent) toast(`Encrypted snapshot pushed (rev ${newRev})!`);
      await loadSyncState({ includeRemote: true, rerender: state.view === "settings" && state.settingsTab === "sync" });
    } catch (err) {
      state.sync.lastError = err.message || String(err);
      if (!silent) toast(err.message, true);
    } finally {
      state.sync.busy = false;
      updateSidebarSyncBtn();
    }
  }

  async function pullEncryptedSnapshot(targetRev = null) {
    if (!window.PulseSyncCrypto || !window.PulseSyncCrypto.isUnlocked()) {
      toast("Unlock your sync encryption key first.", true);
      return;
    }
    state.sync.busy = true;
    state.sync.lastError = "";
    updateSidebarSyncBtn();
    try {
      const path = targetRev ? `/sync/v1/blobs/${targetRev}` : "/sync/v1/blobs/latest";
      const res = await syncRelay("GET", path);
      if (!res.ok) throw new Error((res.data && res.data.error) || `Pull failed (HTTP ${res.status})`);
      const blob = res.data.blob;
      if (!blob) {
        toast("No encrypted snapshots on the server yet.");
        return;
      }
      const uid = state.sync.me ? state.sync.me.user_id : state.sync.config.user_id;
      const decrypted = await window.PulseSyncCrypto.decryptBlob(blob, {
        user_id: uid,
        blob_type: "snapshot",
        key_epoch: blob.key_epoch,
      });
      const applied = await api("/api/sync/apply-snapshot", { method: "POST", body: JSON.stringify({ snapshot: decrypted }) });
      await applyRemotePlaidBundleIfEnabled(decrypted);
      if (applied && Array.isArray(applied.warnings) && applied.warnings.length) {
        state.sync.versionWarning = applied.warnings.join(" ");
        toast(`Synced with note: ${applied.warnings[0]}`);
      } else {
        state.sync.versionWarning = "";
      }
      const newRev = Number(targetRev ? blob.rev : (res.data.latest_rev || blob.rev || 0));
      const ts = new Date().toISOString().slice(0, 19);
      state.sync.config = await api("/api/sync/config", {
        method: "POST",
        body: JSON.stringify({ last_rev: newRev, last_sync_at: ts, last_sync_status: `Pulled rev ${newRev} (backup: ${applied.backup_file || "saved"})` }),
      });
      await loadMeta();
      toast(`Synced down rev ${newRev}! Safety backup saved.`);
      await loadSyncState({ includeRemote: true, rerender: state.view === "settings" && state.settingsTab === "sync" });
      if (state.view !== "settings") renderCurrentView();
    } catch (err) {
      state.sync.lastError = err.message || String(err);
      toast(err.message, true);
    } finally {
      state.sync.busy = false;
      updateSidebarSyncBtn();
    }
  }

  const DESK_IMP_SYNC_TABLES = new Set([
    "accounts", "transactions", "subscriptions", "goals", "holdings", "paystubs",
    "spark_entries", "disc_golf_rounds", "runs", "safe_items", "password_items",
  ]);
  const DESK_IMP_SYNC_FIELDS = new Set([
    "balance", "amount", "credit_limit", "target_amount", "current_amount", "shares",
    "avg_cost", "gross_pay", "net_pay", "total_score", "distance_mi", "ciphertext", "password",
  ]);
  // Only prompt when an encrypted password or vault secret clashes with no clear newer timestamp.
  // Everything else auto-merges silently with a pre-sync backup + Sync Change Log entry.
  const DESK_CRITICAL_TABLES = new Set(["safe_items", "password_items"]);
  const DESK_CRITICAL_FIELDS = new Set(["ciphertext", "password"]);
  function pushDesktopSyncLog(entry) {
    try {
      const arr = JSON.parse(localStorage.getItem("ll_desk_sync_log") || "[]");
      arr.unshift({ at: new Date().toISOString(), ...entry });
      localStorage.setItem("ll_desk_sync_log", JSON.stringify(arr.slice(0, 40)));
    } catch {}
  }
  function _deskNormRow(r) {
    if (!r || typeof r !== "object") return JSON.stringify(r);
    const copy = {};
    Object.keys(r).sort().forEach((k) => { if (k !== "updated_at" && k !== "last_synced_at") copy[k] = r[k]; });
    return JSON.stringify(copy);
  }
  function _deskSyncTs(r) {
    const raw = r && (r.updated_at || r.last_synced_at || r.completed_at || r.created_at || r.date);
    const ms = raw ? Date.parse(String(raw)) : 0;
    return Number.isFinite(ms) ? ms : 0;
  }
  function smartMergeDesktopSnapshots(localSnap, remoteSnap) {
    const lt = (localSnap && localSnap.tables) || {};
    const rt = (remoteSnap && remoteSnap.tables) || {};
    const allNames = new Set([...Object.keys(lt), ...Object.keys(rt)]);
    const mergedTables = {};
    let addedFromRemote = 0, addedFromLocal = 0, autoResolved = 0, localWon = 0;
    const importantOverrides = [];
    let hasAmbiguous = false;
    allNames.forEach((tn) => {
      const lArr = Array.isArray(lt[tn]) ? lt[tn] : [];
      const rArr = Array.isArray(rt[tn]) ? rt[tn] : [];
      const isSet = tn === "settings";
      const keyOf = (row) => isSet ? `k:${row && row.key}` : (row && row.id != null ? `id:${row.id}` : `j:${_deskNormRow(row)}`);
      const lMap = new Map(), rMap = new Map();
      lArr.forEach((r) => lMap.set(keyOf(r), r));
      rArr.forEach((r) => rMap.set(keyOf(r), r));
      const out = [], seen = new Set();
      rMap.forEach((rRow, k) => {
        seen.add(k);
        if (!lMap.has(k)) { out.push(rRow); addedFromRemote++; return; }
        const lRow = lMap.get(k);
        if (_deskNormRow(lRow) === _deskNormRow(rRow)) { out.push(rRow); return; }
        const lTs = _deskSyncTs(lRow), rTs = _deskSyncTs(rRow);
        const winner = (lTs && rTs && lTs !== rTs) ? (lTs > rTs ? "local" : "remote") : "local";
        const diffs = [];
        new Set([...Object.keys(lRow || {}), ...Object.keys(rRow || {})]).forEach((fk) => {
          if (fk === "updated_at" || fk === "last_synced_at") return;
          if (JSON.stringify(lRow[fk]) !== JSON.stringify(rRow[fk])) diffs.push({ field: fk, local: lRow[fk], remote: rRow[fk] });
        });
        const isImp = DESK_IMP_SYNC_TABLES.has(tn) && diffs.some((d) => DESK_IMP_SYNC_FIELDS.has(d.field));
        const isCritical = DESK_CRITICAL_TABLES.has(tn) && diffs.some((d) => DESK_CRITICAL_FIELDS.has(d.field));
        const tsAmbiguous = !(lTs && rTs && Math.abs(lTs - rTs) > 1000);
        if (winner === "local") localWon++;
        if (isImp) {
          importantOverrides.push({
            table: tn, id: isSet ? rRow.key : rRow.id,
            label: String(lRow.name || rRow.name || lRow.merchant || rRow.merchant || lRow.title || rRow.title || `${tn} #${rRow.id || ""}`),
            winner, ambiguous: isCritical && tsAmbiguous, diffs: diffs.slice(0, 4),
            overridden_backup: winner === "local" ? rRow : lRow,
          });
          if (isCritical && tsAmbiguous) hasAmbiguous = true;
        } else {
          autoResolved++;
        }
        out.push(winner === "local" ? lRow : rRow);
      });
      lMap.forEach((lRow, k) => { if (!seen.has(k)) { out.push(lRow); addedFromLocal++; } });
      mergedTables[tn] = out;
    });
    const parts = [];
    if (addedFromRemote) parts.push(`+${addedFromRemote} from server`);
    if (addedFromLocal) parts.push(`+${addedFromLocal} kept local`);
    if (autoResolved) parts.push(`${autoResolved} minor updated`);
    if (importantOverrides.length) parts.push(`${importantOverrides.length} important backed up`);
    return {
      merged: { ...(remoteSnap || {}), schema_version: Math.max(Number(localSnap && localSnap.schema_version || 0), Number(remoteSnap && remoteSnap.schema_version || 0)) || 27, tables: mergedTables },
      addedFromRemote, addedFromLocal, autoResolved, localWon, importantOverrides, hasAmbiguous,
      summary: parts.length ? parts.join(" • ") : "Already in sync",
    };
  }

  async function runSmartSync({ silent = false } = {}) {
    if (!state.sync.config || !state.sync.config.has_token) {
      if (silent) return;
      state.view = "settings";
      state.settingsTab = "sync";
      await renderCurrentView();
      return;
    }
    if (!window.PulseSyncCrypto || !window.PulseSyncCrypto.isUnlocked()) {
      if (!silent) openQuickUnlockSyncModal();
      return;
    }
    try {
      const latestRes = await syncRelay("GET", "/sync/v1/blobs/latest");
      if (!latestRes.ok) throw new Error((latestRes.data && latestRes.data.error) || "Could not check remote revision.");
      const remoteRev = Number(latestRes.data.latest_rev || 0);
      const localRev = Number((state.sync.config && state.sync.config.last_rev) || 0);
      if (remoteRev > localRev && latestRes.data.blob) {
        const uid = state.sync.me ? state.sync.me.user_id : state.sync.config.user_id;
        const [localSnap, remoteSnap] = await Promise.all([
          api("/api/sync/export-snapshot"),
          window.PulseSyncCrypto.decryptBlob(latestRes.data.blob, { user_id: uid, blob_type: "snapshot", key_epoch: latestRes.data.blob.key_epoch }),
        ]);
        const m = smartMergeDesktopSnapshots(localSnap, remoteSnap);
        // Save automatic pre-merge backup via existing apply-snapshot endpoint when applying!
        if (m.hasAmbiguous) {
          pushDesktopSyncLog({ remoteRev, localRev, action: "prompted", summary: m.summary, overrides: m.importantOverrides });
          state.sync.lastMergePreview = m;
          state.sync.lastError = `Vault/password clash needs review (rev ${remoteRev}) — see Sync Change Log.`;
          updateSidebarSyncBtn();
          if (!silent) openSyncConflictModal(remoteRev);
          return;
        }
        const applied = await api("/api/sync/apply-snapshot", { method: "POST", body: JSON.stringify({ snapshot: m.merged }) });
        await applyRemotePlaidBundleIfEnabled(remoteSnap);
        pushDesktopSyncLog({ remoteRev, localRev, action: "auto_merged", backup_file: applied && applied.backup_file, summary: m.summary, overrides: m.importantOverrides });
        await loadMeta();
        if (m.addedFromLocal > 0 || m.localWon > 0) {
          await pushEncryptedSnapshot({ baseRevOverride: remoteRev, silent: true });
        } else {
          state.sync.config = await api("/api/sync/config", { method: "POST", body: JSON.stringify({ last_rev: remoteRev, last_sync_at: new Date().toISOString().slice(0, 19), last_sync_status: `Auto-merged rev ${remoteRev} (${m.summary})` }) });
        }
        if (!silent) toast(`Auto-merged (${m.summary})${m.importantOverrides.length ? " — logged & backed up" : " ✓"}`);
        await loadSyncState({ includeRemote: true, rerender: state.view === "settings" && state.settingsTab === "sync" });
        if (state.view !== "settings") renderCurrentView();
      } else {
        await pushEncryptedSnapshot({ baseRevOverride: remoteRev, silent });
      }
    } catch (err) {
      state.sync.lastError = err.message || String(err);
      updateSidebarSyncBtn();
      if (!silent) toast(err.message, true);
    }
  }

  async function openQuickUnlockSyncModal(onUnlockedCb = null) {
    if (!state.sync.keystore) await loadSyncState({ includeRemote: true });
    if (!state.sync.keystoreExists) {
      state.view = "settings";
      state.settingsTab = "online_account";
      await renderCurrentView();
      toast("Set up your Online Account encryption key first.");
      return;
    }
    const isSingle = Boolean(state.sync.me && state.sync.me.auth_mode === "single_password");
    const html = `
      <form id="quick-sync-unlock-form" class="form-grid">
        <div class="form-field full">
          <label>${isSingle ? "Enter Your Online Account Password to Unlock Vault &amp; Lockdown" : "Enter Separate Master Passphrase to Unlock &amp; Sync"}</label>
          <input type="password" name="passphrase" required autocomplete="current-password" placeholder="${isSingle ? "Account password" : "Master passphrase"}" />
        </div>
        <label class="checkbox-row full" style="font-size:12px;gap:8px">
          <input type="checkbox" name="remember_key" checked />
          <span>Keep me signed in &amp; remember key on this computer</span>
        </label>
        <div class="form-field full" style="display:flex;justify-content:flex-end;gap:8px">
          <button type="button" class="btn btn-ghost btn-sm" id="btn-qsu-open-settings">Online Account</button>
          <button type="submit" class="btn btn-primary btn-sm">🔓 Unlock${onUnlockedCb ? "" : " &amp; Sync"}</button>
        </div>
      </form>
    `;
    openModal(isSingle ? "Unlock with Online Account" : "Unlock E2EE Sync", html, false, { skipAutoMode: true });
    document.getElementById("btn-qsu-open-settings").onclick = () => {
      closeModal();
      state.view = "settings";
      state.settingsTab = "online_account";
      renderCurrentView();
    };
    document.getElementById("quick-sync-unlock-form").onsubmit = async (e) => {
      e.preventDefault();
      try {
        const f = formToObj(e.target);
        const uid = state.sync.me ? state.sync.me.user_id : state.sync.config.user_id;
        if (state.sync.me && state.sync.me.auth_mode === "single_password" && state.sync.me.auth_salt) {
          const d = await window.PulseSyncCrypto.deriveLinkedKeys(f.passphrase, state.sync.me.auth_salt, state.sync.me.auth_iters);
          await window.PulseSyncCrypto.unlockWithVaultKey(d.vault_key, state.sync.keystore, uid);
        } else {
          await window.PulseSyncCrypto.unlockWithPassphrase(f.passphrase, state.sync.keystore, uid);
        }
        await tryAutoUnlockLockdown();
        await tryAutoUnlockVault();
        await tryAutoUnlockMail();
        if (e.target.remember_key && e.target.remember_key.checked && window.LifeLedgerDeviceKeys) {
          await window.LifeLedgerDeviceKeys.setSyncKey(window.PulseSyncCrypto.getRuntimeKey());
          try { localStorage.setItem("ll_desk_stay_asked", "1"); } catch {}
        } else if (window.LifeLedgerDeviceKeys) {
          await window.LifeLedgerDeviceKeys.clearSyncKey();
        }
        closeModal();
        updateSidebarSyncBtn();
        if (typeof onUnlockedCb === "function") await onUnlockedCb();
        else await runSmartSync();
      } catch (err) {
        toast(err.message, true);
      }
    };
  }

  function bindSyncSettingsEvents(rerenderSettingsCached) {
    const srvForm = document.getElementById("sync-server-form");
    if (srvForm) {
      srvForm.onsubmit = async (e) => {
        e.preventDefault();
        try {
          const f = formToObj(e.target);
          state.sync.config = await api("/api/sync/config", { method: "POST", body: JSON.stringify(f) });
          state.sync.lastError = "";
          state.sync.pendingMessage = "";
          toast("Sync server settings saved!");
          updateSidebarSyncBtn();
          rerenderSettingsCached();
        } catch (err) {
          toast(err.message, true);
        }
      };
    }

    const testBtn = document.getElementById("btn-sync-test");
    if (testBtn) {
      testBtn.onclick = async () => {
        const urlIn = (document.getElementById("sync-server-url")?.value || state.sync.config.server_url || "").trim();
        if (!urlIn) return toast("Enter a Sync Server URL first.", true);
        testBtn.disabled = true;
        testBtn.textContent = "Checking...";
        try {
          const res = await syncRelay("GET", "/sync/v1/health", null, urlIn);
          if (!res.ok) throw new Error((res.data && res.data.error) || `HTTP ${res.status}`);
          state.sync.health = res.data;
          state.sync.lastError = "";
          const localVer = (state.meta && state.meta.app_version) || "";
          const remotePwa = res.data && res.data.pwa_version;
          if (remotePwa && localVer && remotePwa !== localVer) {
            state.sync.versionWarning = `Version note: server bundles Mobile PWA v${remotePwa} while this desktop app is v${localVer}. Sync still works safely — update when convenient.`;
          } else {
            state.sync.versionWarning = "";
          }
          toast("Connected to LifeLedger E2EE Sync Server!");
          rerenderSettingsCached();
        } catch (err) {
          state.sync.health = null;
          state.sync.lastError = err.message;
          toast(err.message, true);
          rerenderSettingsCached();
        }
      };
    }

    document.querySelectorAll("[data-sync-auth-mode]").forEach((btn) => {
      btn.onclick = () => {
        state.sync.authMode = btn.dataset.syncAuthMode;
        state.sync.pendingMessage = "";
        rerenderSettingsCached();
      };
    });

    const regModeSel = document.getElementById("sync-reg-vault-mode");
    if (regModeSel) {
      regModeSel.onchange = () => {
        state.sync.regVaultMode = regModeSel.value;
        rerenderSettingsCached();
      };
    }

    const authForm = document.getElementById("sync-auth-form");
    if (authForm) {
      authForm.onsubmit = async (e) => {
        e.preventDefault();
        const urlIn = (document.getElementById("sync-server-url")?.value || state.sync.config.server_url || "").trim();
        if (!urlIn) return toast("Save your Sync Server URL first.", true);
        try {
          state.sync.config = await api("/api/sync/config", { method: "POST", body: JSON.stringify({ server_url: urlIn }) });
          const f = formToObj(e.target);
          state.sync.lastError = "";
          state.sync.pendingMessage = "";
          if (state.sync.authMode === "register") {
            const vMode = f.auth_mode || state.sync.regVaultMode || "two_password";
            let regBody;
            if (vMode === "single_password") {
              const authSalt = window.PulseSyncCrypto.generateAuthSalt();
              const authIters = window.PulseSyncCrypto.PBKDF2_ITERS;
              const derived = await window.PulseSyncCrypto.deriveLinkedKeys(f.password, authSalt, authIters);
              regBody = {
                username: f.username,
                email: (f.email || "").trim(),
                auth_mode: "single_password",
                auth_salt: authSalt,
                auth_iters: authIters,
                auth_hash: derived.auth_hash,
              };
            } else {
              regBody = {
                username: f.username,
                password: f.password,
                email: (f.email || "").trim(),
                auth_mode: "two_password",
              };
            }
            const res = await syncRelay("POST", "/sync/v1/auth/register", regBody);
            if (!res.ok) throw new Error((res.data && res.data.error) || `HTTP ${res.status}`);
            state.sync.pendingMessage = res.data.message || "Account requested — waiting for admin approval.";
            if (res.data.status === "approved") state.sync.authMode = "login";
            toast(state.sync.pendingMessage);
            rerenderSettingsCached();
          } else {
            const pRes = await syncRelay("GET", `/sync/v1/auth/params?username=${encodeURIComponent(f.username)}`);
            let derived = null;
            let loginBody = { username: f.username };
            if (pRes.ok && pRes.data && pRes.data.auth_mode === "single_password" && pRes.data.auth_salt) {
              derived = await window.PulseSyncCrypto.deriveLinkedKeys(f.password, pRes.data.auth_salt, pRes.data.auth_iters);
              loginBody.auth_hash = derived.auth_hash;
            } else {
              loginBody.password = f.password;
            }
            const res = await syncRelay("POST", "/sync/v1/auth/login", loginBody);
            if (res.status === 403) {
              state.sync.pendingMessage = (res.data && res.data.error) || "Account not approved.";
              rerenderSettingsCached();
              return;
            }
            if (!res.ok) throw new Error((res.data && res.data.error) || `HTTP ${res.status}`);
            if (res.data && res.data.requires_2fa && res.data.pending_token) {
              // Hold vault_key strictly in client RAM until 2FA succeeds (never stored on disk!)
              if (derived && derived.vault_key) window.PulseSyncCrypto.setPendingVaultKey(derived.vault_key);
              open2FALoginModal(res.data, rerenderSettingsCached);
              return;
            }
            const userInfo = res.data.user || {};
            toast(`Signed in as ${userInfo.username || f.username}!`);
            await loadSyncState({ includeRemote: true, rerender: false });
            let newRecKey = "";
            if (derived && userInfo.auth_mode === "single_password") {
              if (state.sync.keystoreExists && state.sync.keystore) {
                await window.PulseSyncCrypto.unlockWithVaultKey(derived.vault_key, state.sync.keystore, userInfo.user_id);
                await tryAutoUnlockLockdown();
                await tryAutoUnlockVault();
                await tryAutoUnlockMail();
                toast("Vault & linked features unlocked automatically (Single-Password Mode)!");
              } else {
                const created = await window.PulseSyncCrypto.createKeystoreWithVaultKey(
                  derived.vault_key,
                  userInfo.user_id,
                  null,
                  userInfo.auth_salt || pRes.data.auth_salt,
                  userInfo.auth_iters || pRes.data.auth_iters
                );
                const putRes = await syncRelay("PUT", "/sync/v1/keystore", created.keystore);
                if (!putRes.ok) throw new Error((putRes.data && putRes.data.error) || "Failed to initialize keystore.");
                state.sync.keystore = created.keystore;
                state.sync.keystoreExists = true;
                newRecKey = created.recoveryKey;
              }
            }
            updateSidebarSyncBtn();
            rerenderSettingsCached();
            if (newRecKey) openRecoveryKeyModal(newRecKey);
          }
        } catch (err) {
          state.sync.lastError = err.message;
          toast(err.message, true);
          rerenderSettingsCached();
        }
      };
    }

    const refBtn = document.getElementById("btn-sync-refresh");
    if (refBtn) refBtn.onclick = () => loadSyncState({ includeRemote: true, rerender: true }).then(() => toast("Sync status refreshed!"));
    const admRefBtn = document.getElementById("btn-sync-admin-refresh");
    if (admRefBtn) admRefBtn.onclick = () => loadSyncState({ includeRemote: true, rerender: true }).then(() => toast("Admin metadata refreshed!"));

    const logoutBtn = document.getElementById("btn-sync-logout");
    if (logoutBtn) {
      logoutBtn.onclick = async () => {
        try { await syncRelay("POST", "/sync/v1/auth/logout", {}); } catch {}
        await api("/api/sync/logout-local", { method: "POST", body: "{}" }).catch(() => {});
        if (window.PulseSyncCrypto) window.PulseSyncCrypto.lock();
        if (window.LifeLedgerDeviceKeys) await window.LifeLedgerDeviceKeys.clearSyncKey().catch(() => {});
        await loadSyncState({ includeRemote: false, rerender: true });
        toast("Signed out this device (local data untouched).");
      };
    }

    const setupKeyForm = document.getElementById("sync-setup-key-form");
    if (setupKeyForm) {
      setupKeyForm.onsubmit = async (e) => {
        e.preventDefault();
        try {
          const f = formToObj(e.target);
          const uid = state.sync.me ? state.sync.me.user_id : state.sync.config.user_id;
          let created;
          if (state.sync.me && state.sync.me.auth_mode === "single_password" && state.sync.me.auth_salt) {
            const d = await window.PulseSyncCrypto.deriveLinkedKeys(f.passphrase, state.sync.me.auth_salt, state.sync.me.auth_iters);
            created = await window.PulseSyncCrypto.createKeystoreWithVaultKey(d.vault_key, uid, null, state.sync.me.auth_salt, state.sync.me.auth_iters);
          } else {
            if (f.passphrase !== f.confirm) throw new Error("Passphrases do not match.");
            created = await window.PulseSyncCrypto.createKeystore(f.passphrase, uid);
          }
          const putRes = await syncRelay("PUT", "/sync/v1/keystore", created.keystore);
          if (!putRes.ok) throw new Error((putRes.data && putRes.data.error) || "Failed to save keystore.");
          state.sync.keystore = created.keystore;
          state.sync.keystoreExists = true;
          updateSidebarSyncBtn();
          rerenderSettingsCached();
          openRecoveryKeyModal(created.recoveryKey);
        } catch (err) {
          toast(err.message, true);
        }
      };
    }

    const unlockForm = document.getElementById("sync-unlock-form");
    if (unlockForm) {
      unlockForm.onsubmit = async (e) => {
        e.preventDefault();
        try {
          const f = formToObj(e.target);
          const uid = state.sync.me ? state.sync.me.user_id : state.sync.config.user_id;
          if (state.sync.me && state.sync.me.auth_mode === "single_password" && state.sync.me.auth_salt) {
            const d = await window.PulseSyncCrypto.deriveLinkedKeys(f.passphrase, state.sync.me.auth_salt, state.sync.me.auth_iters);
            await window.PulseSyncCrypto.unlockWithVaultKey(d.vault_key, state.sync.keystore, uid);
          } else {
            await window.PulseSyncCrypto.unlockWithPassphrase(f.passphrase, state.sync.keystore, uid);
          }
          await tryAutoUnlockLockdown();
          await tryAutoUnlockVault();
          await tryAutoUnlockMail();
          if (e.target.remember_key && e.target.remember_key.checked && window.LifeLedgerDeviceKeys) {
            await window.LifeLedgerDeviceKeys.setSyncKey(window.PulseSyncCrypto.getRuntimeKey());
            try { localStorage.setItem("ll_desk_stay_asked", "1"); } catch {}
          } else if (window.LifeLedgerDeviceKeys) {
            await window.LifeLedgerDeviceKeys.clearSyncKey();
          }
          toast("Sync encryption unlocked!");
          updateSidebarSyncBtn();
          rerenderSettingsCached();
        } catch (err) {
          toast(err.message, true);
        }
      };
    }

    const swModeBtn = document.getElementById("btn-sync-switch-mode");
    if (swModeBtn) swModeBtn.onclick = () => openSwitchAuthModeModal(rerenderSettingsCached);

    const emailResetBtn = document.getElementById("btn-sync-open-email-reset");
    if (emailResetBtn) emailResetBtn.onclick = () => openEmailPasswordResetModal();

    const emailForm = document.getElementById("sync-email-form");
    if (emailForm) {
      emailForm.onsubmit = async (e) => {
        e.preventDefault();
        try {
          const em = (e.target.email.value || "").trim();
          const res = await syncRelay("PUT", "/sync/v1/me/email", { email: em });
          if (!res.ok) throw new Error((res.data && res.data.error) || "Failed to save email.");
          if (state.sync.me) state.sync.me.email = res.data.email || "";
          toast(res.data.email ? "Account email saved!" : "Account email cleared.");
          await loadSyncState({ includeRemote: true, rerender: true });
        } catch (err) { toast(err.message, true); }
      };
    }

    const totpSetupBtn = document.getElementById("btn-sync-totp-setup");
    if (totpSetupBtn) totpSetupBtn.onclick = () => openTotpSetupModal(rerenderSettingsCached);

    const totpDisBtn = document.getElementById("btn-sync-totp-disable");
    if (totpDisBtn) {
      totpDisBtn.onclick = () => {
        const isSingle = (state.sync.me && state.sync.me.auth_mode) === "single_password";
        openModal(
          "Disable Authenticator App (TOTP)",
          `<form id="sync-totp-dis-form" class="form-grid">
            <div class="muted form-field full" style="font-size:12px">Verify with your ${isSingle ? "account password" : "login password"} or a current 6-digit TOTP code to disable Authenticator 2FA.</div>
            <div class="form-field full"><label>Password (optional if entering code)</label><input type="password" name="password" autocomplete="current-password" /></div>
            <div class="form-field full"><label>6-Digit TOTP Code (optional if entering password)</label><input type="text" name="code" inputmode="numeric" maxlength="6" placeholder="123456" /></div>
            <div class="form-field full"><button type="submit" class="btn btn-danger btn-sm" style="width:100%;justify-content:center">Disable TOTP 2FA</button></div>
          </form>`,
          false,
          { skipAutoMode: true }
        );
        document.getElementById("sync-totp-dis-form").onsubmit = async (e) => {
          e.preventDefault();
          try {
            const f = formToObj(e.target);
            const body = { code: (f.code || "").trim() };
            if (f.password) {
              if (isSingle && state.sync.me.auth_salt) {
                const d = await window.PulseSyncCrypto.deriveLinkedKeys(f.password, state.sync.me.auth_salt, state.sync.me.auth_iters);
                body.auth_hash = d.auth_hash;
              } else body.password = f.password;
            }
            const res = await syncRelay("POST", "/sync/v1/me/2fa/totp/disable", body);
            if (!res.ok) throw new Error((res.data && res.data.error) || "Failed to disable TOTP.");
            closeModal();
            toast("Authenticator App (TOTP) 2FA disabled.");
            await loadSyncState({ includeRemote: true, rerender: true });
          } catch (err) { toast(err.message, true); }
        };
      };
    }

    const emailOtpEnBtn = document.getElementById("btn-sync-email-otp-enable");
    if (emailOtpEnBtn) {
      emailOtpEnBtn.onclick = () => {
        const curEmail = (state.sync.me && state.sync.me.email) || "";
        openModal(
          "Enable Email OTP (2FA)",
          `<form id="sync-eotp-send-form" class="form-grid">
            <div class="muted form-field full" style="font-size:12px">We'll email a 6-digit confirmation code to verify you can receive codes before enabling Email OTP.</div>
            <div class="form-field full"><label>Email Address</label><input type="email" name="email" required value="${esc(curEmail)}" placeholder="you@example.com" /></div>
            <div class="form-field full"><button type="submit" class="btn btn-primary btn-sm" style="width:100%;justify-content:center">Send 6-Digit Verification Code</button></div>
          </form>
          <form id="sync-eotp-ver-form" class="form-grid mt-12" style="display:none">
            <div class="form-field full"><label>Enter 6-Digit Code From Email</label><input type="text" name="code" required inputmode="numeric" maxlength="6" placeholder="123456" /></div>
            <div class="form-field full"><button type="submit" class="btn btn-primary btn-sm" style="width:100%;justify-content:center">Confirm &amp; Enable Email OTP</button></div>
          </form>`,
          false,
          { skipAutoMode: true }
        );
        document.getElementById("sync-eotp-send-form").onsubmit = async (e) => {
          e.preventDefault();
          try {
            const em = e.target.email.value.trim();
            const res = await syncRelay("POST", "/sync/v1/me/2fa/email/send-setup", { email: em });
            if (!res.ok) throw new Error((res.data && res.data.error) || "Could not send verification email.");
            toast(`Code sent to ${res.data.email_hint || em}!`);
            document.getElementById("sync-eotp-ver-form").style.display = "";
          } catch (err) { toast(err.message, true); }
        };
        document.getElementById("sync-eotp-ver-form").onsubmit = async (e) => {
          e.preventDefault();
          try {
            const res = await syncRelay("POST", "/sync/v1/me/2fa/email/enable", { code: e.target.code.value.trim() });
            if (!res.ok) throw new Error((res.data && res.data.error) || "Invalid code.");
            closeModal();
            toast("Email OTP 2FA enabled!");
            await loadSyncState({ includeRemote: true, rerender: true });
            if (res.data.backup_codes && res.data.backup_codes.length) openBackupCodesModal(res.data.backup_codes);
          } catch (err) { toast(err.message, true); }
        };
      };
    }

    const emailOtpDisBtn = document.getElementById("btn-sync-email-otp-disable");
    if (emailOtpDisBtn) {
      emailOtpDisBtn.onclick = () => {
        const isSingle = (state.sync.me && state.sync.me.auth_mode) === "single_password";
        openModal(
          "Disable Email OTP (2FA)",
          `<form id="sync-eotp-dis-form" class="form-grid">
            <div class="form-field full"><label>Confirm Account Password</label><input type="password" name="password" required autocomplete="current-password" /></div>
            <div class="form-field full"><button type="submit" class="btn btn-danger btn-sm" style="width:100%;justify-content:center">Disable Email OTP</button></div>
          </form>`,
          false,
          { skipAutoMode: true }
        );
        document.getElementById("sync-eotp-dis-form").onsubmit = async (e) => {
          e.preventDefault();
          try {
            const pw = e.target.password.value;
            const body = {};
            if (isSingle && state.sync.me.auth_salt) {
              const d = await window.PulseSyncCrypto.deriveLinkedKeys(pw, state.sync.me.auth_salt, state.sync.me.auth_iters);
              body.auth_hash = d.auth_hash;
            } else body.password = pw;
            const res = await syncRelay("POST", "/sync/v1/me/2fa/email/disable", body);
            if (!res.ok) throw new Error((res.data && res.data.error) || "Failed to disable Email OTP.");
            closeModal();
            toast("Email OTP disabled.");
            await loadSyncState({ includeRemote: true, rerender: true });
          } catch (err) { toast(err.message, true); }
        };
      };
    }

    const bcRegenBtn = document.getElementById("btn-sync-backup-regen");
    if (bcRegenBtn) {
      bcRegenBtn.onclick = () => {
        const isSingle = (state.sync.me && state.sync.me.auth_mode) === "single_password";
        openModal(
          "Regenerate 8 Backup Codes",
          `<form id="sync-bc-regen-form" class="form-grid">
            <div class="muted form-field full" style="font-size:12px">This invalidates all previous unused backup codes and creates 8 fresh single-use codes.</div>
            <div class="form-field full"><label>Confirm Account Password</label><input type="password" name="password" required autocomplete="current-password" /></div>
            <div class="form-field full"><button type="submit" class="btn btn-primary btn-sm" style="width:100%;justify-content:center">Generate 8 New Backup Codes</button></div>
          </form>`,
          false,
          { skipAutoMode: true }
        );
        document.getElementById("sync-bc-regen-form").onsubmit = async (e) => {
          e.preventDefault();
          try {
            const pw = e.target.password.value;
            const body = {};
            if (isSingle && state.sync.me.auth_salt) {
              const d = await window.PulseSyncCrypto.deriveLinkedKeys(pw, state.sync.me.auth_salt, state.sync.me.auth_iters);
              body.auth_hash = d.auth_hash;
            } else body.password = pw;
            const res = await syncRelay("POST", "/sync/v1/me/2fa/backup-codes/regenerate", body);
            if (!res.ok) throw new Error((res.data && res.data.error) || "Failed to regenerate backup codes.");
            closeModal();
            await loadSyncState({ includeRemote: true, rerender: true });
            openBackupCodesModal(res.data.backup_codes || []);
          } catch (err) { toast(err.message, true); }
        };
      };
    }

    const lockBtn = document.getElementById("btn-sync-lock");
    if (lockBtn) {
      lockBtn.onclick = () => {
        window.PulseSyncCrypto.lock();
        updateSidebarSyncBtn();
        rerenderSettingsCached();
        toast("Sync encryption locked (RAM key cleared).");
      };
    }
    const forgetSyncKeyBtn = document.getElementById("btn-sync-forget-key");
    if (forgetSyncKeyBtn) {
      forgetSyncKeyBtn.onclick = async () => {
        if (window.LifeLedgerDeviceKeys) await window.LifeLedgerDeviceKeys.clearSyncKey();
        window.PulseSyncCrypto.lock();
        updateSidebarSyncBtn();
        rerenderSettingsCached();
        toast("Saved Sync key removed from this computer.");
      };
    }
    const recBtn = document.getElementById("btn-sync-open-recover");
    if (recBtn) recBtn.onclick = () => openRecoverPassphraseModal(rerenderSettingsCached);
    const chpBtn = document.getElementById("btn-sync-change-pass");
    if (chpBtn) chpBtn.onclick = () => openChangePassphraseModal(rerenderSettingsCached);
    const regenRecBtn = document.getElementById("btn-sync-regen-recovery");
    if (regenRecBtn) {
      regenRecBtn.onclick = () => {
        const isSingle = (state.sync.me && state.sync.me.auth_mode) === "single_password";
        openModal(
          "Generate New 32-Char Recovery Key",
          `<form id="sync-regen-rec-form" class="form-grid">
            <div class="muted form-field full" style="font-size:12px;line-height:1.45">Your original recovery key isn't stored anywhere in plaintext. Enter your ${isSingle ? "account password" : "sync encryption passphrase"} to issue a brand-new 32-character Recovery Key for your <strong>exact same encrypted data</strong>.</div>
            <div class="form-field full"><label>${isSingle ? "Account Password" : "Sync Encryption Passphrase"}</label><input type="password" name="passphrase" required autocomplete="current-password" placeholder="Enter password" /></div>
            <div class="form-field full"><button type="submit" class="btn btn-primary btn-sm" style="width:100%;justify-content:center">🛟 Generate New 32-Char Key</button></div>
          </form>`,
          false,
          { skipAutoMode: true }
        );
        document.getElementById("sync-regen-rec-form").onsubmit = async (e) => {
          e.preventDefault();
          try {
            const pw = e.target.passphrase.value;
            const uid = state.sync.me ? state.sync.me.user_id : state.sync.config.user_id;
            let out;
            if (isSingle && state.sync.me.auth_salt) {
              const d = await window.PulseSyncCrypto.deriveLinkedKeys(pw, state.sync.me.auth_salt, state.sync.me.auth_iters);
              out = await window.PulseSyncCrypto.regenerateRecoveryKeyWithVaultKey(d.vault_key, state.sync.keystore, uid);
            } else {
              out = await window.PulseSyncCrypto.regenerateRecoveryKey(pw, state.sync.keystore, uid);
            }
            const putRes = await syncRelay("PUT", "/sync/v1/keystore", out.keystore);
            if (!putRes.ok) throw new Error((putRes.data && putRes.data.error) || "Failed to update keystore.");
            state.sync.keystore = out.keystore;
            closeModal();
            openRecoveryKeyModal(out.recoveryKey);
          } catch (err) {
            toast(err.message, true);
          }
        };
      };
    }

    const resetArchBtn = document.getElementById("btn-sync-reset-archive");
    if (resetArchBtn) {
      resetArchBtn.onclick = () => {
        openModal(
          "Reset Sync Key & Archive Old Data",
          `<form id="sync-reset-arch-form" class="form-grid">
            <div class="muted form-field full" style="font-size:12px;line-height:1.45">Your old encrypted revisions, backups, attachments, and keystore will <strong>NOT be destroyed</strong> — the server moves them safely into <code>data/forgotten_vaults/</code>. You'll keep your same account and immediately set a new encryption passphrase &amp; 24-word recovery key.</div>
            <div class="form-field full"><label>Type <code>RESET KEY</code> to confirm</label><input type="text" name="confirm_text" required autocomplete="off" placeholder="RESET KEY" /></div>
            <div class="form-field full"><button type="submit" class="btn btn-primary btn-sm" style="width:100%;justify-content:center">♻ Archive Old Vault &amp; Reset Key</button></div>
          </form>`,
          false,
          { skipAutoMode: true }
        );
        document.getElementById("sync-reset-arch-form").onsubmit = async (e) => {
          e.preventDefault();
          try {
            const ct = e.target.confirm_text.value.trim().toUpperCase();
            if (ct !== "RESET KEY") throw new Error('Type "RESET KEY" exactly to continue.');
            const res = await syncRelay("POST", "/sync/v1/keystore/reset-archive", { confirm_text: "RESET KEY", reason: "desktop_forgotten_passphrase" });
            if (!res.ok) throw new Error((res.data && res.data.error) || "Reset failed.");
            window.PulseSyncCrypto.lock();
            if (window.LifeLedgerDeviceKeys) await window.LifeLedgerDeviceKeys.clearSyncKey().catch(() => {});
            state.sync.keystore = null;
            state.sync.keystoreExists = false;
            closeModal();
            toast(`Archived ${res.data.archived_blobs || 0} rev(s) into forgotten_vaults/. Create your new passphrase!`);
            rerenderSettingsCached();
          } catch (err) { toast(err.message, true); }
        };
      };
    }

    const delAcctBtn = document.getElementById("btn-sync-delete-account");
    if (delAcctBtn) {
      delAcctBtn.onclick = () => {
        const uname = (state.sync.me && state.sync.me.username) || (state.sync.config && state.sync.config.username) || "";
        openModal(
          "Permanently Delete Sync Account",
          `<form id="sync-del-acct-form" class="form-grid">
            <div class="muted form-field full" style="font-size:12px;line-height:1.45;color:#fca5a5">Multi-step safety hurdle. Permanently deletes your sync server account, keystore, sessions, encrypted blobs, backups &amp; attachments (verified <strong>0 rows remain</strong>) and signs out this PC. Your local SQLite ledger stays safe unless you reset it separately.</div>
            <div class="form-field"><label>Account Password</label><input type="password" name="password" required autocomplete="current-password" /></div>
            <div class="form-field"><label>Confirm Exact Username (${esc(uname)})</label><input type="text" name="confirm_username" required autocomplete="off" placeholder="${esc(uname)}" /></div>
            <div class="form-field full"><label>Type <code>DELETE MY ACCOUNT</code></label><input type="text" name="confirm_text" required autocomplete="off" placeholder="DELETE MY ACCOUNT" /></div>
            <label class="checkbox-row full" style="font-size:12px;gap:8px"><input type="checkbox" name="include_archives" checked /> Also permanently delete any <code>forgotten_vaults/</code> archives</label>
            <div class="form-field full"><button type="submit" class="btn btn-danger btn-sm" style="width:100%;justify-content:center">⚠ Delete Sync Account &amp; Verify Wipe</button></div>
          </form>`,
          false,
          { skipAutoMode: true }
        );
        document.getElementById("sync-del-acct-form").onsubmit = async (e) => {
          e.preventDefault();
          try {
            const f = e.target;
            const delBody = {
              confirm_username: f.confirm_username.value.trim(),
              confirm_text: f.confirm_text.value.trim(),
              include_archives: Boolean(f.include_archives && f.include_archives.checked),
            };
            if (state.sync.me && state.sync.me.auth_mode === "single_password" && state.sync.me.auth_salt) {
              const d = await window.PulseSyncCrypto.deriveLinkedKeys(f.password.value, state.sync.me.auth_salt, state.sync.me.auth_iters);
              delBody.auth_hash = d.auth_hash;
            } else {
              delBody.password = f.password.value;
            }
            const res = await syncRelay("POST", "/sync/v1/me/delete", delBody);
            if (!res.ok) throw new Error((res.data && res.data.error) || "Account deletion rejected.");
            window.PulseSyncCrypto.lock();
            if (window.LifeLedgerDeviceKeys) await window.LifeLedgerDeviceKeys.clearSyncKey().catch(() => {});
            await api("/api/sync/logout-local", { method: "POST", body: JSON.stringify({ clear_server_url: false }) }).catch(() => {});
            state.sync.me = null;
            state.sync.keystore = null;
            state.sync.keystoreExists = false;
            closeModal();
            toast(`Sync account "${res.data.deleted_username}" wiped — 0 rows remaining.`);
            rerenderSettingsCached();
          } catch (err) { toast(err.message, true); }
        };
      };
    }

    const autoChk = document.getElementById("chk-sync-auto");
    if (autoChk) {
      autoChk.onchange = async () => {
        state.sync.config = await api("/api/sync/config", { method: "POST", body: JSON.stringify({ auto_sync: autoChk.checked }) });
        toast(autoChk.checked ? "Auto-sync enabled while unlocked!" : "Auto-sync turned off.");
      };
    }
    const smartBtn = document.getElementById("btn-sync-smart");
    if (smartBtn) smartBtn.onclick = () => runSmartSync();
    const pushBtn = document.getElementById("btn-sync-push");
    if (pushBtn) pushBtn.onclick = () => pushEncryptedSnapshot();
    const pullBtn = document.getElementById("btn-sync-pull");
    if (pullBtn) pullBtn.onclick = () => {
      if (confirm("Pull latest encrypted snapshot from server?\n\nAn automatic pre-sync backup of your local database will be saved first.")) pullEncryptedSnapshot();
    };
    const logBtn = document.getElementById("btn-sync-view-log");
    if (logBtn) logBtn.onclick = openDesktopSyncLogModal;

    document.querySelectorAll("[data-sync-restore-rev]").forEach((btn) => {
      btn.onclick = () => {
        const rev = Number(btn.dataset.syncRestoreRev);
        if (confirm(`Restore encrypted revision rev ${rev}?\n\nAn automatic pre-sync backup of your local database will be saved first.`)) pullEncryptedSnapshot(rev);
      };
    });

    const bakForm = document.getElementById("sync-backup-upload-form");
    if (bakForm) {
      bakForm.onsubmit = async (e) => {
        e.preventDefault();
        if (!window.PulseSyncCrypto || !window.PulseSyncCrypto.isUnlocked()) return toast("Unlock sync encryption first.", true);
        const btn = bakForm.querySelector("button[type=submit]");
        const orig = btn.textContent;
        btn.disabled = true;
        btn.textContent = "Uploading...";
        try {
          const f = formToObj(bakForm);
          const uid = state.sync.me ? state.sync.me.user_id : state.sync.config.user_id;
          const keyEpoch = Number((state.sync.keystore && state.sync.keystore.key_epoch) || 1);
          const snapshot = await api("/api/sync/export-snapshot");
          const enc = await window.PulseSyncCrypto.encryptBlob(snapshot, {
            user_id: uid,
            key_epoch: keyEpoch,
            blob_type: "backup",
            rev: 0,
          });
          const res = await syncRelay("POST", "/sync/v1/backups", {
            label: (f.label || "").trim(),
            replace_oldest: Boolean(bakForm.elements.replace_oldest && bakForm.elements.replace_oldest.checked),
            key_epoch: enc.key_epoch,
            schema_version: Number(snapshot.schema_version || 19),
            iv: enc.iv,
            aad: enc.aad,
            ciphertext: enc.ciphertext,
            ciphertext_sha256: enc.ciphertext_sha256,
          });
          if (!res.ok) throw new Error((res.data && res.data.error) || `Upload failed (HTTP ${res.status})`);
          toast(`Encrypted cloud backup saved (${res.data.label || "Backup"})!`);
          await loadSyncState({ includeRemote: true, rerender: true });
        } catch (err) {
          toast(err.message, true);
          btn.disabled = false;
          btn.textContent = orig;
        }
      };
    }

    document.querySelectorAll("[data-sync-restore-backup]").forEach((btn) => {
      btn.onclick = async () => {
        const bid = btn.dataset.syncRestoreBackup;
        if (!confirm("Restore this encrypted cloud backup?\n\nAn automatic local pre-sync backup will be saved first.")) return;
        try {
          const res = await syncRelay("GET", `/sync/v1/backups/${bid}`);
          if (!res.ok || !res.data.backup) throw new Error((res.data && res.data.error) || "Backup download failed.");
          const bak = res.data.backup;
          const uid = state.sync.me ? state.sync.me.user_id : state.sync.config.user_id;
          const dec = await window.PulseSyncCrypto.decryptBlob(bak, {
            user_id: uid,
            blob_type: "backup",
            key_epoch: bak.key_epoch,
          });
          const appliedBak = await api("/api/sync/apply-snapshot", { method: "POST", body: JSON.stringify({ snapshot: dec }) });
          await loadMeta();
          if (appliedBak && Array.isArray(appliedBak.warnings) && appliedBak.warnings.length) {
            state.sync.versionWarning = appliedBak.warnings.join(" ");
            toast(`Restored "${bak.label || bid}" with note: ${appliedBak.warnings[0]}`);
          } else {
            toast(`Restored cloud backup "${bak.label || bid}"!`);
          }
          await loadSyncState({ includeRemote: true, rerender: true });
        } catch (err) {
          toast(err.message, true);
        }
      };
    });

    document.querySelectorAll("[data-sync-delete-backup]").forEach((btn) => {
      btn.onclick = async () => {
        const bid = btn.dataset.syncDeleteBackup;
        if (!confirm("Delete this encrypted cloud backup from the server?")) return;
        try {
          const res = await syncRelay("DELETE", `/sync/v1/backups/${bid}`);
          if (!res.ok) throw new Error((res.data && res.data.error) || "Delete failed.");
          toast("Cloud backup deleted.");
          await loadSyncState({ includeRemote: true, rerender: true });
        } catch (err) {
          toast(err.message, true);
        }
      };
    });

    document.querySelectorAll("[data-sync-quota-preset]").forEach((btn) => {
      btn.onclick = () => {
        const inp = document.getElementById("sync-adm-quota-mb");
        if (inp) inp.value = btn.dataset.syncQuotaPreset;
      };
    });

    const admSetForm = document.getElementById("sync-admin-settings-form");
    if (admSetForm) {
      admSetForm.onsubmit = async (e) => {
        e.preventDefault();
        try {
          const f = formToObj(admSetForm);
          const payload = {
            default_quota_mb: Number(f.default_quota_mb),
            max_revisions: Number(f.max_revisions),
            max_backups_per_user: Number(f.max_backups_per_user),
            max_upload_mb: Number(f.max_upload_mb),
            apply_quota_to_users: Boolean(admSetForm.elements.apply_quota_to_users && admSetForm.elements.apply_quota_to_users.checked),
          };
          const res = await syncRelay("PUT", "/sync/v1/admin/settings", payload);
          if (!res.ok) throw new Error((res.data && res.data.error) || "Failed to save server limits.");
          const st = res.data.settings || {};
          toast(`Saved limits: ${st.default_quota_mb} MB quota, ${st.max_revisions} revs, ${st.max_backups_per_user} backups` + (st.pruned_revisions ? ` (pruned ${st.pruned_revisions} oldest)` : "") + "!");
          await loadSyncState({ includeRemote: true, rerender: true });
        } catch (err) {
          toast(err.message, true);
        }
      };
    }

    document.querySelectorAll("[data-sync-revoke-device]").forEach((btn) => {
      btn.onclick = async () => {
        const sid = btn.dataset.syncRevokeDevice;
        const isCur = btn.dataset.syncCurrent === "1";
        if (!confirm(isCur ? "Revoke THIS device session? You will be signed out immediately." : "Revoke this device session? It will be kicked out immediately.")) return;
        try {
          const res = await syncRelay("POST", `/sync/v1/devices/${sid}/revoke`, {});
          if (!res.ok) throw new Error((res.data && res.data.error) || "Revoke failed.");
          if (isCur && window.PulseSyncCrypto) window.PulseSyncCrypto.lock();
          toast("Device session revoked!");
          await loadSyncState({ includeRemote: !isCur, rerender: true });
        } catch (err) {
          toast(err.message, true);
        }
      };
    });

    document.querySelectorAll("[data-admin-user-act]").forEach((btn) => {
      btn.onclick = async () => {
        const uid = btn.dataset.adminUid;
        const act = btn.dataset.adminUserAct;
        if ((act === "disable" || act === "reject" || act === "revoke-sessions") && !confirm(`Confirm admin action "${act}" for user #${uid}?`)) return;
        try {
          const res = await syncRelay("POST", `/sync/v1/admin/users/${uid}/${act}`, {});
          if (!res.ok) throw new Error((res.data && res.data.error) || `Admin action failed (HTTP ${res.status}).`);
          toast(`Admin action "${act}" completed!`);
          await loadSyncState({ includeRemote: true, rerender: true });
        } catch (err) {
          toast(err.message, true);
        }
      };
    });

    const admUpdBrSel = document.getElementById("sync-adm-upd-branch");
    if (admUpdBrSel) {
      admUpdBrSel.onchange = async () => {
        state.sync.adminUpdaterBranch = admUpdBrSel.value || "master";
        try {
          const r = await syncRelay("GET", `/sync/v1/admin/updates/status?branch=${encodeURIComponent(state.sync.adminUpdaterBranch)}`);
          if (r && r.ok) state.sync.adminUpdater = r.data;
        } catch {}
        rerenderSettingsCached();
      };
    }
    const admUpdCheck = document.getElementById("btn-sync-adm-upd-check");
    if (admUpdCheck) {
      admUpdCheck.onclick = async () => {
        const br = state.sync.adminUpdaterBranch || "master";
        try {
          const r = await syncRelay("GET", `/sync/v1/admin/updates/status?fetch=1&branch=${encodeURIComponent(br)}`);
          if (!r.ok) throw new Error((r.data && r.data.error) || "Update check failed.");
          state.sync.adminUpdater = r.data;
          toast(r.data.update_available ? `Server update available on ${r.data.branch}!` : `Server checked (${br}).`);
          rerenderSettingsCached();
        } catch (err) { toast(err.message, true); }
      };
    }
    const runDeskSrvUpd = async (sub, bodyObj, okTxt) => {
      try {
        const r = await syncRelay("POST", `/sync/v1/admin/updates/${sub}`, bodyObj || {});
        if (!r.ok) throw new Error((r.data && r.data.error) || `Server update failed (HTTP ${r.status}).`);
        toast((r.data && r.data.message) || okTxt || "Server updated!");
        await loadSyncState({ includeRemote: true, rerender: true });
      } catch (err) { toast(err.message, true); }
    };
    const admUpdPull = document.getElementById("btn-sync-adm-upd-pull");
    if (admUpdPull) {
      admUpdPull.onclick = () => {
        const br = state.sync.adminUpdaterBranch || "master";
        const u = state.sync.adminUpdater || {};
        const isSwitch = Boolean(u.branch && !u.detached && u.branch.toLowerCase() !== br.toLowerCase());
        if (!confirm(`Pull latest ${br} onto the sync server${isSwitch ? ` (switching from ${u.branch})` : ""}? data/ & .env stay safe.`)) return;
        runDeskSrvUpd("git-pull", { branch: br, force_clean: Boolean(u.dirty || isSwitch) }, `Pulled ${br}! Restart server to apply.`);
      };
    }
    const admUpdInit = document.getElementById("btn-sync-adm-upd-init");
    if (admUpdInit) {
      admUpdInit.onclick = () => {
        const br = state.sync.adminUpdaterBranch || "master";
        if (confirm(`Connect sync server folder to GitHub on ${br}? data/ & .env stay untouched.`)) {
          runDeskSrvUpd("git-init", { branch: br }, `Connected server to GitHub (${br})!`);
        }
      };
    }
    const admUpdClean = document.getElementById("btn-sync-adm-upd-clean");
    if (admUpdClean) {
      admUpdClean.onclick = () => {
        if (confirm("Reset local edited code files on the sync server? data/ & .env stay safe.")) {
          runDeskSrvUpd("git-clean", {}, "Server local code reset to HEAD.");
        }
      };
    }
    const admUpdCloud = document.getElementById("btn-sync-adm-upd-cloud");
    if (admUpdCloud) {
      admUpdCloud.onclick = () => {
        const br = state.sync.adminUpdaterBranch || "master";
        if (confirm(`Download & apply latest ${br} directly from GitHub ZIP on the sync server? DB backup runs first.`)) {
          runDeskSrvUpd("cloud-sync", { branch: br }, `Cloud updated (${br})! Restart server to apply.`);
        }
      };
    }
    const admUpdZipBtn = document.getElementById("btn-sync-adm-upd-zip");
    const admUpdZipIn = document.getElementById("sync-adm-upd-zip-input");
    if (admUpdZipBtn && admUpdZipIn) {
      admUpdZipBtn.onclick = () => { admUpdZipIn.value = ""; admUpdZipIn.click(); };
      admUpdZipIn.onchange = () => {
        const file = admUpdZipIn.files && admUpdZipIn.files[0];
        if (!file) return;
        if (!confirm(`Upload & apply "${file.name}" to the sync server? data/ & .env stay safe.`)) return;
        const reader = new FileReader();
        reader.onload = () => runDeskSrvUpd("upload-zip", { zip_base64: String(reader.result || "") }, `Applied ${file.name}!`);
        reader.readAsDataURL(file);
      };
    }
    const admUpdRestart = document.getElementById("btn-sync-adm-upd-restart");
    if (admUpdRestart) {
      admUpdRestart.onclick = async () => {
        if (!confirm("Restart the LifeLedger Sync Server now? Connected clients reconnect automatically in ~2–5 seconds.")) return;
        try {
          const r = await syncRelay("POST", "/sync/v1/admin/updates/restart", {});
          if (!r.ok) throw new Error((r.data && r.data.error) || "Restart failed.");
          toast("Sync server restarting… refreshing shortly.");
          setTimeout(() => loadSyncState({ includeRemote: true, rerender: true }), 3200);
        } catch (err) { toast(err.message, true); }
      };
    }
    const admMailBtn = document.getElementById("btn-sync-adm-toggle-mail");
    if (admMailBtn) {
      admMailBtn.onclick = async () => {
        const next = !(state.sync.adminMailProxy && state.sync.adminMailProxy.enabled);
        try {
          const r = await syncRelay("PUT", "/sync/v1/admin/mail-proxy", { enabled: next });
          if (!r.ok) throw new Error((r.data && r.data.error) || "Toggle failed.");
          state.sync.adminMailProxy = r.data;
          toast(`Mobile Mail Relay ${next ? "ENABLED" : "DISABLED"}!`);
          rerenderSettingsCached();
        } catch (err) { toast(err.message, true); }
      };
    }
    const admMobBtn = document.getElementById("btn-sync-adm-toggle-mobile");
    if (admMobBtn) {
      admMobBtn.onclick = async () => {
        const nextBlocked = !Boolean(state.sync.adminMobileBlocked);
        if (nextBlocked && !confirm("Block ALL mobile app access on the sync server? Mobile users will be locked out until you re-enable it.")) return;
        try {
          const r = await syncRelay("PUT", "/sync/v1/admin/mobile-access", { mobile_blocked: nextBlocked });
          if (!r.ok) throw new Error((r.data && r.data.error) || "Toggle failed.");
          state.sync.adminMobileBlocked = Boolean(r.data.mobile_blocked);
          toast(r.data.mobile_blocked ? "Mobile access BLOCKED." : "Mobile access ALLOWED.");
          rerenderSettingsCached();
        } catch (err) { toast(err.message, true); }
      };
    }
  }

  // Wire global sidebar Sync button
  const sidebarSyncBtn = document.getElementById("btn-sidebar-sync");
  if (sidebarSyncBtn) {
    sidebarSyncBtn.onclick = () => runSmartSync();
  }

  let _lastNotifiedUpdSha = "";
  async function checkStartupUpdatesPopup(opts = {}) {
    try {
      const s = (state.meta && state.meta.settings) || {};
      if (opts.periodic && s.auto_update_check_10m === "false") return;
      const info = await api("/api/updates/check-startup");
      if (!info || !info.has_update) return;
      if (opts.periodic && info.tip_short && info.tip_short === _lastNotifiedUpdSha) return;
      if (info.tip_short) _lastNotifiedUpdSha = info.tip_short;
      if (opts.periodic) {
        const mb = document.getElementById("modal-backdrop");
        if (mb && !mb.classList.contains("hidden")) {
          toast(`New update available on ${info.branch} (${info.behind} commit(s)) — open Settings → Updates.`);
          return;
        }
      }
      const badgeCls = info.is_alpha ? "alpha-pill" : info.is_beta ? "beta-pill" : "badge badge-green";
      const chLbl = info.is_alpha ? "ALPHA" : info.is_beta ? "BETA" : "STABLE";
      const html = `
        <div style="display:flex;flex-direction:column;gap:12px">
          <div class="vault-security-banner ${info.is_alpha ? "danger" : info.is_beta ? "warn" : "secure"}" style="margin:0">
            <span>🔄</span>
            <div>
              <strong>Newer release available on <code>${esc(info.branch)}</code> <span class="${badgeCls}">${chLbl}</span></strong><br/>
              ${esc(info.behind)} new commit(s): <code>${esc(info.current_short)}</code> → <code>${esc(info.tip_short)}</code>
            </div>
          </div>
          <div style="background:var(--surface-2);border:1px solid var(--border-subtle);border-radius:10px;padding:10px 12px;font-size:12.5px">
            <div style="font-weight:700">${esc(info.tip_subject || "Update available")}</div>
            ${info.tip_date ? `<div class="muted" style="font-size:11px;margin-top:3px">Published: ${esc(info.tip_date)}</div>` : ""}
          </div>
          <div style="display:flex;justify-content:flex-end;gap:8px;flex-wrap:wrap">
            <button type="button" class="btn btn-ghost btn-sm" id="btn-upd-later">Remind Me Later</button>
            <button type="button" class="btn btn-ghost btn-sm" id="btn-upd-skip">Skip This Version</button>
            <button type="button" class="btn btn-primary btn-sm" id="btn-upd-go">Open Updates</button>
          </div>
        </div>
      `;
      openModal("Update Available", html, false, { skipAutoMode: true });
      document.getElementById("btn-upd-later").onclick = closeModal;
      document.getElementById("btn-upd-skip").onclick = async () => {
        try {
          await api("/api/settings", { method: "PUT", body: JSON.stringify({ dismissed_update_sha: info.tip_short }) });
          state.meta.settings.dismissed_update_sha = info.tip_short;
        } catch {}
        closeModal();
      };
      document.getElementById("btn-upd-go").onclick = () => {
        closeModal();
        state.view = "settings";
        state.settingsTab = "updates";
        renderCurrentView();
      };
    } catch {}
  }

  function scheduleAutoUpdateCheck10m() {
    if (window.__llAutoUpdTimer) {
      clearInterval(window.__llAutoUpdTimer);
      window.__llAutoUpdTimer = null;
    }
    const on = ((state.meta && state.meta.settings && state.meta.settings.auto_update_check_10m) || "true") !== "false";
    if (on) {
      window.__llAutoUpdTimer = setInterval(() => {
        if (document.visibilityState === "visible") checkStartupUpdatesPopup({ periodic: true });
      }, 10 * 60 * 1000);
    }
  }
  // =========================================================
  function draw401kCharts(data) {
    const canvas = document.getElementById("chart-k401-growth");
    if (!canvas || !data || !(data.projections || []).length) return;
    const proj = data.projections;
    if (state.mode !== "analyst" && C && typeof C.drawRobinhoodLine === "function") {
      C.drawRobinhoodLine(canvas, {
        height: 260,
        points: proj.map((p) => ({ label: `Age ${p.age}`, date: String(p.year), value: Number(p.base || 0) })),
        valueKey: "value",
        seriesName: "Projected Balance",
        color: "#00c805",
        showGrid: true,
      });
      return;
    }
    // Clean 3-scenario multi-series canvas chart (Conservative / Base / Aggressive) for Analyst mode
    const dpr = window.devicePixelRatio || 1;
    const w = Math.max(300, canvas.clientWidth || 800);
    const h = 260;
    canvas.width = w * dpr;
    canvas.height = h * dpr;
    canvas.style.height = h + "px";
    const ctx = canvas.getContext("2d");
    ctx.scale(dpr, dpr);
    ctx.clearRect(0, 0, w, h);

    const pad = { l: 68, r: 20, t: 28, b: 30 };
    const pw = w - pad.l - pad.r;
    const ph = h - pad.t - pad.b;
    const maxV = Math.max(1, ...proj.map((p) => Number(p.aggressive || p.base || 0))) * 1.05;
    const xAt = (i) => pad.l + (proj.length > 1 ? (i / (proj.length - 1)) * pw : pw / 2);
    const yAt = (v) => pad.t + ph - (v / maxV) * ph;

    // Grid & Y labels
    ctx.strokeStyle = "rgba(255,255,255,0.08)";
    ctx.fillStyle = "#8fa0b2";
    ctx.font = "11px system-ui, sans-serif";
    ctx.textAlign = "right";
    ctx.textBaseline = "middle";
    for (let g = 0; g <= 4; g++) {
      const val = (maxV * g) / 4;
      const y = yAt(val);
      ctx.beginPath();
      ctx.moveTo(pad.l, y);
      ctx.lineTo(w - pad.r, y);
      ctx.stroke();
      const lbl = val >= 1e6 ? `$${(val / 1e6).toFixed(1)}M` : val >= 1e3 ? `$${Math.round(val / 1e3)}k` : `$${Math.round(val)}`;
      ctx.fillText(lbl, pad.l - 8, y);
    }

    // X labels
    ctx.textAlign = "center";
    ctx.textBaseline = "top";
    const step = Math.max(1, Math.floor(proj.length / 7));
    for (let i = 0; i < proj.length; i += step) {
      ctx.fillText(`Age ${proj[i].age}`, xAt(i), h - pad.b + 8);
    }
    if ((proj.length - 1) % step !== 0) {
      ctx.fillText(`Age ${proj[proj.length - 1].age}`, xAt(proj.length - 1), h - pad.b + 8);
    }

    const lines = [
      { key: "conservative", color: "#60a5fa", label: `Conservative (${Math.max(1, Number(data.expected_return || 7) - 2)}%)` },
      { key: "base", color: "#00c805", label: `Base (${data.expected_return || 7}%)` },
      { key: "aggressive", color: "#a78bfa", label: `Aggressive (${Number(data.expected_return || 7) + 2}%)` },
    ];
    lines.forEach((ln) => {
      ctx.strokeStyle = ln.color;
      ctx.lineWidth = ln.key === "base" ? 2.6 : 1.9;
      ctx.beginPath();
      proj.forEach((p, i) => {
        const x = xAt(i), y = yAt(Number(p[ln.key] || 0));
        if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
      });
      ctx.stroke();
    });

    // Legend
    let lx = pad.l;
    ctx.font = "11.5px system-ui, sans-serif";
    ctx.textAlign = "left";
    ctx.textBaseline = "middle";
    lines.forEach((ln) => {
      ctx.fillStyle = ln.color;
      ctx.fillRect(lx, 10, 12, 3);
      ctx.fillStyle = "#d5e0eb";
      ctx.fillText(ln.label, lx + 17, 11.5);
      lx += ctx.measureText(ln.label).width + 38;
    });
  }

  function open401kContribModal() {
    const html = `
      <form id="k401-contrib-form" class="form-grid">
        <div class="form-field"><label>Date</label><input type="date" name="date" value="${localTodayStr()}" required /></div>
        <div class="form-field"><label>Employee Pre-Tax (\$)</label><input type="number" step="0.01" name="employee_pretax" value="0" /></div>
        <div class="form-field"><label>Employee Roth 401(k) (\$)</label><input type="number" step="0.01" name="employee_roth" value="0" /></div>
        <div class="form-field"><label>Employer Match (\$)</label><input type="number" step="0.01" name="employer_match" value="0" /></div>
        <div class="form-field"><label>Profit Share (\$)</label><input type="number" step="0.01" name="employer_profit_share" value="0" /></div>
        <div class="form-field"><label>Plan Fees (\$)</label><input type="number" step="0.01" name="fees" value="0" /></div>
        <div class="form-field full"><label>Notes</label><input name="notes" placeholder="Biweekly paycheck contribution" /></div>
        <div class="form-field full" style="display:flex;flex-direction:row;justify-content:flex-end;gap:8px">
          <button type="button" class="btn btn-ghost btn-sm" onclick="document.getElementById('modal-close').click()">Cancel</button>
          <button type="submit" class="btn btn-primary btn-sm">Save Contribution</button>
        </div>
      </form>
    `;
    openModal("Log 401(k) Contribution", html, false, { skipAutoMode: true });
    document.getElementById("k401-contrib-form").onsubmit = async (e) => {
      e.preventDefault();
      try {
        await api("/api/401k/contributions", { method: "POST", body: JSON.stringify(formToObj(e.target)) });
        closeModal();
        toast("401(k) contribution logged!");
        renderCurrentView();
      } catch (err) { toast(err.message, true); }
    };
  }

  function open401kHoldingModal() {
    const html = `
      <form id="k401-holding-form" class="form-grid">
        <div class="form-field"><label>Ticker / Code</label><input name="ticker" required placeholder="FXAIX" /></div>
        <div class="form-field"><label>Fund Name</label><input name="name" placeholder="Fidelity 500 Index" /></div>
        <div class="form-field">
          <label>Asset Class</label>
          <select name="asset_class">
            ${["US Equity", "International", "Bonds", "Target Date", "Cash / Stable", "Real Estate"].map((a) => `<option value="${a}">${a}</option>`).join("")}
          </select>
        </div>
        <div class="form-field"><label>Balance (\$)</label><input type="number" step="0.01" name="balance" required /></div>
        <div class="form-field"><label>Shares</label><input type="number" step="0.0001" name="shares" value="0" /></div>
        <div class="form-field"><label>Expense Ratio (%)</label><input type="number" step="0.01" name="expense_ratio" value="0.03" /></div>
        <div class="form-field"><label>Target Allocation (%)</label><input type="number" step="0.5" name="target_pct" value="0" /></div>
        <div class="form-field full" style="display:flex;flex-direction:row;justify-content:flex-end;gap:8px">
          <button type="button" class="btn btn-ghost btn-sm" onclick="document.getElementById('modal-close').click()">Cancel</button>
          <button type="submit" class="btn btn-primary btn-sm">Add Fund</button>
        </div>
      </form>
    `;
    openModal("Add 401(k) Fund / Holding", html, false, { skipAutoMode: true });
    document.getElementById("k401-holding-form").onsubmit = async (e) => {
      e.preventDefault();
      try {
        await api("/api/401k/holdings", { method: "POST", body: JSON.stringify(formToObj(e.target)) });
        closeModal();
        toast("401(k) fund added!");
        renderCurrentView();
      } catch (err) { toast(err.message, true); }
    };
  }

  function open401kImportModal() {
    let previewed = null;
    const html = `
      <div style="display:flex;flex-direction:column;gap:12px">
        <div class="muted" style="font-size:12px;line-height:1.45">Auto-detects <strong>Fidelity, Vanguard, Schwab, Empower, Principal</strong> &amp; generic CSV/JSON exports (both holdings &amp; contributions).</div>
        <input type="file" id="k401-imp-file" accept=".csv,.json,.txt" />
        <textarea id="k401-imp-text" rows="6" placeholder="Paste CSV or JSON rows here..." style="width:100%;font-family:monospace;font-size:11.5px;padding:8px;border-radius:8px;border:1px solid var(--border);background:var(--surface-2);color:var(--text)"></textarea>
        <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap">
          <select id="k401-imp-kind">
            <option value="auto">Auto-Detect Type</option>
            <option value="holdings">Holdings / Funds</option>
            <option value="contributions">Contributions</option>
          </select>
          <label class="checkbox-row" style="font-size:12px"><input type="checkbox" id="k401-imp-replace" /> Replace existing holdings</label>
          <button type="button" class="btn btn-ghost btn-sm" id="btn-k401-imp-prev">Preview</button>
          <button type="button" class="btn btn-primary btn-sm" id="btn-k401-imp-commit" disabled>Commit Import</button>
        </div>
        <div id="k401-imp-preview" class="muted" style="font-size:12px"></div>
      </div>
    `;
    openModal("Import 401(k) CSV / JSON", html, true, { skipAutoMode: true });
    document.getElementById("k401-imp-file").onchange = async (e) => {
      const f = e.target.files && e.target.files[0];
      if (!f) return;
      document.getElementById("k401-imp-text").value = await f.text();
    };
    document.getElementById("btn-k401-imp-prev").onclick = async () => {
      try {
        const res = await api("/api/401k/import", {
          method: "POST",
          body: JSON.stringify({
            content: document.getElementById("k401-imp-text").value,
            kind: document.getElementById("k401-imp-kind").value,
            mode: "preview",
          }),
        });
        previewed = res;
        document.getElementById("k401-imp-preview").innerHTML = `Detected <strong>${esc(res.count)}</strong> ${esc(res.kind)} row(s). Click <strong>Commit Import</strong> to save.`;
        document.getElementById("btn-k401-imp-commit").disabled = !res.count;
      } catch (err) { toast(err.message, true); }
    };
    document.getElementById("btn-k401-imp-commit").onclick = async () => {
      if (!previewed) return;
      try {
        const res = await api("/api/401k/import", {
          method: "POST",
          body: JSON.stringify({
            content: document.getElementById("k401-imp-text").value,
            kind: document.getElementById("k401-imp-kind").value,
            replace_existing: document.getElementById("k401-imp-replace").checked,
            mode: "commit",
          }),
        });
        closeModal();
        toast(`Imported ${res.inserted || 0} ${res.kind} row(s)!`);
        renderCurrentView();
      } catch (err) { toast(err.message, true); }
    };
  }

  function bind401kEvents() {
    const addC = document.getElementById("btn-k401-add-contrib");
    if (addC) addC.onclick = open401kContribModal;
    const addH = document.getElementById("btn-k401-add-holding");
    if (addH) addH.onclick = open401kHoldingModal;
    const addH2 = document.getElementById("btn-k401-add-holding-2");
    if (addH2) addH2.onclick = open401kHoldingModal;
    const impBtn = document.getElementById("btn-k401-import");
    if (impBtn) impBtn.onclick = open401kImportModal;
    const setF = document.getElementById("k401-settings-form");
    if (setF) {
      setF.onsubmit = async (e) => {
        e.preventDefault();
        try {
          await api("/api/settings", { method: "PUT", body: JSON.stringify(formToObj(setF)) });
          await loadMeta();
          toast("401(k) plan parameters saved!");
          renderCurrentView();
        } catch (err) { toast(err.message, true); }
      };
    }
    document.querySelectorAll("[data-del-k401-holding]").forEach((btn) => {
      btn.onclick = async () => {
        if (!confirm("Delete this 401(k) fund?")) return;
        await api(`/api/401k/holdings/${btn.dataset.delK401Holding}`, { method: "DELETE" });
        renderCurrentView();
      };
    });
    document.querySelectorAll("[data-del-k401-contrib]").forEach((btn) => {
      btn.onclick = async () => {
        if (!confirm("Delete this 401(k) contribution entry?")) return;
        await api(`/api/401k/contributions/${btn.dataset.delK401Contrib}`, { method: "DELETE" });
        renderCurrentView();
      };
    });
  }

  /* =====================================================
   * ZERO-STORAGE LIVE MAIL CONTROLLER (ALPHA v2.6.0)
   * ===================================================== */
  let _emailPollTimer = null;

  function updateSidebarMailBadge(telOverride) {
    const badge = document.getElementById("sidebar-mail-badge");
    if (!badge) return;
    const tel = telOverride || (state.email && state.email.telemetry) || (state.meta && state.meta.email_telemetry) || {};
    const unread = Number(tel.total_unread || 0);
    badge.textContent = unread > 99 ? "99+" : String(unread);
    badge.classList.toggle("hidden", unread <= 0);
  }

  function scheduleEmailPoll() {
    if (_emailPollTimer) { clearInterval(_emailPollTimer); _emailPollTimer = null; }
    const mins = Number((state.meta && state.meta.settings && state.meta.settings.email_poll_mins) || 0);
    if (!mins || mins < 1) return;
    _emailPollTimer = setInterval(async () => {
      try {
        const tel = (state.email && state.email.telemetry) || {};
        const unIds = tel.unlocked_account_ids || [];
        if (!unIds.length) return;
        const prevUnread = Number(state.email.lastUnreadTotal || 0);
        for (const aid of unIds) {
          await api(`/api/email/folders?account_id=${encodeURIComponent(aid)}&force=1`).catch(() => {});
        }
        await refreshEmailStatus();
        const nextUnread = Number((state.email.telemetry && state.email.telemetry.total_unread) || 0);
        state.email.lastUnreadTotal = nextUnread;
        if (nextUnread > prevUnread && state.meta.settings && state.meta.settings.email_notif_enabled === "true") {
          const diff = nextUnread - prevUnread;
          if ("Notification" in window && Notification.permission === "granted") {
            new Notification("LifeLedger Mail", { body: `${diff} new unread email(s) arrived (check Mail tab).` });
          } else {
            toast(`✉ ${diff} new unread email(s)`);
          }
        }
        if (state.view === "email" && !state.email.selectedMessage) {
          await loadEmailMessages(true);
          repaintEmail();
        }
      } catch {}
    }, mins * 60 * 1000);
  }

  async function refreshEmailStatus() {
    const res = await api("/api/email/status");
    state.email.accounts = res.accounts || [];
    state.email.providerPresets = res.provider_presets || {};
    state.email.telemetry = res.telemetry || {};
    state.email.lastUnreadTotal = Number(state.email.telemetry.total_unread || 0);
    updateSidebarMailBadge(state.email.telemetry);
    return res;
  }

  async function loadEmailFolders(accountId, force = false) {
    if (!accountId || accountId === "all") return;
    const res = await api(`/api/email/folders?account_id=${encodeURIComponent(accountId)}&force=${force ? "1" : "0"}`);
    state.email.foldersByAccount[accountId] = res.folders || [];
    if (res.folders && !res.folders.some((f) => f.name === state.email.folder)) {
      const inbox = res.folders.find((f) => f.role === "inbox") || res.folders[0];
      if (inbox) state.email.folder = inbox.name;
    }
  }

  async function loadEmailMessages(force = false) {
    const em = state.email;
    const unIds = (em.telemetry && em.telemetry.unlocked_account_ids) || [];
    if (!unIds.length) {
      em.messages = [];
      em.total = 0;
      em.errors = [];
      return;
    }
    em.loadingList = true;
    em.errors = [];
    repaintEmail();
    try {
      const qs = new URLSearchParams({
        account_id: String(em.accountId || "all"),
        folder: em.accountId === "all" ? "INBOX" : (em.folder || "INBOX"),
        search: em.search || "",
        filter: em.filter === "attachments" ? "all" : (em.filter || "all"),
        limit: String(em.limit || 40),
        offset: String(em.offset || 0),
        force: force ? "1" : "0",
      });
      const res = await api(`/api/email/messages?${qs.toString()}`);
      em.messages = res.messages || [];
      em.total = Number(res.total || 0);
      em.errors = res.errors || [];
      em.lastLatencyMs = Number(res.latency_ms || 0);
      if (res.telemetry) {
        em.telemetry = res.telemetry;
        updateSidebarMailBadge(res.telemetry);
      }
      em.selectedKeys = new Set();
    } catch (err) {
      em.errors = [{ label: "Mail", error: err.message }];
      em.messages = [];
      em.total = 0;
    } finally {
      em.loadingList = false;
    }
  }

  async function loadAndRenderEmail({ force = false, skipStatus = false } = {}) {
    const content = document.getElementById("content");
    if (!content) return;
    if (!skipStatus) {
      await refreshEmailStatus();
    }
    const em = state.email;
    const unIds = (em.telemetry && em.telemetry.unlocked_account_ids) || [];
    if (em.accountId !== "all" && !em.accounts.some((a) => String(a.id) === String(em.accountId))) {
      em.accountId = "all";
      em.folder = "INBOX";
    }
    const s = (state.meta && state.meta.settings) || {};
    em.allowRemoteImages = s.email_default_block_images === "false";
    if (!em.layout) em.layout = s.email_layout || "3-pane";
    if (!em.sort) em.sort = s.email_sort || "date_desc";
    if (!em.groupBy) em.groupBy = s.email_group_by || "none";
    if (!em.readerTheme) em.readerTheme = s.email_reader_theme || "light";
    if (!em.readerZoom) em.readerZoom = Number(s.email_reader_zoom || 100);
    if (em.threadGrouping == null) em.threadGrouping = s.email_thread_grouping === "true";
    em.markReadOnOpen = s.email_mark_read_open !== "false";
    em.limit = Number(s.email_per_page || 40) || 40;
    repaintEmail();
    if (unIds.length) {
      // Cache-first instant render when local mail storage is enabled
      if (s.mail_local_store === "true" && !force) {
        try {
          const cQs = new URLSearchParams();
          if (em.accountId !== "all") cQs.set("account_id", String(em.accountId));
          if (em.accountId !== "all" && em.folder) cQs.set("folder", String(em.folder));
          const cRes = await api(`/api/email/cache/messages${cQs.toString() ? "?" + cQs.toString() : ""}`);
          if (cRes && Array.isArray(cRes.messages) && cRes.messages.length) {
            em.messages = cRes.messages.map((m) => ({
              ...m,
              from: m.from_addr || m.from || "",
              to: m.to_addr || m.to || "",
              date: m.date_iso || m.date || "",
              seen: Boolean(m.is_seen),
              flagged: Boolean(m.is_flagged),
              _cached: true,
            }));
            repaintEmail();
          }
        } catch {}
      }
      if (em.accountId !== "all" && unIds.includes(Number(em.accountId))) {
        await loadEmailFolders(em.accountId, force).catch(() => {});
      }
      await loadEmailMessages(force);
      if (s.mail_local_store === "true" && Array.isArray(em.messages) && em.messages.length && em.accountId !== "all") {
        api("/api/email/cache/store", { method: "POST", body: JSON.stringify({ account_id: Number(em.accountId), folder: em.folder || "INBOX", messages: em.messages.slice(0, 120) }) }).catch(() => {});
      }
      repaintEmail();
    } else if (s.mail_local_store === "true") {
      try {
        const aidParam = em.accountId !== "all" ? `?account_id=${encodeURIComponent(em.accountId)}` : "";
        const cRes = await api(`/api/email/cache/messages${aidParam}`);
        if (cRes && Array.isArray(cRes.messages) && cRes.messages.length) {
          em.messages = cRes.messages.map((m) => ({ ...m, from: m.from_addr || "", to: m.to_addr || "", date: m.date_iso || "", seen: Boolean(m.is_seen), flagged: Boolean(m.is_flagged), _cached: true }));
          repaintEmail();
        }
      } catch {}
    }
  }

  function repaintEmail() {
    if (state.view !== "email") return;
    const content = document.getElementById("content");
    if (!content) return;
    content.innerHTML = V.renderEmail(state.email, state.mode, state.meta.settings);
    bindEmailEvents();
  }

  async function openEmailMessage(accountId, folder, uid) {
    const em = state.email;
    em.loadingMsg = true;
    em.renderMode = "html";
    const s = (state.meta && state.meta.settings) || {};
    em.allowRemoteImages = s.email_default_block_images === "false";
    if (!em.layout) em.layout = s.email_layout || "3-pane";
    if (!em.sort) em.sort = s.email_sort || "date_desc";
    if (!em.groupBy) em.groupBy = s.email_group_by || "none";
    if (!em.readerTheme) em.readerTheme = s.email_reader_theme || "light";
    if (!em.readerZoom) em.readerZoom = Number(s.email_reader_zoom || 100);
    if (em.threadGrouping == null) em.threadGrouping = s.email_thread_grouping === "true";
    em.markReadOnOpen = s.email_mark_read_open !== "false";
    em.limit = Number(s.email_per_page || 40) || 40;
    repaintEmail();
    let _servedFromCache = false;
    if (s.mail_local_store === "true") {
      try {
        const cQs = new URLSearchParams({ account_id: String(accountId), folder: String(folder || "INBOX"), uid: String(uid) });
        const cMsg = await api(`/api/email/cache/message?${cQs.toString()}`);
        if (cMsg && cMsg.found && cMsg.message && (cMsg.message.body_text || cMsg.message.body_html)) {
          em.selectedMessage = {
            ...cMsg.message,
            from: cMsg.message.from_addr || "",
            to: cMsg.message.to_addr || "",
            date: cMsg.message.date_iso || "",
            text: cMsg.message.body_text || "",
            html: cMsg.message.body_html || "",
            _cached: true,
          };
          em.loadingMsg = false;
          _servedFromCache = true;
          repaintEmail();
        }
      } catch {}
    }
    if (_servedFromCache) return;
    try {
      const qs = new URLSearchParams({
        account_id: String(accountId),
        folder: String(folder || "INBOX"),
        uid: String(uid),
        mark_read: em.markReadOnOpen === false ? "0" : "1",
      });
      const detail = await api(`/api/email/message?${qs.toString()}`);
      em.selectedMessage = detail;
      if (s.mail_local_store === "true" && detail) {
        api("/api/email/cache/store", {
          method: "POST",
          body: JSON.stringify({
            account_id: Number(accountId),
            folder: String(folder || "INBOX"),
            messages: [{
              uid: String(uid),
              message_id: detail.message_id || "",
              subject: detail.subject || "",
              from_addr: detail.from || "",
              to_addr: detail.to || "",
              date_iso: detail.date || "",
              snippet: detail.snippet || (detail.text || "").slice(0, 200),
              body_text: detail.text || "",
              body_html: detail.html || "",
              is_seen: true,
              is_flagged: Boolean(detail.flagged),
              has_attachments: Boolean(detail.attachments && detail.attachments.length),
            }],
          }),
        }).catch(() => {});
      }
      if (em.markReadOnOpen !== false) {
        const hit = em.messages.find((m) => String(m.account_id) === String(accountId) && m.folder === folder && String(m.uid) === String(uid));
        if (hit) hit.seen = true;
      }
    } catch (err) {
      toast(err.message, true);
    } finally {
      em.loadingMsg = false;
      repaintEmail();
    }
  }

  function _emailMsgKeySplit(mk) {
    const i1 = mk.indexOf(":");
    const i2 = mk.indexOf(":", i1 + 1);
    return {
      account_id: Number(mk.slice(0, i1)),
      folder: mk.slice(i1 + 1, i2),
      uid: mk.slice(i2 + 1),
    };
  }

  async function openEmailUnlockModal(targetAccountId = null) {
    const data = await api("/api/email/accounts");
    const accs = data.accounts || [];
    const target = targetAccountId ? accs.find((a) => Number(a.id) === Number(targetAccountId)) : null;

    if (target && !target.has_saved_creds) {
      const html = `<form id="mail-unlock-one-form" class="form-grid">
        <div class="form-field full muted" style="font-size:12.5px">
          <strong>${V.esc(target.label)}</strong> (${V.esc(target.email_address)}) is session-only — password is held strictly in RAM until Lock or exit.
        </div>
        <div class="form-field full">
          <label>App Password / IMAP Password</label>
          <input type="password" name="password" placeholder="Enter password (RAM only)" required autocomplete="off" />
        </div>
        <div class="modal-actions full">
          <button type="button" class="btn btn-ghost" id="btn-mu1-cancel">Cancel</button>
          <button type="submit" class="btn btn-primary">🔓 Unlock Account</button>
        </div>
      </form>`;
      openModal(`Unlock ${target.label}`, html, false, { skipAutoMode: true });
      document.getElementById("btn-mu1-cancel").onclick = closeModal;
      document.getElementById("mail-unlock-one-form").onsubmit = async (e) => {
        e.preventDefault();
        const pw = e.target.password.value;
        try {
          await api("/api/email/session/unlock", { method: "POST", body: JSON.stringify({ account_id: target.id, password: pw }) });
          closeModal();
          toast(`${target.label} unlocked (RAM only)!`);
          await loadAndRenderEmail({ force: true });
        } catch (err) { toast(err.message, true); }
      };
      return;
    }

    const savedAccs = target ? [target] : accs.filter((a) => a.has_saved_creds);
    if (!savedAccs.length) {
      toast("No encrypted credentials saved. Click Accounts → Unlock for session-only accounts.", true);
      return;
    }
    // Auto-decrypt any Online-Account-linked or locally remembered mail accounts first!
    const acctHandle = window.PulseSyncCrypto && window.PulseSyncCrypto.getRuntimeKey ? window.PulseSyncCrypto.getRuntimeKey() : null;
    const savedKeys = window.LifeLedgerDeviceKeys && window.LifeLedgerDeviceKeys.getMailKeys ? await window.LifeLedgerDeviceKeys.getMailKeys() : {};
    const autoCreds = [];
    const remainingAccs = [];
    for (const a of savedAccs) {
      let ok = false;
      try {
        const isLinked = window.PulseMailCrypto.isAccountLinked ? window.PulseMailCrypto.isAccountLinked(a) : (a.cred_enc_mode === "account_dek" || String(a.cred_salt || "").startsWith("account_dek:"));
        if (isLinked && acctHandle && acctHandle.dek && window.PulseMailCrypto.decryptSecretWithAccountKey) {
          const plain = await window.PulseMailCrypto.decryptSecretWithAccountKey(a, acctHandle.dek);
          autoCreds.push({ account_id: a.id, password: plain });
          ok = true;
        } else if (!isLinked && a.cred_salt && savedKeys[a.cred_salt] && savedKeys[a.cred_salt].key && window.PulseMailCrypto.decryptSecretWithKey) {
          const plain = await window.PulseMailCrypto.decryptSecretWithKey(a, savedKeys[a.cred_salt].key);
          window.PulseMailCrypto.setSessionSaltKey(a.cred_salt, savedKeys[a.cred_salt].key);
          autoCreds.push({ account_id: a.id, password: plain });
          ok = true;
        }
      } catch {}
      if (!ok) remainingAccs.push(a);
    }
    if (autoCreds.length) {
      await api("/api/email/session/unlock", { method: "POST", body: JSON.stringify({ credentials: autoCreds }) });
      if (!remainingAccs.length) {
        toast(`Unlocked ${autoCreds.length} mail account(s) automatically! ✓`);
        await loadAndRenderEmail({ force: true });
        return;
      }
    }
    const needAcct = remainingAccs.filter((a) => (window.PulseMailCrypto.isAccountLinked ? window.PulseMailCrypto.isAccountLinked(a) : (a.cred_enc_mode === "account_dek" || String(a.cred_salt || "").startsWith("account_dek:"))));
    const needPass = remainingAccs.filter((a) => !(window.PulseMailCrypto.isAccountLinked ? window.PulseMailCrypto.isAccountLinked(a) : (a.cred_enc_mode === "account_dek" || String(a.cred_salt || "").startsWith("account_dek:"))));
    if (!needPass.length && needAcct.length) {
      const html = `<div style="display:flex;flex-direction:column;gap:12px">
        <div class="vault-security-banner secure" style="margin:0"><span>🔗</span><div><strong>${needAcct.length} Mail Account(s) Linked to Your Online Account.</strong> Unlock your Online Account to decrypt &amp; open Mail with zero extra password.</div></div>
        <div class="modal-actions"><button type="button" class="btn btn-ghost" id="btn-mu-acct-cancel">Cancel</button><button type="button" class="btn btn-primary" id="btn-mu-acct-go">Unlock Online Account →</button></div>
      </div>`;
      openModal("Unlock Linked Mail", html, false, { skipAutoMode: true });
      document.getElementById("btn-mu-acct-cancel").onclick = closeModal;
      document.getElementById("btn-mu-acct-go").onclick = () => {
        closeModal();
        if (state.sync && state.sync.config && state.sync.config.has_token) {
          openQuickUnlockSyncModal(async () => { await tryAutoUnlockMail(); await loadAndRenderEmail({ force: true }); });
        } else {
          state.view = "settings"; state.settingsTab = "online_account"; renderCurrentView();
        }
      };
      return;
    }
    const html = `<form id="mail-unlock-all-form" class="form-grid">
      <div class="form-field full muted" style="font-size:12.5px">
        Enter your <strong>Mail Master Passphrase</strong> to decrypt ${needPass.length} saved account password(s) right inside your browser (<code>AES-256-GCM</code>). Decrypted secrets live strictly in volatile RAM until Lock or exit.
      </div>
      <div class="form-field full">
        <label>Mail Master Passphrase</label>
        <input type="password" name="passphrase" placeholder="Master passphrase" required autocomplete="off" />
      </div>
      <label class="checkbox-row full" style="font-size:12px">
        <input type="checkbox" name="remember_mail_key" id="mail-unlock-remember" />
        <span>Remember key on this computer (non-extractable local key — works even without a sync account)</span>
      </label>
      <div id="mail-unlock-err" class="neg full" style="font-size:12px"></div>
      <div class="modal-actions full">
        <button type="button" class="btn btn-ghost" id="btn-mua-cancel">Cancel</button>
        <button type="submit" class="btn btn-primary" id="btn-mua-go">🔓 Decrypt &amp; Unlock</button>
      </div>
    </form>`;
    openModal("Unlock Mail", html, false, { skipAutoMode: true });
    document.getElementById("btn-mua-cancel").onclick = closeModal;
    document.getElementById("mail-unlock-all-form").onsubmit = async (e) => {
      e.preventDefault();
      const errEl = document.getElementById("mail-unlock-err");
      const goBtn = document.getElementById("btn-mua-go");
      errEl.textContent = "";
      goBtn.disabled = true;
      goBtn.textContent = "Decrypting…";
      const pass = e.target.passphrase.value;
      const remember = Boolean(e.target.remember_mail_key && e.target.remember_mail_key.checked);
      try {
        const creds = [];
        let failCount = 0;
        for (const a of needPass) {
          try {
            const plain = await window.PulseMailCrypto.decryptSecret(a, pass);
            creds.push({ account_id: a.id, password: plain });
            if (remember && window.LifeLedgerDeviceKeys && window.PulseMailCrypto.deriveMailKey && a.cred_salt) {
              const mk = await window.PulseMailCrypto.deriveMailKey(pass, a.cred_salt, a.cred_iters);
              await window.LifeLedgerDeviceKeys.setMailKey(a.cred_salt, mk, a.cred_iters);
              window.PulseMailCrypto.setSessionSaltKey(a.cred_salt, mk);
            }
          } catch { failCount++; }
        }
        if (!creds.length) {
          window.PulseMailCrypto.lock();
          throw new Error("Incorrect Mail Master Passphrase — could not decrypt saved account(s).");
        }
        window.PulseMailCrypto.setSessionPassphrase(pass);
        await api("/api/email/session/unlock", { method: "POST", body: JSON.stringify({ credentials: creds }) });
        closeModal();
        toast(`Unlocked ${creds.length} mail account(s)${failCount ? ` (${failCount} used a different passphrase)` : ""}!`);
        await loadAndRenderEmail({ force: true });
      } catch (err) {
        errEl.textContent = err.message;
        goBtn.disabled = false;
        goBtn.textContent = "🔓 Decrypt & Unlock";
      }
    };
  }

  async function openEmailAccountsModal() {
    const res = await refreshEmailStatus();
    const accs = res.accounts || [];
    const s = state.meta.settings || {};
    const html = `
      <div style="display:flex;flex-direction:column;gap:14px">
        <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px">
          <div class="muted" style="font-size:12px">Zero-storage IMAP/SMTP accounts • encrypted passwords only</div>
          <button type="button" class="btn btn-primary btn-sm" id="btn-ma-add">+ Add Account</button>
        </div>

        <div style="display:flex;flex-direction:column;gap:8px">
          ${accs.length ? accs.map((a) => `
            <div class="list-row" style="padding:10px 12px;border:1px solid var(--border-subtle);border-radius:10px;gap:10px;flex-wrap:wrap">
              <div style="display:flex;align-items:center;gap:9px;min-width:180px;flex:1">
                <span class="mail-acc-dot" style="background:${V.esc(a.color_hex || "#3b82f6")}"></span>
                <div style="min-width:0">
                  <div class="list-title">${V.esc(a.label)} ${a.is_default ? `<span class="badge badge-green" style="font-size:9px">Default</span>` : ""} ${a.unlocked ? `<span class="badge badge-blue" style="font-size:9px">Unlocked</span>` : `<span class="badge badge-neutral" style="font-size:9px">Locked</span>`}</div>
                  <div class="list-sub">${V.esc(a.email_address)} • ${V.esc(a.imap_host)}:${a.imap_port} • ${a.cred_enc_mode === "account_dek" ? "🔗 Linked to Online Account" : a.has_saved_creds ? "Encrypted cred" : "Session-only"}</div>
                </div>
              </div>
              <div style="display:flex;gap:5px;flex-wrap:wrap">
                ${!a.unlocked ? `<button type="button" class="btn btn-ghost btn-sm" data-ma-unlock="${a.id}">Unlock</button>` : `<button type="button" class="btn btn-ghost btn-sm" data-ma-lock="${a.id}">Lock</button>`}
                <button type="button" class="btn btn-ghost btn-sm" data-ma-edit="${a.id}">Edit</button>
                <button type="button" class="btn btn-danger btn-sm" data-ma-del="${a.id}">Delete</button>
              </div>
            </div>
          `).join("") : `<div class="muted" style="font-size:12.5px;padding:10px">No mail accounts added yet.</div>`}
        </div>

        <form id="mail-prefs-form" class="form-grid" style="padding-top:12px;border-top:1px solid var(--border-subtle)">
          <div class="form-field full" style="font-weight:700;font-size:13px">Mail Preferences &amp; Privacy</div>
          <div class="form-field">
            <label>Auto-Poll Interval (minutes)</label>
            <select name="email_poll_mins">
              ${[["0", "Off (manual refresh only)"], ["2", "Every 2 min"], ["5", "Every 5 min"], ["10", "Every 10 min"], ["15", "Every 15 min"], ["30", "Every 30 min"]].map(([v, l]) => `<option value="${v}" ${String(s.email_poll_mins || "0") === v ? "selected" : ""}>${l}</option>`).join("")}
            </select>
          </div>
          <div class="form-field" style="justify-content:center;gap:6px">
            <label class="checkbox-row" style="font-size:12px"><input type="checkbox" name="email_notif_enabled" ${s.email_notif_enabled === "true" ? "checked" : ""} /> Desktop alert on new unread</label>
            <label class="checkbox-row" style="font-size:12px"><input type="checkbox" name="email_auto_load_images" ${s.email_default_block_images === "false" ? "checked" : ""} /> Auto-load remote images</label>
          </div>
          <div class="form-field full" style="flex-direction:row;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px">
            <div style="display:flex;gap:6px;flex-wrap:wrap">
              <button type="button" class="btn btn-ghost btn-sm" id="btn-ma-clear-ram">🧹 Clear RAM Cache</button>
              <button type="button" class="btn btn-ghost btn-sm" id="btn-ma-forget-keys">Forget Saved Keys</button>
              <button type="button" class="btn btn-ghost btn-sm" id="btn-ma-lock-all">🔒 Lock All</button>
            </div>
            <button type="submit" class="btn btn-primary btn-sm">Save Preferences</button>
          </div>
        </form>
      </div>
    `;
    openModal("Mail Accounts & Preferences", html, true, { skipAutoMode: true });
    document.getElementById("btn-ma-add").onclick = () => openEmailAccountFormModal(null);
    document.querySelectorAll("[data-ma-edit]").forEach((b) => {
      b.onclick = () => {
        const hit = accs.find((x) => String(x.id) === b.dataset.maEdit);
        if (hit) openEmailAccountFormModal(hit);
      };
    });
    document.querySelectorAll("[data-ma-unlock]").forEach((b) => {
      b.onclick = () => openEmailUnlockModal(Number(b.dataset.maUnlock));
    });
    document.querySelectorAll("[data-ma-lock]").forEach((b) => {
      b.onclick = async () => {
        await api("/api/email/session/lock", { method: "POST", body: JSON.stringify({ account_id: Number(b.dataset.maLock) }) });
        toast("Account locked & wiped from RAM.");
        await refreshEmailStatus();
        repaintEmail();
        openEmailAccountsModal();
      };
    });
    document.querySelectorAll("[data-ma-del]").forEach((b) => {
      b.onclick = async () => {
        if (!confirm("Remove this mail account and its saved encrypted credential? (Your actual emails on the provider are untouched.)")) return;
        await api(`/api/email/accounts/${b.dataset.maDel}`, { method: "DELETE" });
        toast("Mail account removed.");
        await loadAndRenderEmail();
        openEmailAccountsModal();
      };
    });
    document.getElementById("btn-ma-clear-ram").onclick = async () => {
      const r = await api("/api/email/cache/clear", { method: "POST", body: "{}" });
      toast(`Cleared ${r.cleared_entries || 0} cached entries from RAM.`);
      await refreshEmailStatus();
      repaintEmail();
    };
    const forgetMailBtn = document.getElementById("btn-ma-forget-keys");
    if (forgetMailBtn) {
      forgetMailBtn.onclick = async () => {
        if (window.LifeLedgerDeviceKeys && window.LifeLedgerDeviceKeys.clearMailKeys) await window.LifeLedgerDeviceKeys.clearMailKeys();
        toast("Cleared saved local Mail keys from this computer.");
      };
    }
    document.getElementById("btn-ma-lock-all").onclick = async () => {
      await api("/api/email/session/lock", { method: "POST", body: "{}" });
      window.PulseMailCrypto.lock();
      state.email.messages = [];
      state.email.selectedMessage = null;
      closeModal();
      toast("Mail locked & RAM wiped.");
      await loadAndRenderEmail();
    };
    document.getElementById("mail-prefs-form").onsubmit = async (e) => {
      e.preventDefault();
      const fd = new FormData(e.target);
      const payload = {
        email_poll_mins: String(fd.get("email_poll_mins") || "0"),
        email_notif_enabled: fd.get("email_notif_enabled") ? "true" : "false",
        email_default_block_images: fd.get("email_auto_load_images") ? "false" : "true",
      };
      if (payload.email_notif_enabled === "true" && "Notification" in window && Notification.permission === "default") {
        try { await Notification.requestPermission(); } catch {}
      }
      await api("/api/settings", { method: "PUT", body: JSON.stringify(payload) });
      await loadMeta();
      state.email.allowRemoteImages = payload.email_default_block_images === "false";
      scheduleEmailPoll();
      toast("Mail preferences saved!");
      repaintEmail();
    };
  }

  function openEmailAppPasswordGuideModal() {
    const providers = [
      ["Gmail / Google Workspace", "https://myaccount.google.com/apppasswords", "imap.gmail.com:993 • smtp.gmail.com:465 (SSL)", [
        "Turn on <strong>2-Step Verification</strong> in your Google Account.",
        "Open Google App Passwords below, enter a name like <em>LifeLedger</em>, and click <strong>Create</strong>.",
        "Paste the generated 16-character password (spaces optional) into LifeLedger.",
      ]],
      ["iCloud Mail (Apple)", "https://account.apple.com", "imap.mail.me.com:993 • smtp.mail.me.com:587 (STARTTLS)", [
        "Sign in at <strong>account.apple.com</strong> with Two-Factor Authentication enabled.",
        "Go to <strong>Sign-In and Security → App-Specific Passwords</strong> → click <strong>Generate</strong>.",
        "Name it <em>LifeLedger</em> and paste the generated password.",
      ]],
      ["Yahoo Mail", "https://login.yahoo.com/account/security", "imap.mail.yahoo.com:993 • smtp.mail.yahoo.com:465 (SSL)", [
        "Open Yahoo Account Security below (enable 2-step verification if prompted).",
        "Click <strong>Generate and manage app passwords</strong> → name it <em>LifeLedger</em> → <strong>Generate</strong>.",
        "Copy the code into the App Password field.",
      ]],
      ["Outlook / Hotmail / Live", "https://account.live.com/proofs/AppPassword", "outlook.office365.com:993 • smtp.office365.com:587 (STARTTLS)", [
        "<strong>Note:</strong> Microsoft has deprecated basic password IMAP for many personal Outlook.com accounts in favor of OAuth2.",
        "If App Passwords are available for your account, open the link below → <strong>Create a new app password</strong>.",
        "For Microsoft 365 work/school accounts, your IT admin must enable Authenticated SMTP / IMAP.",
      ]],
      ["Proton Mail", "https://proton.me/mail/bridge", "127.0.0.1:1143 • 127.0.0.1:1025 (STARTTLS)", [
        "Proton Mail is end-to-end encrypted, so you need the official <strong>Proton Mail Bridge</strong> app running locally (paid Proton plan).",
        "Copy the IMAP/SMTP host, port, and Bridge-generated password shown inside Proton Bridge.",
      ]],
      ["Fastmail", "https://app.fastmail.com/settings/security/tokens", "imap.fastmail.com:993 • smtp.fastmail.com:465 (SSL)", [
        "Go to <strong>Settings → Privacy &amp; Security → Integrations → App Passwords</strong>.",
        "Create a new password with <strong>IMAP</strong> and <strong>SMTP</strong> access enabled.",
      ]],
      ["Zoho Mail", "https://accounts.zoho.com/home#security/security_pwd", "imap.zoho.com:993 • smtp.zoho.com:465 (SSL)", [
        "First enable <strong>IMAP Access</strong> inside Zoho Mail Settings.",
        "Open <strong>Security → App Passwords</strong> below → <strong>Generate New Password</strong>.",
      ]],
    ];
    openModal(
      "🔑 How to Create an Email App Password",
      `<div class="muted mb-12" style="font-size:12.5px;line-height:1.5">
        An <strong>App Password</strong> is a separate password generated specifically for LifeLedger so you never have to give your main email password. You can revoke it anytime from your provider's security page.
      </div>
      <div style="display:flex;flex-direction:column;gap:10px;max-height:60vh;overflow-y:auto;padding-right:4px">
        ${providers.map(([name, url, servers, steps]) => `
          <div style="border:1px solid var(--border);border-radius:10px;padding:11px 13px;background:var(--bg-elevated)">
            <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;margin-bottom:5px">
              <strong style="font-size:13.5px">${V.esc(name)}</strong>
              <a href="${V.esc(url)}" target="_blank" rel="noopener noreferrer" class="btn btn-ghost btn-sm" style="padding:2px 9px;font-size:11px">Open Security Page ↗</a>
            </div>
            <div class="muted" style="font-size:11px;font-family:var(--font-mono);margin-bottom:5px">${V.esc(servers)}</div>
            <ol style="margin:0;padding-left:18px;font-size:12px;line-height:1.5">
              ${steps.map((s) => `<li>${s}</li>`).join("")}
            </ol>
          </div>
        `).join("")}
      </div>
      <div style="display:flex;justify-content:flex-end;margin-top:12px">
        <button type="button" class="btn btn-primary btn-sm" id="btn-app-pw-close">Done</button>
      </div>`,
      true,
      { skipAutoMode: true }
    );
    const cb = document.getElementById("btn-app-pw-close");
    if (cb) cb.onclick = closeModal;
  }

  function openEmailAccountFormModal(existing = null) {
    const presets = state.email.providerPresets || {};
    const a = existing || {
      provider: "gmail",
      imap_host: "imap.gmail.com", imap_port: 993, imap_tls: "ssl",
      smtp_host: "smtp.gmail.com", smtp_port: 465, smtp_tls: "ssl",
      color_hex: "#0ea5e9", is_default: state.email.accounts.length === 0 ? 1 : 0, is_enabled: 1,
      cred_enc_mode: "passphrase",
    };
    const acctHandle = window.PulseSyncCrypto && window.PulseSyncCrypto.getRuntimeKey ? window.PulseSyncCrypto.getRuntimeKey() : null;
    const hasAcctKey = Boolean(acctHandle && acctHandle.dek);
    const defaultEncMode = a.cred_enc_mode === "none" ? "none" : (a.cred_enc_mode === "account_dek" || (hasAcctKey && !existing)) ? "account_dek" : "passphrase";
    const isCryptoUnlocked = window.PulseMailCrypto && window.PulseMailCrypto.isUnlocked();
    const curPresetNote = (presets[a.provider] && presets[a.provider].note) || "";
    const html = `<form id="mail-acc-form" class="form-grid">
      <div class="form-field">
        <label>Provider Preset</label>
        <select name="provider" id="ma-provider">
          ${Object.entries(presets).map(([k, p]) => `<option value="${V.esc(k)}" ${a.provider === k ? "selected" : ""}>${V.esc(p.label)}</option>`).join("")}
        </select>
      </div>
      <div class="form-field">
        <label>Account Label</label>
        <input name="label" value="${V.esc(a.label || "")}" placeholder="e.g. Personal Gmail, School" required />
      </div>
      <div class="form-field full muted" id="ma-provider-note" style="font-size:11.5px;background:var(--surface-2);padding:8px 10px;border-radius:8px;border:1px solid var(--border-subtle)">${V.esc(curPresetNote)}</div>
      <div class="form-field">
        <label>Email Address</label>
        <input type="email" name="email_address" value="${V.esc(a.email_address || "")}" placeholder="you@example.com" required />
      </div>
      <div class="form-field">
        <label>Display Name (From)</label>
        <input name="display_name" value="${V.esc(a.display_name || "")}" placeholder="Your Name" />
      </div>
      <div class="form-field">
        <label>Login Username (optional)</label>
        <input name="username" value="${V.esc(a.username || "")}" placeholder="Defaults to email address" />
      </div>
      <div class="form-field">
        <label>Badge Color</label>
        <input type="color" name="color_hex" value="${V.esc(a.color_hex || "#0ea5e9")}" style="height:38px;padding:2px" />
      </div>
      <div class="form-field">
        <label>IMAP Host</label>
        <input name="imap_host" id="ma-imap-host" value="${V.esc(a.imap_host || "")}" required />
      </div>
      <div class="form-field" style="display:grid;grid-template-columns:1fr 1fr;gap:8px">
        <div style="display:flex;flex-direction:column;gap:5px"><label>IMAP Port</label><input type="number" name="imap_port" id="ma-imap-port" value="${V.esc(a.imap_port || 993)}" required /></div>
        <div style="display:flex;flex-direction:column;gap:5px"><label>IMAP TLS</label><select name="imap_tls" id="ma-imap-tls">${["ssl", "starttls", "none"].map((t) => `<option value="${t}" ${a.imap_tls === t ? "selected" : ""}>${t.toUpperCase()}</option>`).join("")}</select></div>
      </div>
      <div class="form-field">
        <label>SMTP Host</label>
        <input name="smtp_host" id="ma-smtp-host" value="${V.esc(a.smtp_host || "")}" required />
      </div>
      <div class="form-field" style="display:grid;grid-template-columns:1fr 1fr;gap:8px">
        <div style="display:flex;flex-direction:column;gap:5px"><label>SMTP Port</label><input type="number" name="smtp_port" id="ma-smtp-port" value="${V.esc(a.smtp_port || 465)}" required /></div>
        <div style="display:flex;flex-direction:column;gap:5px"><label>SMTP TLS</label><select name="smtp_tls" id="ma-smtp-tls">${["ssl", "starttls", "none"].map((t) => `<option value="${t}" ${a.smtp_tls === t ? "selected" : ""}>${t.toUpperCase()}</option>`).join("")}</select></div>
      </div>
      <div class="form-field full">
        <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap">
          <label for="ma-password" style="margin:0">${existing ? "New App Password / Password (leave blank to keep current)" : "App Password / IMAP-SMTP Password"}</label>
          <button type="button" class="btn btn-ghost btn-sm" id="ma-app-pw-help" style="padding:2px 8px;font-size:11px">🔑 How to get an App Password →</button>
        </div>
        <input type="password" name="password" id="ma-password" placeholder="${existing ? "Unchanged" : "Paste App Password"}" autocomplete="off" ${existing ? "" : "required"} />
      </div>
      <div class="form-field full" style="gap:8px;background:var(--surface-2);border:1px solid var(--border-subtle);border-radius:10px;padding:10px 12px">
        <div style="font-size:12px;font-weight:700">How should this mail App Password be protected?</div>
        ${hasAcctKey ? `<label class="checkbox-row" style="font-size:12px"><input type="radio" name="cred_mode_choice" value="account_dek" ${defaultEncMode === "account_dek" ? "checked" : ""} /> <span><strong>🔗 Link to Online Account Key</strong> — unlocks automatically when signed in (no extra password)</span></label>` : ""}
        <label class="checkbox-row" style="font-size:12px"><input type="radio" name="cred_mode_choice" value="passphrase" ${defaultEncMode === "passphrase" ? "checked" : ""} /> <span><strong>🔑 Separate Mail Master Passphrase</strong> — encrypted in <code>email_accounts</code> (AES-256-GCM)</span></label>
        <label class="checkbox-row" style="font-size:12px"><input type="radio" name="cred_mode_choice" value="none" ${defaultEncMode === "none" ? "checked" : ""} /> <span>Session-only (RAM only — do not save password)</span></label>
        <div id="ma-master-wrap" class="${defaultEncMode !== "passphrase" ? "hidden" : ""}" style="display:flex;flex-direction:column;gap:6px;margin-top:4px">
          ${!isCryptoUnlocked ? `<label style="font-size:11.5px">Mail Master Passphrase (min 4 chars — encrypts saved mail passwords client-side)</label>
          <input type="password" name="master_passphrase" id="ma-master-pass" placeholder="Set or enter your Mail Master Passphrase" autocomplete="off" style="width:100%" />` : `<div class="muted" style="font-size:11.5px">✓ Mail Master Passphrase is unlocked in RAM.</div>`}
          <label class="checkbox-row" style="font-size:11.5px"><input type="checkbox" name="remember_mail_key" id="ma-remember-key" /> <span>Remember key on this computer (non-extractable local key — works even without a sync account)</span></label>
        </div>
      </div>
      <div class="form-field full">
        <label>Signature (optional)</label>
        <textarea name="signature" rows="2" placeholder="Sent from LifeLedger">${V.esc(a.signature || "")}</textarea>
      </div>
      <div class="form-field full" style="flex-direction:row;gap:16px;flex-wrap:wrap">
        <label class="checkbox-row"><input type="checkbox" name="is_default" ${a.is_default ? "checked" : ""} /> Default sending account</label>
        <label class="checkbox-row"><input type="checkbox" name="is_enabled" ${Number(a.is_enabled) === 0 ? "" : "checked"} /> Enabled in Unified Inbox</label>
      </div>
      <div class="form-field full" id="ma-test-result" style="font-size:12px"></div>
      <div class="modal-actions full" style="justify-content:space-between">
        <button type="button" class="btn btn-ghost" id="btn-ma-test">🔌 Test Connection</button>
        <div style="display:flex;gap:8px">
          <button type="button" class="btn btn-ghost" id="btn-ma-cancel">Cancel</button>
          <button type="submit" class="btn btn-primary">${existing ? "Save Changes" : "Add Account"}</button>
        </div>
      </div>
    </form>`;
    openModal(existing ? `Edit ${existing.label}` : "Add Mail Account", html, true, { skipAutoMode: true });

    const provSel = document.getElementById("ma-provider");
    provSel.onchange = () => {
      const p = presets[provSel.value];
      if (!p) return;
      document.getElementById("ma-provider-note").textContent = p.note || "";
      if (p.imap_host) document.getElementById("ma-imap-host").value = p.imap_host;
      document.getElementById("ma-imap-port").value = p.imap_port || 993;
      document.getElementById("ma-imap-tls").value = p.imap_tls || "ssl";
      if (p.smtp_host) document.getElementById("ma-smtp-host").value = p.smtp_host;
      document.getElementById("ma-smtp-port").value = p.smtp_port || 465;
      document.getElementById("ma-smtp-tls").value = p.smtp_tls || "ssl";
    };
    const masterWrap = document.getElementById("ma-master-wrap");
    const mailAccFormEl = document.getElementById("mail-acc-form");
    mailAccFormEl.querySelectorAll('input[name="cred_mode_choice"]').forEach((r) => {
      r.onchange = () => {
        const picked = mailAccFormEl.querySelector('input[name="cred_mode_choice"]:checked')?.value || "passphrase";
        masterWrap.classList.toggle("hidden", picked !== "passphrase");
      };
    });
    document.getElementById("btn-ma-cancel").onclick = closeModal;
    const appPwHelpBtn = document.getElementById("ma-app-pw-help");
    if (appPwHelpBtn) appPwHelpBtn.onclick = () => openEmailAppPasswordGuideModal();

    document.getElementById("btn-ma-test").onclick = async () => {
      const out = document.getElementById("ma-test-result");
      const form = document.getElementById("mail-acc-form");
      const obj = formToObj(form);
      if (existing) obj.account_id = existing.id;
      out.innerHTML = `<span class="muted">Testing IMAP &amp; SMTP TLS handshake…</span>`;
      try {
        const res = await api("/api/email/test", { method: "POST", body: JSON.stringify(obj) });
        out.innerHTML = `<span class="pos">✓ ${V.esc(res.message || "Connected!")}</span>`;
      } catch (err) {
        out.innerHTML = `<span class="neg">✕ ${V.esc(err.message)}</span>`;
      }
    };

    document.getElementById("mail-acc-form").onsubmit = async (e) => {
      e.preventDefault();
      const obj = formToObj(e.target);
      const pw = obj.password || "";
      const pickedMode = e.target.querySelector('input[name="cred_mode_choice"]:checked')?.value || "passphrase";
      const wantEnc = pickedMode !== "none";
      const rememberMail = Boolean(e.target.remember_mail_key && e.target.remember_mail_key.checked);
      const payload = {
        label: obj.label,
        email_address: obj.email_address,
        display_name: obj.display_name,
        username: obj.username || obj.email_address,
        provider: obj.provider,
        imap_host: obj.imap_host,
        imap_port: Number(obj.imap_port) || 993,
        imap_tls: obj.imap_tls,
        smtp_host: obj.smtp_host,
        smtp_port: Number(obj.smtp_port) || 465,
        smtp_tls: obj.smtp_tls,
        color_hex: obj.color_hex,
        signature: obj.signature || "",
        is_default: e.target.is_default.checked,
        is_enabled: e.target.is_enabled.checked,
      };
      try {
        if (pw) {
          payload.session_password = pw;
          if (pickedMode === "account_dek") {
            const ah = window.PulseSyncCrypto && window.PulseSyncCrypto.getRuntimeKey ? window.PulseSyncCrypto.getRuntimeKey() : null;
            if (!ah || !ah.dek) throw new Error("Unlock your Online Account first to link this mail account.");
            const enc = await window.PulseMailCrypto.encryptSecretWithAccountKey(pw, ah.dek, ah.user_id);
            Object.assign(payload, enc, { update_creds: true });
          } else if (pickedMode === "passphrase") {
            const mp = (obj.master_passphrase || "").trim();
            if (!window.PulseMailCrypto.isUnlocked()) {
              if (mp.length < 4) throw new Error("Enter a Mail Master Passphrase (min 4 chars) to encrypt this password, or choose Link / Session-only.");
              window.PulseMailCrypto.setSessionPassphrase(mp);
            }
            const enc = await window.PulseMailCrypto.encryptSecret(pw, mp || undefined);
            if (rememberMail && mp && window.LifeLedgerDeviceKeys && window.PulseMailCrypto.deriveMailKey) {
              const mk = await window.PulseMailCrypto.deriveMailKey(mp, enc.cred_salt, enc.cred_iters);
              await window.LifeLedgerDeviceKeys.setMailKey(enc.cred_salt, mk, enc.cred_iters);
              window.PulseMailCrypto.setSessionSaltKey(enc.cred_salt, mk);
            }
            Object.assign(payload, enc, { update_creds: true });
          } else {
            payload.cred_enc_mode = "none";
            payload.update_creds = true;
          }
        } else if (!wantEnc && existing) {
          payload.cred_enc_mode = "none";
          payload.update_creds = true;
        }
        if (existing) {
          await api(`/api/email/accounts/${existing.id}`, { method: "PUT", body: JSON.stringify(payload) });
          toast("Mail account updated!");
        } else {
          await api("/api/email/accounts", { method: "POST", body: JSON.stringify(payload) });
          toast("Mail account added & unlocked!");
        }
        closeModal();
        await loadAndRenderEmail({ force: true });
      } catch (err) { toast(err.message, true); }
    };
  }

  function openEmailComposeModal(opts = {}) {
    const unIds = new Set((state.email.telemetry && state.email.telemetry.unlocked_account_ids) || []);
    const unlockedAccs = (state.email.accounts || []).filter((a) => unIds.has(Number(a.id)));
    if (!unlockedAccs.length) {
      toast("Unlock at least one mail account before composing.", true);
      return;
    }
    const defAcc = unlockedAccs.find((a) => String(a.id) === String(opts.account_id || "")) || unlockedAccs.find((a) => a.is_default) || unlockedAccs[0];
    const sMail = (state.meta && state.meta.settings) || {};
    const alwaysBcc = sMail.email_always_bcc || "";
    const contactSet = new Set();
    (state.email.messages || []).forEach((m) => {
      [m.from, m.to].forEach((raw) => {
        const hit = String(raw || "").match(/[\w.+-]+@[\w.-]+\.\w+/g);
        if (hit) hit.forEach((emAddr) => contactSet.add(emAddr.toLowerCase()));
      });
    });
    const contactsDl = `<datalist id="mail-contacts-dl">${Array.from(contactSet).slice(0, 80).map((c) => `<option value="${V.esc(c)}"></option>`).join("")}</datalist>`;
    let pendingAtts = [];
    const html = `${contactsDl}<form id="mail-compose-form" class="form-grid">
      <div class="form-field">
        <label>From Account</label>
        <select name="account_id">
          ${unlockedAccs.map((a) => `<option value="${a.id}" ${Number(a.id) === Number(defAcc.id) ? "selected" : ""}>${V.esc(a.label)} (${V.esc(a.email_address)})</option>`).join("")}
        </select>
      </div>
      <div class="form-field">
        <label>To</label>
        <input name="to" list="mail-contacts-dl" value="${V.esc(opts.to || "")}" placeholder="recipient@example.com" />
      </div>
      <div class="form-field">
        <label>Cc (optional)</label>
        <input name="cc" list="mail-contacts-dl" value="${V.esc(opts.cc || "")}" placeholder="comma-separated" />
      </div>
      <div class="form-field">
        <label>Bcc (optional)</label>
        <input name="bcc" list="mail-contacts-dl" value="${V.esc(alwaysBcc)}" placeholder="comma-separated" />
      </div>
      <div class="form-field full">
        <label>Subject</label>
        <input name="subject" value="${V.esc(opts.subject || "")}" placeholder="Subject" ${sMail.email_warn_no_subject !== "false" ? "" : "required"} />
      </div>
      <div class="form-field full">
        <label>Message</label>
        <textarea name="body" rows="10" placeholder="Write your message…">${V.esc(opts.body || "")}</textarea>
      </div>
      <div class="form-field full" style="gap:6px">
        <div style="display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:8px">
          <label class="checkbox-row" style="font-size:12px"><input type="checkbox" name="include_signature" checked /> Include account signature</label>
          <label class="btn btn-ghost btn-sm" style="cursor:pointer">📎 Attach File<input type="file" id="mc-att-input" multiple class="hidden" /></label>
        </div>
        <div id="mc-att-chips" class="mail-att-list"></div>
      </div>
      <div class="modal-actions full" style="justify-content:space-between">
        <button type="button" class="btn btn-ghost" id="btn-mc-draft">📝 Save Draft</button>
        <div style="display:flex;gap:8px">
          <button type="button" class="btn btn-ghost" id="btn-mc-cancel">Cancel</button>
          <button type="submit" class="btn btn-primary" id="btn-mc-send">Send Email</button>
        </div>
      </div>
    </form>`;
    openModal(opts.title || "Compose Email", html, true, { skipAutoMode: true });

    const renderAtts = () => {
      const box = document.getElementById("mc-att-chips");
      if (!box) return;
      box.innerHTML = pendingAtts.map((a, i) => `<span class="mail-att-chip">📎 ${V.esc(a.filename)} <button type="button" style="border:none;background:none;color:var(--text-muted);cursor:pointer" data-mc-rm="${i}">✕</button></span>`).join("");
      box.querySelectorAll("[data-mc-rm]").forEach((b) => {
        b.onclick = () => { pendingAtts.splice(Number(b.dataset.mcRm), 1); renderAtts(); };
      });
    };
    document.getElementById("mc-att-input").onchange = async (e) => {
      for (const f of Array.from(e.target.files || [])) {
        if (f.size > 10 * 1024 * 1024) { toast(`${f.name} exceeds 10 MB limit.`, true); continue; }
        const dataUrl = await new Promise((res, rej) => {
          const r = new FileReader();
          r.onload = () => res(String(r.result || ""));
          r.onerror = rej;
          r.readAsDataURL(f);
        });
        pendingAtts.push({ filename: f.name, content_type: f.type || "application/octet-stream", data_base64: dataUrl });
      }
      renderAtts();
    };
    document.getElementById("btn-mc-cancel").onclick = closeModal;
    const collect = (form) => ({
      account_id: Number(form.account_id.value),
      to: form.to.value,
      cc: form.cc.value,
      bcc: form.bcc.value,
      subject: form.subject.value,
      body: form.body.value,
      include_signature: form.include_signature.checked,
      in_reply_to: opts.in_reply_to || "",
      references: opts.references || "",
      attachments: pendingAtts,
    });
    document.getElementById("btn-mc-draft").onclick = async () => {
      const form = document.getElementById("mail-compose-form");
      try {
        const res = await api("/api/email/drafts", { method: "POST", body: JSON.stringify(collect(form)) });
        toast(res.message || "Draft saved!");
        closeModal();
      } catch (err) { toast(err.message, true); }
    };
    document.getElementById("mail-compose-form").onsubmit = async (e) => {
      e.preventDefault();
      if (sMail.email_warn_no_subject !== "false" && !e.target.subject.value.trim()) {
        if (!confirm("Send this email without a subject?")) return;
      }
      const btn = document.getElementById("btn-mc-send");
      btn.disabled = true;
      btn.textContent = "Sending…";
      try {
        const res = await api("/api/email/send", { method: "POST", body: JSON.stringify(collect(e.target)) });
        toast(res.message || "Email sent!");
        closeModal();
      } catch (err) {
        toast(err.message, true);
        btn.disabled = false;
        btn.textContent = "Send Email";
      }
    };
  }

  function openNewMailFolderModal() {
    const html = `<form id="mail-new-folder-form" class="form-grid">
      <div class="form-field full">
        <label>Folder Name</label>
        <input name="name" placeholder="e.g. Receipts, School, Archive 2026" required />
      </div>
      <div class="modal-actions full">
        <button type="button" class="btn btn-ghost" id="btn-mnf-cancel">Cancel</button>
        <button type="submit" class="btn btn-primary">Create Folder</button>
      </div>
    </form>`;
    openModal("Create Mail Folder", html, false, { skipAutoMode: true });
    document.getElementById("btn-mnf-cancel").onclick = closeModal;
    document.getElementById("mail-new-folder-form").onsubmit = async (e) => {
      e.preventDefault();
      try {
        await api("/api/email/folders", { method: "POST", body: JSON.stringify({ account_id: Number(state.email.accountId), name: e.target.name.value }) });
        closeModal();
        toast("Folder created!");
        await loadEmailFolders(state.email.accountId, true);
        repaintEmail();
      } catch (err) { toast(err.message, true); }
    };
  }

  async function handleEmailHubAction(kind) {
    const m = state.email.selectedMessage;
    if (!m) return;
    const h = m.hints || {};
    const excerpt = `From: ${m.from || ""}\nDate: ${m.date || ""}\n\n${(m.body_text || "").slice(0, 600)}`;
    if (kind === "reminder") {
      openReminderModal({ title: m.subject || "Email follow-up", notes: excerpt, due_date: todayISO() });
    } else if (kind === "calendar") {
      openAppointmentModal();
      const f = document.getElementById("appt-form");
      if (f) {
        if (f.title) f.title.value = m.subject || "Email Event";
        if (f.notes) f.notes.value = excerpt.slice(0, 300);
      }
    } else if (kind === "note") {
      try {
        const res = await api("/api/notes", {
          method: "POST",
          body: JSON.stringify({ title: m.subject || "Saved Email", content: excerpt }),
        });
        toast("Saved email excerpt to Notes!");
        if (confirm("Saved to Notes! Open Notes now?")) {
          state.view = "notes";
          state.activeNoteId = res.id;
          renderCurrentView();
        }
      } catch (err) { toast(err.message, true); }
    } else if (kind === "assignment") {
      openAssignmentModal({ title: m.subject || "Assignment", notes: excerpt, due_date: todayISO() });
    } else if (kind === "tx") {
      openTransactionModal({
        date: todayISO(),
        type: "expense",
        amount: h.amount != null ? h.amount : "",
        description: h.vendor ? `${h.vendor} — ${m.subject || ""}`.slice(0, 100) : (m.subject || ""),
        category: h.is_sub_like ? "Phone & Subscriptions" : "Other",
        status: "cleared",
        account_id: state.accounts[0]?.id || "",
        notes: `From email: ${m.from || ""}`,
      });
    } else if (kind === "sub") {
      openSubscriptionModal({
        name: (h.vendor || m.subject || "Subscription").slice(0, 60),
        amount: h.amount != null ? h.amount : "",
        category: "Phone & Subscriptions",
        frequency: "monthly",
        next_due_date: todayISO(),
        auto_deduct: 1,
        status: "active",
        notes: `Added from email: ${m.subject || ""}`,
      });
    }
  }

  function bindEmailEvents() {
    const em = state.email;
    document.querySelectorAll("[data-mail-act]").forEach((btn) => {
      btn.onclick = async () => {
        const a = btn.dataset.mailAct;
        if (a === "accounts") openEmailAccountsModal();
        else if (a === "open-settings") {
          state.view = "settings";
          state.settingsTab = "mail";
          renderCurrentView();
        }
        else if (a === "add-account") openEmailAccountFormModal(null);
        else if (a === "app-pw-guide") openEmailAppPasswordGuideModal();
        else if (a === "export") openEmailExportModal();
        else if (a === "unlock-prompt") openEmailUnlockModal(null);
        else if (a === "compose") openEmailComposeModal();
        else if (a === "toggle-threads") {
          em.threadGrouping = !em.threadGrouping;
          repaintEmail();
        }
        else if (a === "toggle-expand") {
          em.readerExpanded = !em.readerExpanded;
          repaintEmail();
        }
        else if (a === "print" && em.selectedMessage) {
          const m = em.selectedMessage;
          const pw = window.open("", "_blank", "width=820,height=700");
          if (pw) {
            pw.document.write(`<!doctype html><html><head><title>${V.esc(m.subject || "Email")}</title><style>body{font-family:system-ui,sans-serif;margin:24px;color:#111}hr{border:none;border-top:1px solid #ccc;margin:12px 0}</style></head><body><h2 style="margin:0 0 6px">${V.esc(m.subject || "(No subject)")}</h2><div style="font-size:12.5px;color:#444"><strong>From:</strong> ${V.esc(m.from || "")}<br><strong>To:</strong> ${V.esc(m.to || "")}<br><strong>Date:</strong> ${V.esc(m.date || "")}</div><hr>${m.body_html || `<pre style="white-space:pre-wrap">${V.esc(m.body_text || "")}</pre>`}</body></html>`);
            pw.document.close();
            setTimeout(() => { try { pw.print(); } catch {} }, 250);
          } else {
            toast("Pop-up blocked — allow printing or download .eml instead.", true);
          }
        }
        else if (a === "empty-folder" && em.accountId !== "all") {
          if (!confirm(`Permanently delete ALL messages inside "${em.folder}"? This cannot be undone.`)) return;
          try {
            const res = await api("/api/email/folder/empty", { method: "POST", body: JSON.stringify({ account_id: Number(em.accountId), folder: em.folder }) });
            toast(`Emptied ${res.deleted_count || 0} message(s) from ${em.folder}.`);
            em.selectedMessage = null;
            await loadEmailMessages(true);
            repaintEmail();
          } catch (err) { toast(err.message, true); }
        }
        else if (a === "refresh") {
          if (em.accountId !== "all") await loadEmailFolders(em.accountId, true).catch(() => {});
          await loadEmailMessages(true);
          repaintEmail();
        } else if (a === "clear-cache") {
          const r = await api("/api/email/cache/clear", { method: "POST", body: "{}" });
          toast(`Wiped ${r.cleared_entries || 0} cached entries from RAM.`);
          await refreshEmailStatus();
          repaintEmail();
        } else if (a === "lock-all") {
          await api("/api/email/session/lock", { method: "POST", body: "{}" });
          window.PulseMailCrypto.lock();
          em.messages = [];
          em.selectedMessage = null;
          toast("Mail locked & RAM wiped.");
          await loadAndRenderEmail();
        } else if (a === "close-msg") {
          em.selectedMessage = null;
          repaintEmail();
        } else if (a === "toggle-remote-img") {
          em.allowRemoteImages = !em.allowRemoteImages;
          repaintEmail();
        } else if (a === "new-folder") {
          openNewMailFolderModal();
        } else if ((a === "reply" || a === "reply-all" || a === "forward") && em.selectedMessage) {
          const m = em.selectedMessage;
          const quoted = `\n\n--- On ${m.date || ""}, ${m.from || ""} wrote:\n` + (m.body_text || "").split("\n").map((l) => `> ${l}`).join("\n");
          if (a === "forward") {
            openEmailComposeModal({ title: "Forward Email", account_id: m.account_id, subject: m.subject.startsWith("Fwd:") ? m.subject : `Fwd: ${m.subject}`, body: quoted });
          } else {
            openEmailComposeModal({
              title: a === "reply-all" ? "Reply All" : "Reply",
              account_id: m.account_id,
              to: m.reply_to || m.from || "",
              cc: a === "reply-all" ? (m.cc || "") : "",
              subject: m.subject.startsWith("Re:") ? m.subject : `Re: ${m.subject}`,
              body: quoted,
              in_reply_to: m.message_id || "",
              references: m.references || "",
            });
          }
        }
      };
    });
    document.querySelectorAll("[data-mail-unlock-one]").forEach((btn) => {
      btn.onclick = () => openEmailUnlockModal(Number(btn.dataset.mailUnlockOne));
    });
    document.querySelectorAll("[data-mail-acc]").forEach((btn) => {
      btn.onclick = async () => {
        em.accountId = btn.dataset.mailAcc;
        em.folder = "INBOX";
        em.offset = 0;
        em.selectedMessage = null;
        const unIds = (em.telemetry && em.telemetry.unlocked_account_ids) || [];
        if (em.accountId !== "all" && !unIds.includes(Number(em.accountId))) {
          openEmailUnlockModal(Number(em.accountId));
          return;
        }
        if (em.accountId !== "all") await loadEmailFolders(em.accountId, false).catch(() => {});
        await loadEmailMessages(false);
        repaintEmail();
      };
    });
    document.querySelectorAll("[data-mail-folder]").forEach((btn) => {
      btn.onclick = async () => {
        em.folder = btn.dataset.mailFolder;
        em.offset = 0;
        em.selectedMessage = null;
        await loadEmailMessages(false);
        repaintEmail();
      };
    });
    document.querySelectorAll("[data-mail-filter]").forEach((btn) => {
      btn.onclick = async () => {
        em.filter = btn.dataset.mailFilter;
        em.offset = 0;
        await loadEmailMessages(false);
        repaintEmail();
      };
    });
    const sInp = document.getElementById("mail-search-input");
    const runSearch = async () => {
      const val = sInp ? sInp.value.trim() : "";
      em.search = val;
      em.liveSearch = val;
      em.offset = 0;
      await loadEmailMessages(false);
      repaintEmail();
    };
    const sBtn = document.getElementById("btn-mail-search");
    if (sBtn) sBtn.onclick = runSearch;
    const sClr = document.getElementById("btn-mail-search-clear");
    if (sClr) sClr.onclick = async () => {
      em.liveSearch = "";
      em.search = "";
      em.offset = 0;
      await loadEmailMessages(false);
      repaintEmail();
    };
    if (sInp) {
      sInp.onkeydown = (e) => { if (e.key === "Enter") { e.preventDefault(); runSearch(); } };
      sInp.oninput = () => {
        em.liveSearch = sInp.value;
        const pos = sInp.selectionStart || sInp.value.length;
        repaintEmail();
        const nx = document.getElementById("mail-search-input");
        if (nx) { nx.focus(); try { nx.setSelectionRange(pos, pos); } catch {} }
      };
    }
    const mrChk = document.getElementById("chk-mail-markread");
    if (mrChk) mrChk.onchange = () => { em.markReadOnOpen = mrChk.checked; };
    const saveMailPref = (obj) => {
      Object.assign(state.meta.settings, obj);
      api("/api/settings", { method: "PUT", body: JSON.stringify(obj) }).catch(() => {});
    };
    const sortSel = document.getElementById("mail-sort-sel");
    if (sortSel) sortSel.onchange = () => { em.sort = sortSel.value; saveMailPref({ email_sort: sortSel.value }); repaintEmail(); };
    const grpSel = document.getElementById("mail-group-sel");
    if (grpSel) grpSel.onchange = () => { em.groupBy = grpSel.value; saveMailPref({ email_group_by: grpSel.value }); repaintEmail(); };
    const laySel = document.getElementById("mail-layout-sel");
    if (laySel) laySel.onchange = () => { em.layout = laySel.value; saveMailPref({ email_layout: laySel.value }); repaintEmail(); };
    const rtSel = document.getElementById("mail-reader-theme-sel");
    if (rtSel) rtSel.onchange = () => { em.readerTheme = rtSel.value; saveMailPref({ email_reader_theme: rtSel.value }); repaintEmail(); };
    const rzSel = document.getElementById("mail-reader-zoom-sel");
    if (rzSel) rzSel.onchange = () => { em.readerZoom = Number(rzSel.value) || 100; saveMailPref({ email_reader_zoom: String(rzSel.value) }); repaintEmail(); };
    const mvSel = document.getElementById("mail-move-sel");
    if (mvSel) mvSel.onchange = async () => {
      const dest = mvSel.value;
      const m = em.selectedMessage;
      if (!dest || !m) return;
      try {
        await api("/api/email/actions", { method: "POST", body: JSON.stringify({ account_id: m.account_id, folder: m.folder, uids: [m.uid], action: "move", target_folder: dest }) });
        toast(`Moved to ${dest}.`);
        em.selectedMessage = null;
        await loadEmailMessages(true);
        repaintEmail();
      } catch (err) { toast(err.message, true); mvSel.value = ""; }
    };
    const selAllCb = document.getElementById("chk-mail-select-all");
    if (selAllCb) selAllCb.onchange = () => {
      if (selAllCb.checked) {
        (em.messages || []).forEach((m) => em.selectedKeys.add(`${m.account_id}:${m.folder}:${m.uid}`));
      } else {
        em.selectedKeys.clear();
      }
      repaintEmail();
    };
    document.querySelectorAll("[data-mail-page]").forEach((btn) => {
      btn.onclick = async () => {
        const dir = Number(btn.dataset.mailPage);
        em.offset = Math.max(0, em.offset + dir * em.limit);
        await loadEmailMessages(false);
        repaintEmail();
      };
    });
    document.querySelectorAll("[data-mail-sel]").forEach((cb) => {
      cb.onclick = (e) => {
        e.stopPropagation();
        const k = cb.dataset.mailSel;
        if (cb.checked) em.selectedKeys.add(k);
        else em.selectedKeys.delete(k);
        repaintEmail();
      };
    });
    document.querySelectorAll("[data-mail-star]").forEach((btn) => {
      btn.onclick = async (e) => {
        e.stopPropagation();
        const [mk, flag] = btn.dataset.mailStar.split("|");
        const p = _emailMsgKeySplit(mk);
        try {
          await api("/api/email/actions", { method: "POST", body: JSON.stringify({ account_id: p.account_id, folder: p.folder, uids: [p.uid], action: flag === "1" ? "star" : "unstar" }) });
          const hit = em.messages.find((m) => String(m.account_id) === String(p.account_id) && m.folder === p.folder && String(m.uid) === String(p.uid));
          if (hit) hit.flagged = flag === "1";
          if (em.selectedMessage && String(em.selectedMessage.uid) === String(p.uid) && String(em.selectedMessage.account_id) === String(p.account_id)) em.selectedMessage.flagged = flag === "1";
          repaintEmail();
        } catch (err) { toast(err.message, true); }
      };
    });
    document.querySelectorAll("[data-mail-open]").forEach((row) => {
      row.onclick = (e) => {
        if (e.target.closest(".mail-row-cb, .mail-star-btn")) return;
        const p = _emailMsgKeySplit(row.dataset.mailOpen);
        openEmailMessage(p.account_id, p.folder, p.uid);
      };
    });
    document.querySelectorAll("[data-mail-view]").forEach((btn) => {
      btn.onclick = () => { em.renderMode = btn.dataset.mailView; repaintEmail(); };
    });
    document.querySelectorAll("[data-mail-hub]").forEach((btn) => {
      btn.onclick = () => handleEmailHubAction(btn.dataset.mailHub);
    });
    document.querySelectorAll("[data-mail-msg-act]").forEach((btn) => {
      btn.onclick = async () => {
        const m = em.selectedMessage;
        if (!m) return;
        let act = btn.dataset.mailMsgAct;
        if (act === "toggle-read") act = m.seen ? "mark_unread" : "mark_read";
        try {
          await api("/api/email/actions", { method: "POST", body: JSON.stringify({ account_id: m.account_id, folder: m.folder, uids: [m.uid], action: act }) });
          if (act === "archive" || act === "trash") {
            em.selectedMessage = null;
            toast(act === "archive" ? "Archived." : "Moved to Trash.");
            await loadEmailMessages(true);
          } else {
            if (act === "mark_read") m.seen = true;
            if (act === "mark_unread") m.seen = false;
            if (act === "star") m.flagged = true;
            if (act === "unstar") m.flagged = false;
          }
          repaintEmail();
        } catch (err) { toast(err.message, true); }
      };
    });
    document.querySelectorAll("[data-mail-bulk]").forEach((btn) => {
      btn.onclick = async () => {
        const act = btn.dataset.mailBulk;
        if (act === "clear") { em.selectedKeys.clear(); repaintEmail(); return; }
        const groups = {};
        em.selectedKeys.forEach((mk) => {
          const p = _emailMsgKeySplit(mk);
          const gk = `${p.account_id}|${p.folder}`;
          if (!groups[gk]) groups[gk] = { account_id: p.account_id, folder: p.folder, uids: [] };
          groups[gk].uids.push(p.uid);
        });
        if (act === "export-mbox" || act === "export-zip") {
          const fmt = act === "export-zip" ? "zip" : "mbox";
          Object.values(groups).forEach((g) => {
            const qs = new URLSearchParams({
              account_id: String(g.account_id),
              folder: String(g.folder),
              format: fmt,
              uids: g.uids.join(","),
            });
            const a = document.createElement("a");
            a.href = `/api/email/export?${qs.toString()}`;
            a.download = "";
            document.body.appendChild(a);
            a.click();
            a.remove();
          });
          toast(`Downloading ${em.selectedKeys.size} selected email(s) as .${fmt}…`);
          return;
        }
        try {
          for (const g of Object.values(groups)) {
            await api("/api/email/actions", { method: "POST", body: JSON.stringify({ account_id: g.account_id, folder: g.folder, uids: g.uids, action: act }) });
          }
          toast(`Applied "${act}" to ${em.selectedKeys.size} message(s).`);
          em.selectedKeys.clear();
          await loadEmailMessages(true);
          repaintEmail();
        } catch (err) { toast(err.message, true); }
      };
    });
  }

  /* =====================================================
   * ROUTINES CONTROLLER (ALPHA v2.6.5)
   * ===================================================== */
  let _rtTimerTick = null;

  function _ensureRtTimerTick() {
    if (_rtTimerTick) return;
    _rtTimerTick = setInterval(() => {
      const anyRun = Object.entries(state.rtTimers || {}).some(([, t]) => t && t.running);
      if (!anyRun) { clearInterval(_rtTimerTick); _rtTimerTick = null; return; }
      Object.entries(state.rtTimers).forEach(([rid, t]) => {
        if (!t || !t.running) return;
        t.secs = (Number(t.secs) || 0) + 1;
        const el = document.querySelector(`[data-rt-timer-disp="${rid}"]`);
        if (el) {
          const m = Math.floor(t.secs / 60);
          const s = t.secs % 60;
          el.textContent = `${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")}`;
        }
      });
    }, 1000);
  }

  async function loadAndRenderRoutines(dateOverride) {
    const dtStr = dateOverride !== undefined ? dateOverride : (state.rtDate || "");
    const data = await api(`/api/routines${dtStr ? "?date=" + encodeURIComponent(dtStr) : ""}`);
    state.rtDate = data.focus_date;
    state.lastData.routines = data;
    repaintRoutines();
  }

  function repaintRoutines() {
    if (state.view !== "routines") return;
    const content = document.getElementById("content");
    if (!content || !state.lastData.routines) return;
    content.innerHTML = V.renderRoutines(state.lastData.routines, state);
    bindRoutinesEvents();
  }

  function openRoutineModal(existing = null) {
    const r = existing || {
      name: "", category: "chores", icon: "🔁", color_hex: "#10b981", description: "",
      frequency: "daily", days: [0, 1, 2, 3, 4, 5, 6], time_of_day: "morning",
      scheduled_time: "", target_minutes: 20, is_active: 1, notes: "", steps: [],
    };
    let steps = (r.steps || []).map((s) => ({ ...s }));
    let selDays = new Set((r.days || [0, 1, 2, 3, 4, 5, 6]).map(Number));
    const CATS = [
      ["morning", "☀ Morning"], ["evening", "🌙 Evening"], ["chores", "🧹 Chores"],
      ["workout", "🏋 Workout"], ["study", "📚 Study"], ["cleaning", "✨ Cleaning"],
      ["self_care", "🧘 Self-Care"], ["pet", "🐾 Pet Care"], ["daily", "🔁 Daily"], ["custom", "◈ Custom"],
    ];
    const html = `<form id="rt-modal-form" class="form-grid">
      <div class="form-field">
        <label>Routine Name *</label>
        <input name="name" value="${V.esc(r.name || "")}" placeholder="e.g. Morning Reset, Push Day, Sunday Clean" required />
      </div>
      <div class="form-field" style="display:grid;grid-template-columns:1fr 70px 56px;gap:8px">
        <div style="display:flex;flex-direction:column;gap:5px"><label>Category</label><select name="category">${CATS.map(([k, l]) => `<option value="${k}" ${r.category === k ? "selected" : ""}>${l}</option>`).join("")}</select></div>
        <div style="display:flex;flex-direction:column;gap:5px"><label>Icon</label><input name="icon" value="${V.esc(r.icon || "🔁")}" maxlength="4" style="text-align:center" /></div>
        <div style="display:flex;flex-direction:column;gap:5px"><label>Color</label><input type="color" name="color_hex" value="${V.esc(r.color_hex || "#10b981")}" style="height:38px;padding:2px" /></div>
      </div>
      <div class="form-field full">
        <label>Description (optional)</label>
        <input name="description" value="${V.esc(r.description || "")}" placeholder="Short goal or summary" />
      </div>
      <div class="form-field">
        <label>Frequency</label>
        <select name="frequency" id="rt-freq-sel">
          ${[["daily", "Every Day"], ["weekdays", "Weekdays (Mon–Fri)"], ["weekends", "Weekends (Sat–Sun)"], ["weekly", "Specific Day(s) Weekly"], ["custom_days", "Custom Days"]].map(([k, l]) => `<option value="${k}" ${r.frequency === k ? "selected" : ""}>${l}</option>`).join("")}
        </select>
      </div>
      <div class="form-field" style="display:grid;grid-template-columns:1fr 100px 90px;gap:8px">
        <div style="display:flex;flex-direction:column;gap:5px"><label>Time of Day</label><select name="time_of_day">${[["morning", "Morning"], ["afternoon", "Afternoon"], ["evening", "Evening"], ["anytime", "Anytime"]].map(([k, l]) => `<option value="${k}" ${r.time_of_day === k ? "selected" : ""}>${l}</option>`).join("")}</select></div>
        <div style="display:flex;flex-direction:column;gap:5px"><label>Time</label><input type="time" name="scheduled_time" value="${V.esc(r.scheduled_time || "")}" /></div>
        <div style="display:flex;flex-direction:column;gap:5px"><label>Target (m)</label><input type="number" min="0" name="target_minutes" value="${V.esc(r.target_minutes || 0)}" /></div>
      </div>
      <div class="form-field full ${["weekly", "custom_days"].includes(r.frequency) ? "" : "hidden"}" id="rt-days-wrap">
        <label>Active Days</label>
        <div style="display:flex;gap:6px;flex-wrap:wrap">
          ${["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"].map((d, i) => `<button type="button" class="rt-day-pill ${selDays.has(i) ? "on" : ""}" data-rt-day-btn="${i}">${d}</button>`).join("")}
        </div>
      </div>
      <div class="form-field full" style="gap:8px;padding-top:8px;border-top:1px solid var(--border-subtle)">
        <div style="display:flex;justify-content:space-between;align-items:center">
          <label style="font-weight:700;font-size:13px">Steps / Checklist / Exercises</label>
          <button type="button" class="btn btn-ghost btn-sm" id="btn-rt-add-step">+ Add Step</button>
        </div>
        <div id="rt-steps-editor" style="display:flex;flex-direction:column;gap:6px"></div>
      </div>
      <div class="modal-actions full">
        <button type="button" class="btn btn-ghost" id="btn-rt-cancel">Cancel</button>
        <button type="submit" class="btn btn-primary">${existing ? "Save Routine" : "Create Routine"}</button>
      </div>
    </form>`;
    openModal(existing ? `Edit ${existing.name}` : "New Routine", html, true, { skipAutoMode: true });

    const freqSel = document.getElementById("rt-freq-sel");
    const daysWrap = document.getElementById("rt-days-wrap");
    freqSel.onchange = () => daysWrap.classList.toggle("hidden", !["weekly", "custom_days"].includes(freqSel.value));
    document.querySelectorAll("[data-rt-day-btn]").forEach((b) => {
      b.onclick = () => {
        const d = Number(b.dataset.rtDayBtn);
        if (selDays.has(d)) selDays.delete(d);
        else selDays.add(d);
        b.classList.toggle("on", selDays.has(d));
      };
    });

    const renderStepsEditor = () => {
      const box = document.getElementById("rt-steps-editor");
      if (!box) return;
      if (!steps.length) {
        box.innerHTML = `<div class="muted" style="font-size:12px">No steps added yet — you can still complete the whole routine in 1 click, or click <strong>+ Add Step</strong> to build a checklist / workout plan.</div>`;
        return;
      }
      box.innerHTML = steps.map((st, i) => `
        <div style="display:grid;grid-template-columns:1fr 90px 68px auto auto;gap:6px;align-items:center;padding:6px 8px;border-radius:8px;background:var(--surface-2);border:1px solid var(--border-subtle)" data-rt-se="${i}">
          <input data-st-f="title" value="${V.esc(st.title || "")}" placeholder="Step / exercise title" />
          <input data-st-f="sets_reps" value="${V.esc(st.sets_reps || "")}" placeholder="Sets×Reps" title="Optional e.g. 3×10" />
          <input type="number" min="0" data-st-f="duration_mins" value="${V.esc(st.duration_mins || 0)}" placeholder="min" title="Duration mins" />
          <label class="checkbox-row" style="font-size:10.5px;white-space:nowrap" title="Required to auto-complete routine"><input type="checkbox" data-st-f="is_required" ${st.is_required === 0 || st.is_required === false ? "" : "checked"} /> Req</label>
          <button type="button" class="btn btn-ghost btn-sm" style="padding:3px 7px" data-st-rm="${i}">✕</button>
        </div>
      `).join("");
      box.querySelectorAll("[data-st-f]").forEach((inp) => {
        const idx = Number(inp.closest("[data-rt-se]").dataset.rtSe);
        const f = inp.dataset.stF;
        inp.oninput = () => {
          if (f === "is_required") steps[idx][f] = inp.checked ? 1 : 0;
          else if (f === "duration_mins") steps[idx][f] = Number(inp.value) || 0;
          else steps[idx][f] = inp.value;
        };
      });
      box.querySelectorAll("[data-st-rm]").forEach((b) => {
        b.onclick = () => { steps.splice(Number(b.dataset.stRm), 1); renderStepsEditor(); };
      });
    };
    renderStepsEditor();
    document.getElementById("btn-rt-add-step").onclick = () => {
      steps.push({ title: "", sets_reps: "", duration_mins: 0, is_required: 1 });
      renderStepsEditor();
      const all = document.querySelectorAll('#rt-steps-editor [data-st-f="title"]');
      if (all.length) all[all.length - 1].focus();
    };
    document.getElementById("btn-rt-cancel").onclick = closeModal;
    document.getElementById("rt-modal-form").onsubmit = async (e) => {
      e.preventDefault();
      const f = e.target;
      const payload = {
        name: f.name.value.trim(),
        category: f.category.value,
        icon: f.icon.value.trim() || "🔁",
        color_hex: f.color_hex.value,
        description: f.description.value.trim(),
        frequency: f.frequency.value,
        days: Array.from(selDays),
        time_of_day: f.time_of_day.value,
        scheduled_time: f.scheduled_time.value,
        target_minutes: Number(f.target_minutes.value) || 0,
        steps: steps.filter((s) => (s.title || "").trim()),
      };
      try {
        if (existing) {
          await api(`/api/routines/${existing.id}`, { method: "PUT", body: JSON.stringify(payload) });
          toast("Routine updated!");
        } else {
          await api("/api/routines", { method: "POST", body: JSON.stringify(payload) });
          toast("Routine created!");
        }
        closeModal();
        await loadAndRenderRoutines();
      } catch (err) { toast(err.message, true); }
    };
  }

  function openRoutineLogModal(r) {
    const lg = r.today_log || {};
    const tm = (state.rtTimers && state.rtTimers[r.id]) || {};
    const suggestedMins = lg.duration_mins || (tm.secs ? Math.max(1, Math.round(tm.secs / 60)) : r.target_minutes || 0);
    const html = `<form id="rt-log-form" class="form-grid">
      <div class="form-field">
        <label>Duration (minutes)</label>
        <input type="number" min="0" name="duration_mins" value="${V.esc(suggestedMins)}" />
      </div>
      <div class="form-field">
        <label>Effort / Energy (1–5)</label>
        <select name="effort_rating">
          <option value="0" ${!lg.effort_rating ? "selected" : ""}>— Not rated —</option>
          ${[1, 2, 3, 4, 5].map((n) => `<option value="${n}" ${Number(lg.effort_rating) === n ? "selected" : ""}>${"★".repeat(n)} (${n}/5)</option>`).join("")}
        </select>
      </div>
      <div class="form-field full">
        <label>Notes (PRs, weights lifted, chore notes…)</label>
        <textarea name="notes" rows="3" placeholder="e.g. Increased bench press by 5 lbs!">${V.esc(lg.notes || "")}</textarea>
      </div>
      <div class="modal-actions full">
        <button type="button" class="btn btn-ghost" id="btn-rtl-cancel">Cancel</button>
        <button type="submit" class="btn btn-primary">Save Log</button>
      </div>
    </form>`;
    openModal(`Log: ${r.name}`, html, false, { skipAutoMode: true });
    document.getElementById("btn-rtl-cancel").onclick = closeModal;
    document.getElementById("rt-log-form").onsubmit = async (e) => {
      e.preventDefault();
      try {
        await api(`/api/routines/${r.id}/complete`, {
          method: "POST",
          body: JSON.stringify({
            date: state.rtDate || todayISO(),
            status: lg.status && lg.status !== "pending" ? lg.status : "in_progress",
            duration_mins: Number(e.target.duration_mins.value) || 0,
            effort_rating: Number(e.target.effort_rating.value) || 0,
            notes: e.target.notes.value.trim(),
          }),
        });
        closeModal();
        toast("Routine log saved!");
        await loadAndRenderRoutines();
      } catch (err) { toast(err.message, true); }
    };
  }

  function bindRoutinesEvents() {
    const routines = (state.lastData.routines && state.lastData.routines.routines) || [];
    document.querySelectorAll("[data-rt-act]").forEach((b) => {
      b.onclick = () => { if (b.dataset.rtAct === "add") openRoutineModal(null); };
    });
    document.querySelectorAll("[data-rt-tab]").forEach((b) => {
      b.onclick = () => { state.rtTab = b.dataset.rtTab; repaintRoutines(); };
    });
    document.querySelectorAll("[data-rt-cat]").forEach((b) => {
      b.onclick = () => { state.rtCat = b.dataset.rtCat; repaintRoutines(); };
    });
    document.querySelectorAll("[data-rt-date]").forEach((b) => {
      b.onclick = async () => {
        const v = b.dataset.rtDate;
        if (v === "today") { await loadAndRenderRoutines(""); return; }
        const cur = state.rtDate ? new Date(state.rtDate + "T12:00:00") : new Date();
        cur.setDate(cur.getDate() + Number(v));
        await loadAndRenderRoutines(cur.toISOString().slice(0, 10));
      };
    });
    document.querySelectorAll("[data-rt-tpl]").forEach((b) => {
      b.onclick = async () => {
        try {
          const res = await api("/api/routines/templates", { method: "POST", body: JSON.stringify({ template: b.dataset.rtTpl }) });
          toast(`Added "${res.name}"!`);
          await loadAndRenderRoutines();
        } catch (err) { toast(err.message, true); }
      };
    });
    document.querySelectorAll("[data-rt-step]").forEach((cb) => {
      cb.onchange = async () => {
        const [rid, sid] = cb.dataset.rtStep.split("|");
        try {
          await api(`/api/routines/${rid}/toggle-step`, {
            method: "POST",
            body: JSON.stringify({ date: state.rtDate || todayISO(), step_id: Number(sid), checked: cb.checked }),
          });
          await loadAndRenderRoutines();
        } catch (err) { toast(err.message, true); }
      };
    });
    document.querySelectorAll("[data-rt-complete]").forEach((b) => {
      b.onclick = async () => {
        const [rid, status] = b.dataset.rtComplete.split("|");
        const tm = (state.rtTimers && state.rtTimers[rid]) || {};
        const durMins = (status === "completed" && tm.secs >= 30) ? Math.max(1, Math.round(tm.secs / 60)) : undefined;
        try {
          await api(`/api/routines/${rid}/complete`, {
            method: "POST",
            body: JSON.stringify({ date: state.rtDate || todayISO(), status, ...(durMins ? { duration_mins: durMins } : {}) }),
          });
          if (status === "completed" && state.rtTimers[rid]) state.rtTimers[rid].running = false;
          toast(status === "completed" ? "Routine completed! 🎉" : status === "skipped" ? "Skipped for today." : "Routine reset.");
          await loadAndRenderRoutines();
        } catch (err) { toast(err.message, true); }
      };
    });
    document.querySelectorAll("[data-rt-timer]").forEach((b) => {
      b.onclick = () => {
        const rid = b.dataset.rtTimer;
        if (!state.rtTimers[rid]) state.rtTimers[rid] = { secs: 0, running: false };
        state.rtTimers[rid].running = !state.rtTimers[rid].running;
        if (state.rtTimers[rid].running) _ensureRtTimerTick();
        repaintRoutines();
      };
    });
    document.querySelectorAll("[data-rt-edit]").forEach((b) => {
      b.onclick = () => {
        const hit = routines.find((x) => String(x.id) === b.dataset.rtEdit);
        if (hit) openRoutineModal(hit);
      };
    });
    document.querySelectorAll("[data-rt-log]").forEach((b) => {
      b.onclick = () => {
        const hit = routines.find((x) => String(x.id) === b.dataset.rtLog);
        if (hit) openRoutineLogModal(hit);
      };
    });
    document.querySelectorAll("[data-rt-toggle-active]").forEach((b) => {
      b.onclick = async () => {
        const [rid, val] = b.dataset.rtToggleActive.split("|");
        await api(`/api/routines/${rid}`, { method: "PUT", body: JSON.stringify({ is_active: val === "1" }) });
        toast(val === "1" ? "Routine resumed." : "Routine paused.");
        await loadAndRenderRoutines();
      };
    });
    document.querySelectorAll("[data-rt-dup]").forEach((b) => {
      b.onclick = async () => {
        const hit = routines.find((x) => String(x.id) === b.dataset.rtDup);
        if (!hit) return;
        await api("/api/routines", {
          method: "POST",
          body: JSON.stringify({
            name: `${hit.name} (Copy)`, category: hit.category, icon: hit.icon, color_hex: hit.color_hex,
            description: hit.description, frequency: hit.frequency, days: hit.days,
            time_of_day: hit.time_of_day, scheduled_time: hit.scheduled_time, target_minutes: hit.target_minutes,
            steps: (hit.steps || []).map((s) => ({ title: s.title, detail: s.detail, sets_reps: s.sets_reps, duration_mins: s.duration_mins, is_required: s.is_required })),
          }),
        });
        toast("Routine duplicated!");
        await loadAndRenderRoutines();
      };
    });
    document.querySelectorAll("[data-rt-del]").forEach((b) => {
      b.onclick = async () => {
        if (!confirm("Delete this routine and all its history?")) return;
        await api(`/api/routines/${b.dataset.rtDel}`, { method: "DELETE" });
        toast("Routine deleted.");
        await loadAndRenderRoutines();
      };
    });
  }

  // Keyboard shortcuts for Mail view (ignored while typing or inside a modal)
  document.addEventListener("keydown", (e) => {
    if (state.view !== "email") return;
    if ((state.meta.settings && state.meta.settings.email_shortcuts_enabled) === "false") return;
    const modalOpen = !document.getElementById("modal-backdrop")?.classList.contains("hidden");
    if (modalOpen || e.ctrlKey || e.metaKey || e.altKey) return;
    const tag = (e.target && e.target.tagName) || "";
    if (/^(INPUT|TEXTAREA|SELECT)$/.test(tag)) {
      if (e.key === "Escape") e.target.blur();
      return;
    }
    const em = state.email;
    const msgs = em.messages || [];
    const k = e.key;
    if (k === "/") {
      e.preventDefault();
      document.getElementById("mail-search-input")?.focus();
    } else if (k === "c") {
      e.preventDefault();
      openEmailComposeModal();
    } else if (k === "Escape" && em.selectedMessage) {
      em.selectedMessage = null;
      repaintEmail();
    } else if ((k === "j" || k === "k") && msgs.length) {
      e.preventDefault();
      const idx = em.selectedMessage ? msgs.findIndex((m) => String(m.uid) === String(em.selectedMessage.uid) && String(m.account_id) === String(em.selectedMessage.account_id)) : -1;
      const nextIdx = k === "j" ? Math.min(msgs.length - 1, idx + 1) : Math.max(0, idx <= 0 ? 0 : idx - 1);
      const t = msgs[nextIdx];
      if (t) openEmailMessage(t.account_id, t.folder, t.uid);
    } else if (em.selectedMessage) {
      if (k === "r") document.querySelector("[data-mail-act='reply']")?.click();
      else if (k === "a") document.querySelector("[data-mail-act='reply-all']")?.click();
      else if (k === "f") document.querySelector("[data-mail-act='forward']")?.click();
      else if (k === "s") document.querySelector("[data-mail-msg-act='star'], [data-mail-msg-act='unstar']")?.click();
      else if (k === "u") document.querySelector("[data-mail-msg-act='toggle-read']")?.click();
      else if (k === "e") document.querySelector("[data-mail-msg-act='archive']")?.click();
      else if (k === "#") document.querySelector("[data-mail-msg-act='trash']")?.click();
    }
  });

  function updatePersonalHubSidebar() {
    const el = document.getElementById("nav-personal-hub");
    if (el) {
      const st = (state.meta && state.meta.settings) || {};
      const show = st.feature_hub_viewer_enabled !== "false" && st.personal_hub_sidebar === "true";
      el.classList.toggle("hidden", !show);
      el.onclick = () => openPersonalHubWindow();
    }
    updateDevTabsSidebar();
  }

  function updateDevTabsSidebar() {
    const angerBtn = document.getElementById("nav-anger-btn");
    if (angerBtn) {
      const show = (state.meta.settings && state.meta.settings.anger_mgmt_enabled) === "true";
      angerBtn.style.display = show ? "" : "none";
    }
    const hunterBtn = document.getElementById("nav-hunter-btn");
    if (hunterBtn) {
      const showH = (state.meta.settings && state.meta.settings.hunter_tracker_enabled) === "true";
      hunterBtn.style.display = showH ? "" : "none";
    }
  }

  let _breathTimer = null;
  function bindAngerEvents() {
    const addBtn = document.getElementById("btn-anger-add");
    if (addBtn) addBtn.onclick = () => openAngerLogModal(null);

    const filtSel = document.getElementById("anger-filter-trigger");
    if (filtSel) {
      filtSel.onchange = () => {
        state.angerFilterTrigger = filtSel.value;
        const c = document.getElementById("content");
        if (c && state.lastData.anger) {
          c.innerHTML = V.renderAngerManagement(state.lastData.anger, state.meta.settings || {}, state);
          bindAngerEvents();
        }
      };
    }

    const startBtn = document.getElementById("btn-anger-breath-start");
    const resetBtn = document.getElementById("btn-anger-breath-reset");
    const modeSel = document.getElementById("anger-breath-mode");
    const ring = document.getElementById("anger-breath-ring");
    const phaseEl = document.getElementById("anger-breath-phase");
    const secsEl = document.getElementById("anger-breath-secs");
    const subEl = document.getElementById("anger-breath-sub");
    const stopBreath = () => { if (_breathTimer) { clearInterval(_breathTimer); _breathTimer = null; } };
    if (resetBtn) {
      resetBtn.onclick = () => {
        stopBreath();
        if (ring) ring.className = "breath-ring";
        if (phaseEl) phaseEl.textContent = "Ready";
        if (secsEl) secsEl.textContent = modeSel && modeSel.value === "pause60" ? "60" : "4";
        if (subEl) subEl.textContent = "Press Start to guide your breathing for 4 calm cycles.";
        if (startBtn) startBtn.textContent = "▶ Start";
      };
    }
    if (startBtn) {
      startBtn.onclick = () => {
        if (_breathTimer) {
          stopBreath();
          startBtn.textContent = "▶ Resume";
          return;
        }
        const m = modeSel ? modeSel.value : "box";
        const phases = m === "478"
          ? [["Inhale", "inhale", 4], ["Hold", "hold", 7], ["Exhale", "exhale", 8]]
          : m === "pause60"
            ? [["Pause", "hold", 60]]
            : [["Inhale", "inhale", 4], ["Hold", "hold", 4], ["Exhale", "exhale", 4], ["Hold", "hold", 4]];
        const maxCycles = m === "pause60" ? 1 : 4;
        let pi = 0, cycle = 1, rem = phases[0][2];
        const paint = () => {
          const [lbl, cls] = phases[pi];
          if (ring) ring.className = `breath-ring ${cls}`;
          if (phaseEl) phaseEl.textContent = lbl;
          if (secsEl) secsEl.textContent = String(rem);
          if (subEl) subEl.textContent = m === "pause60" ? "Wait 60 seconds before sending that message or reacting." : `Cycle ${cycle} of ${maxCycles} — keep shoulders dropped & jaw unclenched.`;
        };
        paint();
        startBtn.textContent = "⏸ Pause";
        _breathTimer = setInterval(() => {
          rem -= 1;
          if (rem <= 0) {
            pi += 1;
            if (pi >= phases.length) {
              pi = 0;
              cycle += 1;
              if (cycle > maxCycles) {
                stopBreath();
                if (ring) ring.className = "breath-ring";
                if (phaseEl) phaseEl.textContent = "Done";
                if (secsEl) secsEl.textContent = "✓";
                if (subEl) subEl.textContent = "Nice work! Check in with your body — how do you feel now?";
                startBtn.textContent = "▶ Start";
                toast("Cooldown cycle complete!");
                return;
              }
            }
            rem = phases[pi][2];
          }
          paint();
        }, 1000);
      };
    }

    const REFRAMES = [
      "Will this matter to me 7 days from now? 7 months from now?",
      "What is the smallest calm, productive next step I actually control?",
      "Am I reacting to this exact moment, or to stress carried over from today (sleep, hunger, bills)?",
      "If my best friend were in this exact spot, what advice would I give them?",
      "Is responding right now going to solve the problem, or just escalate it?",
      "Drop your shoulders, unclench your jaw, breathe out slower than you breathed in.",
      "You can feel frustrated without letting frustration drive the steering wheel.",
    ];
    const refBtn = document.getElementById("btn-anger-reframe");
    if (refBtn) refBtn.onclick = () => {
      const out = document.getElementById("anger-reframe-out");
      if (out) out.textContent = `"${REFRAMES[Math.floor(Math.random() * REFRAMES.length)]}"`;
    };
    const remBtn = document.getElementById("btn-anger-quick-reminder");
    if (remBtn) remBtn.onclick = async () => {
      const today = new Date().toISOString().slice(0, 10);
      await api("/api/appointments", { method: "POST", body: JSON.stringify({ title: "5-Min Breathing & Cooldown Check-In", category: "personal", date: today, status: "upcoming", notes: "Added from Anger Management Center" }) });
      toast("Cooldown reminder added!");
    };

    document.querySelectorAll("[data-anger-del]").forEach((btn) => {
      btn.onclick = async () => {
        if (!confirm("Delete this incident log?")) return;
        await api(`/api/anger/${btn.dataset.angerDel}`, { method: "DELETE" });
        toast("Deleted.");
        renderCurrentView();
      };
    });
    document.querySelectorAll("[data-anger-edit]").forEach((btn) => {
      btn.onclick = () => {
        const logs = (state.lastData.anger && state.lastData.anger.logs) || [];
        const found = logs.find((x) => String(x.id) === String(btn.dataset.angerEdit));
        if (found) openAngerLogModal(found);
      };
    });
    document.querySelectorAll("[data-anger-note]").forEach((btn) => {
      btn.onclick = async () => {
        const logs = (state.lastData.anger && state.lastData.anger.logs) || [];
        const r = logs.find((x) => String(x.id) === String(btn.dataset.angerNote));
        if (!r) return;
        const body = `Date: ${r.date} ${r.time || ""}\nTrigger: ${r.trigger_category}\nIntensity: ${r.intensity_before}/10${r.intensity_after != null ? " -> " + r.intensity_after + "/10" : ""}\nSituation: ${r.situation}\nCoping Strategy: ${r.coping_strategy || "—"}\nNotes: ${r.notes || ""}`;
        await api("/api/notes", { method: "POST", body: JSON.stringify({ title: `Cooldown Reflection (${r.date})`, content: body, tags: "anger,reflection,wellness" }) });
        toast("Saved reflection to Notes!");
      };
    });
  }

  function openAngerLogModal(existing) {
    const today = new Date().toISOString().slice(0, 10);
    const nowTime = new Date().toTimeString().slice(0, 5);
    const e = existing || {};
    const html = `
      <form id="anger-log-form" class="form-grid">
        <div class="form-field"><label>Date</label><input type="date" name="date" value="${V.esc(e.date || today)}" required /></div>
        <div class="form-field"><label>Time</label><input type="time" name="time" value="${V.esc(e.time || nowTime)}" /></div>
        <div class="form-field"><label>Trigger Category</label>
          <select name="trigger_category">
            ${[["work","Work"],["traffic","Traffic / Driving"],["finance","Finance / Bills"],["disc_golf","Disc Golf (Tree Kick)"],["school","School / Exams"],["family","Family / Friends"],["online","Online / Tech"],["sleep","Tired / Hangry"],["hunter","Hunter Being Late"],["other","Other"]].map(([k,l]) => `<option value="${k}" ${(e.trigger_category || "other") === k ? "selected" : ""}>${l}</option>`).join("")}
          </select>
        </div>
        <div class="form-field"><label>Duration (mins)</label><input type="number" name="duration_mins" min="0" value="${V.esc(e.duration_mins ?? 10)}" /></div>
        <div class="form-field"><label>Intensity Before (1–10)</label><input type="number" name="intensity_before" min="1" max="10" value="${V.esc(e.intensity_before ?? 6)}" required /></div>
        <div class="form-field"><label>Intensity After (1–10)</label><input type="number" name="intensity_after" min="1" max="10" value="${e.intensity_after != null ? V.esc(e.intensity_after) : ""}" placeholder="Optional" /></div>
        <div class="form-field full"><label>What happened?</label><input name="situation" value="${V.esc(e.situation || "")}" placeholder="Short description of the trigger…" required /></div>
        <div class="form-field"><label>Physical cues</label><input name="physical_cues" value="${V.esc(e.physical_cues || "")}" placeholder="Jaw clench, racing heart, heat…" /></div>
        <div class="form-field"><label>Coping strategy used</label><input name="coping_strategy" value="${V.esc(e.coping_strategy || "")}" placeholder="Box breathing, walk, music, pause…" /></div>
        <div class="form-field full"><label>Reflection / Notes</label><textarea name="notes" rows="2" placeholder="What helped or what would you do differently next time?">${V.esc(e.notes || "")}</textarea></div>
        <div class="form-field full" style="display:flex;flex-direction:row;justify-content:flex-end;gap:8px">
          <button type="button" class="btn btn-ghost btn-sm" id="ang-cancel">Cancel</button>
          <button type="submit" class="btn btn-primary btn-sm">${existing ? "Save Changes" : "Log Incident"}</button>
        </div>
      </form>`;
    openModal(existing ? "Edit Incident / Trigger" : "Log Incident / Trigger", html, false);
    document.getElementById("ang-cancel").onclick = closeModal;
    document.getElementById("anger-log-form").onsubmit = async (ev) => {
      ev.preventDefault();
      const f = formToObj(ev.target);
      await api(existing ? `/api/anger/${existing.id}` : "/api/anger", { method: existing ? "PUT" : "POST", body: JSON.stringify(f) });
      closeModal();
      toast(existing ? "Incident updated." : "Incident logged.");
      renderCurrentView();
    };
  }

  function bindHunterEvents() {
    const backBtn = document.getElementById("btn-hunter-back-dev");
    if (backBtn) backBtn.onclick = () => { state.view = "settings"; state.settingsTab = "developer"; renderCurrentView(); };
    const addBtn = document.getElementById("btn-hunter-add");
    if (addBtn) addBtn.onclick = () => openHunterLogModal();
    const saveStatus = document.getElementById("btn-hunter-save-status");
    if (saveStatus) saveStatus.onclick = async () => {
      const status = document.getElementById("hunter-status-sel").value;
      const note = document.getElementById("hunter-status-note").value;
      await api("/api/settings", { method: "PUT", body: JSON.stringify({ hunter_current_status: status, hunter_custom_note: note }) });
      state.meta.settings.hunter_current_status = status;
      state.meta.settings.hunter_custom_note = note;
      toast("Hunter status updated!");
    };
    const QUICK_MAP = {
      late: { activity: 'Claimed "5 minutes away"', category: "late", location: "Unknown (probably Taco Bell)", excuse: "Traffic / red lights", promised_mins: 5, actual_delay_mins: 32, actually_showed: false, lore_rating: 7, chaos_level: 4, status: 'Definitely "5 minutes away"' },
      spark: { activity: "Spark delivery shift chaos", category: "spark", location: "Walmart parking lot", excuse: "Waiting on a $7 order", promised_mins: 10, actual_delay_mins: 35, actually_showed: false, lore_rating: 7, chaos_level: 6, status: "Doing a Spark Run (Allegedly)" },
      electrician: { activity: "Electrician trade school session", category: "electrician", location: "Trade school lab", excuse: "Codebook was wrong", promised_mins: 5, actual_delay_mins: 20, actually_showed: true, lore_rating: 6, chaos_level: 5, status: "In Electrician School (Barely Awake)" },
      crashout: { activity: "Full crashout / rage freakout", category: "crashout", location: "Unknown blast zone", excuse: "Everybody else's fault", promised_mins: 0, actual_delay_mins: 0, actually_showed: true, lore_rating: 9, chaos_level: 9, status: "Full Crashout / Freakout Mode" },
      smoke: { activity: "Smoke sesh / completely baked", category: "smoke", location: "Couch HQ", excuse: "Forgot what day it was", promised_mins: 5, actual_delay_mins: 45, actually_showed: false, lore_rating: 8, chaos_level: 5, status: "Baked on the Couch" },
      party: { activity: "Drinks / party mode activated", category: "party", location: "Somewhere loud", excuse: "Just one drink bro", promised_mins: 10, actual_delay_mins: 40, actually_showed: true, lore_rating: 8, chaos_level: 8, status: "Drinks / Party Mode" },
      unhinged: { activity: "Unhinged side-quest lore moment", category: "unhinged", location: "Unknown", excuse: "Trust the process", promised_mins: 5, actual_delay_mins: 30, actually_showed: true, lore_rating: 10, chaos_level: 10, status: "Unhinged Side Quest" },
      showed_up: { activity: "Actually showed up!! (Historic Event)", category: "showed_up", location: "IRL", excuse: "No excuse needed", promised_mins: 5, actual_delay_mins: 5, actually_showed: true, lore_rating: 10, chaos_level: 1, status: "Actually On Time (HISTORIC EVENT)" },
    };
    document.querySelectorAll("[data-hunter-quick]").forEach((btn) => {
      btn.onclick = async () => {
        const qk = btn.dataset.hunterQuick;
        const p = QUICK_MAP[qk];
        if (!p) return;
        await api("/api/hunter", { method: "POST", body: JSON.stringify(p) });
        if (p.status) {
          await api("/api/settings", { method: "PUT", body: JSON.stringify({ hunter_current_status: p.status }) }).catch(() => {});
          state.meta.settings.hunter_current_status = p.status;
        }
        toast(`Logged: ${p.activity}`);
        renderCurrentView();
      };
    });
    document.querySelectorAll("[data-hunter-cat-filter]").forEach((btn) => {
      btn.onclick = () => {
        state.hunterCatFilter = btn.dataset.hunterCatFilter;
        const c = document.getElementById("content");
        if (c && state.lastData.hunter) {
          c.innerHTML = V.renderHunterTracker(state.lastData.hunter, state.meta.settings || {}, state);
          bindHunterEvents();
        }
      };
    });
    const slider = document.getElementById("hunter-eta-slider");
    if (slider) {
      slider.oninput = () => {
        const g = Number(slider.value || 5);
        state.hunterEtaInput = g;
        document.getElementById("hunter-eta-raw").textContent = String(g);
        const lo = Math.max(12, Math.round(g * 3.5 + 10));
        const hi = Math.max(25, Math.round(g * 5.2 + 22));
        document.getElementById("hunter-eta-result").textContent = `${lo}–${hi} minutes`;
      };
    }
    const EXCUSES = [
      '"Bro I\'m literally walking out the door right now" (still in sweatpants)',
      '"My phone died" (posted on Instagram 4 minutes ago)',
      '"Spark sent me 20 miles away for $9, I\'m raging"',
      '"The instructor blamed me for tripping the breaker again"',
      '"Just grabbing Taco Bell real quick, need anything?"',
      '"There was crazy traffic" (it\'s 9:45 PM on a Tuesday)',
      '"I swear I was only having one drink"',
      '"Bro I zoned out for 10 minutes" (been 3 hours)',
      '"Wait I thought we said 8?" (screenshot literally says 6)',
    ];
    const excBtn = document.getElementById("btn-hunter-excuse");
    if (excBtn) excBtn.onclick = () => {
      const out = document.getElementById("hunter-excuse-out");
      if (out) out.textContent = EXCUSES[Math.floor(Math.random() * EXCUSES.length)];
    };
    document.querySelectorAll("[data-hunter-del]").forEach((btn) => {
      btn.onclick = async () => {
        await api(`/api/hunter/${btn.dataset.hunterDel}`, { method: "DELETE" });
        toast("Sighting removed.");
        renderCurrentView();
      };
    });
  }

  function openHunterLogModal() {
    const today = new Date().toISOString().slice(0, 10);
    const nowTime = new Date().toTimeString().slice(0, 5);
    const html = `
      <form id="hunter-log-form" class="form-grid">
        <div class="form-field"><label>Date</label><input type="date" name="date" value="${today}" required /></div>
        <div class="form-field"><label>Time</label><input type="time" name="time" value="${nowTime}" /></div>
        <div class="form-field full"><label>What is Hunter doing / claiming?</label><input name="activity" required placeholder='e.g. "I am 5 minutes away", crashed out at Spark…' /></div>
        <div class="form-field"><label>Category</label>
          <select name="category">
            <option value="late">⏰ "5 Min Away" / Late</option>
            <option value="spark">⚡ Spark Shift</option>
            <option value="electrician">🔌 Electrician School</option>
            <option value="crashout">🤬 Crashout / Freakout</option>
            <option value="smoke">🌿 Smoke Sesh / Baked</option>
            <option value="party">🍺 Drinks / Party</option>
            <option value="unhinged">🤪 Unhinged Lore</option>
            <option value="showed_up">🏆 Showed Up (RARE)</option>
          </select>
        </div>
        <div class="form-field"><label>Chaos / Rage Level (1–10)</label><input type="number" name="chaos_level" min="1" max="10" value="5" /></div>
        <div class="form-field"><label>Alleged Location</label><input name="location" placeholder="Taco Bell, Walmart lot, lab, couch…" /></div>
        <div class="form-field"><label>Excuse Used</label><input name="excuse" placeholder="Red lights, phone died…" /></div>
        <div class="form-field"><label>Promised (mins)</label><input type="number" name="promised_mins" min="0" value="5" /></div>
        <div class="form-field"><label>Actual Delay (mins)</label><input type="number" name="actual_delay_mins" min="0" value="25" /></div>
        <div class="form-field"><label>Lore Rating (1–10)</label><input type="number" name="lore_rating" min="1" max="10" value="7" /></div>
        <div class="form-field" style="justify-content:center"><label class="checkbox-row"><input type="checkbox" name="actually_showed" /> Actually showed up</label></div>
        <div class="form-field full"><label>Field Notes</label><textarea name="notes" rows="2"></textarea></div>
        <div class="form-field full" style="display:flex;flex-direction:row;justify-content:flex-end;gap:8px">
          <button type="button" class="btn btn-ghost btn-sm" id="hl-cancel">Cancel</button>
          <button type="submit" class="btn btn-primary btn-sm">Log Sighting</button>
        </div>
      </form>`;
    openModal("Log Hunter Sighting", html, false);
    document.getElementById("hl-cancel").onclick = closeModal;
    document.getElementById("hunter-log-form").onsubmit = async (ev) => {
      ev.preventDefault();
      const f = formToObj(ev.target);
      f.actually_showed = Boolean(ev.target.actually_showed.checked);
      await api("/api/hunter", { method: "POST", body: JSON.stringify(f) });
      closeModal();
      toast("Hunter sighting logged!");
      renderCurrentView();
    };
  }

  async function openPersonalHubWindow(urlOverride = "") {
    const raw = (urlOverride || (state.meta.settings && state.meta.settings.personal_hub_url) || "https://hub.pizzahouse.games").trim();
    if (!/^https?:\/\//i.test(raw)) { toast("URL must start with https:// or http://", "err"); return; }
    const w = window.open(raw, "LifeLedgerPersonalHub", "noopener");
    if (!w) {
      try { await api("/api/open-personal-hub", { method: "POST", body: JSON.stringify({ url: raw }) }); } catch {}
    }
    toast(`Opening ${raw}`);
  }

  async function loadAndRenderShopping() {
    const q = state.shoppingListId ? `?list_id=${encodeURIComponent(state.shoppingListId)}` : "";
    const data = await api(`/api/shopping${q}`);
    state.lastData.shopping = data;
    if (!state.shoppingListId && data.lists && data.lists[0]) state.shoppingListId = data.lists[0].id;
    const content = document.getElementById("content");
    if (content) {
      content.innerHTML = V.renderShopping(data, state);
      bindShoppingEvents();
    }
  }

  function openShoppingItemModal(existing = null) {
    const d = state.lastData.shopping || { lists: [], aisles: [] };
    const it = existing || { list_id: state.shoppingListId || (d.lists[0]?.id || 1), name: "", quantity: 1, unit: "", aisle: "Other", store: "", est_price: "", priority: "normal", notes: "" };
    openModal(existing ? "Edit Shopping Item" : "Add Shopping Item", `
      <form id="shop-item-form" class="form-grid">
        <div class="field full"><label>Item Name</label><input name="name" required value="${esc(it.name)}" placeholder="e.g. Organic Whole Milk" /></div>
        <div class="field"><label>List</label><select name="list_id">${(d.lists || []).map((l) => `<option value="${l.id}" ${Number(l.id) === Number(it.list_id) ? "selected" : ""}>${esc(l.icon || "🛒")} ${esc(l.name)}</option>`).join("")}</select></div>
        <div class="field"><label>Aisle</label><select name="aisle">${(d.aisles || ["Other"]).map((a) => `<option ${a === it.aisle ? "selected" : ""}>${esc(a)}</option>`).join("")}</select></div>
        <div class="field"><label>Quantity</label><input type="number" step="0.01" min="0.01" name="quantity" value="${esc(it.quantity ?? 1)}" /></div>
        <div class="field"><label>Unit</label><input name="unit" value="${esc(it.unit || "")}" placeholder="gal, lb, pk, oz" /></div>
        <div class="field"><label>Est. Unit Price ($)</label><input type="number" step="0.01" min="0" name="est_price" value="${esc(it.est_price || "")}" /></div>
        <div class="field"><label>Store</label><input name="store" value="${esc(it.store || "")}" placeholder="e.g. Walmart, Costco" /></div>
        <div class="field"><label>Priority</label><select name="priority"><option value="normal" ${it.priority === "normal" ? "selected" : ""}>Normal</option><option value="high" ${it.priority === "high" ? "selected" : ""}>High</option><option value="low" ${it.priority === "low" ? "selected" : ""}>Low</option></select></div>
        <div class="field full"><label>Notes</label><textarea name="notes" rows="2">${esc(it.notes || "")}</textarea></div>
        <div class="field full" style="display:flex;justify-content:flex-end;gap:8px">
          <button type="button" class="btn btn-ghost" onclick="closeModal()">Cancel</button>
          <button type="submit" class="btn btn-primary">Save Item</button>
        </div>
      </form>
    `);
    document.getElementById("shop-item-form").onsubmit = async (e) => {
      e.preventDefault();
      const body = Object.fromEntries(new FormData(e.target).entries());
      body.smart_parse = false;
      if (existing) await api(`/api/shopping/items/${existing.id}`, { method: "PUT", body: JSON.stringify(body) });
      else await api("/api/shopping/items", { method: "POST", body: JSON.stringify(body) });
      closeModal();
      toast(existing ? "Item updated!" : "Item added!");
      await loadAndRenderShopping();
    };
  }

  function bindShoppingEvents() {
    document.querySelectorAll("[data-shop-list]").forEach((b) => {
      b.onclick = () => { state.shoppingListId = Number(b.dataset.shopList); loadAndRenderShopping(); };
    });
    const newListBtn = document.getElementById("btn-shop-new-list");
    if (newListBtn) newListBtn.onclick = () => {
      openModal("New Shopping List", `
        <form id="shop-newlist-form" class="form-grid">
          <div class="field full"><label>List Name</label><input name="name" required placeholder="e.g. Costco Run, Hardware Store" /></div>
          <div class="field"><label>Icon</label><input name="icon" value="🛒" maxlength="4" /></div>
          <div class="field"><label>Default Store</label><input name="store" placeholder="e.g. Costco" /></div>
          <div class="field full" style="display:flex;justify-content:flex-end;gap:8px">
            <button type="button" class="btn btn-ghost" onclick="closeModal()">Cancel</button>
            <button type="submit" class="btn btn-primary">Create List</button>
          </div>
        </form>
      `);
      document.getElementById("shop-newlist-form").onsubmit = async (e) => {
        e.preventDefault();
        const body = Object.fromEntries(new FormData(e.target).entries());
        const res = await api("/api/shopping/lists", { method: "POST", body: JSON.stringify(body) });
        state.shoppingListId = res.id;
        closeModal();
        toast("Shopping list created!");
        await loadAndRenderShopping();
      };
    };
    const qForm = document.getElementById("shop-quick-form");
    if (qForm) qForm.onsubmit = async (e) => {
      e.preventDefault();
      const inp = document.getElementById("shop-quick-input");
      const priceEl = document.getElementById("shop-quick-price");
      const nm = (inp.value || "").trim();
      if (!nm) return;
      await api("/api/shopping/items", { method: "POST", body: JSON.stringify({ list_id: state.shoppingListId, name: nm, est_price: priceEl ? Number(priceEl.value || 0) : 0, smart_parse: true }) });
      inp.value = "";
      if (priceEl) priceEl.value = "";
      toast("Added to list!");
      await loadAndRenderShopping();
      document.getElementById("shop-quick-input")?.focus();
    };
    const addModalBtn = document.getElementById("btn-shop-add-modal");
    if (addModalBtn) addModalBtn.onclick = () => openShoppingItemModal(null);
    const searchEl = document.getElementById("shop-search-input");
    if (searchEl) searchEl.oninput = () => {
      state.shoppingSearch = searchEl.value;
      const pos = searchEl.selectionStart || searchEl.value.length;
      const content = document.getElementById("content");
      content.innerHTML = V.renderShopping(state.lastData.shopping, state);
      bindShoppingEvents();
      const nxt = document.getElementById("shop-search-input");
      if (nxt) { nxt.focus(); try { nxt.setSelectionRange(pos, pos); } catch {} }
    };
    document.querySelectorAll("[data-shop-toggle]").forEach((cb) => {
      cb.onchange = async () => { await api(`/api/shopping/items/${cb.dataset.shopToggle}/toggle`, { method: "POST", body: "{}" }); await loadAndRenderShopping(); };
    });
    document.querySelectorAll("[data-shop-del]").forEach((b) => {
      b.onclick = async () => { await api(`/api/shopping/items/${b.dataset.shopDel}`, { method: "DELETE" }); toast("Removed item."); await loadAndRenderShopping(); };
    });
    document.querySelectorAll("[data-shop-edit]").forEach((b) => {
      b.onclick = () => { const it = (state.lastData.shopping?.items || []).find((x) => String(x.id) === b.dataset.shopEdit); if (it) openShoppingItemModal(it); };
    });
    document.querySelectorAll("[data-shop-rem]").forEach((b) => {
      b.onclick = async () => { await api(`/api/shopping/items/${b.dataset.shopRem}/to-reminder`, { method: "POST", body: "{}" }); toast("Sent to Reminders ☑"); };
    });
    document.querySelectorAll("[data-shop-note]").forEach((b) => {
      b.onclick = async () => { await api(`/api/shopping/items/${b.dataset.shopNote}/to-note`, { method: "POST", body: "{}" }); toast("Saved to Notes ✎"); };
    });
    const clrBtn = document.getElementById("btn-shop-clear");
    if (clrBtn) clrBtn.onclick = async () => {
      if (!confirm("Remove all checked items from this list?")) return;
      const res = await api(`/api/shopping/lists/${state.shoppingListId}/clear-checked`, { method: "POST", body: "{}" });
      toast(`Cleared ${res.deleted || 0} checked item(s).`);
      await loadAndRenderShopping();
    };
    const delListBtn = document.getElementById("btn-shop-del-list");
    if (delListBtn) delListBtn.onclick = async () => {
      if (!confirm("Delete this shopping list and all its items?")) return;
      await api(`/api/shopping/lists/${delListBtn.dataset.listId}`, { method: "DELETE" });
      state.shoppingListId = null;
      toast("Deleted list.");
      await loadAndRenderShopping();
    };
    const chkBtn = document.getElementById("btn-shop-checkout");
    if (chkBtn) chkBtn.onclick = () => {
      const d = state.lastData.shopping || { lists: [], accounts: [], items: [] };
      const lst = d.lists.find((l) => Number(l.id) === Number(state.shoppingListId)) || d.lists[0];
      const est = lst ? Number(lst.est_checked_total || 0) : 0;
      openModal("💳 Log Checked Items → Expense", `
        <form id="shop-checkout-form" class="form-grid">
          <div class="field"><label>Total Amount ($)</label><input type="number" step="0.01" min="0.01" name="amount" required value="${est > 0 ? est.toFixed(2) : ""}" placeholder="0.00" /></div>
          <div class="field"><label>Date</label><input type="date" name="date" value="${d.today || ""}" required /></div>
          <div class="field"><label>Store / Merchant</label><input name="merchant" value="${esc(lst?.store || lst?.name || "Groceries")}" required /></div>
          <div class="field"><label>Category</label><input name="category" value="Groceries" /></div>
          <div class="field full"><label>Account</label><select name="account_id"><option value="">— No account —</option>${(d.accounts || []).map((a) => `<option value="${a.id}">${esc(a.name)} (${V.money(a.balance)})</option>`).join("")}</select></div>
          <div class="field full"><label style="display:flex;align-items:center;gap:8px;cursor:pointer"><input type="checkbox" name="clear_checked" checked /> Clear checked items after logging expense</label></div>
          <div class="field full" style="display:flex;justify-content:flex-end;gap:8px">
            <button type="button" class="btn btn-ghost" onclick="closeModal()">Cancel</button>
            <button type="submit" class="btn btn-primary">Log Expense</button>
          </div>
        </form>
      `);
      document.getElementById("shop-checkout-form").onsubmit = async (e) => {
        e.preventDefault();
        const body = Object.fromEntries(new FormData(e.target).entries());
        body.clear_checked = Boolean(e.target.clear_checked.checked);
        const res = await api(`/api/shopping/lists/${state.shoppingListId}/checkout`, { method: "POST", body: JSON.stringify(body) });
        closeModal();
        toast(`Logged ${V.money(res.amount)} expense! (${res.cleared} checked cleared)`);
        await loadAndRenderShopping();
      };
    };
  }

  /* =====================================================
   * v3.8.0: Everything Tab, People & Course Preset Managers
   * ===================================================== */
  function bindEverythingEvents() {
    const inp = document.getElementById("ev-desk-search");
    if (inp) {
      inp.oninput = () => {
        state.everythingSearch = inp.value;
        const pos = inp.selectionStart || inp.value.length;
        const data = state.lastData.everything;
        if (!data) return;
        document.getElementById("content").innerHTML = V.renderEverything(data, state);
        bindEverythingEvents();
        const next = document.getElementById("ev-desk-search");
        if (next) { next.focus(); try { next.setSelectionRange(pos, pos); } catch {} }
      };
    }
    const clr = document.getElementById("btn-ev-clear-search");
    if (clr) {
      clr.onclick = () => {
        state.everythingSearch = "";
        const data = state.lastData.everything;
        if (data) { document.getElementById("content").innerHTML = V.renderEverything(data, state); bindEverythingEvents(); }
      };
    }
    const prt = document.getElementById("btn-ev-print-desk");
    if (prt) prt.onclick = () => window.print();
    document.querySelectorAll("[data-ev-desk-jump]").forEach((b) => {
      b.onclick = () => {
        const el = document.getElementById(b.dataset.evDeskJump);
        if (el) el.scrollIntoView({ behavior: "smooth", block: "start" });
      };
    });
  }

  async function openPeopleManagerModal(defaultSport = "disc_golf") {
    const res = await api("/api/people").catch(() => ({ people: [] }));
    const people = res.people || [];
    const html = `
      <div class="muted mb-12" style="font-size:12.5px">Save teammates, friends, or running buddies once — tap them as presets inside Disc Golf rounds and Running logs.</div>
      <div style="display:flex;flex-direction:column;gap:6px;max-height:240px;overflow-y:auto;margin-bottom:14px">
        ${people.length ? people.map((p) => `
          <div style="display:flex;justify-content:space-between;align-items:center;padding:8px 10px;border:1px solid var(--border);border-radius:10px;background:var(--bg-elevated)">
            <div>
              <strong><span style="display:inline-block;width:9px;height:9px;border-radius:50%;background:${V.esc(p.color_hex || "#3b82f6")};margin-right:6px"></span>${V.esc(p.name)}</strong>
              ${p.is_me ? `<span class="badge badge-green" style="margin-left:6px;font-size:9px">Me</span>` : ""}
              <div class="muted" style="font-size:11.5px">${p.nickname ? V.esc(p.nickname) + " • " : ""}${(p.sports || []).map((s) => s === "disc_golf" ? "🥏 Disc Golf" : s === "running" ? "🏃 Running" : s).join(" • ")}</div>
            </div>
            <button type="button" class="link-btn danger" data-del-ppl-id="${p.id}">Delete</button>
          </div>`).join("") : `<div class="empty-state" style="padding:14px">No people saved yet — add one below!</div>`}
      </div>
      <form id="desk-add-person-form" class="form-grid">
        <div class="form-field"><label>Name</label><input name="name" required placeholder="e.g. Alex" /></div>
        <div class="form-field"><label>Nickname (optional)</label><input name="nickname" placeholder="e.g. Lefty" /></div>
        <div class="form-field"><label>Tag Color</label><input type="color" name="color_hex" value="#3b82f6" /></div>
        <div class="form-field" style="display:flex;align-items:center;gap:14px;padding-top:18px">
          <label class="checkbox-row"><input type="checkbox" name="sp_dg" ${defaultSport === "disc_golf" ? "checked" : ""} /> 🥏 DG</label>
          <label class="checkbox-row"><input type="checkbox" name="sp_run" ${defaultSport === "running" ? "checked" : ""} /> 🏃 Run</label>
          <label class="checkbox-row"><input type="checkbox" name="is_me" /> Me</label>
        </div>
        <div class="modal-actions full">
          <button type="button" class="btn btn-ghost" onclick="document.getElementById('modal-backdrop').classList.add('hidden')">Done</button>
          <button type="submit" class="btn btn-primary">+ Save Person</button>
        </div>
      </form>
    `;
    openModal("👥 People & Teammate Presets", html, true, { skipAutoMode: true });
    document.querySelectorAll("[data-del-ppl-id]").forEach((b) => {
      b.onclick = async () => {
        await api(`/api/people/${b.dataset.delPplId}`, { method: "DELETE" });
        toast("Person deleted");
        await openPeopleManagerModal(defaultSport);
        renderCurrentView();
      };
    });
    document.getElementById("desk-add-person-form").onsubmit = async (e) => {
      e.preventDefault();
      const f = e.target;
      const sports = [];
      if (f.sp_dg.checked) sports.push("disc_golf");
      if (f.sp_run.checked) sports.push("running");
      await api("/api/people", {
        method: "POST",
        body: JSON.stringify({
          name: f.name.value.trim(),
          nickname: f.nickname.value.trim(),
          color_hex: f.color_hex.value || "#3b82f6",
          is_me: f.is_me.checked,
          sports: sports.length ? sports : ["disc_golf", "running"],
        }),
      });
      toast(`Saved ${f.name.value.trim()}!`);
      await openPeopleManagerModal(defaultSport);
      renderCurrentView();
    };
  }

  async function openCourseManagerModal() {
    const res = await api("/api/disc-golf/courses").catch(() => ({ courses: [] }));
    const courses = res.courses || [];
    const html = `
      <div class="muted mb-12" style="font-size:12.5px">Save Disc Golf course presets once — tap a course pill while logging a round to auto-fill holes, layout, and custom pars!</div>
      <div style="display:flex;flex-direction:column;gap:6px;max-height:240px;overflow-y:auto;margin-bottom:14px">
        ${courses.length ? courses.map((c) => `
          <div style="display:flex;justify-content:space-between;align-items:center;padding:8px 10px;border:1px solid var(--border);border-radius:10px;background:var(--bg-elevated)">
            <div>
              <strong>${V.esc(c.name)}</strong>
              <div class="muted" style="font-size:11.5px">${V.esc(c.layout || "Main 18")} • ${c.holes_count || 18} holes • Par ${c.course_par || 54}${c.location ? ` • ${V.esc(c.location)}` : ""}</div>
            </div>
            <button type="button" class="link-btn danger" data-del-crs-id="${c.id}">Delete</button>
          </div>`).join("") : `<div class="empty-state" style="padding:14px">No course presets saved yet — add one below!</div>`}
      </div>
      <form id="desk-add-course-form" class="form-grid">
        <div class="form-field"><label>Course Name</label><input name="name" required placeholder="e.g. Jackson Park" /></div>
        <div class="form-field"><label>Layout</label><input name="layout" value="Main 18" /></div>
        <div class="form-field"><label>Holes</label><input type="number" min="1" max="36" name="holes_count" value="18" /></div>
        <div class="form-field"><label>Course Par</label><input type="number" name="course_par" value="54" /></div>
        <div class="form-field"><label>Location (optional)</label><input name="location" placeholder="City / Park" /></div>
        <div class="form-field"><label>Custom Hole Pars (comma-sep)</label><input name="hole_pars" placeholder="3,3,4,3,3,..." /></div>
        <div class="modal-actions full">
          <button type="button" class="btn btn-ghost" onclick="document.getElementById('modal-backdrop').classList.add('hidden')">Done</button>
          <button type="submit" class="btn btn-primary">+ Save Course</button>
        </div>
      </form>
    `;
    openModal("📍 Disc Golf Course Presets", html, true, { skipAutoMode: true });
    document.querySelectorAll("[data-del-crs-id]").forEach((b) => {
      b.onclick = async () => {
        await api(`/api/disc-golf/courses/${b.dataset.delCrsId}`, { method: "DELETE" });
        toast("Course preset deleted");
        await openCourseManagerModal();
        renderCurrentView();
      };
    });
    document.getElementById("desk-add-course-form").onsubmit = async (e) => {
      e.preventDefault();
      const f = e.target;
      const hc = Number(f.holes_count.value || 18);
      const hpStr = f.hole_pars.value.trim();
      const parsed = hpStr ? hpStr.split(",").map((x) => parseInt(x.trim(), 10)).filter((n) => n > 0) : [];
      await api("/api/disc-golf/courses", {
        method: "POST",
        body: JSON.stringify({
          name: f.name.value.trim(),
          layout: f.layout.value.trim() || "Main 18",
          holes_count: hc,
          course_par: parsed.length ? parsed.reduce((a, b) => a + b, 0) : Number(f.course_par.value || hc * 3),
          hole_pars: parsed.join(","),
          location: f.location.value.trim(),
        }),
      });
      toast(`Saved course "${f.name.value.trim()}"!`);
      await openCourseManagerModal();
      renderCurrentView();
    };
  }

  function rerenderSettingsCached() {
    if (state.view !== "settings") return;
    const cached = state.lastData.settingsBundle;
    if (cached) {
      renderSettingsPreserveScroll(V.renderSettings(cached.settings, cached.rules, cached.budgets, state.meta.categories, cached.logs, cached.diag, state, cached.categoryObjs || []));
      bindSettingsEvents();
      bindDirectContentButtons();
    }
  }

  async function loadTellerState({ rerender = false } = {}) {
    try {
      const [pc, pEnrRes, tc, enrRes, accRes] = await Promise.all([
        api("/api/plaid/config").catch(() => null),
        api("/api/plaid/enrollments").catch(() => null),
        api("/api/teller/config").catch(() => null),
        api("/api/teller/enrollments").catch(() => null),
        (!state.accounts || !state.accounts.length) ? api("/api/accounts").catch(() => null) : Promise.resolve(null),
      ]);
      if (pc) state.lastData.plaidConfig = pc;
      if (pEnrRes) state.lastData.plaidEnrollments = pEnrRes.enrollments || [];
      if (tc) state.lastData.tellerConfig = tc;
      if (enrRes) state.lastData.tellerEnrollments = enrRes.enrollments || [];
      if (accRes && Array.isArray(accRes.accounts)) state.accounts = accRes.accounts;
      if (rerender && state.view === "settings" && state.settingsTab === "bank_sync" && state.lastData.settingsBundle) {
        rerenderSettingsCached();
      }
    } catch {}
  }

  function _loadPlaidLinkScript() {
    if (window.Plaid) return Promise.resolve(window.Plaid);
    return new Promise((resolve, reject) => {
      const ex = document.getElementById("ll-plaid-link-js");
      if (ex) { ex.addEventListener("load", () => resolve(window.Plaid)); ex.addEventListener("error", () => reject(new Error("Could not load Plaid Link from cdn.plaid.com."))); return; }
      const s = document.createElement("script");
      s.id = "ll-plaid-link-js"; s.src = "https://cdn.plaid.com/link/v2/stable/link-initialize.js"; s.async = true;
      s.onload = () => window.Plaid ? resolve(window.Plaid) : reject(new Error("Plaid Link failed to initialize."));
      s.onerror = () => reject(new Error("Could not load Plaid Link widget from cdn.plaid.com (try Paste Access Token)."));
      document.head.appendChild(s);
    });
  }

  function _loadTellerConnectScript() {
    if (window.TellerConnect) return Promise.resolve(window.TellerConnect);
    return new Promise((resolve, reject) => {
      const existing = document.getElementById("ll-teller-connect-js");
      if (existing) {
        existing.addEventListener("load", () => resolve(window.TellerConnect));
        existing.addEventListener("error", () => reject(new Error("Could not load Teller Connect widget from cdn.teller.io.")));
        return;
      }
      const s = document.createElement("script");
      s.id = "ll-teller-connect-js";
      s.src = "https://cdn.teller.io/connect/connect.js";
      s.async = true;
      s.onload = () => window.TellerConnect ? resolve(window.TellerConnect) : reject(new Error("TellerConnect did not initialize."));
      s.onerror = () => reject(new Error("Could not load https://cdn.teller.io/connect/connect.js (offline or blocked). Use Paste Token instead."));
      document.head.appendChild(s);
    });
  }

  function openManualTellerTokenModal() {
    const html = `
      <form id="teller-manual-form" class="form-grid">
        <div class="form-field full">
          <div class="muted" style="font-size:12px;line-height:1.45">Paste a Teller <code>access_token</code> (e.g. from Teller sandbox/dev dashboard or if the Connect CDN script is blocked offline). It is stored strictly locally and never synced to the server.</div>
        </div>
        <div class="form-field full">
          <label>Institution Name (optional)</label>
          <input type="text" name="institution_name" placeholder="e.g. Chase, Local Credit Union" />
        </div>
        <div class="form-field full">
          <label>Teller access_token</label>
          <input type="password" name="access_token" required placeholder="token_xxxxxxxxxxxxx" autocomplete="off" />
        </div>
        <div class="form-field full" style="display:flex;justify-content:flex-end;gap:8px;margin-top:6px">
          <button type="button" class="btn btn-ghost btn-sm" id="btn-cancel-mt">Cancel</button>
          <button type="submit" class="btn btn-primary btn-sm">Link Institution</button>
        </div>
      </form>
    `;
    openModal("Paste Teller Access Token", html);
    const cBtn = document.getElementById("btn-cancel-mt");
    if (cBtn) cBtn.onclick = closeModal;
    const form = document.getElementById("teller-manual-form");
    if (form) {
      form.onsubmit = async (e) => {
        e.preventDefault();
        try {
          const f = formToObj(form);
          const res = await api("/api/teller/enrollments", { method: "POST", body: JSON.stringify(f) });
          closeModal();
          toast(`Linked ${res.institution_name} (${(res.accounts || []).length} account(s) found)!`);
          await loadTellerState({ rerender: true });
        } catch (err) { toast(err.message, true); }
      };
    }
  }

  async function openLinkTransferModal(txId) {
    try {
      const src = (state.lastData.transactions || []).find((t) => Number(t.id) === Number(txId));
      const res = await api(`/api/transactions/${txId}/link-candidates`);
      const cands = res.candidates || [];
      const html = `
        <div style="display:flex;flex-direction:column;gap:10px">
          ${src ? `<div class="card" style="padding:10px 12px;background:var(--surface-2);font-size:12.5px"><strong>Selected:</strong> ${esc(src.date)} • ${esc(src.account_name || "Account")} • ${esc(src.description)} • <strong>${money(src.amount)}</strong> (${esc(src.type)})</div>` : ""}
          ${cands.length ? cands.map((c) => `
            <div class="list-row" style="gap:10px">
              <div style="min-width:0">
                <div class="list-title">${esc(c.description)} ${c.exact_match ? `<span class="badge badge-green" style="font-size:9px">Exact Match</span>` : ""}</div>
                <div class="list-sub">${esc(c.date)} • ${esc(c.account_name || "Account")} • ${esc(c.type)}${c.day_diff != null ? ` • ${c.day_diff}d apart` : ""}</div>
              </div>
              <div style="display:flex;align-items:center;gap:8px;flex-shrink:0">
                <strong class="num">${money(c.amount)}</strong>
                <button type="button" class="btn btn-primary btn-sm" data-confirm-link="${c.id}">Link Pair</button>
              </div>
            </div>`).join("") : `<div class="muted" style="font-size:12.5px;padding:12px 0">No matching unlinked transactions found in other accounts within ±10 days.</div>`}
        </div>
      `;
      openModal("⇄ Link Transfer / Credit Card Payment", html);
      document.querySelectorAll("[data-confirm-link]").forEach((btn) => {
        btn.onclick = async () => {
          try {
            await api("/api/transactions/link-transfer", { method: "POST", body: JSON.stringify({ id_a: txId, id_b: Number(btn.dataset.confirmLink) }) });
            closeModal();
            toast("Transactions linked as transfer (excluded from income/spending totals).");
            renderCurrentView();
          } catch (err) { toast(err.message, true); }
        };
      });
    } catch (err) { toast(err.message, true); }
  }

  async function maybePushTellerSyncChanges() {
    if (!state.sync || !state.sync.config || !state.sync.config.has_token) return;
    if (!window.PulseSyncCrypto || !window.PulseSyncCrypto.isUnlocked()) return;
    try {
      await runSmartSync({ silent: true });
      await api("/api/teller/ack-push", { method: "POST", body: "{}" }).catch(() => {});
    } catch {}
  }

  function openEditTellerBankModal(enrId) {
    const enrs = state.lastData.tellerEnrollments || [];
    const enr = enrs.find((x) => Number(x.id) === Number(enrId));
    if (!enr) return;
    const localAccs = state.accounts || [];
    const accs = enr.accounts || [];
    const unmapped = accs.filter((a) => !a.local_account_id).length;
    const html = `
      <form id="teller-edit-enr-form" class="form-grid">
        <div class="form-field full">
          <label>Bank Display Name</label>
          <input type="text" name="institution_name" value="${esc(enr.institution_name || "")}" required />
        </div>
        <div class="form-field full">
          <label>Linked Accounts (${accs.length})</label>
          <div style="display:flex;flex-direction:column;gap:8px;max-height:240px;overflow:auto;padding-right:4px">
            ${accs.map((a) => `
              <div class="card" style="padding:9px 11px;background:var(--surface-2);display:flex;flex-direction:column;gap:6px">
                <div style="display:flex;justify-content:space-between;align-items:center;gap:8px">
                  <label class="checkbox-row" style="margin:0"><input type="checkbox" data-mod-ta-tog="${a.id}" ${a.sync_enabled ? "checked" : ""} /> <strong>${esc(a.name)}</strong> ${a.last_four ? `<span class="muted">••••${esc(a.last_four)}</span>` : ""}</label>
                  <span class="muted" style="font-size:11px">${esc(a.type || "")}</span>
                </div>
                <div style="display:flex;gap:6px;align-items:center;flex-wrap:wrap">
                  <select data-mod-ta-map="${a.id}" style="flex:1;min-width:160px;font-size:12px;padding:4px 6px">
                    <option value="">— Not linked to a local account —</option>
                    ${localAccs.map((la) => `<option value="${la.id}" ${String(a.local_account_id) === String(la.id) ? "selected" : ""}>${esc(la.name)} (${esc(la.type)})</option>`).join("")}
                  </select>
                  ${!a.local_account_id ? `<button type="button" class="btn btn-ghost btn-sm" data-mod-ta-create="${a.id}">+ Auto-Create</button>` : ""}
                </div>
              </div>`).join("") || `<div class="muted" style="font-size:12px">No accounts found.</div>`}
          </div>
          ${unmapped ? `<button type="button" class="btn btn-ghost btn-sm" id="btn-mod-ta-create-all" style="margin-top:6px">+ Add All ${unmapped} Missing Local Account(s)</button>` : ""}
        </div>
        <div class="form-field full">
          <details>
            <summary style="cursor:pointer;font-size:12px;color:var(--text-secondary)">Reconnect / Replace Token (if bank asked for 2FA)</summary>
            <div style="margin-top:8px">
              <input type="password" name="access_token" placeholder="Paste new token_… (leave blank to keep existing)" autocomplete="off" style="width:100%" />
            </div>
          </details>
        </div>
        <div class="form-field full" style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;margin-top:8px">
          <div style="display:flex;gap:6px">
            <button type="button" class="btn btn-danger btn-sm" id="btn-mod-ta-del">Disconnect Bank</button>
            <button type="button" class="btn btn-ghost btn-sm" id="btn-mod-ta-sync-bal">↻ Sync w/ Balances</button>
          </div>
          <button type="submit" class="btn btn-primary btn-sm">Save Bank</button>
        </div>
      </form>
    `;
    openModal(`Edit ${enr.institution_name}`, html, true);
    const refreshModal = async () => {
      const accRes = await api("/api/accounts").catch(() => null);
      if (accRes && Array.isArray(accRes.accounts)) state.accounts = accRes.accounts;
      await loadTellerState({ rerender: true });
      openEditTellerBankModal(enrId);
    };
    document.querySelectorAll("[data-mod-ta-tog]").forEach((cb) => {
      cb.onchange = async () => { await api(`/api/teller/accounts/${cb.dataset.modTaTog}`, { method: "PUT", body: JSON.stringify({ sync_enabled: cb.checked }) }); await loadTellerState({ rerender: true }); };
    });
    document.querySelectorAll("[data-mod-ta-map]").forEach((sel) => {
      sel.onchange = async () => { await api(`/api/teller/accounts/${sel.dataset.modTaMap}`, { method: "PUT", body: JSON.stringify({ local_account_id: sel.value ? Number(sel.value) : null }) }); await loadTellerState({ rerender: true }); toast("Account linked!"); };
    });
    document.querySelectorAll("[data-mod-ta-create]").forEach((btn) => {
      btn.onclick = async () => { await api(`/api/teller/accounts/${btn.dataset.modTaCreate}`, { method: "PUT", body: JSON.stringify({ create_local: true }) }); toast("Local account created & linked!"); await refreshModal(); };
    });
    const allBtn = document.getElementById("btn-mod-ta-create-all");
    if (allBtn) allBtn.onclick = async () => { await api(`/api/teller/enrollments/${enrId}/create-missing-locals`, { method: "POST", body: "{}" }); toast("Created all missing accounts!"); await refreshModal(); };
    const balBtn = document.getElementById("btn-mod-ta-sync-bal");
    if (balBtn) balBtn.onclick = async () => {
      balBtn.disabled = true;
      try {
        const res = await api("/api/teller/sync", { method: "POST", body: JSON.stringify({ enrollment_id: enrId, refresh_balances: true }) });
        toast(`Synced +${res.imported || 0} new, ${res.updated || 0} posted (balances refreshed).`);
        closeModal();
        await loadTellerState({ rerender: true });
        if (res.sync_needed) await maybePushTellerSyncChanges();
      } catch (err) { toast(err.message, true); }
      finally { balBtn.disabled = false; }
    };
    const delBtn = document.getElementById("btn-mod-ta-del");
    if (delBtn) delBtn.onclick = async () => {
      if (!confirm(`Disconnect "${enr.institution_name}"? Previously imported transactions stay safe.`)) return;
      await api(`/api/teller/enrollments/${enrId}`, { method: "DELETE" });
      closeModal(); toast(`Disconnected ${enr.institution_name}.`); await loadTellerState({ rerender: true });
    };
    const frm = document.getElementById("teller-edit-enr-form");
    if (frm) frm.onsubmit = async (e) => {
      e.preventDefault();
      try {
        const body = { institution_name: frm.institution_name.value.trim() };
        if (frm.access_token && frm.access_token.value.trim()) body.access_token = frm.access_token.value.trim();
        await api(`/api/teller/enrollments/${enrId}`, { method: "PUT", body: JSON.stringify(body) });
        closeModal(); toast("Bank updated!"); await loadTellerState({ rerender: true });
      } catch (err) { toast(err.message, true); }
    };
  }

  function bindTellerSettingsEvents() {
    // Primary Plaid Free-Tier Bank Sync handlers
    const pForm = document.getElementById("plaid-config-form");
    const pSyncChk = document.getElementById("chk-plaid-sync-e2ee");
    if (pSyncChk) {
      pSyncChk.onchange = async () => {
        const val = pSyncChk.checked ? "true" : "false";
        try {
          await api("/api/settings", { method: "PUT", body: JSON.stringify({ plaid_sync_keys_e2ee: val }) });
          state.meta.settings = { ...(state.meta.settings || {}), plaid_sync_keys_e2ee: val };
          if (state.lastData.settingsBundle) state.lastData.settingsBundle.settings = { ...(state.lastData.settingsBundle.settings || {}), plaid_sync_keys_e2ee: val };
          toast(pSyncChk.checked ? "E2EE Plaid key & bank sync enabled! (Encrypted client-side)" : "Plaid E2EE sync turned OFF — keys stay strictly local.");
        } catch (err) { toast(err.message, true); }
      };
    }
    if (pForm) {
      pForm.querySelectorAll('input[name="plaid_mode"]').forEach((r) => {
        r.onchange = () => {
          const isProxy = r.value === "proxy" && r.checked;
          ["plaid-direct-cid", "plaid-direct-sec", "plaid-direct-env"].forEach((id) => { const el = document.getElementById(id); if (el) el.style.display = isProxy ? "none" : ""; });
          const pu = document.getElementById("plaid-proxy-url"); if (pu) pu.style.display = isProxy ? "" : "none";
        };
      });
      pForm.onsubmit = async (e) => {
        e.preventDefault();
        const els = pForm.elements;
        const payload = {
          mode: els.plaid_mode?.value || "direct",
          direct_client_id: els.direct_client_id?.value || "",
          direct_env: els.direct_env?.value || "production",
          proxy_server_url: els.proxy_server_url?.value || "",
        };
        if (els.direct_secret && els.direct_secret.value.trim()) payload.direct_secret = els.direct_secret.value.trim();
        try {
          state.lastData.plaidConfig = await api("/api/plaid/config", { method: "PUT", body: JSON.stringify(payload) });
          toast("Plaid Bank Sync settings saved locally!");
          rerenderSettingsCached();
        } catch (err) { toast(err.message, true); }
      };
    }
    const pTest = document.getElementById("btn-plaid-test");
    if (pTest) {
      pTest.onclick = async () => {
        pTest.disabled = true;
        try {
          const r = await api("/api/plaid/test-connection", { method: "POST", body: "{}" });
          toast(r.ok ? (r.message || "Plaid ready!") : (r.error || "Plaid check failed."), !r.ok);
        } catch (err) { toast(err.message, true); }
        finally { pTest.disabled = false; }
      };
    }
    const pQuickProxy = document.getElementById("btn-plaid-use-proxy-quick");
    if (pQuickProxy) {
      pQuickProxy.onclick = async () => {
        pQuickProxy.disabled = true;
        try {
          state.lastData.plaidConfig = await api("/api/plaid/config", { method: "PUT", body: JSON.stringify({ mode: "proxy" }) });
          const r = await api("/api/plaid/test-connection", { method: "POST", body: "{}" }).catch((e) => ({ ok: false, error: e.message }));
          toast(r.ok ? "Connected to Plaid Easy Proxy! Click ＋ Add a Bank." : (r.error || "Switched to Easy Proxy — ask server admin to enable Plaid."), !r.ok);
          rerenderSettingsCached();
        } catch (err) { toast(err.message, true); }
        finally { pQuickProxy.disabled = false; }
      };
    }
    const pConn = document.getElementById("btn-plaid-connect");
    if (pConn) {
      pConn.onclick = async () => {
        pConn.disabled = true;
        try {
          const ltRes = await api("/api/plaid/link-token", { method: "POST", body: "{}" });
          if (!ltRes.ok || !ltRes.link_token) throw new Error(ltRes.error || "Could not create Plaid link_token.");
          const Plaid = await _loadPlaidLinkScript();
          const handler = Plaid.create({
            token: ltRes.link_token,
            onSuccess: async (public_token, metadata) => {
              try {
                const inst = (metadata && metadata.institution && metadata.institution.name) || "Connected Bank";
                const res = await api("/api/plaid/enrollments", { method: "POST", body: JSON.stringify({ public_token, institution_name: inst }) });
                if (!res.ok) throw new Error(res.error || "Failed to save bank link.");
                toast(`Connected ${res.institution_name} (${(res.accounts || []).length} account(s) found)!`);
                await loadTellerState({ rerender: true });
              } catch (err) { toast(err.message, true); }
            },
            onExit: () => {},
          });
          handler.open();
        } catch (err) { toast(err.message, true); }
        finally { pConn.disabled = false; }
      };
    }
    const pMan = document.getElementById("btn-plaid-manual-token");
    if (pMan) {
      pMan.onclick = () => {
        openModal("Paste Plaid Access Token", `<form id="plaid-man-form" class="form-grid"><div class="form-field full"><label>Institution Name</label><input name="institution_name" required placeholder="Chase, Capital One..." /></div><div class="form-field full"><label>Plaid access_token</label><input name="access_token" required placeholder="access-production-..." /></div><div class="modal-actions full"><button type="submit" class="btn btn-primary btn-sm">Link Bank</button></div></form>`);
        document.getElementById("plaid-man-form").onsubmit = async (e) => {
          e.preventDefault();
          const f = formToObj(e.target);
          try {
            const res = await api("/api/plaid/enrollments", { method: "POST", body: JSON.stringify(f) });
            if (!res.ok) throw new Error(res.error || "Failed.");
            closeModal(); toast(`Linked ${res.institution_name}!`); await loadTellerState({ rerender: true });
          } catch (err) { toast(err.message, true); }
        };
      };
    }
    const doPlaidSync = async (btn, extra = {}) => {
      if (btn) btn.disabled = true;
      try {
        const res = await api("/api/plaid/sync", { method: "POST", body: JSON.stringify(extra) });
        if ((res.errors || []).length && !res.sync_needed) toast(res.errors[0].error || "Plaid sync error.", true);
        else {
          const prot = Number(res.skipped_protected || 0);
          const bl = Number(res.balance_locked_skipped || 0);
          const extra = [prot ? `${prot} protected skipped` : "", bl ? `${bl} locked balance(s) preserved` : ""].filter(Boolean).join(", ");
          toast(`Plaid synced: +${res.imported || 0} new, ${res.updated || 0} updated, ${res.removed || 0} removed, ${res.matched_transfers || 0} transfer(s)${extra ? ` • ${extra}` : ""}.`);
        }
        await loadTellerState({ rerender: true });
        if (res.sync_needed) await maybePushTellerSyncChanges();
      } catch (err) { toast(err.message, true); }
      finally { if (btn) btn.disabled = false; }
    };
    const pSyncNow = document.getElementById("btn-plaid-sync-now");
    if (pSyncNow) pSyncNow.onclick = () => doPlaidSync(pSyncNow, {});
    document.querySelectorAll("[data-plaid-sync-enr]").forEach((b) => { b.onclick = () => doPlaidSync(b, { enrollment_id: Number(b.dataset.plaidSyncEnr) }); });
    document.querySelectorAll("[data-plaid-create-missing]").forEach((b) => {
      b.onclick = async () => {
        try {
          const r = await api(`/api/plaid/enrollments/${b.dataset.plaidCreateMissing}/create-missing-locals`, { method: "POST", body: "{}" });
          const ar = await api("/api/accounts").catch(() => null);
          if (ar && Array.isArray(ar.accounts)) state.accounts = ar.accounts;
          toast(`Created ${r.created_count || 0} local account(s)!`);
          await loadTellerState({ rerender: true });
        } catch (err) { toast(err.message, true); }
      };
    });
    document.querySelectorAll("[data-plaid-del-enr]").forEach((b) => {
      b.onclick = async () => {
        if (!confirm(`Disconnect "${b.dataset.plaidInst || "this bank"}"? Historical transactions stay safe.`)) return;
        try { await api(`/api/plaid/enrollments/${b.dataset.plaidDelEnr}`, { method: "DELETE" }); toast("Bank disconnected."); await loadTellerState({ rerender: true }); }
        catch (err) { toast(err.message, true); }
      };
    });
    document.querySelectorAll("[data-plaid-acc-tog]").forEach((cb) => {
      cb.onchange = async () => {
        try { await api(`/api/plaid/accounts/${cb.dataset.plaidAccTog}`, { method: "PUT", body: JSON.stringify({ sync_enabled: cb.checked }) }); toast(cb.checked ? "Sync enabled." : "Sync paused."); }
        catch (err) { toast(err.message, true); }
      };
    });
    document.querySelectorAll("[data-plaid-acc-map]").forEach((sel) => {
      sel.onchange = async () => {
        try { await api(`/api/plaid/accounts/${sel.dataset.plaidAccMap}`, { method: "PUT", body: JSON.stringify({ local_account_id: sel.value ? Number(sel.value) : null }) }); toast("Account mapping saved."); }
        catch (err) { toast(err.message, true); }
      };
    });
    const pMatch = document.getElementById("btn-plaid-match-transfers");
    if (pMatch) pMatch.onclick = async () => {
      try { const r = await api("/api/transactions/match-transfers", { method: "POST", body: "{}" }); toast(r.matched_pairs ? `Matched ${r.matched_pairs} transfer pair(s)!` : "No new unambiguous transfer pairs found."); }
      catch (err) { toast(err.message, true); }
    };

    const cfgForm = document.getElementById("teller-config-form");
    if (cfgForm) {
      cfgForm.querySelectorAll('input[name="teller_mode"]').forEach((r) => {
        r.onchange = () => {
          const isProxy = r.value === "proxy" && r.checked;
          const df = document.getElementById("teller-direct-fields");
          const pf = document.getElementById("teller-proxy-fields");
          if (df) df.style.display = isProxy ? "none" : "";
          if (pf) pf.style.display = isProxy ? "" : "none";
        };
      });
      cfgForm.onsubmit = async (e) => {
        e.preventDefault();
        const els = cfgForm.elements;
        const payload = {
          mode: els.teller_mode?.value || "direct",
          direct_app_id: els.direct_app_id?.value || "",
          direct_env: els.direct_env?.value || "development",
          direct_cert_path: els.direct_cert_path?.value || "",
          direct_key_path: els.direct_key_path?.value || "",
          proxy_server_url: els.proxy_server_url?.value || "",
          refresh_hours: Number(els.refresh_hours?.value ?? 6),
          sync_on_launch: Boolean(els.sync_on_launch?.checked),
          sync_balances: Boolean(els.sync_balances?.checked),
          dedup_csv_overlap: Boolean(els.dedup_csv_overlap?.checked),
        };
        try {
          state.lastData.tellerConfig = await api("/api/teller/config", { method: "PUT", body: JSON.stringify(payload) });
          toast("Bank Sync settings saved locally (scheduler updated)!");
          rerenderSettingsCached();
        } catch (err) { toast(err.message, true); }
      };
    }

    const testBtn = document.getElementById("btn-teller-test");
    if (testBtn) {
      testBtn.onclick = async () => {
        testBtn.disabled = true;
        try {
          const res = await api("/api/teller/test-connection", { method: "POST", body: "{}" });
          if (res.ok) toast(res.message || "Teller connection looks ready!");
          else toast(res.error || "Connection check failed.", true);
        } catch (err) { toast(err.message, true); }
        finally { testBtn.disabled = false; }
      };
    }

    const manBtn = document.getElementById("btn-teller-manual-token");
    if (manBtn) manBtn.onclick = openManualTellerTokenModal;

    const connBtn = document.getElementById("btn-teller-connect");
    if (connBtn) {
      connBtn.onclick = async () => {
        const tc = state.lastData.tellerConfig || {};
        let appId = tc.direct_app_id || "";
        let env = tc.direct_env || "development";
        if (tc.mode === "proxy") {
          try {
            const pRes = await api("/api/teller/test-connection", { method: "POST", body: "{}" });
            if (!pRes.ok || !pRes.app_id) { toast(pRes.error || "Stateless proxy is not enabled on this server.", true); return; }
            appId = pRes.app_id;
            env = pRes.env || "development";
          } catch (err) { toast(err.message, true); return; }
        } else if (!appId) {
          toast("Enter and save your TELLER_APP_ID first.", true);
          return;
        }
        connBtn.disabled = true;
        try {
          const TC = await _loadTellerConnectScript();
          const widget = TC.setup({
            applicationId: appId,
            environment: env,
            onSuccess: async (enrollment) => {
              try {
                const inst = (enrollment.enrollment && enrollment.enrollment.institution && enrollment.enrollment.institution.name) || "";
                const res = await api("/api/teller/enrollments", {
                  method: "POST",
                  body: JSON.stringify({
                    access_token: enrollment.accessToken,
                    institution_name: inst,
                    enrollment_id: (enrollment.enrollment && enrollment.enrollment.id) || "",
                  }),
                });
                toast(`Connected ${res.institution_name} (${(res.accounts || []).length} account(s) found)!`);
                await loadTellerState({ rerender: true });
              } catch (err) { toast(err.message, true); }
            },
            onExit: () => {},
          });
          widget.open();
        } catch (err) {
          toast(err.message, true);
        } finally { connBtn.disabled = false; }
      };
    }

    const doSync = async (btn, extraBody = {}) => {
      if (btn) { btn.disabled = true; btn.textContent = "Syncing…"; }
      try {
        const res = await api("/api/teller/sync", { method: "POST", body: JSON.stringify(extraBody) });
        if ((res.errors || []).length && !res.sync_needed) {
          toast(res.errors[0].error || "Bank sync reported an error.", true);
        } else {
          toast(`Synced: +${res.imported || 0} new, ${res.updated || 0} posted, ${res.matched_transfers || 0} transfer pair(s) matched.`);
        }
        await loadTellerState({ rerender: true });
        if (res.sync_needed) await maybePushTellerSyncChanges();
      } catch (err) { toast(err.message, true); }
      finally { if (btn) { btn.disabled = false; btn.textContent = "↻ Sync Now"; } }
    };

    const syncNowBtn = document.getElementById("btn-teller-sync-now");
    if (syncNowBtn) syncNowBtn.onclick = () => doSync(syncNowBtn, {});
    document.querySelectorAll("[data-teller-sync-enr]").forEach((b) => {
      b.onclick = () => doSync(b, { enrollment_id: Number(b.dataset.tellerSyncEnr) });
    });

    const matchBtn2 = document.getElementById("btn-teller-match-transfers");
    if (matchBtn2) {
      matchBtn2.onclick = async () => {
        matchBtn2.disabled = true;
        try {
          const res = await api("/api/transactions/match-transfers", { method: "POST", body: "{}" });
          const n = Number(res.matched_pairs || 0);
          toast(n ? `Matched ${n} transfer / credit card payment pair(s)!` : "No new unambiguous transfer pairs found.");
          if (n) await maybePushTellerSyncChanges();
        } catch (err) { toast(err.message, true); }
        finally { matchBtn2.disabled = false; }
      };
    }

    // Basic / Advanced toggle + quick Easy Proxy button + Edit Bank modal + 1-click Add Missing
    document.querySelectorAll("[data-teller-ui-mode]").forEach((btn) => {
      btn.onclick = async () => {
        try {
          state.lastData.tellerConfig = await api("/api/teller/config", { method: "PUT", body: JSON.stringify({ ui_mode: btn.dataset.tellerUiMode }) });
          rerenderSettingsCached();
        } catch (err) { toast(err.message, true); }
      };
    });
    const quickProxyBtn = document.getElementById("btn-teller-use-proxy-quick");
    if (quickProxyBtn) {
      quickProxyBtn.onclick = async () => {
        quickProxyBtn.disabled = true;
        try {
          state.lastData.tellerConfig = await api("/api/teller/config", { method: "PUT", body: JSON.stringify({ mode: "proxy" }) });
          const pRes = await api("/api/teller/test-connection", { method: "POST", body: "{}" }).catch((e) => ({ ok: false, error: e.message }));
          if (pRes && pRes.ok) {
            toast("Connected to Easy Proxy! Click ＋ Add a Bank to link your account.");
          } else {
            toast((pRes && pRes.error) || "Switched to Easy Proxy, but your sync server does not have Teller enabled yet.", true);
          }
          rerenderSettingsCached();
        } catch (err) { toast(err.message, true); }
        finally { quickProxyBtn.disabled = false; }
      };
    }
    document.querySelectorAll("[data-teller-create-missing]").forEach((btn) => {
      btn.onclick = async () => {
        btn.disabled = true;
        try {
          const res = await api(`/api/teller/enrollments/${btn.dataset.tellerCreateMissing}/create-missing-locals`, { method: "POST", body: "{}" });
          const accRes = await api("/api/accounts").catch(() => null);
          if (accRes && Array.isArray(accRes.accounts)) state.accounts = accRes.accounts;
          toast(`Created ${res.created_count || 0} local account(s) & mapped automatically!`);
          await loadTellerState({ rerender: true });
        } catch (err) { toast(err.message, true); }
        finally { btn.disabled = false; }
      };
    });
    document.querySelectorAll("[data-teller-edit-enr]").forEach((btn) => {
      btn.onclick = () => openEditTellerBankModal(Number(btn.dataset.tellerEditEnr));
    });

    document.querySelectorAll("[data-teller-acc-tog]").forEach((cb) => {
      cb.onchange = async () => {
        try {
          await api(`/api/teller/accounts/${cb.dataset.tellerAccTog}`, { method: "PUT", body: JSON.stringify({ sync_enabled: cb.checked }) });
          toast(cb.checked ? "Account sync enabled." : "Account sync paused.");
          await loadTellerState({ rerender: true });
        } catch (err) { toast(err.message, true); }
      };
    });
    document.querySelectorAll("[data-teller-acc-map]").forEach((sel) => {
      sel.onchange = async () => {
        try {
          await api(`/api/teller/accounts/${sel.dataset.tellerAccMap}`, { method: "PUT", body: JSON.stringify({ local_account_id: sel.value ? Number(sel.value) : null }) });
          toast("Account mapping updated.");
          await loadTellerState({ rerender: true });
        } catch (err) { toast(err.message, true); }
      };
    });
    document.querySelectorAll("[data-teller-acc-create]").forEach((btn) => {
      btn.onclick = async () => {
        try {
          const res = await api(`/api/teller/accounts/${btn.dataset.tellerAccCreate}`, { method: "PUT", body: JSON.stringify({ create_local: true }) });
          const accRes = await api("/api/accounts").catch(() => null);
          if (accRes && Array.isArray(accRes.accounts)) state.accounts = accRes.accounts;
          toast(`Created local account "${res.account?.local_account_name || "Account"}" & mapped!`);
          await loadTellerState({ rerender: true });
        } catch (err) { toast(err.message, true); }
      };
    });
    document.querySelectorAll("[data-teller-del-enr]").forEach((btn) => {
      btn.onclick = async () => {
        const inst = btn.dataset.tellerInst || "this bank";
        if (!confirm(`Disconnect "${inst}"? Your previously imported historical transactions will stay safely in LifeLedger.`)) return;
        try {
          await api(`/api/teller/enrollments/${btn.dataset.tellerDelEnr}`, { method: "DELETE" });
          toast(`Disconnected ${inst}.`);
          await loadTellerState({ rerender: true });
        } catch (err) { toast(err.message, true); }
      };
    });
  }

  // Boot — restore Online Account key handle FIRST so Mode A linked Lockdown Ledger auto-unlocks cleanly
  (async function init() {
    await loadMeta();
    await tryRestoreDesktopSyncKey();
    await tryAutoUnlockLockdown();
    await tryAutoUnlockVault();
    await tryAutoUnlockMail();
    updatePersonalHubSidebar();
    api("/api/sync/config").then((cfg) => { state.sync.config = cfg; updateSidebarSyncBtn(); }).catch(() => {});
    scheduleEmailPoll();
    // Watch for background Teller sync completions that need E2EE push to sync server
    setInterval(async () => {
      if (document.visibilityState !== "visible") return;
      try {
        const tc = await api("/api/teller/config");
        if (tc && tc.pending_e2ee_push) await maybePushTellerSyncChanges();
      } catch {}
    }, 60000);
    const startView = (state.meta.settings && state.meta.settings.default_start_view) || "complete_overview";
    const disabledSet = new Set(((state.meta.settings && state.meta.settings.disabled_sections) || "").split(",").map((x) => x.trim()).filter(Boolean));
    if (startView && !disabledSet.has(startView)) state.view = startView;
    await renderCurrentView();
    setTimeout(checkStartupUpdatesPopup, 1200);
    scheduleAutoUpdateCheck10m();
  })();
})();
