from datetime import datetime, timezone

import pytest

from app.services.operational_exposure_service import OperationalExposureService


@pytest.fixture
def service():
    return OperationalExposureService()


@pytest.fixture
def data():
    return {
        "suppliers": [
            {"supplierId": "SUP-1", "name": "Steel Supplier", "country": "India", "status": "active"}
        ],
        "products": [
            {"productId": "RM-1", "name": "Steel", "category": "raw_material", "sku": "STEEL-1"},
            {"productId": "FG-1", "name": "Pump", "category": "finished_good", "sku": "PUMP-1"},
        ],
        "supplierProducts": [
            {"supplierProductId": "SP-1", "supplierId": "SUP-1", "productId": "RM-1", "leadTimeDays": 10}
        ],
        "purchaseOrders": [
            {"purchaseOrderId": "PO-1", "supplierId": "SUP-1", "status": "open", "expectedDate": "2026-11-25"}
        ],
        "shipments": [
            {
                "shipmentId": "SHIP-1",
                "purchaseOrderId": "PO-1",
                "status": "delayed",
                "destinationLocationId": "LOC-1",
                "estimatedArrivalDate": "2026-11-28",
                "items": [{"productId": "RM-1", "quantity": 100}],
            }
        ],
        "inventory": [
            {
                "inventoryId": "INV-1",
                "productId": "RM-1",
                "locationId": "LOC-1",
                "onHandQuantity": 100,
                "reservedQuantity": 20,
                "reorderLevel": 30,
                "lastUpdated": "2026-11-20T08:00:00Z",
            }
        ],
        "locations": [
            {"locationId": "LOC-1", "name": "Factory", "type": "factory"}
        ],
        "billOfMaterials": [
            {
                "billOfMaterialId": "BOM-1",
                "finishedProductId": "FG-1",
                "componentProductId": "RM-1",
                "quantityPerUnit": 2,
            }
        ],
        "productionOrders": [
            {
                "productionOrderId": "PROD-1",
                "productId": "FG-1",
                "locationId": "LOC-1",
                "status": "planned",
                "plannedQuantity": 20,
                "plannedStartDate": "2026-11-25",
                "plannedEndDate": "2026-12-01",
            }
        ],
    }


def candidate(entity_type="SUPPLIER", entity_id="SUP-1", **overrides):
    value = {
        "incident_id": "INC-1",
        "entity_type": entity_type,
        "entity_id": entity_id,
        "entity_name": "Steel Supplier",
        "incident_status": "CONFIRMED",
        "correlation_status": "MATCHED",
        "match_type": "EXACT_ENTITY",
        "strength": "STRONG",
        "ambiguous": False,
    }
    value.update(overrides)
    return value


def test_supplier_traces_supplier_product_po_shipment_inventory(service, data):
    result = service.assess(candidate(), data)

    types = {item["evidence_type"] for item in result["evidence"]}
    assert "SUPPLIER_RECORD" in types
    assert "SUPPLIER_PRODUCT_LINK" in types
    assert "PURCHASE_ORDER" in types
    assert "PURCHASE_ORDER_SHIPMENT" in types
    assert "INVENTORY_POSITION" in types
    assert result["assessment_status"] == "EVIDENCE_COLLECTED"


def test_product_traces_inventory_bom_and_dependent_production(service, data):
    result = service.assess(candidate("PRODUCT", "RM-1"), data)

    types = {item["evidence_type"] for item in result["evidence"]}
    assert "INVENTORY_POSITION" in types
    assert "BOM_COMPONENT_DEPENDENCY" in types
    assert "BOM_DEPENDENT_PRODUCTION_ORDER" in types


def test_location_traces_inventory_shipments_and_production(service, data):
    result = service.assess(candidate("LOCATION", "LOC-1"), data)

    types = {item["evidence_type"] for item in result["evidence"]}
    assert "LOCATION_RECORD" in types
    assert "INVENTORY_POSITION" in types
    assert "LOCATION_DESTINATION_SHIPMENT" in types
    assert "PRODUCTION_ORDER" in types


def test_shipment_traces_shipment_and_purchase_order(service, data):
    result = service.assess(candidate("SHIPMENT", "SHIP-1"), data)

    types = {item["evidence_type"] for item in result["evidence"]}
    assert "SHIPMENT_RECORD" in types
    assert "SHIPMENT_PURCHASE_ORDER" in types
    assert "INVENTORY_POSITION" in types


@pytest.mark.parametrize(
    "overrides",
    [
        {"incident_status": "POTENTIAL"},
        {"correlation_status": "REVIEW_REQUIRED"},
        {"ambiguous": True},
        {"match_type": "SUPPLIER_COUNTRY"},
        {"match_type": "COMMODITY_COUNTRY"},
        {"strength": "WEAK"},
        {"strength": "MODERATE"},
    ],
)
def test_uncertain_correlations_require_review(service, data, overrides):
    result = service.assess(candidate(**overrides), data)
    assert result["assessment_status"] == "REVIEW_REQUIRED"
    assert result["risk_assessment_deferred"] is True
    assert result["risk_severity"] is None
    assert result["exposure_level"] is None


