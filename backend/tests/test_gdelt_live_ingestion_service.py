import hashlib
import io
import zipfile

import pytest

from app.repositories.gdelt.gdelt_repository import GdeltRepository
from app.services.gdelt.live_ingestion_service import (
    GdeltLiveIngestionError,
    GdeltLiveIngestionService,
)
from app.services.gdelt.normalization_service import GdeltNormalizationService


def test_normalizer_accepts_gdelt_v2_61_column_layout():
    row = [""] * 61
    row[0] = "9001"
    row[1] = "20261128"
    row[26] = "042"
    row[30] = "-2.5"
    row[31] = "4"
    row[34] = "-1.1"
    row[52] = "Hamburg, Germany"
    row[53] = "GM"
    row[56] = "53.5"
    row[57] = "10.0"
    row[59] = "20261128190000"
    row[60] = "https://example.org/story"

    event = GdeltNormalizationService.normalize_record(row)

    assert event["event_id"] == "9001"
    assert event["action_location"] == "Hamburg, Germany"
    assert event["action_country"] == "GM"
    assert event["date_added"] == "20261128190000"
    assert event["source_url"] == "https://example.org/story"


def test_live_ingestion_persists_provenance_and_uses_https(tmp_path):
    repository = GdeltRepository(tmp_path / "gdelt.db")
    calls = []

    archive_buffer = io.BytesIO()
    with zipfile.ZipFile(archive_buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("20261128190000.export.CSV", b"sample-row")
    archive_bytes = archive_buffer.getvalue()
    archive_md5 = hashlib.md5(archive_bytes).hexdigest()

    class FakeIngestionService:
        def ingest_file(self, path, *, dataset_date):
            calls.append((path.name, dataset_date, path.read_bytes()))
            return {
                "dataset_date": dataset_date,
                "inserted_events": 1,
                "duplicate_events": 0,
                "malformed_rows": 0,
            }

    service = GdeltLiveIngestionService(
        repository,
        FakeIngestionService(),
        fetch_text=lambda _url: (
            f"123 {archive_md5} "
            "http://data.gdeltproject.org/gdeltv2/20261128190000.export.CSV.zip\n"
        ),
        fetch_bytes=lambda url: (
            archive_bytes if url.startswith("https://") else b""
        ),
    )

    result = service.ingest_latest()

    assert result["status"] == "COMPLETED"
    assert result["source_url"].startswith("https://")
    assert result["dataset_date"] == "20261128"
    assert result["archive_md5"] == archive_md5
    assert calls == [("20261128190000.export.CSV", "20261128", b"sample-row")]
    assert repository.get_latest_ingestion_run()["status"] == "COMPLETED"


def test_live_ingestion_records_a_failed_run(tmp_path):
    repository = GdeltRepository(tmp_path / "gdelt.db")

    service = GdeltLiveIngestionService(
        repository,
        object(),
        fetch_text=lambda _url: "not a valid GDELT manifest",
    )

    try:
        service.ingest_latest()
    except GdeltLiveIngestionError:
        pass
    else:
        raise AssertionError("Expected live ingestion to fail")

    latest = repository.get_latest_ingestion_run()
    assert latest is not None
    assert latest["status"] == "FAILED"
    assert latest["error_message"]


def test_live_ingestion_rejects_manifest_checksum_mismatch(tmp_path):
    repository = GdeltRepository(tmp_path / "gdelt.db")
    archive_buffer = io.BytesIO()
    with zipfile.ZipFile(archive_buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("20261128190000.export.CSV", b"sample-row")

    service = GdeltLiveIngestionService(
        repository,
        object(),
        fetch_text=lambda _url: (
            "123 00000000000000000000000000000000 "
            "https://data.gdeltproject.org/gdeltv2/20261128190000.export.CSV.zip\n"
        ),
        fetch_bytes=lambda _url: archive_buffer.getvalue(),
    )

    with pytest.raises(GdeltLiveIngestionError, match="checksum"):
        service.ingest_latest()

    latest = repository.get_latest_ingestion_run()
    assert latest["status"] == "FAILED"
    assert "checksum" in latest["error_message"].lower()
