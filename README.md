# State AI Policy Tracker

A pipeline that collects news about AI policy activity in Indian states, cleans it, removes duplicate coverage and shows it on a map.

- Live site: https://state-ai-policy-tracker.vercel.app
- Dataset: [`data/records.csv`](data/records.csv), [`data/records.xlsx`](data/records.xlsx), SQLite in `data/tracker.db`

All numbers below come from the run on 8 Dec 2026 (`data/run_stats.json`).

## Run it

1. Use Python 3.11 or newer.
2. Install: `pip install -r requirements.txt`
3. Run the whole pipeline: `python -m etl.run`
4. Open the site: `cd web && python -m http.server 8000`, then go to http://localhost:8000 (it uses native ES modules, so open it through a server, not as a file)
5. Run the tests: `pytest -q`

Useful flags:

- `--cached` reuses the fetched items in `data/raw_articles.json`. No network.
- `--only google_news,pib` runs some adapters only.
- `--today 2026-12-08` fixes the reference date, so the 12-month window is repeatable.

No API keys are needed. `.env.example` lists the two optional settings: a contact email for the User-Agent and the delay between requests.

## What is in the repo

```
scrapers/   one adapter per source, all behind BaseScraper.fetch() -> list[RawArticle]
etl/        run.py (extract, transform, load), transform/ (states, dates, text, dedup), load.py
data/       tracker.db, records.csv, records.xlsx, run_stats.json, raw_articles.json
web/        static site, no build step (native ES modules), deployed as-is to Vercel
  index.html
  vercel.json        keeps the old /data.json and /records.* links working
  assets/            data.json, records.csv/xlsx, India GeoJSON, vendored d3 (ETL writes here;
                     not called public/ because Vercel would serve only that folder)
  src/
    main.js          bootstrap: load data, wire components to the store
    state/store.js   filters, sort, paging, URL hash
    data/load.js     fetches data.json and the GeoJSON
    components/      ticker, map, months, categories, filters, recordList, recordCard, thumbnail, lede
    lib/             dom helpers, formatting (dates, crore/lakh), category labels
    styles/          index.css imports tokens, base, layout, components/*, responsive
tests/      pytest suite for the transforms
```

The page has a scrolling "Breaking" strip at the top with the 10 newest records (it pauses on hover and stays still if your system asks for reduced motion). Each record card has a small thumbnail drawn in the browser from the state's outline in the map GeoJSON, with a category mark and the date. No images are fetched from news sites.

Add a source by writing a class with a `fetch()` method and adding it to `scrapers/registry.py`.

## Sources and trade-offs

| Adapter | What it is | Items fetched | Final records |
|---|---|---|---|
| `google_news` | Google News RSS search, 8 states x 2 AI policy queries, last 365 days | 1,166 | 403 |
| `pib` | PIB press release RSS, plus Google News search limited to pib.gov.in | 820 | 7 |
| `state_gov_sites` | Google News search limited to each state's gov.in domain | 800 | 12 |
| `hindu_*`, `indianexpress_tech`, `et_government` | Newspaper RSS (The Hindu state and tech feeds, Indian Express tech, ETGovernment) | 510 | 2 |

Why this mix:

1. Google News RSS gives a year of history across hundreds of outlets with no key. It is most of the data.
2. PIB and gov.in sites are primary sources. When they cover the same event as the press, dedup keeps the official copy.
3. Newspaper feeds only hold their latest items, so they add little history. They show the adapter pattern works for plain RSS and catch fresh stories.

Trade-offs:

- news.google.com's robots.txt disallows `/` for all agents. The RSS feed is published for feed readers, so the Google adapters fetch it with the robots check off. Every other host is checked against robots.txt first.
- Google's feed terms say personal, non-commercial use. Fine for a work test. Not fine for a product without a licence.
- Google links are redirect URLs. New-style links cannot be decoded offline, so 422 of 424 records keep the Google URL plus the outlet name.
- Each adapter fails on its own. Errors go to `data/sources.json` and the run carries on. Requests wait 1.5 s per host and responses are cached on disk.

