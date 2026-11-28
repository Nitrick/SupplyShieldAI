
import subprocess
import sys
import textwrap
from pathlib import Path


def test_importing_rag_routers_does_not_construct_services():
    backend_path = Path(__file__).resolve().parents[1]

    script = textwrap.dedent(
        """
        from app.repositories.rag.document_repository import (
            DocumentRepository,
        )
        from app.repositories.rag.vector_repository import (
            VectorRepository,
        )

        from app.services.rag.document_service import DocumentService
        from app.services.rag.chunking_service import ChunkingService
        from app.services.rag.indexing_service import IndexingService
        from app.services.rag.retrieval_service import RetrievalService

        from app.services.recovery.evidence_service import EvidenceService
        from app.services.recovery.evaluation_service import (
            RecoveryEvaluationService,
        )

        def fail_constructor(self, *args, **kwargs):
            raise AssertionError(
                f"Unexpected construction: {type(self).__name__}"
            )

        protected_classes = (
            DocumentRepository,
            VectorRepository,
            DocumentService,
            ChunkingService,
            IndexingService,
            RetrievalService,
            EvidenceService,
            RecoveryEvaluationService,
        )

        for service_class in protected_classes:
            service_class.__init__ = fail_constructor

        import app.api.routes.documents
        import app.api.routes.recovery
        """
    )

    result = subprocess.run(
        [sys.executable, "-c", script],
        cwd=backend_path,
        capture_output=True,
        text=True,
        timeout=30,
    )

    assert result.returncode == 0, (
        "Importing the RAG routers unexpectedly constructed a service "
        "or failed.\n"
        f"STDOUT:\n{result.stdout}\n"
        f"STDERR:\n{result.stderr}"
    )

