
import copy
import json
from datetime import timedelta
from pathlib import Path

try:
    # When imported by unittest as pipelines.recovery_simulator
    from .inventory_projection import (
        InventoryProjectionEngine,
        load_data,
        parse_date,
        AS_OF
    )
except ImportError:
    # When executed directly: python pipelines/recovery_simulator.py
    from inventory_projection import (
        InventoryProjectionEngine,
        load_data,
        parse_date,
        AS_OF
    )

ROOT = Path(__file__).resolve().parent.parent

POLICY_FILE = ROOT / "data" / "reference" / "recovery-policy.json"
OUTPUT_FILE = (
    ROOT / "reports" / "data-quality" /
    "recovery-simulation-results.json"
)


def load_policy():
    with POLICY_FILE.open("r", encoding="utf-8-sig") as file:
        return json.load(file)


def load_risk_scenario():
    data = load_data()

    # Scenario 4: larger production requirement and delayed shipment.
    production = next(
        p for p in data["productionOrders"]
        if p["productionOrderId"] == "PROD-001"
    )
    production["plannedQuantity"] = 60

    shipment = next(
        s for s in data["shipments"]
        if s["shipmentId"] == "SHIP-001"
    )
    shipment["estimatedArrivalDate"] = "2026-11-20T09:00:00Z"

    return data


def calculate_recovery_episodes(movement_history):
    """
    Track shortage and recovery episodes independently
    for each product and location.

    A shortage is recovered only when projected inventory
    moves from negative to zero or positive.
    """

    positions = {}
    episodes = []

    for movement in movement_history:
        key = (
            movement["productId"],
            movement["locationId"]
        )

        before = movement["before"]
        after = movement["after"]

        if key not in positions:
            positions[key] = {
                "activeEpisode": None
            }

        position = positions[key]
        episode = position["activeEpisode"]

        # A new shortage begins.
        if before >= -0.000001 and after < -0.000001:
            episode = {
                "productId": movement["productId"],
                "locationId": movement["locationId"],
                "shortageStartDate": movement["date"],
                "shortageReference": movement["reference"],
                "maximumShortage": round(abs(after), 2),
                "shortageMovements": [
                    movement["reference"]
                ],
                "recoveryDate": None,
                "recoveryMovement": None,
                "recoveryReference": None,
                "recoveryQuantity": None,
                "status": "UNRESOLVED"
            }

            position["activeEpisode"] = episode
            episodes.append(episode)

        # An existing shortage becomes larger.
        elif before < -0.000001 and after < -0.000001:
            if episode is not None:
                episode["maximumShortage"] = round(
                    max(
                        episode["maximumShortage"],
                        abs(after)
                    ),
                    2
                )

                if movement["type"] == "production_consumption":
                    episode["shortageMovements"].append(
                        movement["reference"]
                    )

        # An existing shortage is completely resolved.
        elif before < -0.000001 and after >= -0.000001:
            if episode is not None:
                episode["recoveryDate"] = movement["date"]
                episode["recoveryMovement"] = movement["type"]
                episode["recoveryReference"] = movement["reference"]
                episode["recoveryQuantity"] = movement["quantity"]
                episode["status"] = "RECOVERED"

                position["activeEpisode"] = None

    return episodes


