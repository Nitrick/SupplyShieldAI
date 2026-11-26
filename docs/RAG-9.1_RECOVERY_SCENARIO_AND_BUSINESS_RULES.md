# RAG-9.1 --- Recovery Scenario & Business Rules Specification

**Project:** SupplyShield AI --- Autonomous Supply Chain Risk & Recovery
Platform\
**Date:** 9 November 2026\
**Status:** Refined specification; team review pending\
**Implementation:** Not started\
**Predecessor:** RAG-8 --- Index Lifecycle and Stale Vector
Synchronization

## 1. Purpose

RAG-9 connects supplier knowledge retrieval with deterministic recovery
planning. RAG-9.1 defines scenario inputs, evidence requirements,
approved business rules, outcome classifications, edge cases, and
acceptance criteria. This is a specification deliverable; no API,
database, model, or recovery engine is implemented by this phase.

## 2. Approved business decisions

The user approved these rules:

  -----------------------------------------------------------------------
  Decision                            Approved behaviour
  ----------------------------------- -----------------------------------
  Requested quantity below supplier   `CONDITIONAL`; require an explicit
  MOQ                                 supplier MOQ exception. Do not
                                      assume acceptance.

  Expedited availability not          `CONDITIONAL`; require supplier
  specified                           confirmation.

  Delivery mode                       Evaluate `STANDARD` and `EXPEDITED`
                                      independently and return both
                                      results.
  -----------------------------------------------------------------------

These decisions supersede earlier draft suggestions that below-MOQ
orders should automatically be `INFEASIBLE`, or that only one delivery
mode should be evaluated.

**Meaning of CONDITIONAL:** the available policy evidence does not rule
out the option, but an unresolved condition remains. It is not a
supplier commitment or confirmation.

## 3. Business problem and objectives

During a supplier disruption, an operator needs to know which
alternatives may satisfy a material quantity and delivery deadline.

The system must identify supplier evidence for: - Material
compatibility. - Standard and expedited lead times. - Minimum order
quantity (MOQ). - Expedited availability and its conditions. - Delivery
regions. - Missing or conflicting facts. - Required supplier
confirmations or exceptions.

RAG retrieves evidence. Deterministic logic evaluates it. Semantic
similarity is not a supplier feasibility score.

## 4. Scope

### Included

1.  Recovery scenario definition and validation.
2.  Structured supplier evidence with source provenance.
3.  MOQ, lead-time, expedited availability, and delivery-region
    evaluation.
4.  Separate standard and expedited results.
5.  Feasibility classifications and constraint-level explanations.
6.  Edge cases and acceptance criteria.
7.  Worked evaluation using the three current supplier policies.

### Excluded from RAG-9.1

-   API or database implementation.
-   Pydantic model implementation.
-   Live inventory, capacity, stock, or quotation integration.
-   Purchase-order placement or supplier negotiation.
-   Financial cost optimization.
-   Production scheduling optimization.
-   Autonomous execution of recovery decisions.

## 5. Recovery scenario input contract

Proposed logical input:

  Field                    Type                             Required Example / description
  ------------------------ ------------- --------------------------- -----------------------
  `scenario_id`            UUID/string                     Generated Unique scenario ID
  `material_name`          String                                Yes `Industrial Steel`
  `required_quantity`      Decimal                               Yes `150`
  `quantity_unit`          String/enum                           Yes `kg`
  `required_by_days`       Number                                Yes `6`
  `destination_region`     String          Yes for region evaluation `India`
  `current_supplier`       String                                 No Affected supplier
  `scenario_description`   String                                 No Disruption context
  `created_at`             Timestamp                       Generated UTC timestamp

Both delivery modes are evaluated; the request does not choose only one.

### Validation

-   Material name cannot be blank.
-   Quantity must be numeric and greater than zero.
-   Unit must be supported.
-   Deadline must be numeric and non-negative; normal recovery scenarios
    should use a positive deadline.
