# IIT Roorkee Demo — Deployment Options and Readiness

Date: 2026-11-27  
Status: Streamlit is the intended demo platform; adaptation plan recorded; no deployment performed

## Decision in one sentence

The application can be deployed to a Streamlit-based demo after adapting its
UI and runtime. The existing FastAPI API and deterministic Python business
logic are reusable. The current Angular screens need a Streamlit UI or a
separate static host. The `127.0.0.1` API URL is a routine configuration issue;
it is not the central Streamlit mismatch.

The user had already established Streamlit as the intended IIT Roorkee demo
target. Earlier work continued with Angular because the repository already had
that frontend. I should have treated the deployment target as an architecture
constraint and resolved the UI/hosting plan before expanding those screens.

## Current application facts

- Frontend: Angular 21 single-page application, built as static assets.
- Backend: FastAPI API under `/api`.
- Current browser API URL is hard-coded to
  `http://127.0.0.1:8001/api` in
  `frontend/src/app/core/config/api-config.ts`.
- Current CORS allow-list contains only localhost origins. The backend config
  defaults `debug` to `true`.
- Local backend settings use SQLite for authentication and document metadata,
  embedded ChromaDB for vectors, local files for uploaded/extracted documents,
  a local GDELT SQLite database, and `http://localhost:11434` for Ollama.
- The current environment is Python 3.14.7. There is no Dockerfile, Compose
  file, or deployment manifest in the repository.
- The root requirements file is a broad pinned environment; the backend
  requirements file does not currently include ChromaDB, which the API uses.
- The operational page intentionally labels its current sample data
  `LOCAL_SAMPLE` and `STALE`. Live external feeds are not implemented yet.
- The GDELT SQLite database is stored with Git LFS. Streamlit's current file
  organization docs say Git LFS works with Community Cloud; LFS itself is not
  a platform blocker. The database is still a large local dataset and is not a
  live feed.

## Is Streamlit viable?

Yes, after the application is adapted to the Streamlit deployment model.
Streamlit Community Cloud deploys a Python Streamlit entry point; it does not
serve the existing Angular build as a regular single-page website or run the
current Angular + FastAPI stack as a Compose deployment.

There are two practical Streamlit shapes:

1. Rebuild selected demo workflows as Streamlit pages and import suitable
   deterministic Python services directly. This creates a separate demo UI.
2. Build a Streamlit UI that calls a separately hosted FastAPI API. This keeps
   business logic behind the API, but still requires hosting and securing the
   API and its data.

The user's proposed sequence—deploy the API, then point the frontend at its
public URL—is valid. For the current Angular UI, that means hosting Angular as
a static site and setting its API base URL to the deployed FastAPI URL. That
delivers the current application, but Streamlit is not hosting the Angular
frontend. To keep Streamlit as the frontend host, implement the pages in
Streamlit and configure the Python UI to call the API. When that call is made
server-to-server from Python, browser CORS does not apply; the API still needs
authentication, HTTPS, and network access.

Community Cloud apps sleep after 12 hours without traffic. Streamlit documents
approximate resource limits of 0.078–2 CPU cores and 690 MB–2.7 GB RAM, and
states limits can change. Runtime-generated files, including uploads, are not
guaranteed to persist across sessions. These characteristics are acceptable
for a curated, read-only showcase, but not for relying on persistent user
uploads, SQLite state, or Chroma indexing during a live demo.

## Alternatives

| Option | Can show the whole current application? | No new hosting spend? | Main trade-off | Fit for IIT Roorkee |
| --- | --- | --- | --- | --- |
| Streamlit Community Cloud UI + separately hosted FastAPI | Yes after rebuilding the UI | Potentially, if existing/free infrastructure covers API and storage | Two services to configure; free API/storage options may not preserve uploads or databases | **Closest fit to the stated Streamlit target** |
| Streamlit Community Cloud with Python services in the app | Selected flows can be ported | Yes for a limited demo | Existing FastAPI HTTP routes are bypassed; local writable data is not durable; model needs a supported runtime | Viable if demo scope and persistence expectations are explicit |
| Angular static site + FastAPI API | Yes, with the current UI | Potentially | Angular is hosted separately, so this is not a Streamlit-hosted frontend | Keeps the existing UI with the least rewrite |
| Render static frontend + free FastAPI service | Yes in UI shape, with reduced backend behavior | Yes within free limits | API sleeps after 15 minutes idle; free filesystem is ephemeral; free services cannot attach persistent disks | Possible only as a read-only sample-data preview |
| Institute-provided VM/server | Yes, with current Angular + FastAPI or a Streamlit port | Yes, if the institute provides it | Requires IT/network coordination and persistent storage | Strong option if a public/department demo URL is required |
| Hugging Face Spaces | Not as a no-cost full-stack deployment | Usually no for this Docker stack | Current docs say compute-backed Docker Spaces require a paid plan; free Static Spaces do not run the backend | Weak fit for a strict zero-budget full app |

### Recommended route for the Streamlit requirement

