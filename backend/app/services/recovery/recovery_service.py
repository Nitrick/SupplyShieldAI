from copy import deepcopy

class RecoveryService:

    STRATEGIES = [
        {
            "strategyId": "inventory_transfer",
            "name": "Inventory Transfer",
            "description": (
                "Transfer available inventory between locations "
                "to reduce the shortage."
            ),
        },
        {
            "strategyId": "alternate_supplier",
            "name": "Alternate Supplier",
            "description": (
                "Procure additional material from an alternate supplier."
            ),
        },
        {
            "strategyId": "expedited_shipment",
            "name": "Expedited Shipment",
            "description": (
                "Bring forward the expected arrival of an existing shipment."
            ),
        },
        {
            "strategyId": "production_rescheduling",
            "name": "Production Rescheduling",
            "description": (
                "Reschedule production to reduce material pressure."
            ),
        },
    ]

    def get_strategies(self):
        return {
            "scenarioId": "SCN-004",
            "scenarioClassification": "synthetic_simulation_assumptions",
            "strategyCount": len(self.STRATEGIES),
            "strategies": self.STRATEGIES,
        }

    def simulate(self, scenario_id: str):
        if scenario_id != "SCN-004":
            raise ValueError(
                f"Unsupported recovery scenario: {scenario_id}"
            )

        # Keep the legacy simulation pipeline lazy.  The API's current
        # recovery workflow does not need this module just to import the
        # router, and deployment/test entry points may not expose the
        # repository-root ``pipelines`` package on ``sys.path`` yet.
        from pipelines.recovery_simulator import (
            load_policy,
            load_risk_scenario,
            strategy_inventory_transfer,
            strategy_alternate_supplier,
            strategy_expedited_shipment,
            strategy_production_rescheduling,
            delivery_risk_score,
        )

        policy = load_policy()
        base_data = load_risk_scenario()

        # Run each strategy against its own copy of the same scenario.
        # This prevents one strategy from affecting another.
        results = [
            strategy_inventory_transfer(deepcopy(base_data), policy),
            strategy_alternate_supplier(deepcopy(base_data), policy),
            strategy_expedited_shipment(deepcopy(base_data), policy),
            strategy_production_rescheduling(deepcopy(base_data), policy),
        ]

        ranked_results = sorted(
            results,
            key=lambda result: (
                delivery_risk_score(result),
                result.get("unresolvedShortageAtHorizon", 0),
                result.get("maximumCumulativeShortage", 0),
                result.get("recoveryCost", 0),
            ),
        )

        ranking = [
            {
                "rank": index,
                "strategy": result["strategy"],
                "status": result["status"],
                "recoveryCost": result["recoveryCost"],
                "currency": result["currency"],
                "maximumCumulativeShortage": (
                    result["maximumCumulativeShortage"]
                ),
                "unresolvedShortageAtHorizon": (
                    result["unresolvedShortageAtHorizon"]
                ),
            }
            for index, result in enumerate(ranked_results, start=1)
        ]

        return {
            "project": "SupplyShield AI",
            "reportType": "recovery_strategy_comparison",
            "dataClassification": "synthetic_simulation_assumptions",
            "scenario": {
                "scenarioId": "SCN-004",
                "description": (
                    "Demonstration scenario with increased production "
                    "quantity and delayed inbound shipment."
                ),
            },
            "policyVersion": policy.get("policyVersion"),
            "strategiesEvaluated": len(results),
            "results": results,
            "ranking": ranking,
        }
