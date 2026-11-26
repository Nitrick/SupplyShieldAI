
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any
from uuid import uuid4

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    PositiveInt,
    model_validator,
)

from app.schemas.recovery_evidence import (
    ConstraintStatus,
    DeliveryMode,
    EvidenceReference,
    RecoveryOutcome,
)


# ---------------------------------------------------------------------
# Recovery scenario
# ---------------------------------------------------------------------


class RecoveryScenario(BaseModel):
    """
    Represents the material requirement that must be evaluated.

    This model describes the business request, not its feasibility.
    """

    model_config = ConfigDict(extra="forbid")

    scenario_id: str = Field(
        default_factory=lambda: str(uuid4()),
        min_length=1,
    )

    material_name: str = Field(min_length=1)

    requested_quantity: Decimal = Field(gt=0)

    unit: str = Field(min_length=1)

    destination_region: str = Field(min_length=1)

    # Zero means the material is required immediately.
    required_by_days: int = Field(ge=0)

    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )

    @model_validator(mode="after")
    def validate_scenario_strings(self):
        for field_name in (
            "material_name",
            "unit",
            "destination_region",
        ):
            value = getattr(self, field_name)

            if not value.strip():
                raise ValueError(
                    f"{field_name} cannot contain only whitespace."
                )

        return self


# ---------------------------------------------------------------------
# Individual constraint evaluation
# ---------------------------------------------------------------------


class ConstraintEvaluation(BaseModel):
    """
    Records the result of checking one business constraint.

    A result must explain why the constraint received its status.
    """

    model_config = ConfigDict(extra="forbid")

    constraint_name: str = Field(min_length=1)

    status: ConstraintStatus

    actual_value: Any = None

    required_value: Any = None

    explanation: str = Field(min_length=1)

    required_action: str | None = None

    references: list[EvidenceReference] = Field(
        default_factory=list
    )

    @model_validator(mode="after")
    def validate_explanation_and_action(self):
        if not self.explanation.strip():
            raise ValueError(
                "Constraint explanation cannot be empty."
            )

        if self.status == ConstraintStatus.CONDITIONAL:
            if not self.required_action or not self.required_action.strip():
                raise ValueError(
                    "CONDITIONAL constraints require a required action."
                )

        return self


# ---------------------------------------------------------------------
# One delivery mode evaluation
# ---------------------------------------------------------------------


class DeliveryModeEvaluation(BaseModel):
    """
    Evaluation of one delivery mode for one supplier.

    Standard and expedited delivery must be evaluated independently.
    """

    model_config = ConfigDict(extra="forbid")

    mode: DeliveryMode

    outcome: RecoveryOutcome

    lead_time_days: PositiveInt | None = None

    constraints: list[ConstraintEvaluation] = Field(
        default_factory=list
    )

    required_confirmations: list[str] = Field(
        default_factory=list
    )

    missing_information: list[str] = Field(
        default_factory=list
    )

    summary: str = Field(min_length=1)

    @model_validator(mode="after")
    def validate_evaluation_details(self):
        if not self.summary.strip():
            raise ValueError("Evaluation summary cannot be empty.")

        if self.outcome == RecoveryOutcome.CONDITIONAL:
            if not self.required_confirmations:
                raise ValueError(
                    "CONDITIONAL outcome requires at least one "
                    "confirmation."
                )

        if self.outcome == RecoveryOutcome.INSUFFICIENT_EVIDENCE:
            if not self.missing_information:
                raise ValueError(
                    "INSUFFICIENT_EVIDENCE requires missing "
                    "information to be identified."
                )

        return self


# ---------------------------------------------------------------------
# Supplier recovery result
# ---------------------------------------------------------------------

class InvalidSupplierDocument(BaseModel):
    """
    Identifies a supplier document that was recognized but whose
    structured evidence failed validation.
    """

    model_config = ConfigDict(extra="forbid")

    document_id: str = Field(min_length=1)
    reason: str = Field(min_length=1)

    @model_validator(mode="after")
    def validate_strings(self):
        if not self.document_id.strip():
            raise ValueError("Document ID cannot be empty.")

        if not self.reason.strip():
            raise ValueError("Invalid document reason cannot be empty.")

        return self


