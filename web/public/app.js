const LABELS = {
  policy_mission: "Policy or mission", regulation: "Regulation", task_force: "Task force",
  mou_partnership: "MoU or partnership", funding: "Funding", infrastructure: "Infrastructure",
  skilling: "Skilling", public_service: "AI public service", ai_in_governance: "AI in governance",
  other: "Other",
};
const PAGE = 40;
const $ = (id) => document.getElementById(id);
const state = { q: "", st: "", cat: "", from: "", to: "", hideBorder: false, sort: "date_desc", shown: PAGE };
let ALL = [];
const SHAPES = {};
const GLYPH = { policy_mission: "¶", regulation: "§", task_force: "◆", mou_partnership: "⇄", funding: "₹",
  infrastructure: "▦", skilling: "✎", public_service: "◎", ai_in_governance: "⚙", other: "•" };
function buildShapes(geo) {
  for (const f of geo.features) {
    const proj = d3.geoMercator().fitExtent([[6, 6], [58, 58]], f);
    SHAPES[f.properties.name] = d3.geoPath(proj)(f);
  }
}
function thumb(r, cls = "thumb") {
  const d = SHAPES[r.state];
  const shape = d ? `<path d="${d}"/>` : `<circle cx="32" cy="32" r="10"/>`;
  const day = r.date ? new Date(r.date + "T00:00:00").toLocaleDateString("en-GB", { day: "numeric", month: "short" }) : "";
  return `<svg class="${cls}" viewBox="0 0 64 64" aria-hidden="true">${shape}${cls === "thumb" ? `<text class="g" x="58" y="13" text-anchor="end">${GLYPH[r.category] || "•"}</text><text class="d" x="6" y="60">${esc(day)}</text>` : ""}</svg>`;
}
let META = {};

const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const inr = (n) => {
  if (n == null) return "";
  if (n >= 1e7) return `₹${(n / 1e7).toLocaleString("en-IN", { maximumFractionDigits: 1 })} crore`;
  if (n >= 1e5) return `₹${(n / 1e5).toLocaleString("en-IN", { maximumFractionDigits: 1 })} lakh`;
  return `₹${n.toLocaleString("en-IN")}`;
};
const fmtDate = (d, p) => {
  if (!d) return "no date";
  const dt = new Date(d + "T00:00:00");
  return dt.toLocaleDateString("en-GB", p === "month" ? { month: "short", year: "numeric" } : { day: "numeric", month: "short", year: "numeric" });
};

function filtered(ignore) {
  const q = state.q.toLowerCase();
  return ALL.filter((r) =>
    (ignore === "st" || !state.st || r.state === state.st) &&
    (ignore === "cat" || !state.cat || r.category === state.cat) &&
    (!state.from || (r.date && r.date >= state.from)) &&
    (!state.to || (r.date && r.date <= state.to)) &&
    (!state.hideBorder || !r.borderline) &&
    (!q || (r.headline + " " + r.summary + " " + r.source_name).toLowerCase().includes(q)));
}

function sorted(rows) {
  const by = {
    date_desc: (a, b) => (b.date || "").localeCompare(a.date || ""),
    date_asc: (a, b) => (a.date || "9").localeCompare(b.date || "9"),
    copies_desc: (a, b) => b.duplicate_count - a.duplicate_count || (b.date || "").localeCompare(a.date || ""),
    state_asc: (a, b) => a.state.localeCompare(b.state) || (b.date || "").localeCompare(a.date || ""),
    amount_desc: (a, b) => (b.amount_inr || 0) - (a.amount_inr || 0),
  }[state.sort];
  return [...rows].sort(by);
}

