const state = {
  area: "ALL",
  demandPct: 0,
  qcExtraDelay: 0,
  includeQc: false,
  selectedSkuId: null,
  data: null,
  sqlPresets: {},
};

const fmtNum = (n) => new Intl.NumberFormat("es-AR").format(Math.round(n || 0));
const fmtDec = (n, d = 1) =>
  new Intl.NumberFormat("es-AR", { minimumFractionDigits: d, maximumFractionDigits: d }).format(n || 0);

const tooltip = document.getElementById("svgTooltip");

function showTip(evt, html) {
  tooltip.innerHTML = html;
  tooltip.style.opacity = "1";
  tooltip.style.left = `${Math.min(window.innerWidth - 290, evt.clientX + 12)}px`;
  tooltip.style.top = `${Math.max(10, evt.clientY - 12)}px`;
}
function hideTip() {
  tooltip.style.opacity = "0";
}

function badgeClass(val) {
  const s = String(val || "").toLowerCase();
  if (s.includes("crític") || s.includes("quiebre") || s.includes("bloquead")) return "badge-danger";
  if (s.includes("alto") || s.includes("bajo") || s.includes("alerta") || s.includes("sobrestock")) return "badge-warn";
  if (s.includes("saludable") || s.includes("liberado") || s === "ok" || s.includes("completada")) return "badge-success";
  if (s.includes("esencial") || s.includes("en_fraccionamiento") || s.includes("en_elaboracion") || s.includes("activación")) return "badge-info";
  return "badge-neutral";
}

async function fetchDashboard() {
  const params = new URLSearchParams({
    demand_pct: state.demandPct,
    qc_extra_delay: state.qcExtraDelay,
    include_qc: state.includeQc,
    area: state.area,
  });
  const res = await fetch(`/api/dashboard?${params.toString()}`);
  state.data = await res.json();
  if (!state.selectedSkuId || !state.data.skus.some((s) => s.sku_id === state.selectedSkuId)) {
    state.selectedSkuId = state.data.skus[0]?.sku_id || null;
  }
  renderAll();
}

function renderAll() {
  const d = state.data;
  if (!d) return;

  // Header model chips
  document.getElementById("hdrQcAuc").textContent = d.ml_metrics.qc_model.roc_auc.toFixed(3);
  document.getElementById("hdrFcMape").textContent = `${d.ml_metrics.demand_model.avg_backtest_mape_pct}%`;

  // KPIs
  document.getElementById("kpiCriticalSkus").textContent = d.kpis.critical_coverage_skus;
  document.getElementById("kpiTotalSkus").textContent = `de ${d.kpis.total_skus} SKUs analizados`;
  document.getElementById("kpiBlockedFracc").textContent = d.kpis.blocked_fraccionamiento_skus;
  document.getElementById("kpiQcRisk").textContent = d.kpis.qc_high_risk_lots;
  document.getElementById("kpiQuarantineUsd").textContent = `USD ${fmtNum(d.kpis.quarantine_value_usd)} en cuarentena`;
  document.getElementById("kpiOrdersSuggested").textContent =
    d.kpis.suggested_prod_batches + d.kpis.suggested_purchase_orders;
  document.getElementById("kpiBatchesSuggested").textContent =
    `${d.kpis.suggested_prod_batches} lotes prod. / ${d.kpis.suggested_purchase_orders} OCs`;
  document.getElementById("kpiMonthlyComp").textContent = `${d.kpis.monthly_compliance_pct}%`;

  renderCoverageChart(d.skus);
  populateSkuSelect(d.skus);
  renderForecastChart();
  renderSkuTable(d.skus);

  renderActionQueue(d.action_queue);
  renderMlCards(d.ml_metrics);
  renderFeatureImportance(d.ml_metrics.qc_feature_importances);
  renderQcLotsTable(d.qc_lots);

  renderMaterialsTable(d.materials);
  renderPoTable(d.purchase_orders);

  renderAreaCards(d.area_summary);
  renderCapacityChart(d.plant_capacity);
  renderScheduleTable(d.weekly_schedule);
}