Keep FastAPI as the API and business-logic boundary, and implement the
Streamlit pages to call that API. This preserves the tested Python rules and
API contracts while making the user-facing demo a Streamlit application. The
existing Angular frontend can remain in the repository during the transition;
it does not need to be deleted to deliver the Streamlit demo.

For a no-budget hosted demo, first identify an existing API/data host (for
example, an institute-provided machine). Streamlit Community Cloud can host
the Python UI, but SQLite, Chroma, document uploads, auth records, and Ollama
must be available from the API service or a durable data service. If no
persistent host is available, use a seeded read-only dataset and disclose that
demo writes reset after a restart. Do not promise durable upload/index
workflows on ephemeral storage.

The Angular + FastAPI route is a valid alternative only if keeping the current
UI is more important than hosting that UI on Streamlit. In that route, host
Angular as a static site, deploy FastAPI separately, and configure the API URL
and exact CORS origins.

## Changes required before a hosted deployment

1. **Confirm the hosting boundary.** Streamlit is the intended UI target. Keep
   the existing FastAPI service as the API boundary unless a direct-import
   Streamlit demo is explicitly chosen. Identify where the API and its data
   will run.
2. **Make API configuration environment-driven.** The current
   `127.0.0.1:8001` value can be replaced with the deployed API URL. For the
   current Angular UI, inject it at build/runtime and configure exact CORS
   origins. For Streamlit, configure the API URL as an environment variable or
   Streamlit secret and call it from the Python server. Read the backend bind
   host/port, data paths, Ollama URL, and debug mode from deployment settings.
3. **Harden authentication for the selected host.** Set a new random
   `AUTH_JWT_SECRET` (the example local-development secret previously shown in
   chat must not be reused), keep auth enforcement enabled, use HTTPS, restrict
   CORS to the deployed origin, and provision a demo admin without a shared
   default password. Do not publish a real user database.
4. **Provide a complete, reproducible runtime.** Add a deployment dependency
   manifest with the actual backend imports, including ChromaDB; keep optional
   evaluation/LangSmith dependencies separate and tracing off by default.
   Choose a Python version supported by the target and pin/test that exact
   version.
5. **Decide model behavior.** For the laptop demo, run Ollama on the same
   machine and configure the API to reach it. For a remote host, either run a
   compatible local model service with the API, pre-index the demo corpus and
   disable embedding-dependent operations, or choose a deliberately approved
   embedding endpoint. Do not silently claim indexing works when embeddings
   are unreachable.
6. **Persist the data the app changes.** Store authentication, document
   metadata, Chroma vectors, uploaded originals/extracted text, and any mutable
   GDELT data on durable storage. A temporary free filesystem is insufficient
   for these write paths. Add a backup/restore check.
7. **Set honest demo data labels.** Preserve the `LOCAL_SAMPLE` and `STALE`
   operational-data state. Label GDELT as the loaded historical snapshot and
   do not present it as live. Use only synthetic or explicitly approved
   documents in a public demo.
8. **Verify the target itself.** On a clean environment, build the Angular
   production bundle, start the API with target settings, exercise login and
   role boundaries, load every demo route, test document operations only if
   durable storage/model behavior is enabled, restart the services, and confirm
   the expected data survives.

## Parv PR #1 and deployment relevance

As of this assessment, PR #1 remains open and unmerged. Its head is
`9c164b7572eb82bc42b32ac13b28b02a895d6708`, based on `8b490f8`; the current
local `main` is at `35fe8a16`. GitHub reports no checks or status entries for
that head. The PR changes 16 files and adds deterministic evaluation suites,
an evidence-extraction BOM fix, optional LangSmith tracing, and
`parv_changes.md`. It does not add Streamlit pages, containers, deployment
configuration, or a production startup contract.

Before using its branch as a release source, rebase/reconcile it with current
`main`, review and run the tests against that base, and resolve the known
dependency-manifest gap. Keep `parv_changes.md` as a maintained project change
record; its current text saying it can be deleted after merge conflicts with
the project's documentation requirement. LangSmith is optional and is not
needed for the demo.

## Official platform references checked

- [Streamlit Community Cloud app resources and hibernation](https://docs.streamlit.io/deploy/streamlit-community-cloud/manage-your-app)
- [Streamlit dependency and Python environment setup](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/app-dependencies)
- [Streamlit Community Cloud file organization and Git LFS](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/file-organization)
- [Streamlit persistence limits for runtime-generated files](https://docs.streamlit.io/develop/concepts/configuration/serving-static-files)
- [Render free service limits](https://render.com/docs/free)
- [Render persistent disk availability](https://render.com/docs/disks)
- [Hugging Face Spaces overview and hardware plans](https://huggingface.co/docs/hub/spaces-overview)

## Current gate

Streamlit is the intended demo platform. This document is a feasibility and
preparation plan; no PR was merged, no cloud service was connected, and no
application was deployed. Next, implement the Streamlit UI/API integration and
resolve the API/data hosting boundary. Any external deployment action remains
subject to the user's separate deployment approval.
