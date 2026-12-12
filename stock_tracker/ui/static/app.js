const inr = (v) => (v == null ? "–" : `₹${Number(v).toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`);
const pct = (v) => (v == null ? "–" : `${Number(v) >= 0 ? "+" : ""}${Number(v).toFixed(2)}%`);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (ch) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", "\"": "&quot;", "'": "&#39;" }[ch]));

function toast(msg) {
  const el = document.getElementById("toast");
  el.textContent = msg;
  el.style.display = "block";
  clearTimeout(window._toastTimer);
  window._toastTimer = setTimeout(() => (el.style.display = "none"), 3500);
}

async function api(url, opts = {}) {
  const res = await fetch(url, {
    headers: { "Content-Type": "application/json" },
    ...opts,
  });
  if (!res.ok) {
    let detail = res.statusText;
    try { detail = (await res.json()).detail || detail; } catch {}
    throw new Error(detail);
  }
  return res.json();
}

// Navigation
document.querySelectorAll(".tab-btn").forEach((btn) => {
  btn.addEventListener("click", () => switchTab(btn.dataset.tab));
});

function switchTab(tab) {
  document.querySelectorAll(".tab-btn").forEach((b) => b.classList.toggle("active", b.dataset.tab === tab));
  document.querySelectorAll(".tab-panel").forEach((p) => p.classList.toggle("active", p.id === `tab-${tab}`));
  if (tab === "portfolio") loadPortfolio();
  if (tab === "dashboard") loadWatchlist();
  if (tab === "analysis") loadAnalysis();
  if (tab === "screener") loadScreener();
  if (tab === "alerts") { loadAlerts(); loadNews(); }
  if (tab === "settings") loadSettings();
}

function chartColors() {
  const dark = document.documentElement.getAttribute("data-theme") !== "light";
  return {
    bg: dark ? "#11151e" : "#ffffff",
    text: dark ? "#94a3b8" : "#475569",
    grid: dark ? "#1c2231" : "#f1f5f9",
  };
}

function makeChart(containerId, height = 340) {
  const el = document.getElementById(containerId);
  el.innerHTML = "";
  const c = chartColors();
  if (!window.LightweightCharts) {
    el.innerHTML = "<div style='padding:20px;color:var(--text-muted)'>Chart library unavailable offline</div>";
    return null;
  }
  const chart = LightweightCharts.createChart(el, {
    width: el.clientWidth || 720,
    height,
    layout: { background: { color: c.bg }, textColor: c.text, fontFamily: "JetBrains Mono, monospace", fontSize: 11 },
    grid: { vertLines: { color: c.grid }, horzLines: { color: c.grid } },
    timeScale: { borderColor: c.grid },
    rightPriceScale: { borderColor: c.grid },
    crosshair: { mode: LightweightCharts.CrosshairMode.Normal },
  });
  if (window.ResizeObserver) {
    const ro = new ResizeObserver(() => {
      if (el.clientWidth > 0) chart.applyOptions({ width: el.clientWidth });
    });
    ro.observe(el);
  }
  return chart;
}

// Symbol Search
const searchInput = document.getElementById("global-search");
const searchDrop = document.getElementById("search-dropdown");
searchInput.addEventListener("input", async () => {
  const q = searchInput.value.trim();
  if (!q) { searchDrop.style.display = "none"; return; }
  const items = await api(`/api/symbols/search?q=${encodeURIComponent(q)}`);
  searchDrop.innerHTML = items.map((i) =>
    `<div class="search-item" onclick="openSymbol('${i.symbol}')"><span><strong>${i.symbol}</strong> <span style="color:var(--text-muted)">${i.name}</span></span><span class="tag">${i.sector}</span></div>`
  ).join("");
  searchDrop.style.display = items.length ? "block" : "none";
});
document.addEventListener("click", (e) => {
  if (!e.target.closest(".search-wrap")) searchDrop.style.display = "none";
});

function openSymbol(sym) {
  searchDrop.style.display = "none";
  searchInput.value = sym;
  document.getElementById("an-sym").value = sym;
  document.getElementById("ml-sym").value = sym;
  document.getElementById("bt-sym").value = sym;
  switchTab("analysis");
}

