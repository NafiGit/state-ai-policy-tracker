"""Pipeline entry point: python -m etl.run

Extract  -> run every enabled scraper adapter (or reuse data/raw_articles.json with --cached)
Transform-> clean, relevance, state, date, window, taxonomy, amounts, dedup
Load     -> data/tracker.db, data/records.csv, data/records.xlsx, web/assets/data.json

Stage counts go to data/run_stats.json so the drop at each step is visible.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from collections import Counter
from datetime import date, datetime, timedelta

from etl import load
from etl.transform import dates, dedup, states, text

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
WEB = os.path.join(ROOT, "web", "assets")
WINDOW_DAYS = 365


def extract(cached: bool, only: list[str] | None):
    raw_path = os.path.join(DATA, "raw_articles.json")
    if cached and os.path.exists(raw_path):
        with open(raw_path, encoding="utf-8") as fh:
            raw = json.load(fh)
        src_path = os.path.join(DATA, "sources.json")
        with open(src_path, encoding="utf-8") as fh:
            return raw, json.load(fh)
    from scrapers.registry import build

    raw, sources = [], []
    for s in build(only=only):
        arts = s.safe_fetch()
        print(f"  {s.name:<20} {len(arts):>5} items  {len(s.errors)} errors", flush=True)
        raw += [a.to_dict() for a in arts]
        sources.append({"adapter": s.name, "kind": s.kind, "fetched": len(arts), "errors": s.errors})
    os.makedirs(DATA, exist_ok=True)
    with open(raw_path, "w", encoding="utf-8") as fh:
        json.dump(raw, fh, ensure_ascii=False)
    with open(os.path.join(DATA, "sources.json"), "w", encoding="utf-8") as fh:
        json.dump(sources, fh, indent=1)
    return raw, sources


def transform(raw: list[dict], today: date):
    stats = {"fetched": Counter(), "dropped": Counter(), "kept": Counter(), "dropped_by_adapter": Counter()}
    cutoff = today - timedelta(days=WINDOW_DAYS)
    rows = []
    for a in raw:
        ad = a["adapter"]
        stats["fetched"][ad] += 1
        title = text.clean_html(a["title"])
        desc = text.clean_html(a["summary_raw"])
        # Google News descriptions end with the outlet name, which can look like a state
        # ("Telangana Today"). Drop it before looking for states.
        if a["source_name"] and desc.endswith(a["source_name"]):
            desc = desc[: -len(a["source_name"])].strip()
        body = f"{title}. {desc}"
        rel = text.relevance(body)
        if not rel["relevant"]:
            stats["dropped"][f"not relevant: {rel['reason']}"] += 1
            stats["dropped_by_adapter"][(ad, f"not relevant: {rel['reason']}")] += 1
            continue
        st = states.detect(body, a.get("extra", {}).get("query_state"))
        if not st["state"]:
            stats["dropped"]["no state found"] += 1
            stats["dropped_by_adapter"][(ad, "no state found")] += 1
            continue
        d = dates.normalise(a["published_raw"])
        if d["date"] and date.fromisoformat(d["date"]) < cutoff:
            stats["dropped"]["older than 12 months"] += 1
            stats["dropped_by_adapter"][(ad, "older than 12 months")] += 1
            continue
        if d["date"] and date.fromisoformat(d["date"]) > today:
            stats["dropped"]["date in future"] += 1
            stats["dropped_by_adapter"][(ad, "date in future")] += 1
            continue
        cls = text.classify(body)
        borderline, reasons = rel["borderline"], [rel["reason"]] if rel["borderline"] else []
        if cls["category"] == "other":
            borderline, reasons = True, reasons + ["no category matched"]
        if text.EXPLAINER.search(title):
            borderline, reasons = True, reasons + ["opinion or explainer"]
        if st["method"] == "query_hint":
            borderline, reasons = True, reasons + ["state taken from search query, not named in text"]
        if text.CENTRAL.search(body) and st["method"] in ("city", "query_hint"):
            borderline, reasons = True, reasons + ["may be central government, not state"]
        if not d["date"]:
            borderline, reasons = True, reasons + ["no date"]
        summary_from = "feed"
        summary = desc
        if not desc or desc.lower().startswith(title.lower()[:40]) or len(desc) < len(title) + 20:
            summary, summary_from = title, "headline"
        summary = summary[:240].rsplit(" ", 1)[0] + "…" if len(summary) > 240 else summary
        rows.append({
            "state": st["state"], "region_type": st["region_type"],
            "focus_state": st["state"] in states.FOCUS, "state_raw": st["raw"], "state_method": st["method"],
            "headline": title, "title": title, "url": a["url"], "source_url": a["url"],
            "date": d["date"], "date_precision": d["precision"], "date_raw": a["published_raw"], "date_rule": d["note"],
            "source_name": a["source_name"], "source_domain": a.get("source_domain", ""),
            "summary": summary, "summary_from": summary_from,
            "category": cls["category"], "tags": cls["tags"], "stage": text.stage(title),
            "borderline": borderline, "borderline_reason": "; ".join(reasons),
            **text.amount(body),
            "collected_via": ad, "url_resolved": a.get("extra", {}).get("url_resolved", True),
        })
        stats["kept"][ad] += 1
    return rows, stats


def deduplicate(rows: list[dict]):
    groups = dedup.cluster(rows)
    # Looser pass that links stages of one programme under a shared event_id.
    events = dedup.cluster(rows, threshold=0.45, window=90) if rows else []
    event_of = {}
    for k, g in enumerate(events):
        for i in g:
            event_of[i] = k
    out, copies = [], []
    for g in groups:
        keep = dedup.pick_canonical(rows, g)
        r = dict(rows[keep])
        others = [rows[i] for i in g if i != keep]
        r["duplicate_count"] = len(g)
        r["other_sources"] = sorted({o["source_name"] for o in others} - {r["source_name"]})
        r["other_urls"] = [o["url"] for o in others][:10]
        r["borderline"] = r["borderline"] and all(rows[i]["borderline"] for i in g)
        if not r["borderline"]:
            r["borderline_reason"] = ""
        r["_event"] = event_of.get(keep)
        out.append(r)
        for i in g:
            copies.append({"_rec": r, "headline": rows[i]["title"], "source_name": rows[i]["source_name"],
                           "url": rows[i]["url"], "date": rows[i]["date"], "adapter": rows[i]["collected_via"]})
    out.sort(key=lambda r: (r["date"] or "", r["state"]), reverse=True)
    # Stable ids after sorting: state code + date + short hash.
    for r in out:
        r["id"] = f"{r['state'][:3].upper()}-{(r['date'] or 'nodate').replace('-', '')}-{dedup.title_hash(r['title'])[:6]}"
    ev_ids = {}
    for r in out:
        ev_ids.setdefault(r["_event"], r["id"])
    # event_id = id of the newest record in that event group
    for r in out:
        r["event_id"] = ev_ids[r["_event"]]
    for c in copies:
        c["record_id"] = c.pop("_rec")["id"]
    return out, groups, copies


def main(argv=None):
    ap = argparse.ArgumentParser(description="State AI policy tracker pipeline")
    ap.add_argument("--cached", action="store_true", help="reuse data/raw_articles.json instead of fetching")
    ap.add_argument("--only", nargs="*", help="run only these adapters")
    ap.add_argument("--today", help="pretend today is YYYY-MM-DD (for reproducible runs)")
    args = ap.parse_args(argv)
    today = date.fromisoformat(args.today) if args.today else datetime.now(dates.IST).date()

    print("Extract")
    raw, sources = extract(args.cached, args.only)
    print(f"  {len(raw)} raw items")
    print("Transform")
    rows, stats = transform(raw, today)
    print(f"  {len(rows)} relevant rows with a state")
    records, groups, copies = deduplicate(rows)
    merged = len(rows) - len(records)
    print(f"  dedup: {len(rows)} -> {len(records)} ({merged} copies collapsed)")
    print("Load")
    os.makedirs(WEB, exist_ok=True)
    load.to_sqlite(os.path.join(DATA, "tracker.db"), records, copies, sources)
    load.to_csv(os.path.join(DATA, "records.csv"), records)
    load.to_xlsx(os.path.join(DATA, "records.xlsx"), records)
    # The web page offers the same files for download.
    load.to_csv(os.path.join(WEB, "records.csv"), records)
    load.to_xlsx(os.path.join(WEB, "records.xlsx"), records)
    meta = {"generated": today.isoformat(), "window_days": WINDOW_DAYS, "raw": len(raw),
            "relevant": len(rows), "records": len(records), "focus_states": states.FOCUS}
    load.to_json(os.path.join(WEB, "data.json"), records, meta)
    run_stats = {
        "today": today.isoformat(), "raw_total": len(raw), "fetched_by_adapter": dict(stats["fetched"]),
        "kept_by_adapter": dict(stats["kept"]), "dropped": dict(stats["dropped"]),
        "dropped_by_adapter": {f"{a} | {r}": n for (a, r), n in stats["dropped_by_adapter"].items()},
        "relevant_rows": len(rows), "records_after_dedup": len(records), "copies_collapsed": merged,
        "records_by_state": dict(Counter(r["state"] for r in records)),
        "records_by_category": dict(Counter(r["category"] for r in records)),
        "borderline": sum(1 for r in records if r["borderline"]),
        "clusters_gt1": sum(1 for g in groups if len(g) > 1),
    }
    with open(os.path.join(DATA, "run_stats.json"), "w") as fh:
        json.dump(run_stats, fh, indent=1)
    print(json.dumps({k: v for k, v in run_stats.items() if k in ("raw_total", "relevant_rows", "records_after_dedup", "borderline")}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
