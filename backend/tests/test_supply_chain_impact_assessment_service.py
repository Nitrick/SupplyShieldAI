
import pytest

from app.services.gdelt.supply_chain_impact_assessment_service import (
    SupplyChainImpactAssessmentService,
)

from app.services.gdelt.supply_chain_impact_models import (
    ASSESSMENT_COMPLETED,
    ASSESSMENT_FAILED,
    CONFIRMED_SUPPLY_CHAIN_IMPACT,
    POTENTIAL_SUPPLY_CHAIN_IMPACT,
    EVENT_ONLY,
    HIGH,
    MEDIUM,
    LOW,
    EVENT_EVIDENCE,
    OPERATIONAL_EVIDENCE,
    IMPACT_EVIDENCE,
)


@pytest.fixture
def service():
    return SupplyChainImpactAssessmentService()


def make_incident(
    article_text: str,
    incident_type: str,
    description: str,
) -> dict:
    """
    Build an extraction-compatible incident with valid
    source evidence and exact article offsets.
    """

    start = article_text.index(description)
    end = start + len(description)

    return {
        "incident_type": incident_type,
        "title": f"Test {incident_type}",
        "description": description,
        "operational_impact": "TEST_OPERATIONAL_IMPACT",
        "evidence": [
            {
                "evidence_type": "EVENT_DESCRIPTION",
                "evidence_text": description,
                "start_offset": start,
                "end_offset": end,
            }
        ],
    }


def test_confirmed_port_disruption(service):
    text = (
        "Authorities confirmed that Port operations were suspended "
        "following a workers strike."
    )

    description = text

    incident = make_incident(
        text,
        "PORT_DISRUPTION",
        description,
    )

    result = service.assess_incident(text, incident)

    assert result.assessment_status == ASSESSMENT_COMPLETED
    assert result.overall_outcome == CONFIRMED_SUPPLY_CHAIN_IMPACT
    assert result.qualifies_as_incident is True
    assert result.confidence == HIGH
    assert "PORT_DISRUPTION" in result.impact_categories


def test_confirmed_factory_shutdown(service):
    text = (
        "Production was halted at the factory following "
        "an equipment failure."
    )

    incident = make_incident(
        text,
        "FACTORY_SHUTDOWN",
        text,
    )

    result = service.assess_incident(text, incident)

    assert result.overall_outcome == CONFIRMED_SUPPLY_CHAIN_IMPACT
    assert result.qualifies_as_incident is True
    assert result.confidence == HIGH
    assert "PRODUCTION_DISRUPTION" in result.impact_categories


def test_natural_disaster_without_supply_chain_impact_is_event_only(
    service,
):
    text = (
        "Severe flooding damaged homes and displaced "
        "thousands of residents."
    )

    incident = make_incident(
        text,
        "NATURAL_DISASTER",
        text,
    )

    result = service.assess_incident(text, incident)

    assert result.overall_outcome == EVENT_ONLY
    assert result.qualifies_as_incident is False


def test_strike_without_operational_evidence_requires_review(service):
    text = "Port workers went on strike yesterday."

    incident = make_incident(
        text,
        "STRIKE",
        text,
    )

    result = service.assess_incident(text, incident)

    assert result.overall_outcome == POTENTIAL_SUPPLY_CHAIN_IMPACT
    assert result.qualifies_as_incident is False
    assert result.confidence == LOW
    assert result.review_required is True


def test_future_export_ban_is_potential_impact(service):
    text = (
        "The government announced a future export ban "
        "that will take effect next month."
    )

    incident = make_incident(
        text,
        "TRADE_RESTRICTION",
        text,
    )

    result = service.assess_incident(text, incident)

    assert result.overall_outcome == POTENTIAL_SUPPLY_CHAIN_IMPACT
    assert result.qualifies_as_incident is False
    assert result.confidence == MEDIUM


def test_negated_disruption_is_not_confirmed(service):
    text = (
        "The port was not closed and cargo operations "
        "continued normally."
    )

    incident = make_incident(
        text,
        "PORT_DISRUPTION",
        text,
    )

    result = service.assess_incident(text, incident)

    assert result.overall_outcome == EVENT_ONLY
    assert result.qualifies_as_incident is False