// Dashboard & Sidebar MarketWatch
async function refreshDashboard() {
  try {
    const d = await api("/api/dashboard");
    const isLive = d.data_source === "LIVE";
    document.getElementById("source-dot").className = `dot ${isLive ? "live" : ""}`;
    document.getElementById("source-text").textContent = d.data_source;
    document.getElementById("market-pill").textContent = d.market_open ? "NSE OPEN" : "NSE CLOSED";

    // Inline Header Indices Strip
    document.getElementById("indices-strip").innerHTML = d.indices.slice(0, 5).map((idx) => {
      const cls = idx.change >= 0 ? "up" : "dn";
      const pfx = idx.is_global ? "$" : (idx.symbol.includes("VIX") ? "" : "");
      return `<div class="idx-item">
        <span class="idx-name">${idx.name}</span>
        <span class="idx-px num">${idx.price != null ? pfx + Number(idx.price).toLocaleString("en-IN", { maximumFractionDigits: 2 }) : "–"}</span>
        <span class="${cls} num">${pct(idx.change_pct)}</span>
      </div>`;
    }).join("");

    // Left Sidebar MarketWatch
    const mw = d.watchlist_quotes || [];
    document.getElementById("mw-count").textContent = mw.length;
    document.getElementById("mw-list").innerHTML = mw.map((w) => {
      const cls = w.change >= 0 ? "up" : "dn";
      return `<div class="mw-row" onclick="openSymbol('${w.symbol}')">
        <div>
          <div class="mw-sym">${w.symbol.replace(".NS", "")}</div>
          <div class="mw-sub">${w.symbol.endsWith(".BO") ? "BSE" : "NSE"}</div>
        </div>
        <div class="mw-right num">
          <div class="mw-px ${cls}">${inr(w.price)}</div>
          <div class="mw-chg ${cls}">${w.change >= 0 ? "+" : ""}${Number(w.change || 0).toFixed(2)} (${pct(w.change_pct)})</div>
        </div>
      </div>`;
    }).join("") || `<div style="padding:14px;color:var(--text-muted);font-size:12px;">No symbols in MarketWatch.</div>`;

    // Portfolio KPIs
    const s = d.portfolio.summary;
    const pnlCls = s.unrealized_pnl >= 0 ? "up" : "dn";
    document.getElementById("dash-portfolio-cards").innerHTML = `
      <div class="panel"><div class="kpi-label">Invested Capital</div><div class="kpi-val num">${inr(s.invested)}</div><div class="kpi-sub">${s.holdings_count} Active Holdings</div></div>
      <div class="panel"><div class="kpi-label">Current Value</div><div class="kpi-val num ${pnlCls}">${inr(s.current_value)}</div><div class="kpi-sub num ${pnlCls}">Day: ${inr(s.day_pnl)}</div></div>
      <div class="panel"><div class="kpi-label">Unrealized P&amp;L</div><div class="kpi-val num ${pnlCls}">${inr(s.unrealized_pnl)}</div><div class="kpi-sub num ${pnlCls}">${pct(s.unrealized_pct)}</div></div>
      <div class="panel"><div class="kpi-label">XIRR / Realized</div><div class="kpi-val num">${s.xirr != null ? s.xirr + "%" : "–"}</div><div class="kpi-sub num">Realized: ${inr(s.realized_pnl)}</div></div>
    `;

    // Portfolio curve vs Nifty
    const c = d.portfolio_curve;
    const chart = makeChart("dash-curve-chart", 285);
    if (chart && c.dates.length) {
      const s1 = chart.addLineSeries({ color: "#2962ff", lineWidth: 2, title: "Portfolio" });
      s1.setData(c.dates.map((dt, i) => ({ time: dt, value: c.portfolio_norm[i] })));
      if (c.benchmark_norm.length) {
        const s2 = chart.addLineSeries({ color: "#f59e0b", lineWidth: 1.5, lineStyle: 2, title: "Nifty 50" });
        s2.setData(c.dates.map((dt, i) => ({ time: dt, value: c.benchmark_norm[i] })));
      }
      chart.timeScale().fitContent();
    }

    // Sector heatmap
    document.getElementById("sector-heatmap").innerHTML = d.sector_heatmap.map((sec) => {
      const up = sec.change_pct >= 0;
      const bg = up ? "var(--green-soft)" : "var(--red-soft)";
      return `<div class="heat-cell" style="background:${bg};">
        <span class="heat-name">${sec.sector}</span>
        <span class="heat-val num ${up ? "up" : "dn"}">${pct(sec.change_pct)}</span>
      </div>`;
    }).join("");

    if (d.triggered_alerts.length) {
      toast(d.triggered_alerts[0].message);
    }
  } catch (e) {
    toast("Sync error: " + e.message);
  }
}

