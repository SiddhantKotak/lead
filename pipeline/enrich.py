"""
Contact discovery + scorecard inputs + email, via Apify harvestapi.

One actor (harvestapi/linkedin-profile-search) does company+title search and
returns rich profiles: photo, connectionsCount, role text, and email with
catch-all/quality. We apply our OWN strict title match on top (the actor's
filter is fuzzy) and US-location filter, then feed the scorecard.

Scorecard signals coverage from this source:
  photo ✓   connections ✓   role keywords ✓   activity-recency ✗ (needs the
  separate posts actor; flagged 'unknown' so the score is honest, not faked).

Email: harvestapi returns an email for many profiles with a status
(valid/risky/catch-all). We optionally re-validate the CHOSEN contact through
ZeroBounce (credit-limited) and Hunter as a finder fallback when harvestapi
returns none.
"""
from __future__ import annotations

import os
import re
import httpx

from .scorecard import Contact, rank, score_contact
from .apify_client import run_actor
from .activity import fetch_activity_days

SEARCH_ACTOR = "harvestapi~linkedin-profile-search"

# Title matching is token-based, not exact-phrase — real titles vary wildly
# ("Director of GLOBAL Logistics", "EMEA Logistics Segment Manager"). A match
# needs a freight FUNCTION word + a leadership ROLE word, and must avoid the
# off-target functions (sales/tech/safety/packaging) that merely mention freight.
FREIGHT_FUNCTIONS = ["transportation", "transport", "logistics", "traffic",
                     "freight", "distribution"]
ROLE_WORDS = ["manager", "director", "head", "supervisor", "lead",
              "sourcing", "procurement", "vp", "vice president"]
EXCLUDE_FUNCTIONS = ["sales", "business development", "technology", "technical",
                     "software", "engineer", "sheq", "safety", "health",
                     "marketing", "packaging", "facilities", "real estate",
                     "human resources", "finance", "account",
                     "customer", "warehouse associate"]


def _role_text(p: dict) -> str:
    cp = (p.get("currentPosition") or [{}])
    cp = cp[0] if cp else {}
    return " ".join(filter(None, [
        p.get("headline", ""), p.get("about", ""),
        cp.get("position", ""), cp.get("description", ""),
    ]))


def _current_title(p: dict) -> str:
    cp = (p.get("currentPosition") or [{}])
    cp = cp[0] if cp else {}
    return cp.get("position") or p.get("headline") or ""


def _title_matches(title: str) -> bool:
    """Token-based: needs a freight function word + a leadership role word,
    and must not be an off-target function (sales/tech/safety/etc.)."""
    t = " " + title.lower() + " "
    if any(x in t for x in EXCLUDE_FUNCTIONS):
        return False
    return (any(f in t for f in FREIGHT_FUNCTIONS)
            and any(r in t for r in ROLE_WORDS))


def _is_us(p: dict) -> bool:
    loc = (p.get("location") or {}).get("parsed") or {}
    cc = loc.get("countryCode")
    return cc is None or cc == "US"   # keep if US or unknown, drop foreign


def _to_contact(p: dict) -> Contact:
    role = _role_text(p)
    return Contact(
        name=" ".join(filter(None, [p.get("firstName"), p.get("lastName")])).strip()
             or p.get("fullName", ""),
        title=_current_title(p),
        profile_url=p.get("linkedinUrl") or p.get("publicIdentifier", ""),
        has_photo=bool(p.get("photo") or p.get("profilePicture")),
        connections=p.get("connectionsCount"),
        days_since_activity=None,   # not provided by this actor — honest unknown
        role_text=role,
    )


def _best_email(p: dict) -> dict:
    emails = p.get("emails") or []
    if emails:
        e = emails[0]
        return {"email": e.get("email"), "status": e.get("status"),
                "catch_all": e.get("catchAllDomain"), "quality": e.get("qualityScore"),
                "source": "harvestapi"}
    return {"email": None, "status": None, "catch_all": None, "quality": None, "source": None}


