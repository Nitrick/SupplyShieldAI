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

## Research Copilot (new)

The Research Copilot adds a protected `/api/research/chat` endpoint and an Angular tile at `/research-copilot`.
It can retrieve **already indexed** Knowledge & Documents chunks and discover public article metadata through the GDELT DOC API, then ask an OpenRouter-hosted OpenAI model to synthesize the returned evidence with inline `[I#]` / `[P#]` references.

### Configure OpenRouter

Create `backend/.env` (do not commit it) and add:

```dotenv
OPENROUTER_API_KEY=your-openrouter-api-key
OPENROUTER_MODEL=openai/gpt-4o-mini
OPENROUTER_SITE_URL=http://localhost:4200
OPENROUTER_APP_NAME=SupplyShield AI Research Copilot
```

The API key is read only by the backend. The Angular application never receives it. The selected model can be changed using `OPENROUTER_MODEL` to another model ID available to your OpenRouter account.

### Run locally

From the repository root, start the API using the same backend environment used by the project:

```powershell
cd backend
python -m pip install -r requirements.txt
$env:PYTHONPATH = (Resolve-Path ..).Path
python -m uvicorn app.main:app --reload --port 8001
```

In a second terminal:

```powershell
cd frontend
npm install
npm start
```

The current Angular API configuration targets `http://127.0.0.1:8001/api`. Sign in, upload documents under **Knowledge & Documents**, then run **Chunk** and **Index** before asking questions that use uploaded data.

### Current scope and limitations

- Uploaded evidence currently uses the repository's existing shared ChromaDB/document register. The existing document store does not yet enforce per-user or per-workspace document isolation; do not use this feature for confidential multi-tenant data until that is implemented and tested.
- The public research connector currently queries GDELT's public DOC API and returns article metadata (title, URL, date/domain/country where available). It does not fetch or parse the full article body. The assistant is instructed not to claim that it has read full article text.
- The current RAG retrieval path is document-chunk retrieval. Structured CSV/Excel analysis, SQL execution, broader web search, conversation persistence, streaming tokens, and exportable reports are not implemented in this first increment.
- Chat history is held in the browser component for the active page session and sent as context on follow-up turns; it is not persisted server-side.
- Public GDELT availability depends on internet access and its service availability. OpenRouter usage is subject to the selected model's pricing, limits, and account access.
