export type OperationalFreshnessStatus = 'FRESH' | 'STALE' | 'UNKNOWN';

export interface OperationalSource {
  mode: 'LOCAL_SAMPLE' | 'LIVE_SOURCE' | string;
  path: string;
  dataset_hash: string;
  loaded_at: string;
  latest_record_at: string | null;
  freshness_status: OperationalFreshnessStatus;
  age_days: number | null;
  stale_after_days: number;
  warnings: string[];
}

export interface OperationalValidation {
  status: 'VALID' | 'VALID_WITH_WARNINGS' | 'INVALID' | string;
  errors: Array<Record<string, unknown>>;
  warnings: Array<Record<string, unknown>>;
  checked_collections: number;
  checked_records: number;
}

export interface OperationalSummary {
  source: OperationalSource;
  validation: OperationalValidation;
  counts: Record<string, number>;
  inventory: {
    positions: number;
    available_quantity_total: number;
    low_stock_positions: number;
  };
  shipments: {
    total: number;
    delayed: number;
    route_recorded?: number;
    route_missing?: number;
    by_transport_mode?: Record<string, number>;
    average_transit_days?: number | null;
  };
  orders: { total: number; open: number };
  production: { orders: number; active_orders: number; planned_quantity: number };
  risk: { events: number; open: number };
}

export interface OperationalSupplier {
  supplierId: string;
  name: string;
  country?: string;
  status?: string;
  riskCategory?: string;
}

export interface OperationalInventory {
  inventoryId: string;
  productId: string;
  locationId: string;
  onHandQuantity: number;
  reservedQuantity: number;
  reorderPoint?: number;
  reorderLevel?: number;
  availableQuantity: number;
  lowStock: boolean;
  lastUpdated?: string;
}

export interface OperationalShipment {
  shipmentId: string;
  purchaseOrderId?: string;
  status?: string;
  originCountry?: string;
  transportMode?: string;
  routeCode?: string;
  plannedDepartureDate?: string;
  actualDepartureDate?: string;
  plannedArrivalDate?: string;
  destinationLocationId?: string;
  estimatedArrivalDate?: string;
  actualArrivalDate?: string;
  transitDays?: number | null;
  scheduleVarianceDays?: number | null;
  routeCoverageStatus?: string;
}

export interface OperationalSupplierListResponse {
  total: number;
  suppliers: OperationalSupplier[];
}

export interface OperationalInventoryListResponse {
  total: number;
  inventory: OperationalInventory[];
}

export interface OperationalShipmentListResponse {
  total: number;
  shipments: OperationalShipment[];
}