def test_resolved_disruption_is_not_active_incident(service):
    text = (
        "Port operations were suspended earlier, "
        "but operations have resumed."
    )

    incident = make_incident(
        text,
        "PORT_DISRUPTION",
        text,
    )

    result = service.assess_incident(text, incident)

    assert result.overall_outcome == EVENT_ONLY
    assert result.qualifies_as_incident is False


def test_invalid_source_offset_fails_assessment(service):
    text = "Port operations were suspended."

    incident = make_incident(
        text,
        "PORT_DISRUPTION",
        text,
    )

    incident["evidence"][0]["start_offset"] = 5

    result = service.assess_incident(text, incident)

    assert result.assessment_status == ASSESSMENT_FAILED
    assert result.qualifies_as_incident is False


def test_modified_evidence_text_fails_validation(service):
    text = "Port operations were suspended."

    incident = make_incident(
        text,
        "PORT_DISRUPTION",
        text,
    )

    incident["evidence"][0]["evidence_text"] = (
        "Factory operations were suspended."
    )

    result = service.assess_incident(text, incident)

    assert result.assessment_status == ASSESSMENT_FAILED
    assert result.qualifies_as_incident is False


def test_non_acceptable_content_cannot_qualify(service):
    text = "Port operations were suspended."

    incident = make_incident(
        text,
        "PORT_DISRUPTION",
        text,
    )

    result = service.assess_incident(
        text,
        incident,
        content_quality_status="REVIEW_REQUIRED",
    )

    assert result.qualifies_as_incident is False
    assert result.overall_outcome == EVENT_ONLY


def test_multiple_incidents_are_assessed_independently(service):
    port_text = "Port operations were suspended."
    factory_text = "Production was halted at the factory."

    port_incident = make_incident(
        port_text,
        "PORT_DISRUPTION",
        port_text,
    )

    factory_incident = make_incident(
        factory_text,
        "FACTORY_SHUTDOWN",
        factory_text,
    )

    port_result = service.assess_incident(
        port_text,
        port_incident,
    )

    factory_result = service.assess_incident(
        factory_text,
        factory_incident,
    )

    assert (
        port_result.overall_outcome
        == CONFIRMED_SUPPLY_CHAIN_IMPACT
    )

    assert (
        factory_result.overall_outcome
        == CONFIRMED_SUPPLY_CHAIN_IMPACT
    )


def test_confirmed_assessment_contains_all_required_evidence(service):
    text = "Port operations were suspended following a workers strike."

    incident = make_incident(
        text,
        "PORT_DISRUPTION",
        text,
    )

    result = service.assess_incident(text, incident)

    evidence_types = {
        item.evidence_type
        for item in result.evidence
    }

    assert evidence_types == {
        EVENT_EVIDENCE,
        OPERATIONAL_EVIDENCE,
        IMPACT_EVIDENCE,
    }

    assert result.qualifies_as_incident is True


def test_all_assessment_evidence_offsets_match_source(service):
    text = "Port operations were suspended following a workers strike."

    incident = make_incident(
        text,
        "PORT_DISRUPTION",
        text,
    )

    result = service.assess_incident(text, incident)

    for item in result.evidence:
        assert item.start_offset is not None
        assert item.end_offset is not None

        assert (
            text[item.start_offset:item.end_offset]
            == item.text
        )


def test_multiple_spaces_preserve_operational_evidence_offsets(service):
    text = "Port  operations were suspended following a workers strike."

    incident = make_incident(
        text,
        "PORT_DISRUPTION",
        text,
    )

    result = service.assess_incident(text, incident)

    operational_evidence = next(
        item
        for item in result.evidence
        if item.evidence_type == OPERATIONAL_EVIDENCE
    )

    assert operational_evidence.text == "Port  operations"

    assert (
        text[
            operational_evidence.start_offset:
            operational_evidence.end_offset
        ]
        == operational_evidence.text
    )


def test_confirmed_assessment_requires_persistence_eligibility(service):
    text = "Production was halted at the factory following an equipment failure."

    incident = make_incident(
        text,
        "FACTORY_SHUTDOWN",
        text,
    )

    result = service.assess_incident(text, incident)

    assert result.overall_outcome == CONFIRMED_SUPPLY_CHAIN_IMPACT
    assert result.qualifies_as_incident is True

    evidence_types = {
        item.evidence_type
        for item in result.evidence
    }

    assert {
        EVENT_EVIDENCE,
        OPERATIONAL_EVIDENCE,
        IMPACT_EVIDENCE,
    }.issubset(evidence_types)
