# SupplyShield AI - SynDelay Data Quality Report

**Phase:** Phase 1 - Data Foundation and Validation

**Dataset:** SynDelay (`syndelay_v1.csv`)

**Status:** Initial audit completed; schema review pending

**Data classification:** Synthetic dataset

## 1. Purpose

This report documents the initial validation of SynDelay for delivery-delay prediction experiments within SupplyShield AI.

## 2. Dataset Overview

| Metric | Result |
|---|---:|
| Total records | 155,488 |
| Total columns | 41 |
| Columns with missing values | 0 |
| Repeated order-ID groups | 2,845 |
| Shipping dates earlier than order dates | 0 |
| Customer ID mismatches | 155,486 |

**Source file:** `data/raw/syndelay/syndelay/data/syndelay_v1.csv`

## 3. Completeness Validation

Missing-value checks across all 41 columns found no missing values.

This confirms completeness for missing-value checks only. It does not establish that every field contains semantically correct values.

## 4. Delivery Outcome Distribution

| Label | Interpretation | Records |
|---:|---|---:|
| 0 | Early delivery | 36,724 |
| 1 | On-time delivery | 29,055 |
| 2 | Delayed delivery | 89,709 |
| | **Total** | **155,488** |

Delayed deliveries represent approximately 57.7% of records. Model evaluation should consider precision, recall, F1-score, and the confusion matrix, not accuracy alone.

## 5. Date Validation

The initial audit found no records where the shipping date preceded the order date.

Date conversion remains provisional until the source schema confirms the date representation.

## 6. Identifier Review

Repeated order IDs and differences between `customer_id` and `order_customer_id` require further schema investigation. These observations are not confirmed data defects.

## 7. Suitability for SupplyShield AI

SynDelay may support delivery-delay experiments, but it does not establish all the operational data needed for supplier risk and recovery planning, such as verified supplier relationships, current inventory, supplier capacity, delivery commitments, and alternate sourcing options.

The platform will therefore require a separate operational data model. Where real operational data is unavailable, synthetic records must be clearly labelled and their assumptions documented.

## 8. Known Limitations

1. The dataset is synthetic.
2. Identifier meanings and uniqueness rules remain under review.
3. Repeated order IDs are not automatically errors.
4. Customer identifier differences require schema clarification.
5. Date conversion is provisional.
6. The dataset alone does not provide all required operational entities.
7. Predictive experiments require leakage-safe evaluation.

## 9. Decisions

- Preserve the original CSV unchanged.
- Retain the JSON audit output for reproducibility.
- Use SynDelay for appropriate delivery-delay experiments.
- Design a separate operational model for suppliers, inventory, shipments, risks, and recovery options.
- Clearly label synthetic operational data and document its assumptions.

## 10. Audit Artifacts

- Audit script: `pipelines/validate_syndelay.py`
- Machine-readable report: `reports/data-quality/syndelay_audit.json`

This is an initial data-quality report, not a declaration that every semantic, statistical, or model-readiness check has passed.
