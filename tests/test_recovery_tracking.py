import unittest

from pipelines.recovery_simulator import (
    calculate_recovery_episodes
)


class RecoveryTrackingTests(unittest.TestCase):

    def test_shipment_receipt_resolves_shortage(self):
        movements = [
            {
                "date": "2026-11-01",
                "type": "production_consumption",
                "productId": "RM-001",
                "locationId": "LOC-001",
                "quantity": 100,
                "before": 80,
                "after": -20,
                "reference": "PROD-001"
            },
            {
                "date": "2026-11-03",
                "type": "shipment_receipt",
                "productId": "RM-001",
                "locationId": "LOC-001",
                "quantity": 100,
                "before": -20,
                "after": 80,
                "reference": "SHIP-001"
            }
        ]

        episodes = calculate_recovery_episodes(movements)

        self.assertEqual(len(episodes), 1)
        self.assertEqual(episodes[0]["status"], "RECOVERED")
        self.assertEqual(
            episodes[0]["recoveryDate"],
            "2026-11-03"
        )
        self.assertEqual(
            episodes[0]["recoveryReference"],
            "SHIP-001"
        )

    def test_receipt_at_another_location_does_not_resolve_shortage(self):
        movements = [
            {
                "date": "2026-11-01",
                "type": "production_consumption",
                "productId": "RM-001",
                "locationId": "LOC-001",
                "quantity": 100,
                "before": 80,
                "after": -20,
                "reference": "PROD-001"
            },
            {
                "date": "2026-11-02",
                "type": "shipment_receipt",
                "productId": "RM-001",
                "locationId": "LOC-002",
                "quantity": 50,
                "before": 15,
                "after": 65,
                "reference": "SHIP-002"
            }
        ]

        episodes = calculate_recovery_episodes(movements)

        self.assertEqual(len(episodes), 1)
        self.assertEqual(episodes[0]["status"], "UNRESOLVED")
        self.assertIsNone(episodes[0]["recoveryDate"])

    def test_multiple_shortage_movements_are_tracked(self):
        movements = [
            {
                "date": "2026-11-01",
                "type": "production_consumption",
                "productId": "RM-001",
                "locationId": "LOC-001",
                "quantity": 100,
                "before": 80,
                "after": -20,
                "reference": "PROD-001"
            },
            {
                "date": "2026-11-05",
                "type": "production_consumption",
                "productId": "RM-001",
                "locationId": "LOC-001",
                "quantity": 20,
                "before": -20,
                "after": -40,
                "reference": "PROD-002"
            },
            {
                "date": "2026-11-20",
                "type": "shipment_receipt",
                "productId": "RM-001",
                "locationId": "LOC-001",
                "quantity": 100,
                "before": -40,
                "after": 60,
                "reference": "SHIP-001"
            }
        ]

        episodes = calculate_recovery_episodes(movements)

        self.assertEqual(len(episodes), 1)
        self.assertEqual(episodes[0]["maximumShortage"], 40)
        self.assertEqual(
            episodes[0]["shortageMovements"],
            ["PROD-001", "PROD-002"]
        )
        self.assertEqual(episodes[0]["status"], "RECOVERED")

    def test_multiple_recovery_episodes_are_tracked(self):
        movements = [
            {
                "date": "2026-11-01",
                "type": "production_consumption",
                "productId": "RM-001",
                "locationId": "LOC-001",
                "quantity": 100,
                "before": 80,
                "after": -20,
                "reference": "PROD-001"
            },
            {
                "date": "2026-11-03",
                "type": "shipment_receipt",
                "productId": "RM-001",
                "locationId": "LOC-001",
                "quantity": 30,
                "before": -20,
                "after": 10,
                "reference": "SHIP-001"
            },
            {
                "date": "2026-11-05",
                "type": "production_consumption",
                "productId": "RM-001",
                "locationId": "LOC-001",
                "quantity": 20,
                "before": 10,
                "after": -10,
                "reference": "PROD-002"
            },
            {
                "date": "2026-11-08",
                "type": "transfer_in",
                "productId": "RM-001",
                "locationId": "LOC-001",
                "quantity": 20,
                "before": -10,
                "after": 10,
                "reference": "TR-001"
            }
        ]

        episodes = calculate_recovery_episodes(movements)

        self.assertEqual(len(episodes), 2)
        self.assertEqual(
            [episode["status"] for episode in episodes],
            ["RECOVERED", "RECOVERED"]
        )
        self.assertEqual(
            episodes[0]["recoveryDate"],
            "2026-11-03"
        )
        self.assertEqual(
            episodes[1]["recoveryDate"],
            "2026-11-08"
        )


if __name__ == "__main__":
    unittest.main()