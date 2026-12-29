/* LifeLedger Universal In-Page List & Table Filter Bar
 * Automatically adds fast, typo-tolerant, zero-flicker search/filter bars
 * across every module list and table (Disc Golf My Bag / Rounds / Courses /
 * People, Running, Medications, Accounts, Bills, Goals, Investments, School,
 * Work, Vehicles, Routines, Upkeep, Workouts, Credit, etc.).
 * Automatically skips views/cards that already have dedicated search inputs.
 */
(function () {
  "use strict";

  const SKIP_VIEWS = new Set([
    "settings", "changelog", "help", "complete_overview", "overview",
    "simple_home", "calendar", "planner", "email", "everything",
    "storage", "wrapped", "passwords", "safe_vault", "file_cabinet",
    "analytics", "daily_checkin", "my_day",
  ]);

  const PLACEHOLDERS = {
    "disc_golf:bag": "Search My Bag (disc, brand, plastic, flight #, type, notes)…",
    "disc_golf:rounds": "Search rounds (course, layout, player, scramble, date, notes)…",
    "disc_golf:courses": "Search courses (name, layout, location, notes)…",
    "disc_golf:people": "Search people (name, nickname, @username, notes)…",
    "disc_golf:pbs": "Search personal bests…",
    "disc_golf:analytics": "Search rows (course, partner, team, round)…",
    "running:runs": "Search runs (title, type, location, shoe, date, notes)…",
    "running:shoes": "Search shoes (name, brand, status, notes)…",
    "running:pbs": "Search running personal bests…",
    "accounts": "Search accounts (name, bank, type, last 4, notes)…",
    "goals": "Search goals (name, category, target date, notes)…",
    "subscriptions": "Search bills & subscriptions (name, vendor, category, status)…",
    "medications": "Search medications, plans & history (name, dose, purpose)…",
    "investments": "Search holdings & transactions (ticker, name, type, date)…",
    "k401": "Search 401(k) holdings & contributions…",
    "paystubs": "Search paystubs (employer, date, net, notes)…",
    "spark": "Search gig entries (platform, date, notes)…",
    "school": "Search classes & semesters (code, name, term, instructor)…",
    "work_schedule": "Search shifts & PTO (job, date, time, notes)…",
    "schedule": "Search upkeep & appointments (title, category, location, date)…",
    "routines": "Search routines & habits (name, schedule, category)…",
    "vehicles": "Search vehicles (year, make, model, plate, notes)…",
    "credit": "Search credit accounts & history…",
    "wellness": "Search workouts, supplements & logs…",
    "anger_management": "Search logs & triggers…",
    "hunter_tracker": "Search crash outs, late logs & notes…",
  };

  const queryStore = Object.create(null);
  let observer = null;
  let scheduled = false;

  function norm(s) {
    return String(s || "").toLowerCase().replace(/[^a-z0-9+]+/g, " ").trim();
  }

  function damerau1(a, b) {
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

  function matchesQuery(text, rawQuery) {
    const q = norm(rawQuery);
    if (!q) return true;
    const terms = q.split(/\s+/).filter(Boolean);
    if (!terms.length) return true;
    const hay = norm(text);
    const words = hay.split(/\s+/).filter(Boolean);
    for (const t of terms) {
      if (hay.includes(t)) continue;
      if (t.length >= 5 && words.some((w) => w.length >= 4 && damerau1(t, w))) continue;
      return false;
    }
    return true;
  }

  function getActiveScope(root) {
    const activeNav = document.querySelector(".nav-item.active[data-view], .topbar-nav .active[data-view], [data-view].active");
    const view = (window.__llCurrentView) || (activeNav && activeNav.dataset && activeNav.dataset.view) || "";
    if (!view) return "";
    if (view === "disc_golf") {
      const st = root.querySelector(".subtab-btn.active[data-dg-tab]");
      if (st) return `disc_golf:${st.dataset.dgTab}`;
    }
    if (view === "running") {
      const st = root.querySelector(".subtab-btn.active[data-run-tab]");
      if (st) return `running:${st.dataset.runTab}`;
    }
    if (view === "investments") {
      // Investments & Retirement: the 401(k) tab keeps its own placeholder; Overview/Stocks share the holdings one.
      const st = root.querySelector(".subtab-btn.active[data-inv-tab]");
      return st && st.dataset.invTab === "k401" ? "k401" : "investments";
    }
    if (view === "transactions") {
      // Transactions & Bills: the Bills tab keeps its own placeholder and sub-tab scope.
      const tx = root.querySelector(".subtab-btn.active[data-tx-tab]");
      if (tx && tx.dataset.txTab === "bills") {
        const st = root.querySelector(".subtab-btn.active[data-sub-tab]");
        return st ? `subscriptions:${st.dataset.subTab}` : "subscriptions";
      }
    }
    if (view === "subscriptions") {
      const st = root.querySelector(".subtab-btn.active[data-sub-tab]");
      if (st) return `subscriptions:${st.dataset.subTab}`;
    }
    if (view === "medications") {
      const st = root.querySelector(".subtab-btn.active[data-med-tab]");
      if (st) return `medications:${st.dataset.medTab}`;
    }
    return view;
  }

  function hasExistingSearch(container) {
    if (!container) return false;
    return Boolean(container.querySelector(
      'input[type="search"]:not(.ll-filter-input), input[id*="search" i]:not(.ll-filter-input), input[id*="filter" i]:not(.ll-filter-input), input[placeholder*="search" i]:not(.ll-filter-input), input[placeholder*="filter" i]:not(.ll-filter-input)'
    ));
  }

  function getPlaceholder(scope, labelHint) {
    if (PLACEHOLDERS[scope]) return PLACEHOLDERS[scope];
    const base = scope.split(":")[0];
    if (PLACEHOLDERS[base]) return PLACEHOLDERS[base];
    if (labelHint) return `Search ${labelHint}…`;
    return "Search / filter list…";
  }

  function applyFilterToItems(items, rawQuery, countEl, clearBtn, emptyEl) {
    const q = String(rawQuery || "").trim();
    let shown = 0;
    for (const el of items) {
      const txt = el.dataset.llSearchText || el.textContent || "";
      const ok = !q || matchesQuery(txt, q);
      el.classList.toggle("ll-filter-hidden", !ok);
      if (ok) shown++;
    }
    if (clearBtn) clearBtn.classList.toggle("hidden", !q);
    if (countEl) {
      if (q) {
        countEl.textContent = `${shown} / ${items.length}`;
        countEl.classList.remove("hidden");
      } else {
        countEl.textContent = "";
        countEl.classList.add("hidden");
      }
    }
    if (emptyEl) {
      if (q && shown === 0) {
        emptyEl.textContent = `No matches for "${q}"`;
        emptyEl.classList.remove("hidden");
      } else {
        emptyEl.classList.add("hidden");
      }
    }
  }

  function buildFilterBar(scopeKey, placeholder, getItemsFn, insertEmptyInto) {
    const bar = document.createElement("div");
    bar.className = "ll-filter-bar";
    bar.dataset.llFilterKey = scopeKey;
    bar.innerHTML =
      `<span class="ll-filter-ico" aria-hidden="true">🔍</span>` +
      `<input type="search" class="ll-filter-input" placeholder="${placeholder.replace(/"/g, "&quot;")}" autocomplete="off" />` +
      `<span class="ll-filter-count hidden"></span>` +
      `<button type="button" class="ll-filter-clear hidden" title="Clear filter (Esc)" aria-label="Clear filter">×</button>`;

    const input = bar.querySelector(".ll-filter-input");
    const countEl = bar.querySelector(".ll-filter-count");
    const clearBtn = bar.querySelector(".ll-filter-clear");

    let emptyEl = null;
    if (insertEmptyInto) {
      emptyEl = document.createElement("div");
      emptyEl.className = "ll-filter-empty hidden";
      if (insertEmptyInto.tagName === "TBODY") {
        const cols = (insertEmptyInto.closest("table")?.querySelectorAll("thead th").length) || 6;
        const tr = document.createElement("tr");
        tr.className = "ll-filter-empty-row hidden";
        const td = document.createElement("td");
        td.colSpan = cols;
        td.className = "ll-filter-empty-cell";
        tr.appendChild(td);
        insertEmptyInto.appendChild(tr);
        emptyEl = {
          set textContent(v) { td.textContent = v; },
          classList: tr.classList,
        };
      } else {
        insertEmptyInto.appendChild(emptyEl);
      }
    }

    const saved = queryStore[scopeKey] || "";
    if (saved) input.value = saved;

    const run = () => {
      queryStore[scopeKey] = input.value;
      applyFilterToItems(getItemsFn(), input.value, countEl, clearBtn, emptyEl);
    };
    input.addEventListener("input", run);
    input.addEventListener("keydown", (e) => {
      if (e.key === "Escape" && input.value) {
        e.preventDefault();
        input.value = "";
        run();
      }
    });
    clearBtn.addEventListener("click", () => {
      input.value = "";
      run();
      input.focus();
    });

    if (saved) run();
    return bar;
  }

  function isRecordCard(card) {
    if (!card || card.classList.contains("kpi-card")) return false;
    return Boolean(card.querySelector(
      "[data-edit-disc],[data-del-disc],[data-edit-acc],[data-del-acc],[data-make-payment],[data-transfer-from]," +
      "[data-dg-course-edit],[data-dg-course-drop],[data-dg-person-edit],[data-dg-person-del]," +
      "[data-edit-shoe],[data-del-shoe],[data-edit-goal],[data-del-goal],[data-edit-vehicle],[data-del-vehicle]," +
      "[data-view-dg-round],[data-edit-dg-round],[data-del-dg-round],[data-edit-sub],[data-del-sub]," +
      "[data-edit-med],[data-del-med],[data-med-log],[data-edit-routine],[data-del-routine]," +
      "[data-edit-appt],[data-del-appt],[data-edit-upkeep],[data-del-upkeep],[data-edit-workout],[data-del-workout]," +
      "[data-edit-run],[data-del-run],[data-edit-shift],[data-del-shift],[data-edit-supp],[data-del-supp]," +
      "[data-edit-holding],[data-del-holding],[data-edit-paystub],[data-del-paystub],[data-edit-spark],[data-del-spark]"
    ));
  }

  function attachSpecialDiscGolfRounds(root, scope) {
    const cards = Array.from(root.querySelectorAll(".card")).filter((c) => c.querySelector("[data-view-dg-round]"));
    if (cards.length < 2) return false;
    const firstParent = cards[0].parentElement;
    if (!firstParent || firstParent.querySelector('.ll-filter-bar[data-ll-filter-key="disc_golf:rounds"]')) return true;
    const bar = buildFilterBar(
      scope,
      getPlaceholder(scope),
      () => Array.from(root.querySelectorAll(".card")).filter((c) => c.querySelector("[data-view-dg-round]")),
      firstParent
    );
    firstParent.insertBefore(bar, cards[0]);
    return true;
  }

  function attachAccounts(root, scope) {
    const cards = Array.from(root.querySelectorAll(".card")).filter((c) => c.querySelector("[data-edit-acc], [data-make-payment], [data-transfer-from]"));
    if (cards.length < 2) return false;
    if (root.querySelector('.ll-filter-bar[data-ll-filter-key="accounts"]')) return true;
    const firstGrid = cards[0].closest(".grid");
    const header = firstGrid ? (firstGrid.previousElementSibling || firstGrid) : cards[0];
    const bar = buildFilterBar(
      scope,
      getPlaceholder(scope),
      () => Array.from(root.querySelectorAll(".card")).filter((c) => c.querySelector("[data-edit-acc], [data-make-payment], [data-transfer-from]")),
      null
    );
    bar.style.marginBottom = "12px";
    header.parentElement.insertBefore(bar, header);
    return true;
  }

  function scanAndAttach() {
    const root = document.getElementById("content");
    if (!root) return;
    if (root.querySelector(".settings-shell, .simple-home-wrap, .mail-shell")) return;

    const scope = getActiveScope(root);
    const baseView = scope.split(":")[0];
    if (SKIP_VIEWS.has(baseView)) return;

    // 1. Disc Golf Rounds — single bar above all round cards, never inside per-round scorecards
    if (scope === "disc_golf:rounds") {
      attachSpecialDiscGolfRounds(root, scope);
      return;
    }

    // 2. Accounts — single bar filtering Cash / Investments / Debt cards together
    if (baseView === "accounts") {
      attachAccounts(root, scope);
      return;
    }

    // 3. Record card grids (My Bag, Courses, People, Shoes, Goals, Vehicles, etc.)
    const grids = Array.from(root.querySelectorAll(".grid"));
    const handledCards = new Set();
    grids.forEach((grid, gIdx) => {
      if (grid.closest(".modal, details, .settings-shell")) return;
      const kids = Array.from(grid.children).filter((ch) => ch.classList && ch.classList.contains("card") && isRecordCard(ch));
      if (kids.length < 2) return;
      const wrapCard = grid.closest(".card");
      if (wrapCard && hasExistingSearch(wrapCard)) return;
      if (grid.previousElementSibling && grid.previousElementSibling.classList.contains("ll-filter-bar")) return;
      const key = `${scope || baseView || "view"}:grid:${gIdx}`;
      const bar = buildFilterBar(
        key,
        getPlaceholder(scope),
        () => Array.from(grid.children).filter((ch) => ch.classList && ch.classList.contains("card") && isRecordCard(ch)),
        grid
      );
      grid.parentElement.insertBefore(bar, grid);
      kids.forEach((k) => handledCards.add(k));
    });

    // 4. Data tables (≥ 2 rows, skipping per-round scorecards, settings, existing search cards)
    const tables = Array.from(root.querySelectorAll("table"));
    tables.forEach((tbl, tIdx) => {
      if (tbl.closest(".modal, details, .dg-sc-wrap, .settings-shell, .cal-grid")) return;
      const card = tbl.closest(".card");
      if (card && (handledCards.has(card) || hasExistingSearch(card))) return;
      if (card && card.querySelector("[data-view-dg-round]")) return;
      const tbody = tbl.querySelector("tbody");
      if (!tbody) return;
      const rows = Array.from(tbody.querySelectorAll(":scope > tr:not(.ll-filter-empty-row)"));
      if (rows.length < 2) return;
      const wrap = tbl.closest(".table-wrap") || tbl;
      if (wrap.previousElementSibling && wrap.previousElementSibling.classList.contains("ll-filter-bar")) return;
      const titleEl = card && card.querySelector(".card-title");
      const labelHint = titleEl ? titleEl.textContent.replace(/\(\d+\)/g, "").trim().slice(0, 36) : "";
      const key = `${scope || baseView || "view"}:tbl:${tIdx}:${norm(labelHint).slice(0, 20)}`;
      const bar = buildFilterBar(
        key,
        getPlaceholder(scope, labelHint),
        () => Array.from(tbody.querySelectorAll(":scope > tr:not(.ll-filter-empty-row)")),
        tbody
      );
      wrap.parentElement.insertBefore(bar, wrap);
    });
  }

  function scheduleScan() {
    if (scheduled) return;
    scheduled = true;
    requestAnimationFrame(() => {
      scheduled = false;
      try { scanAndAttach(); } catch (e) { console.warn("UniversalFilter error:", e); }
    });
  }

  function init() {
    const root = document.getElementById("content");
    if (!root) return;
    if (observer) observer.disconnect();
    observer = new MutationObserver((mutations) => {
      for (const m of mutations) {
        if (m.type === "childList" && (m.addedNodes.length || m.removedNodes.length)) {
          const allSelf = Array.from(m.addedNodes).every((n) => n.nodeType === 1 && (n.classList?.contains("ll-filter-bar") || n.classList?.contains("ll-filter-empty") || n.classList?.contains("ll-filter-empty-row")));
          if (!allSelf) { scheduleScan(); break; }
        }
      }
    });
    observer.observe(root, { childList: true, subtree: false });
    // Also re-scan shortly after clicks on subtabs or view transitions
    document.addEventListener("click", (e) => {
      if (e.target && e.target.closest && e.target.closest(".subtab-btn, [data-view], [data-dg-tab], [data-run-tab], [data-sub-tab], [data-med-tab]")) {
        setTimeout(scheduleScan, 60);
        setTimeout(scheduleScan, 250);
      }
    });
    scheduleScan();
  }

  window.LifeLedgerUniversalFilter = { init, refresh: scheduleScan, matchesQuery };
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
