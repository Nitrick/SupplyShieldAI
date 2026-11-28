
import json
import sys
from collections import defaultdict
from pathlib import Path
from datetime import datetime, timezone

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SCHEMA_PATH = PROJECT_ROOT / "schemas" / "operational-data.schema.json"
DATA_PATH = PROJECT_ROOT / "data" / "interim" / "operational-sample.json"


class OperationalDataValidator:
    def __init__(self, data):
        self.data = data
        self.errors = []
        self.warnings = []

        self.indexes = {}
        self._build_indexes()

    def add_error(self, message):
        self.errors.append(message)

    def add_warning(self, message):
        self.warnings.append(message)

    def _build_indexes(self):
        entity_keys = {
            "suppliers": "supplierId",
            "products": "productId",
            "locations": "locationId",
            "customers": "customerId",
            "purchaseOrders": "purchaseOrderId",
            "shipments": "shipmentId",
            "customerOrders": "customerOrderId",
            "productionOrders": "productionOrderId",
            "riskEvents": "riskEventId",
            "inventory": "inventoryId",
            "demandAllocations": "allocationId",
            "recoveryOptions": "recoveryOptionId",
            "evidenceDocuments": "documentId"
        }

        for collection, key in entity_keys.items():
            self.indexes[collection] = {
                item[key]: item
                for item in self.data.get(collection, [])
            }

    def validate_references(self):
        """Validate references between operational entities."""

        def exists(collection, identifier):
            return identifier in self.indexes.get(collection, {})

        for item in self.data.get("supplierProducts", []):
            if not exists("suppliers", item["supplierId"]):
                self.add_error(
                    f"SupplierProduct {item['supplierProductId']} "
                    f"references missing supplier {item['supplierId']}"
                )

            if not exists("products", item["productId"]):
                self.add_error(
                    f"SupplierProduct {item['supplierProductId']} "
                    f"references missing product {item['productId']}"
                )

        for item in self.data.get("inventory", []):
            if not exists("products", item["productId"]):
                self.add_error(
                    f"Inventory {item['inventoryId']} references "
                    f"missing product {item['productId']}"
                )

            if not exists("locations", item["locationId"]):
                self.add_error(
                    f"Inventory {item['inventoryId']} references "
                    f"missing location {item['locationId']}"
                )

            if item.get("reservedQuantity", 0) > item["onHandQuantity"]:
                self.add_error(
                    f"Inventory {item['inventoryId']} has reservations "
                    f"greater than on-hand stock"
                )

        for item in self.data.get("purchaseOrders", []):
            if not exists("suppliers", item["supplierId"]):
                self.add_error(
                    f"Purchase order {item['purchaseOrderId']} "
                    f"references missing supplier"
                )

            self._validate_item_products(
                item.get("items", []),
                f"Purchase order {item['purchaseOrderId']}"
            )

        for item in self.data.get("shipments", []):
            po_id = item.get("purchaseOrderId")

            if po_id and not exists("purchaseOrders", po_id):
                self.add_error(
                    f"Shipment {item['shipmentId']} references "
                    f"missing purchase order {po_id}"
                )

            self._validate_item_products(
                item.get("items", []),
                f"Shipment {item['shipmentId']}"
            )

        for item in self.data.get("customerOrders", []):
            if not exists("customers", item["customerId"]):
                self.add_error(
                    f"Customer order {item['customerOrderId']} "
                    f"references missing customer"
                )

            self._validate_item_products(
                item.get("items", []),
                f"Customer order {item['customerOrderId']}"
            )

        for item in self.data.get("productionOrders", []):
            if not exists("products", item["productId"]):
                self.add_error(
                    f"Production order {item['productionOrderId']} "
                    f"references missing product"
                )

            customer_order_id = item.get("customerOrderId")

            if customer_order_id and not exists(
                "customerOrders", customer_order_id
            ):
                self.add_error(
                    f"Production order {item['productionOrderId']} "
                    f"references missing customer order"
                )

            if (
                item.get("demandSource") == "customer_order"
                and not customer_order_id
            ):
                self.add_error(
                    f"Production order {item['productionOrderId']} "
                    f"has customer_order demand source but no customerOrderId"
                )

        for item in self.data.get("billOfMaterials", []):
            for field in ("finishedProductId", "componentProductId"):
                if not exists("products", item[field]):
                    self.add_error(
                        f"BOM {item['bomId']} references missing "
                        f"product {item[field]}"
                    )

        for item in self.data.get("demandAllocations", []):
            if not exists("products", item["productId"]):
                self.add_error(
                    f"Allocation {item['allocationId']} references "
                    f"missing product"
                )

            location_id = item.get("locationId")
            if location_id and not exists("locations", location_id):
                self.add_error(
                    f"Allocation {item['allocationId']} references "
                    f"missing location"
                )

            reference_id = item["demandReferenceId"]
            demand_type = item["demandType"]

            target_collection = {
                "customer_order": "customerOrders",
                "production_order": "productionOrders"
            }.get(demand_type)

            if target_collection and not exists(
                target_collection, reference_id
            ):
                self.add_error(
                    f"Allocation {item['allocationId']} references "
                    f"missing {target_collection} record {reference_id}"
                )

        for item in self.data.get("riskEvents", []):
            for field, collection in (
                ("supplierId", "suppliers"),
                ("locationId", "locations")
            ):
                identifier = item.get(field)
                if identifier and not exists(collection, identifier):
                    self.add_error(
                        f"Risk event {item['riskEventId']} references "
                        f"missing {collection} record {identifier}"
                    )

        for item in self.data.get("impactAssessments", []):
            if not exists("riskEvents", item["riskEventId"]):
                self.add_error(
                    f"Impact assessment {item['assessmentId']} "
                    f"references missing risk event"
                )

            for product_id in item.get("affectedProductIds", []):
                if not exists("products", product_id):
                    self.add_error(
                        f"Impact assessment {item['assessmentId']} "
                        f"references missing product {product_id}"
                    )

        for item in self.data.get("recoveryOptions", []):
            if not exists("riskEvents", item["riskEventId"]):
                self.add_error(
                    f"Recovery option {item['recoveryOptionId']} "
                    f"references missing risk event"
                )

    def _validate_item_products(self, items, source):
        for item in items:
            if item["productId"] not in self.indexes["products"]:
                self.add_error(
                    f"{source} references missing product "
                    f"{item['productId']}"
                )

    def validate_inventory_ledger(self):
        """
        Reconcile stock movements with on-hand balances.

        Reservations are tracked separately and do not reduce
        physical on-hand quantity.
        """

        movements = defaultdict(float)
        reservations = defaultdict(float)
        ledger_keys = defaultdict(list)

        for transaction in self.data.get("inventoryTransactions", []):
            key = (
                transaction["productId"],
                transaction["locationId"]
            )

            quantity = transaction["quantity"]
            transaction_type = transaction["transactionType"]

            if transaction_type in ("receipt", "transfer_in"):
                movements[key] += quantity

            elif transaction_type in ("issue", "transfer_out"):
                movements[key] -= quantity

            elif transaction_type == "reservation":
                reservations[key] += quantity

            elif transaction_type == "release":
                reservations[key] -= quantity

            elif transaction_type == "adjustment":
                # Adjustment direction must be explicit in a future
                # ledger contract. Do not guess whether it is positive
                # or negative.
                self.add_warning(
                    f"Transaction {transaction['transactionId']} "
                    f"is an adjustment; direction is not modeled yet"
                )

            ledger_keys[key].append(transaction)

        for inventory in self.data.get("inventory", []):
            key = (
                inventory["productId"],
                inventory["locationId"]
            )

            if key not in ledger_keys:
                self.add_warning(
                    f"Inventory {inventory['inventoryId']} has no "
                    f"transaction history; ledger reconciliation skipped"
                )
                continue

            calculated = movements[key]
            actual = inventory["onHandQuantity"]

            if abs(calculated - actual) > 0.000001:
                self.add_error(
                    f"Inventory {inventory['inventoryId']} ledger mismatch: "
                    f"calculated on-hand={calculated}, stored on-hand={actual}"
                )

            calculated_reserved = reservations[key]
            actual_reserved = inventory.get("reservedQuantity", 0)

            if calculated_reserved < -0.000001:
                self.add_error(
                    f"Inventory {inventory['inventoryId']} has "
                    f"more releases than reservations"
                )

            if abs(calculated_reserved - actual_reserved) > 0.000001:
                self.add_error(
                    f"Inventory {inventory['inventoryId']} reservation "
                    f"mismatch: ledger={calculated_reserved}, "
                    f"stored={actual_reserved}"
                )

    def validate_purchase_and_shipment_quantities(self):
        """Check shipment quantities against their purchase orders."""

        purchase_orders = self.indexes["purchaseOrders"]

        for shipment in self.data.get("shipments", []):
            po_id = shipment.get("purchaseOrderId")

            if not po_id or po_id not in purchase_orders:
                continue

            po = purchase_orders[po_id]

            ordered = defaultdict(float)
            shipped = defaultdict(float)

            for item in po.get("items", []):
                ordered[item["productId"]] += item["quantity"]

            for item in shipment.get("items", []):
                shipped[item["productId"]] += item["quantity"]

            for product_id, quantity in shipped.items():
                if quantity > ordered.get(product_id, 0):
                    self.add_error(
                        f"Shipment {shipment['shipmentId']} ships "
                        f"{quantity} of {product_id}, exceeding PO quantity "
                        f"{ordered.get(product_id, 0)}"
                    )

    def validate_bom_and_demand(self):
        """
        Calculate raw material requirements.

        Customer-linked production is not counted as a second
        finished-goods demand. Forecast production remains additional
        demand.
        """

        bom = self.data.get("billOfMaterials", [])
        requirements = defaultdict(float)

        customer_orders = self.indexes["customerOrders"]

        for production in self.data.get("productionOrders", []):
            if production.get("status") in ("cancelled", "completed"):
                continue

            source = production.get("demandSource")

            if source == "customer_order":
                order_id = production.get("customerOrderId")
                order = customer_orders.get(order_id)

                if order:
                    matching_quantity = sum(
                        item["quantity"]
                        for item in order.get("items", [])
                        if item["productId"] == production["productId"]
                    )

                    if matching_quantity == 0:
                        self.add_warning(
                            f"Production {production['productionOrderId']} "
                            f"is linked to an order without a matching "
                            f"product line"
                        )

                    if production["plannedQuantity"] > matching_quantity:
                        self.add_warning(
                            f"Production {production['productionOrderId']} "
                            f"exceeds its linked customer order quantity; "
                            f"verify whether the excess is intentional"
                        )

            for component in bom:
                if component["finishedProductId"] == production["productId"]:
                    requirements[component["componentProductId"]] += (
                        production["plannedQuantity"]
                        * component["quantityPerUnit"]
                    )

        return dict(requirements)

    def calculate_inventory_position(self, demand_requirements):
        """Calculate current physical availability and raw-material gaps."""

        inventory_position = {}

        for inventory in self.data.get("inventory", []):
            key = (
                inventory["productId"],
                inventory["locationId"]
            )

            available = (
                inventory["onHandQuantity"]
                - inventory.get("reservedQuantity", 0)
            )

            inventory_position[key] = {
                "onHand": inventory["onHandQuantity"],
                "reserved": inventory.get("reservedQuantity", 0),
                "available": available
            }

        print("\nINVENTORY POSITION")

        for key, position in inventory_position.items():
            product_id, location_id = key

            print(
                f"  {product_id} @ {location_id}: "
                f"on-hand={position['onHand']}, "
                f"reserved={position['reserved']}, "
                f"available={position['available']}"
            )

        print("\nBOM-BASED RAW MATERIAL REQUIREMENTS")

        for product_id, required in demand_requirements.items():
            total_available = sum(
                value["available"]
                for (pid, _), value in inventory_position.items()
                if pid == product_id
            )

            shortage = max(0, required - total_available)

            print(
                f"  {product_id}: required={required}, "
                f"available={total_available}, "
                f"shortage={shortage}"
            )

    def run(self):
        print("\nRunning operational business-rule validation...\n")

        self.validate_references()
        self.validate_inventory_ledger()
        self.validate_purchase_and_shipment_quantities()

        requirements = self.validate_bom_and_demand()
        self.calculate_inventory_position(requirements)

        print("\nVALIDATION SUMMARY")
        print(f"Errors: {len(self.errors)}")
        print(f"Warnings: {len(self.warnings)}")

        if self.warnings:
            print("\nWARNINGS")
            for warning in self.warnings:
                print(f"  WARNING: {warning}")

        if self.errors:
            print("\nERRORS")
            for error in self.errors:
                print(f"  ERROR: {error}")

        return len(self.errors) == 0


