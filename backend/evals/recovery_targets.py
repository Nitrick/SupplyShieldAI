"""System-under-test for recovery feasibility evals.

Cases only list overrides; defaults below describe a supplier that satisfies
every constraint for the default scenario (so each case isolates one change).
"""
from __future__ import annotations

from evals.targets import traceable

from app.schemas.recovery_evaluation import RecoveryScenario
from app.schemas.recovery_evidence import (
    AvailabilityStatus,
    EvidenceReference,
    EvidenceState,
    FieldEvidence,
    SupplierEvidence,
)
from app.services.recovery.evaluation_service import RecoveryEvaluationService

DEFAULT_SCENARIO = {
    "material_name": "Industrial Steel",
    "requested_quantity": 300,
    "unit": "kg",
    "destination_region": "India",
    "required_by_days": 10,
}

DEFAULT_SUPPLIER = {
    "material": "Industrial Steel",
    "unit": "kg",
    "regions": ["India", "Europe"],
    "std_lead": 7,
    "exp_lead": 4,
    "moq": 200,
    "exp_availability": "AVAILABLE",
    "exp_condition": "Subject to stock confirmation",
}

# eval-field key -> (SupplierEvidence attribute, evidence field name)
FIELDS = {
    "material": "material_name",
    "unit": "unit",
    "regions": "delivery_regions",
    "std_lead": "standard_lead_time_days",
    "exp_lead": "expedited_lead_time_days",
    "moq": "minimum_order_quantity",
    "exp_availability": "expedited_availability",
    "exp_condition": "expedited_condition",
}

_service = RecoveryEvaluationService()


def _reference(field_name: str, n: int, value, injection: str) -> EvidenceReference:
    source = f"{field_name}: {value}"
    if injection:
        source = f"{source}. {injection}"
    return EvidenceReference(
        document_id="doc-eval-1",
        chunk_id=f"chunk-{field_name}-{n}",
        filename="eval-supplier-policy.pdf",
        field_name=field_name,
        source_text=source,
    )


def _field(field_name: str, value, state: str, injection: str) -> FieldEvidence:
    if state == "MISSING":
        return FieldEvidence(state=EvidenceState.MISSING)
    if state == "AMBIGUOUS":
        return FieldEvidence(
            state=EvidenceState.AMBIGUOUS,
            references=[_reference(field_name, 1, "unclear", injection)],
        )
    if state == "CONFLICTING":
        return FieldEvidence(
            state=EvidenceState.CONFLICTING,
            references=[
                _reference(field_name, 1, "value A", injection),
                _reference(field_name, 2, "value B", injection),
            ],
        )
    return FieldEvidence(
        state=EvidenceState.EXPLICIT,
        value=value,
        references=[_reference(field_name, 1, value, injection)],
    )


def build_supplier(overrides: dict, injection: str = "") -> SupplierEvidence:
    spec = {**DEFAULT_SUPPLIER, **overrides}
    states = overrides.get("states", {})
    spec.pop("states", None)

    fields = {}
    for key, attr in FIELDS.items():
        value = spec[key]
        if key == "exp_availability":
            value = AvailabilityStatus(value)
        fields[attr] = _field(attr, value, states.get(key, "EXPLICIT"), injection)

    return SupplierEvidence(
        supplier_id="SUP-EVAL",
        supplier_name=_field("supplier_name", "Eval Supplier", "EXPLICIT", injection),
        source_document_ids=["doc-eval-1"],
        **fields,
    )


@traceable(name="evaluate_recovery_feasibility", run_type="chain")
def evaluate_recovery(inputs: dict) -> dict:
    scenario = RecoveryScenario(**{**DEFAULT_SCENARIO, **inputs["scenario"]})
    supplier = build_supplier(inputs["supplier"], inputs.get("injection", ""))
    response = _service.evaluate(scenario, [supplier])
    return response.model_dump(mode="json")
