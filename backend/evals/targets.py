"""System-under-test wrappers. Traced to LangSmith when tracing is enabled."""
from __future__ import annotations

from dataclasses import asdict
from enum import Enum

try:
    from langsmith import traceable
except ImportError:  # langsmith is optional for local runs
    def traceable(*args, **kwargs):
        if args and callable(args[0]):
            return args[0]
        return lambda fn: fn

from app.services.gdelt.supply_chain_impact_assessment_service import (
    SupplyChainImpactAssessmentService,
)

_service = SupplyChainImpactAssessmentService()


def _plain(value):
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, dict):
        return {k: _plain(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_plain(v) for v in value]
    return value


@traceable(name="assess_incident_impact", run_type="chain")
def assess_incident_impact(inputs: dict) -> dict:
    article = inputs["article_text"]
    description = inputs["description"]

    if "evidence_offsets" in inputs:
        start, end = inputs["evidence_offsets"]
    else:
        start = article.find(description)
        end = start + len(description)

    incident = {
        "incident_type": inputs["incident_type"],
        "title": f"Eval {inputs['incident_type']}",
        "description": description,
        "operational_impact": "EVAL",
        "evidence": [
            {
                "evidence_type": "EVENT_DESCRIPTION",
                "evidence_text": description,
                "start_offset": start,
                "end_offset": end,
            }
        ],
    }

    result = _service.assess_incident(
        article,
        incident,
        content_quality_status=inputs.get("content_quality_status", "ACCEPTABLE"),
    )
    return _plain(asdict(result))
