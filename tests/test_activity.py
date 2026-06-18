"""Tests for activity-recency computation (the scorecard's 4th signal)."""
from pipeline.activity import latest_post_age_days

DAY = 86_400_000  # ms in a day


def post(ts):
    return {"postedAt": {"timestamp": ts}}


def test_single_post_age_in_days():
    now = 1_000_000_000_000
    assert latest_post_age_days([post(now - 5 * DAY)], now_ms=now) == 5


def test_uses_most_recent_post():
    now = 1_000_000_000_000
    posts = [post(now - 90 * DAY), post(now - 10 * DAY), post(now - 200 * DAY)]
    assert latest_post_age_days(posts, now_ms=now) == 10


def test_no_posts_returns_none():
    assert latest_post_age_days([], now_ms=1_000_000_000_000) is None


def test_post_without_timestamp_is_skipped():
    now = 1_000_000_000_000
    posts = [{"content": "no date here"}, post(now - 3 * DAY)]
    assert latest_post_age_days(posts, now_ms=now) == 3


def test_repost_timestamp_used_when_no_postedat():
    now = 1_000_000_000_000
    posts = [{"repostedAt": {"timestamp": now - 7 * DAY}}]
    assert latest_post_age_days(posts, now_ms=now) == 7


def test_all_undated_returns_none():
    assert latest_post_age_days([{"content": "x"}, {"foo": "bar"}], now_ms=1) is None