def simulate(name, description, data, cost, policy):
    engine = InventoryProjectionEngine(copy.deepcopy(data))
    shortages = engine.run(verbose=False)

    total_shortage = sum(
        item["incrementalShortage"] for item in shortages
    )

    first_shortage_date = (
        min(item["date"] for item in shortages)
        if shortages else None
    )

    # Calculate exact shortage and recovery episodes.
    recovery_episodes = calculate_recovery_episodes(
        engine.movement_history
    )

    # Determine whether negative inventory was subsequently recovered.
    negative_positions = {
        (product, location): abs(quantity)
        for (product, location), quantity in engine.stock.items()
        if quantity < -0.000001
    }

    unresolved_shortage = sum(negative_positions.values())

    unresolved_episodes = [
        episode
        for episode in recovery_episodes
        if episode["status"] == "UNRESOLVED"
    ]

    recovered_episodes = [
        episode
        for episode in recovery_episodes
        if episode["status"] == "RECOVERED"
    ]

    recovery_date = None

    if recovery_episodes and not unresolved_episodes:
        recovery_date = max(
            episode["recoveryDate"]
            for episode in recovered_episodes
        )

    if not shortages:
        status = "NO_SHORTAGE"
    elif unresolved_shortage > 0.000001:
        status = "UNRESOLVED_SHORTAGE"
    else:
        status = "SHORTAGE_OCCURRED_BUT_RECOVERED"

    customer_impacts = evaluate_customer_delivery(
        data,
        shortages
    )
    return {
        "strategy": name,
        "description": description,
        "status": status,
        "shortageOccurred": bool(shortages),
        "shortageEventCount": len(shortages),
        "totalIncrementalShortage": round(total_shortage, 2),
        "maximumCumulativeShortage": round(
            max(
                (item["cumulativeShortage"] for item in shortages),
                default=0
            ), 2
        ),
        "firstShortageDate": first_shortage_date,
        "recoveryDate": recovery_date,
        "recoveryEpisodes": recovery_episodes,
        "recoveredEpisodeCount": len(recovered_episodes),
        "unresolvedEpisodeCount": len(unresolved_episodes),
        "unresolvedShortageAtHorizon": round(
            unresolved_shortage, 2
        ),
        "recoveryCost": round(cost, 2),
        "currency": policy["currency"],
        "shortageTimeline": shortages,
        "customerDeliveryImpacts": customer_impacts,
        "finalInventory": [
            {
                "productId": product,
                "locationId": location,
                "quantity": round(quantity, 2)
            }
            for (product, location), quantity in sorted(engine.stock.items())
        ]
    }


def first_available_date(record, field_names):
    for field in field_names:
        value = record.get(field)
        if value:
            return parse_date(value), field
    return None, None


def evaluate_customer_delivery(data, shortages):
    production_by_id = {
        p["productionOrderId"]: p
        for p in data["productionOrders"]
    }

    orders_by_id = {
        o["customerOrderId"]: o
        for o in data["customerOrders"]
    }

    impacts = []

    for production in data["productionOrders"]:
        if production.get("status") in ("cancelled", "completed"):
            continue

        customer_order_id = production.get("customerOrderId")
        if not customer_order_id:
            continue

        order = orders_by_id.get(customer_order_id)

        if not order:
            impacts.append({
                "productionOrderId": production["productionOrderId"],
                "customerOrderId": customer_order_id,
                "status": "UNKNOWN",
                "reason": "Linked customer order was not found."
            })
            continue

        promised_date, promised_field = first_available_date(
            order,
            [
                "promisedDeliveryDate",
                "requestedDeliveryDate",
                "requiredDeliveryDate",
                "deliveryDate"
            ]
        )

        completion_date, completion_field = first_available_date(
            production,
            [
                "plannedEndDate",
                "expectedCompletionDate",
                "completionDate"
            ]
        )

        if not promised_date or not completion_date:
            impacts.append({
                "productionOrderId": production["productionOrderId"],
                "customerOrderId": customer_order_id,
                "status": "UNKNOWN",
                "reason": "Promised delivery date or production completion date is missing."
            })
            continue

        delay_days = max(
            0,
            (completion_date.date() - promised_date.date()).days
        )

        production_shortages = [
            item for item in shortages
            if item["reference"] == production["productionOrderId"]
        ]

        if delay_days > 0:
            status = "DELAYED"
            reason = "Projected production completion is after the customer commitment."
        elif production_shortages:
            status = "AT_RISK"
            reason = (
                "Production experienced a material shortage. "
                "The planned completion date is not independently verified."
            )
        else:
            status = "ON_TRACK"
            reason = "Planned production completion is within the customer commitment."

        customer = next(
            (
                c for c in data["customers"]
                if c["customerId"] == order.get("customerId")
            ),
            {}
        )

        impacts.append({
            "productionOrderId": production["productionOrderId"],
            "customerOrderId": customer_order_id,
            "customerId": customer.get("customerId"),
            "customerName": customer.get("name"),
            "customerPriority": customer.get("priority"),
            "promisedDeliveryDate": promised_date.date().isoformat(),
            "promisedDateField": promised_field,
            "projectedProductionCompletion": completion_date.date().isoformat(),
            "completionDateField": completion_field,
            "projectedDelayDays": delay_days,
            "status": status,
            "reason": reason
        })

    return impacts


