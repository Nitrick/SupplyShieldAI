# SupplyShield AI --- Project Knowledge, Progress & Roadmap

> **Living project reference for all teammates.** This document records
> the product vision, architecture, completed implementation, verified
> runtime state, tools, decisions, limitations, and planned work. Update
> it whenever meaningful work is completed.
>
> **Last updated:** 8 November 2026\
> **Current milestone:** RAG-8 completed and real-database lifecycle
> validation passed.

## 1. How to maintain this document

This file is the team's shared continuity document. It should let a
teammate understand what exists, why it exists, how to run it, what is
verified, and what comes next without relying on chat history.

### Update rules

-   Update this file in the same work session as each meaningful code,
    data, architecture, test, or deployment change.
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
  API base URL              `http://127.0.0.1:8000`
  Swagger UI                `http://127.0.0.1:8000/docs`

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
    -Uri "http://127.0.0.1:8000/api/documents/search" `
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
    "http://127.0.0.1:8000/api/documents/upload"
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

### Immediate follow-up

-   [ ] Re-run the current full automated test suite and record a fresh
    result.
-   [ ] Review Git diff and confirm all RAG-8 code and tests are
    included.
-   [ ] Add this document to the repository.
-   [ ] Commit implementation, tests, and documentation with a clear
    message.
-   [ ] Confirm teammates can reproduce setup and API checks.

### Recommended RAG follow-ups (planned, not implemented)

1.  **Lifecycle observability:** expose per-document status and useful
    timestamps; make failure reasons visible without leaking sensitive
    internals; define retry/re-index operation.
2.  **Document deletion lifecycle:** implement supported deletion across
    SQLite, ChromaDB, and files; define partial-failure/retry behaviour;
    test isolation between documents.
3.  **Index reconciliation:** compare SQLite chunk IDs with Chroma
    vector IDs; detect missing/extra vectors; define safe repair and
    restart recovery.
4.  **Retrieval evaluation:** create representative evaluation
    questions; measure relevance, recall, precision, and grounded-answer
    quality; test chunk settings against that set.
5.  **Grounded answer generation:** require source citations; explicitly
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

**Source-of-truth note:** This document captures the project facts and
verification evidence available as of 8 November 2026. It is a living
record, not a substitute for checking the current Git repository,
runtime configuration, or test output.