-   Destination region is required for regional compatibility
    evaluation.
-   Reject NaN, infinity, malformed numbers, and negative quantities.
-   Do not compare different units.
-   Initial implementation should support `kg`, matching the current
    supplier policies. Other units require explicit conversion rules and
    tests.
-   Do not invent whether lead time starts at order placement,
    confirmation, dispatch, or another event if the policy does not say.

## 6. Supplier evidence and provenance

Proposed logical evidence structure (not an existing API response):

``` json
{
  "supplier_name": "Reliable Components Inc",
  "material_name": "Industrial Steel",
  "standard_lead_time_days": 7,
  "expedited_lead_time_days": 4,
  "minimum_order_quantity": 200,
  "quantity_unit": "kg",
  "expedited_availability": {
    "status": "CONDITIONAL",
    "condition": "Subject to stock confirmation"
  },
  "delivery_regions": ["India", "Europe"],
  "evidence": [
    {
      "document_id": "f1daf475-9a2c-4ee7-9515-ff3a15c70acc",
      "chunk_id": "41515873-585f-52ff-82cc-4d48a6cfd1d5",
      "field": "minimum_order_quantity",
      "source_text": "Minimum Order Quantity: 200 kg"
    }
  ]
}
```

Every extracted fact must retain document ID, chunk ID, source
text/reference, extraction status, validation status, and whether it is
explicit, missing, ambiguous, conflicting, or calculated.

-   Missing facts remain unknown; never invent values.
-   Ambiguous or conflicting policy text must be surfaced.
-   Calculated values must be labelled as calculated, not
    supplier-stated.
-   Only documents in RAG-8 `INDEXED` state may be used as current
    retrieval evidence.

## 7. Approved deterministic business rules

Evaluate every supplier twice: once for `STANDARD` and once for
`EXPEDITED`.

### 7.1 Material compatibility

-   Supported material match: continue.
-   Explicit mismatch: mode is `INFEASIBLE`.
-   Missing or ambiguous material: `INSUFFICIENT_EVIDENCE`.
-   Initial implementation may normalize simple text values. Fuzzy
    similarity is not proof of material or grade equivalence. Controlled
    synonyms require a future material catalogue.

### 7.2 MOQ

Compare values in the same unit:

`requested_quantity >= supplier_MOQ`

-   Quantity meets MOQ: constraint `SATISFIED`.
-   Quantity is below MOQ: constraint `CONDITIONAL`; supplier must
    explicitly approve an exception or accept the smaller quantity.
-   If exception is rejected: affected mode becomes `INFEASIBLE`.
-   MOQ missing: `INSUFFICIENT_EVIDENCE`.
-   MOQ applies to both modes unless the supplier policy explicitly
    distinguishes them.

MOQ is a minimum order requirement. It does not prove maximum capacity
or current stock.

### 7.3 Lead time

For each mode independently:

`mode_lead_time_days <= required_by_days`

-   True: `SATISFIED`.
-   False: hard failure; mode `INFEASIBLE`.
-   Missing or ambiguous lead time: `INSUFFICIENT_EVIDENCE`.

Do not invent the start event for a stated lead time.

### 7.4 Expedited availability

  -----------------------------------------------------------------------
  Evidence                Meaning                 Evaluation
  ----------------------- ----------------------- -----------------------
  `AVAILABLE`             Explicitly available    Availability satisfied
                          without unresolved      
                          condition               

  `CONDITIONAL`           Condition such as stock `CONDITIONAL` until
                          confirmation or         resolved
                          confirmed order         

  `UNKNOWN`               Policy does not say     `CONDITIONAL`; supplier
                          whether available       confirmation required

  `UNAVAILABLE`           Explicitly unavailable  Expedited mode
                                                  `INFEASIBLE`
  -----------------------------------------------------------------------

Approved rule: unspecified expedited availability is `CONDITIONAL`, not
automatically available or automatically infeasible.

