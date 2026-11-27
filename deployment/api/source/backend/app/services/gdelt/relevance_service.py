
from typing import Any

from app.repositories.gdelt.relevance_repository import (
    GdeltRelevanceRepository,
)


class GdeltRelevanceService:
    """
    Metadata-based article relevance screening.

    This service does not verify real-world incidents or establish
    operational supply-chain impact.
    """

    RULE_VERSION = "GDELT-ARTICLE-RELEVANCE-1.0"

    POTENTIAL_CODES = {"143", "163", "191"}

    REVIEW_CODES = {"190", "171", "144", "172"}

    def __init__(self, repository: GdeltRelevanceRepository):
        self.repository = repository

    @staticmethod
    def _parent_code(event_code: str) -> str:
        return event_code[:3] if len(event_code) >= 3 else event_code

    def assess_article(
        self,
        article: dict[str, Any],
    ) -> dict[str, Any]:
        total_events = article["total_events"]
        potential_count = article["potential_signal_events"]
        review_count = article["needs_review_events"]
        out_of_scope_count = article["out_of_scope_events"]

        if total_events == 0:
            status = "INSUFFICIENT_EVIDENCE"
            reason = "No linked GDELT event records were available."

        elif potential_count > 0:
            status = "POTENTIAL_RELEVANCE"
            reason = (
                "The article contains one or more event records matching "
                "the initial disruption screening rules. Actual supply-chain "
                "impact has not been established."
            )

        elif review_count > 0:
            status = "INSUFFICIENT_EVIDENCE"
            reason = (
                "The article contains event records requiring contextual "
                "review. Available structured metadata is insufficient "
                "to establish supply-chain relevance."
            )

        else:
            status = "NOT_SUPPLY_CHAIN_RELEVANT"
            reason = (
                "No linked event records matched the initial disruption "
                "screening rules. This is an exclusion from the current "
                "screening scope, not proof that the article has no "
                "supply-chain implications."
            )

        return {
            "article_id": article["article_id"],
            "relevance_status": status,
            "reason": reason,
            "supporting_event_count": potential_count,
            "insufficient_event_count": review_count,
            "out_of_scope_event_count": out_of_scope_count,
            "evidence_basis": (
                "GDELT event codes and existing event classifications; "
                "full article content not assessed."
            ),
            "rule_version": self.RULE_VERSION,
        }

    def assess_all_articles(self) -> dict[str, Any]:
        articles = self.repository.get_articles_for_assessment()

        assessments = [
            self.assess_article(article)
            for article in articles
        ]

        saved = self.repository.save_assessments(assessments)

        return {
            "rule_version": self.RULE_VERSION,
            "articles_read": len(articles),
            "assessments_saved": saved,
            "summary": self.repository.get_summary(),
        }


    def get_articles(
        self,
        limit: int = 100,
        offset: int = 0,
        status: str | None = None,
    ) -> dict[str, Any]:
        if not 1 <= limit <= 500:
            raise ValueError("Limit must be between 1 and 500.")

        if offset < 0:
            raise ValueError("Offset cannot be negative.")

        allowed_statuses = {
            "POTENTIAL_RELEVANCE",
            "INSUFFICIENT_EVIDENCE",
            "NOT_SUPPLY_CHAIN_RELEVANT",
        }

        if status and status not in allowed_statuses:
            raise ValueError(f"Unsupported relevance status: {status}")

        total = self.repository.count_assessed_articles(
            status=status,
        )

        articles = self.repository.get_assessed_articles(
            limit=limit,
            offset=offset,
            status=status,
        )

        return {
            "total": total,
            "total_returned": len(articles),
            "limit": limit,
            "offset": offset,
            "status_filter": status,
            "articles": articles,
        }


    def get_summary(self) -> dict[str, Any]:
        return self.repository.get_summary()
