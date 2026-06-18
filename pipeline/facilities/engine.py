"""
Facilities engine — tiered-union orchestration (Approach C).

Per company:
  1. High-signal tier: SEC 10-K + job-mining (ATS-structured, else rendered careers).
  2. Merge + dedup. If >= 1 facility -> done.
  3. Else tier-2 fallback: own-site locations page.
  4. Else flag (never guess).

Source fetchers are injected (default to the real network adapters) so the
orchestration is unit-tested without network. Each fetcher returns
(list[FacilityHit], list[flag_str]).
"""
from __future__ import annotations

from .models import FacilityResult
from .aggregate import merge
from . import fetchers


def get_facilities(company, base_url, careers_url=None, *,
                   fetch_sec=None, fetch_jobs=None, fetch_locations=None):
    fetch_sec = fetch_sec or fetchers.fetch_sec
    fetch_jobs = fetch_jobs or fetchers.fetch_jobs
    fetch_locations = fetch_locations or fetchers.fetch_locations

    flags: list[str] = []
    sources_used: list[str] = []

    # Tier 1 — high-signal sources.
    sec_hits, sec_flags = fetch_sec(company)
    sources_used.append("sec")
    flags += sec_flags

    jobs_hits, jobs_flags = fetch_jobs(company, base_url, careers_url)
    sources_used.append("jobs")
    flags += jobs_flags

    hits = list(sec_hits) + list(jobs_hits)

    # Tier 2 — fallback only if high-signal sources found nothing.
    if not hits:
        loc_hits, loc_flags = fetch_locations(base_url)
        sources_used.append("locations")
        flags += loc_flags
        hits = list(loc_hits)

    facilities = merge(hits)
    if not facilities:
        flags.append(f"No shipping facility found via {', '.join(sources_used)}")

    return FacilityResult(facilities=facilities, sources_used=sources_used, flags=flags)
