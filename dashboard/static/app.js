/* Panel MoviGo — lógica de la interfaz.
 * Lee la API JSON de dashboard/server.py (que consulta el Data Warehouse) y
 * dibuja tarjetas, gráficos y tablas. Todo el texto proveniente de datos se
 * inserta con textContent.
 */
(function () {
  "use strict";

  const C = window.Charts;
  const $ = (sel, root) => (root || document).querySelector(sel);
  const $$ = (sel, root) => Array.from((root || document).querySelectorAll(sel));

  // ------------------------------------------------------------------ constantes
  const SERIES = [
    { key: "Viajes", name: "Viajes", color: "var(--s-viajes)" },
    { key: "Delivery", name: "Delivery", color: "var(--s-delivery)" },
  ];
  const SEGMENTOS = {
    "Ambos servicios": "var(--s-ambos)",
    "Solo viajes": "var(--s-viajes)",
    "Solo delivery": "var(--s-delivery)",
  };
  const ORDEN_SEGMENTOS = ["Ambos servicios", "Solo viajes", "Solo delivery"];
  const MESES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"];
  const CATEGORIAS = {
    restaurante: "Restaurante", comida_rapida: "Comida rápida", farmacia: "Farmacia",
    licoreria: "Licorería", cafeteria: "Cafetería", supermercado: "Supermercado",
    sin_categoria: "Sin categoría",
  };
  const TABS = ["resumen", "clientes", "delivery", "viajes", "etl"];
  const NOTAS = {
    resumen: "Ciudad: zona de origen del viaje o zona de entrega del pedido.",
    clientes: "Los segmentos se calculan con la actividad filtrada; las cifras de integración son totales de la dimensión.",
    delivery: "Ciudad: zona de entrega del pedido. El filtro de servicio no aplica en esta sección.",
    viajes: "Ciudad: zona de origen del viaje. El filtro de servicio no aplica en esta sección.",
  };

  // ------------------------------------------------------------------ formatos
  const nf0 = new Intl.NumberFormat("en-US", { maximumFractionDigits: 0 });
  const nf1 = new Intl.NumberFormat("en-US", { minimumFractionDigits: 1, maximumFractionDigits: 1 });
  const nf2 = new Intl.NumberFormat("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  const fmt = {
    int: (v) => nf0.format(v || 0),
    usd: (v) => `$${nf2.format(v || 0)}`,
    usd0: (v) => `$${nf0.format(Math.round(v || 0))}`,
    usdAxis: (v) => (v >= 1000 ? `$${(v / 1000).toLocaleString("en-US", { maximumFractionDigits: 1 })}K` : `$${nf0.format(v)}`),
    intAxis: (v) => (v >= 1000 ? `${(v / 1000).toLocaleString("en-US", { maximumFractionDigits: 1 })}K` : nf0.format(v)),
    pct: (a, b) => (b ? `${nf1.format((100 * a) / b)}%` : "—"),
    dec1: (v) => (v == null ? "—" : nf1.format(v)),
    dec2: (v) => (v == null ? "—" : nf2.format(v)),
    fecha: (iso) => (iso ? new Date(iso).toLocaleString("es", { dateStyle: "medium", timeStyle: "short" }) : "—"),
    dia: (iso) => {
      if (!iso) return "—";
      const [a, m, d] = iso.slice(0, 10).split("-").map(Number);
      return `${d} ${MESES[m - 1]} ${a}`;
    },
    mes: (am, largo) => {
      const [a, m] = am.split("-");
      return largo ? `${MESES[Number(m) - 1]} ${a}` : `${MESES[Number(m) - 1]} ${a.slice(2)}`;
    },
  };

  // ------------------------------------------------------------------ estado
  const state = { tab: "resumen", anio: "", servicio: "", ciudad: "" };
  const cache = new Map();
  let rango = null;
  let requestId = 0;

  function leerHash() {
    const [tab, query] = location.hash.replace(/^#/, "").split("?");
    if (TABS.includes(tab)) state.tab = tab;
    const p = new URLSearchParams(query || "");
    state.anio = p.get("anio") || "";
    state.servicio = p.get("servicio") || "";
    state.ciudad = p.get("ciudad") || "";
  }

  function escribirHash() {
    const p = new URLSearchParams();
    for (const k of ["anio", "servicio", "ciudad"]) if (state[k]) p.set(k, state[k]);
    const q = p.toString();
    history.replaceState(null, "", `#${state.tab}${q ? `?${q}` : ""}`);
  }

  // ------------------------------------------------------------------ API
  // La página debe abrirse a través de dashboard/server.py: sin él no existe /api
  const SIN_SERVIDOR = "No hay conexión con el servidor del panel. Ejecute «python dashboard/server.py» en la raíz " +
    "del proyecto y abra http://127.0.0.1:8000 (no abra index.html directamente ni con la vista previa del editor).";

  async function pedir(url, opciones) {
    if (location.protocol === "file:") throw new Error(SIN_SERVIDOR);
    let resp;
    try {
      resp = await fetch(url, opciones);
    } catch (err) {
      throw new Error(SIN_SERVIDOR);   // servidor detenido o página servida por otro programa
    }
    const data = await resp.json().catch(() => null);
    if (data === null) throw new Error(SIN_SERVIDOR);   // respondió algo que no es la API del panel
    return { resp, data };
  }

  async function api(path, params) {
    const q = params ? new URLSearchParams(params).toString() : "";
    const { resp, data } = await pedir(`/api/${path}${q ? `?${q}` : ""}`, { headers: { Accept: "application/json" } });
    if (!resp.ok) throw new Error(data.error || `Error ${resp.status}`);
    return data;
  }

  async function post(path, body) {
    const { resp, data } = await pedir(`/api/${path}`, {
      method: "POST",
      headers: { "Content-Type": "application/json", Accept: "application/json" },
      body: JSON.stringify(body || {}),
    });
    if (!resp.ok || data.ok === false) throw new Error(data.error || `Error ${resp.status}`);
    return data.resultado;
  }

  function mostrarAlerta(msg) {
    const a = $("#alerta");
    a.textContent = msg || "";
    a.hidden = !msg;
  }

  // ------------------------------------------------------------------ utilidades DOM
  function h(tag, opts, children) {
    const n = document.createElement(tag);
    if (opts) {
      if (opts.className) n.className = opts.className;
      if (opts.text != null) n.textContent = opts.text;
      if (opts.attrs) for (const k in opts.attrs) n.setAttribute(k, opts.attrs[k]);
    }
    for (const c of children || []) if (c) n.appendChild(typeof c === "string" ? document.createTextNode(c) : c);
    return n;
  }

  function colorKey(color, className) {
    const k = h("span", { className: className || "chip-key" });
    k.style.setProperty("background", color);
    return k;
  }

  const ICONOS = {
    good: "M5.5 10.2l3 3 6-6.4",
    critical: "M7 7l6 6M13 7l-6 6",
    warning: "M10 6.5v4.5M10 13.6v.1",
  };
  function statusIcon(tipo) {
    const NS = "http://www.w3.org/2000/svg";
    const svg = document.createElementNS(NS, "svg");
    svg.setAttribute("viewBox", "0 0 20 20");
    svg.setAttribute("aria-hidden", "true");
    const shape = document.createElementNS(NS, tipo === "warning" ? "path" : "circle");
    if (tipo === "warning") shape.setAttribute("d", "M10 2.5l8 14.5H2z");
    else { shape.setAttribute("cx", "10"); shape.setAttribute("cy", "10"); shape.setAttribute("r", "9"); }
    shape.setAttribute("fill", "currentColor");
    const mark = document.createElementNS(NS, "path");
    mark.setAttribute("d", ICONOS[tipo]);
    mark.setAttribute("fill", "none");
    mark.setAttribute("stroke", tipo === "warning" ? "#0b0b0b" : "#ffffff");
    mark.setAttribute("stroke-width", "2");
    mark.setAttribute("stroke-linecap", "round");
    mark.setAttribute("stroke-linejoin", "round");
    svg.append(shape, mark);
    return svg;
  }

  function status(tipo, texto) {
    return h("span", { className: `status status--${tipo}` }, [statusIcon(tipo), texto]);
  }

  const ESTADOS_ETL = { EXITOSO: ["good", "Exitoso"], FALLIDO: ["critical", "Fallido"], EN_CURSO: ["warning", "En curso"] };

  /** columns: [{label, get(row, i) -> string|Node, num?, className?}] */
  function tabla(container, columns, rows, vacio) {
    container.replaceChildren();
    if (!rows.length) {
      container.appendChild(h("p", { className: "empty", text: vacio || "Sin datos para los filtros seleccionados." }));
      return;
    }
    const thead = h("thead", null, [h("tr", null, columns.map((c) => h("th", { text: c.label, className: c.num ? "num" : "" })))]);
    const tbody = h("tbody");
    rows.forEach((r, i) => {
      const tr = h("tr");
      for (const c of columns) {
        const v = c.get(r, i);
        const td = h("td", { className: [c.num ? "num" : "", c.className || ""].join(" ").trim() });
        if (v instanceof Node) td.appendChild(v); else td.textContent = v == null ? "—" : String(v);
        tr.appendChild(td);
      }
      tbody.appendChild(tr);
    });
    container.appendChild(h("table", null, [thead, tbody]));
  }

  function tiles(container, items) {
    container.replaceChildren(...items.map((t) => h("div", { className: "tile" }, [
      h("span", { className: "tile-label", text: t.label }),
      t.node ? h("span", { className: "tile-value" }, [t.node]) : h("span", { className: "tile-value", text: t.value, attrs: t.title ? { title: t.title } : null }),
      t.note ? h("span", { className: "tile-note", text: t.note }) : null,
    ])));
  }

  // ------------------------------------------------------------------ tarjetas con gráfico
  const tarjetas = new Map(); // clave -> {draw, plot}

  function tarjeta(clave, { series, legendKind, draw, columns, rows, foot }) {
    const card = $(`[data-chart="${clave}"]`);
    const plot = $("[data-plot]", card);
    const legend = $("[data-legend]", card);
    if (legend) {
      if (series && series.length > 1) C.legend(legend, series, legendKind);
      else legend.replaceChildren();
    }
    tabla($("[data-table]", card), columns, rows);
    const foot$ = $("[data-foot]", card);
    if (foot$) foot$.textContent = foot || "";
    const entrada = { plot, draw };
    tarjetas.set(clave, entrada);
    if (!rows.length) {
      plot.replaceChildren(h("p", { className: "empty", text: "Sin datos para los filtros seleccionados." }));
      entrada.draw = null;
      return;
    }
    if (plot.offsetParent !== null) draw(plot);
  }

  function redibujar(root) {
    for (const t of tarjetas.values()) {
      if (t.draw && t.plot.offsetParent !== null && (!root || root.contains(t.plot))) t.draw(t.plot);
    }
  }

  // Botones «Tabla»: alternan entre el gráfico y su tabla de datos
  document.addEventListener("click", (ev) => {
    const btn = ev.target.closest("[data-toggle-table]");
    if (!btn) return;
    const card = btn.closest(".card");
    const verTabla = btn.getAttribute("aria-pressed") !== "true";
    btn.setAttribute("aria-pressed", String(verTabla));
    $("[data-plot]", card).hidden = verTabla;
    $("[data-table]", card).hidden = !verTabla;
    const legend = $("[data-legend]", card);
    if (legend) legend.hidden = verTabla;
    if (!verTabla) redibujar(card);
  });

  let resizeFrame = 0;
  new ResizeObserver(() => {
    cancelAnimationFrame(resizeFrame);
    resizeFrame = requestAnimationFrame(() => redibujar());
  }).observe(document.body);

  function seriesActivas() {
    return state.servicio ? SERIES.filter((s) => s.key === state.servicio) : SERIES;
  }

  // ------------------------------------------------------------------ RESUMEN
  function renderResumen(d) {
    const k = d.kpis;
    $("#r-monto").textContent = fmt.usd0(k.monto_pagado);
    $("#r-monto").title = fmt.usd(k.monto_pagado);
    $("#r-monto-sub").textContent = `Pagos aprobados de ${fmt.int(k.servicios)} servicios`;

    const porServ = Object.fromEntries(d.por_servicio.map((r) => [r.servicio, r]));
    const partes = SERIES.filter((s) => porServ[s.key]).map((s) => ({ name: s.name, color: s.color, value: porServ[s.key].monto_pagado }));
    C.segmented($("#r-reparto"), partes, fmt.usd);
    const leyenda = $("#r-reparto-leyenda");
    leyenda.replaceChildren(...partes.map((p) => h("span", { className: "legend-item" }, [
      colorKey(p.color, "legend-key"), p.name, h("span", { className: "legend-value", text: fmt.usd0(p.value) }),
    ])));

    tiles($("#r-tiles"), [
      { label: "Servicios", value: fmt.int(k.servicios), note: `${fmt.int(k.completados)} completados` },
      { label: "Tasa de completado", value: fmt.pct(k.completados, k.servicios), note: `${fmt.int(k.cancelados)} cancelados` },
      { label: "Ingreso de la plataforma", value: fmt.usd0(k.ingreso_plataforma), title: fmt.usd(k.ingreso_plataforma),
        note: `${fmt.pct(k.ingreso_plataforma, k.monto_pagado)} del monto cobrado` },
      { label: "Ticket promedio", value: fmt.usd(k.completados ? k.monto_pagado / k.completados : 0), note: "Por servicio completado" },
      { label: "Clientes activos", value: fmt.int(k.clientes), note: "Con al menos un servicio" },
      { label: "Gasto por cliente", value: fmt.usd(k.clientes ? k.monto_pagado / k.clientes : 0), note: "Monto cobrado ÷ clientes activos" },
    ]);

    const series = seriesActivas();

    // Tendencia mensual
    const meses = [...new Set(d.mensual.map((r) => r.anio_mes))].sort();
    const mapa = new Map(d.mensual.map((r) => [`${r.anio_mes}|${r.servicio}`, r]));
    let nota = "";
    let parcial = false;
    const etiquetasTooltip = meses.map((m) => fmt.mes(m, true));
    if (rango && meses.length) {
      const hasta = new Date(`${rango.hasta}T00:00:00`);
      const ultimoDia = new Date(hasta.getFullYear(), hasta.getMonth() + 1, 0).getDate();
      const mesHasta = rango.hasta.slice(0, 7);
      if (meses[meses.length - 1] === mesHasta && hasta.getDate() < ultimoDia) {
        parcial = meses.length > 1;
        nota = `${fmt.mes(mesHasta, true)} está en curso (datos hasta el ${fmt.dia(rango.hasta)}): ` +
               (parcial ? "se omite del gráfico para no aparentar una caída; su valor está en la tabla." : "sus cifras son parciales.");
        etiquetasTooltip[etiquetasTooltip.length - 1] += " (parcial)";
      }
    }
    const serieMes = series.map((s) => ({ ...s, values: meses.map((m) => (mapa.get(`${m}|${s.key}`) || {}).monto_pagado || 0) }));
    tarjeta("r-mensual", {
      series, legendKind: "line", foot: nota,
      draw: (el) => C.line(el, { labels: meses.map((m) => fmt.mes(m)).slice(0, parcial ? -1 : undefined),
                                 tooltipLabels: etiquetasTooltip.slice(0, parcial ? -1 : undefined),
                                 series: serieMes.map((s) => ({ ...s, values: s.values.slice(0, parcial ? -1 : undefined) })),
                                 fmt: fmt.usd, axisFmt: fmt.usdAxis, height: 300, ariaLabel: "Monto cobrado por mes y servicio" }),
      columns: [{ label: "Mes", get: (r) => r.mes }, ...series.map((s) => ({ label: s.name, num: true, get: (r) => fmt.usd(r[s.key]) }))],
      rows: meses.map((m, i) => Object.assign({ mes: etiquetasTooltip[i] }, ...serieMes.map((s) => ({ [s.key]: s.values[i] })))),
    });

    // Día de la semana
    const dias = [...new Map(d.dia_semana.map((r) => [r.dia_semana, r.nombre_dia])).entries()].sort((a, b) => a[0] - b[0]);
    const mapaDia = new Map(d.dia_semana.map((r) => [`${r.dia_semana}|${r.servicio}`, r.servicios]));
    const serieDia = series.map((s) => ({ ...s, values: dias.map(([n]) => mapaDia.get(`${n}|${s.key}`) || 0) }));
    tarjeta("r-dias", {
      series,
      draw: (el) => C.columns(el, { labels: dias.map(([, nom]) => nom.slice(0, 3)), tooltipLabels: dias.map(([, nom]) => nom),
                                    series: serieDia, fmt: fmt.int, axisFmt: fmt.intAxis, height: 250,
                                    ariaLabel: "Servicios por día de la semana" }),
      columns: [{ label: "Día", get: (r) => r.dia }, ...series.map((s) => ({ label: s.name, num: true, get: (r) => fmt.int(r[s.key]) }))],
      rows: dias.map(([, nom], i) => Object.assign({ dia: nom }, ...serieDia.map((s) => ({ [s.key]: s.values[i] })))),
    });

    // Hora del día
    const horas = Array.from({ length: 24 }, (_, i) => i);
    const mapaHora = new Map(d.hora.map((r) => [`${r.hora}|${r.servicio}`, r.servicios]));
    const serieHora = series.map((s) => ({ ...s, values: horas.map((hh) => mapaHora.get(`${hh}|${s.key}`) || 0) }));
    const hh = (n) => String(n).padStart(2, "0");
    tarjeta("r-horas", {
      series, legendKind: "line",
      draw: (el) => C.line(el, { labels: horas.map((n) => `${hh(n)}h`), tooltipLabels: horas.map((n) => `${hh(n)}:00 – ${hh(n)}:59`),
                                 series: serieHora, fmt: fmt.int, axisFmt: fmt.intAxis, height: 250,
                                 ariaLabel: "Servicios por hora del día" }),
      columns: [{ label: "Hora", get: (r) => r.hora }, ...series.map((s) => ({ label: s.name, num: true, get: (r) => fmt.int(r[s.key]) }))],
      rows: horas.map((n, i) => Object.assign({ hora: `${hh(n)}:00` }, ...serieHora.map((s) => ({ [s.key]: s.values[i] })))),
    });

    // Zonas (barras apiladas por servicio)
    tarjeta("r-zonas", Object.assign({ series }, barrasApiladas(d.zonas, series, (r) => `${r.zona}|${r.ciudad}`,
      (r) => ({ label: r.zona, title: `${r.zona} · ${r.ciudad}` }), "monto_pagado", fmt.usd0,
      [{ label: "Zona", get: (r) => r.label }, { label: "Ciudad", get: (r) => r.ciudad }], "Zonas con mayor monto cobrado")));

    // Métodos de pago (barras apiladas por servicio)
    tarjeta("r-metodos", Object.assign({ series }, barrasApiladas(d.metodos, series, (r) => r.metodo,
      (r) => ({ label: r.metodo }), "servicios", fmt.int, [{ label: "Método", get: (r) => r.label }], "Servicios por método de pago")));
  }

  /** Agrupa filas {servicio, medida} en barras horizontales apiladas por servicio. */
  function barrasApiladas(datos, series, claveDe, etiquetaDe, medida, formato, colsIniciales, aria) {
    const grupos = new Map();
    for (const r of datos) {
      const k = claveDe(r);
      if (!grupos.has(k)) grupos.set(k, Object.assign({ ciudad: r.ciudad, valores: {} }, etiquetaDe(r)));
      grupos.get(k).valores[r.servicio] = (grupos.get(k).valores[r.servicio] || 0) + r[medida];
    }
    const filas = [...grupos.values()]
      .map((g) => Object.assign(g, { values: series.map((s) => g.valores[s.key] || 0) }))
      .map((g) => Object.assign(g, { total: g.values.reduce((a, b) => a + b, 0) }))
      .filter((g) => g.total > 0)
      .sort((a, b) => b.total - a.total);
    return {
      draw: (el) => C.bars(el, { rows: filas, series, fmt: formato, ariaLabel: aria }),
      columns: [...colsIniciales, ...series.map((s, i) => ({ label: s.name, num: true, get: (r) => formato(r.values[i]) })),
                ...(series.length > 1 ? [{ label: "Total", num: true, get: (r) => formato(r.total) }] : [])],
      rows: filas,
    };
  }

  // ------------------------------------------------------------------ CLIENTES
  function renderClientes(d) {
    const it = d.integracion;
    const totalMonto = d.segmentos_total.reduce((a, r) => a + r.monto_pagado, 0);
    const ambos = d.segmentos_total.find((r) => r.tipo_cliente === "Ambos servicios");
    tiles($("#c-tiles"), [
      { label: "Cuentas en las aplicaciones", value: fmt.int(it.cuentas_origen),
        note: `${fmt.int(it.cuentas_viajes)} en viajes · ${fmt.int(it.cuentas_delivery)} en delivery` },
      { label: "Clientes únicos integrados", value: fmt.int(it.clientes_unicos),
        note: `${fmt.int(it.por_cedula)} por cédula · ${fmt.int(it.por_email)} por correo` },
      { label: "Usan ambos servicios", value: fmt.int(it.clientes_ambos),
        note: `${fmt.pct(it.clientes_ambos, it.clientes_unicos)} de los clientes únicos` },
      { label: "Cuentas duplicadas fusionadas", value: fmt.int(it.cuentas_duplicadas),
        note: "Misma persona con dos cuentas en una app" },
      { label: "Ingresos de clientes de ambos servicios", value: fmt.pct(ambos ? ambos.monto_pagado : 0, totalMonto),
        note: "Según los filtros seleccionados" },
    ]);

    const series = seriesActivas();
    const orden = (a, b) => ORDEN_SEGMENTOS.indexOf(a) - ORDEN_SEGMENTOS.indexOf(b);
    const tipos = [...new Set(d.segmentos.map((r) => r.tipo_cliente))].sort(orden);
    const filasSeg = tipos.map((t) => {
      const values = series.map((s) => (d.segmentos.find((r) => r.tipo_cliente === t && r.servicio === s.key) || {}).monto_pagado || 0);
      return { label: t, values, total: values.reduce((a, b) => a + b, 0) };
    }).filter((r) => r.total > 0);
    tarjeta("c-segmentos", {
      series,
      draw: (el) => C.bars(el, { rows: filasSeg, series, fmt: fmt.usd0, rowHeight: 40, thickness: 20,
                                 ariaLabel: "Monto cobrado por segmento de cliente y servicio" }),
      columns: [{ label: "Segmento", get: (r) => r.label },
                ...series.map((s, i) => ({ label: s.name, num: true, get: (r) => fmt.usd(r.values[i]) })),
                { label: "Total", num: true, get: (r) => fmt.usd(r.total) }],
      rows: filasSeg,
    });

    const seg = [...d.segmentos_total].sort((a, b) => orden(a.tipo_cliente, b.tipo_cliente));
    const seriesSeg = seg.map((r) => ({ name: r.tipo_cliente, color: SEGMENTOS[r.tipo_cliente] || "var(--ink-2)" }));
    tarjeta("c-gasto", {
      series: [],
      draw: (el) => C.bars(el, { rows: seg.map((r, i) => ({ label: r.tipo_cliente, values: seg.map((_, j) => (i === j ? r.gasto_por_cliente : 0)) })),
                                 series: seriesSeg, fmt: fmt.usd, rowHeight: 40, thickness: 20,
                                 ariaLabel: "Gasto promedio por cliente según segmento" }),
      columns: [
        { label: "Segmento", get: (r) => h("span", { className: "chip" }, [colorKey(SEGMENTOS[r.tipo_cliente] || "var(--ink-2)"), r.tipo_cliente]) },
        { label: "Clientes", num: true, get: (r) => fmt.int(r.clientes) },
        { label: "Servicios", num: true, get: (r) => fmt.int(r.servicios) },
        { label: "Monto cobrado", num: true, get: (r) => fmt.usd(r.monto_pagado) },
        { label: "Gasto por cliente", num: true, get: (r) => fmt.usd(r.gasto_por_cliente) },
        { label: "% de ingresos", num: true, get: (r) => fmt.pct(r.monto_pagado, totalMonto) },
      ],
      rows: seg,
    });

    tabla($("#c-top"), [
      { label: "#", num: true, get: (_, i) => String(i + 1) },
      { label: "Cliente", get: (r) => r.nombre_completo },
      { label: "Segmento", get: (r) => h("span", { className: "chip" }, [colorKey(SEGMENTOS[r.tipo_cliente] || "var(--ink-2)"), r.tipo_cliente]) },
      { label: "Ciudad", get: (r) => r.ciudad_residencia },
      { label: "Viajes", num: true, get: (r) => fmt.int(r.viajes) },
      { label: "Pedidos", num: true, get: (r) => fmt.int(r.pedidos) },
      { label: "Monto cobrado", num: true, get: (r) => fmt.usd(r.monto_pagado) },
    ], d.top);
  }

  // ------------------------------------------------------------------ DELIVERY
  function renderDelivery(d) {
    const k = d.kpis;
    const delivery = [SERIES[1]];
    tiles($("#d-tiles"), [
      { label: "Pedidos", value: fmt.int(k.pedidos), note: `${fmt.pct(k.cancelados, k.pedidos)} cancelados` },
      { label: "Monto cobrado", value: fmt.usd0(k.monto_pagado), title: fmt.usd(k.monto_pagado),
        note: `Ingreso plataforma ${fmt.usd0(k.ingreso_plataforma)}` },
      { label: "Ticket promedio", value: fmt.usd(k.ticket_promedio), note: "Pedidos completados" },
      { label: "Tiempo de entrega", value: k.tiempo_entrega_min == null ? "—" : `${fmt.dec1(k.tiempo_entrega_min)} min`, note: "Promedio, del pedido a la entrega" },
      { label: "Calificación repartidores", value: k.calificacion_repartidor == null ? "—" : `${fmt.dec2(k.calificacion_repartidor)} / 5`, note: "Promedio de los pedidos calificados" },
    ]);
    const cats = d.categorias.map((r) => ({ label: CATEGORIAS[r.categoria] || r.categoria, values: [r.monto_pagado], ...r }));
    tarjeta("d-categorias", {
      draw: (el) => C.bars(el, { rows: cats, series: delivery, fmt: fmt.usd0, ariaLabel: "Monto cobrado por categoría de comercio" }),
      columns: [{ label: "Categoría", get: (r) => r.label }, { label: "Pedidos", num: true, get: (r) => fmt.int(r.pedidos) },
                { label: "Monto cobrado", num: true, get: (r) => fmt.usd(r.monto_pagado) }],
      rows: cats,
    });
    const coms = d.comercios.map((r) => ({ label: r.nombre, title: `${r.nombre} · ${CATEGORIAS[r.categoria] || r.categoria || "—"}`, values: [r.monto_pagado], ...r }));
    tarjeta("d-comercios", {
      draw: (el) => C.bars(el, { rows: coms, series: delivery, fmt: fmt.usd0, ariaLabel: "Comercios con mayor monto cobrado" }),
      columns: [{ label: "Comercio", get: (r) => r.nombre }, { label: "Categoría", get: (r) => CATEGORIAS[r.categoria] || r.categoria },
                { label: "Pedidos", num: true, get: (r) => fmt.int(r.pedidos) },
                { label: "Monto cobrado", num: true, get: (r) => fmt.usd(r.monto_pagado) },
                { label: "Calificación", num: true, get: (r) => fmt.dec2(r.calificacion) }],
      rows: coms,
    });
    tabla($("#d-productos"), [
      { label: "#", num: true, get: (_, i) => String(i + 1) },
      { label: "Producto", get: (r) => r.nombre },
      { label: "Comercio", get: (r) => r.comercio_nombre, className: "muted" },
      { label: "Unidades", num: true, get: (r) => fmt.int(r.unidades) },
      { label: "Ventas", num: true, get: (r) => fmt.usd(r.ventas) },
    ], d.productos);
  }

  // ------------------------------------------------------------------ VIAJES
  function renderViajes(d) {
    const k = d.kpis;
    const viajes = [SERIES[0]];
    tiles($("#v-tiles"), [
      { label: "Viajes", value: fmt.int(k.viajes), note: `${fmt.pct(k.cancelados, k.viajes)} cancelados` },
      { label: "Monto cobrado", value: fmt.usd0(k.monto_pagado), title: fmt.usd(k.monto_pagado),
        note: `Ingreso plataforma ${fmt.usd0(k.ingreso_plataforma)}` },
      { label: "Distancia promedio", value: k.distancia_km == null ? "—" : `${fmt.dec1(k.distancia_km)} km`, note: "Viajes completados" },
      { label: "Duración promedio", value: k.duracion_min == null ? "—" : `${fmt.dec1(k.duracion_min)} min`, note: `Espera promedio ${fmt.dec1(k.espera_min)} min` },
      { label: "Calificación", value: k.calificacion == null ? "—" : `${fmt.dec2(k.calificacion)} / 5`, note: "Promedio de los viajes calificados" },
    ]);
    const cats = d.categorias.map((r) => ({ label: r.categoria, values: [r.monto_pagado], ...r }));
    tarjeta("v-categorias", {
      draw: (el) => C.bars(el, { rows: cats, series: viajes, fmt: fmt.usd0, rowHeight: 40, thickness: 20,
                                 ariaLabel: "Monto cobrado por categoría de tarifa" }),
      columns: [{ label: "Categoría", get: (r) => r.label }, { label: "Viajes", num: true, get: (r) => fmt.int(r.viajes) },
                { label: "Monto cobrado", num: true, get: (r) => fmt.usd(r.monto_pagado) },
                { label: "Distancia promedio", num: true, get: (r) => `${fmt.dec1(r.distancia_km)} km` }],
      rows: cats,
    });
    const rutas = d.rutas.map((r) => ({ label: `${r.origen} → ${r.destino}`, title: `${r.origen} → ${r.destino} · ${r.ciudad}`, values: [r.viajes], ...r }));
    tarjeta("v-rutas", {
      draw: (el) => C.bars(el, { rows: rutas, series: viajes, fmt: fmt.int, ariaLabel: "Rutas más frecuentes" }),
      columns: [{ label: "Origen", get: (r) => r.origen }, { label: "Destino", get: (r) => r.destino },
                { label: "Ciudad", get: (r) => r.ciudad }, { label: "Viajes", num: true, get: (r) => fmt.int(r.viajes) },
                { label: "Monto cobrado", num: true, get: (r) => fmt.usd(r.monto_pagado) }],
      rows: rutas,
    });
    tabla($("#v-conductores"), [
      { label: "#", num: true, get: (_, i) => String(i + 1) },
      { label: "Conductor", get: (r) => r.nombre_completo },
      { label: "Viajes completados", num: true, get: (r) => fmt.int(r.completados) },
      { label: "Monto cobrado", num: true, get: (r) => fmt.usd(r.monto_pagado) },
      { label: "Calificación", num: true, get: (r) => fmt.dec2(r.calificacion) },
    ], d.conductores);
  }

  // ------------------------------------------------------------------ ETL
  function renderEtl(d) {
    const ultima = d.ejecuciones[0];
    const unicos = (tipo) => new Set(d.incidencias.filter((r) => r.tipo === tipo).map((r) => `${r.entidad}|${r.id_origen}`)).size;
    const filasHechos = d.tablas.filter((t) => t.tabla.startsWith("fact_")).reduce((a, t) => a + t.filas, 0);
    const [tipoEstado, textoEstado] = ultima ? ESTADOS_ETL[ultima.estado] || ["warning", ultima.estado] : ["warning", "Sin ejecuciones"];
    tiles($("#e-tiles"), [
      { label: "Última ejecución", node: status(tipoEstado, ultima ? `#${ultima.ejecucion_id} ${textoEstado}` : textoEstado),
        note: ultima ? `${ultima.modo === "COMPLETO" ? "Completa" : "Incremental"} · ${fmt.fecha(ultima.inicio)}` : "" },
      { label: "Filas en tablas de hechos", value: fmt.int(filasHechos), note: "fact_viaje + fact_pedido + fact_detalle_pedido" },
      { label: "Registros rechazados", value: fmt.int(unicos("RECHAZO")), note: "No se cargan al DWH" },
      { label: "Advertencias", value: fmt.int(unicos("ADVERTENCIA")), note: "Cargados con miembro «Desconocido»" },
    ]);
    tabla($("#e-ejecuciones"), [
      { label: "#", num: true, get: (r) => String(r.ejecucion_id) },
      { label: "Inicio", get: (r) => fmt.fecha(r.inicio), className: "nowrap" },
      { label: "Modo", get: (r) => (r.modo === "COMPLETO" ? "Completa" : "Incremental") },
      { label: "Estado", get: (r) => { const [t, x] = ESTADOS_ETL[r.estado] || ["warning", r.estado]; return status(t, x); } },
      { label: "Duración", num: true, get: (r) => (r.duracion_s == null ? "—" : `${fmt.dec1(r.duracion_s)} s`) },
      { label: "Extraídas", num: true, get: (r) => fmt.int(r.extraidas) },
      { label: "Insertadas", num: true, get: (r) => fmt.int(r.insertadas) },
      { label: "Actualizadas", num: true, get: (r) => fmt.int(r.actualizadas) },
      { label: "Eliminadas", num: true, get: (r) => fmt.int(r.eliminadas) },
      { label: "Mensaje", get: (r) => r.mensaje, className: "muted" },
    ], d.ejecuciones, "Todavía no se ha ejecutado el ETL.");
    tabla($("#e-marcas"), [
      { label: "Entidad", get: (r) => r.entidad, className: "mono" },
      { label: "Última marca", get: (r) => (r.ultima_marca || "").replace("T", " ").slice(0, 19), className: "nowrap" },
      { label: "Ejecución", num: true, get: (r) => `#${r.ejecucion_id}` },
    ], d.marcas, "Sin marcas de agua: la próxima ejecución será completa.");
    tabla($("#e-tablas"), [
      { label: "Tabla", get: (r) => `dwh.${r.tabla}`, className: "mono" },
      { label: "Filas", num: true, get: (r) => fmt.int(r.filas) },
    ], d.tablas);
    tabla($("#e-incidencias"), [
      { label: "Tipo", get: (r) => (r.tipo === "RECHAZO" ? status("critical", "Rechazo") : status("warning", "Advertencia")) },
      { label: "Entidad", get: (r) => r.entidad, className: "mono" },
      { label: "ID de origen", get: (r) => r.id_origen, className: "mono" },
      { label: "Motivo", get: (r) => r.motivo },
      { label: "Detectada", num: true, get: (r) => `${fmt.int(r.ocurrencias)} ${r.ocurrencias === 1 ? "vez" : "veces"}` },
      { label: "Última ejecución", num: true, get: (r) => `#${r.ultima_ejecucion}` },
    ], d.incidencias, "Sin incidencias registradas.");
    pildoraEtl(ultima);
  }

  function pildoraEtl(ultima) {
    const p = $("#estado-etl");
    if (!ultima) { p.hidden = true; return; }
    const [t, x] = ESTADOS_ETL[ultima.estado] || ["warning", ultima.estado];
    p.replaceChildren(status(t, `ETL #${ultima.ejecucion_id} · ${x}`));
    p.title = `Última ejecución: ${fmt.fecha(ultima.inicio)}`;
    p.hidden = false;
  }

  // ------------------------------------------------------------------ acciones ETL
  const ETIQUETAS = {
    viajes_nuevos: "Viajes nuevos", viajes_completados: "Viajes en curso completados",
    clientes_nuevos: "Clientes nuevos", clientes_actualizados: "Clientes actualizados",
    pedidos_nuevos: "Pedidos nuevos", pedidos_completados: "Pedidos en curso entregados",
    productos_actualizados: "Productos con nuevo precio",
  };
  const etiqueta = (k) => ETIQUETAS[k] || (k.charAt(0).toUpperCase() + k.slice(1)).replace(/_/g, " ");

  function resultado(titulo, tipo, pares) {
    const box = $("#e-resultado");
    box.replaceChildren(h("h3", { className: tipo ? `status--${tipo}` : "" }, [tipo ? statusIcon(tipo) : null, titulo]));
    if (pares && pares.length) {
      box.appendChild(h("dl", null, pares.map(([k, v]) => h("div", null, [h("dt", { text: k }), h("dd", { text: v })]))));
    }
    box.hidden = false;
  }

  async function accion(nombre) {
    const botones = $$("[data-accion]");
    botones.forEach((b) => { b.disabled = true; });
    const textos = { simular: "Generando actividad nueva…", etl: "Ejecutando ETL incremental…", "etl-completo": "Ejecutando recarga completa…" };
    resultado(textos[nombre], null, []);
    try {
      if (nombre === "simular") {
        const r = await post("acciones/simular");
        const pares = [
          ...Object.entries(r.viajes).map(([k, v]) => [`Viajes · ${etiqueta(k)}`, fmt.int(v)]),
          ...Object.entries(r.delivery).map(([k, v]) => [`Delivery · ${etiqueta(k)}`, fmt.int(v)]),
        ];
        resultado("Actividad generada en las bases operativas. Ejecute el ETL para llevarla al DWH.", "good", pares);
      } else {
        const r = await post("acciones/etl", { completo: nombre === "etl-completo" });
        const ins = Object.values(r.cargadas).reduce((a, v) => a + (v.insertadas || 0), 0);
        const act = Object.values(r.cargadas).reduce((a, v) => a + (v.actualizadas || 0), 0);
        const pares = [
          ["Ejecución", `#${r.ejecucion_id} (${r.modo === "COMPLETO" ? "completa" : "incremental"})`],
          ["Registros extraídos", fmt.int(Object.values(r.extraidas).reduce((a, b) => a + b, 0))],
          ["Filas insertadas", fmt.int(ins)],
          ["Filas actualizadas", fmt.int(act)],
          ["Rechazos / advertencias", `${fmt.int(r.rechazos)} / ${fmt.int(r.advertencias)}`],
          ...Object.entries(r.cargadas).filter(([, v]) => v.insertadas || v.actualizadas || v.eliminadas)
            .map(([t, v]) => [t, `+${fmt.int(v.insertadas)} nuevas · ${fmt.int(v.actualizadas)} actualizadas${v.eliminadas ? ` · ${fmt.int(v.eliminadas)} eliminadas` : ""}`]),
        ];
        resultado("ETL finalizado con éxito.", "good", pares);
      }
      cache.clear();
      await cargarFiltros();
      await cargar();
    } catch (err) {
      resultado(`La acción falló: ${err.message}`, "critical", []);
      cache.clear();
      await cargar();
    } finally {
      botones.forEach((b) => { b.disabled = false; });
    }
  }

  $$("[data-accion]").forEach((b) => b.addEventListener("click", () => accion(b.dataset.accion)));

  // ------------------------------------------------------------------ carga de datos
  const RENDER = { resumen: renderResumen, clientes: renderClientes, delivery: renderDelivery, viajes: renderViajes, etl: renderEtl };

  function parametros(tab) {
    if (tab === "etl") return {};
    const p = {};
    if (state.anio) p.anio = state.anio;
    if (state.ciudad) p.ciudad = state.ciudad;
    if (state.servicio && (tab === "resumen" || tab === "clientes")) p.servicio = state.servicio;
    return p;
  }

  async function cargar() {
    const tab = state.tab;
    const params = parametros(tab);
    const clave = `${tab}?${new URLSearchParams(params)}`;
    const panel = $(`#panel-${tab}`);
    const id = ++requestId;
    panel.classList.add("is-loading");   // conserva el render anterior, atenuado
    try {
      let datos = cache.get(clave);
      if (!datos) {
        datos = await api(tab, params);
        cache.set(clave, datos);
      }
      if (id !== requestId) return;      // llegó una petición más reciente
      mostrarAlerta("");
      RENDER[tab](datos);
    } catch (err) {
      if (id === requestId) mostrarAlerta(err.message);
    } finally {
      if (id === requestId) panel.classList.remove("is-loading");
    }
  }

  async function cargarFiltros() {
    try {
      const f = await api("filtros");
      rango = f.rango;
      llenarSelect($("#f-anio"), f.anios.map(String), "Todos");
      llenarSelect($("#f-ciudad"), f.ciudades, "Todas");
      $("#rango-datos").textContent = rango && rango.desde ? `Datos del ${fmt.dia(rango.desde)} al ${fmt.dia(rango.hasta)}` : "";
      sincronizarFormulario();
    } catch (err) {
      mostrarAlerta(err.message);
    }
  }

  function llenarSelect(select, valores, todos) {
    const actual = select.value;
    select.replaceChildren(h("option", { text: todos, attrs: { value: "" } }), ...valores.map((v) => h("option", { text: v, attrs: { value: v } })));
    select.value = valores.includes(actual) ? actual : "";
  }

  // ------------------------------------------------------------------ pestañas y filtros
  function sincronizarFormulario() {
    const form = $("#filtros");
    form.anio.value = state.anio;
    form.ciudad.value = state.ciudad;
    if (form.anio.value !== state.anio) state.anio = "";
    if (form.ciudad.value !== state.ciudad) state.ciudad = "";
    for (const r of form.querySelectorAll("input[name=servicio]")) r.checked = r.value === state.servicio;
  }

  function aplicarPestana() {
    for (const b of $$("[role=tab]")) {
      const activa = b.dataset.tab === state.tab;
      b.setAttribute("aria-selected", String(activa));
      b.tabIndex = activa ? 0 : -1;
    }
    for (const t of TABS) $(`#panel-${t}`).hidden = t !== state.tab;
    $("#filtros").classList.toggle("is-hidden", state.tab === "etl");
    const sinServicio = state.tab === "delivery" || state.tab === "viajes";
    $("#f-servicio").classList.toggle("is-disabled", sinServicio);
    $("#f-servicio").setAttribute("aria-disabled", String(sinServicio));
    for (const r of $$("#f-servicio input")) r.disabled = sinServicio;
    $("#filtros-nota").textContent = NOTAS[state.tab] || "";
    escribirHash();
  }

  function cambiarPestana(tab) {
    if (tab === state.tab) return;
    C.hideTooltip();
    state.tab = tab;
    aplicarPestana();
    cargar();
  }

  const tablist = $("[role=tablist]");
  tablist.addEventListener("click", (ev) => {
    const b = ev.target.closest("[role=tab]");
    if (b) cambiarPestana(b.dataset.tab);
  });
  tablist.addEventListener("keydown", (ev) => {
    const i = TABS.indexOf(state.tab);
    let j = null;
    if (ev.key === "ArrowRight") j = (i + 1) % TABS.length;
    if (ev.key === "ArrowLeft") j = (i - 1 + TABS.length) % TABS.length;
    if (ev.key === "Home") j = 0;
    if (ev.key === "End") j = TABS.length - 1;
    if (j == null) return;
    ev.preventDefault();
    cambiarPestana(TABS[j]);
    $(`#tab-${TABS[j]}`).focus();
  });

  const form = $("#filtros");
  form.addEventListener("change", () => {
    state.anio = form.anio.value;
    state.ciudad = form.ciudad.value;
    state.servicio = (form.querySelector("input[name=servicio]:checked") || {}).value || "";
    escribirHash();
    cargar();
  });
  form.addEventListener("reset", (ev) => {
    ev.preventDefault();
    Object.assign(state, { anio: "", servicio: "", ciudad: "" });
    sincronizarFormulario();
    escribirHash();
    cargar();
  });
  form.addEventListener("submit", (ev) => ev.preventDefault());

  // ------------------------------------------------------------------ tema
  const TEMAS = [["", "Sistema"], ["light", "Claro"], ["dark", "Oscuro"]];
  function aplicarTema(valor) {
    if (valor) document.documentElement.setAttribute("data-theme", valor);
    else document.documentElement.removeAttribute("data-theme");
    $("#tema-texto").textContent = (TEMAS.find((t) => t[0] === valor) || TEMAS[0])[1];
    $("#tema").setAttribute("aria-label", `Tema: ${$("#tema-texto").textContent}. Cambiar tema`);
  }
  $("#tema").addEventListener("click", () => {
    const actual = document.documentElement.getAttribute("data-theme") || "";
    const siguiente = TEMAS[(TEMAS.findIndex((t) => t[0] === actual) + 1) % TEMAS.length][0];
    aplicarTema(siguiente);
    try {
      if (siguiente) localStorage.setItem("movigo-tema", siguiente); else localStorage.removeItem("movigo-tema");
    } catch (e) { /* sin almacenamiento: el cambio dura hasta recargar */ }
  });
  aplicarTema(document.documentElement.getAttribute("data-theme") || "");

  // ------------------------------------------------------------------ inicio
  window.addEventListener("hashchange", () => {
    leerHash();
    sincronizarFormulario();
    aplicarPestana();
    cargar();
  });

  leerHash();
  aplicarPestana();
  cargarFiltros().then(() => {
    escribirHash();
    cargar();
    if (state.tab !== "etl") api("etl").then((d) => pildoraEtl(d.ejecuciones[0])).catch(() => {});
  });
})();