async function addWatchlistFromSidebar() {
  const inp = document.getElementById("mw-add-input");
  const sym = inp.value.trim();
  if (!sym) return;
  try {
    await api("/api/watchlist", { method: "POST", body: JSON.stringify({ symbol: sym }) });
    inp.value = "";
    refreshDashboard();
    loadWatchlist();
  } catch (e) { toast(e.message); }
}

// Portfolio
async function loadPortfolio() {
  const d = await api("/api/portfolio");
  const s = d.summary;
  document.getElementById("portfolio-tax-bar").innerHTML = `
    <div class="panel"><div class="kpi-label">Realized STCG</div><div class="kpi-val num">${inr(s.stcg_realized)}</div></div>
    <div class="panel"><div class="kpi-label">Realized LTCG</div><div class="kpi-val num">${inr(s.ltcg_realized)}</div></div>
    <div class="panel"><div class="kpi-label">Dividends</div><div class="kpi-val num up">${inr(s.dividends)}</div></div>
    <div class="panel"><div class="kpi-label">Est. Capital Gains Tax</div><div class="kpi-val num">${inr(s.est_tax)}</div></div>
  `;
  document.getElementById("holdings-body").innerHTML = d.holdings.map((h) => `
    <tr>
      <td><strong>${h.symbol}</strong></td><td>${h.name}</td><td class="r num">${h.shares}</td>
      <td class="r num">${inr(h.avg_buy)}</td><td class="r num">${inr(h.current_price)}</td><td class="r num">${inr(h.invested)}</td>
      <td class="r num">${inr(h.current_value)}</td>
      <td class="r num ${h.unrealized_pnl >= 0 ? "up" : "dn"}">${inr(h.unrealized_pnl)} (${pct(h.unrealized_pct)})</td>
      <td class="r num ${h.day_pnl >= 0 ? "up" : "dn"}">${inr(h.day_pnl)}</td>
      <td class="r">
        <button class="btn btn-ghost btn-xs" onclick="openSymbol('${h.symbol}')">Chart</button>
        <button class="btn btn-danger btn-xs" onclick="deleteSymbolTx('${h.symbol}')">Del</button>
      </td>
    </tr>
  `).join("") || "<tr><td colspan='10' style='color:var(--text-muted)'>No holdings recorded yet.</td></tr>";

  document.getElementById("tx-body").innerHTML = d.transactions.map((t) => `
    <tr>
      <td class="num">${esc((t.date || "").slice(0, 10))}</td><td><strong>${esc(t.symbol)}</strong></td>
      <td><span class="tag">${esc(t.type)}</span></td>
      <td class="r num">${t.quantity}</td><td class="r num">${inr(t.price)}</td><td class="r num">${inr(t.fees)}</td>
      <td style="color:var(--text-muted)">${esc(t.notes || "")}</td>
      <td class="r"><button class="btn btn-danger btn-xs" onclick="deleteTx(${t.id})">Del</button></td>
    </tr>
  `).join("");
}

async function addTransaction() {
  try {
    await api("/api/portfolio/tx", {
      method: "POST",
      body: JSON.stringify({
        symbol: document.getElementById("tx-sym").value,
        type: document.getElementById("tx-type").value,
        quantity: Number(document.getElementById("tx-qty").value),
        price: Number(document.getElementById("tx-price").value),
        fees: Number(document.getElementById("tx-fees").value || 0),
        date: document.getElementById("tx-date").value || null,
        notes: document.getElementById("tx-notes").value,
      }),
    });
    toast("Transaction recorded");
    loadPortfolio();
    refreshDashboard();
  } catch (e) { toast("Error: " + e.message); }
}

async function deleteTx(id) {
  await api(`/api/portfolio/tx/${id}`, { method: "DELETE" });
  loadPortfolio();
}

async function deleteSymbolTx(sym) {
  await api(`/api/portfolio/symbol/${encodeURIComponent(sym)}`, { method: "DELETE" });
  loadPortfolio();
}