/* ---------- CHARTS (Pure Precision SVG) ---------- */
function renderCoverageChart(skus) {
  const container = document.getElementById("coverageChart");
  const list = skus.slice(0, 14);
  const rowH = 23;
  const padL = 175;
  const padR = 26;
  const padT = 22;
  const padB = 28;
  const width = 620;
  const height = padT + padB + list.length * rowH;
  const maxDays = Math.max(45, ...list.map((s) => s.dos_con_qc), 30);
  const xScale = (v) => padL + (Math.min(v, maxDays) / maxDays) * (width - padL - padR);

  let svg = `<svg viewBox="0 0 ${width} ${height}" width="100%" height="100%" style="overflow:visible">`;
  // Threshold lines 15d and 20d
  [15, 20].forEach((th) => {
    const x = xScale(th);
    const col = th === 15 ? "#c92a2a" : "#b45309";
    svg += `<line x1="${x}" y1="${padT - 6}" x2="${x}" y2="${height - padB}" stroke="${col}" stroke-dasharray="4 3" stroke-width="1.2"/>`;
    svg += `<text x="${x}" y="${padT - 10}" text-anchor="middle" font-size="10" font-weight="600" fill="${col}">${th}d</text>`;
  });

  list.forEach((s, i) => {
    const y = padT + i * rowH;
    const isSel = s.sku_id === state.selectedSkuId;
    const wConQc = Math.max(2, xScale(s.dos_con_qc) - padL);
    const wLib = Math.max(2, xScale(s.dos_liberado) - padL);
    const barCol = s.dos_active < 10 ? "#c92a2a" : s.dos_active < 20 ? "#d97706" : "#0b5d6c";
    const shortName = s.product_name.length > 25 ? s.product_name.slice(0, 24) + "…" : s.product_name;

    svg += `<g class="cov-row" data-sku="${s.sku_id}" style="cursor:pointer">`;
    if (isSel) {
      svg += `<rect x="0" y="${y + 1}" width="${width}" height="${rowH - 2}" rx="4" fill="#e6f4f6" />`;
    }
    svg += `<text x="${padL - 8}" y="${y + 15}" text-anchor="end" font-size="11" font-weight="${isSel ? 700 : 500}" fill="#1e293b">${shortName}</text>`;
    // Potential with QC bar (light)
    svg += `<rect x="${padL}" y="${y + 5}" width="${wConQc}" height="12" rx="3" fill="#cbd5e1" opacity="0.7" />`;
    // Liberated bar (solid)
    svg += `<rect x="${padL}" y="${y + 5}" width="${wLib}" height="12" rx="3" fill="${barCol}" />`;
    svg += `<text x="${xScale(s.dos_con_qc) + 6}" y="${y + 15}" font-size="10.5" font-family="JetBrains Mono, monospace" fill="#334155">${s.dos_liberado}d${s.dos_con_qc > s.dos_liberado ? ` (+${(s.dos_con_qc - s.dos_liberado).toFixed(0)}d CC)` : ""}</text>`;
    svg += `</g>`;
  });

  // Axis ticks
  [0, 10, 20, 30, 40].forEach((t) => {
    if (t <= maxDays) {
      const x = xScale(t);
      svg += `<text x="${x}" y="${height - 8}" text-anchor="middle" font-size="10" fill="#64748b">${t}d</text>`;
    }
  });
  svg += `</svg>`;
  container.innerHTML = svg;

  container.querySelectorAll(".cov-row").forEach((el) => {
    const skuId = el.getAttribute("data-sku");
    const sku = list.find((s) => s.sku_id === skuId);
    el.addEventListener("mouseenter", (e) => {
      showTip(
        e,
        `<strong>${sku.product_name}</strong><br>Liberado: <b>${sku.dos_liberado} días</b><br>Con Cuarentena CC: <b>${sku.dos_con_qc} días</b><br>Readiness Fracc: <b>${sku.fracc_readiness_pct}%</b>`
      );
    });
    el.addEventListener("mouseleave", hideTip);
    el.addEventListener("click", () => {
      state.selectedSkuId = skuId;
      document.getElementById("skuForecastSelect").value = skuId;
      renderCoverageChart(state.data.skus);
      renderForecastChart();
    });
  });
}

