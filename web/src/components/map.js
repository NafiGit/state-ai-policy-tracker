// India choropleth: click a state to filter, shaded by records under the other filters.
import { $ } from "../lib/dom.js";
import { state, filtered } from "../state/store.js";

const W = 440, H = 500;
let paths;

export function renderMap(geo, onPick) {
  const svg = d3.select("#map");
  svg.attr("viewBox", `0 0 ${W} ${H}`);
  const path = d3.geoPath(d3.geoMercator().fitSize([W, H], geo));
  paths = svg.append("g").selectAll("path").data(geo.features).join("path")
    .attr("d", path)
    .on("click", (_, f) => onPick(state.st === f.properties.name ? "" : f.properties.name));
  paths.append("title");
}

export function paintMap() {
  const counts = d3.rollup(filtered("st"), (v) => v.length, (r) => r.state);
  const max = d3.max([...counts.values()]) || 1;
  const color = d3.scaleSequential([0, max], d3.interpolateRgb("#f1eee8", "#e4572e"));
  paths
    .attr("fill", (f) => counts.get(f.properties.name) ? color(counts.get(f.properties.name)) : "#ebe8e1")
    .classed("sel", (f) => f.properties.name === state.st)
    .select("title").text((f) => `${f.properties.name}: ${counts.get(f.properties.name) || 0} records`);
  $("legend").innerHTML = `<span>0</span><span class="ramp"></span><span>${max} records</span><span>· click a state to filter</span>`;
}
