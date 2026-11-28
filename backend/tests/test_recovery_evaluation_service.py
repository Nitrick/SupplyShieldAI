
from decimal import Decimal
from app.schemas.recovery_evidence import ConstraintStatus
from app.schemas.recovery_evidence import (
    AvailabilityStatus,
    EvidenceReference,
    EvidenceState,
    FieldEvidence,
    SupplierEvidence,
    RecoveryOutcome,
)
from app.schemas.recovery_evaluation import RecoveryScenario
from app.services.recovery.evaluation_service import (
    RecoveryEvaluationService,
)


def make_reference(document_id: str, field_name: str):
    return EvidenceReference(
        document_id=document_id,
        chunk_id=f"chunk-{document_id}",
        filename=f"{document_id}.txt",
        field_name=field_name,
        source_text=f"{field_name}: source value",
    )


def explicit(value, document_id, field_name):
    return FieldEvidence(
        state=EvidenceState.EXPLICIT,
        value=value,
        references=[make_reference(document_id, field_name)],
    )


def missing():
    return FieldEvidence(state=EvidenceState.MISSING)


def make_supplier(
    supplier_id,
    name,
    standard_days,
    expedited_days,
    moq,
    availability,
    condition,
    regions,
):
    return SupplierEvidence(
        supplier_id=supplier_id,
        supplier_name=explicit(name, supplier_id, "supplier_name"),
        material_name=explicit(
            "Industrial Steel", supplier_id, "material_name"
        ),
        standard_lead_time_days=explicit(
            standard_days, supplier_id, "standard_lead_time_days"
        ),
        expedited_lead_time_days=explicit(
            expedited_days, supplier_id, "expedited_lead_time_days"
        ),
        minimum_order_quantity=explicit(
            moq, supplier_id, "minimum_order_quantity"
        ),
        unit=explicit("kg", supplier_id, "unit"),
        expedited_availability=availability,
        expedited_condition=condition,
        delivery_regions=regions,
        source_document_ids=[supplier_id],
    )


def scenario():
    return RecoveryScenario(
        scenario_id="SCN-RAG9-TEST",
        material_name="Industrial Steel",
        requested_quantity=Decimal("150"),
        unit="kg",
        destination_region="India",
        required_by_days=6,
    )


def sample_suppliers():
    global_supplier = make_supplier(
        supplier_id="global",
        name="Global Raw Materials Ltd",
        standard_days=10,
        expedited_days=5,
        moq=100,
        availability=missing(),
        condition=missing(),
        regions=missing(),
    )

    reliable_supplier = make_supplier(
        supplier_id="reliable",
        name="Reliable Components Inc",
        standard_days=7,
        expedited_days=4,
        moq=200,
        availability=explicit(
            AvailabilityStatus.CONDITIONAL,
            "reliable",
            "expedited_availability",
        ),
        condition=explicit(
            "Subject to stock confirmation",
            "reliable",
            "expedited_condition",
        ),
        regions=explicit(
            ["India", "Europe"], "reliable", "delivery_regions"
        ),
    )

    advanced_supplier = make_supplier(
        supplier_id="advanced",
        name="Advanced Industrial Supplies",
        standard_days=12,
        expedited_days=6,
        moq=50,
        availability=explicit(
            AvailabilityStatus.CONDITIONAL,
            "advanced",
            "expedited_availability",
        ),
        condition=explicit(
            "Available for confirmed orders",
            "advanced",
            "expedited_condition",
        ),
        regions=explicit(
            ["India"], "advanced", "delivery_regions"
        ),
    )

    return [global_supplier, reliable_supplier, advanced_supplier]


def test_evaluates_standard_and_expedited_independently():
    response = RecoveryEvaluationService().evaluate(
        scenario(),
        sample_suppliers(),
    )

    assert response.suppliers_evaluated == 3

    results = {
        result.supplier_id: result
        for result in response.results
    }

    assert results["global"].standard.outcome == RecoveryOutcome.INFEASIBLE
    assert (
        results["reliable"].standard.outcome
        == RecoveryOutcome.INFEASIBLE
    )
    assert (
        results["advanced"].standard.outcome
        == RecoveryOutcome.INFEASIBLE
    )

    assert (
        results["reliable"].expedited.outcome
        == RecoveryOutcome.CONDITIONAL
    )
    assert (
        results["advanced"].expedited.outcome
        == RecoveryOutcome.CONDITIONAL
    )


def test_global_expedited_is_insufficient_due_to_missing_region():
    response = RecoveryEvaluationService().evaluate(
        scenario(),
        sample_suppliers(),
    )

    global_result = next(
        item for item in response.results
        if item.supplier_id == "global"
    )

    conditional_names = {
        constraint.constraint_name
        for constraint in global_result.expedited.constraints
        if constraint.status.value == "CONDITIONAL"
    }
    assert "expedited_availability" in conditional_names

    assert (
        global_result.expedited.outcome
        == RecoveryOutcome.INSUFFICIENT_EVIDENCE
    )

    assert "delivery_region" in global_result.expedited.missing_information

    assert any(
        "expedited availability" in confirmation.lower()
        for confirmation in global_result.expedited.required_confirmations
    )


