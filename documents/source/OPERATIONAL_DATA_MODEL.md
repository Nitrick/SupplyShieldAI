# SupplyShield AI

# Operational Data Model and Business Rules



**Document Version:** 1.0

**Phase:** Phase 1 - Data Foundation

**Status:** Initial Design

**Project:** SupplyShield AI - Autonomous Supply Chain Risk and Recovery Platform



\---



# 1\. Purpose



The purpose of this document is to define the operational data foundation required by SupplyShield AI.



SupplyShield AI identifies supply-chain disruptions, evaluates their business impact, retrieves supporting evidence, compares possible recovery strategies, and produces explainable recommendations.



The operational data model must provide sufficient information to support this complete workflow.



The model must distinguish between:



\- Verified operational data

\- External contextual information

\- Synthetic operational data

\- AI-generated assessments and recommendations



Synthetic data must never be presented as verified real-world operational information.



# 2\. Approved Product Workflow



The platform follows this sequence:



1\. Risk Detection

2\. Impact Analysis

3\. RAG Evidence Retrieval

4\. Recovery Option Comparison

5\. Validation and Reporting



No stage should silently bypass the validation requirements of the preceding stages.



# 3\. Core Domain Entities



## 3.1 Supplier



Represents an organization that supplies products or materials.



| Field | Type | Required | Description |

|---|---|---|---|

| SupplierId | UUID | Yes | Unique supplier identifier |

| SupplierCode | String | Yes | Business-readable supplier code |

| Name | String | Yes | Supplier name |

| Country | String | Yes | Supplier country |

| Status | Enum | Yes | Active, Inactive, Suspended |

| RiskRating | Enum | No | Low, Medium, High, Critical |

| CreatedAt | UTC DateTime | Yes | Creation timestamp |

| UpdatedAt | UTC DateTime | Yes | Last modification timestamp |



Business rules:



\- SupplierCode must be unique.

\- Inactive or suspended suppliers cannot be selected for new sourcing recommendations without an explicit exception.

\- RiskRating is an assessment, not a permanent property of a supplier.

\- A supplier may supply multiple products.



## 3.2 Product



Represents a material, component, or finished product.



| Field | Type | Required | Description |

|---|---|---|---|

| ProductId | UUID | Yes | Unique product identifier |

| ProductCode | String | Yes | Unique product code |

| Name | String | Yes | Product name |

| Category | String | Yes | Product category |

| UnitOfMeasure | String | Yes | Units, kg, litres, etc. |

| UnitCost | Decimal | Yes | Reference cost per unit |

| CurrencyCode | String | Yes | ISO currency code |

| Criticality | Enum | Yes | Low, Medium, High, Critical |

| IsActive | Boolean | Yes | Whether product is active |



Business rules:



\- ProductCode must be unique.

\- UnitCost cannot be negative.

\- Currency must be explicitly identified.

\- Products may have multiple approved suppliers.



## 3.3 Supplier Product



Represents the relationship between suppliers and products.



| Field | Type | Required | Description |

|---|---|---|---|

| SupplierProductId | UUID | Yes | Unique relationship identifier |

| SupplierId | UUID | Yes | Supplier reference |

| ProductId | UUID | Yes | Product reference |

| SupplierUnitCost | Decimal | Yes | Supplier-specific unit cost |

| LeadTimeDays | Integer | Yes | Typical delivery lead time |

| MaximumCapacity | Decimal | No | Maximum supply capacity |

| IsApproved | Boolean | Yes | Whether supplier is approved |

| ValidFrom | UTC DateTime | Yes | Relationship start |

| ValidTo | UTC DateTime | No | Relationship end |



Business rules:



\- SupplierId and ProductId must reference existing records.

\- A supplier-product relationship must not be duplicated for the same validity period.

\- Alternative suppliers must be approved and capable of supplying the required product.

\- Lead time must be zero or greater.

\- Capacity must be positive when specified.



## 3.4 Location



Represents a warehouse, manufacturing facility, distribution center, or supplier location.



| Field | Type | Required | Description |

|---|---|---|---|

| LocationId | UUID | Yes | Unique location identifier |

| LocationCode | String | Yes | Business-readable code |

| Name | String | Yes | Location name |

| LocationType | Enum | Yes | Warehouse, Factory, Supplier, DistributionCenter |

| Country | String | Yes | Country |