def discover_contacts(company: str, max_items: int = 8, us_only: bool = True,
                      with_activity: bool = True) -> dict:
    """Search LinkedIn by company + target titles; return scored candidates
    (strict-title-filtered) with their best email attached."""
    if not os.getenv("APIFY_TOKEN"):
        return {"scored": [], "emails": {}, "flag": "APIFY_TOKEN not set"}

    payload = {
        "currentCompanies": [company],
        "currentJobTitles": [
            "Transportation Manager", "Director of Transportation", "Logistics Manager",
            "Director of Logistics", "Traffic Manager", "Senior Transportation Manager",
            "Senior Logistics Manager", "Logistics Sourcing Manager",
            "Logistics Procurement Manager", "Transportation Procurement Manager",
            "Transportation Sourcing Manager",
        ],
        "profileScraperMode": "Full + email search",
        "maxItems": max_items,
    }
    # NOTE: the actor's `locations` filter expects location IDs and silently
    # returns nothing for plain strings — so we filter US-side on countryCode.

    profiles = run_actor(SEARCH_ACTOR, payload)
    if not profiles:
        return {"scored": [], "emails": {}, "flag": "No LinkedIn profiles returned"}

    contacts, emails = [], {}
    for p in profiles:
        c = _to_contact(p)
        if not c.name or not _title_matches(c.title):
            continue   # drop off-target functions / non-leadership roles
        if us_only and not _is_us(p):
            continue
        contacts.append(c)
        emails[c.name] = _best_email(p)

    if not contacts:
        return {"scored": [], "emails": {},
                "flag": f"{len(profiles)} profiles found but none matched target titles (US)"}

    scored = rank(contacts)

    # Activity-recency (4th signal): scrape posts for the TOP contact only — one
    # posts-actor run per company — then re-score it with the full 4 signals.
    # (Activity only adds points, so the top contact stays top; a re-sort is safe.)
    if with_activity and scored:
        days = fetch_activity_days(scored[0].contact.profile_url)
        if days is not None:
            scored[0].contact.days_since_activity = days
            scored[0] = score_contact(scored[0].contact)
            scored.sort(key=lambda r: r.score, reverse=True)

    return {"scored": scored, "emails": emails, "flag": None}


# ── Email validation ─────────────────────────────────────────────────────────
def validate_email_zerobounce(email: str) -> dict:
    key = os.getenv("ZEROBOUNCE_API_KEY")
    if not key:
        return {"result": "unverified", "flag": "ZEROBOUNCE_API_KEY not set"}
    try:
        r = httpx.get("https://api.zerobounce.net/v2/validate",
                      params={"api_key": key, "email": email}, timeout=30)
        d = r.json()
        return {"result": d.get("status"), "sub": d.get("sub_status"),
                "flag": None if d.get("status") in ("valid", "catch-all") else
                        f"ZeroBounce: {d.get('status')}/{d.get('sub_status')}"}
    except Exception as e:
        return {"result": "error", "flag": f"ZeroBounce error: {e}"}


def find_email_hunter(full_name: str, domain: str) -> dict:
    """Fallback finder when harvestapi returns no email."""
    key = os.getenv("HUNTER_API_KEY")
    if not key or not full_name or not domain:
        return {"email": None, "flag": "Hunter unavailable or missing name/domain"}
    parts = full_name.split()
    try:
        r = httpx.get("https://api.hunter.io/v2/email-finder", params={
            "domain": domain, "first_name": parts[0],
            "last_name": parts[-1], "api_key": key}, timeout=30)
        d = r.json().get("data", {})
        return {"email": d.get("email"), "score": d.get("score"),
                "flag": None if d.get("email") else "Hunter: no email found"}
    except Exception as e:
        return {"email": None, "flag": f"Hunter error: {e}"}
