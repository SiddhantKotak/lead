"""
Contact scorecard — the core of the pipeline.

Mike's non-negotiable: every contact comes out with a SCORE and a clear,
human-readable REASON. No black box. This module is pure logic (no network)
so it is fully testable and the weights are tunable in one place.

Inputs per contact come from the LinkedIn scrape (Apify). The four signals:
  1. profile photo            -> has one or not
  2. activity recency         -> more recent = higher
  3. connection count         -> more = higher; very low = warning
  4. freight keywords in the  -> confirms they actually handle freight,
     CURRENT role text           not just that the title matches

Banding (tunable): High >= 6, Medium 3-5, Low <= 2.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

# ── Tunable weights (change here, nowhere else) ──────────────────────────────
PHOTO_POINTS = 1

ACTIVITY_POINTS = {  # by days since last activity
    30: 3,    # active within ~1 month
    90: 2,    # within ~3 months
    180: 1,   # within ~6 months
}             # older / unknown -> 0

CONNECTION_TIERS = [  # (min_connections, points)
    (500, 2),
    (100, 1),
    (0, 0),
]
LOW_CONNECTION_WARN = 100  # below this is a stale/fake warning

KEYWORD_POINTS = 2
# Freight-relevant terms Mike named, plus close variants. Matched against the
# person's CURRENT role title + description, lowercased.
FREIGHT_KEYWORDS = [
    "truckload", "ltl", "full truckload", "ftl",
    "negotiate freight", "freight rate", "freight rates", "freight spend",
    "in charge of transportation", "manage transportation", "transportation",
    "logistics", "carrier", "carriers", "tms", "3pl",
    "inbound", "outbound", "shipping", "fleet", "drayage", "intermodal",
]

HIGH_BAND = 6   # >= -> High
MEDIUM_BAND = 3  # >= -> Medium (else Low)


@dataclass
class Contact:
    """Raw signals for one person, as scraped from LinkedIn."""
    name: str
    title: str
    profile_url: str = ""
    has_photo: Optional[bool] = None
    days_since_activity: Optional[int] = None   # None = unknown
    connections: Optional[int] = None            # None = unknown
    role_text: str = ""                          # current title + description


@dataclass
class ScoreResult:
    contact: Contact
    score: int
    band: str            # "High" | "Medium" | "Low"
    reasons: list = field(default_factory=list)   # one fragment per signal
    flags: list = field(default_factory=list)     # warnings worth surfacing

    @property
    def reason(self) -> str:
        """The single-line justification Mike reads."""
        line = f"{self.band} ({self.score}): " + "; ".join(self.reasons)
        if self.flags:
            line += "  ⚠ " + "; ".join(self.flags)
        return line


def _activity_points(days: Optional[int]) -> tuple[int, str]:
    if days is None:
        return 0, "activity unknown"
    for limit in sorted(ACTIVITY_POINTS):
        if days <= limit:
            return ACTIVITY_POINTS[limit], f"active {days}d ago"
    return 0, f"last active {days}d ago (stale)"


def _connection_points(conns: Optional[int]) -> tuple[int, str, Optional[str]]:
    if conns is None:
        return 0, "connections unknown", None
    for floor, pts in CONNECTION_TIERS:
        if conns >= floor:
            label = f"{conns}+ conn" if floor >= 500 else f"{conns} conn"
            warn = "very low connections (possibly stale/fake)" if conns < LOW_CONNECTION_WARN else None
            return pts, label, warn
    return 0, f"{conns} conn", None


def _keyword_points(role_text: str) -> tuple[int, str]:
    text = (role_text or "").lower()
    hits = [k for k in FREIGHT_KEYWORDS if k in text]
    if hits:
        # de-dup near-identical hits for a tidy reason line
        shown = ", ".join(sorted(set(hits), key=len, reverse=True)[:3])
        return KEYWORD_POINTS, f'role matches freight terms ("{shown}")'
    return 0, "no freight keywords in role"


def score_contact(c: Contact) -> ScoreResult:
    score = 0
    reasons: list[str] = []
    flags: list[str] = []

    # 1. photo
    if c.has_photo is True:
        score += PHOTO_POINTS
        reasons.append("photo ✓")
    elif c.has_photo is False:
        reasons.append("no photo")
        flags.append("no profile photo")
    else:
        reasons.append("photo unknown")

    # 2. activity recency
    pts, label = _activity_points(c.days_since_activity)
    score += pts
    reasons.append(label)

    # 3. connections
    pts, label, warn = _connection_points(c.connections)
    score += pts
    reasons.append(label)
    if warn:
        flags.append(warn)

    # 4. freight keywords
    pts, label = _keyword_points(c.role_text or c.title)
    score += pts
    reasons.append(label)

    band = "High" if score >= HIGH_BAND else "Medium" if score >= MEDIUM_BAND else "Low"
    return ScoreResult(contact=c, score=score, band=band, reasons=reasons, flags=flags)


def rank(contacts: list[Contact]) -> list[ScoreResult]:
    """Score and sort best-first. Best contact per company = results[0]."""
    return sorted((score_contact(c) for c in contacts), key=lambda r: r.score, reverse=True)
