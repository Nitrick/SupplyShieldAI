
import pytest

from decimal import Decimal
from pydantic import ValidationError

from app.schemas.recovery_evidence import (
    ConstraintStatus,
    DeliveryMode,
    RecoveryOutcome,
)

from app.schemas.recovery_evaluation import (
    ConstraintEvaluation,
    DeliveryModeEvaluation,
    RecoveryEvaluationResponse,
    RecoveryScenario,
    SupplierRecoveryResult,
)


@pytest.fixture
def scenario():
    return RecoveryScenario(
        scenario_id="SCN-RAG-001",
        material_name="Industrial Steel",
        requested_quantity=Decimal("150"),
        unit="kg",
        destination_region="India",
        required_by_days=6,
    )


@pytest.fixture
def standard_evaluation():
    return DeliveryModeEvaluation(
        mode=DeliveryMode.STANDARD,
        outcome=RecoveryOutcome.INFEASIBLE,
        lead_time_days=10,
        summary="Standard delivery exceeds the required deadline.",
        constraints=[
            ConstraintEvaluation(
                constraint_name="lead_time",
                status=ConstraintStatus.FAILED,
                actual_value=10,
                required_value=6,
                explanation="Supplier requires 10 days, but only 6 days are available.",
            )
        ],
    )


@pytest.fixture
def expedited_evaluation():
    return DeliveryModeEvaluation(
        mode=DeliveryMode.EXPEDITED,
        outcome=RecoveryOutcome.CONDITIONAL,
        lead_time_days=5,
        required_confirmations=[
            "Confirm expedited delivery availability."
        ],
        summary="Delivery meets the deadline, subject to stock confirmation.",
        constraints=[
            ConstraintEvaluation(
                constraint_name="lead_time",
                status=ConstraintStatus.SATISFIED,
                actual_value=5,
                required_value=6,
                explanation="Five-day delivery meets the six-day deadline.",
            ),
            ConstraintEvaluation(
                constraint_name="availability",
                status=ConstraintStatus.CONDITIONAL,
                explanation="Expedited availability requires confirmation.",
                required_action="Confirm available stock with the supplier.",
            ),
        ],
    )


def test_recovery_scenario_accepts_valid_input(scenario):
    assert scenario.material_name == "Industrial Steel"
    assert scenario.requested_quantity == Decimal("150")
    assert scenario.required_by_days == 6


def test_recovery_scenario_accepts_immediate_deadline():
    scenario = RecoveryScenario(
        material_name="Industrial Steel",
        requested_quantity=Decimal("150"),
        unit="kg",
        destination_region="India",
        required_by_days=0,
    )

    assert scenario.required_by_days == 0


@pytest.mark.parametrize(
    "quantity",
    [
        Decimal("0"),
        Decimal("-10"),
    ],
)
def test_recovery_scenario_rejects_invalid_quantity(quantity):
    with pytest.raises(ValidationError):
        RecoveryScenario(
            material_name="Industrial Steel",
            requested_quantity=quantity,
            unit="kg",
            destination_region="India",
            required_by_days=6,
        )


def test_recovery_scenario_rejects_negative_deadline():
    with pytest.raises(ValidationError):
        RecoveryScenario(
            material_name="Industrial Steel",
            requested_quantity=Decimal("150"),
            unit="kg",
            destination_region="India",
            required_by_days=-1,
        )


def test_conditional_constraint_requires_action():
    with pytest.raises(ValidationError):
        ConstraintEvaluation(
            constraint_name="availability",
            status=ConstraintStatus.CONDITIONAL,
            explanation="Availability is not confirmed.",
        )


def test_conditional_constraint_accepts_action():
    result = ConstraintEvaluation(
        constraint_name="availability",
        status=ConstraintStatus.CONDITIONAL,
        explanation="Availability is not confirmed.",
        required_action="Confirm stock with supplier.",
    )

    assert result.status == ConstraintStatus.CONDITIONAL


def test_conditional_delivery_requires_confirmation():
    with pytest.raises(ValidationError):
        DeliveryModeEvaluation(
            mode=DeliveryMode.EXPEDITED,
            outcome=RecoveryOutcome.CONDITIONAL,
            lead_time_days=5,
            summary="Delivery is subject to confirmation.",
        )


def test_insufficient_evidence_requires_missing_information():
    with pytest.raises(ValidationError):
        DeliveryModeEvaluation(
            mode=DeliveryMode.STANDARD,
            outcome=RecoveryOutcome.INSUFFICIENT_EVIDENCE,
            summary="Required supplier information is missing.",
        )


def test_supplier_rejects_incorrect_delivery_modes(
    standard_evaluation,
    expedited_evaluation,
):
    with pytest.raises(ValidationError):
        SupplierRecoveryResult(
            supplier_id="supplier-001",
            supplier_name="Test Supplier",
            standard=expedited_evaluation,
            expedited=standard_evaluation,
        )


def test_supplier_accepts_independent_delivery_modes(
    standard_evaluation,
    expedited_evaluation,
):
    result = SupplierRecoveryResult(
        supplier_id="supplier-001",
        supplier_name="Test Supplier",
        standard=standard_evaluation,
        expedited=expedited_evaluation,
    )

    assert result.standard.outcome == RecoveryOutcome.INFEASIBLE
    assert result.expedited.outcome == RecoveryOutcome.CONDITIONAL


def test_response_validates_supplier_count(
    scenario,
    standard_evaluation,
    expedited_evaluation,
):
    supplier = SupplierRecoveryResult(
        supplier_id="supplier-001",
        supplier_name="Test Supplier",
        standard=standard_evaluation,
        expedited=expedited_evaluation,
    )

    response = RecoveryEvaluationResponse(
        scenario=scenario,
        suppliers_evaluated=1,
        results=[supplier],
    )

    assert response.suppliers_evaluated == 1
    assert len(response.results) == 1


def test_response_rejects_incorrect_supplier_count(scenario):
    with pytest.raises(ValidationError):
        RecoveryEvaluationResponse(
            scenario=scenario,
            suppliers_evaluated=2,
            results=[],
        )


def test_response_rejects_duplicate_supplier_ids(
    scenario,
    standard_evaluation,
    expedited_evaluation,
):
    supplier_one = SupplierRecoveryResult(
        supplier_id="supplier-001",
        supplier_name="Supplier One",
        standard=standard_evaluation,
        expedited=expedited_evaluation,
    )

    supplier_two = SupplierRecoveryResult(
        supplier_id="supplier-001",
        supplier_name="Supplier Two",
        standard=standard_evaluation,
        expedited=expedited_evaluation,
    )

    with pytest.raises(ValidationError):
        RecoveryEvaluationResponse(
            scenario=scenario,
            suppliers_evaluated=2,
            results=[supplier_one, supplier_two],
        )
