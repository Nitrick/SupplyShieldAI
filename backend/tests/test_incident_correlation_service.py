import pytest

from app.services.incident_correlation_service import (
    IncidentCorrelationService,
    MATCHING_RULE_VERSION,
)


@pytest.fixture
def operational_data():
    return {
        "suppliers": [
            {
                "supplierId": "SUP-001",
                "name": "Global Raw Materials Ltd",
                "country": "India",
                "status": "active",
            },
            {
                "supplierId": "SUP-002",
                "name": "Reliable Components Inc",
                "country": "Germany",
                "status": "active",
            },
            {
                "supplierId": "SUP-003",
                "name": "Inactive Steel Supplier",
                "country": "India",
                "status": "inactive",
            },
        ],
        "products": [
            {
                "productId": "RM-001",
                "name": "Industrial Steel",
                "sku": "STEEL-001",
                "category": "raw_material",
            },
            {
                "productId": "RM-002",
                "name": "Copper Wire",
                "sku": "COPPER-002",
                "category": "raw_material",
            },
        ],
        "supplierProducts": [
            {
                "supplierProductId": "SP-001",
                "supplierId": "SUP-001",
                "productId": "RM-001",
            },
            {
                "supplierProductId": "SP-002",
                "supplierId": "SUP-003",
                "productId": "RM-001",
            },
            {
                "supplierProductId": "SP-003",
                "supplierId": "SUP-002",
                "productId": "RM-002",
            },
        ],
        "locations": [
            {
                "locationId": "LOC-001",
                "name": "Ahmedabad Manufacturing Plant",
                "country": "India",
            },
        ],
        "shipments": [
            {"shipmentId": "SHIP-001", "status": "delayed"},
        ],
    }


@pytest.fixture
def service():
    return IncidentCorrelationService()


def make_incident(**overrides):
    incident = {
        "incident_id": "INC-001",
        "evidence_status": "confirmed",
        "event_country": "India",
        "event_location": "Ahmedabad Manufacturing Plant",
        "affected_entities_json": [],
        "commodities_json": [],
    }
    incident.update(overrides)
    return incident


def test_empty_operational_data_returns_no_candidates(service):
    result = service.correlate_incident(
        make_incident(),
        {},
    )
    assert result == []


def test_exact_supplier_name_match(service, operational_data):
    result = service.correlate_incident(
        make_incident(
            affected_entities=[
                {"type": "supplier", "name": "Global Raw Materials Ltd"}
            ],
            event_country="",
            event_location="",
        ),
        operational_data,
    )

    assert len(result) == 1
    assert result[0]["entity_id"] == "SUP-001"
    assert result[0]["match_type"] == "EXACT_ENTITY"
    assert result[0]["strength"] == "STRONG"
    assert result[0]["correlation_status"] == "MATCHED"


def test_exact_id_match_is_supported(service, operational_data):
    result = service.correlate_incident(
        make_incident(
            affected_entities=["SUP-001"],
            event_country="",
            event_location="",
        ),
        operational_data,
    )

    assert len(result) == 1
    assert result[0]["entity_id"] == "SUP-001"
    assert result[0]["match_type"] == "EXACT_ENTITY"


def test_commodity_and_country_match_supplier(service, operational_data):
    result = service.correlate_incident(
        make_incident(
            commodities=["Industrial Steel"],
            event_location="",
        ),
        operational_data,
    )

    commodity_matches = [
        item for item in result
        if item["match_type"] == "COMMODITY_COUNTRY"
    ]

    assert len(commodity_matches) == 1
    assert commodity_matches[0]["entity_id"] == "SUP-001"
    assert commodity_matches[0]["correlation_status"] == "MATCHED"


def test_unrelated_commodity_does_not_match(service, operational_data):
    result = service.correlate_incident(
        make_incident(
            commodities=["Lithium"],
            event_location="",
        ),
        operational_data,
    )

    assert not any(
        item["match_type"] == "COMMODITY_COUNTRY"
        for item in result
    )


def test_unrelated_country_does_not_create_supplier_exposure(
    service, operational_data
):
    result = service.correlate_incident(
        make_incident(
            event_country="Japan",
            event_location="",
        ),
        operational_data,
    )

    assert not any(
        item["match_type"] in ("COMMODITY_COUNTRY", "SUPPLIER_COUNTRY")
        for item in result
    )


def test_inactive_supplier_is_excluded(service, operational_data):
    result = service.correlate_incident(
        make_incident(
            affected_entities=["Inactive Steel Supplier"],
            commodities=["Industrial Steel"],
            event_location="",
        ),
        operational_data,
    )

    assert not any(item["entity_id"] == "SUP-003" for item in result)


def test_exact_location_match(service, operational_data):
    result = service.correlate_incident(
        make_incident(event_country="", affected_entities=[]),
        operational_data,
    )

    location_matches = [
        item for item in result
        if item["match_type"] == "EXACT_LOCATION"
    ]

    assert len(location_matches) == 1
    assert location_matches[0]["entity_id"] == "LOC-001"


def test_country_only_match_is_weak_and_explained(service, operational_data):
    result = service.correlate_incident(
        make_incident(event_location="", affected_entities=[]),
        operational_data,
    )

    supplier_match = next(
        item for item in result
        if item["entity_id"] == "SUP-001"
        and item["match_type"] == "SUPPLIER_COUNTRY"
    )

    assert supplier_match["strength"] == "WEAK"
    assert "does not prove" in supplier_match["explanation"]


def test_potential_incident_requires_review(service, operational_data):
    result = service.correlate_incident(
        make_incident(
            outcome="POTENTIAL_SUPPLY_CHAIN_IMPACT",
            affected_entities=["Global Raw Materials Ltd"],
            event_country="",
            event_location="",
        ),
        operational_data,
    )

    assert len(result) == 1
    assert result[0]["incident_status"] == "POTENTIAL"
    assert result[0]["correlation_status"] == "REVIEW_REQUIRED"


def test_event_only_incident_creates_no_correlations(service, operational_data):
    result = service.correlate_incident(
        make_incident(
            outcome="EVENT_ONLY",
            affected_entities=["Global Raw Materials Ltd"],
            commodities=["Industrial Steel"],
        ),
        operational_data,
    )

    assert result == []


def test_ambiguous_exact_names_require_review(service, operational_data):
    operational_data["suppliers"].append({
        "supplierId": "SUP-004",
        "name": "Global Raw Materials Ltd",
        "country": "India",
        "status": "active",
    })

    result = service.correlate_incident(
        make_incident(
            affected_entities=["Global Raw Materials Ltd"],
            event_country="",
            event_location="",
        ),
        operational_data,
    )

    assert len(result) == 2
    assert all(item["ambiguous"] for item in result)
    assert all(
        item["correlation_status"] == "REVIEW_REQUIRED"
        for item in result
    )


def test_partial_name_does_not_match(service, operational_data):
    result = service.correlate_incident(
        make_incident(
            affected_entities=["Global Raw"],
            event_country="",
            event_location="",
        ),
        operational_data,
    )

    assert result == []


def test_matching_rule_version_is_returned(service, operational_data):
    result = service.correlate_incident(
        make_incident(
            affected_entities=["Global Raw Materials Ltd"],
            event_country="",
            event_location="",
        ),
        operational_data,
    )

    assert result[0]["matching_rule_version"] == MATCHING_RULE_VERSION


def test_missing_incident_id_is_rejected(service, operational_data):
    with pytest.raises(ValueError, match="incident_id"):
        service.correlate_incident(
            {"evidence_status": "confirmed"},
            operational_data,
        )