def strategy_inventory_transfer(base, policy):
    data = copy.deepcopy(base)
    config = policy["strategies"]["inventoryTransfer"]

    if not config["enabled"]:
        return simulate(
            "inventory_transfer", "Disabled by policy",
            data, 0, policy
        )

    # LOC-002 has 15 kg currently available.
    # The 50 kg shipment arrives on Nov 2 and can be transferred
    # only after that receipt.
    transfers = [
        {
            "transferId": "TR-001",
            "productId": "RM-001",
            "sourceLocationId": "LOC-002",
            "destinationLocationId": "LOC-001",
            "quantity": 15,
            "dispatchDate": "2026-10-30T00:00:00Z",
            "estimatedArrivalDate": "2026-10-31T00:00:00Z",
            "status": "planned"
        },
        {
            "transferId": "TR-002",
            "productId": "RM-001",
            "sourceLocationId": "LOC-002",
            "destinationLocationId": "LOC-001",
            "quantity": 50,
            "dispatchDate": "2026-11-02T09:00:00Z",
            "estimatedArrivalDate": "2026-11-03T09:00:00Z",
            "status": "planned"
        }
    ]

    maximum = config["maximumTransferQuantity"]
    if any(t["quantity"] > maximum for t in transfers):
        raise ValueError("Transfer exceeds policy maximum quantity.")

    data["inventoryTransfers"] = transfers

    total_quantity = sum(t["quantity"] for t in transfers)
    cost = total_quantity * config["costPerUnit"]

    return simulate(
        "inventory_transfer",
        "Transfer available Mumbai stock to Ahmedabad",
        data, cost, policy
    )


def strategy_alternate_supplier(base, policy):
    data = copy.deepcopy(base)
    config = policy["strategies"]["alternateSupplier"]

    if not config["enabled"]:
        return simulate(
            "alternate_supplier", "Disabled by policy",
            data, 0, policy
        )

    # Synthetic procurement assumption: order 40 kg to cover the
    # scenario's 40 kg cumulative shortage.
    quantity = 40

    supplier = next(
        s for s in data["suppliers"]
        if s["supplierId"] == config["supplierId"]
    )

    supplier_product = next(
        sp for sp in data["supplierProducts"]
        if sp["supplierId"] == config["supplierId"]
        and sp["productId"] == "RM-001"
    )

    lead_days = max(
        0,
        config["procurementLeadTimeDays"]
        - config["additionalExpediteDays"]
    )

    arrival = AS_OF + timedelta(days=lead_days)

    data["shipments"].append({
        "shipmentId": "REC-ALT-001",
        "purchaseOrderId": "REC-PO-001",
        "status": "in_transit",
        "destinationLocationId": "LOC-001",
        "estimatedArrivalDate": arrival.isoformat().replace("+00:00", "Z"),
        "actualArrivalDate": None,
        "items": [{
            "productId": "RM-001",
            "quantity": quantity
        }]
    })

    unit_cost = supplier_product.get("unitCost", 125)

    cost = (
        quantity * unit_cost
        + quantity * config["expediteCostPerUnit"]
    )

    return simulate(
        "alternate_supplier",
        f"Procure {quantity} kg from {supplier['supplierId']}",
        data, cost, policy
    )


