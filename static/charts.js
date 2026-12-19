/* Custom High-DPI Robinhood-style interactive Canvas & SVG charts (zero external deps). */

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

  function cssVar(name, fallback) {
    return getComputedStyle(document.documentElement).getPropertyValue(name).trim() || fallback;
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
    return `${sign}$${abs.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
  }

  /**
   * Robinhood-style interactive line chart with dashed baseline and real-time scrubbing crosshair.
   * opts: { height, points: [{label, date, value, ...}], valueKey, color, onHover(point|null), showArea }
   */
  function drawRobinhoodLine(canvas, opts) {
    if (!canvas) return;
    const points = opts.points || [];
    const height = opts.height || 230;
    const valueKey = opts.valueKey || "value";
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
    const isPos = lastVal >= baseline;
    const strokeColor = opts.color || (isPos ? cssVar("--green", "#00c805") : cssVar("--red", "#ff5000"));
    const mutedLine = cssVar("--border", "#23292e");
    const mutedText = cssVar("--text-muted", "#656f78");

    const pad = { top: 18, bottom: 26, left: 6, right: 6 };
    const plotW = width - pad.left - pad.right;
    const plotH = height - pad.top - pad.bottom;

    let minV = Math.min(...vals, baseline);
    let maxV = Math.max(...vals, baseline);
    if (Math.abs(maxV - minV) < 1) {
      minV -= 10;
      maxV += 10;
    } else {
      const margin = (maxV - minV) * 0.1;
      minV -= margin;
      maxV += margin;
    }

    const xOf = (i) =>
      points.length === 1 ? pad.left + plotW / 2 : pad.left + (i / (points.length - 1)) * plotW;
    const yOf = (v) => pad.top + (1 - (v - minV) / (maxV - minV)) * plotH;

    function render(hoverIdx) {
      ctx.clearRect(0, 0, width, height);

      // Dashed baseline (opening value)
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

      // Soft gradient area under active line
      if (opts.showArea !== false) {
        const grad = ctx.createLinearGradient(0, pad.top, 0, height - pad.bottom);
        const rgb = strokeColor.startsWith("#00") ? "0,200,5" : (strokeColor.startsWith("#ff") || strokeColor.startsWith("#e0") ? "255,80,0" : "59,130,246");
        grad.addColorStop(0, `rgba(${rgb}, 0.18)`);
        grad.addColorStop(1, `rgba(${rgb}, 0.0)`);
        ctx.beginPath();
        ctx.moveTo(xOf(0), height - pad.bottom);
        for (let i = 0; i <= activeEnd; i++) {
          ctx.lineTo(xOf(i), yOf(vals[i]));
        }
        ctx.lineTo(xOf(activeEnd), height - pad.bottom);
        ctx.closePath();
        ctx.fillStyle = grad;
        ctx.fill();
      }

      // Main line (bright up to hoverIdx)
      ctx.beginPath();
      ctx.strokeStyle = strokeColor;
      ctx.lineWidth = 2.3;
      ctx.lineJoin = "round";
      ctx.lineCap = "round";
      for (let i = 0; i <= activeEnd; i++) {
        const x = xOf(i);
        const y = yOf(vals[i]);
        if (i === 0) ctx.moveTo(x, y);
        else ctx.lineTo(x, y);
      }
      ctx.stroke();

      // Faded remainder when scrubbing
      if (hoverIdx !== null && activeEnd < points.length - 1) {
        ctx.save();
        ctx.globalAlpha = 0.25;
        ctx.beginPath();
        ctx.strokeStyle = strokeColor;
        ctx.lineWidth = 2;
        ctx.moveTo(xOf(activeEnd), yOf(vals[activeEnd]));
        for (let i = activeEnd + 1; i < points.length; i++) {
          ctx.lineTo(xOf(i), yOf(vals[i]));
        }
        ctx.stroke();
        ctx.restore();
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
        ctx.strokeStyle = cssVar("--text-muted", "#656f78");
        ctx.globalAlpha = 0.55;
        ctx.lineWidth = 1;
        ctx.beginPath();
        ctx.moveTo(dx, pad.top);
        ctx.lineTo(dx, height - pad.bottom);
        ctx.stroke();
        ctx.restore();
      }

      // Halo + dot
      ctx.beginPath();
      ctx.fillStyle = strokeColor;
      ctx.globalAlpha = 0.28;
      ctx.arc(dx, dy, hoverIdx !== null ? 9 : 7, 0, Math.PI * 2);
      ctx.fill();
      ctx.globalAlpha = 1;
      ctx.beginPath();
      ctx.fillStyle = strokeColor;
      ctx.arc(dx, dy, 4.2, 0, Math.PI * 2);
      ctx.fill();
    }

    render(null);

    // Interactive mouse scrubbing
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
    canvas.ontouchmove = (e) => {
      if (e.touches && e.touches[0]) handleMove(e.touches[0].clientX);
    };
    canvas.onmouseleave = () => {
      render(null);
      if (opts.onHover) opts.onHover(null, baseline, -1);
    };
    canvas.ontouchend = () => {
      render(null);
      if (opts.onHover) opts.onHover(null, baseline, -1);
    };
  }

  /**
   * Grouped Bar Chart with hover tooltip (for Income vs Spending, Spark Base vs Tips, etc.)
   * opts: { height, labels, series: [{name, values, color}], tooltipEl }
   */
  function drawBarChart(canvas, opts) {
    if (!canvas) return;
    const labels = opts.labels || [];
    const series = opts.series || [];
    const height = opts.height || 220;
    const { ctx, width } = setupCanvas(canvas, height);

    ctx.clearRect(0, 0, width, height);
    if (!labels.length || !series.length) {
      ctx.fillStyle = cssVar("--text-muted", "#656f78");
      ctx.font = "13px Inter, sans-serif";
      ctx.textAlign = "center";
      ctx.fillText("No data yet", width / 2, height / 2);
      return;
    }

    const pad = { top: 18, bottom: 28, left: 48, right: 12 };
    const plotW = width - pad.left - pad.right;
    const plotH = height - pad.top - pad.bottom;

    let maxVal = 0;
    for (const s of series) {
      for (const v of s.values) {
        if (Math.abs(v) > maxVal) maxVal = Math.abs(v);
      }
    }
    if (maxVal < 10) maxVal = 100;
    maxVal *= 1.12;

    const borderCol = cssVar("--border-subtle", "#1a1f23");
    const mutedText = cssVar("--text-muted", "#656f78");
    const groupW = plotW / labels.length;
    const barGap = 3;
    const innerPad = Math.max(4, groupW * 0.22);
    const barW = Math.max(4, (groupW - innerPad * 2 - barGap * (series.length - 1)) / series.length);

    function render(hoverGroup) {
      ctx.clearRect(0, 0, width, height);

      // Horizontal gridlines
      ctx.strokeStyle = borderCol;
      ctx.lineWidth = 1;
      ctx.fillStyle = mutedText;
      ctx.font = "10.5px Inter, sans-serif";
      ctx.textAlign = "right";
      for (let step = 0; step <= 4; step++) {
        const y = pad.top + (plotH * step) / 4;
        const val = maxVal * (1 - step / 4);
        ctx.beginPath();
        ctx.moveTo(pad.left, y);
        ctx.lineTo(width - pad.right, y);
        ctx.stroke();
        ctx.fillText(fmtMoney(val, true), pad.left - 7, y + 4);
      }

      // Highlight hovered group
      if (hoverGroup !== null && hoverGroup >= 0) {
        ctx.fillStyle = "rgba(255,255,255,0.04)";
        ctx.fillRect(pad.left + hoverGroup * groupW, pad.top, groupW, plotH);
      }

      // Bars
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

        // X label
        const showEvery = labels.length > 10 ? 2 : 1;
        if (i % showEvery === 0 || i === labels.length - 1) {
          ctx.fillStyle = mutedText;
          ctx.font = "10.5px Inter, sans-serif";
          ctx.textAlign = "center";
          ctx.fillText(lbl, pad.left + i * groupW + groupW / 2, height - 8);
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
        return;
      }
      render(idx);
      if (tip) {
        const rows = series
          .map((s) => `<div style="display:flex;justify-content:space-between;gap:14px"><span style="color:${s.color}">● ${s.name}</span><strong class="num">${fmtMoney(s.values[idx])}</strong></div>`)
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
    };
  }

  /**
   * Clean SVG Donut Chart with legend HTML helper.
   */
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
    drawRobinhoodLine,
    drawBarChart,
    renderDonutSVG,
    fmtMoney,
  };
})();
