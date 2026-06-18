"""Short company description from the company's own site (meta tags / about)."""
from __future__ import annotations

from bs4 import BeautifulSoup
from .web import fetch_static, fetch_rendered

# Phrases that mean we captured a bot-challenge / error page, not a description.
JUNK_SIGNALS = [
    "security service to protect", "malicious bots", "enable javascript",
    "checking your browser", "access denied", "are you a robot",
    "ray id", "cloudflare", "page could not be loaded",
]


def _is_junk(text: str) -> bool:
    low = text.lower()
    return any(s in low for s in JUNK_SIGNALS)


def get_description(base_url: str) -> dict:
    status, html = fetch_static(base_url)
    if status != 200 or not html:
        html = fetch_rendered(base_url)
    if not html:
        return {"description": None, "flag": "Homepage unreachable"}

    soup = BeautifulSoup(html, "lxml")
    for sel, attr in [
        ('meta[name="description"]', "content"),
        ('meta[property="og:description"]', "content"),
    ]:
        tag = soup.select_one(sel)
        if tag and tag.get(attr):
            desc = tag[attr].strip()
            if len(desc) > 30 and not _is_junk(desc):
                return {"description": desc, "flag": None}

    # fallback: first substantial paragraph
    for p in soup.find_all("p"):
        txt = p.get_text(" ", strip=True)
        if len(txt) > 60 and not _is_junk(txt):
            return {"description": txt[:300], "flag": None}

    return {"description": None, "flag": "No description found — verify manually"}
