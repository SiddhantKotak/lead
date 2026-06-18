"""City/state parsing + normalization shared by all facility sources."""
from __future__ import annotations

import re

US_STATES = {
    "AL", "AK", "AZ", "AR", "CA", "CO", "CT", "DE", "FL", "GA", "HI", "ID",
    "IL", "IN", "IA", "KS", "KY", "LA", "ME", "MD", "MA", "MI", "MN", "MS",
    "MO", "MT", "NE", "NV", "NH", "NJ", "NM", "NY", "NC", "ND", "OH", "OK",
    "OR", "PA", "RI", "SC", "SD", "TN", "TX", "UT", "VT", "VA", "WA", "WV",
    "WI", "WY", "DC",
}

STATE_NAMES = {
    "alabama": "AL", "alaska": "AK", "arizona": "AZ", "arkansas": "AR",
    "california": "CA", "colorado": "CO", "connecticut": "CT", "delaware": "DE",
    "florida": "FL", "georgia": "GA", "hawaii": "HI", "idaho": "ID",
    "illinois": "IL", "indiana": "IN", "iowa": "IA", "kansas": "KS",
    "kentucky": "KY", "louisiana": "LA", "maine": "ME", "maryland": "MD",
    "massachusetts": "MA", "michigan": "MI", "minnesota": "MN", "mississippi": "MS",
    "missouri": "MO", "montana": "MT", "nebraska": "NE", "nevada": "NV",
    "new hampshire": "NH", "new jersey": "NJ", "new mexico": "NM", "new york": "NY",
    "north carolina": "NC", "north dakota": "ND", "ohio": "OH", "oklahoma": "OK",
    "oregon": "OR", "pennsylvania": "PA", "rhode island": "RI",
    "south carolina": "SC", "south dakota": "SD", "tennessee": "TN", "texas": "TX",
    "utah": "UT", "vermont": "VT", "virginia": "VA", "washington": "WA",
    "west virginia": "WV", "wisconsin": "WI", "wyoming": "WY",
}

_STREET_SUFFIX = {"avenue", "ave", "street", "st", "road", "rd", "drive", "dr",
                  "boulevard", "blvd", "lane", "ln", "way", "court", "ct",
                  "parkway", "pkwy", "highway", "hwy", "place", "pl"}


# Leading words that aren't part of a city name (10-K tenure terms, chrome).
_CITY_NOISE_PREFIX = {"leased", "owned", "our", "the", "approximately", "located",
                      "location", "locations", "a", "an", "and", "operated",
                      "site", "sites", "facility", "facilities", "plant", "plants"}


def _clean_city(city: str) -> str:
    words = city.split()
    for i, w in enumerate(words):
        if w.lower().strip(".,") in _STREET_SUFFIX and i + 1 < len(words):
            words = words[i + 1:]
            break
    while len(words) > 1 and (words[0].isdigit()
                             or words[0].lower().strip(".,") in _CITY_NOISE_PREFIX):
        words.pop(0)
    return " ".join(words).strip()


def _to_state(token: str) -> str | None:
    token = token.strip()
    if token.upper() in US_STATES:
        return token.upper()
    return STATE_NAMES.get(token.lower())


def parse_city_state(text: str) -> tuple[str, str] | None:
    """Parse 'City, ST' / 'City, State name' (with optional street prefix and
    trailing country) into (City, ST), or None if no valid US state is found."""
    if not text:
        return None
    parts = [p.strip() for p in text.split(",") if p.strip()]
    if len(parts) < 2:
        return None
    # find the part that is a state; the city is the part immediately before it
    for i in range(1, len(parts)):
        st = _to_state(parts[i])
        if st:
            city = _clean_city(parts[i - 1])
            if city:
                return city, st
    return None
