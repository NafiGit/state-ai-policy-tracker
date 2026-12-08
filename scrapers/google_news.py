"""Google News RSS adapter. No API key needed.

One search per state per query template, limited to the last 365 days.
Google wraps article links in its own redirect. We try to decode the real
URL offline (works for older link formats). When that fails we keep the
Google link and record the outlet's homepage from the <source> tag.
"""
from __future__ import annotations

import base64
import re
import urllib.parse

from .base import BaseScraper, RawArticle, parse_rss

STATES = [
    "Karnataka",
    "Telangana",
    "Tamil Nadu",
    "Maharashtra",
    "Uttar Pradesh",
    "Kerala",
    "Gujarat",
    "Odisha",
]

QUERY_TEMPLATES = [
    '"{state}" "artificial intelligence" (policy OR mission OR "task force" OR regulation)',
    '"{state}" government AI (MoU OR "centre of excellence" OR skilling OR budget OR launch)',
]

FEED = "https://news.google.com/rss/search?q={q}&hl=en-IN&gl=IN&ceid=IN:en"


def decode_google_news_url(link: str) -> str | None:
    """Return the publisher URL hidden in a Google News link, if it is recoverable offline."""
    m = re.search(r"/articles/([^?]+)", link)
    if not m:
        return None
    token = m.group(1)
    try:
        raw = base64.urlsafe_b64decode(token + "=" * (-len(token) % 4))
    except ValueError:
        return None
    found = re.search(rb"https?://[\x21-\x7e]+", raw)
    if not found:
        return None
    url = found.group(0).decode("ascii", "ignore")
    # New-style tokens hold an opaque id ("AU_yqL...") instead of a URL.
    if "news.google" in url or len(url) < 12:
        return None
    return url.rstrip("\x00\x01\x02\xd2")


class GoogleNewsScraper(BaseScraper):
    name = "google_news"
    kind = "news"

    def __init__(self, states=None, templates=None, window="365d", **kw):
        super().__init__(**kw)
        self.states = states or STATES
        self.templates = templates or QUERY_TEMPLATES
        self.window = window

    def fetch(self) -> list[RawArticle]:
        out: list[RawArticle] = []
        for state in self.states:
            for tpl in self.templates:
                q = tpl.format(state=state) + f" when:{self.window}"
                url = FEED.format(q=urllib.parse.quote(q))
                try:
                    items = parse_rss(self.http.get(url, robots=False))
                except Exception as e:
                    self.errors.append(f"{self.name} [{state}]: {e}")
                    continue
                for it in items:
                    title = it["title"]
                    source = it["source"]
                    # Google appends " - Outlet" to every title.
                    if source and title.endswith(" - " + source):
                        title = title[: -len(" - " + source)]
                    real = decode_google_news_url(it["link"])
                    out.append(
                        RawArticle(
                            title=title,
                            url=real or it["link"],
                            source_name=source or "Unknown",
                            published_raw=it["pubDate"],
                            summary_raw=it["description"],
                            adapter=self.name,
                            query=q,
                            source_domain=urllib.parse.urlsplit(it["source_url"]).netloc,
                            extra={"google_link": it["link"], "url_resolved": bool(real),
                                   "query_state": state},
                        )
                    )
        return out
