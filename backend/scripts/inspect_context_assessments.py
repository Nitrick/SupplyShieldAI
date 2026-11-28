
import json
import sqlite3
from pathlib import Path

db_path = Path("data/external/gdelt/gdelt_intelligence.db")

conn = sqlite3.connect(db_path)
conn.row_factory = sqlite3.Row

rows = conn.execute("""
    SELECT
        x.article_id,
        c.title,
        c.extracted_text,
        x.context_status,
        x.supply_chain_score,
        x.disruption_score,
        x.evidence_json,
        x.reason,
        x.eligibility_status,
        x.quality_status
    FROM gdelt_article_context x
    LEFT JOIN gdelt_article_content c
        ON c.article_id = x.article_id
    ORDER BY
        x.context_status,
        x.supply_chain_score DESC,
        x.disruption_score DESC,
        x.article_id
""").fetchall()

print(f"Total context assessments: {len(rows)}")

for row in rows:
    evidence = json.loads(row["evidence_json"] or "{}")

    print("\n" + "=" * 90)
    print(f"ARTICLE ID: {row['article_id']}")
    print(f"TITLE: {row['title']}")
    print(f"STATUS: {row['context_status']}")
    print(
        f"SCORES: supply={row['supply_chain_score']}, "
        f"disruption={row['disruption_score']}"
    )
    print(f"ELIGIBILITY: {row['eligibility_status']}")
    print(f"QUALITY: {row['quality_status']}")
    print(f"REASON: {row['reason']}")

    print("\nEVIDENCE:")
    print(json.dumps(evidence, indent=2, ensure_ascii=False))

    content = row["extracted_text"] or ""
    print("\nCONTENT PREVIEW:")
    print(content[:500].replace("\n", " "))

conn.close()
