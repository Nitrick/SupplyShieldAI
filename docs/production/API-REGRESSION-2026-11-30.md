# API Regression and Pipeline Handoff Log — 2026-11-30

## Scope

This log records the verification of the current `main` branch after the
reported API issue. The test covered authentication, protected API access,
dashboard data, operational data, RAG documents, recovery evaluation, GDELT
pipeline state, incident-risk correlation, provider configuration, and the
Agentic Control Centre lifecycle.

No commit, merge, or push was performed during this verification.

## Root cause found before API startup

`data/external/gdelt/gdelt_intelligence.db` was checked out as a 131-byte Git
LFS pointer instead of the SQLite database. Importing the application then
failed with `sqlite3.DatabaseError: file is not a database`, which prevented
the API test modules from collecting.

The locally available LFS object was restored into the working tree. The
database is now readable and the API starts. Git LFS could not update its
index in this Windows session because its `filter-process` could not create
the required system object. The database therefore appears as a modified
working-tree file and must not be committed blindly; the repository's LFS
setup should be hydrated correctly before a clean clone or deployment.

## Automated verification

| Area | Command/result |
| --- | --- |
| Backend | `537 passed, 2 warnings` |
| Frontend unit tests | `4 passed` |
| Frontend production build | Passed; Angular bundle generated in `frontend/dist/frontend` |
| Python syntax | `compileall` passed |
| API launcher | Stable single-process mode validated; reload is now opt-in with `-Reload` |

The two warnings are dependency deprecation warnings from Chroma/urllib3 and
do not fail the suite.

## Live API smoke verification

The API was started on a temporary free local port for this run. The normal
frontend contract remains port `8001`; the temporary port avoided a host-level
bind restriction in this Windows session.

The following returned success after authenticated login:

- health and readiness
- `/auth/me`
- dashboard summary
- operations summary, suppliers, inventory, shipments, and purchase orders
- documents and index status
- recovery strategies and recovery evaluation
- GDELT summary, pipeline summary, events, articles, relevance, incident
  summary, incidents, and extraction runs
- incident-risk summary and assessment listing
- Agentic run listing
- per-user AI provider configuration

The recovery evaluation returned three supplier evaluations, four indexed
documents scanned, and three supplier results.

## Pipeline handoff result

The persisted snapshot currently contains a large GDELT and RAG dataset, but
the downstream incident handoff had not yet produced a confirmed incident:

- 75,450 GDELT events
- 14,111 source articles
- 76 potential-relevance articles
- 65 fetched article contents
- 58 content/context assessments
- 2 incident candidates
- 0 persisted confirmed incidents
- 0 incident-risk assessments

The incident extraction batch API itself completed successfully. It processed
both candidates, but the deterministic rules classified them as
`NO_CONFIRMED_SUPPLY_CHAIN_IMPACT` / `NO_INCIDENTS_FOUND`. This is why the risk
page has no records and why a new Agentic run reports `UNLINKED` with only
`Supplier RAG` available. It is a data qualification outcome, not an API
transport failure.

## Agentic lifecycle verification

- Create run: `201`, waiting for human approval.
- Reject run: `200`, final state `CANCELLED` with the rejection recorded.
- Delete run: `200`; subsequent lookup: `404`.
- Approve an unlinked run: correctly rejected with `409` until the required
  GDELT incident and operational-risk evidence are linked.

## Next functional step

To demonstrate the intended combined decision case, the next controlled test
must use or create a qualifying incident with a confirmed supply-chain impact:

1. extract a confirmed incident from qualified article context;
2. run incident-to-operation risk correlation;
3. verify persisted operational assessment evidence;
4. create an Agentic run with that incident and assessment context;
5. confirm the case reports GDELT, operational, and Supplier RAG sources;
6. test human approval only after the case is linked and review-ready.

Do not treat an empty incident table as a login or API outage. The current
rules intentionally prevent approval when the upstream evidence chain is
unlinked.

