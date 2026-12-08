"""State name normalisation.

Everything goes through one lookup table, so "UP", "U.P." and "Uttar Pradesh"
all become "Uttar Pradesh". Cities map to their state. Union territories are
kept and marked region_type="UT".
"""
from __future__ import annotations

import re

STATES = [
    "Andhra Pradesh", "Arunachal Pradesh", "Assam", "Bihar", "Chhattisgarh", "Goa",
    "Gujarat", "Haryana", "Himachal Pradesh", "Jharkhand", "Karnataka", "Kerala",
    "Madhya Pradesh", "Maharashtra", "Manipur", "Meghalaya", "Mizoram", "Nagaland",
    "Odisha", "Punjab", "Rajasthan", "Sikkim", "Tamil Nadu", "Telangana", "Tripura",
    "Uttar Pradesh", "Uttarakhand", "West Bengal",
]
UTS = [
    "Andaman and Nicobar Islands", "Chandigarh", "Dadra and Nagar Haveli and Daman and Diu",
    "Delhi", "Jammu and Kashmir", "Ladakh", "Lakshadweep", "Puducherry",
]
FOCUS = ["Karnataka", "Telangana", "Tamil Nadu", "Maharashtra", "Uttar Pradesh",
         "Kerala", "Gujarat", "Odisha"]

# alias -> canonical. Matched as whole words. Case-sensitive aliases are listed separately.
ALIASES = {
    "uttar pradesh": "Uttar Pradesh", "u.p.": "Uttar Pradesh",
    "tamil nadu": "Tamil Nadu", "tamilnadu": "Tamil Nadu", "t.n.": "Tamil Nadu",
    "madhya pradesh": "Madhya Pradesh", "m.p.": "Madhya Pradesh",
    "himachal pradesh": "Himachal Pradesh", "andhra pradesh": "Andhra Pradesh",
    "arunachal pradesh": "Arunachal Pradesh", "west bengal": "West Bengal",
    "orissa": "Odisha", "uttaranchal": "Uttarakhand", "pondicherry": "Puducherry",
    "jammu and kashmir": "Jammu and Kashmir", "jammu & kashmir": "Jammu and Kashmir",
    "j&k": "Jammu and Kashmir", "new delhi": "Delhi", "nct of delhi": "Delhi",
    "andaman": "Andaman and Nicobar Islands", "andhra": "Andhra Pradesh",
}
for _n in STATES + UTS:
    ALIASES.setdefault(_n.lower(), _n)

# Upper-case abbreviations. "AP" is handled separately because it is ambiguous.
ABBREV = {"UP": "Uttar Pradesh", "TN": "Tamil Nadu", "MP": None, "HP": "Himachal Pradesh",
          "WB": "West Bengal", "J&K": "Jammu and Kashmir"}
# "MP" usually means Member of Parliament in Indian news, so it is never mapped.

CITIES = {
    "bengaluru": "Karnataka", "bangalore": "Karnataka", "mysuru": "Karnataka", "mangaluru": "Karnataka",
    "hubballi": "Karnataka", "hyderabad": "Telangana", "warangal": "Telangana",
    "chennai": "Tamil Nadu", "coimbatore": "Tamil Nadu", "madurai": "Tamil Nadu",
    "mumbai": "Maharashtra", "pune": "Maharashtra", "nagpur": "Maharashtra", "nashik": "Maharashtra",
    "lucknow": "Uttar Pradesh", "noida": "Uttar Pradesh", "kanpur": "Uttar Pradesh",
    "varanasi": "Uttar Pradesh", "ghaziabad": "Uttar Pradesh", "prayagraj": "Uttar Pradesh",
    "thiruvananthapuram": "Kerala", "kochi": "Kerala", "kozhikode": "Kerala", "technopark": "Kerala",
    "ahmedabad": "Gujarat", "gandhinagar": "Gujarat", "gift city": "Gujarat", "surat": "Gujarat",
    "vadodara": "Gujarat", "bhubaneswar": "Odisha", "cuttack": "Odisha",
    "amaravati": "Andhra Pradesh", "visakhapatnam": "Andhra Pradesh", "vijayawada": "Andhra Pradesh",
    "gurugram": "Haryana", "gurgaon": "Haryana", "kolkata": "West Bengal", "jaipur": "Rajasthan",
    "bhopal": "Madhya Pradesh", "indore": "Madhya Pradesh", "patna": "Bihar", "raipur": "Chhattisgarh",
    "ranchi": "Jharkhand", "dehradun": "Uttarakhand", "guwahati": "Assam", "chandigarh": "Chandigarh",
    "srinagar": "Jammu and Kashmir", "itanagar": "Arunachal Pradesh", "panaji": "Goa",
}

