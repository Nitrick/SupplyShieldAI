
import pytest

from app.repositories.gdelt.incident_repository import (
    GdeltIncidentRepository,
)
from app.repositories.gdelt.gdelt_repository import GdeltRepository


@pytest.fixture
def repository(tmp_path):
    database_path = tmp_path / "incident_test.db"

    # Initialize the existing GDELT source article tables first.
    GdeltRepository(database_path)

    repository = GdeltIncidentRepository(database_path)

    # Create one valid source article using the existing repository.
    with repository._connect() as connection:
        connection.execute(
            """
            INSERT INTO gdelt_source_articles (
                canonical_url,
                source_domain
            )
            VALUES (?, ?)
            """,
            (
                "https://example.com/port-disruption",
                "example.com",
            ),
        )

    return repository


def test_save_and_retrieve_incident(repository):
    article_id = 1

    incident = {
        "incident_type": "PORT_DISRUPTION",
        "title": "Port operations suspended",
        "description": "Cargo movement was reportedly interrupted.",
        "event_country": "TW",
        "event_location": None,
        "event_start_date": None,
        "event_end_date": None,
        "affected_entities": [],
        "commodities": ["SEMICONDUCTORS"],
        "operational_impact": "CARGO_MOVEMENT_INTERRUPTED",
        "evidence_status": "REPORTED",
        "extraction_method": "RULE_BASED",
        "extraction_version": "GDELT-INCIDENT-1.0",
        "evidence": [
            {
                "evidence_type": "EVENT_DESCRIPTION",
                "evidence_text": "Port operations were suspended.",
                "start_offset": 0,
                "end_offset": 31,
            }
        ],
    }

    incident_id = repository.save_incident(
        incident,
        article_id,
    )

    result = repository.get_incident(incident_id)

    assert result is not None
    assert result["incident_type"] == "PORT_DISRUPTION"
    assert len(result["source_articles"]) == 1
    assert len(result["evidence"]) == 1


def test_link_multiple_articles_to_same_incident(repository):
    incident = {
        "incident_type": "PORT_DISRUPTION",
        "title": "Port operations suspended",
        "evidence_status": "REPORTED",
        "extraction_method": "RULE_BASED",
        "extraction_version": "GDELT-INCIDENT-1.0",
    }

    incident_id = repository.save_incident(incident, 1)

    with repository._connect() as connection:
        connection.execute(
            """
            INSERT INTO gdelt_source_articles (
                canonical_url,
                source_domain
            )
            VALUES (?, ?)
            """,
            (
                "https://example.org/port-update",
                "example.org",
            ),
        )

    repository.link_article(incident_id, 2)

    # Repeating the same link must not create duplicates.
    repository.link_article(incident_id, 2)

    result = repository.get_incident(incident_id)

    assert len(result["source_articles"]) == 2


def test_missing_source_article_is_rejected(repository):
    incident = {
        "incident_type": "PORT_DISRUPTION",
        "title": "Port operations suspended",
        "evidence_status": "REPORTED",
        "extraction_method": "RULE_BASED",
        "extraction_version": "GDELT-INCIDENT-1.0",
    }

    with pytest.raises(ValueError):
        repository.save_incident(incident, 999)


def test_invalid_evidence_offsets_roll_back_incident(repository):
    incident = {
        "incident_type": "PORT_DISRUPTION",
        "title": "Port operations suspended",
        "evidence_status": "REPORTED",
        "extraction_method": "RULE_BASED",
        "extraction_version": "GDELT-INCIDENT-1.0",
        "evidence": [
            {
                "evidence_type": "EVENT_DESCRIPTION",
                "evidence_text": "Port operations were suspended.",
                "start_offset": 50,
                "end_offset": 10,
            }
        ],
    }

    with pytest.raises(ValueError):
        repository.save_incident(incident, 1)

    assert repository.get_summary()["total_incidents"] == 0


