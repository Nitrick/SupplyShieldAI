from __future__ import annotations

import shutil
from pathlib import Path


REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
API_DIR = Path(__file__).resolve().parent
SNAPSHOT = API_DIR / "source"


def copy_file(source: Path, destination: Path) -> None:
    if not source.is_file():
        raise FileNotFoundError(f"Required deployment input is missing: {source}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, destination)


def copy_tree(source: Path, destination: Path) -> None:
    if not source.is_dir():
        raise FileNotFoundError(f"Required deployment input is missing: {source}")
    shutil.copytree(
        source,
        destination,
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "*.bak", "*.bak_*"),
    )


def main() -> None:
    frontend = (
        REPOSITORY_ROOT
        / "deployment"
        / "streamlit"
        / "static"
        / "frontend"
    )
    if SNAPSHOT.exists():
        shutil.rmtree(SNAPSHOT)
    SNAPSHOT.mkdir(parents=True)

    copy_tree(REPOSITORY_ROOT / "backend" / "app", SNAPSHOT / "backend" / "app")
    copy_file(
        REPOSITORY_ROOT / "backend" / "scripts" / "create_local_user.py",
        SNAPSHOT / "backend" / "scripts" / "create_local_user.py",
    )
    copy_tree(REPOSITORY_ROOT / "pipelines", SNAPSHOT / "pipelines")
    copy_tree(frontend, SNAPSHOT / "frontend")

    seed_files = [
        Path("data/interim/operational-sample.json"),
        Path("data/reference/recovery-policy.json"),
        Path("data/external/gdelt/gdelt_intelligence.db"),
    ]
    for relative_path in seed_files:
        copy_file(
            REPOSITORY_ROOT / relative_path,
            SNAPSHOT / relative_path,
        )

    copy_tree(
        REPOSITORY_ROOT / "data" / "rag" / "sample_documents",
        SNAPSHOT / "data" / "rag" / "sample_documents",
    )

    print(f"Prepared deployment source snapshot at {SNAPSHOT}")
    print(
        "Local accounts, uploaded documents, document databases, and Chroma "
        "indexes were excluded."
    )


if __name__ == "__main__":
    main()
