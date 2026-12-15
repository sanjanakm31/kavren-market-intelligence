const API = "/api/v1";
const state = {
  currentPage: "overview",
  stateName: "Karnataka",
  commodity: "Tomato",
  markets: [],
  user: null,
  authMode: "login",
  preview: false,
  dataset: "all",
  workspaceVersion: 0,
};
const $ = (selector) => document.querySelector(selector);
const money = (value) => Number(value || 0).toLocaleString("en-IN", { maximumFractionDigits: 0 });
const decimal = (value, digits = 1) => Number(value || 0).toLocaleString("en-IN", { maximumFractionDigits: digits });
const datasetLabels = { synthetic: "Synthetic", imported: "Imported", mixed: "Mixed sources" };
const esc = (value) => String(value ?? "").replace(/[&<>"']/g, ch => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;", "'":"&#39;"}[ch]));
const dateLabel = (iso) => iso ? new Date(`${iso}T00:00:00`).toLocaleDateString("en-IN", { day: "2-digit", month: "short", year: "2-digit" }) : "—";

async function api(path, options = {}) {
  const workspaceVersion = state.workspaceVersion;
  const preview = state.preview && !path.startsWith("/auth/");
  if (preview && (options.method || "GET").toUpperCase() !== "GET") {
    throw new Error("The public preview is read-only.");
  }
  const prefix = preview ? `${API}/preview` : API;
  const response = await fetch(`${prefix}${path}`, {
    credentials: preview ? "omit" : "same-origin",
    ...options,
  });
  if (workspaceVersion !== state.workspaceVersion) throw new Error("Please sign in again to continue this request.");
  let payload;
  try { payload = response.status === 204 ? {} : await response.json(); } catch { payload = {}; }
  if (!response.ok) {
    const detail = typeof payload.detail === "string" ? payload.detail : `Request failed (${response.status})`;
    if (response.status === 401 && !path.startsWith("/auth/")) {
      showAuth("Your session has expired. Please sign in again.");
    }
    throw new Error(detail);
  }
  return payload;
}
function query(extra = {}) {
  const params = new URLSearchParams({ state: state.stateName, commodity: state.commodity, dataset: state.dataset, ...extra });
  return `?${params.toString()}`;
}
function notify(message) {
  const toast = $("#toast");
  toast.textContent = message;
  toast.classList.add("show");
  window.clearTimeout(notify.timer);
  notify.timer = window.setTimeout(() => toast.classList.remove("show"), 3200);
}

