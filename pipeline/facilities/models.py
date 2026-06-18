"""Data models for the facilities engine."""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class FacilityHit:
    """One raw facility mention from a single source."""
    city: str
    state: str            # 2-letter
    type: str             # raw type guess (Plant/DC/Warehouse/Co-packer/...)
    source: str           # "sec" | "ats" | "locations"
    context: str = ""     # surrounding text, for audit


@dataclass
class Facility:
    """A deduped, classified facility with provenance + confidence."""
    city: str
    state: str
    type: str
    sources: list = field(default_factory=list)
    confidence: str = "Medium"   # "High" | "Medium"


@dataclass
class FacilityResult:
    facilities: list = field(default_factory=list)   # list[Facility]
    sources_used: list = field(default_factory=list)
    flags: list = field(default_factory=list)
