from pipelines.inventory_projection import InventoryProjectionEngine
from pipelines.risk_assessment import RiskAssessmentEngine

from app.repositories.operational_repository import load_operational_data


class RiskService:

    def get_risks(self):
        data = load_operational_data()

        projection = InventoryProjectionEngine(data)
        shortage_events = projection.run(verbose=False)

        engine = RiskAssessmentEngine(data)
        assessments = engine.assess(shortage_events)

        return {
            "assessmentCount": len(assessments),
            "riskCount": len(assessments),
            "risks": assessments,
        }

    def get_risk_by_id(self, risk_id: str):
        result = self.get_risks()

        for risk in result["risks"]:
            if risk["riskEventId"] == risk_id:
                return risk

        return None