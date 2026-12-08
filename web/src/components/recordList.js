import { $ } from "../lib/dom.js";
import { state, filtered, sorted } from "../state/store.js";
import { recordCard } from "./recordCard.js";

export function renderList() {
  const rows = sorted(filtered());
  const states = new Set(rows.map((r) => r.state)).size;
  $("count").textContent = `${rows.length} records · ${states} ${states === 1 ? "state" : "states"}`;
  const html = rows.slice(0, state.shown).map(recordCard).join("");
  $("records").innerHTML = html || `<li class="empty">Nothing matches these filters.</li>`;
  $("more").hidden = rows.length <= state.shown;
}
