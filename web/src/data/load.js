const DATA_URL = "assets/data.json";
const GEO_URL = "assets/india-states.geojson";

export async function loadData() {
  const [data, geo] = await Promise.all([
    fetch(DATA_URL).then((r) => r.json()),
    fetch(GEO_URL).then((r) => r.json()),
  ]);
  return { records: data.records, meta: data.meta, geo };
}
