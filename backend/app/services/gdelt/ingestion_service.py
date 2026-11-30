
import csv
from pathlib import Path
from datetime import datetime

from app.repositories.gdelt.gdelt_repository import (
    GdeltRepository
)
from app.services.gdelt.normalization_service import (
    GdeltNormalizationService
)


class GdeltIngestionService:

    def __init__(self, repository: GdeltRepository):
        self.repository = repository
        self.normalizer = GdeltNormalizationService()

    def ingest_file(
        self,
        file_path: Path,
        *,
        dataset_date: str | None = None,
    ):
        file_path = Path(file_path)

        if not file_path.exists():
            raise FileNotFoundError(
                f"GDELT file not found: {file_path}"
            )

        if file_path.suffix.lower() != ".csv":
            raise ValueError(
                "Expected an extracted GDELT CSV file."
            )

        dataset_date = dataset_date or self._extract_dataset_date(file_path)

        total_rows = 0
        malformed_rows = 0
        inserted_events = 0
        duplicate_events = 0
        record_widths: set[int] = set()
        rejected_rows = []

        with file_path.open(
            "r",
            encoding="utf-8",
            errors="replace",
            newline=""
        ) as file:

            reader = csv.reader(file, delimiter="\t")

            for line_number, row in enumerate(reader, start=1):
                total_rows += 1

                if len(row) not in {58, 61}:
                    malformed_rows += 1

                    if len(rejected_rows) < 20:
                        rejected_rows.append({
                            "line": line_number,
                            "column_count": len(row)
                        })

                    continue

                record_widths.add(len(row))

                try:
                    event = self.normalizer.normalize_record(row)

                    if not event["event_id"]:
                        raise ValueError("Missing event ID")

                    if not event["event_date"].isdigit():
                        raise ValueError("Invalid event date")

                    if not event["date_added"].isdigit():
                        raise ValueError("Invalid date-added value")

                    canonical_url = (
                        self.normalizer.normalize_url(
                            event["source_url"]
                        )
                    )

                    source_domain = (
                        self.normalizer.get_domain(
                            canonical_url
                        )
                    )

                    inserted = self.repository.save_event(
                        event=event,
                        canonical_url=canonical_url,
                        source_domain=source_domain,
                        dataset_date=dataset_date
                    )

                    if inserted:
                        inserted_events += 1
                    else:
                        duplicate_events += 1

                except (ValueError, TypeError) as exc:
                    malformed_rows += 1

                    if len(rejected_rows) < 20:
                        rejected_rows.append({
                            "line": line_number,
                            "error": str(exc)
                        })

        summary = self.repository.get_summary()

        return {
            "dataset_date": dataset_date,
            "file_name": file_path.name,
            "total_rows": total_rows,
            "inserted_events": inserted_events,
            "duplicate_events": duplicate_events,
            "malformed_rows": malformed_rows,
            "record_widths": sorted(record_widths),
            "rejected_rows_sample": rejected_rows,
            "database_summary": summary
        }

    @staticmethod
    def _extract_dataset_date(file_path: Path):
        # Expected formats: YYYYMMDD.export.CSV and
        # YYYYMMDDHHMMSS.export.CSV from the live GDELT 2.0 feed.
        prefix = file_path.name.split(".")[0][:8]

        try:
            datetime.strptime(prefix, "%Y%m%d")
        except ValueError as exc:
            raise ValueError(
                "Filename must start with YYYYMMDD."
            ) from exc

        return prefix
