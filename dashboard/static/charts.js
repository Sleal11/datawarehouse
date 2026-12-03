/*
 * Gráficos SVG del panel MoviGo (sin dependencias).
 *
 * Reglas de diseño aplicadas:
 *  - un solo eje Y por gráfico; cuadrícula de 1px, sólida y discreta
 *  - barras de 24px como máximo, extremo de datos redondeado (4px) y base recta
 *  - 2px de separación (color de superficie) entre segmentos y barras contiguas
 *  - líneas de 2px; marcadores de 8px con anillo de 2px del color de superficie
 *  - leyenda para 2+ series y etiquetas directas selectivas (sólo el final de cada línea)
 *  - textos en tinta de texto, nunca en el color de la serie
 *  - tooltips construidos con textContent; también accesibles con el teclado
 */
(function () {
  "use strict";

  const NS = "http://www.w3.org/2000/svg";
  const GAP = 2;          // separación entre marcas contiguas
  const BAR_MAX = 24;     // grosor máximo de barra
  const RADIUS = 4;       // redondeo del extremo de datos

  // ------------------------------------------------------------------ utilidades
  function svgEl(tag, attrs, parent) {
    const n = document.createElementNS(NS, tag);
    if (attrs) for (const k in attrs) n.setAttribute(k, attrs[k]);
    if (parent) parent.appendChild(n);
    return n;
  }

  function paint(node, prop, color) {
    node.style.setProperty(prop, color);
    return node;
  }

  let measureCtx = null;
  function textWidth(text, size) {
    if (!measureCtx) measureCtx = document.createElement("canvas").getContext("2d");
    const family = getComputedStyle(document.body).fontFamily || "sans-serif";
    measureCtx.font = `${size || 12}px ${family}`;
    return measureCtx.measureText(String(text)).width;
  }

  function truncate(text, maxWidth, size) {
    let t = String(text);
    if (textWidth(t, size) <= maxWidth) return t;
    while (t.length > 1 && textWidth(`${t}…`, size) > maxWidth) t = t.slice(0, -1);
    return `${t.trimEnd()}…`;
  }

  function niceScale(maxValue, ticks) {
    const n = ticks || 4;
    if (!(maxValue > 0)) return { max: 1, step: 0.25 };
    const raw = maxValue / n;
    const mag = Math.pow(10, Math.floor(Math.log10(raw)));
    const norm = raw / mag;
    const step = (norm <= 1 ? 1 : norm <= 2 ? 2 : norm <= 2.5 ? 2.5 : norm <= 5 ? 5 : 10) * mag;
    return { max: Math.ceil(maxValue / step - 1e-9) * step, step };
  }

  // Barra vertical: base recta, extremo superior redondeado
  function columnPath(x, y, w, h) {
    const r = Math.min(RADIUS, w / 2, h);
    if (h <= 0) return "";
    return `M${x},${y + h}V${y + r}Q${x},${y} ${x + r},${y}H${x + w - r}Q${x + w},${y} ${x + w},${y + r}V${y + h}Z`;
  }

  // Barra horizontal: base izquierda recta; extremo derecho redondeado si `round`
  function rowPath(x, y, w, h, round) {
    if (w <= 0) return "";
    const r = round ? Math.min(RADIUS, h / 2, w) : 0;
    return `M${x},${y}H${x + w - r}Q${x + w},${y} ${x + w},${y + r}V${y + h - r}Q${x + w},${y + h} ${x + w - r},${y + h}H${x}Z`;
  }

  // ------------------------------------------------------------------ tooltip
  const tooltip = document.createElement("div");
  tooltip.className = "tooltip";
  tooltip.setAttribute("role", "status");
  tooltip.hidden = true;

  function ensureTooltip() {
    if (!tooltip.isConnected) document.body.appendChild(tooltip);
  }

  /** rows: [{color, value, label}] */
  function showTooltip(clientX, clientY, title, rows) {
    ensureTooltip();
    tooltip.replaceChildren();
    const head = document.createElement("div");
    head.className = "tooltip-title";
    head.textContent = title;
    tooltip.appendChild(head);
    for (const r of rows) {
      const row = document.createElement("div");
      row.className = "tooltip-row";
      if (r.color) {
        const key = document.createElement("span");
        key.className = "tooltip-key";
        paint(key, "background", r.color);
        row.appendChild(key);
      }
      const v = document.createElement("strong");
      v.textContent = r.value;
      row.appendChild(v);
      const l = document.createElement("span");
      l.className = "tooltip-label";
      l.textContent = r.label;
      row.appendChild(l);
      tooltip.appendChild(row);
    }
    tooltip.hidden = false;
    const pad = 14;
    const rect = tooltip.getBoundingClientRect();
    let left = clientX + pad;
    let top = clientY - rect.height - pad;
    if (left + rect.width > window.innerWidth - 8) left = clientX - rect.width - pad;
    if (left < 8) left = 8;
    if (top < 8) top = clientY + pad;
    tooltip.style.left = `${left}px`;
    tooltip.style.top = `${top}px`;
  }

  function hideTooltip() {
    tooltip.hidden = true;
  }

  function anchorOf(node) {
    const r = node.getBoundingClientRect();
    return [r.left + r.width / 2, r.top];
  }

  // ------------------------------------------------------------------ base común
  function prepare(container, height, label) {
    container.replaceChildren();
    const width = Math.max(container.clientWidth, 280);
    const svg = svgEl("svg", {
      width, height, viewBox: `0 0 ${width} ${height}`, role: "img", "aria-label": label || "",
      class: "chart-svg",
    });
    container.appendChild(svg);
    return { svg, width, height };
  }

  function yAxis(svg, scale, fmt, left, right, top, plotH) {
    const g = svgEl("g", { class: "axis" }, svg);
    for (let v = 0; v <= scale.max + 1e-9; v += scale.step) {
      const y = top + plotH - (v / scale.max) * plotH;
      svgEl("line", { x1: left, x2: right, y1: y, y2: y, class: v === 0 ? "baseline" : "grid" }, g);
      const t = svgEl("text", { x: left - 8, y: y + 4, "text-anchor": "end", class: "tick" }, g);
      t.textContent = fmt(v);
    }
  }

  function yAxisWidth(scale, fmt) {
    let w = 0;
    for (let v = 0; v <= scale.max + 1e-9; v += scale.step) w = Math.max(w, textWidth(fmt(v), 11));
    return Math.ceil(w) + 12;
  }

  function xLabels(svg, labels, xOf, y, plotW) {
    const widest = Math.max(...labels.map((l) => textWidth(l, 11))) + 10;
    const every = Math.max(1, Math.ceil((widest * labels.length) / plotW));
    const g = svgEl("g", { class: "axis" }, svg);
    labels.forEach((l, i) => {
      if (i % every !== 0 && i !== labels.length - 1) return;
      if (i === labels.length - 1 && i % every !== 0 && (i % every) < every * 0.6) return;
      const t = svgEl("text", { x: xOf(i), y, "text-anchor": "middle", class: "tick" }, g);
      t.textContent = l;
    });
  }

  // ------------------------------------------------------------------ línea
  /**
   * opts: { labels: [..], tooltipLabels?: [..], series: [{name, color, values}],
   *         fmt, axisFmt, height, ariaLabel }
   */
  function line(container, opts) {
    const height = opts.height || 280;
    const { svg, width } = prepare(container, height, opts.ariaLabel);
    const n = opts.labels.length;
    if (!n) return;
    const all = opts.series.flatMap((s) => s.values.filter((v) => v != null));
    const scale = niceScale(Math.max(0, ...all));
    const axisFmt = opts.axisFmt || opts.fmt;

    // Etiquetas directas al final de cada línea (nombre de la serie)
    const endW = Math.max(...opts.series.map((s) => textWidth(s.name, 12))) + 18;
    const top = 12, bottom = 28;
    const left = yAxisWidth(scale, axisFmt);
    const right = width - endW;
    const plotW = right - left, plotH = height - top - bottom;
    const xOf = (i) => (n === 1 ? left + plotW / 2 : left + (i / (n - 1)) * plotW);
    const yOf = (v) => top + plotH - (v / scale.max) * plotH;

    yAxis(svg, scale, axisFmt, left, right, top, plotH);
    xLabels(svg, opts.labels, xOf, height - 8, plotW);

    const ends = [];
    for (const s of opts.series) {
      let d = "", pen = false, last = -1;
      s.values.forEach((v, i) => {
        if (v == null) { pen = false; return; }
        d += `${pen ? "L" : "M"}${xOf(i).toFixed(1)},${yOf(v).toFixed(1)}`;
        pen = true; last = i;
      });
      paint(svgEl("path", { d, class: "series-line" }, svg), "stroke", s.color);
      if (last >= 0) ends.push({ s, i: last, y: yOf(s.values[last]) });
    }
    // Separar etiquetas finales que chocarían (mínimo 14px)
    ends.sort((a, b) => a.y - b.y);
    for (let k = 1; k < ends.length; k++) {
      if (ends[k].y - ends[k - 1].y < 14) ends[k].labelY = (ends[k - 1].labelY || ends[k - 1].y) + 14;
    }
    for (const e of ends) {
      paint(svgEl("circle", { cx: xOf(e.i), cy: e.y, r: 4, class: "dot" }, svg), "fill", e.s.color);
      const t = svgEl("text", { x: xOf(e.i) + 9, y: (e.labelY || e.y) + 4, class: "end-label" }, svg);
      t.textContent = e.s.name;
    }

    // Capa de interacción: cruz vertical + tooltip con todas las series
    const hover = svgEl("g", { class: "hover-layer" }, svg);
    const cross = svgEl("line", { y1: top, y2: top + plotH, class: "crosshair" }, hover);
    const dots = opts.series.map((s) => paint(svgEl("circle", { r: 4, class: "dot" }, hover), "fill", s.color));
    hover.style.display = "none";
    const hit = svgEl("rect", { x: left, y: top, width: plotW, height: plotH, class: "hit", tabindex: 0 }, svg);
    hit.setAttribute("aria-label", "Explorar valores con las flechas izquierda y derecha");
    let current = n - 1;

    function show(i, clientX, clientY) {
      current = Math.max(0, Math.min(n - 1, i));
      const x = xOf(current);
      hover.style.display = "";
      cross.setAttribute("x1", x); cross.setAttribute("x2", x);
      opts.series.forEach((s, k) => {
        const v = s.values[current];
        dots[k].style.display = v == null ? "none" : "";
        if (v != null) { dots[k].setAttribute("cx", x); dots[k].setAttribute("cy", yOf(v)); }
      });
      const rows = opts.series
        .map((s) => ({ color: s.color, value: s.values[current] == null ? "—" : opts.fmt(s.values[current]),
                       label: s.name, raw: s.values[current] || 0 }))
        .sort((a, b) => b.raw - a.raw);
      if (clientX == null) {
        const box = svg.getBoundingClientRect();
        clientX = box.left + x; clientY = box.top + top + 20;
      }
      showTooltip(clientX, clientY, (opts.tooltipLabels || opts.labels)[current], rows);
    }
    function hide() { hover.style.display = "none"; hideTooltip(); }

    hit.addEventListener("pointermove", (ev) => {
      const box = svg.getBoundingClientRect();
      const rel = ev.clientX - box.left - left;
      show(n === 1 ? 0 : Math.round((rel / plotW) * (n - 1)), ev.clientX, ev.clientY);
    });
    hit.addEventListener("pointerleave", hide);
    hit.addEventListener("focus", () => show(current));
    hit.addEventListener("blur", hide);
    hit.addEventListener("keydown", (ev) => {
      if (ev.key === "ArrowLeft") { show(current - 1); ev.preventDefault(); }
      if (ev.key === "ArrowRight") { show(current + 1); ev.preventDefault(); }
    });
  }

  // ------------------------------------------------------------------ columnas agrupadas
  /** opts: { labels, tooltipLabels?, series: [{name, color, values}], fmt, axisFmt, height, ariaLabel } */
  function columns(container, opts) {
    const height = opts.height || 260;
    const { svg, width } = prepare(container, height, opts.ariaLabel);
    const n = opts.labels.length;
    if (!n) return;
    const ns = opts.series.length;
    const scale = niceScale(Math.max(0, ...opts.series.flatMap((s) => s.values)));
    const axisFmt = opts.axisFmt || opts.fmt;
    const top = 12, bottom = 28;
    const left = yAxisWidth(scale, axisFmt), right = width - 4;
    const plotW = right - left, plotH = height - top - bottom;
    const band = plotW / n;
    const barW = Math.min(BAR_MAX, (band * 0.72 - GAP * (ns - 1)) / ns);
    const groupW = barW * ns + GAP * (ns - 1);
    const yOf = (v) => top + plotH - (v / scale.max) * plotH;

    yAxis(svg, scale, axisFmt, left, right, top, plotH);
    xLabels(svg, opts.labels, (i) => left + band * (i + 0.5), height - 8, plotW);

    for (let i = 0; i < n; i++) {
      const x0 = left + band * (i + 0.5) - groupW / 2;
      opts.series.forEach((s, k) => {
        const v = s.values[i] || 0;
        const x = x0 + k * (barW + GAP);
        const y = yOf(v);
        paint(svgEl("path", { d: columnPath(x, y, barW, top + plotH - y), class: "bar" }, svg), "fill", s.color);
        const hit = svgEl("rect", { x: x - GAP / 2, y: top, width: barW + GAP, height: plotH, class: "hit", tabindex: 0 }, svg);
        const title = (opts.tooltipLabels || opts.labels)[i];
        hit.setAttribute("aria-label", `${title}, ${s.name}: ${opts.fmt(v)}`);
        const rows = [{ color: s.color, value: opts.fmt(v), label: s.name }];
        hit.addEventListener("pointermove", (ev) => showTooltip(ev.clientX, ev.clientY, title, rows));
        hit.addEventListener("pointerleave", hideTooltip);
        hit.addEventListener("focus", () => { const [cx, cy] = anchorOf(hit); showTooltip(cx, cy + plotH / 2, title, rows); });
        hit.addEventListener("blur", hideTooltip);
      });
    }
  }

  // ------------------------------------------------------------------ barras horizontales
  /**
   * Barras horizontales simples o apiladas.
   * opts: { rows: [{label, title?, values: [..]}], series: [{name, color}], fmt, ariaLabel }
   * El total de cada fila se rotula al final de la barra (etiqueta directa selectiva).
   */
  function bars(container, opts) {
    const rowH = opts.rowHeight || 30;
    const thick = Math.min(BAR_MAX, opts.thickness || 16);
    const height = opts.rows.length * rowH + 8;
    const { svg, width } = prepare(container, height, opts.ariaLabel);
    if (!opts.rows.length) return;
    const totals = opts.rows.map((r) => r.values.reduce((a, b) => a + (b || 0), 0));
    const maxTotal = Math.max(...totals, 0) || 1;
    const labelW = Math.min(width * 0.42, Math.max(...opts.rows.map((r) => textWidth(r.label, 12))) + 14);
    const valueW = Math.max(...totals.map((t) => textWidth(opts.fmt(t), 12))) + 12;
    const x0 = labelW, plotW = width - labelW - valueW;

    svgEl("line", { x1: x0, x2: x0, y1: 2, y2: height - 4, class: "baseline" }, svg);

    opts.rows.forEach((row, i) => {
      const yMid = 4 + i * rowH + rowH / 2;
      const y = yMid - thick / 2;
      const label = svgEl("text", { x: x0 - 10, y: yMid + 4, "text-anchor": "end", class: "row-label" }, svg);
      label.textContent = truncate(row.label, labelW - 14, 12);

      const parts = row.values.map((v, k) => ({ v: v || 0, k })).filter((p) => p.v > 0);
      let x = x0;
      parts.forEach((p, j) => {
        const full = (p.v / maxTotal) * plotW;
        const isLast = j === parts.length - 1;
        const w = Math.max(isLast ? full : full - GAP, 0.5);
        const s = opts.series[p.k];
        paint(svgEl("path", { d: rowPath(x, y, w, thick, isLast), class: "bar" }, svg), "fill", s.color);
        x += full;
      });
      const value = svgEl("text", { x: x0 + (totals[i] / maxTotal) * plotW + 6, y: yMid + 4, class: "value-label" }, svg);
      value.textContent = opts.fmt(totals[i]);

      const hit = svgEl("rect", { x: 0, y: yMid - rowH / 2, width, height: rowH, class: "hit", tabindex: 0 }, svg);
      // Tooltip: sólo las partes con valor; el total cuando la barra está apilada
      const rows = opts.series
        .map((s, k) => ({ color: s.color, value: opts.fmt(row.values[k] || 0), label: s.name, v: row.values[k] || 0 }))
        .filter((r) => r.v > 0 || opts.series.length === 1);
      if (parts.length > 1) rows.push({ color: null, value: opts.fmt(totals[i]), label: "Total" });
      const title = row.title || row.label;
      hit.setAttribute("aria-label", `${title}: ${rows.map((r) => `${r.label} ${r.value}`).join(", ")}`);
      hit.addEventListener("pointermove", (ev) => showTooltip(ev.clientX, ev.clientY, title, rows));
      hit.addEventListener("pointerleave", hideTooltip);
      hit.addEventListener("focus", () => {
        const box = svg.getBoundingClientRect();
        showTooltip(box.left + x0 + plotW / 2, box.top + yMid, title, rows);
      });
      hit.addEventListener("blur", hideTooltip);
    });
  }

  // ------------------------------------------------------------------ barra segmentada (HTML)
  /** parts: [{name, color, value}] ; fmt para el tooltip */
  function segmented(container, parts, fmt) {
    container.replaceChildren();
    const total = parts.reduce((a, p) => a + p.value, 0);
    const bar = document.createElement("div");
    bar.className = "segbar";
    bar.setAttribute("role", "img");
    bar.setAttribute("aria-label", parts.map((p) => `${p.name}: ${fmt(p.value)} (${pct(p.value, total)})`).join("; "));
    for (const p of parts) {
      if (!(p.value > 0)) continue;
      const block = document.createElement("div");
      block.className = "segbar-part";
      block.tabIndex = 0;
      block.style.flexGrow = String(p.value);
      paint(block, "background", p.color);
      const share = pct(p.value, total);
      const text = document.createElement("span");
      text.textContent = share;
      block.appendChild(text);
      const rows = [{ color: p.color, value: fmt(p.value), label: `${p.name} · ${share}` }];
      block.addEventListener("pointermove", (ev) => showTooltip(ev.clientX, ev.clientY, p.name, rows));
      block.addEventListener("pointerleave", hideTooltip);
      block.addEventListener("focus", () => { const [x, y] = anchorOf(block); showTooltip(x, y, p.name, rows); });
      block.addEventListener("blur", hideTooltip);
      bar.appendChild(block);
    }
    container.appendChild(bar);
    // Ocultar el porcentaje en bloques demasiado angostos (queda en tooltip y tabla)
    requestAnimationFrame(() => {
      for (const b of bar.children) b.classList.toggle("is-narrow", b.clientWidth < 52);
    });
  }

  function pct(v, total) {
    return total ? `${((100 * v) / total).toFixed(1)}%` : "0%";
  }

  // ------------------------------------------------------------------ leyenda
  function legend(container, series, kind) {
    container.replaceChildren();
    for (const s of series) {
      const item = document.createElement("span");
      item.className = "legend-item";
      const key = document.createElement("span");
      key.className = kind === "line" ? "legend-key legend-key--line" : "legend-key";
      paint(key, "background", s.color);
      item.appendChild(key);
      item.appendChild(document.createTextNode(s.name));
      container.appendChild(item);
    }
  }

  window.addEventListener("scroll", hideTooltip, { passive: true });

  window.Charts = { line, columns, bars, segmented, legend, hideTooltip };
})();
