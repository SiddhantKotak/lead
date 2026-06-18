"""Tests for the relevance filter — the 'no stores, no wrong data' guarantee."""
from pipeline.facilities.relevance import classify, is_operating_role


class TestClassify:
    def test_distribution_center_is_dc(self):
        assert classify("Columbus, OH distribution center") == "DC"

    def test_fulfillment_is_dc(self):
        assert classify("Edgerton, KS fulfillment center") == "DC"

    def test_warehouse_is_warehouse(self):
        assert classify("our warehouse in Memphis, TN") == "Warehouse"

    def test_manufacturing_plant_is_plant(self):
        assert classify("Omaha manufacturing plant") == "Plant"

    def test_factory_is_plant(self):
        assert classify("the factory site") == "Plant"

    def test_copacker_is_copacker(self):
        assert classify("co-packer facility") == "Co-packer"

    def test_retail_store_is_dropped(self):
        assert classify("Boscov's store, Wilmington DE") is None

    def test_boutique_is_dropped(self):
        assert classify("flagship boutique") is None

    def test_outlet_is_dropped(self):
        assert classify("premium outlet mall location") is None

    def test_bare_location_with_no_signal_is_dropped(self):
        assert classify("Reading, PA") is None

    def test_corporate_office_alone_is_dropped(self):
        assert classify("corporate office") is None

    def test_office_with_distribution_is_kept(self):
        # an office co-located with distribution still counts
        assert classify("corporate office and distribution center") == "DC"

    def test_future_greenfield_facility_is_dropped(self):
        # a planned/future site is not an operating facility yet
        assert classify("designated for future Greenfield manufacturing facilities") is None

    def test_planned_facility_is_dropped(self):
        assert classify("a planned distribution center") is None


class TestIsOperatingRole:
    def test_warehouse_supervisor_is_operating(self):
        assert is_operating_role("Warehouse Supervisor") is True

    def test_distribution_manager_is_operating(self):
        assert is_operating_role("Distribution Center Manager") is True

    def test_production_operator_is_operating(self):
        assert is_operating_role("Production Operator") is True

    def test_beauty_advisor_is_not_operating(self):
        assert is_operating_role("Beauty Advisor") is False

    def test_sales_associate_is_not_operating(self):
        assert is_operating_role("Retail Sales Associate") is False

    def test_cashier_is_not_operating(self):
        assert is_operating_role("Cashier") is False

    def test_software_engineer_is_not_operating(self):
        assert is_operating_role("Senior Software Engineer") is False

    def test_sales_operations_is_not_operating(self):
        # 'Sales Operations' is a corporate office role, not a facility role
        assert is_operating_role("Director Sales Operations") is False

    def test_plant_operations_still_operating(self):
        assert is_operating_role("Plant Operations Manager") is True