function setAuthMode(mode) {
  state.authMode = mode === "signup" ? "signup" : "login";
  const signup = state.authMode === "signup";
  $("#tab-login").classList.toggle("active", !signup);
  $("#tab-signup").classList.toggle("active", signup);
  $("#name-field").hidden = !signup;
  $("#password-hint").hidden = !signup;
  $("#auth-name").required = signup;
  $("#auth-password").autocomplete = signup ? "new-password" : "current-password";
  $("#auth-title").textContent = signup ? "Create your account" : "Welcome back";
  $("#auth-subtitle").textContent = signup
    ? "Set up your account and open your market workspace."
    : "Sign in to continue to your intelligence workspace.";
  $("#auth-submit-label").textContent = signup ? "Create account" : "Sign in to KAVREN";
  $("#auth-switch").innerHTML = signup
    ? 'Already have an account? <button type="button" data-auth-mode="login">Sign in</button>'
    : 'New to KAVREN? <button type="button" data-auth-mode="signup">Create an account</button>';
  $("#auth-message").textContent = "";
  $("#auth-message").className = "auth-message";
}
function showAuth(message = "") {
  state.workspaceVersion += 1;
  state.preview = false;
  state.user = null;
  $("#app-shell").hidden = true;
  $("#auth-screen").hidden = false;
  setAuthMode("login");
  $("#auth-message").textContent = message;
}
function showApp(user, preview = false) {
  state.workspaceVersion += 1;
  state.preview = preview;
  state.dataset = preview ? "synthetic" : "all";
  state.user = user;
  document.querySelectorAll("[data-private]").forEach(element => { element.hidden = preview; });
  $("#dataset-filter").value = state.dataset;
  $("#workspace-mode").textContent = preview ? "READ-ONLY SAMPLE" : "MARKET DATA WORKSPACE";
  $("#logout-label").textContent = preview ? "Exit preview" : "Sign out";
  setPage("overview");
  renderProvenance(preview ? { data_mode: "synthetic" } : null);
  $("#auth-screen").hidden = true;
  $("#app-shell").hidden = false;
  const fullName = user.full_name || "KAVREN user";
  const initials = fullName.trim().split(/\s+/).slice(0, 2).map(part => part[0]).join("").toUpperCase();
  $("#user-full-name").textContent = fullName;
  $("#user-email").textContent = user.email;
  $("#user-initials").textContent = initials || "KV";
  initializeWorkspace();
}
async function submitAuth(event) {
  event.preventDefault();
  const signup = state.authMode === "signup";
  const button = $("#auth-submit");
  const message = $("#auth-message");
  const email = $("#auth-email").value.trim();
  const password = $("#auth-password").value;
  const body = { email, password };
  if (signup) {
    body.full_name = $("#auth-name").value.trim();
    if (!body.full_name || body.full_name.length < 2) {
      message.textContent = "Enter your name (at least 2 characters).";
      return;
    }
    if (password.length < 10) {
      message.textContent = "Use a password with at least 10 characters.";
      return;
    }
  }
  if (!email || !password) {
    message.textContent = "Enter your email address and password.";
    return;
  }
  button.disabled = true;
  message.textContent = "";
  $("#auth-submit-label").textContent = signup ? "Creating your account…" : "Signing in…";
  try {
    const data = await api(signup ? "/auth/signup" : "/auth/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    showApp(data.user);
    notify(signup ? "Your KAVREN account is ready." : "Welcome back.");
  } catch (error) {
    message.textContent = error.message;
    message.className = "auth-message";
    $("#auth-submit-label").textContent = signup ? "Create account" : "Sign in to KAVREN";
  } finally {
    button.disabled = false;
  }
}
async function signOut() {
  if (state.preview) { showAuth(); return; }
  try { await api("/auth/logout", { method: "POST" }); }
  catch (error) { console.warn("Sign-out request did not complete:", error); }
  showAuth("You have been signed out.");
}

function setPage(page) {
  if (page === "data" && state.preview) return;
  state.currentPage = page;
  document.querySelectorAll(".page-section").forEach(el => el.classList.toggle("active", el.id === `page-${page}`));
  document.querySelectorAll(".nav-item").forEach(el => el.classList.toggle("active", el.dataset.page === page));
  const titles = {
    overview: ["Overview", "Market overview", "A clear view of price movement, arrivals and market behaviour."],
    markets: ["Market explorer", "Market explorer", "Compare prices across reporting locations."],
    signals: ["Signals & anomalies", "Signals & unusual behaviour", "Investigate statistical deviations against each market’s recent history."],
    forecast: ["Price outlook", "Price outlook", "Short-horizon estimates with a time-based holdout evaluation."],
    data: ["Data desk", "Data desk", "Import source files and review pipeline outcomes."],
  };
  const item = titles[page] || titles.overview;
  $("#breadcrumb-current").textContent = item[0];
  $("#page-title").innerHTML = `${esc(item[1])}<span class="heading-period">.</span>`;
  $("#page-subtitle").textContent = item[2];
  $("#page-eyebrow").textContent = `${state.stateName.toUpperCase()} · AGRICULTURAL WHOLESALE`;
  if (page === "markets") loadMarkets();
  if (page === "signals") loadSignals();
  if (page === "forecast") populateForecastMarkets();
  if (page === "data") loadRuns();
}

function drawLineChart(container, rows, key, suffix = "") {
  if (!rows.length) { container.innerHTML = '<div class="chart-empty">No historical observations available.</div>'; return; }
  const width = 940, height = 230, left = 56, right = 18, top = 14, bottom = 31;
  const values = rows.map(row => Number(row[key] || 0));
  const min = Math.min(...values), max = Math.max(...values), span = Math.max(max - min, Math.abs(max) * .06, 1);
  const x = index => left + (index / Math.max(rows.length - 1, 1)) * (width - left - right);
  const y = value => top + (1 - (value - min) / span) * (height - top - bottom);
  const points = values.map((value, index) => `${x(index).toFixed(1)},${y(value).toFixed(1)}`).join(" ");
  const area = `${left},${height-bottom} ${points} ${x(rows.length - 1)},${height-bottom}`;
  let grid = "";
  for (let i = 0; i < 4; i++) {
    const gy = top + i * (height - top - bottom) / 3;
    const gv = max - i * span / 3;
    grid += `<line x1="${left}" y1="${gy}" x2="${width-right}" y2="${gy}" stroke="#eaf0f4" stroke-dasharray="3 6"/><text x="${left-10}" y="${gy+3}" text-anchor="end" fill="#9baab6" font-size="10" font-family="DM Mono">${money(gv)}</text>`;
  }
  const labels = [0, Math.floor((rows.length - 1) / 2), rows.length - 1].filter((value, index, array) => array.indexOf(value) === index);
  const xLabels = labels.map(index => `<text x="${x(index)}" y="${height-7}" text-anchor="${index===0?'start':index===rows.length-1?'end':'middle'}" fill="#9baab6" font-size="10" font-family="DM Mono">${dateLabel(rows[index].date)}</text>`).join("");
  const last = values[values.length - 1];
  container.innerHTML = `<svg viewBox="0 0 ${width} ${height}" role="img" aria-label="Historical modal price trend chart">
    <defs><linearGradient id="kavren-price-line" x1="0" y1="0" x2="1" y2="0"><stop offset="0%" stop-color="#438ed4"/><stop offset="48%" stop-color="#25b4a0"/><stop offset="100%" stop-color="#0c966e"/></linearGradient><linearGradient id="kavren-price-area" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#47bca0" stop-opacity=".22"/><stop offset="100%" stop-color="#47bca0" stop-opacity=".015"/></linearGradient></defs>
    ${grid}<polygon points="${area}" fill="url(#kavren-price-area)"/><polyline points="${points}" fill="none" stroke="url(#kavren-price-line)" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/>${xLabels}<circle cx="${x(values.length-1)}" cy="${y(last)}" r="6" fill="#fff" stroke="#0d9a72" stroke-width="3"/><circle cx="${x(values.length-1)}" cy="${y(last)}" r="10" fill="#0d9a72" opacity=".10"/><text x="${width-right}" y="${Math.max(12,y(last)-13)}" text-anchor="end" fill="#0b8d68" font-size="10" font-weight="700" font-family="DM Mono">${money(last)}${suffix}</text>
  </svg>`;
}
function drawBars(container, rows, key) {
  if (!rows.length) { container.innerHTML = '<div class="chart-empty">No arrival records available.</div>'; return; }
  const values = rows.map(row => Number(row[key] || 0));
  const max = Math.max(...values, 1);
  container.innerHTML = values.map((value, index) => `<div class="arrival-bar" title="${dateLabel(rows[index].date)} · ${decimal(value)} tonnes" style="height:${Math.max(3, value/max*100)}%"></div>`).join("");
}
function renderMarketRows(rows, target, expanded = false) {
  if (!rows.length) {
    target.innerHTML = `<tr><td colspan="${expanded?7:5}" class="table-placeholder">No market records found for this selection.</td></tr>`;
    return;
  }
  target.innerHTML = rows.map(row => {
    const diff = Number(row.vs_state_average_pct || 0);
    const cls = diff > 0.5 ? "above" : diff < -0.5 ? "below" : "flat";
    return `<tr><td><span class="market-name">${esc(row.market)}</span><span class="district-name">${esc(row.district)}</span></td><td class="price-cell">₹ ${money(row.modal_price)}</td>${expanded?`<td>₹ ${money(row.min_price)} – ₹ ${money(row.max_price)}</td>`:""}<td><span class="deviation ${cls}">${diff > 0 ? "+" : ""}${decimal(diff)}%</span></td><td>${row.arrival_tonnes == null ? "—" : `${decimal(row.arrival_tonnes)} t`}</td><td>${dateLabel(row.date)}</td>${expanded?`<td><span class="data-pill">${esc(datasetLabels[row.data_mode] || "Unknown")}</span></td>`:""}</tr>`;
  }).join("");
}
function renderSignalRows(signals, target, limit = 4) {
  if (!signals.length) { target.innerHTML = '<div class="chart-empty">No qualifying signals found in the selected history.</div>'; return; }
  target.innerHTML = signals.slice(0, limit).map(signal => `<div class="signal-row"><div class="signal-symbol ${signal.signal_type.includes("drop") ? "red" : ""}">${signal.signal_type.includes("drop") ? "↓" : "↑"}</div><div class="signal-copy"><strong>${esc(signal.market)} · ${esc(signal.signal_type.replaceAll("_", " "))}</strong><small>${dateLabel(signal.date)} · ${signal.is_synthetic ? "Synthetic" : "Imported"} · ${esc(signal.explanation)}</small></div><span class="signal-deviation">${signal.deviation_pct > 0 ? "+" : ""}${decimal(signal.deviation_pct)}%</span></div>`).join("");
}

function renderProvenance(summary) {
  const mode = summary?.data_mode;
  const messages = {
    synthetic: "Synthetic demonstration data. All figures in this selection are simulated.",
    mixed: "Mixed dataset. This selection contains synthetic and imported records. Use the dataset filter to compare them separately.",
    imported: "Imported records. Check the source, reporting dates and units before making market decisions.",
  };
  $("#demo-banner").hidden = !mode;
  $("#demo-banner").dataset.mode = mode ?? "";
  $("#provenance-message").textContent = messages[mode] ?? "";
  $("#source-label").textContent = mode ? datasetLabels[mode] : "No data for this selection";
}

function clearDashboard() {
  for (const id of ["metric-price", "metric-price-change", "metric-arrivals", "metric-markets",
                    "metric-records", "arrival-total", "trend-context", "trend-date-range", "comparison-date"]) {
    $(`#${id}`).textContent = "—";
  }
  $("#last-updated").textContent = "No observations for this selection";
  drawLineChart($("#price-chart"), [], "average_modal_price");
  drawBars($("#arrival-chart"), [], "arrivals_tonnes");
  renderMarketRows([], $("#overview-market-rows"));
  renderSignalRows([], $("#overview-signals"));
  $("#signal-nav-count").textContent = "0";
}

let dashboardRequest = 0;
async function loadDashboard() {
  const request = ++dashboardRequest;
  try {
    const [summary, trend, marketData, signalData] = await Promise.all([
      api(`/dashboard/summary${query()}`),
      api(`/analytics/daily-trend${query({ days: 90 })}`),
      api(`/markets${query()}`),
      api(`/analytics/anomalies${query({ limit: 10 })}`),
    ]);
    if (request !== dashboardRequest) return;
    $("#metric-price").textContent = `₹ ${money(summary.average_modal_price)}`;
    const change = Number(summary.price_change_pct || 0);
    const changeEl = $("#metric-price-change");
    changeEl.textContent = `${change > 0 ? "↑ +" : change < 0 ? "↓ " : "· "}${decimal(change)}%`;
    changeEl.className = `metric-change ${change > 0.25 ? "positive" : change < -0.25 ? "negative" : "neutral"}`;
    $("#metric-arrivals").textContent = `${decimal(summary.total_arrivals_tonnes)} t`;
    $("#metric-markets").textContent = summary.active_markets;
    $("#metric-records").textContent = money(summary.record_count);
    $("#comparison-date").textContent = summary.previous_comparison_date ? `vs. ${dateLabel(summary.previous_comparison_date)}` : "No earlier quote";
    $("#last-updated").textContent = `Latest reporting date · ${dateLabel(summary.latest_date)}`;
    $("#arrival-total").textContent = `${decimal(summary.total_arrivals_tonnes)} t`;
    $("#trend-context").textContent = `${trend.data.length} reporting dates`;
    $("#trend-date-range").textContent = trend.data.length ? `${dateLabel(trend.data[0].date)} — ${dateLabel(trend.data[trend.data.length-1].date)}` : "—";
    drawLineChart($("#price-chart"), trend.data, "average_modal_price");
    drawBars($("#arrival-chart"), trend.data.slice(-45), "arrivals_tonnes");
    renderMarketRows(marketData.markets.slice(0, 6), $("#overview-market-rows"));
    renderSignalRows(signalData.signals, $("#overview-signals"), 4);
    $("#signal-nav-count").textContent = signalData.signals.length;
    renderProvenance(summary);
  } catch (error) {
    if (request !== dashboardRequest || error.message.includes("sign in")) return;
    clearDashboard();
    renderProvenance(null);
    notify(error.message);
  }
}
async function loadMarkets() {
  try {
    const data = await api(`/markets${query()}`);
    state.markets = data.markets;
    $("#market-count-chip").textContent = `${data.markets.length} MARKETS`;
    renderMarketRows(data.markets, $("#market-explorer-rows"), true);
  } catch (error) { if (!error.message.includes("sign in")) notify(error.message); }
}
async function loadSignals() {
  try {
    const data = await api(`/analytics/anomalies${query({ limit: 40 })}`);
    $("#signal-count-chip").textContent = `${data.signals.length} SIGNALS`;
    $("#signal-nav-count").textContent = data.signals.length;
    if (!data.signals.length) {
      $("#signals-list").innerHTML = '<div class="panel chart-empty">No qualifying signals found. This does not prove that unusual market activity is absent; it means the current rules did not flag the selected history.</div>';
      return;
    }
    $("#signals-list").innerHTML = data.signals.map(signal => `<article class="panel signal-card"><div class="signal-card-top"><span class="signal-type"><span class="signal-symbol ${signal.signal_type.includes("drop")?"red":""}">${signal.signal_type.includes("drop")?"↓":"↑"}</span>${esc(signal.signal_type.replaceAll("_"," "))}</span><span class="severity ${esc(signal.severity)}">${esc(signal.severity)} priority</span></div><h3>${esc(signal.market)} <span class="district-name">${esc(signal.district)} · ${signal.is_synthetic ? "Synthetic" : "Imported"}</span></h3><p>${esc(signal.explanation)}</p><div class="signal-stats"><div><span>OBSERVED</span><strong>${signal.signal_type.startsWith("price")?`₹ ${money(signal.observed_value)}`:`${decimal(signal.observed_value)} t`}</strong></div><div><span>BASELINE</span><strong>${signal.signal_type.startsWith("price")?`₹ ${money(signal.baseline_value)}`:`${decimal(signal.baseline_value)} t`}</strong></div><div><span>DEVIATION</span><strong>${signal.deviation_pct>0?"+":""}${decimal(signal.deviation_pct)}%</strong></div><div><span>DATE</span><strong>${dateLabel(signal.date)}</strong></div></div></article>`).join("");
  } catch (error) { if (!error.message.includes("sign in")) notify(error.message); }
}
async function populateForecastMarkets() {
  try {
    const data = await api(`/markets${query()}`);
    state.markets = data.markets;
    const select = $("#forecast-market");
    const previous = select.value;
    const valueFor = market => JSON.stringify([market.market, market.district]);
    select.innerHTML = data.markets.map(market => `<option value="${esc(valueFor(market))}">${esc(market.market)} · ${esc(market.district)} · ₹ ${money(market.modal_price)}</option>`).join("");
    const defaultMarket = data.markets.find(market => market.market === "Bengaluru");
    if (data.markets.some(market => valueFor(market) === previous)) select.value = previous;
    else if (defaultMarket) select.value = valueFor(defaultMarket);
    runForecast();
  } catch (error) { if (!error.message.includes("sign in")) notify(error.message); }
}
async function runForecast() {
  const button = $("#run-forecast");
  button.disabled = true;
  button.textContent = "Evaluating…";
  try {
    const selection = $("#forecast-market").value;
    if (!selection) {
      $("#forecast-output").innerHTML = '<div class="panel chart-empty">No market observations for this selection.</div>';
      return;
    }
    const [market, district] = JSON.parse(selection);
    const horizon = $("#forecast-horizon").value;
    const data = await api(`/analytics/forecast${query({ market, district, horizon })}`);
    if (!data.available) {
      $("#forecast-output").innerHTML = `<article class="panel chart-empty">${esc(data.reason)}</article>`;
      return;
    }
    const preferred = data.preferred_method === "ridge" ? "Ridge" : "Last observed price";
    $("#forecast-output").innerHTML = `
      <div class="forecast-metrics">
        <article class="panel forecast-metric"><span>${data.horizon_days}-DAY RIDGE MAE</span><strong>₹ ${money(data.validation_mae)}</strong></article>
        <article class="panel forecast-metric"><span>${data.horizon_days}-DAY BASELINE MAE</span><strong>₹ ${money(data.naive_baseline_mae)}</strong></article>
        <article class="panel forecast-metric"><span>RIDGE VALIDATION WAPE</span><strong>${decimal(data.wape_pct)}%</strong></article>
        <article class="panel forecast-metric"><span>LOWEST HOLDOUT ERROR</span><strong>${preferred}</strong></article>
      </div>
      <article class="panel forecast-detail">
        <div class="forecast-detail-header">
          <div><h3>${esc(data.market)} · ${esc(data.commodity)}</h3>
            <p>Last observed quote ${dateLabel(data.last_observation_date)} · ₹ ${money(data.last_observed_modal_price)} per quintal</p>
            <p>${data.validation_samples} evaluated ${data.horizon_days}-day forecasts · ${esc(datasetLabels[data.data_mode])} dataset</p></div>
          <span class="range-chip">${data.observations_used} OBSERVATIONS</span>
        </div>
        <div class="table-scroll forecast-table"><table>
          <thead><tr><th>INDICATIVE DATE</th><th>RIDGE ESTIMATE</th><th>LAST-PRICE BASELINE</th></tr></thead>
          <tbody>${data.forecast.map(item => `<tr><td>${dateLabel(item.date)}</td><td class="price-cell">₹ ${money(item.predicted_modal_price)}</td><td>₹ ${money(item.baseline_modal_price)}</td></tr>`).join("")}</tbody>
        </table></div>
      </article>
      <div class="model-warning">${esc(data.caveat)}</div>`;
  } catch (error) {
    $("#forecast-output").innerHTML = `<article class="panel chart-empty">${esc(error.message)}</article>`;
  } finally {
    button.disabled = false;
    button.textContent = "Run evaluation";
  }
}
async function loadRuns() {
  try {
    const data = await api("/ingestion/runs?limit=20");
    if (!data.runs.length) {
      $("#ingestion-runs").innerHTML = '<tr><td colspan="8" class="table-placeholder">No ingestion runs yet.</td></tr>';
      return;
    }
    $("#ingestion-runs").innerHTML = data.runs.map(run => `<tr><td class="price-cell">#${run.id}</td><td>${esc(run.source)}</td><td><span class="status-tag ${run.status.includes("failed")?"failed":run.rows_rejected?"warning":""}">${esc(run.status)}</span></td><td>${money(run.rows_seen)}</td><td>${money(run.rows_inserted)}</td><td>${money(run.rows_updated)}</td><td>${money(run.rows_rejected)}</td><td>${run.started_at?new Date(run.started_at).toLocaleString("en-IN"):"—"}</td></tr>`).join("");
  } catch (error) { if (!error.message.includes("sign in")) notify(error.message); }
}
async function uploadCsv(event) {
  event.preventDefault();
  const file = $("#csv-file").files[0];
  if (!file) return;
  const button = $("#upload-button"), result = $("#upload-result");
  button.disabled = true;
  button.textContent = "Validating & importing…";
  result.className = "upload-result";
  result.textContent = "Validating rows and writing observations…";
  try {
    const form = new FormData();
    form.append("file", file);
    const headers = {};
    const token = $("#ingestion-token").value.trim();
    if (token) headers["X-Ingestion-Token"] = token;
    const data = await api("/ingestion/csv", { method: "POST", body: form, headers });
    result.className = "upload-result success";
    result.textContent = `Run #${data.run_id}: ${money(data.rows_inserted)} inserted, ${money(data.rows_updated)} updated, ${money(data.rows_rejected)} rejected out of ${money(data.rows_seen)} rows. ${data.message}`;
    notify("CSV ingestion completed.");
    await refreshAll();
    await loadRuns();
  } catch (error) {
    result.className = "upload-result error";
    result.textContent = error.message;
  } finally {
    button.disabled = false;
    button.innerHTML = 'Validate & import <span>→</span>';
  }
}
async function refreshAll() {
  await loadDashboard();
  if (state.currentPage === "markets") await loadMarkets();
  if (state.currentPage === "signals") await loadSignals();
  if (state.currentPage === "forecast") await populateForecastMarkets();
}
function bindWorkspaceEvents() {
  document.querySelectorAll("[data-page]").forEach(button => button.addEventListener("click", () => setPage(button.dataset.page)));
  document.querySelectorAll("[data-page-link]").forEach(link => link.addEventListener("click", event => {
    event.preventDefault();
    setPage(link.dataset.pageLink);
  }));
  $("#state-filter").addEventListener("change", event => {
    state.stateName = event.target.value;
    $("#page-eyebrow").textContent = `${state.stateName.toUpperCase()} · AGRICULTURAL WHOLESALE`;
    refreshAll();
  });
  $("#commodity-filter").addEventListener("change", event => {
    state.commodity = event.target.value;
    refreshAll();
  });
  $("#dataset-filter").addEventListener("change", event => {
    state.dataset = event.target.value;
    refreshAll();
  });
  $("#refresh-button").addEventListener("click", refreshAll);
  $("#run-forecast").addEventListener("click", runForecast);
  $("#upload-form").addEventListener("submit", uploadCsv);
  $("#csv-file").addEventListener("change", event => { $("#file-name").textContent = event.target.files[0]?.name || "Choose a CSV file"; });
  $("#refresh-runs").addEventListener("click", loadRuns);
  $("#logout-button").addEventListener("click", signOut);
}
async function initializeWorkspace() {
  const workspaceVersion = state.workspaceVersion;
  try {
    const meta = await api("/meta/filters");
    if (workspaceVersion !== state.workspaceVersion) return;
    if (meta.states.length) $("#state-filter").innerHTML = meta.states.map(item => `<option value="${esc(item)}">${esc(item)}</option>`).join("");
    state.stateName = meta.default_state || meta.states[0] || "Karnataka";
    $("#state-filter").value = state.stateName;
    if (meta.commodities.length) $("#commodity-filter").innerHTML = meta.commodities.map(item => `<option value="${esc(item)}">${esc(item)}</option>`).join("");
    state.commodity = meta.commodities.includes("Tomato") ? "Tomato" : (meta.commodities[0] || "Tomato");
    $("#commodity-filter").value = state.commodity;
    $("#page-eyebrow").textContent = `${state.stateName.toUpperCase()} · AGRICULTURAL WHOLESALE`;
    await loadDashboard();
  } catch (error) {
    if (!error.message.includes("sign in")) notify(`Could not load workspace: ${error.message}`);
  }
}
async function initialize() {
  document.addEventListener("click", event => {
    const trigger = event.target.closest("[data-auth-mode]");
    if (trigger) setAuthMode(trigger.dataset.authMode);
  });
  $("#auth-form").addEventListener("submit", submitAuth);
  bindWorkspaceEvents();
  $("#public-preview").addEventListener("click", () => {
    showApp({full_name: "Sample workspace", email: "Synthetic data"}, true);
  });
  try {
    const data = await api("/auth/me");
    showApp(data.user);
  } catch {
    showAuth();
  }
}
document.addEventListener("DOMContentLoaded", initialize);
