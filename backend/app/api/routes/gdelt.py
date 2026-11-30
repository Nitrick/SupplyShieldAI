
from datetime import datetime
from typing import Any

from fastapi import APIRouter, HTTPException, Query

from app.core.config import settings


from app.services.gdelt.content_quality_assessment_service import (
    GdeltContentQualityAssessmentService,
)

from app.repositories.gdelt.gdelt_repository import (
    GdeltRepository,
)
from app.repositories.gdelt.classification_repository import (
    GdeltClassificationRepository,
)
from app.repositories.gdelt.article_aggregation_repository import (
    GdeltArticleAggregationRepository,
)
from app.repositories.gdelt.relevance_repository import (
    GdeltRelevanceRepository,
)

from app.services.gdelt.ingestion_service import (
    GdeltIngestionInProgress,
    GdeltIngestionService,
)
from app.services.gdelt.live_ingestion_service import (
    GdeltLiveIngestionError,
    GdeltLiveIngestionService,
)
from app.services.gdelt.classification_service import (
    GdeltClassificationService,
)
from app.services.gdelt.aggregation_service import (
    GdeltArticleAggregationService,
)
from app.services.gdelt.relevance_service import (
    GdeltRelevanceService,
)

from app.repositories.gdelt.article_content_repository import (
    GdeltArticleContentRepository,
)

from app.services.gdelt.article_fetch_service import (
    GdeltArticleFetchService,
)

from app.repositories.gdelt.context_analysis_repository import (
    GdeltContextAnalysisRepository,
)

from app.services.gdelt.context_analysis_service import (
    GdeltContextAnalysisService,
)

from app.repositories.gdelt.incident_repository import (
    GdeltIncidentRepository,
)

from app.services.gdelt.incident_pipeline_service import (
    GdeltIncidentPipelineService,
)

from app.repositories.gdelt.content_quality_repository import (
    GdeltContentQualityRepository,
)



router = APIRouter(
    prefix="/gdelt",
    tags=["GDELT Intelligence"],
)


# ---------------------------------------------------------
# Repository and service initialization
# ---------------------------------------------------------

gdelt_repository = GdeltRepository(
    settings.gdelt_database_path
)

classification_repository = GdeltClassificationRepository(
    settings.gdelt_database_path
)

aggregation_repository = GdeltArticleAggregationRepository(
    settings.gdelt_database_path
)

relevance_repository = GdeltRelevanceRepository(
    settings.gdelt_database_path
)


ingestion_service = GdeltIngestionService(
    gdelt_repository
)

live_ingestion_service = GdeltLiveIngestionService(
    gdelt_repository,
    ingestion_service,
)

classification_service = GdeltClassificationService(
    classification_repository
)

aggregation_service = GdeltArticleAggregationService(
    aggregation_repository
)

relevance_service = GdeltRelevanceService(
    relevance_repository
)

article_content_repository = GdeltArticleContentRepository(
    settings.gdelt_database_path
)

content_quality_repository = GdeltContentQualityRepository(
    settings.gdelt_database_path
)

article_fetch_service = GdeltArticleFetchService(
    article_content_repository
)

content_quality_assessment_service = (
    GdeltContentQualityAssessmentService(
        content_quality_repository
    )
)

context_analysis_repository = GdeltContextAnalysisRepository(
    settings.gdelt_database_path
)

context_analysis_service = GdeltContextAnalysisService(
    context_analysis_repository,
    content_quality_assessment_service,
)

incident_repository = GdeltIncidentRepository(
    settings.gdelt_database_path
)

incident_pipeline_service = GdeltIncidentPipelineService(
    content_repository=article_content_repository,
    incident_repository=incident_repository,
    quality_assessment_service=content_quality_assessment_service,
    context_repository=context_analysis_repository,
)


# ---------------------------------------------------------
# Validation helpers
# ---------------------------------------------------------

ALLOWED_CLASSIFICATIONS = {
    "POTENTIAL_SIGNAL",
    "NEEDS_REVIEW",
    "IRRELEVANT",
}

ALLOWED_RELEVANCE_STATUSES = {
    "POTENTIAL_RELEVANCE",
    "INSUFFICIENT_EVIDENCE",
    "NOT_SUPPLY_CHAIN_RELEVANT",
}


def validate_date(value: str | None, field_name: str) -> None:
    if value is None:
        return

    try:
        datetime.strptime(value, "%Y%m%d")
    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=f"{field_name} must use YYYYMMDD format.",
        ) from exc


