# RAG-9.2 --- Structured Supplier Evidence Model Design

**Project:** SupplyShield AI --- Autonomous Supply Chain Risk & Recovery
Platform\
**Phase:** RAG-9.2 --- Structured Supplier Evidence Model Design\
**Date:** 26 November 2026\
**Status:** Implemented and verified; RAG-9.3 is now in progress\
**Depends on:** RAG-9.1 --- Recovery Scenario & Business Rules
Specification\
**Predecessor:** RAG-8 --- Index Lifecycle and Stale Vector
Synchronization

------------------------------------------------------------------------

## 1. Purpose

RAG-9.2 defines the data contracts that connect retrieved supplier
documents to deterministic recovery evaluation.

The goal is to ensure that all teammates use the same names, types,
enums, validation rules, and provenance structure when building
retrieval integration, evidence extraction, validation, recovery
calculations, and API responses.

This document is a design specification. It does not claim that the
models, APIs, or persistence have already been implemented.

## 2. Design principles

1.  **Evidence first:** Every supplier fact used in an evaluation must
    be traceable to one or more source document chunks.
2.  **Unknown is not false:** Missing information must be represented
    explicitly.
3.  **No invented facts:** Extraction must not fill gaps using
    assumptions.
4.  **Separate facts from evaluation:** Supplier policy facts and
    scenario-specific evaluation results are different models.
5.  **Separate standard and expedited:** Each delivery mode receives its
    own constraint evaluation.
6.  **Deterministic validation:** Pydantic validates structure and
    types; domain services validate business meaning.
7.  **Preserve source text:** Keep the exact supporting text or a stable
    reference to it.
8.  **Keep RAG-8 protections:** Only `INDEXED` documents are eligible as
    current retrieval evidence.
9.  **Avoid premature persistence:** Start with typed models and service
    contracts. Decide database persistence after the end-to-end flow is
    reviewed.
10. **Use decimal quantities:** Avoid floating-point rounding for
    physical quantities.

## 3. Proposed model inventory

  ------------------------------------------------------------------------------
  Model                          Responsibility          Main consumer
  ------------------------------ ----------------------- -----------------------
  `RecoveryScenario`             Captures requested      Recovery API and
                                 recovery conditions     evaluator

  `EvidenceReference`            Points to the source    Evidence extractor and
                                 document and chunk      audit output

  `FieldEvidence[T]`             Represents a value and  Supplier evidence
                                 its evidence/knowledge  validation
                                 state                   

  `SupplierEvidence`             Structured supplier     Recovery evaluator
                                 facts retrieved from    
                                 documents               

  `ConstraintEvaluation`         Records one rule's      Recovery evaluator
                                 result and explanation  

  `DeliveryModeEvaluation`       Aggregates constraints  Recovery result
                                 for one delivery mode   

  `SupplierRecoveryResult`       Holds both standard and API and explanation
                                 expedited outcomes      layer

  `RecoveryEvaluationResponse`   Complete scenario       Recovery API
                                 evaluation response     
  ------------------------------------------------------------------------------

`FieldEvidence[T]` is a generic design concept. The exact implementation
may use a generic Pydantic model or explicit field models depending on
the installed Pydantic version and repository conventions.

## 4. Shared enums

Use string enums so values are readable in JSON and stable across API
boundaries.

### 4.1 `DeliveryMode`

``` python
class DeliveryMode(str, Enum):
    STANDARD = "STANDARD"
    EXPEDITED = "EXPEDITED"
```

Both modes must be evaluated independently for every supplier.

### 4.2 `EvidenceState`

Represents the knowledge quality of an individual extracted fact.

``` python
class EvidenceState(str, Enum):
    EXPLICIT = "EXPLICIT"
    MISSING = "MISSING"
    AMBIGUOUS = "AMBIGUOUS"
    CONFLICTING = "CONFLICTING"
    CALCULATED = "CALCULATED"
```

Interpretation:

-   `EXPLICIT`: directly stated in source text.
-   `MISSING`: no supporting value was found.
-   `AMBIGUOUS`: source text exists but does not establish one
    unambiguous value.
-   `CONFLICTING`: multiple sources state incompatible values and no
    precedence rule resolves them.
-   `CALCULATED`: derived by deterministic logic from other values; not
    directly stated by the supplier.

### 4.3 `AvailabilityStatus`

``` python
class AvailabilityStatus(str, Enum):
    AVAILABLE = "AVAILABLE"
    CONDITIONAL = "CONDITIONAL"
    UNKNOWN = "UNKNOWN"
    UNAVAILABLE = "UNAVAILABLE"
```

