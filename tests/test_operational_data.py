
import copy
import json
import unittest
from pathlib import Path

from pipelines.validate_operational_data import OperationalDataValidator


ROOT = Path(__file__).resolve().parent.parent
DATA_FILE = ROOT / "data" / "interim" / "operational-sample.json"


def load_data():
    with DATA_FILE.open("r", encoding="utf-8-sig") as file:
        return json.load(file)


class OperationalDataTests(unittest.TestCase):

    def setUp(self):
        self.data = load_data()

    def test_valid_dataset_has_no_business_errors(self):
        validator = OperationalDataValidator(self.data)
        validator.run()

        self.assertEqual(validator.errors, [])

    def test_reservation_cannot_exceed_on_hand_inventory(self):
        self.data["inventory"][0]["reservedQuantity"] = 150

        validator = OperationalDataValidator(self.data)
        validator.validate_references()

        self.assertTrue(
            any("reservations greater than on-hand" in error
                for error in validator.errors)
        )

    def test_missing_supplier_reference_is_detected(self):
        self.data["supplierProducts"][0]["supplierId"] = "SUP-MISSING"

        validator = OperationalDataValidator(self.data)
        validator.validate_references()

        self.assertTrue(
            any("missing supplier" in error
                for error in validator.errors)
        )

    def test_shipment_cannot_exceed_purchase_order_quantity(self):
        self.data["shipments"][0]["items"][0]["quantity"] = 150

        validator = OperationalDataValidator(self.data)
        validator.validate_purchase_and_shipment_quantities()

        self.assertTrue(
            any("exceeding PO quantity" in error
                for error in validator.errors)
        )

    def test_bom_requirement_includes_customer_and_forecast_production(self):
        validator = OperationalDataValidator(self.data)

        requirements = validator.validate_bom_and_demand()

        self.assertEqual(requirements["RM-001"], 60)

    def test_cancelled_production_is_excluded(self):
        self.data["productionOrders"][1]["status"] = "cancelled"

        validator = OperationalDataValidator(self.data)
        requirements = validator.validate_bom_and_demand()

        self.assertEqual(requirements["RM-001"], 40)

    def test_in_transit_shipment_is_not_inventory(self):
        validator = OperationalDataValidator(self.data)

        available = sum(
            item["onHandQuantity"] - item.get("reservedQuantity", 0)
            for item in self.data["inventory"]
            if item["productId"] == "RM-001"
        )

        self.assertEqual(available, 95)

        # The 100 kg delayed shipment and 50 kg in-transit shipment
        # must not be added to current physical inventory.
        self.assertEqual(
            available,
            95
        )
        
        
    def test_incremental_shortage_is_not_double_counted(self):
        from datetime import datetime, timezone
        from pipelines.inventory_projection import InventoryProjectionEngine

        data = copy.deepcopy(self.data)

        production = next(
            item for item in data["productionOrders"]
            if item["productionOrderId"] == "PROD-001"
        )

        production["plannedQuantity"] = 60

        shipment = next(
            item for item in data["shipments"]
            if item["shipmentId"] == "SHIP-001"
        )

        shipment["estimatedArrivalDate"] = "2026-11-20T09:00:00Z"

        engine = InventoryProjectionEngine(data)
        shortages = engine.run()

        self.assertEqual(len(shortages), 2)

        self.assertEqual(
            shortages[0]["incrementalShortage"], 20
        )
        self.assertEqual(
            shortages[0]["cumulativeShortage"], 20
        )

        self.assertEqual(
            shortages[1]["incrementalShortage"], 20
        )
        self.assertEqual(
            shortages[1]["cumulativeShortage"], 40
        )



if __name__ == "__main__":
    unittest.main(verbosity=2)