class UnreadableDocument(BaseModel):
    """
    Identifies an indexed document that could not be inspected because
    its chunk structure or metadata was malformed.
    """

    model_config = ConfigDict(extra="forbid")

    document_id: str = Field(min_length=1)
    chunk_id: str | None = None
    reason: str = Field(min_length=1)

    @model_validator(mode="after")
    def validate_strings(self):
        if not self.document_id.strip():
            raise ValueError("Document ID cannot be empty.")

        if self.chunk_id is not None and not self.chunk_id.strip():
            raise ValueError("Chunk ID cannot be empty when provided.")

        if not self.reason.strip():
            raise ValueError("Unreadable document reason cannot be empty.")

        return self


class SupplierRecoveryResult(BaseModel):
    """
    Holds independent standard and expedited evaluations
    for a single supplier.
    """

    model_config = ConfigDict(extra="forbid")

    supplier_id: str = Field(min_length=1)

    supplier_name: str = Field(min_length=1)

    standard: DeliveryModeEvaluation

    expedited: DeliveryModeEvaluation

    @model_validator(mode="after")
    def validate_delivery_modes(self):
        if self.standard.mode != DeliveryMode.STANDARD:
            raise ValueError(
                "The standard evaluation must use STANDARD mode."
            )

        if self.expedited.mode != DeliveryMode.EXPEDITED:
            raise ValueError(
                "The expedited evaluation must use EXPEDITED mode."
            )

        return self


class EvidenceCoverage(BaseModel):
    """
    Describes how completely indexed documents were inspected
    during supplier recovery evaluation.

    Document categories are mutually exclusive:
    - supplier documents identified
    - documents without chunks
    - unreadable documents

    Invalid supplier documents are a subset of identified supplier
    documents, not a separate document category.
    """

    model_config = ConfigDict(extra="forbid")

    indexed_documents_total: int = Field(ge=0)

    indexed_documents_scanned: int = Field(ge=0)

    supplier_documents_identified: int = Field(ge=0)

    documents_without_chunks: int = Field(ge=0)

    unreadable_documents: list[UnreadableDocument] = Field(
        default_factory=list
    )

    all_indexed_documents_scanned: bool

    invalid_supplier_documents: list[InvalidSupplierDocument] = Field(
        default_factory=list
    )

    warnings: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_coverage_counts(self):
        if self.indexed_documents_scanned > self.indexed_documents_total:
            raise ValueError(
                "Scanned documents cannot exceed indexed documents."
            )

        if self.supplier_documents_identified > self.indexed_documents_scanned:
            raise ValueError(
                "Identified supplier documents cannot exceed scanned documents."
            )

        if self.documents_without_chunks > self.indexed_documents_scanned:
            raise ValueError(
                "Documents without chunks cannot exceed scanned documents."
            )

        categorized_documents = (
            self.supplier_documents_identified
            + self.documents_without_chunks
            + len(self.unreadable_documents)
        )

        if categorized_documents > self.indexed_documents_scanned:
            raise ValueError(
                "Supplier, empty, and unreadable document counts "
                "cannot exceed scanned documents."
            )

        expected_complete = (
            self.indexed_documents_scanned
            == self.indexed_documents_total
        )

        if self.all_indexed_documents_scanned != expected_complete:
            raise ValueError(
                "all_indexed_documents_scanned does not match coverage counts."
            )

        invalid_document_ids = [
            document.document_id
            for document in self.invalid_supplier_documents
        ]

        if len(invalid_document_ids) != len(set(invalid_document_ids)):
            raise ValueError(
                "Invalid supplier document IDs must be unique."
            )

        if (
            len(self.invalid_supplier_documents)
            > self.supplier_documents_identified
        ):
            raise ValueError(
                "Invalid supplier documents cannot exceed "
                "identified supplier documents."
            )

        unreadable_document_ids = [
            document.document_id
            for document in self.unreadable_documents
        ]

        if len(unreadable_document_ids) != len(set(unreadable_document_ids)):
            raise ValueError(
                "Unreadable document IDs must be unique."
            )

        overlapping_document_ids = (
            set(invalid_document_ids)
            & set(unreadable_document_ids)
        )

        if overlapping_document_ids:
            raise ValueError(
                "A document cannot be both unreadable and an invalid "
                "supplier document."
            )

        return self


