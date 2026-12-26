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

  const FLIGHT_COLORS = ["#38bdf8", "#a78bfa", "#34d399", "#fbbf24", "#f472b6", "#fb923c", "#2dd4bf", "#60a5fa"];

  function fitPoints(points, width, height) {
    if (!points.length) return { center: { lat: 39.8283, lng: -98.5795 }, zoom: 4 };
    if (points.length === 1) return { center: { lat: points[0].lat, lng: points[0].lng }, zoom: 18 };
    let minLat = 90, maxLat = -90, minLng = 180, maxLng = -180;
    points.forEach((p) => {
      if (p.lat < minLat) minLat = p.lat;
      if (p.lat > maxLat) maxLat = p.lat;
      if (p.lng < minLng) minLng = p.lng;
      if (p.lng > maxLng) maxLng = p.lng;
    });
    const pad = 76;
    const availW = Math.max(120, width - pad * 2);
    const availH = Math.max(120, height - pad * 2);
    let chosenZoom = 18;
    for (let z = 19; z >= MIN_ZOOM; z--) {
      const a = latLngToWorld(maxLat, minLng, z);
      const b = latLngToWorld(minLat, maxLng, z);
      if (Math.abs(b.x - a.x) <= availW && Math.abs(b.y - a.y) <= availH) {
        chosenZoom = z;
        break;
      }
    }
    return {
      center: { lat: (minLat + maxLat) / 2, lng: (minLng + maxLng) / 2 },
      zoom: chosenZoom,
    };
  }

  function drawArrowLine(ctx, x1, y1, x2, y2, color, width, dashed) {
    ctx.save();
    ctx.beginPath();
    if (dashed) ctx.setLineDash([7, 5]);
    ctx.moveTo(x1, y1);
    ctx.lineTo(x2, y2);
    ctx.strokeStyle = color;
    ctx.lineWidth = width || 3;
    ctx.lineCap = "round";
    ctx.stroke();
    ctx.setLineDash([]);
    const ang = Math.atan2(y2 - y1, x2 - x1);
    const len = Math.hypot(x2 - x1, y2 - y1);
    if (len > 28) {
      const ax = x2 - Math.cos(ang) * 14;
      const ay = y2 - Math.sin(ang) * 14;
      ctx.beginPath();
      ctx.moveTo(ax, ay);
      ctx.lineTo(ax - 9 * Math.cos(ang - 0.52), ay - 9 * Math.sin(ang - 0.52));
      ctx.lineTo(ax - 9 * Math.cos(ang + 0.52), ay - 9 * Math.sin(ang + 0.52));
      ctx.closePath();
      ctx.fillStyle = color;
      ctx.fill();
    }
    ctx.restore();
  }

  function drawDistPill(ctx, x, y, text, color) {
    ctx.save();
    ctx.font = "bold 10.5px system-ui,sans-serif";
    const tw = ctx.measureText(text).width + 10;
    ctx.fillStyle = "rgba(9,14,26,0.9)";
    ctx.fillRect(x - tw / 2, y - 9, tw, 18);
    ctx.strokeStyle = color || "#fde047";
    ctx.lineWidth = 1.2;
    ctx.strokeRect(x - tw / 2, y - 9, tw, 18);
    ctx.fillStyle = "#f8fafc";
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillText(text, x, y + 0.5);
    ctx.restore();
  }

  function openShotMap(opts) {
    const round = opts.round || {};
    const distUnit = String(opts.distUnit || "ft").toLowerCase() === "m" ? "m" : "ft";
    const coursePins = opts.coursePins || {};
    let activePins = {};
    try { activePins = typeof round.active_pins_json === "string" ? JSON.parse(round.active_pins_json || "{}") : (round.active_pins_json || {}); } catch (_) {}
    let allShots = [];
    try { allShots = typeof round.shot_log_json === "string" ? JSON.parse(round.shot_log_json || "[]") : (round.shot_log_json || []); } catch (_) {}
    if (!Array.isArray(allShots)) allShots = [];

    const holeNums = Array.from(new Set(allShots.map((s) => Number(s && s.hole)).filter((n) => n > 0))).sort((a, b) => a - b);
    let filterHole = opts.hole ? Number(opts.hole) : 0; // 0 = All holes
    let layer = "satellite";
    let highlightIdx = -1;
    let center = { lat: 39.8283, lng: -98.5795 };
    let zoom = 16;

    const old = document.getElementById("ll-dg-shotmap-overlay");
    if (old) old.remove();

    const overlay = document.createElement("div");
    overlay.id = "ll-dg-shotmap-overlay";
    overlay.style.cssText =
      "position:fixed;inset:0;z-index:10060;background:rgba(5,9,18,0.84);backdrop-filter:blur(4px);display:flex;align-items:center;justify-content:center;padding:16px";

    overlay.innerHTML = `
      <div style="width:min(1080px,100%);height:min(760px,92vh);background:var(--bg-card,#111827);border:1px solid var(--border,#273244);border-radius:16px;display:flex;flex-direction:column;overflow:hidden;box-shadow:0 24px 70px rgba(0,0,0,0.55)">
        <div style="padding:11px 16px;border-bottom:1px solid var(--border,#273244);display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap">
          <div>
            <strong style="font-size:15px">🛰 Shot-by-Shot GPS Map</strong>
            <span class="muted" style="font-size:12px;margin-left:8px">${String(round.course_name || "Round")} • ${String(round.date || "")}</span>
          </div>
          <div style="display:flex;gap:6px;align-items:center">
            <button type="button" class="btn btn-sm btn-primary" id="llsm-sat">Satellite</button>
            <button type="button" class="btn btn-sm btn-ghost" id="llsm-str">Street</button>
            <button type="button" class="btn btn-sm btn-ghost" id="llsm-fit">Fit</button>
            <button type="button" class="btn btn-sm btn-ghost" id="llsm-close">✕</button>
          </div>
        </div>
        <div style="padding:7px 14px;border-bottom:1px solid var(--border-subtle,#1f2937);display:flex;gap:5px;flex-wrap:wrap;background:var(--surface-2,#0f172a);max-height:74px;overflow-y:auto" id="llsm-hole-bar">
          <button type="button" class="btn btn-sm ${filterHole === 0 ? "btn-primary" : "btn-ghost"}" data-llsm-h="0">All Holes (${holeNums.length})</button>
          ${holeNums.map((h) => `<button type="button" class="btn btn-sm ${filterHole === h ? "btn-primary" : "btn-ghost"}" data-llsm-h="${h}">H${h}</button>`).join("")}
        </div>
        <div style="flex:1;display:grid;grid-template-columns:1fr 270px;min-height:0">
          <div style="position:relative;background:#0b1220;overflow:hidden;min-height:320px">
            <canvas id="llsm-canvas" style="width:100%;height:100%;display:block;cursor:grab"></canvas>
            <div style="position:absolute;top:12px;right:12px;display:flex;flex-direction:column;gap:4px">
              <button type="button" class="btn btn-sm" id="llsm-zi" style="width:30px;height:30px;padding:0;background:rgba(15,23,42,0.88);border:1px solid rgba(255,255,255,0.2)">+</button>
              <button type="button" class="btn btn-sm" id="llsm-zo" style="width:30px;height:30px;padding:0;background:rgba(15,23,42,0.88);border:1px solid rgba(255,255,255,0.2)">−</button>
            </div>
            <div id="llsm-legend" style="position:absolute;left:12px;bottom:10px;background:rgba(10,15,28,0.84);color:#e2e8f0;padding:4px 10px;border-radius:8px;font-size:11px;pointer-events:none">
              🟢 Tee • 🔴 Pin • Solid arrow = shot path • Dashed = hole line
            </div>
          </div>
          <div style="border-left:1px solid var(--border,#273244);overflow-y:auto;padding:10px;display:flex;flex-direction:column;gap:6px;background:var(--bg-elevated,#0f172a)" id="llsm-side"></div>
        </div>
      </div>
    `;
    document.body.appendChild(overlay);
    const canvas = overlay.querySelector("#llsm-canvas");
    const ctx = canvas.getContext("2d");
    const tileCache = new Map();

    function getHoleTeePin(h) {
      const hp = coursePins[String(h)] || coursePins[h];
      if (!hp || typeof hp !== "object") return { tee: null, pin: null, pinKey: activePins[String(h)] || "A" };
      const tee = hp.tee_lat != null && hp.tee_lng != null ? { lat: Number(hp.tee_lat), lng: Number(hp.tee_lng) } : null;
      const pkey = activePins[String(h)] || hp.active || "A";
      const posObj = (hp.pins && (hp.pins[pkey] || hp.pins[Object.keys(hp.pins)[0]])) || {};
      const pin = posObj.lat != null && posObj.lng != null ? { lat: Number(posObj.lat), lng: Number(posObj.lng) } : null;
      return { tee, pin, pinKey: pkey };
    }

    function getVisiblePoints() {
      const pts = [];
      const hList = filterHole > 0 ? [filterHole] : holeNums;
      hList.forEach((h) => {
        const tp = getHoleTeePin(h);
        if (tp.tee) pts.push(tp.tee);
        if (tp.pin) pts.push(tp.pin);
      });
      allShots.forEach((s) => {
        if (filterHole > 0 && Number(s.hole) !== filterHole) return;
        if (s.lat != null && s.lng != null) pts.push({ lat: Number(s.lat), lng: Number(s.lng) });
      });
      return pts;
    }

    function refit() {
      const rect = canvas.getBoundingClientRect();
      const fitted = fitPoints(getVisiblePoints(), rect.width || 700, rect.height || 520);
      center = fitted.center;
      zoom = fitted.zoom;
    }

    function getTile(l, z, tx, ty) {
      const maxIdx = Math.pow(2, z);
      if (ty < 0 || ty >= maxIdx) return null;
      const wx = ((tx % maxIdx) + maxIdx) % maxIdx;
      const key = `${l}:${z}:${wx}:${ty}`;
      if (tileCache.has(key)) return tileCache.get(key);
      const img = new Image();
      img.crossOrigin = "anonymous";
      const e = { img, loaded: false };
      tileCache.set(key, e);
      img.onload = () => { e.loaded = true; draw(); };
      img.src = tileUrl(l, z, wx, ty);
      return e;
    }

    function renderSidebar() {
      const side = overlay.querySelector("#llsm-side");
      const vis = allShots
        .map((s, idx) => ({ s, idx }))
        .filter(({ s }) => filterHole === 0 || Number(s.hole) === filterHole);
      if (!vis.length) {
        side.innerHTML = `<div class="muted" style="font-size:12px;padding:12px">No shots logged for this filter.</div>`;
        return;
      }
      side.innerHTML = `<div class="muted" style="font-size:11px;font-weight:700;padding:0 2px">${vis.length} Shot(s) — click to center</div>` +
        vis.map(({ s, idx }) => {
          const hCol = FLIGHT_COLORS[(Number(s.hole || 1) - 1) % FLIGHT_COLORS.length];
          const hasGps = s.lat != null && s.lng != null;
          const dStr = Number(s.dist_ft || 0) > 0 ? (distUnit === "m" ? `${Math.round(Number(s.dist_ft) / 3.28084)} m` : `${s.dist_ft} ft`) : "";
          const isMiss = !s.is_mulligan && !s.ignore_missing && Number(s.stroke || 1) === 1 && hasGps && !(Number(s.dist_ft) > 0);
          return `<button type="button" data-llsm-shot="${idx}" style="text-align:left;padding:7px 9px;border-radius:9px;border:1px solid ${highlightIdx === idx ? hCol : "var(--border-subtle,#1f2937)"};background:${highlightIdx === idx ? "rgba(56,189,248,0.14)" : "var(--surface-2,#111827)"};color:inherit;cursor:pointer;display:flex;flex-direction:column;gap:2px;font-size:11.5px">
            <div style="display:flex;justify-content:space-between;align-items:center;gap:6px">
              <strong><span style="display:inline-block;width:8px;height:8px;border-radius:50%;background:${hCol};margin-right:5px"></span>H${s.hole} #${s.stroke || 1} • ${String(s.lie || "Shot")}</strong>
              <span style="font-weight:700;color:${dStr ? "#fde047" : "#94a3b8"}">${dStr || (hasGps ? "GPS" : "—")}</span>
            </div>
            <div class="muted" style="font-size:10.5px">${s.disc_name ? `🥏 ${s.disc_name}` : "No disc"}${s.tag ? ` • ${s.tag}` : ""}${s.backfilled_from_tee ? " • Backfilled ✓" : ""}${isMiss ? " • ⚠ No tee dist" : ""}</div>
          </button>`;
        }).join("");
      side.querySelectorAll("[data-llsm-shot]").forEach((b) => {
        b.onclick = () => {
          highlightIdx = Number(b.dataset.llsmShot);
          const sh = allShots[highlightIdx];
          if (sh && sh.lat != null && sh.lng != null) {
            center = { lat: Number(sh.lat), lng: Number(sh.lng) };
            zoom = Math.max(zoom, 18);
          }
          renderSidebar();
          draw();
        };
      });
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
      for (let ty = Math.floor(topLeftY / TILE_SIZE); ty <= Math.floor((topLeftY + h) / TILE_SIZE); ty++) {
        for (let tx = Math.floor(topLeftX / TILE_SIZE); tx <= Math.floor((topLeftX + w) / TILE_SIZE); tx++) {
          const t = getTile(layer, zoom, tx, ty);
          if (t && t.loaded) ctx.drawImage(t.img, Math.round(tx * TILE_SIZE - topLeftX), Math.round(ty * TILE_SIZE - topLeftY), TILE_SIZE, TILE_SIZE);
        }
      }
      const toSc = (lat, lng) => {
        const wp = latLngToWorld(lat, lng, zoom);
        return { x: wp.x - topLeftX, y: wp.y - topLeftY };
      };
      const drawDot = (x, y, fill, lbl, rad) => {
        ctx.save();
        ctx.beginPath();
        ctx.arc(x, y, rad, 0, Math.PI * 2);
        ctx.fillStyle = fill;
        ctx.fill();
        ctx.lineWidth = 2;
        ctx.strokeStyle = "#fff";
        ctx.stroke();
        ctx.fillStyle = "#fff";
        ctx.font = `bold ${rad >= 11 ? 10 : 8.5}px system-ui,sans-serif`;
        ctx.textAlign = "center";
        ctx.textBaseline = "middle";
        ctx.fillText(lbl, x, y + 0.5);
        ctx.restore();
      };

      const hList = filterHole > 0 ? [filterHole] : holeNums;
      hList.forEach((hn) => {
        const col = FLIGHT_COLORS[(hn - 1) % FLIGHT_COLORS.length];
        const tp = getHoleTeePin(hn);
        if (tp.tee && tp.pin) {
          const a = toSc(tp.tee.lat, tp.tee.lng);
          const b = toSc(tp.pin.lat, tp.pin.lng);
          drawArrowLine(ctx, a.x, a.y, b.x, b.y, "rgba(255,255,255,0.38)", 2, true);
        }
        // Connect shots in chronological order with glowing directional lines
        const hShots = allShots.map((s, idx) => ({ s, idx })).filter(({ s }) => Number(s.hole) === hn && s.lat != null && s.lng != null);
        let prevPt = tp.tee;
        hShots.forEach(({ s, idx }) => {
          const curPt = { lat: Number(s.lat), lng: Number(s.lng) };
          const curSc = toSc(curPt.lat, curPt.lng);
          if (prevPt && !s.is_mulligan) {
            const pSc = toSc(prevPt.lat, prevPt.lng);
            drawArrowLine(ctx, pSc.x, pSc.y, curSc.x, curSc.y, col, highlightIdx === idx ? 5 : 3.2, false);
            const m = haversineMeters(prevPt.lat, prevPt.lng, curPt.lat, curPt.lng);
            const lbl = distUnit === "m" ? `${Math.round(m)}m` : `${Math.round(m * 3.28084)}ft`;
            if (m >= 4) drawDistPill(ctx, (pSc.x + curSc.x) / 2, (pSc.y + curSc.y) / 2, lbl, col);
          }
          drawDot(curSc.x, curSc.y, highlightIdx === idx ? "#fde047" : col, String(s.stroke || 1), highlightIdx === idx ? 12 : 9.5);
          if (!s.is_mulligan) prevPt = curPt;
        });
        if (tp.tee) { const a = toSc(tp.tee.lat, tp.tee.lng); drawDot(a.x, a.y, "#10b981", `T`, 11); }
        if (tp.pin) { const b = toSc(tp.pin.lat, tp.pin.lng); drawDot(b.x, b.y, "#ef4444", tp.pinKey, 11); }
      });
    }

    let dragging = false, sx = 0, sy = 0, sw = null;
    canvas.addEventListener("pointerdown", (e) => { dragging = true; sx = e.clientX; sy = e.clientY; sw = latLngToWorld(center.lat, center.lng, zoom); canvas.style.cursor = "grabbing"; canvas.setPointerCapture(e.pointerId); });
    canvas.addEventListener("pointermove", (e) => { if (!dragging) return; center = worldToLatLng(sw.x - (e.clientX - sx), sw.y - (e.clientY - sy), zoom); draw(); });
    canvas.addEventListener("pointerup", () => { dragging = false; canvas.style.cursor = "grab"; });
    canvas.addEventListener("wheel", (e) => { e.preventDefault(); zoom = Math.max(MIN_ZOOM, Math.min(MAX_ZOOM, zoom + (e.deltaY < 0 ? 1 : -1))); draw(); }, { passive: false });

    overlay.querySelector("#llsm-close").onclick = () => { overlay.remove(); window.removeEventListener("resize", draw); };
    overlay.querySelector("#llsm-sat").onclick = () => { layer = "satellite"; overlay.querySelector("#llsm-sat").className = "btn btn-sm btn-primary"; overlay.querySelector("#llsm-str").className = "btn btn-sm btn-ghost"; draw(); };
    overlay.querySelector("#llsm-str").onclick = () => { layer = "street"; overlay.querySelector("#llsm-str").className = "btn btn-sm btn-primary"; overlay.querySelector("#llsm-sat").className = "btn btn-sm btn-ghost"; draw(); };
    overlay.querySelector("#llsm-fit").onclick = () => { refit(); draw(); };
    overlay.querySelector("#llsm-zi").onclick = () => { zoom = Math.min(MAX_ZOOM, zoom + 1); draw(); };
    overlay.querySelector("#llsm-zo").onclick = () => { zoom = Math.max(MIN_ZOOM, zoom - 1); draw(); };
    overlay.querySelectorAll("[data-llsm-h]").forEach((b) => {
      b.onclick = () => {
        filterHole = Number(b.dataset.llsmH);
        highlightIdx = -1;
        overlay.querySelectorAll("[data-llsm-h]").forEach((x) => { x.className = `btn btn-sm ${Number(x.dataset.llsmH) === filterHole ? "btn-primary" : "btn-ghost"}`; });
        refit(); renderSidebar(); draw();
      };
    });

    window.addEventListener("resize", draw);
    renderSidebar();
    requestAnimationFrame(() => { refit(); draw(); });
  }

  function mountShotMap(containerEl, opts) {
    if (!containerEl) return;
    const round = opts.round || {};
    const distUnit = String(opts.distUnit || "ft").toLowerCase() === "m" ? "m" : "ft";
    const coursePins = opts.coursePins || {};
    const height = Math.max(240, Number(opts.height || 340));
    let activePins = {};
    try { activePins = typeof round.active_pins_json === "string" ? JSON.parse(round.active_pins_json || "{}") : (round.active_pins_json || {}); } catch (_) {}
    let allShots = [];
    try { allShots = typeof round.shot_log_json === "string" ? JSON.parse(round.shot_log_json || "[]") : (round.shot_log_json || []); } catch (_) {}
    if (!Array.isArray(allShots)) allShots = [];
    const holeSet = new Set(allShots.map((s) => Number(s && s.hole)).filter((n) => n > 0));
    Object.keys(coursePins || {}).forEach((k) => { if (/^\d+$/.test(k)) holeSet.add(Number(k)); });
    const holeNums = Array.from(holeSet).sort((a, b) => a - b);
    let filterHole = 0;
    let layer = "satellite";
    let center = { lat: 39.8283, lng: -98.5795 };
    let zoom = 16;

    containerEl.innerHTML = `
      <div style="display:flex;justify-content:space-between;align-items:center;gap:6px;flex-wrap:wrap;margin-bottom:8px">
        <div style="display:flex;gap:4px;flex-wrap:wrap;max-width:72%">
          <button type="button" class="btn btn-sm btn-primary" data-msh-h="0">All (${holeNums.length})</button>
          ${holeNums.slice(0, 18).map((h) => `<button type="button" class="btn btn-sm btn-ghost" data-msh-h="${h}" style="padding:2px 7px;min-height:24px;font-size:11px">H${h}</button>`).join("")}
        </div>
        <div style="display:flex;gap:4px">
          <button type="button" class="btn btn-sm btn-primary" data-msh-lay="satellite" style="padding:2px 8px;min-height:24px;font-size:11px">Satellite</button>
          <button type="button" class="btn btn-sm btn-ghost" data-msh-lay="street" style="padding:2px 8px;min-height:24px;font-size:11px">Street</button>
          <button type="button" class="btn btn-sm btn-ghost" data-msh-full="1" style="padding:2px 8px;min-height:24px;font-size:11px">⤢ Full</button>
        </div>
      </div>
      <div style="position:relative;height:${height}px;border-radius:10px;overflow:hidden;border:1px solid var(--border,#273244);background:#0b1220">
        <canvas class="msh-canvas" style="width:100%;height:100%;display:block;cursor:grab"></canvas>
        <div style="position:absolute;left:10px;bottom:8px;background:rgba(10,15,28,0.82);color:#e2e8f0;padding:3px 9px;border-radius:7px;font-size:10.5px;pointer-events:none">
          🟢 Tee • 🔴 Pin • Arrows = shot path • Scroll to zoom • Drag to pan
        </div>
      </div>
    `;
    const canvas = containerEl.querySelector(".msh-canvas");
    const ctx = canvas.getContext("2d");
    const tileCache = new Map();

    const getTP = (h) => {
      const hp = coursePins[String(h)] || coursePins[h];
      if (!hp || typeof hp !== "object") return { tee: null, pin: null, pinKey: activePins[String(h)] || "A" };
      const tee = hp.tee_lat != null && hp.tee_lng != null ? { lat: Number(hp.tee_lat), lng: Number(hp.tee_lng) } : null;
      const pkey = activePins[String(h)] || hp.active || "A";
      const posObj = (hp.pins && (hp.pins[pkey] || hp.pins[Object.keys(hp.pins)[0]])) || {};
      const pin = posObj.lat != null && posObj.lng != null ? { lat: Number(posObj.lat), lng: Number(posObj.lng) } : null;
      return { tee, pin, pinKey: pkey };
    };
    const getPts = () => {
      const pts = [];
      (filterHole > 0 ? [filterHole] : holeNums).forEach((h) => {
        const tp = getTP(h);
        if (tp.tee) pts.push(tp.tee);
        if (tp.pin) pts.push(tp.pin);
      });
      allShots.forEach((s) => {
        if (filterHole > 0 && Number(s.hole) !== filterHole) return;
        if (s.lat != null && s.lng != null) pts.push({ lat: Number(s.lat), lng: Number(s.lng) });
      });
      return pts;
    };
    const refit = () => {
      const rect = canvas.getBoundingClientRect();
      const f = fitPoints(getPts(), rect.width || 620, height);
      center = f.center; zoom = f.zoom;
    };
    const getTile = (l, z, tx, ty) => {
      const maxIdx = Math.pow(2, z);
      if (ty < 0 || ty >= maxIdx) return null;
      const wx = ((tx % maxIdx) + maxIdx) % maxIdx;
      const key = `${l}:${z}:${wx}:${ty}`;
      if (tileCache.has(key)) return tileCache.get(key);
      const img = new Image();
      img.crossOrigin = "anonymous";
      const e = { img, loaded: false };
      tileCache.set(key, e);
      img.onload = () => { e.loaded = true; draw(); };
      img.src = tileUrl(l, z, wx, ty);
      return e;
    };
    const draw = () => {
      const rect = canvas.getBoundingClientRect();
      const w = Math.max(120, Math.floor(rect.width));
      const h = Math.max(120, Math.floor(rect.height));
      const dpr = Math.min(2, window.devicePixelRatio || 1);
      if (canvas.width !== Math.floor(w * dpr) || canvas.height !== Math.floor(h * dpr)) {
        canvas.width = Math.floor(w * dpr); canvas.height = Math.floor(h * dpr);
      }
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      ctx.fillStyle = "#0b1220";
      ctx.fillRect(0, 0, w, h);
      const cw = latLngToWorld(center.lat, center.lng, zoom);
      const lx = cw.x - w / 2, ly = cw.y - h / 2;
      for (let ty = Math.floor(ly / TILE_SIZE); ty <= Math.floor((ly + h) / TILE_SIZE); ty++) {
        for (let tx = Math.floor(lx / TILE_SIZE); tx <= Math.floor((lx + w) / TILE_SIZE); tx++) {
          const t = getTile(layer, zoom, tx, ty);
          if (t && t.loaded) ctx.drawImage(t.img, Math.round(tx * TILE_SIZE - lx), Math.round(ty * TILE_SIZE - ly), TILE_SIZE, TILE_SIZE);
        }
      }
      const toSc = (lat, lng) => { const wp = latLngToWorld(lat, lng, zoom); return { x: wp.x - lx, y: wp.y - ly }; };
      const dot = (x, y, fill, lbl, r) => {
        ctx.save(); ctx.beginPath(); ctx.arc(x, y, r, 0, Math.PI * 2); ctx.fillStyle = fill; ctx.fill();
        ctx.lineWidth = 2; ctx.strokeStyle = "#fff"; ctx.stroke(); ctx.fillStyle = "#fff";
        ctx.font = `bold ${r >= 10 ? 9.5 : 8}px system-ui,sans-serif`; ctx.textAlign = "center"; ctx.textBaseline = "middle";
        ctx.fillText(lbl, x, y + 0.5); ctx.restore();
      };
      (filterHole > 0 ? [filterHole] : holeNums).forEach((hn) => {
        const col = FLIGHT_COLORS[(hn - 1) % FLIGHT_COLORS.length];
        const tp = getTP(hn);
        if (tp.tee && tp.pin) { const a = toSc(tp.tee.lat, tp.tee.lng), b = toSc(tp.pin.lat, tp.pin.lng); drawArrowLine(ctx, a.x, a.y, b.x, b.y, "rgba(255,255,255,0.4)", 2, true); }
        let prev = tp.tee;
        allShots.filter((s) => Number(s.hole) === hn && s.lat != null && s.lng != null).forEach((s) => {
          const cur = { lat: Number(s.lat), lng: Number(s.lng) };
          const cs = toSc(cur.lat, cur.lng);
          if (prev && !s.is_mulligan) {
            const ps = toSc(prev.lat, prev.lng);
            drawArrowLine(ctx, ps.x, ps.y, cs.x, cs.y, col, 3, false);
            const m = haversineMeters(prev.lat, prev.lng, cur.lat, cur.lng);
            if (m >= 4) drawDistPill(ctx, (ps.x + cs.x) / 2, (ps.y + cs.y) / 2, distUnit === "m" ? `${Math.round(m)}m` : `${Math.round(m * 3.28084)}ft`, col);
          }
          dot(cs.x, cs.y, col, String(s.stroke || 1), 8.5);
          if (!s.is_mulligan) prev = cur;
        });
        if (tp.tee) { const a = toSc(tp.tee.lat, tp.tee.lng); dot(a.x, a.y, "#10b981", "T", 10); }
        if (tp.pin) { const b = toSc(tp.pin.lat, tp.pin.lng); dot(b.x, b.y, "#ef4444", tp.pinKey, 10); }
      });
    };

    let drag = false, sx = 0, sy = 0, sw = null;
    canvas.addEventListener("pointerdown", (e) => { drag = true; sx = e.clientX; sy = e.clientY; sw = latLngToWorld(center.lat, center.lng, zoom); canvas.setPointerCapture(e.pointerId); });
    canvas.addEventListener("pointermove", (e) => { if (!drag) return; center = worldToLatLng(sw.x - (e.clientX - sx), sw.y - (e.clientY - sy), zoom); draw(); });
    canvas.addEventListener("pointerup", () => { drag = false; });
    canvas.addEventListener("wheel", (e) => { e.preventDefault(); zoom = Math.max(MIN_ZOOM, Math.min(MAX_ZOOM, zoom + (e.deltaY < 0 ? 1 : -1))); draw(); }, { passive: false });

    containerEl.querySelectorAll("[data-msh-h]").forEach((b) => {
      b.onclick = () => {
        filterHole = Number(b.dataset.mshH);
        containerEl.querySelectorAll("[data-msh-h]").forEach((x) => { x.className = `btn btn-sm ${Number(x.dataset.mshH) === filterHole ? "btn-primary" : "btn-ghost"}`; });
        refit(); draw();
      };
    });
    containerEl.querySelectorAll("[data-msh-lay]").forEach((b) => {
      b.onclick = () => {
        layer = b.dataset.mshLay;
        containerEl.querySelectorAll("[data-msh-lay]").forEach((x) => { x.className = `btn btn-sm ${x.dataset.mshLay === layer ? "btn-primary" : "btn-ghost"}`; });
        draw();
      };
    });
    const fullBtn = containerEl.querySelector("[data-msh-full]");
    if (fullBtn) fullBtn.onclick = () => openShotMap({ round, coursePins, distUnit, hole: filterHole });

    requestAnimationFrame(() => { refit(); draw(); });
  }

  function openCourseMap(opts) {
    const course = opts.course || {};
    let pins = {};
    try { pins = typeof course.hole_pins_json === "string" ? JSON.parse(course.hole_pins_json || "{}") : (course.hole_pins_json || {}); } catch (_) {}
    const fakeRound = {
      course_name: course.name || "Course",
      date: course.layout || "Main 18",
      active_pins_json: "{}",
      shot_log_json: JSON.stringify(
        Object.keys(pins)
          .filter((k) => /^\d+$/.test(k))
          .map((k) => ({ hole: Number(k), stroke: 1, lie: "Hole Overview", lat: null, lng: null }))
      ),
    };
    openShotMap({ round: fakeRound, coursePins: pins, distUnit: course.distance_unit || "ft" });
  }

  global.LifeLedgerMapPicker = {
    open: openMapPicker,
    openShotMap,
    mountShotMap,
    openCourseMap,
    latLngToWorld,
    worldToLatLng,
    haversineMeters,
  };
})(window);