`UNKNOWN` is a raw evidence state. Under the approved RAG-9.1 rule,
unknown expedited availability produces a `CONDITIONAL` mode outcome
requiring supplier confirmation.

### 4.4 `ConstraintStatus`

``` python
class ConstraintStatus(str, Enum):
    SATISFIED = "SATISFIED"
    CONDITIONAL = "CONDITIONAL"
    FAILED = "FAILED"
    INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"
    NOT_APPLICABLE = "NOT_APPLICABLE"
```

This describes one constraint, not the overall supplier outcome.

### 4.5 `RecoveryOutcome`

``` python
class RecoveryOutcome(str, Enum):
    FEASIBLE = "FEASIBLE"
    CONDITIONAL = "CONDITIONAL"
    INFEASIBLE = "INFEASIBLE"
    INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"
```

This is the overall result for one supplier and one delivery mode.

## 5. Model 1 --- `RecoveryScenario`

### Responsibility

Represents the operational requirement against which supplier
alternatives are evaluated.

### Proposed fields

  Field                    Type                Required Validation
  ------------------------ ---------------- ----------- ---------------------------
  `scenario_id`            UUID               Generated Unique identifier
  `material_name`          string                   Yes Trimmed, non-empty
  `required_quantity`      Decimal                  Yes Greater than zero; finite
  `quantity_unit`          string/enum              Yes Initially `kg` only
  `required_by_days`       Decimal                  Yes Finite and non-negative
  `destination_region`     string                   Yes Trimmed, non-empty
  `current_supplier`       string or null            No Trim if supplied
  `scenario_description`   string or null            No Optional
  `created_at`             datetime           Generated Timezone-aware UTC

### Proposed Pydantic shape

``` python
from datetime import datetime, timezone
from decimal import Decimal
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field, field_validator


class RecoveryScenario(BaseModel):
    model_config = ConfigDict(extra="forbid")

    scenario_id: UUID = Field(default_factory=uuid4)
    material_name: str
    required_quantity: Decimal
    quantity_unit: str = "kg"
    required_by_days: Decimal
    destination_region: str
    current_supplier: str | None = None
    scenario_description: str | None = None
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )

    @field_validator("material_name", "destination_region")
    @classmethod
    def validate_required_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Value cannot be empty.")
        return value

    @field_validator("required_quantity")
    @classmethod
    def validate_quantity(cls, value: Decimal) -> Decimal:
        if not value.is_finite() or value <= 0:
            raise ValueError("Required quantity must be finite and greater than zero.")
        return value

    @field_validator("required_by_days")
    @classmethod
    def validate_deadline(cls, value: Decimal) -> Decimal:
        if not value.is_finite() or value < 0:
            raise ValueError("Required delivery days must be finite and non-negative.")
        return value

    @field_validator("quantity_unit")
    @classmethod
    def validate_unit(cls, value: str) -> str:
        normalized = value.strip().lower()
        if normalized != "kg":
            raise ValueError("Only kg is supported in the initial implementation.")
        return normalized
```

This is a proposed Pydantic v2 example. Confirm the project's installed
Pydantic version and conventions before copying it into production
modules. If the project requires a strictly positive deadline, tighten
the validator from `>= 0` to `> 0` and align the RAG-9.1 specification.

## 6. Model 2 --- `EvidenceReference`

### Responsibility

Identifies exactly where a fact came from.

### Proposed fields

  Field                    Type                Required
  ------------------------ ----------------- ----------
  `document_id`            UUID/string              Yes
  `chunk_id`               UUID/string              Yes
  `filename`               string                   Yes
  `source_text`            string                   Yes
  `page_number`            integer or null           No
  `field_name`             string                   Yes
  `retrieval_distance`     Decimal or null           No
  `retrieval_similarity`   Decimal or null           No

Retrieval distance/similarity are optional diagnostic metadata only.
They must not be used as a business feasibility score.

### Example

``` json
{
  "document_id": "f1daf475-9a2c-4ee7-9515-ff3a15c70acc",
  "chunk_id": "41515873-585f-52ff-82cc-4d48a6cfd1d5",
  "filename": "reliable-components-policy.txt",
  "source_text": "Minimum Order Quantity: 200 kg",
  "page_number": null,
  "field_name": "minimum_order_quantity",
  "retrieval_distance": null,
  "retrieval_similarity": null
}
```