def test_reliable_expedited_requires_moq_and_stock_confirmation():
    response = RecoveryEvaluationService().evaluate(
        scenario(),
        sample_suppliers(),
    )

    result = next(
        item for item in response.results
        if item.supplier_id == "reliable"
    )

    assert result.expedited.outcome == RecoveryOutcome.CONDITIONAL

    conditional_names = {
        constraint.constraint_name
        for constraint in result.expedited.constraints
        if constraint.status.value == "CONDITIONAL"
    }

    assert "minimum_order_quantity" in conditional_names
    assert "expedited_availability" in conditional_names

    assert result.expedited.required_confirmations


def test_advanced_expedited_meets_deadline_and_moq_but_needs_confirmation():
    response = RecoveryEvaluationService().evaluate(
        scenario(),
        sample_suppliers(),
    )

    result = next(
        item for item in response.results
        if item.supplier_id == "advanced"
    )

    assert result.expedited.lead_time_days == 6
    assert result.expedited.outcome == RecoveryOutcome.CONDITIONAL

    statuses = {
        constraint.constraint_name: constraint.status
        for constraint in result.expedited.constraints
    }

    assert statuses["lead_time"].value == "SATISFIED"
    assert statuses["minimum_order_quantity"].value == "SATISFIED"
    assert statuses["delivery_region"].value == "SATISFIED"
    assert statuses["expedited_availability"].value == "CONDITIONAL"


def test_hard_failure_takes_precedence_over_missing_information():
    supplier = make_supplier(
        supplier_id="hard-failure",
        name="Hard Failure Supplier",
        standard_days=12,
        expedited_days=5,
        moq=50,
        availability=missing(),
        condition=missing(),
        regions=missing(),
    )

    response = RecoveryEvaluationService().evaluate(
        scenario(),
        [supplier],
    )

    result = response.results[0]

    # Standard has both a failed lead time and missing region.
    assert result.standard.outcome == RecoveryOutcome.INFEASIBLE

    # Expedited has no hard failure, but the missing region blocks a decision.
    assert (
        result.expedited.outcome
        == RecoveryOutcome.INSUFFICIENT_EVIDENCE
    )


def test_wrong_material_is_infeasible():
    supplier = make_supplier(
        supplier_id="wrong-material",
        name="Wrong Material Supplier",
        standard_days=4,
        expedited_days=3,
        moq=50,
        availability=explicit(
            AvailabilityStatus.AVAILABLE,
            "wrong-material",
            "expedited_availability",
        ),
        condition=missing(),
        regions=explicit(
            ["India"], "wrong-material", "delivery_regions"
        ),
    )

    supplier.material_name = explicit(
        "Industrial Copper",
        "wrong-material",
        "material_name",
    )

    response = RecoveryEvaluationService().evaluate(
        scenario(),
        [supplier],
    )

    assert response.results[0].standard.outcome == RecoveryOutcome.INFEASIBLE
    assert response.results[0].expedited.outcome == RecoveryOutcome.INFEASIBLE


def test_unit_mismatch_is_not_automatically_converted():
    supplier = make_supplier(
        supplier_id="unit-mismatch",
        name="Unit Mismatch Supplier",
        standard_days=4,
        expedited_days=3,
        moq=50,
        availability=explicit(
            AvailabilityStatus.AVAILABLE,
            "unit-mismatch",
            "expedited_availability",
        ),
        condition=missing(),
        regions=explicit(
            ["India"], "unit-mismatch", "delivery_regions"
        ),
    )

    supplier.unit = explicit(
        "ton",
        "unit-mismatch",
        "unit",
    )

    response = RecoveryEvaluationService().evaluate(
        scenario(),
        [supplier],
    )

    result = response.results[0]

    assert result.standard.outcome == RecoveryOutcome.INFEASIBLE
    assert result.expedited.outcome == RecoveryOutcome.INFEASIBLE


def test_missing_lead_time_is_insufficient_when_no_hard_failure_exists():
    supplier = make_supplier(
        supplier_id="missing-lead",
        name="Missing Lead Supplier",
        standard_days=4,
        expedited_days=3,
        moq=50,
        availability=explicit(
            AvailabilityStatus.AVAILABLE,
            "missing-lead",
            "expedited_availability",
        ),
        condition=missing(),
        regions=explicit(
            ["India"], "missing-lead", "delivery_regions"
        ),
    )

    supplier.standard_lead_time_days = missing()

    response = RecoveryEvaluationService().evaluate(
        scenario(),
        [supplier],
    )

    assert (
        response.results[0].standard.outcome
        == RecoveryOutcome.INSUFFICIENT_EVIDENCE
    )


def test_no_supplier_evidence_returns_empty_result():
    response = RecoveryEvaluationService().evaluate(
        scenario(),
        [],
    )

    assert response.suppliers_evaluated == 0
    assert response.results == []