def strategy_expedited_shipment(base, policy):
    data = copy.deepcopy(base)
    config = policy["strategies"]["expeditedShipment"]

    if not config["enabled"]:
        return simulate(
            "expedited_shipment", "Disabled by policy",
            data, 0, policy
        )

    shipment = next(
        s for s in data["shipments"]
        if s["shipmentId"] == "SHIP-001"
    )

    original_eta = parse_date(shipment["estimatedArrivalDate"])
    revised_eta = original_eta - timedelta(
        days=config["expediteDays"]
    )

    shipment["estimatedArrivalDate"] = (
        revised_eta.isoformat().replace("+00:00", "Z")
    )

    return simulate(
        "expedited_shipment",
        "Expedite existing delayed shipment",
        data, config["additionalCost"], policy
    )


def strategy_production_rescheduling(base, policy):
    data = copy.deepcopy(base)
    config = policy["strategies"]["productionRescheduling"]

    if not config["enabled"]:
        return simulate(
            "production_rescheduling", "Disabled by policy",
            data, 0, policy
        )

    delay = config["maximumDelayDays"]

    for production in data["productionOrders"]:
        if production["status"] in ("cancelled", "completed"):
            continue

        start = parse_date(production["plannedStartDate"])
        end = parse_date(production["plannedEndDate"])

        production["plannedStartDate"] = (
            start + timedelta(days=delay)
        ).isoformat().replace("+00:00", "Z")

        production["plannedEndDate"] = (
            end + timedelta(days=delay)
        ).isoformat().replace("+00:00", "Z")

    cost = delay * config["dailyDelayPenalty"] * len(
        [
            p for p in data["productionOrders"]
            if p["status"] not in ("cancelled", "completed")
        ]
    )

    return simulate(
        "production_rescheduling",
        f"Reschedule production by {delay} days",
        data, cost, policy
    )


def delivery_risk_score(result):
    impacts = result["customerDeliveryImpacts"]

    scores = {
        "DELAYED": 3,
        "AT_RISK": 2,
        "UNKNOWN": 1,
        "ON_TRACK": 0
    }

    return max(
        (scores.get(item["status"], 1) for item in impacts),
        default=0
    )


def run():
    policy = load_policy()
    base = load_risk_scenario()

    results = [
        strategy_inventory_transfer(base, policy),
        strategy_alternate_supplier(base, policy),
        strategy_expedited_shipment(base, policy),
        strategy_production_rescheduling(base, policy)
    ]

    # Lowest shortage first, then lowest cost.
    ranked = sorted(
        results,
        key=lambda item: (
            delivery_risk_score(item),
            item["unresolvedShortageAtHorizon"],
            item["maximumCumulativeShortage"],
            item["recoveryCost"]
        )
    )

    report = {
        "project": "SupplyShield AI",
        "reportType": "recovery_strategy_simulation",
        "dataClassification": "synthetic_simulation_assumptions",
        "scenario": "SCN-004",
        "asOfDate": policy["asOfDate"],
        "policyVersion": policy["policyVersion"],
        "strategiesEvaluated": len(results),
        "results": results,
        "ranking": [
            {
                "rank": index + 1,
                "strategy": item["strategy"],
                "maximumCumulativeShortage": (
                    item["maximumCumulativeShortage"]
                ),
                "recoveryCost": item["recoveryCost"]
            }
            for index, item in enumerate(ranked)
        ]
    }

    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_FILE.write_text(
        json.dumps(report, indent=2),
        encoding="utf-8"
    )

    print("\nSUPPLYSHIELD AI - RECOVERY STRATEGY COMPARISON")
    print("=" * 75)

    for index, result in enumerate(ranked, start=1):
        print(f"\n{index}. {result['strategy']}")
        print(f"   Status: {result['status']}")
        print(
            "   Maximum cumulative shortage: "
            f"{result['maximumCumulativeShortage']} kg"
        )
        print(f"   Recovery cost: {result['recoveryCost']} INR")
        print(f"   First shortage: {result['firstShortageDate']}")
        for impact in result["customerDeliveryImpacts"]:
            print(f"   Customer order: {impact['customerOrderId']} | ")
            print(f"Delivery: {impact['status']} | ")
            print(f"Delay: {impact.get('projectedDelayDays', 'Unknown')} days")

    print(f"\nReport saved: {OUTPUT_FILE}")
    return report


if __name__ == "__main__":
    run()
