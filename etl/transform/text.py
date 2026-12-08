"""Text cleaning, relevance filter, taxonomy, amounts. All pure functions."""
from __future__ import annotations

import html
import re

# ---------- cleaning ----------

def clean_html(s: str) -> str:
    s = re.sub(r"<[^>]+>", " ", s or "")
    s = html.unescape(s)
    return re.sub(r"\s+", " ", s).strip()


# ---------- relevance ----------

AI_POSITIVE = [
    r"artificial intelligence", r"(?<![\w-])AI(?![\w])", r"\bGenAI\b", r"\bgenerative AI\b",
    r"\bmachine learning\b", r"\bIndiaAI\b", r"\bAI-(?:based|powered|driven|enabled)\b",
    r"\bdeep ?tech\b", r"\bLLMs?\b",
]
# Things that look like "AI" but are not artificial intelligence.
AI_FALSE = [r"\bAir India\b", r"\bAIIMS\b", r"\bAICTE\b", r"\bAIADMK\b", r"\bAIMIM\b",
            r"\bAICC\b", r"\bAIFF\b", r"\bAll India Radio\b", r"\bAI ?\d{2,4}\b"]
GOV_SIGNAL = [
    r"\bgovt\b", r"\bgovernment\b", r"\bminister\b", r"\bCM\b", r"\bchief minister\b",
    r"\bcabinet\b", r"\bdepartment\b", r"\bpolicy\b", r"\bmission\b", r"\bMoU\b", r"\bbudget\b",
    r"\bscheme\b", r"\bcouncil\b", r"\btask force\b", r"centre of excellence", r"center of excellence",
    r"\bCoE\b", r"\bskill", r"\bregulat", r"\bdistrict\b", r"\bcollector\b", r"\bpolice\b",
    r"\bassembly\b", r"\bstate\b", r"\bcorporation\b", r"\bmunicipal\b", r"\bpanchayat\b",
    r"\bportal\b", r"\bguidelines?\b", r"\bframework\b", r"\bsummit\b", r"\bIT department\b",
    r"\bsecretary\b", r"\bgovernor\b", r"\btender\b", r"\bpublic\b", r"\bcitizens?\b",
    r"\bhospitals?\b", r"\bschools?\b", r"\bfarmers?\b", r"\btraffic\b",
]


def relevance(text: str) -> dict:
    """Is this about AI and about government? Returns relevant, borderline, reason."""
    pos = [p for p in AI_POSITIVE if re.search(p, text, re.I if p.islower() else 0)]
    if not pos:
        return {"relevant": False, "borderline": False, "reason": "no_ai_term"}
    false = [p for p in AI_FALSE if re.search(p, text)]
    strong = re.search(r"artificial intelligence|GenAI|generative AI|machine learning|IndiaAI", text, re.I)
    if false and not strong:
        # Only an "AI" token, alongside Air India / AIIMS etc. Most likely a false hit.
        remaining = text
        for p in AI_FALSE:
            remaining = re.sub(p, " ", remaining)
        if not re.search(r"(?<![\w-])AI(?![\w])", remaining):
            return {"relevant": False, "borderline": False, "reason": "false_ai_" + false[0].strip("\\b")}
    gov = [g for g in GOV_SIGNAL if re.search(g, text, re.I if g.islower() or "\\b" in g else 0)]
    if not gov:
        return {"relevant": False, "borderline": False, "reason": "no_government_signal"}
    if len(gov) == 1 and not strong and gov[0] in (r"\bpublic\b", r"\bstate\b", r"\bsummit\b"):
        return {"relevant": True, "borderline": True, "reason": "weak_government_signal"}
    return {"relevant": True, "borderline": False, "reason": "ai_and_government"}


