"""Shared web fetch helpers: fast static fetch + JS-rendered fallback."""
from __future__ import annotations

import httpx

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0 Safari/537.36")
HEADERS = {"User-Agent": UA, "Accept-Language": "en-US,en;q=0.9"}


def fetch_static(url: str, timeout: float = 10.0) -> tuple[int, str]:
    """Plain HTTP GET. Returns (status_code, html). 0 on transport error."""
    try:
        r = httpx.get(url, headers=HEADERS, follow_redirects=True, timeout=timeout)
        return r.status_code, r.text
    except Exception:
        return 0, ""


def fetch_rendered(url: str, timeout_ms: int = 15000, wait: str = "domcontentloaded") -> str:
    """Render a JS-heavy page with headless Chromium. Returns HTML ('' on error).

    Used for careers pages (Workday/Greenhouse/etc.) that load via JS.
    Imported lazily so the static path has no Playwright dependency.
    """
    try:
        from playwright.sync_api import sync_playwright
    except Exception:
        return ""
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            page = browser.new_page(user_agent=UA)
            page.goto(url, timeout=timeout_ms, wait_until=wait)
            # Bounded settle: let late JS inject content (locations, job lists)
            # without hanging forever on sites that never go fully idle.
            try:
                page.wait_for_load_state("networkidle", timeout=6000)
            except Exception:
                page.wait_for_timeout(2500)
            html = page.content()
            browser.close()
            return html
    except Exception:
        return ""
