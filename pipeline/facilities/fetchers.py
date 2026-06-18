"""
Real network adapters for the facilities engine. Each returns (hits, flags) and
never raises — a failed source degrades to the others (logged as a flag).

These are thin glue around the unit-tested pure parsers:
  sec_edgar.parse_properties · ats_jobs.postings_to_hits ·
  careers_render.extract_careers_locations/needs_interaction · locations_page.extract_facilities
"""
from __future__ import annotations

import re
import warnings
import httpx
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse

try:
    from bs4 import XMLParsedAsHTMLWarning
    warnings.filterwarnings("ignore", category=XMLParsedAsHTMLWarning)
except Exception:
    pass

from ..web import fetch_static, fetch_rendered
from .sources import sec_edgar, ats_jobs, careers_render, locations_page, workday, adp

SEC_UA = {"User-Agent": "FreightLeadResearch contact@example.com"}


# ── SEC 10-K ─────────────────────────────────────────────────────────────────
def _resolve_cik(company: str) -> str | None:
    try:
        r = httpx.get("https://www.sec.gov/files/company_tickers.json",
                      headers=SEC_UA, timeout=20)
        data = r.json()
    except Exception:
        return None
    name = re.sub(r"[^a-z0-9 ]", "", company.lower())
    name = re.sub(r"\b(inc|llc|corp|co|company|brands|the|ltd)\b", "", name).strip()
    best = None
    for row in data.values():
        title = re.sub(r"[^a-z0-9 ]", "", row["title"].lower())
        if name and (name in title or title.startswith(name.split()[0])):
            if name in title:
                return f"{row['cik_str']:010d}"
            best = best or f"{row['cik_str']:010d}"
    return best


def _latest_10k_text(cik: str) -> str:
    sub = httpx.get(f"https://data.sec.gov/submissions/CIK{cik}.json",
                    headers=SEC_UA, timeout=20).json()
    recent = sub["filings"]["recent"]
    for form, acc, doc in zip(recent["form"], recent["accessionNumber"],
                              recent["primaryDocument"]):
        if form == "10-K":
            acc_nodash = acc.replace("-", "")
            url = (f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/"
                   f"{acc_nodash}/{doc}")
            html = httpx.get(url, headers=SEC_UA, timeout=30).text
            return BeautifulSoup(html, "lxml").get_text(" ", strip=True)
    return ""


def fetch_sec(company: str):
    try:
        cik = _resolve_cik(company)
        if not cik:
            return [], ["SEC: no public 10-K filer matched (likely private)"]
        section = sec_edgar.extract_properties_section(_latest_10k_text(cik))
        if not section:
            return [], ["SEC: no Properties section found in 10-K"]
        return sec_edgar.parse_properties(section), []
    except Exception as e:
        return [], [f"SEC: error ({type(e).__name__})"]


# ── Job-mining: ATS-structured, else rendered careers ────────────────────────
def _find_careers_url(base_url: str, careers_url: str | None) -> str | None:
    if careers_url:
        return careers_url
    # 1) anchors on the homepage (static, then rendered)
    status, html = fetch_static(base_url)
    if status != 200 or not html:
        html = fetch_rendered(base_url) or ""
    if html:
        soup = BeautifulSoup(html, "lxml")
        for a in soup.find_all("a", href=True):
            if any(k in (a["href"] + a.get_text()).lower()
                   for k in ["career", "/jobs", "join-us", "join our team", "openings"]):
                return urljoin(base_url, a["href"])
    # 2) common career paths + subdomains (verify each resolves)
    host = urlparse(base_url).netloc.replace("www.", "")
    candidates = [f"{base_url.rstrip('/')}/careers", f"{base_url.rstrip('/')}/careers/",
                  f"{base_url.rstrip('/')}/company/careers",
                  f"https://careers.{host}", f"https://jobs.{host}"]
    for url in candidates:
        s, h = fetch_static(url)
        if s == 200 and h and ("job" in h.lower() or "career" in h.lower()):
            return url
    return None


def _greenhouse(html, careers_url):
    m = re.search(r"boards\.greenhouse\.io/(?:embed/job_board\?for=)?([a-z0-9_]+)", html, re.I)
    if not m:
        return None
    token = m.group(1)
    r = httpx.get(f"https://boards-api.greenhouse.io/v1/boards/{token}/jobs",
                  params={"content": "true"}, timeout=20)
    jobs = r.json().get("jobs", [])
    return [{"title": j.get("title", ""), "location": (j.get("location") or {}).get("name", "")}
            for j in jobs]


