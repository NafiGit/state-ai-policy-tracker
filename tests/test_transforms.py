from datetime import date

from etl.transform import dates, dedup, states, text


# ---------- states ----------

def test_up_variants_are_one_state():
    for raw in ["UP", "U.P.", "Uttar Pradesh", "uttar pradesh"]:
        assert states.canonical(raw) == "Uttar Pradesh"


def test_old_names_and_cities():
    assert states.canonical("Orissa") == "Odisha"
    assert states.canonical("Pondicherry") == "Puducherry"
    assert states.detect("AI summit in Bengaluru")["state"] == "Karnataka"
    assert states.detect("AI summit in Bengaluru")["method"] == "city"


def test_ap_is_ambiguous_without_context():
    assert states.canonical("AP") is None
    assert states.detect("AP govt signs AI MoU in Visakhapatnam")["state"] == "Andhra Pradesh"
    assert states.detect("AP govt AI plan for Itanagar")["state"] == "Arunachal Pradesh"
    assert states.detect("AP AI news")["state"] is None


def test_lowercase_up_in_text_is_not_a_state():
    assert states.detect("Startups set up an AI lab")["state"] is None


def test_mp_is_not_mapped():
    # "MP" in Indian news usually means Member of Parliament.
    assert states.detect("MP raises AI question")["state"] is None


def test_union_territory_flagged():
    assert states.detect("Delhi launches AI pilot")["region_type"] == "UT"
    assert states.detect("Kerala launches AI pilot")["region_type"] == "state"


def test_query_hint_only_when_text_names_nothing():
    assert states.detect("AI policy released", hint="Kerala")["method"] == "query_hint"
    assert states.detect("Gujarat AI policy", hint="Kerala")["state"] == "Gujarat"


# ---------- dates ----------

def test_indian_numeric_order():
    assert dates.normalise("05/01/2026")["date"] == "2026-01-05"


def test_clear_us_order_is_detected():
    assert dates.normalise("01/25/2026")["date"] == "2026-01-25"


def test_rss_gmt_converted_to_ist():
    # 20:00 GMT on 4 Dec is 01:30 IST on 5 Dec.
    assert dates.normalise("Fri, 04 Dec 2026 20:00:00 GMT")["date"] == "2026-12-05"


def test_last_tuesday_relative_to_publish_date():
    ref = date(2026, 12, 8)  # a Tuesday
    assert dates.normalise("last Tuesday", ref)["date"] == "2026-12-01"
    ref = date(2026, 12, 10)  # Thursday
    assert dates.normalise("last Tuesday", ref)["date"] == "2026-12-08"


def test_month_day_without_year():
    assert dates.normalise("Jan 5", date(2026, 3, 1))["date"] == "2026-01-05"
    # "Dec 20" seen in early December 2026 cannot be in the future, so it is 2025.
    assert dates.normalise("Dec 20", date(2026, 12, 8))["date"] == "2025-12-20"


def test_month_only_precision():
    r = dates.normalise("January 2026")
    assert r["date"] == "2026-01-01" and r["precision"] == "month"


def test_missing_and_garbage():
    assert dates.normalise("")["date"] is None
    assert dates.normalise("soon")["precision"] == "unknown"


# ---------- relevance ----------

def test_air_india_is_not_ai():
    assert not text.relevance("Air India flight delayed at Mumbai airport, government orders probe")["relevant"]


def test_aiims_aicte_not_ai():
    assert not text.relevance("AIIMS Delhi director meets health minister")["relevant"]
    assert text.relevance("AICTE and state government launch artificial intelligence course")["relevant"]


def test_ai_without_government_dropped():
    r = text.relevance("Startup raises funding for AI chatbot")
    assert not r["relevant"] and r["reason"] == "no_government_signal"


def test_real_policy_story_kept():
    assert text.relevance("Karnataka government to release draft AI policy")["relevant"]


# ---------- taxonomy and amounts ----------

def test_classify_and_tags():
    c = text.classify("Telangana signs MoU with Google to set up AI centre of excellence")
    assert c["category"] == "mou_partnership" and "infrastructure" in c["tags"]


def test_amounts():
    assert text.amount("allocates Rs 225 crore for AI mission")["amount_inr"] == 2_250_000_000
    assert text.amount("grant of ₹50 lakh")["amount_inr"] == 5_000_000
    assert text.amount("a $1.5 billion data centre")["amount_usd"] == 1_500_000_000


# ---------- dedup ----------

def _rec(title, url, d="2026-11-01", state="Karnataka"):
    return {"title": title, "url": url, "date": d, "state": state, "stage": text.stage(title)}


def test_canonical_url_strips_tracking_and_amp():
    a = dedup.canonical_url("https://m.example.com/news/ai-policy/amp?utm_source=x&id=3")
    b = dedup.canonical_url("https://www.example.com/news/ai-policy?id=3")
    assert a == b


def test_wire_copies_collapse():
    rs = [_rec("Karnataka unveils AI policy for startups", "https://a.com/1"),
          _rec("Karnataka unveils AI policy for startups", "https://b.com/2", "2026-11-02"),
          _rec("Karnataka unveils new AI policy for startups", "https://c.com/3", "2026-11-03")]
    groups = dedup.cluster(rs)
    assert len(groups) == 1


def test_different_state_or_far_date_not_merged():
    rs = [_rec("State unveils AI policy for startups", "https://a.com/1"),
          _rec("State unveils AI policy for startups", "https://b.com/2", state="Kerala"),
          _rec("Karnataka unveils AI policy for startups", "https://c.com/3", "2026-12-20")]
    assert len(dedup.cluster(rs)) == 3


def test_event_stages_kept_apart():
    rs = [_rec("Karnataka to release draft AI policy", "https://a.com/1"),
          _rec("Karnataka cabinet approves AI policy", "https://b.com/2", "2026-11-02")]
    assert len(dedup.cluster(rs)) == 2


def test_official_source_preferred():
    rs = [_rec("Karnataka unveils AI policy", "https://news.com/1", "2026-11-01"),
          _rec("Karnataka unveils AI policy", "https://pib.gov.in/x", "2026-11-02")]
    g = dedup.cluster(rs)[0]
    assert rs[dedup.pick_canonical(rs, g)]["url"].startswith("https://pib.gov.in")
