"""Registry of scraper adapters.

Turn an adapter off by setting enabled=False, or pass --only on the command line.
"""
from __future__ import annotations

from .base import PoliteHTTP
from .feeds import OfficialSiteSearchScraper, PIBScraper, RSSFeedScraper
from .google_news import GoogleNewsScraper

REGISTRY = [
    # (key, enabled, factory)
    ("google_news", True, lambda http: GoogleNewsScraper(http=http)),
    ("pib", True, lambda http: PIBScraper(http=http)),
    ("state_gov_sites", True, lambda http: OfficialSiteSearchScraper(http=http)),
    ("hindu_karnataka", True, lambda http: RSSFeedScraper(
        "hindu_karnataka", "https://www.thehindu.com/news/national/karnataka/feeder/default.rss",
        "The Hindu", http=http)),
    ("hindu_tamil_nadu", True, lambda http: RSSFeedScraper(
        "hindu_tamil_nadu", "https://www.thehindu.com/news/national/tamil-nadu/feeder/default.rss",
        "The Hindu", http=http)),
    ("hindu_kerala", True, lambda http: RSSFeedScraper(
        "hindu_kerala", "https://www.thehindu.com/news/national/kerala/feeder/default.rss",
        "The Hindu", http=http)),
    ("hindu_telangana", True, lambda http: RSSFeedScraper(
        "hindu_telangana", "https://www.thehindu.com/news/national/telangana/feeder/default.rss",
        "The Hindu", http=http)),
    ("hindu_tech", True, lambda http: RSSFeedScraper(
        "hindu_tech", "https://www.thehindu.com/sci-tech/technology/feeder/default.rss",
        "The Hindu", http=http)),
    ("indianexpress_tech", True, lambda http: RSSFeedScraper(
        "indianexpress_tech", "https://indianexpress.com/section/technology/feed/",
        "The Indian Express", http=http)),
    ("et_government", True, lambda http: RSSFeedScraper(
        "et_government", "https://government.economictimes.indiatimes.com/rss/topstories",
        "ETGovernment", http=http)),
]


def build(only: list[str] | None = None, http: PoliteHTTP | None = None):
    http = http or PoliteHTTP()
    out = []
    for key, enabled, factory in REGISTRY:
        if only and key not in only:
            continue
        if not only and not enabled:
            continue
        out.append(factory(http))
    return out
