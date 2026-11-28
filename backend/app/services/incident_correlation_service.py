"""Deterministic, explainable GDELT-to-operational entity correlation."""

import json
import re
from collections import defaultdict
from typing import Any

MATCHING_RULE_VERSION = "INCIDENT-ENTITY-MATCH-1.0"

_RULE_PRIORITY = {
    "EXACT_ENTITY": 1,
    "COMMODITY_COUNTRY": 2,
    "EXACT_LOCATION": 3,
    "SUPPLIER_COUNTRY": 4,
}

_STRENGTH = {
    "EXACT_ENTITY": "STRONG",
    "COMMODITY_COUNTRY": "MODERATE",
    "EXACT_LOCATION": "STRONG",
    "SUPPLIER_COUNTRY": "WEAK",
}


def _normalise(value: Any) -> str:
    if value is None:
        return ""
    return re.sub(r"\s+", " ", str(value).strip().casefold())


def _items(value: Any) -> list:
    if value is None:
        return []
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except (ValueError, TypeError):
            return [value] if value.strip() else []
    if isinstance(value, (list, tuple, set)):
        return list(value)
    return [value]


def _incident_status(incident: dict) -> str:
    raw = (
        incident.get("incident_status")
        or incident.get("outcome")
        or incident.get("status")
        or incident.get("evidence_status")
        or ""
    )
    value = _normalise(raw).replace("-", "_").replace(" ", "_")

    if "potential" in value:
        return "POTENTIAL"
    if "event_only" in value or value == "event":
        return "EVENT_ONLY"
    if "confirm" in value:
        return "CONFIRMED"
    return "UNKNOWN"


def _is_active_supplier(supplier: dict) -> bool:
    status = _normalise(supplier.get("status"))
    return status in ("", "active", "approved", "enabled")


def _entity_type(value: Any) -> str:
    value = _normalise(value).replace("-", "_").replace(" ", "_")
    aliases = {
        "supplier": "SUPPLIER",
        "vendor": "SUPPLIER",
        "product": "PRODUCT",
        "commodity": "PRODUCT",
        "location": "LOCATION",
        "facility": "LOCATION",
        "shipment": "SHIPMENT",
    }
    return aliases.get(value, "")


def _affected_entities(incident: dict) -> list[dict]:
    raw = (
        incident.get("affected_entities")
        if incident.get("affected_entities") is not None
        else incident.get("affected_entities_json")
    )

    result = []
    for item in _items(raw):
        if isinstance(item, dict):
            name = (
                item.get("name")
                or item.get("entity_name")
                or item.get("entity")
                or item.get("value")
                or item.get("id")
                or item.get("entity_id")
            )
            kind = (
                item.get("entity_type")
                or item.get("type")
                or item.get("category")
            )
            if name:
                result.append({
                    "name": str(name),
                    "type": _entity_type(kind),
                })
        elif item:
            result.append({"name": str(item), "type": ""})
    return result


def _commodities(incident: dict) -> list[str]:
    raw = (
        incident.get("commodities")
        if incident.get("commodities") is not None
        else incident.get("commodities_json")
    )
    values = []
    for item in _items(raw):
        if isinstance(item, dict):
            item = (
                item.get("name")
                or item.get("commodity")
                or item.get("product")
                or ""
            )
        value = _normalise(item)
        if value:
            values.append(value)
    return list(dict.fromkeys(values))


def _contains_exact_phrase(text: Any, phrase: str) -> bool:
    """Match a complete phrase, not an arbitrary substring."""
    normalized_text = _normalise(text)
    if not normalized_text or not phrase:
        return False
    pattern = r"(?<!\w)" + re.escape(phrase) + r"(?!\w)"
    return re.search(pattern, normalized_text) is not None