function populateSkuSelect(skus) {
  const sel = document.getElementById("skuForecastSelect");
  sel.innerHTML = skus
    .map((s) => `<option value="${s.sku_id}" ${s.sku_id === state.selectedSkuId ? "selected" : ""}>${s.sku_id} · ${s.product_name}</option>`)
    .join("");
}

function renderForecastChart() {
  const container = document.getElementById("forecastChart");
  const sku = state.data.skus.find((s) => s.sku_id === state.selectedSkuId) || state.data.skus[0];
  if (!sku) {
    container.innerHTML = "<p class='panel-sub'>Sin datos para el filtro seleccionado.</p>";
    return;
  }

  document.getElementById("forecastTitle").textContent = `Pronóstico ML: ${sku.product_name}`;
  document.getElementById("forecastSub").textContent =
    `MAPE histórico: ${sku.backtest_mape_pct}% · Forecast Mes+1: ${fmtNum(sku.forecast_next_month)} unid. · Safety Stock Dinámico: ${fmtNum(sku.dynamic_safety_stock)} unid.`;

  const series = sku.history_series;
  const pts = [...series.map((r) => ({ label: r.year_month, val: r.actual_units, type: "hist" })), { label: "Mes+1 (ML)", val: sku.forecast_next_month, type: "fc" }];

  const width = 560;
  const height = 270;
  const padL = 58;
  const padR = 24;
  const padT = 22;
  const padB = 36;
  const vals = pts.map((p) => p.val);
  const minV = Math.min(...vals) * 0.85;
  const maxV = Math.max(...vals) * 1.1;
  const xAt = (i) => padL + (i / (pts.length - 1)) * (width - padL - padR);
  const yAt = (v) => padT + (1 - (v - minV) / Math.max(1, maxV - minV)) * (height - padT - padB);

  let svg = `<svg viewBox="0 0 ${width} ${height}" width="100%" height="100%">`;
  // Horizontal grid
  for (let g = 0; g <= 4; g++) {
    const v = minV + (g / 4) * (maxV - minV);
    const y = yAt(v);
    svg += `<line x1="${padL}" y1="${y}" x2="${width - padR}" y2="${y}" stroke="#e2e8f0" stroke-width="1"/>`;
    svg += `<text x="${padL - 8}" y="${y + 4}" text-anchor="end" font-size="10" font-family="JetBrains Mono, monospace" fill="#64748b">${Math.round(v / 1000)}k</text>`;
  }

  // Historical path
  const histPts = pts.slice(0, -1).map((p, i) => `${xAt(i)},${yAt(p.val)}`).join(" ");
  svg += `<polyline fill="none" stroke="#0b5d6c" stroke-width="2.3" points="${histPts}" />`;

  // Forecast dashed segment
  const lastH = pts[pts.length - 2];
  const fcP = pts[pts.length - 1];
  svg += `<line x1="${xAt(pts.length - 2)}" y1="${yAt(lastH.val)}" x2="${xAt(pts.length - 1)}" y2="${yAt(fcP.val)}" stroke="#087f5b" stroke-width="2.5" stroke-dasharray="5 4" />`;

  // Target horizontal line
  const yTarget = yAt(sku.objetivo_mensual_unid);
  if (yTarget >= padT && yTarget <= height - padB) {
    svg += `<line x1="${padL}" y1="${yTarget}" x2="${width - padR}" y2="${yTarget}" stroke="#b45309" stroke-dasharray="3 3" stroke-width="1.2"/>`;
    svg += `<text x="${width - padR}" y="${yTarget - 5}" text-anchor="end" font-size="10" font-weight="600" fill="#b45309">Obj. Mensual</text>`;
  }

  // Circles
  pts.forEach((p, i) => {
    const cx = xAt(i);
    const cy = yAt(p.val);
    const fill = p.type === "fc" ? "#087f5b" : "#0b5d6c";
    const r = p.type === "fc" ? 5 : 3.2;
    svg += `<circle class="fc-pt" data-idx="${i}" cx="${cx}" cy="${cy}" r="${r}" fill="${fill}" stroke="#fff" stroke-width="1.5" style="cursor:pointer"/>`;
    if (i % 6 === 0 || i === pts.length - 1) {
      svg += `<text x="${cx}" y="${height - 12}" text-anchor="middle" font-size="10" fill="#64748b">${p.label}</text>`;
    }
  });
  svg += `</svg>`;
  container.innerHTML = svg;

  container.querySelectorAll(".fc-pt").forEach((el) => {
    const idx = Number(el.getAttribute("data-idx"));
    const p = pts[idx];
    el.addEventListener("mouseenter", (e) => {
      showTip(e, `<strong>${p.label}</strong><br>${p.type === "fc" ? "Forecast ML" : "Demanda Real"}: <b>${fmtNum(p.val)} unid.</b>`);
    });
    el.addEventListener("mouseleave", hideTip);
  });
}

