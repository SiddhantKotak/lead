"""Thin Apify REST helper — run an actor synchronously and get dataset items."""
from __future__ import annotations

import os
import httpx


def run_actor(actor: str, payload: dict, timeout: float = 400.0) -> list:
    """Run an Apify actor and return its dataset items (list). [] on error."""
    token = os.getenv("APIFY_TOKEN")
    if not token:
        return []
    url = f"https://api.apify.com/v2/acts/{actor}/run-sync-get-dataset-items"
    try:
        r = httpx.post(url, params={"token": token}, json=payload, timeout=timeout)
        if r.status_code < 300:
            data = r.json()
            return data if isinstance(data, list) else []
        return []
    except Exception:
        return []
