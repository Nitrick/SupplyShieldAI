from datetime import datetime, timezone
from typing import Any


class OperationalExposureService:
    """
    Collects traceable operational evidence for an incident correlation.

    This service is intentionally read-only and deterministic:
    - It does not write to SQLite.
    - It does not change the existing shortage-risk engine.
    - It does not assign exposure levels or risk severity.
    - Inventory freshness applies only to inventory.lastUpdated.
    """

    REVIEW_MATCH_TYPES = {
        "SUPPLIER_COUNTRY",
        "COMMODITY_COUNTRY",
    }

    def assess(
        self,
        candidate: dict[str, Any],
        operational_data: dict[str, Any],
        *,
        as_of: datetime | None = None,
        max_inventory_age_days: int | None = None,
    ) -> dict[str, Any]:

        if max_inventory_age_days is not None and max_inventory_age_days < 0:
            raise ValueError("max_inventory_age_days cannot be negative.")

        if as_of is not None:
            as_of = self._aware(as_of)

        evidence: list[dict[str, Any]] = []
        seen: set[tuple[str, str, str]] = set()

        collection_issues: list[str] = []

        def rows(collection: str) -> list[dict[str, Any]]:
            if collection not in operational_data:
                collection_issues.append(
                    f"Required collection '{collection}' is missing."
                )
                return []

            value = operational_data[collection]
            if not isinstance(value, list):
                collection_issues.append(
                    f"Collection '{collection}' is not a valid list."
                )
                return []

            metadata = operational_data.get("_collection_metadata", {})
            if isinstance(metadata, dict):
                entry = metadata.get(collection)
                if isinstance(entry, dict):
                    status = str(entry.get("status", "")).upper()
                    if status in {"INCOMPLETE", "FAILED", "MISSING", "UNAVAILABLE"}:
                        collection_issues.append(
                            f"Collection '{collection}' status is {status}."
                        )

            return value

        def add(source: str, reference_id: Any, evidence_type: str,
                details: dict[str, Any]) -> None:
            if reference_id is None:
                return
            reference = str(reference_id)
            key = (source, reference, evidence_type)
            if key in seen:
                return
            seen.add(key)
            evidence.append({
                "source": source,
                "source_reference_id": reference,
                "evidence_type": evidence_type,
                "details": details,
            })

        suppliers = rows("suppliers")
        products = rows("products")
        supplier_products = rows("supplierProducts")
        purchase_orders = rows("purchaseOrders")
        shipments = rows("shipments")
        inventory = rows("inventory")
        locations = rows("locations")
        bom = rows("billOfMaterials")
        production_orders = rows("productionOrders")

        entity_type = str(candidate.get("entity_type", "")).upper()
        entity_id = candidate.get("entity_id")
        entity_name = candidate.get("entity_name")
        match_type = str(candidate.get("match_type", "")).upper()

        supplier_by_id = {
            item.get("supplierId"): item for item in suppliers
            if item.get("supplierId") is not None
        }
        product_by_id = {
            item.get("productId"): item for item in products
            if item.get("productId") is not None
        }
        po_by_id = {
            item.get("purchaseOrderId"): item for item in purchase_orders
            if item.get("purchaseOrderId") is not None
        }

        related_product_ids: set[str] = set()
        related_po_ids: set[str] = set()
        related_supplier_ids: set[str] = set()
        related_finished_product_ids: set[str] = set()
        related_location_ids: set[str] = set()

        if entity_type == "SUPPLIER":
            supplier = supplier_by_id.get(entity_id)
            if supplier:
                related_supplier_ids.add(str(entity_id))
                add("SUPPLIER", entity_id, "SUPPLIER_RECORD", {
                    "name": supplier.get("name"),
                    "country": supplier.get("country"),
                    "status": supplier.get("status"),
                })

            for link in supplier_products:
                if link.get("supplierId") == entity_id:
                    product_id = link.get("productId")
                    if product_id is not None:
                        related_product_ids.add(str(product_id))
                    add("SUPPLIER", link.get("supplierProductId"),
                        "SUPPLIER_PRODUCT_LINK", {
                            "supplierId": link.get("supplierId"),
                            "productId": product_id,
                            "leadTimeDays": link.get("leadTimeDays"),
                        })

            for po in purchase_orders:
                if po.get("supplierId") == entity_id:
                    po_id = po.get("purchaseOrderId")
                    if po_id is not None:
                        related_po_ids.add(str(po_id))
                    add("SUPPLIER", po_id, "PURCHASE_ORDER", {
                        "supplierId": po.get("supplierId"),
                        "status": po.get("status"),
                        "expectedDate": po.get("expectedDate"),
                    })

        elif entity_type == "PRODUCT":
            product = product_by_id.get(entity_id)
            if product:
                related_product_ids.add(str(entity_id))
                add("OPERATIONAL", entity_id, "PRODUCT_RECORD", {
                    "name": product.get("name"),
                    "category": product.get("category"),
                    "sku": product.get("sku"),
                })

            for link in supplier_products:
                if link.get("productId") == entity_id:
                    supplier_id = link.get("supplierId")
                    if supplier_id is not None:
                        related_supplier_ids.add(str(supplier_id))
                    add("SUPPLIER", link.get("supplierProductId"),
                        "SUPPLIER_PRODUCT_LINK", {
                            "supplierId": supplier_id,
                            "productId": entity_id,
                            "leadTimeDays": link.get("leadTimeDays"),
                        })

            for po in purchase_orders:
                po_items = po.get("items", [])
                contains_product = (
                    po.get("productId") == entity_id
                    or any(
                        item.get("productId") == entity_id
                        for item in po_items if isinstance(item, dict)
                    )
                )
                if contains_product:
                    po_id = po.get("purchaseOrderId")
                    if po_id is not None:
                        related_po_ids.add(str(po_id))
                    if po.get("supplierId") is not None:
                        related_supplier_ids.add(str(po["supplierId"]))
                    add("SUPPLIER", po_id, "PRODUCT_PURCHASE_ORDER", {
                        "supplierId": po.get("supplierId"),
                        "status": po.get("status"),
                        "expectedDate": po.get("expectedDate"),
                    })

            for component in bom:
                if component.get("componentProductId") == entity_id:
                    finished_id = component.get("finishedProductId")
                    if finished_id is not None:
                        related_finished_product_ids.add(str(finished_id))
                    add("PRODUCTION", component.get("billOfMaterialId")
                        or f"{component.get('finishedProductId')}:{entity_id}",
                        "BOM_COMPONENT_DEPENDENCY", {
                            "componentProductId": entity_id,
                            "finishedProductId": finished_id,
                            "quantityPerUnit": component.get("quantityPerUnit"),
                        })

        elif entity_type == "LOCATION":
            related_location_ids.add(str(entity_id))
            location = next(
                (item for item in locations
                 if item.get("locationId") == entity_id),
                None,
            )
            if location:
                add("OPERATIONAL", entity_id, "LOCATION_RECORD", {
                    "name": location.get("name"),
                    "type": location.get("type"),
                    "country": location.get("country"),
                })

        elif entity_type == "SHIPMENT":
            shipment = next(
                (item for item in shipments
                 if item.get("shipmentId") == entity_id),
                None,
            )
            if shipment:
                po_id = shipment.get("purchaseOrderId")
                if po_id is not None:
                    related_po_ids.add(str(po_id))
                destination = shipment.get("destinationLocationId")
                if destination is not None:
                    related_location_ids.add(str(destination))
                for item in shipment.get("items", []):
                    if isinstance(item, dict) and item.get("productId") is not None:
                        related_product_ids.add(str(item["productId"]))
                add("SHIPMENT", entity_id, "SHIPMENT_RECORD", {
                    "purchaseOrderId": po_id,
                    "status": shipment.get("status"),
                    "destinationLocationId": destination,
                    "estimatedArrivalDate": shipment.get("estimatedArrivalDate"),
                    "actualArrivalDate": shipment.get("actualArrivalDate"),
                    "items": shipment.get("items", []),
                })
            else:
                # A missing shipment record is not silently treated as a match.
                pass

        else:
            raise ValueError(f"Unsupported entity_type: {entity_type!r}")

        # Resolve purchase orders to suppliers, regardless of the starting entity.
        for po_id in list(related_po_ids):
            po = po_by_id.get(po_id)
            if po and po.get("supplierId") is not None:
                related_supplier_ids.add(str(po["supplierId"]))

        # Trace purchase orders to shipments and their product lines.
        for shipment in shipments:
            shipment_po_id = shipment.get("purchaseOrderId")
            if shipment_po_id is not None and str(shipment_po_id) in related_po_ids:
                shipment_id = shipment.get("shipmentId")
                add("SHIPMENT", shipment_id, "PURCHASE_ORDER_SHIPMENT", {
                    "purchaseOrderId": shipment_po_id,
                    "status": shipment.get("status"),
                    "destinationLocationId": shipment.get("destinationLocationId"),
                    "estimatedArrivalDate": shipment.get("estimatedArrivalDate"),
                    "items": shipment.get("items", []),
                })
                for item in shipment.get("items", []):
                    if isinstance(item, dict) and item.get("productId") is not None:
                        related_product_ids.add(str(item["productId"]))

        # Include supplier and product records discovered through relationships.
        for supplier_id in related_supplier_ids:
            # The root supplier already has SUPPLIER_RECORD evidence.
            if (
                entity_type == "SUPPLIER"
                and str(supplier_id) == str(entity_id)
            ):
                continue

            supplier = supplier_by_id.get(supplier_id)
            if supplier:
                add("SUPPLIER", supplier_id, "RELATED_SUPPLIER_RECORD", {
                    "name": supplier.get("name"),
                    "country": supplier.get("country"),
                    "status": supplier.get("status"),
                })

        for product_id in related_product_ids:
            product = product_by_id.get(product_id)
            if product:
                add("OPERATIONAL", product_id, "RELATED_PRODUCT_RECORD", {
                    "name": product.get("name"),
                    "category": product.get("category"),
                    "sku": product.get("sku"),
                })

        # Location-driven shipment links are collected before inventory so
        # their product lines can contribute relevant inventory evidence.
        for shipment in shipments:
            destination = shipment.get("destinationLocationId")
            if destination is not None and str(destination) in related_location_ids:
                add("SHIPMENT", shipment.get("shipmentId"),
                    "LOCATION_DESTINATION_SHIPMENT", {
                        "status": shipment.get("status"),
                        "purchaseOrderId": shipment.get("purchaseOrderId"),
                        "items": shipment.get("items", []),
                    })
                for item in shipment.get("items", []):
                    if isinstance(item, dict) and item.get("productId") is not None:
                        related_product_ids.add(str(item["productId"]))

        # Inventory is collected for directly and indirectly related products,
        # and for location correlations.
        relevant_inventory = []
        for item in inventory:
            product_id = item.get("productId")
            location_id = item.get("locationId")
            product_match = (
                product_id is not None and str(product_id) in related_product_ids
            )
            location_match = (
                location_id is not None and str(location_id) in related_location_ids
            )
            if product_match or location_match:
                relevant_inventory.append(item)
                add("INVENTORY", item.get("inventoryId")
                    or f"{product_id}:{location_id}",
                    "INVENTORY_POSITION", {
                        "productId": product_id,
                        "locationId": location_id,
                        "onHandQuantity": item.get("onHandQuantity"),
                        "reservedQuantity": item.get("reservedQuantity"),
                        "reorderLevel": item.get("reorderLevel"),
                        "lastUpdated": item.get("lastUpdated"),
                    })

        for production in production_orders:
            production_location = production.get("locationId")
            production_product = production.get("productId")
            if (
                production_location is not None
                and str(production_location) in related_location_ids
            ) or (
                production_product is not None
                and str(production_product) in related_finished_product_ids
            ):
                add("PRODUCTION", production.get("productionOrderId"),
                    "PRODUCTION_ORDER", {
                        "productId": production_product,
                        "locationId": production_location,
                        "status": production.get("status"),
                        "plannedQuantity": production.get("plannedQuantity"),
                        "plannedStartDate": production.get("plannedStartDate"),
                        "plannedEndDate": production.get("plannedEndDate"),
                    })

        # For a component-product correlation, trace dependent finished goods
        # to their production orders.
        for production in production_orders:
            if (
                production.get("productId") is not None
                and str(production["productId"]) in related_finished_product_ids
            ):
                add("PRODUCTION", production.get("productionOrderId"),
                    "BOM_DEPENDENT_PRODUCTION_ORDER", {
                        "productId": production.get("productId"),
                        "locationId": production.get("locationId"),
                        "status": production.get("status"),
                        "plannedQuantity": production.get("plannedQuantity"),
                    })

        # For a shipment correlation, resolve its purchase order and supplier.
        for po_id in related_po_ids:
            po = po_by_id.get(po_id)
            if po:
                add("SUPPLIER", po_id, "SHIPMENT_PURCHASE_ORDER", {
                    "supplierId": po.get("supplierId"),
                    "status": po.get("status"),
                    "expectedDate": po.get("expectedDate"),
                })

        review_reasons = []
        incident_status = str(candidate.get("incident_status", "")).upper()
        correlation_status = str(
            candidate.get("correlation_status", "")
        ).upper()
        strength = str(candidate.get("strength", "")).upper()

        if incident_status != "CONFIRMED":
            review_reasons.append("Incident is not confirmed.")
        if correlation_status != "MATCHED":
            review_reasons.append("Entity correlation is not confirmed as matched.")
        if candidate.get("ambiguous"):
            review_reasons.append("Correlation is ambiguous.")
        if match_type in self.REVIEW_MATCH_TYPES:
            review_reasons.append(
                f"{match_type} is contextual evidence and requires human review."
            )
        if strength in {"WEAK", "MODERATE"}:
            review_reasons.append(
                f"{strength.lower().capitalize()} correlation strength requires review."
            )

        if entity_type == "SUPPLIER" and entity_id not in supplier_by_id:
            review_reasons.append(
                "Supplier identity record is missing from operational data."
            )

        if review_reasons:
            assessment_status = "REVIEW_REQUIRED"
        elif entity_type == "SUPPLIER" and collection_issues:
            assessment_status = "PENDING"
        elif entity_type == "SUPPLIER" and not any(
            item["evidence_type"] not in {
                "SUPPLIER_RECORD",
                "RELATED_SUPPLIER_RECORD",
            }
            for item in evidence
        ):
            assessment_status = "NO_OPERATIONAL_LINKS"
        elif not evidence:
            assessment_status = "NO_OPERATIONAL_LINKS"
        else:
            assessment_status = "EVIDENCE_COLLECTED"

        freshness = self._inventory_freshness(
            relevant_inventory,
            as_of=as_of,
            max_age_days=max_inventory_age_days,
        )

        return {
            "incident_id": candidate.get("incident_id"),
            "entity_type": entity_type,
            "entity_id": entity_id,
            "entity_name": entity_name,
            "incident_status": incident_status or None,
            "correlation_status": correlation_status or None,
            "match_type": match_type or None,
            "match_strength": strength or None,
            "assessment_status": assessment_status,
            "review_reasons": review_reasons,
            "evidence_count": len(evidence),
            "evidence": evidence,
            "inventory_freshness": freshness,
            "exposure_level": None,
            "risk_severity": None,
            "risk_assessment_deferred": True,
            "limitations": [
                "Inventory freshness describes inventory.lastUpdated only.",
                "Purchase orders, shipments and production records have no "
                "validated common freshness timestamp in this assessment.",
                "Route and port matching is not performed because route data "
                "is not available in the current operational model.",
            ],
        }

    @staticmethod
    def _aware(value: datetime) -> datetime:
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)

    @classmethod
    def _parse_timestamp(cls, value: Any) -> datetime | None:
        if not isinstance(value, str) or not value.strip():
            return None
        try:
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
            return cls._aware(parsed)
        except (TypeError, ValueError):
            return None

    @classmethod
    def _inventory_freshness(
        cls,
        inventory_rows: list[dict[str, Any]],
        *,
        as_of: datetime | None,
        max_age_days: int | None,
    ) -> dict[str, Any]:

        if not inventory_rows:
            return {
                "status": "NOT_APPLICABLE",
                "record_count": 0,
                "max_age_days": max_age_days,
                "as_of": as_of.isoformat() if as_of else None,
                "oldest_age_days": None,
                "missing_timestamp_count": 0,
            }

        if as_of is None or max_age_days is None:
            return {
                "status": "UNVERIFIED",
                "record_count": len(inventory_rows),
                "max_age_days": max_age_days,
                "as_of": as_of.isoformat() if as_of else None,
                "oldest_age_days": None,
                "missing_timestamp_count": sum(
                    1 for row in inventory_rows
                    if not cls._parse_timestamp(row.get("lastUpdated"))
                ),
            }

        ages = []
        missing = 0
        for row in inventory_rows:
            updated_at = cls._parse_timestamp(row.get("lastUpdated"))
            if updated_at is None:
                missing += 1
                continue
            ages.append((as_of - updated_at).total_seconds() / 86400)

        oldest_age = max(ages) if ages else None
        stale = (
            missing > 0
            or oldest_age is None
            or oldest_age > max_age_days
            or any(age < 0 for age in ages)
        )

        return {
            "status": "STALE" if stale else "CURRENT",
            "record_count": len(inventory_rows),
            "max_age_days": max_age_days,
            "as_of": as_of.isoformat(),
            "oldest_age_days": round(oldest_age, 2) if oldest_age is not None else None,
            "missing_timestamp_count": missing,
        }



