from types import SimpleNamespace

import pytest

from app.services.gdelt.context_analysis_service import (
    GdeltContextAnalysisService,
)


class FakeRepository:
    def __init__(self, articles):
        self.articles = articles
        self.saved = []

    def get_articles_by_ids(self, article_ids, quality_version):
        requested = set(article_ids)
        return [
            article for article in self.articles
            if article["article_id"] in requested
        ]

    def save_assessments(self, assessments, quality_version):
        self.saved.extend(assessments)
        return len(assessments)


class FakeQualityAssessmentService:
    def __init__(self):
        self.quality_service = SimpleNamespace(
            RULE_VERSION="GDELT-CONTENT-QUALITY-1.2"
        )
        self.batch_called = False

    def assess_batch(self, limit=100):
        self.batch_called = True
        raise AssertionError(
            "Targeted analysis must not run batch quality assessment."
        )


def make_article(article_id):
    words = [f"unique_word_{i}" for i in range(60)]
    words.extend([
        "shipping", "factory", "earthquake",
        "transport", "halted", "production",
    ])

    return {
        "article_id": article_id,
        "fetch_status": "FETCHED",
        "title": "Supply chain disruption report",
        "extracted_text": " ".join(words),
    }


def make_service(articles):
    repository = FakeRepository(articles)
    quality_service = FakeQualityAssessmentService()

    service = GdeltContextAnalysisService(
        repository,
        quality_service,
    )

    return service, repository, quality_service


def test_targeted_analysis_processes_only_requested_ids():
    service, repository, quality_service = make_service([
        make_article(1),
        make_article(2),
        make_article(3),
        make_article(4),
        make_article(5),
    ])

    result = service.analyze_articles([1, 2, 3, 4])

    assert result["analysis_mode"] == "TARGETED"
    assert result["requested_article_ids"] == [1, 2, 3, 4]
    assert result["articles_read"] == 4
    assert result["assessments_saved"] == 4
    assert {item["article_id"] for item in repository.saved} == {1, 2, 3, 4}
    assert quality_service.batch_called is False


def test_targeted_analysis_rejects_missing_or_unqualified_ids():
    service, repository, _ = make_service([make_article(1)])

    with pytest.raises(ValueError, match="2"):
        service.analyze_articles([1, 2])

    assert repository.saved == []


def test_targeted_analysis_rejects_empty_ids():
    service, _, _ = make_service([])

    with pytest.raises(ValueError, match="At least one"):
        service.analyze_articles([])


def test_targeted_analysis_rejects_more_than_100_ids():
    service, _, _ = make_service([])

    with pytest.raises(ValueError, match="maximum of 100"):
        service.analyze_articles(list(range(1, 102)))


def test_targeted_analysis_rejects_invalid_ids():
    service, _, _ = make_service([])

    with pytest.raises(ValueError, match="positive integers"):
        service.analyze_articles([1, 0])


def test_targeted_analysis_deduplicates_ids():
    service, repository, quality_service = make_service([
        make_article(1),
        make_article(2),
    ])

    result = service.analyze_articles([1, 1, 2])

    assert result["requested_article_ids"] == [1, 2]
    assert result["articles_read"] == 2
    assert len(repository.saved) == 2
    assert quality_service.batch_called is False