function renderFeatureImportance(items) {
  const container = document.getElementById("featureImportanceChart");
  const width = 420;
  const rowH = 26;
  const padL = 155;
  const padR = 45;
  const height = items.length * rowH + 14;
  const maxVal = Math.max(40, ...items.map((x) => x.importance_pct));

  let svg = `<svg viewBox="0 0 ${width} ${height}" width="100%" height="100%">`;
  items.forEach((item, i) => {
    const y = 6 + i * rowH;
    const bw = (item.importance_pct / maxVal) * (width - padL - padR);
    svg += `<text x="${padL - 8}" y="${y + 15}" text-anchor="end" font-size="11" fill="#334155">${item.feature}</text>`;
    svg += `<rect x="${padL}" y="${y + 4}" width="${bw}" height="14" rx="3" fill="#0b5d6c"/>`;
    svg += `<text x="${padL + bw + 6}" y="${y + 15}" font-size="11" font-family="JetBrains Mono, monospace" fill="#0f172a">${item.importance_pct}%</text>`;
  });
  svg += `</svg>`;
  container.innerHTML = svg;
}

function renderCapacityChart(capRows) {
  const container = document.getElementById("capacityChart");
  if (!capRows.length) {
    container.innerHTML = "<p class='panel-sub'>Sin datos de capacidad.</p>";
    return;
  }
  const lines = [...new Set(capRows.map((r) => r.line_id))];
  const weeks = ["Sem 1", "Sem 2", "Sem 3", "Sem 4"];
  const width = 920;
  const height = 270;
  const padL = 48;
  const padR = 20;
  const padT = 22;
  const padB = 46;
  const maxU = Math.max(120, ...capRows.map((r) => r.utilization_pct));
  const yAt = (v) => padT + (1 - v / maxU) * (height - padT - padB);
  const grpW = (width - padL - padR) / lines.length;
  const barW = Math.min(26, (grpW - 22) / weeks.length);

  let svg = `<svg viewBox="0 0 ${width} ${height}" width="100%" height="100%">`;
  [0, 50, 90, 100].forEach((t) => {
    const y = yAt(t);
    const isWarn = t === 90;
    svg += `<line x1="${padL}" y1="${y}" x2="${width - padR}" y2="${y}" stroke="${isWarn ? "#c92a2a" : "#e2e8f0"}" stroke-dasharray="${isWarn ? "4 3" : ""}" stroke-width="${isWarn ? 1.4 : 1}"/>`;
    svg += `<text x="${padL - 8}" y="${y + 4}" text-anchor="end" font-size="10" font-family="JetBrains Mono, monospace" fill="${isWarn ? "#c92a2a" : "#64748b"}">${t}%</text>`;
  });

  lines.forEach((lid, li) => {
    const gx = padL + li * grpW + 10;
    weeks.forEach((wk, wi) => {
      const row = capRows.find((r) => r.line_id === lid && r.week_label === wk);
      if (!row) return;
      const bx = gx + wi * (barW + 4);
      const by = yAt(row.utilization_pct);
      const bh = Math.max(2, yAt(0) - by);
      const col = row.utilization_pct >= 90 ? "#c92a2a" : row.utilization_pct >= 70 ? "#d97706" : "#0b5d6c";
      svg += `<rect class="cap-bar" data-lid="${lid}" data-wk="${wk}" x="${bx}" y="${by}" width="${barW}" height="${bh}" rx="3" fill="${col}" style="cursor:pointer"/>`;
    });
    const meta = capRows.find((r) => r.line_id === lid);
    svg += `<text x="${gx + (weeks.length * (barW + 4)) / 2 - 2}" y="${height - 22}" text-anchor="middle" font-size="11" font-weight="700" fill="#0f172a">${lid}</text>`;
    svg += `<text x="${gx + (weeks.length * (barW + 4)) / 2 - 2}" y="${height - 8}" text-anchor="middle" font-size="10" fill="#64748b">${meta.area_type}</text>`;
  });
  svg += `</svg>`;
  container.innerHTML = svg;

  container.querySelectorAll(".cap-bar").forEach((el) => {
    const lid = el.getAttribute("data-lid");
    const wk = el.getAttribute("data-wk");
    const row = capRows.find((r) => r.line_id === lid && r.week_label === wk);
    el.addEventListener("mouseenter", (e) => {
      showTip(
        e,
        `<strong>${row.line_name} (${row.week_label})</strong><br>Utilización: <b>${row.utilization_pct}%</b><br>Horas Prod + Limpieza GMP: <b>${row.total_loaded_hours}h / ${row.effective_capacity_hours}h</b><br>Lotes: ${row.total_batches}`
      );
    });
    el.addEventListener("mouseleave", hideTip);
  });
}

