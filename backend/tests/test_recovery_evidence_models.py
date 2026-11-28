
from decimal import Decimal
from datetime import date
import pytest

from pydantic import ValidationError

from app.schemas.recovery_evidence import (
    AvailabilityStatus,
    EvidenceReference,
    EvidenceState,
    FieldEvidence,
    SupplierEvidence,
)


@pytest.fixture
def source_reference():
    return EvidenceReference(
        document_id="doc-001",
        chunk_id="chunk-001",
        filename="supplier-policy.txt",
        field_name="expedited_lead_time_days",
        source_text="Expedited delivery takes 4 days.",
    )


def test_explicit_evidence_requires_value_and_reference(
    source_reference,
):
    evidence = FieldEvidence[int](
        state=EvidenceState.EXPLICIT,
        value=4,
        references=[source_reference],
    )

    assert evidence.value == 4
    assert evidence.state == EvidenceState.EXPLICIT


def test_explicit_evidence_rejects_missing_value(
    source_reference,
):
    with pytest.raises(ValidationError):
        FieldEvidence[int](
            state=EvidenceState.EXPLICIT,
            references=[source_reference],
        )


def test_explicit_evidence_requires_reference():
    with pytest.raises(ValidationError):
        FieldEvidence[int](
            state=EvidenceState.EXPLICIT,
            value=4,
        )


def test_missing_evidence_accepts_empty_value():
    evidence = FieldEvidence[int](
        state=EvidenceState.MISSING,
    )

    assert evidence.value is None
    assert evidence.references == []


def test_missing_evidence_rejects_value(
    source_reference,
):
    with pytest.raises(ValidationError):
        FieldEvidence[int](
            state=EvidenceState.MISSING,
            value=4,
            references=[source_reference],
        )


def test_ambiguous_evidence_requires_reference(
    source_reference,
):
    evidence = FieldEvidence[int](
        state=EvidenceState.AMBIGUOUS,
        references=[source_reference],
    )

    assert evidence.value is None
    assert evidence.state == EvidenceState.AMBIGUOUS


def test_conflicting_evidence_requires_two_references(
    source_reference,
):
    with pytest.raises(ValidationError):
        FieldEvidence[int](
            state=EvidenceState.CONFLICTING,
            references=[source_reference],
        )


def test_calculated_evidence_requires_explanation(
    source_reference,
):
    with pytest.raises(ValidationError):
        FieldEvidence[int](
            state=EvidenceState.CALCULATED,
            value=10,
            references=[source_reference],
        )


def test_calculated_evidence_accepts_explanation(
    source_reference,
):
    evidence = FieldEvidence[int](
        state=EvidenceState.CALCULATED,
        value=10,
        references=[source_reference],
        note="Calculated from two referenced lead-time values.",
    )

    assert evidence.value == 10
    assert evidence.state == EvidenceState.CALCULATED


def test_supplier_evidence_rejects_negative_lead_time(
    source_reference,
):
    with pytest.raises(ValidationError):
        SupplierEvidence(
            supplier_id="supplier-001",
            supplier_name=FieldEvidence[str](
                state=EvidenceState.EXPLICIT,
                value="Test Supplier",
                references=[source_reference],
            ),
            material_name=FieldEvidence[str](
                state=EvidenceState.EXPLICIT,
                value="Industrial Steel",
                references=[source_reference],
            ),
            standard_lead_time_days=FieldEvidence[int](
                state=EvidenceState.EXPLICIT,
                value=-2,
                references=[source_reference],
            ),
            expedited_lead_time_days=FieldEvidence[int](
                state=EvidenceState.MISSING,
            ),
            minimum_order_quantity=FieldEvidence[int](
                state=EvidenceState.MISSING,
            ),
            unit=FieldEvidence[str](
                state=EvidenceState.MISSING,
            ),
            expedited_availability=FieldEvidence[
                AvailabilityStatus
            ](
                state=EvidenceState.MISSING,
            ),
            expedited_condition=FieldEvidence[str](
                state=EvidenceState.MISSING,
            ),
            delivery_regions=FieldEvidence[list[str]](
                state=EvidenceState.MISSING,
            ),
        )


def test_supplier_evidence_accepts_missing_availability(
    source_reference,
):
    supplier = SupplierEvidence(
        supplier_id="supplier-001",
        supplier_name=FieldEvidence[str](
            state=EvidenceState.EXPLICIT,
            value="Test Supplier",
            references=[source_reference],
        ),
        material_name=FieldEvidence[str](
            state=EvidenceState.EXPLICIT,
            value="Industrial Steel",
            references=[source_reference],
        ),
        standard_lead_time_days=FieldEvidence[int](
            state=EvidenceState.EXPLICIT,
            value=7,
            references=[source_reference],
        ),
        expedited_lead_time_days=FieldEvidence[int](
            state=EvidenceState.EXPLICIT,
            value=4,
            references=[source_reference],
        ),
        minimum_order_quantity=FieldEvidence[int](
            state=EvidenceState.EXPLICIT,
            value=200,
            references=[source_reference],
        ),
        unit=FieldEvidence[str](
            state=EvidenceState.EXPLICIT,
            value="kg",
            references=[source_reference],
        ),
        expedited_availability=FieldEvidence[
            AvailabilityStatus
        ](
            state=EvidenceState.MISSING,
        ),
        expedited_condition=FieldEvidence[str](
            state=EvidenceState.MISSING,
        ),
        delivery_regions=FieldEvidence[list[str]](
            state=EvidenceState.EXPLICIT,
            value=["India", "Europe"],
            references=[source_reference],
        ),
    )

    assert supplier.supplier_id == "supplier-001"
    assert supplier.expedited_availability.state == (
        EvidenceState.MISSING
    )
    assert supplier.standard_lead_time_days.value == 7


