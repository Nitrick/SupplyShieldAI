import pytest

from app.repositories.gdelt.gdelt_repository import GdeltRepository
from app.services.gdelt.ingestion_service import (
    GdeltIngestionInProgress,
    GdeltIngestionService,
)


def _event(event_id: str, url: str) -> dict:
    return {
        "event_id": event_id,
        "event_date": "20261114",
        "date_added": "20261114123000",
        "event_code": "190",
        "base_code": "190",
        "root_code": "19",
        "quad_class": "3",
        "goldstein_scale": -2.0,
        "avg_tone": -1.5,
        "actor1_name": "Supplier",
        "actor1_country": "IN",
        "actor2_name": "Port",
        "actor2_country": "IN",
        "action_location": "Mumbai",
        "action_country": "IN",
        "latitude": 19.076,
        "longitude": 72.8777,
        "num_mentions": 4,
        "num_sources": 2,
        "num_articles": 1,
        "source_url": url,
        "raw_record": [event_id, url],
    }


def test_save_events_batch_is_idempotent(tmp_path):
    repository = GdeltRepository(tmp_path / "gdelt.db")
    first = _event("event-1", "https://example.com/one")
    second = _event("event-2", "https://example.com/two")

    assert repository.save_events_batch(
        [
            (first, "https://example.com/one", "example.com"),
            (second, "https://example.com/two", "example.com"),
        ],
        "20261114",
    ) == (2, 0)

    assert repository.save_events_batch(
        [(first, "https://example.com/one", "example.com")],
        "20261114",
    ) == (0, 1)

    summary = repository.get_summary()
    assert summary["total_events"] == 2
    assert summary["total_source_articles"] == 2
    assert summary["events_with_source_articles"] == 2


def test_ingestion_rejects_a_concurrent_run(tmp_path):
    service = GdeltIngestionService(GdeltRepository(tmp_path / "gdelt.db"))
    assert service._run_lock.acquire(blocking=False)

    try:
        with pytest.raises(GdeltIngestionInProgress):
            service.ingest_file(tmp_path / "not-used.csv")
    finally:
        service._run_lock.release()
