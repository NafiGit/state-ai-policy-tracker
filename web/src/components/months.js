// Records per month for the 12 months up to the data snapshot.
import { $ } from "../lib/dom.js";
import { monthLabel } from "../lib/format.js";
import { db, filtered } from "../state/store.js";

function lastTwelveMonths(generated) {
  const end = new Date(generated + "T00:00:00");
  const months = [];
  for (let i = 11; i >= 0; i--) {
    const d = new Date(end.getFullYear(), end.getMonth() - i, 1);
    months.push(`${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}`);
  }
  return months;
}

export function paintMonths() {
  const rows = filtered().filter((r) => r.date);
  const months = lastTwelveMonths(db.meta.generated);
  const c = d3.rollup(rows, (v) => v.length, (r) => r.date.slice(0, 7));
  const max = d3.max(months, (m) => c.get(m) || 0) || 1;
  $("months").innerHTML = months.map((m) =>
    `<div class="on" style="height:${Math.max(2, ((c.get(m) || 0) / max) * 56)}px" title="${m}: ${c.get(m) || 0}"></div>`).join("");
  document.querySelector(".months-label")?.remove();
  $("months").insertAdjacentHTML("afterend",
    `<div class="months-label"><span>${monthLabel(months[0])}</span><span>records per month</span><span>${monthLabel(months[11])}</span></div>`);
}
