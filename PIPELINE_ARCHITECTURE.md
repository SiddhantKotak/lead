# Freight Lead-Gen Pipeline — Architecture

**Goal:** company list in → scored, enriched, sales-ready sheet out. Fully repeatable across thousands of companies. Accuracy over volume; blank/flag beats a confident wrong answer.

---

## Data flow (stages)

```
[1] Ingest company list (CSV/XLSX)
        │
[2] Company resolution  ──► LinkedIn company URL + canonical website + HQ
        │                    (Clay; fallback: domain search)
        │
        ├───────────────────────────────────────────────┐
        │                                                 │
[3] CONTACT TRACK                              [4] COMPANY TRACK
    │                                              │
    Apify: scrape LinkedIn company               Website scrapers (own-site first):
    employees, filter to target titles            ├─ Facility locations
    │                                              │    • locations/facilities page
    Scorecard (the core)                          │    • careers page → job-post cities
    │  • photo y/n                                 │    • ATS-aware (Workday/Greenhouse/
    │  • activity recency                          │      iCIMS/Lever/custom)
    │  • connection count                          │    → normalize to City, ST, type
    │  • freight keywords in current role          ├─ Corporate phone
    │  → score + written reason + H/M/L            │    • contact/footer/locations
    │                                              │    • strip 800/888/877/866/855/844
    Select best contact(s) per company            │    • keep LOCAL only, else flag
    │                                              ├─ Company description (about page)
    Enrich selected only:                         └─ Website (canonical)
    │  • email (Apollo/Hunter/Findymail)
    │  • validate via NeverBounce
    │  • flag catch-all domains
    │
        └───────────────────────────────┬───────────────┘
                                         │
[5] Merge + output to sheet (one row per contact)
        + Source/How-Verified column per field
        + Confidence Level
```

---

## What's automated vs. manual

| Stage | Automated | Human-in-loop |
|---|---|---|
| Ingest / company resolution | ✅ full | spot-check ambiguous name→company matches |
| LinkedIn title scrape (Apify) | ✅ full | — |
| **Scorecard** | ✅ full (deterministic, explainable) | review borderline Medium scores |
| Facility scrape | ✅ for known ATS + locations pages | manual fallback for exotic custom sites (Mike's expected weak spot) |
| Corporate phone scrape | ✅ full | verify when only toll-free found |
| Email enrich + NeverBounce | ✅ full | decide on catch-all domains |
| Final QA | sampling | review all flagged rows |

**Where it breaks / slows at volume:** careers-page diversity (mitigated by ATS detection + fallback tiers), LinkedIn scraping rate limits / blocks (mitigated by Apify concurrency + retry/backoff), and contact-API credits (enrich only post-scorecard survivors to save cost).

---

## Scorecard design (deterministic + explainable)

Per contact, score 4 signals, sum, band:

| Signal | Scoring | Notes |
|---|---|---|
| Profile photo | has=+1, none=0 | none is a mild stale/fake flag |
| Activity recency | ≤1mo=+3, ≤3mo=+2, ≤6mo=+1, older/none=0 | strongest "still there" signal |
| Connections | 500+=+2, 100–499=+1, <100=0 + ⚠ | very low = possibly fake/stale |
| Freight keywords in current role | match=+2, none=0 | confirms handles freight, not just title |

**Banding (tunable):** High ≥6 · Medium 3–5 · Low ≤2.

**Hard rule:** every contact emits `score`, `band`, and a one-line `reason` string. No black box.

> Reason example: `High (7): photo ✓; active 2wk; 500+ conn; role text "manage truckload carriers & negotiate freight rates"`

---

## Output columns (matches Test.xlsx)

Company · Company Description · Website · Corporate Phone (local) · Facility Locations (City, ST, type) · Contact Name · Contact Title · Contact Email · Contact Direct Dial · Contact Cell · Source/How Verified · Confidence Level

---

## Proposed stack

- **Orchestration:** Python (or n8n/Clay-native if Mike prefers low-code). Python recommended for the custom scrapers.
- **LinkedIn:** Apify actors (company employees / profile detail).
- **Facility + phone scrapers:** Python + Playwright (renders JS-heavy careers pages) + ATS-specific adapters; `httpx` + selectolax for static pages.
- **Email:** Apollo/Hunter/Findymail API → NeverBounce API.
- **Storage/output:** XLSX/Google Sheets writer; per-field provenance retained.

---

## Open scoping questions for Mike

1. Whose API keys/accounts (his vs. ours) for Clay / Apify / Apollo / NeverBounce?
2. Low-code (Clay/n8n) vs. code-owned (Python repo) — affects maintainability + who can run it.
3. Maintenance SLA when a site/API changes (he asked).
