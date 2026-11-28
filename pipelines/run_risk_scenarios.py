
import copy
import json
from datetime import datetime, timezone
from pathlib import Path

from inventory_projection import InventoryProjectionEngine
from risk_assessment import RiskAssessmentEngine

ROOT = Path(__file__).resolve().parent.parent

DATA_FILE = ROOT / "data" / "interim" / "operational-sample.json"
OUTPUT_FILE = ROOT / "reports" / "data-quality" / "risk-scenario-results.json"


def load_baseline():
    with DATA_FILE.open("r", encoding="utf-8-sig") as file:
        return json.load(file)


def build_scenarios(baseline):
    scenarios = []

    # Scenario 1: Normal operations with a delayed shipment.
    scenarios.append({
        "scenarioId": "SCN-001",
        "name": "Delayed shipment with sufficient inventory",
        "description": "Existing shipment delay with sufficient stock.",
        "data": copy.deepcopy(baseline)
    })

    # Scenario 2: Increased production demand.
    data = copy.deepcopy(baseline)

    production = next(
        item for item in data["productionOrders"]
        if item["productionOrderId"] == "PROD-001"
    )
    production["plannedQuantity"] = 60

    scenarios.append({
        "scenarioId": "SCN-002",
        "name": "Increased production demand",
        "description": "Higher production quantity creates a material shortage.",
        "data": data
    })

    # Scenario 3: Production cancellation.
    data = copy.deepcopy(baseline)

    production = next(
        item for item in data["productionOrders"]
        if item["productionOrderId"] == "PROD-001"
    )
    production["status"] = "cancelled"

    scenarios.append({
        "scenarioId": "SCN-003",
        "name": "Production cancellation",
        "description": "Cancelled production releases its future material requirement.",
        "data": data
    })

    # Scenario 4: Delayed receipt after production requirements.
    data = copy.deepcopy(baseline)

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

    scenarios.append({
        "scenarioId": "SCN-004",
        "name": "Delayed receipt after production requirement",
        "description": "Shipment arrives after the material shortage begins.",
        "data": data
    })

    return scenarios


def execute_scenario(scenario):
    print("\n" + "=" * 75)
    print(f"{scenario['scenarioId']}: {scenario['name']}")
    print("=" * 75)

    data = scenario["data"]

    # Step 1: Run inventory projection.
    projection = InventoryProjectionEngine(data)
    shortages = projection.run()

    # Step 2: Assess the identified shortages.
    risk_engine = RiskAssessmentEngine(data)
    assessments = risk_engine.assess(shortages)

    status = "RISK_DETECTED" if assessments else "SAFE"

    result = {
        "scenarioId": scenario["scenarioId"],
        "scenarioName": scenario["name"],
        "description": scenario["description"],
        "status": status,
        "shortageEventCount": len(shortages),
        "riskAssessmentCount": len(assessments),
        "shortages": shortages,
        "riskAssessments": assessments
    }

    print("\nSCENARIO RESULT")
    print(f"Status: {status}")
    print(f"Shortage events: {len(shortages)}")
    print(f"Risk assessments: {len(assessments)}")

    for assessment in assessments:
        print(
            f"  {assessment['productId']} | "
            f"Severity: {assessment['impactLevel']} | "
            f"First shortage: {assessment['firstShortageDate']} | "
            f"Maximum deficit: "
            f"{assessment['maximumCumulativeShortage']}"
        )

    return result


def main():
    print("SUPPLYSHIELD AI - AUTOMATED RISK SCENARIO ENGINE")
    print("=" * 75)

    baseline = load_baseline()
    scenarios = build_scenarios(baseline)

    results = []

    for scenario in scenarios:
        results.append(execute_scenario(scenario))

    summary = {
        "project": "SupplyShield AI",
        "generatedAt": datetime.now(timezone.utc).isoformat(),
        "totalScenarios": len(results),
        "safeScenarios": sum(
            item["status"] == "SAFE" for item in results
        ),
        "riskScenarios": sum(
            item["status"] == "RISK_DETECTED" for item in results
        ),
        "scenarios": results
    }

    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)

    with OUTPUT_FILE.open("w", encoding="utf-8") as file:
        json.dump(summary, file, indent=2)

    print("\n" + "=" * 75)
    print("FINAL SCENARIO COMPARISON")
    print("=" * 75)

    for item in results:
        print(
            f"{item['scenarioId']} | "
            f"{item['scenarioName']} | "
            f"{item['status']} | "
            f"Shortages: {item['shortageEventCount']}"
        )

    print("\nSUMMARY")
    print(f"Total scenarios: {summary['totalScenarios']}")
    print(f"Safe scenarios: {summary['safeScenarios']}")
    print(f"Risk scenarios: {summary['riskScenarios']}")
    print(f"Report: {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