| City | String | Yes | City |

| IsActive | Boolean | Yes | Location status |



Business rules:



\- LocationCode must be unique.

\- Inventory must belong to a valid location.

\- Inactive locations cannot receive new inventory allocations.



## 3.5 Inventory



Represents the stock position of a product at a particular location.



| Field | Type | Required | Description |

|---|---|---|---|

| InventoryId | UUID | Yes | Unique inventory identifier |

| ProductId | UUID | Yes | Product reference |

| LocationId | UUID | Yes | Location reference |

| QuantityOnHand | Decimal | Yes | Physical quantity |

| QuantityReserved | Decimal | Yes | Quantity already reserved |

| QuantityInTransit | Decimal | Yes | Incoming quantity |

| ReorderLevel | Decimal | Yes | Replenishment threshold |

| LastUpdatedAt | UTC DateTime | Yes | Inventory update timestamp |



Derived value:



AvailableQuantity = QuantityOnHand - QuantityReserved



Business rules:



\- Inventory quantities cannot be negative.

\- QuantityReserved cannot exceed QuantityOnHand.

\- QuantityInTransit must not be treated as available physical stock.

\- Inventory availability must be calculated using the relevant location and product.



## 3.6 Purchase Order



Represents a purchasing commitment between the business and a supplier.



| Field | Type | Required | Description |

|---|---|---|---|

| PurchaseOrderId | UUID | Yes | Unique purchase order identifier |

| PurchaseOrderNumber | String | Yes | Business-readable number |

| SupplierId | UUID | Yes | Supplier reference |

| OrderDate | UTC DateTime | Yes | Order creation date |

| RequestedDeliveryDate | UTC DateTime | Yes | Requested delivery date |

| Status | Enum | Yes | Draft, Submitted, Confirmed, PartiallyReceived, Received, Cancelled |

| CurrencyCode | String | Yes | Transaction currency |

| CreatedAt | UTC DateTime | Yes | Creation timestamp |



Business rules:



\- PurchaseOrderNumber must be unique.

\- Supplier must exist and be eligible for the transaction.

\- Requested delivery date cannot precede the order date.

\- Cancelled orders must not contribute to active demand calculations.



## 3.7 Purchase Order Item



Represents individual products and quantities within a purchase order.



| Field | Type | Required | Description |

|---|---|---|---|

| PurchaseOrderItemId | UUID | Yes | Unique item identifier |

| PurchaseOrderId | UUID | Yes | Purchase order reference |

| ProductId | UUID | Yes | Product reference |

| OrderedQuantity | Decimal | Yes | Quantity ordered |

| ReceivedQuantity | Decimal | Yes | Quantity received |

| UnitPrice | Decimal | Yes | Agreed price |

| CurrencyCode | String | Yes | Currency |



Business rules:



\- OrderedQuantity must be positive.

\- ReceivedQuantity cannot exceed OrderedQuantity unless an explicitly authorized over-delivery rule exists.

\- A purchase order may contain multiple items.

\- One item may be received through multiple shipments.



## 3.8 Shipment



Represents the transportation of goods associated with a purchase order.



| Field | Type | Required | Description |

|---|---|---|---|

| ShipmentId | UUID | Yes | Unique shipment identifier |

| PurchaseOrderId | UUID | Yes | Purchase order reference |

| SupplierId | UUID | Yes | Supplier reference |

| OriginLocationId | UUID | Yes | Origin location |

| DestinationLocationId | UUID | Yes | Destination location |

| CarrierName | String | No | Transportation provider |

| TrackingNumber | String | No | Tracking reference |

| PlannedDepartureAt | UTC DateTime | No | Planned departure |

| ActualDepartureAt | UTC DateTime | No | Actual departure |

| ExpectedArrivalAt | UTC DateTime | Yes | Current expected arrival |

| ActualArrivalAt | UTC DateTime | No | Actual arrival |

| Status | Enum | Yes | Planned, InTransit, Delayed, Delivered, Cancelled |



Business rules:



\- Every shipment must reference a valid purchase order.

\- ExpectedArrivalAt must be valid.

\- A shipment may contain multiple purchase order items.

\- Shipment quantities must be tracked at item level.

\- A delay must be evaluated against the applicable committed delivery date, not simply assumed from an estimated arrival date.



## 3.9 Shipment Item