def test_save_and_retrieve_structured_entities_and_commodities(repository):
    incident = {
        "incident_type": "PORT_DISRUPTION",
        "title": "Port disruption affecting shipments",
        "description": "Port operations were suspended.",
        "event_country": "Singapore",
        "event_location": "Port of Singapore",
        "event_start_date": "2026-11-14",
        "event_end_date": None,
        "affected_entities": [
            {
                "entity_type": "LOGISTICS_OPERATOR",
                "entity_name": "Maersk",
                "normalized_name": "maersk",
            },
            {
                "entity_type": "INFRASTRUCTURE",
                "entity_name": "Port of Singapore",
                "normalized_name": "port of singapore",
            },
        ],
        "commodities": [
            {
                "commodity_name": "Crude Oil",
                "normalized_name": "crude oil",
            },
            {
                "commodity_name": "Semiconductors",
                "normalized_name": "semiconductors",
            },
        ],
        "operational_impact": "CARGO_MOVEMENT_INTERRUPTED",
        "evidence_status": "REPORTED",
        "extraction_method": "RULE_BASED",
        "extraction_version": "GDELT-INCIDENT-1.3",
    }

    incident_id = repository.save_incident(incident, 1)
    result = repository.get_incident(incident_id)

    assert result is not None
    assert result["affected_entities"] == incident["affected_entities"]
    assert result["commodities"] == incident["commodities"]
    assert result["event_location"] == "Port of Singapore"
    assert result["event_start_date"] == "2026-11-14"


def test_save_and_retrieve_entity_and_commodity_evidence(repository):
    source_text = (
        "The port was closed after Maersk reported "
        "delays affecting crude oil shipments."
    )

    maersk_start = source_text.index("Maersk")
    crude_start = source_text.index("crude oil")

    incident = {
        "incident_type": "PORT_DISRUPTION",
        "title": "Port disruption affecting shipments",
        "evidence_status": "REPORTED",
        "extraction_method": "RULE_BASED",
        "extraction_version": "GDELT-INCIDENT-1.3",
        "evidence": [
            {
                "evidence_type": "LOGISTICS_OPERATOR_MENTION",
                "evidence_text": "Maersk",
                "start_offset": maersk_start,
                "end_offset": maersk_start + len("Maersk"),
            },
            {
                "evidence_type": "COMMODITY_MENTION",
                "evidence_text": "crude oil",
                "start_offset": crude_start,
                "end_offset": crude_start + len("crude oil"),
            },
        ],
    }

    incident_id = repository.save_incident(incident, 1)
    result = repository.get_incident(incident_id)

    evidence_by_type = {
        item["evidence_type"]: item
        for item in result["evidence"]
    }

    operator_evidence = evidence_by_type[
        "LOGISTICS_OPERATOR_MENTION"
    ]

    commodity_evidence = evidence_by_type[
        "COMMODITY_MENTION"
    ]

    assert (
        source_text[
            operator_evidence["start_offset"]:
            operator_evidence["end_offset"]
        ]
        == "Maersk"
    )

    assert (
        source_text[
            commodity_evidence["start_offset"]:
            commodity_evidence["end_offset"]
        ]
        == "crude oil"
    )


def test_evidence_offset_length_mismatch_rolls_back_incident(repository):
    incident = {
        "incident_type": "PORT_DISRUPTION",
        "title": "Port operations suspended",
        "evidence_status": "REPORTED",
        "extraction_method": "RULE_BASED",
        "extraction_version": "GDELT-INCIDENT-1.3",
        "evidence": [
            {
                "evidence_type": "COMMODITY_MENTION",
                "evidence_text": "crude oil",
                "start_offset": 10,
                "end_offset": 15,
            }
        ],
    }

    with pytest.raises(
        ValueError,
        match="Evidence offsets do not match evidence text length",
    ):
        repository.save_incident(incident, 1)

    assert repository.get_summary()["total_incidents"] == 0


def test_repository_preserves_multiple_commodity_evidence_records(repository):
    incident = {
        "incident_type": "PORT_DISRUPTION",
        "title": "Port disruption affecting oil shipments",
        "evidence_status": "REPORTED",
        "extraction_method": "RULE_BASED",
        "extraction_version": "GDELT-INCIDENT-1.3",
        "commodities": [
            {
                "commodity_name": "Crude Oil",
                "normalized_name": "crude oil",
            }
        ],
        "evidence": [
            {
                "evidence_type": "COMMODITY_MENTION",
                "evidence_text": "crude oil",
                "start_offset": 20,
                "end_offset": 29,
            },
            {
                "evidence_type": "COMMODITY_MENTION",
                "evidence_text": "crude oil",
                "start_offset": 50,
                "end_offset": 59,
            },
        ],
    }

    incident_id = repository.save_incident(incident, 1)
    result = repository.get_incident(incident_id)

    commodity_evidence = [
        item
        for item in result["evidence"]
        if item["evidence_type"] == "COMMODITY_MENTION"
    ]

    assert len(commodity_evidence) == 2
    assert result["commodities"][0]["normalized_name"] == "crude oil"
