# SupplyShield AI --- Project Knowledge, Progress & Roadmap

> **Living project reference for all teammates.** This document records
> the product vision, architecture, completed implementation, verified
> runtime state, tools, decisions, limitations, and planned work. Update
> it whenever meaningful work is completed.
>
> **Last updated:** 29 November 2026\
> **Current milestone:** Step 1 identity/API authorization are reported verified;
> Step 2 operational model is implemented pending manual acceptance. The
> bounded live GDELT source and explainable incident-to-asset handoff are now
> implemented and under manual verification; the complete business decision
> layer, live operational source, and post-approval action plan remain open.

## 1. How to maintain this document

This file is the team's shared continuity document. It should let a
teammate understand what exists, why it exists, how to run it, what is
verified, and what comes next without relying on chat history.

For a complete teammate-to-another-AI handoff, read
`docs/PROJECT_HANDOVER_FOR_TEAMMATE.md` first. It captures the chat decisions,
implementation flow, frontend design history, PR review state, deployment
blockers, and the explicit deployment-approval gate.

### Update rules

-   Update this file in the same work session as each meaningful code,
    data, architecture, test, or deployment change.
-   Update the matching milestone record under
    `docs/rag-milestones/` and the requirements register in the same
    work session.
-   Distinguish **Implemented** (code exists), **Verified** (repeatable
    test/evidence passed), **In progress**, and **Planned** (not
    implemented).
-   Record dates, affected modules, commands, API routes, test outcomes,
    assumptions, limitations, and follow-ups.
-   Append to the change log; do not silently erase project history.
-   Never put passwords, API keys, tokens, connection secrets, or other
    credentials in this file.
-   Verify the repository and runtime before relying on older paths or
    commands.

Milestone records must include the requirement baseline, scope and
exclusions, implementation decisions, affected files, API/data-contract
impact, tests with actual results, user benefit, limitations, and follow-up
work. Any deferred RAG 9.8–10.0 extensions remain separate from the verified
operational slice and require their own scope decision.

Use this template for future entries:

``` text
### YYYY-MM-DD — Short change title
- Status: Implemented / Verified / In progress / Planned
- What changed:
- Why:
- Files/modules affected:
- How to run or verify:
- Result/evidence:
- Known limitations/follow-up:
```

## 2. Project overview

### Product

**SupplyShield AI --- Autonomous Supply Chain Risk & Recovery Platform**

### Problem and purpose

Supply chains can be disrupted by geopolitical developments, severe
weather, logistics interruptions, supplier constraints, commodity-market
changes, and other external events. These disruptions can affect
material availability, delivery lead times, production schedules, and
business continuity.

SupplyShield AI is intended to help identify and understand supply-chain
risks early, connect relevant evidence, analyse possible impact, and
support mitigation and recovery planning.

### Product objectives

1.  Identify potential disruption risks by region, supplier, material,
    or product.
2.  Connect risk signals with relevant supply-chain entities and
    dependencies.
3.  Retrieve supporting evidence from policies and other indexed
    documents.
4.  Analyse operational impact using explicit data and deterministic
    logic.
5.  Generate explainable mitigation and recovery options.
6.  Compare lead times and operational constraints.
7.  Present risk findings, assumptions, and evidence in dashboards.

### Core product principle

This is a **decision-support platform**, not an autonomous authority for
unverified operational decisions.

-   Deterministic services perform calculations and enforce business
    rules.
-   RAG retrieves evidence from the knowledge base.
-   LLMs and agents help interpret, summarize, coordinate, and explain.
-   The application presents evidence, status, assumptions, and
    recommendations.

Generated statements must not be presented as verified facts unless
supported by source data or a validated calculation.

## 3. Team and workstream ownership

  Team member         Recorded workstream
  ------------------- -----------------------------------------------
  Shikhar Gupta       Agentic AI and workflow orchestration
  Aditya Srivastava   Data and risk analysis
  Manish Ranjan       RAG and knowledge retrieval
  Arnav Chakravorty   Recovery planning and application development
  Parv Pandey         Evaluation, validation, and deployment

Update this table when responsibilities change. Agree on API contracts
and shared data structures before parallel work. A workstream should not
be marked complete until its implementation and verification are
recorded.

## 4. Architecture and design principles

### Current RAG architecture

The implemented document retrieval flow has distinct responsibilities:

-   API routes.
-   Document ingestion and extraction.
-   Text chunking.
-   Document metadata and chunk persistence.
-   Embedding generation.
-   Vector storage and synchronization.
-   Retrieval and lifecycle filtering.

``` mermaid
flowchart TD
    A[Document upload] --> B[Ingestion]
    B --> C[Original file storage]
    B --> D[Text extraction]
    D --> E[Extracted text storage]
    E --> F[Chunking]
    F --> G[SQLite documents and chunks]
    G --> H[PENDING]
    H --> I[Embedding generation]
    I --> J[ChromaDB synchronization]
    J --> K[INDEXED]
    K --> L[Search request]
    L --> M[Filter INDEXED documents]
    M --> N[Vector similarity search]
    N --> O[Relevant chunks and evidence]
```

### Principles

1.  Separate ingestion, extraction, chunking, indexing, retrieval, and
    API responsibilities.
2.  Preserve document and chunk identifiers for traceability.
3.  SQLite is the authority for document lifecycle status; vector
    existence alone does not mean a document is searchable.
4.  Re-indexing must synchronize the current chunks without deleting
    another document's vectors.
5.  Retrieval must exclude documents that are not successfully indexed.
6.  Use explicit business rules for operational calculations.
7.  Preserve uncertainty and missing information rather than inventing
    values.

### Similarity is not business priority

A vector similarity score measures semantic closeness between a query
and text in embedding space. It is **not** a disruption probability,
supplier reliability score, risk severity, supplier ranking, or proof of
truth.

For example, a policy may rank higher in semantic retrieval while
another supplier has a shorter stated delivery lead time. Supplier
selection must use explicit operational criteria, not semantic
similarity.

## 5. Technology and local environment

### Confirmed in the current RAG implementation

  -----------------------------------------------------------------------
  Area                    Technology              Current use
  ----------------------- ----------------------- -----------------------
  Language                Python                  RAG backend and scripts

  API                     FastAPI                 Document and retrieval
                                                  endpoints

  ASGI server             Uvicorn                 Local API execution

  Relational store        SQLite                  Document metadata,
                                                  chunks, lifecycle
                                                  status

  Vector store            ChromaDB                Embedding storage and
                                                  similarity search

  Embedding model         `nomic-embed-text`      768-dimensional
                                                  embeddings

  API exploration         Swagger UI              Manual endpoint testing

  Shell                   Windows PowerShell      Local development

  Version control         Git / GitHub            Source control
  -----------------------------------------------------------------------

