"""Tests for aggregation: normalize -> dedup -> type resolution -> confidence."""
from pipeline.facilities.models import FacilityHit
from pipeline.facilities.aggregate import merge


def hit(city, state, type_, source, context=""):
    return FacilityHit(city=city, state=state, type=type_, source=source, context=context)


def test_single_hit_passes_through():
    out = merge([hit("Omaha", "NE", "Plant", "sec")])
    assert len(out) == 1
    assert out[0].city == "Omaha" and out[0].state == "NE" and out[0].type == "Plant"


def test_dedup_same_city_merges_sources():
    out = merge([hit("Omaha", "NE", "Plant", "sec"),
                 hit("omaha", "NE", "Plant", "ats")])
    assert len(out) == 1
    assert set(out[0].sources) == {"sec", "ats"}


def test_two_sources_give_high_confidence():
    out = merge([hit("Omaha", "NE", "DC", "ats"),
                 hit("Omaha", "NE", "DC", "locations")])
    assert out[0].confidence == "High"


def test_sec_alone_is_high_confidence():
    out = merge([hit("Omaha", "NE", "Plant", "sec")])
    assert out[0].confidence == "High"


def test_single_non_sec_source_is_medium():
    out = merge([hit("Memphis", "TN", "DC", "ats")])
    assert out[0].confidence == "Medium"


def test_type_resolution_prefers_most_specific():
    # Plant is more specific than Warehouse
    out = merge([hit("Troy", "OH", "Warehouse", "ats"),
                 hit("Troy", "OH", "Plant", "locations")])
    assert out[0].type == "Plant"


def test_city_is_normalized_titlecase():
    out = merge([hit("front royal", "va", "Plant", "sec")])
    assert out[0].city == "Front Royal" and out[0].state == "VA"


def test_distinct_cities_kept_separate():
    out = merge([hit("Omaha", "NE", "Plant", "sec"),
                 hit("Memphis", "TN", "DC", "ats")])
    assert len(out) == 2
