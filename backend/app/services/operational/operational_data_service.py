from __future__ import annotations

import hashlib
import json

from datetime import datetime, timezone
from typing import Any

from app.core.config import settings
from app.repositories.operational_repository import (
    load_operational_data,
    reload_operational_data,
)


class OperationalDataService:
    """Validate and summarize the local operational supply-chain model.

    This service is deliberately read-only. It does not make planning
    decisions, change inventory, place orders, or infer missing facts.
    """

    REQUIRED_COLLECTIONS = (
        "suppliers",
        "products",
        "supplierProducts",
        "locations",
        "inventory",
        "purchaseOrders",
        "shipments",
        "productionOrders",
        "billOfMaterials",
    )

    ID_FIELDS = {
        "suppliers": "supplierId",
        "products": "productId",
        "supplierProducts": "supplierProductId",
        "locations": "locationId",
        "inventory": "inventoryId",
        "inventoryTransactions": "transactionId",
        "purchaseOrders": "purchaseOrderId",
        "shipments": "shipmentId",
        "customers": "customerId",
        "customerOrders": "customerOrderId",
        "productionOrders": "productionOrderId",
        "billOfMaterials": "bomId",
        "demandAllocations": "allocationId",
        "riskEvents": "riskEventId",
        "impactAssessments": "assessmentId",
        "recoveryOptions": "recoveryOptionId",
        "evidenceDocuments": "documentId",
    }

    TIMESTAMP_FIELDS = (
        "lastUpdated",
        "occurredAt",
        "orderDate",
        "expectedDeliveryDate",
        "dispatchDate",
        "plannedDepartureDate",
        "actualDepartureDate",
        "plannedArrivalDate",
        "estimatedArrivalDate",
        "actualArrivalDate",
        "requiredDeliveryDate",
        "plannedStartDate",
        "plannedEndDate",
        "detectedAt",
        "assessedAt",
        "documentDate",
        "allocationDate",
    )

    def snapshot(self, *, refresh: bool = False) -> dict[str, Any]:
        data = reload_operational_data() if refresh else load_operational_data()
        validation = self.validate(data)
        freshness = self._freshness(data)
        counts = {
            collection: len(value)
            for collection, value in data.items()
            if isinstance(value, list)
        }

        return {
            "source": {
                "mode": "LOCAL_SAMPLE",
                "path": str(settings.operational_data_path),
                "dataset_hash": self._dataset_hash(data),
                "loaded_at": datetime.now(timezone.utc).isoformat(),
                "latest_record_at": freshness["latest_record_at"],
                "freshness_status": freshness["status"],
                "age_days": freshness["age_days"],
                "stale_after_days": settings.operational_stale_after_days,
                "warnings": freshness["warnings"],
            },
            "validation": validation,
            "counts": counts,
            "inventory": self._inventory_summary(data),
            "shipments": self._shipment_summary(data),
            "orders": self._order_summary(data),
            "production": self._production_summary(data),
            "risk": self._risk_summary(data),
        }

    def suppliers(self, *, status: str | None = None) -> list[dict[str, Any]]:
        rows = self._collection("suppliers")
        if status:
            normalized = status.strip().lower()
            rows = [
                row for row in rows
                if str(row.get("status", "")).lower() == normalized
            ]
        return rows

    def inventory(
        self,
        *,
        product_id: str | None = None,
        location_id: str | None = None,
        low_stock_only: bool = False,
    ) -> list[dict[str, Any]]:
        rows = self._collection("inventory")
        result = []

        for row in rows:
            if product_id and row.get("productId") != product_id:
                continue
            if location_id and row.get("locationId") != location_id:
                continue

            available = self._number(row.get("onHandQuantity")) - self._number(
                row.get("reservedQuantity")
            )
            reorder_point = row.get("reorderPoint", row.get("reorderLevel"))
            low_stock = (
                reorder_point is not None
                and available <= self._number(reorder_point)
            )

            result.append({
                **row,
                "availableQuantity": round(available, 2),
                "lowStock": low_stock,
            })

        return [row for row in result if not low_stock_only or row["lowStock"]]

    def shipments(self, *, status: str | None = None) -> list[dict[str, Any]]:
        rows = self._collection("shipments")
        purchase_orders = {
            str(row.get("purchaseOrderId")): row
            for row in self._collection("purchaseOrders")
            if row.get("purchaseOrderId")
        }

        if status:
            normalized = status.strip().lower()
            rows = [
                row for row in rows
                if str(row.get("status", "")).lower() == normalized
            ]

        result = []
        for row in rows:
            enriched = dict(row)
            purchase_order = purchase_orders.get(
                str(row.get("purchaseOrderId"))
            )
            planned_arrival = (
                row.get("plannedArrivalDate")
                or (purchase_order or {}).get("expectedDeliveryDate")
            )
            dispatch = (
                row.get("actualDepartureDate")
                or row.get("dispatchDate")
            )
            estimated_arrival = row.get("estimatedArrivalDate")

            enriched["plannedArrivalDate"] = planned_arrival
            enriched["transitDays"] = self._days_between(
                estimated_arrival,
                dispatch,
            )
            enriched["scheduleVarianceDays"] = self._days_between(
                estimated_arrival,
                planned_arrival,
            )
            enriched["routeCoverageStatus"] = (
                "ROUTE_RECORDED"
                if row.get("routeCode") or row.get("transportMode")
                else "ROUTE_NOT_RECORDED"
            )
            result.append(enriched)

        return result

    def purchase_orders(self, *, status: str | None = None) -> list[dict[str, Any]]:
        rows = self._collection("purchaseOrders")
        if status:
            normalized = status.strip().lower()
            rows = [
                row for row in rows
                if str(row.get("status", "")).lower() == normalized
            ]
        return rows

    def validate(self, data: dict[str, Any]) -> dict[str, Any]:
        errors: list[dict[str, Any]] = []
        warnings: list[dict[str, Any]] = []

        if not isinstance(data, dict):
            return {
                "status": "INVALID",
                "errors": [{"code": "DATASET_NOT_OBJECT", "message": "Dataset must be an object."}],
                "warnings": [],
                "checked_collections": 0,
            }

        collections: dict[str, list[dict[str, Any]]] = {}
        for collection in self.REQUIRED_COLLECTIONS:
            value = data.get(collection)
            if value is None:
                errors.append({
                    "code": "MISSING_COLLECTION",
                    "collection": collection,
                    "message": f"Required collection '{collection}' is missing.",
                })
                continue
            if not isinstance(value, list):
                errors.append({
                    "code": "COLLECTION_NOT_LIST",
                    "collection": collection,
                    "message": f"Collection '{collection}' must be a list.",
                })
                continue
            collections[collection] = [row for row in value if isinstance(row, dict)]
            if len(collections[collection]) != len(value):
                errors.append({
                    "code": "RECORD_NOT_OBJECT",
                    "collection": collection,
                    "message": f"Collection '{collection}' contains a non-object record.",
                })

        ids: dict[str, set[str]] = {}
        for collection, field in self.ID_FIELDS.items():
            rows = data.get(collection)
            if not isinstance(rows, list):
                continue
            seen: set[str] = set()
            ids[collection] = seen
            for index, row in enumerate(rows):
                if not isinstance(row, dict):
                    continue
                value = row.get(field)
                if value is None and collection == "billOfMaterials":
                    value = row.get("billOfMaterialId")
                if value is None or not str(value).strip():
                    errors.append({
                        "code": "MISSING_ID",
                        "collection": collection,
                        "record_index": index,
                        "message": f"Record in '{collection}' is missing '{field}'.",
                    })
                    continue
                normalized = str(value)
                if normalized in seen:
                    errors.append({
                        "code": "DUPLICATE_ID",
                        "collection": collection,
                        "record_id": normalized,
                        "message": f"Duplicate ID '{normalized}' in '{collection}'.",
                    })
                seen.add(normalized)

        self._validate_reference(
            data.get("supplierProducts"), "supplierId", ids.get("suppliers", set()),
            "UNKNOWN_SUPPLIER", errors,
        )
        self._validate_reference(
            data.get("supplierProducts"), "productId", ids.get("products", set()),
            "UNKNOWN_PRODUCT", errors,
        )
        self._validate_reference(
            data.get("inventory"), "productId", ids.get("products", set()),
            "UNKNOWN_INVENTORY_PRODUCT", errors,
        )
        self._validate_reference(
            data.get("inventory"), "locationId", ids.get("locations", set()),
            "UNKNOWN_INVENTORY_LOCATION", errors,
        )
        self._validate_reference(
            data.get("purchaseOrders"), "supplierId", ids.get("suppliers", set()),
            "UNKNOWN_ORDER_SUPPLIER", errors,
        )
        self._validate_nested_reference(
            data.get("purchaseOrders"), "items", "productId",
            ids.get("products", set()), "UNKNOWN_ORDER_PRODUCT", errors,
        )
        self._validate_reference(
            data.get("shipments"), "purchaseOrderId", ids.get("purchaseOrders", set()),
            "UNKNOWN_SHIPMENT_ORDER", errors,
        )
        self._validate_reference(
            data.get("shipments"), "destinationLocationId", ids.get("locations", set()),
            "UNKNOWN_SHIPMENT_LOCATION", errors,
        )
        self._validate_nested_reference(
            data.get("shipments"), "items", "productId",
            ids.get("products", set()), "UNKNOWN_SHIPMENT_PRODUCT", errors,
        )
        self._validate_reference(
            data.get("productionOrders"), "productId", ids.get("products", set()),
            "UNKNOWN_PRODUCTION_PRODUCT", errors,
        )
        self._validate_reference(
            data.get("productionOrders"), "locationId", ids.get("locations", set()),
            "UNKNOWN_PRODUCTION_LOCATION", errors,
        )
        self._validate_reference(
            data.get("billOfMaterials"), "finishedProductId", ids.get("products", set()),
            "UNKNOWN_BOM_FINISHED_PRODUCT", errors,
        )
        self._validate_reference(
            data.get("billOfMaterials"), "componentProductId", ids.get("products", set()),
            "UNKNOWN_BOM_COMPONENT_PRODUCT", errors,
        )

        if not data.get("_collection_metadata"):
            warnings.append({
                "code": "MISSING_COLLECTION_METADATA",
                "message": "Dataset has no source-level collection metadata.",
            })

        if errors:
            status = "INVALID"
        elif warnings:
            status = "VALID_WITH_WARNINGS"
        else:
            status = "VALID"

        return {
            "status": status,
            "errors": errors,
            "warnings": warnings,
            "checked_collections": len(collections),
            "checked_records": sum(len(rows) for rows in collections.values()),
        }

    def _collection(self, name: str) -> list[dict[str, Any]]:
        data = load_operational_data()
        value = data.get(name, [])
        return value if isinstance(value, list) else []

    @staticmethod
    def _validate_reference(
        rows: Any,
        field: str,
        known_ids: set[str],
        code: str,
        errors: list[dict[str, Any]],
    ) -> None:
        if not isinstance(rows, list):
            return
        for index, row in enumerate(rows):
            if not isinstance(row, dict) or row.get(field) is None:
                continue
            value = str(row[field])
            if value not in known_ids:
                errors.append({
                    "code": code,
                    "record_index": index,
                    "record_id": value,
                    "message": f"'{field}' references unknown ID '{value}'.",
                })

    @staticmethod
    def _validate_nested_reference(
        rows: Any,
        nested_field: str,
        field: str,
        known_ids: set[str],
        code: str,
        errors: list[dict[str, Any]],
    ) -> None:
        if not isinstance(rows, list):
            return
        for index, row in enumerate(rows):
            if not isinstance(row, dict) or not isinstance(row.get(nested_field), list):
                continue
            for item in row[nested_field]:
                if not isinstance(item, dict) or item.get(field) is None:
                    continue
                value = str(item[field])
                if value not in known_ids:
                    errors.append({
                        "code": code,
                        "record_index": index,
                        "record_id": value,
                        "message": f"Nested '{field}' references unknown ID '{value}'.",
                    })

    def _freshness(self, data: dict[str, Any]) -> dict[str, Any]:
        timestamps: list[datetime] = []
        for value in data.values():
            if not isinstance(value, list):
                continue
            for row in value:
                if not isinstance(row, dict):
                    continue
                for field in self.TIMESTAMP_FIELDS:
                    parsed = self._parse_datetime(row.get(field))
                    if parsed:
                        timestamps.append(parsed)

        if not timestamps:
            return {
                "status": "UNKNOWN",
                "latest_record_at": None,
                "age_days": None,
                "warnings": ["No recognized record timestamp was found."],
            }

        latest = max(timestamps)
        age_days = max(0, round((datetime.now(timezone.utc) - latest).total_seconds() / 86400, 2))
        status = (
            "FRESH"
            if age_days <= settings.operational_stale_after_days
            else "STALE"
        )
        warnings = [] if status == "FRESH" else [
            f"Operational records are {age_days} days old; live freshness is not established."
        ]
        return {
            "status": status,
            "latest_record_at": latest.isoformat(),
            "age_days": age_days,
            "warnings": warnings,
        }

    def _inventory_summary(self, data: dict[str, Any]) -> dict[str, Any]:
        rows = data.get("inventory", [])
        available_total = 0.0
        low_stock = 0
        for row in rows if isinstance(rows, list) else []:
            if not isinstance(row, dict):
                continue
            available = self._number(row.get("onHandQuantity")) - self._number(row.get("reservedQuantity"))
            available_total += available
            point = row.get("reorderPoint", row.get("reorderLevel"))
            if point is not None and available <= self._number(point):
                low_stock += 1
        return {
            "positions": len(rows) if isinstance(rows, list) else 0,
            "available_quantity_total": round(available_total, 2),
            "low_stock_positions": low_stock,
        }

    def _shipment_summary(self, data: dict[str, Any]) -> dict[str, Any]:
        rows = data.get("shipments", [])
        delayed = sum(
            1 for row in rows if isinstance(row, dict)
            and str(row.get("status", "")).lower() in {"delayed", "late", "exception"}
        ) if isinstance(rows, list) else 0

        modes: dict[str, int] = {}
        route_recorded = 0
        transit_days: list[float] = []
        if isinstance(rows, list):
            purchase_orders = {
                str(row.get("purchaseOrderId")): row
                for row in data.get("purchaseOrders", [])
                if isinstance(row, dict) and row.get("purchaseOrderId")
            }
            for row in rows:
                if not isinstance(row, dict):
                    continue
                mode = str(row.get("transportMode") or "NOT_RECORDED").upper()
                modes[mode] = modes.get(mode, 0) + 1
                if row.get("routeCode") or row.get("transportMode"):
                    route_recorded += 1
                order = purchase_orders.get(str(row.get("purchaseOrderId")))
                planned = row.get("plannedArrivalDate") or (order or {}).get("expectedDeliveryDate")
                transit = self._days_between(
                    row.get("estimatedArrivalDate"),
                    row.get("actualDepartureDate") or row.get("dispatchDate"),
                )
                if transit is not None:
                    transit_days.append(transit)

        return {
            "total": len(rows) if isinstance(rows, list) else 0,
            "delayed": delayed,
            "route_recorded": route_recorded,
            "route_missing": (
                (len(rows) - route_recorded)
                if isinstance(rows, list) else 0
            ),
            "by_transport_mode": modes,
            "average_transit_days": round(sum(transit_days) / len(transit_days), 2)
            if transit_days else None,
        }

    def _order_summary(self, data: dict[str, Any]) -> dict[str, Any]:
        rows = data.get("purchaseOrders", [])
        open_statuses = {"open", "confirmed", "in_transit", "partial", "delayed"}
        open_orders = sum(
            1 for row in rows if isinstance(row, dict)
            and str(row.get("status", "")).lower() in open_statuses
        ) if isinstance(rows, list) else 0
        return {"total": len(rows) if isinstance(rows, list) else 0, "open": open_orders}

    def _production_summary(self, data: dict[str, Any]) -> dict[str, Any]:
        rows = data.get("productionOrders", [])
        planned_quantity = sum(
            self._number(row.get("plannedQuantity"))
            for row in rows if isinstance(row, dict)
        ) if isinstance(rows, list) else 0
        active = sum(
            1 for row in rows if isinstance(row, dict)
            and str(row.get("status", "")).lower() in {"planned", "released", "in_progress"}
        ) if isinstance(rows, list) else 0
        return {
            "orders": len(rows) if isinstance(rows, list) else 0,
            "active_orders": active,
            "planned_quantity": round(planned_quantity, 2),
        }

    def _risk_summary(self, data: dict[str, Any]) -> dict[str, Any]:
        rows = data.get("riskEvents", [])
        open_risks = sum(
            1 for row in rows if isinstance(row, dict)
            and str(row.get("status", "")).lower() not in {"closed", "resolved", "cancelled"}
        ) if isinstance(rows, list) else 0
        return {"events": len(rows) if isinstance(rows, list) else 0, "open": open_risks}

    @staticmethod
    def _dataset_hash(data: dict[str, Any]) -> str:
        payload = json.dumps(data, sort_keys=True, separators=(",", ":")).encode("utf-8")
        return hashlib.sha256(payload).hexdigest()

    @staticmethod
    def _number(value: Any) -> float:
        try:
            return float(value or 0)
        except (TypeError, ValueError):
            return 0.0

    @staticmethod
    def _parse_datetime(value: Any) -> datetime | None:
        if not isinstance(value, str) or not value.strip():
            return None
        try:
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
            return parsed.replace(tzinfo=timezone.utc) if parsed.tzinfo is None else parsed.astimezone(timezone.utc)
        except ValueError:
            return None

    @classmethod
    def _days_between(cls, later: Any, earlier: Any) -> float | None:
        later_value = cls._parse_datetime(later)
        earlier_value = cls._parse_datetime(earlier)
        if later_value is None or earlier_value is None:
            return None
        return round((later_value - earlier_value).total_seconds() / 86400, 2)
