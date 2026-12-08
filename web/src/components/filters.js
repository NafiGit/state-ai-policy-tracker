// Search box, selects, date range, borderline toggle, reset and "show more".
import { $, esc } from "../lib/dom.js";
import { LABELS } from "../lib/categories.js";
import { state, PAGE, DEFAULT_FILTERS } from "../state/store.js";

export function fillOptions(states) {
  $("state").insertAdjacentHTML("beforeend", states.map((s) => `<option>${esc(s)}</option>`).join(""));
  $("category").insertAdjacentHTML("beforeend", Object.entries(LABELS).map(([k, v]) => `<option value="${k}">${v}</option>`).join(""));
}

export function bindFilters({ refresh, renderList, pickState, pickCategory }) {
  $("q").oninput = (e) => { state.q = e.target.value; refresh(); };
  $("state").onchange = (e) => pickState(e.target.value);
  $("category").onchange = (e) => pickCategory(e.target.value);
  $("sort").onchange = (e) => { state.sort = e.target.value; renderList(); };
  $("from").onchange = (e) => { state.from = e.target.value; refresh(); };
  $("to").onchange = (e) => { state.to = e.target.value; refresh(); };
  $("hideBorder").onchange = (e) => { state.hideBorder = e.target.checked; refresh(); };
  $("more").onclick = () => { state.shown += PAGE; renderList(); };
  $("reset").onclick = () => {
    Object.assign(state, DEFAULT_FILTERS);
    ["q", "state", "category", "from", "to"].forEach((id) => ($(id).value = ""));
    $("hideBorder").checked = false;
    refresh();
  };
}

export const syncStateSelect = (name) => ($("state").value = name);
export const syncCategorySelect = (k) => ($("category").value = k);
