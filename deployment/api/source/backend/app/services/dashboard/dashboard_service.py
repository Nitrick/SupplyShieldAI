from app.services.operational.operational_service import OperationalService
from app.services.risk.risk_service import RiskService


class DashboardService:
    def __init__(self):
        self.operational_service = OperationalService()
        self.risk_service = RiskService()

    def get_summary(self):
        inventory = self.operational_service.get_inventory_projection()
        risk_data = self.risk_service.get_risks()

        risks = risk_data["risks"]

        severity_counts = {
            "high": 0,
            "medium": 0,
            "low": 0,
        }

        for risk in risks:
            severity = risk.get("impactLevel", "medium").lower()

            if severity in severity_counts:
                severity_counts[severity] += 1

        shortage_count = inventory["shortageCount"]

        return {
            "project": "SupplyShield AI",
            "operationalStatus": (
                "PROJECTED_SHORTAGES"
                if shortage_count > 0
                else "NO_PROJECTED_SHORTAGES"
            ),
            "inventoryPositionCount": len(
                inventory["projectedInventory"]
            ),
            "shortageCount": shortage_count,
            "riskCount": len(risks),
            "severityCounts": severity_counts,
            "demonstrationScenarioAvailable": True,
            "inventorySummary": inventory,
        }