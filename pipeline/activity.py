"""
Activity-recency — the scorecard's 4th signal.

The pure core `latest_post_age_days` finds how many days since a contact's most
recent LinkedIn post/repost. `fetch_activity_days` is the network wrapper that
runs the harvestapi posts actor and computes the age against 'now'.
"""
from __future__ import annotations

import os
import time

from .apify_client import run_actor

POSTS_ACTOR = "harvestapi~linkedin-profile-posts"
_DAY_MS = 86_400_000


def _post_timestamp(post: dict) -> int | None:
    for key in ("postedAt", "repostedAt"):
        node = post.get(key) or {}
        ts = node.get("timestamp")
        if isinstance(ts, (int, float)):
            return int(ts)
    return None


def latest_post_age_days(posts: list[dict], now_ms: int) -> int | None:
    """Days since the most recent dated post/repost, or None if none are dated."""
    stamps = [t for t in (_post_timestamp(p) for p in posts) if t is not None]
    if not stamps:
        return None
    age_ms = now_ms - max(stamps)
    return max(0, int(age_ms // _DAY_MS))


def fetch_activity_days(profile_url: str, max_posts: int = 5,
                        now_ms: int | None = None) -> int | None:
    """Run the posts actor for one profile and return days-since-last-activity,
    or None (unknown) on no posts / no key / error."""
    if not profile_url or not os.getenv("APIFY_TOKEN"):
        return None
    posts = run_actor(POSTS_ACTOR, {"targetUrls": [profile_url], "maxPosts": max_posts})
    if not posts:
        return None
    if now_ms is None:
        now_ms = int(time.time() * 1000)
    return latest_post_age_days(posts, now_ms)
