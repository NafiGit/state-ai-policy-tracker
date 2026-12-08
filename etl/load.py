"""Load stage: SQLite database plus CSV, XLSX and JSON exports."""
from __future__ import annotations

import csv
import json
import os
import sqlite3

COLUMNS = [
    "id", "state", "region_type", "focus_state", "state_raw", "state_method", "headline",
    "date", "date_precision", "date_raw", "date_rule", "source_name", "source_domain", "source_url",
    "summary", "summary_from", "category", "tags", "stage", "borderline", "borderline_reason",
    "amount_inr", "amount_usd", "amount_raw", "duplicate_count", "other_sources", "other_urls",
    "event_id", "collected_via", "url_resolved",
]

SCHEMA = """
DROP TABLE IF EXISTS records;
DROP TABLE IF EXISTS sources;
DROP TABLE IF EXISTS record_copies;
CREATE TABLE sources (
  id INTEGER PRIMARY KEY,
  adapter TEXT NOT NULL,
  kind TEXT NOT NULL,
  fetched INTEGER NOT NULL,
  errors TEXT
);
CREATE TABLE records (
  id TEXT PRIMARY KEY,
  state TEXT, region_type TEXT, focus_state INTEGER, state_raw TEXT, state_method TEXT,
  headline TEXT NOT NULL,
  date TEXT, date_precision TEXT, date_raw TEXT, date_rule TEXT,
  source_name TEXT, source_domain TEXT, source_url TEXT NOT NULL,
  summary TEXT, summary_from TEXT,
  category TEXT, tags TEXT, stage TEXT,
  borderline INTEGER, borderline_reason TEXT,
  amount_inr INTEGER, amount_usd INTEGER, amount_raw TEXT,
  duplicate_count INTEGER, other_sources TEXT, other_urls TEXT,
  event_id TEXT, collected_via TEXT, url_resolved INTEGER
);
CREATE TABLE record_copies (
  record_id TEXT REFERENCES records(id),
  headline TEXT, source_name TEXT, url TEXT, date TEXT, adapter TEXT
);
CREATE INDEX idx_records_state ON records(state);
CREATE INDEX idx_records_date ON records(date);
"""


def _flat(v):
    if isinstance(v, list):
        return "; ".join(str(x) for x in v)
    if isinstance(v, bool):
        return int(v)
    return v


def to_sqlite(path: str, records: list[dict], copies: list[dict], sources: list[dict]) -> None:
    if os.path.exists(path):
        os.remove(path)
    con = sqlite3.connect(path)
    con.executescript(SCHEMA)
    con.executemany("INSERT INTO sources(adapter, kind, fetched, errors) VALUES (?,?,?,?)",
                    [(s["adapter"], s["kind"], s["fetched"], json.dumps(s["errors"])) for s in sources])
    con.executemany(f"INSERT INTO records({','.join(COLUMNS)}) VALUES ({','.join('?' * len(COLUMNS))})",
                    [[_flat(r.get(c)) for c in COLUMNS] for r in records])
    con.executemany("INSERT INTO record_copies VALUES (?,?,?,?,?,?)",
                    [(c["record_id"], c["headline"], c["source_name"], c["url"], c["date"], c["adapter"])
                     for c in copies])
    con.commit()
    con.close()


def to_csv(path: str, records: list[dict]) -> None:
    # utf-8-sig so Excel shows ₹ and Indian-language names correctly.
    with open(path, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh)
        w.writerow(COLUMNS)
        for r in records:
            w.writerow([_flat(r.get(c)) for c in COLUMNS])


def to_xlsx(path: str, records: list[dict]) -> None:
    from openpyxl import Workbook

    wb = Workbook()
    ws = wb.active
    ws.title = "records"
    ws.append(COLUMNS)
    for r in records:
        # Dates stay ISO text so Excel does not reformat them.
        ws.append([_flat(r.get(c)) for c in COLUMNS])
    ws.freeze_panes = "A2"
    wb.save(path)


def to_json(path: str, records: list[dict], meta: dict) -> None:
    keep = ["id", "state", "region_type", "headline", "date", "date_precision", "source_name",
            "source_url", "summary", "category", "tags", "stage", "borderline", "borderline_reason",
            "amount_inr", "amount_usd", "amount_raw", "duplicate_count", "other_sources", "event_id"]
    with open(path, "w", encoding="utf-8") as fh:
        json.dump({"meta": meta, "records": [{k: r.get(k) for k in keep} for r in records]},
                  fh, ensure_ascii=False, separators=(",", ":"))
