"""
Relevance filter — the 'no stores, no wrong data' guarantee.

classify(text) -> canonical facility type, or None to DROP the location.
is_operating_role(title) -> True if a job posting implies a shipping/operating
facility (warehouse/DC/plant work), False for retail/sales/corporate roles.
"""
from __future__ import annotations

# Order matters: more specific facility types are checked first.
INCLUDE_TYPES = [
    (["distribution center", "distribution", "fulfillment", " dc ", "dc."], "DC"),
    (["co-pack", "copack", "co-packer", "copacker"], "Co-packer"),
    (["manufacturing", "plant", "factory", "production"], "Plant"),
    (["cold storage"], "Cold Storage"),
    (["cross-dock", "cross dock"], "Cross-dock"),
    (["warehouse"], "Warehouse"),
]

# If any of these appear, drop the location — UNLESS an include term co-occurs.
HARD_EXCLUDE = [
    "store", "retail", "boutique", "outlet", "showroom", "kiosk", "shop",
    "mall", "storefront", "sales office", "corporate office", "headquarters",
]

# A planned/future site is not an operating facility yet — never count it.
FUTURE_SIGNALS = ["future", "greenfield", "planned", "proposed",
                  "under construction", "will open", "expected to open",
                  "to be built", "upcoming"]

OPERATING_ROLE_TERMS = [
    "warehouse", "distribution", "operations", "manufacturing", "production",
    "logistics", "supply chain", "plant", "forklift", "material handler",
    "dc ", "shipping", "fulfillment", "inventory",
]
NON_OPERATING_ROLE_TERMS = [
    "retail", "sales", "cashier", "stylist", "beauty advisor",
    "store", "corporate", "marketing", "human resources", " hr ", "finance",
    "software", "engineer", "designer", "merchandis",
]


def _has(text: str, terms: list[str]) -> bool:
    t = " " + text.lower() + " "
    return any(term in t for term in terms)


def classify(text: str) -> str | None:
    """Return the canonical facility type, or None to drop the location."""
    t = " " + (text or "").lower() + " "
    if any(sig in t for sig in FUTURE_SIGNALS):
        return None   # planned/future site — not operating yet
    included = None
    for terms, label in INCLUDE_TYPES:
        if any(term in t for term in terms):
            included = label
            break
    if included is None:
        return None
    # An include term present overrides a hard-exclude term (e.g. office + DC).
    return included


def is_operating_role(title: str) -> bool:
    """True if the job title implies a shipping/operating facility."""
    if _has(title, NON_OPERATING_ROLE_TERMS):
        return False
    return _has(title, OPERATING_ROLE_TERMS)
