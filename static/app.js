"use strict";
const $ = s => document.querySelector(s);
const money = n => (n < 0 ? "-$" : "$") + Math.abs(n).toLocaleString(undefined, {maximumFractionDigits: 0});
const esc = s => String(s).replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
async function api(path, opts) {
  const r = await fetch(path, opts);
  if (!r.ok) throw new Error(path + " " + r.status);
  return r.json();
}

/* Tabs */
document.querySelectorAll("#tabs button").forEach(b => b.onclick = () => {
  document.querySelectorAll("#tabs button").forEach(x => x.classList.toggle("active", x === b));
  document.querySelectorAll(".tab").forEach(t => t.classList.toggle("active", t.id === "tab-" + b.dataset.tab));
});

/* Overview */
function bars(el, rows) { // rows: [label, value, display, bad]
  const max = Math.max(...rows.map(r => Math.abs(r[1])), 1);
  el.innerHTML = rows.map(([label, v, disp, bad]) =>
    `<div class="bar"><label>${esc(label)}</label><div class="track">
     <div class="fill ${bad ? "bad" : ""}" style="width:${Math.max(2, 100 * Math.abs(v) / max)}%"></div></div>
     <span>${esc(disp)}</span></div>`).join("");
}
async function loadOverview() {
  const d = await api("/api/overview"), t = d.totals, l = d.latest_totals;
  $("#kpis").innerHTML = [
    [money(t.revenue), "Revenue, 6 months (synthetic)"],
    [money(t.cost), "AI processing cost"],
    [t.margin_pct + "%", "Contribution margin"],
    [t.loss_making_customers + " / " + t.customers, "Loss-making customers"],
    [l.margin_pct + "%", "Margin in " + d.latest_month],
    [money(t.cache_savings), "Saved by prompt caching"],
  ].map(([v, s]) => `<div class="kpi"><b>${v}</b><span>${s}</span></div>`).join("");
  bars($("#trend"), d.monthly.map(m => [m.month, m.margin_pct, m.margin_pct + "% margin", m.margin_pct < 0]));
  bars($("#plans"), d.plans.map(p => [p.plan, p.margin_pct, `${p.margin_pct}% · ${p.loss_making}/${p.customers} losing`, p.margin_pct < 0]));
  $("#recs").innerHTML = d.recommendations.map(r => `<div class="rec">
    <p><b>Problem.</b> ${esc(r.problem)}</p><p><b>Evidence.</b> ${esc(r.evidence)}</p>
    <p><b>Alternatives.</b> ${esc(r.alternatives)}</p>
    <p class="muted">Uncertainty: ${esc(r.uncertainty)} Next check: ${esc(r.next_check)}</p></div>`).join("");
}

/* Customers */
let allCustomers = [];
function renderCustomers() {
  const plan = $("#planFilter").value, q = $("#custSearch").value.toLowerCase();
  const rows = allCustomers.filter(c => (!plan || c.plan === plan) &&
    (!q || c.customer_id.toLowerCase().includes(q)));
  $("#custCount").textContent = rows.length + " customers, worst contribution first";
  $("#custTable tbody").innerHTML = rows.map(c => `<tr data-id="${c.customer_id}">
    <td>${c.customer_id}${c.heavy ? " · heavy" : ""}</td><td>${c.plan}</td>
    <td>${money(c.revenue)}</td><td>${money(c.cost)}</td>
    <td class="${c.contribution < 0 ? "neg" : "pos"}">${money(c.contribution)}</td>
    <td class="${c.margin_pct < 0 ? "neg" : ""}">${c.margin_pct}%</td>
    <td>$${c.cost_per_session}</td><td>$${c.cost_per_success}</td>
    <td>${c.over_included_x}×</td></tr>`).join("");
  document.querySelectorAll("#custTable tbody tr").forEach(tr =>
    tr.onclick = () => loadCustomer(tr.dataset.id));
}
async function loadCustomer(id) {
  const d = await api("/api/customer?id=" + encodeURIComponent(id)), c = d.customer;
  $("#custDetail").innerHTML = `<h2>${c.customer_id} · ${c.plan} · ${c.seats} seats${c.heavy ? " · heavy user" : ""}</h2>
    <p>Revenue ${money(c.revenue)} · AI cost ${money(c.cost)} · Contribution
    <b class="${c.contribution < 0 ? "neg" : "pos"}">${money(c.contribution)} (${c.margin_pct}%)</b> ·
    ${c.sessions.toLocaleString()} sessions · ${c.llm_calls.toLocaleString()} LLM calls ·
    ${c.retries.toLocaleString()} retries · cache saved ${money(c.cache_savings)}</p>
    <div class="grid2"><div><h3>Monthly cost vs revenue</h3><div id="cdMonthly"></div></div>
    <div><h3>Cost by model</h3><div id="cdModel"></div><h3>Cost by workflow</h3><div id="cdWf"></div></div></div>`;
  bars($("#cdMonthly"), d.monthly.map(m => [m.month, m.cost, money(m.cost) + " / " + money(m.revenue), m.cost > m.revenue]));
  bars($("#cdModel"), Object.entries(c.by_model).map(([k, v]) => [k, v.cost, money(v.cost), false]));
  bars($("#cdWf"), Object.entries(c.by_workflow).map(([k, v]) => [k, v.cost, money(v.cost), false]));
  $("#custDetail").scrollIntoView({behavior: "smooth", block: "nearest"});
}

