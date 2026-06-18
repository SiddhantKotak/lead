# Freight Lead-Gen Project — Complete Reference

> One document covering **everything** built in this project so far: the origin,
> the client's requirements, every module, every key, every deliverable, every
> bug we found and fixed, the design decisions, how to run it, and what's left.
> Read top to bottom and you'll understand the whole thing.

Last updated: 2026-06-18 · Working directory: `/home/jitendra/Desktop/lead`
Test status: **102 tests passing** · ~2,300 lines of Python across 35 files.

---

## TABLE OF CONTENTS

1. [TL;DR — what this project is](#1-tldr)
2. [The origin story (the freelance context)](#2-origin)
3. [The client's requirements (Mike), in full](#3-requirements)
4. [The big picture: two systems](#4-big-picture)
5. [System A — the Contact Enrichment Pipeline](#5-contact-pipeline)
6. [System B — the Facilities Engine](#6-facilities-engine)
7. [API keys & their real-world limits](#7-keys)
8. [The deliverables](#8-deliverables)
9. [The 10 trial companies — final results](#9-results)
10. [Every bug we found and fixed](#10-bugs)
11. [Data-quality philosophy ("no wrong data")](#11-philosophy)
12. [File-by-file reference](#12-files)
13. [How to run everything](#13-run)
14. [The test suite](#14-tests)
15. [Chronological journey (how we got here)](#15-journey)
16. [Known gaps & next steps](#16-gaps)
17. [Glossary](#17-glossary)

---

<a name="1-tldr"></a>
## 1. TL;DR — what this project is

A freelancer (**Siddhant**, the persona we're acting as) won a **$50 fixed-price
trial** from a client (**Michael "Mike" Seiverling**) who runs a B2B lead-generation
service for the **freight & logistics industry**. The trial: take a list of 10
companies and, for each, produce **sales-ready lead data** — facility locations,
company info, and the right **transportation/logistics decision-maker** with a
**verified** email and phone. The real prize is an ongoing project doing this for
**thousands** of companies, so Mike cares about the **method**, not just the 10 rows.

We built two things:
- **A contact-enrichment pipeline** — turns a company list into scored, verified
  contacts (LinkedIn discovery → a transparent scorecard → email find + validate).
- **A facilities engine** — finds each company's **shipping facilities** (DCs,
  warehouses, plants) from authoritative sources, with a hard rule: **never emit
  retail stores or guessed data.**

The guiding principle throughout, set by Mike and reinforced by the user:
**accuracy over volume — a blank or a flag beats a confident wrong answer.**

---

<a name="2-origin"></a>
## 2. The origin story (the freelance context)

This started as an Upwork-style conversation (pasted in by the user). The arc:

1. **Siddhant's proposal** opened with the keyword "Freight" (Mike required that to
   prove applicants read the post) and pitched an automation pipeline integrating
   Apollo + Findymail with strict validation.
2. **Mike replied** offering a **small paid trial** ($50, fixed price) that mirrors
   the real work on 10 companies — explicitly to evaluate **method over output**.
3. They agreed on **$50**, Mike funded the contract and sent **`Test.xlsx`** (10
   companies, blank columns to fill).
4. **Mike then sent a long, detailed message** laying out his *exact existing
   process* (Clay → Apify → scorecard → Clay enrichment) and where he needs it
   **better** (facilities and phones). This reframed the trial: he wants someone
   who can rebuild his weak spots, especially **facility research**.

The user (operating as Siddhant) then asked us to: understand it, design the
pipeline, fill the 10, and build the code — in that order.

---

<a name="3-requirements"></a>
## 3. The client's requirements (Mike), in full

### 3.1 Per-company data wanted
- **Facility locations** — shipping/operating facilities (distribution centers,
  warehouses, manufacturing/co-packing plants) by **city and state**. Mike wants
  the **shippers** (companies that ship product), **not** carriers/brokers. And
  explicitly **not retail stores**.
- **Short description** of what the company does.
- **Company website.**
- **Corporate (HQ) phone** — a **local** number, **NOT an 800-type toll-free**
  number (those are customer-service dead ends; a local line lets him call the
  office and ask if the person still works there).

### 3.2 The contact (one per company)
- Full name, Title, Email, Phone.
- Target the **transportation/logistics decision-maker** — the person who controls
  freight. Target titles:
  - Transportation Manager · Director of Transportation · Logistics Manager ·
    Director of Logistics · Traffic Manager · Senior Transportation Manager ·
    Senior Logistics Manager · Logistics Sourcing Manager · Logistics Procurement
    Manager · Transportation Procurement Manager · Transportation Sourcing Manager
- **"One right contact beats five maybes."** Not general supply-chain/warehouse/
  procurement unless they directly control freight.

### 3.3 The scorecard (Mike's crown jewel)
Mike's biggest concern is **data decay** — people who left/retired but still show up
in Apollo/Zoom and on LinkedIn. His defense is a **scorecard** that scores each
person on whether they're **genuinely current and active**:
1. **Profile photo** — yes/no.
2. **Activity recency** — more recent = higher (last month > 3 months > 6 months…).
3. **Connection count** — more = better; a very low count is a red flag.
4. **Role keywords** — freight terms ("truckload," "negotiate freight rates," "in
   charge of transportation," "logistics") in the person's *current* role.

**The non-negotiable:** every contact must come out with a **score AND a clear,
written reason**. No black box. Mike must be able to see *why* Bill ranked high,
Fred medium, Tillie low. Example banding: 6+ = High, 3–5 = Medium, ≤2 = Low.

### 3.4 Where Mike needs it BETTER
- **Facilities** — his current method is unreliable. He wants the company's **own
  website** scraped: locations/facilities pages + **careers pages** (job listings
  for ops/manufacturing/warehouse roles reveal the cities they operate/ship from).
  The hard part: every careers page is different → needs a dynamic, fully automated
  approach that works across all of them. **This is what he struggles with most.**
- **Phones** — enriched phones are usually wrong. Scrape the **corporate number from
  the website**; **no 800 numbers**, local only.
- **Emails** — already fine: enrich, then validate via NeverBounce. Leave as-is.

### 3.5 Mike's 6 method questions (the real evaluation)
1. How would you run this against thousands of companies — automated vs. manual,
   where it breaks at volume?
2. How do you find the RIGHT person when titles vary? Automated vs. human?
3. Can you automate the LinkedIn scorecard, and what would you build it in?
4. Phone numbers — how do you know a number is actually right?
5. How do you handle sources that resist automated access?
6. When it breaks (a site/API changes), are you available to maintain it?

These six are answered in `METHOD_WRITEUP.md`.

---

<a name="4-big-picture"></a>
## 4. The big picture: two systems

```
                    ┌──────────────────────────────────────────┐
   company list ───▶│           pipeline/run.py                │───▶ Test_output.xlsx
   (Test.xlsx)      │      (the orchestrator, per company)     │     → Test_FINAL.xlsx
                    └──────────────────────────────────────────┘
                          │                         │
        ┌─────────────────┘                         └──────────────────┐
        ▼                                                                ▼
  SYSTEM A: Contacts                                          SYSTEM B: Facilities
  resolve website                                             tiered-union engine
  → scrape description                                        SEC 10-K + job-mining
  → scrape corporate phone (local only)                       → locations fallback
  → LinkedIn discovery (Apify/harvestapi)                     → "no stores" filter
  → SCORECARD (score + reason)                                → dedup + confidence
  → email find (harvestapi/Hunter)                            → flag if none found
  → email validate (ZeroBounce)
```

Both systems share the **flag-don't-guess** rule and write into the same sheet
columns. The orchestrator (`run.py`) calls each stage per company and records a
`Source / How Verified` note for every field.

---

<a name="5-contact-pipeline"></a>
## 5. System A — the Contact Enrichment Pipeline

Located in `pipeline/` (the top-level modules). Stage by stage:

### 5.1 `resolve.py` — company → verified website
- Given a company name, generates candidate domains (a seed map for the known 10 +
  slug variants) and **verifies each is live and actually the company** (the
  company's name tokens must appear on the page).
- Rejects **domain-parking / "for sale" pages** (this caught a bogus
  `bathandbodyworks.net` parking page).
- Falls back to a **real browser render** when a site blocks the plain HTTP client
  (4 of the 10 sites — Conagra, Diamond Pet, Premium Waters, Lipton — hung a plain
  client; the browser fallback resolved them).
- Returns blank + flag if it can't verify (never assumes).

### 5.2 `company_info.py` — short description
- Pulls the description from the company site's `<meta name="description">` /
  `og:description`, falling back to the first substantial paragraph.
- **Rejects junk** — bot-challenge/Cloudflare interstitials ("This website uses a
  security service…") are flagged, not stored (this bug actually appeared for
  Conagra and was fixed).

### 5.3 `phones.py` — corporate phone, LOCAL only (Mike's rule)
- The naive first version grabbed the first phone-shaped string on a page, which
  produced **wrong numbers** (an Arizona number for NY-based 1-800-Flowers, a
  **Quebec** number for Bath & Body Works). That's exactly the confident-wrong-
  answer Mike rejects.
- Rebuilt to be **conservative**: only accept a number with a real signal — a
  `tel:` link, or a number next to a corporate-phone label ("headquarters,"
  "main," "corporate," "phone"). Reject numbers near "fax/customer/store."
- **Rejects all toll-free** area codes (800/888/877/866/855/844/833/822).
- If nothing clears the bar → **blank + a flag** listing what was seen.
- Renders JS contact pages as a fallback.
- Result: 1-800-Flowers came back with its **real HQ line (516) 237-6000**; several
  others honestly flagged "only toll-free published — no local line," which is the
  truth for those big corporations.

### 5.4 `scorecard.py` — THE CORE (Mike's crown jewel)
- **Pure logic, no network, fully tested.** Implements Mike's 4 signals with tunable
  weights in one place:
  - photo: +1
  - activity recency: ≤1mo +3, ≤3mo +2, ≤6mo +1, else 0
  - connections: 500+ → +2, 100–499 → +1, <100 → 0 + a "possibly stale/fake" flag
  - freight keywords in current role: +2
- Bands: **High ≥6, Medium 3–5, Low ≤2** (tunable).
- **Every contact emits `score`, `band`, and a one-line `reason`** — the
  non-negotiable. Example output we verified against Mike's own example:
  ```
  Bill Jones   -> High (8): photo ✓; active 14d ago; 900+ conn; role matches freight terms (...)
  Fred Smith   -> Medium (5): photo ✓; active 120d ago; 300 conn; role matches freight terms ("logistics")
  Tillie Jones -> Low (2): no photo; activity unknown; 40 conn  ⚠ no profile photo; very low connections (possibly stale/fake)
  ```
- **Activity-recency is now collected** (`pipeline/activity.py`): the harvestapi
  **posts actor** scrapes the chosen contact's recent posts; the most-recent post
  date → `days_since_activity` → the 4th signal. This unlocks the full
  **High/Medium/Low** spread (a recently-active contact with photo + 500+
  connections + freight keywords reaches High = 8). It immediately proved its
  worth: Conagra's top contact scored Medium because he was *"last active 594d ago
  (stale)"* despite 949 connections — exactly the decayed-profile catch Mike wants.
  To conserve the posts actor's free run budget, activity is scraped for the **top
  contact per company** (production scrapes top-N).

### 5.5 `enrich.py` — LinkedIn discovery + email
- **Discovery via Apify `harvestapi/linkedin-profile-search`**: searches by company
  + the 11 target titles, returns rich profiles (photo, connectionsCount, role
  text, **and an email with catch-all/quality**) in one call.
- **Token-based title matching** (`_title_matches`): a freight *function* word
  (transportation/logistics/traffic/freight/distribution) + a leadership *role*
  word (manager/director/head/sourcing/procurement…), minus off-target functions
  (sales/tech/safety/packaging). This is why it catches "Director of **Global**
  Logistics" and "EMEA Logistics Manager" while excluding "SHEQ Manager" and "Sales
  Manager." Exact-phrase matching was tried first and was too rigid.
- **US filter** by the profile's own `countryCode` (the actor's location filter
  needed IDs and silently returned nothing for plain strings — a real gotcha).
- **Email**: prefer harvestapi's returned email; fall back to **Hunter**
  email-finder. Key lesson discovered live: **email domain ≠ website domain** —
  Conagra's site is `conagrabrands.com` but emails are `@conagra.com`; Hunter only
  found them after switching domains.
- **Validation via ZeroBounce** (`validate_email_zerobounce`) — returns
  valid/invalid/catch-all; we withhold emails that fail (Axalta's failed → withheld).

### 5.6 `apify_client.py` — thin Apify REST helper
- `run_actor(actor, payload)` → runs an Apify actor synchronously, returns dataset
  items. Returns `[]` on any error (never raises).

### 5.7 `web.py` — shared fetch helpers
- `fetch_static(url)` — plain httpx GET (10s timeout).
- `fetch_rendered(url)` — headless Chromium (Playwright) for JS-heavy pages, with a
  **bounded "settle" wait** (`domcontentloaded`, then try networkidle ≤6s) so late
  JS content loads without hanging forever. This balance was tuned after a version
  that hung 90s+ per page and another that missed JS-injected content.

### 5.8 `run.py` — the orchestrator
- Reads companies from the xlsx, and for each runs: resolve → description → phone →
  facilities (System B) → contacts+scorecard → email find+validate → writes a row.
- Maintains a **global ZeroBounce credit budget** (only ~5 free credits, so it
  spends them on the best contacts and flags the rest).
- Writes **incrementally** (saves after each company) so a long run is recoverable.
- Output columns match `Test.xlsx` exactly, plus a `Source / How Verified` and
  `Confidence Level` column.

---

<a name="6-facilities-engine"></a>
## 6. System B — the Facilities Engine

This is the part Mike called weakest, so we **redesigned it from scratch** via a
formal brainstorming → spec → TDD process. Spec lives at
`docs/superpowers/specs/2026-06-18-facilities-engine-design.md`.

### 6.1 The core problem
Facilities has **two** tangled problems:
1. **Coverage** — careers pages behind JS job boards; some sites block scrapers.
2. **Relevance** — a retail company's "locations" page lists hundreds of **stores**,
   but Mike wants **shipping facilities** (DCs/warehouses/plants), explicitly NOT
   stores. Scraping "locations" naively gives *wrong data by definition*.

### 6.2 The architecture: tiered union (chosen via brainstorming)
Per company:
1. **Tier 1 (high-signal), run in parallel:**
   - **SEC 10-K "Properties" section** — public companies legally list their
     plants/DCs by location. Authoritative.
   - **Job-mining** — structured ATS APIs (Greenhouse/Lever/**Workday**), else a
     **rendered-careers fallback** for custom sites.
2. **Merge + dedup.** If ≥1 facility → done.
3. **Tier 2 (fallback):** the company's own **locations page** (filtered).
4. Still empty → **flag** (never guess).

### 6.3 The modules (`pipeline/facilities/`)
- **`models.py`** — `FacilityHit` (one raw mention + its source + the text
  `context` it came from), `Facility` (deduped, classified, confidence + sources),
  `FacilityResult` (facilities + sources_used + flags).
- **`relevance.py`** — the **"no stores" guarantee**:
  - `classify(text)` → canonical type (DC/Warehouse/Plant/Co-packer/Cold Storage/
    Cross-dock) or **None** to drop. Hard-excludes store/retail/boutique/outlet/
    showroom/etc. **Drops future/planned/greenfield sites.** No facility signal →
    None (never guess a bare city).
  - `is_operating_role(title)` → True for warehouse/distribution/plant/ops roles,
    False for retail/**sales**/corporate/software roles.
- **`geo.py`** — `parse_city_state(text)` handles "City, ST" and full state names
  ("Omaha, Nebraska"), strips street prefixes ("123 Mattox Road, Riverside, MO" →
  Riverside) and tenure/heading words ("Leased Prattville" → Prattville,
  "Locations Front Royal" → Front Royal).
- **`aggregate.py`** — normalize → dedup by (city, state) → resolve type
  (most-specific wins; SEC wins ties) → **confidence**: High if SEC-confirmed OR
  ≥2 independent sources, else Medium.
- **`sources/sec_edgar.py`** — `extract_properties_section(text)` finds the Item 2
  Properties **body** (skips the table-of-contents — a real bug we hit), and
  `parse_properties(text)` extracts facilities (handles full state names, **rejects
  state-name-as-city** to avoid misreading state lists like "Arkansas, California").
- **`sources/ats_jobs.py`** — `postings_to_hits(postings)` filters to operating
  roles and parses locations (the pure core shared by all ATS adapters).
- **`sources/workday.py`** — `parse_workday_url` (tenant/site from a Workday URL) +
  `normalize_postings` (Workday's `locationsText` → common shape). Workday is what
  most large CPG/retail shippers use.
- **`sources/adp.py`** — ADP Workforce Now: `extract_adp_cid` (the UUID cid, even
  after ADP's stale-link "career center moved" redirect) + `parse_adp_requisitions`
  (ADP's `jobRequisitions` → common shape, expanding multi-location postings). This
  is what recovered Premium Waters (5 real facilities from its job postings).
- **`sources/careers_render.py`** — for **custom/non-ATS careers pages** (the user's
  explicit requirement): `extract_careers_locations(text)` pulls facility cities
  from rendered job listings (operating-role context only), and
  `needs_interaction(text, n)` **flags pages that hide jobs behind search/
  pagination/scroll** so we flag-for-review instead of guessing.
- **`sources/locations_page.py`** — the fallback. `page_kind(url, text)` decides if
  a page is a **facilities page** (trust its cities), a **store locator** (skip
  entirely), or unknown (strict per-line classify). `extract_facilities` (strict)
  and `extract_facilities_page` (page-trusted, still drops stores + future sites).
- **`fetchers.py`** — the **network adapters** that glue the pure parsers to the
  web: resolve CIK via SEC EDGAR, pull the latest 10-K, hit Greenhouse/Lever/
  Workday APIs, render careers/locations pages. Each returns `(hits, flags)` and
  **never raises** — a failed source degrades to the others.
- **`engine.py`** — `get_facilities(company, base_url)` orchestrates the tiered
  union. Source fetchers are **injectable** (default to the real ones) so the
  orchestration is unit-tested without network.

### 6.4 Why every piece is isolated
Each source is one module with one job, returning a list of `FacilityHit`, owning
its own errors. A Workday markup change touches only the Workday adapter. The
flag-don't-guess rule means a broken scraper produces **visible blanks**, not
silent wrong data.

---

<a name="7-keys"></a>
## 7. API keys & their real-world limits

Stored in `.env` (gitignored; template in `.env.example`). What we used and learned:

| Env var | Service | Used for | Real limit hit |
|---|---|---|---|
| `APIFY_TOKEN` | Apify | LinkedIn discovery (harvestapi) + facility job-mining | **harvestapi caps free Apify accounts at 10 lifetime runs** — exhausted on companies 1–5, fixed with a fresh account |
| `HUNTER_API_KEY` | Hunter | email finding (fallback) + verify | Free plan (~25–50/mo) |
| `ZEROBOUNCE_API_KEY` | ZeroBounce | email validation | **Only 5 free credits** — spent on the highest-value emails, rest flagged |
| `APIFY_USER_ID` | Apify | identifier | — |
| `CLAY_API_KEY` | Clay | (unused — we resolve websites without it) | — |

Key facts learned the hard way:
- The harvestapi actor needs a **one-time permission approval** in the Apify console
  per account.
- A **fresh Apify account** = fresh 10-run allowance, which is how companies 6–10
  got their contacts.
- **Facilities use NO keys** — SEC EDGAR, ATS APIs, and website scraping are all free.
- The cheap "by company name" Apify actor returned **Google-SERP-unverified junk**
  (exactly the decayed data the scorecard exists to reject); harvestapi was the one
  that returned real, signal-rich profiles.

---

<a name="8-deliverables"></a>
## 8. The deliverables

| File | What it is |
|---|---|
| **`Test_FINAL.xlsx`** | The deliverable sheet. 10 companies, color-coded by status (Verified / caveat / gap / blocked), facilities + contacts + emails + phones, with a per-cell `Source / How Verified` note. |
| **`Test_output.xlsx`** | Raw pipeline output (pre-finalization). |
| **`METHOD_WRITEUP.md`** | The write-up Mike asked for — answers his 6 method questions, grounded in what the pipeline actually did. |
| **`DELIVERY_NOTE.md`** | The honest cover summary to send with the sheet. |
| **`PIPELINE_ARCHITECTURE.md`** | The original architecture doc (stage diagram, automated-vs-manual table, scorecard design). |
| **`deliverable_audit.ipynb`** | A Jupyter notebook that loads `Test_FINAL.xlsx` into a DataFrame and **audits every row against Mike's requirements** (title-match, email-validation status, "every blank flagged" rule). |
| **`docs/superpowers/specs/2026-06-18-facilities-engine-design.md`** | The approved design spec for the facilities engine. |
| **`finalize_sheet.py`** | Builds `Test_FINAL.xlsx` from the raw output + verified manual fixes + status colors. |
| **`update_facilities.py`** | Re-runs ONLY the facilities engine over the 10 and updates the facility column (contacts untouched). |

---

<a name="9-results"></a>
## 9. The 10 trial companies — final results

### 9.1 Contacts (9 of 10 found; 6 with ZeroBounce-valid emails)

| Company | Contact | Title | Email | Email status |
|---|---|---|---|---|
| 1-800-Flowers | Karyn Brandon | Sr Mgr, Enterprise Transportation | kbrandon@1800flowers.com | ✅ ZB valid |
| Axalta | Steve Pompizzi | Intl Logistics Mgr | *(withheld)* | ❌ failed validation |
| Bath & Body Works | Chris Holmes | Director of Logistics | *(none found)* | — |
| Boscov's | Missy Reichert | Transportation Manager | mreichert@boscovs.com | ✅ ZB valid |
| Chefs' Warehouse | Franco E. | Regional Transportation Mgr | franco@chefswarehouse.com | ⚠ catch-all/invalid |
| Conagra | Takirra Jones | Transportation Procurement Mgr | takirra.jones@conagra.com | ✅ ZB valid |
| Diamond Pet Foods | Jeff Schwartz | Director of Logistics | jschwartz@diamondpet.com | ✅ ZB valid |
| James Hardie | Brad Schliwa | Logistics Manager | brad.schliwa@jameshardie.com | ✅ ZB valid |
| Lipton Teas | *(none)* | — | — | genuine gap (UK-based) |
| Premium Waters | Craig Havel | Director of Logistics | craig.havel@premiumwaters.com | ⚠ catch-all |

### 9.2 Facilities (4 of 10, ALL verified against source text)

| Company | Facilities | Source |
|---|---|---|
| James Hardie | Mays Landing NJ, Prattville AL, Fontana CA (Plants) | SEC 10-K + careers |
| Axalta | Front Royal VA, High Point NC, Mt. Clemens MI (DC) | own locations page |
| Bath & Body Works | Columbus, OH (DC) | SEC ("distribution center… in Columbus, Ohio") |
| Chefs' Warehouse | Chicago, IL (DC) | SEC ("distribution center in Chicago, Illinois") |
| 6 others | flagged | honest gaps (see §16) |

### 9.3 Corporate phones
Mostly flagged "only toll-free published" (the truth for big corporations) — 1-800-
Flowers gave a real local HQ line (516) 237-6000. Contact direct/cell phones are
blank everywhere (LinkedIn exposes no phone numbers — a documented limitation).

---

<a name="10-bugs"></a>
## 10. Every bug we found and fixed

These matter because **each one was a potential "wrong data" leak**, and each was
caught (most by a test written first):

1. **Phone false positives** — naive scraper returned an Arizona number for NY-based
   1-800-Flowers and a Quebec number for BBW. Fixed: conservative `tel:`/label-only
   acceptance, else flag.
2. **Parking-page resolution** — BBW resolved to a `.net` domain-for-sale page.
   Fixed: parking-signal detection + prefer `.com` + render verification.
3. **Bot-blocked sites** — 4 sites hung the plain client. Fixed: browser fallback.
4. **Junk description** — Conagra's description captured a Cloudflare bot-challenge
   page. Fixed: junk-signal rejection.
5. **Rigid title matching** — exact-phrase matching missed "Director of Global
   Logistics." Fixed: token-based function+role matching.
6. **Apify location filter** — plain-string `locations` filter silently returned 0.
   Fixed: US filter on the profile's own countryCode.
7. **Email domain ≠ website domain** — Conagra emails are `@conagra.com` not
   `conagrabrands.com`. Fixed: corporate-domain fallback awareness.
8. **harvestapi 10-run free cap** — companies 6–10 returned empty. Diagnosed from
   the actor log; fixed with a fresh Apify account.
9. **Context-window bleed** (facilities) — a store's context window reached into the
   previous sentence's "co-packer," misclassifying it. Fixed: bound the window at
   the previous match / sentence boundary.
10. **State-list misparse** (SEC) — "Arkansas, California, Colorado" read as
    "Arkansas, CA." Fixed: reject any city token that is itself a state name.
11. **Table-of-contents match** (SEC) — the Properties regex matched the TOC entry,
    not the section body. Fixed: pick the LAST heading occurrence (the body).
12. **Tenure/heading prefixes** — "Leased Prattville", "Locations Front Royal".
    Fixed: strip noise prefixes in `_clean_city`.
13. **Axalta coverage regression** — the strict engine dropped Axalta's real
    facilities because its locations page lists cities under headings without
    per-line type words. Fixed: page-type awareness (`page_kind`) — trust a
    facilities page, skip a store locator.
14. **JS-homepage link discovery** — Axalta's location links are JS-injected; static
    scan missed them. Fixed: render the homepage when static finds no links.
15. **"Sales Operations" → office as facility** — a Chicago "Director Sales
    Operations" job put James Hardie's HQ in as a facility. Fixed: exclude "sales".
16. **Future/greenfield site** — James Hardie's Crystal City MO was a *planned*
    site listed as a current Plant. Fixed: drop future/planned/greenfield/proposed.

Bugs 15 and 16 were found by the **source-context audit** the user prompted ("have
we added wrong data?") — the strongest evidence that the `context` trail is the real
safeguard.

---

<a name="11-philosophy"></a>
## 11. Data-quality philosophy ("no wrong data")

This is the spine of the whole project:

- **Flag, don't guess.** Every blank in the deliverable carries a documented reason.
  The audit notebook checks this as a hard rule ("every blank flagged → PASS").
- **No stores.** The facilities engine structurally drops retail stores, boutiques,
  outlets, and pure offices.
- **No future sites.** Planned/greenfield/proposed facilities are excluded.
- **Verification over assertion.** Emails are validated (ZeroBounce); phones must
  carry a real signal; websites are verified by name-match; facilities trace to a
  `context` quote.
- **Auditability is the real guarantee.** Automated extraction will never be 100%.
  The defense is that **every facility records the exact source text it came from**,
  so a human can spot-check and turn each misclass into a new exclusion rule (which
  is exactly how "Sales Operations" and "future Greenfield" became rules).

---

<a name="12-files"></a>
## 12. File-by-file reference

```
lead/
├── .env                     # real API keys (gitignored)
├── .env.example             # template
├── .gitignore
├── requirements.txt         # httpx, bs4, lxml, selectolax, openpyxl, pandas,
│                            #   playwright, phonenumbers, python-dotenv
├── Test.xlsx                # INPUT: 10 companies, blank columns (from Mike)
├── Test_output.xlsx         # raw pipeline output
├── Test_FINAL.xlsx          # ★ THE DELIVERABLE (color-coded, audited)
├── PIPELINE_ARCHITECTURE.md # original architecture doc
├── METHOD_WRITEUP.md        # answers Mike's 6 questions
├── DELIVERY_NOTE.md         # cover summary for Mike
├── PROJECT_COMPLETE_REFERENCE.md  # ← THIS FILE
├── deliverable_audit.ipynb  # requirements-compliance audit notebook
├── finalize_sheet.py        # builds Test_FINAL from output + fixes + status
├── update_facilities.py     # re-runs facilities engine, updates facility column
├── docs/superpowers/specs/
│   └── 2026-06-18-facilities-engine-design.md   # approved design spec
├── pipeline/                # ── SYSTEM A: contact pipeline ──
│   ├── __init__.py
│   ├── web.py               # fetch_static / fetch_rendered (Playwright)
│   ├── resolve.py           # company → verified website
│   ├── company_info.py      # description (+ junk rejection)
│   ├── phones.py            # corporate phone, local-only, conservative
│   ├── scorecard.py         # ★ the scorecard (score + reason)
│   ├── activity.py          # activity-recency (posts actor → 4th signal)
│   ├── enrich.py            # LinkedIn discovery + title match + email + activity
│   ├── apify_client.py      # thin Apify REST helper
│   ├── run.py               # ★ the orchestrator
│   └── facilities/          # ── SYSTEM B: facilities engine ──
│       ├── __init__.py
│       ├── models.py        # FacilityHit / Facility / FacilityResult
│       ├── relevance.py     # ★ "no stores" classify + operating-role filter
│       ├── geo.py           # city/state parsing + cleaning
│       ├── aggregate.py     # dedup + type resolution + confidence
│       ├── engine.py        # ★ tiered-union orchestration
│       ├── fetchers.py      # real network adapters (SEC/ATS/render)
│       └── sources/
│           ├── __init__.py
│           ├── sec_edgar.py       # 10-K Properties parser
│           ├── ats_jobs.py        # structured ATS postings → hits
│           ├── workday.py         # Workday URL parse + normalize
│           ├── adp.py             # ADP Workforce Now cid + requisition parse
│           ├── careers_render.py  # rendered careers + needs-interaction flag
│           └── locations_page.py  # own-site fallback, page-type aware
└── tests/                   # ── 102 tests, all passing ──
    ├── test_relevance.py          (23)
    ├── test_activity.py           (6)
    ├── test_geo.py                (9)
    ├── test_aggregate.py          (8)
    ├── test_ats_jobs.py           (7)
    ├── test_workday.py            (7)
    ├── test_adp.py                (7)
    ├── test_careers_render.py     (9)
    ├── test_locations_page.py     (5)
    ├── test_locations_page_kind.py(8)
    ├── test_sec_edgar.py          (8)
    └── test_engine.py             (5)
```

---

<a name="13-run"></a>
## 13. How to run everything

```bash
cd /home/jitendra/Desktop/lead

# 0. (one-time) install deps + a headless browser
pip install -r requirements.txt
python -m playwright install chromium

# 1. set up keys
cp .env.example .env      # then paste real keys into .env

# 2. run the full pipeline on the 10 companies (contacts + facilities)
python -m pipeline.run Test.xlsx Test_output.xlsx

# 3. build the polished, color-coded deliverable
python finalize_sheet.py            # → Test_FINAL.xlsx

# 4. (re-)run ONLY the facilities engine and update the facility column
python update_facilities.py         # contacts untouched

# 5. run the test suite
python -m pytest tests/ -q          # 89 passing

# 6. audit the deliverable against Mike's requirements
jupyter nbconvert --to notebook --execute --inplace deliverable_audit.ipynb
#   (or open deliverable_audit.ipynb in Jupyter and run all cells)

# Try the facilities engine on a single company:
python -c "from pipeline.facilities.engine import get_facilities; \
           fr=get_facilities('James Hardie Building Products','https://www.jameshardie.com'); \
           [print(f'{x.city}, {x.state} ({x.type}) [{\"+\".join(x.sources)}, {x.confidence}]') for x in fr.facilities]"
```

---

<a name="14-tests"></a>
## 14. The test suite

Built with **strict TDD** (write the failing test → watch it fail → minimal code →
green → refactor). 102 tests, all pure-logic (no network — the parsers are tested on
fixtures; the orchestration uses injected stub sources). Highlights:

- `test_relevance.py` — the "no stores" guarantee: stores/boutiques/outlets dropped,
  future/greenfield dropped, sales roles excluded, operating roles kept.
- `test_geo.py` — city/state parsing incl. full state names, street + tenure +
  heading prefixes.
- `test_sec_edgar.py` — TOC-vs-body section extraction, state-list-not-cities guard.
- `test_careers_render.py` — rendered-careers extraction + needs-interaction flag.
- `test_locations_page_kind.py` — facilities-page vs store-locator classification.
- `test_engine.py` — tiered union: high-signal sources used, locations fallback only
  when empty, cross-source confidence, flags when nothing found.

---

<a name="15-journey"></a>
## 15. Chronological journey (how we got here)

1. **Understood** the freelance thread + `Test.xlsx` (10 companies, target columns).
2. **Drafted Mike's reply** + wrote `PIPELINE_ARCHITECTURE.md`.
3. **Built the scorecard** first (Mike's crown jewel) and verified it against his
   Bill/Fred/Tillie example.
4. **Built the no-key stages** (resolve, description, phone, facilities-v1) and ran
   them live on the 10 — caught and fixed phone/parking/bot/junk bugs.
5. **Wired the contact stages** with real keys (Apify harvestapi + Hunter +
   ZeroBounce); discovered the Google-SERP-junk actor problem and switched to
   harvestapi; built token-based title matching.
6. **Hit the harvestapi 10-run cap**, diagnosed it from the actor log, finished
   companies 6–10 with a **fresh Apify account**; validated emails with a fresh
   ZeroBounce key (5 valid).
7. **Built `Test_FINAL.xlsx`** + `METHOD_WRITEUP.md` + `DELIVERY_NOTE.md`.
8. **Built `deliverable_audit.ipynb`** to check the sheet against Mike's requirements.
9. **Recognized facilities were weakest** (3/10) → ran a full **brainstorming →
   spec → TDD** cycle to build the new **facilities engine** (tiered union, no
   stores).
10. **Added coverage** (Workday API, SEC TOC fix, page-type awareness, JS link
    discovery) — recovered Axalta, added BBW + Chefs.
11. **Audited for wrong data** (user asked "have we added wrong data?") → found and
    fixed 2 wrong James Hardie entries (a sales office + a future site).
12. **Wrote this reference file.**

---

<a name="16-gaps"></a>
## 16. Known gaps & next steps

**Honest current limitations:**
- *(Activity-recency — RESOLVED & APPLIED: `pipeline/activity.py` scrapes the posts
  actor for the chosen contact → the 4th scorecard signal. Run on a fresh Apify
  account across all 10 and **smart-merged into `Test_FINAL.xlsx`**: where the new
  top contact matched the validated one, activity was added and the ZB-valid email
  kept; where it differed but the existing email was ZB-validated, the validated
  contact was protected; otherwise the activity contact was swapped in (email
  flagged unvalidated). Headline result: **Axalta upgraded to High(8)** — Steve
  Pompizzi, active 5 days ago.)*
- **Facilities coverage** is 5/10 — correct but thin on:
  - **Conagra** — its 10-K lists only HQ + state counts (no plant cities); custom
    JS careers platform. Cities genuinely aren't public in scrapable form.
  - **1-800-Flowers, Boscov's, Diamond Pet, Lipton** — private/JS-gated; flagged.
  - *(Premium Waters — RESOLVED: ADP Workforce Now integration now recovers its 5
    facilities via the job-requisitions API.)*
- **Contact phones** (direct/cell) are blank — LinkedIn exposes none; needs a
  separate phone-append source.
- **ZeroBounce / Hunter free tiers** are tiny — production needs paid tiers.

**Recommended next steps (in order):**
1. ~~ADP careers integration~~ — **DONE** (recovered Premium Waters: 5 facilities).
2. ~~harvestapi posts actor → activity-recency~~ — **DONE** (`pipeline/activity.py`;
   full High/Med/Low scorecard spread; apply to the sheet on the next full run).
3. **Periodic context-audit QA loop** → turn each misclass into a new rule.
4. Decide production tooling/budget (Apify Starter ~$39 lifts the run cap; paid
   email verifier for volume) — roughly **$0.15–0.25 per company** in data costs.

**Not done (deliberately):** no git commits (left for the user); Google Places
source is a documented stub (no paid sources yet).

---

<a name="17-glossary"></a>
## 17. Glossary

- **Shipper** — a company that ships its own product (Mike's target). NOT a carrier
  or freight broker.
- **Scorecard** — Mike's method for scoring whether a LinkedIn contact is genuinely
  current/active (photo, activity, connections, role keywords) with a written reason.
- **Tiered union** — the facilities engine's strategy: run the two high-signal
  sources together, merge, fall back only if empty.
- **ATS** — Applicant Tracking System (Workday, Greenhouse, Lever, iCIMS, ADP). Where
  companies host job postings; their structured APIs reveal operating-site cities.
- **Catch-all domain** — an email domain that accepts any address, so a specific
  mailbox can't be SMTP-verified; we flag these.
- **needs-interaction** — a careers page that hides its listings behind search/
  pagination/scroll; we flag it for review rather than guess.
- **Confidence (facility)** — High if SEC-confirmed or ≥2 sources agree, else Medium.
- **flag-don't-guess** — the project's core rule: a blank with a reason beats a
  confident wrong answer.

---

*End of reference. If you read one section, read §11 (philosophy) and §10 (bugs) —
together they explain why this pipeline can be trusted: not because it's perfect,
but because it refuses to guess and records where every value came from.*
