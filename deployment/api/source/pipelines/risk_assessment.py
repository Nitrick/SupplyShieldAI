
import json
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

try:
    from .inventory_projection import InventoryProjectionEngine
except ImportError:
    from inventory_projection import InventoryProjectionEngine

ROOT = Path(__file__).resolve().parent.parent

DATA_FILE = ROOT / "data" / "interim" / "operational-sample.json"
OUTPUT_FILE = ROOT / "reports" / "data-quality" / "risk-assessment-results.json"


class RiskAssessmentEngine:

    def __init__(self, data):
        self.data = data
        self.production_by_id = {
            item["productionOrderId"]: item
            for item in data["productionOrders"]
        }
        self.customer_orders = {
            item["customerOrderId"]: item
            for item in data["customerOrders"]
        }
        self.customers = {
            item["customerId"]: item
            for item in data["customers"]
        }

    def get_affected_production(self, shortage):
        """
        Resolve the shortage's production reference and identify
        the finished product and associated customer commitment.
        """

        production_id = shortage["reference"]
        production = self.production_by_id.get(production_id)

        if not production:
            return None

        customer_order_id = production.get("customerOrderId")
        customer_order = self.customer_orders.get(customer_order_id)

        customer = None

        if customer_order:
            customer = self.customers.get(
                customer_order["customerId"]
            )

        return {
            "productionOrderId": production_id,
            "finishedProductId": production["productId"],
            "plannedQuantity": production["plannedQuantity"],
            "demandSource": production.get("demandSource"),
            "customerOrderId": customer_order_id,
            "requiredDeliveryDate": (
                customer_order.get("requiredDeliveryDate")
                if customer_order else None
            ),
            "customerId": (
                customer_order.get("customerId")
                if customer_order else None
            ),
            "customerName": customer["name"] if customer else None,
            "customerPriority": customer.get("priority") if customer else None
        }

    def determine_severity(self, affected_production):
        """
        Initial transparent severity policy.

        High:
            A shortage affects production linked to a high-priority
            customer order.

        Medium:
            A shortage affects other production demand.

        This is an initial business policy, not a universal
        supply-chain severity standard.
        """

        if not affected_production:
            return "medium"

        if affected_production["customerPriority"] == "high":
            return "high"

        return "medium"

    def assess(self, shortage_events):
        """
        Aggregate incremental shortages by product and location.
        Preserve the first shortage date and calculate cumulative
        shortage without double-counting.
        """

        grouped = defaultdict(list)

        for shortage in shortage_events:
            key = (
                shortage["productId"],
                shortage["locationId"]
            )
            grouped[key].append(shortage)

        assessments = []

        for (product_id, location_id), events in grouped.items():

            events.sort(key=lambda item: item["date"])

            total_incremental = sum(
                item["incrementalShortage"] for item in events
            )

            maximum_cumulative = max(
                item["cumulativeShortage"] for item in events
            )

            first_event = events[0]

            affected = []

            for event in events:
                production = self.get_affected_production(event)

                if production:
                    affected.append(production)

            # Deduplicate production orders.
            unique_affected = {
                item["productionOrderId"]: item
                for item in affected
            }

            affected = list(unique_affected.values())

            severity = (
                "high"
                if any(
                    item["customerPriority"] == "high"
                    for item in affected
                )
                else "medium"
            )

            assessments.append({
                "assessmentId": f"IA-{len(assessments) + 1:03d}",
                "riskEventId": f"RISK-GENERATED-{len(assessments) + 1:03d}",
                "productId": product_id,
                "locationId": location_id,
                "impactLevel": severity,
                "firstShortageDate": first_event["date"],
                "totalIncrementalShortage": round(
                    total_incremental, 2
                ),
                "maximumCumulativeShortage": round(
                    maximum_cumulative, 2
                ),
                "currency": None,
                "affectedProductionOrders": affected,
                "shortageTimeline": events,
                "assessedAt": datetime.now(
                    timezone.utc
                ).isoformat()
            })

        return assessments

    def run(self):
        projection = InventoryProjectionEngine(self.data)
        shortage_events = projection.run()

        assessments = self.assess(shortage_events)

        report = {
            "project": "SupplyShield AI",
            "generatedAt": datetime.now(timezone.utc).isoformat(),
            "assessmentCount": len(assessments),
            "assessments": assessments
        }

        OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)

        with OUTPUT_FILE.open("w", encoding="utf-8") as file:
            json.dump(report, file, indent=2)

        print("\nRISK ASSESSMENT RESULTS")
        print("=" * 60)

        if not assessments:
            print("No operational risks requiring shortage assessment.")

        for item in assessments:
            print(f"\nRisk: {item['riskEventId']}")
            print(f"Product: {item['productId']}")
            print(f"Location: {item['locationId']}")
            print(f"Severity: {item['impactLevel']}")
            print(f"First shortage: {item['firstShortageDate']}")
            print(
                f"Maximum cumulative shortage: "
                f"{item['maximumCumulativeShortage']}"
            )

            print("Affected production:")

            for production in item["affectedProductionOrders"]:
                print(
                    f"  {production['productionOrderId']} | "
                    f"Customer: {production['customerName']} | "
                    f"Priority: {production['customerPriority']}"
                )

        print(f"\nAssessment report saved: {OUTPUT_FILE}")

        return report


def main():
    with DATA_FILE.open("r", encoding="utf-8") as file:
        data = json.load(file)

    engine = RiskAssessmentEngine(data)
    engine.run()


if __name__ == "__main__":
    main()
