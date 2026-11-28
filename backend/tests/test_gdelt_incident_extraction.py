
from app.services.gdelt.incident_extraction_service import (
    GdeltIncidentExtractionService,
)


def test_extract_port_disruption():
    service = GdeltIncidentExtractionService()

    text = (
        "Port operations were suspended after severe weather "
        "affected the harbour."
    )

    result = service.extract("Port disruption", text)

    assert result["incident_count"] == 1
    assert result["incidents"][0]["incident_type"] == "PORT_DISRUPTION"


def test_extract_multiple_incidents():
    service = GdeltIncidentExtractionService()

    text = (
        "Port operations were suspended after severe weather. "
        "Production was halted at a nearby factory."
    )

    result = service.extract("Multiple disruptions", text)

    types = {
        incident["incident_type"]
        for incident in result["incidents"]
    }

    assert "PORT_DISRUPTION" in types
    assert "FACTORY_SHUTDOWN" in types
    assert result["incident_count"] == 2


def test_ignore_negated_disruption():
    service = GdeltIncidentExtractionService()

    text = (
        "The port was not closed and cargo operations continued normally."
    )

    result = service.extract("Port update", text)

    assert result["incident_count"] == 0


def test_preserve_exact_evidence_and_offsets():
    service = GdeltIncidentExtractionService()

    text = (
        "Authorities reported an update. "
        "Port operations were suspended."
    )

    result = service.extract("Port update", text)

    incident = result["incidents"][0]
    evidence = incident["evidence"][0]

    assert (
        text[evidence["start_offset"]:evidence["end_offset"]]
        == evidence["evidence_text"]
    )


def test_unidentified_industrial_facility_is_not_invented():
    service = GdeltIncidentExtractionService()

    result = service.extract(
        "Factory closure",
        "Production was halted after an equipment failure.",
    )

    incident = result["incidents"][0]

    assert incident["event_country"] is None
    assert incident["event_location"] is None


def test_unrelated_article_produces_no_incidents():
    service = GdeltIncidentExtractionService()

    result = service.extract(
        "School announcement",
        "The city announced new education policies for schools.",
    )

    assert result["status"] == "NO_INCIDENTS_FOUND"
    assert result["incident_count"] == 0


def test_empty_content_returns_insufficient_content():
    service = GdeltIncidentExtractionService()

    result = service.extract("Empty article", "")

    assert result["status"] == "INSUFFICIENT_CONTENT"
    assert result["incidents"] == []


def test_extract_country_from_incident_evidence():
    service = GdeltIncidentExtractionService()

    text = (
        "Port operations were suspended in India "
        "after severe weather."
    )

    result = service.extract("Port disruption", text)

    incident = result["incidents"][0]

    assert incident["event_country"] == "India"
    assert incident["event_location"] is None


def test_extract_specific_port_location():
    service = GdeltIncidentExtractionService()

    text = (
        "Port operations were suspended near "
        "the Port of Singapore after severe weather."
    )

    result = service.extract("Port disruption", text)

    incident = result["incidents"][0]

    assert incident["event_location"] == "Port of Singapore"
    assert incident["event_country"] == "Singapore"


def test_extract_city_and_country():
    service = GdeltIncidentExtractionService()

    text = (
        "Port operations were suspended in Mumbai, India "
        "after severe weather."
    )

    result = service.extract("Port disruption", text)

    incident = result["incidents"][0]

    assert incident["event_location"] == "Mumbai"
    assert incident["event_country"] == "India"


def test_location_evidence_preserves_exact_offsets():
    service = GdeltIncidentExtractionService()

    text = (
        "Authorities reported an update. "
        "Port operations were suspended in Mumbai, India."
    )

    result = service.extract("Port update", text)

    incident = result["incidents"][0]

    location_evidence = [
        item
        for item in incident["evidence"]
        if item["evidence_type"] == "LOCATION_MENTION"
    ]

    assert location_evidence

    for evidence in location_evidence:
        assert (
            text[
                evidence["start_offset"]:evidence["end_offset"]
            ]
            == evidence["evidence_text"]
        )


