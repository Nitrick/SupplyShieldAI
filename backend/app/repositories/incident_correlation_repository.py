import json
import sqlite3
import uuid

from datetime import datetime, timezone
from pathlib import Path
from typing import Any


# Contract version: increment when matching semantics change.
MATCHING_RULE_VERSION = "INCIDENT-ENTITY-MATCH-1.0"
ASSESSMENT_VERSION = "OPERATIONAL-RISK-ASSESSMENT-1.0"

ENTITY_TYPES = {
    "SUPPLIER",
    "PRODUCT",
    "LOCATION",
    "SHIPMENT",
}

MATCH_TYPES = {
    "EXACT_ENTITY",
    "COMMODITY_COUNTRY",
    "EXACT_LOCATION",
    "SUPPLIER_COUNTRY",
    "ROUTE_OR_PORT",
}

MATCH_STRENGTHS = {"STRONG", "MODERATE", "WEAK"}

INCIDENT_STATUSES = {
    "CONFIRMED",
    "POTENTIAL",
    "EVENT_ONLY",
}

CORRELATION_STATUSES = {
    "MATCHED",
    "UNMATCHED",
    "REVIEW_REQUIRED",
}

EXPOSURE_LEVELS = {"UNASSESSED", "NONE", "LOW", "MEDIUM", "HIGH"}

RISK_SEVERITIES = {"UNASSESSED", "LOW", "MEDIUM", "HIGH", "CRITICAL"}

ASSESSMENT_STATUSES = {
    "ASSESSED",
    "PENDING",
    "REVIEW_REQUIRED",
    "EVIDENCE_COLLECTED",
    "NO_OPERATIONAL_LINKS",
}

EVIDENCE_SOURCES = {
    "GDELT",
    "INVENTORY",
    "SHIPMENT",
    "SUPPLIER",
    "PRODUCTION",
    "OPERATIONAL",
}


