"""Tests for SEC 10-K 'Properties' section parsing (pure, no network).

10-Ks usually spell out full state names ('Omaha, Nebraska'), so the parser must
handle those in addition to 2-letter codes.
"""
from pipeline.facilities.sources.sec_edgar import parse_properties, extract_properties_section


class TestExtractPropertiesSection:
    def test_picks_body_section_not_table_of_contents(self):
        text = (
            "Item 2 Properties 22 Item 3 Legal Proceedings 23 Item 4 Mine 24 "  # TOC
            "PART I "
            "Item 2. Properties. We operate a manufacturing plant in Omaha, Nebraska. "  # body
            "Item 3. Legal Proceedings. We are party to litigation."
        )
        section = extract_properties_section(text)
        assert "Omaha, Nebraska" in section
        assert "Legal Proceedings. We are party" not in section

    def test_no_properties_returns_empty(self):
        assert extract_properties_section("Item 1 Business. Item 3 Legal.") == ""


def test_full_state_name_plant():
    hits = parse_properties("We operate manufacturing plants in Omaha, Nebraska.")
    assert len(hits) == 1
    assert hits[0].city == "Omaha" and hits[0].state == "NE"
    assert hits[0].type == "Plant" and hits[0].source == "sec"


def test_multiple_full_state_facilities():
    text = "Our distribution centers are located in Memphis, Tennessee and Troy, Ohio."
    out = {(h.city, h.state, h.type) for h in parse_properties(text)}
    assert out == {("Memphis", "TN", "DC"), ("Troy", "OH", "DC")}


def test_two_letter_code_supported():
    hits = parse_properties("warehouse in Edgerton, KS")
    assert hits[0].city == "Edgerton" and hits[0].state == "KS" and hits[0].type == "Warehouse"


def test_office_without_facility_type_is_dropped():
    hits = parse_properties("We lease office space in New York, New York.")
    assert hits == []


def test_non_state_word_is_ignored():
    hits = parse_properties("Our plant serves the Greater Region, Worldwide.")
    assert hits == []


def test_state_name_list_is_not_parsed_as_cities():
    # a list of states-of-operation must NOT become "Arkansas, CA" etc.
    hits = parse_properties("We operate plants in Arkansas, California, Colorado and Illinois.")
    assert hits == []