def test_unknown_location_is_not_invented():
    service = GdeltIncidentExtractionService()

    text = (
        "Production was halted after an equipment failure "
        "at an unidentified industrial facility."
    )

    result = service.extract("Factory closure", text)

    incident = result["incidents"][0]

    assert incident["event_country"] is None
    assert incident["event_location"] is None


def test_extract_iso_event_date():
    service = GdeltIncidentExtractionService()

    text = (
        "Port operations were suspended on 2026-11-14 "
        "after severe weather."
    )

    result = service.extract("Port disruption", text)

    incident = result["incidents"][0]

    assert incident["event_start_date"] == "2026-11-14"
    assert incident["event_end_date"] is None


def test_extract_month_name_event_date():
    service = GdeltIncidentExtractionService()

    text = (
        "Port operations were suspended on November 14, 2026 "
        "after severe weather."
    )

    result = service.extract("Port disruption", text)

    incident = result["incidents"][0]

    assert incident["event_start_date"] == "2026-11-14"


def test_extract_day_month_year_event_date():
    service = GdeltIncidentExtractionService()

    text = (
        "Port operations were suspended on 14 November 2026 "
        "after severe weather."
    )

    result = service.extract("Port disruption", text)

    incident = result["incidents"][0]

    assert incident["event_start_date"] == "2026-11-14"


def test_extract_explicit_event_date_range():
    service = GdeltIncidentExtractionService()

    text = (
        "Port operations were suspended from November 14, 2026 "
        "to November 16, 2026 after severe weather."
    )

    result = service.extract("Port disruption", text)

    incident = result["incidents"][0]

    assert incident["event_start_date"] == "2026-11-14"
    assert incident["event_end_date"] == "2026-11-16"


def test_invalid_calendar_date_is_ignored():
    service = GdeltIncidentExtractionService()

    text = (
        "Port operations were suspended on 2026-02-30 "
        "after severe weather."
    )

    result = service.extract("Port disruption", text)

    incident = result["incidents"][0]

    assert incident["event_start_date"] is None


def test_date_evidence_preserves_exact_offsets():
    service = GdeltIncidentExtractionService()

    text = (
        "Port operations were suspended on November 14, 2026 "
        "after severe weather."
    )

    result = service.extract("Port disruption", text)

    incident = result["incidents"][0]

    date_evidence = [
        item
        for item in incident["evidence"]
        if item["evidence_type"] == "EVENT_DATE"
    ]

    assert date_evidence

    for evidence in date_evidence:
        assert (
            text[
                evidence["start_offset"]:evidence["end_offset"]
            ]
            == evidence["evidence_text"]
        )


def test_extract_organization_and_commodity():
    service = GdeltIncidentExtractionService()

    article = (
        "The port was closed, and Maersk reported delays "
        "affecting crude oil shipments."
    )

    result = service.extract("Supply disruption", article)

    assert result["status"] == "INCIDENTS_FOUND"

    incident = result["incidents"][0]

    assert any(
        entity["entity_type"] == "LOGISTICS_OPERATOR"
        and entity["normalized_name"] == "maersk"
        for entity in incident["affected_entities"]
    )

    assert any(
        commodity["normalized_name"] == "crude oil"
        for commodity in incident["commodities"]
    )


def test_extract_infrastructure_mention():
    service = GdeltIncidentExtractionService()

    article = (
        "The port was closed near the Port of Singapore "
        "following severe weather."
    )

    result = service.extract("Port disruption", article)

    incident = result["incidents"][0]

    assert any(
        entity["entity_type"] == "INFRASTRUCTURE"
        and entity["normalized_name"] == "port of singapore"
        for entity in incident["affected_entities"]
    )


def test_entity_evidence_preserves_exact_offsets():
    service = GdeltIncidentExtractionService()

    article = (
        "The port was closed after Maersk reported "
        "delays affecting crude oil shipments."
    )

    result = service.extract("Port disruption", article)

    incident = result["incidents"][0]

    maersk_evidence = next(
        evidence
        for evidence in incident["evidence"]
        if evidence["evidence_type"] == "LOGISTICS_OPERATOR_MENTION"
    )

    start = maersk_evidence["start_offset"]
    end = maersk_evidence["end_offset"]

    assert article[start:end] == "Maersk"
    assert maersk_evidence["evidence_text"] == "Maersk"


