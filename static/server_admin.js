/* =====================================================================
 * LifeLedger Desktop — Dedicated Server Admin & Role Panel (server_admin.js)
 *
 * Dynamically visible whenever the signed-in sync account holds at least
 * one server role permission (Admin, Moderator, or any custom role).
 * Every tab, button, and API call honors the user's exact permissions.
 * ===================================================================== */
window.ServerAdminPanel = (function () {
  "use strict";

  const ALL_PERMS_FALLBACK = [
    { key: "manage_users", label: "Manage Users", group: "People" },
    { key: "delete_users", label: "Delete Users & Archives", group: "People" },
    { key: "manage_roles", label: "Manage Roles", group: "People" },
    { key: "manage_ip_bans", label: "IP Bans", group: "Access" },
    { key: "manage_proxies", label: "Proxies & Mobile Access", group: "Access" },
    { key: "manage_limits", label: "Storage & Signup Limits", group: "Server" },
    { key: "manage_notifications", label: "Notifications & Push", group: "Server" },
    { key: "view_database", label: "Database Inspector", group: "Data" },
    { key: "manage_backups", label: "Server Backups", group: "Data" },
    { key: "view_security", label: "Security & Traffic", group: "Monitor" },
    { key: "view_audit", label: "Audit Log", group: "Monitor" },
    { key: "manage_updates", label: "Updates & Dependencies", group: "Server" },
  ];

  function _me(state) {
    return (state && state.sync && state.sync.me) || null;
  }

  function getPermissions(state) {
    const me = _me(state);
    const cfg = (state && state.sync && state.sync.config) || {};
    const role = String((me && me.role) || cfg.user_role || "user").toLowerCase();
    if (role === "admin" || (me && me.is_full_admin)) {
      return ALL_PERMS_FALLBACK.map((p) => p.key);
    }
    if (me && Array.isArray(me.permissions)) return me.permissions.slice();
    return [];
  }

  function isSignedIn(state) {
    const sy = (state && state.sync) || {};
    const cfg = sy.config || {};
    return Boolean(cfg.has_token || cfg.signed_in);
  }

  function isFullAdmin(state) {
    if (!isSignedIn(state)) return false;
    const me = _me(state);
    const cfg = (state && state.sync && state.sync.config) || {};
    return Boolean((me && (me.is_full_admin || me.role === "admin")) || cfg.user_role === "admin");
  }

  function isStaff(state) {
    if (!isSignedIn(state)) return false;
    if (isFullAdmin(state)) return true;
    const me = _me(state);
    if (me && me.is_staff) return true;
    return getPermissions(state).length > 0;
  }

  function hasPerm(state, perm) {
    if (!isSignedIn(state)) return false;
    if (isFullAdmin(state)) return true;
    const list = getPermissions(state);
    if (Array.isArray(perm)) return perm.some((p) => list.includes(p));
    return list.includes(perm);
  }

  function getRoleLabel(state) {
    const me = _me(state);
    if (me && me.role_name) return String(me.role_name);
    if (isFullAdmin(state)) return "Admin";
    const r = String((me && me.role) || "user");
    return r.charAt(0).toUpperCase() + r.slice(1);
  }

  function getRoleColor(state) {
    const me = _me(state);
    return (me && me.role_color) || (isFullAdmin(state) ? "#4f8cff" : "#f59e0b");
  }

  function esc(s) {
    return String(s === null || s === undefined ? "" : s)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function fmtBytes(n) {
    const v = Number(n || 0);
    if (v >= 1024 ** 3) return `${(v / 1024 ** 3).toFixed(2)} GB`;
    if (v >= 1024 ** 2) return `${(v / 1024 ** 2).toFixed(1)} MB`;
    if (v >= 1024) return `${(v / 1024).toFixed(1)} KB`;
    return `${v} B`;
  }

  function fmtTs(s) {
    return String(s || "").slice(0, 19).replace("T", " ") || "—";
  }

  function _availableTabs(state) {
    const tabs = [];
    tabs.push({ id: "overview", label: "Overview & Limits", icon: "📊", show: true });
    if (hasPerm(state, ["manage_users", "manage_roles", "delete_users"])) {
      tabs.push({ id: "users", label: "Users & Roles", icon: "👥", show: true });
      tabs.push({ id: "social", label: "Social Admin", icon: "🌐", show: true });
      tabs.push({ id: "whitelists", label: "Whitelists", icon: "🧾", show: true });
    }
    if (hasPerm(state, ["manage_ip_bans", "manage_proxies"])) {
      tabs.push({ id: "access", label: "Access & Moderation", icon: "🚧", show: true });
    }
    if (hasPerm(state, ["view_database", "manage_backups"])) {
      tabs.push({ id: "database", label: "Database & Backups", icon: "🗄", show: true });
    }
    if (hasPerm(state, "manage_notifications")) {
      tabs.push({ id: "notifications", label: "Notifications & Push", icon: "🔔", show: true });
    }
    if (hasPerm(state, ["view_security", "view_audit"])) {
      tabs.push({ id: "security", label: "Security & Audit", icon: "🛡", show: true });
    }
    if (hasPerm(state, "manage_updates")) {
      tabs.push({ id: "updates", label: "Updates & Deps", icon: "⟳", show: true });
    }
    return tabs;
  }

  function ensureStore(state) {
    if (!state.srvAdmin) {
      state.srvAdmin = {
        tab: "overview",
        loading: false,
        err: "",
        roles: [],
        availPerms: ALL_PERMS_FALLBACK,
        editingRole: null,
        ipBans: [],
        plaid: null,
        teller: null,
        database: null,
        dbCheck: null,
        backups: [],
        backupCfg: null,
        notifs: [],
        notifCfg: null,
        pushUsage: null,
        webpush: null,
        security: null,
        secFilter: "all",
        secQuery: "",
        deps: null,
        social: null,
        socialTagFilter: "all",
      };
    }
    return state.srvAdmin;
  }

  async function loadForTab(state, syncRelay, tabId, opts = {}) {
    const sa = ensureStore(state);
    if (!isStaff(state)) return;
    const tabs = _availableTabs(state);
    const active = tabs.some((t) => t.id === tabId) ? tabId : (tabs[0] ? tabs[0].id : "overview");
    sa.tab = active;
    sa.loading = true;
    sa.err = "";
    try {
      const jobs = [];
      if (active === "overview") {
        jobs.push(syncRelay("GET", "/sync/v1/admin/overview").then((r) => { if (r && r.ok) state.sync.adminOverview = r.data; }).catch(() => {}));
        if (hasPerm(state, ["manage_limits", "manage_updates", "view_database"])) {
          jobs.push(syncRelay("GET", "/sync/v1/admin/settings").then((r) => { if (r && r.ok && r.data.settings) state.sync.adminSettings = r.data.settings; }).catch(() => {}));
        }
      } else if (active === "whitelists") {
        jobs.push(syncRelay("GET", "/sync/v1/admin/users").then((r) => { if (r && r.ok) state.sync.adminUsers = r.data.users || []; }).catch(() => {}));
        jobs.push(syncRelay("GET", "/sync/v1/admin/hunter-sync").then((r) => { if (r && r.ok) sa.hunterLogCount = Number(r.data.log_count || 0); }).catch(() => {}));
      } else if (active === "social") {
        const tf = encodeURIComponent(sa.socialTagFilter || "all");
        jobs.push(syncRelay("GET", `/sync/v1/admin/social?tag_status=${tf}`).then((r) => {
          if (r && r.ok) sa.social = r.data;
          else sa.err = (r && (r.error || (r.data && r.data.error))) || "Could not load Social Admin.";
        }).catch((e) => { sa.err = (e && e.message) || "Could not load Social Admin."; }));
      } else if (active === "users") {
        jobs.push(syncRelay("GET", "/sync/v1/admin/users").then((r) => { if (r && r.ok) state.sync.adminUsers = r.data.users || []; }).catch(() => {}));
        if (hasPerm(state, ["manage_roles", "manage_users"])) {
          jobs.push(syncRelay("GET", "/sync/v1/admin/roles").then((r) => {
            if (r && r.ok) {
              sa.roles = r.data.roles || [];
              if (Array.isArray(r.data.available_permissions) && r.data.available_permissions.length) {
                sa.availPerms = r.data.available_permissions;
              }
            }
          }).catch(() => {}));
        }
      } else if (active === "access") {
        if (hasPerm(state, "manage_ip_bans")) {
          jobs.push(syncRelay("GET", "/sync/v1/admin/ip-bans").then((r) => { if (r && r.ok) sa.ipBans = r.data.ip_bans || []; }).catch(() => {}));
        }
        if (hasPerm(state, "manage_proxies")) {
          jobs.push(syncRelay("GET", "/sync/v1/admin/mobile-access").then((r) => { if (r && r.ok) state.sync.adminMobileBlocked = Boolean(r.data.mobile_blocked); }).catch(() => {}));
          jobs.push(syncRelay("GET", "/sync/v1/admin/mail-proxy").then((r) => { if (r && r.ok) state.sync.adminMailProxy = r.data; }).catch(() => {}));
          jobs.push(syncRelay("GET", "/sync/v1/admin/plaid-proxy").then((r) => { if (r && r.ok) sa.plaid = r.data; }).catch(() => {}));
          jobs.push(syncRelay("GET", "/sync/v1/admin/teller-proxy").then((r) => { if (r && r.ok) sa.teller = r.data; }).catch(() => {}));
        }
      } else if (active === "database") {
        if (hasPerm(state, "view_database")) {
          jobs.push(syncRelay("GET", "/sync/v1/admin/database?limit=60").then((r) => {
            if (r && r.ok) sa.database = r.data;
            else sa.err = (r && (r.error || (r.data && r.data.error))) || "Could not load database stats.";
          }).catch((e) => { sa.err = (e && e.message) || "Could not load database stats."; }));
        }
        if (hasPerm(state, ["manage_backups", "view_database"])) {
          jobs.push(syncRelay("GET", "/sync/v1/admin/backups").then((r) => {
            if (r && r.ok) {
              sa.backups = r.data.backups || [];
              sa.backupCfg = r.data.settings || null;
            } else if (!sa.err) {
              sa.err = (r && (r.error || (r.data && r.data.error))) || "Could not load server backups.";
            }
          }).catch((e) => { if (!sa.err) sa.err = (e && e.message) || "Could not load server backups."; }));
        }
      } else if (active === "notifications") {
        jobs.push(syncRelay("GET", "/sync/v1/admin/notifications").then((r) => {
          if (r && r.ok) {
            sa.notifs = r.data.notifications || [];
            sa.notifCfg = r.data.settings || null;
            sa.webpush = r.data.webpush || null;
            sa.pushUsage = r.data.push_usage || null;
          }
        }).catch(() => {}));
        if (hasPerm(state, ["manage_users", "manage_notifications"])) {
          jobs.push(syncRelay("GET", "/sync/v1/admin/users").then((r) => { if (r && r.ok) state.sync.adminUsers = r.data.users || []; }).catch(() => {}));
        }
      } else if (active === "security") {
        if (hasPerm(state, "view_security")) {
          const qs = `?filter=${encodeURIComponent(sa.secFilter || "all")}&q=${encodeURIComponent(sa.secQuery || "")}`;
          jobs.push(syncRelay("GET", `/sync/v1/admin/security${qs}`).then((r) => { if (r && r.ok) sa.security = r.data; }).catch(() => {}));
        }
        if (hasPerm(state, "view_audit")) {
          jobs.push(syncRelay("GET", "/sync/v1/admin/audit").then((r) => {
            if (r && r.ok) {
              state.sync.adminAudit = r.data.events || [];
              state.sync.adminAuditEnabled = r.data.enabled !== false;
            }
          }).catch(() => {}));
        }
      } else if (active === "updates") {
        const reqBr = state.sync.adminUpdaterBranch || "master";
        const fqs = opts.fetchRemote ? "&fetch=1" : "";
        jobs.push(syncRelay("GET", `/sync/v1/admin/updates/status?branch=${encodeURIComponent(reqBr)}${fqs}`).then((r) => { if (r && r.ok) state.sync.adminUpdater = r.data; else if (r && r.error) sa.err = r.error; }).catch((e) => { sa.err = e.message || ""; }));
        jobs.push(syncRelay("GET", "/sync/v1/admin/dependencies").then((r) => { if (r && r.ok) sa.deps = r.data; }).catch(() => {}));
        if (hasPerm(state, ["manage_limits", "manage_updates"])) {
          jobs.push(syncRelay("GET", "/sync/v1/admin/settings").then((r) => { if (r && r.ok && r.data.settings) state.sync.adminSettings = r.data.settings; }).catch(() => {}));
        }
      }
      await Promise.all(jobs);
    } catch (err) {
      sa.err = (err && err.message) || "Failed to load server admin data.";
    } finally {
      sa.loading = false;
    }
  }

  function _renderOverview(state) {
    const ov = state.sync.adminOverview;
    const cfg = state.sync.adminSettings;
    const perms = getPermissions(state);
    const canLimits = hasPerm(state, "manage_limits");
    return `
      <div class="kpi-grid mb-16">
        <div class="kpi-card"><div class="kpi-label">Total Accounts</div><div class="kpi-value">${ov ? ov.users.total : "—"}</div><div class="kpi-sub">${ov ? `${ov.users.approved} approved • ${ov.users.pending} pending` : "Loading…"}</div></div>
        <div class="kpi-card"><div class="kpi-label">Active Sessions</div><div class="kpi-value">${ov ? ov.active_sessions : "—"}</div><div class="kpi-sub">Signed-in devices</div></div>
        <div class="kpi-card"><div class="kpi-label">Total Encrypted Storage</div><div class="kpi-value">${ov ? fmtBytes(ov.total_storage_bytes) : "—"}</div><div class="kpi-sub">Zero-knowledge ciphertext</div></div>
        <div class="kpi-card"><div class="kpi-label">Your Role &amp; Access</div><div class="kpi-value" style="font-size:18px;color:${esc(getRoleColor(state))}">${esc(getRoleLabel(state))}</div><div class="kpi-sub">${isFullAdmin(state) ? "Full server access (12/12)" : `${perms.length} granted permission(s)`}</div></div>
      </div>

      ${canLimits && cfg ? `
        <div class="card mb-16">
          <div class="card-header">
            <div>
              <div class="card-title">⚙ Server Storage, Signup &amp; Sync Limits</div>
              <div class="card-subtitle">Controls public account requests, user caps, and per-user storage quotas on ${esc(state.sync.config.server_url || "your server")}.</div>
            </div>
          </div>
          <form id="sa-limits-form" class="form-grid">
            <div class="form-field">
              <label>Max Users (0 = unlimited)</label>
              <input type="number" name="max_users" min="0" max="10000" value="${esc(cfg.max_users != null ? cfg.max_users : 10)}" required />
            </div>
            <div class="form-field">
              <label>Max Quota per User (MB)</label>
              <input type="number" name="default_quota_mb" id="sa-quota-mb" min="50" max="102400" value="${esc(cfg.default_quota_mb)}" required />
              <div style="display:flex;gap:5px;margin-top:4px;flex-wrap:wrap">
                ${[512, 1024, 2048, 5120].map((v) => `<button type="button" class="btn btn-ghost btn-sm" style="padding:2px 7px;font-size:10.5px" data-sa-quota="${v}">${v >= 1024 ? (v / 1024) + " GB" : v + " MB"}</button>`).join("")}
              </div>
            </div>
            <div class="form-field">
              <label>Max Sync Revisions (1–200)</label>
              <input type="number" name="max_revisions" min="1" max="200" value="${esc(cfg.max_revisions)}" required />
            </div>
            <div class="form-field">
              <label>Max Cloud Backups per User (0–10)</label>
              <input type="number" name="max_backups_per_user" min="0" max="10" value="${esc(cfg.max_backups_per_user)}" required />
            </div>
            <div class="form-field">
              <label>Max Single Upload Body (MB)</label>
              <input type="number" name="max_upload_mb" min="10" max="4096" value="${esc(cfg.max_upload_mb)}" required />
            </div>
            <div class="form-field" style="justify-content:flex-end;gap:8px">
              <label class="checkbox-row"><input type="checkbox" name="public_signup_enabled" ${cfg.public_signup_enabled ? "checked" : ""} /> Allow Public Sign-Up (off by default)</label>
              <label class="checkbox-row"><input type="checkbox" name="community_enabled" ${cfg.community_enabled ? "checked" : ""} /> Enable Community Courses &amp; Feed</label>
              <label class="checkbox-row"><input type="checkbox" name="auto_import_starter_courses" ${cfg.auto_import_starter_courses !== false ? "checked" : ""} /> Auto-import Starter Disc Golf Courses</label>
              <label class="checkbox-row"><input type="checkbox" name="apply_quota_to_users" /> Apply quota to all existing users</label>
            </div>
            <div class="form-field full" style="display:flex;justify-content:flex-end">
              <button type="submit" class="btn btn-primary btn-sm">💾 Save Server Limits</button>
            </div>
          </form>
        </div>
      ` : !canLimits ? `
        <div class="card mb-16">
          <div class="card-title">Your Active Permissions</div>
          <div style="display:flex;gap:6px;flex-wrap:wrap;margin-top:8px">
            ${perms.map((p) => `<span class="badge badge-blue">${esc(p)}</span>`).join("")}
          </div>
          <div class="muted mt-8" style="font-size:12px">Your role does not include <code>manage_limits</code>. Ask a full Admin to adjust server signup/quota limits or grant more permissions.</div>
        </div>
      ` : ""}
    `;
  }

  function _renderUsers(state) {
    const sa = ensureStore(state);
    const users = state.sync.adminUsers || [];
    const roles = sa.roles || [];
    const avail = sa.availPerms && sa.availPerms.length ? sa.availPerms : ALL_PERMS_FALLBACK;
    const canManageUsers = hasPerm(state, "manage_users");
    const canManageRoles = hasPerm(state, "manage_roles");
    const canDelete = hasPerm(state, "delete_users");
    const fullAdmin = isFullAdmin(state);
    const pending = users.filter((u) => u.status === "pending");
    const editRole = sa.editingRole;

    return `
      ${pending.length && canManageUsers ? `
        <div class="card mb-16" style="border-left:4px solid #f59e0b">
          <div class="card-header"><div class="card-title">⏳ Pending Account Requests (${pending.length})</div></div>
          <div class="table-wrap"><table>
            <thead><tr><th>Username</th><th>Requested</th><th class="right">Decision</th></tr></thead>
            <tbody>
              ${pending.map((u) => `<tr>
                <td><strong>${esc(u.username)}</strong></td>
                <td class="muted num">${esc(fmtTs(u.created_at))}</td>
                <td class="right" style="white-space:nowrap">
                  <button type="button" class="btn btn-primary btn-sm" data-sa-uact="approve" data-sa-uid="${esc(u.id)}">✓ Approve</button>
                  <button type="button" class="btn btn-danger btn-sm" data-sa-uact="reject" data-sa-uid="${esc(u.id)}">✕ Reject</button>
                </td>
              </tr>`).join("")}
            </tbody>
          </table></div>
        </div>
      ` : ""}

      <div class="card mb-16">
        <div class="card-header">
          <div>
            <div class="card-title">👥 All Server Accounts (${users.length})</div>
            <div class="card-subtitle">Metadata only — server never stores plaintext vault data or keys.</div>
          </div>
          <button type="button" class="btn btn-ghost btn-sm" id="btn-sa-refresh-users">↻ Refresh</button>
        </div>
        <div class="table-wrap"><table>
          <thead><tr><th>User</th><th>Role</th><th>Status</th><th class="right">Devices</th><th class="right">Storage / Quota</th><th class="right">Actions</th></tr></thead>
          <tbody>
            ${users.map((u) => {
              const rObj = roles.find((r) => r.slug === String(u.role || "user").toLowerCase());
              const rCol = (rObj && rObj.color) || (u.role === "admin" ? "#4f8cff" : u.role === "mod" ? "#f59e0b" : "#6b7280");
              const targetIsAdmin = String(u.role || "").toLowerCase() === "admin";
              const canTouchTarget = fullAdmin || !targetIsAdmin;
              const qMb = Math.round(Number(u.quota_bytes || 0) / (1024 * 1024));
              return `<tr>
                <td><strong>${esc(u.username)}</strong><div class="muted" style="font-size:10.5px">${esc(u.last_ip || "")}${u.last_login_at ? ` • ${esc(fmtTs(u.last_login_at).slice(0, 16))}` : ""}</div></td>
                <td>
                  ${canManageRoles && canTouchTarget && roles.length ? `
                    <select data-sa-role-select="${esc(u.id)}" style="font-size:11.5px;padding:3px 6px;border-radius:7px;border:1px solid ${esc(rCol)};background:var(--surface-2);color:var(--text-primary)">
                      ${roles.filter((r) => fullAdmin || r.slug !== "admin").map((r) => `<option value="${esc(r.slug)}" ${String(u.role) === r.slug ? "selected" : ""}>${esc(r.name)}</option>`).join("")}
                    </select>
                  ` : `<span class="badge" style="background:${esc(rCol)}22;color:${esc(rCol)};border:1px solid ${esc(rCol)}55">${esc((rObj && rObj.name) || u.role)}</span>`}
                </td>
                <td><span class="badge ${u.status === "approved" ? "badge-green" : u.status === "pending" ? "badge-amber" : "badge-red"}">${esc(u.status)}</span></td>
                <td class="right num">${esc(u.active_devices || 0)}</td>
                <td class="right num">${fmtBytes(u.storage_bytes)} <span class="muted">/ ${qMb} MB</span></td>
                <td class="right" style="white-space:nowrap">
                  ${canManageUsers && canTouchTarget ? `
                    ${u.status === "pending" ? `<button type="button" class="link-btn" data-sa-uact="approve" data-sa-uid="${esc(u.id)}">Approve</button> · ` : ""}
                    ${(u.status === "disabled" || u.status === "rejected") ? `<button type="button" class="link-btn" data-sa-uact="enable" data-sa-uid="${esc(u.id)}">Enable</button> · ` : ""}
                    ${u.status === "approved" && !targetIsAdmin ? `<button type="button" class="link-btn" data-sa-uact="disable" data-sa-uid="${esc(u.id)}">Disable</button> · ` : ""}
                    ${u.is_banned ? `<button type="button" class="link-btn" data-sa-uact="unban" data-sa-uid="${esc(u.id)}">Unban</button> · ` : `<button type="button" class="link-btn danger" data-sa-ban-uid="${esc(u.id)}" data-sa-ban-name="${esc(u.username)}">Ban</button> · `}
                    <button type="button" class="link-btn" data-sa-quota-uid="${esc(u.id)}" data-sa-quota-cur="${qMb}" data-sa-quota-name="${esc(u.username)}">Quota</button> ·
                    <button type="button" class="link-btn" data-sa-uact="revoke-sessions" data-sa-uid="${esc(u.id)}">Revoke</button>
                    ${canDelete && !targetIsAdmin ? ` · <button type="button" class="link-btn danger" data-sa-del-uid="${esc(u.id)}" data-sa-del-name="${esc(u.username)}">Delete</button>` : ""}
                  ` : `<span class="muted" style="font-size:11px">Protected</span>`}
                </td>
              </tr>`;
            }).join("")}
          </tbody>
        </table></div>
      </div>

      ${canManageRoles || roles.length ? `
        <div class="card mb-16">
          <div class="card-header">
            <div>
              <div class="card-title">🎭 Roles &amp; Permission Control</div>
              <div class="card-subtitle">Give friends Moderator or custom partial-admin roles — they automatically get their own tab in Desktop &amp; Mobile.</div>
            </div>
            ${canManageRoles ? `<button type="button" class="btn btn-primary btn-sm" id="btn-sa-new-role">＋ New Custom Role</button>` : ""}
          </div>
          <div class="table-wrap mb-16"><table>
            <thead><tr><th>Role</th><th>Type</th><th class="right">Users</th><th>Granted Permissions</th><th class="right">Actions</th></tr></thead>
            <tbody>
              ${roles.map((r) => `<tr>
                <td><span class="badge" style="background:${esc(r.color)}22;color:${esc(r.color)};border:1px solid ${esc(r.color)}55">${esc(r.name)}</span> <code style="font-size:10.5px">${esc(r.slug)}</code></td>
                <td class="muted" style="font-size:11.5px">${r.is_system ? "System" : "Custom"}</td>
                <td class="right num">${esc(r.user_count || 0)}</td>
                <td style="font-size:11px">${r.slug === "admin" ? "<strong>All Permissions (Full Admin)</strong>" : (r.permissions || []).length ? (r.permissions || []).map((p) => `<span class="badge badge-neutral" style="margin:1px 2px;font-size:9.5px">${esc(p)}</span>`).join("") : `<span class="muted">None (standard user)</span>`}</td>
                <td class="right" style="white-space:nowrap">
                  ${canManageRoles && r.slug !== "admin" ? `
                    <button type="button" class="link-btn" data-sa-edit-role="${esc(r.slug)}">Edit</button>
                    ${!r.is_system ? ` · <button type="button" class="link-btn danger" data-sa-del-role="${esc(r.slug)}" data-sa-del-rname="${esc(r.name)}">Delete</button>` : ""}
                  ` : `<span class="muted" style="font-size:11px">Locked</span>`}
                </td>
              </tr>`).join("")}
            </tbody>
          </table></div>

          ${editRole && canManageRoles ? `
            <form id="sa-role-form" style="background:var(--surface-2);border:1px solid var(--border);border-radius:12px;padding:14px">
              <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px">
                <strong>${editRole._isNew ? "Create Custom Role" : `Edit Role: ${esc(editRole.name)} (${esc(editRole.slug)})`}</strong>
                <button type="button" class="btn btn-ghost btn-sm" id="btn-sa-cancel-role">Cancel</button>
              </div>
              <div class="form-grid mb-12">
                <div class="form-field">
                  <label>Display Name</label>
                  <input type="text" name="name" value="${esc(editRole.name || "")}" placeholder="e.g. Support Helper" maxlength="40" required />
                </div>
                <div class="form-field">
                  <label>Role Key (slug)</label>
                  <input type="text" name="slug" value="${esc(editRole.slug || "")}" placeholder="e.g. helper" maxlength="32" ${editRole._isNew ? "" : "readonly"} />
                </div>
                <div class="form-field">
                  <label>Badge Color</label>
                  <input type="color" name="color" value="${esc(editRole.color || "#8b5cf6")}" style="height:36px;padding:2px" />
                </div>
              </div>
              <div style="font-size:12px;font-weight:700;margin-bottom:6px">Allowed Server Admin Permissions</div>
              <div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(230px,1fr));gap:8px;margin-bottom:12px">
                ${avail.map((p) => {
                  const lockedPerm = !fullAdmin && p.key === "manage_roles";
                  const checked = (editRole.permissions || []).includes(p.key);
                  return `<label class="checkbox-row" style="padding:7px 9px;border:1px solid var(--border-subtle);border-radius:8px;background:var(--surface)">
                    <input type="checkbox" name="perm" value="${esc(p.key)}" ${checked ? "checked" : ""} ${lockedPerm ? "disabled" : ""} />
                    <span><strong style="font-size:12px">${esc(p.label)}</strong><div class="muted" style="font-size:10.5px">${esc(p.group || "")}${p.description ? ` — ${esc(p.description)}` : ""}</div></span>
                  </label>`;
                }).join("")}
              </div>
              <div style="display:flex;justify-content:flex-end;gap:8px">
                <button type="submit" class="btn btn-primary btn-sm">💾 ${editRole._isNew ? "Create Role" : "Save Role"}</button>
              </div>
            </form>
          ` : ""}
        </div>
      ` : ""}
    `;
  }

  function _renderAccess(state) {
    const sa = ensureStore(state);
    const canBans = hasPerm(state, "manage_ip_bans");
    const canProx = hasPerm(state, "manage_proxies");
    const mp = state.sync.adminMailProxy;
    const mb = state.sync.adminMobileBlocked;
    const pl = sa.plaid;
    const tl = sa.teller;

    return `
      ${canProx ? `
        <div class="card mb-16">
          <div class="card-header"><div class="card-title">🔌 Live Access &amp; Relay Controls</div></div>
          <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:10px;margin-bottom:14px">
            <div style="padding:12px;border:1px solid var(--border-subtle);border-radius:10px;background:var(--surface-2)">
              <div style="font-weight:700;font-size:12.5px">📱 Mobile PWA Access</div>
              <div class="muted" style="font-size:11px;margin:4px 0 8px">Block or allow all mobile web app connections instantly.</div>
              <button type="button" class="btn ${mb ? "btn-danger" : "btn-primary"} btn-sm" id="btn-sa-toggle-mobile">${mb ? "BLOCKED (Click to Allow)" : "ALLOWED (Click to Block)"}</button>
            </div>
            <div style="padding:12px;border:1px solid var(--border-subtle);border-radius:10px;background:var(--surface-2)">
              <div style="font-weight:700;font-size:12.5px">✉ Mobile Mail Relay</div>
              <div class="muted" style="font-size:11px;margin:4px 0 8px">Zero-storage IMAP/SMTP relay for Mobile Mail.</div>
              <button type="button" class="btn ${mp && mp.enabled ? "btn-primary" : "btn-ghost"} btn-sm" id="btn-sa-toggle-mail">${mp && mp.enabled ? "ON (Click to Turn Off)" : "OFF (Click to Turn On)"}</button>
            </div>
            <div style="padding:12px;border:1px solid var(--border-subtle);border-radius:10px;background:var(--surface-2)">
              <div style="font-weight:700;font-size:12.5px">🏦 Teller.io Proxy (Legacy)</div>
              <div class="muted" style="font-size:11px;margin:4px 0 8px">Deprecated mTLS proxy toggle.</div>
              <button type="button" class="btn ${tl && tl.enabled ? "btn-primary" : "btn-ghost"} btn-sm" id="btn-sa-toggle-teller">${tl && tl.enabled ? "ON" : "OFF"}</button>
            </div>
          </div>

          ${pl ? `
            <form id="sa-plaid-form" style="border-top:1px solid var(--border-subtle);padding-top:12px">
              <div style="font-weight:700;font-size:13px;margin-bottom:8px">🏦 Plaid Free Tier Proxy &amp; Per-User Keys</div>
              <div class="form-grid">
                <div class="form-field"><label>Environment</label><select name="env"><option value="sandbox" ${pl.env === "sandbox" ? "selected" : ""}>sandbox</option><option value="development" ${pl.env === "development" ? "selected" : ""}>development</option><option value="production" ${pl.env === "production" ? "selected" : ""}>production</option></select></div>
                <div class="form-field"><label>Optional Host Client ID</label><input type="text" name="client_id" value="${esc(pl.client_id || "")}" placeholder="Leave blank if users supply their own" /></div>
                <div class="form-field"><label>Optional Host Secret</label><input type="password" name="secret" placeholder="${pl.has_secret ? "Saved (leave blank to keep)" : "Not set"}" /></div>
                <div class="form-field" style="justify-content:center;gap:6px">
                  <label class="checkbox-row"><input type="checkbox" name="enabled" ${pl.enabled ? "checked" : ""} /> Enable Plaid Relay</label>
                  <label class="checkbox-row"><input type="checkbox" name="allow_user_keys" ${pl.allow_user_keys !== false ? "checked" : ""} /> Allow Per-User Keys</label>
                  <label class="checkbox-row"><input type="checkbox" name="require_auth" ${pl.require_auth !== false ? "checked" : ""} /> Require Auth</label>
                  <label class="checkbox-row"><input type="checkbox" name="share_host_globally" ${pl.share_host_globally ? "checked" : ""} /> Share Host Key Globally</label>
                </div>
                <div class="form-field full" style="display:flex;justify-content:flex-end"><button type="submit" class="btn btn-primary btn-sm">Save Plaid Relay Config</button></div>
              </div>
            </form>
          ` : ""}
        </div>
      ` : ""}

      ${canBans ? `
        <div class="card mb-16">
          <div class="card-header"><div class="card-title">🚫 IP Bans (${(sa.ipBans || []).length})</div></div>
          <form id="sa-ipban-form" style="display:flex;gap:8px;flex-wrap:wrap;margin-bottom:12px">
            <input type="text" name="ip_address" placeholder="IP address (e.g. 203.0.113.5)" required style="min-width:190px;flex:1" />
            <input type="text" name="reason" placeholder="Reason (optional)" style="min-width:180px;flex:1" />
            <button type="submit" class="btn btn-danger btn-sm">Ban IP</button>
          </form>
          <div class="table-wrap"><table>
            <thead><tr><th>IP Address</th><th>Reason</th><th>Created</th><th class="right">Action</th></tr></thead>
            <tbody>
              ${(sa.ipBans || []).length ? sa.ipBans.map((b) => `<tr>
                <td><code>${esc(b.ip_address)}</code></td>
                <td class="muted">${esc(b.reason || "—")}</td>
                <td class="muted num">${esc(fmtTs(b.created_at))}</td>
                <td class="right"><button type="button" class="link-btn" data-sa-unban-ip="${esc(b.id)}">Unban</button></td>
              </tr>`).join("") : `<tr><td colspan="4" class="muted">No IP bans active.</td></tr>`}
            </tbody>
          </table></div>
        </div>
      ` : ""}
    `;
  }

  function _renderDatabase(state) {
    const sa = ensureStore(state);
    const canDb = hasPerm(state, "view_database");
    const canBak = hasPerm(state, "manage_backups");
    const canDel = hasPerm(state, "delete_users");
    const db = sa.database;
    const bcfg = sa.backupCfg;
    const baks = sa.backups || [];

    return `
      ${canDb ? `
        <div class="card mb-16">
          <div class="card-header">
            <div><div class="card-title">🗄 Server Database Inspector</div><div class="card-subtitle">Metadata &amp; ciphertext byte sizes only — zero plaintext vault data.</div></div>
            <div style="display:flex;gap:6px">
              <button type="button" class="btn btn-ghost btn-sm" id="btn-sa-db-check">✓ Integrity Check</button>
              <button type="button" class="btn btn-ghost btn-sm" id="btn-sa-db-refresh">↻ Refresh</button>
            </div>
          </div>
          ${sa.dbCheck ? `<div class="banner ${sa.dbCheck.ok ? "banner-secure" : "banner-danger"} mb-12" style="font-size:12px">${esc(sa.dbCheck.ok ? "SQLite integrity_check: OK" : (sa.dbCheck.messages || []).join("; "))}</div>` : ""}
          ${db ? (() => {
            const dbMeta = db.db || {};
            const totals = db.totals || {};
            const counts = db.table_counts || {};
            const disk = db.disk || {};
            const perUser = Array.isArray(db.users) ? db.users : (Array.isArray(db.per_user) ? db.per_user : []);
            const objs = Array.isArray(db.objects) ? db.objects : [];
            const dbBytes = dbMeta.total_db_files_bytes || dbMeta.db_size_bytes || db.db_size_bytes || 0;
            const blobBytes = totals.blob_bytes != null ? totals.blob_bytes : ((db.storage && db.storage.blobs_bytes) || 0);
            const attBytes = totals.attachment_bytes != null ? totals.attachment_bytes : ((db.storage && db.storage.attachments_bytes) || 0);
            const bakBytes = totals.backup_bytes != null ? totals.backup_bytes : ((db.storage && db.storage.backups_bytes) || 0);
            const blobCnt = counts.sync_blobs != null ? counts.sync_blobs : ((db.counts && db.counts.sync_blobs) || 0);
            const attCnt = counts.sync_attachments != null ? counts.sync_attachments : ((db.counts && db.counts.sync_attachments) || 0);
            const bakCnt = counts.sync_backups != null ? counts.sync_backups : ((db.counts && db.counts.sync_backups) || 0);
            return `
            <div class="kpi-grid mb-12">
              <div class="kpi-card"><div class="kpi-label">SQLite DB (+WAL/SHM)</div><div class="kpi-value">${fmtBytes(dbBytes)}</div><div class="kpi-sub">${esc((dbMeta.journal_mode || "wal").toUpperCase())}${dbMeta.page_count ? ` • ${esc(dbMeta.page_count)} pages` : ""}</div></div>
              <div class="kpi-card"><div class="kpi-label">Sync Blobs</div><div class="kpi-value">${fmtBytes(blobBytes)}</div><div class="kpi-sub">${blobCnt} row(s)${totals.avg_blob_bytes ? ` • avg ${fmtBytes(totals.avg_blob_bytes)}` : ""}</div></div>
              <div class="kpi-card"><div class="kpi-label">Attachments</div><div class="kpi-value">${fmtBytes(attBytes)}</div><div class="kpi-sub">${attCnt} row(s)</div></div>
              <div class="kpi-card"><div class="kpi-label">Cloud Backups</div><div class="kpi-value">${fmtBytes(bakBytes)}</div><div class="kpi-sub">${bakCnt} row(s)</div></div>
            </div>
            <div class="grid g-2 mb-12" style="gap:10px">
              <div style="background:var(--surface-2);border:1px solid var(--border-subtle);border-radius:10px;padding:10px;font-size:12px">
                <div class="list-row"><span class="secondary">Host Disk Free</span><strong class="num">${fmtBytes(disk.free_bytes || 0)}${disk.total_bytes ? ` / ${fmtBytes(disk.total_bytes)}` : ""}</strong></div>
                <div class="list-row"><span class="secondary">Total Stored Ciphertext</span><strong class="num">${fmtBytes(totals.stored_bytes != null ? totals.stored_bytes : (blobBytes + attBytes + bakBytes))}</strong></div>
                <div class="list-row"><span class="secondary">Reclaimable Freelist</span><strong class="num">${fmtBytes(dbMeta.reclaimable_bytes || 0)}</strong></div>
                <div class="list-row"><span class="secondary">Server Backup Files</span><strong class="num">${esc(dbMeta.backups_dir_count || 0)} (${fmtBytes(dbMeta.backups_dir_bytes || 0)})</strong></div>
                ${dbMeta.path ? `<div class="muted" style="font-size:10.5px;margin-top:6px;word-break:break-all"><code>${esc(dbMeta.path)}</code></div>` : ""}
              </div>
              <div style="background:var(--surface-2);border:1px solid var(--border-subtle);border-radius:10px;padding:10px;font-size:12px">
                <div style="font-weight:700;font-size:11.5px;margin-bottom:6px">Table Row Counts</div>
                <div style="display:flex;flex-wrap:wrap;gap:6px">
                  ${Object.entries(counts).map(([k, v]) => `<span class="badge badge-neutral" style="font-size:11px">${esc(k)}: <strong>${esc(v)}</strong></span>`).join("") || `<span class="muted">No table counts</span>`}
                </div>
              </div>
            </div>
            ${perUser.length ? `
              <div style="font-weight:700;font-size:12px;margin-bottom:6px">Per-User Storage (${perUser.length})</div>
              <div class="table-wrap mb-12"><table>
                <thead><tr><th>User</th><th>Status</th><th class="right">Used</th><th class="right">Quota</th><th class="right">Blobs</th><th class="right">Backups</th><th class="right">Attachments</th></tr></thead>
                <tbody>
                  ${perUser.map((u) => `<tr>
                    <td><strong>${esc(u.username)}</strong>${u.has_keystore ? ` <span class="badge badge-green" style="font-size:9px">E2EE</span>` : ""}</td>
                    <td class="muted">${esc(u.status || "")} • ${esc(u.role || "user")}</td>
                    <td class="right num">${fmtBytes(u.used_bytes != null ? u.used_bytes : (u.total_bytes || u.storage_bytes || 0))}</td>
                    <td class="right num muted">${fmtBytes(u.quota_bytes || 0)}${u.quota_pct != null ? ` (${esc(u.quota_pct)}%)` : ""}</td>
                    <td class="right num">${esc(u.blob_count || 0)}</td>
                    <td class="right num">${esc(u.backup_count || 0)}</td>
                    <td class="right num">${esc(u.attachment_count || 0)}</td>
                  </tr>`).join("")}
                </tbody>
              </table></div>
            ` : ""}
            ${objs.length ? `
              <div style="font-weight:700;font-size:12px;margin-bottom:6px">Recent Encrypted Objects (${objs.length}) <span class="muted" style="font-weight:400">— metadata only</span></div>
              <div class="table-wrap mb-12" style="max-height:240px;overflow-y:auto"><table>
                <thead><tr><th>Kind</th><th>User</th><th>Ref</th><th>Detail</th><th class="right">Size</th><th>Created</th></tr></thead>
                <tbody>
                  ${objs.slice(0, 60).map((o) => `<tr>
                    <td><span class="badge badge-neutral" style="font-size:10px">${esc(o.kind || "")}</span></td>
                    <td><strong>${esc(o.username || "")}</strong></td>
                    <td><code style="font-size:10.5px">${esc(o.item_ref || "")}</code></td>
                    <td class="muted" style="font-size:11.5px">${esc(o.detail || "")}</td>
                    <td class="right num">${fmtBytes(o.size_bytes || 0)}</td>
                    <td class="muted num" style="font-size:11px;white-space:nowrap">${esc(fmtTs(o.created_at))}</td>
                  </tr>`).join("")}
                </tbody>
              </table></div>
            ` : ""}
            ${Array.isArray(db.archived_vaults) && db.archived_vaults.length ? `
              <div style="font-weight:700;font-size:12px;margin-bottom:6px">Forgotten / Archived Vaults (${db.archived_vaults.length})</div>
              <div class="table-wrap"><table>
                <thead><tr><th>User</th><th>Reason</th><th class="right">Size</th><th>Created</th><th class="right">Action</th></tr></thead>
                <tbody>
                  ${db.archived_vaults.map((a) => `<tr>
                    <td><strong>${esc(a.username)}</strong></td>
                    <td class="muted">${esc(a.reason || "")}</td>
                    <td class="right num">${fmtBytes(a.total_bytes || 0)}</td>
                    <td class="muted num">${esc(fmtTs(a.created_at))}</td>
                    <td class="right">${canDel ? `<button type="button" class="link-btn danger" data-sa-del-arch="${esc(a.id)}">Delete</button>` : `<span class="muted">Locked</span>`}</td>
                  </tr>`).join("")}
                </tbody>
              </table></div>
            ` : ""}
            `;
          })() : `<div class="muted">${sa.loading ? "Loading database stats…" : (sa.err ? "Could not load database stats — see error above." : "No database stats loaded yet — click ↻ Refresh.")}</div>`}
        </div>
      ` : ""}

      <div class="card mb-16">
        <div class="card-header">
          <div><div class="card-title">💾 Automatic Server Database Backups (${baks.length})</div></div>
          ${canBak ? `<button type="button" class="btn btn-primary btn-sm" id="btn-sa-backup-run">▶ Run Backup Now</button>` : ""}
        </div>
        ${canBak && bcfg ? `
          <form id="sa-backup-cfg-form" class="form-grid mb-12">
            <div class="form-field"><label class="checkbox-row"><input type="checkbox" name="enabled" ${bcfg.enabled ? "checked" : ""} /> Enable Automatic Backups</label></div>
            <div class="form-field"><label>Interval (hours)</label><input type="number" name="interval_hours" min="1" max="168" value="${esc(bcfg.interval_hours || 24)}" /></div>
            <div class="form-field"><label>Keep Count</label><input type="number" name="keep_count" min="1" max="50" value="${esc(bcfg.keep_count || 7)}" /></div>
            <div class="form-field" style="justify-content:flex-end"><button type="submit" class="btn btn-ghost btn-sm">Save Backup Schedule</button></div>
          </form>
        ` : ""}
        <div class="table-wrap"><table>
          <thead><tr><th>Filename</th><th class="right">Size</th><th>Created</th><th class="right">Action</th></tr></thead>
          <tbody>
            ${baks.length ? baks.map((b) => `<tr>
              <td><code style="font-size:11.5px">${esc(b.filename || b.name)}</code></td>
              <td class="right num">${fmtBytes(b.size_bytes || b.size || 0)}</td>
              <td class="muted num">${esc(fmtTs(b.created_at || b.mtime || ""))}</td>
              <td class="right">${canBak ? `<button type="button" class="link-btn danger" data-sa-del-bak="${esc(b.filename || b.name)}">Delete</button>` : "—"}</td>
            </tr>`).join("") : `<tr><td colspan="4" class="muted">No server backups yet.</td></tr>`}
          </tbody>
        </table></div>
      </div>
    `;
  }

  function _renderNotifications(state) {
    const sa = ensureStore(state);
    const users = state.sync.adminUsers || [];
    const notifs = sa.notifs || [];
    const pu = sa.pushUsage;
    const lim = (pu && pu.limits) || {};
    const wp = sa.webpush;

    return `
      <div class="card mb-16">
        <div class="card-header"><div class="card-title">📣 Send Broadcast Notification</div></div>
        <form id="sa-notif-form" class="form-grid">
          <div class="form-field"><label>Title</label><input type="text" name="title" required maxlength="80" placeholder="Maintenance tonight at 11pm" /></div>
          <div class="form-field"><label>Severity</label><select name="severity"><option value="info">Info</option><option value="warn">Warning</option><option value="security">Security</option></select></div>
          <div class="form-field"><label>Audience</label><select name="audience"><option value="all">All Users</option><option value="admins">Admins Only</option><option value="user">Specific User</option></select></div>
          <div class="form-field"><label>Target User (if Specific)</label><select name="target_user_id"><option value="">—</option>${users.map((u) => `<option value="${esc(u.id)}">${esc(u.username)}</option>`).join("")}</select></div>
          <div class="form-field full"><label>Message</label><textarea name="message" rows="2" required maxlength="400" placeholder="Write message to display on Web/Mobile clients…"></textarea></div>
          <div class="form-field full" style="display:flex;justify-content:flex-end"><button type="submit" class="btn btn-primary btn-sm">Send Notification</button></div>
        </form>
      </div>

      ${pu ? `
        <div class="card mb-16">
          <div class="card-header"><div class="card-title">📲 Web Push Usage &amp; Limits</div><span class="badge ${wp && wp.ready ? "badge-green" : "badge-neutral"}">${wp && wp.ready ? "VAPID READY" : "OPTIONAL / OFF"}</span></div>
          <div class="muted mb-12" style="font-size:12px">Today: <strong>${esc((pu.today && pu.today.sent) || 0)}</strong> sent • <strong>${fmtBytes((pu.today && pu.today.wire_bytes) || 0)}</strong> • Total subscriptions: <strong>${esc((wp && wp.total_subscriptions) || pu.total_subscriptions || 0)}</strong></div>
          <form id="sa-push-limits-form" class="form-grid">
            <div class="form-field"><label>Max Schedules / User</label><input type="number" name="max_schedules_per_user" min="0" max="50" value="${esc(lim.max_schedules_per_user != null ? lim.max_schedules_per_user : 10)}" /></div>
            <div class="form-field"><label>Max Pushes / User / Day</label><input type="number" name="max_pushes_per_user_day" min="0" max="500" value="${esc(lim.max_pushes_per_user_day != null ? lim.max_pushes_per_user_day : 25)}" /></div>
            <div class="form-field"><label>Global Max Pushes / Day</label><input type="number" name="max_pushes_global_day" min="0" max="50000" value="${esc(lim.max_pushes_global_day != null ? lim.max_pushes_global_day : 500)}" /></div>
            <div class="form-field" style="justify-content:flex-end"><button type="submit" class="btn btn-ghost btn-sm">Save Push Limits</button></div>
          </form>
        </div>
      ` : ""}

      <div class="card mb-16">
        <div class="card-header"><div class="card-title">Active Broadcasts (${notifs.length})</div></div>
        <div class="table-wrap"><table>
          <thead><tr><th>Title</th><th>Audience</th><th>Severity</th><th>Created</th><th class="right">Action</th></tr></thead>
          <tbody>
            ${notifs.length ? notifs.map((n) => `<tr>
              <td><strong>${esc(n.title)}</strong><div class="muted" style="font-size:11px">${esc(n.message || "")}</div></td>
              <td class="muted">${esc(n.audience || "all")}</td>
              <td><span class="badge badge-neutral">${esc(n.severity || "info")}</span></td>
              <td class="muted num">${esc(fmtTs(n.created_at))}</td>
              <td class="right"><button type="button" class="link-btn danger" data-sa-del-notif="${esc(n.id)}">Delete</button></td>
            </tr>`).join("") : `<tr><td colspan="5" class="muted">No active notifications.</td></tr>`}
          </tbody>
        </table></div>
      </div>
    `;
  }

  function _renderSecurity(state) {
    const sa = ensureStore(state);
    const canSec = hasPerm(state, "view_security");
    const canAud = hasPerm(state, "view_audit");
    const sec = sa.security;
    const sc = (sec && sec.status_counts) || {};
    const audit = state.sync.adminAudit || [];

    return `
      ${canSec ? `
        <div class="card mb-16">
          <div class="card-header">
            <div><div class="card-title">🛡 Security &amp; Traffic Monitor</div><div class="card-subtitle">Metadata only — proxy paths &amp; tokens stay redacted.</div></div>
            <div style="display:flex;gap:6px;flex-wrap:wrap">
              <button type="button" class="btn btn-ghost btn-sm" id="btn-sa-sec-refresh">↻ Refresh</button>
              <button type="button" class="btn btn-ghost btn-sm" id="btn-sa-sec-clear-blocks">Clear Auto-Blocks</button>
              <button type="button" class="btn btn-danger btn-sm" id="btn-sa-sec-clear-logs">Clear Logs</button>
            </div>
          </div>
          <div class="kpi-grid mb-12">
            <div class="kpi-card"><div class="kpi-label">2xx OK</div><div class="kpi-value">${esc(sc["2xx"] || 0)}</div></div>
            <div class="kpi-card"><div class="kpi-label">4xx Client</div><div class="kpi-value">${esc(sc["4xx"] || 0)}</div></div>
            <div class="kpi-card"><div class="kpi-label">429 Rate Ltd</div><div class="kpi-value">${esc(sc["429"] || 0)}</div></div>
            <div class="kpi-card"><div class="kpi-label">5xx Server</div><div class="kpi-value">${esc(sc["5xx"] || 0)}</div></div>
          </div>
          ${sec && Array.isArray(sec.top_ips) && sec.top_ips.length ? `
            <div style="font-weight:700;font-size:12px;margin-bottom:6px">Top Client IPs</div>
            <div class="table-wrap mb-12"><table>
              <thead><tr><th>IP</th><th class="right">Requests</th><th class="right">Flagged</th><th class="right">Action</th></tr></thead>
              <tbody>
                ${sec.top_ips.slice(0, 12).map((ip) => `<tr>
                  <td><code>${esc(ip.ip)}</code></td>
                  <td class="right num">${esc(ip.count || 0)}</td>
                  <td class="right num">${esc(ip.abnormal || 0)}</td>
                  <td class="right">${hasPerm(state, "manage_ip_bans") ? `<button type="button" class="link-btn danger" data-sa-quick-ban="${esc(ip.ip)}">Ban IP</button>` : "—"}</td>
                </tr>`).join("")}
              </tbody>
            </table></div>
          ` : ""}
          <div style="display:flex;gap:8px;margin-bottom:8px;flex-wrap:wrap">
            <select id="sa-sec-filter">
              <option value="all" ${sa.secFilter === "all" ? "selected" : ""}>All Requests</option>
              <option value="abnormal" ${sa.secFilter === "abnormal" ? "selected" : ""}>Flagged / Abnormal</option>
              <option value="4xx" ${sa.secFilter === "4xx" ? "selected" : ""}>4xx Errors</option>
              <option value="5xx" ${sa.secFilter === "5xx" ? "selected" : ""}>5xx Errors</option>
            </select>
            <input type="text" id="sa-sec-q" value="${esc(sa.secQuery || "")}" placeholder="Filter path or IP…" style="flex:1;min-width:180px" />
          </div>
          <div class="table-wrap" style="max-height:280px;overflow:auto"><table>
            <thead><tr><th>Time</th><th>IP</th><th>Method</th><th>Path</th><th class="right">Status</th><th class="right">ms</th></tr></thead>
            <tbody>
              ${sec && Array.isArray(sec.logs) && sec.logs.length ? sec.logs.slice(0, 100).map((l) => `<tr>
                <td class="muted num" style="font-size:11px;white-space:nowrap">${esc(fmtTs(l.ts).slice(11))}</td>
                <td><code style="font-size:11px">${esc(l.ip)}</code></td>
                <td style="font-size:11px">${esc(l.method)}</td>
                <td><code style="font-size:11px">${esc(l.path)}</code></td>
                <td class="right num">${esc(l.status)}</td>
                <td class="right num muted">${esc(l.ms)}</td>
              </tr>`).join("") : `<tr><td colspan="6" class="muted">No matching log entries.</td></tr>`}
            </tbody>
          </table></div>
        </div>
      ` : ""}

      ${canAud ? `
        <div class="card mb-16">
          <div class="card-header" style="flex-wrap:wrap;gap:8px">
            <div class="card-title">📜 Admin Audit Log (${audit.length}) <span class="badge ${state.sync.adminAuditEnabled === false ? "badge-amber" : "badge-green"}">${state.sync.adminAuditEnabled === false ? "Paused" : "Recording"}</span></div>
            <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap">
              <label class="checkbox-row" style="font-size:12px"><input type="checkbox" id="chk-sa-audit-enabled" ${state.sync.adminAuditEnabled === false ? "" : "checked"} /> Record Audit Log (on by default)</label>
              <button type="button" class="btn btn-ghost btn-sm" id="btn-sa-audit-clear">🗑 Clear</button>
            </div>
          </div>
          <div class="table-wrap" style="max-height:280px;overflow:auto"><table>
            <thead><tr><th>Time</th><th>Event</th><th>Detail</th></tr></thead>
            <tbody>
              ${audit.length ? audit.map((e) => `<tr>
                <td class="muted num" style="font-size:11px;white-space:nowrap">${esc(fmtTs(e.created_at))}</td>
                <td><code style="font-size:11px">${esc(e.event)}</code></td>
                <td class="muted" style="font-size:11.5px">${esc(e.detail || "")}</td>
              </tr>`).join("") : `<tr><td colspan="3" class="muted">${state.sync.adminAuditEnabled === false ? "Audit logging is currently paused." : "No audit events recorded yet."}</td></tr>`}
            </tbody>
          </table></div>
        </div>
      ` : ""}
    `;
  }

  function _renderUpdates(state) {
    const sa = ensureStore(state);
    const upd = state.sync.adminUpdater;
    const br = state.sync.adminUpdaterBranch || "master";
    const deps = sa.deps;

    return `
      <div class="card mb-16">
        <div class="card-header" style="flex-wrap:wrap;gap:8px">
          <div><div class="card-title">⟳ Sync Server Updater (Git &amp; Direct Cloud)</div><div class="card-subtitle">DB &amp; <code>.env</code> stay untouched across updates.</div></div>
          <div style="display:flex;gap:6px;flex-wrap:wrap">
            <select id="sa-upd-branch">
              <option value="master" ${br === "master" ? "selected" : ""}>Release (master)</option>
              <option value="Beta" ${br === "Beta" ? "selected" : ""}>Beta</option>
              <option value="ALPHA" ${br === "ALPHA" ? "selected" : ""}>Alpha</option>
            </select>
            <button type="button" class="btn btn-ghost btn-sm" id="btn-sa-upd-check">↻ Check Remote</button>
            <button type="button" class="btn btn-ghost btn-sm" id="btn-sa-upd-force-mobile" title="Clears cached app shell &amp; reloads mobile clients safely — zero data loss">📱 Force Restart Mobile Clients</button>
            <button type="button" class="btn btn-ghost btn-sm" id="btn-sa-upd-restart">⟳ Restart Server</button>
          </div>
        </div>
        ${upd ? `
          <div class="banner ${upd.fetch_error ? "banner-danger" : upd.update_available ? "banner-warn" : "banner-secure"} mb-12" style="font-size:12px">
            ${esc(upd.fetch_error ? `Fetch error: ${upd.fetch_error}` : upd.update_available ? `Update available on ${upd.branch}: +${upd.behind} (${upd.head_short} → ${upd.tip_short} — ${upd.tip_subject})` : upd.message || `Branch ${upd.branch || br} • ${upd.head_short || "ready"}`)}
          </div>
        ` : `<div class="muted mb-12">Click Check Remote to fetch latest commit info from GitHub.</div>`}
        <div style="display:flex;gap:8px;flex-wrap:wrap;margin-bottom:12px">
          ${upd && upd.is_git_repo ? `<button type="button" class="btn btn-primary btn-sm" id="btn-sa-upd-pull">⬇ Git Pull (${esc(br)})</button>` : ""}
          ${upd && upd.git_available && !upd.is_git_repo ? `<button type="button" class="btn btn-primary btn-sm" id="btn-sa-upd-init">🔗 Connect Git (${esc(br)})</button>` : ""}
          ${upd && upd.is_git_repo && upd.dirty ? `<button type="button" class="btn btn-ghost btn-sm" id="btn-sa-upd-clean">🧹 Reset Local Code</button>` : ""}
          <button type="button" class="btn btn-ghost btn-sm" id="btn-sa-upd-cloud">☁ Direct Cloud Update (${esc(br)})</button>
          <button type="button" class="btn btn-ghost btn-sm" id="btn-sa-upd-zip">📦 Upload Server .zip</button>
          <input type="file" id="sa-upd-zip-input" accept=".zip,application/zip" style="display:none" />
        </div>
        ${(() => {
          const scfg = state.sync.adminSettings || {};
          const au = (upd && upd.auto_updater) || {};
          return `
            <div style="border-top:1px solid var(--border-subtle);padding-top:10px;margin-bottom:12px">
              <div style="font-size:12px;font-weight:700;margin-bottom:6px">🤖 Automatic Server Updates (checks every 15 min)</div>
              <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center">
                <button type="button" class="btn ${scfg.auto_update_main_enabled ? "btn-primary" : "btn-ghost"} btn-sm" data-sa-autoupd="auto_update_main_enabled" data-sa-next="${scfg.auto_update_main_enabled ? "0" : "1"}">${scfg.auto_update_main_enabled ? "✓ Auto-Update (master): ON" : "Auto-Update (master): OFF"}</button>
                <button type="button" class="btn ${scfg.dev_auto_update_beta_enabled ? "btn-primary" : "btn-ghost"} btn-sm" data-sa-autoupd="dev_auto_update_beta_enabled" data-sa-next="${scfg.dev_auto_update_beta_enabled ? "0" : "1"}">${scfg.dev_auto_update_beta_enabled ? "⚠ Dev Auto Beta: ON" : "Dev Auto Beta: OFF"}</button>
                <button type="button" class="btn ${scfg.dev_auto_update_alpha_enabled ? "btn-danger" : "btn-ghost"} btn-sm" data-sa-autoupd="dev_auto_update_alpha_enabled" data-sa-next="${scfg.dev_auto_update_alpha_enabled ? "0" : "1"}">${scfg.dev_auto_update_alpha_enabled ? "🔥 Dev Auto ALPHA: ON" : "Dev Auto ALPHA: OFF"}</button>
              </div>
              ${au.last_action || au.last_error ? `<div class="muted" style="font-size:11px;margin-top:4px">${esc(au.last_action || "")}${au.last_error ? ` • Error: ${esc(au.last_error)}` : ""}</div>` : ""}
            </div>
          `;
        })()}
        ${upd && Array.isArray(upd.commits) && upd.commits.length ? `
          <div style="font-weight:700;font-size:12px;margin-bottom:6px">Recent Commits on ${esc(upd.branch || br)}</div>
          <div class="table-wrap" style="max-height:220px;overflow:auto"><table>
            <thead><tr><th>SHA</th><th>Subject</th><th>Date</th><th class="right">Rollback</th></tr></thead>
            <tbody>
              ${upd.commits.slice(0, 15).map((c) => `<tr>
                <td><code>${esc(c.short || (c.sha || "").slice(0, 7))}</code>${c.is_head ? ` <span class="badge badge-green">HEAD</span>` : ""}</td>
                <td style="font-size:12px">${esc(c.subject || "")}</td>
                <td class="muted num" style="font-size:11px;white-space:nowrap">${esc(c.date || "")}</td>
                <td class="right">${c.is_head ? "—" : `<button type="button" class="link-btn" data-sa-rollback-sha="${esc(c.sha)}">${upd.is_git_repo ? "Checkout" : "Cloud Switch"}</button>`}</td>
              </tr>`).join("")}
            </tbody>
          </table></div>
        ` : ""}
      </div>

      <div class="card mb-16">
        <div class="card-header">
          <div><div class="card-title">📦 System Dependencies &amp; Environment</div></div>
          <div style="display:flex;gap:6px;flex-wrap:wrap">
            <button type="button" class="btn btn-ghost btn-sm" id="btn-sa-deps-refresh">↻ Re-check</button>
            <button type="button" class="btn btn-primary btn-sm" id="btn-sa-deps-install-all">Install Missing</button>
          </div>
        </div>
        ${deps && Array.isArray(deps.items || deps.dependencies) ? `
          <div class="table-wrap"><table>
            <thead><tr><th>Component</th><th>Status</th><th>Detail</th><th class="right">Action</th></tr></thead>
            <tbody>
              ${(deps.items || deps.dependencies).map((d) => `<tr>
                <td><strong>${esc(d.label || d.name || d.key)}</strong></td>
                <td><span class="badge ${d.installed ? "badge-green" : "badge-amber"}">${d.installed ? "Installed" : "Missing"}</span></td>
                <td class="muted" style="font-size:11.5px">${esc(d.version || d.detail || "")}</td>
                <td class="right">${!d.installed && d.install_target ? `<button type="button" class="link-btn" data-sa-dep-install="${esc(d.install_target)}">Install</button>` : "—"}</td>
              </tr>`).join("")}
            </tbody>
          </table></div>
        ` : `<div class="muted">Click Re-check to inspect Python, Git, and optional push packages on the server.</div>`}
      </div>
    `;
  }

  function _renderWhitelists(state) {
    const sa = ensureStore(state);
    const users = (state.sync && state.sync.adminUsers) || [];
    const hAllowed = users.filter((u) => u.can_hunter_sync === 1 || u.can_hunter_sync === true).length;
    const hLogs = Number(sa.hunterLogCount || 0);
    const mkChk = (uid, key, on) => `<input type="checkbox" data-sa-wl-uid="${esc(uid)}" data-sa-wl-key="${esc(key)}" ${on ? "checked" : ""} />`;
    return `
      <div class="grid g-3 mb-16">
        <div class="kpi-card"><div class="kpi-label">Total Accounts</div><div class="kpi-value num">${users.length}</div></div>
        <div class="kpi-card"><div class="kpi-label">Hunter Sync Allowed</div><div class="kpi-value num" style="color:var(--green)">${hAllowed}</div></div>
        <div class="kpi-card"><div class="kpi-label">Shared Crash Outs</div><div class="kpi-value num">${hLogs}</div></div>
      </div>
      <div class="card mb-16">
        <div class="card-header" style="flex-wrap:wrap;gap:10px">
          <div>
            <div class="card-title">🧾 Master Feature Whitelists</div>
            <div class="card-subtitle">Control exactly which accounts can access shared cross-user features (like Hunter Crash Out Sync and Shared Plaid Key). Unchecked accounts receive HTTP 403.</div>
          </div>
          <div style="display:flex;gap:6px;flex-wrap:wrap">
            <button type="button" class="btn btn-ghost btn-sm" id="btn-sa-wl-h-all">Enable Hunter All</button>
            <button type="button" class="btn btn-ghost btn-sm" id="btn-sa-wl-h-none">Clear Hunter All</button>
          </div>
        </div>
        ${users.length ? `
          <div class="table-wrap"><table class="data-table">
            <thead>
              <tr>
                <th>Username</th>
                <th>Role</th>
                <th style="text-align:center">💥 Hunter Sync</th>
                <th style="text-align:center">🏦 Shared Plaid</th>
                <th style="text-align:center">🔄 Sync</th>
                <th style="text-align:center">📱 Mobile</th>
                <th style="text-align:center">💾 Backup</th>
              </tr>
            </thead>
            <tbody>
              ${users.map((u) => `<tr>
                <td><strong>${esc(u.username)}</strong></td>
                <td><span class="badge ${u.role === "admin" ? "badge-blue" : "badge-neutral"}">${esc(u.role || "user")}</span></td>
                <td style="text-align:center">${mkChk(u.id, "can_hunter_sync", u.can_hunter_sync === 1 || u.can_hunter_sync === true)}</td>
                <td style="text-align:center">${mkChk(u.id, "can_shared_plaid", u.can_shared_plaid === 1 || u.can_shared_plaid === true)}</td>
                <td style="text-align:center">${mkChk(u.id, "can_sync", u.can_sync !== 0)}</td>
                <td style="text-align:center">${mkChk(u.id, "can_mobile", u.can_mobile !== 0)}</td>
                <td style="text-align:center">${mkChk(u.id, "can_backup", u.can_backup !== 0)}</td>
              </tr>`).join("")}
            </tbody>
          </table></div>
        ` : `<div class="empty-state">No accounts loaded yet — click ↻ Refresh Tab.</div>`}
      </div>
    `;
  }

  function _renderSocial(state) {
    const sa = ensureStore(state);
    const data = sa.social || {};
    const st = data.stats || {};
    const cfg = data.settings || {};
    const users = Array.isArray(data.users) ? data.users : [];
    const tags = Array.isArray(data.round_tags) ? data.round_tags : [];
    const tf = sa.socialTagFilter || "all";
    const sd = (iso) => (iso ? String(iso).slice(0, 16).replace("T", " ") : "Never");
    const flags = [
      ["is_public", "Public", false],
      ["share_disc_golf", "DG", false],
      ["share_dg_rounds", "DG Rds", false],
      ["share_running", "Runs", false],
      ["share_runs_detail", "Run Dtl", false],
      ["show_on_leaderboards", "Boards", false],
      ["allow_round_tags", "Tags", false],
      ["share_auto_publish", "Auto-Pub", false],
      ["hide_from_directory", "Hide Dir", true],
    ];
    return `
      <div class="vault-security-banner mb-16" style="margin-top:0">
        <span>🌐</span>
        <div><strong>Social Admin Console:</strong> View every sync user&rsquo;s social profile status, sharing toggles, last sync timestamp, and published round counts — and confirm shared Disc Golf rounds directly (without waiting for recipient approval). Zero financial or vault plaintext is ever exposed.</div>
      </div>
      <div class="grid g-3 mb-16" style="gap:10px;grid-template-columns:repeat(auto-fit,minmax(150px,1fr))">
        <div class="kpi-card"><div class="kpi-label">Approved Users</div><div class="kpi-value num">${st.total_users || 0}</div></div>
        <div class="kpi-card"><div class="kpi-label">Public Profiles</div><div class="kpi-value num pos">${st.public_users || 0}</div></div>
        <div class="kpi-card"><div class="kpi-label">With Social Data</div><div class="kpi-value num pos">${st.with_data_users || 0}</div></div>
        <div class="kpi-card"><div class="kpi-label">Empty Profiles</div><div class="kpi-value num ${(st.empty_users || 0) > 0 ? "warn" : ""}">${st.empty_users || 0}</div></div>
        <div class="kpi-card"><div class="kpi-label">Pending Shared Rounds</div><div class="kpi-value num ${(st.pending_tags || 0) > 0 ? "warn" : ""}">${st.pending_tags || 0}</div></div>
        <div class="kpi-card"><div class="kpi-label">Admin-Confirmed (Unsynced)</div><div class="kpi-value num">${st.unsynced_approved_tags || 0}</div></div>
      </div>
      <div class="card mb-16">
        <div class="card-header" style="flex-wrap:wrap;gap:8px">
          <div>
            <div class="card-title">Global Social Controls</div>
            <div class="card-subtitle">Enable server-wide social defaults and auto-confirm shared rounds without waiting for recipient approval</div>
          </div>
          <div style="display:flex;gap:8px;flex-wrap:wrap">
            <button type="button" class="btn btn-ghost btn-sm" id="btn-sa-soc-repair">Repair Off Profiles</button>
          </div>
        </div>
        <form id="sa-soc-settings-form" style="display:flex;flex-direction:column;gap:8px">
          <label style="display:flex;gap:8px;align-items:center;font-size:13px"><input type="checkbox" name="community_enabled" ${cfg.community_enabled ? "checked" : ""} /> Enable <strong>Member Profiles &amp; Social Compare</strong> on this server</label>
          <label style="display:flex;gap:8px;align-items:center;font-size:13px"><input type="checkbox" name="community_auto_approve_tags" ${cfg.community_auto_approve_tags ? "checked" : ""} /> <strong>Auto-confirm shared rounds</strong> immediately (no recipient approval required; apps auto-import on next sync)</label>
          <label style="display:flex;gap:8px;align-items:center;font-size:13px"><input type="checkbox" name="auto_sync_courses" ${cfg.auto_sync_courses !== false ? "checked" : ""} /> Auto-sync Disc Golf course tees, pins, and pars across all members</label>
          <div><button type="submit" class="btn btn-primary btn-sm">Save Social Settings</button></div>
        </form>
      </div>
      <div class="card mb-16">
        <div class="card-header">
          <div>
            <div class="card-title">Sync Users Social Accounts (${users.length})</div>
            <div class="card-subtitle">Click any chip to toggle a user&rsquo;s sharing flag immediately. &ldquo;No Data Yet&rdquo; means their device hasn&rsquo;t published rounds/runs to the server yet.</div>
          </div>
        </div>
        <div class="table-wrap"><table>
          <thead><tr><th>User</th><th>Status &amp; Sync</th><th>Published Data</th><th>Visibility</th><th>Sharing Flags (Click to Toggle)</th><th class="right">Actions</th></tr></thead>
          <tbody>
            ${users.length ? users.map((u) => {
              const pills = flags.map(([k, lbl, isWarn]) => {
                const on = Boolean(u[k]);
                const cls = on ? (isWarn ? "badge badge-amber" : "badge badge-green") : "badge badge-neutral";
                return `<button type="button" class="${cls}" style="cursor:pointer;border:1px solid var(--border-subtle)" data-sa-soc-tog="${u.user_id}|${k}|${on ? "0" : "1"}">${on ? "✓ " : ""}${lbl}</button>`;
              }).join("");
              return `<tr>
                <td><strong>${esc(u.avatar_emoji || "👤")} ${esc(u.display_name || u.username)}</strong><div class="muted" style="font-size:11px">@${esc(u.username)} • ${esc(u.role)}</div></td>
                <td><span class="badge ${u.is_public ? "badge-green" : "badge-red"}">${u.is_public ? "Public" : "Private"}</span> <span class="badge ${u.has_summary ? "badge-green" : "badge-amber"}">${u.has_summary ? "Has Data" : "No Data Yet"}</span><div class="muted" style="font-size:11px">Rev #${u.latest_rev || 0} • Sync ${esc(sd(u.last_sync_at))}</div></td>
                <td style="font-size:12px"><div>DG: <strong>${u.dg_rounds_count || 0}</strong> rds${u.dg_avg_diff != null ? ` (Avg ${esc(u.dg_avg_diff)})` : ""}</div><div>Runs: <strong>${u.run_count || 0}</strong> (${u.run_miles || 0} mi)</div><div class="muted" style="font-size:10.5px">Pub: ${esc(sd(u.profile_updated_at))}</div></td>
                <td><select class="input input-sm" style="min-width:96px" data-sa-soc-vis="${u.user_id}">${["server", "friends", "private"].map((vm) => `<option value="${vm}" ${u.visibility_mode === vm ? "selected" : ""}>${vm}</option>`).join("")}</select></td>
                <td><div style="display:flex;flex-wrap:wrap;gap:4px">${pills}</div></td>
                <td class="right"><button type="button" class="btn btn-ghost btn-sm" data-sa-soc-defaults="${u.user_id}">Enable Defaults</button></td>
              </tr>`;
            }).join("") : `<tr><td colspan="6" class="muted">No approved users loaded yet — click ↻ Refresh Tab.</td></tr>`}
          </tbody>
        </table></div>
      </div>
      <div class="card">
        <div class="card-header" style="flex-wrap:wrap;gap:8px">
          <div>
            <div class="card-title">Shared Rounds Queue &amp; History (${tags.length})</div>
            <div class="card-subtitle">Confirm pending shared rounds directly without recipient approval — their app imports them automatically on next load</div>
          </div>
          <div style="display:flex;gap:6px;flex-wrap:wrap;align-items:center">
            ${["all", "pending", "approved", "declined"].map((k) => `<button type="button" class="btn ${tf === k ? "btn-primary" : "btn-ghost"} btn-sm" data-sa-soc-tf="${k}">${k.charAt(0).toUpperCase() + k.slice(1)}</button>`).join("")}
            <button type="button" class="btn btn-primary btn-sm" id="btn-sa-soc-confirm-all">✓ Confirm All Pending</button>
          </div>
        </div>
        <div class="table-wrap"><table>
          <thead><tr><th>Date / Course</th><th>From → To</th><th class="center">Scores</th><th>Status</th><th class="right">Actions</th></tr></thead>
          <tbody>
            ${tags.length ? tags.map((tg) => {
              const scs = Array.isArray(tg.scores) ? tg.scores : [];
              const stCls = tg.status === "approved" ? "badge-green" : (tg.status === "declined" ? "badge-red" : "badge-amber");
              const stLbl = tg.status === "approved"
                ? (tg.client_synced_at ? "Approved (Synced)" : (tg.approved_by_admin ? "Admin-Confirmed (Pending Sync)" : "Approved"))
                : (tg.status === "declined" ? "Declined" : "Pending Approval");
              return `<tr>
                <td><strong>${esc(tg.course_name)}</strong><div class="muted" style="font-size:11px">${esc(tg.date)} • ${esc(tg.layout || "Main 18")} • ${tg.holes_count || 18}H (Par ${tg.course_par || 54})</div></td>
                <td style="font-size:12px"><strong>@${esc(tg.from_username || "?")}</strong> → <strong>@${esc(tg.to_username || "?")}</strong><div class="muted" style="font-size:10.5px">Sent ${esc(sd(tg.created_at))}</div></td>
                <td class="center num">${scs.length}</td>
                <td><span class="badge ${stCls}">${esc(stLbl)}</span></td>
                <td class="right"><div style="display:flex;gap:5px;justify-content:flex-end;flex-wrap:wrap">
                  ${tg.status !== "approved" ? `<button type="button" class="btn btn-primary btn-sm" data-sa-soc-tag="confirm|${tg.id}">✓ Confirm</button>` : ""}
                  ${tg.status === "pending" ? `<button type="button" class="btn btn-ghost btn-sm" data-sa-soc-tag="decline|${tg.id}">Decline</button>` : ""}
                  <button type="button" class="btn btn-ghost btn-sm" style="color:var(--red)" data-sa-soc-tag-del="${tg.id}">Del</button>
                </div></td>
              </tr>`;
            }).join("") : `<tr><td colspan="5" class="muted">No shared round tags matching this filter.</td></tr>`}
          </tbody>
        </table></div>
      </div>
    `;
  }

  function render(state) {
    if (!isStaff(state)) {
      return `<div class="card"><div class="empty-state">Sign in to a sync server account with Admin, Moderator, or custom role permissions to open this panel.</div></div>`;
    }
    const sa = ensureStore(state);
    const tabs = _availableTabs(state);
    const active = tabs.some((t) => t.id === sa.tab) ? sa.tab : (tabs[0] ? tabs[0].id : "overview");
    sa.tab = active;
    let bodyHtml = "";
    if (active === "overview") bodyHtml = _renderOverview(state);
    else if (active === "users") bodyHtml = _renderUsers(state);
    else if (active === "social") bodyHtml = _renderSocial(state);
    else if (active === "whitelists") bodyHtml = _renderWhitelists(state);
    else if (active === "access") bodyHtml = _renderAccess(state);
    else if (active === "database") bodyHtml = _renderDatabase(state);
    else if (active === "notifications") bodyHtml = _renderNotifications(state);
    else if (active === "security") bodyHtml = _renderSecurity(state);
    else if (active === "updates") bodyHtml = _renderUpdates(state);

    const rCol = getRoleColor(state);
    return `
      <div class="card-hero mb-16">
        <div class="card-header" style="flex-wrap:wrap;gap:10px">
          <div>
            <div class="rh-eyebrow">Connected Server Control Panel • Zero-Knowledge Metadata Only</div>
            <div class="rh-value" style="display:flex;align-items:center;gap:10px;flex-wrap:wrap">
              <span>🛡 ${esc(getRoleLabel(state))} Panel</span>
              <span class="badge" style="font-size:11px;background:${esc(rCol)}22;color:${esc(rCol)};border:1px solid ${esc(rCol)}55">${esc(state.sync.config.username || "")}</span>
            </div>
            <div class="muted" style="font-size:12px">${esc(state.sync.config.server_url || "")} ${sa.loading ? "• Refreshing…" : ""}</div>
          </div>
          <div style="display:flex;gap:8px;flex-wrap:wrap">
            <button type="button" class="btn btn-ghost btn-sm" id="btn-sa-reload-tab">↻ Refresh Tab</button>
          </div>
        </div>
        <div class="subtabs" style="margin-top:8px;flex-wrap:wrap">
          ${tabs.map((t) => `<button type="button" class="subtab-btn ${active === t.id ? "active" : ""}" data-sa-tab="${esc(t.id)}">${t.icon} ${esc(t.label)}</button>`).join("")}
        </div>
      </div>
      ${sa.err ? `<div class="vault-security-banner danger mb-16"><span>⚠️</span><div>${esc(sa.err)}</div></div>` : ""}
      ${bodyHtml}
    `;
  }

  function bind(ctx) {
    const { state, syncRelay, toast, repaint } = ctx;
    const sa = ensureStore(state);
    const reload = async (tabId, opts) => {
      await loadForTab(state, syncRelay, tabId || sa.tab, opts);
      repaint();
    };
    const _call = async (method, path, body, okMsg) => {
      const r = await syncRelay(method, path, body);
      if (r && r.ok) {
        if (okMsg) toast(okMsg);
        return r.data;
      }
      toast((r && (r.error || (r.data && r.data.error))) || "Request failed.", true);
      return null;
    };

    document.querySelectorAll("[data-sa-tab]").forEach((b) => {
      b.onclick = () => reload(b.dataset.saTab);
    });
    const relBtn = document.getElementById("btn-sa-reload-tab");
    if (relBtn) relBtn.onclick = () => reload(sa.tab);

    // Overview / Limits
    document.querySelectorAll("[data-sa-quota]").forEach((b) => {
      b.onclick = () => { const inp = document.getElementById("sa-quota-mb"); if (inp) inp.value = b.dataset.saQuota; };
    });
    const limForm = document.getElementById("sa-limits-form");
    if (limForm) {
      limForm.onsubmit = async (e) => {
        e.preventDefault();
        const fd = new FormData(limForm);
        const payload = {
          max_users: Number(fd.get("max_users")),
          default_quota_mb: Number(fd.get("default_quota_mb")),
          max_revisions: Number(fd.get("max_revisions")),
          max_backups_per_user: Number(fd.get("max_backups_per_user")),
          max_upload_mb: Number(fd.get("max_upload_mb")),
          public_signup_enabled: Boolean(fd.get("public_signup_enabled")),
          community_enabled: Boolean(fd.get("community_enabled")),
          auto_import_starter_courses: Boolean(fd.get("auto_import_starter_courses")),
          apply_quota_to_users: Boolean(fd.get("apply_quota_to_users")),
        };
        const d = await _call("PUT", "/sync/v1/admin/settings", payload, "Server limits updated!");
        if (d) reload("overview");
      };
    }

    // Users & Roles
    const refU = document.getElementById("btn-sa-refresh-users");
    if (refU) refU.onclick = () => reload("users");
    document.querySelectorAll("[data-sa-uact]").forEach((b) => {
      b.onclick = async () => {
        const uid = b.dataset.saUid;
        const act = b.dataset.saUact;
        if (await _call("POST", `/sync/v1/admin/users/${uid}/${act}`, {}, `User action '${act}' complete.`)) reload("users");
      };
    });
    document.querySelectorAll("[data-sa-ban-uid]").forEach((b) => {
      b.onclick = async () => {
        const reason = prompt(`Ban ${b.dataset.saBanName}? Enter reason (optional):`, "Banned by staff");
        if (reason === null) return;
        const banIp = confirm("Also ban this user's last known IP address?");
        if (await _call("POST", `/sync/v1/admin/users/${b.dataset.saBanUid}/ban`, { reason, ban_ip: banIp }, `Banned ${b.dataset.saBanName}.`)) reload("users");
      };
    });
    document.querySelectorAll("[data-sa-quota-uid]").forEach((b) => {
      b.onclick = async () => {
        const val = prompt(`Set storage quota (MB) for ${b.dataset.saQuotaName}:`, b.dataset.saQuotaCur || "1024");
        if (val === null) return;
        if (await _call("PUT", `/sync/v1/admin/users/${b.dataset.saQuotaUid}/quota`, { quota_mb: Number(val) }, "Quota updated!")) reload("users");
      };
    });
    document.querySelectorAll("[data-sa-del-uid]").forEach((b) => {
      b.onclick = async () => {
        const name = b.dataset.saDelName;
        const pw = prompt(`PERMANENTLY DELETE "${name}" and ALL encrypted data?\n\nEnter YOUR account password to confirm:`);
        if (!pw) return;
        const cUser = prompt(`Type the exact username "${name}" to confirm:`);
        if (cUser !== name) { toast("Username mismatch — aborted.", true); return; }
        const cTxt = prompt('Type DELETE USER exactly to confirm permanent deletion:');
        if (String(cTxt || "").toUpperCase() !== "DELETE USER") { toast("Confirmation text mismatch — aborted.", true); return; }
        if (await _call("POST", `/sync/v1/admin/users/${b.dataset.saDelUid}/delete`, { admin_password: pw, confirm_username: cUser, confirm_text: cTxt, include_archives: true }, `Permanently deleted ${name}.`)) reload("users");
      };
    });
    document.querySelectorAll("[data-sa-role-select]").forEach((sel) => {
      sel.onchange = async () => {
        const uid = sel.dataset.saRoleSelect;
        const newRole = sel.value;
        const d = await _call("PUT", `/sync/v1/admin/users/${uid}/role`, { role: newRole }, `Updated role to ${newRole}.`);
        reload("users");
        return d;
      };
    });
    const newRoleBtn = document.getElementById("btn-sa-new-role");
    if (newRoleBtn) {
      newRoleBtn.onclick = () => { sa.editingRole = { _isNew: true, name: "", slug: "", color: "#8b5cf6", permissions: [] }; repaint(); };
    }
    const cancelRoleBtn = document.getElementById("btn-sa-cancel-role");
    if (cancelRoleBtn) {
      cancelRoleBtn.onclick = () => { sa.editingRole = null; repaint(); };
    }
    document.querySelectorAll("[data-sa-edit-role]").forEach((b) => {
      b.onclick = () => {
        const found = (sa.roles || []).find((r) => r.slug === b.dataset.saEditRole);
        if (found) { sa.editingRole = { ...found, permissions: [...(found.permissions || [])], _isNew: false }; repaint(); }
      };
    });
    document.querySelectorAll("[data-sa-del-role]").forEach((b) => {
      b.onclick = async () => {
        if (!confirm(`Delete custom role "${b.dataset.saDelRname}"? Users with this role will fall back to standard 'user'.`)) return;
        if (await _call("DELETE", `/sync/v1/admin/roles/${encodeURIComponent(b.dataset.saDelRole)}`, null, "Role deleted.")) { sa.editingRole = null; reload("users"); }
      };
    });
    const rForm = document.getElementById("sa-role-form");
    if (rForm) {
      rForm.onsubmit = async (e) => {
        e.preventDefault();
        const fd = new FormData(rForm);
        const perms = fd.getAll("perm").map(String);
        const body = { name: String(fd.get("name") || ""), slug: String(fd.get("slug") || ""), color: String(fd.get("color") || "#8b5cf6"), permissions: perms };
        const isNew = sa.editingRole && sa.editingRole._isNew;
        const d = isNew
          ? await _call("POST", "/sync/v1/admin/roles", body, "Custom role created!")
          : await _call("PUT", `/sync/v1/admin/roles/${encodeURIComponent(sa.editingRole.slug)}`, body, "Role saved!");
        if (d) { sa.editingRole = null; reload("users"); }
      };
    }

    // Access & Moderation
    const togMob = document.getElementById("btn-sa-toggle-mobile");
    if (togMob) togMob.onclick = async () => {
      if (await _call("PUT", "/sync/v1/admin/mobile-access", { mobile_blocked: !state.sync.adminMobileBlocked }, "Mobile access updated.")) reload("access");
    };
    const togMail = document.getElementById("btn-sa-toggle-mail");
    if (togMail) togMail.onclick = async () => {
      const next = !(state.sync.adminMailProxy && state.sync.adminMailProxy.enabled);
      if (await _call("PUT", "/sync/v1/admin/mail-proxy", { enabled: next }, `Mail relay ${next ? "enabled" : "disabled"}.`)) reload("access");
    };
    const togTell = document.getElementById("btn-sa-toggle-teller");
    if (togTell) togTell.onclick = async () => {
      const next = !(sa.teller && sa.teller.enabled);
      if (await _call("PUT", "/sync/v1/admin/teller-proxy", { enabled: next }, `Teller proxy ${next ? "enabled" : "disabled"}.`)) reload("access");
    };
    const pForm = document.getElementById("sa-plaid-form");
    if (pForm) pForm.onsubmit = async (e) => {
      e.preventDefault();
      const fd = new FormData(pForm);
      const payload = {
        env: String(fd.get("env") || "sandbox"),
        client_id: String(fd.get("client_id") || ""),
        enabled: Boolean(fd.get("enabled")),
        allow_user_keys: Boolean(fd.get("allow_user_keys")),
        require_auth: Boolean(fd.get("require_auth")),
        share_host_globally: Boolean(fd.get("share_host_globally")),
      };
      const sec = String(fd.get("secret") || "");
      if (sec) payload.secret = sec;
      if (await _call("PUT", "/sync/v1/admin/plaid-proxy", payload, "Plaid relay settings saved!")) reload("access");
    };
    const ipForm = document.getElementById("sa-ipban-form");
    if (ipForm) ipForm.onsubmit = async (e) => {
      e.preventDefault();
      const fd = new FormData(ipForm);
      if (await _call("POST", "/sync/v1/admin/ip-bans", { ip_address: String(fd.get("ip_address") || ""), reason: String(fd.get("reason") || "") }, "IP banned.")) reload("access");
    };
    document.querySelectorAll("[data-sa-unban-ip]").forEach((b) => {
      b.onclick = async () => {
        if (await _call("DELETE", `/sync/v1/admin/ip-bans/${b.dataset.saUnbanIp}`, null, "IP unbanned.")) reload("access");
      };
    });

    // Database & Backups
    const dbRef = document.getElementById("btn-sa-db-refresh");
    if (dbRef) dbRef.onclick = () => reload("database");
    const dbChk = document.getElementById("btn-sa-db-check");
    if (dbChk) dbChk.onclick = async () => {
      const d = await _call("POST", "/sync/v1/admin/database/check", {});
      if (d) { sa.dbCheck = d; toast(d.ok ? "Database integrity OK!" : "Integrity issue detected!", !d.ok); repaint(); }
    };
    document.querySelectorAll("[data-sa-del-arch]").forEach((b) => {
      b.onclick = async () => {
        if (!confirm("Permanently delete this forgotten vault archive?")) return;
        if (await _call("POST", `/sync/v1/admin/archives/${b.dataset.saDelArch}/delete`, {}, "Archive deleted.")) reload("database");
      };
    });
    const bRun = document.getElementById("btn-sa-backup-run");
    if (bRun) bRun.onclick = async () => {
      if (await _call("POST", "/sync/v1/admin/backups/run", {}, "Server backup created!")) reload("database");
    };
    const bForm = document.getElementById("sa-backup-cfg-form");
    if (bForm) bForm.onsubmit = async (e) => {
      e.preventDefault();
      const fd = new FormData(bForm);
      if (await _call("PUT", "/sync/v1/admin/backups/settings", { enabled: Boolean(fd.get("enabled")), interval_hours: Number(fd.get("interval_hours")), keep_count: Number(fd.get("keep_count")) }, "Backup schedule saved.")) reload("database");
    };
    document.querySelectorAll("[data-sa-del-bak]").forEach((b) => {
      b.onclick = async () => {
        if (!confirm(`Delete server backup ${b.dataset.saDelBak}?`)) return;
        if (await _call("DELETE", `/sync/v1/admin/backups/${encodeURIComponent(b.dataset.saDelBak)}`, null, "Backup deleted.")) reload("database");
      };
    });

    // Master Feature Whitelists
    document.querySelectorAll("input[data-sa-wl-uid]").forEach((cb) => {
      cb.onchange = async () => {
        const uid = Number(cb.dataset.saWlUid);
        const key = cb.dataset.saWlKey;
        const val = cb.checked;
        cb.disabled = true;
        let ok = false;
        if (key === "can_hunter_sync") {
          ok = Boolean(await _call("POST", "/sync/v1/admin/hunter-sync/whitelist", { user_id: uid, allowed: val }, "Hunter Sync whitelist updated!"));
        } else {
          const payload = {};
          payload[key] = val;
          ok = Boolean(await _call("PUT", `/sync/v1/admin/users/${uid}/permissions`, payload, "Feature whitelist updated!"));
        }
        cb.disabled = false;
        if (!ok) cb.checked = !val;
        else reload("whitelists");
      };
    });
    const wlAll = document.getElementById("btn-sa-wl-h-all");
    if (wlAll) wlAll.onclick = async () => {
      const users = (state.sync && state.sync.adminUsers) || [];
      for (const u of users) {
        await syncRelay("POST", "/sync/v1/admin/hunter-sync/whitelist", { user_id: Number(u.id), allowed: true }).catch(() => {});
      }
      toast("Enabled Hunter Sync for all accounts ✓");
      reload("whitelists");
    };
    const wlNone = document.getElementById("btn-sa-wl-h-none");
    if (wlNone) wlNone.onclick = async () => {
      const users = (state.sync && state.sync.adminUsers) || [];
      for (const u of users) {
        await syncRelay("POST", "/sync/v1/admin/hunter-sync/whitelist", { user_id: Number(u.id), allowed: false }).catch(() => {});
      }
      toast("Cleared Hunter Sync whitelist.");
      reload("whitelists");
    };

    // Notifications & Push
    const nForm = document.getElementById("sa-notif-form");
    if (nForm) nForm.onsubmit = async (e) => {
      e.preventDefault();
      const fd = new FormData(nForm);
      const body = { title: String(fd.get("title") || ""), message: String(fd.get("message") || ""), severity: String(fd.get("severity") || "info"), audience: String(fd.get("audience") || "all"), target_user_id: String(fd.get("target_user_id") || "") || null };
      if (await _call("POST", "/sync/v1/admin/notifications", body, "Notification sent!")) reload("notifications");
    };
    document.querySelectorAll("[data-sa-del-notif]").forEach((b) => {
      b.onclick = async () => {
        if (await _call("DELETE", `/sync/v1/admin/notifications/${b.dataset.saDelNotif}`, null, "Notification removed.")) reload("notifications");
      };
    });
    const plForm = document.getElementById("sa-push-limits-form");
    if (plForm) plForm.onsubmit = async (e) => {
      e.preventDefault();
      const fd = new FormData(plForm);
      if (await _call("PUT", "/sync/v1/admin/push-limits", { max_schedules_per_user: Number(fd.get("max_schedules_per_user")), max_pushes_per_user_day: Number(fd.get("max_pushes_per_user_day")), max_pushes_global_day: Number(fd.get("max_pushes_global_day")) }, "Push limits saved!")) reload("notifications");
    };

    // Security & Audit
    const sRef = document.getElementById("btn-sa-sec-refresh");
    if (sRef) sRef.onclick = () => reload("security");
    const sClrBlk = document.getElementById("btn-sa-sec-clear-blocks");
    if (sClrBlk) sClrBlk.onclick = async () => {
      const d = await _call("POST", "/sync/v1/admin/security/clear-blocks", {}, "Cleared rate-limit auto-blocks.");
      if (d) reload("security");
    };
    const audChk = document.getElementById("chk-sa-audit-enabled");
    if (audChk) audChk.onchange = async () => {
      const en = Boolean(audChk.checked);
      const d = await _call("POST", "/sync/v1/admin/audit/toggle", { enabled: en }, en ? "Audit logging resumed." : "Audit logging paused.");
      if (d) { state.sync.adminAuditEnabled = Boolean(d.enabled); reload("security"); }
      else audChk.checked = !en;
    };
    const audClr = document.getElementById("btn-sa-audit-clear");
    if (audClr) audClr.onclick = async () => {
      if (!confirm("Clear all recorded audit log entries on the server?")) return;
      const d = await _call("POST", "/sync/v1/admin/audit/clear", {}, "Audit log cleared.");
      if (d) reload("security");
    };
    const sClrLog = document.getElementById("btn-sa-sec-clear-logs");
    if (sClrLog) sClrLog.onclick = async () => {
      const inc = confirm("Also clear persistent SQLite security events? (Cancel to abort)");
      if (await _call("POST", "/sync/v1/admin/security/clear-logs", { include_events: inc }, "Security logs cleared.")) reload("security");
    };
    const sFlt = document.getElementById("sa-sec-filter");
    if (sFlt) sFlt.onchange = () => { sa.secFilter = sFlt.value; reload("security"); };
    const sQ = document.getElementById("sa-sec-q");
    if (sQ) sQ.onkeydown = (e) => { if (e.key === "Enter") { sa.secQuery = sQ.value; reload("security"); } };
    document.querySelectorAll("[data-sa-quick-ban]").forEach((b) => {
      b.onclick = async () => {
        if (!confirm(`Ban IP ${b.dataset.saQuickBan}?`)) return;
        if (await _call("POST", "/sync/v1/admin/ip-bans", { ip_address: b.dataset.saQuickBan, reason: "Banned from Security Monitor" }, "IP banned.")) reload("security");
      };
    });

    // Updates & Deps
    const uBr = document.getElementById("sa-upd-branch");
    if (uBr) uBr.onchange = () => { state.sync.adminUpdaterBranch = uBr.value; reload("updates", { fetchRemote: true }); };
    const uChk = document.getElementById("btn-sa-upd-check");
    if (uChk) uChk.onclick = () => reload("updates", { fetchRemote: true });
    const uRest = document.getElementById("btn-sa-upd-restart");
    if (uRest) uRest.onclick = async () => {
      if (!confirm("Restart the LifeLedger Sync Server now?")) return;
      await _call("POST", "/sync/v1/admin/updates/restart", {}, "Server restarting…");
    };
    const uFMob = document.getElementById("btn-sa-upd-force-mobile");
    if (uFMob) uFMob.onclick = async () => {
      if (!confirm("Force restart all connected mobile clients?\n\nThis clears ONLY cached app files and reloads mobile devices safely. Encrypted data, unsynced edits, and sign-in sessions are NEVER touched.")) return;
      await _call("POST", "/sync/v1/admin/updates/force-reload-mobile", {}, "Safe mobile client refresh queued!");
    };
    const uPull = document.getElementById("btn-sa-upd-pull");
    if (uPull) uPull.onclick = async () => {
      if (await _call("POST", "/sync/v1/admin/updates/git-pull", { branch: state.sync.adminUpdaterBranch || "master" }, "Pulled latest server update!")) reload("updates", { fetchRemote: false });
    };
    const uInit = document.getElementById("btn-sa-upd-init");
    if (uInit) uInit.onclick = async () => {
      if (await _call("POST", "/sync/v1/admin/updates/git-init", { branch: state.sync.adminUpdaterBranch || "master" }, "Connected server to Git!")) reload("updates", { fetchRemote: true });
    };
    const uClean = document.getElementById("btn-sa-upd-clean");
    if (uClean) uClean.onclick = async () => {
      if (!confirm("Reset local server code files? (data/ and .env stay untouched)")) return;
      if (await _call("POST", "/sync/v1/admin/updates/git-clean", {}, "Reset local server code.")) reload("updates");
    };
    const uCloud = document.getElementById("btn-sa-upd-cloud");
    if (uCloud) uCloud.onclick = async () => {
      if (await _call("POST", "/sync/v1/admin/updates/cloud-sync", { branch: state.sync.adminUpdaterBranch || "master" }, "Applied direct cloud update!")) reload("updates");
    };
    const uZipBtn = document.getElementById("btn-sa-upd-zip");
    const uZipInp = document.getElementById("sa-upd-zip-input");
    if (uZipBtn && uZipInp) {
      uZipBtn.onclick = () => uZipInp.click();
      uZipInp.onchange = () => {
        const f = uZipInp.files && uZipInp.files[0];
        if (!f) return;
        const reader = new FileReader();
        reader.onload = async () => {
          if (await _call("POST", "/sync/v1/admin/updates/upload-zip", { zip_base64: String(reader.result || "") }, `Applied ${f.name}!`)) reload("updates");
        };
        reader.readAsDataURL(f);
      };
    }
    document.querySelectorAll("[data-sa-rollback-sha]").forEach((b) => {
      b.onclick = async () => {
        const sha = b.dataset.saRollbackSha;
        if (!confirm(`Switch server to commit ${sha.slice(0, 7)}?`)) return;
        const upd = state.sync.adminUpdater;
        const endpoint = upd && upd.is_git_repo ? "git-checkout" : "cloud-sync";
        const body = endpoint === "git-checkout" ? { sha } : { branch: state.sync.adminUpdaterBranch || "master", sha };
        if (await _call("POST", `/sync/v1/admin/updates/${endpoint}`, body, `Switched server to ${sha.slice(0, 7)}.`)) reload("updates");
      };
    });
    document.querySelectorAll("[data-sa-autoupd]").forEach((b) => {
      b.onclick = async () => {
        const k = b.dataset.saAutoupd;
        const on = b.dataset.saNext === "1";
        if (on && k !== "auto_update_main_enabled") {
          const ch = k.includes("alpha") ? "ALPHA" : "Beta";
          if (!confirm(`Enable automatic ${ch} updates on the server? It will pull & restart automatically when new ${ch} commits land.`)) return;
        }
        if (await _call("PUT", "/sync/v1/admin/settings", { [k]: on }, `Server ${k} ${on ? "enabled" : "disabled"}.`)) reload("updates");
      };
    });
    const dRef = document.getElementById("btn-sa-deps-refresh");
    if (dRef) dRef.onclick = () => reload("updates");
    const dAll = document.getElementById("btn-sa-deps-install-all");
    if (dAll) dAll.onclick = async () => {
      if (await _call("POST", "/sync/v1/admin/dependencies/install", { target: "all" }, "Dependency install finished.")) reload("updates");
    };
    document.querySelectorAll("[data-sa-dep-install]").forEach((b) => {
      b.onclick = async () => {
        if (await _call("POST", "/sync/v1/admin/dependencies/install", { target: b.dataset.saDepInstall }, `Installed ${b.dataset.saDepInstall}.`)) reload("updates");
      };
    });

    // Social Admin Console
    const socForm = document.getElementById("sa-soc-settings-form");
    if (socForm) {
      socForm.onsubmit = async (e) => {
        e.preventDefault();
        const fd = new FormData(socForm);
        const payload = {
          community_enabled: fd.get("community_enabled") === "on",
          community_auto_approve_tags: fd.get("community_auto_approve_tags") === "on",
          auto_sync_courses: fd.get("auto_sync_courses") === "on",
        };
        if (await _call("POST", "/sync/v1/admin/social/settings", payload, "Social Admin settings saved!")) reload("social");
      };
    }
    const socRep = document.getElementById("btn-sa-soc-repair");
    if (socRep) socRep.onclick = async () => {
      const d = await _call("POST", "/sync/v1/admin/social/repair-defaults", { only_empty_or_off: true });
      if (d) { toast(`Repaired ${d.updated_count || 0} off/restricted social profile(s).`); reload("social"); }
    };
    const socCall = document.getElementById("btn-sa-soc-confirm-all");
    if (socCall) socCall.onclick = async () => {
      if (!confirm("Confirm ALL pending shared rounds without waiting for recipient approval?")) return;
      const d = await _call("POST", "/sync/v1/admin/social/round-tags/confirm-all", {});
      if (d) { toast(`Confirmed ${d.confirmed_count || 0} pending shared round(s)!`); reload("social"); }
    };
    document.querySelectorAll("[data-sa-soc-tf]").forEach((b) => {
      b.onclick = () => { sa.socialTagFilter = b.dataset.saSocTf || "all"; reload("social"); };
    });
    document.querySelectorAll("[data-sa-soc-tog]").forEach((b) => {
      b.onclick = async () => {
        const [uid, key, rawVal] = String(b.dataset.saSocTog || "").split("|");
        if (await _call("POST", `/sync/v1/admin/social/users/${uid}`, { [key]: rawVal === "1" })) reload("social");
      };
    });
    document.querySelectorAll("[data-sa-soc-vis]").forEach((sel) => {
      sel.onchange = async () => {
        if (await _call("POST", `/sync/v1/admin/social/users/${sel.dataset.saSocVis}`, { visibility_mode: sel.value }, "Updated member visibility.")) reload("social");
      };
    });
    document.querySelectorAll("[data-sa-soc-defaults]").forEach((b) => {
      b.onclick = async () => {
        const ok = await _call("POST", `/sync/v1/admin/social/users/${b.dataset.saSocDefaults}`, {
          is_public: true, visibility_mode: "server", hide_from_directory: false,
          share_disc_golf: true, share_dg_rounds: true, share_running: true, share_runs_detail: true,
          show_on_leaderboards: true, allow_round_tags: true, share_auto_publish: true,
        }, "Enabled default social sharing for user!");
        if (ok) reload("social");
      };
    });
    document.querySelectorAll("[data-sa-soc-tag]").forEach((b) => {
      b.onclick = async () => {
        const [act, tid] = String(b.dataset.saSocTag || "").split("|");
        const ok = await _call("POST", `/sync/v1/admin/social/round-tags/${tid}/${act}`, {}, act === "confirm" ? "Shared round confirmed! Recipient will auto-import on next sync." : "Shared round declined.");
        if (ok) reload("social");
      };
    });
    document.querySelectorAll("[data-sa-soc-tag-del]").forEach((b) => {
      b.onclick = async () => {
        if (!confirm("Delete this shared round record?")) return;
        if (await _call("POST", `/sync/v1/admin/social/round-tags/${b.dataset.saSocTagDel}/delete`, {}, "Shared round deleted.")) reload("social");
      };
    });
  }

  return {
    isStaff,
    isFullAdmin,
    hasPerm,
    getPermissions,
    getRoleLabel,
    getRoleColor,
    loadForTab,
    render,
    bind,
  };
})();
