"""Deduplication.

Three passes, cheapest first:
1. Canonical URL: strip tracking parameters, AMP and mobile hosts. Same URL = same row.
2. Exact title hash: wire copies (PTI, ANI, IANS) run word for word on many sites.
3. Fuzzy: same state, publish dates within WINDOW_DAYS, TF-IDF cosine of the titles
   at or above THRESHOLD, and the same stage (draft / approved / launched / signed /
   allocated / announced). Different stages of one programme stay as separate rows.

The kept row prefers an official source (PIB or a gov.in site), then the earliest date.
"""
from __future__ import annotations

import hashlib
import math
import re
import urllib.parse
from collections import Counter
from datetime import date

THRESHOLD = 0.55
WINDOW_DAYS = 3
STOP = set("""a an the of to in on for and or with by at from as is are was be its it this that new
will has have over into after about state govt government india indian""".split())
TRACKING = re.compile(r"^(utm_|fbclid|gclid|mc_|ref$|ref_|cmpid|ocid|from$|s$)")


def canonical_url(url: str) -> str:
    p = urllib.parse.urlsplit(url.strip())
    host = p.netloc.lower()
    host = re.sub(r"^(www\.|m\.|amp\.)", "", host)
    path = re.sub(r"/amp/?$|/amp(?=/)", "", p.path)
    path = re.sub(r"\.amp$", "", path).rstrip("/")
    q = [(k, v) for k, v in urllib.parse.parse_qsl(p.query, keep_blank_values=True)
         if not TRACKING.match(k.lower()) and k.lower() != "amp"]
    return urllib.parse.urlunsplit(("https", host, path, urllib.parse.urlencode(sorted(q)), ""))


def tokens(title: str) -> list[str]:
    words = re.findall(r"[a-z0-9]+", title.lower())
    return [w for w in words if w not in STOP and len(w) > 1]


def title_hash(title: str) -> str:
    return hashlib.sha1(" ".join(tokens(title)).encode()).hexdigest()


def tfidf_vectors(docs: list[list[str]]) -> list[dict[str, float]]:
    df = Counter(t for d in docs for t in set(d))
    n = len(docs)
    vecs = []
    for d in docs:
        tf = Counter(d)
        v = {t: (c / len(d)) * (math.log((1 + n) / (1 + df[t])) + 1) for t, c in tf.items()} if d else {}
        norm = math.sqrt(sum(x * x for x in v.values())) or 1.0
        vecs.append({t: x / norm for t, x in v.items()})
    return vecs


def cosine(a: dict[str, float], b: dict[str, float]) -> float:
    if len(a) > len(b):
        a, b = b, a
    return sum(x * b.get(t, 0.0) for t, x in a.items())


class _UF:
    def __init__(self, n):
        self.p = list(range(n))

    def find(self, x):
        while self.p[x] != x:
            self.p[x] = self.p[self.p[x]]
            x = self.p[x]
        return x

    def union(self, a, b):
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.p[rb] = ra


def _days(a: str | None, b: str | None) -> int | None:
    if not a or not b:
        return None
    return abs((date.fromisoformat(a) - date.fromisoformat(b)).days)


def is_official(rec: dict) -> bool:
    dom = (rec.get("source_domain") or "") + " " + rec.get("url", "")
    return "pib.gov.in" in dom or ".gov.in" in dom or ".nic.in" in dom


def cluster(records: list[dict], threshold: float = THRESHOLD, window: int = WINDOW_DAYS) -> list[list[int]]:
    """Group record indexes that describe the same event. Each record needs
    url, title, state, date (ISO or None) and stage."""
    n = len(records)
    uf = _UF(n)
    seen_url: dict[str, int] = {}
    seen_hash: dict[tuple, int] = {}
    for i, r in enumerate(records):
        cu = canonical_url(r["url"])
        if cu in seen_url:
            uf.union(seen_url[cu], i)
        else:
            seen_url[cu] = i
        h = (title_hash(r["title"]), r.get("state"))
        if h in seen_hash:
            uf.union(seen_hash[h], i)
        else:
            seen_hash[h] = i
    vecs = tfidf_vectors([tokens(r["title"]) for r in records])
    by_state: dict[str, list[int]] = {}
    for i, r in enumerate(records):
        by_state.setdefault(r.get("state") or "", []).append(i)
    for idxs in by_state.values():
        for x in range(len(idxs)):
            i = idxs[x]
            for y in range(x + 1, len(idxs)):
                j = idxs[y]
                d = _days(records[i].get("date"), records[j].get("date"))
                if d is None or d > window:
                    continue
                if records[i].get("stage") != records[j].get("stage"):
                    continue
                if cosine(vecs[i], vecs[j]) >= threshold:
                    uf.union(i, j)
    groups: dict[int, list[int]] = {}
    for i in range(n):
        groups.setdefault(uf.find(i), []).append(i)
    return list(groups.values())


def pick_canonical(records: list[dict], group: list[int]) -> int:
    return sorted(group, key=lambda i: (not is_official(records[i]), records[i].get("date") or "9999",
                                        len(records[i]["title"])))[0]
