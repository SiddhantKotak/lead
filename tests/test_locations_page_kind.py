"""Tests for page-type-aware locations extraction.

A dedicated facilities/operations page is ABOUT shipping sites, so its cities are
facilities even without a per-line type word. A store-locator page is the
opposite — drop it entirely. Ambiguous pages fall back to strict per-line classify.
"""
from pipeline.facilities.sources.locations_page import (
    page_kind, extract_facilities_page,
)


class TestPageKind:
    def test_facilities_page(self):
        assert page_kind("https://x.com/our-facilities",
                         "Our Manufacturing & Distribution Sites") == "facilities"

    def test_store_locator_page(self):
        assert page_kind("https://x.com/store-locator",
                         "Find a store near you. Retail locations.") == "stores"

    def test_ambiguous_page(self):
        assert page_kind("https://x.com/about", "Welcome to our company.") == "unknown"

    def test_store_signal_wins_over_weak_facility_word(self):
        assert page_kind("https://x.com/store-finder",
                         "Find a retail store. We also ship from our warehouse.") == "stores"


class TestExtractFacilitiesPage:
    def test_bare_cities_accepted_on_facilities_page(self):
        text = "Manufacturing Sites: Front Royal, VA. High Point, NC. Mt. Clemens, MI."
        out = {(h.city, h.state) for h in extract_facilities_page(text)}
        assert out == {("Front Royal", "VA"), ("High Point", "NC"), ("Mt. Clemens", "MI")}

    def test_store_line_still_dropped_on_facilities_page(self):
        text = "Plant in Troy, OH. Our retail store in Wilmington, DE."
        out = {h.city for h in extract_facilities_page(text)}
        assert out == {"Troy"}

    def test_per_line_type_still_wins(self):
        hits = extract_facilities_page("distribution center in Memphis, TN")
        assert hits[0].type == "DC"

    def test_bare_city_gets_unknown_type(self):
        hits = extract_facilities_page("Omaha, NE")
        assert hits[0].type == "Unknown" and hits[0].source == "locations"