### Broader product direction

The capstone includes AI/ML, data analysis, agent workflows, retrieval,
recovery planning, and a dashboard. Do not infer that all of these are
integrated merely because they are part of the product direction.

External data sources previously identified:

-   GDELT --- global event/news signals.
-   World Bank Commodity Prices --- commodity price signals.
-   UN Comtrade --- international trade data.

Their integration is **not verified by the RAG implementation history
recorded here**. Track each data pipeline separately.

### Local paths and configuration

  Setting                   Recorded value
  ------------------------- ----------------------------------
  Project root              `D:\SupplyShieldAI`
  Python version recorded   `3.14.7`
  Virtual environment       `.venv`
  Backend source            `backend`
  SQLite database           `data/rag/database/documents.db`
  Original documents        `data/rag/originals`
  Extracted documents       `data/rag/extracted`
  Chroma persistence        `data/rag/vector_store`
  Chroma collection         `supplyshield_documents`
  Embedding model           `nomic-embed-text`
  Embedding dimension       `768`
  API base URL              `http://127.0.0.1:8001`
  Swagger UI                `http://127.0.0.1:8001/docs`

### Start the backend

Run in PowerShell:

``` powershell
cd D:\SupplyShieldAI
.\.venv\Scripts\Activate.ps1
$env:PYTHONPATH = "$PWD\backend;$PWD"
uvicorn app.main:app --app-dir backend --reload
```

The API process must remain running while requests are made from another
terminal or Swagger UI.

**Important route prefix:** the document router is registered with
`/api`. Use `/api/documents/...`, not `/documents/...`.

## 6. RAG implementation history

RAG-1 through RAG-7 established the document-based knowledge retrieval
foundation. RAG-8 hardened the indexing lifecycle and stale-vector
synchronization. Where an individual earlier phase report is not
available in the retained project history, this document records only
the confirmed aggregate capabilities rather than inventing
phase-specific details.

### RAG-1 to RAG-7 --- Foundation

**Status: Completed.**

Confirmed capabilities:

-   Supplier policy documents ingested.
-   Text extracted from source documents.
-   Extracted content divided into chunks.
-   Document metadata and chunks persisted in SQLite.
-   Embeddings generated using `nomic-embed-text`.
-   Embeddings stored in ChromaDB.
-   Semantic retrieval exposed and manually exercised.
-   SQLite chunk identifiers and Chroma vector identifiers audited for
    consistency.
-   Supplier policy retrieval tested.

A previous pre-RAG-8 automated suite recorded 45 passed and 1 warning.
RAG-8 later changed and extended the code/tests; see the separate RAG-8
result. Do not treat those test counts as the same test set.

### Supplier policy baseline

Three original supplier documents form the current verified knowledge
baseline.

  ---------------------------------------------------------------------------------------------------------------------------------------------------
  Supplier       Filename                           Document ID                              Chunk ID                                 Policy details
  -------------- ---------------------------------- ---------------------------------------- ---------------------------------------- ---------------
  Global Raw     `supplier-policy.txt`              `d6adaead-aa2c-421a-b836-0be088a1a09f`   `ffd19461-2392-5e16-a82f-74016ab5d296`   Standard 10
  Materials Ltd                                                                                                                       days; expedited
                                                                                                                                      5 days; MOQ 100
                                                                                                                                      kg; expedited
                                                                                                                                      availability
                                                                                                                                      condition not
                                                                                                                                      specified

  Reliable       `reliable-components-policy.txt`   `f1daf475-9a2c-4ee7-9515-ff3a15c70acc`   `41515873-585f-52ff-82cc-4d48a6cfd1d5`   Standard 7
  Components Inc                                                                                                                      days; expedited
                                                                                                                                      4 days; MOQ 200
                                                                                                                                      kg; expedited
                                                                                                                                      subject to
                                                                                                                                      stock
                                                                                                                                      confirmation;
                                                                                                                                      India and
                                                                                                                                      Europe

  Advanced       `advanced-industrial-policy.txt`   `00cc6e5e-f3c4-4655-b42e-a2d996727aff`   `c24ed4c1-3b08-5db1-a12c-3a905ce7dac7`   Standard 12
  Industrial                                                                                                                          days; expedited
  Supplies                                                                                                                            6 days; MOQ 50
                                                                                                                                      kg; expedited
                                                                                                                                      for confirmed
                                                                                                                                      orders; India
  ---------------------------------------------------------------------------------------------------------------------------------------------------

**Policy caution:** Global Raw Materials does not specify the condition
for expedited availability. Do not assume it is always available.
Reliable Components has the shortest stated expedited lead time (4
days), but it is subject to stock confirmation. These are
policy-document values, not live quotes or live stock confirmation.

### RAG-8 --- Index lifecycle and stale vector synchronization

**Status: Implemented and verified.**

#### Problem

When a document was re-chunked, its old vectors could remain in
ChromaDB. SQLite would then contain the latest chunks while retrieval
might still see vectors representing old content.

#### Lifecycle states

  -----------------------------------------------------------------------
  State                               Meaning
  ----------------------------------- -----------------------------------
  `PENDING`                           Chunks are new or changed and not
                                      yet successfully indexed

  `INDEXING`                          Embedding generation and vector
                                      synchronization are running

  `INDEXED`                           The latest chunks were successfully
                                      synchronized

  `FAILED`                            The most recent indexing attempt
                                      failed
  -----------------------------------------------------------------------

#### Implemented flow

1.  SQLite `documents` table has an `index_status` column.
2.  Existing documents receive `PENDING` through the migration.
3.  Replacing chunks sets `PENDING` in the same SQLite transaction.
4.  Indexing changes the state to `INDEXING`.
5.  Embeddings are generated.
6.  Current chunk vectors are synchronized to ChromaDB.
7.  Success changes status to `INDEXED`.
8.  Failure changes status to `FAILED` and re-raises the exception.
9.  Global retrieval gets indexed document IDs and filters vector search
    to those IDs.
10. Retrieval defensively checks returned results.
11. Document-specific retrieval verifies existence and `INDEXED` status.
12. Public document responses expose `index_status`.
13. Index status reporting exposes vector count, embedding model, and
    vector database.

#### Stale vector synchronization

`VectorRepository.sync_document_chunks()`:

