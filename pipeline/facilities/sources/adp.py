"""
ADP Workforce Now careers integration.

Many mid-size shippers run careers on ADP. The modern career center loads jobs
from a JSON API:
  GET .../careercenter/public/events/staffing/v1/job-requisitions?cid={UUID}

ADP career links go stale and redirect ("this career center has moved"), so the
real cid is a UUID found on the (possibly redirected) recruitment page. Pure
helpers here (cid extraction + requisition parsing) are unit-tested; the network
hops live in fetchers.py and feed normalized postings to ats_jobs.postings_to_hits.
"""
from __future__ import annotations

import re

# ADP cids are UUIDs (8-4-4-4-12 hex). Prefer those over short numeric client ids.
_UUID_RE = re.compile(
    r"cid=([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})", re.I)


def extract_adp_cid(html: str) -> str | None:
    """Return the ADP UUID cid from a recruitment URL in the HTML, or None."""
    m = _UUID_RE.search(html or "")
    return m.group(1) if m else None


def parse_adp_requisitions(requisitions: list[dict]) -> list[dict]:
    """Normalize ADP jobRequisitions to the common {title, location} shape,
    expanding multi-location postings into one entry per location."""
    out = []
    for req in requisitions:
        title = req.get("requisitionTitle", "")
        locs = req.get("requisitionLocations") or []
        if not locs:
            out.append({"title": title, "location": ""})
            continue
        for loc in locs:
            addr = loc.get("address", {}) or {}
            city = addr.get("cityName", "")
            sub = addr.get("countrySubdivisionLevel1") or {}
            state = sub.get("codeValue") or sub.get("shortName") or ""
            loc_str = f"{city}, {state}".strip(", ") if (city or state) else ""
            out.append({"title": title, "location": loc_str})
    return out
