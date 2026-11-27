
from typing import Any

from app.repositories.gdelt.article_aggregation_repository import (
    GdeltArticleAggregationRepository,
)


class GdeltArticleAggregationService:
    """Provides article-level aggregation and summary."""

    def __init__(
        self,
        repository: GdeltArticleAggregationRepository,
    ):
        self.repository = repository


    def get_articles(
        self,
        limit: int = 100,
        offset: int = 0,
        classification: str | None = None,
    ) -> dict[str, Any]:
        if limit < 1 or limit > 500:
            raise ValueError("Limit must be between 1 and 500.")

        if offset < 0:
            raise ValueError("Offset cannot be negative.")

        allowed_classifications = {
            "POTENTIAL_SIGNAL",
            "NEEDS_REVIEW",
            "IRRELEVANT",
        }

        if (
            classification is not None
            and classification not in allowed_classifications
        ):
            raise ValueError(
                f"Unsupported classification: {classification}"
            )

        total = self.repository.count_article_aggregates(
            classification=classification,
        )

        articles = self.repository.get_article_aggregates(
            limit=limit,
            offset=offset,
            classification=classification,
        )

        return {
            "total": total,
            "total_returned": len(articles),
            "limit": limit,
            "offset": offset,
            "classification_filter": classification,
            "articles": articles,
        }

    def get_summary(self) -> dict[str, Any]:
        return self.repository.get_aggregation_summary()
