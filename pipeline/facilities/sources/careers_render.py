"""
Rendered-careers fallback for custom / non-ATS sites.

When a company isn't on a known ATS, we load its careers page in a real browser
(so JS-generated listings appear), then extract facility locations from the
rendered text the same way a human reading the page would. Job postings for
operating roles (warehouse/plant/distribution) reveal the cities a company ships
from. If the page hides its listings behind search/pagination/scroll and we can't
see them, we FLAG for review rather than guess.

Pure cores here (`extract_careers_locations`, `needs_interaction`) are unit-tested;
`scrape_rendered_careers` is the thin Playwright wrapper around them.
"""
from __future__ import annotations

import re

from ..models import FacilityHit
from ..relevance import (classify, OPERATING_ROLE_TERMS, NON_OPERATING_ROLE_TERMS)
from ..geo import US_STATES, _clean_city

_CITY_STATE_RE = re.compile(
    r"\b([A-Z][a-zA-Z.\-]+(?:\s+[A-Z][a-zA-Z.\-]+){0,2}),\s*([A-Z]{2})\b")

WINDOW_BEFORE = 60
WINDOW_AFTER = 20

# Signals that a page hides its jobs behind interaction we didn't perform.
INTERACTION_SIGNALS = ["search jobs", "load more", "show more", "view all jobs",
                       "filter", "showing 0 of", "no results", "next page",
                       "see all openings", "search by"]


def _window_type(window: str) -> str | None:
    """Type if the window is an OPERATING-role context, else None."""
    w = " " + window.lower() + " "
    if any(t in w for t in NON_OPERATING_ROLE_TERMS):
        return None
    if any(t in w for t in OPERATING_ROLE_TERMS):
        return classify(window) or "Unknown"
    return None


def extract_careers_locations(text: str) -> list[FacilityHit]:
    """Facility hits from rendered careers text (operating-role postings only)."""
    hits = []
    prev_end = 0
    for m in _CITY_STATE_RE.finditer(text or ""):
        state = m.group(2)
        if state not in US_STATES:
            prev_end = m.end()
            continue
        start = max(m.start() - WINDOW_BEFORE, prev_end)
        # Truncate the after-window at the first posting boundary so it can't
        # bleed into the NEXT posting's role (which would misclassify this one).
        after = text[m.end(): m.end() + WINDOW_AFTER]
        after = re.split(r"[.\n•|;]", after, 1)[0]
        window = text[start: m.start()] + m.group(0) + after
        prev_end = m.end()
        ftype = _window_type(window)
        if ftype is None:
            continue
        city = _clean_city(m.group(1).strip())
        if city:
            hits.append(FacilityHit(city=city, state=state, type=ftype,
                                    source="careers", context=window.strip()))
    return hits


def needs_interaction(text: str, n_hits: int) -> bool:
    """True if the page looks like it needs search/pagination/scroll we didn't do,
    so the caller should flag-for-review instead of trusting an empty result."""
    if n_hits > 0:
        return False
    low = (text or "").lower()
    return any(sig in low for sig in INTERACTION_SIGNALS)