## States and why

Focus states: Karnataka, Telangana, Tamil Nadu, Maharashtra, Uttar Pradesh, Kerala, Gujarat, Odisha.

These states have a published AI policy, mission or AI city plan, and they get the most AI news. Odisha is a smaller state with an AI policy, which tests coverage beyond the usual tech hubs.

415 of 424 records are about a focus state. The other 9 name a different state in the text (Andhra Pradesh 3, Rajasthan 2, Goa, Delhi, Sikkim and Assam 1 each). They are kept.

Records by focus state: Karnataka 87, Uttar Pradesh 76, Tamil Nadu 64, Maharashtra 50, Gujarat 50, Telangana 35, Kerala 27, Odisha 26.

## Pipeline

```
scrapers -> raw_articles.json -> clean HTML -> relevance -> state -> date
         -> category, tags, amount -> borderline flag -> dedup -> SQLite, CSV, XLSX, JSON
```

| Step | Count |
|---|---|
| Items fetched | 3,296 |
| Dropped: no AI term | 2,172 |
| Dropped: AI but no government signal | 486 |
| Dropped: no state found | 91 |
| Dropped: older than 12 months | 1 |
| Relevant rows with a state and date | 546 |
| Duplicate copies merged | 122 |
| Final records | 424 |
| Of which flagged borderline | 123 |

## Normalisation rules

Relevance (`etl/transform/text.py`)

- Needs an AI term (AI, artificial intelligence, GenAI, machine learning, IndiaAI and similar) and a government signal (govt, minister, cabinet, policy, MoU, budget, CoE and so on).
- "AI" next to Air India, AIIMS, AICTE, AIADMK, AIMIM, AICC, AIFF, All India Radio or a flight number like AI 171 does not count, unless a strong term such as "artificial intelligence" is also there.

State (`etl/transform/states.py`)

- A lookup table maps spellings: U.P. and UP to Uttar Pradesh, T.N. and TN to Tamil Nadu, Orissa to Odisha, Andhra to Andhra Pradesh.
- "AP" counts as Andhra Pradesh only when the text also names an Andhra place or leader, such as Amaravati or Naidu. Otherwise it could be Arunachal. "MP" is never mapped, because it usually means Member of Parliament.
- Cities map to states: Bengaluru to Karnataka, Hyderabad to Telangana, Noida and Lucknow to Uttar Pradesh, GIFT City to Gujarat.
- Union territories are kept and marked `region_type = UT`. One record (Delhi) is a UT.
- If the text names no state, the state from the search query is used and the record is flagged borderline.
- How the state was found in this run: by name 297, abbreviation 56, search query 50, city 21.

Date (`etl/transform/dates.py`)

- RSS dates are in GMT. They are converted to IST before taking the date. 111 items moved to the next day because of this.
- Output is `YYYY-MM-DD` plus `date_precision` (day, month or year).
- Numeric dates are read day first, the Indian way: `05/01/2026` is 5 January 2026. If the first number is above 12 it must be the day.
- Relative dates such as "last Tuesday" or "yesterday" are resolved against the article's publish date.

Category (`etl/transform/text.py`)

- Ten categories, first match wins: regulation, policy or mission, task force, MoU or partnership, funding, infrastructure or CoE, skilling, AI public service, AI in governance, other. Every matching category is also kept as a tag.
- Records by category: policy or mission 84, MoU or partnership 82, funding 69, other 61, skilling 35, infrastructure 33, AI in governance 21, AI public service 20, regulation 14, task force 5.
- Amounts in crore and lakh are converted to rupees (`amount_inr`). 67 records have one.

Borderline flag. The record is kept but flagged when:

- no category matched (the most common reason)
- the state came from the search query, not the text
- the government signal is weak
- it may be a central government story, not a state one
- the headline reads like opinion or an explainer

