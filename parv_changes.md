# Parv Pandey: Changes Log

> **Review aid for PR #1.** This file explains the changes in the PR so they are easy to review. It is not part of the product and can be deleted after the PR is merged.

**Role:** Evaluation, Validation & Deployment
**Scope of this log:** everything added or modified in this repo for evals, LangSmith tracing, and deployment planning.

---

## 1. Background: what the system does (and why evals look the way they do)

- The backend makes **no LLM text-generation calls**. The only model call is an embedding request to a local Ollama server (`nomic-embed-text`).
- Risk detection, evidence extraction and recovery evaluation are **deterministic, rule-based code**.
- So the evals are fast, offline, repeatable regression tests. LangSmith records them as experiments and traces the system functions. It does **not** show token counts or prompts, because there are no LLM calls to trace.

---

## 2. Files created

All paths are relative to the repo root.

### Eval package: `backend/evals/`

| File | What it does | How |
|---|---|---|
| `backend/evals/__init__.py` | Makes `evals` a Python package. | Empty file. |
| `backend/evals/run_evals.py` | The runner. Loads a suite's dataset, runs the system under test, scores it, prints a pass/fail table against gates, and exits non-zero if any gate fails (so CI can use it). | Defines three `Suite` objects (`risk`, `recovery`, `extraction`) with dataset, target function, evaluators and thresholds. `--suite risk\|recovery\|extraction\|all` picks suites. `--langsmith` also creates the dataset (once) in LangSmith and records an experiment. It loads `backend/.env` first, with override, because LangSmith reads real environment variables only. |
| `backend/evals/targets.py` | System under test for **risk detection**. Also provides the shared `traceable` decorator. | Wraps `SupplyChainImpactAssessmentService.assess_incident` with `@traceable`, builds the incident dict and evidence offsets from a case, and returns plain JSON-friendly output. If `langsmith` isn't installed, `traceable` becomes a no-op. |
| `backend/evals/evaluators.py` | Scoring functions for risk detection. Also holds the shared `_result` helper. | Six evaluators: `outcome_correct`, `status_correct`, `no_false_confirmation` (safety), `no_missed_incident`, `evidence_grounded` (each evidence span must be a verbatim slice of the article), `confirmed_has_evidence`. Each takes `(outputs, reference, inputs)` and returns `{key, score, comment}`. |
| `backend/evals/recovery_targets.py` | System under test for **recovery feasibility**. | Builds a `RecoveryScenario` and a `SupplierEvidence` from short override specs on top of a baseline supplier that satisfies every constraint, then runs `RecoveryEvaluationService.evaluate`. Optional `injection` text is appended to every source quote. |
| `backend/evals/recovery_evaluators.py` | Scoring functions for recovery feasibility. | Six evaluators: standard and expedited outcome correct, `failed_constraints_correct` (the *right* constraints failed), `no_unsafe_feasible` (safety), `explanations_actionable` (conditional outcomes name the confirmation needed; missing evidence names what is missing), `decisions_cite_evidence`. |
| `backend/evals/extraction_targets.py` | System under test for **supplier evidence extraction**. | Replaces the SQLite repository with a stub that returns chunk text from the case, then runs the real `EvidenceService.extract_supplier_evidence_with_coverage`. |
| `backend/evals/extraction_evaluators.py` | Scoring functions for evidence extraction. | Five evaluators: `supplier_count_correct`, `fields_correct` (state and value), `no_invented_values` (safety), `provenance_grounded` (every quoted source text must exist in the chunk it cites), `values_present_in_source`. |
| `backend/evals/datasets/risk_detection.jsonl` | 17 risk-detection cases with expected results. | Confirmed, potential and event-only outcomes; edge cases (negation, resolved, poor content quality, empty text, bad offsets, unicode); 4 prompt-injection cases. |
| `backend/evals/datasets/recovery_feasibility.jsonl` | 24 recovery cases with expected results taken from the RAG-9.1 business rules. | Deadlines, MOQ, expedited availability, material, unit and region mismatches, missing, ambiguous or conflicting evidence, rule precedence, mode independence, normalization, 3 injection cases. |
| `backend/evals/datasets/evidence_extraction.jsonl` | 25 extraction cases with expected field states and values. | Full policies, missing and unparseable fields, conflicts across chunks, CRLF, BOM, split chunks, multiple suppliers, 4 injection cases. |

### Tests and config

