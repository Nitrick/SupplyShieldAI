# RAG 9.2.8 Test Report

Date: 2026-11-26

## Result

RAG 9.2.8 evidence extraction and coverage validation: **PASSED**.

## Test matrix

| Test name | Purpose | Command | Expected result | Actual result | Status |
| --- | --- | --- | --- | --- | --- |
| Focused evidence service tests | Verify malformed chunk isolation, coverage invariants, invalid supplier isolation, and preservation of valid suppliers | `cd backend; ..\\.venv\\Scripts\\python.exe -m pytest .\\tests\\test_recovery_evidence_service.py -q` | All focused tests pass | 33 passed | PASSED |
| Related RAG/recovery API tests | Verify evidence models, evidence service, and recovery API integration | `$env:PYTHONPATH = "$PWD\\backend;$PWD"; .venv\\Scripts\\python.exe -m pytest .\\backend\\tests\\test_recovery_evidence_models.py .\\backend\\tests\\test_recovery_evidence_service.py .\\backend\\tests\\test_recovery_evaluation_api.py -q` | All related tests pass | 62 passed | PASSED |
| Recovery evaluation service tests | Verify deterministic standard/expedited recovery evaluation | `$env:PYTHONPATH = "$PWD\\backend;$PWD"; .venv\\Scripts\\python.exe -m pytest .\\backend\\tests\\test_recovery_evaluation_service.py -q` | All recovery tests pass | 16 passed | PASSED |
| Complete repository test trees | Verify regression impact across backend and root test suites | `$env:PYTHONPATH = "$PWD\\backend;$PWD"; .venv\\Scripts\\python.exe -m pytest -q .\\backend\\tests .\\tests --basetemp .pytest-temp-codex-20261126` | All collected tests pass | 487 passed | PASSED |
| Handover exact full-suite command | Verify the unmodified command from the handover | `.venv\\Scripts\\python.exe -m pytest -q` | Full suite collects and runs | Collection blocked by inaccessible pre-existing `backend\\pytest-temp-6C-20261122-143336` | BLOCKED |

## Environment notes

- The repository tests live under `backend\\tests`, not root `tests` for the RAG suites.
- The backend imports the existing root-level `pipelines` package, so test execution requires `PYTHONPATH` to include both `backend` and the repository root.
- Pytest's default temp root and an existing pytest temp directory are inaccessible in this environment. The passing complete-tree run used the workspace-local `--basetemp .pytest-temp-codex-20261126` directory.
- Warnings were limited to dependency deprecations/optional SOCKS support and pytest cache permissions; no test failures occurred.
