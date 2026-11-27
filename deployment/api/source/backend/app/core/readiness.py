import sqlite3
from pathlib import Path


def _check_database(database_path: Path) -> dict:
    if not database_path.is_file():
        return {
            "status": "unavailable",
            "detail": "Database file does not exist.",
        }

    try:
        connection = sqlite3.connect(
            f"file:{database_path.as_posix()}?mode=ro",
            uri=True,
        )

        try:
            connection.execute("SELECT 1").fetchone()
        finally:
            connection.close()
    except sqlite3.Error as exc:
        return {
            "status": "unavailable",
            "detail": f"Database read check failed: {exc}",
        }

    return {
        "status": "ready",
        "detail": "SQLite database is readable.",
    }


def _check_vector_store(vector_store_path: Path) -> dict:
    if not vector_store_path.is_dir():
        return {
            "status": "unavailable",
            "detail": "Vector-store directory does not exist.",
        }

    return {
        "status": "ready",
        "detail": "Vector-store directory is available.",
    }


def check_readiness(
    database_path: Path,
    vector_store_path: Path,
) -> dict:
    components = {
        "database": _check_database(database_path),
        "vector_store": _check_vector_store(vector_store_path),
    }
    ready = all(
        component["status"] == "ready"
        for component in components.values()
    )

    return {
        "status": "ready" if ready else "not_ready",
        "components": components,
    }
