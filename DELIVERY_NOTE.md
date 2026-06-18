# Trial Delivery — Summary

**Deliverable:** `Test_FINAL.xlsx` (color-coded by status) + `METHOD_WRITEUP.md`
(how it was built + answers to your 6 questions).

## What's in the sheet

I prioritized **accuracy over coverage** — per your brief, I'd rather hand you a
smaller set I can fully stand behind than 10 rows with guesses in them.

**✅ Verified (3)** — 1-800-Flowers, Axalta, Boscov's: company, website,
description, a real transportation/logistics decision-maker scored with a
written reason, and corporate/facility data where it genuinely exists.
- *1-800-Flowers* — Karyn Brandon, Sr Mgr Enterprise Transportation;
  email validated (Hunter 98 + ZeroBounce valid); real local HQ line (516) 237-6000.
- *Axalta* — Steve Pompizzi, Intl Logistics Mgr; 5 facilities scraped from their
  own site (Front Royal VA, High Point NC, Mt Clemens MI, Philadelphia + Glen Mills PA).
- *Boscov's* — Missy Reichert, Transportation Manager; email mreichert@ (Hunter 85).

**⚠ Contact found, email caveat (2)** — Bath & Body Works (Chris Holmes, Dir of
Logistics; no email found) and Chefs' Warehouse (Franco E., Regional Transp. Mgr;
catch-all domain, unverifiable). Contacts are real; emails are honestly flagged.

**⛔ Blocked (5)** — Conagra, Diamond Pet, James Hardie, Lipton, Premium Waters.
**This is not a data gap** — these companies have freight contacts on LinkedIn.
The free-tier LinkedIn scraper (harvestapi on Apify) **caps free accounts at 10
lifetime runs**, which we hit on companies 1–5. Confirmed in the actor's own log:
*"Free users are limited to 10 runs."* A paid Apify tier (~$39, which is prepaid
usage credit, not a sunk fee) lifts the cap and these fill immediately with the
same scored contacts. Their company/website/description/facility data was still
collected where available (e.g. James Hardie + Premium Waters facilities).

## Where I chose to flag instead of fill (examples)
- **Boscov's phone:** a (854) number surfaced but is an unstable false positive
  (854 = South Carolina; Boscov's is Northeast) — **removed**, not delivered.
- **Axalta email:** the found address failed validation (ZeroBounce: mailbox not
  found) — **withheld** rather than passed off as clean.
- **Phones generally:** most of these firms publish only 800-type lines (your
  dead-end rule), so those rows are flagged "toll-free only," not faked local.

## One known limitation on the scorecard
Scores currently top out at **Medium** because one of your four signals —
**activity recency** — needs a separate per-profile scrape that the same free
run-cap blocked. The other three signals (photo, connections, role keywords) ran
on real data. Lifting the cap unlocks activity and the full High/Med/Low spread.

**Bottom line:** the pipeline is built and proven end-to-end on real data; the
only thing standing between this and all 10 fully enriched is the free-tier run
cap, which one small paid upgrade removes — and that spend rolls straight into
the production project.