function renderList() {
  const rows = sorted(filtered());
  const states = new Set(rows.map((r) => r.state)).size;
  $("count").textContent = `${rows.length} records · ${states} ${states === 1 ? "state" : "states"}`;
  const html = rows.slice(0, state.shown).map((r) => {
    const tags = (r.tags || []).filter((t) => t !== r.category).map((t) => `<code>${esc(t)}</code>`).join("");
    const copies = r.duplicate_count > 1
      ? `<div class="copies">Reported ${r.duplicate_count} times${r.other_sources?.length ? `, also by ${esc(r.other_sources.slice(0, 4).join(", "))}` : ""}</div>` : "";
    const amt = r.amount_inr ? `<span>${inr(r.amount_inr)}</span>` : r.amount_raw ? `<span>${esc(r.amount_raw)}</span>` : "";
    const flag = r.borderline ? `<div class="flag">Borderline: ${esc(r.borderline_reason)}</div>` : "";
    const summary = r.summary && r.summary !== r.headline ? `<p>${esc(r.summary)}</p>` : "";
    return `<li class="rec">${thumb(r)}<div class="body">
      <div class="meta"><span class="st">${esc(r.state)}</span><span>${fmtDate(r.date, r.date_precision)}</span><span>${esc(LABELS[r.category] || r.category)}</span>${amt}<span>${esc(r.source_name)}</span></div>
      <h2><a href="${esc(r.source_url)}" target="_blank" rel="noopener">${esc(r.headline)}</a></h2>
      ${summary}${copies}${tags ? `<div class="tags">${tags}</div>` : ""}${flag}</div>
    </li>`;
  }).join("");
  $("records").innerHTML = html || `<li class="empty">Nothing matches these filters.</li>`;
  $("more").hidden = rows.length <= state.shown;
}

let paths;
function renderMap(geo) {
  const svg = d3.select("#map");
  const w = 440, h = 500;
  svg.attr("viewBox", `0 0 ${w} ${h}`);
  const proj = d3.geoMercator().fitSize([w, h], geo);
  const path = d3.geoPath(proj);
  paths = svg.append("g").selectAll("path").data(geo.features).join("path")
    .attr("d", path)
    .on("click", (_, f) => setState(state.st === f.properties.name ? "" : f.properties.name));
  paths.append("title");
}

function paintMap() {
  const counts = d3.rollup(filtered("st"), (v) => v.length, (r) => r.state);
  const max = d3.max([...counts.values()]) || 1;
  const color = d3.scaleSequential([0, max], d3.interpolateRgb("#f1eee8", "#e4572e"));
  paths
    .attr("fill", (f) => counts.get(f.properties.name) ? color(counts.get(f.properties.name)) : "#ebe8e1")
    .classed("sel", (f) => f.properties.name === state.st)
    .select("title").text((f) => `${f.properties.name}: ${counts.get(f.properties.name) || 0} records`);
  $("legend").innerHTML = `<span>0</span><span class="ramp"></span><span>${max} records</span><span>· click a state to filter</span>`;
}

function paintMonths() {
  const rows = filtered().filter((r) => r.date);
  const end = new Date(META.generated + "T00:00:00");
  const months = [];
  for (let i = 11; i >= 0; i--) {
    const d = new Date(end.getFullYear(), end.getMonth() - i, 1);
    months.push(`${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}`);
  }
  const c = d3.rollup(rows, (v) => v.length, (r) => r.date.slice(0, 7));
  const max = d3.max(months, (m) => c.get(m) || 0) || 1;
  $("months").innerHTML = months.map((m) => `<div class="on" style="height:${Math.max(2, ((c.get(m) || 0) / max) * 56)}px" title="${m}: ${c.get(m) || 0}"></div>`).join("");
  const lab = (m) => new Date(m + "-01T00:00:00").toLocaleDateString("en-GB", { month: "short", year: "2-digit" });
  document.querySelector(".months-label")?.remove();
  $("months").insertAdjacentHTML("afterend", `<div class="months-label"><span>${lab(months[0])}</span><span>records per month</span><span>${lab(months[11])}</span></div>`);
}