/* Scenario */
const SLIDERS = [
  ["price_change_pct", "Subscription price change %", -30, 60, 0],
  ["customer_growth_pct", "Customer growth %", -20, 200, 0],
  ["usage_change_pct", "Usage per customer change %", -50, 150, 0],
  ["heavy_share_pct", "Heavy-user share %", 0, 60, 18],
  ["cache_hit_pct", "Cache hit rate %", 0, 95, 65],
  ["retry_change_pct", "Agent retry change %", -80, 200, 0],
  ["model_price_change_pct", "Model API price change %", -50, 100, 0],
];
$("#sliders").innerHTML = SLIDERS.map(([k, label, min, max, val]) =>
  `<label>${label}<input type="range" id="s_${k}" min="${min}" max="${max}" value="${val}">
   <span id="v_${k}">${val}%</span></label>`).join("");
SLIDERS.forEach(([k]) => $("#s_" + k).oninput = e => $("#v_" + k).textContent = e.target.value + "%");
$("#resetScenario").onclick = () => SLIDERS.forEach(([k, , , , val]) => {
  $("#s_" + k).value = val; $("#v_" + k).textContent = val + "%"; });
$("#runScenario").onclick = async () => {
  const body = {};
  SLIDERS.forEach(([k, , , , def]) => {
    const v = Number($("#s_" + k).value);
    // Heavy-share / cache sliders only apply when moved from default,
    // otherwise the simulation keeps the actual customer mix.
    if ((k === "heavy_share_pct" || k === "cache_hit_pct") && v === def) return;
    body[k] = v;
  });
  $("#scenarioOut").innerHTML = "<p class='muted'>Running 600 simulations…</p>";
  const d = await api("/api/scenario", {method: "POST",
    headers: {"Content-Type": "application/json"}, body: JSON.stringify(body)});
  $("#scenarioOut").innerHTML = `
    <p><b>Margin:</b> median ${d.margin_pct.median}% (p10 ${d.margin_pct.p10}% · p90 ${d.margin_pct.p90}%)</p>
    <p><b>Revenue / month:</b> median ${money(d.revenue.median)} · <b>AI cost:</b> median ${money(d.cost.median)}</p>
    <p><b>Loss-making customers:</b> median ${d.loss_making_customers_median} of ${d.customers_simulated}</p>
    <p><b>Chance margin goes negative:</b> ${d.prob_margin_negative_pct}%</p>
    <p><b>Break-even price change:</b> ${d.breakeven_price_change_pct}% at median cost</p>
    <div id="scBars"></div><p class="muted">${esc(d.note)} Seed ${d.seed}, ${d.runs} runs.</p>`;
  bars($("#scBars"), [["p10 margin", d.margin_pct.p10, d.margin_pct.p10 + "%", d.margin_pct.p10 < 0],
    ["median", d.margin_pct.median, d.margin_pct.median + "%", d.margin_pct.median < 0],
    ["p90 margin", d.margin_pct.p90, d.margin_pct.p90 + "%", false]]);
};