class IncidentCorrelationService:
    """Pure correlation service. It does not persist data or assess risk."""

    def correlate_incident(
        self,
        incident: dict,
        operational_data: dict,
    ) -> list[dict]:
        if not isinstance(incident, dict):
            raise TypeError("incident must be a dictionary")
        if not isinstance(operational_data, dict):
            raise TypeError("operational_data must be a dictionary")

        incident_id = incident.get("incident_id") or incident.get("incidentId")
        if not incident_id:
            raise ValueError("incident_id is required")

        status = _incident_status(incident)

        # An event without a supply-chain impact must not create exposure.
        if status == "EVENT_ONLY":
            return []

        suppliers = [
            item for item in operational_data.get("suppliers", [])
            if isinstance(item, dict) and _is_active_supplier(item)
        ]
        products = [
            item for item in operational_data.get("products", [])
            if isinstance(item, dict)
        ]
        locations = [
            item for item in operational_data.get("locations", [])
            if isinstance(item, dict)
        ]
        shipments = [
            item for item in operational_data.get("shipments", [])
            if isinstance(item, dict)
        ]
        supplier_products = [
            item for item in operational_data.get("supplierProducts", [])
            if isinstance(item, dict)
        ]

        entity_collections = {
            "SUPPLIER": (
                suppliers, "supplierId", ("name",)
            ),
            "PRODUCT": (
                products, "productId", ("name", "sku", "category")
            ),
            "LOCATION": (
                locations, "locationId", ("name",)
            ),
            "SHIPMENT": (
                shipments, "shipmentId", ()
            ),
        }

        candidates: dict[tuple, dict] = {}

        def add_candidate(
            entity_type: str,
            entity: dict,
            match_type: str,
            evidence: list[dict],
            ambiguous: bool = False,
        ) -> None:
            id_fields = {
                "SUPPLIER": "supplierId",
                "PRODUCT": "productId",
                "LOCATION": "locationId",
                "SHIPMENT": "shipmentId",
            }
            entity_id = entity.get(id_fields[entity_type])
            if not entity_id:
                return

            name = entity.get("name") or str(entity_id)
            key = (entity_type, str(entity_id))
            existing = candidates.get(key)

            candidate = {
                "incident_id": str(incident_id),
                "entity_type": entity_type,
                "entity_id": str(entity_id),
                "entity_name": str(name),
                "incident_status": status,
                "match_type": match_type,
                "strength": _STRENGTH[match_type],
                "correlation_status": "REVIEW_REQUIRED",
                "matching_rule_version": MATCHING_RULE_VERSION,
                "ambiguous": ambiguous,
                "evidence": evidence,
            }

            if existing is None or (
                _RULE_PRIORITY[match_type]
                < _RULE_PRIORITY[existing["match_type"]]
            ):
                candidates[key] = candidate
            elif _RULE_PRIORITY[match_type] == _RULE_PRIORITY[
                existing["match_type"]
            ]:
                existing["evidence"].extend(evidence)
                existing["ambiguous"] = (
                    existing["ambiguous"] or ambiguous
                )

        affected = _affected_entities(incident)

        # Rule 1: exact entity ID or exact full name.
        for affected_entity in affected:
            target_name = _normalise(affected_entity["name"])
            target_type = affected_entity["type"]

            matches = []
            for kind, (collection, id_field, name_fields) in (
                entity_collections.items()
            ):
                if target_type and target_type != kind:
                    continue

                for entity in collection:
                    identifiers = [entity.get(id_field)]
                    identifiers.extend(
                        entity.get(field) for field in name_fields
                    )
                    if any(
                        target_name
                        and target_name == _normalise(value)
                        for value in identifiers
                    ):
                        matches.append((kind, entity))

            ambiguous = len(matches) > 1
            for kind, entity in matches:
                add_candidate(
                    kind,
                    entity,
                    "EXACT_ENTITY",
                    [{
                        "source": "GDELT",
                        "field": "affected_entities",
                        "value": affected_entity["name"],
                        "matched_field": "entity_id_or_name",
                    }],
                    ambiguous=ambiguous,
                )

        # Rule 2: commodity + country, through supplier-product links.
        event_country = _normalise(incident.get("event_country"))
        commodities = _commodities(incident)
        products_by_id = {
            str(item.get("productId")): item
            for item in products if item.get("productId")
        }
        suppliers_by_id = {
            str(item.get("supplierId")): item
            for item in suppliers if item.get("supplierId")
        }

        for link in supplier_products:
            product = products_by_id.get(str(link.get("productId")))
            supplier = suppliers_by_id.get(str(link.get("supplierId")))
            if not product or not supplier or not event_country:
                continue
            if _normalise(supplier.get("country")) != event_country:
                continue

            product_fields = (
                product.get("name"),
                product.get("sku"),
                product.get("category"),
            )
            matched_commodities = [
                commodity for commodity in commodities
                if any(
                    _contains_exact_phrase(field, commodity)
                    for field in product_fields
                )
            ]
            if not matched_commodities:
                continue

            add_candidate(
                "SUPPLIER",
                supplier,
                "COMMODITY_COUNTRY",
                [
                    {
                        "source": "GDELT",
                        "field": "commodities",
                        "value": matched_commodities,
                    },
                    {
                        "source": "OPERATIONAL",
                        "field": "supplierProducts",
                        "value": str(link.get("supplierProductId") or ""),
                        "product_id": str(link.get("productId")),
                    },
                    {
                        "source": "SUPPLIER",
                        "field": "country",
                        "value": supplier.get("country"),
                    },
                ],
            )

        # Rule 3: exact operating location name.
        event_location = _normalise(incident.get("event_location"))
        if event_location:
            matching_locations = [
                location for location in locations
                if event_location == _normalise(location.get("name"))
            ]
            ambiguous = len(matching_locations) > 1
            for location in matching_locations:
                add_candidate(
                    "LOCATION",
                    location,
                    "EXACT_LOCATION",
                    [{
                        "source": "GDELT",
                        "field": "event_location",
                        "value": incident.get("event_location"),
                        "matched_field": "location.name",
                    }],
                    ambiguous=ambiguous,
                )

        # Rule 4: country-only supplier exposure. This is weak evidence.
        if event_country:
            for supplier in suppliers:
                if _normalise(supplier.get("country")) == event_country:
                    add_candidate(
                        "SUPPLIER",
                        supplier,
                        "SUPPLIER_COUNTRY",
                        [{
                            "source": "GDELT",
                            "field": "event_country",
                            "value": incident.get("event_country"),
                            "matched_field": "supplier.country",
                            "limitation": (
                                "Geographic overlap only; does not prove "
                                "that this supplier is affected."
                            ),
                        }],
                    )

        results = list(candidates.values())

        for candidate in results:
            if status == "CONFIRMED" and not candidate["ambiguous"]:
                candidate["correlation_status"] = "MATCHED"
            else:
                candidate["correlation_status"] = "REVIEW_REQUIRED"

            candidate["explanation"] = self._explain(candidate)

        return sorted(
            results,
            key=lambda item: (
                _RULE_PRIORITY[item["match_type"]],
                item["entity_type"],
                item["entity_id"],
            ),
        )

    @staticmethod
    def _explain(candidate: dict) -> str:
        explanations = {
            "EXACT_ENTITY": "An exact operational entity ID or full-name match was found.",
            "COMMODITY_COUNTRY": (
                "The incident commodity matches an operational product "
                "linked to a supplier in the incident country."
            ),
            "EXACT_LOCATION": (
                "The incident location exactly matches an operational location."
            ),
            "SUPPLIER_COUNTRY": (
                "The supplier shares the incident country. This is weak "
                "geographic exposure and does not prove direct impact."
            ),
        }
        return explanations[candidate["match_type"]]