from __future__ import annotations

import shutil
from pathlib import Path

from app.core.config import PROJECT_ROOT, settings
from app.repositories.rag.document_repository import DocumentRepository
from app.repositories.rag.vector_repository import VectorRepository


SEED_ROOT = Path("/opt/supplyshield-seed/data")
RAG_ROOT = PROJECT_ROOT / "data" / "rag"
GDELT_ROOT = PROJECT_ROOT / "data" / "external" / "gdelt"


def copy_missing_files(source: Path, destination: Path) -> None:
    if not source.exists():
        return
    destination.mkdir(parents=True, exist_ok=True)
    for item in source.iterdir():
        target = destination / item.name
        if target.exists():
            continue
        if item.is_dir():
            shutil.copytree(item, target)
        else:
            shutil.copy2(item, target)


def main() -> None:
    (PROJECT_ROOT / "data" / "application").mkdir(
        parents=True,
        exist_ok=True,
    )
    copy_missing_files(
        SEED_ROOT / "rag" / "sample_documents",
        RAG_ROOT / "sample_documents",
    )
    copy_missing_files(
        SEED_ROOT / "external" / "gdelt",
        GDELT_ROOT,
    )

    DocumentRepository(RAG_ROOT / "database" / "documents.db")
    settings.chroma_persist_directory.mkdir(parents=True, exist_ok=True)
    VectorRepository()


if __name__ == "__main__":
    main()
