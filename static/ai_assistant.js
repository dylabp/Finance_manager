/* Lazy-loaded Desktop-Only Experimental AI Assistant for LifeLedger v7.7.0.
 * Never included in index.html or downloaded unless opted in under
 * Settings -> Developer Mode (dev_ai_integration_enabled === "true").
 */
window.LifeLedgerAI = (function () {
  "use strict";

  const _st = {
    tab: "chat",
    boot: null,
    hw: null,
    calc: null,
    ollama: null,
    activeConvId: null,
    messages: [],
    convActions: [],
    sending: false,
    pollTimer: null,
    rtTimer: null,
    runtime: null,
    sendStartedAt: 0,
    ctx: null,
  };

  function esc(v) {
    return String(v ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function fmtJson(v) {
    if (v && typeof v === "object") return JSON.stringify(v, null, 2);
    try { return JSON.stringify(JSON.parse(String(v || "{}")), null, 2); } catch { return String(v || ""); }
  }

  function fmtBytes(b) {
    const n = Number(b || 0);
    if (n <= 0) return "0 MB";
    if (n >= 1024 ** 3) return `${(n / (1024 ** 3)).toFixed(2)} GB`;
    return `${(n / (1024 ** 2)).toFixed(1)} MB`;
  }

  function stripActionBlocks(text) {
    return String(text || "").replace(/```(?:lifeledger_actions|ll_actions)\s*\n[\s\S]*?```/gi, "").trim();
  }

  function renderMarkdownLite(raw) {
    const clean = esc(stripActionBlocks(raw));
    return clean
      .replace(/```([\s\S]*?)```/g, '<pre style="background:rgba(0,0,0,0.32);padding:8px 10px;border-radius:8px;overflow:auto;font-size:11.5px;margin:6px 0"><code>$1</code></pre>')
      .replace(/`([^`\n]+)`/g, '<code style="background:rgba(255,255,255,0.08);padding:1px 5px;border-radius:4px;font-size:12px">$1</code>')
      .replace(/\*\*([^*\n]+)\*\*/g, "<strong>$1</strong>")
      .replace(/\n/g, "<br/>");
  }

  function activeProviderInfo(s) {
    const p = (s && s.ai_active_provider) || "ollama";
    if (p === "ollama") return { id: p, label: "Local Ollama", model: s.ai_ollama_model || "(none selected)", cloud: !/^https?:\/\/(127\.0\.0\.1|localhost|\[::1\])/i.test(s.ai_ollama_url || "http://127.0.0.1:11434") };
    if (p === "openai_compat") {
      const u = s.ai_openai_base_url || "https://api.openai.com/v1";
      return { id: p, label: "OpenAI-Compatible", model: s.ai_openai_model || "gpt-4o-mini", cloud: !/^https?:\/\/(127\.0\.0\.1|localhost|\[::1\])/i.test(u) };
    }
    if (p === "anthropic") return { id: p, label: "Anthropic Claude", model: s.ai_anthropic_model || "claude-sonnet-4-20250514", cloud: true };
    return { id: "gemini", label: "Google Gemini", model: s.ai_gemini_model || "gemini-2.0-flash", cloud: true };
  }

  function stopPolling() {
    if (_st.pollTimer) { clearInterval(_st.pollTimer); _st.pollTimer = null; }
  }

  function stopRuntimePolling() {
    if (_st.rtTimer) { clearInterval(_st.rtTimer); _st.rtTimer = null; }
  }

  function phaseLabel(phase) {
    if (phase === "building_context") return "📂 Building context…";
    if (phase === "loading_model") return "⏳ Loading model…";
    if (phase === "thinking") return "🧠 Thinking…";
    if (phase === "queuing_actions") return "⚡ Parsing actions…";
    if (phase === "error") return "⚠ Last call errored";
    return "● Idle";
  }

  function fmtTelemetryStrip(t) {
    if (!t || typeof t !== "object" || !Object.keys(t).length) return "";
    const parts = [];
    if (t.latency_ms) parts.push(`⏱ ${(Number(t.latency_ms) / 1000).toFixed(2)}s`);
    if (t.tokens_per_sec) parts.push(`⚡ ${t.tokens_per_sec} tok/s`);
    if (t.prompt_tokens || t.completion_tokens) parts.push(`tok ${t.prompt_tokens || 0}→${t.completion_tokens || 0}${t.total_tokens ? ` (${t.total_tokens})` : ""}`);
    if (t.load_duration_ms) parts.push(`load ${t.load_duration_ms}ms`);
    if (t.context_est_tokens) parts.push(`ctx ~${t.context_est_tokens} tok/${t.context_domains || 0}d`);
    if (t.thinking_chars) parts.push(`think ${t.thinking_chars}ch`);
    if (t.finish_reason) parts.push(`end:${t.finish_reason}`);
    return parts.length ? `<div class="muted" style="font-size:10.5px;margin-top:6px;padding-top:5px;border-top:1px solid var(--border-subtle);display:flex;gap:10px;flex-wrap:wrap;font-family:monospace">${parts.map((p) => `<span>${esc(p)}</span>`).join("")}</div>` : "";
  }

  function updateLiveStatusDom() {
    const rt = _st.runtime || {};
    const pill = document.getElementById("ai-live-phase-pill");
    const elapsedSec = _st.sending && _st.sendStartedAt
      ? ((Date.now() - _st.sendStartedAt) / 1000).toFixed(1)
      : (rt.busy && rt.elapsed_ms ? (rt.elapsed_ms / 1000).toFixed(1) : "");
    const activePhase = _st.sending ? (rt.phase && rt.phase !== "idle" ? rt.phase : "thinking") : (rt.phase || "idle");
    if (pill) {
      pill.textContent = `${phaseLabel(activePhase)}${elapsedSec ? ` ${elapsedSec}s` : ""}`;
      pill.className = `badge ${activePhase === "error" ? "badge-red" : (_st.sending || rt.busy) ? "badge-yellow" : "badge-green"}`;
    }
    const bub = document.getElementById("ai-live-thinking-bubble");
    if (bub) {
      bub.textContent = `${phaseLabel(activePhase)}${elapsedSec ? ` (${elapsedSec}s)` : ""}${rt.model ? ` — ${rt.model}` : ""}`;
    }
  }

  async function refreshRuntimeStatus() {
    if (!_st.ctx) return;
    try {
      _st.runtime = await _st.ctx.api("/api/ai/runtime-status");
      updateLiveStatusDom();
    } catch {}
  }

  function startRuntimePolling(container, fast = false) {
    stopRuntimePolling();
    const iv = fast ? 750 : 8000;
    _st.rtTimer = setInterval(async () => {
      if (!document.getElementById("ll-ai-root") || !_st.ctx) { stopRuntimePolling(); return; }
      const prevLoaded = JSON.stringify((_st.runtime && _st.runtime.loaded_models) || []);
      await refreshRuntimeStatus();
      const nextLoaded = JSON.stringify((_st.runtime && _st.runtime.loaded_models) || []);
      if (!fast && prevLoaded !== nextLoaded && !_st.sending && (_st.tab === "chat" || _st.tab === "setup")) {
        const sc = document.getElementById("ai-msg-scroll");
        const atBottom = sc ? (sc.scrollHeight - sc.scrollTop - sc.clientHeight < 40) : true;
        repaint(container);
        const sc2 = document.getElementById("ai-msg-scroll");
        if (sc2 && !atBottom) sc2.scrollTop = sc.scrollTop;
      }
    }, iv);
  }

  function startOllamaPolling(container) {
    stopPolling();
    _st.pollTimer = setInterval(async () => {
      if (!document.getElementById("ll-ai-root") || !_st.ctx) { stopPolling(); return; }
      try {
        const res = await _st.ctx.api("/api/ai/ollama/status");
        _st.ollama = res;
        const pj = res.pull_job || {};
        const ij = res.install_job || {};
        if (!pj.running && !ij.running) {
          stopPolling();
          if (pj.status === "completed" && _st.ctx.toast) _st.ctx.toast(`Pulled ${pj.model} ✓`);
          if (ij.status === "completed" && _st.ctx.toast) _st.ctx.toast("Ollama install finished!");
        }
        if (_st.tab === "setup" || _st.tab === "hardware") repaint(container);
      } catch {
        stopPolling();
      }
    }, 1500);
  }

  async function refreshBootstrap() {
    _st.boot = await _st.ctx.api("/api/ai/bootstrap");
  }

  async function refreshHardware() {
    _st.hw = await _st.ctx.api("/api/ai/hardware");
    if (!_st.calc && _st.hw && _st.hw.calculator) _st.calc = _st.hw.calculator;
  }

  async function refreshOllama(urlOverride) {
    const q = urlOverride ? `?url=${encodeURIComponent(urlOverride)}` : "";
    _st.ollama = await _st.ctx.api(`/api/ai/ollama/status${q}`);
    if ((_st.ollama.pull_job && _st.ollama.pull_job.running) || (_st.ollama.install_job && _st.ollama.install_job.running)) {
      const root = document.getElementById("ll-ai-root");
      if (root) startOllamaPolling(root.parentElement);
    }
  }

  async function openConversation(id) {
    _st.activeConvId = id;
    if (!id) { _st.messages = []; _st.convActions = []; return; }
    const data = await _st.ctx.api(`/api/ai/conversations/${id}`);
    _st.messages = data.messages || [];
    _st.convActions = data.actions || [];
  }

  function renderRiskBadge(risk, isSens) {
    const r = String(risk || "medium").toLowerCase();
    const cls = r === "high" ? "badge-red" : (r === "low" ? "badge-green" : "badge-yellow");
    return `<span class="badge ${cls}" style="font-size:10px">${esc(r.toUpperCase())} RISK</span>${isSens ? ' <span class="badge badge-red" style="font-size:10px">SENSITIVE</span>' : ""}`;
  }

  function renderActionCard(a) {
    const isPending = a.status === "pending";
    const borderCol = a.risk_level === "high" ? "#ef4444" : (a.risk_level === "low" ? "var(--green,#00c805)" : "#f59e0b");
    let beforeHtml = "";
    try {
      const bObj = JSON.parse(a.before_json || "{}");
      if (bObj && Object.keys(bObj).length) {
        beforeHtml = `<div style="flex:1;min-width:190px"><div class="muted" style="font-size:10.5px;margin-bottom:3px">BEFORE (current DB)</div><pre style="margin:0;background:rgba(239,68,68,0.08);border:1px solid rgba(239,68,68,0.22);border-radius:7px;padding:7px;font-size:11px;max-height:140px;overflow:auto">${esc(JSON.stringify(bObj, null, 2))}</pre></div>`;
      }
    } catch {}
    return `
      <div style="border:1px solid var(--border);border-left:4px solid ${borderCol};background:var(--surface-2);border-radius:10px;padding:11px;margin-top:8px">
        <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap">
          <div style="font-weight:700;font-size:12.5px">⚡ ${esc(a.summary)}</div>
          <div style="display:flex;gap:6px;align-items:center">${renderRiskBadge(a.risk_level, a.is_sensitive)} <span class="badge" style="font-size:10px">${esc(a.status.toUpperCase())}</span></div>
        </div>
        <div class="muted" style="font-size:11.5px;margin-top:3px"><code>${esc(a.action_type)}</code> → <code>${esc(a.target_table)}${a.target_id ? ` #${a.target_id}` : ""}</code>${a.reason ? ` • ${esc(a.reason)}` : ""}</div>
        <div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:8px">
          ${beforeHtml}
          <div style="flex:1;min-width:190px"><div class="muted" style="font-size:10.5px;margin-bottom:3px">${beforeHtml ? "PROPOSED CHANGE" : "PAYLOAD"}</div><pre style="margin:0;background:rgba(16,185,129,0.08);border:1px solid rgba(16,185,129,0.24);border-radius:7px;padding:7px;font-size:11px;max-height:140px;overflow:auto">${esc(fmtJson(a.payload_json))}</pre></div>
        </div>
        ${isPending ? `
          <div style="display:flex;gap:7px;flex-wrap:wrap;margin-top:9px;justify-content:flex-end">
            <button type="button" class="btn btn-ghost btn-xs" data-ai-act-edit="${a.id}">✎ Edit JSON</button>
            <button type="button" class="btn btn-ghost btn-xs" data-ai-act-reject="${a.id}">✕ Reject</button>
            <button type="button" class="btn btn-primary btn-xs" data-ai-act-approve="${a.id}">✓ Backup &amp; Commit</button>
          </div>` : (a.reject_reason ? `<div class="muted" style="font-size:11px;margin-top:6px">Rejected: ${esc(a.reject_reason)}</div>` : "")}
      </div>`;
  }

  function renderHeader() {
    const s = (_st.boot && _st.boot.settings) || {};
    const pInfo = activeProviderInfo(s);
    const sensOn = s.dev_ai_allow_sensitive_access === "true" && s.ai_sensitive_disclaimer_accepted === "true";
    const autoMode = s.dev_ai_auto_commit_mode || "review_all";
    const showThink = s.ai_show_thinking !== "false";
    const showTel = s.ai_show_telemetry === "true";
    const uiMode = s.ai_ui_mode === "advanced" ? "advanced" : "basic";
    const rt = _st.runtime || {};
    const loadedModels = rt.loaded_models || [];
    const activePhase = _st.sending ? (rt.phase && rt.phase !== "idle" ? rt.phase : "thinking") : (rt.phase || "idle");
    const elapsedSec = _st.sending && _st.sendStartedAt ? ((Date.now() - _st.sendStartedAt) / 1000).toFixed(1) : "";
    const pendCnt = ((_st.boot && _st.boot.pending_actions) || []).length;
    const autoCnt = ((_st.boot && _st.boot.automations) || []).length;
    const tabs = [
      ["chat", `💬 Chat & Review${pendCnt ? ` (${pendCnt})` : ""}`],
      ["presets", "🎯 Presets & Ideas"],
      ["automations", `⚡ Automations${autoCnt ? ` (${autoCnt})` : ""}`],
      ["tuning", uiMode === "basic" ? "✨ Personalize" : "🎚 Tuning & Params"],
      ["hardware", "🖥 Hardware & Models"],
      ["setup", "🔌 Setup & Providers"],
      ["data", "🗂 Data & Safety"],
      ["backups", "🛡 Backups & Audit"],
    ];
    return `
      <div class="card" style="margin-bottom:14px;padding:13px 16px;border-left:4px solid ${sensOn ? "#ef4444" : "#10b981"}">
        <div style="display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap">
          <div>
            <div style="font-weight:800;font-size:15px">🤖 LifeLedger AI Assistant <span class="badge badge-yellow" style="font-size:9.5px">BETA PREP • DEV ONLY</span> <span id="ai-live-phase-pill" class="badge ${activePhase === "error" ? "badge-red" : (_st.sending || rt.busy) ? "badge-yellow" : "badge-green"}" style="font-size:9.5px">${phaseLabel(activePhase)}${elapsedSec ? ` ${elapsedSec}s` : ""}</span></div>
            <div class="muted" style="font-size:11.5px;margin-top:3px">
              Provider: <strong>${esc(pInfo.label)}</strong> (<code>${esc(pInfo.model)}</code>)
              • ${pInfo.cloud ? '<span style="color:#f59e0b;font-weight:700">☁ Cloud API (leaves device)</span>' : '<span style="color:#10b981;font-weight:700">🔒 Local Only</span>'}
              • Sensitive Data: <strong style="color:${sensOn ? "#ef4444" : "#10b981"}">${sensOn ? "DEV OVERRIDE ON" : "BLOCKED"}</strong>
              • Commits: <strong style="color:${autoMode === "review_all" ? "#10b981" : "#f59e0b"}">${autoMode === "review_all" ? "Review All" : autoMode}</strong>
            </div>
            <div style="display:flex;gap:6px;flex-wrap:wrap;align-items:center;margin-top:6px;font-size:11px">
              <span class="muted"><strong>Loaded in memory:</strong></span>
              ${pInfo.id === "ollama"
                ? (loadedModels.length
                    ? loadedModels.map((lm) => `<span class="badge badge-green" style="font-size:10px;display:inline-flex;align-items:center;gap:4px">● ${esc(lm.name)} • ${lm.size_gb} GB (${esc(lm.processor)}) <button type="button" class="link-btn" data-ai-unload-model="${esc(lm.name)}" title="Unload from RAM/VRAM" style="font-size:10px;color:inherit;padding:0 2px">⏏</button></span>`).join("")
                    : `<span class="muted">None currently loaded (auto-loads on first message)</span>`)
                : `<span class="muted">Hosted remotely by ${esc(pInfo.label)}</span>`}
              <button type="button" class="link-btn" id="ai-btn-refresh-rt" style="font-size:10.5px">↻ Refresh</button>
            </div>
          </div>
          <div style="display:flex;gap:6px;flex-wrap:wrap;align-items:center">
            <div style="display:inline-flex;border:1px solid var(--border);border-radius:999px;padding:2px;background:var(--surface-2)">
              <button type="button" class="btn ${uiMode === "basic" ? "btn-primary" : "btn-ghost"} btn-xs" data-ai-ui-mode="basic" style="border-radius:999px">✨ Basic</button>
              <button type="button" class="btn ${uiMode === "advanced" ? "btn-primary" : "btn-ghost"} btn-xs" data-ai-ui-mode="advanced" style="border-radius:999px">⚙ Advanced</button>
            </div>
            <label class="checkbox-row" style="font-size:11px" title="Show collapsible reasoning/thinking blocks when a model emits them"><input type="checkbox" id="ai-chk-show-thinking" ${showThink ? "checked" : ""} /> 🧠 Thinking</label>
            <label class="checkbox-row" style="font-size:11px" title="Show optional latency, token/sec, load time & context telemetry"><input type="checkbox" id="ai-chk-show-telemetry" ${showTel ? "checked" : ""} /> 📊 Telemetry</label>
            <button type="button" class="btn btn-ghost btn-xs" id="ai-btn-show-disclaimer">⚠ Disclaimer</button>
            <button type="button" class="btn btn-ghost btn-xs" id="ai-btn-quick-backup">💾 Backup</button>
          </div>
        </div>
        <div style="display:flex;gap:6px;flex-wrap:wrap;margin-top:12px;border-top:1px solid var(--border-subtle);padding-top:10px">
          <div class="subtabs">${tabs.map(([id, lbl]) => `<button type="button" class="subtab-btn ${_st.tab === id ? "active" : ""}" data-ai-tab="${id}">${lbl}</button>`).join("")}</div>
        </div>
      </div>
      ${s.ai_disclaimer_accepted !== "true" ? `
        <div class="card" style="margin-bottom:14px;border:2px solid #f59e0b;background:rgba(245,158,11,0.08)">
          <h3 style="margin:0 0 6px;color:#fbbf24">⚠ Important AI Disclaimer — Action Required</h3>
          <ul style="margin:0 0 10px 18px;font-size:12.5px;line-height:1.55">
            <li><strong>Experimental Feature:</strong> Loaded only because you opted in under Developer Mode.</li>
            <li><strong>Not Professional Advice:</strong> AI outputs are NOT financial, tax, legal, or medical advice. Always verify numbers before acting.</li>
            <li><strong>Privacy:</strong> Local Ollama keeps all prompts on your PC. Cloud APIs (OpenAI/Anthropic/Gemini) transmit the enabled context snapshot to that third-party provider.</li>
            <li><strong>Sensitive Data Blocked by Default:</strong> Passwords, Legacy Vault, File Cabinet, Mail Cache, Cycle/Intimacy logs, and Anger logs are strictly excluded unless you accept a separate Developer Override. Auth tokens &amp; API keys are <em>always</em> hard-blocked.</li>
            <li><strong>Review &amp; Backups:</strong> Every AI-proposed database change requires your approval (unless overridden) and creates a full JSON backup in <code>data/backups/</code> before committing.</li>
          </ul>
          <button type="button" class="btn btn-primary btn-sm" id="ai-btn-accept-disclaimer">✓ I Understand &amp; Accept the AI Disclaimer</button>
        </div>` : ""}`;
  }

  function renderChatTab() {
    const s = (_st.boot && _st.boot.settings) || {};
    const convs = (_st.boot && _st.boot.conversations) || [];
    const globalPending = (_st.boot && _st.boot.pending_actions) || [];
    const lowIds = globalPending.filter((a) => a.risk_level === "low" && !a.is_sensitive).map((a) => a.id);
    const showThink = s.ai_show_thinking !== "false";
    const showTel = s.ai_show_telemetry === "true";
    const msgsHtml = _st.messages.length
      ? _st.messages.map((m) => {
          const isUser = m.role === "user";
          const mf = m.context_manifest || {};
          const tel = m.telemetry || {};
          const thinkTxt = String(m.thinking_text || "").trim();
          const linkedActs = _st.convActions.filter((a) => a.message_id === m.id);
          return `
            <div style="display:flex;flex-direction:column;align-items:${isUser ? "flex-end" : "flex-start"};margin-bottom:12px">
              <div style="max-width:86%;background:${isUser ? "rgba(59,130,246,0.18)" : "var(--surface-2)"};border:1px solid ${isUser ? "rgba(59,130,246,0.4)" : "var(--border)"};border-radius:12px;padding:10px 13px;font-size:13px;line-height:1.5">
                <div class="muted" style="font-size:10.5px;margin-bottom:4px;display:flex;gap:8px;align-items:center;flex-wrap:wrap">
                  <strong>${isUser ? "You" : `AI (${esc(m.provider || "")}${m.model ? ` • ${esc(m.model)}` : ""})`}</strong>
                  ${!isUser && mf.included_domains ? `<button type="button" class="link-btn" style="font-size:10.5px" data-ai-show-mf="${m.id}">📄 Context: ${mf.included_domains.length} domains (~${mf.est_tokens || 0} tok)</button>` : ""}
                </div>
                ${!isUser && showThink && thinkTxt ? `<details style="margin:4px 0 8px;background:rgba(139,92,246,0.08);border:1px solid rgba(139,92,246,0.28);border-radius:8px;padding:6px 9px;font-size:11.5px"><summary style="cursor:pointer;font-weight:700;color:#c4b5fd">🧠 Thinking Process (${thinkTxt.length} chars)</summary><pre style="margin:6px 0 0;white-space:pre-wrap;font-size:11px;max-height:220px;overflow:auto;color:var(--text-secondary)">${esc(thinkTxt)}</pre></details>` : ""}
                <div>${renderMarkdownLite(m.content)}</div>
                ${!isUser && showTel ? fmtTelemetryStrip(tel) : ""}
                ${linkedActs.map((a) => renderActionCard(a)).join("")}
              </div>
            </div>`;
        }).join("") + (_st.sending ? `
            <div style="display:flex;flex-direction:column;align-items:flex-start;margin-bottom:12px">
              <div style="background:rgba(245,158,11,0.1);border:1px dashed rgba(245,158,11,0.5);border-radius:12px;padding:9px 13px;font-size:12.5px">
                <strong id="ai-live-thinking-bubble">🧠 Thinking…</strong>
              </div>
            </div>` : "")
      : `<div class="muted" style="text-align:center;padding:34px 18px;font-size:13px">
          <div style="font-size:32px;margin-bottom:8px">🤖</div>
          Ask anything about your LifeLedger data — spending, bills, net worth, goals, workouts, school assignments, reminders, or ask me to draft entries for your review.<br/>
          <div style="display:flex;gap:6px;flex-wrap:wrap;justify-content:center;margin-top:12px">
            ${[
              "Summarize my accounts, net worth, and upcoming bills.",
              "What assignments and reminders do I have open?",
              "Review my recent spending and suggest 3 ways to save.",
              "Add a reminder for tomorrow to check my budget.",
            ].map((p) => `<button type="button" class="btn btn-ghost btn-xs" data-ai-quick-prompt="${esc(p)}">${esc(p)}</button>`).join("")}
          </div>
        </div>`;

    return `
      <div style="display:grid;grid-template-columns:230px 1fr;gap:14px;align-items:start">
        <div class="card" style="padding:10px">
          <button type="button" class="btn btn-primary btn-sm" id="ai-btn-new-chat" style="width:100%;justify-content:center;margin-bottom:8px">+ New Chat</button>
          <div style="display:flex;flex-direction:column;gap:4px;max-height:460px;overflow:auto">
            ${convs.length ? convs.map((c) => `
              <div style="display:flex;align-items:center;gap:4px">
                <button type="button" class="btn ${_st.activeConvId === c.id ? "btn-primary" : "btn-ghost"} btn-xs" data-ai-open-conv="${c.id}" style="flex:1;justify-content:flex-start;text-align:left;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${esc(c.title)}</button>
                <button type="button" class="btn btn-ghost btn-xs" data-ai-del-conv="${c.id}" title="Delete chat" style="padding:2px 5px">×</button>
              </div>`).join("") : `<div class="muted" style="font-size:11.5px;padding:6px">No saved chats yet.</div>`}
          </div>
        </div>
        <div style="display:flex;flex-direction:column;gap:12px;min-width:0">
          ${globalPending.length ? `
            <div class="card" style="border:1px solid #f59e0b;padding:12px">
              <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;margin-bottom:4px">
                <strong>⏳ Pending Agent Review Queue (${globalPending.length})</strong>
                <div style="display:flex;gap:6px;flex-wrap:wrap">
                  ${lowIds.length ? `<button type="button" class="btn btn-primary btn-xs" id="ai-btn-approve-low">✓ Approve ${lowIds.length} Low-Risk</button>` : ""}
                  <button type="button" class="btn btn-ghost btn-xs" id="ai-btn-reject-all">✕ Reject All</button>
                </div>
              </div>
              ${globalPending.map((a) => renderActionCard(a)).join("")}
            </div>` : ""}
          <div class="card" style="display:flex;flex-direction:column;gap:10px;padding:14px">
            <div id="ai-msg-scroll" style="min-height:290px;max-height:520px;overflow-y:auto;padding-right:4px">${msgsHtml}</div>
            <form id="ai-chat-form" style="display:flex;gap:8px;align-items:flex-end;border-top:1px solid var(--border-subtle);padding-top:10px">
              <textarea id="ai-prompt-input" rows="2" placeholder="${s.ai_disclaimer_accepted === "true" ? "Ask LifeLedger AI anything (Shift+Enter for newline, Enter to send)…" : "Accept the AI Disclaimer above first…"}" style="flex:1;resize:vertical" ${_st.sending || s.ai_disclaimer_accepted !== "true" ? "disabled" : ""}></textarea>
              <button type="submit" class="btn btn-primary" id="ai-btn-send" ${_st.sending || s.ai_disclaimer_accepted !== "true" ? "disabled" : ""}>${_st.sending ? "Thinking…" : "Send →"}</button>
            </form>
          </div>
        </div>
      </div>`;
  }

  function renderHardwareTab() {
    const hw = _st.hw;
    const calc = _st.calc || (hw && hw.calculator);
    const inp = (calc && calc.inputs) || { ram_gb: 16, vram_gb: 0, cpu_cores: 8, has_gpu: false, is_apple_silicon: false, use_case: "balanced" };
    const installedNames = new Set(((_st.ollama && _st.ollama.models) || []).map((m) => m.name));
    const pj = (_st.ollama && _st.ollama.pull_job) || {};

    return `
      <div class="card" style="margin-bottom:14px">
        <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;margin-bottom:10px">
          <div>
            <h3 style="margin:0">🖥 Detected Hardware</h3>
            <div class="muted" style="font-size:11.5px">Lightweight stdlib probe (never sends hardware info externally). If any spec is missing, adjust the calculator below.</div>
          </div>
          <button type="button" class="btn btn-ghost btn-sm" id="ai-btn-rescan-hw">↻ Re-Detect</button>
        </div>
        ${hw ? `
          <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(165px,1fr));gap:10px">
            <div style="background:var(--surface-2);padding:10px;border-radius:9px"><div class="muted" style="font-size:11px">OS / Arch</div><strong>${esc(hw.os)} (${esc(hw.arch)})</strong></div>
            <div style="background:var(--surface-2);padding:10px;border-radius:9px"><div class="muted" style="font-size:11px">CPU</div><strong>${esc(hw.cpu_cores)} cores</strong><div class="muted" style="font-size:10.5px">${esc(hw.cpu_name)}</div></div>
            <div style="background:var(--surface-2);padding:10px;border-radius:9px"><div class="muted" style="font-size:11px">RAM</div><strong>${hw.ram_total_gb ? `${hw.ram_total_gb} GB` : "Unknown"}</strong>${hw.ram_avail_gb ? `<div class="muted" style="font-size:10.5px">${hw.ram_avail_gb} GB free</div>` : ""}</div>
            <div style="background:var(--surface-2);padding:10px;border-radius:9px"><div class="muted" style="font-size:11px">GPU / VRAM</div><strong>${hw.gpus && hw.gpus.length ? esc(hw.gpus.map((g) => `${g.name}${g.vram_gb ? ` (${g.vram_gb} GB)` : ""}`).join(", ")) : (hw.is_apple_silicon ? "Apple Silicon Unified" : "None detected")}</strong></div>
            <div style="background:var(--surface-2);padding:10px;border-radius:9px"><div class="muted" style="font-size:11px">Free Disk</div><strong>${hw.disk_free_gb ? `${hw.disk_free_gb} GB` : "Unknown"}</strong></div>
          </div>
          ${(hw.warnings || []).map((w) => `<div class="muted" style="font-size:11.5px;margin-top:8px;color:#f59e0b">⚠ ${esc(w)}</div>`).join("")}` : `<div class="muted">Detecting hardware…</div>`}
      </div>

      <div class="card">
        <h3 style="margin:0 0 6px">🧮 Interactive LLM Hardware Calculator</h3>
        <form id="ai-hw-calc-form" style="display:grid;grid-template-columns:repeat(auto-fit,minmax(145px,1fr));gap:10px;align-items:end;margin-bottom:14px">
          <div class="form-field"><label>System RAM (GB)</label><input type="number" id="ai-calc-ram" min="2" max="1024" step="1" value="${esc(inp.ram_gb)}" /></div>
          <div class="form-field"><label>Dedicated VRAM (GB)</label><input type="number" id="ai-calc-vram" min="0" max="512" step="1" value="${esc(inp.vram_gb)}" /></div>
          <div class="form-field"><label>CPU Cores</label><input type="number" id="ai-calc-cores" min="1" max="256" step="1" value="${esc(inp.cpu_cores)}" /></div>
          <div class="form-field"><label>Use Case</label>
            <select id="ai-calc-use">
              <option value="balanced" ${inp.use_case === "balanced" ? "selected" : ""}>Balanced Everyday</option>
              <option value="fast" ${inp.use_case === "fast" ? "selected" : ""}>Fast Responses</option>
              <option value="analysis" ${inp.use_case === "analysis" ? "selected" : ""}>Deep Analysis</option>
              <option value="actions" ${inp.use_case === "actions" ? "selected" : ""}>Reliable JSON Actions</option>
            </select>
          </div>
          <label class="checkbox-row" style="font-size:12px;padding-bottom:6px"><input type="checkbox" id="ai-calc-gpu" ${inp.has_gpu ? "checked" : ""} /> Dedicated GPU</label>
          <label class="checkbox-row" style="font-size:12px;padding-bottom:6px"><input type="checkbox" id="ai-calc-apple" ${inp.is_apple_silicon ? "checked" : ""} /> Apple Silicon</label>
          <button type="submit" class="btn btn-primary btn-sm">Calculate Fit</button>
        </form>
        ${pj.running ? `<div style="margin-bottom:10px;padding:10px;border-radius:9px;background:rgba(59,130,246,0.12);border:1px solid rgba(59,130,246,0.35);font-size:12px">⬇ Pulling <strong>${esc(pj.model)}</strong>: ${esc(pj.message)} (${pj.progress_pct || 0}%) <div style="height:6px;background:rgba(255,255,255,0.1);border-radius:4px;margin-top:5px"><div style="height:6px;border-radius:4px;background:var(--green,#00c805);width:${Math.min(100, Number(pj.progress_pct || 0))}%"></div></div></div>` : ""}
        ${calc ? `
          <div style="background:rgba(16,185,129,0.09);border:1px solid rgba(16,185,129,0.32);border-radius:10px;padding:10px 12px;margin-bottom:12px;font-size:12.5px">
            <strong>Tier: ${esc(calc.tier)}</strong> • Usable RAM: ${esc(calc.usable_ram_gb)} GB • Effective GPU mem: ${esc(calc.effective_gpu_mem_gb)} GB<br/>
            Top pick: <strong>${esc(calc.recommended_model || "Cloud API")}</strong> — ${esc(calc.recommended_reason)}
          </div>
          <div style="overflow-x:auto">
            <table style="width:100%;border-collapse:collapse;font-size:12px">
              <thead><tr style="border-bottom:1px solid var(--border);text-align:left">
                <th style="padding:7px">Model</th><th style="padding:7px">Size</th><th style="padding:7px">Fit</th><th style="padding:7px">Est. Speed</th><th style="padding:7px">Notes</th><th style="padding:7px">Action</th>
              </tr></thead>
              <tbody>
                ${(calc.models || []).map((m) => {
                  const isRec = m.tag === calc.recommended_model;
                  const fitCol = m.fit === "fast_gpu" ? "#10b981" : m.fit === "fits_hybrid" ? "#3b82f6" : m.fit === "cpu_usable" ? "#eab308" : m.fit === "tight" ? "#f97316" : "#ef4444";
                  const inst = installedNames.has(m.tag);
                  return `<tr style="border-bottom:1px solid var(--border-subtle);${isRec ? "background:rgba(16,185,129,0.06)" : ""}">
                    <td style="padding:7px"><strong>${esc(m.name)}</strong>${isRec ? ' <span class="badge badge-green" style="font-size:9px">TOP PICK</span>' : ""}<div class="muted" style="font-size:10.5px"><code>${esc(m.tag)}</code></div></td>
                    <td style="padding:7px">${m.download_gb} GB</td>
                    <td style="padding:7px"><span style="color:${fitCol};font-weight:700">${esc(m.fit_label)}</span><div class="muted" style="font-size:10px">RAM ${m.ram_req_gb}G / VRAM ${m.vram_req_gb}G</div></td>
                    <td style="padding:7px">${esc(m.est_speed)}</td>
                    <td style="padding:7px" class="muted">${esc(m.notes)}</td>
                    <td style="padding:7px;white-space:nowrap">
                      ${inst ? `<button type="button" class="btn btn-primary btn-xs" data-ai-use-ollama-model="${esc(m.tag)}">✓ Use</button>` : `<button type="button" class="btn btn-ghost btn-xs" data-ai-pull-model="${esc(m.tag)}" ${m.fit === "too_large" ? "title='May OOM on current specs'" : ""}>⬇ Pull</button>`}
                      <button type="button" class="btn btn-ghost btn-xs" data-ai-copy="${esc(m.pull_command)}" title="Copy CLI command">⧉</button>
                    </td>
                  </tr>`;
                }).join("")}
              </tbody>
            </table>
          </div>` : ""}
      </div>`;
  }

  function renderSetupTab() {
    const s = (_st.boot && _st.boot.settings) || {};
    const keys = (_st.boot && _st.boot.keys) || {};
    const ol = _st.ollama;
    const plan = (ol && ol.install_plan) || {};
    const ij = (ol && ol.install_job) || {};
    const pj = (ol && ol.pull_job) || {};
    const prov = s.ai_active_provider || "ollama";

    return `
      <div class="card" style="margin-bottom:14px">
        <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;margin-bottom:10px">
          <div>
            <h3 style="margin:0">🦙 Step-by-Step Local Ollama Setup (Private &amp; Free)</h3>
            <div class="muted" style="font-size:11.5px">Runs completely offline on your computer — zero data leaves your device.</div>
          </div>
          <button type="button" class="btn btn-ghost btn-sm" id="ai-btn-refresh-ollama">↻ Refresh Status</button>
        </div>
        <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:10px;margin-bottom:12px">
          <div style="background:var(--surface-2);border-radius:10px;padding:11px">
            <div style="font-weight:700;font-size:12px">Step 1 • Hardware Check</div>
            <div class="muted" style="font-size:11.5px;margin:4px 0">Pick a model that fits your RAM/VRAM.</div>
            <button type="button" class="btn btn-ghost btn-xs" data-ai-tab="hardware">Open Hardware Calc →</button>
          </div>
          <div style="background:var(--surface-2);border-radius:10px;padding:11px">
            <div style="font-weight:700;font-size:12px">Step 2 • Install Ollama ${ol && ol.cli_installed ? '<span class="badge badge-green">INSTALLED</span>' : '<span class="badge badge-yellow">MISSING</span>'}</div>
            <div class="muted" style="font-size:11px;margin:4px 0">${ol && ol.cli_installed ? esc(ol.cli_version || ol.cli_path) : esc(plan.note || "Click below to preview & install.")}</div>
            <div style="display:flex;gap:6px;flex-wrap:wrap">
              <button type="button" class="btn btn-primary btn-xs" id="ai-btn-install-ollama">⬇ Install Ollama</button>
              <a class="btn btn-ghost btn-xs" href="${/^https?:\/\//i.test(String(plan.download_url || "")) ? esc(plan.download_url) : "https://ollama.com/download"}" target="_blank" rel="noopener">Official Site ↗</a>
            </div>
          </div>
          <div style="background:var(--surface-2);border-radius:10px;padding:11px">
            <div style="font-weight:700;font-size:12px">Step 3 • Start Server ${ol && ol.server_running ? '<span class="badge badge-green">RUNNING</span>' : '<span class="badge badge-yellow">STOPPED</span>'}</div>
            <div class="muted" style="font-size:11px;margin:4px 0">${ol && ol.server_running ? esc(ol.url) : esc((ol && ol.error) || "Run `ollama serve` locally.")}</div>
            <button type="button" class="btn btn-ghost btn-xs" id="ai-btn-start-ollama" ${ol && ol.cli_installed ? "" : "disabled"}>▶ Start Ollama Server</button>
          </div>
          <div style="background:var(--surface-2);border-radius:10px;padding:11px">
            <div style="font-weight:700;font-size:12px">Step 4 • Pull &amp; Select Model</div>
            <div style="display:flex;gap:5px;margin-top:5px">
              <input type="text" id="ai-pull-custom-inp" placeholder="e.g. qwen2.5:7b" value="${esc((_st.calc && _st.calc.recommended_model) || "qwen2.5:3b")}" style="flex:1;min-width:100px;font-size:12px" />
              <button type="button" class="btn btn-primary btn-xs" id="ai-btn-pull-custom">⬇ Pull</button>
            </div>
          </div>
        </div>
        ${ij.status && ij.status !== "idle" ? `<pre style="background:rgba(0,0,0,0.3);padding:8px;border-radius:8px;font-size:11px;max-height:120px;overflow:auto;margin-bottom:10px">${esc(`[Install: ${ij.status}] ${ij.command}\n${ij.output || ""}${ij.error ? `\nERROR: ${ij.error}` : ""}`)}</pre>` : ""}
        ${pj.status && pj.status !== "idle" ? `<div style="margin-bottom:10px;padding:9px 11px;border-radius:9px;background:var(--surface-2);font-size:12px"><strong>Model Pull (${esc(pj.model)}): ${esc(pj.status)}</strong> — ${esc(pj.message)} ${pj.total_bytes ? `(${fmtBytes(pj.completed_bytes)} / ${fmtBytes(pj.total_bytes)} • ${pj.progress_pct}%)` : ""}${pj.error ? `<div class="neg" style="margin-top:4px">${esc(pj.error)}</div>` : ""}</div>` : ""}
        <div style="font-size:12px">
          <strong>Installed Local Models:</strong>
          ${ol && ol.models && ol.models.length ? `<div style="display:flex;gap:6px;flex-wrap:wrap;margin-top:6px">${ol.models.map((m) => `<button type="button" class="btn ${s.ai_ollama_model === m.name ? "btn-primary" : "btn-ghost"} btn-xs" data-ai-use-ollama-model="${esc(m.name)}">${s.ai_ollama_model === m.name ? "✓ " : ""}${esc(m.name)} (${m.size_gb} GB)</button>`).join("")}</div>` : `<span class="muted"> None detected yet. Start Ollama and pull a model above (e.g. <code>qwen2.5:3b</code> or <code>qwen2.5:7b</code>).</span>`}
        </div>
      </div>

      <div class="card">
        <h3 style="margin:0 0 6px">🔌 Provider &amp; API Integration</h3>
        <div class="muted" style="font-size:11.5px;margin-bottom:12px">API keys are stored <strong>strictly locally</strong> in <code>data/ai_local.json</code> (mode <code>0600</code>) — NEVER in SQLite, backups, sync payloads, or AI context.</div>
        <form id="ai-provider-form" style="display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:12px">
          <div class="form-field" style="grid-column:1 / -1">
            <label>Active AI Provider</label>
            <select id="ai-prov-active">
              <option value="ollama" ${prov === "ollama" ? "selected" : ""}>🔒 Local Ollama (recommended for privacy)</option>
              <option value="openai_compat" ${prov === "openai_compat" ? "selected" : ""}>☁ OpenAI / OpenRouter / Groq / LM Studio (OpenAI-Compatible)</option>
              <option value="anthropic" ${prov === "anthropic" ? "selected" : ""}>☁ Anthropic Claude API</option>
              <option value="gemini" ${prov === "gemini" ? "selected" : ""}>☁ Google Gemini API</option>
            </select>
          </div>
          <div class="form-field"><label>Ollama URL</label><input type="url" id="ai-ol-url" value="${esc(s.ai_ollama_url || "http://127.0.0.1:11434")}" /></div>
          <div class="form-field"><label>Ollama Model Tag</label><input type="text" id="ai-ol-model" value="${esc(s.ai_ollama_model || "")}" placeholder="e.g. qwen2.5:7b" /></div>
          <div class="form-field"><label>Ollama API Key (optional, remote proxy)</label><input type="password" id="ai-ol-key" placeholder="${keys.ollama_api_key && keys.ollama_api_key.configured ? `Saved: ${keys.ollama_api_key.preview}` : "Leave blank for local"}" autocomplete="new-password" /></div>
          <div class="form-field"><label>OpenAI-Compat Base URL</label><input type="url" id="ai-oa-url" value="${esc(s.ai_openai_base_url || "https://api.openai.com/v1")}" /></div>
          <div class="form-field"><label>OpenAI-Compat Model</label><input type="text" id="ai-oa-model" value="${esc(s.ai_openai_model || "gpt-4o-mini")}" /></div>
          <div class="form-field"><label>OpenAI-Compat API Key ${keys.openai_api_key && keys.openai_api_key.configured ? `<button type="button" class="link-btn" data-ai-clear-key="openai_api_key" style="font-size:10.5px">(clear)</button>` : ""}</label><input type="password" id="ai-oa-key" placeholder="${keys.openai_api_key && keys.openai_api_key.configured ? `Saved: ${keys.openai_api_key.preview}` : "sk-..."}" autocomplete="new-password" /></div>
          <div class="form-field"><label>Anthropic Model</label><input type="text" id="ai-an-model" value="${esc(s.ai_anthropic_model || "claude-sonnet-4-20250514")}" /></div>
          <div class="form-field"><label>Anthropic API Key ${keys.anthropic_api_key && keys.anthropic_api_key.configured ? `<button type="button" class="link-btn" data-ai-clear-key="anthropic_api_key" style="font-size:10.5px">(clear)</button>` : ""}</label><input type="password" id="ai-an-key" placeholder="${keys.anthropic_api_key && keys.anthropic_api_key.configured ? `Saved: ${keys.anthropic_api_key.preview}` : "sk-ant-..."}" autocomplete="new-password" /></div>
          <div class="form-field"><label>Gemini Model</label><input type="text" id="ai-gm-model" value="${esc(s.ai_gemini_model || "gemini-2.0-flash")}" /></div>
          <div class="form-field"><label>Gemini API Key ${keys.gemini_api_key && keys.gemini_api_key.configured ? `<button type="button" class="link-btn" data-ai-clear-key="gemini_api_key" style="font-size:10.5px">(clear)</button>` : ""}</label><input type="password" id="ai-gm-key" placeholder="${keys.gemini_api_key && keys.gemini_api_key.configured ? `Saved: ${keys.gemini_api_key.preview}` : "AIza..."}" autocomplete="new-password" /></div>
          <div style="grid-column:1 / -1;display:flex;gap:8px;flex-wrap:wrap;align-items:center">
            <button type="submit" class="btn btn-primary btn-sm">💾 Save Provider &amp; Local Keys</button>
            <button type="button" class="btn btn-ghost btn-sm" id="ai-btn-test-conn">⚡ Test Active Connection</button>
            <span id="ai-test-result" class="muted" style="font-size:12px"></span>
          </div>
        </form>
      </div>`;
  }

  function renderDataTab() {
    const s = (_st.boot && _st.boot.settings) || {};
    const doms = (_st.boot && _st.boot.domains) || [];
    const nonSens = doms.filter((d) => !d.sensitive);
    const sens = doms.filter((d) => d.sensitive);
    const sensOverride = s.dev_ai_allow_sensitive_access === "true" && s.ai_sensitive_disclaimer_accepted === "true";
    const autoMode = s.dev_ai_auto_commit_mode || "review_all";
    const hardBlocked = (_st.boot && _st.boot.hard_blocked) || [];

    return `
      <div class="card" style="margin-bottom:14px">
        <h3 style="margin:0 0 6px">⚙ Agent Commit Review Mode (Exception Override)</h3>
        <div class="muted" style="font-size:11.5px;margin-bottom:8px">By default, LifeLedger AI works like a careful coding agent — every database write is queued for your review and backed up first.</div>
        <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center">
          <select id="ai-commit-mode-sel" style="min-width:290px">
            <option value="review_all" ${autoMode === "review_all" ? "selected" : ""}>✓ Review All Before Commit (Default Recommended)</option>
            <option value="auto_low_risk" ${autoMode === "auto_low_risk" ? "selected" : ""}>⚠ Dev Override: Auto-Commit Low-Risk Additions</option>
            <option value="auto_all_non_sensitive" ${autoMode === "auto_all_non_sensitive" ? "selected" : ""}>🔥 Dev Override: Auto-Commit All Non-Sensitive Writes</option>
          </select>
          <button type="button" class="btn btn-primary btn-sm" id="ai-btn-save-commit-mode">Save Mode</button>
        </div>
      </div>

      <div class="card" style="margin-bottom:14px">
        <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;margin-bottom:8px">
          <div>
            <h3 style="margin:0">🗂 Non-Sensitive Data Context (All Domains)</h3>
            <div class="muted" style="font-size:11.5px">All non-sensitive domains are enabled by default with keyword + budget trimming so small local models stay accurate.</div>
          </div>
          <div style="display:flex;gap:6px;flex-wrap:wrap">
            <button type="button" class="btn btn-ghost btn-xs" id="ai-btn-dom-all">Select All</button>
            <button type="button" class="btn btn-ghost btn-xs" id="ai-btn-dom-none">Clear</button>
            <button type="button" class="btn btn-ghost btn-xs" id="ai-btn-preview-ctx">👁 Preview Context</button>
          </div>
        </div>
        <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin-bottom:10px;font-size:12px">
          <label>Context Depth:</label>
          <select id="ai-ctx-depth" style="padding:4px 8px;font-size:12px">
            <option value="compact" ${s.ai_context_depth === "compact" ? "selected" : ""}>Compact (12k • Fast / tiny models)</option>
            <option value="balanced" ${(!s.ai_context_depth || s.ai_context_depth === "balanced") ? "selected" : ""}>Balanced (32k • Analytics + records)</option>
            <option value="deep" ${s.ai_context_depth === "deep" ? "selected" : ""}>Deep (72k • Wide history)</option>
            <option value="full" ${s.ai_context_depth === "full" ? "selected" : ""}>Full (160k • Max context)</option>
            <option value="custom" ${s.ai_context_depth === "custom" ? "selected" : ""}>Custom…</option>
          </select>
          <label>Budget (chars):</label>
          <input type="number" id="ai-ctx-budget" min="4000" max="200000" step="1000" value="${esc(s.ai_context_budget_chars || "32000")}" style="width:110px" />
          <span class="muted">~${Math.round(Number(s.ai_context_budget_chars || 32000) / 4)} tokens (includes Data Guide + Live Analytics Digest)</span>
        </div>
        <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(235px,1fr));gap:7px">
          ${nonSens.map((d) => `
            <label class="checkbox-row" style="background:var(--surface-2);border:1px solid var(--border-subtle);border-radius:8px;padding:7px 10px;font-size:12px">
              <input type="checkbox" class="ai-dom-chk" value="${esc(d.key)}" ${d.enabled ? "checked" : ""} />
              <span style="flex:1">${esc(d.label)}</span>
              <span class="muted" style="font-size:10.5px">${d.row_count} rows</span>
            </label>`).join("")}
        </div>
        <div style="margin-top:10px"><button type="button" class="btn btn-primary btn-sm" id="ai-btn-save-domains">💾 Save Context Domains &amp; Budget</button></div>
      </div>

      <div class="card" style="border:1px solid ${sensOverride ? "#ef4444" : "var(--border)"};margin-bottom:14px">
        <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;margin-bottom:8px">
          <div>
            <h3 style="margin:0;color:${sensOverride ? "#f87171" : "inherit"}">🔴 Sensitive Data Domains (${sensOverride ? "DEV OVERRIDE ACTIVE" : "NO AI ACCESS — BLOCKED"})</h3>
            <div class="muted" style="font-size:11.5px">Blocked by default. Turning on the override unlocks only the checkboxes you explicitly tick below (zero-knowledge encrypted blobs remain unreadable).</div>
          </div>
          <button type="button" class="btn ${sensOverride ? "btn-danger" : "btn-ghost"} btn-sm" id="ai-btn-toggle-sens">${sensOverride ? "🔒 Disable Sensitive Override" : "⚠ Enable Dev Sensitive Override"}</button>
        </div>
        <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(235px,1fr));gap:7px;opacity:${sensOverride ? "1" : "0.55"}">
          ${sens.map((d) => `
            <label class="checkbox-row" style="background:rgba(239,68,68,0.08);border:1px solid rgba(239,68,68,0.28);border-radius:8px;padding:7px 10px;font-size:12px">
              <input type="checkbox" class="ai-dom-chk" value="${esc(d.key)}" ${d.enabled ? "checked" : ""} ${sensOverride ? "" : "disabled"} />
              <span style="flex:1">${esc(d.label)}</span>
              <span class="muted" style="font-size:10.5px">${d.row_count} rows</span>
            </label>`).join("")}
        </div>
      </div>

      <div class="card">
        <h3 style="margin:0 0 6px">🚫 Always Hard-Blocked Secrets (Never Accessible Even With Override)</h3>
        <div style="display:flex;flex-wrap:wrap;gap:6px">
          ${hardBlocked.map((h) => `<span class="badge" style="font-size:11px">🔒 ${esc(h)}</span>`).join("")}
        </div>
      </div>`;
  }

  function renderPresetsTab() {
    const presets = (_st.boot && _st.boot.presets) || [];
    const customPresets = (_st.boot && _st.boot.custom_presets) || [];
    const groups = {};
    presets.forEach((p) => {
      const cat = p.category || "General";
      if (!groups[cat]) groups[cat] = [];
      groups[cat].push(p);
    });
    return `
      <div class="card" style="margin-bottom:14px">
        <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px">
          <div>
            <h3 style="margin:0">🎯 One-Click Preset Ideas &amp; Workflows</h3>
            <div class="muted" style="font-size:11.5px">Pick any preset to draft budgets, plan your week, find savings, or propose safe app settings. Every database change still waits in your Review Queue.</div>
          </div>
          <button type="button" class="btn btn-primary btn-sm" id="ai-btn-new-preset">+ Save Custom Preset</button>
        </div>
      </div>
      ${Object.entries(groups).map(([cat, items]) => `
        <div class="card" style="margin-bottom:14px">
          <h4 style="margin:0 0 10px">${esc(cat)}</h4>
          <div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(255px,1fr));gap:10px">
            ${items.map((p) => `
              <div style="background:var(--surface-2);border:1px solid var(--border-subtle);border-radius:10px;padding:11px;display:flex;flex-direction:column;gap:6px">
                <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:6px">
                  <strong style="font-size:13px">${esc(p.icon || "⭐")} ${esc(p.title)}</strong>
                  ${p.custom ? `<button type="button" class="link-btn danger" data-ai-del-preset="${esc(p.key)}" style="font-size:10.5px">Del</button>` : ""}
                </div>
                <div class="muted" style="font-size:11.5px;flex:1">${esc(p.description || "")}</div>
                <div style="display:flex;gap:6px;flex-wrap:wrap">
                  <button type="button" class="btn btn-primary btn-xs" data-ai-run-preset="${esc(p.key)}">Use in Chat →</button>
                  <button type="button" class="btn btn-ghost btn-xs" data-ai-auto-from-preset="${esc(p.key)}">⚡ Make Automation</button>
                </div>
              </div>`).join("")}
          </div>
        </div>`).join("")}
      ${customPresets.length === 0 ? `<div class="muted" style="font-size:11.5px;text-align:center">Tip: click <strong>+ Save Custom Preset</strong> above to keep your own favorite prompts one click away.</div>` : ""}`;
  }

  function renderAutomationsTab() {
    const autos = (_st.boot && _st.boot.automations) || [];
    return `
      <div class="card" style="margin-bottom:14px">
        <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;margin-bottom:10px">
          <div>
            <h3 style="margin:0">⚡ AI Automations &amp; Saved Workflows</h3>
            <div class="muted" style="font-size:11.5px">Save reusable check-ins (weekly budget review, Monday planner, subscription audit). Running one starts a fresh chat and still routes all edits through your Review Queue.</div>
          </div>
          <button type="button" class="btn btn-primary btn-sm" id="ai-btn-new-auto">+ New Automation</button>
        </div>
        ${autos.length ? `
          <div style="display:flex;flex-direction:column;gap:8px">
            ${autos.map((a) => `
              <div style="background:var(--surface-2);border:1px solid var(--border-subtle);border-radius:10px;padding:11px;display:flex;justify-content:space-between;align-items:flex-start;gap:10px;flex-wrap:wrap">
                <div style="flex:1;min-width:220px">
                  <div style="display:flex;gap:6px;align-items:center;flex-wrap:wrap">
                    <strong>${esc(a.name)}</strong>
                    <span class="badge badge-neutral" style="font-size:9.5px">${esc(a.cadence)}</span>
                    ${a.auto_save_note ? `<span class="badge badge-blue" style="font-size:9.5px">Saves Note</span>` : ""}
                  </div>
                  <div class="muted" style="font-size:11.5px;margin-top:3px">${esc(a.prompt.slice(0, 140))}${a.prompt.length > 140 ? "…" : ""}</div>
                  ${a.last_run_at ? `<div class="muted" style="font-size:10.5px;margin-top:4px">Last run: ${esc(a.last_run_at)} ${a.last_summary ? `• ${esc(a.last_summary.slice(0, 90))}` : ""}</div>` : ""}
                </div>
                <div style="display:flex;gap:6px;flex-wrap:wrap">
                  <button type="button" class="btn btn-primary btn-xs" data-ai-run-auto="${a.id}" ${_st.sending ? "disabled" : ""}>▶ Run Now</button>
                  <button type="button" class="btn btn-ghost btn-xs" data-ai-del-auto="${a.id}">Del</button>
                </div>
              </div>`).join("")}
          </div>` : `<div class="muted" style="font-size:12px">No automations saved yet. Click <strong>+ New Automation</strong> or turn any preset into an automation from the <strong>🎯 Presets</strong> tab.</div>`}
      </div>`;
  }

  function renderTuningTab() {
    const s = (_st.boot && _st.boot.settings) || {};
    const uiMode = s.ai_ui_mode === "advanced" ? "advanced" : "basic";
    const styles = (_st.boot && _st.boot.response_styles) || {};
    const curStyle = s.ai_response_style || "balanced";
    const temp = Number(s.ai_temperature || 0.2);
    const maxTok = Number(s.ai_max_tokens || 2048);
    const histLim = Number(s.ai_history_limit || 12);
    const safeKeys = (_st.boot && _st.boot.safe_mutable_settings) || [];

    if (uiMode === "basic") {
      const creativity = temp <= 0.15 ? "strict" : temp <= 0.45 ? "balanced" : "creative";
      const lenLbl = maxTok <= 640 ? "512" : maxTok <= 1280 ? "1024" : maxTok <= 2560 ? "2048" : "4096";
      const memLbl = histLim <= 4 ? "2" : histLim <= 8 ? "6" : histLim <= 16 ? "12" : "24";
      return `
        <div class="card" style="margin-bottom:14px">
          <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;margin-bottom:10px">
            <div>
              <h3 style="margin:0">✨ Personalize Your AI (Plain English)</h3>
              <div class="muted" style="font-size:12px">No AI jargon needed — customize how your assistant talks, remembers, and helps you. Switch to <strong>⚙ Advanced</strong> anytime for exact numbers.</div>
            </div>
          </div>
          <form id="ai-basic-tune-form" style="display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:12px">
            <div class="form-field">
              <label>How should the AI talk?</label>
              <select id="ai-b-style">
                ${Object.entries(styles).map(([k, v]) => `<option value="${esc(k)}" ${curStyle === k ? "selected" : ""}>${esc(v.label)} — ${esc(v.desc)}</option>`).join("")}
              </select>
            </div>
            <div class="form-field">
              <label>Accuracy vs. Creativity</label>
              <select id="ai-b-creativity">
                <option value="strict" ${creativity === "strict" ? "selected" : ""}>Strict &amp; Factual (best for budgets &amp; math)</option>
                <option value="balanced" ${creativity === "balanced" ? "selected" : ""}>Balanced (good for everyday help)</option>
                <option value="creative" ${creativity === "creative" ? "selected" : ""}>Creative (best for brainstorming &amp; routines)</option>
              </select>
            </div>
            <div class="form-field">
              <label>Typical Reply Length</label>
              <select id="ai-b-length">
                <option value="512" ${lenLbl === "512" ? "selected" : ""}>Short (quick takeaway)</option>
                <option value="1024" ${lenLbl === "1024" ? "selected" : ""}>Medium (easy to skim)</option>
                <option value="2048" ${lenLbl === "2048" ? "selected" : ""}>Long (detailed breakdown)</option>
                <option value="4096" ${lenLbl === "4096" ? "selected" : ""}>Very Detailed (full plans)</option>
              </select>
            </div>
            <div class="form-field">
              <label>Chat Memory</label>
              <select id="ai-b-memory">
                <option value="2" ${memLbl === "2" ? "selected" : ""}>Just this message (fastest)</option>
                <option value="6" ${memLbl === "6" ? "selected" : ""}>Short conversation (last 6)</option>
                <option value="12" ${memLbl === "12" ? "selected" : ""}>Normal conversation (last 12)</option>
                <option value="24" ${memLbl === "24" ? "selected" : ""}>Long conversation (last 24)</option>
              </select>
            </div>
            <div class="form-field" style="grid-column:1 / -1">
              <label>Personal Preferences / Rules (optional)</label>
              <textarea id="ai-b-inst" rows="3" placeholder="Example: Always round budgets to the nearest $25. Prefer quick 20-minute meals. Explain tax stuff simply.">${esc(s.ai_custom_instructions || "")}</textarea>
            </div>
            <div style="grid-column:1 / -1;display:flex;gap:10px;align-items:center;flex-wrap:wrap">
              <button type="submit" class="btn btn-primary btn-sm">💾 Save My Preferences</button>
              <span class="muted" style="font-size:11.5px">Safe settings the AI can suggest changes to: <strong>${safeKeys.length}</strong> (always asks before saving).</span>
            </div>
          </form>
        </div>`;
    }

    return `
      <div class="card" style="margin-bottom:14px">
        <h3 style="margin:0 0 6px">🎚 Advanced Model Parameters &amp; System Instructions</h3>
        <div class="muted" style="font-size:11.5px;margin-bottom:12px">Full numeric control forwarded to Ollama, OpenAI-Compatible, Anthropic, and Gemini APIs where supported.</div>
        <form id="ai-adv-tune-form" style="display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:12px">
          <div class="form-field">
            <label>Response Style Preset</label>
            <select id="ai-a-style">
              ${Object.entries(styles).map(([k, v]) => `<option value="${esc(k)}" ${curStyle === k ? "selected" : ""}>${esc(v.label)}</option>`).join("")}
            </select>
          </div>
          <div class="form-field"><label>Temperature (0.0–1.5)</label><input type="number" id="ai-a-temp" min="0" max="1.5" step="0.05" value="${esc(s.ai_temperature || "0.2")}" /></div>
          <div class="form-field"><label>Top-P (0.1–1.0)</label><input type="number" id="ai-a-topp" min="0.1" max="1" step="0.05" value="${esc(s.ai_top_p || "0.9")}" /></div>
          <div class="form-field"><label>Max Output Tokens</label><input type="number" id="ai-a-maxtok" min="128" max="8192" step="128" value="${esc(s.ai_max_tokens || "2048")}" /></div>
          <div class="form-field"><label>Ollama Context (` + "`num_ctx`" + `)</label><input type="number" id="ai-a-ctx" min="1024" max="32768" step="1024" value="${esc(s.ai_num_ctx || "8192")}" /></div>
          <div class="form-field"><label>Repeat Penalty (0.9–1.5)</label><input type="number" id="ai-a-rep" min="0.9" max="1.5" step="0.05" value="${esc(s.ai_repeat_penalty || "1.1")}" /></div>
          <div class="form-field">
            <label>Ollama Keep-Alive</label>
            <select id="ai-a-keep">
              ${[["0", "0 (unload immediately)"], ["5m", "5m (default)"], ["15m", "15m"], ["30m", "30m"], ["1h", "1h"]].map(([v, l]) => `<option value="${v}" ${(s.ai_keep_alive || "5m") === v ? "selected" : ""}>${l}</option>`).join("")}
            </select>
          </div>
          <div class="form-field"><label>History Messages (2–40)</label><input type="number" id="ai-a-hist" min="2" max="40" step="1" value="${esc(s.ai_history_limit || "12")}" /></div>
          <div class="form-field"><label>Timeout (30–240s)</label><input type="number" id="ai-a-timeout" min="30" max="240" step="10" value="${esc(s.ai_timeout_sec || "90")}" /></div>
          <div class="form-field" style="grid-column:1 / -1">
            <label>Custom System Prompt Addendum (max 1200 chars)</label>
            <textarea id="ai-a-inst" rows="4" placeholder="Add persistent domain rules, formatting preferences, or tone instructions…">${esc(s.ai_custom_instructions || "")}</textarea>
          </div>
          <div style="grid-column:1 / -1;display:flex;gap:8px;align-items:center;flex-wrap:wrap">
            <button type="submit" class="btn btn-primary btn-sm">💾 Save Advanced Parameters</button>
          </div>
        </form>
      </div>
      <div class="card">
        <h4 style="margin:0 0 6px">⚙ Safe Settings the AI May Propose Updating (${safeKeys.length})</h4>
        <div class="muted" style="font-size:11.5px;margin-bottom:8px">Auth, encryption, sync tokens, API keys, and sensitive-data overrides are always hard-blocked.</div>
        <div style="display:flex;flex-wrap:wrap;gap:6px">${safeKeys.map((k) => `<span class="badge badge-neutral" style="font-size:10.5px"><code>${esc(k)}</code></span>`).join("")}</div>
      </div>`;
  }

  function renderBackupsTab() {
    const logs = (_st.boot && _st.boot.action_log) || [];
    const bkps = (_st.boot && _st.boot.ai_backups) || [];
    const s = (_st.boot && _st.boot.settings) || {};
    const telOn = s.ai_show_telemetry === "true";
    const recentTel = (_st.runtime && _st.runtime.recent_telemetry) || [];
    return `
      ${telOn ? `
      <div class="card" style="margin-bottom:14px">
        <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;margin-bottom:8px">
          <div>
            <h3 style="margin:0">📊 Recent AI Telemetry (${recentTel.length})</h3>
            <div class="muted" style="font-size:11.5px">In-memory metrics only (zero prompts, zero secrets, zero payloads).</div>
          </div>
          <button type="button" class="btn btn-ghost btn-xs" id="ai-btn-refresh-rt-tab">↻ Refresh</button>
        </div>
        ${recentTel.length ? `
          <div style="overflow-x:auto"><table style="width:100%;border-collapse:collapse;font-size:11.5px">
            <thead><tr style="border-bottom:1px solid var(--border);text-align:left">
              <th style="padding:6px">Time</th><th style="padding:6px">Model</th><th style="padding:6px">Latency</th><th style="padding:6px">Load</th><th style="padding:6px">Speed</th><th style="padding:6px">Tokens (in→out)</th><th style="padding:6px">Context</th><th style="padding:6px">Think</th>
            </tr></thead>
            <tbody>
              ${recentTel.map((t) => `<tr style="border-bottom:1px solid var(--border-subtle)">
                <td style="padding:6px;white-space:nowrap">${esc(t.timestamp || "—")}</td>
                <td style="padding:6px"><code>${esc(t.model || "")}</code></td>
                <td style="padding:6px">${t.latency_ms ? `${(t.latency_ms / 1000).toFixed(2)}s` : "—"}</td>
                <td style="padding:6px">${t.load_duration_ms ? `${t.load_duration_ms}ms` : "—"}</td>
                <td style="padding:6px">${t.tokens_per_sec ? `${t.tokens_per_sec} tok/s` : "—"}</td>
                <td style="padding:6px">${t.prompt_tokens || 0} → ${t.completion_tokens || 0}</td>
                <td style="padding:6px">~${t.context_est_tokens || 0} (${t.context_domains || 0}d)</td>
                <td style="padding:6px">${t.thinking_chars ? `${t.thinking_chars}ch` : "—"}</td>
              </tr>`).join("")}
            </tbody>
          </table></div>` : `<div class="muted" style="font-size:12px">No calls recorded yet this session. Send a message with Telemetry ON to capture metrics.</div>`}
      </div>` : ""}
      <div class="card" style="margin-bottom:14px">
        <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;margin-bottom:10px">
          <div>
            <h3 style="margin:0">💾 Pre-AI Safety Backups</h3>
            <div class="muted" style="font-size:11.5px">LifeLedger automatically saves a full JSON backup to <code>data/backups/</code> before every AI commit batch.</div>
          </div>
          <button type="button" class="btn btn-primary btn-sm" id="ai-btn-bkp-create">+ Create Pre-AI Backup</button>
        </div>
        ${bkps.length ? `
          <div style="display:flex;flex-direction:column;gap:6px">
            ${bkps.map((b) => `
              <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;background:var(--surface-2);border-radius:8px;padding:8px 11px;font-size:12px">
                <div><code>${esc(b.filename)}</code> <span class="muted">• ${esc(b.created_at)} • ${b.size_kb} KB</span></div>
                <button type="button" class="btn btn-ghost btn-xs" data-ai-restore-bkp="${esc(b.filename)}">⏮ Restore Snapshot</button>
              </div>`).join("")}
          </div>` : `<div class="muted" style="font-size:12px">No pre-AI snapshots yet — one will be created automatically before your first approved AI commit.</div>`}
      </div>

      <div class="card">
        <h3 style="margin:0 0 8px">📜 AI Action Audit Log (${logs.length})</h3>
        ${logs.length ? `
          <div style="overflow-x:auto">
            <table style="width:100%;border-collapse:collapse;font-size:11.5px">
              <thead><tr style="border-bottom:1px solid var(--border);text-align:left">
                <th style="padding:6px">When</th><th style="padding:6px">Action</th><th style="padding:6px">Mode</th><th style="padding:6px">Status</th><th style="padding:6px">Backup</th><th style="padding:6px">Controls</th>
              </tr></thead>
              <tbody>
                ${logs.map((l) => `
                  <tr style="border-bottom:1px solid var(--border-subtle)">
                    <td style="padding:6px;white-space:nowrap">${esc(l.created_at)}</td>
                    <td style="padding:6px"><strong>${esc(l.summary)}</strong><div class="muted"><code>${esc(l.action_type)}</code> → <code>${esc(l.target_table)}</code></div>${l.error_msg ? `<div class="neg">${esc(l.error_msg)}</div>` : ""}</td>
                    <td style="padding:6px"><span class="badge ${l.committed_by === "dev_auto_override" ? "badge-yellow" : "badge-green"}" style="font-size:9.5px">${esc(l.committed_by)}</span></td>
                    <td style="padding:6px">${esc(l.status)}</td>
                    <td style="padding:6px"><code>${esc(l.backup_filename || "—")}</code></td>
                    <td style="padding:6px;white-space:nowrap">
                      <button type="button" class="btn btn-ghost btn-xs" data-ai-log-diff="${l.id}">Diff</button>
                      ${l.status === "committed" ? `<button type="button" class="btn btn-ghost btn-xs" data-ai-log-undo="${l.id}">↩ Undo</button>` : ""}
                    </td>
                  </tr>`).join("")}
              </tbody>
            </table>
          </div>` : `<div class="muted" style="font-size:12px">No AI commits recorded yet.</div>`}
      </div>`;
  }

  function repaint(container) {
    if (!container) return;
    let body = "";
    if (_st.tab === "chat") body = renderChatTab();
    else if (_st.tab === "presets") body = renderPresetsTab();
    else if (_st.tab === "automations") body = renderAutomationsTab();
    else if (_st.tab === "tuning") body = renderTuningTab();
    else if (_st.tab === "hardware") body = renderHardwareTab();
    else if (_st.tab === "setup") body = renderSetupTab();
    else if (_st.tab === "data") body = renderDataTab();
    else body = renderBackupsTab();
    container.innerHTML = `<div id="ll-ai-root">${renderHeader()}${body}</div>`;
    bindEvents(container);
    const sc = document.getElementById("ai-msg-scroll");
    if (sc && _st.tab === "chat") sc.scrollTop = sc.scrollHeight;
  }

  function bindEvents(container) {
    const { api, toast, openModal, closeModal, state, refreshSettings } = _st.ctx;

    const syncLocalSettings = (newS) => {
      if (state && state.meta && state.meta.settings && newS) {
        Object.assign(state.meta.settings, newS);
        if (refreshSettings) refreshSettings();
      }
    };

    container.querySelectorAll("[data-ai-tab]").forEach((btn) => {
      btn.onclick = async () => {
        _st.tab = btn.dataset.aiTab;
        if (_st.tab === "hardware" && !_st.hw) { await refreshHardware(); if (!_st.ollama) await refreshOllama(); }
        if (_st.tab === "setup" && !_st.ollama) await refreshOllama();
        if (_st.tab === "backups") await refreshBootstrap();
        repaint(container);
      };
    });

    const discBtn = document.getElementById("ai-btn-accept-disclaimer");
    if (discBtn) {
      discBtn.onclick = async () => {
        const res = await api("/api/ai/config", { method: "POST", body: JSON.stringify({ ai_disclaimer_accepted: true }) });
        _st.boot.settings = res.settings;
        syncLocalSettings(res.settings);
        toast("AI Disclaimer accepted.");
        repaint(container);
      };
    }
    const showDisc = document.getElementById("ai-btn-show-disclaimer");
    if (showDisc && openModal) {
      showDisc.onclick = () => openModal("LifeLedger AI Disclaimer & Safety", `
        <div style="font-size:13px;line-height:1.55">
          <p><strong>Experimental Desktop Module:</strong> Loaded on demand only because you opted in under Developer Mode.</p>
          <p><strong>Accuracy:</strong> LLMs can hallucinate. Not financial, tax, legal, or medical advice.</p>
          <p><strong>Privacy:</strong> Local Ollama keeps all data on this PC. Cloud APIs transmit enabled context to that vendor.</p>
          <p><strong>Sensitive Data:</strong> Passwords, Vault, File Cabinet, Mail, Cycle/Intimacy, and Anger logs stay blocked by default. Auth/crypto/API keys are <em>always</em> hard-blocked.</p>
          <p><strong>Backups:</strong> A full JSON backup is saved before every committed AI batch.</p>
        </div>`);
    }
    container.querySelectorAll("[data-ai-ui-mode]").forEach((b) => {
      b.onclick = async () => {
        const res = await api("/api/ai/config", { method: "POST", body: JSON.stringify({ ai_ui_mode: b.dataset.aiUiMode }) });
        _st.boot.settings = res.settings;
        syncLocalSettings(res.settings);
        repaint(container);
      };
    });
    container.querySelectorAll("[data-ai-run-preset]").forEach((b) => {
      b.onclick = async () => {
        const p = ((_st.boot && _st.boot.presets) || []).find((x) => x.key === b.dataset.aiRunPreset);
        if (!p) return;
        _st.tab = "chat";
        await openConversation(null);
        repaint(container);
        const inp = document.getElementById("ai-prompt-input");
        if (inp) { inp.value = p.prompt; inp.focus(); }
      };
    });
    container.querySelectorAll("[data-ai-auto-from-preset]").forEach((b) => {
      b.onclick = async () => {
        const p = ((_st.boot && _st.boot.presets) || []).find((x) => x.key === b.dataset.aiAutoFromPreset);
        if (!p) return;
        await api("/api/ai/automations", { method: "POST", body: JSON.stringify({ name: p.title, prompt: p.prompt, preset_key: p.key, cadence: "weekly", auto_save_note: false }) });
        await refreshBootstrap();
        _st.tab = "automations";
        toast(`Saved "${p.title}" as an automation ✓`);
        repaint(container);
      };
    });
    const newPresetBtn = document.getElementById("ai-btn-new-preset");
    if (newPresetBtn && openModal) {
      newPresetBtn.onclick = () => {
        openModal("Save Custom AI Preset", `
          <form id="ai-cp-form" style="display:flex;flex-direction:column;gap:10px">
            <input type="text" id="ai-cp-title" placeholder="Preset title (e.g. Monthly Rent Check)" required />
            <input type="text" id="ai-cp-desc" placeholder="Short description (optional)" />
            <textarea id="ai-cp-prompt" rows="4" placeholder="What should the AI do?" required></textarea>
            <button type="submit" class="btn btn-primary btn-sm">💾 Save Preset</button>
          </form>`);
        setTimeout(() => {
          const f = document.getElementById("ai-cp-form");
          if (f) f.onsubmit = async (ev) => {
            ev.preventDefault();
            const cur = ((_st.boot && _st.boot.custom_presets) || []).slice();
            cur.push({ key: `custom_${Date.now()}`, category: "My Custom Presets", icon: "⭐", title: document.getElementById("ai-cp-title").value.trim(), description: document.getElementById("ai-cp-desc").value.trim(), prompt: document.getElementById("ai-cp-prompt").value.trim(), custom: true });
            await api("/api/ai/config", { method: "POST", body: JSON.stringify({ ai_custom_presets_json: cur }) });
            if (closeModal) closeModal();
            await refreshBootstrap();
            toast("Custom preset saved ✓");
            repaint(container);
          };
        }, 10);
      };
    }
    container.querySelectorAll("[data-ai-del-preset]").forEach((b) => {
      b.onclick = async () => {
        const cur = ((_st.boot && _st.boot.custom_presets) || []).filter((x) => x.key !== b.dataset.aiDelPreset);
        await api("/api/ai/config", { method: "POST", body: JSON.stringify({ ai_custom_presets_json: cur }) });
        await refreshBootstrap();
        repaint(container);
      };
    });
    const newAutoBtn = document.getElementById("ai-btn-new-auto");
    if (newAutoBtn && openModal) {
      newAutoBtn.onclick = () => {
        openModal("New AI Automation", `
          <form id="ai-auto-form" style="display:flex;flex-direction:column;gap:10px">
            <input type="text" id="ai-au-name" placeholder="Name (e.g. Sunday Budget Review)" required />
            <select id="ai-au-cadence">
              <option value="manual">Manual (Run anytime)</option>
              <option value="daily">Daily label</option>
              <option value="weekly" selected>Weekly label</option>
              <option value="monthly">Monthly label</option>
            </select>
            <textarea id="ai-au-prompt" rows="4" placeholder="Prompt to run…" required></textarea>
            <label class="checkbox-row" style="font-size:12px"><input type="checkbox" id="ai-au-note" /> Also save response as a Note in LifeLedger</label>
            <button type="submit" class="btn btn-primary btn-sm">💾 Save Automation</button>
          </form>`);
        setTimeout(() => {
          const f = document.getElementById("ai-auto-form");
          if (f) f.onsubmit = async (ev) => {
            ev.preventDefault();
            await api("/api/ai/automations", { method: "POST", body: JSON.stringify({ name: document.getElementById("ai-au-name").value.trim(), cadence: document.getElementById("ai-au-cadence").value, prompt: document.getElementById("ai-au-prompt").value.trim(), auto_save_note: document.getElementById("ai-au-note").checked }) });
            if (closeModal) closeModal();
            await refreshBootstrap();
            toast("Automation saved ✓");
            repaint(container);
          };
        }, 10);
      };
    }
    container.querySelectorAll("[data-ai-run-auto]").forEach((b) => {
      b.onclick = async () => {
        const id = Number(b.dataset.aiRunAuto);
        _st.sending = true;
        _st.sendStartedAt = Date.now();
        _st.tab = "chat";
        repaint(container);
        startRuntimePolling(container, true);
        try {
          const r = await api(`/api/ai/automations/${id}/run`, { method: "POST", body: "{}" });
          _st.activeConvId = r.conversation_id;
          await refreshBootstrap();
          await openConversation(r.conversation_id);
          toast(`Automation finished${r.saved_note_id ? " & saved Note" : ""}!`);
        } catch (err) { toast(err.message || String(err), true); }
        finally { _st.sending = false; _st.sendStartedAt = 0; await refreshRuntimeStatus(); repaint(container); startRuntimePolling(container, false); }
      };
    });
    container.querySelectorAll("[data-ai-del-auto]").forEach((b) => {
      b.onclick = async () => {
        if (!confirm("Delete this automation?")) return;
        await api(`/api/ai/automations/${b.dataset.aiDelAuto}/delete`, { method: "POST", body: "{}" });
        await refreshBootstrap();
        repaint(container);
      };
    });
    const bTune = document.getElementById("ai-basic-tune-form");
    if (bTune) bTune.onsubmit = async (ev) => {
      ev.preventDefault();
      const cr = document.getElementById("ai-b-creativity").value;
      const tempMap = { strict: "0.1", balanced: "0.25", creative: "0.7" };
      const res = await api("/api/ai/config", {
        method: "POST",
        body: JSON.stringify({
          ai_response_style: document.getElementById("ai-b-style").value,
          ai_temperature: tempMap[cr] || "0.25",
          ai_max_tokens: Number(document.getElementById("ai-b-length").value || 2048),
          ai_history_limit: Number(document.getElementById("ai-b-memory").value || 12),
          ai_custom_instructions: document.getElementById("ai-b-inst").value,
        }),
      });
      _st.boot.settings = res.settings;
      syncLocalSettings(res.settings);
      toast("AI preferences saved ✓");
      repaint(container);
    };
    const aTune = document.getElementById("ai-adv-tune-form");
    if (aTune) aTune.onsubmit = async (ev) => {
      ev.preventDefault();
      const res = await api("/api/ai/config", {
        method: "POST",
        body: JSON.stringify({
          ai_response_style: document.getElementById("ai-a-style").value,
          ai_temperature: Number(document.getElementById("ai-a-temp").value || 0.2),
          ai_top_p: Number(document.getElementById("ai-a-topp").value || 0.9),
          ai_max_tokens: Number(document.getElementById("ai-a-maxtok").value || 2048),
          ai_num_ctx: Number(document.getElementById("ai-a-ctx").value || 8192),
          ai_repeat_penalty: Number(document.getElementById("ai-a-rep").value || 1.1),
          ai_keep_alive: document.getElementById("ai-a-keep").value || "5m",
          ai_history_limit: Number(document.getElementById("ai-a-hist").value || 12),
          ai_timeout_sec: Number(document.getElementById("ai-a-timeout").value || 90),
          ai_custom_instructions: document.getElementById("ai-a-inst").value,
        }),
      });
      _st.boot.settings = res.settings;
      syncLocalSettings(res.settings);
      toast("Advanced AI parameters saved ✓");
      repaint(container);
    };
    const chkThink = document.getElementById("ai-chk-show-thinking");
    if (chkThink) chkThink.onchange = async () => {
      const res = await api("/api/ai/config", { method: "POST", body: JSON.stringify({ ai_show_thinking: chkThink.checked }) });
      _st.boot.settings = res.settings;
      syncLocalSettings(res.settings);
      repaint(container);
    };
    const chkTel = document.getElementById("ai-chk-show-telemetry");
    if (chkTel) chkTel.onchange = async () => {
      const res = await api("/api/ai/config", { method: "POST", body: JSON.stringify({ ai_show_telemetry: chkTel.checked }) });
      _st.boot.settings = res.settings;
      syncLocalSettings(res.settings);
      if (chkTel.checked) await refreshRuntimeStatus();
      toast(chkTel.checked ? "Additional AI telemetry enabled." : "Additional AI telemetry hidden.");
      repaint(container);
    };
    const refRt = document.getElementById("ai-btn-refresh-rt");
    if (refRt) refRt.onclick = async () => { await refreshRuntimeStatus(); repaint(container); };
    const refRtTab = document.getElementById("ai-btn-refresh-rt-tab");
    if (refRtTab) refRtTab.onclick = async () => { await refreshRuntimeStatus(); repaint(container); };
    container.querySelectorAll("[data-ai-unload-model]").forEach((b) => {
      b.onclick = async () => {
        const mdl = b.dataset.aiUnloadModel;
        const r = await api("/api/ai/ollama/unload", { method: "POST", body: JSON.stringify({ model: mdl }) });
        toast(r.message || r.error || "Done.", !r.ok);
        await refreshRuntimeStatus();
        repaint(container);
      };
    });
    const qb = document.getElementById("ai-btn-quick-backup");
    if (qb) qb.onclick = async () => {
      const r = await api("/api/ai/backup/now", { method: "POST", body: JSON.stringify({}) });
      toast(r.filename ? `Backup saved: ${r.filename}` : "Backup created.");
      await refreshBootstrap();
      repaint(container);
    };

    // --- Chat & Review ---
    const newChat = document.getElementById("ai-btn-new-chat");
    if (newChat) newChat.onclick = async () => { await openConversation(null); repaint(container); };
    container.querySelectorAll("[data-ai-open-conv]").forEach((b) => {
      b.onclick = async () => { await openConversation(Number(b.dataset.aiOpenConv)); repaint(container); };
    });
    container.querySelectorAll("[data-ai-del-conv]").forEach((b) => {
      b.onclick = async () => {
        const id = Number(b.dataset.aiDelConv);
        await api(`/api/ai/conversations/${id}/delete`, { method: "POST", body: JSON.stringify({}) });
        if (_st.activeConvId === id) await openConversation(null);
        await refreshBootstrap();
        repaint(container);
      };
    });
    container.querySelectorAll("[data-ai-quick-prompt]").forEach((b) => {
      b.onclick = () => {
        const inp = document.getElementById("ai-prompt-input");
        if (inp && !inp.disabled) { inp.value = b.dataset.aiQuickPrompt; inp.focus(); }
      };
    });
    container.querySelectorAll("[data-ai-show-mf]").forEach((b) => {
      b.onclick = () => {
        const msg = _st.messages.find((m) => String(m.id) === String(b.dataset.aiShowMf));
        if (!msg || !openModal) return;
        openModal("Context Manifest Sent to AI", `<pre style="font-size:11.5px;max-height:420px;overflow:auto;background:var(--surface-2);padding:10px;border-radius:8px">${esc(JSON.stringify(msg.context_manifest || {}, null, 2))}</pre>`);
      };
    });
    const chatForm = document.getElementById("ai-chat-form");
    const promptInp = document.getElementById("ai-prompt-input");
    if (promptInp && chatForm) {
      promptInp.onkeydown = (ev) => {
        if (ev.key === "Enter" && !ev.shiftKey) { ev.preventDefault(); chatForm.requestSubmit(); }
      };
    }
    if (chatForm) {
      chatForm.onsubmit = async (ev) => {
        ev.preventDefault();
        const txt = ((document.getElementById("ai-prompt-input") || {}).value || "").trim();
        if (!txt || _st.sending) return;
        _st.sending = true;
        _st.sendStartedAt = Date.now();
        _st.messages.push({ id: `tmp-${Date.now()}`, role: "user", content: txt });
        repaint(container);
        startRuntimePolling(container, true);
        try {
          const res = await api("/api/ai/chat", { method: "POST", body: JSON.stringify({ conversation_id: _st.activeConvId, prompt: txt }) });
          _st.activeConvId = res.conversation_id;
          await refreshBootstrap();
          await openConversation(res.conversation_id);
          await refreshRuntimeStatus();
          if ((res.proposed_actions || []).length) toast(`${res.proposed_actions.length} AI action(s) processed — review below.`);
        } catch (err) {
          toast(err.message || String(err), true);
        } finally {
          _st.sending = false;
          _st.sendStartedAt = 0;
          await refreshRuntimeStatus();
          repaint(container);
          startRuntimePolling(container, false);
        }
      };
    }

    container.querySelectorAll("[data-ai-act-approve]").forEach((b) => {
      b.onclick = async () => {
        const id = Number(b.dataset.aiActApprove);
        try {
          const r = await api(`/api/ai/actions/${id}/approve`, { method: "POST", body: JSON.stringify({}) });
          toast(r.ok ? `Committed! Backup: ${r.backup_filename}` : (r.failed && r.failed[0] ? r.failed[0].error : "Commit failed"), !r.ok);
        } catch (err) { toast(err.message, true); }
        await refreshBootstrap();
        if (_st.activeConvId) await openConversation(_st.activeConvId);
        repaint(container);
      };
    });
    container.querySelectorAll("[data-ai-act-reject]").forEach((b) => {
      b.onclick = async () => {
        const id = Number(b.dataset.aiActReject);
        const reason = prompt("Optional rejection reason:", "") ?? null;
        if (reason === null) return;
        await api(`/api/ai/actions/${id}/reject`, { method: "POST", body: JSON.stringify({ reason }) });
        toast("Action rejected.");
        await refreshBootstrap();
        if (_st.activeConvId) await openConversation(_st.activeConvId);
        repaint(container);
      };
    });
    container.querySelectorAll("[data-ai-act-edit]").forEach((b) => {
      b.onclick = () => {
        const id = Number(b.dataset.aiActEdit);
        const act = ((_st.boot.pending_actions || []).find((x) => x.id === id)) || _st.convActions.find((x) => x.id === id);
        if (!act || !openModal) return;
        openModal(`Edit Action #${id} (${act.action_type})`, `
          <form id="ai-act-edit-form" style="display:flex;flex-direction:column;gap:10px">
            <div class="muted" style="font-size:12px">${esc(act.summary)}</div>
            <textarea id="ai-act-edit-json" rows="10" style="font-family:monospace;font-size:12px">${esc(fmtJson(act.payload_json))}</textarea>
            <div style="display:flex;justify-content:flex-end;gap:8px">
              <button type="submit" class="btn btn-primary btn-sm">Save Payload</button>
            </div>
          </form>`);
        setTimeout(() => {
          const ef = document.getElementById("ai-act-edit-form");
          if (ef) ef.onsubmit = async (ev) => {
            ev.preventDefault();
            try {
              const parsed = JSON.parse(document.getElementById("ai-act-edit-json").value || "{}");
              await api(`/api/ai/actions/${id}/edit`, { method: "POST", body: JSON.stringify({ payload: parsed }) });
              if (closeModal) closeModal();
              toast("Action payload updated.");
              await refreshBootstrap();
              if (_st.activeConvId) await openConversation(_st.activeConvId);
              repaint(container);
            } catch (err) { toast(`Invalid JSON: ${err.message}`, true); }
          };
        }, 10);
      };
    });
    const appLow = document.getElementById("ai-btn-approve-low");
    if (appLow) appLow.onclick = async () => {
      const ids = (_st.boot.pending_actions || []).filter((a) => a.risk_level === "low" && !a.is_sensitive).map((a) => a.id);
      if (!ids.length) return;
      if (!confirm(`Create one full pre-AI backup and commit ${ids.length} low-risk action(s)?`)) return;
      const r = await api("/api/ai/actions/approve-batch", { method: "POST", body: JSON.stringify({ action_ids: ids }) });
      toast(`Committed ${(r.committed || []).length}, failed ${(r.failed || []).length}. Backup: ${r.backup_filename}`);
      await refreshBootstrap();
      if (_st.activeConvId) await openConversation(_st.activeConvId);
      repaint(container);
    };
    const rejAll = document.getElementById("ai-btn-reject-all");
    if (rejAll) rejAll.onclick = async () => {
      if (!confirm("Reject all pending AI actions?")) return;
      await api("/api/ai/actions/reject-all", { method: "POST", body: JSON.stringify({}) });
      await refreshBootstrap();
      if (_st.activeConvId) await openConversation(_st.activeConvId);
      repaint(container);
    };

    // --- Hardware & Calculator ---
    const rescan = document.getElementById("ai-btn-rescan-hw");
    if (rescan) rescan.onclick = async () => { await refreshHardware(); repaint(container); toast("Hardware re-detected."); };
    const calcForm = document.getElementById("ai-hw-calc-form");
    if (calcForm) calcForm.onsubmit = async (ev) => {
      ev.preventDefault();
      _st.calc = await api("/api/ai/hardware/calc", {
        method: "POST",
        body: JSON.stringify({
          ram_gb: Number(document.getElementById("ai-calc-ram").value || 16),
          vram_gb: Number(document.getElementById("ai-calc-vram").value || 0),
          cpu_cores: Number(document.getElementById("ai-calc-cores").value || 8),
          has_gpu: document.getElementById("ai-calc-gpu").checked,
          is_apple_silicon: document.getElementById("ai-calc-apple").checked,
          use_case: document.getElementById("ai-calc-use").value || "balanced",
        }),
      });
      repaint(container);
    };
    container.querySelectorAll("[data-ai-copy]").forEach((b) => {
      b.onclick = async () => {
        try { await navigator.clipboard.writeText(b.dataset.aiCopy); toast(`Copied: ${b.dataset.aiCopy}`); }
        catch { toast(b.dataset.aiCopy); }
      };
    });
    container.querySelectorAll("[data-ai-use-ollama-model]").forEach((b) => {
      b.onclick = async () => {
        const mdl = b.dataset.aiUseOllamaModel;
        const r = await api("/api/ai/config", { method: "POST", body: JSON.stringify({ ai_active_provider: "ollama", ai_ollama_model: mdl }) });
        _st.boot.settings = r.settings;
        syncLocalSettings(r.settings);
        toast(`Active Ollama model set to ${mdl} ✓`);
        repaint(container);
      };
    });
    const doPull = async (tag) => {
      if (!tag) return;
      const r = await api("/api/ai/ollama/pull", { method: "POST", body: JSON.stringify({ model: tag }) });
      if (r.ok) { toast(`Started pulling ${tag}…`); await refreshOllama(); repaint(container); startOllamaPolling(container); }
      else toast(r.error || "Pull failed.", true);
    };
    container.querySelectorAll("[data-ai-pull-model]").forEach((b) => { b.onclick = () => doPull(b.dataset.aiPullModel); });
    const pullCust = document.getElementById("ai-btn-pull-custom");
    if (pullCust) pullCust.onclick = () => doPull((document.getElementById("ai-pull-custom-inp") || {}).value);

    // --- Setup & Providers ---
    const refOl = document.getElementById("ai-btn-refresh-ollama");
    if (refOl) refOl.onclick = async () => { await refreshOllama(); repaint(container); };
    const instOl = document.getElementById("ai-btn-install-ollama");
    if (instOl) instOl.onclick = async () => {
      const prev = await api("/api/ai/ollama/install", { method: "POST", body: JSON.stringify({ confirmed: false }) });
      const plan = prev.plan || {};
      if (!plan.can_auto_install) { toast(plan.note || "Use official installer link.", true); return; }
      if (!confirm(`Install Ollama using:\n\n${plan.command}\n\n${plan.note}\n\nProceed?`)) return;
      const r = await api("/api/ai/ollama/install", { method: "POST", body: JSON.stringify({ confirmed: true }) });
      if (r.ok) { toast("Installing Ollama in background…"); await refreshOllama(); repaint(container); startOllamaPolling(container); }
      else toast(r.error || "Install failed.", true);
    };
    const startOl = document.getElementById("ai-btn-start-ollama");
    if (startOl) startOl.onclick = async () => {
      const r = await api("/api/ai/ollama/start", { method: "POST", body: JSON.stringify({}) });
      toast(r.message || r.error || "Done.", !r.ok);
      await refreshOllama();
      repaint(container);
    };
    container.querySelectorAll("[data-ai-clear-key]").forEach((b) => {
      b.onclick = async () => {
        const k = b.dataset.aiClearKey;
        const r = await api("/api/ai/config", { method: "POST", body: JSON.stringify({ keys: { [`clear_${k}`]: true } }) });
        _st.boot.keys = r.keys;
        toast(`Cleared ${k}.`);
        repaint(container);
      };
    });
    const provForm = document.getElementById("ai-provider-form");
    if (provForm) provForm.onsubmit = async (ev) => {
      ev.preventDefault();
      try {
        const keysPayload = {};
        const okv = document.getElementById("ai-ol-key").value.trim();
        const oav = document.getElementById("ai-oa-key").value.trim();
        const anv = document.getElementById("ai-an-key").value.trim();
        const gmv = document.getElementById("ai-gm-key").value.trim();
        if (okv) keysPayload.ollama_api_key = okv;
        if (oav) keysPayload.openai_api_key = oav;
        if (anv) keysPayload.anthropic_api_key = anv;
        if (gmv) keysPayload.gemini_api_key = gmv;
        const res = await api("/api/ai/config", {
          method: "POST",
          body: JSON.stringify({
            ai_active_provider: document.getElementById("ai-prov-active").value,
            ai_ollama_url: document.getElementById("ai-ol-url").value.trim(),
            ai_ollama_model: document.getElementById("ai-ol-model").value.trim(),
            ai_openai_base_url: document.getElementById("ai-oa-url").value.trim(),
            ai_openai_model: document.getElementById("ai-oa-model").value.trim(),
            ai_anthropic_model: document.getElementById("ai-an-model").value.trim(),
            ai_gemini_model: document.getElementById("ai-gm-model").value.trim(),
            keys: keysPayload,
          }),
        });
        _st.boot.settings = res.settings;
        _st.boot.keys = res.keys;
        syncLocalSettings(res.settings);
        toast("Provider settings & local-only keys saved ✓");
        repaint(container);
      } catch (err) { toast(err.message, true); }
    };
    const testBtn = document.getElementById("ai-btn-test-conn");
    if (testBtn) testBtn.onclick = async () => {
      const out = document.getElementById("ai-test-result");
      if (out) out.textContent = "Testing…";
      try {
        const r = await api("/api/ai/test", { method: "POST", body: JSON.stringify({}) });
        if (out) out.textContent = r.ok ? `✓ Connected (${r.provider} / ${r.model} • ${r.latency_ms}ms): ${r.reply}` : `✕ ${r.error}`;
      } catch (err) { if (out) out.textContent = `✕ ${err.message}`; }
    };

    // --- Data Access & Safety ---
    const saveMode = document.getElementById("ai-btn-save-commit-mode");
    if (saveMode) saveMode.onclick = async () => {
      const mv = document.getElementById("ai-commit-mode-sel").value;
      if (mv !== "review_all") {
        const ok = confirm(`Enable Dev Exception Override "${mv}"?\n\nMatching AI writes will commit automatically after taking a pre-AI backup (logged in Audit Log for 1-click Undo).`);
        if (!ok) return;
      }
      const res = await api("/api/ai/config", { method: "POST", body: JSON.stringify({ dev_ai_auto_commit_mode: mv }) });
      _st.boot.settings = res.settings;
      syncLocalSettings(res.settings);
      toast(`Commit mode set to ${mv}.`);
      repaint(container);
    };
    const domAll = document.getElementById("ai-btn-dom-all");
    if (domAll) domAll.onclick = () => container.querySelectorAll(".ai-dom-chk:not(:disabled)").forEach((c) => { c.checked = true; });
    const domNone = document.getElementById("ai-btn-dom-none");
    if (domNone) domNone.onclick = () => container.querySelectorAll(".ai-dom-chk:not(:disabled)").forEach((c) => { c.checked = false; });
    const depthSel = document.getElementById("ai-ctx-depth");
    const budgetInp = document.getElementById("ai-ctx-budget");
    if (depthSel && budgetInp) {
      const presetChars = { compact: 12000, balanced: 32000, deep: 72000, full: 160000 };
      depthSel.onchange = () => {
        if (presetChars[depthSel.value]) budgetInp.value = String(presetChars[depthSel.value]);
      };
      budgetInp.oninput = () => {
        const match = Object.entries(presetChars).find(([, v]) => v === Number(budgetInp.value));
        depthSel.value = match ? match[0] : "custom";
      };
    }
    const saveDom = document.getElementById("ai-btn-save-domains");
    if (saveDom) saveDom.onclick = async () => {
      const chosen = Array.from(container.querySelectorAll(".ai-dom-chk:checked")).map((c) => c.value);
      const depth = (document.getElementById("ai-ctx-depth") || {}).value || "balanced";
      const budget = Number((document.getElementById("ai-ctx-budget") || {}).value || 32000);
      await api("/api/ai/config", { method: "POST", body: JSON.stringify({ ai_context_domains_json: chosen, ai_context_depth: depth, ai_context_budget_chars: budget }) });
      await refreshBootstrap();
      toast(`Saved ${chosen.length} context domain(s) (${depth} • ${budget} chars).`);
      repaint(container);
    };
    const prevCtx = document.getElementById("ai-btn-preview-ctx");
    if (prevCtx && openModal) prevCtx.onclick = async () => {
      const r = await api("/api/ai/context-preview", { method: "POST", body: JSON.stringify({ prompt: "summary of finances and tasks" }) });
      openModal("Live AI Context Preview", `
        <div class="muted" style="font-size:12px;margin-bottom:8px">Included: ${(r.manifest.included_domains || []).length} domains • ${r.manifest.char_count} chars (~${r.manifest.est_tokens} tok) • Blocked sensitive: ${(r.manifest.blocked_sensitive_domains || []).length}</div>
        <pre style="font-size:11px;max-height:420px;overflow:auto;background:var(--surface-2);padding:10px;border-radius:8px">${esc(r.preview || "")}</pre>`);
    };
    const toggleSens = document.getElementById("ai-btn-toggle-sens");
    if (toggleSens) toggleSens.onclick = async () => {
      const s = _st.boot.settings || {};
      const currentlyOn = s.dev_ai_allow_sensitive_access === "true" && s.ai_sensitive_disclaimer_accepted === "true";
      if (!currentlyOn) {
        const ok = confirm(
          "🔴 ENABLE SENSITIVE DATA OVERRIDE?\n\n" +
          "This unlocks optional AI access toggles for Mail subjects/snippets, File Cabinet metadata, Encrypted Vault counts/kinds, Cycle/Intimacy logs, and Anger logs.\n" +
          "If using a cloud API, selected sensitive records WILL leave your device!\n" +
          "Auth tokens, crypto salts, Plaid/Teller keys, Mail passwords, and AI API keys stay ALWAYS hard-blocked.\n\nAccept disclaimer and unlock?"
        );
        if (!ok) return;
        await api("/api/ai/config", { method: "POST", body: JSON.stringify({ ai_sensitive_disclaimer_accepted: true, dev_ai_allow_sensitive_access: true }) });
        toast("Sensitive Data Override ENABLED (individual toggles still apply).");
      } else {
        await api("/api/ai/config", { method: "POST", body: JSON.stringify({ dev_ai_allow_sensitive_access: false }) });
        toast("Sensitive Data Override disabled — all sensitive domains blocked.");
      }
      await refreshBootstrap();
      syncLocalSettings(_st.boot.settings);
      repaint(container);
    };

    // --- Backups & Audit Log ---
    const bkpCreate = document.getElementById("ai-btn-bkp-create");
    if (bkpCreate) bkpCreate.onclick = async () => {
      const r = await api("/api/ai/backup/now", { method: "POST", body: JSON.stringify({}) });
      toast(r.filename ? `Saved ${r.filename}` : "Backup created.");
      await refreshBootstrap();
      repaint(container);
    };
    container.querySelectorAll("[data-ai-restore-bkp]").forEach((b) => {
      b.onclick = async () => {
        const fn = b.dataset.aiRestoreBkp;
        if (!confirm(`Restore database from ${fn}?\n\nA safety backup of your current state will be saved first.`)) return;
        try {
          const r = await api("/api/ai/backup/restore", { method: "POST", body: JSON.stringify({ filename: fn }) });
          toast(`Restored from ${r.restored_from}! Safety copy: ${r.safety_backup}`);
          await refreshBootstrap();
          repaint(container);
        } catch (err) { toast(err.message, true); }
      };
    });
    container.querySelectorAll("[data-ai-log-diff]").forEach((b) => {
      b.onclick = () => {
        const l = ((_st.boot.action_log || []).find((x) => String(x.id) === String(b.dataset.aiLogDiff)));
        if (!l || !openModal) return;
        openModal(`Action Log #${l.id} (${l.action_type})`, `
          <div style="display:grid;grid-template-columns:1fr 1fr;gap:10px">
            <div><div class="muted" style="font-size:11px">BEFORE</div><pre style="font-size:11px;max-height:320px;overflow:auto;background:var(--surface-2);padding:8px;border-radius:8px">${esc(fmtJson(l.before_json))}</pre></div>
            <div><div class="muted" style="font-size:11px">AFTER</div><pre style="font-size:11px;max-height:320px;overflow:auto;background:var(--surface-2);padding:8px;border-radius:8px">${esc(fmtJson(l.after_json))}</pre></div>
          </div>`);
      };
    });
    container.querySelectorAll("[data-ai-log-undo]").forEach((b) => {
      b.onclick = async () => {
        const id = Number(b.dataset.aiLogUndo);
        if (!confirm(`Undo logged AI action #${id}? (Saves a pre-undo backup first.)`)) return;
        try {
          await api(`/api/ai/actions/${id}/undo`, { method: "POST", body: JSON.stringify({}) });
          toast(`Action #${id} reverted ✓`);
          await refreshBootstrap();
          repaint(container);
        } catch (err) { toast(err.message, true); }
      };
    });
  }

  async function render(container, ctx) {
    _st.ctx = ctx;
    stopPolling();
    stopRuntimePolling();
    try {
      await refreshBootstrap();
      await refreshRuntimeStatus();
      if (_st.activeConvId) {
        try { await openConversation(_st.activeConvId); } catch { await openConversation(null); }
      }
      repaint(container);
      startRuntimePolling(container, false);
    } catch (err) {
      container.innerHTML = `<div class="card"><h3 class="neg">AI Assistant unavailable</h3><p class="muted">${esc(err.message || String(err))}</p></div>`;
    }
  }

  return { render };
})();
