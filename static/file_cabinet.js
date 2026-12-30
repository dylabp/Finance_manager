/**
 * LifeLedger Desktop — Virtual File Cabinet Module
 * Full-fledged virtual filing cabinet for PDFs, scans, receipts, IDs & documents:
 *  - 6 Cabinet Themes & 6 Layouts (Drawers, Grid, List, Split Pane, Gallery, Timeline)
 *  - 4 Simplicity/Depth Levels (Simple, Basic, Advanced, Full Archive)
 *  - Interactive 4-step Setup Wizard (non-destructive, re-launchable anytime)
 *  - Sync DISABLED by default (main setting) — opt-in metadata sync & opt-in file blob sync
 *  - Optional client-side Secondary Passphrase Double Encryption (WebCrypto PBKDF2 + AES-256-GCM)
 *  - Clear risk disclaimers built into wizard & settings
 */
(function () {
  const esc = (s) =>
    String(s ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");

  const CAB_THEMES = [
    ["classic_steel", "🗄 Steel Cabinet", "Cool slate drawers with brass label plates"],
    ["oak_study", "🪵 Warm Oak Study", "Rich wood tones & cream folder labels"],
    ["minimal_glass", "🪟 Minimal Glass", "Airy translucent archive cards"],
    ["archive_dark", "🌑 Midnight Archive", "Deep charcoal with emerald accents"],
    ["blueprint", "📐 Blueprint Index", "Drafting-grid cobalt filing view"],
    ["inherit", "🎨 Follow App Theme", "Uses your main LifeLedger theme directly"],
  ];

  const CAB_LAYOUTS = [
    ["drawers", "🗄 Drawers", "Physical filing drawer fronts"],
    ["grid", "⊞ Cards", "Visual document card grid"],
    ["list", "☰ List", "Compact sortable archive table"],
    ["split", "◫ Split", "Folder tree + list + live preview"],
    ["gallery", "🖼 Gallery", "Scans & image preview grid"],
    ["timeline", "◷ Timeline", "Grouped chronologically by month"],
  ];

  const CAB_DEPTHS = [
    ["simple", "Simple", "Drawers + quick upload + search"],
    ["basic", "Basic", "Tags, dates, expiry alerts & stars"],
    ["advanced", "Advanced", "Subfolders, doc-type fields & notes"],
    ["full", "Full Archive", "All tools, stats, encryption & sync"],
  ];

  const DOC_TYPES = [
    ["scan", "Scan / Paper"],
    ["receipt", "Receipt"],
    ["warranty", "Warranty / Manual"],
    ["id_legal", "ID / Legal"],
    ["tax", "Tax Document"],
    ["medical", "Medical / Rx"],
    ["auto", "Auto / Title"],
    ["lease_home", "Home / Lease"],
    ["insurance", "Insurance Policy"],
    ["work_paystub", "Work / Paystub"],
    ["school", "School / Cert"],
    ["note_doc", "Text / Reference"],
    ["other", "Other"],
  ];

  // Runtime-only double-encryption key (never persisted to disk or server!)
  let _cabKey = null;
  let _cabKeySalt = "";
  let _cabBlobUrl = "";

  function _b64ToBytes(b64) {
    const bin = atob(String(b64 || "").split(",").pop().trim());
    const out = new Uint8Array(bin.length);
    for (let i = 0; i < bin.length; i++) out[i] = bin.charCodeAt(i);
    return out;
  }
  function _bytesToB64(bytes) {
    let bin = "";
    const arr = new Uint8Array(bytes);
    for (let i = 0; i < arr.length; i++) bin += String.fromCharCode(arr[i]);
    return btoa(bin);
  }
  async function _deriveKey(passphrase, saltB64, iters = 310000) {
    const enc = new TextEncoder();
    const base = await crypto.subtle.importKey("raw", enc.encode(passphrase), "PBKDF2", false, ["deriveKey"]);
    return crypto.subtle.deriveKey(
      { name: "PBKDF2", salt: _b64ToBytes(saltB64), iterations: Number(iters || 310000), hash: "SHA-256" },
      base,
      { name: "AES-GCM", length: 256 },
      false,
      ["encrypt", "decrypt"]
    );
  }
  async function _createVerifier(passphrase) {
    const salt = crypto.getRandomValues(new Uint8Array(16));
    const saltB64 = _bytesToB64(salt);
    const iters = 310000;
    const key = await _deriveKey(passphrase, saltB64, iters);
    const iv = crypto.getRandomValues(new Uint8Array(12));
    const ct = await crypto.subtle.encrypt({ name: "AES-GCM", iv }, key, new TextEncoder().encode("LL_CABINET_OK_V1"));
    _cabKey = key;
    _cabKeySalt = saltB64;
    return { pass_salt: saltB64, pass_iters: iters, verify_iv: _bytesToB64(iv), verify_ct: _bytesToB64(ct) };
  }
  async function _unlockWithPassphrase(passphrase, sec) {
    const key = await _deriveKey(passphrase, sec.pass_salt, sec.pass_iters || 310000);
    const pt = await crypto.subtle.decrypt(
      { name: "AES-GCM", iv: _b64ToBytes(sec.verify_iv) },
      key,
      _b64ToBytes(sec.verify_ct)
    );
    if (new TextDecoder().decode(pt) !== "LL_CABINET_OK_V1") throw new Error("Incorrect cabinet passphrase.");
    _cabKey = key;
    _cabKeySalt = sec.pass_salt;
    return true;
  }
  async function _encryptBlobB64(plainDataUrlOrB64, key, saltB64, iters = 310000) {
    const iv = crypto.getRandomValues(new Uint8Array(12));
    const ct = await crypto.subtle.encrypt({ name: "AES-GCM", iv }, key, new TextEncoder().encode(String(plainDataUrlOrB64 || "")));
    return {
      ciphertext: _bytesToB64(ct),
      enc_iv: _bytesToB64(iv),
      enc_salt: saltB64,
      enc_iters: iters,
      enc_alg: "AES-256-GCM",
    };
  }
  async function _decryptBlobB64(ctB64, ivB64, key) {
    const pt = await crypto.subtle.decrypt({ name: "AES-GCM", iv: _b64ToBytes(ivB64) }, key, _b64ToBytes(ctB64));
    return new TextDecoder().decode(pt);
  }
  function _lockCabKey() { _cabKey = null; _cabKeySalt = ""; if (_cabBlobUrl) { try { URL.revokeObjectURL(_cabBlobUrl); } catch {} _cabBlobUrl = ""; } }

  function _fmtBytes(n) {
    const b = Math.max(0, Number(n || 0));
    if (b >= 1024 * 1024) return `${(b / (1024 * 1024)).toFixed(1)} MB`;
    if (b >= 1024) return `${Math.round(b / 1024)} KB`;
    return `${b} B`;
  }
  function _daysUntil(dateStr) {
    if (!dateStr || !/^\d{4}-\d{2}-\d{2}$/.test(dateStr)) return null;
    const t = new Date(dateStr + "T12:00:00");
    const now = new Date();
    return Math.round((t - new Date(now.getFullYear(), now.getMonth(), now.getDate(), 12)) / 86400000);
  }
  function _fileIcon(mime, docType) {
    const m = String(mime || "").toLowerCase();
    if (m.startsWith("image/")) return "🖼";
    if (m.includes("pdf")) return "📄";
    if (m.includes("csv") || m.includes("sheet")) return "📊";
    if (m.startsWith("text/")) return "📝";
    const dtMap = { receipt: "🧾", warranty: "🛡", id_legal: "🪪", tax: "§", medical: "🏥", auto: "🚗", lease_home: "🏠", insurance: "🛡", work_paystub: "💼", school: "🎓" };
    return dtMap[docType] || "📎";
  }

  function _getCfg(state) {
    const s = (state.meta && state.meta.settings) || {};
    return {
      theme: state.cabTheme || s.cabinet_theme || "classic_steel",
      layout: state.cabLayout || s.cabinet_layout || "drawers",
      depth: state.cabDepth || s.cabinet_depth || "basic",
      syncOn: s.cabinet_sync_enabled === "true",
      blobSyncOn: s.cabinet_blob_sync_enabled === "true",
      wizardDone: s.cabinet_wizard_done === "true",
      doubleEnc: s.cabinet_double_enc_enabled === "true",
    };
  }

  function _filterItems(items, state) {
    const q = String(state.cabSearch || "").trim().toLowerCase();
    const drawerId = state.cabDrawerId;
    const filter = state.cabFilter || "all";
    return items.filter((it) => {
      if (drawerId === "__unfiled__" && it.drawer_id) return false;
      if (drawerId && drawerId !== "__all__" && drawerId !== "__unfiled__" && String(it.drawer_id) !== String(drawerId)) return false;
      if (filter === "starred" && !it.is_starred) return false;
      if (filter === "encrypted" && !it.is_double_encrypted) return false;
      if (filter === "expiring") {
        const d = _daysUntil(it.expiry_date);
        if (d === null || d > 60) return false;
      }
      if (q) {
        const hay = `${it.title} ${it.tags} ${it.notes} ${it.issuer} ${it.filename} ${it.doc_type} ${it.reference_num}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });
  }

  function renderView(cabData, state) {
    const cfg = _getCfg(state);
    const drawers = (cabData && cabData.drawers) || [];
    const items = (cabData && cabData.items) || [];
    const stats = (cabData && cabData.stats) || {};
    const sec = (cabData && cabData.security) || {};
    const filtered = _filterItems(items, state);
    const activeDrawer = drawers.find((d) => String(d.id) === String(state.cabDrawerId)) || null;
    const isSimple = cfg.depth === "simple";
    const isFull = cfg.depth === "full";
    const showAdv = cfg.depth === "advanced" || cfg.depth === "full";
    const doubleOn = Boolean(sec.double_enc_enabled || cfg.doubleEnc);
    const isUnlocked = Boolean(_cabKey);
    const expiringSoon = items.filter((it) => { const d = _daysUntil(it.expiry_date); return d !== null && d >= 0 && d <= 45; }).length;

    const drawerCard = (d, count) => `
      <button type="button" class="cab-drawer-front ${String(state.cabDrawerId) === String(d.id) ? "active" : ""}" data-cab-drawer="${d.id}" style="border-top:4px solid ${esc(d.color_hex || "#3b82f6")}">
        <div class="cab-label-plate"><span>${esc(d.icon || "📁")}</span><span>${esc(d.name)}</span>${d.is_locked_hint ? `<span title="Sensitive drawer">🔒</span>` : ""}</div>
        <div style="display:flex;justify-content:space-between;align-items:baseline;font-size:12px">
          <span class="muted">${count} item${count === 1 ? "" : "s"}</span>
          ${showAdv && d.description ? `<span class="muted" style="font-size:10.5px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;max-width:120px">${esc(d.description)}</span>` : ""}
        </div>
        <div class="cab-handle"></div>
      </button>`;

    const itemRowCard = (it) => {
      const dr = drawers.find((d) => String(d.id) === String(it.drawer_id));
      const dExp = _daysUntil(it.expiry_date);
      const expBadge = dExp === null ? "" : dExp < 0 ? `<span class="badge badge-red" style="font-size:9.5px">Expired</span>` : dExp <= 45 ? `<span class="badge badge-amber" style="font-size:9.5px">Exp ${dExp}d</span>` : "";
      return `
        <div class="card" style="padding:12px;background:var(--surface-2);border:1px solid var(--cab-border,var(--border));display:flex;flex-direction:column;gap:7px">
          <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:8px">
            <div style="display:flex;gap:8px;align-items:center;min-width:0;flex:1">
              <span style="font-size:20px;flex-shrink:0">${_fileIcon(it.mime_type, it.doc_type)}</span>
              <div style="min-width:0">
                <div style="font-weight:700;font-size:13.5px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${it.is_starred ? "★ " : ""}${esc(it.title)}</div>
                <div class="muted" style="font-size:11px">${esc(it.doc_type.replace("_", " "))}${dr ? ` • ${esc(dr.icon)} ${esc(dr.name)}` : ""}${it.size_bytes ? ` • ${_fmtBytes(it.size_bytes)}` : ""}</div>
              </div>
            </div>
            ${it.is_double_encrypted ? `<span class="badge badge-amber" style="font-size:9.5px" title="Double-encrypted with secondary passphrase">🔒 2× Enc</span>` : ""}
          </div>
          ${!isSimple && (it.doc_date || it.issuer || expBadge || it.tags) ? `
            <div style="display:flex;gap:5px;flex-wrap:wrap;align-items:center">
              ${it.doc_date ? `<span class="badge badge-neutral" style="font-size:9.5px">${esc(it.doc_date)}</span>` : ""}
              ${expBadge}
              ${it.issuer ? `<span class="badge badge-neutral" style="font-size:9.5px">${esc(it.issuer)}</span>` : ""}
              ${it.tags ? String(it.tags).split(",").slice(0, 3).map((tg) => tg.trim() ? `<span class="badge badge-blue" style="font-size:9.5px">#${esc(tg.trim())}</span>` : "").join("") : ""}
            </div>` : ""}
          <div style="display:flex;gap:6px;flex-wrap:wrap;margin-top:auto;padding-top:4px;border-top:1px solid var(--border-subtle)">
            ${it.has_blob ? `<button type="button" class="btn btn-primary btn-sm" data-cab-preview="${it.id}">View</button>` : ""}
            <button type="button" class="btn btn-ghost btn-sm" data-cab-edit="${it.id}">Edit</button>
            <button type="button" class="link-btn" data-cab-star="${it.id}" title="Toggle Star">${it.is_starred ? "★" : "☆"}</button>
            <button type="button" class="link-btn danger" data-cab-del="${it.id}" style="margin-left:auto">×</button>
          </div>
        </div>`;
    };

    let mainBody = "";
    if (!filtered.length && !drawers.length) {
      mainBody = `
        <div class="card" style="text-align:center;padding:34px 20px">
          <div style="font-size:36px;margin-bottom:8px">🗄</div>
          <div class="card-title" style="justify-content:center">Welcome to Your Virtual File Cabinet</div>
          <div class="muted" style="max-width:460px;margin:6px auto 16px;font-size:13px">
            Store PDFs, scans, receipts, warranties, IDs, and tax papers neatly inside local drawers. Sync is <strong>OFF by default</strong> — turn it on anytime with optional secondary double-encryption.
          </div>
          <div style="display:flex;gap:10px;justify-content:center;flex-wrap:wrap">
            <button type="button" class="btn btn-primary" id="btn-cab-wizard-empty">🧭 Run Setup Wizard</button>
            <button type="button" class="btn btn-ghost" id="btn-cab-add-file-empty">+ Add First File / Scan</button>
          </div>
        </div>`;
    } else if (cfg.layout === "list") {
      mainBody = filtered.length ? `
        <div class="table-wrap"><table>
          <thead><tr><th>Title</th><th>Drawer</th><th>Type</th><th>Date</th><th>Expiry</th><th>Size</th><th>Sec</th><th class="right">Actions</th></tr></thead>
          <tbody>
            ${filtered.map((it) => {
              const dr = drawers.find((d) => String(d.id) === String(it.drawer_id));
              return `<tr>
                <td><strong>${it.is_starred ? "★ " : ""}${esc(it.title)}</strong>${it.filename ? `<div class="muted" style="font-size:10.5px">${esc(it.filename)}</div>` : ""}</td>
                <td>${dr ? `${esc(dr.icon)} ${esc(dr.name)}` : `<span class="muted">Unfiled</span>`}</td>
                <td><span class="badge badge-neutral" style="font-size:10px">${esc(it.doc_type)}</span></td>
                <td class="num muted">${esc(it.doc_date || "—")}</td>
                <td class="num">${esc(it.expiry_date || "—")}</td>
                <td class="num muted">${it.size_bytes ? _fmtBytes(it.size_bytes) : "—"}</td>
                <td>${it.is_double_encrypted ? `<span class="badge badge-amber" style="font-size:9.5px">🔒 2×</span>` : `<span class="muted">—</span>`}</td>
                <td class="right" style="white-space:nowrap">
                  ${it.has_blob ? `<button type="button" class="link-btn" data-cab-preview="${it.id}">View</button> · ` : ""}
                  <button type="button" class="link-btn" data-cab-edit="${it.id}">Edit</button> ·
                  <button type="button" class="link-btn danger" data-cab-del="${it.id}">×</button>
                </td>
              </tr>`;
            }).join("")}
          </tbody>
        </table></div>` : `<div class="muted" style="padding:18px;text-align:center">No files match your filter yet.</div>`;
    } else if (cfg.layout === "split") {
      mainBody = `
        <div class="cab-split">
          <div class="card" style="padding:10px;display:flex;flex-direction:column;gap:4px">
            <button type="button" class="btn ${!state.cabDrawerId || state.cabDrawerId === "__all__" ? "btn-primary" : "btn-ghost"} btn-sm" style="justify-content:flex-start" data-cab-drawer="__all__">All Files (${items.length})</button>
            ${drawers.map((d) => {
              const cnt = items.filter((i) => String(i.drawer_id) === String(d.id)).length;
              return `<button type="button" class="btn ${String(state.cabDrawerId) === String(d.id) ? "btn-primary" : "btn-ghost"} btn-sm" style="justify-content:space-between" data-cab-drawer="${d.id}"><span>${esc(d.icon)} ${esc(d.name)}</span><span class="muted">${cnt}</span></button>`;
            }).join("")}
            <button type="button" class="btn ${state.cabDrawerId === "__unfiled__" ? "btn-primary" : "btn-ghost"} btn-sm" style="justify-content:flex-start" data-cab-drawer="__unfiled__">Unfiled (${items.filter((i) => !i.drawer_id).length})</button>
            <button type="button" class="btn btn-ghost btn-sm" id="btn-cab-add-drawer" style="margin-top:6px">+ New Drawer</button>
          </div>
          <div style="display:flex;flex-direction:column;gap:8px">
            ${filtered.length ? filtered.map(itemRowCard).join("") : `<div class="muted" style="padding:18px">No files in this drawer.</div>`}
          </div>
          <div class="card" style="padding:14px;position:sticky;top:12px" id="cab-inline-preview">
            <div class="muted" style="font-size:12.5px;text-align:center;padding:24px 8px">Click <strong>View</strong> on any file or scan to preview it right here.</div>
          </div>
        </div>`;
    } else if (cfg.layout === "timeline") {
      const groups = new Map();
      filtered.forEach((it) => {
        const key = String(it.doc_date || it.created_at || "").slice(0, 7) || "Undated";
        if (!groups.has(key)) groups.set(key, []);
        groups.get(key).push(it);
      });
      mainBody = Array.from(groups.entries()).map(([mo, list]) => `
        <div style="margin-bottom:14px">
          <div style="font-weight:700;font-size:13px;margin-bottom:8px;color:var(--cab-accent,var(--text-secondary))">◷ ${esc(mo)} (${list.length})</div>
          <div class="cab-card-grid">${list.map(itemRowCard).join("")}</div>
        </div>`).join("") || `<div class="muted" style="padding:18px;text-align:center">No files match yet.</div>`;
    } else {
      // drawers | grid | gallery
      mainBody = `
        ${cfg.layout === "drawers" || (!isSimple && drawers.length) ? `
          <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;margin-bottom:8px">
            <strong style="font-size:13px">Filing Drawers (${drawers.length})</strong>
            <div style="display:flex;gap:6px">
              ${state.cabDrawerId && state.cabDrawerId !== "__all__" ? `<button type="button" class="btn btn-ghost btn-sm" data-cab-drawer="__all__">Show All Drawers</button>` : ""}
              <button type="button" class="btn btn-ghost btn-sm" id="btn-cab-add-drawer">+ New Drawer</button>
            </div>
          </div>
          <div class="cab-drawer-grid" style="margin-bottom:14px">
            ${drawers.map((d) => drawerCard(d, items.filter((i) => String(i.drawer_id) === String(d.id)).length)).join("")}
          </div>` : ""}
        <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;margin-bottom:8px;flex-wrap:wrap">
          <strong style="font-size:13px">${activeDrawer ? `${esc(activeDrawer.icon)} ${esc(activeDrawer.name)}` : "All Files & Scans"} (${filtered.length})</strong>
          ${activeDrawer ? `<div style="display:flex;gap:6px"><button type="button" class="link-btn" data-cab-edit-drawer="${activeDrawer.id}">Edit Drawer</button><button type="button" class="link-btn danger" data-cab-del-drawer="${activeDrawer.id}">Delete Drawer</button></div>` : ""}
        </div>
        <div class="${cfg.layout === "gallery" ? "cab-gallery-grid" : "cab-card-grid"}">
          ${filtered.length ? filtered.map(itemRowCard).join("") : `<div class="muted" style="padding:18px">No files here yet — click <strong>+ Add File / Scan</strong> or drop a file below!</div>`}
        </div>`;
    }

    return `
      <div class="cab-shell" data-cab-theme="${esc(cfg.theme)}">
        <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:12px;flex-wrap:wrap">
          <div>
            <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap">
              <strong style="font-size:17px">🗄 Virtual File Cabinet</strong>
              <span class="badge ${cfg.syncOn ? "badge-green" : "badge-neutral"}" title="Cabinet sync is controlled inside Cabinet Settings">${cfg.syncOn ? (cfg.blobSyncOn ? "☁ Sync: Meta + Files" : "☁ Sync: Meta Only") : "💾 Local Only (Sync OFF)"}</span>
              ${doubleOn ? `<span class="badge ${isUnlocked ? "badge-green" : "badge-amber"}">${isUnlocked ? "🔓 2× Key Unlocked" : "🔒 2× Key Locked"}</span>` : ""}
              ${expiringSoon > 0 ? `<span class="badge badge-amber">⏰ ${expiringSoon} Expiring Soon</span>` : ""}
            </div>
            <div class="muted" style="font-size:12px;margin-top:2px">${stats.drawer_count || 0} drawer(s) • ${stats.item_count || 0} document(s) • ${_fmtBytes(stats.blob_bytes || 0)} local${stats.encrypted_count ? ` • ${stats.encrypted_count} double-encrypted` : ""}</div>
          </div>
          <div style="display:flex;gap:8px;flex-wrap:wrap">
            ${doubleOn ? `<button type="button" class="btn btn-ghost btn-sm" id="btn-cab-lock-toggle">${isUnlocked ? "🔒 Lock Key" : "🔓 Unlock 2× Key"}</button>` : ""}
            <button type="button" class="btn btn-primary btn-sm" id="btn-cab-add-file">+ Add File / Scan</button>
            <button type="button" class="btn btn-ghost btn-sm" id="btn-cab-settings">⚙ Settings &amp; Sync</button>
            <button type="button" class="btn btn-ghost btn-sm" id="btn-cab-wizard">🧭 Wizard</button>
          </div>
        </div>

        ${!cfg.wizardDone ? `
          <div class="card" style="padding:12px 14px;border-left:4px solid var(--cab-accent,var(--amber));display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap">
            <div style="font-size:12.5px"><strong>First time in File Cabinet?</strong> Launch the guided setup wizard to choose starter drawers, themes, layouts, sync (OFF by default), and optional double encryption.</div>
            <button type="button" class="btn btn-primary btn-sm" id="btn-cab-wizard-banner">Launch Setup Wizard →</button>
          </div>` : ""}

        <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center">
          <input type="text" id="cab-search" value="${esc(state.cabSearch || "")}" placeholder="Search titles, tags, notes, issuer…" style="flex:1;min-width:190px;max-width:340px" />
          <div class="subtabs">
            ${[["all", "All"], ["starred", "★"], ["expiring", "Expiring"], ["encrypted", "🔒 2×"]].map(([k, l]) => `<button type="button" class="subtab-btn ${(state.cabFilter || "all") === k ? "active" : ""}" data-cab-filter="${k}">${l}</button>`).join("")}
          </div>
          <select id="cab-layout-sel" title="Cabinet Layout" style="max-width:140px;font-size:12px">
            ${CAB_LAYOUTS.map(([id, lbl]) => `<option value="${id}" ${cfg.layout === id ? "selected" : ""}>${lbl}</option>`).join("")}
          </select>
          <select id="cab-theme-sel" title="Cabinet Theme" style="max-width:155px;font-size:12px">
            ${CAB_THEMES.map(([id, lbl]) => `<option value="${id}" ${cfg.theme === id ? "selected" : ""}>${lbl}</option>`).join("")}
          </select>
          ${isFull ? `<select id="cab-depth-sel" title="Cabinet Complexity" style="max-width:130px;font-size:12px">${CAB_DEPTHS.map(([id, lbl]) => `<option value="${id}" ${cfg.depth === id ? "selected" : ""}>${lbl}</option>`).join("")}</select>` : ""}
        </div>

        ${mainBody}
      </div>`;
  }

  function wireEvents({ cabData, state, api, toast, openModal, closeModal, renderCurrentView }) {
    const drawers = (cabData && cabData.drawers) || [];
    const items = (cabData && cabData.items) || [];
    const sec = (cabData && cabData.security) || {};
    const cfg = _getCfg(state);

    const saveCabSetting = async (patch) => {
      state.meta.settings = await api("/api/settings", { method: "PUT", body: JSON.stringify(patch) });
    };

    const searchInp = document.getElementById("cab-search");
    if (searchInp) {
      let t = null;
      searchInp.oninput = () => {
        state.cabSearch = searchInp.value;
        clearTimeout(t);
        t = setTimeout(() => { renderCurrentView(); }, 220);
      };
    }
    document.querySelectorAll("[data-cab-filter]").forEach((b) => {
      b.onclick = () => { state.cabFilter = b.dataset.cabFilter; renderCurrentView(); };
    });
    document.querySelectorAll("[data-cab-drawer]").forEach((b) => {
      b.onclick = () => {
        const val = b.dataset.cabDrawer;
        state.cabDrawerId = state.cabDrawerId === val && val !== "__all__" ? "__all__" : val;
        renderCurrentView();
      };
    });
    const laySel = document.getElementById("cab-layout-sel");
    if (laySel) laySel.onchange = async () => { state.cabLayout = laySel.value; await saveCabSetting({ cabinet_layout: laySel.value }); renderCurrentView(); };
    const thmSel = document.getElementById("cab-theme-sel");
    if (thmSel) thmSel.onchange = async () => { state.cabTheme = thmSel.value; await saveCabSetting({ cabinet_theme: thmSel.value }); renderCurrentView(); };
    const depSel = document.getElementById("cab-depth-sel");
    if (depSel) depSel.onchange = async () => { state.cabDepth = depSel.value; await saveCabSetting({ cabinet_depth: depSel.value }); renderCurrentView(); };

    const openUnlockModal = (onOk) => {
      openModal("🔓 Unlock Secondary Cabinet Passphrase", `
        <form id="cab-unlock-form" class="form-grid">
          <div class="form-field full muted" style="font-size:12.5px">Enter your secondary passphrase to decrypt or encrypt double-locked cabinet files. Kept in RAM only.${sec.hint ? `<br/><strong>Hint:</strong> ${esc(sec.hint)}` : ""}</div>
          <div class="form-field full"><label>Secondary Passphrase</label><input type="password" name="pass" required autofocus autocomplete="current-password" /></div>
          <div class="modal-actions full"><button type="button" class="btn btn-ghost" id="cab-ul-cancel">Cancel</button><button type="submit" class="btn btn-primary">Unlock</button></div>
        </form>
      `, false, { skipAutoMode: true, skipDraft: true });
      document.getElementById("cab-ul-cancel").onclick = closeModal;
      document.getElementById("cab-unlock-form").onsubmit = async (e) => {
        e.preventDefault();
        try {
          await _unlockWithPassphrase(e.target.pass.value, sec);
          closeModal();
          toast("Cabinet double-encryption key unlocked!");
          if (onOk) onOk();
          else renderCurrentView();
        } catch {
          toast("Incorrect secondary passphrase.", true);
        }
      };
    };

    const lockBtn = document.getElementById("btn-cab-lock-toggle");
    if (lockBtn) lockBtn.onclick = () => {
      if (_cabKey) { _lockCabKey(); toast("Cabinet key locked."); renderCurrentView(); }
      else openUnlockModal();
    };

    const openDrawerModal = (existing = null) => {
      const d = existing || { icon: "📁", color_hex: "#3b82f6", is_locked_hint: 0 };
      openModal(existing ? `Edit Drawer: ${d.name}` : "New Filing Drawer", `
        <form id="cab-drawer-form" class="form-grid">
          <div class="form-field"><label>Drawer Name</label><input name="name" required value="${esc(d.name || "")}" placeholder="e.g. Home & Lease" /></div>
          <div class="form-field"><label>Parent Drawer (optional subfolder)</label>
            <select name="parent_id"><option value="">— Top Level —</option>${drawers.filter((x) => !existing || x.id !== existing.id).map((x) => `<option value="${x.id}" ${String(d.parent_id) === String(x.id) ? "selected" : ""}>${esc(x.icon)} ${esc(x.name)}</option>`).join("")}</select>
          </div>
          <div class="form-field"><label>Icon</label><input name="icon" value="${esc(d.icon || "📁")}" maxlength="6" /></div>
          <div class="form-field"><label>Accent Color</label><input type="color" name="color_hex" value="${esc(d.color_hex || "#3b82f6")}" style="height:38px;padding:3px" /></div>
          <div class="form-field full"><label>Description</label><input name="description" value="${esc(d.description || "")}" placeholder="What belongs inside this drawer?" /></div>
          <div class="form-field full"><label class="checkbox-row"><input type="checkbox" name="is_locked_hint" ${d.is_locked_hint ? "checked" : ""} /> 🔒 Mark as Sensitive Drawer</label></div>
          <div class="modal-actions full"><button type="button" class="btn btn-ghost" id="cab-dr-c">Cancel</button><button type="submit" class="btn btn-primary">${existing ? "Save Drawer" : "Create Drawer"}</button></div>
        </form>
      `, false, { skipAutoMode: true });
      document.getElementById("cab-dr-c").onclick = closeModal;
      document.getElementById("cab-drawer-form").onsubmit = async (e) => {
        e.preventDefault();
        const f = e.target;
        await api("/api/cabinet/drawers", {
          method: "POST",
          body: JSON.stringify({
            id: existing ? existing.id : undefined,
            parent_id: f.parent_id.value || null,
            name: f.name.value.trim(),
            icon: f.icon.value.trim() || "📁",
            color_hex: f.color_hex.value,
            description: f.description.value.trim(),
            is_locked_hint: f.is_locked_hint.checked,
          }),
        });
        closeModal();
        toast(existing ? "Drawer updated!" : "Drawer created!");
        renderCurrentView();
      };
    };

    const openFileModal = (existing = null) => {
      const it = existing || { drawer_id: (state.cabDrawerId && state.cabDrawerId !== "__all__" && state.cabDrawerId !== "__unfiled__") ? state.cabDrawerId : "", doc_type: "scan", doc_date: new Date().toISOString().slice(0, 10) };
      let chosenFile = null;
      let chosenB64 = "";
      let removeBlob = false;
      const doubleOn = Boolean(sec.double_enc_enabled || cfg.doubleEnc);
      openModal(existing ? `Edit: ${it.title}` : "Add File / Scan to Cabinet", `
        <form id="cab-item-form" class="form-grid">
          <div class="form-field"><label>Document Type</label><select name="doc_type" id="cab-doc-type">${DOC_TYPES.map(([k, l]) => `<option value="${k}" ${it.doc_type === k ? "selected" : ""}>${l}</option>`).join("")}</select></div>
          <div class="form-field"><label>Drawer</label><select name="drawer_id"><option value="">— Unfiled —</option>${drawers.map((d) => `<option value="${d.id}" ${String(it.drawer_id) === String(d.id) ? "selected" : ""}>${esc(d.icon)} ${esc(d.name)}</option>`).join("")}</select></div>
          <div class="form-field full"><label>Title</label><input name="title" id="cab-it-title" required value="${esc(it.title || "")}" placeholder="e.g. 2026 Car Insurance Card, Best Buy Receipt" /></div>
          <div class="form-field full">
            <div class="cab-dropzone" id="cab-dropzone">
              <div style="font-size:13px;font-weight:600">📎 Drop a file / scan here, or click to browse</div>
              <div class="muted" style="font-size:11px;margin-top:3px">PDF, PNG, JPG, WebP, TXT, CSV (max ~9 MB per file)</div>
              <input type="file" id="cab-file-inp" style="margin-top:8px;max-width:260px" />
              <div id="cab-file-meta" class="muted" style="font-size:11.5px;margin-top:6px">${existing && existing.has_blob ? `Current file: ${esc(existing.filename || "attached")} (${_fmtBytes(existing.size_bytes)})` : "No file attached yet."}</div>
              ${existing && existing.has_blob ? `<button type="button" class="link-btn danger" id="cab-rm-blob" style="font-size:11px;margin-top:4px">Remove Attached File</button>` : ""}
            </div>
          </div>
          <div class="form-field" data-fp-field="doc_date"><label>Document Date</label><input type="date" name="doc_date" value="${esc(it.doc_date || "")}" /></div>
          <div class="form-field" data-fp-field="expiry_date"><label>Expiry / Renewal Date</label><input type="date" name="expiry_date" value="${esc(it.expiry_date || "")}" /></div>
          <div class="form-field" data-fp-field="issuer"><label>Issuer / Vendor</label><input name="issuer" value="${esc(it.issuer || "")}" placeholder="e.g. Geico, Best Buy, IRS" /></div>
          <div class="form-field" data-fp-field="reference_num"><label>Policy / Reference / Serial #</label><input name="reference_num" value="${esc(it.reference_num || "")}" /></div>
          <div class="form-field" data-fp-field="warranty_months"><label>Warranty (months)</label><input type="number" name="warranty_months" value="${esc(it.warranty_months ?? "")}" /></div>
          <div class="form-field" data-fp-field="tax_year"><label>Tax Year</label><input type="number" name="tax_year" value="${esc(it.tax_year ?? "")}" placeholder="2026" /></div>
          <div class="form-field full adv-only"><label>Tags (comma-separated)</label><input name="tags" value="${esc(it.tags || "")}" placeholder="important, 2026, taxes" /></div>
          <div class="form-field full adv-only"><label>Searchable Notes / OCR Text</label><textarea name="notes" rows="2" placeholder="Paste key text from the scan so you can search it instantly…">${esc(it.notes || "")}</textarea></div>
          ${doubleOn ? `<div class="form-field full"><label class="checkbox-row"><input type="checkbox" name="encrypt_double" ${existing ? (it.is_double_encrypted ? "checked" : "") : "checked"} /> 🔒 Double-encrypt file with secondary Cabinet passphrase (AES-256-GCM)</label></div>` : ""}
          <div class="form-field full"><label class="checkbox-row"><input type="checkbox" name="is_starred" ${it.is_starred ? "checked" : ""} /> ★ Star / Pin to top</label></div>
          <div class="modal-actions full"><button type="button" class="btn btn-ghost" id="cab-it-c">Cancel</button><button type="submit" class="btn btn-primary">${existing ? "Save Changes" : "Save to Cabinet"}</button></div>
        </form>
      `, true);

      const typeSel = document.getElementById("cab-doc-type");
      const itemForm = document.getElementById("cab-item-form");
      const applyDocVis = () => {
        if (!itemForm || itemForm.classList.contains("modal-mode-all")) return;
        const dt = typeSel.value;
        const tog = (k, show) => { const n = itemForm.querySelector(`[data-fp-field="${k}"]`); if (n) n.classList.toggle("hidden", !show); };
        tog("warranty_months", ["receipt", "warranty"].includes(dt));
        tog("tax_year", ["tax", "work_paystub"].includes(dt));
        tog("expiry_date", ["id_legal", "insurance", "medical", "auto", "lease_home", "warranty", "school"].includes(dt));
        tog("reference_num", ["id_legal", "insurance", "warranty", "auto", "lease_home", "medical"].includes(dt));
      };
      typeSel.onchange = applyDocVis;
      itemForm.addEventListener("ll-modal-mode", applyDocVis);
      applyDocVis();

      const dz = document.getElementById("cab-dropzone");
      const fInp = document.getElementById("cab-file-inp");
      const fMeta = document.getElementById("cab-file-meta");
      const handleFile = async (file) => {
        if (!file) return;
        if (file.size > 8.8 * 1024 * 1024) return toast("File too large (max ~8.8 MB per file).", true);
        chosenFile = file;
        removeBlob = false;
        chosenB64 = await new Promise((res, rej) => {
          const r = new FileReader();
          r.onload = () => res(String(r.result || ""));
          r.onerror = () => rej(new Error("Could not read file."));
          r.readAsDataURL(file);
        });
        fMeta.textContent = `Ready: ${file.name} (${_fmtBytes(file.size)})`;
        const tInp = document.getElementById("cab-it-title");
        if (tInp && !tInp.value.trim()) tInp.value = file.name.replace(/\.[^.]+$/, "");
      };
      fInp.onchange = () => handleFile(fInp.files && fInp.files[0]);
      dz.ondragover = (e) => { e.preventDefault(); dz.classList.add("dragover"); };
      dz.ondragleave = () => dz.classList.remove("dragover");
      dz.ondrop = (e) => { e.preventDefault(); dz.classList.remove("dragover"); handleFile(e.dataTransfer.files && e.dataTransfer.files[0]); };
      const rmBlobBtn = document.getElementById("cab-rm-blob");
      if (rmBlobBtn) rmBlobBtn.onclick = () => { removeBlob = true; chosenFile = null; chosenB64 = ""; fMeta.textContent = "Attached file will be removed on save."; };
      document.getElementById("cab-it-c").onclick = closeModal;

      itemForm.onsubmit = async (e) => {
        e.preventDefault();
        const f = e.target;
        const wantEnc = Boolean(f.encrypt_double && f.encrypt_double.checked);
        let payloadBlob = chosenB64;
        let encMeta = { is_double_encrypted: existing ? existing.is_double_encrypted : 0, enc_iv: (existing && existing.enc_iv) || "", enc_salt: (existing && existing.enc_salt) || "", enc_iters: (existing && existing.enc_iters) || 0, enc_alg: (existing && existing.enc_alg) || "" };

        if (chosenB64 && wantEnc) {
          if (!_cabKey) {
            toast("Unlock your secondary Cabinet passphrase first.", true);
            openUnlockModal();
            return;
          }
          const enc = await _encryptBlobB64(chosenB64, _cabKey, _cabKeySalt, sec.pass_iters || 310000);
          payloadBlob = enc.ciphertext;
          encMeta = { is_double_encrypted: 1, enc_iv: enc.enc_iv, enc_salt: enc.enc_salt, enc_iters: enc.enc_iters, enc_alg: enc.enc_alg };
        } else if (chosenB64) {
          encMeta = { is_double_encrypted: 0, enc_iv: "", enc_salt: "", enc_iters: 0, enc_alg: "" };
        }

        try {
          await api("/api/cabinet/items", {
            method: "POST",
            body: JSON.stringify({
              id: existing ? existing.id : undefined,
              drawer_id: f.drawer_id.value || null,
              title: f.title.value.trim(),
              doc_type: f.doc_type.value,
              filename: chosenFile ? chosenFile.name : (existing ? existing.filename : ""),
              mime_type: chosenFile ? (chosenFile.type || "application/octet-stream") : (existing ? existing.mime_type : "application/octet-stream"),
              size_bytes: chosenFile ? chosenFile.size : (existing ? existing.size_bytes : 0),
              doc_date: f.doc_date.value,
              expiry_date: f.expiry_date.value,
              issuer: f.issuer.value.trim(),
              reference_num: f.reference_num.value.trim(),
              warranty_months: f.warranty_months.value ? Number(f.warranty_months.value) : null,
              tax_year: f.tax_year.value ? Number(f.tax_year.value) : null,
              tags: f.tags.value.trim(),
              notes: f.notes.value.trim(),
              is_starred: f.is_starred.checked,
              remove_blob: removeBlob,
              data_base64: chosenB64 ? payloadBlob : undefined,
              ...encMeta,
            }),
          });
          closeModal();
          toast(existing ? "Document updated!" : "Saved to File Cabinet!");
          renderCurrentView();
        } catch (err) {
          toast(err.message, true);
        }
      };
    };

    const previewItem = async (itemId) => {
      const it = items.find((x) => String(x.id) === String(itemId));
      if (!it) return;
      if (it.is_double_encrypted && !_cabKey) {
        openUnlockModal(() => previewItem(itemId));
        return;
      }
      try {
        const res = await api(`/api/cabinet/items/${itemId}/blob`);
        let dataUrl = res.data_base64 || "";
        if (it.is_double_encrypted) {
          dataUrl = await _decryptBlobB64(dataUrl, it.enc_iv, _cabKey);
        }
        const mime = String(it.mime_type || "").toLowerCase();
        const rawBytes = _b64ToBytes(dataUrl);
        if (_cabBlobUrl) { try { URL.revokeObjectURL(_cabBlobUrl); } catch {} }
        const SAFE_INLINE_MIMES = new Set(["image/png", "image/jpeg", "image/webp", "image/gif", "application/pdf", "text/plain", "text/csv"]);
        const blobMime = SAFE_INLINE_MIMES.has(mime) ? mime : "application/octet-stream";
        _cabBlobUrl = URL.createObjectURL(new Blob([rawBytes], { type: blobMime }));
        let mediaHtml = `<div class="muted" style="padding:18px;text-align:center">Preview disabled for this file type (${esc(it.mime_type || "unknown")}) — click Download to open safely.</div>`;
        if (blobMime.startsWith("image/")) mediaHtml = `<img src="${_cabBlobUrl}" alt="${esc(it.title)}" style="max-width:100%;max-height:66vh;border-radius:8px;display:block;margin:0 auto" />`;
        else if (blobMime === "application/pdf") mediaHtml = `<iframe src="${_cabBlobUrl}" sandbox="allow-same-origin" style="width:100%;height:68vh;border:0;border-radius:8px;background:#fff"></iframe>`;
        else if (mime.startsWith("text/") || mime.includes("csv") || mime.includes("json")) mediaHtml = `<pre style="white-space:pre-wrap;max-height:60vh;overflow:auto;font-size:12px;margin:0">${esc(new TextDecoder().decode(rawBytes))}</pre>`;
        const pane = document.getElementById("cab-inline-preview");
        const fullHtml = `<div style="display:flex;flex-direction:column;gap:10px">
          <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap">
            <strong>${_fileIcon(it.mime_type, it.doc_type)} ${esc(it.title)}</strong>
            <a class="btn btn-primary btn-sm" href="${_cabBlobUrl}" download="${esc(it.filename || it.title)}">⬇ Download</a>
          </div>
          ${mediaHtml}
        </div>`;
        if (pane) pane.innerHTML = fullHtml;
        else openModal(it.title, fullHtml, true, { skipAutoMode: true, skipDraft: true });
      } catch (err) {
        toast(err.message || "Could not decrypt/open file.", true);
      }
    };

    const openSettingsModal = () => {
      const doubleOn = Boolean(sec.double_enc_enabled || cfg.doubleEnc);
      openModal("⚙ File Cabinet Settings, Sync & Security", `
        <form id="cab-set-form" class="form-grid">
          <div class="form-field full" style="background:rgba(245,158,11,0.10);border:1px solid rgba(245,158,11,0.42);border-radius:10px;padding:10px 12px;font-size:12px;line-height:1.45">
            <strong>⚠ Risk Disclaimers &amp; Privacy Notice:</strong><br/>
            • <strong>Sync is OFF by default</strong> so large scans/PDFs never unexpectedly consume server storage.<br/>
            • <strong>Double Encryption:</strong> If you enable a secondary passphrase and forget it, <strong>double-encrypted files cannot be recovered by anyone</strong> — not even the server admin.<br/>
            • Keep independent offline backups of vital legal originals (passports, titles, tax returns).
          </div>
          <div class="form-field full"><label class="checkbox-row" style="font-weight:700"><input type="checkbox" name="sync_on" ${cfg.syncOn ? "checked" : ""} /> Enable E2EE Sync for Cabinet Drawers &amp; Metadata</label></div>
          <div class="form-field full"><label class="checkbox-row"><input type="checkbox" name="blob_sync_on" ${cfg.blobSyncOn ? "checked" : ""} /> Also sync attached files &amp; scans (uses server quota!)</label></div>
          <div class="form-field"><label>Cabinet Theme</label><select name="theme">${CAB_THEMES.map(([id, l]) => `<option value="${id}" ${cfg.theme === id ? "selected" : ""}>${l}</option>`).join("")}</select></div>
          <div class="form-field"><label>Cabinet Layout</label><select name="layout">${CAB_LAYOUTS.map(([id, l]) => `<option value="${id}" ${cfg.layout === id ? "selected" : ""}>${l}</option>`).join("")}</select></div>
          <div class="form-field full"><label>Complexity / Depth Mode</label><select name="depth">${CAB_DEPTHS.map(([id, l, d]) => `<option value="${id}" ${cfg.depth === id ? "selected" : ""}>${l} — ${d}</option>`).join("")}</select></div>
          <div class="form-field full" style="border-top:1px solid var(--border-subtle);padding-top:10px">
            <strong>🔒 Optional Secondary Passphrase (Double Encryption)</strong>
            <div class="muted" style="font-size:11.5px;margin-top:2px">${doubleOn ? "Currently <strong>ENABLED</strong>. Leaving blank keeps your existing secondary passphrase." : "Encrypts files locally with a second AES-256-GCM key before saving or syncing."}</div>
          </div>
          <div class="form-field"><label>${doubleOn ? "New Passphrase (leave blank to keep)" : "Set Secondary Passphrase"}</label><input type="password" name="sec_pass" autocomplete="new-password" placeholder="Optional extra layer" /></div>
          <div class="form-field"><label>Hint (optional)</label><input type="text" name="sec_hint" value="${esc(sec.hint || "")}" placeholder="No secret in hint!" /></div>
          ${doubleOn ? `<div class="form-field full"><button type="button" class="btn btn-danger btn-sm" id="btn-cab-disable-2x">Disable Double Encryption for New Files</button></div>` : ""}
          <div class="modal-actions full"><button type="button" class="btn btn-ghost" id="cab-set-c">Cancel</button><button type="submit" class="btn btn-primary">Save Settings</button></div>
        </form>
      `, true, { skipAutoMode: true, skipDraft: true });
      document.getElementById("cab-set-c").onclick = closeModal;
      const disBtn = document.getElementById("btn-cab-disable-2x");
      if (disBtn) disBtn.onclick = async () => {
        if (!confirm("Turn off double encryption for new uploads? (Existing double-encrypted files stay encrypted until re-saved.)")) return;
        await api("/api/cabinet/security", { method: "POST", body: JSON.stringify({ double_enc_enabled: false }) });
        if (state.meta && state.meta.settings) state.meta.settings.cabinet_double_enc_enabled = "false";
        _lockCabKey();
        closeModal();
        toast("Double encryption turned off for new files.");
        renderCurrentView();
      };
      document.getElementById("cab-set-form").onsubmit = async (e) => {
        e.preventDefault();
        const f = e.target;
        const pass = f.sec_pass.value;
        if (pass && pass.length < 4) return toast("Secondary passphrase must be at least 4 characters.", true);
        if (pass) {
          const ver = await _createVerifier(pass);
          await api("/api/cabinet/security", { method: "POST", body: JSON.stringify({ double_enc_enabled: true, hint: f.sec_hint.value.trim(), ...ver }) });
        }
        state.cabTheme = f.theme.value;
        state.cabLayout = f.layout.value;
        state.cabDepth = f.depth.value;
        await saveCabSetting({
          cabinet_sync_enabled: f.sync_on.checked ? "true" : "false",
          cabinet_blob_sync_enabled: (f.sync_on.checked && f.blob_sync_on.checked) ? "true" : "false",
          cabinet_theme: f.theme.value,
          cabinet_layout: f.layout.value,
          cabinet_depth: f.depth.value,
        });
        closeModal();
        toast("File Cabinet settings saved!");
        renderCurrentView();
      };
    };

    const openWizard = () => {
      let step = 1;
      const wz = { depth: cfg.depth, theme: cfg.theme, layout: cfg.layout, drawers: new Set(["home", "taxes", "medical", "auto", "receipts", "ids_legal"]), syncOn: cfg.syncOn, blobSyncOn: cfg.blobSyncOn, secPass: "", secHint: "" };
      const starters = (cabData && cabData.starter_drawers) || [];
      const drawStep = () => {
        let body = "";
        if (step === 1) {
          body = `<div style="font-size:13px;margin-bottom:10px">Choose how simple or advanced you want your <strong>Virtual File Cabinet</strong> to feel:</div>
            <div style="display:grid;grid-template-columns:1fr 1fr;gap:8px">${CAB_DEPTHS.map(([id, l, d]) => `<button type="button" class="btn ${wz.depth === id ? "btn-primary" : "btn-ghost"}" style="flex-direction:column;align-items:flex-start;padding:12px;height:auto" data-wz-depth="${id}"><strong>${l}</strong><span class="muted" style="font-size:11px;font-weight:400">${d}</span></button>`).join("")}</div>`;
        } else if (step === 2) {
          body = `<div style="font-size:13px;margin-bottom:10px">Pick starter drawers to create (existing drawers are never overwritten):</div>
            <div style="display:grid;grid-template-columns:1fr 1fr;gap:6px;max-height:260px;overflow:auto">${starters.map((s) => `<label class="checkbox-row" style="padding:7px;border:1px solid var(--border-subtle);border-radius:8px;font-size:12px"><input type="checkbox" data-wz-dr="${esc(s.key)}" ${wz.drawers.has(s.key) ? "checked" : ""} /> ${esc(s.icon)} <strong>${esc(s.name)}</strong></label>`).join("")}</div>`;
        } else if (step === 3) {
          body = `<div style="font-size:13px;margin-bottom:8px"><strong>Theme:</strong></div>
            <div style="display:grid;grid-template-columns:repeat(3,1fr);gap:6px;margin-bottom:12px">${CAB_THEMES.map(([id, l]) => `<button type="button" class="btn ${wz.theme === id ? "btn-primary" : "btn-ghost"} btn-sm" data-wz-th="${id}">${l}</button>`).join("")}</div>
            <div style="font-size:13px;margin-bottom:8px"><strong>Layout:</strong></div>
            <div style="display:grid;grid-template-columns:repeat(3,1fr);gap:6px">${CAB_LAYOUTS.map(([id, l]) => `<button type="button" class="btn ${wz.layout === id ? "btn-primary" : "btn-ghost"} btn-sm" data-wz-ly="${id}">${l}</button>`).join("")}</div>`;
        } else {
          body = `<div style="background:rgba(245,158,11,0.10);border:1px solid rgba(245,158,11,0.42);border-radius:10px;padding:10px 12px;font-size:12px;margin-bottom:12px;line-height:1.45">
              <strong>⚠ Sync &amp; Encryption Risks:</strong><br/>
              • Sync is <strong>OFF by default</strong> (100% local). Turning it on uses encrypted sync server storage space.<br/>
              • Enabling an optional <strong>secondary passphrase</strong> adds a second AES-256-GCM layer — if lost, those files are <strong>permanently unrecoverable</strong>.
            </div>
            <label class="checkbox-row" style="margin-bottom:8px"><input type="checkbox" id="wz-sync-on" ${wz.syncOn ? "checked" : ""} /> Enable E2EE sync for cabinet metadata (drawers/tags)</label>
            <label class="checkbox-row" style="margin-bottom:12px"><input type="checkbox" id="wz-blob-on" ${wz.blobSyncOn ? "checked" : ""} /> Also sync attached file scans/PDFs (uses server quota)</label>
            <div class="form-grid">
              <div class="form-field"><label>Optional Secondary Passphrase</label><input type="password" id="wz-sec-pass" placeholder="Leave blank for none" value="${esc(wz.secPass)}" /></div>
              <div class="form-field"><label>Hint (optional)</label><input type="text" id="wz-sec-hint" placeholder="Optional hint" value="${esc(wz.secHint)}" /></div>
            </div>`;
        }
        openModal(`🧭 File Cabinet Setup Wizard (Step ${step}/4)`, `
          <div style="display:flex;flex-direction:column;gap:14px">
            <div>${body}</div>
            <div style="display:flex;justify-content:space-between;gap:8px">
              <button type="button" class="btn btn-ghost" id="wz-prev">${step === 1 ? "Close" : "← Back"}</button>
              <button type="button" class="btn btn-primary" id="wz-next">${step === 4 ? "Finish Setup ✓" : "Next →"}</button>
            </div>
          </div>
        `, true, { skipAutoMode: true, skipDraft: true });
        document.querySelectorAll("[data-wz-depth]").forEach((b) => { b.onclick = () => { wz.depth = b.dataset.wzDepth; drawStep(); }; });
        document.querySelectorAll("[data-wz-th]").forEach((b) => { b.onclick = () => { wz.theme = b.dataset.wzTh; drawStep(); }; });
        document.querySelectorAll("[data-wz-ly]").forEach((b) => { b.onclick = () => { wz.layout = b.dataset.wzLy; drawStep(); }; });
        document.querySelectorAll("[data-wz-dr]").forEach((cb) => { cb.onchange = () => { if (cb.checked) wz.drawers.add(cb.dataset.wzDr); else wz.drawers.delete(cb.dataset.wzDr); }; });
        document.getElementById("wz-prev").onclick = () => { if (step === 1) closeModal(); else { step--; drawStep(); } };
        document.getElementById("wz-next").onclick = async () => {
          if (step < 4) { step++; drawStep(); return; }
          const syncOn = Boolean(document.getElementById("wz-sync-on")?.checked);
          const blobOn = syncOn && Boolean(document.getElementById("wz-blob-on")?.checked);
          const sp = (document.getElementById("wz-sec-pass")?.value || "");
          const sh = (document.getElementById("wz-sec-hint")?.value || "").trim();
          if (sp && sp.length < 4) return toast("Secondary passphrase must be 4+ characters.", true);
          if (wz.drawers.size) await api("/api/cabinet/drawers/seed", { method: "POST", body: JSON.stringify({ keys: [...wz.drawers] }) });
          if (sp) {
            const ver = await _createVerifier(sp);
            await api("/api/cabinet/security", { method: "POST", body: JSON.stringify({ double_enc_enabled: true, hint: sh, ...ver }) });
          }
          state.cabTheme = wz.theme;
          state.cabLayout = wz.layout;
          state.cabDepth = wz.depth;
          await saveCabSetting({
            cabinet_wizard_done: "true",
            cabinet_theme: wz.theme,
            cabinet_layout: wz.layout,
            cabinet_depth: wz.depth,
            cabinet_sync_enabled: syncOn ? "true" : "false",
            cabinet_blob_sync_enabled: blobOn ? "true" : "false",
          });
          closeModal();
          toast("Virtual File Cabinet ready!");
          renderCurrentView();
        };
      };
      drawStep();
    };

    // Every id must be unique in the page (getElementById only returns the first match), so the
    // empty-state card uses its own "-empty" ids and each one is bound here.
    ["btn-cab-wizard", "btn-cab-wizard-empty", "btn-cab-wizard-banner"].forEach((id) => {
      const b = document.getElementById(id);
      if (b) b.onclick = openWizard;
    });
    ["btn-cab-add-file", "btn-cab-add-file-empty"].forEach((id) => {
      const b = document.getElementById(id);
      if (b) b.onclick = () => openFileModal(null);
    });
    const addDrBtn = document.getElementById("btn-cab-add-drawer");
    if (addDrBtn) addDrBtn.onclick = () => openDrawerModal(null);
    const setBtn = document.getElementById("btn-cab-settings");
    if (setBtn) setBtn.onclick = openSettingsModal;

    document.querySelectorAll("[data-cab-edit-drawer]").forEach((b) => {
      b.onclick = () => { const d = drawers.find((x) => String(x.id) === b.dataset.cabEditDrawer); if (d) openDrawerModal(d); };
    });
    document.querySelectorAll("[data-cab-del-drawer]").forEach((b) => {
      b.onclick = async () => {
        if (!confirm("Delete this drawer? Files inside will become Unfiled (not deleted).")) return;
        await api(`/api/cabinet/drawers/${b.dataset.cabDelDrawer}/delete`, { method: "POST", body: "{}" });
        state.cabDrawerId = "__all__";
        toast("Drawer removed (files kept as Unfiled).");
        renderCurrentView();
      };
    });
    document.querySelectorAll("[data-cab-preview]").forEach((b) => {
      b.onclick = () => previewItem(b.dataset.cabPreview);
    });
    document.querySelectorAll("[data-cab-edit]").forEach((b) => {
      b.onclick = () => { const it = items.find((x) => String(x.id) === b.dataset.cabEdit); if (it) openFileModal(it); };
    });
    document.querySelectorAll("[data-cab-del]").forEach((b) => {
      b.onclick = async () => {
        if (!confirm("Delete this file and its attachment from File Cabinet?")) return;
        await api(`/api/cabinet/items/${b.dataset.cabDel}/delete`, { method: "POST", body: "{}" });
        toast("File deleted.");
        renderCurrentView();
      };
    });
    document.querySelectorAll("[data-cab-star]").forEach((b) => {
      b.onclick = async () => {
        const it = items.find((x) => String(x.id) === b.dataset.cabStar);
        if (!it) return;
        await api("/api/cabinet/items", { method: "POST", body: JSON.stringify({ ...it, is_starred: !it.is_starred }) });
        renderCurrentView();
      };
    });
  }

  window.LifeLedgerFileCabinet = { renderView, wireEvents };
})();