## Dedup

Three passes, cheapest first (`etl/transform/dedup.py`):

1. Canonical URL. Strip `utm_*`, `fbclid`, `gclid` and similar, AMP paths, and `m.` or `www.` hosts.
2. Exact title hash within one state. Catches wire copies that run word for word on many sites.
3. Fuzzy. Same state, dates within 3 days, TF-IDF cosine of the titles of at least 0.55, and the same stage (draft, approved, launched, signed, allocated, announced). Stages of one programme stay as separate rows on purpose.

The kept row is the official source if there is one, otherwise the earliest. It carries `duplicate_count`, `other_sources` and `other_urls`. Every copy is in the `record_copies` table.

Result: 546 rows became 424 records. 82 records had more than one copy. The largest group had 8.

Merge example. Five outlets on 27 Mar 2026 became one record, kept from NDTV:

- NDTV: "Uttar Pradesh Government Cancels Rs 25,000 Crore MoU With Puch AI"
- TheWire.in: same headline
- The New Indian Express: "UP government cancels Rs 25,000 crore MoU with Puch AI over financial concerns"
- Business Standard: "UP govt cancels ₹25,000 crore MoU with Puch AI over financial concerns"
- Free Press Journal: "UP Govt Cancels ₹25,000 Crore MoU With Puch AI After Due Diligence Shows Financial Red Flags"

Non-merge example. Same state, a day apart, cosine 0.81, but kept apart because the stage rule read "Plans" as a draft and "announces" as announced:

- ET Education, 16 Jul 2026: "Karnataka announces India's first government-led AI University; AI education from Class VI"
- NDTV, 15 Jul 2026: "Karnataka Plans AI Education From Class 6, Announces India's First Government-Led AI University"

This one is a miss. It is the same event, and it shows the stage rule is too eager on words like "plans".

## Data model

SQLite `data/tracker.db`:

- `sources`: one row per adapter, with items fetched and errors.
- `records`: one row per event after dedup. Main columns: `id`, `state`, `region_type`, `date`, `date_precision`, `headline`, `summary`, `source_name`, `source_url`, `category`, `tags`, `amount_inr`, `borderline`, `borderline_reason`, `duplicate_count`, `other_sources`, `event_id`.
- `record_copies`: every article merged into a record.

The CSV and XLSX have the same columns as `records`.

## Assumptions

- "AI policy activity" means a state government action on AI: policy, money, MoUs, centres, training, services or rules. Company news counts only when a state government is a party.
- A story about a city is about its state.
- A national story that names a state is kept for that state, and flagged if it looks central.
- The 12-month window runs back from the run date.

## Known holes

1. 422 of 424 records link to a Google News redirect, not the outlet's own URL. The links open in a browser. The outlet name is stored.
2. 422 records use the headline as the summary. Google's descriptions only repeat the title, and the pipeline does not fetch article pages.
3. A multi-state story keeps one state. When the same URL comes back from several state searches, it is one article, so it is merged, but the record keeps only one state. 4 groups were like this. The biggest is a PIB round-up of regional AI conferences, found under 4 state searches, that became one Uttar Pradesh record.
4. The stage rule can split one event into two rows, as in the non-merge example.
5. The PIB English feed redirects to the Hindi feed and has no dates. Most PIB records come from the Google search on pib.gov.in instead.
6. Newspaper feeds only hold their latest items.
7. State detection and the taxonomy are keyword rules. They miss stories that name only a minister or a scheme.
8. 61 records fall into "other". They are flagged borderline for a person to check.
9. Google News results depend on Google's ranking, so a rerun on another day returns a different set.

## Next steps

1. Resolve Google links by opening each article once, then take a real summary from the page.
2. Add state IT department press pages as direct adapters.
3. Store every state named in a multi-state story, and loosen the stage rule for "plans".
4. Label 100 records by hand to measure the relevance filter and the taxonomy.
5. Run daily and append new records instead of rebuilding.