Represents the products and quantities contained in a shipment.



| Field | Type | Required | Description |

|---|---|---|---|

| ShipmentItemId | UUID | Yes | Unique shipment item identifier |

| ShipmentId | UUID | Yes | Shipment reference |

| PurchaseOrderItemId | UUID | Yes | Purchase order item reference |

| ShippedQuantity | Decimal | Yes | Quantity shipped |

| ReceivedQuantity | Decimal | Yes | Quantity received |



Business rules:



\- ShippedQuantity must be positive.

\- ReceivedQuantity cannot be negative.

\- ReceivedQuantity cannot exceed ShippedQuantity without an approved exception.

\- Shipment quantities must be reconciled with purchase order quantities.



## 3.10 Risk Event



Represents an identified or forecast supply-chain disruption.



| Field | Type | Required | Description |

|---|---|---|---|

| RiskEventId | UUID | Yes | Unique risk identifier |

| RiskType | Enum | Yes | SupplierDelay, TransportationDisruption, InventoryShortage, SupplierFailure, ExternalDisruption, Other |

| Title | String | Yes | Short risk description |

| Description | String | Yes | Detailed explanation |

| Severity | Enum | Yes | Low, Medium, High, Critical |

| SourceType | Enum | Yes | Operational, External, Synthetic, Manual |

| SupplierId | UUID | No | Related supplier |

| ShipmentId | UUID | No | Related shipment |

| DetectedAt | UTC DateTime | Yes | Detection timestamp |

| Status | Enum | Yes | Detected, UnderAssessment, Mitigating, Resolved, Closed |



Business rules:



\- A risk event must have a traceable origin.

\- A risk event may affect multiple suppliers, shipments, products, or orders.

\- Severity must be explainable using documented criteria.

\- Repeated signals should not automatically create duplicate risk events.

\- A risk event can be created from an operational signal or an external signal, but external context alone does not establish an operational impact.



## 3.11 Risk Impact Assessment



Represents the calculated business consequences of a risk event.



| Field | Type | Required | Description |

|---|---|---|---|

| AssessmentId | UUID | Yes | Unique assessment identifier |

| RiskEventId | UUID | Yes | Risk reference |

| AffectedProductId | UUID | No | Affected product |

| AffectedLocationId | UUID | No | Affected location |

| AffectedQuantity | Decimal | No | Quantity at risk |

| EstimatedFinancialImpact | Decimal | No | Estimated financial impact |

| CurrencyCode | String | No | Financial impact currency |

| EstimatedDelayDays | Integer | No | Expected delay |

| ImpactCategory | Enum | Yes | Financial, Operational, Delivery, Production, Customer |

| ConfidenceScore | Decimal | No | Assessment confidence between 0 and 1 |

| AssessedAt | UTC DateTime | Yes | Assessment timestamp |



Business rules:



\- Impact assessments must identify their source risk event.

\- Financial impact must not combine different currencies without conversion.

\- Missing operational information must produce an explicit uncertainty state.

\- Confidence must not be confused with severity.

\- Multiple assessments may be retained to preserve assessment history.



## 3.12 Recovery Option



Represents a possible response to an identified supply-chain risk.



| Field | Type | Required | Description |

|---|---|---|---|

| RecoveryOptionId | UUID | Yes | Unique option identifier |

| RiskEventId | UUID | Yes | Related risk |

| ActionType | Enum | Yes | ExpediteShipment, AlternativeSupplier, InventoryReallocation, PartialFulfillment, ProductionReschedule, Other |

| Description | String | Yes | Proposed action |

| EstimatedCost | Decimal | No | Estimated additional cost |

| CurrencyCode | String | No | Cost currency |

| EstimatedRecoveryDays | Integer | No | Expected recovery time |

| FeasibilityStatus | Enum | Yes | Unknown, Feasible, Infeasible, RequiresApproval |

| ExpectedImpactReduction | Decimal | No | Estimated reduction in impact |

| CreatedAt | UTC DateTime | Yes | Creation timestamp |



Business rules:



\- Every recovery option must reference a risk event.

\- A recommendation must be based on operational constraints.

\- An alternative supplier must be checked for product compatibility, approval, capacity, and lead time.

\- Recovery costs must use an explicit currency.

\- Infeasible options must not be recommended as executable actions.

\- The system must be able to report when no feasible recovery option exists.



