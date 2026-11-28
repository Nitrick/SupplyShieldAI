
import sqlite3
from pathlib import Path
from typing import Any


class GdeltArticleAggregationRepository:
    """Reads article-level aggregates from existing GDELT tables."""

    def __init__(self, database_path: Path):
        self.database_path = Path(database_path)

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.database_path)
        connection.row_factory = sqlite3.Row
        return connection

    def get_article_aggregates(
        self,
        limit: int = 100,
        offset: int = 0,
        classification: str | None = None,
    ) -> list[dict[str, Any]]:
        query = """
            SELECT
                a.article_id,
                a.canonical_url,
                a.source_domain,

                COUNT(DISTINCT e.event_id) AS total_events,

                COUNT(DISTINCT CASE
                    WHEN c.classification = 'POTENTIAL_SIGNAL'
                    THEN e.event_id
                END) AS potential_signal_count,

                COUNT(DISTINCT CASE
                    WHEN c.classification = 'NEEDS_REVIEW'
                    THEN e.event_id
                END) AS needs_review_count,

                COUNT(DISTINCT CASE
                    WHEN c.classification = 'IRRELEVANT'
                    THEN e.event_id
                END) AS irrelevant_count,

                MIN(e.event_date) AS earliest_event_date,
                MAX(e.event_date) AS latest_event_date,

                GROUP_CONCAT(
                    DISTINCT e.event_code
                ) AS event_codes,

                GROUP_CONCAT(
                    DISTINCT e.action_country
                ) AS action_countries,

                GROUP_CONCAT(
                    DISTINCT c.classification
                ) AS classifications,

                GROUP_CONCAT(
                    DISTINCT c.rule_version
                ) AS rule_versions

            FROM gdelt_source_articles a

            INNER JOIN gdelt_event_articles ea
                ON ea.article_id = a.article_id

            INNER JOIN gdelt_events e
                ON e.event_id = ea.event_id

            LEFT JOIN gdelt_event_classifications c
                ON c.event_id = e.event_id

            WHERE 1 = 1
        """

        parameters: list[Any] = []

        if classification:
            query += """
                AND EXISTS (
                    SELECT 1
                    FROM gdelt_event_articles filter_ea
                    INNER JOIN gdelt_event_classifications filter_c
                        ON filter_c.event_id = filter_ea.event_id
                    WHERE filter_ea.article_id = a.article_id
                      AND filter_c.classification = ?
                )
            """
            parameters.append(classification)

        query += """
            GROUP BY
                a.article_id,
                a.canonical_url,
                a.source_domain

            ORDER BY
                potential_signal_count DESC,
                needs_review_count DESC,
                total_events DESC,
                a.article_id ASC

            LIMIT ? OFFSET ?
        """

        parameters.extend([limit, offset])

        with self._connect() as connection:
            rows = connection.execute(query, parameters).fetchall()

        results = []

        for row in rows:
            item = dict(row)

            for field in (
                "event_codes",
                "action_countries",
                "classifications",
                "rule_versions",
            ):
                value = item.get(field)
                item[field] = (
                    [part for part in value.split(",") if part]
                    if value
                    else []
                )

            results.append(item)

        return results

    def count_article_aggregates(
        self,
        classification: str | None = None,
    ) -> int:
        query = """
            SELECT COUNT(*)
            FROM (
                SELECT a.article_id
                FROM gdelt_source_articles a
                INNER JOIN gdelt_event_articles ea
                    ON ea.article_id = a.article_id
                INNER JOIN gdelt_events e
                    ON e.event_id = ea.event_id
                LEFT JOIN gdelt_event_classifications c
                    ON c.event_id = e.event_id
                WHERE 1 = 1
        """

        parameters: list[Any] = []

        if classification:
            query += """
                AND EXISTS (
                    SELECT 1
                    FROM gdelt_event_articles filter_ea
                    INNER JOIN gdelt_event_classifications filter_c
                        ON filter_c.event_id = filter_ea.event_id
                    WHERE filter_ea.article_id = a.article_id
                      AND filter_c.classification = ?
                )
            """
            parameters.append(classification)

        query += """
                GROUP BY a.article_id
            ) AS matching_articles
        """

        with self._connect() as connection:
            return connection.execute(
                query,
                parameters,
            ).fetchone()[0]

    def get_aggregation_summary(self) -> dict[str, Any]:
        query = """
            SELECT
                COUNT(DISTINCT a.article_id) AS total_articles,
                COUNT(DISTINCT e.event_id) AS total_events,

                COUNT(DISTINCT CASE
                    WHEN c.classification = 'POTENTIAL_SIGNAL'
                    THEN a.article_id
                END) AS articles_with_potential_signals,

                COUNT(DISTINCT CASE
                    WHEN c.classification = 'NEEDS_REVIEW'
                    THEN a.article_id
                END) AS articles_needing_review,

                COUNT(DISTINCT CASE
                    WHEN c.classification = 'IRRELEVANT'
                    THEN a.article_id
                END) AS articles_with_irrelevant_events

            FROM gdelt_source_articles a

            LEFT JOIN gdelt_event_articles ea
                ON ea.article_id = a.article_id

            LEFT JOIN gdelt_events e
                ON e.event_id = ea.event_id

            LEFT JOIN gdelt_event_classifications c
                ON c.event_id = e.event_id
        """

        with self._connect() as connection:
            row = connection.execute(query).fetchone()

        return dict(row)