# ---------- taxonomy ----------
# Order matters: the first match is the primary category. All matches become tags.
TAXONOMY = [
    ("regulation", [r"\bregulat", r"\bguidelines?\b", r"\bban(?:s|ned)?\b", r"\bdeepfake", r"\bethic",
                    r"\bresponsible AI\b", r"\bact\b", r"\bbill\b", r"\bframework\b", r"\bgovernance framework\b"]),
    ("policy_mission", [r"\bpolicy\b", r"\bmission\b", r"\bvision\b", r"\broadmap\b", r"\bstrategy\b",
                        r"\bdraft\b"]),
    ("task_force", [r"\btask ?force\b", r"\bcommittee\b", r"\bcouncil\b", r"\bpanel\b", r"\badvisory\b"]),
    ("mou_partnership", [r"\bMoUs?\b", r"\bpartner", r"\bties up\b", r"\btie-up\b", r"\bcollaborat",
                         r"\bagreement\b", r"\bsigns?\b"]),
    ("funding", [r"\bbudget\b", r"\bcrore\b", r"\blakh\b", r"\bfund", r"\ballocat", r"\binvest",
                 r"\bgrant\b", r"\b(?:Rs|₹|INR)\.? ?\d"]),
    ("infrastructure", [r"centre of excellence", r"center of excellence", r"\bCoEs?\b", r"\bdata ?cent",
                        r"\bcompute\b", r"\bGPU", r"\bAI (?:city|park|hub|lab|campus)\b", r"\bsupercomput",
                        r"\binnovation (?:hub|centre)\b", r"\bincubat"]),
    ("skilling", [r"\bskill", r"\btrain(?:ing|s|ed)?\b", r"\bcurriculum\b", r"\bcourse", r"\bstudents?\b",
                  r"\bteachers?\b", r"\bupskill", r"\blitera"]),
    ("public_service", [r"\bchatbot\b", r"\bapp\b", r"\bportal\b", r"\bcitizens?\b", r"\bhospital",
                        r"\bfarmers?\b", r"\bhealth", r"\btraffic\b", r"\bpolice\b", r"\bdiagnos",
                        r"\bservice\b", r"\bwhatsapp\b"]),
    ("ai_in_governance", [r"\bgovernance\b", r"\bdepartment\b", r"\bfile", r"\bdistrict administration\b",
                          r"\bcollector\b", r"\be-governance\b", r"\bmonitor", r"\bsurveillance\b",
                          r"\bcameras?\b", r"\bdeploy"]),
]


def classify(text: str) -> dict:
    tags = []
    for cat, pats in TAXONOMY:
        if any(re.search(p, text, re.I if p != r"\bact\b" else 0) for p in pats):
            tags.append(cat)
    primary = tags[0] if tags else "other"
    return {"category": primary, "tags": tags or ["other"]}


EXPLAINER = re.compile(r"^(?:opinion|explained|editorial|analysis|view)\b|\bhow to\b|\bexplained\b|\bopinion\b"
                       r"|\btop \d+\b|\b\d+ ways\b", re.I)
CENTRAL = re.compile(r"\bUnion\b|\bCentre\b|\bMeitY\b|\bIndiaAI Mission\b|\bModi\b|\bVaishnaw\b", re.I)


# ---------- stages (used by dedup, so different stages of one programme stay apart) ----------
STAGES = [
    ("draft", r"\bdraft\b|\bconsultation\b|\bto (?:soon )?release\b|\bplans?\b|\bproposes?\b|\bto (?:set up|launch)\b"),
    ("approved", r"\bapprov|\bcabinet nod\b|\bclears?\b|\bnotif|\bpassed\b"),
    ("launched", r"\blaunch(?:es|ed)\b|\binaugurat|\bunveil|\brolls? out\b|\bopens?\b|\bkicks? off\b"),
    ("signed", r"\bsigns?\b|\bsigned\b|\binks?\b|\bMoUs?\b"),
    ("allocated", r"\ballocat|\bsanction|\bearmark"),
]


def stage(text: str) -> str:
    for name, pat in STAGES:
        if re.search(pat, text, re.I):
            return name
    return "announced"


# ---------- amounts ----------
UNITS = {"crore": 10_000_000, "cr": 10_000_000, "lakh": 100_000, "lakhs": 100_000,
         "billion": 1_000_000_000, "million": 1_000_000}


def amount(text: str) -> dict:
    """First money amount in the text. INR stays INR; USD stays USD, no conversion."""
    m = re.search(r"(₹|Rs\.?|INR)\s?(\d[\d,]*(?:\.\d+)?)\s*(crore|cr|lakhs?|billion|million)?\b", text, re.I)
    if m:
        n = float(m.group(2).replace(",", ""))
        unit = (m.group(3) or "").lower()
        return {"amount_inr": int(n * UNITS.get(unit, 1)), "amount_usd": None, "amount_raw": m.group(0).strip()}
    m = re.search(r"(?:\$|US\$|USD)\s?(\d[\d,]*(?:\.\d+)?)\s*(billion|million|bn|mn)?\b", text, re.I)
    if m:
        n = float(m.group(1).replace(",", ""))
        unit = {"bn": "billion", "mn": "million"}.get((m.group(2) or "").lower(), (m.group(2) or "").lower())
        return {"amount_inr": None, "amount_usd": int(n * UNITS.get(unit, 1)), "amount_raw": m.group(0).strip()}
    m = re.search(r"(\d[\d,]*(?:\.\d+)?)\s*(crore|lakh)\b", text, re.I)
    if m:
        n = float(m.group(1).replace(",", ""))
        return {"amount_inr": int(n * UNITS[m.group(2).lower()]), "amount_usd": None, "amount_raw": m.group(0).strip()}
    return {"amount_inr": None, "amount_usd": None, "amount_raw": None}
