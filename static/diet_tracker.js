/* Full-fledged Diet, Nutrition, Macro, Hydration & Fasting Tracker for LifeLedger Desktop.
 * Disabled by default (feature_diet_tracker_enabled === "true" in Settings -> Features / Health).
 */
window.DietTrackerView = (function () {
  "use strict";

  const _ui = {
    tab: "today",
    foodQuery: "",
    foodCat: "all",
    fastTimer: null,
    calcResult: null,
  };

  const MEAL_META = [
    ["breakfast", "🌅 Breakfast"],
    ["lunch", "☀️ Lunch"],
    ["dinner", "🌙 Dinner"],
    ["snack", "🍎 Snacks"],
    ["drink", "🥤 Drinks & Water"],
  ];

  function esc(v) {
    return String(v ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function fmtNum(v, dec = 0) {
    const n = Number(v || 0);
    return Number.isFinite(n) ? (dec > 0 ? n.toFixed(dec) : String(Math.round(n))) : "0";
  }

  function fmtDur(mins) {
    const m = Math.max(0, Math.floor(Number(mins || 0)));
    const h = Math.floor(m / 60);
    const r = m % 60;
    return `${h}h ${String(r).padStart(2, "0")}m`;
  }

  function stopFastTimer() {
    if (_ui.fastTimer) { clearInterval(_ui.fastTimer); _ui.fastTimer = null; }
  }

  function bar(val, target, color, label, unit, isLimit = false) {
    const v = Math.max(0, Number(val || 0));
    const t = Math.max(1, Number(target || 1));
    const pct = Math.min(100, (v / t) * 100);
    const over = v > t;
    const fill = isLimit && over ? "#ef4444" : color;
    return `
      <div style="display:flex;flex-direction:column;gap:3px">
        <div style="display:flex;justify-content:space-between;font-size:11.5px">
          <span><strong>${esc(label)}</strong></span>
          <span class="num ${isLimit && over ? "neg" : "muted"}">${fmtNum(v, v % 1 ? 1 : 0)} / ${fmtNum(t)}${esc(unit)}</span>
        </div>
        <div class="progress-bar" style="height:7px"><div class="progress-fill" style="width:${pct.toFixed(1)}%;background:${fill}"></div></div>
      </div>`;
  }

  function renderWizard(data) {
    const presets = data.style_presets || {};
    return `
      <div class="card mb-16" style="border:1px solid rgba(16,185,129,0.45);background:rgba(16,185,129,0.06)">
        <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;margin-bottom:8px">
          <div>
            <div style="font-weight:800;font-size:15px">🥗 Welcome to Diet &amp; Nutrition Tracker — Quick Setup</div>
            <div class="muted" style="font-size:12px">Set your starting daily targets (you can change these or run the TDEE calculator anytime).</div>
          </div>
          <button type="button" class="btn btn-ghost btn-xs" id="diet-wiz-skip">Skip</button>
        </div>
        <form id="diet-wiz-form" style="display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:10px;align-items:end">
          <div class="form-field"><label>Goal</label>
            <select name="goal_mode">
              <option value="maintain">Maintain Weight</option>
              <option value="cut">Cut / Fat Loss</option>
              <option value="recomp">Body Recomp</option>
              <option value="bulk">Lean Bulk</option>
            </select>
          </div>
          <div class="form-field"><label>Diet Style</label>
            <select name="diet_style">
              ${Object.entries(presets).map(([k, p]) => `<option value="${esc(k)}">${esc(p.label)}</option>`).join("")}
            </select>
          </div>
          <div class="form-field"><label>Daily Calories</label><input type="number" name="daily_calories" min="800" max="10000" value="2000" /></div>
          <div class="form-field"><label>Water Goal (oz)</label><input type="number" name="water_goal_oz" min="16" max="300" value="80" /></div>
          <button type="submit" class="btn btn-primary btn-sm">Save &amp; Start Tracking ✓</button>
        </form>
      </div>`;
  }

  function renderTodayTab(data) {
    const g = data.goals || {};
    const t = data.totals || {};
    const rem = Number(data.remaining_calories || 0);
    const calPct = Math.min(100, (Number(t.calories || 0) / Math.max(1, Number(g.daily_calories || 2000))) * 100);
    const over = rem < 0;
    const ms = data.macro_split_pct || {};

    return `
      <div class="grid g-2 mb-16">
        <div class="card" style="border-left:4px solid ${over ? "#ef4444" : "var(--green,#00c805)"}">
          <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:10px;flex-wrap:wrap;margin-bottom:8px">
            <div>
              <div class="muted" style="font-size:11.5px;text-transform:uppercase;letter-spacing:.04em">Calories Remaining</div>
              <div style="font-size:32px;font-weight:800;line-height:1.1" class="num ${over ? "neg" : "pos"}">${over ? `-${fmtNum(Math.abs(rem))}` : fmtNum(rem)} <span style="font-size:14px;font-weight:600" class="muted">kcal</span></div>
            </div>
            <div style="text-align:right;font-size:12px" class="muted num">
              Goal: <strong>${fmtNum(g.daily_calories)}</strong><br/>
              Eaten: <strong>${fmtNum(t.calories)}</strong><br/>
              Burned: <strong class="pos">+${fmtNum(data.workout_calories_burned)}</strong>
            </div>
          </div>
          <div class="progress-bar" style="height:10px;margin-bottom:12px"><div class="progress-fill" style="width:${calPct.toFixed(1)}%;background:${over ? "#ef4444" : "var(--green,#00c805)"}"></div></div>
          <div style="display:grid;grid-template-columns:1fr 1fr 1fr;gap:10px">
            ${bar(t.protein_g, g.protein_g, "#3b82f6", "Protein", "g")}
            ${bar(t.carbs_g, g.carbs_g, "#f59e0b", "Carbs", "g")}
            ${bar(t.fat_g, g.fat_g, "#ec4899", "Fat", "g")}
          </div>
          <div class="muted" style="font-size:11px;margin-top:8px">
            Macro split: <strong>${ms.protein || 0}% P</strong> • <strong>${ms.carbs || 0}% C</strong> • <strong>${ms.fat || 0}% F</strong> • Net: <strong>${fmtNum(data.net_calories)} kcal</strong>
          </div>
        </div>

        <div class="card" style="display:flex;flex-direction:column;gap:10px">
          <div style="font-weight:700;font-size:13.5px">💧 Hydration &amp; Micronutrients</div>
          ${bar(data.effective_water_oz, g.water_goal_oz, "#06b6d4", "Water", " oz")}
          <div style="display:flex;gap:6px;flex-wrap:wrap">
            <button type="button" class="btn btn-ghost btn-xs" data-diet-water="8">+8 oz</button>
            <button type="button" class="btn btn-ghost btn-xs" data-diet-water="16">+16 oz</button>
            <button type="button" class="btn btn-ghost btn-xs" data-diet-water="24">+24 oz</button>
            <button type="button" class="btn btn-ghost btn-xs" id="diet-btn-sync-water" title="Push today's water total to Health & Wellness">⇄ Sync to Wellness</button>
          </div>
          ${bar(t.fiber_g, g.fiber_g, "#10b981", "Fiber", "g")}
          ${bar(t.sugar_g, g.sugar_limit_g, "#f59e0b", "Sugar (limit)", "g", true)}
          ${bar(t.sodium_mg, g.sodium_limit_mg, "#a855f7", "Sodium (limit)", " mg", true)}
        </div>
      </div>

      <div style="display:flex;gap:8px;flex-wrap:wrap;margin-bottom:12px">
        <button type="button" class="btn btn-primary btn-sm" data-diet-add-meal="breakfast">+ Log Food / Meal</button>
        <button type="button" class="btn btn-ghost btn-sm" id="diet-btn-copy-yest">⧉ Copy Yesterday's Meals</button>
        <button type="button" class="btn btn-ghost btn-sm" data-diet-tab="foods">🍳 Browse 60+ Foods</button>
        ${data.active_fast ? `<button type="button" class="btn btn-ghost btn-sm" data-diet-tab="fasting" style="border-color:rgba(245,158,11,0.5)">⏱ Fasting (${fmtDur(data.active_fast.elapsed_mins)} / ${fmtNum(data.active_fast.target_hours)}h)</button>` : ""}
      </div>

      <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(320px,1fr));gap:12px">
        ${MEAL_META.map(([key, label]) => {
          const grp = (data.by_meal && data.by_meal[key]) || { items: [], calories: 0, protein_g: 0, carbs_g: 0, fat_g: 0 };
          return `
            <div class="card">
              <div class="card-header" style="margin-bottom:8px;gap:8px">
                <div>
                  <div class="card-title" style="font-size:14px">${label}</div>
                  <div class="muted num" style="font-size:11px">${fmtNum(grp.calories)} kcal • P ${fmtNum(grp.protein_g)}g / C ${fmtNum(grp.carbs_g)}g / F ${fmtNum(grp.fat_g)}g</div>
                </div>
                <button type="button" class="btn btn-ghost btn-xs" data-diet-add-meal="${key}">+ Add</button>
              </div>
              ${grp.items.length ? grp.items.map((it) => `
                <div class="list-row" style="gap:8px">
                  <div style="min-width:0;flex:1">
                    <div class="list-title">${it.is_favorite ? "⭐ " : ""}${esc(it.name)}${it.brand ? ` <span class="muted" style="font-weight:400;font-size:11.5px">(${esc(it.brand)})</span>` : ""}</div>
                    <div class="list-sub">${esc(it.servings)} ${esc(it.serving_unit || "srv")} • P ${fmtNum(it.protein_g)}g • C ${fmtNum(it.carbs_g)}g • F ${fmtNum(it.fat_g)}g${it.water_oz > 0 ? ` • ${fmtNum(it.water_oz)}oz water` : ""}</div>
                  </div>
                  <div style="display:flex;gap:4px;align-items:center;flex-shrink:0">
                    <strong class="num" style="font-size:12.5px;margin-right:4px">${fmtNum(it.calories)}</strong>
                    <button type="button" class="btn btn-ghost btn-xs" data-diet-edit-entry="${it.id}" title="Edit">✎</button>
                    <button type="button" class="btn btn-ghost btn-xs" data-diet-del-entry="${it.id}" title="Delete">×</button>
                  </div>
                </div>`).join("") : `<div class="muted" style="font-size:12px;padding:6px 0">Nothing logged yet.</div>`}
            </div>`;
        }).join("")}
      </div>`;
  }

  function renderFoodsTab(data) {
    const q = (_ui.foodQuery || "").trim().toLowerCase();
    const cat = _ui.foodCat || "all";
    const personal = (data.foods || []).filter((f) => {
      if (cat === "favorites" && !f.is_favorite) return false;
      if (cat !== "all" && cat !== "favorites" && f.category !== cat) return false;
      if (q && !(`${f.name} ${f.brand || ""}`.toLowerCase().includes(q))) return false;
      return true;
    });
    const catalog = (data.catalog || []).filter((f) => {
      if (cat === "favorites") return false;
      if (cat !== "all" && f.category !== cat) return false;
      if (q && !f.name.toLowerCase().includes(q)) return false;
      return true;
    });
    const cats = [["all", "All"], ["favorites", "⭐ Favorites"], ["protein", "Protein"], ["dairy", "Dairy"], ["grain", "Grains"], ["produce", "Produce"], ["snack", "Snacks"], ["meal", "Meals"], ["drink", "Drinks"]];
    return `
      <div class="card mb-16">
        <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center;justify-content:space-between;margin-bottom:10px">
          <input type="search" id="diet-food-search" placeholder="Search saved foods or 60+ built-in staples…" value="${esc(_ui.foodQuery)}" style="flex:1;min-width:220px" />
          <button type="button" class="btn btn-primary btn-sm" id="diet-btn-add-food">+ New Custom Food</button>
        </div>
        <div style="display:flex;gap:6px;flex-wrap:wrap">
          ${cats.map(([k, l]) => `<button type="button" class="btn ${cat === k ? "btn-primary" : "btn-ghost"} btn-xs" data-diet-food-cat="${k}">${l}</button>`).join("")}
        </div>
      </div>

      <div class="card mb-16">
        <div class="card-header"><div class="card-title">⭐ My Saved Foods (${personal.length})</div></div>
        ${personal.length ? personal.map((f) => `
          <div class="list-row">
            <div style="flex:1;min-width:0">
              <div class="list-title">${f.is_favorite ? "⭐ " : ""}${esc(f.name)}${f.brand ? ` <span class="muted" style="font-size:11px">(${esc(f.brand)})</span>` : ""}</div>
              <div class="list-sub">${esc(f.serving_size)} • ${fmtNum(f.calories)} kcal • P ${fmtNum(f.protein_g)}g / C ${fmtNum(f.carbs_g)}g / F ${fmtNum(f.fat_g)}g${f.use_count ? ` • Used ${f.use_count}×` : ""}</div>
            </div>
            <div style="display:flex;gap:5px">
              <button type="button" class="btn btn-primary btn-xs" data-diet-log-personal="${f.id}">+ Log</button>
              <button type="button" class="btn btn-ghost btn-xs" data-diet-edit-food="${f.id}">✎</button>
              <button type="button" class="btn btn-ghost btn-xs" data-diet-del-food="${f.id}">×</button>
            </div>
          </div>`).join("") : `<div class="muted" style="font-size:12.5px">No custom foods matching this filter yet. Click <strong>+ New Custom Food</strong> or tick "Save to Food Library" when logging a meal.</div>`}
      </div>

      <div class="card">
        <div class="card-header"><div class="card-title">📚 Offline Staples Catalog (${catalog.length})</div><span class="muted" style="font-size:11px">Built-in • Zero internet required</span></div>
        <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(270px,1fr));gap:8px">
          ${catalog.map((f) => {
            const idx = (data.catalog || []).indexOf(f);
            return `<div style="background:var(--surface-2);border:1px solid var(--border-subtle);border-radius:9px;padding:9px 11px;display:flex;justify-content:space-between;align-items:center;gap:8px">
              <div style="min-width:0">
                <div style="font-weight:700;font-size:12.5px">${esc(f.name)}</div>
                <div class="muted" style="font-size:11px">${esc(f.serving_size)} • <strong>${fmtNum(f.calories)} kcal</strong> • P${fmtNum(f.protein_g)}/C${fmtNum(f.carbs_g)}/F${fmtNum(f.fat_g)}</div>
              </div>
              <button type="button" class="btn btn-ghost btn-xs" data-diet-log-catalog="${idx}">+ Log</button>
            </div>`;
          }).join("")}
        </div>
      </div>`;
  }

  function renderFastingTab(data) {
    const af = data.active_fast;
    const hist = data.fast_history || [];
    return `
      <div class="card mb-16" style="border-left:4px solid ${af ? "#f59e0b" : "var(--border)"}">
        <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px;margin-bottom:10px">
          <div>
            <h3 style="margin:0">⏱ Intermittent Fasting Timer</h3>
            <div class="muted" style="font-size:12px">${af ? `Active ${esc(af.fast_type)} fast started ${esc(af.start_at.replace("T", " "))}` : "Choose a fasting window to start your timer."}</div>
          </div>
          ${af ? `<span class="badge badge-amber" id="diet-fast-live-pct">${af.progress_pct}%</span>` : ""}
        </div>
        ${af ? `
          <div style="font-size:34px;font-weight:800;margin:6px 0" class="num" id="diet-fast-live-clock">${fmtDur(af.elapsed_mins)}</div>
          <div class="muted" style="font-size:12px;margin-bottom:8px" id="diet-fast-live-rem">Goal: ${fmtNum(af.target_hours)}h • Remaining: ${fmtDur(af.remaining_mins)}</div>
          <div class="progress-bar" style="height:10px;margin-bottom:12px"><div class="progress-fill" id="diet-fast-live-bar" style="width:${af.progress_pct}%;background:#f59e0b"></div></div>
          <div style="display:flex;gap:8px;flex-wrap:wrap">
            <button type="button" class="btn btn-primary btn-sm" id="diet-btn-fast-finish" data-fast-id="${af.id}">✓ End &amp; Complete Fast</button>
            <button type="button" class="btn btn-ghost btn-sm" id="diet-btn-fast-cancel" data-fast-id="${af.id}">✕ Cancel Fast</button>
          </div>` : `
          <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center">
            ${[["16:8", 16], ["18:6", 18], ["20:4", 20], ["OMAD 23:1", 23]].map(([lbl, h]) => `<button type="button" class="btn btn-primary btn-sm" data-diet-start-fast="${h}|${lbl}">▶ Start ${lbl}</button>`).join("")}
            <div style="display:flex;gap:6px;align-items:center">
              <input type="number" id="diet-fast-custom-hrs" min="1" max="96" value="14" style="width:74px" />
              <button type="button" class="btn btn-ghost btn-sm" id="diet-btn-fast-custom">Start Custom (h)</button>
            </div>
          </div>`}
      </div>

      <div class="card">
        <div class="card-header"><div class="card-title">Recent Fasting History (${hist.length})</div></div>
        ${hist.length ? hist.map((f) => {
          let durTxt = "—";
          try {
            if (f.start_at && f.end_at) durTxt = fmtDur((new Date(f.end_at) - new Date(f.start_at)) / 60000);
          } catch {}
          return `<div class="list-row">
            <div><div class="list-title">${esc(f.fast_type || `${f.target_hours}h`)} <span class="badge ${f.status === "completed" ? "badge-green" : "badge-neutral"}" style="font-size:10px">${esc(f.status)}</span></div><div class="list-sub">${esc((f.start_at || "").replace("T", " "))} → ${esc((f.end_at || "").replace("T", " "))}</div></div>
            <div style="display:flex;gap:6px;align-items:center"><strong class="num">${durTxt}</strong><button type="button" class="btn btn-ghost btn-xs" data-diet-del-fast="${f.id}">×</button></div>
          </div>`;
        }).join("") : `<div class="muted" style="font-size:12.5px">No completed fasts logged yet.</div>`}
      </div>`;
  }

  function renderTrendsTab(data) {
    const t14 = data.trend_14 || [];
    const goal = Math.max(800, Number((data.goals && data.goals.daily_calories) || 2000));
    const maxCal = Math.max(goal * 1.15, ...t14.map((x) => Number(x.calories || 0)), 1);
    const avg = data.avg_7d || {};
    const top = data.top_foods || [];
    const goalLineY = 140 - (goal / maxCal) * 120;

    return `
      <div class="grid g-4 mb-16">
        <div class="card"><div class="muted" style="font-size:11px">Logging Streak</div><div style="font-size:24px;font-weight:800" class="pos">🔥 ${data.streak_days}d</div></div>
        <div class="card"><div class="muted" style="font-size:11px">7-Day Avg Calories</div><div style="font-size:24px;font-weight:800" class="num">${fmtNum(avg.calories)}</div><div class="muted" style="font-size:11px">${avg.logged_days || 0} logged day(s)</div></div>
        <div class="card"><div class="muted" style="font-size:11px">7-Day Avg Protein</div><div style="font-size:24px;font-weight:800;color:#3b82f6" class="num">${fmtNum(avg.protein_g)}g</div></div>
        <div class="card"><div class="muted" style="font-size:11px">7-Day Avg C / F</div><div style="font-size:20px;font-weight:800" class="num">${fmtNum(avg.carbs_g)}g / ${fmtNum(avg.fat_g)}g</div></div>
      </div>

      <div class="card mb-16">
        <div class="card-header"><div class="card-title">14-Day Calories vs Daily Goal (${fmtNum(goal)} kcal)</div></div>
        <svg viewBox="0 0 700 175" style="width:100%;height:auto;max-height:220px">
          <line x1="20" y1="${goalLineY.toFixed(1)}" x2="690" y2="${goalLineY.toFixed(1)}" stroke="#94a3b8" stroke-dasharray="4 4" stroke-width="1.2" />
          ${t14.map((d, idx) => {
            const h = (Number(d.calories || 0) / maxCal) * 120;
            const x = 28 + idx * 47;
            const y = 140 - h;
            const over = d.calories > goal;
            const col = d.calories <= 0 ? "rgba(148,163,184,0.22)" : over ? "#ef4444" : "#10b981";
            return `<g>
              <rect x="${x}" y="${y.toFixed(1)}" width="30" height="${Math.max(2, h).toFixed(1)}" rx="5" fill="${col}"><title>${esc(d.date)}: ${fmtNum(d.calories)} kcal</title></rect>
              <text x="${x + 15}" y="158" text-anchor="middle" fill="var(--text-muted,#94a3b8)" font-size="9.5">${esc(d.label)}</text>
              ${d.calories > 0 ? `<text x="${x + 15}" y="${Math.max(12, y - 4).toFixed(1)}" text-anchor="middle" fill="var(--text,#e2e8f0)" font-size="8.5">${fmtNum(d.calories)}</text>` : ""}
            </g>`;
          }).join("")}
        </svg>
      </div>

      <div class="card">
        <div class="card-header"><div class="card-title">🏆 Most Frequently Logged Foods</div></div>
        ${top.length ? top.map((f) => `<div class="list-row"><div><div class="list-title">${esc(f.name)}</div><div class="list-sub">Avg ${fmtNum(f.avg_cal)} kcal • Avg ${fmtNum(f.avg_p)}g protein</div></div><span class="badge badge-blue">${f.count}×</span></div>`).join("") : `<div class="muted" style="font-size:12.5px">Log a few meals to see your top foods!</div>`}
      </div>`;
  }

  function renderGoalsTab(data) {
    const g = data.goals || {};
    const presets = data.style_presets || {};
    const cr = _ui.calcResult;
    return `
      <div class="grid g-2">
        <div class="card">
          <h3 style="margin:0 0 10px">🎯 Daily Targets &amp; Preferences</h3>
          <form id="diet-goals-form" class="form-grid">
            <div class="form-field"><label>Goal Mode</label>
              <select name="goal_mode">
                ${[["maintain", "Maintain Weight"], ["cut", "Cut / Fat Loss"], ["recomp", "Body Recomp"], ["bulk", "Lean Bulk"]].map(([k, l]) => `<option value="${k}" ${g.goal_mode === k ? "selected" : ""}>${l}</option>`).join("")}
              </select>
            </div>
            <div class="form-field"><label>Diet Style</label>
              <select name="diet_style">
                ${Object.entries(presets).map(([k, p]) => `<option value="${esc(k)}" ${g.diet_style === k ? "selected" : ""}>${esc(p.label)} (${esc(p.desc)})</option>`).join("")}
              </select>
            </div>
            <div class="form-field"><label>Daily Calories</label><input type="number" name="daily_calories" min="800" max="10000" value="${fmtNum(g.daily_calories)}" /></div>
            <div class="form-field"><label>Protein Goal (g)</label><input type="number" name="protein_g" min="20" max="600" value="${fmtNum(g.protein_g)}" /></div>
            <div class="form-field"><label>Carbs Goal (g)</label><input type="number" name="carbs_g" min="0" max="1200" value="${fmtNum(g.carbs_g)}" /></div>
            <div class="form-field"><label>Fat Goal (g)</label><input type="number" name="fat_g" min="15" max="400" value="${fmtNum(g.fat_g)}" /></div>
            <div class="form-field"><label>Fiber Goal (g)</label><input type="number" name="fiber_g" min="0" max="150" value="${fmtNum(g.fiber_g)}" /></div>
            <div class="form-field"><label>Sugar Limit (g)</label><input type="number" name="sugar_limit_g" min="0" max="300" value="${fmtNum(g.sugar_limit_g)}" /></div>
            <div class="form-field"><label>Sodium Limit (mg)</label><input type="number" name="sodium_limit_mg" min="500" max="10000" value="${fmtNum(g.sodium_limit_mg)}" /></div>
            <div class="form-field"><label>Water Goal (oz)</label><input type="number" name="water_goal_oz" min="16" max="400" value="${fmtNum(g.water_goal_oz)}" /></div>
            <div class="form-field"><label>Default Fast Window (hrs)</label><input type="number" name="fasting_window_hrs" min="8" max="72" value="${fmtNum(g.fasting_window_hrs || 16)}" /></div>
            <div class="form-field full"><label class="checkbox-row"><input type="checkbox" name="fasting_enabled" ${g.fasting_enabled ? "checked" : ""} /> Enable Intermittent Fasting reminders/focus</label></div>
            <div class="form-field full" style="display:flex;justify-content:flex-end"><button type="submit" class="btn btn-primary btn-sm">💾 Save Nutrition Goals</button></div>
          </form>
        </div>

        <div class="card">
          <h3 style="margin:0 0 6px">🧮 TDEE &amp; Macro Calculator (Mifflin-St Jeor)</h3>
          <div class="muted" style="font-size:11.5px;margin-bottom:10px">Estimate daily maintenance &amp; target macros based on your stats.</div>
          <form id="diet-calc-form" class="form-grid">
            <div class="form-field"><label>Weight (lbs)</label><input type="number" name="weight_lbs" value="${esc(data.wellness_weight_lbs || 170)}" min="65" max="600" step="0.5" /></div>
            <div class="form-field"><label>Height (inches)</label><input type="number" name="height_in" value="69" min="48" max="96" step="0.5" /></div>
            <div class="form-field"><label>Age</label><input type="number" name="age" value="26" min="14" max="100" /></div>
            <div class="form-field"><label>Sex</label><select name="sex"><option value="male">Male</option><option value="female">Female</option></select></div>
            <div class="form-field"><label>Activity Level</label>
              <select name="activity_level">
                <option value="sedentary">Sedentary (desk)</option>
                <option value="light">Light (1–3d/wk)</option>
                <option value="moderate" selected>Moderate (3–5d/wk)</option>
                <option value="active">Active (6–7d/wk)</option>
                <option value="athlete">Athlete / Manual Job</option>
              </select>
            </div>
            <div class="form-field"><label>Goal</label>
              <select name="goal_mode">
                <option value="maintain">Maintain</option>
                <option value="cut">Cut (-500)</option>
                <option value="recomp">Recomp (-150)</option>
                <option value="bulk">Bulk (+300)</option>
              </select>
            </div>
            <div class="form-field full"><label>Diet Style Preset</label>
              <select name="diet_style">${Object.entries(presets).map(([k, p]) => `<option value="${esc(k)}">${esc(p.label)} — ${esc(p.desc)}</option>`).join("")}</select>
            </div>
            <div class="form-field full"><button type="submit" class="btn btn-ghost btn-sm" style="width:100%;justify-content:center">Calculate Targets</button></div>
          </form>
          ${cr ? `
            <div style="margin-top:12px;background:rgba(16,185,129,0.09);border:1px solid rgba(16,185,129,0.35);border-radius:10px;padding:11px;font-size:12.5px">
              BMR: <strong>${cr.bmr}</strong> • TDEE: <strong>${cr.tdee} kcal</strong><br/>
              Recommended: <strong>${fmtNum(cr.daily_calories)} kcal</strong> • P <strong>${cr.protein_g}g</strong> / C <strong>${cr.carbs_g}g</strong> / F <strong>${cr.fat_g}g</strong> • Fiber ${cr.fiber_g}g • Water ${cr.water_goal_oz}oz
              <div style="margin-top:8px"><button type="button" class="btn btn-primary btn-xs" id="diet-btn-apply-calc">✓ Apply to My Goals</button></div>
            </div>` : ""}
        </div>
      </div>`;
  }

  function renderView(data, state) {
    const st = (state && state.meta && state.meta.settings) || {};
    const wizDone = st.diet_wizard_done === "true";
    const tabs = [
      ["today", "📅 Today's Log"],
      ["foods", `🍳 Food Library (${(data.foods || []).length + (data.catalog || []).length})`],
      ["fasting", data.active_fast ? "⏱ Fasting ●" : "⏱ Fasting"],
      ["trends", "📊 Trends & Analytics"],
      ["goals", "🎯 Goals & Calculator"],
    ];
    let body = "";
    if (_ui.tab === "foods") body = renderFoodsTab(data);
    else if (_ui.tab === "fasting") body = renderFastingTab(data);
    else if (_ui.tab === "trends") body = renderTrendsTab(data);
    else if (_ui.tab === "goals") body = renderGoalsTab(data);
    else body = renderTodayTab(data);

    return `
      <div class="card mb-16" style="padding:13px 16px">
        <div style="display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap">
          <div>
            <div style="font-size:16px;font-weight:800">🥗 Diet &amp; Nutrition Tracker</div>
            <div class="muted" style="font-size:12px">${esc(data.day_label)} • 🔥 ${data.streak_days}d streak • Offline-first (E2EE synced)</div>
          </div>
          <div style="display:flex;gap:6px;align-items:center;flex-wrap:wrap">
            <button type="button" class="btn btn-ghost btn-xs" id="diet-date-prev">‹</button>
            <input type="date" id="diet-date-picker" value="${esc(data.date)}" class="input" style="width:auto" />
            <button type="button" class="btn btn-ghost btn-xs" id="diet-date-today">Today</button>
            <button type="button" class="btn btn-ghost btn-xs" id="diet-date-next">›</button>
          </div>
        </div>
        <div style="display:flex;gap:6px;flex-wrap:wrap;margin-top:10px;border-top:1px solid var(--border-subtle);padding-top:10px">
          <div class="subtabs">${tabs.map(([id, lbl]) => `<button type="button" class="subtab-btn ${_ui.tab === id ? "active" : ""}" data-diet-tab="${id}">${lbl}</button>`).join("")}</div>
        </div>
      </div>
      ${!wizDone && _ui.tab === "today" ? renderWizard(data) : ""}
      ${body}`;
  }

  function openEntryModal({ preset, existing, mealType, data, api, toast, openModal, closeModal, renderCurrentView }) {
    const src = existing || preset || {};
    const mType = (existing && existing.meal_type) || mealType || "breakfast";
    openModal(existing ? `Edit: ${existing.name}` : "Log Food / Meal", `
      <form id="diet-entry-modal-form" class="form-grid">
        <div class="form-field"><label>Meal Type</label>
          <select name="meal_type">
            ${MEAL_META.map(([k, l]) => `<option value="${k}" ${mType === k ? "selected" : ""}>${esc(l)}</option>`).join("")}
          </select>
        </div>
        <div class="form-field"><label>Date</label><input type="date" name="date" value="${esc((existing && existing.date) || data.date)}" /></div>
        <div class="form-field full"><label>Food / Meal Name *</label><input name="name" required value="${esc(src.name || "")}" placeholder="e.g. Chicken Burrito Bowl" /></div>
        <div class="form-field"><label>Brand (optional)</label><input name="brand" value="${esc(src.brand || "")}" /></div>
        <div class="form-field"><label>Servings</label><input type="number" step="0.1" min="0.1" name="servings" id="dm-servings" value="${esc(src.servings || 1)}" /></div>
        <div class="form-field"><label>Unit</label><input name="serving_unit" value="${esc(src.serving_unit || src.serving_size || "serving")}" /></div>
        <div class="form-field"><label>Calories (kcal)</label><input type="number" step="1" min="0" name="calories" id="dm-cal" value="${fmtNum(src.calories || 0)}" /></div>
        <div class="form-field"><label>Protein (g)</label><input type="number" step="0.1" min="0" name="protein_g" id="dm-p" value="${esc(src.protein_g ?? 0)}" /></div>
        <div class="form-field"><label>Carbs (g)</label><input type="number" step="0.1" min="0" name="carbs_g" id="dm-c" value="${esc(src.carbs_g ?? 0)}" /></div>
        <div class="form-field"><label>Fat (g)</label><input type="number" step="0.1" min="0" name="fat_g" id="dm-f" value="${esc(src.fat_g ?? 0)}" /></div>
        <div class="form-field"><label>Fiber (g)</label><input type="number" step="0.1" min="0" name="fiber_g" id="dm-fib" value="${esc(src.fiber_g ?? 0)}" /></div>
        <div class="form-field"><label>Sugar (g)</label><input type="number" step="0.1" min="0" name="sugar_g" id="dm-sug" value="${esc(src.sugar_g ?? 0)}" /></div>
        <div class="form-field"><label>Sodium (mg)</label><input type="number" step="1" min="0" name="sodium_mg" id="dm-sod" value="${esc(src.sodium_mg ?? 0)}" /></div>
        <div class="form-field"><label>Water (oz)</label><input type="number" step="1" min="0" name="water_oz" value="${esc(src.water_oz ?? 0)}" /></div>
        <div class="form-field full"><label>Notes</label><input name="notes" value="${esc(src.notes || "")}" placeholder="How you felt, restaurant, prep notes…" /></div>
        ${!existing ? `<div class="form-field full" style="display:flex;gap:14px;flex-wrap:wrap">
          <label class="checkbox-row"><input type="checkbox" name="save_to_library" /> Save to My Food Library</label>
          <label class="checkbox-row"><input type="checkbox" name="is_favorite" ${src.is_favorite ? "checked" : ""} /> ⭐ Favorite</label>
        </div>` : `<div class="form-field full"><label class="checkbox-row"><input type="checkbox" name="is_favorite" ${src.is_favorite ? "checked" : ""} /> ⭐ Favorite</label></div>`}
        <div class="modal-actions full">
          <button type="button" class="btn btn-ghost" id="dm-cancel">Cancel</button>
          <button type="submit" class="btn btn-primary">${existing ? "Save Changes" : "Log Entry"}</button>
        </div>
      </form>`, false, { skipAutoMode: true, skipDraft: true });

    // Live serving multiplier scaling when opened from a food preset
    if (preset && !existing) {
      const base = {
        cal: Number(preset.calories || 0), p: Number(preset.protein_g || 0), c: Number(preset.carbs_g || 0),
        f: Number(preset.fat_g || 0), fib: Number(preset.fiber_g || 0), sug: Number(preset.sugar_g || 0), sod: Number(preset.sodium_mg || 0),
      };
      const srvInp = document.getElementById("dm-servings");
      if (srvInp) srvInp.oninput = () => {
        const s = Math.max(0.1, Number(srvInp.value || 1));
        document.getElementById("dm-cal").value = Math.round(base.cal * s);
        document.getElementById("dm-p").value = (base.p * s).toFixed(1);
        document.getElementById("dm-c").value = (base.c * s).toFixed(1);
        document.getElementById("dm-f").value = (base.f * s).toFixed(1);
        document.getElementById("dm-fib").value = (base.fib * s).toFixed(1);
        document.getElementById("dm-sug").value = (base.sug * s).toFixed(1);
        document.getElementById("dm-sod").value = Math.round(base.sod * s);
      };
    }
    document.getElementById("dm-cancel")?.addEventListener("click", closeModal);
    document.getElementById("diet-entry-modal-form")?.addEventListener("submit", async (ev) => {
      ev.preventDefault();
      const fd = new FormData(ev.target);
      const body = Object.fromEntries(fd.entries());
      if (existing) body.id = existing.id;
      if (preset && preset.id && !existing) body.food_id = preset.id;
      body.save_to_library = ev.target.save_to_library ? ev.target.save_to_library.checked : false;
      body.is_favorite = ev.target.is_favorite ? ev.target.is_favorite.checked : false;
      try {
        await api("/api/diet/entries", { method: "POST", body: JSON.stringify(body) });
        closeModal();
        toast(existing ? "Meal updated ✓" : `Logged ${body.name} ✓`);
        renderCurrentView();
      } catch (err) { toast(err.message, true); }
    });
  }

  function openFoodModal({ existing, api, toast, openModal, closeModal, renderCurrentView }) {
    const f = existing || {};
    openModal(existing ? `Edit Food: ${f.name}` : "Add Custom Food", `
      <form id="diet-food-modal-form" class="form-grid">
        <div class="form-field full"><label>Food Name *</label><input name="name" required value="${esc(f.name || "")}" /></div>
        <div class="form-field"><label>Brand</label><input name="brand" value="${esc(f.brand || "")}" /></div>
        <div class="form-field"><label>Serving Size</label><input name="serving_size" value="${esc(f.serving_size || "1 serving")}" /></div>
        <div class="form-field"><label>Category</label>
          <select name="category">
            ${["protein", "dairy", "grain", "produce", "snack", "meal", "drink", "other"].map((c) => `<option value="${c}" ${f.category === c ? "selected" : ""}>${c}</option>`).join("")}
          </select>
        </div>
        <div class="form-field"><label>Calories</label><input type="number" step="1" name="calories" value="${fmtNum(f.calories || 0)}" /></div>
        <div class="form-field"><label>Protein (g)</label><input type="number" step="0.1" name="protein_g" value="${esc(f.protein_g ?? 0)}" /></div>
        <div class="form-field"><label>Carbs (g)</label><input type="number" step="0.1" name="carbs_g" value="${esc(f.carbs_g ?? 0)}" /></div>
        <div class="form-field"><label>Fat (g)</label><input type="number" step="0.1" name="fat_g" value="${esc(f.fat_g ?? 0)}" /></div>
        <div class="form-field"><label>Fiber (g)</label><input type="number" step="0.1" name="fiber_g" value="${esc(f.fiber_g ?? 0)}" /></div>
        <div class="form-field"><label>Sugar (g)</label><input type="number" step="0.1" name="sugar_g" value="${esc(f.sugar_g ?? 0)}" /></div>
        <div class="form-field"><label>Sodium (mg)</label><input type="number" step="1" name="sodium_mg" value="${esc(f.sodium_mg ?? 0)}" /></div>
        <div class="form-field full"><label class="checkbox-row"><input type="checkbox" name="is_favorite" ${f.is_favorite ? "checked" : ""} /> ⭐ Mark as Favorite</label></div>
        <div class="modal-actions full">
          <button type="button" class="btn btn-ghost" id="dfm-cancel">Cancel</button>
          <button type="submit" class="btn btn-primary">${existing ? "Save Food" : "Add to Library"}</button>
        </div>
      </form>`, false, { skipAutoMode: true, skipDraft: true });
    document.getElementById("dfm-cancel")?.addEventListener("click", closeModal);
    document.getElementById("diet-food-modal-form")?.addEventListener("submit", async (ev) => {
      ev.preventDefault();
      const body = Object.fromEntries(new FormData(ev.target).entries());
      if (existing) body.id = existing.id;
      body.is_favorite = ev.target.is_favorite.checked;
      try {
        await api("/api/diet/foods", { method: "POST", body: JSON.stringify(body) });
        closeModal();
        toast("Saved to Food Library ✓");
        renderCurrentView();
      } catch (err) { toast(err.message, true); }
    });
  }

  function wireEvents({ data, state, api, toast, openModal, closeModal, renderCurrentView }) {
    stopFastTimer();

    if (_ui.tab === "fasting" && data.active_fast) {
      const startMs = new Date(data.active_fast.start_at).getTime();
      const tgtMins = Math.max(60, Number(data.active_fast.target_hours || 16) * 60);
      _ui.fastTimer = setInterval(() => {
        const clk = document.getElementById("diet-fast-live-clock");
        if (!clk) { stopFastTimer(); return; }
        const elMins = Math.max(0, Math.floor((Date.now() - startMs) / 60000));
        const remMins = Math.max(0, tgtMins - elMins);
        const pct = Math.min(100, (elMins / tgtMins) * 100).toFixed(1);
        clk.textContent = fmtDur(elMins);
        const rm = document.getElementById("diet-fast-live-rem");
        if (rm) rm.textContent = `Goal: ${fmtNum(data.active_fast.target_hours)}h • Remaining: ${fmtDur(remMins)}`;
        const bp = document.getElementById("diet-fast-live-pct");
        if (bp) bp.textContent = `${pct}%`;
        const bb = document.getElementById("diet-fast-live-bar");
        if (bb) bb.style.width = `${pct}%`;
      }, 15000);
    }

    document.querySelectorAll("[data-diet-tab]").forEach((b) => {
      b.onclick = () => { _ui.tab = b.dataset.dietTab; renderCurrentView(); };
    });

    const shiftDate = (days) => {
      const d = new Date(`${data.date}T12:00:00`);
      d.setDate(d.getDate() + days);
      state.dietDate = `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
      renderCurrentView();
    };
    document.getElementById("diet-date-prev")?.addEventListener("click", () => shiftDate(-1));
    document.getElementById("diet-date-next")?.addEventListener("click", () => shiftDate(1));
    document.getElementById("diet-date-today")?.addEventListener("click", () => { state.dietDate = ""; renderCurrentView(); });
    document.getElementById("diet-date-picker")?.addEventListener("change", (ev) => { state.dietDate = ev.target.value; renderCurrentView(); });

    // Wizard
    document.getElementById("diet-wiz-skip")?.addEventListener("click", async () => {
      state.meta.settings = await api("/api/settings", { method: "PUT", body: JSON.stringify({ diet_wizard_done: "true" }) });
      renderCurrentView();
    });
    document.getElementById("diet-wiz-form")?.addEventListener("submit", async (ev) => {
      ev.preventDefault();
      const body = Object.fromEntries(new FormData(ev.target).entries());
      await api("/api/diet/goals", { method: "POST", body: JSON.stringify(body) });
      state.meta.settings = await api("/api/settings", { method: "PUT", body: JSON.stringify({ diet_wizard_done: "true" }) });
      toast("Diet goals configured ✓");
      renderCurrentView();
    });

    // Quick Water
    document.querySelectorAll("[data-diet-water]").forEach((b) => {
      b.onclick = async () => {
        const oz = Number(b.dataset.dietWater);
        await api("/api/diet/entries", { method: "POST", body: JSON.stringify({ date: data.date, meal_type: "drink", name: "Water", servings: 1, serving_unit: `${oz} oz`, water_oz: oz, calories: 0 }) });
        toast(`+${oz} oz water logged 💧`);
        renderCurrentView();
      };
    });
    document.getElementById("diet-btn-sync-water")?.addEventListener("click", async () => {
      const r = await api("/api/diet/sync-water", { method: "POST", body: JSON.stringify({ date: data.date }) });
      toast(`Synced ${r.water_oz} oz to Health & Wellness ✓`);
    });
    document.getElementById("diet-btn-copy-yest")?.addEventListener("click", async () => {
      const r = await api("/api/diet/copy-yesterday", { method: "POST", body: JSON.stringify({ date: data.date }) });
      toast(r.added ? `Copied ${r.added} meal(s) from yesterday ✓` : "No meals found from yesterday.");
      renderCurrentView();
    });

    // Entries
    document.querySelectorAll("[data-diet-add-meal]").forEach((b) => {
      b.onclick = () => openEntryModal({ mealType: b.dataset.dietAddMeal, data, api, toast, openModal, closeModal, renderCurrentView });
    });
    document.querySelectorAll("[data-diet-edit-entry]").forEach((b) => {
      b.onclick = () => {
        const en = (data.entries || []).find((x) => String(x.id) === String(b.dataset.dietEditEntry));
        if (en) openEntryModal({ existing: en, data, api, toast, openModal, closeModal, renderCurrentView });
      };
    });
    document.querySelectorAll("[data-diet-del-entry]").forEach((b) => {
      b.onclick = async () => {
        await api(`/api/diet/entries/${b.dataset.dietDelEntry}/delete`, { method: "POST", body: JSON.stringify({ date: data.date }) });
        toast("Entry deleted.");
        renderCurrentView();
      };
    });

    // Foods Library
    const srch = document.getElementById("diet-food-search");
    if (srch) srch.oninput = () => { _ui.foodQuery = srch.value; const pos = srch.selectionStart; renderCurrentView(); setTimeout(() => { const el = document.getElementById("diet-food-search"); if (el) { el.focus(); el.setSelectionRange(pos, pos); } }, 0); };
    document.querySelectorAll("[data-diet-food-cat]").forEach((b) => { b.onclick = () => { _ui.foodCat = b.dataset.dietFoodCat; renderCurrentView(); }; });
    document.getElementById("diet-btn-add-food")?.addEventListener("click", () => openFoodModal({ api, toast, openModal, closeModal, renderCurrentView }));
    document.querySelectorAll("[data-diet-edit-food]").forEach((b) => {
      b.onclick = () => {
        const f = (data.foods || []).find((x) => String(x.id) === String(b.dataset.dietEditFood));
        if (f) openFoodModal({ existing: f, api, toast, openModal, closeModal, renderCurrentView });
      };
    });
    document.querySelectorAll("[data-diet-del-food]").forEach((b) => {
      b.onclick = async () => {
        await api(`/api/diet/foods/${b.dataset.dietDelFood}/delete`, { method: "POST", body: JSON.stringify({}) });
        toast("Food deleted from library.");
        renderCurrentView();
      };
    });
    document.querySelectorAll("[data-diet-log-personal]").forEach((b) => {
      b.onclick = () => {
        const f = (data.foods || []).find((x) => String(x.id) === String(b.dataset.dietLogPersonal));
        if (f) openEntryModal({ preset: f, data, api, toast, openModal, closeModal, renderCurrentView });
      };
    });
    document.querySelectorAll("[data-diet-log-catalog]").forEach((b) => {
      b.onclick = () => {
        const f = (data.catalog || [])[Number(b.dataset.dietLogCatalog)];
        if (f) openEntryModal({ preset: f, data, api, toast, openModal, closeModal, renderCurrentView });
      };
    });

    // Fasting
    document.querySelectorAll("[data-diet-start-fast]").forEach((b) => {
      b.onclick = async () => {
        const [hrs, lbl] = (b.dataset.dietStartFast || "16|16:8").split("|");
        await api("/api/diet/fast/start", { method: "POST", body: JSON.stringify({ target_hours: Number(hrs), fast_type: lbl }) });
        toast(`Started ${lbl} fast ⏱`);
        renderCurrentView();
      };
    });
    document.getElementById("diet-btn-fast-custom")?.addEventListener("click", async () => {
      const hrs = Number((document.getElementById("diet-fast-custom-hrs") || {}).value || 14);
      await api("/api/diet/fast/start", { method: "POST", body: JSON.stringify({ target_hours: hrs, fast_type: `${hrs}h custom` }) });
      toast(`Started ${hrs}h fast ⏱`);
      renderCurrentView();
    });
    document.getElementById("diet-btn-fast-finish")?.addEventListener("click", async (ev) => {
      await api(`/api/diet/fast/${ev.target.dataset.fastId}/stop`, { method: "POST", body: JSON.stringify({ status: "completed" }) });
      toast("Fast completed! Great work 🎉");
      renderCurrentView();
    });
    document.getElementById("diet-btn-fast-cancel")?.addEventListener("click", async (ev) => {
      await api(`/api/diet/fast/${ev.target.dataset.fastId}/stop`, { method: "POST", body: JSON.stringify({ status: "cancelled" }) });
      toast("Fast cancelled.");
      renderCurrentView();
    });
    document.querySelectorAll("[data-diet-del-fast]").forEach((b) => {
      b.onclick = async () => {
        await api(`/api/diet/fast/${b.dataset.dietDelFast}/delete`, { method: "POST", body: JSON.stringify({}) });
        renderCurrentView();
      };
    });

    // Goals & TDEE Calculator
    document.getElementById("diet-goals-form")?.addEventListener("submit", async (ev) => {
      ev.preventDefault();
      const body = Object.fromEntries(new FormData(ev.target).entries());
      body.fasting_enabled = ev.target.fasting_enabled.checked;
      await api("/api/diet/goals", { method: "POST", body: JSON.stringify(body) });
      toast("Nutrition goals saved ✓");
      renderCurrentView();
    });
    document.getElementById("diet-calc-form")?.addEventListener("submit", async (ev) => {
      ev.preventDefault();
      const body = Object.fromEntries(new FormData(ev.target).entries());
      _ui.calcResult = await api("/api/diet/calculate", { method: "POST", body: JSON.stringify(body) });
      renderCurrentView();
    });
    document.getElementById("diet-btn-apply-calc")?.addEventListener("click", async () => {
      if (!_ui.calcResult) return;
      await api("/api/diet/goals", { method: "POST", body: JSON.stringify(_ui.calcResult) });
      toast("Calculated targets applied ✓");
      renderCurrentView();
    });
  }

  return { renderView, wireEvents, stopFastTimer };
})();
