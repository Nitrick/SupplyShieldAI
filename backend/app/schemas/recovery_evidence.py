
from datetime import datetime, timezone
from enum import Enum
from typing import Generic, TypeVar

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    PositiveInt,
    model_validator,
)
from datetime import date, datetime, timezone
from decimal import Decimal

T = TypeVar("T")


# ---------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------


class DeliveryMode(str, Enum):
    STANDARD = "STANDARD"
    EXPEDITED = "EXPEDITED"


class EvidenceState(str, Enum):
    EXPLICIT = "EXPLICIT"
    MISSING = "MISSING"
    AMBIGUOUS = "AMBIGUOUS"
    CONFLICTING = "CONFLICTING"
    CALCULATED = "CALCULATED"


class AvailabilityStatus(str, Enum):
    AVAILABLE = "AVAILABLE"
    CONDITIONAL = "CONDITIONAL"
    UNKNOWN = "UNKNOWN"
    UNAVAILABLE = "UNAVAILABLE"


class ConstraintStatus(str, Enum):
    SATISFIED = "SATISFIED"
    CONDITIONAL = "CONDITIONAL"
    FAILED = "FAILED"
    INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"
    NOT_APPLICABLE = "NOT_APPLICABLE"


class RecoveryOutcome(str, Enum):
    FEASIBLE = "FEASIBLE"
    CONDITIONAL = "CONDITIONAL"
    INFEASIBLE = "INFEASIBLE"
    INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"


# ---------------------------------------------------------------------
# Evidence source reference
# ---------------------------------------------------------------------


class EvidenceReference(BaseModel):
    """
    Identifies the exact source from which a supplier fact was obtained.

    Similarity and retrieval distance are diagnostic information only.
    They must never be interpreted as feasibility or confidence scores.
    """

    model_config = ConfigDict(extra="forbid")

    document_id: str = Field(min_length=1)
    chunk_id: str = Field(min_length=1)
    filename: str = Field(min_length=1)

    field_name: str = Field(min_length=1)
    source_text: str = Field(min_length=1)

    page_number: PositiveInt | None = None

    retrieval_distance: float | None = Field(
        default=None,
        ge=0,
    )


# ---------------------------------------------------------------------
# Generic field evidence
# ---------------------------------------------------------------------


class FieldEvidence(BaseModel, Generic[T]):
    """
    Represents a business field together with its evidence state.

    The state determines whether a value and source references
    are required or allowed.
    """

    model_config = ConfigDict(extra="forbid")

    state: EvidenceState

    value: T | None = None

    references: list[EvidenceReference] = Field(
        default_factory=list
    )

    note: str | None = None

    @model_validator(mode="after")
    def validate_evidence_consistency(self):
        reference_count = len(self.references)

        if self.state == EvidenceState.EXPLICIT:
            if self.value is None:
                raise ValueError(
                    "EXPLICIT evidence must contain a value."
                )

            if reference_count < 1:
                raise ValueError(
                    "EXPLICIT evidence requires at least one "
                    "source reference."
                )

        elif self.state == EvidenceState.MISSING:
            if self.value is not None:
                raise ValueError(
                    "MISSING evidence cannot contain a value."
                )

            if reference_count:
                raise ValueError(
                    "MISSING evidence cannot contain source "
                    "references."
                )

        elif self.state == EvidenceState.AMBIGUOUS:
            if self.value is not None:
                raise ValueError(
                    "AMBIGUOUS evidence cannot contain a "
                    "confirmed value."
                )

            if reference_count < 1:
                raise ValueError(
                    "AMBIGUOUS evidence requires at least one "
                    "source reference."
                )

        elif self.state == EvidenceState.CONFLICTING:
            if self.value is not None:
                raise ValueError(
                    "CONFLICTING evidence cannot contain a "
                    "selected value."
                )

            if reference_count < 2:
                raise ValueError(
                    "CONFLICTING evidence requires at least "
                    "two source references."
                )

        elif self.state == EvidenceState.CALCULATED:
            if self.value is None:
                raise ValueError(
                    "CALCULATED evidence must contain a value."
                )

            if reference_count < 1:
                raise ValueError(
                    "CALCULATED evidence requires references "
                    "to its input evidence."
                )

            if not self.note or not self.note.strip():
                raise ValueError(
                    "CALCULATED evidence requires a calculation "
                    "explanation in note."
                )

        return self


# ---------------------------------------------------------------------
# Structured supplier evidence
# ---------------------------------------------------------------------


class SupplierEvidence(BaseModel):
    """
    Structured supplier information extracted from indexed documents.

    This model stores supplier facts and their sources.
    It does not decide whether a supplier is feasible for a scenario.
    """

    model_config = ConfigDict(extra="forbid")

    supplier_id: str = Field(min_length=1)

    supplier_name: FieldEvidence[str]

    material_name: FieldEvidence[str]

    standard_lead_time_days: FieldEvidence[PositiveInt]

    expedited_lead_time_days: FieldEvidence[PositiveInt]

    minimum_order_quantity: FieldEvidence[Decimal]

    unit: FieldEvidence[str]

    expedited_availability: FieldEvidence[AvailabilityStatus]

    expedited_condition: FieldEvidence[str]

    delivery_regions: FieldEvidence[list[str]]

    # Policy-document provenance.
    # Missing metadata remains explicitly represented as MISSING.
    policy_version: FieldEvidence[str] = Field(
        default_factory=lambda: FieldEvidence[str](
            state=EvidenceState.MISSING
        )
    )

    effective_from: FieldEvidence[date] = Field(
        default_factory=lambda: FieldEvidence[date](
            state=EvidenceState.MISSING
        )
    )

    effective_to: FieldEvidence[date] = Field(
        default_factory=lambda: FieldEvidence[date](
            state=EvidenceState.MISSING
        )
    )

    source_document_ids: list[str] = Field(
        default_factory=list
    )

    extracted_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )

    @model_validator(mode="after")
    def validate_supplier_evidence(self):
        moq = self.minimum_order_quantity.value

        if moq is not None:
            if not moq.is_finite() or moq <= Decimal("0"):
                raise ValueError(
                    "Minimum order quantity must be a "
                    "finite positive decimal."
                )

        effective_from = self.effective_from.value
        effective_to = self.effective_to.value

        if (
            effective_from is not None
            and effective_to is not None
            and effective_to < effective_from
        ):
            raise ValueError(
                "Policy effective_to cannot be earlier "
                "than effective_from."
            )

        return self