def test_commodity_evidence_preserves_exact_offsets():
    service = GdeltIncidentExtractionService()

    article = (
        "The port was closed, affecting crude oil shipments."
    )

    result = service.extract("Port disruption", article)

    incident = result["incidents"][0]

    commodity_evidence = next(
        evidence
        for evidence in incident["evidence"]
        if evidence["evidence_type"] == "COMMODITY_MENTION"
    )

    start = commodity_evidence["start_offset"]
    end = commodity_evidence["end_offset"]

    assert article[start:end] == "crude oil"


def test_duplicate_commodity_mentions_are_deduplicated():
    service = GdeltIncidentExtractionService()

    article = (
        "The port was closed, affecting crude oil shipments "
        "and further crude oil deliveries."
    )

    result = service.extract("Port disruption", article)

    incident = result["incidents"][0]

    crude_oil = [
        item
        for item in incident["commodities"]
        if item["normalized_name"] == "crude oil"
    ]

    assert len(crude_oil) == 1

    # Both original mentions remain available as evidence.
    crude_evidence = [
        item
        for item in incident["evidence"]
        if item["evidence_type"] == "COMMODITY_MENTION"
    ]

    assert len(crude_evidence) == 2


def test_unrecognized_organization_is_not_invented():
    service = GdeltIncidentExtractionService()

    article = (
        "The port was closed after an unnamed company "
        "reported delays affecting crude oil shipments."
    )

    result = service.extract("Port disruption", article)

    incident = result["incidents"][0]

    assert incident["affected_entities"] == []
    assert len(incident["commodities"]) == 1


def test_same_disruption_across_multiple_sentences_is_detected():
    service = GdeltIncidentExtractionService()

    article = (
        "Port operations were suspended at the Port of Singapore "
        "after severe weather. "
        "The Port of Singapore remained closed while authorities "
        "assessed the damage."
    )

    result = service.extract("Singapore port disruption", article)

    port_incidents = [
        incident
        for incident in result["incidents"]
        if incident["incident_type"] == "PORT_DISRUPTION"
    ]

    assert len(port_incidents) == 1


def test_same_disruption_matching_multiple_sentences():
    service = GdeltIncidentExtractionService()

    article = (
        "Port operations were suspended at the Port of Singapore "
        "after severe weather. "
        "Cargo operations were suspended at the Port of Singapore "
        "while authorities assessed the damage."
    )

    result = service.extract("Singapore port disruption", article)

    print("\nExtracted incidents:")
    for incident in result["incidents"]:
        print(incident["incident_type"], incident["description"])

    assert result["incident_count"] == 2


def test_same_port_disruptions_on_different_dates_remain_separate():
    service = GdeltIncidentExtractionService()

    article = (
        "Port operations were suspended at the Port of Singapore "
        "on November 14, 2026 after severe weather. "
        "Cargo operations were suspended at the Port of Singapore "
        "on November 20, 2026 following another storm."
    )

    result = service.extract("Singapore port disruptions", article)

    port_incidents = [
        incident
        for incident in result["incidents"]
        if incident["incident_type"] == "PORT_DISRUPTION"
    ]

    assert len(port_incidents) == 2
    assert {
        incident["event_start_date"]
        for incident in port_incidents
    } == {"2026-11-14", "2026-11-20"}


def test_same_disruption_at_different_locations_remains_separate():
    service = GdeltIncidentExtractionService()

    article = (
        "Port operations were suspended at the Port of Singapore "
        "on November 14, 2026 after severe weather. "
        "Port operations were suspended at the Port of Shanghai "
        "on November 14, 2026 following severe weather."
    )

    result = service.extract("Port disruptions", article)

    port_incidents = [
        incident
        for incident in result["incidents"]
        if incident["incident_type"] == "PORT_DISRUPTION"
    ]

    assert len(port_incidents) == 2
    assert {
        incident["event_location"]
        for incident in port_incidents
    } == {"Port of Singapore", "Port of Shanghai"}


