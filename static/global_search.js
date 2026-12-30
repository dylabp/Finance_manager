/* LifeLedger Global Search (Sidebar + Topbar + Ctrl+K Palette).
 * Searches pages, deep Settings options, AND live records inside every module via /api/search.
 * Toggleable in Settings -> Themes & Layouts (`ui_show_global_search`).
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
    { group: "Pages", icon: "✦", title: "Life Hub Overview", subtitle: "Home dashboard across finance, life & health", view: "complete_overview", kw: "home overview dashboard hub main" },
    { group: "Pages", icon: "☀", title: "My Day", subtitle: "Today's schedule, bills, meds & tasks", view: "my_day", kw: "today my day agenda" },
    { group: "Pages", icon: "✉", title: "Mail", subtitle: "Multi-account IMAP/SMTP inbox", view: "email", kw: "email mail inbox compose send" },
    { group: "Pages", icon: "✓", title: "Daily Check-In", subtitle: "Sleep, meds, shifts, mood & review", view: "daily_checkin", kw: "checkin daily check in sleep mood" },
    { group: "Pages", icon: "📅", title: "Calendar & Appointments", subtitle: "Monthly schedule, appointments, bills & feeds", view: "calendar", kw: "calendar month events ics appointments dentist doctor meeting" },
    { group: "Pages", icon: "◷", title: "Appointments", subtitle: "Upcoming & past appointments inside Calendar", view: "calendar", subtab: "appointments", kw: "appointments dentist doctor meeting checkup haircut" },
    { group: "Pages", icon: "☑", title: "Reminders & Tasks", subtitle: "To-dos, due dates & lists", view: "reminders", kw: "reminders tasks todo checklist" },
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
    { group: "Settings", icon: "🎛", title: "Settings → Customize UI & Modes", subtitle: "Enable/disable Simple, Basic, Advanced & Analyst modes + search bar", view: "settings", settingsTab: "customize", kw: "simple basic advanced analyst mode toggle mode switcher show mode hide mode enable analyst disable analyst visible depth modes data depth detail depth complexity 4 modes beginner expert power user global search search bar hide search ctrl+k clutter accessible ultra clean text size font scale reduce motion high contrast" },
    { group: "Settings", icon: "🖼", title: "Settings → App Icons", subtitle: "Custom taskbar, dock, PWA & server icons", view: "settings", settingsTab: "icons", kw: "app icon custom icon upload icon taskbar favicon logo pwa icon server icon" },
    { group: "Settings", icon: "⚙", title: "Settings → General & Features", subtitle: "Currency, cycle/diet trackers, supplements, hydration & saved suggestions", view: "settings", settingsTab: "general", kw: "general currency date format cycle tracker diet tracker supplements hydration water bottle saved suggestions autocomplete titration dose change" },
    { group: "Settings", icon: "◫", title: "Settings → Sections & Modules", subtitle: "Enable/disable modules & customize sidebar", view: "settings", settingsTab: "sections", kw: "sections modules hide sidebar customize" },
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

  let activeIdx = 0;
  let currentItems = [];
  let fetchTimer = null;
  let abortCtrl = null;
  let onNavigateCb = null;
  let isEnabledCb = () => true;

  function normSearch(s) {
    return String(s || "").toLowerCase().replace(/[^a-z0-9+]+/g, " ").trim();
  }

  function withinEditDist1(a, b) {
    if (a === b) return true;
    if (Math.abs(a.length - b.length) > 1) return false;
    let i = 0, j = 0, diff = 0;
    while (i < a.length && j < b.length) {
      if (a[i] === b[j]) { i++; j++; continue; }
      if (++diff > 1) return false;
      if (a.length === b.length && a[i] === b[j + 1] && a[i + 1] === b[j]) { i += 2; j += 2; }
      else if (a.length > b.length) i++;
      else if (b.length > a.length) j++;
      else { i++; j++; }
    }
    return diff + (a.length - i) + (b.length - j) <= 1;
  }

  function matchStatic(q) {
    const low = normSearch(q);
    const tokens = low.split(/\s+/).filter(Boolean);
    if (!tokens.length) return [];
    const scored = [];
    for (const it of STATIC_ITEMS) {
      const hayNorm = normSearch(`${it.title} ${it.subtitle} ${it.kw || ""} ${it.group}`);
      const hayWords = hayNorm.split(/\s+/).filter(Boolean);
      const tLow = normSearch(it.title);
      let allMatch = true;
      let fuzzyPenalty = 0;
      for (const t of tokens) {
        if (hayNorm.includes(t)) continue;
        if (t.length >= 5 && hayWords.some((w) => w.length >= 4 && withinEditDist1(t, w))) {
          fuzzyPenalty += 6;
          continue;
        }
        allMatch = false;
        break;
      }
      if (!allMatch) continue;
      let sc = 0;
      if (tLow === low) sc += 100;
      else if (tLow.startsWith(low)) sc += 55;
      else if (tLow.includes(low)) sc += 32;
      else if (tokens.every((t) => tLow.includes(t))) sc += 26;
      else sc += 12;
      if (it.group === "Pages") sc += 4;
      sc -= fuzzyPenalty;
      scored.push({ sc, it });
    }
    scored.sort((a, b) => b.sc - a.sc);
    return scored.slice(0, 12).map((x) => x.it);
  }

  function renderResultsHtml(items, query, loading) {
    if (!query) {
      return `<div class="gs-empty">Type to search pages, settings, transactions, bills, notes, meds, discs, courses, reminders &amp; more…<br/><span class="muted">Tip: press <kbd>Ctrl</kbd>+<kbd>K</kbd> anytime • <kbd>Esc</kbd> to close</span></div>`;
    }
    if (!items.length && loading) {
      return `<div class="gs-empty">Searching everything for “${esc(query)}”…</div>`;
    }
    if (!items.length) {
      return `<div class="gs-empty">No matches for “${esc(query)}”.</div>`;
    }
    let lastGrp = "";
    let html = "";
    items.forEach((it, idx) => {
      if (it.group !== lastGrp) {
        lastGrp = it.group;
        html += `<div class="gs-group">${esc(it.group)}</div>`;
      }
      html += `<button type="button" class="gs-item${idx === activeIdx ? " active" : ""}" data-gs-idx="${idx}">
        <span class="gs-ico">${esc(it.icon || "•")}</span>
        <span class="gs-text">
          <span class="gs-title">${esc(it.title)}</span>
          ${it.subtitle ? `<span class="gs-sub">${esc(it.subtitle)}</span>` : ""}
        </span>
        ${it.badge ? `<span class="badge badge-neutral" style="font-size:9.5px">${esc(it.badge)}</span>` : ""}
      </button>`;
    });
    if (loading) {
      html += `<div class="gs-foot">Scanning live records…</div>`;
    }
    return html;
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

  function runSearch(q, targetEl, apiFn) {
    const trimmed = String(q || "").trim();
    if (fetchTimer) clearTimeout(fetchTimer);
    if (abortCtrl) {
      try { abortCtrl.abort(); } catch {}
      abortCtrl = null;
    }

    const staticHits = trimmed ? matchStatic(trimmed) : [];
    activeIdx = 0;
    currentItems = staticHits;
    targetEl.innerHTML = renderResultsHtml(currentItems, trimmed, Boolean(trimmed));
    targetEl.classList.remove("hidden");
    bindResultClicks(targetEl);

    if (!trimmed || trimmed.length < 2 || typeof apiFn !== "function") return;

    fetchTimer = setTimeout(async () => {
      try {
        abortCtrl = new AbortController();
        const res = await fetch(`/api/search?q=${encodeURIComponent(trimmed)}`, { signal: abortCtrl.signal });
        if (!res.ok) return;
        const data = await res.json();
        const merged = [...staticHits, ...(data.results || [])];
        currentItems = merged;
        if (activeIdx >= currentItems.length) activeIdx = 0;
        targetEl.innerHTML = renderResultsHtml(currentItems, trimmed, false);
        bindResultClicks(targetEl);
      } catch (err) {
        if (err && err.name === "AbortError") return;
        targetEl.innerHTML = renderResultsHtml(currentItems, trimmed, false);
        bindResultClicks(targetEl);
      }
    }, 140);
  }

  function bindResultClicks(container) {
    container.querySelectorAll("[data-gs-idx]").forEach((btn) => {
      let handled = false;
      const fire = (e) => {
        if (handled) return;
        handled = true;
        if (e) e.preventDefault();
        openItem(currentItems[Number(btn.dataset.gsIdx)]);
        setTimeout(() => { handled = false; }, 300);
      };
      btn.onmousedown = fire;
      btn.onclick = fire;
    });
  }

  function handleKey(e, inputEl, resultsEl) {
    if (e.key === "Escape") {
      inputEl.value = "";
      closeAll();
      inputEl.blur();
      return;
    }
    if (!currentItems.length) return;
    if (e.key === "ArrowDown") {
      e.preventDefault();
      activeIdx = (activeIdx + 1) % currentItems.length;
      resultsEl.querySelectorAll(".gs-item").forEach((el, i) => {
        el.classList.toggle("active", i === activeIdx);
        if (i === activeIdx) el.scrollIntoView({ block: "nearest" });
      });
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      activeIdx = (activeIdx - 1 + currentItems.length) % currentItems.length;
      resultsEl.querySelectorAll(".gs-item").forEach((el, i) => {
        el.classList.toggle("active", i === activeIdx);
        if (i === activeIdx) el.scrollIntoView({ block: "nearest" });
      });
    } else if (e.key === "Enter") {
      e.preventDefault();
      openItem(currentItems[activeIdx]);
      inputEl.blur();
    }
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
          <input type="search" id="gs-modal-input" placeholder="Search everything — pages, settings, transactions, bills, notes, meds…" autocomplete="off" />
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
    runSearch("", mr, apiFn);
    requestAnimationFrame(() => mi.focus());
  }

  function init(opts) {
    onNavigateCb = opts && opts.onNavigate;
    isEnabledCb = (opts && opts.isEnabled) || (() => true);
    const apiFn = opts && opts.api;

    const sbInp = document.getElementById("global-search-input");
    const sbRes = document.getElementById("global-search-results");
    if (sbInp && sbRes) {
      sbInp.onfocus = () => {
        if (!isEnabledCb()) return;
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

  window.LifeLedgerGlobalSearch = { init, openPalette: openModalPalette, close: closeAll };
})();
