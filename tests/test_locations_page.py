"""Tests for own-site locations-page text parsing (pure, no network)."""
from pipeline.facilities.sources.locations_page import extract_facilities


def test_distribution_center_extracted_as_dc():
    hits = extract_facilities("Our distribution center in Memphis, TN serves the region.")
    assert len(hits) == 1
    assert hits[0].city == "Memphis" and hits[0].state == "TN" and hits[0].type == "DC"
    assert hits[0].source == "locations"


def test_plant_extracted():
    hits = extract_facilities("The manufacturing plant located in Troy, OH.")
    assert hits[0].type == "Plant"


def test_retail_store_is_dropped():
    hits = extract_facilities("Visit our store in Wilmington, DE today!")
    assert hits == []


def test_bare_city_without_facility_context_dropped():
    hits = extract_facilities("Headquartered in Reading, PA.")
    assert hits == []


def test_multiple_facilities_extracted():
    text = ("We operate a warehouse in Memphis, TN and a co-packer in Omaha, NE. "
            "Our retail store in Wilmington, DE is open daily.")
    hits = extract_facilities(text)
    cities = {h.city for h in hits}
    assert cities == {"Memphis", "Omaha"}   # store dropped
