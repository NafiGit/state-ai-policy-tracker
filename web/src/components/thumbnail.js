// Small SVG thumbnail: the state's outline, a category glyph and the date.
import { esc } from "../lib/dom.js";
import { shortDay } from "../lib/format.js";
import { GLYPH } from "../lib/categories.js";

const SHAPES = {};

export function buildShapes(geo) {
  for (const f of geo.features) {
    const proj = d3.geoMercator().fitExtent([[6, 6], [58, 58]], f);
    SHAPES[f.properties.name] = d3.geoPath(proj)(f);
  }
}

export function thumb(r, cls = "thumb") {
  const d = SHAPES[r.state];
  const shape = d ? `<path d="${d}"/>` : `<circle cx="32" cy="32" r="10"/>`;
  const extras = cls === "thumb"
    ? `<text class="g" x="58" y="13" text-anchor="end">${GLYPH[r.category] || "•"}</text><text class="d" x="6" y="60">${esc(shortDay(r.date))}</text>`
    : "";
  return `<svg class="${cls}" viewBox="0 0 64 64" aria-hidden="true">${shape}${extras}</svg>`;
}
