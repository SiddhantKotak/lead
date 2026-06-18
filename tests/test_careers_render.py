"""
Tests for the rendered-careers fallback (custom / non-ATS sites).

extract_careers_locations(text): from rendered careers text, pull facility cities
that appear in an OPERATING-role context (warehouse/plant/distribution jobs) and
drop retail/sales/corporate ones.

needs_interaction(text, n_hits): flag pages that hide their listings behind
search/pagination/scroll so we flag-for-review instead of guessing.
"""
from pipeline.facilities.sources.careers_render import (
    extract_careers_locations, needs_interaction,
)


class TestExtractCareersLocations:
    def test_warehouse_job_yields_facility(self):
        hits = extract_careers_locations("Warehouse Associate — Memphis, TN — Apply now")
        assert len(hits) == 1
        assert hits[0].city == "Memphis" and hits[0].state == "TN"
        assert hits[0].type == "Warehouse" and hits[0].source == "careers"

    def test_plant_job_yields_plant(self):
        hits = extract_careers_locations("Production Supervisor, Omaha, NE")
        assert hits[0].type == "Plant"

    def test_retail_job_is_dropped(self):
        hits = extract_careers_locations("Sales Associate — Wilmington, DE")
        assert hits == []

    def test_location_without_operating_role_is_dropped(self):
        # a bare city with no operating-role context nearby
        hits = extract_careers_locations("Our team gathers in Reading, PA each year.")
        assert hits == []

    def test_multiple_postings(self):
        text = ("Forklift Operator - Memphis, TN. "
                "Beauty Advisor - New York, NY. "
                "Distribution Lead - Edgerton, KS.")
        cities = {h.city for h in extract_careers_locations(text)}
        assert cities == {"Memphis", "Edgerton"}


class TestNeedsInteraction:
    def test_search_interface_with_no_hits_flags(self):
        text = "Search jobs by keyword and location. Use filters to find roles."
        assert needs_interaction(text, n_hits=0) is True

    def test_load_more_with_no_hits_flags(self):
        assert needs_interaction("Showing 0 of 240 jobs. Load more", n_hits=0) is True

    def test_results_present_does_not_flag(self):
        assert needs_interaction("Warehouse Associate Memphis, TN", n_hits=3) is False

    def test_no_signals_no_hits_does_not_flag(self):
        # plain page, nothing found, no interaction signals -> just empty, not a flag
        assert needs_interaction("About our company history.", n_hits=0) is False