/* ---------- TABLES ---------- */
function renderSkuTable(skus) {
  const tbody = document.querySelector("#skuTable tbody");
  tbody.innerHTML = skus
    .map(
      (s) => `
    <tr>
      <td><strong>${s.product_name}</strong><span class="sku-sub">${s.sku_id} · ${s.forma_farmaceutica}</span></td>
      <td><span class="badge ${s.area_type === "Sólidos" ? "badge-info" : "badge-neutral"}">${s.area_type}</span></td>
      <td><span class="badge ${badgeClass(s.criticidad_ven === "Vital" ? "crític" : s.criticidad_ven)}">${s.criticidad_ven}</span></td>
      <td class="num">${fmtNum(s.stock_liberado_pt)}</td>
      <td class="num">${fmtNum(s.stock_cuarentena_pt)}</td>
      <td class="num">${fmtNum(s.forecast_next_month)}</td>
      <td class="num"><span class="badge ${badgeClass(s.cov_status)}">${fmtDec(s.dos_active)} d</span></td>
      <td class="num"><span class="badge ${s.fracc_readiness_pct < 100 ? "badge-danger" : "badge-success"}">${s.fracc_readiness_pct}%</span></td>
      <td>${s.blocking_materials.length ? s.blocking_materials.join(", ") : "<span class='sku-sub'>Completo para fraccionar</span>"}</td>
      <td class="num">${s.suggested_batches > 0 ? `<strong>${s.suggested_batches} lotes</strong><span class="sku-sub">${fmtNum(s.suggested_units)} u</span>` : "—"}</td>
    </tr>`
    )
    .join("");
}

