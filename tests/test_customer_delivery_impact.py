
import unittest

from pipelines.recovery_simulator import evaluate_customer_delivery


class CustomerDeliveryImpactTests(unittest.TestCase):

    def setUp(self):
        self.data = {
            "customers": [
                {
                    "customerId": "CUS-001",
                    "name": "ABC Industrial Solutions",
                    "priority": "high"
                }
            ],
            "customerOrders": [
                {
                    "customerOrderId": "CO-001",
                    "customerId": "CUS-001",
                    "deliveryDate": "2026-11-10T00:00:00Z"
                }
            ],
            "productionOrders": [
                {
                    "productionOrderId": "PROD-001",
                    "customerOrderId": "CO-001",
                    "plannedEndDate": "2026-11-08T00:00:00Z",
                    "status": "planned"
                }
            ]
        }

    def test_production_on_time_without_shortage(self):
        result = evaluate_customer_delivery(
            self.data, []
        )

        self.assertEqual(result[0]["status"], "ON_TRACK")
        self.assertEqual(result[0]["projectedDelayDays"], 0)

    def test_production_completion_after_commitment(self):
        self.data["productionOrders"][0]["plannedEndDate"] = (
            "2026-11-18T00:00:00Z"
        )

        result = evaluate_customer_delivery(
            self.data, []
        )

        self.assertEqual(result[0]["status"], "DELAYED")
        self.assertEqual(result[0]["projectedDelayDays"], 8)

    def test_shortage_makes_delivery_at_risk(self):
        shortages = [{
            "reference": "PROD-001",
            "date": "2026-11-01",
            "incrementalShortage": 20,
            "cumulativeShortage": 20
        }]

        result = evaluate_customer_delivery(
            self.data, shortages
        )

        self.assertEqual(result[0]["status"], "AT_RISK")

    def test_missing_delivery_date_returns_unknown(self):
        self.data["customerOrders"][0].pop("deliveryDate")

        result = evaluate_customer_delivery(
            self.data, []
        )

        self.assertEqual(result[0]["status"], "UNKNOWN")


if __name__ == "__main__":
    unittest.main()