-   Validates document ID.
-   Validates chunk/embedding count equality.
-   Validates every chunk belongs to the requested document.
-   Reads existing vector IDs for that document.
-   Upserts current vectors.
-   Deletes IDs that are no longer in the current chunk set.
-   Returns the number of current chunks indexed.

**Limitation:** ChromaDB upsert and delete are separate operations, not
one atomic transaction. The order is retry-safe. If deletion fails after
upsert, stale vectors may remain until a later successful retry.
Lifecycle filtering protects retrieval while a document is not
`INDEXED`.

#### Key code areas

The recorded RAG-8 responsibilities were implemented across these
modules (confirm exact paths in the repository before treating this as a
precise Git change manifest):

-   `backend/app/repositories/rag/vector_repository.py` --- vector
    synchronization, retrieval filtering, count.
-   `backend/app/services/rag/indexing_service.py` --- lifecycle
    transitions, embedding, sync, failure handling.
-   `backend/app/repositories/rag/document_repository.py` --- status
    updates, indexed IDs, chunk replacement.
-   `backend/app/services/rag/retrieval_service.py` --- retrieval
    lifecycle checks.
-   `backend/app/api/routes/documents.py` or the corresponding document
    router module --- API wiring and public status.
-   Database initialization/migration code.
-   RAG tests under `backend/tests`.

#### API routes exercised or established

  --------------------------------------------------------------------------------------
  Method                  Route                                  Purpose
  ----------------------- -------------------------------------- -----------------------
  `POST`                  `/api/documents/upload`                Upload and ingest a
                                                                 document

  `POST`                  `/api/documents/{document_id}/chunk`   Chunk extracted content

  `POST`                  `/api/documents/{document_id}/index`   Index current chunks

  `GET`                   `/api/documents/index/status`          Vector/index
                                                                 configuration and count

  `POST`                  `/api/documents/search`                Global semantic
                                                                 retrieval
  --------------------------------------------------------------------------------------

#### Automated test evidence

Latest recorded full test run after RAG-8:

-   **42 passed**
-   **1 warning**

The warning came from a ChromaDB dependency using
`asyncio.iscoroutinefunction`, deprecated for Python 3.16. It was
treated as a dependency warning, not an application failure; the
dependency was not patched.

Also recorded as passing:

``` powershell
python -m compileall backend\app backend\tests
```

Tests covered stale vector removal, preserving other documents, count
mismatch, wrong document ID, lifecycle transitions, failed embedding
behaviour, and retrieval filtering.

**Freshness note:** the 42-pass result is the latest recorded full-suite
result, not a fresh rerun after final test-data cleanup. Re-run the
suite when resuming work.

#### Real-database lifecycle validation

The real local SQLite and ChromaDB stores were used for validation.

Before the temporary test, the three supplier documents had been
migrated to `PENDING` and were re-indexed. All three became `INDEXED`,
with one chunk/vector each.

The index status endpoint returned:

``` json
{
  "vector_database": "ChromaDB",
  "vector_count": 3,
  "embedding_model": "nomic-embed-text"
}
```

A temporary test document was used:

-   Temporary document ID: `efcff1fd-0d89-4875-a992-7c7d335efc77`.
-   Initial chunks/vectors: 24 / 24.
-   After re-chunking: 1 SQLite chunk, status `PENDING`.
-   Before re-indexing: 24 old vectors still existed; total Chroma
    vectors 27 (3 supplier + 24 temporary).
-   Global search while pending: only the three supplier documents were
    returned; the temporary document was excluded.
-   Re-index result: `INDEXED`, `indexed_chunks: 1`.
-   After re-indexing: exactly 1 vector for the temporary document.
-   Total vectors after re-indexing: 4 (3 supplier + 1 temporary).
-   Global search after re-indexing returned the temporary document. Its
    similarity for the test query was `0.8534483313560486`.

This confirms that pending documents are excluded even while old vectors
remain, and that successful re-indexing removes obsolete vectors.

#### Temporary data cleanup and final integrity

The temporary vector, SQLite document/chunk records, original file,
extracted file, and root-level `lifecycle-test.txt` were deleted. The
cleanup script validated expected paths and enabled SQLite foreign keys
for the connection.

Final verified state:

``` text
Documents: 3
Chunks: 3

Document statuses:
advanced-industrial-policy.txt  INDEXED
reliable-components-policy.txt  INDEXED
supplier-policy.txt             INDEXED

ChromaDB vectors: 3
```

All three original supplier documents and vectors were preserved.

## 7. Current verified state

**As of 8 November 2026**

  Item                                          Verified value
  --------------------------------- --------------------------
  Supplier policy documents                                  3
  SQLite chunks                                              3
  ChromaDB vectors                                           3
  Documents with `INDEXED` status                            3
  Embedding model                           `nomic-embed-text`
  Embedding dimension                                      768
  Chroma collection                   `supplyshield_documents`

RAG ingestion, extraction, chunking, embedding, indexing, semantic
search, lifecycle transitions, pending-document exclusion, stale-vector
cleanup, and final data integrity were exercised.

This does **not** claim that all external data pipelines, all
risk/forecasting models, all agents, production deployment, or the full
end-user dashboard are implemented. Those workstreams need their own
evidence and status entries.

## 8. Useful commands and operational notes

### Start backend

``` powershell
cd D:\SupplyShieldAI
.\.venv\Scripts\Activate.ps1
$env:PYTHONPATH = "$PWD\backend;$PWD"
uvicorn app.main:app --app-dir backend --reload
```

### Global semantic search

``` powershell
$body = @{
    query = "What are the supplier expedited delivery lead times?"
    top_k = 5
} | ConvertTo-Json

Invoke-RestMethod `
    -Method Post `
    -Uri "http://127.0.0.1:8001/api/documents/search" `
    -ContentType "application/json" `
    -Body $body |
    ConvertTo-Json -Depth 6
```

### Inspect SQLite lifecycle status

``` powershell
@'
import sqlite3

connection = sqlite3.connect("data/rag/database/documents.db")
for row in connection.execute(
    "SELECT filename, document_id, index_status FROM documents ORDER BY filename"
):
    print(row)
connection.close()
'@ | python
```

### Inspect total Chroma vectors

``` powershell
python -c "from app.repositories.rag.vector_repository import VectorRepository; r=VectorRepository(); print('Total vectors:', r.count())"
```

### Multipart upload note

In the PowerShell environment used, `Invoke-RestMethod -Form` was
unsupported. `curl.exe -F` worked:

