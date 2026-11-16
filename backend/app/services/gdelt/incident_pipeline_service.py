
import hashlib
import json
from typing import Any

from app.services.gdelt.content_quality_service import (
    GdeltContentQualityService,
)
from app.services.gdelt.incident_extraction_service import (
    GdeltIncidentExtractionService,
)


class GdeltIncidentPipelineService:

    PIPELINE_VERSION = "GDELT-INCIDENT-PIPELINE-1.1"

    def __init__(
        self,
        content_repository,
        incident_repository,
        quality_service=None,
        extraction_service=None,
    ):
        self.content_repository = content_repository
        self.incident_repository = incident_repository

        self.quality_service = (
            quality_service or GdeltContentQualityService()
        )

        self.extraction_service = (
            extraction_service or GdeltIncidentExtractionService()
        )

    @staticmethod
    def _content_fingerprint(
        title: str,
        article_text: str,
    ) -> str:

        payload = json.dumps(
            {
                "title": title,
                "text": article_text,
            },
            ensure_ascii=False,
            sort_keys=True,
        )

        return hashlib.sha256(
            payload.encode("utf-8")
        ).hexdigest()

    def process_article(self, article_id: int) -> dict[str, Any]:

        content = self.content_repository.get_content(article_id)

        if content is None:
            return {
                "article_id": article_id,
                "status": "CONTENT_NOT_FOUND",
                "incident_count": 0,
                "incidents": [],
                "reused": False,
            }

        title = content.get("title") or ""
        article_text = content.get("extracted_text") or ""

        content_hash = self._content_fingerprint(
            title,
            article_text,
        )

        quality_version = self.quality_service.RULE_VERSION
        extraction_version = self.extraction_service.RULE_VERSION

        existing = self.incident_repository.get_extraction_run(
            article_id,
            content_hash,
            self.PIPELINE_VERSION,
            quality_version,
            extraction_version,
        )

        if existing is not None:
            return {
                **existing,
                "reused": True,
            }

        quality = self.quality_service.assess(
            title,
            article_text,
        )

        incidents = []

        if quality["quality_status"] != "ACCEPTABLE":
            status = "QUALITY_REVIEW_REQUIRED"
            extraction = None

        else:
            extraction = self.extraction_service.extract(
                title,
                article_text,
            )

            if extraction["status"] == "INSUFFICIENT_CONTENT":
                status = "INSUFFICIENT_CONTENT"

            elif extraction["incidents"]:
                status = "INCIDENTS_SAVED"
                incidents = extraction["incidents"]

            else:
                status = "NO_INCIDENTS_FOUND"

        result = {
            "status": status,
            "quality": quality,
            "incident_count": 0,
            "incidents": [],
            "extraction_status": (
                extraction["status"]
                if extraction is not None
                else None
            ),
        }

        return self.incident_repository.save_extraction_run(
            article_id=article_id,
            content_hash=content_hash,
            pipeline_version=self.PIPELINE_VERSION,
            quality_version=quality_version,
            extraction_version=extraction_version,
            quality_status=quality["quality_status"],
            result=result,
            incidents=incidents,
        )
