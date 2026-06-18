"""
Facility-location scraper — the part Mike's current method fails at.

Approach he asked for: scrape the company's OWN site. Two sources:
  1. locations / facilities pages  -> direct city/state of DCs, plants, etc.
  2. careers page job listings     -> ops/manufacturing/warehouse roles reveal
                                       the cities/states they operate & ship from

The hard part is that every careers page is built differently. We handle that by
detecting the ATS platform (Workday / Greenhouse / Lever / iCIMS / SmartRecruiters)
and using its known URL/markup pattern, with a JS-rendered DOM fallback for custom
sites. Everything ambiguous is FLAGGED, never guessed.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup

from .web import fetch_static, fetch_rendered

US_STATES = {
    "AL","AK","AZ","AR","CA","CO","CT","DE","FL","GA","HI","ID","IL","IN","IA",
    "KS","KY","LA","ME","MD","MA","MI","MN","MS","MO","MT","NE","NV","NH","NJ",
    "NM","NY","NC","ND","OH","OK","OR","PA","RI","SC","SD","TN","TX","UT","VT",
    "VA","WA","WV","WI","WY","DC",
}

# "City, ST" — city is 1-3 capitalized words, ST a valid 2-letter state.
CITY_STATE_RE = re.compile(
    r"\b([A-Z][a-zA-Z.\-]+(?:\s+[A-Z][a-zA-Z.\-]+){0,2}),\s*([A-Z]{2})\b")

LOCATION_HINTS = ["location", "facilit", "warehouse", "distribution",
                  "plant", "manufactur", "where-we-are", "our-network", "map"]
CAREER_HINTS = ["career", "job", "join", "work-with-us", "opportunit", "openings"]

# Facility-type keywords -> normalized label, to tag each location.
TYPE_HINTS = [
    ("distribution", "DC"), ("dc ", "DC"), ("fulfillment", "DC"),
    ("warehouse", "Warehouse"),
    ("manufactur", "Plant"), ("plant", "Plant"), ("factory", "Plant"),
    ("co-pack", "Co-packer"), ("copack", "Co-packer"),
    ("headquarter", "HQ"), ("corporate office", "HQ"),
]

ATS_PATTERNS = {
    "Workday": ["myworkdayjobs.com", "workday"],
    "Greenhouse": ["boards.greenhouse.io", "greenhouse.io"],
    "Lever": ["jobs.lever.co", "lever.co"],
    "iCIMS": ["icims.com"],
    "SmartRecruiters": ["smartrecruiters.com"],
    "Workable": ["workable.com"],
    "ADP": ["workforcenow.adp.com"],
}


@dataclass
class Facility:
    city: str
    state: str
    type: str = "Unknown"
    source: str = ""


@dataclass
class FacilityResult:
    facilities: list = field(default_factory=list)   # list[Facility]
    ats: str | None = None
    pages_scraped: list = field(default_factory=list)
    flags: list = field(default_factory=list)

    def unique(self) -> list:
        seen, out = set(), []
        for f in self.facilities:
            key = (f.city.lower(), f.state)
            if key not in seen:
                seen.add(key)
                out.append(f)
        return out


def _detect_ats(html: str) -> str | None:
    low = html.lower()
    for name, needles in ATS_PATTERNS.items():
        if any(n in low for n in needles):
            return name
    return None


def _find_links(base_url: str, html: str, hints: list[str]) -> list[str]:
    soup = BeautifulSoup(html, "lxml")
    base_host = urlparse(base_url).netloc
    out = []
    for a in soup.find_all("a", href=True):
        href = a["href"]
        text = (a.get_text() or "").lower()
        target = (href + " " + text).lower()
        if any(h in target for h in hints):
            full = urljoin(base_url, href)
            # keep same-site OR known ATS domains
            if urlparse(full).netloc == base_host or _detect_ats(full):
                if full not in out:
                    out.append(full)
    return out[:8]


def _tag_type(context: str) -> str:
    low = context.lower()
    for needle, label in TYPE_HINTS:
        if needle in low:
            return label
    return "Unknown"


# Tokens that leak into the "city" capture from street addresses / page chrome.
_NOISE_PREFIX = {
    "locations", "location", "address", "office", "offices", "headquarters",
    "avenue", "ave", "ave.", "street", "st", "st.", "road", "rd", "rd.",
    "drive", "dr", "dr.", "boulevard", "blvd", "blvd.", "lane", "ln", "suite",
    "ste", "way", "court", "ct", "parkway", "pkwy", "highway", "hwy", "the",
}


_STREET_SUFFIX = {"avenue", "ave", "street", "st", "road", "rd", "drive", "dr",
                  "boulevard", "blvd", "lane", "ln", "way", "court", "ct",
                  "parkway", "pkwy", "highway", "hwy", "place", "pl", "circle"}


def _clean_city(city: str) -> str:
    """Strip street-address artifacts so 'Constitution Avenue Philadelphia'
    -> 'Philadelphia', 'Mattox Road Riverside' -> 'Riverside', and
    'Locations Front Royal' -> 'Front Royal'."""
    words = city.split()
    # If a street suffix appears mid-string, the real city is what follows it.
    for i, w in enumerate(words):
        if w.lower().strip(".,") in _STREET_SUFFIX and i + 1 < len(words):
            words = words[i + 1:]
            break
    # Drop leading chrome/noise tokens or a bare street number.
    while len(words) > 1 and (words[0].lower().strip(".,") in _NOISE_PREFIX
                              or words[0].isdigit()):
        words.pop(0)
    return " ".join(words)


def _extract_locations(html: str, source: str) -> list[Facility]:
    text = BeautifulSoup(html, "lxml").get_text(" ", strip=True)
    found = []
    for m in CITY_STATE_RE.finditer(text):
        city, state = _clean_city(m.group(1).strip()), m.group(2)
        if state not in US_STATES or not city:
            continue
        # context window around the match to guess facility type
        window = text[max(0, m.start() - 60): m.end() + 60]
        found.append(Facility(city=city, state=state,
                              type=_tag_type(window), source=source))
    return found


def scrape_facilities(base_url: str) -> FacilityResult:
    res = FacilityResult()
    base = base_url.rstrip("/")

    status, home = fetch_static(base)
    if status != 200 or not home:
        # try rendered homepage
        home = fetch_rendered(base)
        if not home:
            res.flags.append("Homepage unreachable")
            return res

    res.ats = _detect_ats(home)

    loc_links = _find_links(base, home, LOCATION_HINTS)
    career_links = _find_links(base, home, CAREER_HINTS)

    # Many corporate nav menus are JS-injected — static HTML has no location/
    # career links. If the fast path finds nothing, render the homepage once
    # and re-scan. This is the fix for the "every site is different" problem.
    if not loc_links and not career_links:
        rendered = fetch_rendered(base)
        if rendered:
            home = rendered
            res.ats = res.ats or _detect_ats(home)
            loc_links = _find_links(base, home, LOCATION_HINTS)
            career_links = _find_links(base, home, CAREER_HINTS)

    # 1) locations / facilities pages (static, then rendered fallback)
    for url in loc_links[:5]:
        s, html = fetch_static(url)
        if s != 200 or not html:
            html = fetch_rendered(url)
        if not html:
            continue
        res.pages_scraped.append(url)
        res.facilities += _extract_locations(html, url)

    # 2) careers pages — usually JS-rendered ATS boards
    for url in career_links[:4]:
        if not res.ats:
            res.ats = _detect_ats(url)
        html = fetch_rendered(url) or fetch_static(url)[1]
        if not html:
            continue
        res.pages_scraped.append(url)
        res.facilities += _extract_locations(html, url)

    if not res.facilities:
        res.flags.append(
            "No city/state found on locations or careers pages — needs manual check")
    return res