The current supplier policies have one chunk per document, but the model
must support multiple evidence references for a field.

## 7. Model 3 --- `FieldEvidence[T]`

### Responsibility

Represents one supplier fact, its evidence state, and its source
references.

### Proposed generic structure

``` python
from typing import Generic, TypeVar
from pydantic import BaseModel, ConfigDict, Field

T = TypeVar("T")


class FieldEvidence(BaseModel, Generic[T]):
    model_config = ConfigDict(extra="forbid")

    state: EvidenceState
    value: T | None = None
    references: list[EvidenceReference] = Field(default_factory=list)
    note: str | None = None
```

### State invariants

  -----------------------------------------------------------------------
  State                   Value requirement       Evidence requirement
  ----------------------- ----------------------- -----------------------
  `EXPLICIT`              Must have value         At least one reference

  `MISSING`               Must be null            No supporting reference
                                                  required

  `AMBIGUOUS`             May be null             Reference explaining
                                                  ambiguity

  `CONFLICTING`           May be null             At least two
                                                  incompatible references

  `CALCULATED`            Must have value         References to all
                                                  source inputs and
                                                  calculation note
  -----------------------------------------------------------------------

These invariants should be enforced by model validators or a dedicated
evidence validation service. The table is the contract; do not rely on
type annotations alone to enforce cross-field rules.

### Why this model matters

A plain field such as `expedited_lead_time_days: int | None` cannot
distinguish:

-   A value not found.
-   A value that is ambiguous.
-   Conflicting policies.
-   A value calculated from other fields.

`FieldEvidence` preserves that distinction.

## 8. Model 4 --- `SupplierEvidence`

### Responsibility

Contains the structured supplier facts extracted from one or more
indexed supplier documents.

### Proposed fields

  Field                                Type
  ------------------------------------ -------------------------------------
  `supplier_name`                      `FieldEvidence[str]`
  `material_name`                      `FieldEvidence[str]`
  `standard_lead_time_days`            `FieldEvidence[Decimal]`
  `expedited_lead_time_days`           `FieldEvidence[Decimal]`
  `minimum_order_quantity`             `FieldEvidence[Decimal]`
  `quantity_unit`                      `FieldEvidence[str]`
  `expedited_availability`             `FieldEvidence[AvailabilityStatus]`
  `expedited_availability_condition`   `FieldEvidence[str]`
  `delivery_regions`                   `FieldEvidence[list[str]]`
  `source_document_ids`                `list[str]`
  `extracted_at`                       `datetime`

### Important modelling decision

Do not combine expedited availability status and condition text into one
unstructured string. Keep the normalized status and the original
condition text separately, each with provenance.

A future design may introduce a separate `DeliveryAvailabilityEvidence`
model if the condition becomes more complex.

### Example

``` json
{
  "supplier_name": {
    "state": "EXPLICIT",
    "value": "Reliable Components Inc",
    "references": []
  },
  "material_name": {
    "state": "EXPLICIT",
    "value": "Industrial Steel",
    "references": []
  },
  "standard_lead_time_days": {
    "state": "EXPLICIT",
    "value": 7,
    "references": []
  },
  "expedited_lead_time_days": {
    "state": "EXPLICIT",
    "value": 4,
    "references": []
  },
  "minimum_order_quantity": {
    "state": "EXPLICIT",
    "value": 200,
    "references": []
  },
  "quantity_unit": {
    "state": "EXPLICIT",
    "value": "kg",
    "references": []
  },
  "expedited_availability": {
    "state": "EXPLICIT",
    "value": "CONDITIONAL",
    "references": []
  },
  "expedited_availability_condition": {
    "state": "EXPLICIT",
    "value": "Subject to stock confirmation",
    "references": []
  },
  "delivery_regions": {
    "state": "EXPLICIT",
    "value": ["India", "Europe"],
    "references": []
  },
  "source_document_ids": [
    "f1daf475-9a2c-4ee7-9515-ff3a15c70acc"
  ],
  "extracted_at": "2026-11-09T00:00:00Z"
}
```

The empty `references` arrays above are placeholders for readability,
not valid evidence for `EXPLICIT` fields. Real extracted evidence must
populate them.

## 9. Model 5 --- `ConstraintEvaluation`

### Responsibility

Records the result of one business rule applied to one supplier and one
delivery mode.

