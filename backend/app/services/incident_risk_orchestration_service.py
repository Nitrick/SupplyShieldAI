"""Orchestrate GDELT incident correlation and operational evidence persistence."""

from datetime import datetime
from pathlib import Path
from typing import Any, Callable

from app.repositories.operational_repository import load_operational_data
from app.services.incident_correlation_service import IncidentCorrelationService
from app.services.operational_exposure_service import OperationalExposureService


class IncidentRiskOrchestrationService:
    """
    Coordinates incident correlation, operational evidence collection,
    and persistence.

    This service deliberately does not:
    - Fetch GDELT articles or execute incident extraction.
    - Modify the existing inventory shortage risk engine.
    - Assign exposure scores or risk severity.
    - Assume inventory freshness without an explicit policy.
    """

    PAGE_SIZE_MAX = 500

    REVIEW_MATCH_TYPES = {
        "SUPPLIER_COUNTRY",
        "COMMODITY_COUNTRY",
    }

    REVIEW_STRENGTHS = {"WEAK", "MODERATE"}

    VALID_INCIDENT_STATUSES = {
        "CONFIRMED",
        "POTENTIAL",
        "EVENT_ONLY",
    }

    def __init__(
        self,
        *,
        incident_repository: Any,
        correlation_repository: Any,
        correlation_service: Any | None = None,
        exposure_service: Any | None = None,
        operational_data_loader: Callable[[], dict] | None = None,
    ):
        self.incident_repository = incident_repository
        self.correlation_repository = correlation_repository
        self.correlation_service = (
            correlation_service or IncidentCorrelationService()
        )
        self.exposure_service = (
            exposure_service or OperationalExposureService()
        )
        self.operational_data_loader = (
            operational_data_loader or load_operational_data
        )

        # Both repositories must operate on the same SQLite database.
        gdelt_path = getattr(incident_repository, "database_path", None)
        correlation_path = getattr(
            correlation_repository, "database_path", None
        )

        if gdelt_path is not None and correlation_path is not None:
            if Path(gdelt_path).resolve() != Path(correlation_path).resolve():
                raise ValueError(
                    "GDELT and correlation repositories must use "
                    "the same database path."
                )

    @staticmethod
    def _normalise_incident_status(incident: dict) -> str:
        raw = (
            incident.get("incident_status")
            or incident.get("outcome")
            or incident.get("status")
            or incident.get("evidence_status")
            or ""
        )

        value = str(raw).strip().casefold().replace("-", "_").replace(" ", "_")

        if "potential" in value:
            return "POTENTIAL"
        if "event_only" in value or value == "event":
            return "EVENT_ONLY"
        if "confirm" in value:
            return "CONFIRMED"

        return "UNKNOWN"

    @classmethod
    def _effective_correlation_status(cls, candidate: dict) -> str:
        """
        Contextual and weak matches are not accepted as definitive exposure.

        The correlation candidate may still be persisted for traceability.
        This status applies to the operational assessment.
        """
        match_type = str(candidate.get("match_type", "")).upper()
        strength = str(candidate.get("strength", "")).upper()

        if (
            candidate.get("incident_status") != "CONFIRMED"
            or candidate.get("ambiguous")
            or match_type in cls.REVIEW_MATCH_TYPES
            or strength in cls.REVIEW_STRENGTHS
        ):
            return "REVIEW_REQUIRED"

        return str(candidate.get("correlation_status", "REVIEW_REQUIRED")).upper()

    @staticmethod
    def _assessment_evidence(exposure: dict) -> list[dict]:
        """Translate exposure evidence into the repository persistence shape."""
        result = []

        for item in exposure.get("evidence", []):
            result.append({
                "evidence_source": item.get("source"),
                "source_reference_id": item.get("source_reference_id"),
                "evidence_type": item.get("evidence_type"),
                "evidence_details": item.get("details", {}),
            })

        return result

    @staticmethod
    def _assessment_reason(exposure: dict) -> str:
        parts = [
            "Operational evidence collection completed.",
            f"Assessment status: {exposure['assessment_status']}.",
            f"Evidence records collected: {exposure.get('evidence_count', 0)}.",
        ]

        review_reasons = exposure.get("review_reasons", [])
        if review_reasons:
            parts.append("Review required: " + " ".join(review_reasons))

        freshness = exposure.get("inventory_freshness", {})
        if freshness:
            parts.append(
                "Inventory freshness: "
                + str(freshness.get("status", "UNVERIFIED"))
                + "."
            )

        parts.append(
            "Exposure and severity scoring are deferred until "
            "a validated scoring policy is available."
        )

        return " ".join(parts)

    def run(
        self,
        *,
        page_size: int = 100,
        max_incidents: int | None = None,
        as_of: datetime | None = None,
        max_inventory_age_days: int | None = None,
    ) -> dict[str, Any]:
        """
        Process persisted incidents using bounded repository pagination.

        max_incidents=None processes all available incidents.
        Operational data is loaded once, lazily, when at least one incident is scanned.
        """
        if not isinstance(page_size, int) or isinstance(page_size, bool):
            raise ValueError("page_size must be an integer.")
        if not 1 <= page_size <= self.PAGE_SIZE_MAX:
            raise ValueError(
                f"page_size must be between 1 and {self.PAGE_SIZE_MAX}."
            )
        if max_incidents is not None:
            if (
                not isinstance(max_incidents, int)
                or isinstance(max_incidents, bool)
                or max_incidents < 0
            ):
                raise ValueError("max_incidents must be a non-negative integer.")
        if max_inventory_age_days is not None:
            if (
                not isinstance(max_inventory_age_days, int)
                or isinstance(max_inventory_age_days, bool)
                or max_inventory_age_days < 0
            ):
                raise ValueError(
                    "max_inventory_age_days must be a non-negative integer."
                )

        summary = {
            "status": "COMPLETED",
            "incidents_available": 0,
            "incidents_scanned": 0,
            "incidents_with_candidates": 0,
            "unmatched_incidents": 0,
            "candidate_count": 0,
            "matched_entities": 0,
            "review_required_entities": 0,
            "assessments_saved": 0,
            "evidence_records_saved": 0,
            "review_required_assessments": 0,
            "no_operational_links": 0,
            "results": [],
        }

        operational_data = None
        operational_data_loaded = False

        offset = 0
        first_page = True

        while True:
            if max_incidents is not None:
                remaining = max_incidents - summary["incidents_scanned"]
                if remaining <= 0:
                    break
                current_limit = min(page_size, remaining)
            else:
                current_limit = page_size

            page = self.incident_repository.get_incidents(
                limit=current_limit,
                offset=offset,
            )

            if not isinstance(page, dict):
                raise TypeError("Incident repository must return a dictionary.")

            incidents = page.get("incidents")
            total = page.get("total")

            if not isinstance(incidents, list):
                raise ValueError("Incident repository response has no incidents list.")
            if not isinstance(total, int) or total < 0:
                raise ValueError("Incident repository returned an invalid total.")

            if first_page:
                summary["incidents_available"] = total
                first_page = False

            if not incidents:
                break

            for incident in incidents:
                if not isinstance(incident, dict):
                    raise ValueError("Incident repository returned an invalid incident.")

                incident_id = incident.get("incident_id")
                if not incident_id:
                    raise ValueError("Persisted incident is missing incident_id.")

                summary["incidents_scanned"] += 1

                # Correlation itself requires operational data, even when it returns
                # no candidates. Load it once for the first scanned incident.
                if not operational_data_loaded:
                    operational_data = self.operational_data_loader()
                    if not isinstance(operational_data, dict):
                        raise TypeError(
                            "Operational data loader must return a dictionary."
                        )
                    operational_data_loaded = True

                candidates = self.correlation_service.correlate_incident(
                    incident,
                    operational_data,
                )

                if not candidates:
                    summary["unmatched_incidents"] += 1
                    summary["results"].append({
                        "incident_id": str(incident_id),
                        "candidate_count": 0,
                        "assessments": [],
                        "result": "NO_OPERATIONAL_MATCH",
                    })
                    continue

                summary["incidents_with_candidates"] += 1
                summary["candidate_count"] += len(candidates)

                incident_result = {
                    "incident_id": str(incident_id),
                    "candidate_count": len(candidates),
                    "assessments": [],
                    "result": "PROCESSED",
                }

                for candidate in candidates:
                    if not isinstance(candidate, dict):
                        raise ValueError("Correlation service returned an invalid candidate.")

                    candidate_incident_id = str(candidate.get("incident_id") or "")
                    if candidate_incident_id != str(incident_id):
                        raise ValueError(
                            "Correlation candidate incident_id does not match "
                            "the source incident."
                        )

                    incident_status = str(
                        candidate.get("incident_status", "")
                    ).upper()

                    if incident_status not in self.VALID_INCIDENT_STATUSES:
                        raise ValueError(
                            f"Unsupported incident status: {incident_status!r}."
                        )

                    effective_status = self._effective_correlation_status(
                        candidate
                    )

                    assessment_candidate = {
                        **candidate,
                        "correlation_status": effective_status,
                    }

                    correlation_id = self.correlation_repository.save_correlation(
                        incident_id=str(incident_id),
                        entity_type=candidate["entity_type"],
                        entity_id=str(candidate["entity_id"]),
                        match_type=candidate["match_type"],
                        match_strength=candidate["strength"],
                        matched_attributes={
                            "entity_name": candidate.get("entity_name"),
                            "incident_status": incident_status,
                            "correlation_status": candidate.get(
                                "correlation_status"
                            ),
                            "effective_assessment_correlation_status": effective_status,
                            "ambiguous": bool(candidate.get("ambiguous")),
                            "matching_rule_version": candidate.get(
                                "matching_rule_version"
                            ),
                            "evidence": candidate.get("evidence", []),
                            "explanation": candidate.get("explanation"),
                        },
                        matching_rule_version=candidate["matching_rule_version"],
                    )

                    exposure = self.exposure_service.assess(
                        assessment_candidate,
                        operational_data,
                        as_of=as_of,
                        max_inventory_age_days=max_inventory_age_days,
                    )

                    assessment_status = exposure["assessment_status"]
                    persisted_evidence = self._assessment_evidence(exposure)

                    assessment_id = self.correlation_repository.save_assessment(
                        incident_id=str(incident_id),
                        correlation_id=correlation_id,
                        entity_type=candidate["entity_type"],
                        entity_id=str(candidate["entity_id"]),
                        incident_status=incident_status,
                        correlation_status=effective_status,
                        assessment_status=assessment_status,
                        exposure_level="UNASSESSED",
                        risk_severity="UNASSESSED",
                        assessment_reason=self._assessment_reason(exposure),
                        evidence=persisted_evidence,
                    )

                    summary["assessments_saved"] += 1
                    summary["evidence_records_saved"] += len(persisted_evidence)

                    if effective_status == "MATCHED":
                        summary["matched_entities"] += 1
                    else:
                        summary["review_required_entities"] += 1

                    if assessment_status == "REVIEW_REQUIRED":
                        summary["review_required_assessments"] += 1
                    elif assessment_status == "NO_OPERATIONAL_LINKS":
                        summary["no_operational_links"] += 1

                    incident_result["assessments"].append({
                        "assessment_id": assessment_id,
                        "correlation_id": correlation_id,
                        "entity_type": candidate["entity_type"],
                        "entity_id": str(candidate["entity_id"]),
                        "entity_name": candidate.get("entity_name"),
                        "correlation_status": effective_status,
                        "assessment_status": assessment_status,
                        "evidence_count": len(persisted_evidence),
                        "exposure_level": "UNASSESSED",
                        "risk_severity": "UNASSESSED",
                    })

                summary["results"].append(incident_result)

            offset += len(incidents)

            if offset >= total:
                break

            # A short page indicates that the repository has no more rows.
            if len(incidents) < current_limit:
                break

        return summary

