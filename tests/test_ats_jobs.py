"""Tests for ATS job-posting -> facility hit parsing (pure, no network)."""
from pipeline.facilities.sources.ats_jobs import postings_to_hits


def test_warehouse_role_becomes_warehouse_hit():
    hits = postings_to_hits([{"title": "Warehouse Associate", "location": "Memphis, TN"}])
    assert len(hits) == 1
    assert hits[0].city == "Memphis" and hits[0].state == "TN"
    assert hits[0].type == "Warehouse"
    assert hits[0].source == "ats"


def test_plant_role_becomes_plant_hit():
    hits = postings_to_hits([{"title": "Production Operator", "location": "Omaha, NE"}])
    assert hits[0].type == "Plant"


def test_distribution_role_becomes_dc_hit():
    hits = postings_to_hits([{"title": "Distribution Center Supervisor", "location": "Edgerton, KS"}])
    assert hits[0].type == "DC"


def test_operating_role_without_facility_word_is_unknown_type():
    hits = postings_to_hits([{"title": "Operations Manager", "location": "Troy, OH"}])
    assert len(hits) == 1 and hits[0].type == "Unknown"


def test_retail_role_is_excluded():
    hits = postings_to_hits([{"title": "Retail Sales Associate", "location": "Wilmington, DE"}])
    assert hits == []


def test_unparseable_location_is_excluded():
    hits = postings_to_hits([{"title": "Warehouse Lead", "location": "Remote"}])
    assert hits == []


def test_mixed_batch_keeps_only_operating_with_locations():
    hits = postings_to_hits([
        {"title": "Warehouse Associate", "location": "Memphis, TN"},
        {"title": "Beauty Advisor", "location": "New York, NY"},
        {"title": "Forklift Operator", "location": "Remote"},
    ])
    assert len(hits) == 1 and hits[0].city == "Memphis"