### Proposed fields

  -----------------------------------------------------------------------------
  Field                   Type                          Description
  ----------------------- ----------------------------- -----------------------
  `constraint_name`       string/enum                   E.g. `MOQ`,
                                                        `LEAD_TIME`, `REGION`,
                                                        `AVAILABILITY`,
                                                        `MATERIAL`

  `status`                `ConstraintStatus`            Constraint outcome

  `actual_value`          string/number/null            Supplier evidence value

  `required_value`        string/number/null            Scenario requirement

  `explanation`           string                        Human-readable
                                                        deterministic
                                                        explanation

  `required_action`       string/null                   Confirmation or
                                                        exception needed

  `evidence_references`   list\[`EvidenceReference`\]   Supporting source
                                                        evidence
  -----------------------------------------------------------------------------

Example:

``` json
{
  "constraint_name": "MOQ",
  "status": "CONDITIONAL",
  "actual_value": 200,
  "required_value": 150,
  "explanation": "Requested quantity is below the supplier's stated minimum order quantity.",
  "required_action": "Obtain supplier approval for an MOQ exception.",
  "evidence_references": []
}
```

## 10. Model 6 --- `DeliveryModeEvaluation`

### Responsibility

Aggregates all constraint results for one supplier and one mode.

Proposed fields:

-   `delivery_mode`: `STANDARD` or `EXPEDITED`.
-   `outcome`: `FEASIBLE`, `CONDITIONAL`, `INFEASIBLE`, or
    `INSUFFICIENT_EVIDENCE`.
-   `lead_time_days`: value or null.
-   `constraints`: list of `ConstraintEvaluation`.
-   `required_confirmations`: list of strings.
-   `missing_information`: list of strings.
-   `summary`: deterministic explanation.

The outcome precedence from RAG-9.1 must be applied:

1.  Explicit hard failure -\> `INFEASIBLE`.
2.  Otherwise missing/ambiguous required fact -\>
    `INSUFFICIENT_EVIDENCE`.
3.  Otherwise unresolved condition -\> `CONDITIONAL`.
4.  All supported and satisfied -\> `FEASIBLE`.

Preserve every constraint result even when a higher-precedence status
determines the mode outcome.

## 11. Model 7 --- `SupplierRecoveryResult`

### Responsibility

Combines both delivery mode evaluations for one supplier.

Proposed fields:

-   `supplier_name`
-   `supplier_evidence_document_ids`
-   `standard_evaluation`
-   `expedited_evaluation`
-   `overall_summary`
-   `evidence_references`

Do not collapse the two mode outcomes into a single score. The response
must clearly display standard and expedited separately.

## 12. Model 8 --- `RecoveryEvaluationResponse`

### Responsibility

Represents the complete result returned by the recovery evaluation use
case.

Proposed fields:

-   `scenario`: `RecoveryScenario`
-   `evaluated_at`: timezone-aware datetime
-   `supplier_results`: list of `SupplierRecoveryResult`
-   `retrieval_status`: status/diagnostic information
-   `warnings`: list of warnings
-   `decision_support_disclaimer`: explanatory text

The final API schema and whether results are persisted will be decided
after reviewing the current repository architecture.

## 13. Validation responsibilities

Use two validation layers.

### Pydantic/model validation

Responsible for: - Required fields. - Type validation. - Decimal
finiteness. - Non-empty strings. - Enum values. - UUID and datetime
parsing. - Extra field rejection where appropriate. - Cross-field
invariants within a model.

### Domain/service validation

Responsible for: - Scenario quantity unit matching supplier quantity
unit. - MOQ comparison. - Delivery deadline comparison. - Material
compatibility. - Destination-region support. - Expedited availability
interpretation. - Conflicting policy detection. - Outcome precedence. -
Evidence being associated with the correct supplier fact. - Rejecting
non-`INDEXED` documents as current retrieval evidence.

Do not put retrieval, database, or business evaluation side effects
inside Pydantic validators.

## 14. Package/module boundary proposal

Exact repository layout must be checked before implementation. Proposed
logical layout:

``` text
backend/
  app/
    models/
      recovery/
        __init__.py
        enums.py
        scenario.py
        evidence.py
        supplier_evidence.py
        evaluation.py
        response.py
    services/
      recovery/
        scenario_validation_service.py
        supplier_evidence_service.py
        evidence_validation_service.py
        recovery_evaluation_service.py
```

This is a proposed structure, not a claim that these files already
exist. Reuse existing project conventions if equivalent packages or
naming patterns are already present. Avoid creating duplicate model
layers.

## 15. Example expected data for current suppliers

