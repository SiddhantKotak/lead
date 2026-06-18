# Facilities Engine — Design Spec

**Date:** 2026-06-18
**Status:** Approved (brainstorming) → ready for implementation plan
**Context:** Freight lead-gen pipeline. Replaces the current `facilities.py` scraper,
which returned shipping facilities for only 3 of 10 trial companies and risks
surfacing retail stores. Facilities is the field the client (Mike) called his
weakest and most important to fix.

## Goal

A fully automated, repeatable engine that, given a company, returns its **shipping/
operating facilities** (distribution centers, warehouses, plants, co-packers) by
**city and state with a facility type** — and **never** retail stores, corporate
offices, or guessed data. Built production-grade (thousands of companies) and
validated/tightened on the 10 trial companies.

## Non-goals

- Retail store locations, sales offices, or pure HQ offices (HQ only if it is also
  a distribution/operating site).
- Carrier/broker facilities (we profile shippers, not the carriers that move freight).
- Paid sources for now. Google Places is stubbed with a hook but disabled.
- Street addresses — output is city/state/type (matches Mike's sheet column).

## Governing rules

1. **No wrong data, no stores.** A location is included only if a facility-type
   signal classifies it as DC/Warehouse/Plant/Co-packer/Fulfillment/Cold-storage.
   Anything matching the hard-exclude list, or with no facility signal at all, is
   dropped — not guessed.
2. **Flag, don't fill.** If no qualifying facility is found, the cell is blank and
   the `Source / How Verified` column records which sources were tried.
3. **Source isolation.** A failing source (blocked site, no 10-K, unknown ATS)
   degrades to the others and is logged as a flag; it never crashes the row.

## Architecture — tiered union (Approach C)

Per company:
1. Run **SEC 10-K** + **ATS job-mining** in parallel (the two high-signal sources).
2. **Merge + dedup** their hits. If ≥1 qualifying facility → done.
3. Else fall back to the **filtered locations-page** scraper.
4. Still empty → flag.

### Package layout (`pipeline/facilities/`)

```
engine.py            # orchestrates the tiered union; entry point get_facilities()
models.py            # FacilityHit / Facility / FacilityResult
relevance.py         # classify(text)->type|None ; is_operating_role(title)->bool
aggregate.py         # normalize -> dedup(city,state) -> type -> confidence
sources/
  sec_edgar.py       # company -> CIK -> latest 10-K -> Item 2 Properties -> hits
  ats_jobs.py        # detect ATS -> jobs API -> operating-role postings -> hits
  locations_page.py  # own-site locations scraper (fallback) + relevance filter
  google_places.py   # STUB, disabled (hook for future paid tier)
```

Each source module exposes one function returning `list[FacilityHit]` and owns its
own error handling (returns `[]` on failure, never raises to the engine).

## Data model (`models.py`)

```python
@dataclass
class FacilityHit:
    city: str
    state: str            # 2-letter
    type: str             # raw type guess (Plant/DC/Warehouse/Co-packer/...)
    source: str           # "sec" | "ats" | "locations"
    context: str = ""     # surrounding text for audit

@dataclass
class Facility:
    city: str
    state: str
    type: str             # resolved canonical type
    sources: list         # e.g. ["sec","ats"]
    confidence: str        # "High" | "Medium"

@dataclass
class FacilityResult:
    facilities: list      # list[Facility]
    sources_used: list    # which sources ran
    flags: list           # failures / "none found"
```

## Relevance filter (`relevance.py`) — the "no stores" guarantee

`classify(text) -> type | None`:
- **Include → canonical type:**
  - `distribution`, `distribution center`, `DC`, `fulfillment` → `DC`
  - `warehouse` → `Warehouse`
  - `manufacturing`, `plant`, `factory`, `production` → `Plant`
  - `co-pack`, `copack`, `co-packer` → `Co-packer`
  - `cold storage` → `Cold Storage`; `cross-dock` → `Cross-dock`
- **Hard-exclude (return None, drop the row):** `store`, `retail`, `boutique`,
  `outlet`, `showroom`, `kiosk`, `shop`, `mall`, `storefront`, `sales office`,
  and corporate-office terms unless a distribution term co-occurs.
- **No signal → None.** A bare "City, ST" with no facility context is dropped.

`is_operating_role(title) -> bool` (for ATS job filtering):
- **Keep:** warehouse, distribution, operations, manufacturing, production,
  logistics, supply chain, plant, forklift, material handler, DC.
- **Drop:** retail, sales associate, cashier, stylist, beauty advisor, store,
  corporate, marketing, HR, finance, software/engineer (non-plant).

## Sources

### `sec_edgar.py` (authoritative, public companies)
- Map company name → CIK via EDGAR (`company_tickers.json` and/or full-text search).
- Pull latest 10-K via `https://data.sec.gov/submissions/CIK##########.json`.
- Fetch the 10-K document, locate the **Item 2. Properties** section.
- Extract `City, ST` patterns with facility-type context; build `FacilityHit(source="sec")`.
- Requires a descriptive `User-Agent` per SEC fair-access policy. Throttle to SEC limits.
- Private companies (no CIK / no 10-K) → returns `[]` cleanly.

### `ats_jobs.py` (operating cities via job postings — Mike's method)
- Detect ATS from the careers page or known endpoints.
- Structured endpoints where available:
  - Greenhouse: `boards-api.greenhouse.io/v1/boards/{token}/jobs?content=true`
  - Lever: `api.lever.co/v0/postings/{company}?mode=json`
  - Workday: `{tenant}.wd{N}.myworkdayjobs.com/wday/cxs/{tenant}/{site}/jobs` (POST)
  - iCIMS / SmartRecruiters / Ashby / Workable / ADP: respective public endpoints
- Pull postings, keep those where `is_operating_role(title)` is true, extract the
  posting's city/state → `FacilityHit(source="ats")`.
- Unknown/blocked ATS → returns `[]` (engine falls back).

### `locations_page.py` (fallback)
- The current scraper logic (render-aware, link discovery) **plus** the relevance
  filter: every extracted location must pass `classify()` or it is dropped.
- This is what prevents the store-flooding failure mode on retail sites.

### `google_places.py` (stub)
- Defined interface, raises/returns `[]` while disabled. Documented hook so the
  paid tier can be enabled later without touching the engine.

## Aggregation (`aggregate.py`)

1. **Normalize** — city title-cased; state → 2-letter; type canonical; reuse the
   existing street-noise cleaning (`Mattox Road Riverside` → `Riverside`).
2. **Dedup** by `(city.lower(), state)`; merge `sources` lists.
3. **Type resolution** — most specific wins (Plant > DC > Warehouse > Cold Storage
   > Cross-dock > Unknown); SEC's type wins ties.
4. **Confidence:**
   - **High** — present in SEC 10-K, OR confirmed by ≥2 independent sources.
   - **Medium** — single non-SEC source.

## Output & integration

- Sheet cell `Facility Locations (City, ST, type)`:
  `Omaha, NE (Plant) | Memphis, TN (DC) | ...`
- Per-facility source + confidence go into `Source / How Verified`:
  `Facilities: Omaha NE (Plant) [sec+ats, High]; Memphis TN (DC) [ats, Medium]`.
- Empty → blank cell + flag listing sources tried.
- `run.py` swaps `scrape_facilities()` for `facilities.engine.get_facilities(company, base_url)`
  — same return shape, drop-in. Other stages (resolve, phones, contacts, scorecard)
  untouched.

## Testing

- **Unit (`relevance.py`):**
  - `classify("distribution center, Columbus OH")` → `DC`
  - `classify("Boscov's store, Wilmington DE")` → `None`
  - `is_operating_role("Warehouse Supervisor")` → `True`
  - `is_operating_role("Beauty Advisor")` → `False`
- **Per-source:** SEC extractor on a known 10-K (e.g. Conagra); ATS parser on a
  known Greenhouse/Workday board.
- **Aggregation:** dedup + confidence on synthetic multi-source hits.
- **Integration (the 10):** run the engine on all 10; assert **zero** hard-exclude
  keywords appear in any output, public cos return SEC facilities, Boscov's yields
  its DC (not 40 stores) or an honest flag.

## Validation criteria (definition of done)

- Engine runs on the 10 with no crashes; each row either has qualifying facilities
  or a flag naming the sources tried.
- No retail store, boutique, or pure-office location appears in any output.
- Public companies surface ≥1 SEC-confirmed facility where their 10-K lists one.
- Drop-in replacement: existing `run.py` pipeline produces the final sheet unchanged
  except for richer/cleaner facility data.