async function uploadCsv(ev) {
  const file = ev.target.files[0];
  if (!file) return;
  const csv_text = await file.text();
  const res = await api("/api/portfolio/import-csv", { method: "POST", body: JSON.stringify({ csv_text }) });
  toast(`Imported ${res.imported} rows (skipped ${res.skipped})`);
  loadPortfolio();
}

// Watchlist Table
async function loadWatchlist() {
  const items = await api("/api/watchlist");
  document.getElementById("wl-body").innerHTML = items.map((w) => `
    <tr>
      <td><strong>${w.symbol}</strong></td><td>${w.long_name || w.symbol}</td>
      <td class="r num">${inr(w.price)}</td>
      <td class="r num ${w.change >= 0 ? "up" : "dn"}">${pct(w.change_pct)}</td>
      <td class="r num">${Number(w.volume || 0).toLocaleString()}</td>
      <td class="r num">${inr(w.week52_high)}</td><td class="r num">${inr(w.week52_low)}</td>
      <td class="r num">${w.trailing_pe != null ? Number(w.trailing_pe).toFixed(1) : "–"}</td>
      <td class="r">
        <button class="btn btn-ghost btn-xs" onclick="openSymbol('${w.symbol}')">Chart</button>
        <button class="btn btn-danger btn-xs" onclick="removeWatchlist('${w.symbol}')">Del</button>
      </td>
    </tr>
  `).join("");
}

async function removeWatchlist(sym) {
  await api(`/api/watchlist/${encodeURIComponent(sym)}`, { method: "DELETE" });
  refreshDashboard();
  loadWatchlist();
}

// Technical Analysis
async function loadAnalysis() {
  const sym = document.getElementById("an-sym").value.trim();
  const period = document.getElementById("an-period").value;
  if (!sym) return;
  const d = await api(`/api/analysis/${encodeURIComponent(sym)}?period=${period}`);
  const o = d.ohlcv;
  const ind = d.indicators;
  const sr = ind.support_resistance;
  document.getElementById("an-sr").textContent = `S: ${sr.support.join(", ") || "–"} | R: ${sr.resistance.join(", ") || "–"}`;

  const chart = makeChart("an-price-chart", 360);
  if (chart) {
    const cs = chart.addCandlestickSeries({ upColor: "#089981", downColor: "#f23645", borderVisible: false, wickUpColor: "#089981", wickDownColor: "#f23645" });
    cs.setData(o.index.map((t, i) => ({ time: t, open: o.Open[i], high: o.High[i], low: o.Low[i], close: o.Close[i] })));
    if (document.getElementById("chk-sma").checked) {
      const s20 = chart.addLineSeries({ color: "#f59e0b", lineWidth: 1.5 });
      s20.setData(o.index.map((t, i) => ({ time: t, value: ind.sma20[i] })).filter((x) => x.value != null));
      const s50 = chart.addLineSeries({ color: "#a855f7", lineWidth: 1.5 });
      s50.setData(o.index.map((t, i) => ({ time: t, value: ind.sma50[i] })).filter((x) => x.value != null));
    }
    if (document.getElementById("chk-bb").checked) {
      const bu = chart.addLineSeries({ color: "#2962ff", lineWidth: 1, lineStyle: 2 });
      bu.setData(o.index.map((t, i) => ({ time: t, value: ind.bb_up[i] })));
      const bl = chart.addLineSeries({ color: "#2962ff", lineWidth: 1, lineStyle: 2 });
      bl.setData(o.index.map((t, i) => ({ time: t, value: ind.bb_lo[i] })));
    }
    if (document.getElementById("chk-st").checked) {
      const st = chart.addLineSeries({ color: "#06b6d4", lineWidth: 2 });
      st.setData(o.index.map((t, i) => ({ time: t, value: ind.supertrend[i] })));
    }
    chart.timeScale().fitContent();
  }

  const rChart = makeChart("an-rsi-chart", 130);
  if (rChart) {
    const rs = rChart.addLineSeries({ color: "#2962ff", lineWidth: 1.5 });
    rs.setData(o.index.map((t, i) => ({ time: t, value: ind.rsi[i] })));
    rChart.timeScale().fitContent();
  }

  const mChart = makeChart("an-macd-chart", 130);
  if (mChart) {
    mChart.addLineSeries({ color: "#2962ff", lineWidth: 1.5 }).setData(o.index.map((t, i) => ({ time: t, value: ind.macd[i] })));
    mChart.addLineSeries({ color: "#f59e0b", lineWidth: 1.2 }).setData(o.index.map((t, i) => ({ time: t, value: ind.macd_signal[i] })));
    mChart.timeScale().fitContent();
  }
}

