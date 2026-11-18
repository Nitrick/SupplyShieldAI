
import sqlite3
from pathlib import Path

DB_PATH = Path("data/external/gdelt/gdelt_intelligence.db")

conn = sqlite3.connect(DB_PATH)
conn.row_factory = sqlite3.Row


def show(title, query, params=()):
    print(f"\n========== {title} ==========")
    rows = conn.execute(query, params).fetchall()
    for row in rows:
        print(dict(row))
    if not rows:
        print("No records")


show(
    "ARTICLE CONTENT STATUS",
    """
    SELECT fetch_status, COUNT(*) AS total
    FROM gdelt_article_content
    GROUP BY fetch_status
    ORDER BY total DESC
    """
)

show(
    "QUALITY STATUS",
    """
    SELECT quality_version, quality_status, COUNT(*) AS total
    FROM gdelt_article_quality_assessments
    GROUP BY quality_version, quality_status
    ORDER BY quality_version, total DESC
    """
)

show(
    "CONTEXT STATUS",
    """
    SELECT context_status, COUNT(*) AS total
    FROM gdelt_article_context
    GROUP BY context_status
    ORDER BY total DESC
    """
)

show(
    "CONTEXT ELIGIBILITY",
    """
    SELECT eligibility_status, COUNT(*) AS total
    FROM gdelt_article_context
    GROUP BY eligibility_status
    ORDER BY total DESC
    """
)

show(
    "CONTEXT AND QUALITY PROVENANCE",
    """
    SELECT
        x.context_status,
        x.eligibility_status,
        x.quality_status,
        x.rule_version,
        x.quality_version,
        COUNT(*) AS total,
        SUM(
            CASE WHEN x.assessed_at >= x.quality_assessed_at
                 THEN 1 ELSE 0 END
        ) AS context_not_older_than_quality
    FROM gdelt_article_context x
    GROUP BY
        x.context_status,
        x.eligibility_status,
        x.quality_status,
        x.rule_version,
        x.quality_version
    ORDER BY total DESC
    """
)

show(
    "CURRENT QUALITY COUNTS",
    """
    SELECT COUNT(DISTINCT c.article_id) AS current_quality_articles
    FROM gdelt_article_content c
    JOIN gdelt_article_quality_assessments q
      ON q.article_id = c.article_id
    WHERE c.fetch_status IN ('FETCHED', 'EXTRACTED')
      AND q.quality_version = ?
      AND q.assessed_at >= c.fetched_at
    """,
    ("GDELT-CONTENT-QUALITY-1.2",)
)

show(
    "FINAL CANDIDATE COUNT",
    """
    SELECT COUNT(*) AS eligible_candidates
    FROM gdelt_article_content c
    JOIN gdelt_article_context x
      ON x.article_id = c.article_id
    JOIN gdelt_article_quality_assessments q
      ON q.article_id = c.article_id
     AND q.quality_version = ?
     AND q.assessed_at >= c.fetched_at
    WHERE c.fetch_status IN ('FETCHED', 'EXTRACTED')
      AND x.context_status = 'POTENTIAL_SUPPLY_CHAIN_RELEVANCE'
      AND x.eligibility_status = 'ELIGIBLE'
      AND x.rule_version = ?
      AND x.quality_status = 'ACCEPTABLE'
      AND x.quality_version = q.quality_version
      AND x.quality_assessed_at = q.assessed_at
      AND x.assessed_at >= q.assessed_at
    """,
    (
        "GDELT-CONTENT-QUALITY-1.2",
        "GDELT-CONTEXT-2.0",
    )
)

conn.close()