def test_no_matching_operational_links_is_reported(service):
    operational_data = {
        "suppliers": [
            {"supplierId": "SUP-1", "name": "Steel Supplier"}
        ],
        "products": [],
        "supplierProducts": [],
        "purchaseOrders": [],
        "shipments": [],
        "inventory": [],
        "locations": [],
        "billOfMaterials": [],
        "productionOrders": [],
    }
    result = service.assess(candidate(), operational_data)
    assert result["assessment_status"] == "NO_OPERATIONAL_LINKS"
    assert result["evidence_count"] == 1
    assert result["inventory_freshness"]["status"] == "NOT_APPLICABLE"


def test_inventory_freshness_is_unverified_without_explicit_policy(service, data):
    result = service.assess(candidate(), data)
    assert result["inventory_freshness"]["status"] == "UNVERIFIED"


def test_inventory_freshness_current_when_within_explicit_threshold(service, data):
    result = service.assess(
        candidate(),
        data,
        as_of=datetime(2026, 11, 22, tzinfo=timezone.utc),
        max_inventory_age_days=5,
    )
    assert result["inventory_freshness"]["status"] == "CURRENT"


def test_inventory_freshness_stale_when_over_explicit_threshold(service, data):
    result = service.assess(
        candidate(),
        data,
        as_of=datetime(2026, 11, 22, tzinfo=timezone.utc),
        max_inventory_age_days=1,
    )
    assert result["inventory_freshness"]["status"] == "STALE"


def test_missing_inventory_timestamp_is_stale_when_policy_is_configured(service, data):
    data["inventory"][0]["lastUpdated"] = None
    result = service.assess(
        candidate(),
        data,
        as_of=datetime(2026, 11, 22, tzinfo=timezone.utc),
        max_inventory_age_days=5,
    )
    assert result["inventory_freshness"]["status"] == "STALE"
    assert result["inventory_freshness"]["missing_timestamp_count"] == 1


def test_negative_freshness_threshold_is_rejected(service, data):
    with pytest.raises(ValueError):
        service.assess(candidate(), data, max_inventory_age_days=-1)


def test_assessment_never_assigns_risk_or_exposure_scores(service, data):
    result = service.assess(candidate(), data)
    assert result["exposure_level"] is None
    assert result["risk_severity"] is None
    assert result["risk_assessment_deferred"] is True


def test_route_and_port_matching_is_not_claimed(service, data):
    result = service.assess(candidate(), data)
    assert any("Route and port matching is not performed" in item
               for item in result["limitations"])


def test_location_shipment_products_are_included_before_inventory_scan(service, data):
    data["inventory"].append({
        "inventoryId": "INV-OTHER",
        "productId": "RM-1",
        "locationId": "LOC-OTHER",
        "onHandQuantity": 50,
        "reservedQuantity": 5,
        "reorderLevel": 10,
        "lastUpdated": "2026-11-20T08:00:00Z",
    })

    result = service.assess(candidate("LOCATION", "LOC-1"), data)

    inventory_evidence = [
        item for item in result["evidence"]
        if item["evidence_type"] == "INVENTORY_POSITION"
    ]

    # Shipment RM-1 is linked to LOC-1. The service also surfaces
    # the same product's inventory at another location as related context.
    assert any(
        item["details"]["locationId"] == "LOC-OTHER"
        for item in inventory_evidence
    )

# PHASE_6B_7_SUPPLIER_EVIDENCE_REGRESSION_TESTS

def test_supplier_identity_only_with_complete_relationship_search_is_no_links(
    service, data
):
    data["supplierProducts"] = []
    data["purchaseOrders"] = []
    data["shipments"] = []
    data["products"] = []
    data["inventory"] = []
    data["locations"] = []
    data["billOfMaterials"] = []
    data["productionOrders"] = []

    result = service.assess(candidate(), data)

    assert result["assessment_status"] == "NO_OPERATIONAL_LINKS"
    assert result["evidence_count"] == 1
    assert {
        item["evidence_type"] for item in result["evidence"]
    } == {"SUPPLIER_RECORD"}


def test_supplier_missing_relationship_collection_is_pending(service, data):
    del data["supplierProducts"]

    result = service.assess(candidate(), data)

    assert result["assessment_status"] == "PENDING"
    assert result["exposure_level"] is None
    assert result["risk_severity"] is None


def test_supplier_malformed_relationship_collection_is_pending(service, data):
    data["supplierProducts"] = "not-a-valid-collection"

    result = service.assess(candidate(), data)

    assert result["assessment_status"] == "PENDING"
    assert result["exposure_level"] is None
    assert result["risk_severity"] is None


def test_supplier_explicitly_incomplete_relationship_collection_is_pending(
    service, data
):
    data["_collection_metadata"] = {
        "supplierProducts": {"status": "INCOMPLETE"}
    }

    result = service.assess(candidate(), data)

    assert result["assessment_status"] == "PENDING"
    assert result["exposure_level"] is None
    assert result["risk_severity"] is None


def test_supplier_missing_identity_record_requires_review(service, data):
    data["suppliers"] = []

    result = service.assess(candidate(), data)

    assert result["assessment_status"] == "REVIEW_REQUIRED"
    assert any(
        "identity" in reason.lower() or "supplier" in reason.lower()
        for reason in result["review_reasons"]
    )
    assert result["exposure_level"] is None
    assert result["risk_severity"] is None

