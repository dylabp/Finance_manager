/* LifeLedger Global Search (Sidebar + Topbar + Ctrl+K Palette).
 * Searches pages, deep Settings options, AND live records inside every module via /api/search.
 * Results are ranked (static/search_rank.js = backend/search_rank.py) and grouped into category tabs
 * (All + one per app, from static/search_catalog.json). What is searched: Settings -> Customize UI & Modes
 * (`global_search_json`). The bar itself is toggleable (`ui_show_global_search`).
 */
(function () {
  "use strict";

  const esc = (s) =>
    String(s ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");

  const STATIC_ITEMS = [
    // Pages & Views
    { group: "Pages", icon: "✦", title: "My Day: Overview", subtitle: "Home dashboard across finance, life & health", view: "complete_overview", kw: "home overview dashboard hub main" },
    { group: "Pages", icon: "☀", title: "My Day", subtitle: "Today's schedule, bills, meds & tasks", view: "my_day", kw: "today my day agenda" },
    { group: "Pages", icon: "✉", title: "Mail", subtitle: "Multi-account IMAP/SMTP inbox", view: "email", kw: "email mail inbox compose send" },
    { group: "Pages", icon: "✓", title: "Daily Check-In", subtitle: "Sleep, meds, shifts, mood & review", view: "daily_checkin", kw: "checkin daily check in sleep mood" },
    { group: "Pages", icon: "📅", title: "Calendar & Appointments", subtitle: "Monthly schedule, appointments, bills & feeds", view: "calendar", kw: "calendar month events ics appointments dentist doctor meeting" },
    { group: "Pages", icon: "◷", title: "Appointments", subtitle: "Upcoming & past appointments inside Calendar", view: "calendar", subtab: "appointments", kw: "appointments dentist doctor meeting checkup haircut" },
    { group: "Pages", icon: "☑", title: "Tasks & Planner", subtitle: "To-dos, due dates & lists", view: "reminders", kw: "reminders tasks todo checklist" },
    { group: "Pages", icon: "🗓", title: "Planner", subtitle: "Weekly time blocks & planning", view: "planner", kw: "planner week schedule blocks" },
    { group: "Pages", icon: "✎", title: "Notes", subtitle: "Full-screen rich notes & folders", view: "notes", kw: "notes memos journal folders" },
    { group: "Pages", icon: "🔁", title: "Routines", subtitle: "Daily habits, chores & timers", view: "routines", kw: "routines habits chores timers" },
    { group: "Pages", icon: "🛒", title: "Shopping List", subtitle: "Groceries, aisles & checklists", view: "shopping", kw: "shopping grocery list" },
    { group: "Pages", icon: "◈", title: "Finance Dashboard", subtitle: "Net worth, cashflow & spending", view: "overview", kw: "finance money dashboard net worth" },
    { group: "Pages", icon: "⇄", title: "Transactions & Bills", subtitle: "Ledger, CSV/OFX import, bank sync, recurring bills & subscriptions", view: "transactions", kw: "transactions ledger csv ofx import plaid bills subscriptions recurring autopay detectors cash flow" },
    { group: "Pages", icon: "▤", title: "Accounts", subtitle: "Checking, savings, cards, loans & balances", view: "accounts", kw: "accounts checking savings credit card loan" },
    { group: "Pages", icon: "↻", title: "Bills & Subscriptions", subtitle: "A tab of Transactions & Bills: recurring bills, auto-pay & due dates", view: "subscriptions", kw: "bills subscriptions recurring autopay" },
    { group: "Pages", icon: "🛰️", title: "Smart Detectors", subtitle: "A tab of Transactions & Bills: recurring bills, duplicates, fees, cash advances & auto-categorize", view: "smart_detectors", kw: "smart detectors duplicates recurring fee hike cash advance earnin dave borrowed" },
    { group: "Pages", icon: "◎", title: "Goals", subtitle: "Savings targets & payoff progress", view: "goals", kw: "goals savings target emergency" },
    { group: "Pages", icon: "🗺️", title: "Financial Plans", subtitle: "Finance Dashboard → Financial Plans tab (debt, school, car & savings)", view: "financial_plans", kw: "financial plans roadmap debt payoff" },
    { group: "Pages", icon: "★", title: "Credit Monitoring", subtitle: "Scores, utilization & alerts", view: "credit", kw: "credit score fico utilization" },
    { group: "Pages", icon: "📈", title: "Investments & Retirement", subtitle: "Stocks, ETFs, IRAs, 401(k) & retirement planning", view: "investments", kw: "investments retirement stocks ira roth crypto brokerage 401k" },
    { group: "Pages", icon: "🏦", title: "401(k) & Retirement", subtitle: "Investments & Retirement → 401(k) tab", view: "k401", kw: "401k retirement holdings employer match vesting" },
    { group: "Pages", icon: "💼", title: "Jobs & Paystubs", subtitle: "Employment, paystubs & wages", view: "paystubs", kw: "jobs work paystubs wages" },
    { group: "Pages", icon: "⏰", title: "Work Schedule & PTO", subtitle: "Shifts, overtime & time off", view: "work_schedule", kw: "work schedule shifts pto time off" },
    { group: "Pages", icon: "⚡", title: "Gig Work / Spark", subtitle: "Spark, DoorDash, mileage & tips", view: "spark", kw: "spark gig walmart doordash mileage" },
    { group: "Pages", icon: "§", title: "Tax Center", subtitle: "YTD taxes, W-2, 1099 & deductions", view: "tax_center", kw: "tax taxes w2 1099 deductions irs" },
    { group: "Pages", icon: "🎓", title: "School", subtitle: "Deadlines, classes, grades, degree & costs", view: "school", kw: "school college classes syllabus semester overview" },
    { group: "Pages", icon: "📝", title: "Homework & Assignments", subtitle: "School → Homework: due dates, exams & projects", view: "school", subtab: "assignments", kw: "homework assignments due exam quiz project deadline" },
    { group: "Pages", icon: "📚", title: "Classes", subtitle: "School → Classes & credits", view: "school", subtab: "classes", kw: "classes courses credits instructor room" },
    { group: "Pages", icon: "📈", title: "Grades", subtitle: "School → Grades & what-do-I-need calculator", view: "school", subtab: "grades", kw: "grades gpa score percent final what do i need" },
    { group: "Pages", icon: "🎯", title: "Degree Plan", subtitle: "School → Degree requirements & progress", view: "school", subtab: "degree", kw: "degree requirements credits graduation plan" },
    { group: "Pages", icon: "⏱", title: "Study & Labs", subtitle: "School → Study timer & lab logs", view: "school", subtab: "study", kw: "study timer labs project time" },
    { group: "Pages", icon: "💰", title: "School Costs & Aid", subtitle: "School → Tuition, scholarships & student loans", view: "school", subtab: "costs", kw: "tuition costs scholarships aid student loans books" },
    { group: "Pages", icon: "🚗", title: "Vehicles & Garage", subtitle: "Your cars, specs, linked loans & odometer", view: "vehicles", subtab: "garage", kw: "vehicles cars garage odometer vin tires" },
    { group: "Pages", icon: "🔧", title: "Vehicle Maintenance", subtitle: "Vehicles → repeating maintenance schedule & past service", view: "vehicles", subtab: "maintenance", kw: "maintenance oil cvt change service schedule past service" },
    { group: "Pages", icon: "🧾", title: "Vehicle Service Records", subtitle: "Vehicles → parts, repairs, warranties & receipts", view: "vehicles", subtab: "records", kw: "service records parts repairs warranty receipts history" },
    { group: "Pages", icon: "🔧", title: "Home Upkeep", subtitle: "Long-interval home jobs & renewals (inside Routines)", view: "schedule", subtab: "upkeep", kw: "upkeep recurring chores maintenance home car filter renewal" },
    { group: "Pages", icon: "♥", title: "Health & Wellness", subtitle: "Overview of sleep, activity, body, hydration, mood & workouts", view: "wellness", kw: "wellness health overview sleep vitals mood" },
    { group: "Pages", icon: "😴", title: "Sleep", subtitle: "Hours slept, trend & nightly log", view: "wellness", subtab: "sleep", kw: "sleep hours rest nights insomnia" },
    { group: "Pages", icon: "👣", title: "Activity & Steps", subtitle: "Daily steps, active minutes & workout mix", view: "wellness", subtab: "activity", kw: "steps activity walking active minutes pedometer" },
    { group: "Pages", icon: "⚖️", title: "Body & Weight", subtitle: "Weigh-ins & 30-day change", view: "wellness", subtab: "body", kw: "weight body scale lbs weigh in bmi" },
    { group: "Pages", icon: "💧", title: "Hydration", subtitle: "Water intake vs. your daily goal", view: "wellness", subtab: "hydration", kw: "water hydration drink oz intake" },
    { group: "Pages", icon: "🙂", title: "Mood & Energy", subtitle: "Mood and energy 1-5 trends", view: "wellness", subtab: "mood", kw: "mood energy feelings mental" },
    { group: "Pages", icon: "📋", title: "Workout Plans", subtitle: "Plans, schedules & routines inside Workouts", view: "wellness", subtab: "plans", kw: "workout plans program split routine template" },
    { group: "Pages", icon: "💊", title: "Medications", subtitle: "Doses, schedules, titration/dose changes & refills", view: "medications", kw: "medications meds pills prescriptions refills titration dose change ramp taper glp-1 ssri side effect override" },
    { group: "Pages", icon: "💪", title: "Workouts", subtitle: "Workout plans, CSV/PDF guide & logs", view: "wellness", subtab: "workouts", kw: "workouts gym strength pdf plan" },
    { group: "Pages", icon: "🏃", title: "Running", subtitle: "Its own app: runs, shoes, PBs, Garmin sync & Social compare", view: "running", kw: "running runs shoes garmin social bulk link import gpx tcx" },
    { group: "Pages", icon: "🥏", title: "Disc Golf", subtitle: "Rounds, scramble/doubles, bag, courses, GPS & Social", view: "disc_golf", kw: "disc golf bag discs mini marker rounds udisc social scramble doubles team 2v2 cali fly bogey triple bogey even 9 hole gps satellite map tee pin bulk link fuzzy" },
    { group: "Pages", icon: "🌸", title: "Cycle Tracker", subtitle: "Period, ovulation & symptom tracking", view: "cycle_tracker", kw: "cycle period tracker ovulation" },
    { group: "Pages", icon: "🥗", title: "Diet Tracker", subtitle: "Meals, calories & macros", view: "diet_tracker", kw: "diet food nutrition calories macros" },
    { group: "Pages", icon: "🗄", title: "File Cabinet", subtitle: "Documents, scans, PDFs & drawers", view: "file_cabinet", kw: "file cabinet scans pdf documents receipts" },
    { group: "Pages", icon: "🔑", title: "Passwords", subtitle: "Encrypted password manager", view: "passwords", kw: "passwords logins credentials" },
    { group: "Pages", icon: "💽", title: "My Data & Storage", subtitle: "DB breakdown, cache & sync quota", view: "settings", settingsTab: "storage", kw: "storage data quota disk size" },
    { group: "Pages", icon: "📊", title: "Metrics & Trends", subtitle: "Trends across your life + deep money charts", view: "metrics", kw: "analytics trends metrics charts graphs reports changes over time" },
    { group: "Pages", icon: "✨", title: "Year Wrapped", subtitle: "Annual replay across your life data", view: "wrapped", kw: "wrapped replay spotify annual year" },
    { group: "Pages", icon: "≡", title: "Changelog", subtitle: "Every LifeLedger release, beta & milestone", view: "changelog", kw: "changelog release notes updates history version whats new" },

    // Deep Settings tabs
    { group: "Settings", icon: "🎨", title: "Settings → Themes & Layouts", subtitle: "Themes, colors, fonts & theme sync", view: "settings", settingsTab: "themes", kw: "themes layouts sidebar topbar dock colors font sync theme" },
    { group: "Settings", icon: "📐", title: "Settings → App Layouts", subtitle: "Sidebar, topbar, dock, Zen Focus & Simple Home Hub", view: "settings", settingsTab: "layouts", kw: "app layouts sidebar topbar dock zen focus floating dock simple home hub app launcher reorder menu" },
    { group: "Settings", icon: "🔝", title: "Settings → Top Bar & Menus", subtitle: "Header buttons, the ⋯ menu, category bar & sidebar footer", view: "settings", settingsTab: "topbar", kw: "top bar topbar header buttons menu menus dropdown mode switcher theme button import button add button subtitle category bar top nav sidebar headers zone dividers footer file menu" },
    { group: "Settings", icon: "♿", title: "Settings → Text & Accessibility", subtitle: "Text size, high contrast, reduce motion & clutter presets", view: "settings", settingsTab: "accessibility", kw: "accessibility accessible text size font scale high contrast focus reduce motion simple hints hide charts clutter preset ultra clean power user" },
    { group: "Settings", icon: "🔍", title: "Settings → Search Scope", subtitle: "Which apps and categories global search covers", view: "settings", settingsTab: "search", kw: "search scope search categories tabs what is searched include finished global search ctrl+k command palette" },
    { group: "Settings", icon: "🎚", title: "Settings → Detail Modes", subtitle: "Simple, Basic, Advanced & Analyst mode switcher", view: "settings", settingsTab: "modes", kw: "mode modes simple basic advanced analyst depth detail complexity beginner expert enable disable mode switcher" },
    { group: "Settings", icon: "🏠", title: "Settings → Home Screen", subtitle: "Home tiles, shortcuts to single tabs & start page", view: "settings", settingsTab: "home", kw: "home screen home tiles launcher shortcuts sub shortcuts pin start page default view icon hub" },
    { group: "Settings", icon: "🤖", title: "Settings → AI Assistant", subtitle: "Turn the optional AI assistant on or off", view: "settings", settingsTab: "ai", kw: "ai assistant ollama api key local model openai opt in enable ai llm chat" },
    { group: "Settings", icon: "🧰", title: "Settings → Plugins", subtitle: "Private add-ons (off by default)", view: "settings", settingsTab: "plugins", kw: "plugin plugins add-on addon extension private loader" },
    { group: "Settings", icon: "🖼", title: "Settings → App Icons", subtitle: "Custom taskbar, dock, PWA & server icons", view: "settings", settingsTab: "icons", kw: "app icon custom icon upload icon taskbar favicon logo pwa icon server icon" },
    { group: "Settings", icon: "⚙", title: "Settings → General", subtitle: "Currency, date format, daily goals & Extras (Year in Review & Smart Forms)", view: "settings", settingsTab: "general", kw: "general extras wrapped year in review smart forms protect manual sync overwrite currency date format cycle tracker diet tracker supplements hydration water bottle saved suggestions autocomplete titration dose change budgets goals" },
    { group: "Settings", icon: "◫", title: "Settings → Apps & Modules", subtitle: "Turn apps and their tabs (Mood, Sleep, Compare…) on or off", view: "settings", settingsTab: "apps", kw: "apps modules sections tabs sub tabs subtabs hide show turn off on disable enable sidebar customize health disc golf social cycle diet mood sleep" },
    { group: "Settings", icon: "🔔", title: "Settings → Notifications & Autostart", subtitle: "Alerts, quiet hours, Off / Background / Full App startup", view: "settings", settingsTab: "notifications", kw: "notifications autostart background startup login alerts" },
    { group: "Settings", icon: "🧩", title: "Settings → Widgets", subtitle: "KDE Plasma 6, Rainmeter skins & iPhone Scriptable widgets", view: "settings", settingsTab: "widgets", kw: "widgets kde plasma bottom bar strip taskbar rainmeter windows skin iphone ios scriptable custom fields data fields" },
    { group: "Settings", icon: "🔗", title: "Settings → Integrations (Garmin / UDisc)", subtitle: "UDisc scramble/doubles, GPS pin/tee maps & Garmin sync", view: "settings", settingsTab: "integrations", kw: "integrations garmin udisc stride gpx fit scramble doubles team round gps map satellite pin tee 9 hole even" },
    { group: "Settings", icon: "🏦", title: "Settings → Bank Sync (Plaid)", subtitle: "Connect banks, live balance & auto-sync", view: "settings", settingsTab: "bank_sync", kw: "plaid bank sync connect checking" },
    { group: "Settings", icon: "⇪", title: "Settings → Imports", subtitle: "CSV/OFX/QFX/JSON import, logs & batch delete", view: "settings", settingsTab: "imports", kw: "imports csv ofx qfx delete import clean merchants bhfcu udisc scramble" },
    { group: "Settings", icon: "💳", title: "Settings → Finance, Subs & Credit", subtitle: "Smart detectors, auto-recognize loans & quick-pay links", view: "settings", settingsTab: "finance", kw: "smart detectors auto recognize loan quick pay credit" },
    { group: "Settings", icon: "✉", title: "Settings → Mail", subtitle: "IMAP/SMTP accounts, auto-load images & offline cache", view: "settings", settingsTab: "mail", kw: "mail email imap smtp images cache" },
    { group: "Settings", icon: "🕵️", title: "Settings → Privacy Center", subtitle: "My Privacy Settings, tracking pixels, telemetry & cache", view: "settings", settingsTab: "privacy", kw: "privacy private visibility community profile public telemetry tracking images cache broadcast lockdown mask zero knowledge my privacy settings own account" },
    { group: "Settings", icon: "👥", title: "Settings → Household & Shared", subtitle: "Local members, bulk player linking & social accounts", view: "settings", settingsTab: "joint", kw: "household joint family linked members bulk link fuzzy alias aliases link players imported players partner synergy" },
    { group: "Settings", icon: "👤", title: "Settings → Online Account & Sync", subtitle: "Sync URL, single-password login, devices & cloud sync", view: "settings", settingsTab: "online_account", kw: "online account sync cloud e2ee server mobile pwa login password devices" },
    { group: "Settings", icon: "🌐", title: "Settings → Social & Sharing", subtitle: "Profile visibility, Disc Golf & Running sharing", view: "settings", settingsTab: "social", kw: "social sharing profile visibility disc golf running friends" },
    { group: "Settings", icon: "💾", title: "Settings → Backups", subtitle: "Automatic & manual SQLite/JSON backups", view: "settings", settingsTab: "backups", kw: "backups restore export json sqlite" },
    { group: "Settings", icon: "📋", title: "Settings → Rules & Data", subtitle: "Auto-categorize rules, import history & cleanup", view: "settings", settingsTab: "rules", kw: "rules auto categorize clean merchants import logs" },
    { group: "Settings", icon: "🔄", title: "Settings → Updates", subtitle: "Main/Beta/Alpha updater, auto-update & auto-restart", view: "settings", settingsTab: "updates", kw: "updates updater version beta alpha auto update auto restart popup" },
    { group: "Settings", icon: "🛠", title: "Settings → Developer Mode", subtitle: "SQL Studio, whitelists, AI assistant & hidden easter egg tabs", view: "settings", settingsTab: "developer", kw: "developer dev mode sql studio anger hunter crash out easter egg whitelist whitelists ai assistant ollama simulate" },
    { group: "Settings", icon: "🐛", title: "Settings → Bug Reporter", subtitle: "Personal issue log, corner button & telemetry controls", view: "settings", settingsTab: "bug_reporter", kw: "bug report reporter issue log telemetry corner fab feedback" },
    { group: "Settings", icon: "ℹ", title: "Settings → About & Guided Setup", subtitle: "Full feature catalog & setup wizards", view: "settings", settingsTab: "about", kw: "about catalog help wizard setup" },
  ];

  /* ---------- Search engine glue: categories, settings, ranking of Pages/Settings ---------- */

  const VIRTUAL_CATS = [
    { key: "pages", label: "Pages", icon: "✦", group: "app", default_on: true, order: 1 },
    { key: "settings", label: "Settings", icon: "⚙", group: "app", default_on: true, order: 2 },
  ];
  const ALIASES = { tx: "transactions", txn: "transactions", acct: "accounts", hw: "assignments", homework: "assignments", med: "meds", todo: "reminders", task: "reminders", disc: "discs", dg: "discs", page: "pages", set: "settings", note: "notes", car: "vehicles", job: "work", food: "diet" };
  const TOP_N = 6;
  const PAGE_N = 50;
  const CFG_DEFAULTS = { cats: {}, tabs: true, include_done: true, per_section: 3, remember_tab: false, scope_prefix: true };

  let getSettingsCb = () => ({});
  let activeIdx = 0;
  let currentItems = [];
  let fetchTimer = null;
  let abortCtrl = null;
  let onNavigateCb = null;
  let isEnabledCb = () => true;
  let activeEl = null;
  let activeApi = null;
  const S = { q: "", tab: "all", seq: 0, statics: { pages: [], settings: [] }, server: null, catData: {}, forced: false };

  const rank = () => window.LL_SEARCHRANK;
  const catalog = () => (window.LL_SEARCHCAT && window.LL_SEARCHCAT.categories) || [];
  const isoToday = () => {
    const d = new Date();
    return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
  };

  /** The user's search settings (global_search_json) with defaults filled in. */
  function cfg() {
    const out = Object.assign({}, CFG_DEFAULTS, { cats: {} });
    try {
      const raw = JSON.parse((getSettingsCb() || {}).global_search_json || "{}");
      if (raw && typeof raw === "object") {
        if (raw.cats && typeof raw.cats === "object") Object.keys(raw.cats).forEach((k) => { out.cats[k] = Boolean(raw.cats[k]); });
        ["tabs", "include_done", "remember_tab", "scope_prefix"].forEach((k) => { if (k in raw) out[k] = Boolean(raw[k]); });
        const ps = parseInt(raw.per_section, 10);
        if (Number.isFinite(ps)) out.per_section = Math.max(1, Math.min(10, ps));
      }
    } catch {}
    return out;
  }

  function disabledSet(st) {
    return new Set(String((st || {}).disabled_sections || "").split(",").map((s) => s.trim()).filter(Boolean));
  }

  /** Same rule as backend/search.py gate_open: any listed section on, and the feature flag true. */
  function gateOpen(gate, st, dis) {
    if (!gate) return true;
    if (gate.sec && gate.sec.length && gate.sec.every((s) => dis.has(s))) return false;
    if (gate.feat && String((st || {})[gate.feat] || "false").toLowerCase() !== "true") return false;
    return true;
  }

  /** Every category for the Settings card: on/off from the user's choice, app_off when its app is switched off. */
  function categories(st) {
    const c = cfg();
    const dis = disabledSet(st || getSettingsCb());
    const groups = {};
    ((window.LL_SEARCHCAT && window.LL_SEARCHCAT.groups) || []).forEach((g) => { groups[g.key] = g.label; });
    groups.app = "Pages & Settings";
    const all = VIRTUAL_CATS.concat(catalog().slice().sort((a, b) => (a.order || 0) - (b.order || 0)));
    return all.map((k) => ({
      key: k.key, label: k.label, icon: k.icon, group: k.group, group_label: groups[k.group] || "",
      default_on: k.default_on !== false,
      on: k.key in c.cats ? c.cats[k.key] : k.default_on !== false,
      app_off: Boolean(k.sources) && !(gateOpen(k.gate, st || getSettingsCb(), dis) && k.sources.some((s) => gateOpen(s.gate, st || getSettingsCb(), dis))),
    }));
  }

  function catOn(key) {
    const c = cfg();
    if (key in c.cats) return c.cats[key];
    const v = VIRTUAL_CATS.find((k) => k.key === key) || catalog().find((k) => k.key === key);
    return !v || v.default_on !== false;
  }

  function catMeta(key) {
    return VIRTUAL_CATS.find((k) => k.key === key) || catalog().find((k) => k.key === key) || { key, label: key, icon: "•" };
  }

  /** A page / result that points at a tab switched off in Settings → Apps & Modules is left out of search (its data is kept). */
  function routeHidden(view, subtab) {
    const M = window.LL_MODULES;
    if (!M || !M.resolveRoute || !view) return false;
    try { return M.resolveRoute({ view: view, tab: subtab || "" }, M.ctxFromSettings(getSettingsCb() || {})).changed; } catch (e) { return false; }
  }
  function visibleRows(rows) { return (rows || []).filter((r) => !routeHidden(r && r.view, r && r.subtab)); }

  /** Pages and Settings are matched in the browser with the same scorer the server uses. */
  function matchStatic(q) {
    const R = rank();
    const out = { pages: [], settings: [] };
    if (!R) return out;
    const today = isoToday();
    for (const it of STATIC_ITEMS) {
      const key = it.group === "Settings" ? "settings" : "pages";
      if (!catOn(key)) continue;
      if (it.group === "Pages" && routeHidden(it.view, it.subtab)) continue;
      const sc = R.score(q, it.title, [[it.subtitle || "", 2], [it.kw || "", 2]], null, today, it.group === "Pages" ? 4 : 0);
      if (sc == null) continue;
      out[key].push(Object.assign({}, it, { cat: key, score: sc, id: null }));
    }
    out.pages.sort((a, b) => b.score - a.score);
    out.settings.sort((a, b) => b.score - a.score);
    return out;
  }

  /** Tabs in best-match order: server categories + Pages/Settings with hits. */
  function buildTabs() {
    const tabs = [];
    const seen = new Set();
    const srv = (S.server && S.server.categories) || [];
    srv.forEach((c) => { tabs.push({ key: c.key, label: c.label, icon: c.icon, count: c.count, best: c.best }); seen.add(c.key); });
    ["pages", "settings"].forEach((k) => {
      const rows = S.statics[k];
      if (rows.length) { const m = catMeta(k); tabs.push({ key: k, label: m.label, icon: m.icon, count: rows.length, best: rows[0].score }); seen.add(k); }
    });
    tabs.sort((a, b) => b.best - a.best);
    if (S.tab !== "all" && !seen.has(S.tab)) {
      const m = catMeta(S.tab);
      tabs.push({ key: S.tab, label: m.label, icon: m.icon, count: 0, best: 0 });
    }
    return tabs;
  }

  function rowKey(r) { return `${r.cat}:${r.id == null ? r.title : r.id}:${r.subtab || ""}`; }

  function topHits() {
    const pool = [];
    if (S.server && S.server.top) pool.push(...S.server.top);
    pool.push(...S.statics.pages.slice(0, 3), ...S.statics.settings.slice(0, 2));
    pool.sort((a, b) => b.score - a.score);
    return pool.slice(0, TOP_N);
  }

  function sectionRows(key, per) {
    if (key === "pages" || key === "settings") return S.statics[key].slice(0, per);
    const sec = S.server && S.server.sections ? S.server.sections.find((s) => s.key === key) : null;
    return sec ? sec.rows.slice(0, per) : [];
  }

  /* ---------- Rendering ---------- */

  function chipsHtml(tabs) {
    const chip = (key, label, count) => `<button type="button" class="gs-chip${S.tab === key ? " active" : ""}" data-gs-tab="${esc(key)}">${esc(label)}${count != null ? ` <span class="gs-chip-n">${count}</span>` : ""}</button>`;
    const total = (S.server ? S.server.total : 0) + S.statics.pages.length + S.statics.settings.length;
    return `<div class="gs-tabs" role="tablist">${chip("all", "All", total || null)}${tabs.map((t) => chip(t.key, `${t.icon} ${t.label}`, t.count)).join("")}</div>`;
  }

  function itemHtml(it, idx) {
    const badge = it.done
      ? `<span class="gs-badge">${esc(String(it.status || "done").replace(/_/g, " "))}</span>`
      : it.cat === "discs" && it.status === "in_bag"
        ? `<span class="gs-badge">in bag</span>`
        : it.badge ? `<span class="gs-badge">${esc(it.badge)}</span>` : "";
    return `<button type="button" class="gs-item${idx === activeIdx ? " active" : ""}${it.done ? " gs-done" : ""}" data-gs-idx="${idx}">
        <span class="gs-ico">${esc(it.icon || "•")}</span>
        <span class="gs-text">
          <span class="gs-title">${esc(it.title)}</span>
          ${it.subtitle ? `<span class="gs-sub">${esc(it.subtitle)}</span>` : ""}
        </span>
        ${badge}
      </button>`;
  }

  function emptyHtml() {
    return `<div class="gs-empty">Search everything you've added: money, tasks, notes, discs, classes, vehicles &amp; more.<br/>Pick a tab to narrow it${cfg().scope_prefix ? " (or type <kbd>discs:</kbd> first)" : ""}.<br/><span class="muted">Tip: <kbd>Ctrl</kbd>+<kbd>K</kbd> anytime • <kbd>Tab</kbd> switches tabs • <kbd>Esc</kbd> closes</span><br/><button type="button" class="gs-gear" data-gs-gear="1">⚙ Choose what's searched</button></div>`;
  }

  function footHtml(loading) {
    return `${loading ? `<div class="gs-foot">Scanning live records…</div>` : ""}<div class="gs-foot gs-foot-links"><button type="button" class="gs-gear" data-gs-gear="1">⚙ Search settings</button></div>`;
  }

  function render(el, loading) {
    if (!el) return;
    const c = cfg();
    const prevScroll = el.dataset.gsTab === S.tab ? el.scrollTop : 0;
    if (!S.q) {
      currentItems = [];
      el.innerHTML = emptyHtml();
      el.dataset.gsTab = S.tab;
      bindResultClicks(el);
      return;
    }
    const tabs = buildTabs();
    const showTabs = c.tabs;
    const tab = showTabs ? S.tab : "all";
    let html = showTabs ? chipsHtml(tabs) : "";
    const items = [];
    const add = (it) => { items.push(it); return itemHtml(it, items.length - 1); };

    if (tab === "all") {
      const tops = topHits();
      const seen = new Set(tops.map(rowKey));
      if (tops.length) {
        html += `<div class="gs-group">Top hits</div>`;
        tops.forEach((r) => { html += add(r); });
      }
      tabs.forEach((t) => {
        const rows = sectionRows(t.key, c.per_section).filter((r) => !seen.has(rowKey(r)));
        const inTop = tops.filter((r) => r.cat === t.key).length;
        if (!rows.length && t.count <= inTop) return; // everything from this tab is already in Top hits
        const more = t.count > rows.length + inTop;
        html += `<div class="gs-group gs-group-row"><span>${esc(t.icon)} ${esc(t.label)} <span class="gs-chip-n">${t.count}</span></span>${more ? `<button type="button" class="gs-seeall" data-gs-tab="${esc(t.key)}">See all ${t.count} →</button>` : ""}</div>`;
        rows.forEach((r) => { html += add(r); });
      });
      if (!items.length && !loading) html += `<div class="gs-empty">No matches for “${esc(S.q)}”.</div>`;
      if (!items.length && loading) html += `<div class="gs-empty">Searching everything for “${esc(S.q)}”…</div>`;
    } else {
      const meta = catMeta(tab);
      let rows;
      let total;
      let hasMore = false;
      if (tab === "pages" || tab === "settings") {
        rows = S.statics[tab].slice(0, PAGE_N);
        total = S.statics[tab].length;
      } else {
        const cd = S.catData[tab];
        const t = tabs.find((x) => x.key === tab);
        rows = cd ? cd.rows : sectionRows(tab, c.per_section);
        total = cd ? cd.count : t ? t.count : 0;
        hasMore = cd ? cd.hasMore : false;
      }
      html += `<div class="gs-group">${esc(meta.icon)} ${esc(meta.label)}${total ? ` · ${total}` : ""}</div>`;
      rows.forEach((r) => { html += add(r); });
      if (!rows.length) html += `<div class="gs-empty">${loading ? "Searching…" : `No ${esc(meta.label)} match “${esc(S.q)}”. <button type="button" class="gs-seeall" data-gs-tab="all">Search all →</button>`}</div>`;
      if (hasMore) html += `<button type="button" class="gs-more" data-gs-more="${esc(tab)}">Load more (${total - rows.length} left)</button>`;
    }
    html += footHtml(loading);
    currentItems = items;
    if (activeIdx >= items.length) activeIdx = 0;
    el.innerHTML = html;
    el.dataset.gsTab = S.tab;
    el.scrollTop = prevScroll;
    bindResultClicks(el);
  }

  function openItem(it) {
    if (!it) return;
    closeAll();
    if (typeof onNavigateCb === "function") onNavigateCb(it);
  }

  function closeAll() {
    document.querySelectorAll(".gs-results").forEach((el) => el.classList.add("hidden"));
    const modal = document.getElementById("gs-modal-backdrop");
    if (modal) modal.classList.add("hidden");
  }

  function setTab(key) {
    S.tab = key;
    activeIdx = 0;
    if (cfg().remember_tab) { try { localStorage.setItem("ll_gs_tab", key); } catch {} }
    if (key !== "all" && key !== "pages" && key !== "settings" && S.q && !S.catData[key]) fetchCat(key, 0);
    render(activeEl, false);
  }

  function openSettings() {
    closeAll();
    if (typeof onNavigateCb === "function") onNavigateCb({ view: "settings", settingsTab: "search", title: "Search settings", cat: "settings", group: "Settings" });
  }

  function bindResultClicks(container) {
    const press = (btn, fn) => {
      let handled = false;
      const fire = (e) => {
        if (handled) return;
        handled = true;
        if (e) { e.preventDefault(); e.stopPropagation(); }
        fn();
        setTimeout(() => { handled = false; }, 300);
      };
      btn.onmousedown = fire; // mousedown + preventDefault keeps the input focused (the dropdown closes on blur)
      btn.onclick = fire;
    };
    container.querySelectorAll("[data-gs-idx]").forEach((btn) => press(btn, () => openItem(currentItems[Number(btn.dataset.gsIdx)])));
    container.querySelectorAll("[data-gs-tab]").forEach((btn) => press(btn, () => setTab(btn.dataset.gsTab)));
    container.querySelectorAll("[data-gs-more]").forEach((btn) => press(btn, () => fetchCat(btn.dataset.gsMore, (S.catData[btn.dataset.gsMore] || { rows: [] }).rows.length)));
    container.querySelectorAll("[data-gs-gear]").forEach((btn) => press(btn, openSettings));
  }

  /* ---------- Fetching ---------- */

  async function fetchCat(key, offset) {
    const seq = S.seq;
    const q = S.q;
    try {
      const res = await fetch(`/api/search?q=${encodeURIComponent(q)}&cat=${encodeURIComponent(key)}&limit=${PAGE_N}&offset=${offset}`);
      if (!res.ok || seq !== S.seq) return;
      const data = await res.json();
      const prev = offset > 0 && S.catData[key] ? S.catData[key].rows : [];
      S.catData[key] = { rows: prev.concat(visibleRows(data.results)), count: data.count || 0, hasMore: Boolean(data.has_more) };
      render(activeEl, false);
    } catch {}
  }

  /** `discs: starfire` jumps straight to that tab (Advanced; can be turned off). */
  function parseScope(raw) {
    const c = cfg();
    const m = /^([a-z]{2,12}):\s*(.*)$/i.exec(raw);
    if (!m || !c.scope_prefix) return { q: raw, tab: null };
    const p = m[1].toLowerCase();
    const all = VIRTUAL_CATS.concat(catalog());
    const hit = ALIASES[p] || (all.find((k) => k.key === p) || all.find((k) => k.label.toLowerCase().split(/[ &]/)[0] === p) || {}).key;
    return hit && all.some((k) => k.key === hit) ? { q: m[2], tab: hit } : { q: raw, tab: null };
  }

  function runSearch(raw, targetEl, apiFn) {
    const trimmed = String(raw || "").trim();
    if (fetchTimer) clearTimeout(fetchTimer);
    if (abortCtrl) { try { abortCtrl.abort(); } catch {} abortCtrl = null; }
    activeEl = targetEl;
    activeApi = apiFn;
    const scope = parseScope(trimmed);
    S.seq += 1;
    S.q = scope.q.trim();
    S.server = null;
    S.catData = {};
    if (scope.tab) S.tab = scope.tab;
    else if (S.forced) S.tab = "all"; // a typed scope ended
    S.forced = Boolean(scope.tab);
    activeIdx = 0;
    S.statics = S.q ? matchStatic(S.q) : { pages: [], settings: [] };
    render(targetEl, Boolean(S.q));
    targetEl.classList.remove("hidden");
    if (!S.q || S.q.length < 2) { if (S.q) render(targetEl, false); return; }

    const seq = S.seq;
    fetchTimer = setTimeout(async () => {
      try {
        abortCtrl = new AbortController();
        const res = await fetch(`/api/search?q=${encodeURIComponent(S.q)}`, { signal: abortCtrl.signal });
        if (!res.ok || seq !== S.seq) return;
        S.server = await res.json();
        if (S.server) { ["top", "results"].forEach((k) => { if (Array.isArray(S.server[k])) S.server[k] = visibleRows(S.server[k]); }); }
        if (S.tab !== "all" && S.tab !== "pages" && S.tab !== "settings") fetchCat(S.tab, 0);
        render(targetEl, false);
      } catch (err) {
        if (err && err.name === "AbortError") return;
        render(targetEl, false);
      }
    }, 140);
  }

  function handleKey(e, inputEl, resultsEl) {
    if (e.key === "Escape") {
      inputEl.value = "";
      closeAll();
      inputEl.blur();
      return;
    }
    if (e.key === "Tab" && S.q && cfg().tabs) {
      const keys = ["all"].concat(buildTabs().map((t) => t.key));
      const at = Math.max(0, keys.indexOf(S.tab));
      const next = keys[(at + (e.shiftKey ? -1 : 1) + keys.length) % keys.length];
      e.preventDefault();
      setTab(next);
      return;
    }
    if (!currentItems.length) return;
    const move = (to) => {
      activeIdx = to;
      resultsEl.querySelectorAll(".gs-item").forEach((el, i) => {
        el.classList.toggle("active", i === activeIdx);
        if (i === activeIdx) el.scrollIntoView({ block: "nearest" });
      });
    };
    if (e.key === "ArrowDown") { e.preventDefault(); move((activeIdx + 1) % currentItems.length); }
    else if (e.key === "ArrowUp") { e.preventDefault(); move((activeIdx - 1 + currentItems.length) % currentItems.length); }
    else if (e.key === "Enter") {
      e.preventDefault();
      openItem(currentItems[activeIdx]);
      inputEl.blur();
    }
  }

  /** Start a fresh search session: All tab, or the remembered one if the user asked for that. */
  function resetTab() {
    S.forced = false;
    let t = "all";
    if (cfg().remember_tab) { try { t = localStorage.getItem("ll_gs_tab") || "all"; } catch {} }
    S.tab = t;
  }

  function openModalPalette(apiFn) {
    if (!isEnabledCb()) return;
    let bd = document.getElementById("gs-modal-backdrop");
    if (!bd) {
      bd = document.createElement("div");
      bd.id = "gs-modal-backdrop";
      bd.className = "gs-modal-backdrop hidden";
      bd.innerHTML = `<div class="gs-modal">
        <div class="gs-modal-head">
          <span class="gs-search-ico">🔍</span>
          <input type="search" id="gs-modal-input" placeholder="Search everything: money, tasks, notes, discs, classes…" autocomplete="off" />
          <button type="button" class="icon-btn" id="gs-modal-close" aria-label="Close">✕</button>
        </div>
        <div class="gs-results gs-modal-results" id="gs-modal-results"></div>
      </div>`;
      document.body.appendChild(bd);
      bd.onclick = (ev) => { if (ev.target === bd) closeAll(); };
      bd.querySelector("#gs-modal-close").onclick = closeAll;
      const mi = bd.querySelector("#gs-modal-input");
      const mr = bd.querySelector("#gs-modal-results");
      mi.oninput = () => runSearch(mi.value, mr, apiFn);
      mi.onkeydown = (e) => handleKey(e, mi, mr);
    }
    bd.classList.remove("hidden");
    const mi = bd.querySelector("#gs-modal-input");
    const mr = bd.querySelector("#gs-modal-results");
    mi.value = "";
    resetTab();
    runSearch("", mr, apiFn);
    requestAnimationFrame(() => mi.focus());
  }

  function init(opts) {
    onNavigateCb = opts && opts.onNavigate;
    isEnabledCb = (opts && opts.isEnabled) || (() => true);
    getSettingsCb = (opts && opts.getSettings) || (() => ({}));
    const apiFn = opts && opts.api;

    const sbInp = document.getElementById("global-search-input");
    const sbRes = document.getElementById("global-search-results");
    if (sbInp && sbRes) {
      sbInp.onfocus = () => {
        if (!isEnabledCb()) return;
        if (!sbInp.value) resetTab();
        runSearch(sbInp.value, sbRes, apiFn);
      };
      sbInp.oninput = () => runSearch(sbInp.value, sbRes, apiFn);
      sbInp.onkeydown = (e) => handleKey(e, sbInp, sbRes);
      sbInp.onblur = () => setTimeout(() => sbRes.classList.add("hidden"), 150);
    }

    const tbBtn = document.getElementById("btn-topbar-search");
    if (tbBtn) {
      tbBtn.onclick = () => openModalPalette(apiFn);
    }

    document.addEventListener("keydown", (e) => {
      if (!isEnabledCb()) return;
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        const layout = document.documentElement.getAttribute("data-layout") || "sidebar";
        const useSidebar = layout === "sidebar" && sbInp && sbInp.offsetParent !== null;
        if (useSidebar) {
          sbInp.focus();
          sbInp.select();
        } else {
          openModalPalette(apiFn);
        }
      }
    });
  }

  window.LifeLedgerGlobalSearch = { init, openPalette: openModalPalette, close: closeAll, categories, cfg, defaults: CFG_DEFAULTS };
})();