def test_multiple_sentence_incident_evidence_preserves_original_offsets():
    service = GdeltIncidentExtractionService()

    article = (
        "Port operations were suspended at the Port of Singapore "
        "after severe weather. "
        "Cargo operations were suspended at the Port of Singapore "
        "while authorities assessed the damage."
    )

    result = service.extract("Singapore port disruption", article)

    descriptions = [
        evidence
        for incident in result["incidents"]
        for evidence in incident["evidence"]
        if evidence["evidence_type"] == "EVENT_DESCRIPTION"
    ]

    assert len(descriptions) == 2

    for evidence in descriptions:
        start = evidence["start_offset"]
        end = evidence["end_offset"]

        assert article[start:end] == evidence["evidence_text"]


def test_same_location_without_dates_remains_separate_when_evidence_is_ambiguous():
    service = GdeltIncidentExtractionService()

    article = (
        "Port operations were suspended at the Port of Singapore "
        "after severe weather. "
        "Cargo operations were suspended again at the Port of Singapore "
        "following an equipment failure."
    )

    result = service.extract("Singapore port disruptions", article)

    port_incidents = [
        incident
        for incident in result["incidents"]
        if incident["incident_type"] == "PORT_DISRUPTION"
    ]

    assert len(port_incidents) == 2

    assert all(
        incident["event_start_date"] is None
        for incident in port_incidents
    )


def test_multiple_sentence_incident_candidates_preserve_entities_and_commodities():
    service = GdeltIncidentExtractionService()

    article = (
        "Port operations were suspended at the Port of Singapore "
        "after Maersk reported delays affecting crude oil shipments. "
        "Cargo operations were suspended at the Port of Singapore "
        "while Maersk reported further crude oil delivery delays."
    )

    result = service.extract("Singapore port disruption", article)

    incidents = [
        incident
        for incident in result["incidents"]
        if incident["incident_type"] == "PORT_DISRUPTION"
    ]

    assert len(incidents) == 2

    for incident in incidents:
        assert any(
            entity["normalized_name"] == "maersk"
            for entity in incident["affected_entities"]
        )

        assert any(
            commodity["normalized_name"] == "crude oil"
            for commodity in incident["commodities"]
        )

    descriptions = [
        evidence
        for incident in incidents
        for evidence in incident["evidence"]
        if evidence["evidence_type"] == "EVENT_DESCRIPTION"
    ]

    assert len(descriptions) == 2


def test_same_incident_is_grouped_and_all_evidence_is_preserved():
    service = GdeltIncidentExtractionService()

    article = (
        "Port operations were suspended at the Port of Singapore "
        "on November 14, 2026 after Maersk reported delays "
        "affecting crude oil shipments. "
        "Cargo operations were suspended at the Port of Singapore "
        "on November 14, 2026 while Maersk reported further "
        "crude oil delivery delays."
    )

    result = service.extract("Singapore port disruption", article)

    incidents = [
        incident
        for incident in result["incidents"]
        if incident["incident_type"] == "PORT_DISRUPTION"
    ]

    # Both descriptions should represent one resolved incident.
    assert len(incidents) == 1

    incident = incidents[0]

    descriptions = [
        evidence
        for evidence in incident["evidence"]
        if evidence["evidence_type"] == "EVENT_DESCRIPTION"
    ]

    # Both original sentences must remain available.
    assert len(descriptions) == 2

    for evidence in descriptions:
        start = evidence["start_offset"]
        end = evidence["end_offset"]
        assert article[start:end] == evidence["evidence_text"]

    assert incident["event_location"] == "Port of Singapore"
    assert incident["event_start_date"] == "2026-11-14"

    assert any(
        entity["normalized_name"] == "maersk"
        for entity in incident["affected_entities"]
    )

    assert any(
        commodity["normalized_name"] == "crude oil"
        for commodity in incident["commodities"]
    )