Standard delivery does not inherit expedited conditions unless policy
explicitly says so.

### 7.5 Destination region

-   Explicitly supported: `SATISFIED`.
-   Explicitly excluded: mode `INFEASIBLE`.
-   Not documented: `INSUFFICIENT_EVIDENCE`.
-   Do not infer coverage from supplier name or headquarters.

### 7.6 No unsupported assumptions

Do not infer inventory, maximum production capacity, supplier
willingness to grant MOQ exceptions, confirmed dispatch dates, or
guarantees beyond the policy.

## 8. Mode-level outcome classifications

### `FEASIBLE`

All required constraints are supported and satisfied; no unresolved
condition remains.

### `CONDITIONAL`

No explicit hard failure exists, but a condition needs confirmation.
Examples: below-MOQ exception pending, expedited availability unknown,
stock confirmation pending, or order confirmation pending.

### `INFEASIBLE`

At least one required constraint is explicitly violated. Examples: lead
time exceeds deadline, region explicitly unsupported, expedited delivery
unavailable, or MOQ exception rejected.

### `INSUFFICIENT_EVIDENCE`

Required facts are absent or ambiguous such that feasibility cannot be
responsibly established.

### Precedence for one mode

1.  Explicit hard failure -\> `INFEASIBLE`.
2.  Otherwise, a missing/ambiguous required fact -\>
    `INSUFFICIENT_EVIDENCE`.
3.  Otherwise, unresolved condition/exception -\> `CONDITIONAL`.
4.  Only all-supported, all-satisfied constraints -\> `FEASIBLE`.

Always preserve individual constraint results even when applying this
overall status.

### Supplier summary

Never hide the separate standard and expedited outcomes. A supplier may
have a feasible standard option and conditional expedited option. If a
supplier-level summary is shown, it must retain both mode results and
all outstanding conditions.

## 9. Worked example using current supplier policies

Scenario: Industrial Steel, 150 kg, delivery within 6 days, destination
India; evaluate both modes.

  ---------------------------------------------------------------------------
  Supplier            Standard       Expedited             MOQ Expedited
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

### Expected results

**Global Raw Materials Ltd** - Standard: `INFEASIBLE` --- 10-day lead
time exceeds six-day deadline. - Expedited: `CONDITIONAL` --- 5-day lead
time meets deadline and quantity meets MOQ, but availability is
unspecified. Require supplier confirmation.

**Reliable Components Inc** - Standard: `INFEASIBLE` --- 7-day lead time
exceeds deadline. Also record that 150 kg is below 200 kg MOQ and
requires an exception. - Expedited: `CONDITIONAL` --- 4-day lead time
meets deadline, but requested quantity is below MOQ and stock
confirmation is required. Record both outstanding conditions: MOQ
exception and stock confirmation.

**Advanced Industrial Supplies** - Standard: `INFEASIBLE` --- 12-day
lead time exceeds deadline. - Expedited: `CONDITIONAL` --- 6-day lead
time meets deadline and quantity meets MOQ, but expedited delivery is
stated as available for confirmed orders. Require order confirmation.

  Supplier                       Standard       Expedited
  ------------------------------ -------------- ---------------
  Global Raw Materials Ltd       `INFEASIBLE`   `CONDITIONAL`
  Reliable Components Inc        `INFEASIBLE`   `CONDITIONAL`
  Advanced Industrial Supplies   `INFEASIBLE`   `CONDITIONAL`

These are policy-based evaluations, not live stock or order
confirmations.

## 10. Edge cases to test