def validate_schema(data):
    from jsonschema import Draft202012Validator, FormatChecker

    with SCHEMA_PATH.open("r", encoding="utf-8-sig") as file:
        schema = json.load(file)

    validator = Draft202012Validator(
        schema,
        format_checker=FormatChecker()
    )

    errors = sorted(
        validator.iter_errors(data),
        key=lambda error: list(map(str, error.absolute_path))
    )

    if errors:
        print("SCHEMA VALIDATION FAILED")
        for error in errors:
            path = ".".join(map(str, error.absolute_path))
            print(f"  {path}: {error.message}")

        return False

    print("Schema validation: PASSED")
    return True


def main():
    print("SUPPLYSHIELD AI - OPERATIONAL DATA VALIDATOR")
    print("=" * 55)

    try:
        with DATA_PATH.open("r", encoding="utf-8-sig") as file:
            data = json.load(file)

        print(f"Dataset: {DATA_PATH.name}")

        if not validate_schema(data):
            sys.exit(1)

        validator = OperationalDataValidator(data)
        success = validator.run()

        if not success:
            sys.exit(1)

        print("\nOverall result: PASSED")

    except FileNotFoundError as error:
        print(f"File not found: {error.filename}")
        sys.exit(1)

    except json.JSONDecodeError as error:
        print(
            f"Invalid JSON at line {error.lineno}, "
            f"column {error.colno}: {error.msg}"
        )
        sys.exit(1)


if __name__ == "__main__":
    main()
