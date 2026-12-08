// Category bars; clicking one toggles the category filter.
import { $ } from "../lib/dom.js";
import { LABELS } from "../lib/categories.js";
import { state, filtered } from "../state/store.js";

export function paintCategories(onPick) {
  const c = d3.rollup(filtered("cat"), (v) => v.length, (r) => r.category);
  const max = d3.max([...c.values()]) || 1;
  const keys = Object.keys(LABELS).filter((k) => c.get(k)).sort((a, b) => c.get(b) - c.get(a));
  $("cats").innerHTML = keys.map((k) =>
    `<button class="cat ${state.cat === k ? "on" : ""}" data-k="${k}"><span>${LABELS[k]}</span><span class="bar"><i style="width:${(c.get(k) / max) * 100}%"></i></span><span class="n">${c.get(k)}</span></button>`).join("");
  $("cats").querySelectorAll(".cat").forEach((b) => (b.onclick = () => onPick(state.cat === b.dataset.k ? "" : b.dataset.k)));
}