## 3.13 Evidence Document



Represents documents or external sources used to support risk assessment and recovery recommendations.



| Field | Type | Required | Description |

|---|---|---|---|

| DocumentId | UUID | Yes | Unique document identifier |

| SourceType | Enum | Yes | SupplierDocument, ShipmentFeed, PublicDataset, ManualUpload, ExternalSource |

| SourceName | String | Yes | Source name |

| DocumentTitle | String | Yes | Document title |

| DocumentUri | String | No | Storage or source reference |

| PublishedAt | UTC DateTime | No | Publication timestamp |

| RetrievedAt | UTC DateTime | Yes | Retrieval timestamp |

| ContentHash | String | No | Integrity hash |

| TrustLevel | Enum | No | Unverified, Internal, VerifiedExternal |

| IsSynthetic | Boolean | Yes | Identifies synthetic evidence |



Business rules:



\- Every indexed document must have source metadata.

\- RetrievedAt must be recorded.

\- Synthetic evidence must be explicitly identified.

\- Evidence must be traceable to the risk event or assessment it supports.

\- Documents must not be treated as proof merely because they were retrieved by RAG.



# 4\. Relationship Overview



The primary relationships are:



\- Supplier 1:N SupplierProduct

\- Product 1:N SupplierProduct

\- Product 1:N Inventory

\- Location 1:N Inventory

\- Supplier 1:N PurchaseOrder

\- PurchaseOrder 1:N PurchaseOrderItem

\- PurchaseOrder 1:N Shipment

\- Shipment 1:N ShipmentItem

\- PurchaseOrderItem 1:N ShipmentItem

\- RiskEvent 1:N RiskImpactAssessment

\- RiskEvent 1:N RecoveryOption



Additional relationships:



\- RiskEvent N:M Supplier

\- RiskEvent N:M Shipment

\- RiskEvent N:M EvidenceDocument

\- RiskImpactAssessment may reference affected products and locations.

\- RecoveryOption may reference the supplier, inventory, or shipment involved in the proposed action.



Many-to-many relationships should be implemented through explicit linking entities where required.



# 5\. Data Validation Standards



All operational data must follow these standards:



1\. Use UUID identifiers for internal entity keys.

2\. Use UTC for stored timestamps.

3\. Use decimal types for monetary and quantity values.

4\. Store currency explicitly.

5\. Validate foreign-key relationships.

6\. Reject invalid negative quantities.

7\. Maintain audit timestamps.

8\. Distinguish unknown values from zero values.

9\. Preserve original source information.

10\. Record synthetic-data classification.



# 6\. Risk Detection Rules - Initial Design



## Supplier Delay



A supplier delay may be identified when the latest credible expected arrival exceeds the applicable committed delivery date.



The system should consider:



\- Original committed delivery date

\- Latest expected arrival

\- Shipment status

\- Quantity in shipment

\- Related purchase order items

\- Available inventory

\- Evidence supporting the revised arrival estimate



## Inventory Shortage



A potential inventory shortage may be identified when projected demand exceeds usable inventory during the relevant period.



Available physical inventory:



QuantityOnHand - QuantityReserved



Incoming inventory must be considered separately and must not automatically be treated as physically available.



# 7\. Impact Analysis - Initial Design



The impact analysis must evaluate:



\- Affected products

\- Affected locations

\- Open purchase orders

\- Shipment quantities

\- Available inventory

\- Expected shortage quantities

\- Delivery commitments

\- Estimated financial consequences



The system must distinguish confirmed impact from estimated impact.



Where required information is missing, the result must identify the missing information and lower the confidence of the assessment.



# 8\. Recovery Evaluation - Initial Design



Recovery options may include:



1\. Expedite the existing shipment.

2\. Source from an alternative approved supplier.

3\. Reallocate available inventory.

4\. Split or partially fulfill an order.

5\. Reschedule production.



Every option must be checked for:



\- Product compatibility

\- Quantity availability

\- Supplier approval

\- Supplier capacity

\- Expected lead time

\- Additional cost

\- Operational feasibility

\- Required approvals



The platform should compare options using documented evaluation criteria. It must not invent availability, supplier capacity, or cost values.



# 9\. Synthetic Data Policy



Where real operational data is unavailable, the project may use synthetic fixtures.



Every synthetic dataset must document:



