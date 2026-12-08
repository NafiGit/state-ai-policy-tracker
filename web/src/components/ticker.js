import { $, esc } from "../lib/dom.js";
import { fmtDate } from "../lib/format.js";
import { thumb } from "./thumbnail.js";

const COUNT = 10;

export function renderTicker(records) {
  const newest = records.filter((r) => r.date).sort((a, b) => b.date.localeCompare(a.date)).slice(0, COUNT);
  const items = newest.map((r) =>
    `<a class="tk-item" href="${esc(r.source_url)}" target="_blank" rel="noopener">${thumb(r, "tk-thumb")}<span class="tk-meta">${fmtDate(r.date)} · ${esc(r.state)}</span>${esc(r.headline)}</a>`).join("");
  // The track holds two copies so the CSS scroll loops seamlessly.
  $("tk").innerHTML = items + `<span aria-hidden="true" class="tk-dup">${items}</span>`;
  $("tk").querySelectorAll(".tk-dup a").forEach((a) => (a.tabIndex = -1));
}