def _workday(html, careers_url):
    # the Workday board may be the careers URL itself or linked from it
    wd_url = careers_url if "myworkdayjobs.com" in (careers_url or "") else None
    if not wd_url:
        m = re.search(r"https?://[a-z0-9_-]+\.wd\d+\.myworkdayjobs\.com/[^\s\"'<>]+", html, re.I)
        wd_url = m.group(0) if m else None
    parsed = workday.parse_workday_url(wd_url) if wd_url else None
    if not parsed:
        return None
    tenant, wd, site = parsed
    api = f"https://{tenant}.{wd}.myworkdayjobs.com/wday/cxs/{tenant}/{site}/jobs"
    postings, offset = [], 0
    for _ in range(5):   # up to ~100 postings
        r = httpx.post(api, json={"appliedFacets": {}, "limit": 20,
                                  "offset": offset, "searchText": ""},
                       headers={"Accept": "application/json"}, timeout=25)
        if r.status_code != 200:
            break
        batch = r.json().get("jobPostings", [])
        if not batch:
            break
        postings += batch
        offset += 20
    return workday.normalize_postings(postings) if postings else None


def _adp(html, careers_url):
    # find the ADP cid (UUID) — on the careers page, or after the stale-link redirect
    cid = adp.extract_adp_cid(html)
    if not cid:
        m = re.search(r"https?://workforcenow\.adp\.com/[^\s\"'<>]+", html or "")
        if not m:
            return None
        rendered = fetch_rendered(m.group(0).replace("&amp;", "&")) or ""
        cid = adp.extract_adp_cid(rendered)
    if not cid:
        return None
    api = ("https://workforcenow.adp.com/mascsr/default/careercenter/public/events/"
           f"staffing/v1/job-requisitions?cid={cid}&timeZoneOffset=0&$top=100")
    r = httpx.get(api, headers={"User-Agent": "Mozilla/5.0",
                                "Accept": "application/json"}, timeout=30)
    if r.status_code != 200:
        return None
    reqs = r.json().get("jobRequisitions", [])
    return adp.parse_adp_requisitions(reqs) if reqs else None


def _lever(html):
    m = re.search(r"jobs\.lever\.co/([a-z0-9_-]+)", html, re.I)
    if not m:
        return None
    r = httpx.get(f"https://api.lever.co/v0/postings/{m.group(1)}",
                  params={"mode": "json"}, timeout=20)
    return [{"title": j.get("text", ""),
             "location": (j.get("categories") or {}).get("location", "")}
            for j in r.json()]


def fetch_jobs(company: str, base_url: str, careers_url: str | None = None):
    try:
        url = _find_careers_url(base_url, careers_url)
        if not url:
            return [], ["Jobs: no careers page found"]
        status, html = fetch_static(url)
        if status != 200 or not html:
            html = fetch_rendered(url) or ""
        # structured ATS first (Greenhouse / Lever / Workday / ADP)
        for adapter in (lambda: _greenhouse(html, url), lambda: _lever(html),
                        lambda: _workday(html, url), lambda: _adp(html, url)):
            try:
                postings = adapter()
            except Exception:
                postings = None
            if postings:
                return ats_jobs.postings_to_hits(postings), []
        # rendered-careers fallback for custom sites
        rendered = fetch_rendered(url) or html
        text = BeautifulSoup(rendered, "lxml").get_text(" ", strip=True)
        hits = careers_render.extract_careers_locations(text)
        if not hits and careers_render.needs_interaction(text, 0):
            return [], ["Jobs: careers page needs search/pagination — flagged for review"]
        return hits, []
    except Exception as e:
        return [], [f"Jobs: error ({type(e).__name__})"]


# ── Own-site locations page (fallback) ───────────────────────────────────────
LOCATION_HINTS = ["location", "facilit", "warehouse", "distribution", "plant",
                  "manufactur", "our-network", "where-we"]


def fetch_locations(base_url: str):
    try:
        base = base_url.rstrip("/")
        host = urlparse(base).netloc

        def discover(html):
            out = []
            for a in BeautifulSoup(html, "lxml").find_all("a", href=True):
                if any(h in (a["href"] + a.get_text()).lower() for h in LOCATION_HINTS):
                    full = urljoin(base, a["href"])
                    if urlparse(full).netloc == host and full not in out:
                        out.append(full)
            return out

        status, home = fetch_static(base)
        if status != 200 or not home:
            home = fetch_rendered(base) or ""
        links = discover(home)
        # JS-rendered nav: if static found no location links, render and re-scan.
        if not links:
            rendered = fetch_rendered(base)
            if rendered:
                links = discover(rendered)
        hits = []
        for url in links[:5]:
            s, html = fetch_static(url)
            if s != 200 or not html:
                html = fetch_rendered(url) or ""
            text = BeautifulSoup(html, "lxml").get_text(" ", strip=True)
            kind = locations_page.page_kind(url, text)
            if kind == "stores":
                continue   # store locator -> never a shipping facility
            elif kind == "facilities":
                hits += locations_page.extract_facilities_page(text)
            else:
                hits += locations_page.extract_facilities(text)  # strict
        return hits, ([] if hits else ["Locations: no shipping facility on site"])
    except Exception as e:
        return [], [f"Locations: error ({type(e).__name__})"]