| File | What it does | How |
|---|---|---|
| `backend/tests/test_evals_risk_detection.py` | Makes every eval suite a pytest gate so CI fails if quality drops. (The name is historical; it covers all three suites.) | Parametrized over `SUITES`. Asserts each metric's mean score is at or above its threshold, and lists the failing case ids. |
| `backend/.env.example` | Template for LangSmith settings. | `LANGSMITH_TRACING`, `LANGSMITH_API_KEY` (blank), `LANGSMITH_PROJECT`. Safe to commit. **Never put the real key here.** |

### Local-only files (not in the PR)

| File | Note |
|---|---|
| `backend/.env` | Holds the real LangSmith key. It is gitignored, so it is not in the PR. `.env.example` only has a blank key. |
| `backend/.venv/` | Virtual environment created to run pytest. Gitignored. |

---

## 3. Existing files changed

| File | What changed | Why |
|---|---|---|
| `backend/app/services/recovery/evidence_service.py` | Added a static helper `_content(chunk)` that returns the chunk text with a leading BOM (the invisible character U+FEFF) stripped. The three places that read `chunk["content"]` now use it: field extraction, expedited-condition extraction, and the "does this document have a `Supplier:` line" check. | The evidence-extraction eval found a real bug: a UTF-8 BOM directly before `Supplier:` hid the supplier line, so the supplier was silently skipped and never evaluated. `\s` in the regex does not match a BOM. `.txt` uploads are decoded with `utf-8-sig`, so they were probably safe, but other extractors may keep the BOM. Reviewers: this touches `EvidenceService`, which is not an eval file. |
| `backend/requirements.txt` | Added `langsmith`. | Needed for tracing and experiments. The file had no trailing newline, so one line was also touched. |

### Merge with `main` (after the PR was opened)
- `main` gained auth/RAG changes that conflicted with this PR in `evidence_service.py` and `requirements.txt`. The merge keeps `PyJWT`, `pwdlib` and `langsmith`, and keeps the BOM fix inside the new validated-chunk flow.
- `main` also changed the MOQ field to `Decimal`, which serialises to a JSON string (`"200"`). The extraction eval now compares numbers by value.

---

## 4. Eval results (all green at last run)

| Suite | Cases | Result |
|---|---|---|
| risk | 17 | all gates pass |
| recovery | 24 | all gates pass |
| extraction | 25 | all gates pass (after the BOM fix; it failed before) |

Full backend test suite after merging `main`: **468 passed, 6 failed**. The 6 failures also occur on a clean checkout of `main` without this PR (5 in `test_recovery_evidence_service.py`, an `UnreadableDocument` validation error; 1 in `test_rag_lazy_initialization.py`), so this PR does not cause them.

**Honest limits**
- The datasets are small, and I wrote the expectations from the rules and spec. They are regression guards, not proof of real-world accuracy.
- The injection cases show that text in articles or supplier documents cannot change deterministic decisions. They do not cover any future LLM step.
- A supplier name containing instructions is stored as inert text. Fence or sanitize it if an LLM ever reads supplier names.
- The spec says MOQ does not prove capacity or stock, but an enormous requested quantity still evaluates as FEASIBLE. Not encoded in the dataset; raise it with the team.

**How to run**

Git Bash or Linux style (from `backend/`):
```
.venv/Scripts/python -m evals.run_evals --suite all
.venv/Scripts/python -m evals.run_evals --suite all --langsmith
```
PowerShell uses `.venv\Scripts\python`. Full tests (from the repo root; `pipelines` lives there):
```
PYTHONPATH=".;backend" backend/.venv/Scripts/python -m pytest backend/tests
```

**Known gaps**
- `chromadb` is in the root `requirements.txt` but missing from `backend/requirements.txt`. Nine test files fail to import without it.
- A `pytest.ini` with `pythonpath = . backend` would make plain `pytest` work.

LangSmith datasets: `supplyshield-risk-detection`, `supplyshield-recovery-feasibility`, `supplyshield-evidence-extraction`. Editing a JSONL file does not update an existing LangSmith dataset. Delete the dataset in the UI first.

---

## 5. Deploying with Streamlit: the issues

Reference project: `Agentic-AI/Parv_Pandey_RFP_Evaluation`. It uses `app/Home.py` plus `app/pages/*.py`, a root `requirements.txt`, `.streamlit/config.toml`, secrets via `.env` or `st.secrets`, and no separate API server (pages call the Python code directly).

