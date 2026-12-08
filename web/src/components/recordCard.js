import { esc } from "../lib/dom.js";
import { inr, fmtDate } from "../lib/format.js";
import { LABELS } from "../lib/categories.js";
import { thumb } from "./thumbnail.js";

export function recordCard(r) {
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
}
