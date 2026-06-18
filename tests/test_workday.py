"""Tests for Workday careers integration (URL parsing + posting normalization)."""
from pipeline.facilities.sources.workday import parse_workday_url, normalize_postings


class TestParseWorkdayUrl:
    def test_standard_url(self):
        assert parse_workday_url(
            "https://conagra.wd5.myworkdayjobs.com/en-US/conagra_careers"
        ) == ("conagra", "wd5", "conagra_careers")

    def test_url_without_locale(self):
        assert parse_workday_url(
            "https://acme.wd1.myworkdayjobs.com/External"
        ) == ("acme", "wd1", "External")

    def test_trailing_slash(self):
        assert parse_workday_url(
            "https://acme.wd3.myworkdayjobs.com/en-US/Careers/"
        ) == ("acme", "wd3", "Careers")

    def test_non_workday_url_is_none(self):
        assert parse_workday_url("https://boards.greenhouse.io/acme") is None


class TestNormalizePostings:
    def test_locationstext_mapped_to_location(self):
        out = normalize_postings([
            {"title": "Warehouse Associate", "locationsText": "Omaha, NE"},
        ])
        assert out == [{"title": "Warehouse Associate", "location": "Omaha, NE"}]

    def test_missing_fields_default_empty(self):
        out = normalize_postings([{"title": "Plant Operator"}])
        assert out == [{"title": "Plant Operator", "location": ""}]

    def test_multi_location_text_passed_through(self):
        # "2 Locations" won't parse to a city downstream; that's handled there
        out = normalize_postings([{"title": "Forklift", "locationsText": "2 Locations"}])
        assert out[0]["location"] == "2 Locations"