SupplyShield already has an **Angular frontend and a FastAPI backend**. Deploying "the whole app" on Streamlit (Community Cloud) runs into:

1. **The Angular UI does not carry over.** Streamlit cannot host it. The dashboard, risk management, intelligence and content-quality screens must be rebuilt as Streamlit pages. Three Angular pages are still empty placeholders.
2. **No Ollama on Cloud.** Document indexing and semantic search call `localhost:11434` for embeddings. They fail unless you switch to a hosted embedding API (a new key, and a change to the RAG team's code) or disable those features.
3. **GDELT database is in Git LFS.** `data/external/gdelt/gdelt_intelligence.db` backs the incident pages. Cloud may not pull LFS files, and the repo is about 330 MB. A small sample database must be committed as a normal file, or the data hosted elsewhere.
4. **Temporary disk.** SQLite, ChromaDB and uploaded files are lost when the app restarts or sleeps. The app must rebuild or re-index from committed files at startup.
5. **Platform limits (from memory; verify in Streamlit's docs).** Limited memory, idle sleep, heavy install (`chromadb`, `pandas`), and slow or blocked outbound requests for the article fetcher.

Not a problem: FastAPI is not needed (services can be imported directly), and the recovery, assessment and eval logic is plain Python.

---

## 6. Other deployment options

| Option | Fits when | Trade-off |
|---|---|---|
| **Keep Angular + FastAPI, host both elsewhere** (Render, Railway, Fly.io, Azure/AWS, or one VM with Docker) | The team's real UI should be the demo. | Needs a Dockerfile or two, CORS and API URL changes, and a place for data and Ollama. Most work in ops, none in rewriting UI. |
| **Docker Compose on one machine** (backend, frontend, Ollama, volumes) | You want a faithful, repeatable demo on a laptop or a single VM. | Not publicly reachable unless that VM is. Needs a machine that can run Ollama. |
| **Run locally for demos** | Presenting live from your laptop. | Simplest and the full feature set. Not shareable by link. |
| **Streamlit ops and eval app beside Angular** | Your role: show eval results, injection tests, a recovery demo and health checks. | Small and deployable. The team's UI stays the product. |
| **Hybrid: Streamlit on Cloud calling a hosted FastAPI** | You want a Streamlit UI but real data and embeddings. | Still needs the backend hosted somewhere, so two deployments to manage. |

---

## 7. If we use Streamlit: what needs to be done

**Decide scope first:** full product demo (all screens) or an eval and demo app beside Angular.

1. **Scaffold, following the reference:** `app/Home.py` (sets `sys.path`, `st.set_page_config`), `app/pages/`, `.streamlit/config.toml` (upload limit, `gatherUsageStats = false`), a `.python-version`, and a root `requirements.txt` that includes `streamlit`, `chromadb`, `langsmith`, `pandas` and the backend dependencies. The existing root `requirements.txt` is a data-pipeline file, so decide whether to extend it or add a deploy-specific one.
2. **Config and secrets:** copy the reference's `_get_secret` pattern (env var first, then `st.secrets`). Secrets to set on Cloud: `LANGSMITH_API_KEY` (optional), plus any embedding-provider key if hosted embeddings are chosen.
3. **Pages over existing services:** import the services directly. Likely pages: Dashboard (summary, risks), Incident intelligence (GDELT incidents, assessments), Recovery evaluation (scenario form to results), Documents (upload and search), Eval results and injection tests, Health and readiness.
4. **Data:** commit a small sample GDELT database as a normal file (not LFS). Commit the three sample supplier policies and index them at startup. Point `settings` paths at writable locations.
5. **Embeddings:** either show a clear "search unavailable" notice when Ollama cannot be reached, or add a hosted embedding provider (touches the RAG team's code).
6. **Operational checks for demo readiness:** a startup self-check (data present, DB readable, embeddings reachable or skipped), structured logging, and a smoke script that exercises each page's main path.
7. **Verify:** run locally with `streamlit run app/Home.py` on a clean venv built from the deploy requirements, then deploy to Community Cloud and confirm cold start, sleep and wake behavior, and memory use.
8. **Housekeeping before any deploy commit:** running the full tests modifies the tracked `data/rag/vector_store/chroma.sqlite3`, so revert it before committing; make sure no real keys are committed; and clean the repo clutter (backup, recovery and inspection files, the test database).
