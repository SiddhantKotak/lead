"""Aggregation: normalize -> dedup by (city,state) -> type -> confidence."""
from __future__ import annotations

from .models import FacilityHit, Facility

# Most specific first — used both for type resolution and tie-breaks.
TYPE_SPECIFICITY = ["Plant", "Co-packer", "DC", "Cold Storage", "Cross-dock",
                    "Warehouse", "HQ", "Unknown"]


def _norm_city(city: str) -> str:
    return " ".join(w.capitalize() for w in (city or "").split())


def _more_specific(a: str, b: str) -> str:
    """Return whichever type ranks higher (lower index = more specific)."""
    def rank(t):
        return TYPE_SPECIFICITY.index(t) if t in TYPE_SPECIFICITY else len(TYPE_SPECIFICITY)
    return a if rank(a) <= rank(b) else b


def merge(hits: list[FacilityHit]) -> list[Facility]:
    """Collapse raw hits into deduped, classified, confidence-scored facilities."""
    by_key: dict[tuple, Facility] = {}
    for h in hits:
        city = _norm_city(h.city)
        state = (h.state or "").upper()
        key = (city.lower(), state)
        if key not in by_key:
            by_key[key] = Facility(city=city, state=state, type=h.type or "Unknown",
                                   sources=[h.source])
        else:
            f = by_key[key]
            f.type = _more_specific(f.type, h.type or "Unknown")
            if h.source not in f.sources:
                f.sources.append(h.source)

    for f in by_key.values():
        f.confidence = "High" if ("sec" in f.sources or len(f.sources) >= 2) else "Medium"
    return list(by_key.values())
