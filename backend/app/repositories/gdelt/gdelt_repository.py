
import json
import sqlite3
import uuid
from pathlib import Path
from typing import Any


class GdeltRepository:

    def __init__(self, database_path: Path):
        self.database_path = Path(database_path)
        self.database_path.parent.mkdir(
            parents=True,
            exist_ok=True
        )
        self._initialize_database()

    def _connect(self):
        connection = sqlite3.connect(
            self.database_path,
            timeout=30,
        )
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA busy_timeout = 30000")
        return connection

    def _initialize_database(self):
        with self._connect() as connection:
            connection.executescript("""
                CREATE TABLE IF NOT EXISTS gdelt_events (
                    event_id TEXT PRIMARY KEY,
                    event_date TEXT,
                    date_added TEXT,
                    event_code TEXT,
                    base_code TEXT,
                    root_code TEXT,
                    quad_class TEXT,
                    goldstein_scale REAL,
                    avg_tone REAL,
                    actor1_name TEXT,
                    actor1_country TEXT,
                    actor2_name TEXT,
                    actor2_country TEXT,
                    action_location TEXT,
                    action_country TEXT,
                    latitude REAL,
                    longitude REAL,
                    num_mentions INTEGER,
                    num_sources INTEGER,
                    num_articles INTEGER,
                    source_url TEXT,
                    raw_record_json TEXT NOT NULL,
                    dataset_date TEXT NOT NULL,
                    imported_at TEXT DEFAULT CURRENT_TIMESTAMP
                );

                CREATE TABLE IF NOT EXISTS gdelt_source_articles (
                    article_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    canonical_url TEXT NOT NULL UNIQUE,
                    source_domain TEXT,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                    updated_at TEXT DEFAULT CURRENT_TIMESTAMP
                );

                CREATE TABLE IF NOT EXISTS gdelt_event_articles (
                    event_id TEXT NOT NULL,
                    article_id INTEGER NOT NULL,
                    PRIMARY KEY (event_id, article_id),
                    FOREIGN KEY (event_id)
                        REFERENCES gdelt_events(event_id),
                    FOREIGN KEY (article_id)
                        REFERENCES gdelt_source_articles(article_id)
                );

                CREATE TABLE IF NOT EXISTS gdelt_ingestion_runs (
                    run_id TEXT PRIMARY KEY,
                    source_type TEXT NOT NULL,
                    source_url TEXT,
                    export_timestamp TEXT,
                    dataset_date TEXT,
                    status TEXT NOT NULL,
                    fetched_at TEXT NOT NULL,
                    result_json TEXT NOT NULL,
                    error_message TEXT
                );

                CREATE INDEX IF NOT EXISTS
                    idx_gdelt_ingestion_runs_fetched
                    ON gdelt_ingestion_runs(fetched_at DESC);

                CREATE INDEX IF NOT EXISTS
                    idx_gdelt_events_date
                    ON gdelt_events(event_date);

                CREATE INDEX IF NOT EXISTS
                    idx_gdelt_events_code
                    ON gdelt_events(event_code);

                CREATE INDEX IF NOT EXISTS
                    idx_gdelt_events_country
                    ON gdelt_events(action_country);

                CREATE INDEX IF NOT EXISTS
                    idx_gdelt_articles_domain
                    ON gdelt_source_articles(source_domain);
            """)

    def save_event(
        self,
        event: dict[str, Any],
        canonical_url: str | None,
        source_domain: str | None,
        dataset_date: str
    ) -> bool:

        with self._connect() as connection:
            return self._save_event_in_connection(
                connection,
                event=event,
                canonical_url=canonical_url,
                source_domain=source_domain,
                dataset_date=dataset_date,
            )

    def save_events_batch(
        self,
        events: list[tuple[dict[str, Any], str | None, str | None]],
        dataset_date: str,
    ) -> tuple[int, int]:
        """Persist a batch in one SQLite transaction.

        The event-level API remains available for small writes and tests. The
        file-ingestion path uses this method so a large export does not open
        and commit a new SQLite connection for every row.
        """

        if not events:
            return 0, 0

        inserted_events = 0
        duplicate_events = 0

        with self._connect() as connection:
            for event, canonical_url, source_domain in events:
                inserted = self._save_event_in_connection(
                    connection,
                    event=event,
                    canonical_url=canonical_url,
                    source_domain=source_domain,
                    dataset_date=dataset_date,
                )
                if inserted:
                    inserted_events += 1
                else:
                    duplicate_events += 1

        return inserted_events, duplicate_events

    @staticmethod
    def _save_event_in_connection(
        connection: sqlite3.Connection,
        *,
        event: dict[str, Any],
        canonical_url: str | None,
        source_domain: str | None,
        dataset_date: str,
    ) -> bool:
        cursor = connection.execute("""
                INSERT OR IGNORE INTO gdelt_events (
                    event_id,
                    event_date,
                    date_added,
                    event_code,
                    base_code,
                    root_code,
                    quad_class,
                    goldstein_scale,
                    avg_tone,
                    actor1_name,
                    actor1_country,
                    actor2_name,
                    actor2_country,
                    action_location,
                    action_country,
                    latitude,
                    longitude,
                    num_mentions,
                    num_sources,
                    num_articles,
                    source_url,
                    raw_record_json,
                    dataset_date
                )
                VALUES (
                    :event_id,
                    :event_date,
                    :date_added,
                    :event_code,
                    :base_code,
                    :root_code,
                    :quad_class,
                    :goldstein_scale,
                    :avg_tone,
                    :actor1_name,
                    :actor1_country,
                    :actor2_name,
                    :actor2_country,
                    :action_location,
                    :action_country,
                    :latitude,
                    :longitude,
                    :num_mentions,
                    :num_sources,
                    :num_articles,
                    :source_url,
                    :raw_record_json,
                    :dataset_date
                )
            """, {
                **event,
                "raw_record_json": json.dumps(
                    event["raw_record"],
                    ensure_ascii=False
                ),
                "dataset_date": dataset_date
            })

        inserted = cursor.rowcount == 1

        # Only link an event that exists in the database.
        if canonical_url:
            article = connection.execute("""
                SELECT article_id
                FROM gdelt_source_articles
                WHERE canonical_url = ?
            """, (canonical_url,)).fetchone()

            if article is None:
                cursor = connection.execute("""
                    INSERT INTO gdelt_source_articles (
                        canonical_url,
                        source_domain
                    )
                    VALUES (?, ?)
                """, (canonical_url, source_domain))

                article_id = cursor.lastrowid
            else:
                article_id = article["article_id"]

            connection.execute("""
                INSERT OR IGNORE INTO gdelt_event_articles (
                    event_id,
                    article_id
                )
                VALUES (?, ?)
            """, (event["event_id"], article_id))

            connection.execute("""
                UPDATE gdelt_source_articles
                SET updated_at = CURRENT_TIMESTAMP
                WHERE article_id = ?
            """, (article_id,))

        return inserted

    def get_summary(self) -> dict[str, Any]:
        with self._connect() as connection:
            event_count = connection.execute("""
                SELECT COUNT(*) FROM gdelt_events
            """).fetchone()[0]

            article_count = connection.execute("""
                SELECT COUNT(*) FROM gdelt_source_articles
            """).fetchone()[0]

            linked_event_count = connection.execute("""
                SELECT COUNT(DISTINCT event_id)
                FROM gdelt_event_articles
            """).fetchone()[0]

            code_counts = connection.execute("""
                SELECT event_code, COUNT(*) AS total
                FROM gdelt_events
                GROUP BY event_code
                ORDER BY total DESC
            """).fetchall()

            return {
                "total_events": event_count,
                "total_source_articles": article_count,
                "events_with_source_articles": linked_event_count,
                "event_code_distribution": [
                    dict(row) for row in code_counts
                ]
            }

    def save_ingestion_run(
        self,
        result: dict[str, Any],
        *,
        status: str,
        error_message: str | None = None,
    ) -> str:
        """Persist source provenance and the bounded ingestion result."""
        run_id = str(result.get("run_id") or uuid.uuid4())
        payload = {key: value for key, value in result.items() if key != "run_id"}

        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO gdelt_ingestion_runs (
                    run_id,
                    source_type,
                    source_url,
                    export_timestamp,
                    dataset_date,
                    status,
                    fetched_at,
                    result_json,
                    error_message
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    run_id,
                    str(result.get("source_type") or "UNKNOWN"),
                    result.get("source_url"),
                    result.get("export_timestamp"),
                    result.get("dataset_date"),
                    status,
                    str(result.get("fetched_at") or ""),
                    json.dumps(payload, ensure_ascii=False),
                    error_message,
                ),
            )

        return run_id

    def get_ingestion_runs(self, limit: int = 20) -> list[dict[str, Any]]:
        limit = max(1, min(int(limit), 100))

        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT run_id, source_type, source_url, export_timestamp,
                       dataset_date, status, fetched_at, result_json,
                       error_message
                FROM gdelt_ingestion_runs
                ORDER BY fetched_at DESC, run_id DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()

        results = []
        for row in rows:
            item = dict(row)
            payload = json.loads(item.pop("result_json") or "{}")
            item.update(payload)
            results.append(item)
        return results

    def get_latest_ingestion_run(self) -> dict[str, Any] | None:
        runs = self.get_ingestion_runs(limit=1)
        return runs[0] if runs else None

    def get_events(
        self,
        limit: int = 100,
        offset: int = 0,
        event_code: str | None = None,
        action_country: str | None = None,
        classification: str | None = None,
        from_date: str | None = None,
        to_date: str | None = None,
    ) -> dict[str, Any]:
        """
        Return paginated GDELT events with optional filters.

        Dates use YYYYMMDD format, matching the stored GDELT data.
        """

        conditions = []
        parameters: list[Any] = []

        if event_code:
            conditions.append("e.event_code LIKE ?")
            parameters.append(f"{event_code}%")

        if action_country:
            conditions.append("e.action_country = ?")
            parameters.append(action_country.upper())

        if classification:
            conditions.append("c.classification = ?")
            parameters.append(classification)

        if from_date:
            conditions.append("e.event_date >= ?")
            parameters.append(from_date)

        if to_date:
            conditions.append("e.event_date <= ?")
            parameters.append(to_date)

        where_clause = (
            "WHERE " + " AND ".join(conditions)
            if conditions
            else ""
        )

        count_query = f"""
            SELECT COUNT(*)
            FROM gdelt_events e
            LEFT JOIN gdelt_event_classifications c
                ON c.event_id = e.event_id
            {where_clause}
        """

        data_query = f"""
            SELECT
                e.event_id,
                e.event_date,
                e.date_added,
                e.event_code,
                e.base_code,
                e.root_code,
                e.quad_class,
                e.goldstein_scale,
                e.avg_tone,
                e.actor1_name,
                e.actor1_country,
                e.actor2_name,
                e.actor2_country,
                e.action_location,
                e.action_country,
                e.latitude,
                e.longitude,
                e.num_mentions,
                e.num_sources,
                e.num_articles,
                e.source_url,
                e.dataset_date,
                c.category,
                c.classification,
                c.reason AS classification_reason,
                c.rule_version AS classification_rule_version
            FROM gdelt_events e
            LEFT JOIN gdelt_event_classifications c
                ON c.event_id = e.event_id
            {where_clause}
            ORDER BY e.event_date DESC, e.event_id
            LIMIT ? OFFSET ?
        """

        with self._connect() as connection:
            total = connection.execute(
                count_query,
                parameters,
            ).fetchone()[0]

            rows = connection.execute(
                data_query,
                [*parameters, limit, offset],
            ).fetchall()

        return {
            "total": total,
            "total_returned": len(rows),
            "limit": limit,
            "offset": offset,
            "events": [dict(row) for row in rows],
        }