// ML Forecast
async function trainML() {
  document.getElementById("ml-status").textContent = "Training...";
  try {
    const res = await api("/api/ml/train", { method: "POST" });
    document.getElementById("ml-status").textContent = `Trained · Dir Acc: ${res.metrics.directional_accuracy_pct}%`;
    toast("Quantile GBR trained");
  } catch (e) {
    document.getElementById("ml-status").textContent = "Error";
    toast(e.message);
  }
}

async function predictML() {
  const sym = document.getElementById("ml-sym").value.trim();
  const h = document.getElementById("ml-horizon").value;
  const d = await api(`/api/ml/predict/${encodeURIComponent(sym)}?horizon=${h}`);
  const cls = d.expected_change_pct >= 0 ? "up" : "dn";
  document.getElementById("ml-metrics").innerHTML = `
    <div class="panel"><div class="kpi-label">Spot Price</div><div class="kpi-val num">${inr(d.current_price)}</div></div>
    <div class="panel"><div class="kpi-label">Median Target (${h}D)</div><div class="kpi-val num ${cls}">${inr(d.predicted_price)}</div><div class="kpi-sub num ${cls}">${pct(d.expected_change_pct)}</div></div>
    <div class="panel"><div class="kpi-label">Regime / Vol</div><div class="kpi-val">${d.trend}</div><div class="kpi-sub num">Daily Vol: ${d.daily_volatility_pct}%</div></div>
    <div class="panel"><div class="kpi-label">Model</div><div class="kpi-val">${d.model_trained ? "Quantile GBR" : "Statistical"}</div><div class="kpi-sub">${d.model_metrics?.directional_accuracy_pct ? "CV Acc: " + d.model_metrics.directional_accuracy_pct + "%" : "Untrained"}</div></div>
  `;
  const chart = makeChart("ml-chart", 340);
  if (chart) {
    const baseDate = new Date();
    baseDate.setDate(baseDate.getDate() - d.history.length);
    const fmt = (dt) => dt.toISOString().slice(0, 10);
    const histData = d.history.map((v, i) => {
      const dt = new Date(baseDate); dt.setDate(dt.getDate() + i);
      return { time: fmt(dt), value: v };
    });
    const lastHist = histData[histData.length - 1];
    const medData = [lastHist], loData = [lastHist], hiData = [lastHist];
    d.median.forEach((v, i) => {
      const dt = new Date(); dt.setDate(dt.getDate() + i + 1);
      const t = fmt(dt);
      medData.push({ time: t, value: v });
      loData.push({ time: t, value: d.lower[i] });
      hiData.push({ time: t, value: d.upper[i] });
    });
    chart.addLineSeries({ color: "#2962ff", lineWidth: 2 }).setData(histData);
    chart.addLineSeries({ color: "#089981", lineWidth: 2, lineStyle: 2 }).setData(medData);
    chart.addLineSeries({ color: "#f59e0b", lineWidth: 1, lineStyle: 3 }).setData(hiData);
    chart.addLineSeries({ color: "#f23645", lineWidth: 1, lineStyle: 3 }).setData(loData);
    chart.timeScale().fitContent();
  }
}