function renderActionQueue(items) {
  const tbody = document.querySelector("#actionQueueTable tbody");
  tbody.innerHTML = items
    .slice(0, 14)
    .map(
      (a) => `
    <tr>
      <td><span class="badge ${badgeClass(a.action_type)}">${a.action_type}</span></td>
      <td class="num">${a.reference_id}</td>
      <td><strong>${a.material_name}</strong><span class="sku-sub">${a.eta_or_wait}</span></td>
      <td><span class="badge ${badgeClass(a.criticidad_ven === "Vital" ? "crític" : a.criticidad_ven)}">${a.criticidad_ven}</span></td>
      <td class="num">${a.qty_label}</td>
      <td><span class="badge ${badgeClass(a.risk_or_status)}">${a.risk_or_status}</span></td>
      <td>${a.recommended_action}</td>
    </tr>`
    )
    .join("");
}

function renderMlCards(ml) {
  const q = ml.qc_model;
  document.getElementById("mlMetricCards").innerHTML = `
    <div class="ml-mini"><span>ROC-AUC Test</span><strong>${q.roc_auc.toFixed(3)}</strong></div>
    <div class="ml-mini"><span>Accuracy</span><strong>${(q.accuracy * 100).toFixed(1)}%</strong></div>
    <div class="ml-mini"><span>MAE Liberación</span><strong>${q.mae_days} d</strong></div>
  `;
}

function renderQcLotsTable(lots) {
  const tbody = document.querySelector("#qcLotsTable tbody");
  tbody.innerHTML = lots
    .map(
      (l) => `
    <tr>
      <td class="num">${l.lot_id}</td>
      <td><strong>${l.material_name}</strong><span class="sku-sub">${l.material_id} · ${l.criticidad_ven}</span></td>
      <td>${l.supplier_name} <span class="sku-sub">${l.supplier_tier}${l.prior_deviation_flag ? " · Desvío previo" : ""}</span></td>
      <td>${l.qc_assay_complexity}</td>
      <td class="num">${fmtDec(l.qty, 1)} ${l.uom}</td>
      <td class="num">${l.days_in_quarantine}d / ${l.sla_days}d</td>
      <td class="num"><strong>${l.prob_delay_pct}%</strong></td>
      <td class="num">+${l.est_remaining_days} d</td>
      <td><span class="badge ${badgeClass(l.qc_risk_level)}">${l.qc_risk_level}</span></td>
    </tr>`
    )
    .join("");
}

function renderMaterialsTable(mats) {
  const tbody = document.querySelector("#materialsTable tbody");
  tbody.innerHTML = mats
    .map(
      (m) => `
    <tr>
      <td><strong>${m.material_name}</strong><span class="sku-sub">${m.material_id} · ${m.criticidad_ven} · Merma ${m.merma_fracc_pct}%</span></td>
      <td>${m.category}</td>
      <td>${m.requires_fractionation ? "Sí" : "No"}</td>
      <td class="num">${fmtDec(m.disponible_real, 1)} ${m.uom}</td>
      <td class="num">${fmtDec(m.CUARENTENA_CC, 1)}</td>
      <td class="num">${fmtDec(m.BLOQUEADO, 1)}</td>
      <td class="num">${fmtDec(m.monthly_gross_req, 1)}</td>
      <td class="num">${m.coverage_days_liberado >= 999 ? "∞" : `${m.coverage_days_liberado} d`}</td>
      <td class="num">${m.qty_en_orden > 0 ? fmtNum(m.qty_en_orden) : "—"}</td>
      <td class="num">${m.suggested_po_qty > 0 ? `<strong>${fmtNum(m.suggested_po_qty)} ${m.uom}</strong>` : "—"}</td>
      <td><span class="badge ${badgeClass(m.material_status)}">${m.material_status}</span></td>
    </tr>`
    )
    .join("");
}