1.  No supplier matches requested material.
2.  Quantity below MOQ.
3.  Supplier rejects MOQ exception.
4.  Lead time exceeds deadline.
5.  Standard or expedited lead time missing.
6.  Expedited availability unspecified.
7.  Stock confirmation required.
8.  Confirmed order required.
9.  Expedited delivery explicitly unavailable.
10. Destination explicitly unsupported.
11. Delivery region not stated.
12. MOQ missing.
13. Units differ or unsupported unit supplied.
14. Invalid, zero, negative, NaN, or infinite quantity.
15. Invalid or negative deadline.
16. Conflicting supplier policies.
17. Duplicate supplier documents.
18. Retrieved document is not `INDEXED`.
19. Embedding generation or retrieval fails.
20. Evidence extraction produces invalid data.
21. No mode is feasible or conditional.
22. Standard and expedited results differ.
23. Both modes have different outstanding conditions.
24. Multiple policy versions exist for one supplier.

## 11. Proposed API direction

These routes are proposals for later implementation, not existing
endpoints:

``` http
POST /api/recovery/evaluate
GET  /api/recovery/{scenario_id}
```

The evaluation response should contain scenario inputs and ID,
evaluation timestamp, supplier identity, separate standard and expedited
outcomes, constraint-level findings, evidence document/chunk references,
outstanding confirmations/exceptions, missing/conflicting evidence, and
a clear decision-support disclaimer.

Persistence and final schemas are to be agreed during technical design.

## 12. Architecture boundary

``` text
Recovery Scenario
  -> Scenario Validation
  -> Supplier Knowledge Retrieval
  -> Retrieved INDEXED Documents
  -> Structured Evidence Extraction
  -> Evidence Validation and Provenance
  -> Deterministic Recovery Evaluation
       -> Standard result
       -> Expedited result
  -> Evidence-backed explanation
  -> Human review / supplier confirmation
```

RAG finds evidence. Extraction structures it. Validation checks it.
Deterministic logic evaluates it. An LLM may explain the computed
results but must not override calculations or invent confirmations.
Human confirmation is required for supplier-dependent conditions.

## 13. Acceptance criteria

RAG-9.1 specification is ready for technical design when: - \[x\]
Below-MOQ is `CONDITIONAL`, pending an explicit exception. - \[x\]
Unspecified expedited availability is `CONDITIONAL`. - \[x\] Standard
and expedited are evaluated independently. - \[x\] Scenario inputs and
validation are documented. - \[x\] Evidence provenance requirements are
documented. - \[x\] Outcome classifications and precedence are
defined. - \[x\] Worked example uses the current supplier policies. -
\[x\] Edge cases are listed. - \[ \] Team reviews and accepts the
specification. - \[ \] Technical module boundaries and exact API schemas
are agreed.

## 14. Implementation milestones

  -----------------------------------------------------------------------
  Milestone               Deliverable             Status
  ----------------------- ----------------------- -----------------------
  RAG-9.1                 Scenario and business   Refined; team review
                          rules specification     pending

  RAG-9.2                 Structured supplier     Implemented and
                          evidence models        verified

  RAG-9.3                 Evidence extraction and In progress
                          validation service      

  RAG-9.4                 Deterministic recovery  Verified
                          evaluation engine       

  RAG-9.5                 Integration with        Verified
                          existing RAG retrieval  

  RAG-9.6                 Evidence-backed         Verified
                          explanation and API     

  RAG-9.7                 Unit, integration, and  Verified
                          real-data validation    
  -----------------------------------------------------------------------

## 15. Engineering constraints

-   Preserve RAG-8 lifecycle and retrieval protections.
-   Use only `INDEXED` documents as current evidence.
-   Never use semantic similarity as a feasibility score.
-   Do not invent stock, capacity, lead-time start events, or supplier
    acceptance.
-   Do not silently treat missing conditions as satisfied.
-   Preserve source document and chunk references.
-   Evaluate standard and expedited separately.
-   Preserve all constraint findings.
-   Keep calculations deterministic and testable.
-   Update the living project knowledge document as implementation and
    verification progress.

------------------------------------------------------------------------

**RAG-9.1 outcome:** Approved business decisions incorporated;
specification refined and carried into the verified RAG-9.2 model/service
implementation.\
**Next:** Team review, then RAG-9.2 technical design and structured
supplier evidence model.
