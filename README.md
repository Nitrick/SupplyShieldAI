# SupplyShield AI

An AI-assisted supply-chain risk and recovery platform.

## Approved Workflow

1. Risk detection
2. Impact analysis
3. RAG-based evidence retrieval
4. Recovery-option comparison
5. Validation and reporting

## Project Structure

- `data/raw/` - Source datasets, excluded from the main Git repository by default.
- `data/reference/` - Reference data and metadata.
- `data/interim/` - Intermediate processing outputs.
- `data/processed/` - Validated datasets.
- `data/evaluation/` - Evaluation datasets and results.
- `pipelines/` - Data validation and processing scripts.
- `schemas/` - Data contracts and schema definitions.
- `documents/` - Source documents and indexed-document artifacts.
- `reports/data-quality/` - Audit outputs and data-quality reports.

## Current Progress

- SynDelay dataset inspected: 155,488 rows and 41 columns.
- Initial missing-value audit completed across all columns.
- Identifier meanings and date interpretation require further verification.
- Operational data model is pending.

## Data Integrity

SynDelay is synthetic and must not be represented as real operational data. Any additional synthetic operational records must be clearly labelled and documented.

## Run the Current Audit

Prerequisites: Python and pandas.

From the project root:

```powershell
python .\pipelines\validate_syndelay.py
```

The JSON audit is written to `reports/data-quality/syndelay_audit.json`.

## Development Status

This project is under active development. The initial audit does not establish that the dataset is ready for every modeling or operational use case.
