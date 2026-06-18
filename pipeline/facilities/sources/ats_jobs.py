"""
ATS job-mining source.

The pure core — `postings_to_hits` — takes normalized postings
({"title", "location"}) and returns FacilityHits for operating-role jobs whose
location parses to a US city/state. Network adapters (Greenhouse/Lever/Workday)
normalize their raw payloads into that shape and call this.
"""
from __future__ import annotations

from ..models import FacilityHit
from ..relevance import is_operating_role, classify
from ..geo import parse_city_state


def _infer_type(title: str) -> str:
    return classify(title) or "Unknown"


def postings_to_hits(postings: list[dict]) -> list[FacilityHit]:
    """Normalized postings -> facility hits (operating roles with parseable US loc)."""
    hits = []
    for p in postings:
        title = p.get("title", "")
        if not is_operating_role(title):
            continue
        loc = parse_city_state(p.get("location", ""))
        if not loc:
            continue
        city, state = loc
        hits.append(FacilityHit(city=city, state=state, type=_infer_type(title),
                                source="ats", context=title))
    return hits
