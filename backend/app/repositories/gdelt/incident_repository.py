
import json
import sqlite3
import uuid

from datetime import datetime, timezone
from pathlib import Path
from typing import Any


class GdeltIncidentRepository:

    def __init__(self, database_path: Path):
        self.database_path = Path(database_path)
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize_database()

    def _connect(self):
        connection = sqlite3.connect(self.database_path)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    def _initialize_database(self):
        with self._connect() as connection:

            connection.execute("""
                CREATE TABLE IF NOT EXISTS supply_chain_incidents (
                    incident_id TEXT PRIMARY KEY,
                    incident_type TEXT NOT NULL,
                    title TEXT NOT NULL,
                    description TEXT,
                    event_country TEXT,
                    event_location TEXT,
                    event_start_date TEXT,
                    event_end_date TEXT,
                    affected_entities_json TEXT NOT NULL DEFAULT '[]',
                    commodities_json TEXT NOT NULL DEFAULT '[]',
                    operational_impact TEXT,
                    evidence_status TEXT NOT NULL,
                    extraction_method TEXT NOT NULL,
                    extraction_version TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
            """)

            connection.execute("""
                CREATE TABLE IF NOT EXISTS supply_chain_incident_articles (
                    incident_id TEXT NOT NULL,
                    article_id INTEGER NOT NULL,
                    relationship_type TEXT NOT NULL DEFAULT 'SOURCE',
                    linked_at TEXT NOT NULL,

                    PRIMARY KEY (incident_id, article_id),

                    FOREIGN KEY (incident_id)
                        REFERENCES supply_chain_incidents(incident_id),

                    FOREIGN KEY (article_id)
                        REFERENCES gdelt_source_articles(article_id)
                )
            """)

            connection.execute("""
                CREATE TABLE IF NOT EXISTS supply_chain_incident_evidence (
                    evidence_id TEXT PRIMARY KEY,
                    incident_id TEXT NOT NULL,
                    article_id INTEGER NOT NULL,
                    evidence_type TEXT NOT NULL,
                    evidence_text TEXT NOT NULL,
                    start_offset INTEGER,
                    end_offset INTEGER,
                    created_at TEXT NOT NULL,

                    FOREIGN KEY (incident_id)
                        REFERENCES supply_chain_incidents(incident_id),

                    FOREIGN KEY (article_id)
                        REFERENCES gdelt_source_articles(article_id)
                )
            """)

            connection.execute("""
                CREATE INDEX IF NOT EXISTS
                idx_supply_chain_incidents_type
                ON supply_chain_incidents(incident_type)
            """)

            connection.execute("""
                CREATE INDEX IF NOT EXISTS
                idx_supply_chain_incidents_country
                ON supply_chain_incidents(event_country)
            """)

            connection.execute("""
                CREATE INDEX IF NOT EXISTS
                idx_incident_articles_article
                ON supply_chain_incident_articles(article_id)
            """)

            connection.execute("""
                CREATE INDEX IF NOT EXISTS
                idx_incident_evidence_incident
                ON supply_chain_incident_evidence(incident_id)
            """)

            connection.execute("""
                CREATE TABLE IF NOT EXISTS supply_chain_incident_extraction_runs (
                    run_id TEXT PRIMARY KEY,
                    article_id INTEGER NOT NULL,
                    content_hash TEXT NOT NULL,
                    pipeline_version TEXT NOT NULL,
                    quality_version TEXT NOT NULL,
                    extraction_version TEXT NOT NULL,
                    quality_status TEXT,
                    status TEXT NOT NULL,
                    incident_count INTEGER NOT NULL DEFAULT 0,
                    result_json TEXT NOT NULL,
                    error_message TEXT,
                    started_at TEXT NOT NULL,
                    completed_at TEXT NOT NULL,

                    FOREIGN KEY (article_id)
                        REFERENCES gdelt_source_articles(article_id),

                    UNIQUE (
                        article_id,
                        content_hash,
                        pipeline_version,
                        quality_version,
                        extraction_version
                    )
                )
            """)

            connection.execute("""
                CREATE INDEX IF NOT EXISTS
                idx_incident_extraction_runs_article
                ON supply_chain_incident_extraction_runs(article_id)
            """)

            connection.execute("""
                CREATE INDEX IF NOT EXISTS
                idx_incident_extraction_runs_status
                ON supply_chain_incident_extraction_runs(status)
            """)

    def save_incident(
        self,
        incident: dict[str, Any],
        article_id: int,
    ) -> str:

        incident_id = incident.get("incident_id") or str(uuid.uuid4())
        now = datetime.now(timezone.utc).isoformat()

        with self._connect() as connection:

            article = connection.execute(
                """
                SELECT article_id
                FROM gdelt_source_articles
                WHERE article_id = ?
                """,
                (article_id,),
            ).fetchone()

            if article is None:
                raise ValueError(
                    f"Source article {article_id} does not exist."
                )

            connection.execute(
                """
                INSERT INTO supply_chain_incidents (
                    incident_id,
                    incident_type,
                    title,
                    description,
                    event_country,
                    event_location,
                    event_start_date,
                    event_end_date,
                    affected_entities_json,
                    commodities_json,
                    operational_impact,
                    evidence_status,
                    extraction_method,
                    extraction_version,
                    created_at,
                    updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    incident_id,
                    incident["incident_type"],
                    incident["title"],
                    incident.get("description"),
                    incident.get("event_country"),
                    incident.get("event_location"),
                    incident.get("event_start_date"),
                    incident.get("event_end_date"),
                    json.dumps(
                        incident.get("affected_entities", []),
                        ensure_ascii=False,
                    ),
                    json.dumps(
                        incident.get("commodities", []),
                        ensure_ascii=False,
                    ),
                    incident.get("operational_impact"),
                    incident.get("evidence_status", "REPORTED"),
                    incident.get("extraction_method", "RULE_BASED"),
                    incident["extraction_version"],
                    now,
                    now,
                ),
            )

            connection.execute(
                """
                INSERT INTO supply_chain_incident_articles (
                    incident_id,
                    article_id,
                    relationship_type,
                    linked_at
                )
                VALUES (?, ?, ?, ?)
                """,
                (
                    incident_id,
                    article_id,
                    "SOURCE",
                    now,
                ),
            )

            for evidence in incident.get("evidence", []):

                evidence_text = evidence["evidence_text"]

                start_offset = evidence.get("start_offset")
                end_offset = evidence.get("end_offset")

                if (
                    start_offset is not None
                    and end_offset is not None
                    and (
                        start_offset < 0
                        or end_offset < start_offset
                    )
                ):
                    raise ValueError("Invalid evidence offsets.")

                if (
                    start_offset is not None
                    and end_offset is not None
                    and end_offset - start_offset != len(evidence_text)
                ):
                    raise ValueError(
                        "Evidence offsets do not match evidence text length."
                    )

                connection.execute(
                    """
                    INSERT INTO supply_chain_incident_evidence (
                        evidence_id,
                        incident_id,
                        article_id,
                        evidence_type,
                        evidence_text,
                        start_offset,
                        end_offset,
                        created_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        str(uuid.uuid4()),
                        incident_id,
                        article_id,
                        evidence["evidence_type"],
                        evidence_text,
                        start_offset,
                        end_offset,
                        now,
                    ),
                )

        return incident_id

    def link_article(
        self,
        incident_id: str,
        article_id: int,
        relationship_type: str = "CORROBORATING",
    ):
        now = datetime.now(timezone.utc).isoformat()

        with self._connect() as connection:
            connection.execute(
                """
                INSERT OR IGNORE INTO supply_chain_incident_articles (
                    incident_id,
                    article_id,
                    relationship_type,
                    linked_at
                )
                VALUES (?, ?, ?, ?)
                """,
                (
                    incident_id,
                    article_id,
                    relationship_type,
                    now,
                ),
            )

    def get_incident(self, incident_id: str):
        with self._connect() as connection:

            incident = connection.execute(
                """
                SELECT *
                FROM supply_chain_incidents
                WHERE incident_id = ?
                """,
                (incident_id,),
            ).fetchone()

            if incident is None:
                return None

            result = dict(incident)

            result["affected_entities"] = json.loads(
                result.pop("affected_entities_json")
            )

            result["commodities"] = json.loads(
                result.pop("commodities_json")
            )

            articles = connection.execute(
                """
                SELECT article_id, relationship_type, linked_at
                FROM supply_chain_incident_articles
                WHERE incident_id = ?
                ORDER BY linked_at
                """,
                (incident_id,),
            ).fetchall()

            evidence = connection.execute(
                """
                SELECT *
                FROM supply_chain_incident_evidence
                WHERE incident_id = ?
                ORDER BY created_at
                """,
                (incident_id,),
            ).fetchall()

            result["source_articles"] = [
                dict(row) for row in articles
            ]

            result["evidence"] = [
                dict(row) for row in evidence
            ]

            result["impact_assessments"] = (
                self._get_impact_assessments(
                    connection,
                    articles,
                    result,
                )
            )

            return result

    @staticmethod
    def _get_impact_assessments(
        connection: sqlite3.Connection,
        source_articles: list[sqlite3.Row],
        incident: dict[str, Any],
    ) -> list[dict[str, Any]]:
        """Return the latest persisted impact decision for this incident.

        Impact assessment is calculated during the extraction run and stored
        in its result JSON so that confirmed incidents can be audited against
        the content-quality gate, outcome, reason codes, and source excerpts
        that allowed or prevented persistence. The incident table itself keeps
        the operational record; this projection joins the two for the detail
        drawer without treating an assessment as a risk score.
        """
        article_ids = [row["article_id"] for row in source_articles]
        if not article_ids:
            return []

        placeholders = ", ".join("?" for _ in article_ids)
        rows = connection.execute(
            f"""
            SELECT
                run_id,
                article_id,
                quality_status,
                status,
                completed_at,
                result_json
            FROM supply_chain_incident_extraction_runs
            WHERE article_id IN ({placeholders})
            ORDER BY completed_at DESC
            """,
            article_ids,
        ).fetchall()

        # One current run per source article is enough for the detail view;
        # extraction history remains available from /incidents/runs.
        latest_by_article: dict[int, sqlite3.Row] = {}
        for row in rows:
            latest_by_article.setdefault(row["article_id"], row)

        assessments: list[dict[str, Any]] = []
        for row in latest_by_article.values():
            try:
                payload = json.loads(row["result_json"])
            except (TypeError, json.JSONDecodeError):
                continue

            for item in payload.get("impact_assessments", []) or []:
                if not isinstance(item, dict):
                    continue

                extracted = item.get("incident")
                extracted = extracted if isinstance(extracted, dict) else {}
                extracted_type = (
                    extracted.get("incident_type")
                    or item.get("incident_type")
                )
                extracted_title = (
                    extracted.get("title")
                    or item.get("incident_title")
                )

                if (
                    extracted_type != incident.get("incident_type")
                    or extracted_title != incident.get("title")
                ):
                    continue

                assessment = item.get("assessment")
                if not isinstance(assessment, dict):
                    continue

                assessments.append({
                    "article_id": row["article_id"],
                    "run_id": row["run_id"],
                    "pipeline_status": row["status"],
                    "quality_status": row["quality_status"],
                    "completed_at": row["completed_at"],
                    "assessment_version": assessment.get(
                        "assessment_version"
                    ),
                    "assessment_status": assessment.get(
                        "assessment_status"
                    ),
                    "overall_outcome": assessment.get("overall_outcome"),
                    "qualifies_as_incident": assessment.get(
                        "qualifies_as_incident",
                        False,
                    ),
                    "impact_categories": assessment.get(
                        "impact_categories",
                        [],
                    ),
                    "confidence": assessment.get("confidence"),
                    "reason_codes": assessment.get("reason_codes", []),
                    "evidence": assessment.get("evidence", []),
                    "limitations": assessment.get("limitations", []),
                    "review_required": assessment.get(
                        "review_required",
                        False,
                    ),
                })

        return assessments

    def get_incidents(
        self,
        limit: int = 50,
        offset: int = 0,
        incident_type: str | None = None,
        event_country: str | None = None,
    ):

        if not 1 <= limit <= 500:
            raise ValueError("Limit must be between 1 and 500.")

        if offset < 0:
            raise ValueError("Offset cannot be negative.")

        conditions = []
        parameters = []

        if incident_type:
            conditions.append("incident_type = ?")
            parameters.append(incident_type)

        if event_country:
            conditions.append("event_country = ?")
            parameters.append(event_country.upper())

        where_clause = (
            "WHERE " + " AND ".join(conditions)
            if conditions
            else ""
        )

        with self._connect() as connection:

            total = connection.execute(
                f"""
                SELECT COUNT(*)
                FROM supply_chain_incidents
                {where_clause}
                """,
                parameters,
            ).fetchone()[0]

            rows = connection.execute(
                f"""
                SELECT *
                FROM supply_chain_incidents
                {where_clause}
                ORDER BY created_at DESC
                LIMIT ? OFFSET ?
                """,
                [*parameters, limit, offset],
            ).fetchall()

            incidents = []

            for row in rows:
                item = dict(row)

                item["affected_entities"] = json.loads(
                    item.pop("affected_entities_json")
                )

                item["commodities"] = json.loads(
                    item.pop("commodities_json")
                )

                incidents.append(item)

            return {
                "total": total,
                "limit": limit,
                "offset": offset,
                "incidents": incidents,
            }

    def get_summary(self):
        with self._connect() as connection:

            total = connection.execute(
                "SELECT COUNT(*) FROM supply_chain_incidents"
            ).fetchone()[0]

            article_links = connection.execute(
                "SELECT COUNT(*) FROM supply_chain_incident_articles"
            ).fetchone()[0]

            evidence_count = connection.execute(
                "SELECT COUNT(*) FROM supply_chain_incident_evidence"
            ).fetchone()[0]

            by_type = connection.execute(
                """
                SELECT incident_type, COUNT(*) AS total
                FROM supply_chain_incidents
                GROUP BY incident_type
                ORDER BY total DESC
                """
            ).fetchall()

            return {
                "total_incidents": total,
                "article_links": article_links,
                "evidence_records": evidence_count,
                "by_type": {
                    row["incident_type"]: row["total"]
                    for row in by_type
                },
            }

    def get_extraction_run(
        self,
        article_id: int,
        content_hash: str,
        pipeline_version: str,
        quality_version: str,
        extraction_version: str,
    ) -> dict[str, Any] | None:

        with self._connect() as connection:
            row = connection.execute("""
                SELECT result_json
                FROM supply_chain_incident_extraction_runs
                WHERE article_id = ?
                  AND content_hash = ?
                  AND pipeline_version = ?
                  AND quality_version = ?
                  AND extraction_version = ?
            """, (
                article_id,
                content_hash,
                pipeline_version,
                quality_version,
                extraction_version,
            )).fetchone()

        if row is None:
            return None

        return json.loads(row["result_json"])

    @staticmethod
    def _validate_incident_evidence(
        incident: dict[str, Any],
        article_text: str,
    ) -> None:
        if not isinstance(article_text, str) or not article_text:
            raise ValueError("Original article text is required.")

        evidence_items = incident.get("evidence", [])

        if not isinstance(evidence_items, list):
            raise ValueError("Incident evidence must be a list.")

        for evidence in evidence_items:
            if not isinstance(evidence, dict):
                raise ValueError("Invalid incident evidence record.")

            evidence_text = evidence.get("evidence_text")
            start = evidence.get("start_offset")
            end = evidence.get("end_offset")

            if not isinstance(evidence_text, str) or not evidence_text.strip():
                raise ValueError("Evidence text is missing or invalid.")

            if (
                not isinstance(start, int)
                or isinstance(start, bool)
                or not isinstance(end, int)
                or isinstance(end, bool)
            ):
                raise ValueError("Evidence offsets must be integers.")

            if start < 0 or end <= start or end > len(article_text):
                raise ValueError(
                    "Evidence offsets are outside article boundaries.")

            if article_text[start:end] != evidence_text:
                raise ValueError(
                    "Evidence text does not match the original article."
                )

    def _save_incident_in_transaction(
        self,
        connection: sqlite3.Connection,
        incident: dict[str, Any],
        article_id: int,
        now: str,
    ) -> str:

        incident_id = str(uuid.uuid4())

        connection.execute("""
            INSERT INTO supply_chain_incidents (
                incident_id,
                incident_type,
                title,
                description,
                event_country,
                event_location,
                event_start_date,
                event_end_date,
                affected_entities_json,
                commodities_json,
                operational_impact,
                evidence_status,
                extraction_method,
                extraction_version,
                created_at,
                updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            incident_id,
            incident["incident_type"],
            incident["title"],
            incident.get("description"),
            incident.get("event_country"),
            incident.get("event_location"),
            incident.get("event_start_date"),
            incident.get("event_end_date"),
            json.dumps(
                incident.get("affected_entities", []),
                ensure_ascii=False,
            ),
            json.dumps(
                incident.get("commodities", []),
                ensure_ascii=False,
            ),
            incident.get("operational_impact"),
            incident.get("evidence_status", "REPORTED"),
            incident.get("extraction_method", "RULE_BASED"),
            incident["extraction_version"],
            now,
            now,
        ))

        connection.execute("""
            INSERT INTO supply_chain_incident_articles (
                incident_id,
                article_id,
                relationship_type,
                linked_at
            )
            VALUES (?, ?, ?, ?)
        """, (
            incident_id,
            article_id,
            "SOURCE",
            now,
        ))

        for evidence in incident.get("evidence", []):
            evidence_text = evidence["evidence_text"]
            start_offset = evidence.get("start_offset")
            end_offset = evidence.get("end_offset")

            if (
                start_offset is not None
                and end_offset is not None
                and (
                    start_offset < 0
                    or end_offset < start_offset
                )
            ):
                raise ValueError("Invalid evidence offsets.")

            if (
                start_offset is not None
                and end_offset is not None
                and end_offset - start_offset != len(evidence_text)
            ):
                raise ValueError(
                    "Evidence offsets do not match evidence text length."
                )

            connection.execute("""
                INSERT INTO supply_chain_incident_evidence (
                    evidence_id,
                    incident_id,
                    article_id,
                    evidence_type,
                    evidence_text,
                    start_offset,
                    end_offset,
                    created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                str(uuid.uuid4()),
                incident_id,
                article_id,
                evidence["evidence_type"],
                evidence_text,
                start_offset,
                end_offset,
                now,
            ))

        return incident_id

    def save_extraction_run(
        self,
        article_id: int,
        content_hash: str,
        pipeline_version: str,
        quality_version: str,
        extraction_version: str,
        quality_status: str | None,
        result: dict[str, Any],
        incidents: list[dict[str, Any]],
        article_text: str,
    ) -> dict[str, Any]:

        now = datetime.now(timezone.utc).isoformat()

        # BEGIN IMMEDIATE serializes writers. A second worker must
        # wait and then observe the first worker's completed run.
        with self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")

            existing = connection.execute("""
                SELECT result_json
                FROM supply_chain_incident_extraction_runs
                WHERE article_id = ?
                  AND content_hash = ?
                  AND pipeline_version = ?
                  AND quality_version = ?
                  AND extraction_version = ?
            """, (
                article_id,
                content_hash,
                pipeline_version,
                quality_version,
                extraction_version,
            )).fetchone()

            if existing is not None:
                connection.rollback()
                return json.loads(existing["result_json"])

            article = connection.execute("""
                SELECT article_id
                FROM gdelt_source_articles
                WHERE article_id = ?
            """, (article_id,)).fetchone()

            if article is None:
                raise ValueError(
                    f"Source article {article_id} does not exist."
                )

            saved_incidents = []

            for incident in incidents:
                self._validate_incident_evidence(
                    incident,
                    article_text,
                )

                incident_id = self._save_incident_in_transaction(
                    connection,
                    incident,
                    article_id,
                    now,
                )

                saved_incidents.append({
                    "incident_id": incident_id,
                    "incident_type": incident["incident_type"],
                    "title": incident["title"],
                    "evidence": incident.get("evidence", []),
                })

            completed_result = {
                **result,
                "run_id": str(uuid.uuid4()),
                "article_id": article_id,
                "content_hash": content_hash,
                "pipeline_version": pipeline_version,
                "quality_version": quality_version,
                "extraction_version": extraction_version,
                "quality_status": quality_status,
                "incident_count": len(saved_incidents),
                "incidents": saved_incidents,
                "completed_at": now,
                "reused": False,
            }

            connection.execute("""
                INSERT INTO supply_chain_incident_extraction_runs (
                    run_id,
                    article_id,
                    content_hash,
                    pipeline_version,
                    quality_version,
                    extraction_version,
                    quality_status,
                    status,
                    incident_count,
                    result_json,
                    started_at,
                    completed_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                completed_result["run_id"],
                article_id,
                content_hash,
                pipeline_version,
                quality_version,
                extraction_version,
                quality_status,
                completed_result["status"],
                len(saved_incidents),
                json.dumps(completed_result, ensure_ascii=False),
                now,
                now,
            ))

        return completed_result

    def get_extraction_runs(
        self,
        article_id: int | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> dict[str, Any]:

        if not 1 <= limit <= 500:
            raise ValueError("Limit must be between 1 and 500.")

        if offset < 0:
            raise ValueError("Offset cannot be negative.")

        conditions = []
        parameters = []

        if article_id is not None:
            conditions.append("article_id = ?")
            parameters.append(article_id)

        where_clause = (
            "WHERE " + " AND ".join(conditions)
            if conditions
            else ""
        )

        with self._connect() as connection:
            total = connection.execute(
                f"""
                SELECT COUNT(*)
                FROM supply_chain_incident_extraction_runs
                {where_clause}
                """,
                parameters,
            ).fetchone()[0]

            rows = connection.execute(
                f"""
                SELECT
                    run_id,
                    article_id,
                    content_hash,
                    pipeline_version,
                    quality_version,
                    extraction_version,
                    quality_status,
                    status,
                    incident_count,
                    error_message,
                    started_at,
                    completed_at
                FROM supply_chain_incident_extraction_runs
                {where_clause}
                ORDER BY completed_at DESC
                LIMIT ? OFFSET ?
                """,
                [*parameters, limit, offset],
            ).fetchall()

        return {
            "total": total,
            "limit": limit,
            "offset": offset,
            "runs": [dict(row) for row in rows],
        }