\- Its synthetic classification

\- Assumptions

\- Generated entities and relationships

\- Expected outcomes

\- Intended test scenarios



Synthetic fixtures must be deterministic where practical so that experiments can be reproduced.



# 10\. Implementation Strategy



The implementation will proceed in this order:



1\. Finalize entity relationships and field definitions.

2\. Create machine-readable schema contracts.

3\. Generate operational synthetic fixtures.

4\. Implement data validation.

5\. Implement risk detection.

6\. Implement impact assessment.

7\. Integrate evidence retrieval.

8\. Implement recovery-option comparison.

9\. Implement validation and reporting.

10\. Evaluate the end-to-end workflow.



# 11\. Open Design Decisions



The following decisions require validation before implementation:



\- Whether inventory is maintained as a current balance, transaction ledger, or both.

\- Whether supplier risk ratings are manually maintained, calculated, or both.

\- How purchase order delivery commitments are versioned when suppliers revise dates.

\- How multiple shipments and partial receipts are reconciled.

\- Which business rules determine risk severity.

\- How financial impact is calculated when operational data is incomplete.

\- Which approval requirements apply to recovery recommendations.



# 12\. Definition of Done



The operational data model is ready for implementation when:



\- All core entities have defined identifiers.

\- Relationships and cardinalities are documented.

\- Required and optional fields are defined.

\- Validation rules are documented.

\- Synthetic data requirements are established.

\- Initial risk and recovery scenarios can be represented without inventing missing information.

\- Open decisions that block implementation have been resolved or explicitly deferred.



\---



**# 13. Demand Management Model**



**SupplyShield AI must support both production demand and customer order demand.**



**These demand sources must be represented separately and connected through explicit relationships to prevent double-counting.**



**## 13.1 Customer**



**Represents an organization or individual placing an order.**



**| Field | Type | Required | Description |**

**|---|---|---|---|**

**| CustomerId | UUID | Yes | Unique customer identifier |**

**| CustomerCode | String | Yes | Unique business code |**

**| Name | String | Yes | Customer name |**

**| Status | Enum | Yes | Active, Inactive |**

**| CreatedAt | UTC DateTime | Yes | Creation timestamp |**



**## 13.2 Customer Order**



**Represents a customer commitment.**



**| Field | Type | Required | Description |**

**|---|---|---|---|**

**| CustomerOrderId | UUID | Yes | Unique order identifier |**

**| CustomerId | UUID | Yes | Customer reference |**

**| OrderNumber | String | Yes | Unique order number |**

**| OrderDate | UTC DateTime | Yes | Order date |**

**| RequestedDeliveryDate | UTC DateTime | Yes | Customer delivery commitment |**

**| Status | Enum | Yes | Draft, Confirmed, PartiallyFulfilled, Fulfilled, Cancelled |**



**## 13.3 Customer Order Item**



**| Field | Type | Required | Description |**

**|---|---|---|---|**

**| CustomerOrderItemId | UUID | Yes | Unique order item |**

**| CustomerOrderId | UUID | Yes | Customer order reference |**

**| ProductId | UUID | Yes | Finished product |**

**| OrderedQuantity | Decimal | Yes | Quantity ordered |**

**| FulfilledQuantity | Decimal | Yes | Quantity fulfilled |**

**| UnitPrice | Decimal | Yes | Selling price |**

**| CurrencyCode | String | Yes | Currency |**



**Business rules:**



**- OrderedQuantity must be positive.**

**- FulfilledQuantity must be between zero and OrderedQuantity.**

**- Cancelled orders must not contribute to active demand.**

**- Customer delivery commitments must be retained for impact assessment.**



**## 13.4 Production Order**



**Represents a planned or active manufacturing operation.**



**| Field | Type | Required | Description |**

**|---|---|---|---|**

**| ProductionOrderId | UUID | Yes | Unique production order |**

**| ProductionOrderNumber | String | Yes | Unique business number |**

**| ProductId | UUID | Yes | Product to manufacture |**

**| LocationId | UUID | Yes | Manufacturing location |**

**| PlannedQuantity | Decimal | Yes | Planned production quantity |**

**| CompletedQuantity | Decimal | Yes | Completed quantity |**

**| PlannedStartAt | UTC DateTime | Yes | Planned start |**

**| PlannedEndAt | UTC DateTime | Yes | Planned completion |**