AP_ANDHRA_HINTS = ["andhra", "amaravati", "vijayawada", "visakhapatnam", "vizag", "naidu", "lokesh",
                   "tirupati", "guntur"]
AP_ARUNACHAL_HINTS = ["arunachal", "itanagar", "pema khandu", "tawang"]


def region_type(name: str | None) -> str | None:
    if name is None:
        return None
    return "UT" if name in UTS else "state"


def canonical(raw: str) -> str | None:
    """Map one raw state string to its canonical name. None if unknown or ambiguous."""
    s = raw.strip()
    if not s:
        return None
    if s.upper() == "AP":
        return None  # Andhra or Arunachal: needs context, see resolve_ap
    if s in ABBREV:
        return ABBREV[s]
    if s.replace(".", "").upper() in ("UP", "TN"):
        return ABBREV[s.replace(".", "").upper()]
    low = re.sub(r"\s+", " ", s.lower())
    return ALIASES.get(low) or CITIES.get(low)


def resolve_ap(text: str) -> str | None:
    low = text.lower()
    a = any(h in low for h in AP_ANDHRA_HINTS)
    b = any(h in low for h in AP_ARUNACHAL_HINTS)
    if a and not b:
        return "Andhra Pradesh"
    if b and not a:
        return "Arunachal Pradesh"
    return None


_MATCHED: list[str] = []


def _find(pattern: str, text: str, flags=re.I) -> int:
    found = re.findall(r"(?<![\w.])" + re.escape(pattern) + r"(?![\w])", text, flags)
    if found:
        _MATCHED.append(found[0])
    return len(found)


def detect(text: str, hint: str | None = None) -> dict:
    """Find which state a story is about.

    Returns state, region_type, method and all_states. Explicit names beat
    abbreviations, which beat cities. The search-query state is used only when
    the text names nothing.
    """
    counts: dict[str, int] = {}
    method = None
    _MATCHED.clear()
    for alias, name in ALIASES.items():
        n = _find(alias, text)
        if n:
            counts[name] = counts.get(name, 0) + n * 3
            method = method or "name"
    for ab, name in ABBREV.items():
        if name and _find(ab, text, flags=0):
            counts[name] = counts.get(name, 0) + 2
            method = method or "abbreviation"
    if _find("AP", text, flags=0):
        name = resolve_ap(text)
        if name:
            counts[name] = counts.get(name, 0) + 2
            method = method or "abbreviation_ap_context"
    for city, name in CITIES.items():
        if _find(city, text):
            counts[name] = counts.get(name, 0) + 1
            method = method or "city"
    if not counts:
        if hint:
            return {"state": hint, "region_type": region_type(hint), "method": "query_hint",
                    "all_states": [hint], "raw": ""}
        return {"state": None, "region_type": None, "method": "none", "all_states": [], "raw": ""}
    ranked = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))
    best = ranked[0][0]
    # If the query state appears at all, prefer it on a tie.
    if hint and hint in counts and counts[hint] == ranked[0][1]:
        best = hint
    return {"state": best, "region_type": region_type(best), "method": method,
            "all_states": [k for k, _ in ranked], "raw": _MATCHED[0] if _MATCHED else ""}
