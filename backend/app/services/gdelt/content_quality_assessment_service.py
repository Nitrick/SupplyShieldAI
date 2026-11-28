
import hashlib
import json
from typing import Any

from app.repositories.gdelt.content_quality_repository import (
    GdeltContentQualityRepository,
)
from app.services.gdelt.content_quality_service import (
    GdeltContentQualityService,
)


class GdeltContentQualityAssessmentService:

    def __init__(
        self,
        repository: GdeltContentQualityRepository,
        quality_service: GdeltContentQualityService | None = None,
    ):
        self.repository = repository
        self.quality_service = (
            quality_service or GdeltContentQualityService()
        )

    @staticmethod
    def content_fingerprint(
        title: str,
        extracted_text: str,
    ) -> str:

        payload = json.dumps(
            {
                "title": title or "",
                "text": extracted_text or "",
            },
            ensure_ascii=False,
            sort_keys=True,
        )

        return hashlib.sha256(
            payload.encode("utf-8")
        ).hexdigest()

    def assess_article(
        self,
        article_id: int,
        title: str | None,
        extracted_text: str | None,
    ) -> dict[str, Any]:

        title = title or ""
        extracted_text = extracted_text or ""

        content_hash = self.content_fingerprint(
            title,
            extracted_text,
        )

        quality_version = self.quality_service.RULE_VERSION

        existing = self.repository.get_assessment(
            article_id,
            content_hash,
            quality_version,
        )

        if existing is not None:
            return {
                **existing,
                "content_hash": content_hash,
                "reused": True,
            }

        assessment = self.quality_service.assess(
            title,
            extracted_text,
        )

        saved = self.repository.save_assessment(
            article_id,
            content_hash,
            quality_version,
            assessment,
        )

        return {
            **saved,
            "content_hash": content_hash,
            "reused": False,
        }
        
    
    def assess_batch(self, limit: int = 100) -> dict[str, Any]:

        if not 1 <= limit <= 500:
            raise ValueError("Limit must be between 1 and 500.")

        quality_version = self.quality_service.RULE_VERSION

        articles = self.repository.get_articles_pending_assessment(
            limit=limit,
            quality_version=quality_version,
        )

        results = [
            self.assess_article(
                article_id=article["article_id"],
                title=article.get("title"),
                extracted_text=article.get("extracted_text"),
            )
            for article in articles
        ]

        counts = {}

        for item in results:
            status = item["quality_status"]
            counts[status] = counts.get(status, 0) + 1

        return {
            "quality_version": quality_version,
            "articles_read": len(articles),
            "assessments_saved": len(results),
            "by_status": counts,
        }
    
