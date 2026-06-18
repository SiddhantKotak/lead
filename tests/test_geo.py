"""Tests for city/state parsing used by all facility sources."""
from pipeline.facilities.geo import parse_city_state


def test_city_state_abbrev():
    assert parse_city_state("Omaha, NE") == ("Omaha", "NE")


def test_full_state_name_maps_to_abbrev():
    assert parse_city_state("Omaha, Nebraska") == ("Omaha", "NE")


def test_multiword_city():
    assert parse_city_state("Front Royal, VA") == ("Front Royal", "VA")


def test_trailing_country_is_ignored():
    assert parse_city_state("Columbus, OH, United States") == ("Columbus", "OH")


def test_street_prefix_is_stripped():
    assert parse_city_state("123 Mattox Road, Riverside, MO") == ("Riverside", "MO")


def test_tenure_prefix_is_stripped():
    # 10-K property tables prefix locations with Owned/Leased
    assert parse_city_state("Leased Prattville, AL") == ("Prattville", "AL")
    assert parse_city_state("Owned Crystal City, MO") == ("Crystal City", "MO")


def test_heading_word_prefix_is_stripped():
    assert parse_city_state("Locations Front Royal, VA") == ("Front Royal", "VA")


def test_no_state_returns_none():
    assert parse_city_state("Remote") is None


def test_invalid_state_returns_none():
    assert parse_city_state("Springfield, XX") is None
