
from app.schemas.recovery_evidence import (
    AvailabilityStatus,
    ConstraintStatus,
    DeliveryMode,
    EvidenceState,
    RecoveryOutcome,
    SupplierEvidence,
)
from app.schemas.recovery_evaluation import (
    ConstraintEvaluation,
    DeliveryModeEvaluation,
    EvidenceCoverage,
    RecoveryEvaluationResponse,
    RecoveryScenario,
    SupplierRecoveryResult,
)
from app.services.recovery.evidence_service import EvidenceService


class RecoveryEvaluationService:
    """
    Evaluates supplier evidence against a recovery scenario.

    All decisions are deterministic. Retrieval similarity and distance
    are never used as feasibility or confidence scores.
    """

    POLICY_VERSION = "RAG-9.2-v1"

    def __init__(
        self,
        evidence_service: EvidenceService | None = None,
    ):
        self.evidence_service = evidence_service

    @staticmethod
    def _is_explicit(field) -> bool:
        return field.state == EvidenceState.EXPLICIT

    @staticmethod
    def _references(*fields) -> list:
        references = []
        seen = set()

        for field in fields:
            for reference in field.references:
                key = (
                    reference.document_id,
                    reference.chunk_id,
                    reference.field_name,
                    reference.source_text,
                )
                if key not in seen:
                    seen.add(key)
                    references.append(reference)

        return references

    @staticmethod
    def _normalized(value: str) -> str:
        return value.strip().casefold()

    @staticmethod
    def _add_insufficient(
        constraints: list,
        missing_information: list,
        name: str,
        field,
        explanation: str,
    ) -> None:
        constraints.append(
            ConstraintEvaluation(
                constraint_name=name,
                status=ConstraintStatus.INSUFFICIENT_EVIDENCE,
                explanation=explanation,
                references=field.references,
            )
        )
        missing_information.append(name)

    @staticmethod
    def _add_conditional(
        constraints: list,
        confirmations: list,
        name: str,
        actual_value,
        required_value,
        explanation: str,
        action: str,
        references: list,
    ) -> None:
        constraints.append(
            ConstraintEvaluation(
                constraint_name=name,
                status=ConstraintStatus.CONDITIONAL,
                actual_value=actual_value,
                required_value=required_value,
                explanation=explanation,
                required_action=action,
                references=references,
            )
        )
        confirmations.append(action)

    @staticmethod
    def _add_failed(
        constraints: list,
        name: str,
        actual_value,
        required_value,
        explanation: str,
        references: list,
    ) -> None:
        constraints.append(
            ConstraintEvaluation(
                constraint_name=name,
                status=ConstraintStatus.FAILED,
                actual_value=actual_value,
                required_value=required_value,
                explanation=explanation,
                references=references,
            )
        )

    @staticmethod
    def _add_satisfied(
        constraints: list,
        name: str,
        actual_value,
        required_value,
        explanation: str,
        references: list,
    ) -> None:
        constraints.append(
            ConstraintEvaluation(
                constraint_name=name,
                status=ConstraintStatus.SATISFIED,
                actual_value=actual_value,
                required_value=required_value,
                explanation=explanation,
                references=references,
            )
        )

    def _evaluate_mode(
        self,
        scenario: RecoveryScenario,
        supplier: SupplierEvidence,
        mode: DeliveryMode,
    ) -> DeliveryModeEvaluation:
        constraints = []
        confirmations = []
        missing_information = []

        lead_field = (
            supplier.standard_lead_time_days
            if mode == DeliveryMode.STANDARD
            else supplier.expedited_lead_time_days
        )

        lead_time = (
            lead_field.value
            if self._is_explicit(lead_field)
            else None
        )

        # 1. Material compatibility
        material = supplier.material_name

        if not self._is_explicit(material):
            self._add_insufficient(
                constraints,
                missing_information,
                "material_compatibility",
                material,
                "Supplier material information is missing, ambiguous, "
                "or conflicting.",
            )
        elif self._normalized(material.value) != self._normalized(
            scenario.material_name
        ):
            self._add_failed(
                constraints,
                "material_compatibility",
                material.value,
                scenario.material_name,
                "The supplier policy identifies a different material.",
                material.references,
            )
        else:
            self._add_satisfied(
                constraints,
                "material_compatibility",
                material.value,
                scenario.material_name,
                "The supplier policy supports the requested material.",
                material.references,
            )

        # 2. Unit compatibility
        unit = supplier.unit

        if not self._is_explicit(unit):
            self._add_insufficient(
                constraints,
                missing_information,
                "quantity_unit",
                unit,
                "The supplier MOQ unit is not established by the evidence.",
            )
        elif self._normalized(unit.value) != self._normalized(
            scenario.unit
        ):
            self._add_failed(
                constraints,
                "quantity_unit",
                unit.value,
                scenario.unit,
                "The requested quantity unit does not match the supplier "
                "policy unit. No automatic unit conversion is performed.",
                unit.references,
            )
        else:
            self._add_satisfied(
                constraints,
                "quantity_unit",
                unit.value,
                scenario.unit,
                "The requested quantity and supplier MOQ use the same unit.",
                unit.references,
            )

        # 3. Delivery region
        regions = supplier.delivery_regions

        if not self._is_explicit(regions):
            self._add_insufficient(
                constraints,
                missing_information,
                "delivery_region",
                regions,
                "The supplier policy does not establish its supported "
                "delivery regions.",
            )
        elif not any(
            self._normalized(region)
            == self._normalized(scenario.destination_region)
            for region in regions.value
        ):
            self._add_failed(
                constraints,
                "delivery_region",
                regions.value,
                scenario.destination_region,
                "The requested destination is not listed in the supplier's "
                "supported delivery regions.",
                regions.references,
            )
        else:
            self._add_satisfied(
                constraints,
                "delivery_region",
                regions.value,
                scenario.destination_region,
                "The supplier policy explicitly supports the destination.",
                regions.references,
            )

        # 4. Delivery lead time
        if not self._is_explicit(lead_field):
            self._add_insufficient(
                constraints,
                missing_information,
                "lead_time",
                lead_field,
                f"{mode.value} lead-time evidence is missing, ambiguous, "
                "or conflicting.",
            )
        elif lead_time > scenario.required_by_days:
            self._add_failed(
                constraints,
                "lead_time",
                lead_time,
                scenario.required_by_days,
                f"{mode.value} delivery takes {lead_time} days, exceeding "
                f"the {scenario.required_by_days}-day deadline.",
                lead_field.references,
            )
        else:
            self._add_satisfied(
                constraints,
                "lead_time",
                lead_time,
                scenario.required_by_days,
                f"{mode.value} delivery meets the required deadline.",
                lead_field.references,
            )

        # 5. Minimum order quantity
        moq = supplier.minimum_order_quantity

        if not self._is_explicit(moq):
            self._add_insufficient(
                constraints,
                missing_information,
                "minimum_order_quantity",
                moq,
                "The supplier's minimum order quantity is not established.",
            )
        elif scenario.requested_quantity < moq.value:
            self._add_conditional(
                constraints,
                confirmations,
                "minimum_order_quantity",
                str(scenario.requested_quantity),
                moq.value,
                "The requested quantity is below the supplier's MOQ.",
                "Obtain supplier approval for an MOQ exception.",
                moq.references,
            )
        else:
            self._add_satisfied(
                constraints,
                "minimum_order_quantity",
                str(scenario.requested_quantity),
                moq.value,
                "The requested quantity meets the supplier's MOQ.",
                moq.references,
            )

        # 6. Expedited availability applies only to expedited delivery.
        if mode == DeliveryMode.EXPEDITED:
            availability = supplier.expedited_availability
            condition = supplier.expedited_condition

            if not self._is_explicit(availability):
                self._add_conditional(
                    constraints,
                    confirmations,
                    "expedited_availability",
                    availability.state.value,
                    "Supplier-confirmed availability",
                    "The supplier policy does not establish expedited "
                    "availability.",
                    "Confirm expedited availability directly with the supplier.",
                    availability.references,
                )

            elif availability.value == AvailabilityStatus.UNAVAILABLE:
                self._add_failed(
                    constraints,
                    "expedited_availability",
                    availability.value.value,
                    "Available",
                    "The supplier policy explicitly states that expedited "
                    "delivery is unavailable.",
                    availability.references,
                )

            elif availability.value == AvailabilityStatus.CONDITIONAL:
                action = (
                    condition.value
                    if self._is_explicit(condition)
                    else "Confirm the supplier's expedited-order conditions."
                )

                self._add_conditional(
                    constraints,
                    confirmations,
                    "expedited_availability",
                    availability.value.value,
                    "Available without unresolved conditions",
                    "Expedited availability is subject to supplier conditions.",
                    action,
                    self._references(availability, condition),
                )

            elif availability.value == AvailabilityStatus.UNKNOWN:
                self._add_conditional(
                    constraints,
                    confirmations,
                    "expedited_availability",
                    availability.value.value,
                    "Supplier-confirmed availability",
                    "Expedited availability is unknown.",
                    "Confirm expedited availability directly with the supplier.",
                    availability.references,
                )

            else:
                self._add_satisfied(
                    constraints,
                    "expedited_availability",
                    availability.value.value,
                    "Available",
                    "The supplier policy explicitly states that expedited "
                    "delivery is available.",
                    availability.references,
                )

        # 7. Determine the overall outcome using approved precedence.
        statuses = [constraint.status for constraint in constraints]

        if ConstraintStatus.FAILED in statuses:
            outcome = RecoveryOutcome.INFEASIBLE
        elif ConstraintStatus.INSUFFICIENT_EVIDENCE in statuses:
            outcome = RecoveryOutcome.INSUFFICIENT_EVIDENCE
        elif ConstraintStatus.CONDITIONAL in statuses:
            outcome = RecoveryOutcome.CONDITIONAL
        else:
            outcome = RecoveryOutcome.FEASIBLE

        if outcome == RecoveryOutcome.INFEASIBLE:
            summary = (
                f"{mode.value} delivery is infeasible because at least "
                "one hard business constraint failed."
            )
        elif outcome == RecoveryOutcome.INSUFFICIENT_EVIDENCE:
            summary = (
                f"{mode.value} delivery cannot be fully evaluated because "
                "required supplier information is missing or ambiguous."
            )
        elif outcome == RecoveryOutcome.CONDITIONAL:
            summary = (
                f"{mode.value} delivery may be possible, subject to the "
                "listed supplier confirmations or exceptions."
            )
        else:
            summary = (
                f"{mode.value} delivery satisfies all evaluated "
                "business constraints using the available evidence."
            )

        return DeliveryModeEvaluation(
            mode=mode,
            outcome=outcome,
            lead_time_days=lead_time,
            constraints=constraints,
            required_confirmations=list(dict.fromkeys(confirmations)),
            missing_information=list(dict.fromkeys(missing_information)),
            summary=summary,
        )

    def evaluate(
        self,
        scenario: RecoveryScenario,
        supplier_evidence: list[SupplierEvidence] | None = None,
    ) -> RecoveryEvaluationResponse:
        """
        Evaluate all retrieved or supplied supplier evidence.

        Passing supplier_evidence avoids another retrieval operation and
        makes the business rules independently testable.
        """

        evidence_coverage = None

        if supplier_evidence is not None:
            suppliers = supplier_evidence
        else:
            if self.evidence_service is None:
                raise RuntimeError(
                    "EvidenceService must be injected when supplier_evidence "
                    "is not provided."
                )

            (
                suppliers,
                evidence_coverage,
            ) = self.evidence_service.extract_supplier_evidence_with_coverage()

        results = []

    # Keep the rest of your existing evaluation logic unchanged.

        for supplier in suppliers:
            supplier_name = (
                supplier.supplier_name.value
                if self._is_explicit(supplier.supplier_name)
                else f"Unknown supplier ({supplier.supplier_id})"
            )

            results.append(
                SupplierRecoveryResult(
                    supplier_id=supplier.supplier_id,
                    supplier_name=supplier_name,
                    standard=self._evaluate_mode(
                        scenario,
                        supplier,
                        DeliveryMode.STANDARD,
                    ),
                    expedited=self._evaluate_mode(
                        scenario,
                        supplier,
                        DeliveryMode.EXPEDITED,
                    ),
                )
            )

        return RecoveryEvaluationResponse(
            scenario=scenario,
            evidence_coverage=evidence_coverage,
            policy_version=self.POLICY_VERSION,
            suppliers_evaluated=len(results),
            results=results,
        )
