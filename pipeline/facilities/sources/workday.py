"""
Workday careers integration.

Most large CPG/retail shippers run careers on Workday, where listings load via a
JSON API (not the rendered HTML). We hit that API directly:
  POST https://{tenant}.wd{N}.myworkdayjobs.com/wday/cxs/{tenant}/{site}/jobs

Pure helpers here (URL parsing + payload normalization) are unit-tested; the
network call lives in fetchers.py and feeds normalized postings to
ats_jobs.postings_to_hits.
"""
from __future__ import annotations

import re

_WORKDAY_RE = re.compile(
    r"https?://([a-z0-9_-]+)\.(wd\d+)\.myworkdayjobs\.com/"
    r"(?:[a-z]{2}-[A-Z]{2}/)?([^/?#]+)", re.I)


def parse_workday_url(url: str) -> tuple[str, str, str] | None:
    """Extract (tenant, wdN, site) from a Workday careers URL, or None."""
    m = _WORKDAY_RE.match(url or "")
    if not m:
        return None
    return m.group(1), m.group(2).lower(), m.group(3).strip("/")


def normalize_postings(job_postings: list[dict]) -> list[dict]:
    """Map Workday jobPostings to the common {title, location} shape."""
    return [{"title": j.get("title", ""),
             "location": j.get("locationsText", "") or ""}
            for j in job_postings]
