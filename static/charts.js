/* Custom High-DPI interactive Canvas & SVG charts (zero external deps).
 * Supports Bar, Line, and Area chart types, universal mouse-wheel zoom + drag pan +
 * toolbar controls, custom value formatters, smoothing, dots, reference lines, and bands.
 */

window.PulseCharts = (function () {
  const esc = (s) =>
    String(s ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  const PALETTE = [
    "#00c805",
    "#3b82f6",
    "#a78bfa",
    "#f5b942",
    "#ff5000",
    "#14b8a6",
    "#f472b6",
    "#84cc16",
    "#60a5fa",
  ];

  const globalPrefs = {
    showGrid: true,
    smoothLines: true,
    showPoints: false,
  };

  // Per-canvas interactive zoom/pan state (preserved across theme/redraw until Reset or size mismatch)
  const _zoomMap = new WeakMap();

  function _getZoomState(canvas, count) {
    let st = _zoomMap.get(canvas);
    if (!st || st.count !== count || st.start < 0 || st.end >= count || st.end <= st.start) {
      st = { count, start: 0, end: Math.max(0, count - 1) };
      _zoomMap.set(canvas, st);
    }
    return st;
  }

  function _attachZoomToolbar(canvas, canZoom, onZoomIn, onZoomOut, onReset, labelText) {
    const parent = canvas.parentElement;
    if (!parent) return null;
    if (getComputedStyle(parent).position === "static") {
      parent.style.position = "relative";
    }
    let bar = parent.querySelector(`.chart-zoom-bar[data-for="${canvas.id || "_c"}"]`);
    if (!canZoom) {
      if (bar) bar.remove();
      return null;
    }
    if (!bar) {
      bar = document.createElement("div");
      bar.className = "chart-zoom-bar";
      bar.dataset.for = canvas.id || "_c";
      bar.innerHTML = `
        <span class="chart-zoom-badge"></span>
        <button type="button" class="chart-zoom-btn" data-z="in" title="Zoom in (or scroll wheel)">+</button>
        <button type="button" class="chart-zoom-btn" data-z="out" title="Zoom out (or scroll wheel)">−</button>
        <button type="button" class="chart-zoom-btn" data-z="reset" title="Reset zoom (or double-click)">↺</button>
      `;
      parent.appendChild(bar);
    }
    const badge = bar.querySelector(".chart-zoom-badge");
    if (badge) {
      badge.textContent = labelText || "";
      badge.style.display = labelText ? "inline-flex" : "none";
    }
    const btnIn = bar.querySelector('[data-z="in"]');
    const btnOut = bar.querySelector('[data-z="out"]');
    const btnReset = bar.querySelector('[data-z="reset"]');
    if (btnIn) btnIn.onclick = (e) => { e.stopPropagation(); onZoomIn(); };
    if (btnOut) btnOut.onclick = (e) => { e.stopPropagation(); onZoomOut(); };
    if (btnReset) btnReset.onclick = (e) => { e.stopPropagation(); onReset(); };
    return bar;
  }

  function _fmtZoomBadge(start, end, total, labelFn) {
    if (start === 0 && end >= total - 1) return "";
    const ratio = (total - 1) / Math.max(1, end - start);
    const rangeTxt = labelFn ? labelFn(start, end) : `${start + 1}–${end + 1}`;
    return `${ratio.toFixed(1)}× • ${rangeTxt}`;
  }

  function setGlobalPrefs(settings) {
    if (!settings) return;
    globalPrefs.showGrid = settings.chart_show_grid !== "false";
    globalPrefs.smoothLines = settings.chart_smooth_lines !== "false";
    globalPrefs.showPoints = settings.chart_show_points === "true";
  }

  function cssVar(name, fallback) {
    return getComputedStyle(document.documentElement).getPropertyValue(name).trim() || fallback;
  }

  function hexToRgb(hex) {
    const h = String(hex || "").replace("#", "");
    if (h.length === 3) {
      return `${parseInt(h[0] + h[0], 16)},${parseInt(h[1] + h[1], 16)},${parseInt(h[2] + h[2], 16)}`;
    }
    if (h.length === 6) {
      return `${parseInt(h.slice(0, 2), 16)},${parseInt(h.slice(2, 4), 16)},${parseInt(h.slice(4, 6), 16)}`;
    }
    return "59,130,246";
  }

  function setupCanvas(canvas, height) {
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    const parentW = canvas.parentElement ? canvas.parentElement.clientWidth : 600;
    const width = Math.max(220, parentW);
    canvas.width = Math.floor(width * dpr);
    canvas.height = Math.floor(height * dpr);
    canvas.style.width = width + "px";
    canvas.style.height = height + "px";
    const ctx = canvas.getContext("2d");
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    return { ctx, width, height };
  }

  // Decimals needed so neighbouring axis ticks stay distinguishable (a narrow
  // 22.0k-22.4k axis must not label every tick "22k"). `step` is the gap between
  // ticks in raw units; `scale` converts it to the displayed unit (1000 for "k").
  function stepDecimals(step, scale) {
    const st = Math.abs(Number(step)) / (scale || 1);
    if (!isFinite(st) || st <= 0) return 0;
    return Math.max(0, Math.min(3, Math.ceil(-Math.log10(st) - 1e-9)));
  }

  function fmtMoney(v, compact, step) {
    const n = Number(v || 0);
    const sign = n < 0 ? "-" : "";
    const abs = Math.abs(n);
    if (compact && abs >= 1000) {
      const dec = Math.max(abs >= 10000 ? 0 : 1, stepDecimals(step, 1000));
      return `${sign}$${(abs / 1000).toFixed(dec)}k`;
    }
    const dec = compact ? Math.min(2, stepDecimals(step, 1)) : 2;
    return `${sign}$${abs.toLocaleString("en-US", { minimumFractionDigits: dec, maximumFractionDigits: dec })}`;
  }

  function fmtPace(sec) {
    const s = Math.max(0, Math.round(Number(sec || 0)));
    if (!s) return "—";
    return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}/mi`;
  }

  function fmtValue(v, opts, compact, step) {
    if (opts && typeof opts.formatValue === "function") return opts.formatValue(v, compact, step);
    const fmt = (opts && opts.valueFormat) || "money";
    const unit = (opts && opts.unit) || "";
    const n = Number(v || 0);
    if (fmt === "pace") return fmtPace(n);
    if (fmt === "minutes") {
      return compact ? `${Math.round(n)}m` : `${Math.round(n).toLocaleString("en-US")} min`;
    }
    if (fmt === "miles") {
      return `${n.toFixed(Math.max(compact && n >= 10 ? 0 : 1, Math.min(2, stepDecimals(step, 1))))} mi`;
    }
    if (fmt === "score" || fmt === "integer") {
      const d = Math.min(2, stepDecimals(step, 1));
      return `${n.toLocaleString("en-US", { minimumFractionDigits: d, maximumFractionDigits: d })}${unit}`;
    }
    if (fmt === "percent") {
      return `${n.toFixed(compact ? Math.min(2, stepDecimals(step, 1)) : 1)}%`;
    }
    if (fmt === "number") {
      const d = Math.min(2, stepDecimals(step, 1));
      const dec = Math.max(d, Math.abs(n) >= 100 ? 0 : 1);
      return `${Number(n.toFixed(dec)).toLocaleString("en-US", { maximumFractionDigits: 3 })}${unit}`;
    }
    return fmtMoney(n, compact, step);
  }

  function tracePath(ctx, pts, smooth) {
    if (!pts.length) return;
    ctx.moveTo(pts[0][0], pts[0][1]);
    if (!smooth || pts.length < 3) {
      for (let i = 1; i < pts.length; i++) ctx.lineTo(pts[i][0], pts[i][1]);
      return;
    }
    for (let i = 0; i < pts.length - 1; i++) {
      const p0 = pts[i];
      const p1 = pts[i + 1];
      const mx = (p0[0] + p1[0]) / 2;
      ctx.bezierCurveTo(mx, p0[1], mx, p1[1], p1[0], p1[1]);
    }
  }

  /**
   * Robinhood-style interactive line/area/bar chart with dashed baseline & scrubbing crosshair.
   * opts: { height, points, valueKey, color, onHover, showArea, chartType: 'line'|'area'|'bar',
   *         valueFormat, unit, formatValue, showYAxis, showGrid, smooth, showPoints }
   */
  function drawRobinhoodLine(canvas, opts) {
    if (!canvas) return;
    opts = opts || {};
    const points = opts.points || [];
    const height = opts.height || 230;
    const valueKey = opts.valueKey || "value";
    const chartType = opts.chartType || (opts.showArea === false ? "line" : "area");

    if (chartType === "bar") {
      return drawBarChart(canvas, {
        height,
        labels: points.map((p) => p.label || p.date || ""),
        series: [{ name: opts.seriesName || "Value", values: points.map((p) => Number(p[valueKey] || 0)), color: opts.color || "#00c805" }],
        chartType: "bar",
        valueFormat: opts.valueFormat || "money",
        unit: opts.unit || "",
        formatValue: opts.formatValue,
        tooltipEl: opts.tooltipEl,
        showGrid: opts.showGrid,
        enableZoom: opts.enableZoom,
        onZoomChange: opts.onZoomChange,
        onHoverIndex: (idx) => {
          if (opts.onHover) opts.onHover(idx >= 0 ? points[idx] : null, points.length ? Number(points[0][valueKey] || 0) : 0, idx);
          if (opts.onHoverIndex) opts.onHoverIndex(idx);
        },
      });
    }

    const { ctx, width } = setupCanvas(canvas, height);
    ctx.clearRect(0, 0, width, height);
    if (!points.length) {
      _attachZoomToolbar(canvas, false);
      ctx.fillStyle = cssVar("--text-muted", "#656f78");
      ctx.font = "13px Inter, sans-serif";
      ctx.textAlign = "center";
      ctx.fillText("No data yet for this period", width / 2, height / 2);
      return;
    }

    const canZoom = opts.enableZoom !== false && points.length >= 4;
    const zState = _getZoomState(canvas, points.length);
    const minSpan = Math.min(points.length, 3);
    const valsAll = points.map((p) => Number(p[valueKey] || 0));
    const showYAxis = Boolean(opts.showYAxis);
    const showGrid = opts.showGrid !== undefined ? opts.showGrid : (showYAxis && globalPrefs.showGrid);
    const smooth = opts.smooth !== undefined ? opts.smooth : globalPrefs.smoothLines;
    const showPoints = opts.showPoints !== undefined ? opts.showPoints : globalPrefs.showPoints;
    const drawArea = chartType === "area" && opts.showArea !== false;
    const mutedLine = cssVar("--border", "#23292e");
    const gridCol = cssVar("--border-subtle", "#1a1f23");
    const mutedText = cssVar("--text-muted", "#656f78");
    const pad = { top: 22, bottom: 26, left: showYAxis ? 56 : 10, right: 12 };
    const plotW = width - pad.left - pad.right;
    const plotH = height - pad.top - pad.bottom;

    function zoomAround(factor, anchorFrac) {
      if (!canZoom) return;
      const curSpan = zState.end - zState.start + 1;
      const nextSpan = Math.max(minSpan, Math.min(points.length, Math.round(curSpan * factor)));
      if (nextSpan === curSpan) return;
      const anchor = zState.start + (zState.end - zState.start) * anchorFrac;
      let ns = Math.round(anchor - (nextSpan - 1) * anchorFrac);
      ns = Math.max(0, Math.min(points.length - nextSpan, ns));
      zState.start = ns;
      zState.end = ns + nextSpan - 1;
      syncToolbar();
      render(null);
      if (opts.onZoomChange) opts.onZoomChange(zState.start, zState.end, points.length);
    }

    function resetZoom() {
      if (!canZoom) return;
      zState.start = 0;
      zState.end = points.length - 1;
      syncToolbar();
      render(null);
      if (opts.onZoomChange) opts.onZoomChange(0, points.length - 1, points.length);
    }

    function syncToolbar() {
      const txt = _fmtZoomBadge(zState.start, zState.end, points.length, (s, e) => {
        const a = points[s].label || points[s].date || `#${s + 1}`;
        const b = points[e].label || points[e].date || `#${e + 1}`;
        return `${a} → ${b}`;
      });
      _attachZoomToolbar(
        canvas,
        canZoom,
        () => zoomAround(0.6, 0.5),
        () => zoomAround(1.65, 0.5),
        resetZoom,
        txt
      );
    }

    function render(hoverGlobalIdx) {
      ctx.clearRect(0, 0, width, height);
      const sIdx = canZoom ? zState.start : 0;
      const eIdx = canZoom ? zState.end : points.length - 1;
      const visPts = points.slice(sIdx, eIdx + 1);
      const visVals = valsAll.slice(sIdx, eIdx + 1);
      const baseline = opts.refValue !== undefined ? Number(opts.refValue) : visVals[0];
      const lastVal = visVals[visVals.length - 1];
      const isPos = opts.invertTrend ? lastVal <= visVals[0] : lastVal >= visVals[0];
      const strokeColor = opts.color || (isPos ? cssVar("--green", "#00c805") : cssVar("--red", "#ff5000"));

      let minV = Math.min(...visVals, baseline);
      let maxV = Math.max(...visVals, baseline);
      if (Math.abs(maxV - minV) < 0.01) {
        minV -= 5;
        maxV += 5;
      } else {
        const margin = (maxV - minV) * 0.12;
        minV -= margin;
        maxV += margin;
      }

      const xOf = (localI) =>
        visPts.length === 1 ? pad.left + plotW / 2 : pad.left + (localI / (visPts.length - 1)) * plotW;
      const yOfRaw = (v) => pad.top + (1 - (v - minV) / (maxV - minV)) * plotH;
      const yOf = (v) => (opts.invertAxis ? pad.top + ((v - minV) / (maxV - minV)) * plotH : yOfRaw(v));

      // Optional horizontal zone bands (e.g. HR zones)
      if (Array.isArray(opts.bands)) {
        opts.bands.forEach((b) => {
          const y1 = Math.max(pad.top, Math.min(pad.top + plotH, yOf(Math.max(b.min, minV))));
          const y2 = Math.max(pad.top, Math.min(pad.top + plotH, yOf(Math.min(b.max, maxV))));
          const topY = Math.min(y1, y2);
          const hBand = Math.abs(y2 - y1);
          if (hBand > 1) {
            ctx.fillStyle = b.color || "rgba(255,255,255,0.04)";
            ctx.fillRect(pad.left, topY, plotW, hBand);
          }
        });
      }

      if (showGrid || showYAxis) {
        ctx.font = "10.5px Inter, sans-serif";
        ctx.textAlign = "right";
        for (let step = 0; step <= 4; step++) {
          const y = pad.top + (plotH * step) / 4;
          const val = opts.invertAxis
            ? minV + ((maxV - minV) * step) / 4
            : maxV - ((maxV - minV) * step) / 4;
          if (showGrid) {
            ctx.strokeStyle = gridCol;
            ctx.lineWidth = 1;
            ctx.beginPath();
            ctx.moveTo(pad.left, y);
            ctx.lineTo(width - pad.right, y);
            ctx.stroke();
          }
          if (showYAxis) {
            ctx.fillStyle = mutedText;
            ctx.fillText(fmtValue(val, opts, true, (maxV - minV) / 4), pad.left - 7, y + 4);
          }
        }
      }

      // Dashed baseline or reference line (e.g. avg pace)
      const by = yOf(baseline);
      if (by >= pad.top && by <= pad.top + plotH) {
        ctx.save();
        ctx.setLineDash([4, 4]);
        ctx.strokeStyle = opts.refColor || mutedLine;
        ctx.lineWidth = 1.25;
        ctx.beginPath();
        ctx.moveTo(pad.left, by);
        ctx.lineTo(width - pad.right, by);
        ctx.stroke();
        ctx.restore();
        if (opts.refLabel) {
          ctx.fillStyle = opts.refColor || mutedText;
          ctx.font = "10px Inter, sans-serif";
          ctx.textAlign = "left";
          ctx.fillText(opts.refLabel, pad.left + 6, Math.max(pad.top + 10, by - 4));
        }
      }

      // Support optional multi-series overlay (e.g., disc golf multi-player +/- trajectories)
      if (Array.isArray(opts.multiSeries) && opts.multiSeries.length) {
        const allMulti = [];
        opts.multiSeries.forEach((ms) => {
          for (let i = sIdx; i <= eIdx; i++) {
            const v = Number((ms.values || [])[i]);
            if (!Number.isNaN(v)) allMulti.push(v);
          }
        });
        const mmMin = allMulti.length ? Math.min(...allMulti) : -1;
        const mmMax = allMulti.length ? Math.max(...allMulti) : 1;
        const mmPad = Math.max(1, (mmMax - mmMin) * 0.14);
        const yM = (v) => pad.top + (1 - (v - (mmMin - mmPad)) / Math.max(1, (mmMax + mmPad) - (mmMin - mmPad))) * plotH;
        // Re-draw horizontal zero line & axis for multiSeries cleanly
        ctx.clearRect(0, 0, width, height);
        ctx.font = "10.5px Inter, sans-serif";
        ctx.textAlign = "right";
        for (let step = 0; step <= 4; step++) {
          const y = pad.top + (plotH * step) / 4;
          const v = (mmMax + mmPad) - (((mmMax + mmPad) - (mmMin - mmPad)) * step) / 4;
          if (showGrid) {
            ctx.strokeStyle = gridCol; ctx.lineWidth = 1;
            ctx.beginPath(); ctx.moveTo(pad.left, y); ctx.lineTo(width - pad.right, y); ctx.stroke();
          }
          if (showYAxis) {
            ctx.fillStyle = mutedText; ctx.fillText(fmtValue(v, opts, true, ((mmMax + mmPad) - (mmMin - mmPad)) / 4), pad.left - 7, y + 4);
          }
        }
        const zy = yM(0);
        if (zy >= pad.top && zy <= pad.top + plotH) {
          ctx.save(); ctx.setLineDash([4, 4]); ctx.strokeStyle = mutedLine;
          ctx.beginPath(); ctx.moveTo(pad.left, zy); ctx.lineTo(width - pad.right, zy); ctx.stroke(); ctx.restore();
        }
        opts.multiSeries.forEach((ms) => {
          const mpts = [];
          for (let i = 0; i < visPts.length; i++) {
            const v = Number((ms.values || [])[sIdx + i]);
            if (!Number.isNaN(v)) mpts.push([xOf(i), yM(v)]);
          }
          ctx.beginPath(); ctx.strokeStyle = ms.color || "#3b82f6"; ctx.lineWidth = 2.2;
          tracePath(ctx, mpts, smooth); ctx.stroke();
          if (showPoints || visPts.length <= 24) {
            mpts.forEach(([px, py]) => {
              ctx.beginPath(); ctx.fillStyle = ms.color || "#3b82f6"; ctx.arc(px, py, 2.8, 0, Math.PI * 2); ctx.fill();
            });
          }
        });
        const localHover = hoverGlobalIdx !== null && hoverGlobalIdx >= sIdx && hoverGlobalIdx <= eIdx ? hoverGlobalIdx - sIdx : -1;
        if (localHover >= 0) {
          const hx = xOf(localHover);
          ctx.save(); ctx.setLineDash([3, 3]); ctx.strokeStyle = mutedText;
          ctx.beginPath(); ctx.moveTo(hx, pad.top); ctx.lineTo(hx, height - pad.bottom); ctx.stroke(); ctx.restore();
        }
        ctx.fillStyle = mutedText; ctx.font = "10.5px Inter, sans-serif";
        const every = Math.max(1, Math.ceil(visPts.length / 8));
        visPts.forEach((p, i) => {
          if (i % every === 0 || i === visPts.length - 1) {
            ctx.textAlign = "center";
            ctx.fillText(p.label || p.date || "", xOf(i), height - 7);
          }
        });
        return;
      }

      const localHover = hoverGlobalIdx !== null && hoverGlobalIdx >= sIdx && hoverGlobalIdx <= eIdx ? hoverGlobalIdx - sIdx : null;
      const activeEnd = localHover !== null ? localHover : visPts.length - 1;
      const activePts = [];
      for (let i = 0; i <= activeEnd; i++) activePts.push([xOf(i), yOf(visVals[i])]);

      if (drawArea && activePts.length) {
        const grad = ctx.createLinearGradient(0, pad.top, 0, height - pad.bottom);
        const rgb = hexToRgb(strokeColor);
        grad.addColorStop(0, `rgba(${rgb}, 0.22)`);
        grad.addColorStop(1, `rgba(${rgb}, 0.0)`);
        ctx.beginPath();
        ctx.moveTo(activePts[0][0], height - pad.bottom);
        tracePath(ctx, activePts, smooth);
        ctx.lineTo(activePts[activePts.length - 1][0], height - pad.bottom);
        ctx.closePath();
        ctx.fillStyle = grad;
        ctx.fill();
      }

      ctx.beginPath();
      ctx.strokeStyle = strokeColor;
      ctx.lineWidth = 2.3;
      ctx.lineJoin = "round";
      ctx.lineCap = "round";
      tracePath(ctx, activePts, smooth);
      ctx.stroke();

      if (localHover !== null && activeEnd < visPts.length - 1) {
        const restPts = [];
        for (let i = activeEnd; i < visPts.length; i++) restPts.push([xOf(i), yOf(visVals[i])]);
        ctx.save();
        ctx.globalAlpha = 0.25;
        ctx.beginPath();
        ctx.strokeStyle = strokeColor;
        ctx.lineWidth = 2;
        tracePath(ctx, restPts, smooth);
        ctx.stroke();
        ctx.restore();
      }

      if (showPoints || visPts.length <= 16) {
        ctx.fillStyle = strokeColor;
        for (let i = 0; i < visPts.length; i++) {
          ctx.beginPath();
          ctx.arc(xOf(i), yOf(visVals[i]), 2.6, 0, Math.PI * 2);
          ctx.fill();
        }
      }

      // X-axis sparse labels
      ctx.fillStyle = mutedText;
      ctx.font = "11px Inter, sans-serif";
      const labelStep = Math.max(1, Math.floor(visPts.length / 6));
      for (let i = 0; i < visPts.length; i += labelStep) {
        const lbl = visPts[i].label || visPts[i].date || "";
        ctx.textAlign = i === 0 ? "left" : (i >= visPts.length - 2 ? "right" : "center");
        ctx.fillText(lbl, xOf(i), height - 6);
      }
      if (visPts.length > 1) {
        ctx.textAlign = "right";
        ctx.fillText(visPts[visPts.length - 1].label || visPts[visPts.length - 1].date || "", xOf(visPts.length - 1), height - 6);
      }

      // Crosshair & dot
      const dotLocal = localHover !== null ? localHover : visPts.length - 1;
      const dotGlobal = sIdx + dotLocal;
      const dx = xOf(dotLocal);
      const dy = yOf(visVals[dotLocal]);

      if (localHover !== null) {
        ctx.save();
        ctx.strokeStyle = mutedText;
        ctx.globalAlpha = 0.55;
        ctx.lineWidth = 1;
        ctx.beginPath();
        ctx.moveTo(dx, pad.top);
        ctx.lineTo(dx, height - pad.bottom);
        ctx.stroke();
        ctx.restore();

        if (opts.tooltipEl) {
          const p = points[dotGlobal];
          const extra = opts.tooltipExtra ? opts.tooltipExtra(p, dotGlobal) : "";
          opts.tooltipEl.innerHTML = `<div style="font-weight:700;margin-bottom:2px">${esc(p.label || p.date || "")}</div><div class="num" style="color:${strokeColor}">${fmtValue(visVals[dotLocal], opts, false)}</div>${extra ? `<div class="muted" style="font-size:11px;margin-top:2px">${extra}</div>` : ""}`;
          opts.tooltipEl.style.display = "block";
          opts.tooltipEl.style.left = Math.min(width - opts.tooltipEl.offsetWidth - 8, Math.max(8, dx - opts.tooltipEl.offsetWidth / 2)) + "px";
          opts.tooltipEl.style.top = "8px";
        }
      } else if (opts.tooltipEl) {
        opts.tooltipEl.style.display = "none";
      }

      ctx.beginPath();
      ctx.fillStyle = strokeColor;
      ctx.globalAlpha = 0.26;
      ctx.arc(dx, dy, localHover !== null ? 9 : 7, 0, Math.PI * 2);
      ctx.fill();
      ctx.globalAlpha = 1;
      ctx.beginPath();
      ctx.fillStyle = strokeColor;
      ctx.arc(dx, dy, 4.2, 0, Math.PI * 2);
      ctx.fill();
    }

    syncToolbar();
    render(opts.externalHoverIdx !== undefined ? opts.externalHoverIdx : null);

    let dragState = null;
    function getGlobalIdx(clientX) {
      const rect = canvas.getBoundingClientRect();
      const x = clientX - rect.left;
      const sIdx = canZoom ? zState.start : 0;
      const eIdx = canZoom ? zState.end : points.length - 1;
      const visLen = eIdx - sIdx + 1;
      if (visLen <= 1) return sIdx;
      const frac = Math.max(0, Math.min(1, (x - pad.left) / Math.max(1, plotW)));
      return sIdx + Math.round(frac * (visLen - 1));
    }

    function handleMove(clientX) {
      const best = getGlobalIdx(clientX);
      render(best);
      if (opts.onHover) opts.onHover(points[best], valsAll[0], best);
      if (opts.onHoverIndex) opts.onHoverIndex(best);
    }

    canvas.style.cursor = canZoom && (zState.start > 0 || zState.end < points.length - 1) ? "grab" : "crosshair";
    canvas.onmousedown = (e) => {
      if (!canZoom || (zState.start === 0 && zState.end >= points.length - 1)) return;
      dragState = { startX: e.clientX, origStart: zState.start, origEnd: zState.end };
      canvas.style.cursor = "grabbing";
    };
    canvas.onmousemove = (e) => {
      if (dragState) {
        const dx = e.clientX - dragState.startX;
        const span = dragState.origEnd - dragState.origStart + 1;
        const shift = Math.round((-dx / Math.max(1, plotW)) * (span - 1));
        const ns = Math.max(0, Math.min(points.length - span, dragState.origStart + shift));
        if (ns !== zState.start) {
          zState.start = ns;
          zState.end = ns + span - 1;
          syncToolbar();
          render(null);
          if (opts.onZoomChange) opts.onZoomChange(zState.start, zState.end, points.length);
        }
        return;
      }
      handleMove(e.clientX);
    };
    canvas.onmouseup = () => {
      dragState = null;
      canvas.style.cursor = canZoom && (zState.start > 0 || zState.end < points.length - 1) ? "grab" : "crosshair";
    };
    canvas.onwheel = (e) => {
      if (!canZoom) return;
      e.preventDefault();
      const rect = canvas.getBoundingClientRect();
      const anchor = Math.max(0, Math.min(1, (e.clientX - rect.left - pad.left) / Math.max(1, plotW)));
      zoomAround(e.deltaY < 0 ? 0.72 : 1.38, anchor);
      canvas.style.cursor = zState.start > 0 || zState.end < points.length - 1 ? "grab" : "crosshair";
    };
    canvas.ondblclick = () => {
      resetZoom();
      canvas.style.cursor = "crosshair";
    };
    canvas.ontouchmove = (e) => { if (e.touches && e.touches[0]) handleMove(e.touches[0].clientX); };
    canvas.onmouseleave = () => {
      dragState = null;
      canvas.style.cursor = canZoom && (zState.start > 0 || zState.end < points.length - 1) ? "grab" : "crosshair";
      render(null);
      if (opts.onHover) opts.onHover(null, valsAll[0], -1);
      if (opts.onHoverIndex) opts.onHoverIndex(-1);
    };
    canvas.ontouchend = () => {
      render(null);
      if (opts.onHover) opts.onHover(null, valsAll[0], -1);
      if (opts.onHoverIndex) opts.onHoverIndex(-1);
    };
  }

  /**
   * Grouped Bar / Line / Area Chart with universal pan/zoom, customizable formatting & hover tooltip.
   */
  function drawBarChart(canvas, opts) {
    if (!canvas) return;
    opts = opts || {};
    const labels = opts.labels || [];
    const series = opts.series || [];
    const height = opts.height || 220;
    const chartType = opts.chartType || "bar";
    const showGrid = opts.showGrid !== undefined ? opts.showGrid : globalPrefs.showGrid;
    const smooth = opts.smooth !== undefined ? opts.smooth : globalPrefs.smoothLines;
    const showPoints = opts.showPoints !== undefined ? opts.showPoints : (chartType !== "bar" ? true : globalPrefs.showPoints);
    const { ctx, width } = setupCanvas(canvas, height);

    ctx.clearRect(0, 0, width, height);
    if (!labels.length || !series.length) {
      _attachZoomToolbar(canvas, false);
      ctx.fillStyle = cssVar("--text-muted", "#656f78");
      ctx.font = "13px Inter, sans-serif";
      ctx.textAlign = "center";
      ctx.fillText("No data yet", width / 2, height / 2);
      return;
    }

    const canZoom = opts.enableZoom !== false && labels.length >= 4;
    const zState = _getZoomState(canvas, labels.length);
    const minSpan = Math.min(labels.length, 2);
    const fmt = opts.valueFormat || "money";
    const pad = { top: 22, bottom: 28, left: fmt === "money" ? 52 : 54, right: 14 };
    const plotW = width - pad.left - pad.right;
    const plotH = height - pad.top - pad.bottom;
    const borderCol = cssVar("--border-subtle", "#1a1f23");
    const mutedText = cssVar("--text-muted", "#656f78");

    function zoomAround(factor, anchorFrac) {
      if (!canZoom) return;
      const curSpan = zState.end - zState.start + 1;
      const nextSpan = Math.max(minSpan, Math.min(labels.length, Math.round(curSpan * factor)));
      if (nextSpan === curSpan) return;
      const anchor = zState.start + (zState.end - zState.start) * anchorFrac;
      let ns = Math.round(anchor - (nextSpan - 1) * anchorFrac);
      ns = Math.max(0, Math.min(labels.length - nextSpan, ns));
      zState.start = ns;
      zState.end = ns + nextSpan - 1;
      syncToolbar();
      render(null);
      if (opts.onZoomChange) opts.onZoomChange(zState.start, zState.end, labels.length);
    }

    function resetZoom() {
      if (!canZoom) return;
      zState.start = 0;
      zState.end = labels.length - 1;
      syncToolbar();
      render(null);
      if (opts.onZoomChange) opts.onZoomChange(0, labels.length - 1, labels.length);
    }

    function syncToolbar() {
      const txt = _fmtZoomBadge(zState.start, zState.end, labels.length, (s, e) => `${labels[s]} → ${labels[e]}`);
      _attachZoomToolbar(
        canvas,
        canZoom,
        () => zoomAround(0.6, 0.5),
        () => zoomAround(1.65, 0.5),
        resetZoom,
        txt
      );
    }

    function render(hoverGlobal) {
      ctx.clearRect(0, 0, width, height);
      const sIdx = canZoom ? zState.start : 0;
      const eIdx = canZoom ? zState.end : labels.length - 1;
      const visLabels = labels.slice(sIdx, eIdx + 1);
      const groupW = plotW / visLabels.length;
      const barGap = 3;
      const innerPad = Math.max(4, groupW * 0.22);
      const barW = Math.max(4, (groupW - innerPad * 2 - barGap * (series.length - 1)) / series.length);
      const xCenter = (li) => pad.left + li * groupW + groupW / 2;

      let maxVal = 0;
      for (const s of series) {
        for (let i = sIdx; i <= eIdx; i++) {
          const av = Math.abs(Number(s.values[i] || 0));
          if (av > maxVal) maxVal = av;
        }
      }
      if (maxVal <= 0) maxVal = fmt === "minutes" ? 60 : fmt === "miles" ? 10 : fmt === "percent" ? 100 : 10;
      maxVal *= 1.15;

      // Horizontal gridlines & formatted Y axis
      ctx.fillStyle = mutedText;
      ctx.font = "10.5px Inter, sans-serif";
      ctx.textAlign = "right";
      for (let step = 0; step <= 4; step++) {
        const y = pad.top + (plotH * step) / 4;
        const val = maxVal * (1 - step / 4);
        if (showGrid) {
          ctx.strokeStyle = borderCol;
          ctx.lineWidth = 1;
          ctx.beginPath();
          ctx.moveTo(pad.left, y);
          ctx.lineTo(width - pad.right, y);
          ctx.stroke();
        }
        ctx.fillText(fmtValue(val, opts, true, maxVal / 4), pad.left - 7, y + 4);
      }

      const hoverLocal = hoverGlobal !== null && hoverGlobal >= sIdx && hoverGlobal <= eIdx ? hoverGlobal - sIdx : null;
      if (hoverLocal !== null) {
        ctx.fillStyle = "rgba(255,255,255,0.045)";
        ctx.fillRect(pad.left + hoverLocal * groupW, pad.top, groupW, plotH);
      }

      if (chartType === "line" || chartType === "area") {
        series.forEach((s) => {
          const pts = visLabels.map((_, li) => {
            const val = Math.max(0, Number(s.values[sIdx + li] || 0));
            return [xCenter(li), pad.top + plotH - (val / maxVal) * plotH];
          });
          if (chartType === "area" && pts.length) {
            const grad = ctx.createLinearGradient(0, pad.top, 0, pad.top + plotH);
            const rgb = hexToRgb(s.color || "#00c805");
            grad.addColorStop(0, `rgba(${rgb}, 0.24)`);
            grad.addColorStop(1, `rgba(${rgb}, 0.0)`);
            ctx.beginPath();
            ctx.moveTo(pts[0][0], pad.top + plotH);
            tracePath(ctx, pts, smooth);
            ctx.lineTo(pts[pts.length - 1][0], pad.top + plotH);
            ctx.closePath();
            ctx.fillStyle = grad;
            ctx.fill();
          }
          ctx.beginPath();
          ctx.strokeStyle = s.color || "#00c805";
          ctx.lineWidth = 2.4;
          ctx.lineJoin = "round";
          ctx.lineCap = "round";
          tracePath(ctx, pts, smooth);
          ctx.stroke();

          if (showPoints) {
            pts.forEach(([px, py], li) => {
              ctx.beginPath();
              ctx.fillStyle = s.color || "#00c805";
              ctx.arc(px, py, hoverLocal === li ? 5 : 3, 0, Math.PI * 2);
              ctx.fill();
            });
          }
        });
      } else {
        visLabels.forEach((_, li) => {
          const gx = pad.left + li * groupW + innerPad;
          series.forEach((s, si) => {
            const val = Math.max(0, Number(s.values[sIdx + li] || 0));
            const bh = (val / maxVal) * plotH;
            const x = gx + si * (barW + barGap);
            const y = pad.top + plotH - bh;
            ctx.fillStyle = (s.colors && s.colors[sIdx + li]) || s.color;
            const r = Math.min(4, barW / 2, bh);
            ctx.beginPath();
            ctx.moveTo(x, y + bh);
            ctx.lineTo(x, y + r);
            ctx.quadraticCurveTo(x, y, x + r, y);
            ctx.lineTo(x + barW - r, y);
            ctx.quadraticCurveTo(x + barW, y, x + barW, y + r);
            ctx.lineTo(x + barW, y + bh);
            ctx.closePath();
            ctx.fill();
          });
        });
      }

      // X labels
      const showEvery = visLabels.length > 10 ? Math.ceil(visLabels.length / 8) : 1;
      visLabels.forEach((lbl, li) => {
        if (li % showEvery === 0 || li === visLabels.length - 1) {
          ctx.fillStyle = mutedText;
          ctx.font = "10.5px Inter, sans-serif";
          ctx.textAlign = "center";
          ctx.fillText(lbl, xCenter(li), height - 8);
        }
      });
    }

    syncToolbar();
    render(null);

    const tip = opts.tooltipEl;
    let dragState = null;
    canvas.style.cursor = canZoom && (zState.start > 0 || zState.end < labels.length - 1) ? "grab" : "crosshair";
    canvas.onmousedown = (e) => {
      if (!canZoom || (zState.start === 0 && zState.end >= labels.length - 1)) return;
      dragState = { startX: e.clientX, origStart: zState.start, origEnd: zState.end };
      canvas.style.cursor = "grabbing";
    };
    canvas.onmousemove = (e) => {
      if (dragState) {
        const dx = e.clientX - dragState.startX;
        const span = dragState.origEnd - dragState.origStart + 1;
        const shift = Math.round((-dx / Math.max(1, plotW)) * span);
        const ns = Math.max(0, Math.min(labels.length - span, dragState.origStart + shift));
        if (ns !== zState.start) {
          zState.start = ns;
          zState.end = ns + span - 1;
          syncToolbar();
          render(null);
          if (opts.onZoomChange) opts.onZoomChange(zState.start, zState.end, labels.length);
        }
        return;
      }
      const sIdx = canZoom ? zState.start : 0;
      const eIdx = canZoom ? zState.end : labels.length - 1;
      const visLen = eIdx - sIdx + 1;
      const groupW = plotW / visLen;
      const rect = canvas.getBoundingClientRect();
      const x = e.clientX - rect.left;
      const localIdx = Math.floor((x - pad.left) / groupW);
      if (localIdx < 0 || localIdx >= visLen) {
        render(null);
        if (tip) tip.style.display = "none";
        if (opts.onHoverIndex) opts.onHoverIndex(-1);
        return;
      }
      const globalIdx = sIdx + localIdx;
      render(globalIdx);
      if (opts.onHoverIndex) opts.onHoverIndex(globalIdx);
      if (tip) {
        const rows = series
          .map((s) => `<div style="display:flex;justify-content:space-between;gap:14px"><span style="color:${(s.colors && s.colors[globalIdx]) || s.color}">● ${esc(s.name)}</span><strong class="num">${fmtValue(s.values[globalIdx], opts, false)}</strong></div>`)
          .join("");
        tip.innerHTML = `<div style="font-weight:700;margin-bottom:4px">${esc(labels[globalIdx])}</div>${rows}`;
        tip.style.display = "block";
        const tx = Math.min(rect.width - tip.offsetWidth - 8, Math.max(8, x - tip.offsetWidth / 2));
        tip.style.left = tx + "px";
        tip.style.top = "8px";
      }
    };
    canvas.onmouseup = () => {
      dragState = null;
      canvas.style.cursor = canZoom && (zState.start > 0 || zState.end < labels.length - 1) ? "grab" : "crosshair";
    };
    canvas.onwheel = (e) => {
      if (!canZoom) return;
      e.preventDefault();
      const rect = canvas.getBoundingClientRect();
      const anchor = Math.max(0, Math.min(1, (e.clientX - rect.left - pad.left) / Math.max(1, plotW)));
      zoomAround(e.deltaY < 0 ? 0.72 : 1.38, anchor);
      canvas.style.cursor = zState.start > 0 || zState.end < labels.length - 1 ? "grab" : "crosshair";
    };
    canvas.ondblclick = () => {
      resetZoom();
      canvas.style.cursor = "crosshair";
    };
    canvas.onmouseleave = () => {
      dragState = null;
      canvas.style.cursor = canZoom && (zState.start > 0 || zState.end < labels.length - 1) ? "grab" : "crosshair";
      render(null);
      if (tip) tip.style.display = "none";
      if (opts.onHoverIndex) opts.onHoverIndex(-1);
    };
  }

  function renderDonutSVG(items, size, centerLabel, centerValue) {
    const s = size || 160;
    const stroke = 20;
    const r = (s - stroke) / 2;
    const c = 2 * Math.PI * r;
    const total = items.reduce((acc, it) => acc + Math.max(0, Number(it.value || 0)), 0);

    if (total <= 0) {
      return `<svg width="${s}" height="${s}" viewBox="0 0 ${s} ${s}">
        <circle cx="${s/2}" cy="${s/2}" r="${r}" fill="none" stroke="var(--surface-2)" stroke-width="${stroke}" />
        <text x="50%" y="52%" text-anchor="middle" fill="var(--text-muted)" font-size="12">No data</text>
      </svg>`;
    }

    let offset = 0;
    const segs = items
      .map((it, idx) => {
        const val = Math.max(0, Number(it.value || 0));
        const frac = val / total;
        const dash = frac * c;
        const col = it.color || PALETTE[idx % PALETTE.length];
        const seg = `<circle cx="${s/2}" cy="${s/2}" r="${r}" fill="none" stroke="${col}" stroke-width="${stroke}"
          stroke-dasharray="${dash.toFixed(2)} ${(c - dash).toFixed(2)}"
          stroke-dashoffset="${(-offset).toFixed(2)}"
          transform="rotate(-90 ${s/2} ${s/2})" />`;
        offset += dash;
        return seg;
      })
      .join("");

    const center = centerValue
      ? `<text x="50%" y="46%" text-anchor="middle" fill="var(--text-muted)" font-size="10.5" font-weight="600">${esc(centerLabel || "")}</text>
         <text x="50%" y="58%" text-anchor="middle" fill="var(--text)" font-size="16" font-weight="700">${esc(centerValue)}</text>`
      : "";

    return `<svg width="${s}" height="${s}" viewBox="0 0 ${s} ${s}">${segs}${center}</svg>`;
  }

  /**
   * High-DPI multi-series comparison line/area chart with Y-axis, grid, legend & hover readout.
   * opts: { height, labels, dates, series: [{ name, values, color, fill }], valueFormat, unit,
   *         showGrid, smooth, showPoints, onHoverIndex }
   */
  function drawMultiLineChart(canvas, opts) {
    if (!canvas) return;
    opts = opts || {};
    const labels = opts.labels || [];
    const dates = opts.dates || labels;
    const series = (opts.series || []).filter((s) => s && Array.isArray(s.values) && s.values.length);
    const height = opts.height || 235;
    const { ctx, width } = setupCanvas(canvas, height);
    ctx.clearRect(0, 0, width, height);
    if (!series.length || !labels.length) {
      ctx.fillStyle = cssVar("--text-muted", "#656f78");
      ctx.font = "13px Inter, sans-serif";
      ctx.textAlign = "center";
      ctx.fillText("No data yet for this period", width / 2, height / 2);
      return;
    }
    const allVals = [];
    series.forEach((s) => s.values.forEach((v) => { if (Number.isFinite(Number(v))) allVals.push(Number(v)); }));
    let minV = allVals.length ? Math.min(...allVals) : 0;
    let maxV = allVals.length ? Math.max(...allVals) : 10;
    if (Math.abs(maxV - minV) < 0.01) { minV -= 5; maxV += 5; }
    else { const m = (maxV - minV) * 0.12; minV -= m; maxV += m; }
    const showGrid = opts.showGrid !== false;
    const smooth = opts.smooth !== false;
    const pad = { top: 20, bottom: 26, left: 60, right: 14 };
    const plotW = width - pad.left - pad.right;
    const plotH = height - pad.top - pad.bottom;
    const n = labels.length;
    const xOf = (i) => (n === 1 ? pad.left + plotW / 2 : pad.left + (i / (n - 1)) * plotW);
    const yOf = (v) => pad.top + (1 - (v - minV) / (maxV - minV)) * plotH;
    const gridCol = cssVar("--border-subtle", "#1a1f23");
    const mutedText = cssVar("--text-muted", "#656f78");

    function render(hi) {
      ctx.clearRect(0, 0, width, height);
      if (showGrid) {
        ctx.strokeStyle = gridCol;
        ctx.lineWidth = 1;
        ctx.font = "10.5px Inter, sans-serif";
        ctx.fillStyle = mutedText;
        ctx.textAlign = "right";
        for (let g = 0; g <= 4; g++) {
          const val = minV + ((maxV - minV) * g) / 4;
          const y = yOf(val);
          ctx.beginPath(); ctx.moveTo(pad.left, y); ctx.lineTo(pad.left + plotW, y); ctx.stroke();
          ctx.fillText(fmtValue(val, opts, true, (maxV - minV) / 4), pad.left - 8, y + 3.5);
        }
      }
      // X-axis labels (up to 6 evenly spaced)
      ctx.fillStyle = mutedText;
      ctx.font = "10.5px Inter, sans-serif";
      ctx.textAlign = "center";
      const step = Math.max(1, Math.ceil(n / 6));
      for (let i = 0; i < n; i += step) {
        ctx.fillText(String(labels[i] || ""), xOf(i), height - 8);
      }
      if ((n - 1) % step !== 0) ctx.fillText(String(labels[n - 1] || ""), xOf(n - 1), height - 8);

      series.forEach((s) => {
        const pts = s.values.map((v, i) => [xOf(i), yOf(Number(v || 0))]);
        const col = s.color || "#00c805";
        if (s.fill && pts.length >= 2) {
          ctx.beginPath();
          tracePath(ctx, pts, smooth);
          ctx.lineTo(pts[pts.length - 1][0], pad.top + plotH);
          ctx.lineTo(pts[0][0], pad.top + plotH);
          ctx.closePath();
          const grad = ctx.createLinearGradient(0, pad.top, 0, pad.top + plotH);
          grad.addColorStop(0, `rgba(${hexToRgb(col)},0.18)`);
          grad.addColorStop(1, `rgba(${hexToRgb(col)},0.01)`);
          ctx.fillStyle = grad;
          ctx.fill();
        }
        ctx.beginPath();
        tracePath(ctx, pts, smooth);
        ctx.strokeStyle = col;
        ctx.lineWidth = 2.2;
        ctx.lineJoin = "round";
        ctx.stroke();
        if (opts.showPoints && pts.length <= 40) {
          ctx.fillStyle = col;
          pts.forEach(([px, py]) => { ctx.beginPath(); ctx.arc(px, py, 2.5, 0, Math.PI * 2); ctx.fill(); });
        }
      });

      if (hi != null && hi >= 0 && hi < n) {
        const hx = xOf(hi);
        ctx.save();
        ctx.setLineDash([4, 4]);
        ctx.strokeStyle = cssVar("--border", "#334155");
        ctx.beginPath(); ctx.moveTo(hx, pad.top); ctx.lineTo(hx, pad.top + plotH); ctx.stroke();
        ctx.restore();
        series.forEach((s) => {
          const val = Number(s.values[hi] || 0);
          const py = yOf(val);
          ctx.fillStyle = s.color || "#00c805";
          ctx.beginPath(); ctx.arc(hx, py, 4.5, 0, Math.PI * 2); ctx.fill();
          ctx.strokeStyle = cssVar("--bg", "#0b0f14");
          ctx.lineWidth = 1.5;
          ctx.stroke();
        });
      }
    }
    render(null);
    canvas.onmousemove = (e) => {
      const rect = canvas.getBoundingClientRect();
      const x = e.clientX - rect.left;
      const frac = Math.max(0, Math.min(1, (x - pad.left) / Math.max(1, plotW)));
      const idx = Math.round(frac * (n - 1));
      render(idx);
      if (opts.onHoverIndex) opts.onHoverIndex(idx, dates[idx]);
    };
    canvas.onmouseleave = () => {
      render(null);
      if (opts.onHoverIndex) opts.onHoverIndex(-1, null);
    };
  }

  return {
    PALETTE,
    setGlobalPrefs,
    drawRobinhoodLine,
    drawMultiLineChart,
    drawBarChart,
    renderDonutSVG,
    fmtMoney,
    fmtPace,
    fmtValue,
    attachZoomToolbar: _attachZoomToolbar,
  };
})();