``` powershell
curl.exe -sS --fail-with-body `
    -X POST `
    -F "file=@supplier-policy.txt;type=text/plain" `
    "http://127.0.0.1:8001/api/documents/upload"
```

Use a real file path and inspect the API response. Do not reuse
temporary test IDs.

## 9. Known limitations and safeguards

### RAG and indexing

1.  Vector upsert/delete is not atomic; a failed delete can leave stale
    vectors until retry.
2.  SQLite lifecycle status is authoritative for retrieval eligibility.
3.  Changing embedding model or dimensions requires a deliberate
    re-index/migration plan; do not casually mix incompatible embeddings
    in one collection.
4.  Chunk size, overlap, or splitting changes can alter retrieval
    quality and require re-indexing.
5.  Three supplier documents validate the pipeline, not production-scale
    retrieval quality.
6.  Similarity scores are not confidence values or risk probabilities.
7.  Missing policy conditions must remain unknown.

### Data and AI

-   Record source, timestamp, unit, geography, and provenance for
    external data.
-   Validate schemas and data quality before analysis.
-   Keep operational calculations deterministic and testable.
-   Preserve evidence behind important risk statements.
-   Display uncertainty and missing information.
-   Keep human review in important operational decisions.
-   Treat retrieved documents as untrusted evidence, not executable
    instructions.

### Development and operations

-   Do not commit secrets.
-   Do not delete or recreate SQLite/Chroma persistence as a casual
    troubleshooting step.
-   Back up persistent data before migrations or destructive operations.
-   Verify document IDs and file paths before cleanup.
-   Run tests after code changes.
-   Record whether verification was unit, integration, or manual.
-   Local validation is not proof of production readiness.

## 10. Work status and roadmap

### Completed

-   [x] RAG document ingestion and extraction foundation.
-   [x] Text chunking and SQLite persistence.
-   [x] `nomic-embed-text` embedding generation.
-   [x] ChromaDB vector indexing.
-   [x] Semantic retrieval API.
-   [x] Three-document supplier policy baseline.
-   [x] RAG-8 lifecycle states.
-   [x] Re-indexing and stale vector synchronization.
-   [x] Retrieval filtering for documents not `INDEXED`.
-   [x] Automated RAG-8 tests (latest recorded full run: 42 passed, 1
    warning).
-   [x] Real-database lifecycle validation.
-   [x] Temporary test cleanup and restored 3-document/3-vector
    baseline.
-   [x] RAG-9.2.8 evidence model identity correction and coverage validation.
-   [x] RAG-9.3 through RAG-9.7 extraction, evaluation, retrieval, API, and
    real-data validation.
-   [x] RAG-9.8 through RAG-10.0 observability, readiness, reconciliation, and
    end-to-end contract validation.
-   [x] Fresh pre-frontend RAG regression evidence: 502 tests passed.
-   [x] Current complete backend/root regression evidence: 506 tests passed.

### Current milestone work

-   [x] Complete RAG-9.3 extraction and validation hardening.
-   [x] Complete RAG-9.4 deterministic recovery evaluation verification.
-   [x] Complete RAG-9.5 retrieval integration and traceability.
-   [x] Complete RAG-9.6 evidence-backed API explanation consistency.
-   [x] Complete RAG-9.7 full and real-data validation.
-   [x] Complete the approved RAG-9.8–10.0 operational and end-to-end scope.
-   [x] Implement initial Agentic recovery-preparation workflow with trace and
    approval gate.
-   [x] Integrate the initial Agentic workflow into the Angular frontend.
-   [ ] Add further read-only monitoring and Human Review task capabilities.

Milestone-level records and the requirements register are maintained under
`docs/rag-milestones/`.

### Remaining RAG follow-ups (planned, not implemented)

1.  **Document deletion lifecycle:** implement supported deletion across
    SQLite, ChromaDB, and files; define partial-failure/retry behaviour;
    test isolation between documents.
2.  **Retrieval evaluation:** create representative evaluation
    questions; measure relevance, recall, precision, and grounded-answer
    quality; test chunk settings against that set.
3.  **Grounded answer generation:** require source citations; explicitly
    handle insufficient evidence; treat retrieved text as untrusted
    content.

### Broader product roadmap (planned; verify with workstream owners)

-   [ ] Identify approved source datasets and licensing/usage
    constraints.
-   [ ] Build repeatable ingestion and validation for supply-chain
    signals.
-   [ ] Normalize supplier, material, product, location, and event
    entities.
-   [ ] Define transparent risk analysis with documented inputs and
    assumptions.
-   [ ] Analyse disruption impact and propagation through dependencies.
-   [ ] Build mitigation and recovery planning logic.
-   [ ] Integrate agent workflows for analysis and tool coordination.
-   [ ] Integrate RAG evidence into risk explanations and recovery
    planning.
-   [ ] Build visual risk dashboards and evidence views.
-   [ ] Establish evaluation datasets, scenarios, and acceptance
    criteria.
-   [ ] Prepare deployment, monitoring, security, and operations
    documentation.

Potential external sources and their current status in this record:

  -------------------------------------------------------------------------
  Source                  Intended use              Status
  ----------------------- ------------------------- -----------------------
  GDELT                   Global                    Planned; integration
                          event/geopolitical/news   not verified
                          signals                   

  World Bank Commodity    Commodity price signals   Planned; integration
  Prices                                            not verified

  UN Comtrade             International trade data  Planned; integration
                                                    not verified
  -------------------------------------------------------------------------

## 11. Definition of done

Do not mark a feature complete simply because code has been written.
Record:

1.  Problem and user value.
2.  Scope and exclusions.
3.  Inputs and dependencies.
4.  Outputs and API/data contracts.
5.  End-to-end flow.
6.  Validation rules and edge cases.
7.  Failure handling and recovery.
8.  Security and sensitive-data handling.
9.  Unit, integration, and manual tests.
10. Evidence that demonstrates the behaviour.
11. Run, monitoring, retry, and troubleshooting instructions.
12. Documentation and change-log updates.

Use these statuses consistently: `PLANNED`, `IN_PROGRESS`,
`IMPLEMENTED`, `VERIFIED`, `BLOCKED`, `DEPRECATED`. Use `VERIFIED` only
when repeatable evidence exists.

## 12. Change log

### 2026-11-26 --- RAG-9.2.8 evidence integrity correction

-   **Status:** Implemented and verified.
-   Removed duplicate `InvalidSupplierDocument`, `UnreadableDocument`, and
    `EvidenceCoverage` declarations that caused Pydantic class identity
    mismatches.
-   Consolidated duplicate imports in `recovery_evidence.py`.
-   Preserved strict chunk validation, coverage invariants, unreadable-document
    isolation, and valid-supplier preservation.
-   Corrected the invalid-policy test fixture so parent and chunk document IDs
    match and the test exercises policy validation rather than structural
    corruption.
-   Focused suite: 33 passed; related suite: 62 passed; recovery suite: 16
    passed; complete backend/root test trees: 487 passed.
-   Detailed evidence: `reports/RAG_9_2_8_TEST_REPORT.md`.
-   Next implementation record: `docs/rag-milestones/RAG-9.3-EVIDENCE-EXTRACTION-AND-VALIDATION.md`.

### 2026-11-26 --- RAG-9.3 through RAG-10.0 completion

-   **Status:** Implemented and verified.
-   Hardened evidence extraction with provenance and metadata validation,
    deterministic invalid-document isolation, and explicit empty-index
    warnings.
-   Verified the existing deterministic recovery engine, indexed-document
    lifecycle filtering, evidence-backed API responses, and real-data behavior.
-   Added structured request observability, correlation IDs, response timing,
    read-only readiness checks, and vector drift reconciliation.
-   Added the RAG 10 end-to-end contract test from API request through source
    evidence and deterministic outcome.
-   Final complete backend/root regression result: 502 passed with 3
    dependency/cache warnings.
-   Deferred deployment-specific metrics, automatic vector repair, and
    external-service retry orchestration are recorded in the requirements
    register and are not claimed as implemented.
-   Next milestone: Agentic AI under the deterministic recovery and human
    approval boundary.

### 2026-11-26 --- Agentic AI initial workflow

-   **Status:** Implemented and verified for the initial recovery-preparation
    scope.
-   Added persisted Agentic run schemas, ordered execution steps, evidence
    references, recommendations, and approval decisions.
-   Added API routes for starting, listing, reading, and deciding Agentic
    runs.
-   Agent runs call the deterministic recovery evaluator and stop at
    `WAITING_FOR_APPROVAL`; no autonomous external action was introduced.
-   Agentic service/API tests: 4 passed.
-   Detailed record: `docs/agentic/AGENTIC-PLATFORM-IMPLEMENTATION.md`.

### 2026-11-26 --- Angular frontend integration

-   **Status:** Implemented and verified for the initial operator-surface
    scope.
-   Replaced the Documents, Supplier Intelligence, and Recovery Planning
    placeholders with API-backed workflows.
-   Added the Agentic Control Centre with trace history, evidence coverage,
    recommendations, and comment-required approval/rejection controls.
-   Removed the external Google Font build dependency and updated the stale
    generated app test to match the routed shell.
-   `npm run build` passed; `npm test -- --watch=false` passed 2 tests.
-   Detailed record: `docs/frontend/FRONTEND-INTEGRATION-IMPLEMENTATION.md`.

### 2026-11-26 --- Frontend visual and data-state correction

-   **Status:** Implemented and verified.
-   Replaced corrupted dashboard text glyphs with a consistent SVG icon
    language and corrected the same encoding issue in Risk Management.
-   Replaced hard-coded pipeline `Pending` labels with data-aware states so
    valid zero-result data is not mistaken for a failed or unfinished request.
-   Dashboard, risks, GDELT summary, incidents, and events API smoke checks
    returned HTTP 200.
-   `npm run build` passed; frontend tests passed 2/2.

### 2026-11-26 --- Dark enterprise shell and intelligence context

-   **Status:** Implemented and verified for the shared-shell scope.
-   Applied the approved dark theme tokens across the application shell and
    established workbenches.
-   Added persistent desktop sidebar collapse, responsive mobile behavior,
    grouped navigation, accessible collapsed labels, and route-derived
    breadcrumbs.
-   Added a Global Intelligence purpose panel and current-page geographic
    coverage bars based only on actual GDELT event country/coordinate data.
-   Deferred a geometry-based world map until a verified geometry source and
    interaction requirement are approved.
-   `npm run build` passed; frontend tests passed 2/2.

### 2026-11-26 --- Cross-module dark component consistency

-   **Status:** Implemented and verified for the implemented frontend routes.
-   Standardized buttons, inputs, selects, tables, status badges, notices,
    metric cards, drawers, modals, and native file controls through one shared
    dark component contract.
-   Corrected the light-theme leakage visible in Content Quality, Documents,
    Supplier Intelligence, Recovery Planning, and Risk Management while
    preserving the existing API-backed functionality.
-   Added FE-007 to the requirements register and recorded the change in the
    frontend implementation log.
-   `npm run build` passed with existing component-style budget warnings;
    `npm test -- --watch=false` passed 2/2.

### 2026-11-27 --- Table header consistency correction

-   **Status:** Implemented; verification in progress.
-   Corrected the remaining light-theme leakage in the Content Quality table:
    the component stylesheet targeted individual `<th>` cells, so styling only
    the `<thead>` was insufficient.
-   Added a final shared table contract for Global Intelligence and Content
    Quality that applies the same dark header surface, uppercase metadata
    typography, cell height, padding, borders, row surface, and hover state.
-   Benefit: table headers now remain visually consistent with the dark shell
    and with each other instead of switching to a white strip on one route.
-   Detailed frontend record:
    `docs/frontend/FRONTEND-INTEGRATION-IMPLEMENTATION.md`.

### 2026-11-27 --- Knowledge and Documents lifecycle correction

-   **Status:** Implemented and verified for the document lifecycle slice.
-   Root cause: the reconciliation API returned `missing_vector_ids` and
    `orphan_vector_ids`, but the Angular model/template expected
    `missing_vector_chunk_ids` and `orphan_vector_chunk_ids`. The API also
    omitted the selected filename, which made the drawer header fall back to
    a loading label.
-   Corrected the shared API/UI contract and added the filename to the
    reconciliation response.
-   Added an initial register loading state so the source table does not look
    empty while the list request is still pending.
-   Added explicit progress labels and fading toast notifications for Upload,
    Chunk, Index, Inspect, and Retrieval Search. Indexing explains that it
    generates embeddings through Ollama and synchronizes ChromaDB; it can take
    longer than the local SQLite actions.
-   Added reconciliation explanations for SQLite chunks, vector chunks,
    missing vectors, and orphan vectors, including next-step guidance for
    pending and drifted indexes.
-   Verification: focused backend reconciliation tests 3 passed; frontend
    tests 2 passed; Angular production build passed. Live data showed the
    selected supplier PDF as `INDEXED` and `CONSISTENT` with 100 SQLite chunks,
    100 vector chunks, and no missing or orphan vectors.
-   Detailed record:
    `docs/frontend/FRONTEND-INTEGRATION-IMPLEMENTATION.md`.

### 2026-11-27 --- Async frontend binding correction

-   **Status:** Implemented and verified for the affected Angular surfaces.
-   Root cause: the Angular 21 frontend does not load `zone.js`, and several
    pages used ordinary class fields rather than signals. HTTP subscription
    callbacks changed those fields but did not notify the view scheduler, so
    the new values became visible only after a later user event.
-   Added `ChangeDetectorRef.markForCheck()` after asynchronous success/error
    updates in Documents, Supplier Intelligence, Recovery Planning, and
    Agentic Control Centre, including drawer/report results and delayed toast
    dismissal.
-   Signal-based pages already had the correct notification path and were not
    changed.
-   Verification: frontend tests 2 passed and Angular production build passed.
-   Detailed record:
    `docs/frontend/FRONTEND-INTEGRATION-IMPLEMENTATION.md`.

### 2026-11-27 --- End-user flow and live-data orientation pass

-   **Status:** Implemented for the first product-flow slice; backlog opened
    for the remaining operator experience work.
-   Added a shared operator brief to all eight primary frontend modules. Each
    surface now communicates its purpose, live data state, freshness, and
    recommended next action using the same dark enterprise treatment.
-   Added state derivation for loading, unavailable, attention, ready, empty,
    pending-index, review-required, and human-approval situations where the
    page has enough live data to determine them.
-   This makes the application read as one guided control flow instead of a
    set of unrelated workbenches, while keeping business policy and actions in
    the backend.
-   Verification: `npm run build` passed. Existing component-style budget
    warnings remain; no new compiler errors were introduced.
-   Detailed backlog and acceptance criteria:
    `docs/frontend/FRONTEND-END-USER-FLOW-AND-LIVE-DATA-ROADMAP.md`.

### 2026-11-27 --- Open-source stepwise production closure started

-   **Status:** Step 1A implemented; automated and manual verification are
    being recorded before the next step starts.
-   The user approved a local-first, open-source delivery sequence and paused
    LangChain/LangGraph until identity, operational supply-chain data, live
    source integration, and the business decision layer are complete.
-   Step 1A connects the existing backend identity contract to the Angular
    application: dark login, session-only storage, bearer interception, shell
    route guard, logout, role/email context, and role-aware Agentic approval
    controls.
-   Added an interactive local-user provisioning script that never puts a
    password in shell history.
-   Direct business API enforcement, admin lifecycle/audit support, operational
    data modeling, live/free source adapters, and business decision outputs are
    intentionally tracked as later steps and are not claimed as complete.
-   Detailed execution plan and manual test script:
    `docs/production/OPEN-SOURCE-STEPWISE-IMPLEMENTATION-PLAN.md`.
-   Step-specific record:
    `docs/production/STEP-1-IDENTITY-FOUNDATION.md`.

### 2026-11-27 --- Direct API authorization and admin lifecycle verified

-   **Status:** Verified; automated verification passed and the user reported
    the manual security checklist complete.
-   Business API routers now require an active bearer-authenticated user by
    default. Health endpoints remain public, and `/api/auth/me` remains
    explicitly protected.
-   Agentic approval now requires `ADMIN` or `DOMAIN_EXPERT` at the API
    boundary, not only in the Angular UI.
-   Added admin-only local user creation, listing, role updates, activation
    updates, and SQLite-backed audit events.
-   Focused authorization tests: 25 passed. Complete backend regression:
    494 passed with 2 dependency deprecation warnings.
-   Detailed record and manual checklist:
    `docs/production/STEP-1B-API-AUTHORIZATION-AND-ADMIN-LIFECYCLE.md`.

### 2026-11-27 --- Operational supply-chain model implemented

-   **Status:** Implemented; automated verification passed; manual user
    validation is next.
-   Added a read-only operational model boundary for suppliers, products,
    supplier-product links, locations, inventory, purchase orders, shipments,
    production orders, BOM dependencies, and operational risk summaries.
-   Added duplicate-ID and cross-entity reference validation without silently
    repairing or inferring missing facts.
-   Added freshness and snapshot-hash reporting. The current local sample is
    intentionally shown as `LOCAL_SAMPLE` and `STALE`, not live data.
-   Added the authenticated `/operations` API and the Angular Operational
    Supply Chain workbench with supplier, inventory, shipment, validation, and
    freshness views.
-   Centralized the local frontend API URL at
    `frontend/src/app/core/config/api-config.ts` for the current backend port
    `8001`.
-   Operational focused tests: 6 passed. Complete backend regression: 500
    passed with 2 dependency warnings. Frontend tests: 4 passed; build passed
    with existing style-budget warnings.
-   Detailed record and manual checklist:
    `docs/production/STEP-2-OPERATIONAL-SUPPLY-CHAIN-MODEL.md`.

### 2026-11-27 --- IIT Roorkee Streamlit demo architecture clarified

-   **Status:** Streamlit confirmed as the intended demo platform; UI/API
    integration plan recorded; no deployment performed.
-   The `127.0.0.1` API URL is a fixable configuration value. The main
    architecture mismatch is that the existing frontend is Angular, while
    Streamlit Community Cloud runs Streamlit Python pages and does not deploy
    Angular + FastAPI as a Compose stack.
-   The corrected target path preserves FastAPI and builds Streamlit pages that
    call the deployed API. The API host must provide durable application/RAG
    data and a reachable embedding service for write/index workflows.
-   Earlier work should have treated the user's Streamlit target as an
    architecture constraint before expanding the Angular frontend; the
    separate local-demo recommendation was not the requested deliverable.
-   Current PR #1 remains open and unmerged, is based on an older commit, and
    adds evals/BOM handling rather than deployment support. No GitHub checks
    were returned for its current head.
-   Detailed platform comparison and preparation checklist:
    `docs/production/DEMO-DEPLOYMENT-OPTIONS.md`.

### 2026-11-29 --- Live GDELT and explainable cross-module evidence

-   **Status:** Implemented in code; automated verification passed; actual
    network sync and populated UI acceptance remain manual gates.
-   Added an operator-triggered GDELT 2.0 live-export adapter. It reads the
    official manifest, validates the export host and checksum, accepts the
    61-column event layout, enforces archive/member limits, stores a local
    snapshot, and records source URL, export slot, checksums, freshness, and
    failure state.
-   Added `GET /api/gdelt/live/status` and `POST /api/gdelt/live/ingest`, plus
    the Global Intelligence live-source control before the existing explicit
    classify → relevance → fetch → context → incident pipeline.
-   The incident detail response now projects the persisted content-quality
    and supply-chain-impact assessment: outcome, confidence, categories,
    reason codes, evidence excerpts, limitations, and whether the record was
    allowed into the incident register.
-   Risk Management now exposes the exact incident-to-asset matching rule and
    attributes. Recovery Planning and Agentic Control Centre carry the matched
    asset, explanation, rule strength, and evidence count forward as context.
-   Verification result: 505 backend tests, 4 frontend tests, and Angular
    production build passed. Existing Intelligence/Agentic SCSS budget
    warnings remain.
-   Still open: live operational/ERP data, approved exposure/severity/routing
    policy, a shared governed decision case, complete route/date recovery
    recommendations, post-approval action execution, and manual acceptance.

### 2026-11-29 --- ResearchCopilot merge visual and contract repair

-   **Status:** Implemented and automated verification passed; populated
    browser review remains a manual gate.
-   Restored the main-branch Global Intelligence pipeline layout, Agentic
    evidence/decision styling, Risk Management and Recovery Planning handoff
    markup, and parallel Operational Supply Chain metrics after the merge had
    accepted older overlapping files.
-   Kept the Research Copilot route/provider configuration and repaired the
    operational shipment model so route, mode, dates, transit, and schedule
    fields compile against the restored table contract.
-   Widened the Agentic evidence drawer to 1120px on desktop and adjusted the
    component-style budget to reflect the approved dark multi-surface UI.
-   Made the legacy recovery simulator import lazy so importing the recovery
    router does not require the repository-root `pipelines` package on the
    Python path.
-   Verification: 511 backend tests passed, 4 frontend tests passed, and
    `npm run build` completed successfully. The supported local frontend/API
    contract remains frontend proxy → `127.0.0.1:8001`.

### 2026-11-29 --- Pipeline result drawer and decision disclosure pass

-   Replaced the casual inline Global Intelligence success/raw-JSON/provenance
    presentation with a consistent operation status bar and a closable wide
    result drawer. The drawer explains the completed stage, surfaces useful
    counters, and keeps technical JSON behind an explicit disclosure.
-   The latest persisted live GDELT snapshot remains available from that same
    drawer via the status bar or after a pipeline action; it is not opened
    automatically on every Intelligence load.
-   Supplier and delivery-mode decisions in Agentic Control Centre now use
    closed-by-default disclosure panels. This preserves the existing evidence
    and JSON data while making review intentional and keeping the trace layout
    stable.
-   Angular production build passed without component-style budget warnings;
    populated browser interaction remains a manual acceptance item.

### 2026-11-28 --- Risk, RAG, and Agentic flow review

-   **Status:** Current flow audited; UI corrections implemented; Angular
    production build passed with existing style-budget warnings; manual review
    remains pending.
-   Confirmed two distinct product tracks: GDELT incidents correlated against
    operational supply data, and supplier-document RAG used for recovery
    policy checks.
-   Confirmed Risk Management currently persists incident-to-operation
    correlations/evidence but does not assign exposure or severity scores.
-   Confirmed Agentic Control Centre repeats the deterministic recovery
    evaluation, saves trace/recommendations, and waits for a human decision;
    at this dated review it did not yet use risk assessments or multiple LLM
    agents.
-   Added incident list/detail binding and an explicit Recovery Planning
    scenario handoff to Agentic Control Centre.
-   Step 2 remains pending manual user acceptance. The GDELT processing
    controls and cross-track context handoff were being implemented as a
    vertical slice; the persisted joined decision case is now recorded in the
    29 November follow-up entry.

### 2026-11-28 --- Connected workflow vertical slice

-   **Status:** Implemented in code; focused backend tests, Angular build
    confirmation, and populated/empty-state manual review remain required.
-   Added a Global Intelligence pipeline workbench that maps ingest,
    classification, relevance assessment, article fetching, context analysis,
    and incident extraction to visible actions, stage counts, statuses, and
    last-operation results.
-   Added incident context handoff into Risk Management, then Recovery
    Planning, then Agentic Control Centre. Only persisted identifiers and
    measured risk fields cross the boundary; scenario quantities remain
    explicit user inputs and are never invented from an incident.
-   Added evidence coverage and supplier-decision detail so indexed scan
    counts, invalid/unreadable documents, constraints, required values,
    source chunks, pages, excerpts, and missing confirmations are visible.
-   Added operational shipment route, transport mode, planned/actual dates,
    transit days, schedule variance, and route-coverage status to make a
    recovery recommendation explainable.
-   Remaining gaps are tracked rather than hidden: approved
    exposure/severity/routing rules, live source adapters, and post-approval
    action-plan execution are not yet claimed complete. The persisted
    incident + operational assessment + supplier-evidence decision case is
    covered by the 29 November implementation entry.

### 2026-11-28 --- GitHub README and teammate entry point refreshed

-   Replaced the original audit-only README with a product and demo guide
    covering the IIT Roorkee purpose, current Angular/FastAPI architecture,
    connected workflow, screen meanings, local setup, roles, API route groups,
    data-trust rules, testing, deployment boundaries, and maintenance rules.
-   Linked the README to the handover, roadmap, requirements register, API
    guide, milestone records, frontend/Agentic records, and deployment
    assessment so a teammate can continue without the original chat history.
-   Kept the current limitations explicit: stored/local GDELT data, local
    sample operational data, `UNASSESSED` exposure/severity, deterministic
    human approval, and no deployment authorization.

### 2026-11-28 --- Login signing diagnosis, local startup fix, and API guide

-   **Status:** Persistent local signing configuration and startup launcher
    implemented; the user must restart the local API and manually retry login.
    Runtime login has not been confirmed in this workspace.
-   The browser request uses the expected OAuth2 form fields and reaches the
    correct API/database. The project-root `.env` was absent, and backend
    settings previously resolved `.env` relative to the process working
    directory. Setting a key for the user-creation script does not update a
    separate or already-running API process.
-   Generated a fresh, 64-byte local signing key in the ignored project-root
    `.env`; its value is not recorded or displayed. Backend settings now load
    this root file by absolute path. Added `run_local_api.ps1` to load the
    persisted key, override stale shell values, and start Uvicorn consistently.
-   Token-signing configuration failures map to HTTP 503 with a safe,
    actionable message rather than an unhandled HTTP 500.
-   Added an endpoint-by-endpoint API guide with request examples, parameter
    details, role requirements, storage/side-effect boundaries, and the
    relationship between GDELT, operations, RAG recovery, and Agentic review.
-   The submitted screenshots expose the entered password and the prior JWT
    signing value; rotate both after troubleshooting. No credentials were
    added to project files.
-   Static syntax and all 63 OpenAPI route/document entries were checked; no
    automated test suite or live login was run. User restart and manual
    sign-in remain required to confirm the local process configuration.

### 2026-11-08 --- RAG-8 lifecycle hardening and real-data verification

-   **Status:** Implemented and verified.
-   Added `PENDING`, `INDEXING`, `INDEXED`, and `FAILED` document
    lifecycle states.
-   Added SQLite migration and lifecycle updates when chunks are
    replaced.
-   Added document-scoped vector synchronization: upsert current
    vectors, then remove obsolete vectors.
-   Added indexed-document filtering to global retrieval.
-   Added document-specific retrieval lifecycle validation.
-   Exposed index status in public document responses.
-   Added/updated automated tests for lifecycle and stale-vector
    behaviour.
-   Latest recorded full suite: 42 passed, 1 dependency deprecation
    warning.
-   `python -m compileall backend\app backend\tests` passed.
-   Re-indexed the three original supplier documents and verified all
    were `INDEXED`.
-   Validated a temporary document changing from 24 chunks/vectors to 1
    chunk/vector.
-   Verified global retrieval excluded the pending document and included
    it after successful re-indexing.
-   Removed temporary document, vector, and test files.
-   Final baseline: 3 documents, 3 chunks, 3 vectors; all supplier
    documents `INDEXED`.

### Earlier RAG milestones

RAG-1 through RAG-7 were completed before RAG-8. Retained project
history confirms the ingestion, extraction, chunking, SQLite
persistence, embedding, ChromaDB indexing, semantic retrieval, and
supplier-policy validation foundation. Add individual dated entries if
the original phase reports or Git history are available; do not invent
dates or details.

## 13. Teammate onboarding checklist

-   [ ] Clone the repository.
-   [ ] Confirm Python version and follow repository dependency/setup
    instructions.
-   [ ] Configure local environment without sharing secrets.
-   [ ] Locate SQLite and Chroma persistence directories.
-   [ ] Start the FastAPI backend.
-   [ ] Open Swagger UI.
-   [ ] Inspect the three supplier documents and lifecycle states.
-   [ ] Run a semantic search query.
-   [ ] Run the current automated test suite.
-   [ ] Read the RAG-8 section before changing chunking, indexing, or
    retrieval.
-   [ ] Update this document after meaningful changes.

------------------------------------------------------------------------

## 14. 2026-11-29 — Research Copilot merge repair

The `ResearchCopilot` branch was merged with its mainline history. Older
versions of the Intelligence, Risk Management, Recovery Planning, and Agentic
files had been accepted into the merge result, which caused duplicate code,
malformed expressions, missing state, and a failed production build. The
complete workflow versions were restored while the new co-pilot route and
provider configuration were retained.

The co-pilot contract is intentionally bounded:

- indexed supplier documents are optional internal evidence;
- GDELT public research is optional bounded article metadata, not an implicit
  full-article crawler;
- supported providers are workspace OpenRouter, personal OpenRouter, OpenAI,
  and Anthropic;
- saved personal credentials are encrypted with a persistent Fernet key, and
  one-request keys are not written to browser storage;
- answers cite internal `[I#]` and public `[P#]` sources, while deterministic
  risk/recovery rules and human approval remain authoritative.

See `docs/features/RESEARCH-COPILOT.md` for the feature contract and
`docs/production/API-REFERENCE-AND-WORKFLOW-GUIDE.md` for route examples.
Automated verification after the merge repair was `511` backend tests, `4`
frontend tests, and a successful Angular production build; provider/network
and populated-browser checks remain manual.

### 2026-11-29 --- Combined GDELT, operations, and supplier decision case

-   Added `AgenticDecisionCaseService` to resolve the persisted GDELT incident
    and incident-to-operations assessment referenced by an Agentic request.
-   The Agentic response now carries the resolved incident evidence,
    operational assessment/correlation evidence, supplier-document coverage,
    supplier count, review reasons, and required actions in `decision_case`.
-   Approval is now guarded at the backend: an authorized reviewer may reject
    a waiting run, but `APPROVE` is accepted only when the combined case is
    `READY_FOR_HUMAN_REVIEW`. A direct run without upstream context is shown as
    `UNLINKED` instead of being presented as a combined decision.
-   The current local database has populated GDELT event/article tables but
    zero persisted extracted incidents and zero operational assessments. The
    zero Risk Management cards therefore reflect the current extraction/risk
    state, not a missing UI binding; the populated manual path must first
    produce a validated incident and assessment.
-   Verification for this slice: `515` backend tests, `4` frontend tests, and
    Angular production build passed. The full three-source browser walkthrough
    remains a manual acceptance gate.

### 2026-11-30 --- Demo branch verification and ingestion hardening

-   **Status:** Implemented and verified on `Merge-ResearchCopilot`.
-   Restored the complete mainline Intelligence, Risk Management, Recovery
    Planning, Operations, shared-style, model, API, and documentation surface
    without replacing the Research Copilot or combined Agentic implementation.
-   Fresh local-admin browser login, all workspace route loads, Intelligence
    tabs, document inspection/reconciliation, indexed retrieval, Agentic trace
    evidence, and browser console checks passed.
-   The configured local snapshot was processed in explicit stages: `74,232`
    events classified, `13,850` article relevance assessments saved, `23/25`
    bounded article fetches succeeded, `19` articles passed context analysis,
    and incident extraction completed without a confirmed incident in the
    sampled content. Zero Risk Management records therefore remains a valid
    data outcome for this snapshot, not a page-binding failure.
-   GDELT local ingestion now writes in `1,000`-row SQLite batches and rejects
    overlapping runs with HTTP `409` instead of allowing a second click to
    create a database-lock failure. An idempotent re-ingestion benchmark fell
    from roughly `16` minutes to about `3.5` seconds on the same local data.
-   Verification after hardening: `517` backend tests, `4` frontend tests, and
    Angular production build passed. API liveness and readiness both returned
    `200`; SQLite and the vector-store directory were ready.
-   The generated vector/database files remain unstaged runtime data. The
    source repair is committed as `00123f2`, and `codex/enhancement` points to
    that verified demo baseline; `main` was not changed.

**Source-of-truth note:** This document captures the project facts and
verification evidence available as of 29 November 2026. It is a living
record, not a substitute for checking the current Git repository,
runtime configuration, or test output.