# ---------------------------------------------------------
# GET /api/gdelt/summary
# ---------------------------------------------------------

@router.get("/summary")
def get_gdelt_summary() -> dict[str, Any]:
    """
    Return combined GDELT ingestion, classification,
    article aggregation and relevance summaries.
    """

    return {
        "database": gdelt_repository.get_summary(),
        "classification": (
            classification_repository.get_classification_summary()
        ),
        "articles": aggregation_service.get_summary(),
        "relevance": relevance_service.get_summary(),
        "live": live_ingestion_service.status(),
        "rule_versions": {
            "classification": classification_service.RULE_VERSION,
            "relevance": relevance_service.RULE_VERSION,
        },
    }


# ---------------------------------------------------------
# GET /api/gdelt/pipeline/summary
# ---------------------------------------------------------

@router.get("/pipeline/summary")
def get_gdelt_pipeline_summary() -> dict[str, Any]:
    """
    Return a read-only, end-to-end view of persisted GDELT stages.

    This endpoint does not trigger ingestion, article fetching,
    context analysis, or incident extraction.
    """

    quality_version = (
        content_quality_assessment_service.quality_service.RULE_VERSION
    )

    return {
        "database": gdelt_repository.get_summary(),
        "classification": (
            classification_repository.get_classification_summary()
        ),
        "articles": aggregation_service.get_summary(),
        "relevance": relevance_service.get_summary(),
        "article_content": article_content_repository.get_summary(),
        "content_quality": content_quality_repository.get_summary(),
        "context": context_analysis_repository.get_summary(),
        "incident_candidates": {
            "quality_version": quality_version,
            "context_rule_version": context_analysis_repository.RULE_VERSION,
            "total": context_analysis_repository.get_incident_candidate_count(
                quality_version=quality_version
            ),
        },
        "incidents": incident_repository.get_summary(),
        "live": live_ingestion_service.status(),
        "pipeline_versions": {
            "classification": classification_service.RULE_VERSION,
            "relevance": relevance_service.RULE_VERSION,
            "context": context_analysis_service.RULE_VERSION,
            "incident_pipeline": incident_pipeline_service.PIPELINE_VERSION,
            "content_quality": quality_version,
            "incident_extraction": (
                incident_pipeline_service.extraction_service.RULE_VERSION
            ),
        },
    }


# ---------------------------------------------------------
# Live GDELT source controls
# ---------------------------------------------------------

@router.get("/live/status")
def get_live_gdelt_status() -> dict[str, Any]:
    """Return live-source provenance without making a network request."""
    return live_ingestion_service.status()


@router.post("/live/ingest")
def ingest_live_gdelt_export() -> dict[str, Any]:
    """Download one current public GDELT 2.0 export and ingest it."""
    try:
        return live_ingestion_service.ingest_latest()

    except GdeltLiveIngestionError as exc:
        raise HTTPException(
            status_code=502,
            detail=str(exc),
        ) from exc


# ---------------------------------------------------------
# GET /api/gdelt/events
# ---------------------------------------------------------

@router.get("/events")
def get_gdelt_events(
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    event_code: str | None = Query(default=None, min_length=1),
    action_country: str | None = Query(
        default=None, min_length=2, max_length=2),
    classification: str | None = Query(default=None),
    from_date: str | None = Query(default=None),
    to_date: str | None = Query(default=None),
) -> dict[str, Any]:
    """
    Return paginated GDELT event records.

    event_code supports parent-code filtering.
    For example, 171 also matches 1711 and 1712.
    """

    if classification and classification not in ALLOWED_CLASSIFICATIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported classification: {classification}",
        )

    validate_date(from_date, "from_date")
    validate_date(to_date, "to_date")

    if from_date and to_date and from_date > to_date:
        raise HTTPException(
            status_code=400,
            detail="from_date cannot be later than to_date.",
        )

    return gdelt_repository.get_events(
        limit=limit,
        offset=offset,
        event_code=event_code,
        action_country=action_country,
        classification=classification,
        from_date=from_date,
        to_date=to_date,
    )


# ---------------------------------------------------------
# GET /api/gdelt/articles
# ---------------------------------------------------------

