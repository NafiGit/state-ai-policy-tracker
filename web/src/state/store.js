// Single source of truth for filters, sort and paging, plus the derived row sets.
export const PAGE = 40;

export const DEFAULT_FILTERS = { q: "", st: "", cat: "", from: "", to: "", hideBorder: false };

export const state = { ...DEFAULT_FILTERS, sort: "date_desc", shown: PAGE };

export const db = { all: [], meta: {} };

export function setData(records, meta) {
  db.all = records;
  db.meta = meta;
}

// `ignore` drops one filter so a chart can show counts across that dimension.
export function filtered(ignore) {
  const q = state.q.toLowerCase();
  return db.all.filter((r) =>
    (ignore === "st" || !state.st || r.state === state.st) &&
    (ignore === "cat" || !state.cat || r.category === state.cat) &&
    (!state.from || (r.date && r.date >= state.from)) &&
    (!state.to || (r.date && r.date <= state.to)) &&
    (!state.hideBorder || !r.borderline) &&
    (!q || (r.headline + " " + r.summary + " " + r.source_name).toLowerCase().includes(q)));
}

const SORTS = {
  date_desc: (a, b) => (b.date || "").localeCompare(a.date || ""),
  date_asc: (a, b) => (a.date || "9").localeCompare(b.date || "9"),
  copies_desc: (a, b) => b.duplicate_count - a.duplicate_count || (b.date || "").localeCompare(a.date || ""),
  state_asc: (a, b) => a.state.localeCompare(b.state) || (b.date || "").localeCompare(a.date || ""),
  amount_desc: (a, b) => (b.amount_inr || 0) - (a.amount_inr || 0),
};

export const sorted = (rows) => [...rows].sort(SORTS[state.sort]);

export const stateFromHash = () =>
  decodeURIComponent((location.hash.match(/state=([^&]+)/) || [])[1] || "");

export function writeHash(name) {
  history.replaceState(null, "", name ? "#state=" + encodeURIComponent(name) : location.pathname);
}