/* Evidence */
async function ask() {
  const body = {question: $("#q").value, as_of: $("#asOf").value,
                customer_id: $("#qCustomer").value.trim()};
  $("#answer").innerHTML = "<p class='muted'>Searching contracts…</p>";
  const d = await api("/api/ask", {method: "POST",
    headers: {"Content-Type": "application/json"}, body: JSON.stringify(body)});
  $("#answer").innerHTML = `<div class="answer">${esc(d.answer)}</div>
    <p class="muted">${esc(d.mode)} · grounded: ${d.grounded}</p>` +
    d.hits.map(h => `<div class="hit"><div class="meta">${esc(h.citation)} · score ${h.score}
      (BM25 ${h.bm25}, TF-IDF ${h.tfidf_cosine})</div>${esc(h.text)}</div>`).join("");
}
$("#ask").onclick = ask;
document.querySelectorAll(".ex").forEach(b => b.onclick = () => {
  $("#q").value = b.dataset.q; $("#qCustomer").value = b.dataset.c; ask(); });

/* Experiments */
async function loadExperiments() {
  const d = await api("/api/experiments");
  const table = (head, rows) => `<div class="tablewrap"><table><thead><tr>${head.map(h => `<th>${h}</th>`).join("")}</tr></thead>
    <tbody>${rows.map(r => `<tr>${r.map(c => `<td>${esc(c)}</td>`).join("")}</tr>`).join("")}</tbody></table></div>`;
  $("#retrieval").innerHTML = table(["Method", "Hit rate @3", "MRR"],
    Object.entries(d.retrieval).map(([k, v]) => [k, v.hit_rate_at_3, v.mrr])) +
    "<p class='muted'>8 labelled contract questions, date/customer filtered.</p>";
  const r = d.risk;
  $("#risk").innerHTML = table(["Model", "Precision", "Recall", "MAE cost"],
    [["Rolling-average baseline", r.baseline_rolling_average.precision, r.baseline_rolling_average.recall, "$" + r.baseline_rolling_average.mae_cost_usd],
     ["Logistic regression (from scratch)", r.logistic_regression.precision, r.logistic_regression.recall, "$" + r.logistic_regression.mae_cost_usd]]) +
    `<p class="muted">Predicting cost overrun in ${r.test_month}, trained on earlier months only. ${esc(r.note)}</p>
     <p><b>Highest risk next:</b> ${r.at_risk_next.slice(0, 4).map(x =>
       `${x.customer_id} (${Math.round(x.overrun_probability * 100)}%)`).join(", ")}</p>`;
  $("#routing").innerHTML = table(["Strategy", "Total cost", "Avg quality", "Cost / success"],
    Object.entries(d.routing.strategies).map(([k, v]) =>
      [k.replaceAll("_", " "), money(v.total_cost_usd), v.avg_quality, "$" + v.cost_per_success_usd])) +
    `<p class="muted">${esc(d.routing.note)}</p>`;
}

(async () => {
  await loadOverview();
  const d = await api("/api/customers");
  allCustomers = d.customers;
  renderCustomers();
  $("#planFilter").onchange = renderCustomers;
  $("#custSearch").oninput = renderCustomers;
  const docs = await api("/api/documents");
  $("#docs").innerHTML = docs.documents.map(x =>
    `<div class="hit"><b>${x.doc_id}</b> ${esc(x.title)}
     <div class="meta">${x.effective_from} → ${x.effective_to || "open"} · v${x.version}
     ${x.customer_id ? "· " + x.customer_id : ""}${x.plan ? "· " + x.plan : ""}</div></div>`).join("");
  await loadExperiments();
  await ask();
})().catch(e => document.querySelector("main").insertAdjacentHTML(
  "afterbegin", `<div class="card neg">Failed to load: ${esc(e.message)}</div>`));
