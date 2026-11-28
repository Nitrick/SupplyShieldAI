import hashlib
import json
from typing import Any

from app.services.gdelt.incident_extraction_service import (
    GdeltIncidentExtractionService,
)
from app.services.gdelt.supply_chain_impact_assessment_service import (
    SupplyChainImpactAssessmentService,
)
from app.services.gdelt.supply_chain_impact_models import (
    qualifies_for_incident_persistence,
)


class GdeltIncidentPipelineService:
    """
    Coordinates article quality assessment, incident extraction,
    impact assessment, and confirmed-incident persistence.

    All impact assessments are retained in extraction-run history.
    Only completed, confirmed, qualifying incidents are persisted.
    """

    PIPELINE_VERSION = "GDELT-INCIDENT-PIPELINE-1.2"

    def __init__(
        self,
        content_repository,
        incident_repository,
        quality_assessment_service,
        extraction_service=None,
        impact_assessment_service=None,
        context_repository=None,
    ):

        self.content_repository = content_repository
        self.incident_repository = incident_repository
        self.quality_assessment_service = quality_assessment_service
        self.context_repository = context_repository

        self.extraction_service = (
            extraction_service or GdeltIncidentExtractionService()
        )

        self.impact_assessment_service = (
            impact_assessment_service
            or SupplyChainImpactAssessmentService()
        )

    @staticmethod
    def _content_fingerprint(
        title: str,
        article_text: str,
    ) -> str:
        payload = json.dumps(
            {
                "title": title or "",
                "text": article_text or "",
            },
            ensure_ascii=False,
            sort_keys=True,
        )

        return hashlib.sha256(
            payload.encode("utf-8")
        ).hexdigest()

    @staticmethod
    def _assessment_to_dict(assessment: Any) -> dict[str, Any]:
        if hasattr(assessment, "to_dict"):
            return assessment.to_dict()

        if isinstance(assessment, dict):
            return assessment

        raise TypeError(
            "Impact assessment must provide to_dict() "
            "or be a dictionary."
        )

    def _get_quality_version(
        self,
        quality_result: dict[str, Any],
    ) -> str:
        version = quality_result.get("quality_version")

        if version:
            return version

        version = getattr(
            self.quality_assessment_service,
            "RULE_VERSION",
            None,
        )

        if version:
            return version

        quality_service = getattr(
            self.quality_assessment_service,
            "quality_service",
            None,
        )

        version = getattr(
            quality_service,
            "RULE_VERSION",
            None,
        )

        return version or "UNKNOWN"

    def process_article(self, article_id: int) -> dict[str, Any]:
        content = self.content_repository.get_content(article_id)

        if content is None:
            return {
                "status": "CONTENT_NOT_FOUND",
                "article_id": article_id,
                "incident_count": 0,
                "extracted_incident_count": 0,
                "impact_assessment_count": 0,
                "impact_assessments": [],
                "incidents": [],
                "reused": False,
            }

        title = (
            content.get("title")
            or content.get("article_title")
            or ""
        )

        article_text = content.get("extracted_text") or ""

        content_hash = self._content_fingerprint(
            title,
            article_text,
        )

        pipeline_version = self.PIPELINE_VERSION

        extraction_version = getattr(
            self.extraction_service,
            "RULE_VERSION",
            "UNKNOWN",
        )

        # Assess content quality before attempting incident extraction.
        quality_result = self.quality_assessment_service.assess_article(
            article_id,
            title,
            article_text,
        )

        quality_status = quality_result.get(
            "quality_status",
            "UNKNOWN",
        )

        quality_version = self._get_quality_version(
            quality_result
        )

        content_hash = (
            quality_result.get("content_hash")
            or content_hash
        )

        # Context eligibility is independent of content quality.
        # Production processing requires a current, eligible context record.
        context_result = None

        if self.context_repository is not None:
            context_result = self.context_repository.get_incident_candidate(
                article_id=article_id,
                quality_version=quality_version,
            )

            if context_result is None:
                return {
                    "status": "CONTEXT_REVIEW_REQUIRED",
                    "article_id": article_id,
                    "quality_status": quality_status,
                    "quality_version": quality_version,
                    "incident_count": 0,
                    "extracted_incident_count": 0,
                    "impact_assessment_count": 0,
                    "impact_assessments": [],
                    "incidents": [],
                    "context_eligible": False,
                    "reused": False,
                    "message": (
                        "Article does not have a current, eligible "
                        "supply-chain context assessment."
                    ),
                }

        # Reuse only a run with the same content and rule versions.
        existing_run = self.incident_repository.get_extraction_run(
            article_id,
            content_hash,
            pipeline_version,
            quality_version,
            extraction_version,
        )

        if existing_run is not None:
            return {
                **existing_run,
                "reused": True,
            }

        result = {
            "status": None,
            "article_id": article_id,
            "content_hash": content_hash,
            "pipeline_version": pipeline_version,
            "quality_version": quality_version,
            "extraction_version": extraction_version,
            "quality_status": quality_status,
            "extracted_incident_count": 0,
            "impact_assessment_count": 0,
            "impact_assessments": [],
            "incident_count": 0,
            "incidents": [],
            "reused": False,
        }

        if context_result is not None:
            result["context_eligible"] = True
            result["context_rule_version"] = (
                context_result["rule_version"]
            )
            result["context_assessed_at"] = (
                context_result["context_assessed_at"]
            )

        # Low-quality content must not enter incident extraction.
        if quality_status != "ACCEPTABLE":
            result["status"] = "QUALITY_REVIEW_REQUIRED"

            return self.incident_repository.save_extraction_run(
                article_id,
                content_hash,
                pipeline_version,
                quality_version,
                extraction_version,
                quality_status,
                result,
                [],
                article_text=article_text,
            )

        extraction_result = self.extraction_service.extract(
            title,
            article_text,
        )

        extraction_status = extraction_result.get(
            "status",
            "UNKNOWN",
        )

        extracted_incidents = extraction_result.get(
            "incidents",
            [],
        ) or []

        result["extraction_status"] = extraction_status
        result["extracted_incident_count"] = len(
            extracted_incidents
        )

        if extraction_status == "INSUFFICIENT_CONTENT":
            result["status"] = "INSUFFICIENT_CONTENT"

            return self.incident_repository.save_extraction_run(
                article_id,
                content_hash,
                pipeline_version,
                quality_version,
                extraction_version,
                quality_status,
                result,
                [],
                article_text=article_text,
            )

        if not extracted_incidents:
            result["status"] = "NO_INCIDENTS_FOUND"

            return self.incident_repository.save_extraction_run(
                article_id,
                content_hash,
                pipeline_version,
                quality_version,
                extraction_version,
                quality_status,
                result,
                [],
                article_text=article_text,
            )

        qualifying_incidents = []
        impact_assessments = []

        # Each extracted incident receives its own impact assessment.
        for index, incident in enumerate(extracted_incidents):
            assessment = (
                self.impact_assessment_service.assess_incident(
                    article_text,
                    incident,
                    quality_status,
                )
            )

            qualifies = qualifies_for_incident_persistence(
                assessment
            )

            assessment_dict = self._assessment_to_dict(
                assessment
            )

            impact_assessments.append({
                "incident_index": index,
                "incident": incident,
                "assessment": assessment_dict,
                "qualifies_for_persistence": qualifies,
            })

            if qualifies:
                qualifying_incidents.append(incident)

        result["impact_assessments"] = impact_assessments
        result["impact_assessment_count"] = len(
            impact_assessments
        )

        if qualifying_incidents:
            result["status"] = "INCIDENTS_SAVED"
        else:
            result["status"] = (
                "NO_CONFIRMED_SUPPLY_CHAIN_IMPACT"
            )

        # The repository receives only qualifying incidents.
        # All assessments remain available in the run result.
        return self.incident_repository.save_extraction_run(
            article_id,
            content_hash,
            pipeline_version,
            quality_version,
            extraction_version,
            quality_status,
            result,
            qualifying_incidents,
            article_text=article_text,
        )

    def process_batch(self, limit: int = 100) -> dict[str, Any]:
        if not 1 <= limit <= 100:
            raise ValueError("Limit must be between 1 and 100.")

        if self.context_repository is None:
            raise ValueError(
                "Context repository is required for batch extraction."
            )

        quality_service = getattr(
            self.quality_assessment_service,
            "quality_service",
            None,
        )

        quality_version = (
            getattr(quality_service, "RULE_VERSION", None)
            or getattr(
                self.quality_assessment_service,
                "RULE_VERSION",
                None,
            )
        )

        if not quality_version:
            raise ValueError(
                "Unable to determine the current quality rule version."
            )

        article_ids = (
            self.context_repository.get_incident_candidate_ids(
                quality_version=quality_version,
                limit=limit,
            )
        )

        results = []

        for article_id in article_ids:
            try:
                results.append(self.process_article(article_id))
            except Exception as exc:
                results.append({
                    "article_id": article_id,
                    "status": "PROCESSING_FAILED",
                    "error": str(exc),
                    "incident_count": 0,
                })

        counts = {}

        for item in results:
            status = item.get("status", "UNKNOWN")
            counts[status] = counts.get(status, 0) + 1

        return {
            "pipeline_version": self.PIPELINE_VERSION,
            "quality_version": quality_version,
            "context_rule_version": (
                self.context_repository.RULE_VERSION
            ),
            "candidates_found": len(article_ids),
            "articles_processed": len(results),
            "confirmed_incidents_saved": sum(
                item.get("incident_count", 0)
                for item in results
            ),
            "by_status": counts,
            "results": results,
        }