function renderPoTable(pos) {
  const tbody = document.querySelector("#poTable tbody");
  tbody.innerHTML = pos
    .map(
      (p) => `
    <tr>
      <td class="num"><strong>${p.po_id}</strong><span class="sku-sub">${p.req_id}</span></td>
      <td>${p.material_name}</td>
      <td>${p.supplier_name}</td>
      <td class="num">${fmtNum(p.qty_ordered)} ${p.uom}</td>
      <td>${p.order_date}</td>
      <td>${p.eta_date} (${p.eta_days}d)</td>
      <td><span class="badge badge-info">${p.status}</span></td>
      <td><span class="badge ${badgeClass(p.priority_level === "Crítica" ? "crític" : p.priority_level)}">${p.priority_level}</span></td>
    </tr>`
    )
    .join("");
}

function renderAreaCards(areas) {
  const row = document.getElementById("areaCardsRow");
  row.innerHTML = areas
    .map(
      (a) => `
    <article class="area-card">
      <div class="area-card-head">
        <h3>Planta ${a.area_type} (${a.sku_count} SKUs)</h3>
        <span class="badge ${a.cumplimiento_mensual_pct >= 95 ? "badge-success" : "badge-warn"}">Cumplimiento: ${a.cumplimiento_mensual_pct}%</span>
      </div>
      <div class="area-stats">
        <div class="area-stat"><span>Obj. Mensual</span><strong>${fmtNum(a.objetivo_mensual_unid)} u</strong></div>
        <div class="area-stat"><span>Programado</span><strong>${fmtNum(a.scheduled_units)} u</strong></div>
        <div class="area-stat"><span>Uso Prom.</span><strong>${a.avg_utilization_pct}%</strong></div>
        <div class="area-stat"><span>Pico / Cuellos</span><strong style="color:${a.bottleneck_weeks > 0 ? "#c92a2a" : "#087f5b"}">${a.peak_utilization_pct}% (${a.bottleneck_weeks})</strong></div>
      </div>
    </article>`
    )
    .join("");
}

function renderScheduleTable(rows) {
  const tbody = document.querySelector("#scheduleTable tbody");
  tbody.innerHTML = rows
    .map(
      (r) => `
    <tr>
      <td><strong>${r.week_label}</strong></td>
      <td class="num">${r.order_id}</td>
      <td class="num">${r.line_id}</td>
      <td><span class="badge ${r.area_type === "Sólidos" ? "badge-info" : "badge-neutral"}">${r.area_type}</span></td>
      <td><strong>${r.product_name}</strong><span class="sku-sub">${r.criticidad_ven} · Cob: ${r.dos_active}d</span></td>
      <td class="num">${r.planned_batches}</td>
      <td class="num">${fmtNum(r.planned_units)}</td>
      <td class="num">${r.required_hours} h</td>
      <td class="num"><span class="badge ${r.fracc_readiness_pct < 100 ? "badge-danger" : "badge-success"}">${r.fracc_readiness_pct}%</span></td>
      <td class="num"><strong>${r.auto_priority_score}</strong></td>
      <td><span class="badge ${badgeClass(r.status)}">${r.status}</span></td>
    </tr>`
    )
    .join("");
}

/* ---------- SQL EXPLORER ---------- */
async function initSqlExplorer() {
  const res = await fetch("/api/sql/presets");
  state.sqlPresets = await res.json();
  const labels = {
    material_gmp_stock_summary: "1. Stock GMP & Fraccionamiento",
    qc_quarantine_bottlenecks: "2. Cuarentena CC & Histórico",
    sku_coverage_baseline: "3. Cobertura SKUs (Window Fn)",
    plant_capacity_utilization: "4. Capacidad Sólidos / No Sólidos",
  };
  const box = document.getElementById("sqlPresetButtons");
  box.innerHTML = Object.keys(state.sqlPresets)
    .map((k) => `<button type="button" class="btn-secondary sql-preset-btn" data-key="${k}">${labels[k] || k}</button>`)
    .join("");

  box.querySelectorAll(".sql-preset-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      const key = btn.getAttribute("data-key");
      document.getElementById("sqlInput").value = state.sqlPresets[key];
      runSqlQuery();
    });
  });

  const firstKey = Object.keys(state.sqlPresets)[0];
  if (firstKey) {
    document.getElementById("sqlInput").value = state.sqlPresets[firstKey];
    runSqlQuery();
  }
}