@router.get("/articles")
def get_gdelt_articles(
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    classification: str | None = Query(default=None),
) -> dict[str, Any]:

    try:
        return aggregation_service.get_articles(
            limit=limit,
            offset=offset,
            classification=classification,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc


# ---------------------------------------------------------
# GET /api/gdelt/relevance
# ---------------------------------------------------------

@router.get("/relevance")
def get_gdelt_relevance(
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    status: str | None = Query(default=None),
) -> dict[str, Any]:

    if status and status not in ALLOWED_RELEVANCE_STATUSES:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported relevance status: {status}",
        )

    try:
        return relevance_service.get_articles(
            limit=limit,
            offset=offset,
            status=status,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc


# ---------------------------------------------------------
# POST /api/gdelt/ingest
# ---------------------------------------------------------

@router.post("/ingest")
def ingest_gdelt_data() -> dict[str, Any]:
    """
    Import the configured extracted GDELT CSV file.

    Repeated ingestion is idempotent by event ID.
    """

    try:
        return ingestion_service.ingest_file(
            settings.gdelt_input_path
        )

    except FileNotFoundError as exc:
        raise HTTPException(
            status_code=404,
            detail=str(exc),
        ) from exc

    except GdeltIngestionInProgress as exc:
        raise HTTPException(
            status_code=409,
            detail=str(exc),
        ) from exc

    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc


# ---------------------------------------------------------
# POST /api/gdelt/classify
# ---------------------------------------------------------

@router.post("/classify")
def classify_gdelt_events() -> dict[str, Any]:
    """
    Run deterministic event classification for all stored events.
    """

    try:
        return classification_service.classify_all_events()

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"GDELT classification failed: {str(exc)}",
        ) from exc


# ---------------------------------------------------------
# POST /api/gdelt/assess
# ---------------------------------------------------------

@router.post("/assess")
def assess_gdelt_articles() -> dict[str, Any]:
    """
    Assess article-level relevance using current event classifications.
    """

    try:
        return relevance_service.assess_all_articles()

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"GDELT relevance assessment failed: {str(exc)}",
        ) from exc


