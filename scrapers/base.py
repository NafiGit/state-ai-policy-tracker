"""Shared pieces for every scraper adapter.

Each adapter subclasses BaseScraper and implements fetch(), which returns a
list of RawArticle. The HTTP helper here handles robots.txt, a per-host delay
and a disk cache so reruns do not hit the sites again.
"""
from __future__ import annotations

import hashlib
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
import urllib.robotparser
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field, asdict
from typing import Optional

USER_AGENT = "StateAIPolicyTracker/0.1 (+research; contact: {})".format(
    os.environ.get("TRACKER_CONTACT", "not-set")
)
DELAY = float(os.environ.get("TRACKER_DELAY", "1.5"))
CACHE_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "cache")


@dataclass
class RawArticle:
    """One item as the source gave it. Nothing cleaned yet."""

    title: str
    url: str
    source_name: str
    published_raw: str  # date string exactly as the source gave it
    summary_raw: str = ""
    adapter: str = ""
    query: str = ""  # search query or feed that produced it
    source_domain: str = ""
    extra: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return asdict(self)


class FetchError(Exception):
    pass


class PoliteHTTP:
    """GET with robots.txt checks, one request per host per DELAY seconds, and a cache."""

    def __init__(self, delay: float = DELAY, use_cache: bool = True):
        self.delay = delay
        self.use_cache = use_cache
        self._last: dict[str, float] = {}
        self._robots: dict[str, Optional[urllib.robotparser.RobotFileParser]] = {}
        os.makedirs(CACHE_DIR, exist_ok=True)

    def _allowed(self, url: str) -> bool:
        parts = urllib.parse.urlsplit(url)
        base = f"{parts.scheme}://{parts.netloc}"
        if base not in self._robots:
            rp = urllib.robotparser.RobotFileParser()
            try:
                raw = self._raw_get(base + "/robots.txt", timeout=15)
                rp.parse(raw.decode("utf-8", "replace").splitlines())
                self._robots[base] = rp
            except Exception:
                # No readable robots.txt: treat as allowed, which is the usual convention.
                self._robots[base] = None
        rp = self._robots[base]
        return True if rp is None else rp.can_fetch(USER_AGENT, url)

    def _wait(self, host: str) -> None:
        last = self._last.get(host)
        if last is not None:
            gap = time.time() - last
            if gap < self.delay:
                time.sleep(self.delay - gap)
        self._last[host] = time.time()

    def _raw_get(self, url: str, timeout: int = 30) -> bytes:
        host = urllib.parse.urlsplit(url).netloc
        self._wait(host)
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "*/*"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.read()

    def get(self, url: str, timeout: int = 30, retries: int = 2, robots: bool = True) -> bytes:
        """robots=False is only for subscription feeds read the way a feed reader reads them.
        See README, 'Sourcing trade-offs'."""
        key = hashlib.sha1(url.encode()).hexdigest()
        path = os.path.join(CACHE_DIR, key)
        if self.use_cache and os.path.exists(path):
            with open(path, "rb") as fh:
                return fh.read()
        if robots and not self._allowed(url):
            raise FetchError(f"robots.txt disallows {url}")
        err: Exception | None = None
        for attempt in range(retries + 1):
            try:
                data = self._raw_get(url, timeout=timeout)
                with open(path, "wb") as fh:
                    fh.write(data)
                return data
            except urllib.error.HTTPError as e:
                err = e
                if e.code in (403, 404, 410):
                    break  # retrying will not help
            except Exception as e:  # timeouts, resets
                err = e
            time.sleep(2 * (attempt + 1))
        raise FetchError(f"GET failed for {url}: {err}")


def parse_rss(xml_bytes: bytes) -> list[dict]:
    """Minimal RSS 2.0 parser. Returns title, link, pubDate, description, source."""
    text = xml_bytes.decode("utf-8", "replace").lstrip("\ufeff").strip()
    root = ET.fromstring(text)
    items = []
    for it in root.iter("item"):
        src = it.find("source")
        items.append(
            {
                "title": (it.findtext("title") or "").strip(),
                "link": (it.findtext("link") or "").strip(),
                "pubDate": (it.findtext("pubDate") or "").strip(),
                "description": (it.findtext("description") or "").strip(),
                "source": (src.text or "").strip() if src is not None and src.text else "",
                "source_url": src.get("url", "") if src is not None else "",
            }
        )
    return items


class BaseScraper:
    """Adapter interface. Subclasses set name and implement fetch()."""

    name = "base"
    kind = "news"  # "news" or "official"

    def __init__(self, http: PoliteHTTP | None = None):
        self.http = http or PoliteHTTP()
        self.errors: list[str] = []

    def fetch(self) -> list[RawArticle]:  # pragma: no cover - interface
        raise NotImplementedError

    def safe_fetch(self) -> list[RawArticle]:
        """Run fetch() and never raise, so one broken site cannot stop the run."""
        try:
            return self.fetch()
        except Exception as e:
            self.errors.append(f"{self.name}: {e}")
            return []


def dump_raw(articles: list[RawArticle], path: str) -> None:
    with open(path, "w", encoding="utf-8") as fh:
        json.dump([a.to_dict() for a in articles], fh, ensure_ascii=False, indent=1)