**| Status | Enum | Yes | Planned, Released, InProgress, Completed, Cancelled |**



**A production order may optionally reference one or more customer order items through an explicit allocation relationship. Production may also be planned for forecast demand.**



**## 13.5 Bill of Materials**



**Defines the component requirements for manufacturing a product.**



**| Field | Type | Required | Description |**

**|---|---|---|---|**

**| BillOfMaterialsId | UUID | Yes | Unique BOM identifier |**

**| FinishedProductId | UUID | Yes | Product being manufactured |**

**| Version | String | Yes | BOM version |**

**| EffectiveFrom | UTC DateTime | Yes | Version start |**

**| EffectiveTo | UTC DateTime | No | Version end |**

**| IsActive | Boolean | Yes | Whether version is active |**



**### Bill of Materials Item**



**| Field | Type | Required | Description |**

**|---|---|---|---|**

**| BillOfMaterialsItemId | UUID | Yes | Unique component record |**

**| BillOfMaterialsId | UUID | Yes | BOM reference |**

**| ComponentProductId | UUID | Yes | Required component |**

**| QuantityPerUnit | Decimal | Yes | Component quantity per finished unit |**

**| WastagePercentage | Decimal | No | Expected material wastage |**



**Business rules:**



**- A BOM version must be valid for the production planning date.**

**- QuantityPerUnit must be positive.**

**- A component cannot create a circular manufacturing dependency.**

**- BOM calculations must account for component wastage where configured.**



**## 13.6 Production Order Material**



**Represents component requirements generated for a production order.**



**| Field | Type | Required | Description |**

**|---|---|---|---|**

**| ProductionOrderMaterialId | UUID | Yes | Unique material requirement |**

**| ProductionOrderId | UUID | Yes | Production order reference |**

**| ComponentProductId | UUID | Yes | Required component |**

**| RequiredQuantity | Decimal | Yes | Total material requirement |**

**| IssuedQuantity | Decimal | Yes | Material issued to production |**

**| RequiredAt | UTC DateTime | Yes | Date material is required |**



**Business rules:**



**- RequiredQuantity must be positive.**

**- IssuedQuantity cannot exceed RequiredQuantity without an authorized exception.**

**- Requirements must be generated using the applicable BOM version.**

**- Actual material consumption must be recorded through inventory transactions.**



**## 13.7 Demand Allocation**



**Connects demand commitments to inventory and production planning.**



**| Field | Type | Required | Description |**

**|---|---|---|---|**

**| DemandAllocationId | UUID | Yes | Unique allocation |**

**| ProductId | UUID | Yes | Product being allocated |**

**| LocationId | UUID | Yes | Inventory location |**

**| DemandType | Enum | Yes | CustomerOrder, ProductionOrder, Forecast |**

**| CustomerOrderItemId | UUID | No | Related customer order item |**

**| ProductionOrderId | UUID | No | Related production order |**

**| AllocatedQuantity | Decimal | Yes | Allocated quantity |**

**| RequiredAt | UTC DateTime | Yes | Required date |**

**| Status | Enum | Yes | Proposed, Confirmed, Released, Fulfilled, Cancelled |**



**Business rules:**



**- An allocation must identify its demand source.**

**- The allocation must reference a valid product and location.**

**- The same underlying requirement must not be counted twice.**

**- Production linked to a customer order must be treated as fulfillment of that customer demand, not as an additional independent customer requirement.**

**- Reservations must not be counted as physical stock consumption.**



**# 14. Inventory Transaction Ledger**



**Inventory transactions provide an auditable history of stock movements.**



**## 14.1 Inventory Transaction**



**| Field | Type | Required | Description |**

**|---|---|---|---|**

**| InventoryTransactionId | UUID | Yes | Unique transaction identifier |**

**| InventoryId | UUID | Yes | Inventory balance reference |**

**| TransactionType | Enum | Yes | OpeningStock, StockReceived, StockConsumed, StockAdjusted, StockTransferredIn, StockTransferredOut |**

**| Quantity | Decimal | Yes | Positive transaction quantity |**

**| TransactionAt | UTC DateTime | Yes | Effective transaction time |**

**| ReferenceType | String | No | Source entity type |**

**| ReferenceId | UUID | No | Source entity identifier |**

**| Reason | String | No | Explanation |**

