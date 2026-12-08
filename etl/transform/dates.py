"""Date normalisation to YYYY-MM-DD in Indian Standard Time.

Rules:
- RSS dates are RFC 822 in GMT. Convert to IST before taking the date, so a story
  posted at 23:30 IST does not land on the previous day.
- Numeric dates follow the Indian DD/MM/YYYY order: 05/01/2026 is 5 January 2026.
- "Jan 5" with no year takes the year of the reference date, or the year before
  if that would put it in the future.
- Relative dates ("yesterday", "last Tuesday", "3 days ago") are resolved against
  the article's publish date, never against today.
"""
from __future__ import annotations

import re
from datetime import date, datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

IST = timezone(timedelta(hours=5, minutes=30))
MONTHS = {m: i for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}
WEEKDAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]


def _result(d: date | None, precision: str, note: str) -> dict:
    return {"date": d.isoformat() if d else None, "precision": precision if d else "unknown",
            "note": note}


def _month(tok: str) -> int | None:
    return MONTHS.get(tok[:3].lower())


def normalise(raw: str, reference: date | None = None) -> dict:
    """Return {"date": "YYYY-MM-DD" or None, "precision": day|month|unknown, "note": rule used}."""
    s = (raw or "").strip()
    if not s:
        return _result(None, "unknown", "missing")
    low = s.lower()

    # 1. RFC 822 (RSS pubDate)
    try:
        dt = parsedate_to_datetime(s)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return _result(dt.astimezone(IST).date(), "day", "rfc822_to_ist")
    except (TypeError, ValueError, IndexError):
        pass

    # 2. ISO 8601
    m = re.match(r"^(\d{4})-(\d{2})-(\d{2})(?:[T ](\d{2}):(\d{2})(?::(\d{2}))?(Z|[+-]\d{2}:?\d{2})?)?", s)
    if m:
        y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if m.group(4) and m.group(7):
            dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
            return _result(dt.astimezone(IST).date(), "day", "iso_to_ist")
        return _result(date(y, mo, d), "day", "iso")

    # 3. Numeric, Indian order DD/MM/YYYY (also - and .)
    m = re.match(r"^(\d{1,2})[/.-](\d{1,2})[/.-](\d{2,4})$", s)
    if m:
        d, mo, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if y < 100:
            y += 2000
        if mo > 12 and d <= 12:  # clearly MM/DD, e.g. 01/25/2026
            d, mo = mo, d
            return _result(date(y, mo, d), "day", "numeric_mmdd_detected")
        return _result(date(y, mo, d), "day", "numeric_ddmm_indian")

    ref = reference
    # 4. Relative dates need a reference
    if ref is not None:
        if low in ("today", "this morning", "tonight"):
            return _result(ref, "day", "relative_today")
        if low == "yesterday":
            return _result(ref - timedelta(days=1), "day", "relative_yesterday")
        m = re.match(r"^(\d+)\s+days?\s+ago$", low)
        if m:
            return _result(ref - timedelta(days=int(m.group(1))), "day", "relative_days_ago")
        m = re.match(r"^last\s+(" + "|".join(WEEKDAYS) + r")$", low)
        if m:
            target = WEEKDAYS.index(m.group(1))
            back = (ref.weekday() - target) % 7 or 7
            return _result(ref - timedelta(days=back), "day", "relative_last_weekday")
        if low in ("last week", "earlier this week"):
            return _result(ref - timedelta(days=7), "week", "relative_week")

    # 5. Day + month name, with or without year: "5 Jan 2026", "Jan 5, 2026", "Jan 5"
    m = re.match(r"^(\d{1,2})(?:st|nd|rd|th)?\s+([A-Za-z]+)\.?,?\s*(\d{4})?$", s) or None
    if m:
        d, mo, y = int(m.group(1)), _month(m.group(2)), m.group(3)
    else:
        m = re.match(r"^([A-Za-z]+)\.?\s+(\d{1,2})(?:st|nd|rd|th)?,?\s*(\d{4})?$", s)
        d, mo, y = (int(m.group(2)), _month(m.group(1)), m.group(3)) if m else (None, None, None)
    if m and mo:
        if y:
            return _result(date(int(y), mo, d), "day", "day_month_year")
        if ref is None:
            return _result(None, "unknown", "no_year_no_reference")
        cand = date(ref.year, mo, d)
        if cand > ref:
            cand = date(ref.year - 1, mo, d)
        return _result(cand, "day", "day_month_year_from_reference")

    # 6. Month + year only: "January 2026"
    m = re.match(r"^([A-Za-z]+)\s+(\d{4})$", s)
    if m and _month(m.group(1)):
        return _result(date(int(m.group(2)), _month(m.group(1)), 1), "month", "month_year")

    return _result(None, "unknown", "unparsed")
