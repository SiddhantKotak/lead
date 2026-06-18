"""
Company -> website resolution.

In production this is Clay's job (or a search API). Here we resolve without a key
by generating candidate domains from the company name and VERIFYING each one is
live and actually belongs to the company (name tokens present in the page). A
candidate that can't be verified is flagged, never assumed.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from .web import fetch_static, fetch_rendered

# Phrases that mean the domain is a parking/for-sale page, not the company.
PARKING_SIGNALS = [
    "is for sale", "domain is for sale", "buy this domain", "premium domain",
    "hugedomains", "sedoparking", "domain parking", "this domain may be for sale",
    "godaddy.com/domainsearch", "afternic",
]

# Optional high-confidence seeds for well-known brands (still verified below).
SEED_DOMAINS = {
    "1-800-flowers.com": "1800flowers.com",
    "axalta": "axalta.com",
    "bath and body works": "bathandbodyworks.com",
    "boscov's department store": "boscovs.com",
    "chefs' warehouse, inc.": "chefswarehouse.com",
    "conagra brands": "conagrabrands.com",
    "diamond pet foods": "diamondpet.com",
    "james hardie building products": "jameshardie.com",
    "lipton tea's and infusions": "liptonteas.com",
    "premium waters": "premiumwaters.com",
}


@dataclass
class ResolveResult:
    company: str
    website: str | None
    verified: bool
    flag: str | None = None


def _slug(name: str) -> str:
    s = name.lower()
    s = re.sub(r"[''.,]", "", s)
    s = re.sub(r"\b(inc|llc|corp|co|company|brands|the)\b", "", s)
    s = re.sub(r"[^a-z0-9]+", "", s)
    return s


def _name_tokens(name: str) -> list[str]:
    raw = re.sub(r"[^a-z0-9 ]", " ", name.lower()).split()
    stop = {"the", "inc", "llc", "corp", "co", "company", "and", "of", "s"}
    return [w for w in raw if w not in stop and len(w) > 2]


def _check_html(url: str, html: str, name: str) -> tuple[bool, str | None, str | None]:
    low = html.lower()
    if any(sig in low for sig in PARKING_SIGNALS):
        return False, url, "Resolved to a domain-parking/for-sale page — not the company"
    toks = _name_tokens(name)
    if any(t in low for t in toks):
        return True, url, None
    return False, url, "Site live but company name not found on page — verify manually"


def _verify(domain: str, name: str) -> tuple[bool, str | None, str | None]:
    url = "https://www." + domain
    status, html = fetch_static(url)
    if status == 200 and html:
        ok, u, flag = _check_html(url, html, name)
        if ok:
            return True, u, None
        if "parking" in (flag or "").lower() or "for-sale" in (flag or "").lower():
            return False, u, flag
        # name not found in static HTML may just mean a JS site — render once
        rendered = fetch_rendered(url)
        if rendered:
            return _check_html(url, rendered, name)
        return False, u, flag
    # transport error / hang / bot-block — one browser attempt, then give up
    rendered = fetch_rendered(url)
    if rendered:
        return _check_html(url, rendered, name)
    return False, None, "Candidate domain did not resolve (site blocked or down)"


def resolve(company: str) -> ResolveResult:
    key = company.lower().strip()
    candidates = []
    if key in SEED_DOMAINS:
        candidates.append(SEED_DOMAINS[key])
    slug = _slug(company)
    candidates += [f"{slug}.com", f"{slug}.net"]

    last_flag = None
    for dom in dict.fromkeys(candidates):
        ok, url, flag = _verify(dom, company)
        if ok:
            return ResolveResult(company, url, True)
        last_flag = flag
    return ResolveResult(company, None, False,
                         flag=last_flag or "Could not resolve website")