The current indexed policies provide these facts:

  ---------------------------------------------------------------------------
  Supplier            Standard       Expedited             MOQ Availability
                                                               condition
  ------------ --------------- --------------- --------------- --------------
  Global Raw           10 days          5 days          100 kg Not specified
  Materials                                                    
  Ltd                                                          

  Reliable              7 days          4 days          200 kg Subject to
  Components                                                   stock
  Inc                                                          confirmation

  Advanced             12 days          6 days           50 kg Available for
  Industrial                                                   confirmed
  Supplies                                                     orders
  ---------------------------------------------------------------------------

For the RAG-9.1 scenario (150 kg, six days, India), expected mode
outcomes:

  -----------------------------------------------------------------------
  Supplier                Standard                Expedited
  ----------------------- ----------------------- -----------------------
  Global Raw Materials    `INFEASIBLE` --- lead   `INSUFFICIENT_EVIDENCE` ---
  Ltd                     time exceeds deadline;  delivery region is not
                          region is also missing  stated; availability also
                                                  requires confirmation

  Reliable Components Inc `INFEASIBLE` --- lead   `CONDITIONAL` --- MOQ
                          time exceeds deadline   exception and stock
                                                  confirmation

  Advanced Industrial     `INFEASIBLE` --- lead   `CONDITIONAL` ---
  Supplies                time exceeds deadline   confirmed order
                                                  required
  -----------------------------------------------------------------------

These are policy-based results, not live stock or supplier
confirmations.

## 16. Tests required for model design

Before marking RAG-9.2 complete, tests must cover:

### Scenario

-   Valid scenario.
-   Blank material and region.
-   Zero/negative/non-finite quantity.
-   Unsupported unit.
-   Invalid deadline.
-   Timezone-aware creation timestamp.

### Evidence

-   Explicit value with reference.
-   Missing value without reference.
-   Ambiguous value.
-   Conflicting values with multiple references.
-   Calculated value with source references and calculation note.
-   Explicit value without reference must fail validation.

### Supplier evidence

-   All three current supplier examples.
-   Missing MOQ or lead time.
-   Multiple evidence references.
-   Conflicting supplier policy versions.
-   Unit consistency.

### Evaluation models

-   Each constraint status.
-   Each overall outcome.
-   Standard and expedited results kept separate.
-   Required action and evidence references preserved.
-   Outcome precedence correctly represented.

## 17. Decisions still requiring technical review

The following details should be confirmed against the current repository
before implementation:

1.  Installed Pydantic version and existing model conventions.
2.  Existing package layout and whether recovery/model packages already
    exist.
3.  Whether document and chunk IDs are represented as UUIDs or strings
    in current API models.
4.  Whether evidence references should embed source text or refer to
    stored chunks by ID.
5.  Whether retrieval scores should be included in API diagnostics or
    kept internal.
6.  Whether `RecoveryEvaluationResponse` is initially transient or
    persisted.
7.  Whether `required_by_days = 0` is a valid urgent scenario or should
    be rejected.
8.  How multiple policy versions and conflicting values should be
    resolved.

Do not silently decide these during implementation. Record the agreed
choices in the project knowledge document.

## 18. Acceptance criteria

-   [ ] Existing repository conventions reviewed.
-   [ ] Pydantic version confirmed.
-   [ ] Enums agreed and implemented.
-   [ ] `RecoveryScenario` implemented and validated.
-   [ ] `EvidenceReference` implemented.
-   [ ] `FieldEvidence` state invariants enforced.
-   [ ] `SupplierEvidence` implemented.
-   [ ] Constraint and mode evaluation models implemented.
-   [ ] Supplier and overall response models implemented.
-   [ ] Unit tests cover valid and invalid data.
-   [ ] Current three supplier policies can be represented without
    inventing facts.
-   [ ] No RAG-8 behaviour is regressed.
-   [ ] Model contracts are documented and shared with teammates.

------------------------------------------------------------------------

**RAG-9.2 status:** Implemented and verified on 2026-11-26. The repository
implementation uses the existing schema and service conventions, preserves
the RAG-8 lifecycle boundary, and has focused, related, recovery, and complete
regression evidence recorded in `reports/RAG_9_2_8_TEST_REPORT.md`.\
**Next milestone:** RAG-9.3 --- Evidence Extraction and Validation
Service. The milestone record is maintained at
`docs/rag-milestones/RAG-9.3-EVIDENCE-EXTRACTION-AND-VALIDATION.md`.
