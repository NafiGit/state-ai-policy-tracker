// Bootstrap: load data, render static parts, wire components to the store.
import { loadData } from "./data/load.js";
import { state, PAGE, setData, stateFromHash, writeHash } from "./state/store.js";
import { renderLede, showLoadError } from "./components/lede.js";
import { buildShapes } from "./components/thumbnail.js";
import { renderTicker } from "./components/ticker.js";
import { renderMap, paintMap } from "./components/map.js";
import { paintMonths } from "./components/months.js";
import { paintCategories } from "./components/categories.js";
import { renderList } from "./components/recordList.js";
import { fillOptions, bindFilters, syncStateSelect, syncCategorySelect } from "./components/filters.js";

function refresh() {
  state.shown = PAGE;
  paintMap();
  paintMonths();
  paintCategories(pickCategory);
  renderList();
}

function pickState(name) {
  state.st = name;
  syncStateSelect(name);
  writeHash(name);
  refresh();
}

function pickCategory(k) {
  state.cat = k;
  syncCategorySelect(k);
  refresh();
}

async function main() {
  const { records, meta, geo } = await loadData();
  setData(records, meta);
  renderLede(records, meta);
  buildShapes(geo);
  renderTicker(records);
  const states = [...new Set(records.map((r) => r.state))].sort();
  fillOptions(states);
  renderMap(geo, pickState);
  bindFilters({ refresh, renderList, pickState, pickCategory });
  const fromHash = stateFromHash();
  if (states.includes(fromHash)) pickState(fromHash); else refresh();
}

main().catch(showLoadError);
