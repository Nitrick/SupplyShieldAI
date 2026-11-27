
import json
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_FILE = ROOT / "data" / "interim" / "operational-sample.json"

AS_OF = datetime(2026, 10, 30, tzinfo=timezone.utc)


def parse_date(value):
    if not value:
        return None
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def load_data():
    with DATA_FILE.open("r", encoding="utf-8-sig") as file:
        return json.load(file)


class InventoryProjectionEngine:

    def __init__(self, data):
        self.data = data
        self.stock = defaultdict(float)
        self.events = defaultdict(list)
        self.bom = defaultdict(list)
        self.allocations = defaultdict(float)
        self.shortage_events = []
        self.movement_history = []

    def load_opening_inventory(self):
        for item in self.data["inventory"]:
            key = (item["productId"], item["locationId"])
            self.stock[key] += (
                item["onHandQuantity"] -
                item.get("reservedQuantity", 0)
            )

    def load_bom(self):
        for item in self.data["billOfMaterials"]:
            self.bom[item["finishedProductId"]].append(item)

    def load_allocations(self):
        for allocation in self.data["demandAllocations"]:
            if allocation["demandType"] != "production_order":
                continue

            key = (
                allocation["demandReferenceId"],
                allocation["productId"],
                allocation.get("locationId")
            )
            self.allocations[key] += allocation["quantity"]

    def schedule_production_consumption(self):
        for production in self.data["productionOrders"]:

            if production["status"] in ("cancelled", "completed"):
                continue

            location_id = production.get("locationId")
            if not location_id:
                raise ValueError(
                    f"Production {production['productionOrderId']} "
                    "has no locationId"
                )

            production_id = production["productionOrderId"]
            finished_product = production["productId"]
            planned_quantity = production["plannedQuantity"]
            start_date = parse_date(production["plannedStartDate"])

            if start_date is None:
                raise ValueError(
                    f"Production {production_id} has no planned start date"
                )

            for component in self.bom.get(finished_product, []):
                raw_product = component["componentProductId"]

                gross_requirement = (
                    planned_quantity * component["quantityPerUnit"]
                )

                allocated = self.allocations.get(
                    (production_id, raw_product, location_id), 0
                )

                if allocated > gross_requirement:
                    raise ValueError(
                        f"Allocation exceeds BOM requirement for "
                        f"production {production_id}, product {raw_product}"
                    )

                remaining_requirement = max(
                    0, gross_requirement - allocated
                )

                if remaining_requirement > 0:
                    self.events[start_date].append({
                        "type": "production_consumption",
                        "productId": raw_product,
                        "locationId": location_id,
                        "quantity": remaining_requirement,
                        "reference": production_id
                    })

    def schedule_shipment_receipts(self):
        for shipment in self.data["shipments"]:

            if shipment["status"] in ("cancelled", "received"):
                continue

            arrival = parse_date(shipment.get("actualArrivalDate"))
            if arrival is None:
                arrival = parse_date(
                    shipment.get("estimatedArrivalDate")
                )

            if arrival is None:
                continue

            location_id = shipment.get("destinationLocationId")
            if not location_id:
                raise ValueError(
                    f"Shipment {shipment['shipmentId']} "
                    "has no destinationLocationId"
                )

            if arrival <= AS_OF:
                continue

            for item in shipment["items"]:
                self.events[arrival].append({
                    "type": "shipment_receipt",
                    "productId": item["productId"],
                    "locationId": location_id,
                    "quantity": item["quantity"],
                    "reference": shipment["shipmentId"]
                })

    def schedule_inventory_transfers(self):
        for transfer in self.data.get("inventoryTransfers", []):

            if transfer.get("status") == "cancelled":
                continue

            dispatch = parse_date(transfer["dispatchDate"])
            arrival = parse_date(transfer["estimatedArrivalDate"])

            if not dispatch or not arrival:
                raise ValueError(
                    f"Transfer {transfer['transferId']} "
                    "requires dispatch and arrival dates"
                )

            if arrival < dispatch:
                raise ValueError(
                    f"Transfer {transfer['transferId']} "
                    "arrives before dispatch"
                )

            if dispatch < AS_OF:
                raise ValueError(
                    f"Transfer {transfer['transferId']} "
                    "dispatch is before the inventory snapshot"
                )

            common = {
                "productId": transfer["productId"],
                "quantity": transfer["quantity"],
                "reference": transfer["transferId"]
            }

            self.events[dispatch].append({
                **common,
                "type": "transfer_out",
                "locationId": transfer["sourceLocationId"]
            })

            self.events[arrival].append({
                **common,
                "type": "transfer_in",
                "locationId": transfer["destinationLocationId"]
            })

    def build_schedule(self):
        self.load_opening_inventory()
        self.load_bom()
        self.load_allocations()
        self.schedule_production_consumption()
        self.schedule_shipment_receipts()
        self.schedule_inventory_transfers()

    

    def process_event(self, event, event_date):
        key = (event["productId"], event["locationId"])
        before = self.stock[key]
        quantity = event["quantity"]
        event_type = event["type"]

        if event_type in ("shipment_receipt", "transfer_in"):
            self.stock[key] += quantity

        elif event_type == "transfer_out":
            # A transfer cannot consume more stock than is available.
            if quantity > before + 0.000001:
                raise ValueError(
                    f"Insufficient source inventory for "
                    f"{event['reference']}: requested {quantity}, "
                    f"available {max(0, before):.2f} at {key}"
                )
            self.stock[key] -= quantity

        elif event_type == "production_consumption":
            # Production can create shortages. Do not reject it.
            self.stock[key] -= quantity

        else:
            raise ValueError(
                f"Unsupported inventory event: {event_type}"
            )

        after = self.stock[key]

        self.movement_history.append({
            "date": event_date.date().isoformat(),
            "type": event_type,
            "productId": event["productId"],
            "locationId": event["locationId"],
            "quantity": quantity,
            "before": round(before, 2),
            "after": round(after, 2),
            "reference": event["reference"]
        })

        if after < -0.000001:
            cumulative = abs(after)
            previous = max(0, -before)
            incremental = max(0, cumulative - previous)

            if incremental > 0:
                self.shortage_events.append({
                    "date": event_date.date().isoformat(),
                    "productId": event["productId"],
                    "locationId": event["locationId"],
                    "reference": event["reference"],
                    "incrementalShortage": round(incremental, 2),
                    "cumulativeShortage": round(cumulative, 2)
                })

    def run(self, verbose=True):
        self.build_schedule()

        if verbose:
            print("\nSUPPLYSHIELD AI - INVENTORY PROJECTION")
            print("=" * 65)
            print(f"Inventory snapshot: {AS_OF.isoformat()}")

            print("\nOPENING AVAILABLE INVENTORY")
            for (product, location), quantity in sorted(self.stock.items()):
                print(f"  {product} @ {location}: {quantity:.2f}")

        priority = {
            "shipment_receipt": 1,
            "transfer_in": 2,
            "transfer_out": 3,
            "production_consumption": 4
        }

        for event_date in sorted(self.events):
            events = sorted(
                self.events[event_date],
                key=lambda event: priority[event["type"]]
            )

            if verbose:
                print(f"\nDate: {event_date.date()}")

            for event in events:
                self.process_event(event, event_date)

                if verbose:
                    print(
                        f"  {event['type']}: "
                        f"{event['quantity']:.2f} "
                        f"{event['productId']} @ {event['locationId']} "
                        f"({event['reference']})"
                    )

            if verbose:
                print("  Projected stock:")
                for (product, location), quantity in sorted(self.stock.items()):
                    print(f"    {product} @ {location}: {quantity:.2f}")

        if verbose:
            print("\nSHORTAGE ANALYSIS")

            if not self.shortage_events:
                print("  No projected inventory shortages detected.")
            else:
                for item in self.shortage_events:
                    print(
                        f"  {item['productId']} @ {item['locationId']} "
                        f"on {item['date']}: "
                        f"incremental={item['incrementalShortage']:.2f}, "
                        f"cumulative={item['cumulativeShortage']:.2f}"
                    )

        return self.shortage_events

def main():
    data = load_data()
    engine = InventoryProjectionEngine(data)
    shortages = engine.run()

    if shortages:
        print("\nOverall result: SHORTAGE DETECTED")
    else:
        print("\nOverall result: NO SHORTAGE DETECTED")


if __name__ == "__main__":
    main()