async function runSqlQuery() {
  const sql = document.getElementById("sqlInput").value;
  const meta = document.getElementById("sqlMeta");
  const thead = document.querySelector("#sqlResultTable thead");
  const tbody = document.querySelector("#sqlResultTable tbody");
  meta.textContent = "Ejecutando...";

  try {
    const res = await fetch("/api/sql/run", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ sql }),
    });
    const data = await res.json();
    if (!res.ok) {
      meta.textContent = `Error: ${data.detail}`;
      thead.innerHTML = "";
      tbody.innerHTML = "";
      return;
    }
    meta.textContent = `${data.rows.length} filas devueltas`;
    thead.innerHTML = `<tr>${data.columns.map((c) => `<th>${c}</th>`).join("")}</tr>`;
    tbody.innerHTML = data.rows
      .map((r) => `<tr>${data.columns.map((c) => `<td>${r[c]}</td>`).join("")}</tr>`)
      .join("");
  } catch (err) {
    meta.textContent = `Error de red: ${err.message}`;
  }
}

/* ---------- EVENT BINDING ---------- */
document.querySelectorAll(".tab-btn").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.querySelectorAll(".tab-btn").forEach((b) => {
      b.classList.remove("active");
      b.setAttribute("aria-selected", "false");
    });
    document.querySelectorAll(".tab-panel").forEach((p) => p.classList.remove("active"));
    btn.classList.add("active");
    btn.setAttribute("aria-selected", "true");
    document.getElementById(btn.getAttribute("data-tab")).classList.add("active");
  });
});

document.querySelectorAll(".seg-btn").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.querySelectorAll(".seg-btn").forEach((b) => b.classList.remove("active"));
    btn.classList.add("active");
    state.area = btn.getAttribute("data-area");
    fetchDashboard();
  });
});

const demandSlider = document.getElementById("demandSlider");
demandSlider.addEventListener("input", () => {
  state.demandPct = Number(demandSlider.value);
  document.getElementById("demandVal").textContent = `${state.demandPct >= 0 ? "+" : ""}${state.demandPct}%`;
});
demandSlider.addEventListener("change", fetchDashboard);

const qcDelaySlider = document.getElementById("qcDelaySlider");
qcDelaySlider.addEventListener("input", () => {
  state.qcExtraDelay = Number(qcDelaySlider.value);
  document.getElementById("qcDelayVal").textContent = `+${state.qcExtraDelay} días`;
});
qcDelaySlider.addEventListener("change", fetchDashboard);

document.getElementById("includeQcToggle").addEventListener("change", (e) => {
  state.includeQc = e.target.checked;
  fetchDashboard();
});

document.getElementById("resetSimBtn").addEventListener("click", () => {
  state.area = "ALL";
  state.demandPct = 0;
  state.qcExtraDelay = 0;
  state.includeQc = false;
  demandSlider.value = 0;
  qcDelaySlider.value = 0;
  document.getElementById("demandVal").textContent = "0%";
  document.getElementById("qcDelayVal").textContent = "+0 días";
  document.getElementById("includeQcToggle").checked = false;
  document.querySelectorAll(".seg-btn").forEach((b) => {
    b.classList.toggle("active", b.getAttribute("data-area") === "ALL");
  });
  fetchDashboard();
});

document.getElementById("skuForecastSelect").addEventListener("change", (e) => {
  state.selectedSkuId = e.target.value;
  renderCoverageChart(state.data.skus);
  renderForecastChart();
});

document.getElementById("runSqlBtn").addEventListener("click", runSqlQuery);

fetchDashboard();
initSqlExplorer();
