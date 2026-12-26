/* LifeLedger Zero-Dependency Satellite Map Pin & Tee Picker (Desktop)
 *
 * Uses HTML5 Canvas + standard Web Mercator slippy tiles:
 *   - Satellite: Esri World Imagery (no API key required)
 *   - Street:    OpenStreetMap (fallback toggle)
 * Supports drag-to-pan, scroll-wheel zoom, click-to-drop Tee/Pin markers,
 * live Haversine distance line, Prev/Next hole stepping, place/lat,lng search,
 * and browser GPS centering.
 */
(function (global) {
  "use strict";

  const TILE_SIZE = 256;
  const MIN_ZOOM = 3;
  const MAX_ZOOM = 19;

  function latLngToWorld(lat, lng, z) {
    const clampedLat = Math.max(-85.05112878, Math.min(85.05112878, Number(lat)));
    const scale = TILE_SIZE * Math.pow(2, z);
    const x = ((Number(lng) + 180) / 360) * scale;
    const sinLat = Math.sin((clampedLat * Math.PI) / 180);
    const y = (0.5 - Math.log((1 + sinLat) / (1 - sinLat)) / (4 * Math.PI)) * scale;
    return { x, y };
  }

  function worldToLatLng(wx, wy, z) {
    const scale = TILE_SIZE * Math.pow(2, z);
    const lng = (wx / scale) * 360 - 180;
    const n = Math.PI - (2 * Math.PI * wy) / scale;
    const lat = (180 / Math.PI) * Math.atan(0.5 * (Math.exp(n) - Math.exp(-n)));
    return { lat, lng };
  }

  function haversineMeters(lat1, lng1, lat2, lng2) {
    const R = 6371000;
    const p1 = (lat1 * Math.PI) / 180;
    const p2 = (lat2 * Math.PI) / 180;
    const dp = ((lat2 - lat1) * Math.PI) / 180;
    const dl = ((lng2 - lng1) * Math.PI) / 180;
    const a = Math.sin(dp / 2) ** 2 + Math.cos(p1) * Math.cos(p2) * Math.sin(dl / 2) ** 2;
    return R * 2 * Math.atan2(Math.sqrt(a), Math.sqrt(Math.max(0, 1 - a)));
  }

  function tileUrl(layer, z, tx, ty) {
    if (layer === "street") {
      return `https://tile.openstreetmap.org/${z}/${tx}/${ty}.png`;
    }
    // Esri World Imagery expects /{z}/{y}/{x}
    return `https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/${z}/${ty}/${tx}`;
  }

  function round6(n) {
    return Math.round(Number(n) * 1000000) / 1000000;
  }

  function openMapPicker(opts) {
    const holesCount = Math.max(1, Number(opts.holesCount || 18));
    let holeIdx = Math.max(0, Math.min(holesCount - 1, Number(opts.holeIdx || 0)));
    const distUnit = String(opts.distUnit || "ft").toLowerCase() === "m" ? "m" : "ft";
    const ensureEntry = opts.ensureHolePinEntry;
    const onApply = opts.onApply;
    const toast = opts.toast || function () {};
    const courseName = String(opts.courseName || "Course");

    let layer = "satellite"; // "satellite" | "street"
    let dropMode = opts.startMode === "tee" ? "tee" : "pin"; // "tee" | "pin"
    let center = { lat: 39.8283, lng: -98.5795 };
    let zoom = 4;

    const pickInitialCenter = (idx) => {
      const pe = ensureEntry(idx);
      const pos = (pe.positions && pe.positions[pe.active]) || {};
      if (pe.tee_lat != null && pe.tee_lng != null) {
        center = { lat: Number(pe.tee_lat), lng: Number(pe.tee_lng) };
        zoom = 18;
        return true;
      }
      if (pos.lat != null && pos.lng != null) {
        center = { lat: Number(pos.lat), lng: Number(pos.lng) };
        zoom = 18;
        return true;
      }
      // Fall back to nearest mapped hole on the same course
      for (let k = 0; k < holesCount; k++) {
        const e = ensureEntry(k);
        const p = (e.positions && e.positions[e.active]) || {};
        if (e.tee_lat != null && e.tee_lng != null) {
          center = { lat: Number(e.tee_lat), lng: Number(e.tee_lng) };
          zoom = 17;
          return true;
        }
        if (p.lat != null && p.lng != null) {
          center = { lat: Number(p.lat), lng: Number(p.lng) };
          zoom = 17;
          return true;
        }
      }
      return false;
    };
    const foundLocal = pickInitialCenter(holeIdx);

    // Overlay element (stacked cleanly above existing course modal)
    const old = document.getElementById("ll-dg-map-overlay");
    if (old) old.remove();

    const overlay = document.createElement("div");
    overlay.id = "ll-dg-map-overlay";
    overlay.style.cssText =
      "position:fixed;inset:0;z-index:10050;background:rgba(5,9,18,0.82);backdrop-filter:blur(4px);display:flex;align-items:center;justify-content:center;padding:16px";

    overlay.innerHTML = `
      <div style="width:min(960px,100%);max-height:94vh;background:var(--bg-card,#111827);border:1px solid var(--border,#273244);border-radius:16px;display:flex;flex-direction:column;overflow:hidden;box-shadow:0 24px 70px rgba(0,0,0,0.55)">
        <div style="padding:12px 16px;border-bottom:1px solid var(--border,#273244);display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap">
          <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap">
            <strong style="font-size:15px">🛰 Satellite Pin &amp; Tee Picker</strong>
            <span class="badge badge-neutral" id="llm-hole-badge" style="font-size:11px">Hole ${holeIdx + 1}</span>
            <span class="muted" id="llm-dist-badge" style="font-size:12px"></span>
          </div>
          <div style="display:flex;gap:6px;align-items:center">
            <button type="button" class="btn btn-ghost btn-sm" id="llm-prev">‹ Prev</button>
            <button type="button" class="btn btn-ghost btn-sm" id="llm-next">Next ›</button>
            <button type="button" class="btn btn-ghost btn-sm" id="llm-close">✕</button>
          </div>
        </div>

        <div style="padding:8px 14px;border-bottom:1px solid var(--border-subtle,#1f2937);display:flex;gap:8px;align-items:center;flex-wrap:wrap;background:var(--surface-2,#0f172a)">
          <div style="display:flex;gap:4px">
            <button type="button" class="btn btn-sm" id="llm-mode-tee">🏁 Drop Tee</button>
            <button type="button" class="btn btn-sm" id="llm-mode-pin">🎯 Drop Pin</button>
          </div>
          <div style="display:flex;gap:4px">
            <button type="button" class="btn btn-ghost btn-sm" id="llm-layer-sat">Satellite</button>
            <button type="button" class="btn btn-ghost btn-sm" id="llm-layer-str">Street</button>
          </div>
          <form id="llm-search-form" style="display:flex;gap:5px;flex:1;min-width:190px">
            <input id="llm-search-inp" placeholder="Search park/address or paste lat,lng…" style="flex:1;min-width:120px;padding:4px 8px;font-size:12px;border-radius:8px;border:1px solid var(--border,#334155);background:var(--bg-elevated,#1e293b);color:inherit" value="${foundLocal ? "" : courseName}" />
            <button type="submit" class="btn btn-ghost btn-sm">Go</button>
          </form>
          <button type="button" class="btn btn-ghost btn-sm" id="llm-my-gps" title="Center on your GPS">📡 My GPS</button>
        </div>

        <div style="position:relative;flex:1;min-height:420px;background:#0b1220;overflow:hidden;user-select:none">
          <canvas id="llm-canvas" style="width:100%;height:100%;display:block;cursor:crosshair"></canvas>
          <div style="position:absolute;top:12px;right:12px;display:flex;flex-direction:column;gap:4px">
            <button type="button" class="btn btn-sm" id="llm-zoom-in" style="width:32px;height:32px;padding:0;background:rgba(15,23,42,0.88);border:1px solid rgba(255,255,255,0.2)">+</button>
            <button type="button" class="btn btn-sm" id="llm-zoom-out" style="width:32px;height:32px;padding:0;background:rgba(15,23,42,0.88);border:1px solid rgba(255,255,255,0.2)">−</button>
          </div>
          <div id="llm-status" style="position:absolute;left:12px;bottom:10px;background:rgba(10,15,28,0.8);color:#e2e8f0;padding:4px 10px;border-radius:8px;font-size:11px;pointer-events:none">
            Drag to pan • Scroll to zoom • Click to drop marker
          </div>
          <div id="llm-offline" style="display:none;position:absolute;top:12px;left:12px;background:rgba(120,53,15,0.92);color:#fef3c7;padding:5px 10px;border-radius:8px;font-size:11.5px">
            Map tiles unavailable (offline or blocked) — you can still paste <code>lat,lng</code> above.
          </div>
        </div>

        <div style="padding:10px 16px;border-top:1px solid var(--border,#273244);display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap;font-size:12px">
          <div id="llm-coords" class="muted" style="font-family:var(--mono,monospace);font-size:11.5px"></div>
          <div style="display:flex;gap:8px;align-items:center">
            <button type="button" class="btn btn-ghost btn-sm" id="llm-clear-hole">Clear Hole GPS</button>
            <button type="button" class="btn btn-primary btn-sm" id="llm-done">✓ Apply &amp; Done</button>
          </div>
        </div>
      </div>
    `;
    document.body.appendChild(overlay);

    const canvas = overlay.querySelector("#llm-canvas");
    const ctx = canvas.getContext("2d");
    const tileCache = new Map();
    let tileErrors = 0;

    function getTile(l, z, tx, ty) {
      const maxIdx = Math.pow(2, z);
      if (ty < 0 || ty >= maxIdx) return null;
      const wx = ((tx % maxIdx) + maxIdx) % maxIdx;
      const key = `${l}:${z}:${wx}:${ty}`;
      const existing = tileCache.get(key);
      if (existing) return existing;
      const img = new Image();
      img.crossOrigin = "anonymous";
      const entry = { img, loaded: false, failed: false };
      tileCache.set(key, entry);
      img.onload = () => {
        entry.loaded = true;
        entry.failed = false;
        const off = overlay.querySelector("#llm-offline");
        if (off) off.style.display = "none";
        draw();
      };
      img.onerror = () => {
        entry.failed = true;
        tileErrors += 1;
        if (tileErrors >= 4) {
          const off = overlay.querySelector("#llm-offline");
          if (off) off.style.display = "block";
        }
      };
      img.src = tileUrl(l, z, wx, ty);
      return entry;
    }

    function updateUi() {
      const pe = ensureEntry(holeIdx);
      const pos = (pe.positions && pe.positions[pe.active]) || {};
      overlay.querySelector("#llm-hole-badge").textContent = `Hole ${holeIdx + 1} • Pin ${pe.active}`;
      const mt = overlay.querySelector("#llm-mode-tee");
      const mp = overlay.querySelector("#llm-mode-pin");
      mt.className = `btn btn-sm ${dropMode === "tee" ? "btn-primary" : "btn-ghost"}`;
      mp.className = `btn btn-sm ${dropMode === "pin" ? "btn-primary" : "btn-ghost"}`;
      mp.textContent = `🎯 Drop Pin ${pe.active}`;
      overlay.querySelector("#llm-layer-sat").className = `btn btn-sm ${layer === "satellite" ? "btn-primary" : "btn-ghost"}`;
      overlay.querySelector("#llm-layer-str").className = `btn btn-sm ${layer === "street" ? "btn-primary" : "btn-ghost"}`;
      overlay.querySelector("#llm-prev").disabled = holeIdx <= 0;
      overlay.querySelector("#llm-next").disabled = holeIdx >= holesCount - 1;

      const tTxt = pe.tee_lat != null ? `${round6(pe.tee_lat)}, ${round6(pe.tee_lng)}` : "—";
      const pTxt = pos.lat != null ? `${round6(pos.lat)}, ${round6(pos.lng)}` : "—";
      overlay.querySelector("#llm-coords").textContent = `🏁 Tee: ${tTxt}   |   🎯 Pin ${pe.active}: ${pTxt}`;

      let dBadge = "";
      if (pe.tee_lat != null && pe.tee_lng != null && pos.lat != null && pos.lng != null) {
        const m = haversineMeters(Number(pe.tee_lat), Number(pe.tee_lng), Number(pos.lat), Number(pos.lng));
        const val = distUnit === "m" ? `${Math.round(m)} m` : `${Math.round(m * 3.28084)} ft`;
        dBadge = `Tee → Pin: ${val}`;
      }
      overlay.querySelector("#llm-dist-badge").textContent = dBadge;
    }

    function drawMarker(x, y, fill, label, small) {
      ctx.save();
      ctx.beginPath();
      ctx.arc(x, y, small ? 8 : 13, 0, Math.PI * 2);
      ctx.fillStyle = fill;
      ctx.fill();
      ctx.lineWidth = small ? 1.5 : 2.5;
      ctx.strokeStyle = "#ffffff";
      ctx.stroke();
      ctx.fillStyle = "#ffffff";
      ctx.font = small ? "bold 9px system-ui,sans-serif" : "bold 10.5px system-ui,sans-serif";
      ctx.textAlign = "center";
      ctx.textBaseline = "middle";
      ctx.fillText(label, x, y + 0.5);
      ctx.restore();
    }

    function draw() {
      const rect = canvas.getBoundingClientRect();
      const w = Math.max(100, Math.floor(rect.width));
      const h = Math.max(100, Math.floor(rect.height));
      const dpr = Math.min(2, window.devicePixelRatio || 1);
      if (canvas.width !== Math.floor(w * dpr) || canvas.height !== Math.floor(h * dpr)) {
        canvas.width = Math.floor(w * dpr);
        canvas.height = Math.floor(h * dpr);
      }
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      ctx.fillStyle = "#0b1220";
      ctx.fillRect(0, 0, w, h);

      const cw = latLngToWorld(center.lat, center.lng, zoom);
      const topLeftX = cw.x - w / 2;
      const topLeftY = cw.y - h / 2;
      const startTx = Math.floor(topLeftX / TILE_SIZE);
      const endTx = Math.floor((topLeftX + w) / TILE_SIZE);
      const startTy = Math.floor(topLeftY / TILE_SIZE);
      const endTy = Math.floor((topLeftY + h) / TILE_SIZE);

      for (let ty = startTy; ty <= endTy; ty++) {
        for (let tx = startTx; tx <= endTx; tx++) {
          const t = getTile(layer, zoom, tx, ty);
          if (t && t.loaded) {
            ctx.drawImage(t.img, Math.round(tx * TILE_SIZE - topLeftX), Math.round(ty * TILE_SIZE - topLeftY), TILE_SIZE, TILE_SIZE);
          }
        }
      }

      const toScreen = (lat, lng) => {
        const wp = latLngToWorld(lat, lng, zoom);
        return { x: wp.x - topLeftX, y: wp.y - topLeftY };
      };

      // Faint context markers for all other mapped holes
      for (let i = 0; i < holesCount; i++) {
        if (i === holeIdx) continue;
        const e = ensureEntry(i);
        const p = (e.positions && e.positions[e.active]) || {};
        if (e.tee_lat != null && e.tee_lng != null) {
          const s = toScreen(e.tee_lat, e.tee_lng);
          drawMarker(s.x, s.y, "rgba(16,185,129,0.55)", `${i + 1}`, true);
        }
        if (p.lat != null && p.lng != null) {
          const s = toScreen(p.lat, p.lng);
          drawMarker(s.x, s.y, "rgba(239,68,68,0.55)", `${i + 1}`, true);
        }
      }

      // Active hole line + Tee + Pin
      const pe = ensureEntry(holeIdx);
      const pos = (pe.positions && pe.positions[pe.active]) || {};
      const hasTee = pe.tee_lat != null && pe.tee_lng != null;
      const hasPin = pos.lat != null && pos.lng != null;
      if (hasTee && hasPin) {
        const ts = toScreen(pe.tee_lat, pe.tee_lng);
        const ps = toScreen(pos.lat, pos.lng);
        ctx.save();
        ctx.beginPath();
        ctx.setLineDash([7, 5]);
        ctx.moveTo(ts.x, ts.y);
        ctx.lineTo(ps.x, ps.y);
        ctx.strokeStyle = "#fde047";
        ctx.lineWidth = 3;
        ctx.stroke();
        ctx.restore();

        const m = haversineMeters(Number(pe.tee_lat), Number(pe.tee_lng), Number(pos.lat), Number(pos.lng));
        const txt = distUnit === "m" ? `${Math.round(m)} m` : `${Math.round(m * 3.28084)} ft`;
        const mx = (ts.x + ps.x) / 2;
        const my = (ts.y + ps.y) / 2;
        ctx.save();
        ctx.font = "bold 11.5px system-ui,sans-serif";
        const tw = ctx.measureText(txt).width + 12;
        ctx.fillStyle = "rgba(10,15,28,0.88)";
        ctx.fillRect(mx - tw / 2, my - 11, tw, 22);
        ctx.strokeStyle = "#fde047";
        ctx.lineWidth = 1.2;
        ctx.strokeRect(mx - tw / 2, my - 11, tw, 22);
        ctx.fillStyle = "#fef08a";
        ctx.textAlign = "center";
        ctx.textBaseline = "middle";
        ctx.fillText(txt, mx, my);
        ctx.restore();
      }
      if (hasTee) {
        const ts = toScreen(pe.tee_lat, pe.tee_lng);
        drawMarker(ts.x, ts.y, "#10b981", "T", false);
      }
      if (hasPin) {
        const ps = toScreen(pos.lat, pos.lng);
        drawMarker(ps.x, ps.y, "#ef4444", String(pe.active || "P").slice(0, 2), false);
      }
    }

    // Pan & click-to-drop handling
    let dragging = false;
    let moved = false;
    let startX = 0, startY = 0, startWorld = null;

    canvas.addEventListener("pointerdown", (e) => {
      dragging = true;
      moved = false;
      startX = e.clientX;
      startY = e.clientY;
      startWorld = latLngToWorld(center.lat, center.lng, zoom);
      canvas.setPointerCapture(e.pointerId);
    });
    canvas.addEventListener("pointermove", (e) => {
      if (!dragging) return;
      const dx = e.clientX - startX;
      const dy = e.clientY - startY;
      if (Math.abs(dx) > 4 || Math.abs(dy) > 4) moved = true;
      center = worldToLatLng(startWorld.x - dx, startWorld.y - dy, zoom);
      draw();
    });
    canvas.addEventListener("pointerup", (e) => {
      if (!dragging) return;
      dragging = false;
      try { canvas.releasePointerCapture(e.pointerId); } catch (_) {}
      if (!moved) {
        const rect = canvas.getBoundingClientRect();
        const cw = latLngToWorld(center.lat, center.lng, zoom);
        const wx = cw.x - rect.width / 2 + (e.clientX - rect.left);
        const wy = cw.y - rect.height / 2 + (e.clientY - rect.top);
        const ll = worldToLatLng(wx, wy, zoom);
        const pe = ensureEntry(holeIdx);
        if (dropMode === "tee") {
          pe.tee_lat = round6(ll.lat);
          pe.tee_lng = round6(ll.lng);
          toast(`Hole ${holeIdx + 1} Tee dropped (${pe.tee_lat}, ${pe.tee_lng})`);
        } else {
          pe.positions[pe.active] = { ...(pe.positions[pe.active] || {}), lat: round6(ll.lat), lng: round6(ll.lng) };
          toast(`Hole ${holeIdx + 1} Pin ${pe.active} dropped (${round6(ll.lat)}, ${round6(ll.lng)})`);
        }
        updateUi();
        draw();
      }
    });
    canvas.addEventListener("wheel", (e) => {
      e.preventDefault();
      const dz = e.deltaY < 0 ? 1 : -1;
      zoom = Math.max(MIN_ZOOM, Math.min(MAX_ZOOM, zoom + dz));
      draw();
    }, { passive: false });

    const closeAll = () => {
      overlay.remove();
      window.removeEventListener("resize", draw);
      if (onApply) onApply();
    };
    overlay.querySelector("#llm-close").onclick = closeAll;
    overlay.querySelector("#llm-done").onclick = closeAll;
    overlay.querySelector("#llm-mode-tee").onclick = () => { dropMode = "tee"; updateUi(); };
    overlay.querySelector("#llm-mode-pin").onclick = () => { dropMode = "pin"; updateUi(); };
    overlay.querySelector("#llm-layer-sat").onclick = () => { layer = "satellite"; tileErrors = 0; updateUi(); draw(); };
    overlay.querySelector("#llm-layer-str").onclick = () => { layer = "street"; tileErrors = 0; updateUi(); draw(); };
    overlay.querySelector("#llm-zoom-in").onclick = () => { zoom = Math.min(MAX_ZOOM, zoom + 1); draw(); };
    overlay.querySelector("#llm-zoom-out").onclick = () => { zoom = Math.max(MIN_ZOOM, zoom - 1); draw(); };
    overlay.querySelector("#llm-prev").onclick = () => {
      holeIdx = Math.max(0, holeIdx - 1);
      const pe = ensureEntry(holeIdx);
      const p = (pe.positions && pe.positions[pe.active]) || {};
      if (pe.tee_lat != null && pe.tee_lng != null) center = { lat: Number(pe.tee_lat), lng: Number(pe.tee_lng) };
      else if (p.lat != null && p.lng != null) center = { lat: Number(p.lat), lng: Number(p.lng) };
      updateUi(); draw();
    };
    overlay.querySelector("#llm-next").onclick = () => {
      holeIdx = Math.min(holesCount - 1, holeIdx + 1);
      const pe = ensureEntry(holeIdx);
      const p = (pe.positions && pe.positions[pe.active]) || {};
      if (pe.tee_lat != null && pe.tee_lng != null) center = { lat: Number(pe.tee_lat), lng: Number(pe.tee_lng) };
      else if (p.lat != null && p.lng != null) center = { lat: Number(p.lat), lng: Number(p.lng) };
      updateUi(); draw();
    };
    overlay.querySelector("#llm-clear-hole").onclick = () => {
      const pe = ensureEntry(holeIdx);
      pe.tee_lat = null;
      pe.tee_lng = null;
      if (pe.positions && pe.positions[pe.active]) {
        pe.positions[pe.active].lat = null;
        pe.positions[pe.active].lng = null;
      }
      updateUi(); draw();
    };
    overlay.querySelector("#llm-my-gps").onclick = () => {
      if (!navigator.geolocation) { toast("Geolocation not supported.", true); return; }
      toast("📡 Getting GPS location…");
      navigator.geolocation.getCurrentPosition(
        (pos) => {
          center = { lat: pos.coords.latitude, lng: pos.coords.longitude };
          zoom = 18;
          draw();
        },
        (err) => toast(err.message || "Could not get GPS fix.", true),
        { enableHighAccuracy: true, timeout: 10000 }
      );
    };
    overlay.querySelector("#llm-search-form").onsubmit = async (e) => {
      e.preventDefault();
      const q = String(overlay.querySelector("#llm-search-inp").value || "").trim();
      if (!q) return;
      const llMatch = q.match(/^\s*(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)\s*$/);
      if (llMatch) {
        center = { lat: parseFloat(llMatch[1]), lng: parseFloat(llMatch[2]) };
        zoom = 18;
        draw();
        return;
      }
      try {
        toast(`Searching "${q}"…`);
        const res = await fetch(`https://nominatim.openstreetmap.org/search?format=json&limit=1&q=${encodeURIComponent(q)}`);
        const arr = await res.json();
        if (Array.isArray(arr) && arr.length) {
          center = { lat: parseFloat(arr[0].lat), lng: parseFloat(arr[0].lon) };
          zoom = 17;
          draw();
        } else {
          toast("Location not found — try pasting lat,lng directly.", true);
        }
      } catch (_) {
        toast("Search unavailable offline — paste lat,lng directly.", true);
      }
    };

    window.addEventListener("resize", draw);
    updateUi();
    requestAnimationFrame(draw);
  }

  global.LifeLedgerMapPicker = {
    open: openMapPicker,
    latLngToWorld,
    worldToLatLng,
    haversineMeters,
  };
})(window);