function paintCats() {
  const c = d3.rollup(filtered("cat"), (v) => v.length, (r) => r.category);
  const max = d3.max([...c.values()]) || 1;
  const keys = Object.keys(LABELS).filter((k) => c.get(k)).sort((a, b) => c.get(b) - c.get(a));
  $("cats").innerHTML = keys.map((k) =>
    `<button class="cat ${state.cat === k ? "on" : ""}" data-k="${k}"><span>${LABELS[k]}</span><span class="bar"><i style="width:${(c.get(k) / max) * 100}%"></i></span><span class="n">${c.get(k)}</span></button>`).join("");
  $("cats").querySelectorAll(".cat").forEach((b) => b.onclick = () => { state.cat = state.cat === b.dataset.k ? "" : b.dataset.k; $("category").value = state.cat; refresh(); });
}

function setState(name) {
  state.st = name; $("state").value = name;
  history.replaceState(null, "", name ? "#state=" + encodeURIComponent(name) : location.pathname);
  refresh();
}

function refresh() { state.shown = PAGE; paintMap(); paintMonths(); paintCats(); renderList(); }

function lede() {
  const st = new Set(ALL.map((r) => r.state)).size;
  const copies = ALL.reduce((s, r) => s + r.duplicate_count, 0);
  $("lede").innerHTML = `<b>${ALL.length}</b> AI policy announcements from <b>${st}</b> states and territories, from ${copies} articles after removing duplicate coverage. Last 12 months to ${fmtDate(META.generated)}.`;
}

function ticker() {
  const newest = ALL.filter((r) => r.date).sort((a, b) => b.date.localeCompare(a.date)).slice(0, 10);
  const items = newest.map((r) =>
    `<a class="tk-item" href="${esc(r.source_url)}" target="_blank" rel="noopener">${thumb(r, "tk-thumb")}<span class="tk-meta">${fmtDate(r.date)} · ${esc(r.state)}</span>${esc(r.headline)}</a>`).join("");
  $("tk").innerHTML = items + `<span aria-hidden="true" class="tk-dup">${items}</span>`;
  $("tk").querySelectorAll(".tk-dup a").forEach((a) => a.tabIndex = -1);
}

async function main() {
  const [data, geo] = await Promise.all([fetch("data.json").then((r) => r.json()), fetch("india-states.geojson").then((r) => r.json())]);
  ALL = data.records; META = data.meta;
  lede();
  buildShapes(geo);
  ticker();
  const states = [...new Set(ALL.map((r) => r.state))].sort();
  $("state").insertAdjacentHTML("beforeend", states.map((s) => `<option>${esc(s)}</option>`).join(""));
  $("category").insertAdjacentHTML("beforeend", Object.entries(LABELS).map(([k, v]) => `<option value="${k}">${v}</option>`).join(""));
  renderMap(geo);
  $("q").oninput = (e) => { state.q = e.target.value; refresh(); };
  $("state").onchange = (e) => setState(e.target.value);
  $("category").onchange = (e) => { state.cat = e.target.value; refresh(); };
  $("sort").onchange = (e) => { state.sort = e.target.value; renderList(); };
  $("from").onchange = (e) => { state.from = e.target.value; refresh(); };
  $("to").onchange = (e) => { state.to = e.target.value; refresh(); };
  $("hideBorder").onchange = (e) => { state.hideBorder = e.target.checked; refresh(); };
  $("more").onclick = () => { state.shown += PAGE; renderList(); };
  $("reset").onclick = () => {
    Object.assign(state, { q: "", st: "", cat: "", from: "", to: "", hideBorder: false });
    ["q", "state", "category", "from", "to"].forEach((id) => ($(id).value = ""));
    $("hideBorder").checked = false; refresh();
  };
  const fromHash = decodeURIComponent((location.hash.match(/state=([^&]+)/) || [])[1] || "");
  if (states.includes(fromHash)) setState(fromHash); else refresh();
}
main().catch((e) => { $("lede").textContent = "Could not load data: " + e.message; });
