from pipelines.inventory_projection import InventoryProjectionEngine

from app.repositories.operational_repository import load_operational_data


class OperationalService:

    def get_inventory_projection(self):
        data = load_operational_data()

        engine = InventoryProjectionEngine(data)
        shortages = engine.run(verbose=False)

        return {
            "shortageCount": len(shortages),
            "shortageEvents": shortages,
            "projectedInventory": [
                {
                    "productId": product_id,
                    "locationId": location_id,
                    "projectedQuantity": round(quantity, 2),
                }
                for (product_id, location_id), quantity
                in sorted(engine.stock.items())
            ],
        }