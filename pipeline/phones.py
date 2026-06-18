"""
Corporate phone scraper — LOCAL numbers only, CONSERVATIVE.

Mike: enriched phones are usually wrong and unverifiable. Scrape the company's
OWN site for the corporate number, reject 800-type toll-free lines, and — most
importantly — DON'T GUESS. A phone-shaped string on a page is not a corporate
line. We only accept a number that carries a real signal:
  • it's a tel: link (someone intentionally marked it callable), or
  • it sits next to a phone label ("headquarters", "main", "corporate",
    "phone", "tel", "call us", "contact").
Numbers next to "fax", "store", "customer service", "order" are rejected/penalized.
If nothing clears the bar, we return BLANK + a flag listing what we saw — because
blank beats a confident wrong answer.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

import phonenumbers

from .web import fetch_static, fetch_rendered

TOLLFREE = {"800", "888", "877", "866", "855", "844", "833", "822"}

# Pages most likely to carry the corporate switchboard (checked in this order).
CONTACT_PATHS = [
    "/contact", "/contact-us", "/contactus", "/about/contact",
    "/company/contact", "/corporate", "/headquarters", "/about-us",
    "/about", "/company", "/locations", "",
]

# Confidence signals in the text window around a number.
POSITIVE_LABELS = ["headquarter", "corporate", "main office", "main:", "main line",
                   "phone", "tel:", "tel ", "call us", "call:", "contact us",
                   "general inquir", "switchboard", "reception", "hq"]
NEGATIVE_LABELS = ["fax", "customer service", "customer care", "support",
                   "order", "store", "press", "media", "investor", "careers hotline",
                   "toll free", "toll-free", "text "]

_PHONE_RE = re.compile(r"(\+?1[\s.\-]?)?\(?\d{3}\)?[\s.\-]?\d{3}[\s.\-]?\d{4}")

ACCEPT_THRESHOLD = 2  # min confidence to emit a number instead of a flag


@dataclass
class Candidate:
    number: str
    area_code: str
    source_url: str
    confidence: int
    why: str
    is_tollfree: bool


def _normalize(num: str):
    try:
        parsed = phonenumbers.parse(num, "US")
    except Exception:
        return None
    if not phonenumbers.is_valid_number(parsed):
        return None
    nat = phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.NATIONAL)
    digits = re.sub(r"\D", "", str(parsed.national_number))
    return (nat, digits[:3]) if len(digits) >= 10 else None


def _scan_page(html: str, url: str, is_contact_page: bool) -> list[Candidate]:
    out = []
    low = html.lower()

    # 1) tel: links — highest-signal, with their own label context
    for m in re.finditer(r'href=["\']tel:([^"\']+)["\']', html, flags=re.I):
        norm = _normalize(m.group(1))
        if not norm:
            continue
        pretty, area = norm
        window = low[max(0, m.start() - 100): m.end() + 40]
        conf, why = 2, "tel: link"
        if any(n in window for n in NEGATIVE_LABELS):
            conf, why = 0, "tel: link but near fax/customer/store"
        if is_contact_page:
            conf += 1; why += " on contact page"
        out.append(Candidate(pretty, area, url, conf, why, area in TOLLFREE))

    # 2) bare text numbers — only count if a positive label is nearby
    for m in _PHONE_RE.finditer(html):
        norm = _normalize(m.group(0))
        if not norm:
            continue
        pretty, area = norm
        window = low[max(0, m.start() - 80): m.end() + 30]
        if any(n in window for n in NEGATIVE_LABELS):
            continue  # fax / customer / store — skip outright
        pos = [lbl for lbl in POSITIVE_LABELS if lbl in window]
        if not pos:
            continue  # no phone context -> not trustworthy, ignore
        conf = 2 + (1 if is_contact_page else 0)
        out.append(Candidate(pretty, area, url, conf,
                            f"labeled '{pos[0].strip()}'"
                            + (" on contact page" if is_contact_page else ""),
                            area in TOLLFREE))
    return out


@dataclass
class PhoneResult:
    phone: str | None = None
    source: str | None = None
    confidence: str | None = None   # "high"/"medium"
    flag: str | None = None
    tollfree_seen: list = field(default_factory=list)


def scrape_corporate_phone(base_url: str, max_pages: int = 6) -> dict:
    base = base_url.rstrip("/")
    cands: list[Candidate] = []
    rendered_urls: list[str] = []
    checked = 0
    for path in CONTACT_PATHS:
        if checked >= max_pages:
            break
        url = base + path if path else base
        is_contact = any(k in path for k in ("contact", "corporate", "headquarter", "about", "company"))
        status, html = fetch_static(url)
        if status != 200 or not html:
            # static failed/blocked — queue the high-value pages for a render pass
            if path in ("", "/contact", "/contact-us", "/locations"):
                rendered_urls.append((url, is_contact))
            continue
        checked += 1
        cands += _scan_page(html, url, is_contact)

    # Rendered fallback ONLY if static found no acceptable local line — recovers
    # JS-injected corporate numbers (e.g. HQ contact pages) without always paying
    # the browser cost.
    if not [c for c in cands if not c.is_tollfree and c.confidence >= ACCEPT_THRESHOLD]:
        for url, is_contact in (rendered_urls or [(base, False), (base + "/contact", True)])[:2]:
            html = fetch_rendered(url)
            if html:
                cands += _scan_page(html, url, is_contact)

    tollfree = sorted({c.number for c in cands if c.is_tollfree})
    local = [c for c in cands if not c.is_tollfree and c.confidence >= ACCEPT_THRESHOLD]
    local.sort(key=lambda c: c.confidence, reverse=True)

    res = PhoneResult(tollfree_seen=tollfree)
    if local:
        best = local[0]
        res.phone = best.number
        res.source = best.source_url
        res.confidence = "high" if best.confidence >= 3 else "medium"
        res.flag = None
    else:
        weak = sorted({c.number for c in cands if not c.is_tollfree})
        if weak:
            res.flag = ("No clearly-labeled corporate line; uncertain numbers seen "
                        f"({', '.join(weak[:3])}) — verify manually")
        elif tollfree:
            res.flag = f"Only toll-free found ({', '.join(tollfree)}) — no local line"
        else:
            res.flag = "No phone found on company site"
    return res.__dict__