class IncidentCorrelationRepository:

    def __init__(self, database_path: Path):
        self.database_path = Path(database_path)
        self.database_path.parent.mkdir(
            parents=True,
            exist_ok=True,
        )
        self._initialize_database()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.database_path)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    @staticmethod
    def _now() -> str:
        return datetime.now(timezone.utc).isoformat()

    @staticmethod
    def _validate(value: str, allowed: set[str], field: str) -> None:
        if value not in allowed:
            raise ValueError(
                f"Invalid {field}: {value!r}. "
                f"Allowed values: {sorted(allowed)}"
            )

    @staticmethod
    def _json(value: Any) -> str:
        return json.dumps(
            value,
            ensure_ascii=False,
            sort_keys=True,
        )

    @staticmethod
    def _stable_id(namespace: str, value: str) -> str:
        return str(
            uuid.uuid5(uuid.NAMESPACE_URL, f"{namespace}:{value}")
        )

    def _initialize_database(self) -> None:
        with self._connect() as connection:
            connection.executescript("""
                CREATE TABLE IF NOT EXISTS incident_entity_correlations (
                    correlation_id TEXT PRIMARY KEY,
                    incident_id TEXT NOT NULL,
                    entity_type TEXT NOT NULL,
                    entity_id TEXT NOT NULL,
                    match_type TEXT NOT NULL,
                    match_strength TEXT NOT NULL,
                    matched_attributes_json TEXT NOT NULL DEFAULT '{}',
                    matching_rule_version TEXT NOT NULL,
                    created_at TEXT NOT NULL,

                    UNIQUE (
                        incident_id,
                        entity_type,
                        entity_id,
                        matching_rule_version
                    ),

                    FOREIGN KEY (incident_id)
                        REFERENCES supply_chain_incidents(incident_id)
                );

                CREATE INDEX IF NOT EXISTS
                    idx_incident_entity_correlations_incident
                ON incident_entity_correlations(incident_id);

                CREATE INDEX IF NOT EXISTS
                    idx_incident_entity_correlations_entity
                ON incident_entity_correlations(entity_type, entity_id);


                CREATE TABLE IF NOT EXISTS operational_risk_assessments (
                    assessment_id TEXT PRIMARY KEY,
                    incident_id TEXT NOT NULL,
                    correlation_id TEXT,
                    entity_type TEXT NOT NULL,
                    entity_id TEXT NOT NULL,
                    incident_status TEXT NOT NULL,
                    correlation_status TEXT NOT NULL,
                    assessment_status TEXT NOT NULL DEFAULT 'ASSESSED',
                    exposure_level TEXT NOT NULL,
                    risk_severity TEXT NOT NULL,
                    assessment_version TEXT NOT NULL,
                    assessment_reason TEXT NOT NULL,
                    assessed_at TEXT NOT NULL,

                    UNIQUE (
                        incident_id,
                        entity_type,
                        entity_id,
                        assessment_version
                    ),

                    FOREIGN KEY (incident_id)
                        REFERENCES supply_chain_incidents(incident_id),

                    FOREIGN KEY (correlation_id)
                        REFERENCES incident_entity_correlations(correlation_id)
                );

                CREATE INDEX IF NOT EXISTS
                    idx_operational_risk_assessments_incident
                ON operational_risk_assessments(incident_id);

                CREATE INDEX IF NOT EXISTS
                    idx_operational_risk_assessments_entity
                ON operational_risk_assessments(entity_type, entity_id);

                CREATE INDEX IF NOT EXISTS
                    idx_operational_risk_assessments_severity
                ON operational_risk_assessments(risk_severity);


                CREATE TABLE IF NOT EXISTS risk_assessment_evidence (
                    evidence_id TEXT PRIMARY KEY,
                    assessment_id TEXT NOT NULL,
                    evidence_source TEXT NOT NULL,
                    source_reference_id TEXT NOT NULL,
                    evidence_type TEXT NOT NULL,
                    evidence_details_json TEXT NOT NULL DEFAULT '{}',
                    created_at TEXT NOT NULL,

                    UNIQUE (
                        assessment_id,
                        evidence_source,
                        source_reference_id,
                        evidence_type
                    ),

                    FOREIGN KEY (assessment_id)
                        REFERENCES operational_risk_assessments(assessment_id)
                        ON DELETE CASCADE
                );

                CREATE INDEX IF NOT EXISTS
                    idx_risk_assessment_evidence_assessment
                ON risk_assessment_evidence(assessment_id);
            """)

            # Idempotent migration for databases created before assessment_status.
            assessment_columns = {
                row["name"]
                for row in connection.execute(
                    "PRAGMA table_info(operational_risk_assessments)"
                ).fetchall()
            }
            if "assessment_status" not in assessment_columns:
                connection.execute("""
                    ALTER TABLE operational_risk_assessments
                    ADD COLUMN assessment_status TEXT NOT NULL DEFAULT 'ASSESSED'
                """)

    def save_correlation(
        self,
        *,
        incident_id: str,
        entity_type: str,
        entity_id: str,
        match_type: str,
        match_strength: str,
        matched_attributes: dict[str, Any] | None = None,
        matching_rule_version: str = MATCHING_RULE_VERSION,
    ) -> str:
        self._validate(entity_type, ENTITY_TYPES, "entity_type")
        self._validate(match_type, MATCH_TYPES, "match_type")
        self._validate(match_strength, MATCH_STRENGTHS, "match_strength")

        if not isinstance(matching_rule_version, str) or not matching_rule_version.strip():
            raise ValueError("matching_rule_version is required.")

        if not incident_id or not entity_id:
            raise ValueError("incident_id and entity_id are required.")

        attributes_json = self._json(matched_attributes or {})

        correlation_key = (
            f"{incident_id}|{entity_type}|{entity_id}|"
            f"{matching_rule_version}"
        )

        correlation_id = self._stable_id(
            "incident-correlation",
            correlation_key,
        )

        with self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")

            connection.execute("""
                INSERT OR IGNORE INTO incident_entity_correlations (
                    correlation_id,
                    incident_id,
                    entity_type,
                    entity_id,
                    match_type,
                    match_strength,
                    matched_attributes_json,
                    matching_rule_version,
                    created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                correlation_id,
                incident_id,
                entity_type,
                entity_id,
                match_type,
                match_strength,
                attributes_json,
                matching_rule_version,
                self._now(),
            ))

            existing = connection.execute("""
                SELECT correlation_id
                FROM incident_entity_correlations
                WHERE incident_id = ?
                  AND entity_type = ?
                  AND entity_id = ?
                  AND matching_rule_version = ?
            """, (
                incident_id,
                entity_type,
                entity_id,
                matching_rule_version,
            )).fetchone()

            if existing is None:
                raise RuntimeError("Correlation persistence failed.")

            return existing["correlation_id"]

    def get_correlation(
        self,
        correlation_id: str,
    ) -> dict[str, Any] | None:
        with self._connect() as connection:
            row = connection.execute("""
                SELECT *
                FROM incident_entity_correlations
                WHERE correlation_id = ?
            """, (correlation_id,)).fetchone()

            if row is None:
                return None

            result = dict(row)
            result["matched_attributes"] = json.loads(
                result.pop("matched_attributes_json")
            )
            return result

    def list_correlations(
        self,
        *,
        incident_id: str | None = None,
        entity_type: str | None = None,
        entity_id: str | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[dict[str, Any]]:
        if entity_type is not None:
            self._validate(entity_type, ENTITY_TYPES, "entity_type")

        limit = max(1, min(int(limit), 500))
        offset = max(0, int(offset))

        conditions = []
        parameters: list[Any] = []

        for column, value in (
            ("incident_id", incident_id),
            ("entity_type", entity_type),
            ("entity_id", entity_id),
        ):
            if value is not None:
                conditions.append(f"{column} = ?")
                parameters.append(value)

        where = (
            "WHERE " + " AND ".join(conditions)
            if conditions else ""
        )

        parameters.extend([limit, offset])

        with self._connect() as connection:
            rows = connection.execute(f"""
                SELECT *
                FROM incident_entity_correlations
                {where}
                ORDER BY created_at DESC, correlation_id
                LIMIT ? OFFSET ?
            """, parameters).fetchall()

            results = []
            for row in rows:
                item = dict(row)
                item["matched_attributes"] = json.loads(
                    item.pop("matched_attributes_json")
                )
                results.append(item)

            return results

    def save_assessment(
        self,
        *,
        incident_id: str,
        entity_type: str,
        entity_id: str,
        incident_status: str,
        correlation_status: str,
        exposure_level: str,
        risk_severity: str,
        assessment_reason: str,
        assessment_status: str = "ASSESSED",
        correlation_id: str | None = None,
        evidence: list[dict[str, Any]] | None = None,
        assessment_version: str = ASSESSMENT_VERSION,
    ) -> str:
        self._validate(entity_type, ENTITY_TYPES, "entity_type")
        self._validate(
            incident_status,
            INCIDENT_STATUSES,
            "incident_status",
        )
        self._validate(
            correlation_status,
            CORRELATION_STATUSES,
            "correlation_status",
        )
        self._validate(exposure_level, EXPOSURE_LEVELS, "exposure_level")
        self._validate(risk_severity, RISK_SEVERITIES, "risk_severity")
        self._validate(assessment_status, ASSESSMENT_STATUSES, "assessment_status")

        if not isinstance(assessment_version, str) or not assessment_version.strip():
            raise ValueError("assessment_version is required.")

        if not incident_id or not entity_id:
            raise ValueError("incident_id and entity_id are required.")

        if not assessment_reason:
            raise ValueError("assessment_reason is required.")

        evidence_items = evidence or []

        # Validate all evidence before opening the write transaction.
        for item in evidence_items:
            self._validate(
                item.get("evidence_source"),
                EVIDENCE_SOURCES,
                "evidence_source",
            )
            if not item.get("source_reference_id"):
                raise ValueError("Evidence source_reference_id is required.")
            if not item.get("evidence_type"):
                raise ValueError("Evidence evidence_type is required.")

            self._json(item.get("evidence_details", {}))

        assessment_key = (
            f"{incident_id}|{entity_type}|{entity_id}|{assessment_version}"
        )

        assessment_id = self._stable_id(
            "operational-risk-assessment",
            assessment_key,
        )

        now = self._now()

        with self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")

            # A supplied correlation must belong to this exact incident/entity pair.
            if correlation_id is not None:
                correlation = connection.execute("""
                    SELECT incident_id, entity_type, entity_id
                    FROM incident_entity_correlations
                    WHERE correlation_id = ?
                """, (correlation_id,)).fetchone()

                if correlation is None:
                    raise ValueError("correlation_id does not reference an existing correlation.")
                if (
                    correlation["incident_id"] != incident_id
                    or correlation["entity_type"] != entity_type
                    or correlation["entity_id"] != entity_id
                ):
                    raise ValueError(
                        "correlation_id must belong to the same incident, entity type, and entity ID."
                    )

            connection.execute("""
                INSERT INTO operational_risk_assessments (
                    assessment_id,
                    incident_id,
                    correlation_id,
                    entity_type,
                    entity_id,
                    incident_status,
                    correlation_status,
                    assessment_status,
                    exposure_level,
                    risk_severity,
                    assessment_version,
                    assessment_reason,
                    assessed_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)

                ON CONFLICT (
                    incident_id,
                    entity_type,
                    entity_id,
                    assessment_version
                )
                DO UPDATE SET
                    correlation_id = excluded.correlation_id,
                    incident_status = excluded.incident_status,
                    correlation_status = excluded.correlation_status,
                    assessment_status = excluded.assessment_status,
                    exposure_level = excluded.exposure_level,
                    risk_severity = excluded.risk_severity,
                    assessment_reason = excluded.assessment_reason,
                    assessed_at = excluded.assessed_at
            """, (
                assessment_id,
                incident_id,
                correlation_id,
                entity_type,
                entity_id,
                incident_status,
                correlation_status,
                assessment_status,
                exposure_level,
                risk_severity,
                assessment_version,
                assessment_reason,
                now,
            ))

            # Evidence is replaced atomically with the assessment version.
            connection.execute("""
                DELETE FROM risk_assessment_evidence
                WHERE assessment_id = ?
            """, (assessment_id,))

            for item in evidence_items:
                evidence_key = (
                    f"{assessment_id}|{item['evidence_source']}|"
                    f"{item['source_reference_id']}|{item['evidence_type']}"
                )

                evidence_id = self._stable_id(
                    "risk-assessment-evidence",
                    evidence_key,
                )

                connection.execute("""
                    INSERT INTO risk_assessment_evidence (
                        evidence_id,
                        assessment_id,
                        evidence_source,
                        source_reference_id,
                        evidence_type,
                        evidence_details_json,
                        created_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                """, (
                    evidence_id,
                    assessment_id,
                    item["evidence_source"],
                    item["source_reference_id"],
                    item["evidence_type"],
                    self._json(item.get("evidence_details", {})),
                    now,
                ))

        return assessment_id

    def get_assessment(
        self,
        assessment_id: str,
    ) -> dict[str, Any] | None:
        with self._connect() as connection:
            row = connection.execute("""
                SELECT *
                FROM operational_risk_assessments
                WHERE assessment_id = ?
            """, (assessment_id,)).fetchone()

            if row is None:
                return None

            result = dict(row)

            correlation_id = result.get("correlation_id")
            if correlation_id:
                correlation_row = connection.execute("""
                    SELECT correlation_id,
                           incident_id,
                           entity_type,
                           entity_id,
                           match_type,
                           match_strength,
                           matching_rule_version,
                           matched_attributes_json,
                           created_at
                    FROM incident_entity_correlations
                    WHERE correlation_id = ?
                """, (correlation_id,)).fetchone()

                if correlation_row is not None:
                    correlation = dict(correlation_row)
                    correlation["matched_attributes"] = json.loads(
                        correlation.pop("matched_attributes_json")
                    )
                    result["correlation"] = correlation
                else:
                    result["correlation"] = None
            else:
                result["correlation"] = None

            evidence_rows = connection.execute("""
                SELECT *
                FROM risk_assessment_evidence
                WHERE assessment_id = ?
                ORDER BY created_at, evidence_id
            """, (assessment_id,)).fetchall()

            result["evidence"] = []

            for evidence_row in evidence_rows:
                item = dict(evidence_row)
                item["evidence_details"] = json.loads(
                    item.pop("evidence_details_json")
                )
                result["evidence"].append(item)

            return result

    def list_assessments(
        self,
        *,
        incident_id: str | None = None,
        entity_type: str | None = None,
        entity_id: str | None = None,
        risk_severity: str | None = None,
        assessment_status: str | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[dict[str, Any]]:
        if entity_type is not None:
            self._validate(entity_type, ENTITY_TYPES, "entity_type")

        if risk_severity is not None:
            self._validate(risk_severity, RISK_SEVERITIES, "risk_severity")

        if assessment_status is not None:
            self._validate(assessment_status, ASSESSMENT_STATUSES, "assessment_status")

        limit = max(1, min(int(limit), 500))
        offset = max(0, int(offset))

        conditions = []
        parameters: list[Any] = []

        for column, value in (
            ("incident_id", incident_id),
            ("entity_type", entity_type),
            ("entity_id", entity_id),
            ("risk_severity", risk_severity),
            ("assessment_status", assessment_status),
        ):
            if value is not None:
                conditions.append(f"{column} = ?")
                parameters.append(value)

        where = (
            "WHERE " + " AND ".join(conditions)
            if conditions else ""
        )

        parameters.extend([limit, offset])

        with self._connect() as connection:
            rows = connection.execute(f"""
                SELECT *
                FROM operational_risk_assessments
                {where}
                ORDER BY assessed_at DESC, assessment_id
                LIMIT ? OFFSET ?
            """, parameters).fetchall()

            return [dict(row) for row in rows]

    def get_summary(self) -> dict[str, Any]:
        with self._connect() as connection:
            correlations = connection.execute("""
                SELECT COUNT(*) FROM incident_entity_correlations
            """).fetchone()[0]

            assessments = connection.execute("""
                SELECT COUNT(*) FROM operational_risk_assessments
            """).fetchone()[0]

            evidence = connection.execute("""
                SELECT COUNT(*) FROM risk_assessment_evidence
            """).fetchone()[0]

            status_rows = connection.execute("""
                SELECT assessment_status, COUNT(*) AS status_count
                FROM operational_risk_assessments
                GROUP BY assessment_status
            """).fetchall()

            status_counts = {
                status: 0 for status in sorted(ASSESSMENT_STATUSES)
            }

            for row in status_rows:
                status_counts[row["assessment_status"]] = row["status_count"]

            return {
                "correlation_count": correlations,
                "assessment_count": assessments,
                "evidence_count": evidence,
                "assessment_status_counts": status_counts,
            }
