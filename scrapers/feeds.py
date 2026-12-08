"""Adapters for plain RSS feeds and for official sources.

RSSFeedScraper works for any newspaper feed. We register a few state and
technology feeds from The Hindu, Indian Express and ET.

PIBScraper reads the Press Information Bureau feed and also searches Google
News restricted to pib.gov.in, because the PIB feed only holds the latest
releases and has no dates.

OfficialSiteSearchScraper searches Google News restricted to each state's own
gov.in domain, to catch state press releases that newspapers echo.
"""
from __future__ import annotations

import re
import urllib.parse

from .base import BaseScraper, RawArticle, parse_rss
from .google_news import FEED, decode_google_news_url


class RSSFeedScraper(BaseScraper):
    kind = "news"

    def __init__(self, name: str, feed_url: str, source_name: str, **kw):
        super().__init__(**kw)
        self.name = name
        self.feed_url = feed_url
        self.source_name = source_name

    def fetch(self) -> list[RawArticle]:
        items = parse_rss(self.http.get(self.feed_url))
        return [
            RawArticle(
                title=it["title"],
                url=it["link"],
                source_name=self.source_name,
                published_raw=it["pubDate"],
                summary_raw=it["description"],
                adapter=self.name,
                query=self.feed_url,
                source_domain=urllib.parse.urlsplit(it["link"]).netloc,
            )
            for it in items
            if it["link"]
        ]


def _site_search(scraper: BaseScraper, site: str, terms: str, window: str, label: str) -> list[RawArticle]:
    q = f"site:{site} {terms} when:{window}"
    items = parse_rss(scraper.http.get(FEED.format(q=urllib.parse.quote(q)), robots=False))
    out = []
    for it in items:
        title = it["title"]
        if it["source"] and title.endswith(" - " + it["source"]):
            title = title[: -len(" - " + it["source"])]
        real = decode_google_news_url(it["link"])
        out.append(
            RawArticle(
                title=title,
                url=real or it["link"],
                source_name=it["source"] or label,
                published_raw=it["pubDate"],
                summary_raw=it["description"],
                adapter=scraper.name,
                query=q,
                source_domain=site,
                extra={"google_link": it["link"], "url_resolved": bool(real), "official": True},
            )
        )
    return out


class PIBScraper(BaseScraper):
    name = "pib"
    kind = "official"
    FEED_URL = "https://www.pib.gov.in/RssMain.aspx?ModId=6&Lang=1&Regid=3"
    STATES = ["Karnataka", "Telangana", "Tamil Nadu", "Maharashtra",
              "Uttar Pradesh", "Kerala", "Gujarat", "Odisha"]

    def fetch(self) -> list[RawArticle]:
        out: list[RawArticle] = []
        try:
            for it in parse_rss(self.http.get(self.FEED_URL)):
                # PIB's feed has no pubDate. The PRID number is the only id.
                prid = re.search(r"PRID=(\d+)", it["link"])
                out.append(RawArticle(
                    title=it["title"], url=it["link"], source_name="PIB",
                    published_raw=it["pubDate"], summary_raw=it["description"],
                    adapter=self.name, query=self.FEED_URL, source_domain="pib.gov.in",
                    extra={"prid": prid.group(1) if prid else None, "official": True}))
        except Exception as e:
            self.errors.append(f"pib feed: {e}")
        for st in self.STATES:
            try:
                out += _site_search(self, "pib.gov.in", f'"{st}" "artificial intelligence"', "365d", "PIB")
            except Exception as e:
                self.errors.append(f"pib search [{st}]: {e}")
        return out


STATE_GOV_SITES = {
    "Karnataka": "karnataka.gov.in",
    "Telangana": "telangana.gov.in",
    "Tamil Nadu": "tn.gov.in",
    "Maharashtra": "maharashtra.gov.in",
    "Uttar Pradesh": "up.gov.in",
    "Kerala": "kerala.gov.in",
    "Gujarat": "gujarat.gov.in",
    "Odisha": "odisha.gov.in",
}


class OfficialSiteSearchScraper(BaseScraper):
    name = "state_gov_sites"
    kind = "official"

    def fetch(self) -> list[RawArticle]:
        out: list[RawArticle] = []
        for st, site in STATE_GOV_SITES.items():
            try:
                arts = _site_search(self, site, '"artificial intelligence" OR AI', "365d", site)
                for a in arts:
                    a.extra["query_state"] = st
                out += arts
            except Exception as e:
                self.errors.append(f"{self.name} [{st}]: {e}")
        return out
