import { $ } from "../lib/dom.js";
import { fmtDate } from "../lib/format.js";

export function renderLede(records, meta) {
  const states = new Set(records.map((r) => r.state)).size;
  const copies = records.reduce((s, r) => s + r.duplicate_count, 0);
  $("lede").innerHTML = `<b>${records.length}</b> AI policy announcements from <b>${states}</b> states and territories, from ${copies} articles after removing duplicate coverage. Last 12 months to ${fmtDate(meta.generated)}.`;
}

export function showLoadError(e) {
  $("lede").textContent = "Could not load data: " + e.message;
}