def test_supplier_evidence_accepts_fractional_moq(
    source_reference,
):
    supplier = SupplierEvidence(
        supplier_id="supplier-001",
        supplier_name=FieldEvidence[str](
            state=EvidenceState.EXPLICIT,
            value="Test Supplier",
            references=[source_reference],
        ),
        material_name=FieldEvidence[str](
            state=EvidenceState.EXPLICIT,
            value="Industrial Steel",
            references=[source_reference],
        ),
        standard_lead_time_days=FieldEvidence[int](
            state=EvidenceState.EXPLICIT,
            value=7,
            references=[source_reference],
        ),
        expedited_lead_time_days=FieldEvidence[int](
            state=EvidenceState.MISSING,
        ),
        minimum_order_quantity=FieldEvidence[Decimal](
            state=EvidenceState.EXPLICIT,
            value=Decimal("12.5"),
            references=[source_reference],
        ),
        unit=FieldEvidence[str](
            state=EvidenceState.EXPLICIT,
            value="kg",
            references=[source_reference],
        ),
        expedited_availability=FieldEvidence[
            AvailabilityStatus
        ](
            state=EvidenceState.MISSING,
        ),
        expedited_condition=FieldEvidence[str](
            state=EvidenceState.MISSING,
        ),
        delivery_regions=FieldEvidence[list[str]](
            state=EvidenceState.MISSING,
        ),
    )

    assert supplier.minimum_order_quantity.value == Decimal("12.5")
    assert supplier.policy_version.state == EvidenceState.MISSING
    assert supplier.effective_from.state == EvidenceState.MISSING
    assert supplier.effective_to.state == EvidenceState.MISSING


@pytest.mark.parametrize(
    "invalid_quantity",
    [
        Decimal("0"),
        Decimal("-1"),
        Decimal("NaN"),
        Decimal("Infinity"),
    ],
)
def test_supplier_evidence_rejects_invalid_moq(
    source_reference,
    invalid_quantity,
):
    with pytest.raises(ValidationError):
        SupplierEvidence(
            supplier_id="supplier-001",
            supplier_name=FieldEvidence[str](
                state=EvidenceState.EXPLICIT,
                value="Test Supplier",
                references=[source_reference],
            ),
            material_name=FieldEvidence[str](
                state=EvidenceState.EXPLICIT,
                value="Industrial Steel",
                references=[source_reference],
            ),
            standard_lead_time_days=FieldEvidence[int](
                state=EvidenceState.MISSING,
            ),
            expedited_lead_time_days=FieldEvidence[int](
                state=EvidenceState.MISSING,
            ),
            minimum_order_quantity=FieldEvidence[Decimal](
                state=EvidenceState.EXPLICIT,
                value=invalid_quantity,
                references=[source_reference],
            ),
            unit=FieldEvidence[str](
                state=EvidenceState.MISSING,
            ),
            expedited_availability=FieldEvidence[
                AvailabilityStatus
            ](
                state=EvidenceState.MISSING,
            ),
            expedited_condition=FieldEvidence[str](
                state=EvidenceState.MISSING,
            ),
            delivery_regions=FieldEvidence[list[str]](
                state=EvidenceState.MISSING,
            ),
        )


def test_supplier_evidence_rejects_invalid_policy_date_range(
    source_reference,
):
    with pytest.raises(ValidationError):
        SupplierEvidence(
            supplier_id="supplier-001",
            supplier_name=FieldEvidence[str](
                state=EvidenceState.EXPLICIT,
                value="Test Supplier",
                references=[source_reference],
            ),
            material_name=FieldEvidence[str](
                state=EvidenceState.EXPLICIT,
                value="Industrial Steel",
                references=[source_reference],
            ),
            standard_lead_time_days=FieldEvidence[int](
                state=EvidenceState.MISSING,
            ),
            expedited_lead_time_days=FieldEvidence[int](
                state=EvidenceState.MISSING,
            ),
            minimum_order_quantity=FieldEvidence[Decimal](
                state=EvidenceState.MISSING,
            ),
            unit=FieldEvidence[str](
                state=EvidenceState.MISSING,
            ),
            expedited_availability=FieldEvidence[
                AvailabilityStatus
            ](
                state=EvidenceState.MISSING,
            ),
            expedited_condition=FieldEvidence[str](
                state=EvidenceState.MISSING,
            ),
            delivery_regions=FieldEvidence[list[str]](
                state=EvidenceState.MISSING,
            ),
            effective_from=FieldEvidence[date](
                state=EvidenceState.EXPLICIT,
                value=date(2026, 12, 1),
                references=[source_reference],
            ),
            effective_to=FieldEvidence[date](
                state=EvidenceState.EXPLICIT,
                value=date(2026, 11, 1),
                references=[source_reference],
            ),
        )
