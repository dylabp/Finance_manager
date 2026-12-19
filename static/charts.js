/* Custom High-DPI interactive Canvas & SVG charts (zero external deps).
 * Supports Bar, Line, and Area chart types, custom value formatters (money, miles,
 * minutes, pace, score, percent, number), smoothing, dots, and grid toggles.
 */

window.PulseCharts = (function () {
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

  function fmtMoney(v, compact) {
    const n = Number(v || 0);
    const sign = n < 0 ? "-" : "";
    const abs = Math.abs(n);
    if (compact && abs >= 1000) {
      return `${sign}$${(abs / 1000).toFixed(abs >= 10000 ? 0 : 1)}k`;
    }
    return `${sign}$${abs.toLocaleString("en-US", { minimumFractionDigits: compact ? 0 : 2, maximumFractionDigits: compact ? 0 : 2 })}`;
  }

  function fmtPace(sec) {
    const s = Math.max(0, Math.round(Number(sec || 0)));
    if (!s) return "—";
    return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}/mi`;
  }

  function fmtValue(v, opts, compact) {
    if (opts && typeof opts.formatValue === "function") return opts.formatValue(v, compact);
    const fmt = (opts && opts.valueFormat) || "money";
    const unit = (opts && opts.unit) || "";
    const n = Number(v || 0);
    if (fmt === "pace") return fmtPace(n);
    if (fmt === "minutes") {
      return compact ? `${Math.round(n)}m` : `${Math.round(n).toLocaleString("en-US")} min`;
    }
    if (fmt === "miles") {
      return `${n.toFixed(compact && n >= 10 ? 0 : 1)} mi`;
    }
    if (fmt === "score" || fmt === "integer") {
      return `${Math.round(n).toLocaleString("en-US")}${unit}`;
    }
    if (fmt === "percent") {
      return `${n.toFixed(compact ? 0 : 1)}%`;
    }
    if (fmt === "number") {
      return `${Math.abs(n) >= 100 ? Math.round(n).toLocaleString("en-US") : Number(n.toFixed(1))}${unit}`;
    }
    return fmtMoney(n, compact);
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
        onHoverIndex: (idx) => {
          if (opts.onHover) opts.onHover(idx >= 0 ? points[idx] : null, points.length ? Number(points[0][valueKey] || 0) : 0, idx);
        },
      });
    }

    const { ctx, width } = setupCanvas(canvas, height);
    ctx.clearRect(0, 0, width, height);
    if (!points.length) {
      ctx.fillStyle = cssVar("--text-muted", "#656f78");
      ctx.font = "13px Inter, sans-serif";
      ctx.textAlign = "center";
      ctx.fillText("No data yet for this period", width / 2, height / 2);
      return;
    }

    const vals = points.map((p) => Number(p[valueKey] || 0));
    const baseline = vals[0];
    const lastVal = vals[vals.length - 1];
    const isPos = opts.invertTrend ? lastVal <= baseline : lastVal >= baseline;
    const strokeColor = opts.color || (isPos ? cssVar("--green", "#00c805") : cssVar("--red", "#ff5000"));
    const mutedLine = cssVar("--border", "#23292e");
    const gridCol = cssVar("--border-subtle", "#1a1f23");
    const mutedText = cssVar("--text-muted", "#656f78");
    const showYAxis = Boolean(opts.showYAxis);
    const showGrid = opts.showGrid !== undefined ? opts.showGrid : (showYAxis && globalPrefs.showGrid);
    const smooth = opts.smooth !== undefined ? opts.smooth : globalPrefs.smoothLines;
    const showPoints = opts.showPoints !== undefined ? opts.showPoints : globalPrefs.showPoints;
    const drawArea = chartType === "area" && opts.showArea !== false;

    const pad = { top: 18, bottom: 26, left: showYAxis ? 54 : 8, right: 10 };
    const plotW = width - pad.left - pad.right;
    const plotH = height - pad.top - pad.bottom;

    let minV = Math.min(...vals, baseline);
    let maxV = Math.max(...vals, baseline);
    if (Math.abs(maxV - minV) < 0.01) {
      minV -= 5;
      maxV += 5;
    } else {
      const margin = (maxV - minV) * 0.12;
      minV -= margin;
      maxV += margin;
    }

    const xOf = (i) =>
      points.length === 1 ? pad.left + plotW / 2 : pad.left + (i / (points.length - 1)) * plotW;
    const yOf = (v) => pad.top + (1 - (v - minV) / (maxV - minV)) * plotH;

    function render(hoverIdx) {
      ctx.clearRect(0, 0, width, height);

      if (showGrid || showYAxis) {
        ctx.font = "10.5px Inter, sans-serif";
        ctx.textAlign = "right";
        for (let step = 0; step <= 4; step++) {
          const y = pad.top + (plotH * step) / 4;
          const val = maxV - ((maxV - minV) * step) / 4;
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
            ctx.fillText(fmtValue(val, opts, true), pad.left - 7, y + 4);
          }
        }
      }

      // Dashed baseline
      const by = yOf(baseline);
      ctx.save();
      ctx.setLineDash([4, 4]);
      ctx.strokeStyle = mutedLine;
      ctx.lineWidth = 1.25;
      ctx.beginPath();
      ctx.moveTo(pad.left, by);
      ctx.lineTo(width - pad.right, by);
      ctx.stroke();
      ctx.restore();

      const activeEnd = hoverIdx !== null && hoverIdx >= 0 ? hoverIdx : points.length - 1;
      const activePts = [];
      for (let i = 0; i <= activeEnd; i++) activePts.push([xOf(i), yOf(vals[i])]);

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

      if (hoverIdx !== null && activeEnd < points.length - 1) {
        const restPts = [];
        for (let i = activeEnd; i < points.length; i++) restPts.push([xOf(i), yOf(vals[i])]);
        ctx.save();
        ctx.globalAlpha = 0.25;
        ctx.beginPath();
        ctx.strokeStyle = strokeColor;
        ctx.lineWidth = 2;
        tracePath(ctx, restPts, smooth);
        ctx.stroke();
        ctx.restore();
      }

      if (showPoints) {
        ctx.fillStyle = strokeColor;
        for (let i = 0; i < points.length; i++) {
          ctx.beginPath();
          ctx.arc(xOf(i), yOf(vals[i]), 2.6, 0, Math.PI * 2);
          ctx.fill();
        }
      }

      // X-axis sparse labels
      ctx.fillStyle = mutedText;
      ctx.font = "11px Inter, sans-serif";
      const labelStep = Math.max(1, Math.floor(points.length / 5));
      for (let i = 0; i < points.length; i += labelStep) {
        const lbl = points[i].label || "";
        ctx.textAlign = i === 0 ? "left" : (i >= points.length - 2 ? "right" : "center");
        ctx.fillText(lbl, xOf(i), height - 6);
      }
      if (points.length > 1) {
        ctx.textAlign = "right";
        ctx.fillText(points[points.length - 1].label || "", xOf(points.length - 1), height - 6);
      }

      // Crosshair & dot
      const dotIdx = hoverIdx !== null && hoverIdx >= 0 ? hoverIdx : points.length - 1;
      const dx = xOf(dotIdx);
      const dy = yOf(vals[dotIdx]);

      if (hoverIdx !== null) {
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
          const p = points[dotIdx];
          opts.tooltipEl.innerHTML = `<div style="font-weight:700;margin-bottom:2px">${p.label || p.date || ""}</div><div class="num" style="color:${strokeColor}">${fmtValue(vals[dotIdx], opts, false)}</div>`;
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
      ctx.arc(dx, dy, hoverIdx !== null ? 9 : 7, 0, Math.PI * 2);
      ctx.fill();
      ctx.globalAlpha = 1;
      ctx.beginPath();
      ctx.fillStyle = strokeColor;
      ctx.arc(dx, dy, 4.2, 0, Math.PI * 2);
      ctx.fill();
    }

    render(null);

    function handleMove(clientX) {
      const rect = canvas.getBoundingClientRect();
      const x = clientX - rect.left;
      let best = 0;
      let bestDist = Infinity;
      for (let i = 0; i < points.length; i++) {
        const d = Math.abs(xOf(i) - x);
        if (d < bestDist) {
          bestDist = d;
          best = i;
        }
      }
      render(best);
      if (opts.onHover) opts.onHover(points[best], baseline, best);
    }

    canvas.onmousemove = (e) => handleMove(e.clientX);
    canvas.ontouchmove = (e) => { if (e.touches && e.touches[0]) handleMove(e.touches[0].clientX); };
    canvas.onmouseleave = () => { render(null); if (opts.onHover) opts.onHover(null, baseline, -1); };
    canvas.ontouchend = () => { render(null); if (opts.onHover) opts.onHover(null, baseline, -1); };
  }

  /**
   * Grouped Bar / Line / Area Chart with customizable value formatting & hover tooltip.
   * opts: { height, labels, series: [{name, values, color}], tooltipEl, chartType: 'bar'|'line'|'area',
   *         valueFormat: 'money'|'minutes'|'miles'|'pace'|'integer'|'percent'|'number', unit, formatValue,
   *         showGrid, smooth, showPoints, onHoverIndex }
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
      ctx.fillStyle = cssVar("--text-muted", "#656f78");
      ctx.font = "13px Inter, sans-serif";
      ctx.textAlign = "center";
      ctx.fillText("No data yet", width / 2, height / 2);
      return;
    }

    const fmt = opts.valueFormat || "money";
    const pad = { top: 18, bottom: 28, left: fmt === "money" ? 52 : 54, right: 14 };
    const plotW = width - pad.left - pad.right;
    const plotH = height - pad.top - pad.bottom;

    let maxVal = 0;
    for (const s of series) {
      for (const v of s.values) {
        if (Math.abs(Number(v || 0)) > maxVal) maxVal = Math.abs(Number(v || 0));
      }
    }
    if (maxVal <= 0) maxVal = fmt === "minutes" ? 60 : fmt === "miles" ? 10 : fmt === "percent" ? 100 : 10;
    maxVal *= 1.15;

    const borderCol = cssVar("--border-subtle", "#1a1f23");
    const mutedText = cssVar("--text-muted", "#656f78");
    const groupW = plotW / labels.length;
    const barGap = 3;
    const innerPad = Math.max(4, groupW * 0.22);
    const barW = Math.max(4, (groupW - innerPad * 2 - barGap * (series.length - 1)) / series.length);
    const xCenter = (i) => pad.left + i * groupW + groupW / 2;

    function render(hoverGroup) {
      ctx.clearRect(0, 0, width, height);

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
        ctx.fillText(fmtValue(val, opts, true), pad.left - 7, y + 4);
      }

      if (hoverGroup !== null && hoverGroup >= 0) {
        ctx.fillStyle = "rgba(255,255,255,0.045)";
        ctx.fillRect(pad.left + hoverGroup * groupW, pad.top, groupW, plotH);
      }

      if (chartType === "line" || chartType === "area") {
        series.forEach((s) => {
          const pts = labels.map((_, i) => {
            const val = Math.max(0, Number(s.values[i] || 0));
            return [xCenter(i), pad.top + plotH - (val / maxVal) * plotH];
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
            pts.forEach(([px, py], i) => {
              ctx.beginPath();
              ctx.fillStyle = s.color || "#00c805";
              ctx.arc(px, py, hoverGroup === i ? 5 : 3, 0, Math.PI * 2);
              ctx.fill();
            });
          }
        });
      } else {
        labels.forEach((lbl, i) => {
          const gx = pad.left + i * groupW + innerPad;
          series.forEach((s, si) => {
            const val = Math.max(0, Number(s.values[i] || 0));
            const bh = (val / maxVal) * plotH;
            const x = gx + si * (barW + barGap);
            const y = pad.top + plotH - bh;
            ctx.fillStyle = s.color;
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
      const showEvery = labels.length > 10 ? 2 : 1;
      labels.forEach((lbl, i) => {
        if (i % showEvery === 0 || i === labels.length - 1) {
          ctx.fillStyle = mutedText;
          ctx.font = "10.5px Inter, sans-serif";
          ctx.textAlign = "center";
          ctx.fillText(lbl, xCenter(i), height - 8);
        }
      });
    }

    render(null);

    const tip = opts.tooltipEl;
    canvas.onmousemove = (e) => {
      const rect = canvas.getBoundingClientRect();
      const x = e.clientX - rect.left;
      const idx = Math.floor((x - pad.left) / groupW);
      if (idx < 0 || idx >= labels.length) {
        render(null);
        if (tip) tip.style.display = "none";
        if (opts.onHoverIndex) opts.onHoverIndex(-1);
        return;
      }
      render(idx);
      if (opts.onHoverIndex) opts.onHoverIndex(idx);
      if (tip) {
        const rows = series
          .map((s) => `<div style="display:flex;justify-content:space-between;gap:14px"><span style="color:${s.color}">● ${s.name}</span><strong class="num">${fmtValue(s.values[idx], opts, false)}</strong></div>`)
          .join("");
        tip.innerHTML = `<div style="font-weight:700;margin-bottom:4px">${labels[idx]}</div>${rows}`;
        tip.style.display = "block";
        const tx = Math.min(rect.width - tip.offsetWidth - 8, Math.max(8, x - tip.offsetWidth / 2));
        tip.style.left = tx + "px";
        tip.style.top = "8px";
      }
    };
    canvas.onmouseleave = () => {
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
      ? `<text x="50%" y="46%" text-anchor="middle" fill="var(--text-muted)" font-size="10.5" font-weight="600">${centerLabel || ""}</text>
         <text x="50%" y="58%" text-anchor="middle" fill="var(--text)" font-size="16" font-weight="700">${centerValue}</text>`
      : "";

    return `<svg width="${s}" height="${s}" viewBox="0 0 ${s} ${s}">${segs}${center}</svg>`;
  }

  return {
    PALETTE,
    setGlobalPrefs,
    drawRobinhoodLine,
    drawBarChart,
    renderDonutSVG,
    fmtMoney,
    fmtPace,
    fmtValue,
  };
})();