@router.post("/articles/fetch")
def fetch_gdelt_articles(
    limit: int = Query(default=25, ge=1, le=100),
    retry_failed: bool = Query(default=False),
) -> dict[str, Any]:
    try:
        return article_fetch_service.fetch_batch(
            limit=limit,
            retry_failed=retry_failed,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/articles/content/summary")
def get_article_content_summary() -> dict[str, Any]:
    return article_content_repository.get_summary()


@router.get("/articles/content/records")
def get_article_content_records(
    limit: int = Query(default=25, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    status: str | None = Query(default=None),
) -> dict[str, Any]:

    allowed_statuses = {
        "FETCHED",
        "HTTP_ERROR",
        "FETCH_FAILED",
        "EXTRACTION_FAILED",
        "PENDING",
    }

    if status and status not in allowed_statuses:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported fetch status: {status}",
        )

    total = article_content_repository.get_contents_count(
        status=status
    )

    records = article_content_repository.get_contents(
        limit=limit,
        offset=offset,
        status=status,
    )

    return {
        "total": total,
        "total_returned": len(records),
        "limit": limit,
        "offset": offset,
        "status_filter": status,
        "records": records,
    }


@router.get("/articles/quality")
def get_article_quality_list(
    limit: int = Query(default=25, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    quality_status: str | None = Query(default=None, min_length=1),
    quality_version: str | None = Query(
        default=None,
        min_length=1,
        max_length=100,
    ),
) -> dict[str, Any]:
    """
    Return the latest persisted quality assessment per article.

    Read-only: does not fetch articles or recalculate assessments.
    """
    allowed_statuses = {
        "ACCEPTABLE",
        "REVIEW_REQUIRED",
        "LOW_QUALITY_CONTENT",
    }

    if quality_status and quality_status not in allowed_statuses:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported quality status: {quality_status}",
        )

    try:
        result = content_quality_repository.list_latest_assessments(
            limit=limit,
            offset=offset,
            quality_status=quality_status,
            quality_version=quality_version,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc

    return {
        **result,
        "filters": {
            "quality_status": quality_status,
            "quality_version": quality_version,
        },
        "current_rule_version": (
            content_quality_assessment_service.quality_service.RULE_VERSION
        ),
    }

@router.get("/articles/{article_id}/quality")
def get_article_quality(article_id: int) -> dict[str, Any]:
    """
    Return persisted quality assessment history for an article.

    This endpoint does not fetch content, recalculate quality,
    or modify persisted assessments.
    """
    assessments = content_quality_repository.list_assessments(
        article_id=article_id
    )

    return {
        "article_id": article_id,
        "total_assessments": len(assessments),
        "current_rule_version": (
            content_quality_assessment_service.quality_service.RULE_VERSION
        ),
        "latest_assessment": assessments[0] if assessments else None,
        "assessments": assessments,
    }

@router.get("/articles/{article_id}/content")
def get_article_content(article_id: int) -> dict[str, Any]:
    result = article_content_repository.get_content(article_id)

    if result is None:
        raise HTTPException(
            status_code=404,
            detail="Article content has not been fetched.",
        )

    return result

# ---------------------------------------------------------
# POST /api/gdelt/articles/analyze
# ---------------------------------------------------------


@router.post("/articles/analyze")
def analyze_gdelt_articles(
    limit: int = Query(default=100, ge=1, le=500),
) -> dict[str, Any]:
    try:
        return context_analysis_service.analyze_batch(limit=limit)
    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc


# ---------------------------------------------------------
# POST /api/gdelt/articles/analyze/targeted
# ---------------------------------------------------------


@router.post("/articles/analyze/targeted")
def analyze_gdelt_articles_targeted(
    article_ids: list[int] = Query(...),
) -> dict[str, Any]:
    try:
        return context_analysis_service.analyze_articles(article_ids)
    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc


# ---------------------------------------------------------
# GET /api/gdelt/articles/context/summary
# ---------------------------------------------------------

@router.get("/articles/context/summary")
def get_article_context_summary() -> dict[str, Any]:
    return context_analysis_repository.get_summary()


# ---------------------------------------------------------
# GET /api/gdelt/articles/context
# ---------------------------------------------------------

@router.get("/articles/context")
def get_article_context(
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    status: str | None = Query(default=None),
) -> dict[str, Any]:

    allowed_statuses = {
        "POTENTIAL_SUPPLY_CHAIN_RELEVANCE",
        "INSUFFICIENT_CONTEXT",
        "NOT_SUPPLY_CHAIN_RELEVANT",
    }

    if status and status not in allowed_statuses:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported context status: {status}",
        )

    total = context_analysis_repository.get_articles_count(
        status=status
    )

    articles = context_analysis_repository.get_articles(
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

# ---------------------------------------------------------
# POST /api/gdelt/incidents/extract
# ---------------------------------------------------------


@router.post("/incidents/extract")
def extract_gdelt_incident(
    article_id: int = Query(..., ge=1),
) -> dict[str, Any]:
    """
    Process one fetched article through the incident pipeline.

    Extraction is idempotent for the same article content
    and pipeline/rule versions.
    """

    try:
        return incident_pipeline_service.process_article(article_id)

    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Incident extraction failed: {str(exc)}",
        ) from exc


@router.post("/incidents/extract/batch")
def extract_gdelt_incidents_batch(
    limit: int = Query(default=50, ge=1, le=100),
) -> dict[str, Any]:
    """
    Extract incidents from currently eligible supply-chain articles.

    Does not fetch articles or trigger GDELT ingestion.
    """
    try:
        return incident_pipeline_service.process_batch(limit=limit)

    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Batch incident extraction failed: {str(exc)}",
        ) from exc

# ---------------------------------------------------------
# GET /api/gdelt/incidents/summary
# ---------------------------------------------------------


@router.get("/incidents/summary")
def get_incident_summary() -> dict[str, Any]:
    return incident_repository.get_summary()


# ---------------------------------------------------------
# GET /api/gdelt/incidents/runs
# ---------------------------------------------------------

@router.get("/incidents/runs")
def get_incident_extraction_runs(
    article_id: int | None = Query(default=None, ge=1),
    limit: int = Query(default=50, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
) -> dict[str, Any]:

    return incident_repository.get_extraction_runs(
        article_id=article_id,
        limit=limit,
        offset=offset,
    )


# ---------------------------------------------------------
# GET /api/gdelt/incidents
# ---------------------------------------------------------

@router.get("/incidents")
def get_incidents(
    limit: int = Query(default=50, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    incident_type: str | None = Query(default=None),
    event_country: str | None = Query(
        default=None,
        min_length=2,
        max_length=2,
    ),
) -> dict[str, Any]:

    try:
        return incident_repository.get_incidents(
            limit=limit,
            offset=offset,
            incident_type=incident_type,
            event_country=event_country,
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc


# ---------------------------------------------------------
# GET /api/gdelt/incidents/{incident_id}
# ---------------------------------------------------------

@router.get("/incidents/{incident_id}")
def get_incident(
    incident_id: str,
) -> dict[str, Any]:

    incident = incident_repository.get_incident(incident_id)

    if incident is None:
        raise HTTPException(
            status_code=404,
            detail="Incident not found.",
        )

    return incident