// Backtest
async function runBacktest() {
  try {
    const d = await api("/api/backtest", {
      method: "POST",
      body: JSON.stringify({
        symbol: document.getElementById("bt-sym").value,
        period: document.getElementById("bt-period").value,
        strategy: document.getElementById("bt-strat").value,
        capital: Number(document.getElementById("bt-cap").value),
        fast: Number(document.getElementById("bt-fast").value),
        slow: Number(document.getElementById("bt-slow").value),
        stop_loss_pct: Number(document.getElementById("bt-sl").value),
        take_profit_pct: Number(document.getElementById("bt-tp").value),
      }),
    });
    const m = d.metrics;
    document.getElementById("bt-metrics").innerHTML = `
      <div class="panel"><div class="kpi-label">Total Return</div><div class="kpi-val num ${m.total_return_pct >= 0 ? "up" : "dn"}">${pct(m.total_return_pct)}</div><div class="kpi-sub num">B&amp;H: ${pct(m.benchmark_return_pct)}</div></div>
      <div class="panel"><div class="kpi-label">CAGR / Sharpe</div><div class="kpi-val num">${pct(m.cagr_pct)}</div><div class="kpi-sub num">Sharpe: ${m.sharpe}</div></div>
      <div class="panel"><div class="kpi-label">Max Drawdown</div><div class="kpi-val num dn">-${m.max_drawdown_pct}%</div><div class="kpi-sub num">Profit Factor: ${m.profit_factor}</div></div>
      <div class="panel"><div class="kpi-label">Win Rate</div><div class="kpi-val num">${m.win_rate_pct}%</div><div class="kpi-sub num">${m.trades_count} Closed Trades</div></div>
    `;
    const chart = makeChart("bt-chart", 340);
    if (chart) {
      chart.addLineSeries({ color: "#089981", lineWidth: 2 }).setData(d.dates.map((t, i) => ({ time: t, value: d.equity[i] })));
      chart.addLineSeries({ color: "#7c879c", lineWidth: 1.5, lineStyle: 2 }).setData(d.dates.map((t, i) => ({ time: t, value: d.benchmark_equity[i] })));
      chart.timeScale().fitContent();
    }
    document.getElementById("bt-trades").innerHTML = d.trades.slice(-50).reverse().map((t) => `
      <tr><td class="num">${t.date}</td><td><span class="tag ${t.type === "BUY" ? "up" : "dn"}">${t.type}</span></td><td class="r num">${inr(t.price)}</td>
      <td class="r num ${t.pnl >= 0 ? "up" : "dn"}">${t.type === "SELL" ? inr(t.pnl) : "–"}</td><td>${t.reason}</td></tr>
    `).join("");
  } catch (e) { toast(e.message); }
}

// Risk
async function loadRisk() {
  try {
    const d = await api("/api/risk");
    const m = d.metrics;
    document.getElementById("risk-metrics").innerHTML = `
      <div class="panel"><div class="kpi-label">Beta / Alpha</div><div class="kpi-val num">${m.beta}</div><div class="kpi-sub num">Alpha: ${pct(m.alpha_pct)}</div></div>
      <div class="panel"><div class="kpi-label">Ann. Volatility</div><div class="kpi-val num">${m.annual_volatility_pct}%</div><div class="kpi-sub num">Max DD: -${m.max_drawdown_pct}%</div></div>
      <div class="panel"><div class="kpi-label">Sharpe / Sortino</div><div class="kpi-val num">${m.sharpe}</div><div class="kpi-sub num">Sortino: ${m.sortino}</div></div>
      <div class="panel"><div class="kpi-label">95% Daily VaR / CVaR</div><div class="kpi-val num dn">${inr(m.var_95)}</div><div class="kpi-sub num">CVaR: ${inr(m.cvar_95)}</div></div>
    `;
    const syms = d.correlation.symbols;
    let html = "<table><thead><tr><th></th>" + syms.map((s) => `<th class="r">${s.replace(".NS","")}</th>`).join("") + "</tr></thead><tbody>";
    d.correlation.matrix.forEach((row, i) => {
      html += `<tr><td><strong>${syms[i].replace(".NS","")}</strong></td>` + row.map((v) => `<td class="r num">${v.toFixed(2)}</td>`).join("") + "</tr>";
    });
    document.getElementById("risk-corr").innerHTML = html + "</tbody></table>";
    document.getElementById("risk-sectors").innerHTML = Object.entries(d.sector_exposure).map(([sec, p]) =>
      `<div style="margin-bottom:10px;"><div class="row" style="justify-content:space-between;margin-bottom:4px;"><span>${sec}</span><strong class="num">${p}%</strong></div>
       <div style="background:var(--surface-2);height:6px;border-radius:3px;"><div style="width:${p}%;background:var(--accent);height:6px;border-radius:3px;"></div></div></div>`
    ).join("");
  } catch (e) { toast(e.message); }
}

