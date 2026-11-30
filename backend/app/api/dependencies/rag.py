
from functools import lru_cache
from pathlib import Path

from app.core.config import PROJECT_ROOT, settings

from app.repositories.rag.document_repository import DocumentRepository
from app.repositories.rag.vector_repository import VectorRepository
from app.repositories.agentic_run_repository import AgentRunRepository
from app.repositories.gdelt.incident_repository import GdeltIncidentRepository
from app.repositories.incident_correlation_repository import (
    IncidentCorrelationRepository,
)

from app.services.rag.chunking_service import ChunkingService
from app.services.rag.document_service import DocumentService
from app.services.rag.indexing_service import IndexingService
from app.services.rag.retrieval_service import RetrievalService
from app.services.rag.reconciliation_service import (
    IndexReconciliationService,
)

from app.services.recovery.evidence_service import EvidenceService
from app.services.recovery.evaluation_service import (
    RecoveryEvaluationService,
)
from app.services.agentic_workflow_service import AgenticWorkflowService
from app.services.agentic_decision_case_service import (
    AgenticDecisionCaseService,
)


RAG_STORAGE = PROJECT_ROOT / "data" / "rag"


@lru_cache(maxsize=1)
def get_document_repository() -> DocumentRepository:
    return DocumentRepository(
        RAG_STORAGE / "database" / "documents.db"
    )


@lru_cache(maxsize=1)
def get_vector_repository() -> VectorRepository:
    return VectorRepository()


@lru_cache(maxsize=1)
def get_document_service() -> DocumentService:
    return DocumentService(
        RAG_STORAGE,
        get_document_repository(),
    )


@lru_cache(maxsize=1)
def get_chunking_service() -> ChunkingService:
    return ChunkingService(
        get_document_repository()
    )


@lru_cache(maxsize=1)
def get_indexing_service() -> IndexingService:
    return IndexingService(
        document_repository=get_document_repository(),
        vector_repository=get_vector_repository(),
    )


@lru_cache(maxsize=1)
def get_retrieval_service() -> RetrievalService:
    return RetrievalService(
        document_repository=get_document_repository(),
        vector_repository=get_vector_repository(),
    )


@lru_cache(maxsize=1)
def get_reconciliation_service() -> IndexReconciliationService:
    return IndexReconciliationService(
        document_repository=get_document_repository(),
        vector_repository=get_vector_repository(),
    )


@lru_cache(maxsize=1)
def get_evidence_service() -> EvidenceService:
    return EvidenceService(
        document_repository=get_document_repository()
    )


@lru_cache(maxsize=1)
def get_recovery_evaluation_service() -> RecoveryEvaluationService:
    return RecoveryEvaluationService(
        evidence_service=get_evidence_service()
    )


@lru_cache(maxsize=1)
def get_agentic_decision_case_service() -> AgenticDecisionCaseService:
    incident_repository = GdeltIncidentRepository(
        settings.gdelt_database_path
    )
    return AgenticDecisionCaseService(
        incident_repository=incident_repository,
        risk_repository=IncidentCorrelationRepository(
            settings.gdelt_database_path
        ),
    )


@lru_cache(maxsize=1)
def get_agentic_workflow_service() -> AgenticWorkflowService:
    return AgenticWorkflowService(
        evaluation_service=get_recovery_evaluation_service(),
        repository=AgentRunRepository(
            PROJECT_ROOT
            / "data"
            / "application"
            / "agentic_runs.db"
        ),
        decision_case_service=get_agentic_decision_case_service(),
    )
