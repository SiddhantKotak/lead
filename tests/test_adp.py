"""Tests for ADP Workforce Now careers integration (cid extraction + parsing)."""
from pipeline.facilities.sources.adp import extract_adp_cid, parse_adp_requisitions


class TestExtractAdpCid:
    def test_uuid_cid_from_recruitment_url(self):
        html = ('href="https://workforcenow.adp.com/mascsr/default/mdf/recruitment/'
                'recruitment.html?cid=57bbe6db-d029-465a-b748-97dd1b9000dd&ccId=19000101_000001"')
        assert extract_adp_cid(html) == "57bbe6db-d029-465a-b748-97dd1b9000dd"

    def test_prefers_uuid_over_short_cid(self):
        html = "cid=19000101 ... recruitment.html?cid=57bbe6db-d029-465a-b748-97dd1b9000dd"
        assert extract_adp_cid(html) == "57bbe6db-d029-465a-b748-97dd1b9000dd"

    def test_no_cid_returns_none(self):
        assert extract_adp_cid("<html>no adp here</html>") is None


class TestParseAdpRequisitions:
    def _req(self, title, city, state):
        return {"requisitionTitle": title,
                "requisitionLocations": [{"address": {
                    "cityName": city,
                    "countrySubdivisionLevel1": {"codeValue": state}}}]}

    def test_basic_requisition(self):
        out = parse_adp_requisitions([self._req("Production Operator", "Las Vegas", "NV")])
        assert out == [{"title": "Production Operator", "location": "Las Vegas, NV"}]

    def test_missing_location_yields_empty_string(self):
        out = parse_adp_requisitions([{"requisitionTitle": "Forklift Driver"}])
        assert out == [{"title": "Forklift Driver", "location": ""}]

    def test_multiple_locations_expand(self):
        req = {"requisitionTitle": "Warehouse Lead", "requisitionLocations": [
            {"address": {"cityName": "Appleton", "countrySubdivisionLevel1": {"codeValue": "WI"}}},
            {"address": {"cityName": "Chippewa Falls", "countrySubdivisionLevel1": {"codeValue": "WI"}}},
        ]}
        out = parse_adp_requisitions([req])
        assert {o["location"] for o in out} == {"Appleton, WI", "Chippewa Falls, WI"}

    def test_state_falls_back_to_shortname(self):
        req = {"requisitionTitle": "Operator", "requisitionLocations": [
            {"address": {"cityName": "Reno",
                         "countrySubdivisionLevel1": {"shortName": "NV"}}}]}
        out = parse_adp_requisitions([req])
        assert out[0]["location"] == "Reno, NV"
