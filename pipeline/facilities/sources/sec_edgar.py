"""
SEC 10-K 'Properties' source (authoritative, public companies).

Public companies list their plants/DCs/warehouses by location in Item 2 of their
annual 10-K. The pure core `parse_properties(text)` extracts shipping facilities
from that section's text (handling full state names); the network layer resolves
the company's CIK, pulls the latest 10-K, and feeds the Properties text in.
"""
from __future__ import annotations

import re

from ..models import FacilityHit
from ..relevance import classify
from ..geo import _to_state, _clean_city

# City, then a state token that may be a full name (1-2 words) or a 2-letter code.
_CITY_STATE_RE = re.compile(
    r"\b([A-Z][a-zA-Z.\-]+(?:\s+[A-Z][a-zA-Z.\-]+){0,2}),\s*"
    r"([A-Z][a-zA-Z]+(?:\s[A-Z][a-zA-Z]+)?|[A-Z]{2})\b")

WINDOW_BEFORE = 70
WINDOW_AFTER = 25


_ITEM2_RE = re.compile(r"item\s*2[\.\s][^\n]{0,40}?propert\w*", re.I)
_ITEM3_RE = re.compile(r"item\s*3[\.\s]", re.I)


def extract_properties_section(text: str) -> str:
    """Return the 10-K Item 2 'Properties' body text. Picks the LAST heading
    occurrence (the body) so the table-of-contents entry is skipped, and slices
    to the next 'Item 3' heading."""
    matches = list(_ITEM2_RE.finditer(text or ""))
    if not matches:
        return ""
    m = matches[-1]            # body, not the table of contents
    nxt = _ITEM3_RE.search(text, m.end())
    end = nxt.start() if nxt else m.start() + 12000
    return text[m.start():end]


def _sentence_start(text: str, pos: int) -> int:
    """Index just after the last sentence/clause boundary before pos."""
    b = max(text.rfind(ch, 0, pos) for ch in ".;\n•")
    return b + 1


def parse_properties(text: str) -> list[FacilityHit]:
    """Extract shipping-facility hits from a 10-K Properties section."""
    hits = []
    for m in _CITY_STATE_RE.finditer(text or ""):
        state = _to_state(m.group(2))
        if not state:
            continue
        # Bound the context to the current sentence: carries shared list context
        # ('plants in A, B and C') but won't bleed across '.'/';' into a store.
        start = max(m.start() - WINDOW_BEFORE, _sentence_start(text, m.start()))
        after = re.split(r"[.;\n•]", text[m.end(): m.end() + WINDOW_AFTER], 1)[0]
        window = text[start: m.start()] + m.group(0) + after
        ftype = classify(window)
        if ftype is None:
            continue
        city = _clean_city(m.group(1).strip())
        # A state name is never a city — guards against state-of-operation lists
        # ('Arkansas, California, Colorado') being misread as City, State pairs.
        if city and _to_state(city) is None:
            hits.append(FacilityHit(city=city, state=state, type=ftype,
                                    source="sec", context=window.strip()))
    return hits