**| CreatedAt | UTC DateTime | Yes | Record creation timestamp |**



**Reservations and releases are managed through inventory allocation events. They do not directly alter physical stock.**



**Business rules:**



**- Inventory transactions must be auditable.**

**- Corrections should use compensating transactions rather than silently changing historical movements.**

**- Transfers must create linked outbound and inbound transactions.**

**- Goods received must reference an appropriate receipt or shipment record.**

**- Stock consumption must reference the relevant operational activity where possible.**



**## 14.2 Inventory Balance**



**Represents the current physical stock position for a product and location.**



**| Field | Type | Required | Description |**

**|---|---|---|---|**

**| InventoryId | UUID | Yes | Unique inventory record |**

**| ProductId | UUID | Yes | Product reference |**

**| LocationId | UUID | Yes | Location reference |**

**| QuantityOnHand | Decimal | Yes | Current physical stock |**

**| QuantityReserved | Decimal | Yes | Active reserved quantity |**

**| LastUpdatedAt | UTC DateTime | Yes | Last update |**



**A unique constraint must exist for ProductId and LocationId, subject to any future need for lot, batch, or stock-status dimensions.**



**Available physical quantity:**



**QuantityAvailable = QuantityOnHand - QuantityReserved**



**QuantityInTransit is tracked through shipment and receipt information. It must not be treated as physical stock.**



**# 15. Time-Phased Demand and Supply Calculation**



**SupplyShield AI must evaluate inventory over time, not only at the current moment.**



**For a product and location, projected inventory at time t is calculated from:**



**Opening physical inventory**

**+ Confirmed receipts up to time t**

**- Physical consumption up to time t**

**+ Authorized stock adjustments**

**+ Transfers in**

**- Transfers out**



**Reservations are tracked separately and must be deducted from projected physical availability only while the corresponding requirement remains unfulfilled and unconsumed.**



**The system must prevent double-counting between reservations, allocations, and physical consumption.**



**## 15.1 Demand sources**



**Demand must support:**



**- Customer order commitments**

**- Production material requirements**

**- Forecast demand**



**Customer order demand represents finished-product commitments.**



**Production material demand represents components required to manufacture finished products.**



**Where a production order is linked to customer orders, the system must not count the same finished-product requirement twice.**



**## 15.2 Shortage calculation**



**Projected shortage at time t:**



**Shortage(t) = MAX(0, RequiredDemand(t) - ProjectedAvailableQuantity(t))**



**The calculation must use demand and supply events in chronological order.**



**A shipment delay alone does not prove an inventory shortage. The system must determine whether usable stock and other confirmed supply cover the requirements before the revised arrival time.**



**## 15.3 Shortage assessment output**



**A shortage assessment should report:**



**- Product**

**- Location**

**- Assessment period**

**- Projected available quantity**

**- Required quantity**

**- Shortage quantity**

**- First expected shortage date**

**- Affected customer orders**

**- Affected production orders**

**- Supporting shipment and inventory records**

**- Confidence and data-quality limitations**



**# 16. Inventory and Demand Validation Scenarios**



**The following scenarios are required acceptance tests:**



**1. Sufficient stock covers demand until a delayed shipment arrives. No shortage should be reported.**

**2. Stock is insufficient before the revised shipment arrival. The expected shortage must be calculated.**

**3. A customer order is linked to a production order. Its underlying demand must not be counted twice.**

**4. A production order is created for forecast demand. Its component requirements must be included.**

**5. A reservation is released. Available inventory must increase without changing physical stock.**

**6. Goods are received. Physical stock must increase only after the receipt is recorded.**

**7. A shipment is in transit. Its quantity must not be treated as available physical inventory.**

**8. An inventory transfer occurs. Source and destination balances must be updated consistently.**

**9. A cancelled customer order must not contribute to active demand.**

**10. Missing or conflicting data must result in an explicit uncertainty state rather than a fabricated calculation.**



**# 17. Inventory Architecture Decision**



SupplyShield AI will maintain both:



- An inventory transaction ledger for traceability and historical reconstruction.

- A current inventory balance for efficient operational queries.



The ledger is the source of truth for recorded stock movements. The balance is a maintained projection that must be reconciled against the ledger.



Reservations and demand allocations must remain distinguishable from physical inventory movements.



---



**End of Demand and Inventory Model Extension