def test_lead_time_exactly_equal_to_deadline_is_satisfied():
    supplier = sample_suppliers()[2]

    response = RecoveryEvaluationService().evaluate(
        scenario(),
        [supplier],
    )

    result = response.results[0]

    lead_constraint = next(
        item for item in result.expedited.constraints
        if item.constraint_name == "lead_time"
    )

    assert lead_constraint.status == ConstraintStatus.SATISFIED
    assert lead_constraint.actual_value == 6
    assert lead_constraint.required_value == 6


def test_lead_time_exceeding_deadline_by_one_day_is_infeasible():
    supplier = make_supplier(
        supplier_id="one-day-late",
        name="One Day Late Supplier",
        standard_days=7,
        expedited_days=7,
        moq=50,
        availability=explicit(
            AvailabilityStatus.AVAILABLE,
            "one-day-late",
            "expedited_availability",
        ),
        condition=missing(),
        regions=explicit(
            ["India"], "one-day-late", "delivery_regions"
        ),
    )

    response = RecoveryEvaluationService().evaluate(
        scenario(),
        [supplier],
    )

    result = response.results[0]

    assert result.standard.outcome == RecoveryOutcome.INFEASIBLE

    lead_constraint = next(
        item for item in result.standard.constraints
        if item.constraint_name == "lead_time"
    )

    assert lead_constraint.status == ConstraintStatus.FAILED
    assert lead_constraint.actual_value == 7
    assert lead_constraint.required_value == 6


def test_quantity_exactly_equal_to_moq_is_satisfied():
    supplier = sample_suppliers()[2]

    exact_moq_scenario = scenario().model_copy(
        update={"requested_quantity": Decimal("50")}
    )

    response = RecoveryEvaluationService().evaluate(
        exact_moq_scenario,
        [supplier],
    )

    result = response.results[0]

    moq_constraint = next(
        item for item in result.expedited.constraints
        if item.constraint_name == "minimum_order_quantity"
    )

    assert moq_constraint.status == ConstraintStatus.SATISFIED
    assert moq_constraint.actual_value == "50"
    assert moq_constraint.required_value == 50


def test_unsupported_delivery_region_is_infeasible():
    supplier = make_supplier(
        supplier_id="europe-only",
        name="Europe Only Supplier",
        standard_days=4,
        expedited_days=3,
        moq=50,
        availability=explicit(
            AvailabilityStatus.AVAILABLE,
            "europe-only",
            "expedited_availability",
        ),
        condition=missing(),
        regions=explicit(
            ["Europe"], "europe-only", "delivery_regions"
        ),
    )

    response = RecoveryEvaluationService().evaluate(
        scenario(),
        [supplier],
    )

    result = response.results[0]

    assert result.standard.outcome == RecoveryOutcome.INFEASIBLE
    assert result.expedited.outcome == RecoveryOutcome.INFEASIBLE


def test_explicitly_unavailable_expedited_delivery_is_infeasible():
    supplier = sample_suppliers()[2]

    supplier.expedited_availability = explicit(
        AvailabilityStatus.UNAVAILABLE,
        "advanced",
        "expedited_availability",
    )

    response = RecoveryEvaluationService().evaluate(
        scenario(),
        [supplier],
    )

    result = response.results[0]

    assert result.expedited.outcome == RecoveryOutcome.INFEASIBLE

    availability_constraint = next(
        item for item in result.expedited.constraints
        if item.constraint_name == "expedited_availability"
    )

    assert availability_constraint.status == ConstraintStatus.FAILED


def test_ambiguous_moq_produces_insufficient_evidence():
    supplier = sample_suppliers()[2]

    supplier.minimum_order_quantity = FieldEvidence[int](
        state=EvidenceState.AMBIGUOUS,
        references=[
            make_reference("advanced", "minimum_order_quantity")
        ],
        note="MOQ wording could not be parsed.",
    )

    response = RecoveryEvaluationService().evaluate(
        scenario(),
        [supplier],
    )

    result = response.results[0]

    assert result.expedited.outcome == RecoveryOutcome.INSUFFICIENT_EVIDENCE
    assert "minimum_order_quantity" in result.expedited.missing_information


def test_conflicting_moq_produces_insufficient_evidence():
    supplier = sample_suppliers()[2]

    supplier.minimum_order_quantity = FieldEvidence[int](
        state=EvidenceState.CONFLICTING,
        references=[
            make_reference("advanced", "minimum_order_quantity"),
            EvidenceReference(
                document_id="advanced-second",
                chunk_id="chunk-advanced-second",
                filename="advanced-policy-revision.txt",
                field_name="minimum_order_quantity",
                source_text="Minimum Order Quantity: 100 kg",
            ),
        ],
        note="Conflicting MOQ values were found.",
    )

    response = RecoveryEvaluationService().evaluate(
        scenario(),
        [supplier],
    )

    result = response.results[0]

    assert result.expedited.outcome == RecoveryOutcome.INSUFFICIENT_EVIDENCE
    assert "minimum_order_quantity" in result.expedited.missing_information