class InvalidSupplierDocument(BaseModel):
    """
    Identifies a supplier document that was recognized but whose
    structured evidence failed validation.
    """

    model_config = ConfigDict(extra="forbid")

    document_id: str = Field(min_length=1)
    reason: str = Field(min_length=1)


class EvidenceCoverage(BaseModel):
    """
    Describes how completely indexed documents were inspected
    during supplier recovery evaluation.
    """

    model_config = ConfigDict(extra="forbid")

    indexed_documents_total: int = Field(ge=0)

    indexed_documents_scanned: int = Field(ge=0)

    supplier_documents_identified: int = Field(ge=0)

    documents_without_chunks: int = Field(ge=0)

    unreadable_documents: list[UnreadableDocument] = Field(
        default_factory=list
    )

    all_indexed_documents_scanned: bool

    invalid_supplier_documents: list[InvalidSupplierDocument] = Field(
        default_factory=list
    )

    warnings: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_coverage_counts(self):
        if self.indexed_documents_scanned > self.indexed_documents_total:
            raise ValueError(
                "Scanned documents cannot exceed indexed documents."
            )

        if self.supplier_documents_identified > self.indexed_documents_scanned:
            raise ValueError(
                "Identified supplier documents cannot exceed scanned documents."
            )

        if self.documents_without_chunks > self.indexed_documents_scanned:
            raise ValueError(
                "Documents without chunks cannot exceed scanned documents."
            )

        if self.documents_without_chunks > self.indexed_documents_scanned:
            raise ValueError(
                "Documents without chunks cannot exceed scanned documents."
            )

        if (
            self.supplier_documents_identified
            + self.documents_without_chunks
            + len(self.unreadable_documents)
            > self.indexed_documents_scanned
        ):
            raise ValueError(
                "Supplier, empty, and unreadable document counts "
                "cannot exceed scanned documents."
            )

        expected_complete = (
            self.indexed_documents_scanned
            == self.indexed_documents_total
        )

        if self.all_indexed_documents_scanned != expected_complete:
            raise ValueError(
                "all_indexed_documents_scanned does not match coverage counts."
            )

        invalid_document_ids = [
            document.document_id
            for document in self.invalid_supplier_documents
        ]

        if len(invalid_document_ids) != len(set(invalid_document_ids)):
            raise ValueError(
                "Invalid supplier document IDs must be unique."
            )

        if (
            len(self.invalid_supplier_documents)
            > self.supplier_documents_identified
        ):
            raise ValueError(
                "Invalid supplier documents cannot exceed "
                "identified supplier documents."
            )

        return self


# ---------------------------------------------------------------------
# Complete recovery evaluation response
# ---------------------------------------------------------------------


class RecoveryEvaluationResponse(BaseModel):
    """
    Complete evidence-driven recovery evaluation.

    This is a response model, not an execution command.
    """

    model_config = ConfigDict(extra="forbid")
    scenario: RecoveryScenario
    evidence_coverage: EvidenceCoverage | None = None

    evaluated_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )

    policy_version: str | None = None

    suppliers_evaluated: int = Field(ge=0)

    results: list[SupplierRecoveryResult] = Field(
        default_factory=list
    )

    @model_validator(mode="after")
    def validate_supplier_count(self):
        if self.suppliers_evaluated != len(self.results):
            raise ValueError(
                "suppliers_evaluated must match the number "
                "of supplier results."
            )

        supplier_ids = [
            result.supplier_id for result in self.results
        ]

        if len(supplier_ids) != len(set(supplier_ids)):
            raise ValueError(
                "A supplier can appear only once in the response."
            )

        return self


class UnreadableDocument(BaseModel):
    model_config = ConfigDict(extra="forbid")

    document_id: str = Field(min_length=1)
    chunk_id: str | None = None
    reason: str = Field(min_length=1)