// Screener
async function loadScreener() {
  const sec = document.getElementById("sc-sector").value;
  const dir = document.getElementById("sc-dir").value;
  const minR = document.getElementById("sc-min-rsi").value || 0;
  const maxR = document.getElementById("sc-max-rsi").value || 100;
  const rows = await api(`/api/screener?sector=${encodeURIComponent(sec)}&direction=${dir}&min_rsi=${minR}&max_rsi=${maxR}`);
  document.getElementById("sc-body").innerHTML = rows.map((r) => `
    <tr onclick="openSymbol('${r.symbol}')" style="cursor:pointer;">
      <td><strong>${r.symbol}</strong></td><td>${r.name}</td><td>${r.sector}</td>
      <td class="r num">${inr(r.price)}</td><td class="r num ${r.change_pct >= 0 ? "up" : "dn"}">${pct(r.change_pct)}</td>
      <td class="r num">${Number(r.volume).toLocaleString()}</td><td class="r num">${r.rsi}</td>
      <td><span class="tag ${r.signal === "Bullish" ? "up" : r.signal === "Bearish" ? "dn" : ""}">${r.signal}</span></td>
      <td class="r num">${inr(r.period_low)} – ${inr(r.period_high)}</td>
    </tr>
  `).join("");
}

// Alerts & News
async function loadAlerts() {
  const d = await api("/api/alerts");
  document.getElementById("al-body").innerHTML = d.alerts.map((a) => `
    <tr>
      <td><strong>${a.symbol}</strong></td><td>${a.condition}</td><td class="r num">${a.target_price}</td>
      <td class="r num">${a.current_price != null ? inr(a.current_price) : "–"}</td>
      <td><span class="tag ${a.triggered ? "up" : ""}">${a.triggered ? "Triggered" : "Active"}</span></td>
      <td class="r"><button class="btn btn-danger btn-xs" onclick="delAlert('${a.id}')">Del</button></td>
    </tr>
  `).join("");
}
async function addAlert() {
  await api("/api/alerts", {
    method: "POST",
    body: JSON.stringify({
      symbol: document.getElementById("al-sym").value,
      condition: document.getElementById("al-cond").value,
      target_price: Number(document.getElementById("al-target").value),
    }),
  });
  loadAlerts();
}
async function delAlert(id) {
  await api(`/api/alerts/${encodeURIComponent(id)}`, { method: "DELETE" });
  loadAlerts();
}
async function loadNews() {
  const items = await api("/api/news");
  document.getElementById("news-list").innerHTML = items.map((n) => `
    <div style="padding:10px 0;border-bottom:1px solid var(--border);">
      <div style="font-weight:500;">${n.link ? `<a href="${esc(n.link)}" target="_blank" rel="noopener noreferrer" style="color:var(--text);text-decoration:none;">${esc(n.title)}</a>` : esc(n.title)}</div>
      <div class="row" style="margin-top:5px;font-size:11px;color:var(--text-muted);">
        <span>${esc(n.source)} · ${esc(n.published)}</span>
        <span class="tag ${n.sentiment === "Bullish" ? "up" : n.sentiment === "Bearish" ? "dn" : ""}">${esc(n.sentiment)}</span>
        ${n.tickers.map((t) => `<span class="tag">${esc(t)}</span>`).join("")}
      </div>
    </div>
  `).join("");
}

// Settings & Theme
async function loadSettings() {
  const s = await api("/api/settings");
  document.getElementById("set-interval").value = s.update_interval || 30;
  document.getElementById("set-tg-token").value = s.telegram_bot_token || "";
  document.getElementById("set-tg-chat").value = s.telegram_chat_id || "";
  document.getElementById("set-webhook").value = s.webhook_url || "";
  document.documentElement.setAttribute("data-theme", s.dark_mode === false ? "light" : "dark");
}
async function saveSettings() {
  await api("/api/settings", {
    method: "POST",
    body: JSON.stringify({
      update_interval: Number(document.getElementById("set-interval").value || 30),
      telegram_bot_token: document.getElementById("set-tg-token").value,
      telegram_chat_id: document.getElementById("set-tg-chat").value,
      webhook_url: document.getElementById("set-webhook").value,
    }),
  });
  toast("Preferences saved");
}
async function toggleTheme() {
  const cur = document.documentElement.getAttribute("data-theme") === "light" ? "dark" : "light";
  document.documentElement.setAttribute("data-theme", cur);
  await api("/api/settings", { method: "POST", body: JSON.stringify({ dark_mode: cur === "dark" }) });
  refreshDashboard();
}

// Init
(async () => {
  await loadSettings();
  await refreshDashboard();
  await loadWatchlist();
  setInterval(refreshDashboard, 30000);
})();
