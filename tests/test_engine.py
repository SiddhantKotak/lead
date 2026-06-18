"""Tests for the tiered-union orchestration (sources injected, no network)."""
from pipeline.facilities.models import FacilityHit
from pipeline.facilities.engine import get_facilities


def H(city, state, type_, source):
    return FacilityHit(city=city, state=state, type=type_, source=source)


def make_fetchers(sec=None, jobs=None, locations=None, calls=None):
    def fetch_sec(company):
        if calls is not None:
            calls.append("sec")
        return (sec or [], [])

    def fetch_jobs(company, base_url, careers_url):
        if calls is not None:
            calls.append("jobs")
        return (jobs or [], [])

    def fetch_locations(base_url):
        if calls is not None:
            calls.append("locations")
        return (locations or [], [])

    return dict(fetch_sec=fetch_sec, fetch_jobs=fetch_jobs, fetch_locations=fetch_locations)


def test_high_signal_sources_used_and_locations_skipped():
    calls = []
    f = make_fetchers(sec=[H("Omaha", "NE", "Plant", "sec")], calls=calls)
    res = get_facilities("Conagra", "https://x.com", **f)
    assert [(x.city, x.type) for x in res.facilities] == [("Omaha", "Plant")]
    assert "locations" not in calls   # tier-2 fallback not triggered


def test_locations_fallback_when_high_signal_empty():
    calls = []
    f = make_fetchers(locations=[H("Reading", "PA", "DC", "locations")], calls=calls)
    res = get_facilities("Boscov", "https://x.com", **f)
    assert "locations" in calls
    assert res.facilities[0].city == "Reading"


def test_cross_source_confirmation_is_high_confidence():
    f = make_fetchers(sec=[H("Omaha", "NE", "Plant", "sec")],
                      jobs=[H("Omaha", "NE", "Plant", "ats")])
    res = get_facilities("Conagra", "https://x.com", **f)
    assert len(res.facilities) == 1
    assert res.facilities[0].confidence == "High"
    assert set(res.facilities[0].sources) == {"sec", "ats"}


def test_nothing_found_flags_and_empty():
    f = make_fetchers()
    res = get_facilities("Lipton", "https://x.com", **f)
    assert res.facilities == []
    assert any("no" in fl.lower() for fl in res.flags)


def test_sources_used_recorded():
    f = make_fetchers(sec=[H("Omaha", "NE", "Plant", "sec")])
    res = get_facilities("Conagra", "https://x.com", **f)
    assert "sec" in res.sources_used and "jobs" in res.sources_used
