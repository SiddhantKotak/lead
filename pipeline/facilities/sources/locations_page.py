"""
Own-site locations-page source (fallback tier).

Pure core: `extract_facilities(text)` finds 'City, ST' mentions, looks at the
surrounding text to classify the facility type, and DROPS anything that isn't a
shipping/operating facility (stores, bare cities). Network scraping wraps this.
"""
from __future__ import annotations

import re

from ..models import FacilityHit
from ..relevance import classify, HARD_EXCLUDE, FUTURE_SIGNALS
from ..geo import US_STATES, _clean_city

# Page-level signals: is this page a facilities page, a store locator, or neither?
STORE_PAGE_SIGNALS = ["store locator", "store finder", "find a store", "find a retail",
                      "retail locations", "our stores", "shop in store", "store-locator",
                      "store-finder", "find-a-store"]
FACILITY_PAGE_SIGNALS = ["facilit", "manufactur", "distribution", "our-network",
                         "our network", "plants", "operations", "warehouse",
                         "where we make", "supply chain", "our-facilities"]

# 'City, ST' — 1-3 capitalized words then a 2-letter token (validated against states).
_CITY_STATE_RE = re.compile(
    r"\b([A-Z][a-zA-Z.\-]+(?:\s+[A-Z][a-zA-Z.\-]+){0,2}),\s*([A-Z]{2})\b")

WINDOW_BEFORE = 70
WINDOW_AFTER = 25


def extract_facilities(text: str) -> list[FacilityHit]:
    """Extract shipping-facility hits from free text; drop stores / bare cities."""
    hits = []
    prev_end = 0
    for m in _CITY_STATE_RE.finditer(text or ""):
        state = m.group(2)
        if state not in US_STATES:
            prev_end = m.end()
            continue
        # Bound the context window so it can't bleed into a previous facility's
        # type word (which would misclassify e.g. a store as a co-packer).
        start = max(m.start() - WINDOW_BEFORE, prev_end)
        window = text[start: m.end() + WINDOW_AFTER]
        prev_end = m.end()
        ftype = classify(window)
        if ftype is None:
            continue   # no facility signal, or it's a store -> drop, don't guess
        city = _clean_city(m.group(1).strip())
        if city:
            hits.append(FacilityHit(city=city, state=state, type=ftype,
                                    source="locations", context=window.strip()))
    return hits


def page_kind(url: str, text: str) -> str:
    """Classify a page as 'stores', 'facilities', or 'unknown'. Store signals win
    (a store locator that merely mentions 'warehouse' is still a store locator)."""
    hay = (str(url) + " " + (text or "")[:1500]).lower()
    if any(s in hay for s in STORE_PAGE_SIGNALS):
        return "stores"
    if any(s in hay for s in FACILITY_PAGE_SIGNALS):
        return "facilities"
    return "unknown"


def extract_facilities_page(text: str) -> list[FacilityHit]:
    """For a page already known to be ABOUT facilities: accept City, ST as a
    facility (type from per-line context if present, else 'Unknown'), but still
    DROP any line whose window names a retail store."""
    hits = []
    prev_end = 0
    for m in _CITY_STATE_RE.finditer(text or ""):
        state = m.group(2)
        if state not in US_STATES:
            prev_end = m.end()
            continue
        start = max(m.start() - WINDOW_BEFORE, prev_end)
        window = text[start: m.end() + WINDOW_AFTER]
        prev_end = m.end()
        w = " " + window.lower() + " "
        if any(x in w for x in FUTURE_SIGNALS):
            continue              # planned/future site -> not operating yet
        ftype = classify(window)
        if ftype is None:
            if any(x in w for x in HARD_EXCLUDE):
                continue          # a store on a facilities page -> still drop
            ftype = "Unknown"      # bare city on a facilities page -> accept
        city = _clean_city(m.group(1).strip())
        if city:
            hits.append(FacilityHit(city=city, state=state, type=ftype,
                                    source="locations", context=window.strip()))
    return hits
