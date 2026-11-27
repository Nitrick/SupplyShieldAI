# SupplyShieldAI isolated demo deployment

## Deployment boundary

This package adds a Streamlit-hosted entry point around the current Angular
application and a separate container recipe for the existing FastAPI API.
The existing frontend and backend source files are not edited by this
deployment package. The build scripts make deployment copies under this
directory and apply the deployment-only API URL and browser routing settings
to those copies.

Streamlit Community Cloud hosts a small wrapper page. The API host serves the
Angular screen bundle and FastAPI routes from the same HTTPS origin, and the
Streamlit page displays that existing UI in an iframe. The FastAPI service
remains responsible for authentication, business rules, SQLite records,
Chroma vectors, GDELT access, document upload, and indexing.

SQLite and ChromaDB are compatible with this Python backend. Their files need
to live on durable storage attached to the API host. Streamlit Community Cloud
can host the UI wrapper, but its runtime filesystem is not the durable data
disk for this application's writes.

## Why this deployment shape

- Keeps the existing Angular UI and its screen flow.
- Keeps FastAPI as the business API and preserves the current endpoint
  contracts.
- Keeps deployment-only edits under this directory.
- Configures the API URL in the deployment-built Angular copy at runtime.
- Serves the Angular bundle and API from one origin, keeping browser
  authentication storage and API calls together.
- Runs the API on a host with persistent mounts for authentication, uploaded
  documents, document metadata, Chroma vectors, and the GDELT snapshot.
- Keeps Ollama open-source and local to the API host or reachable from it.

The Streamlit page is a host wrapper around the existing browser app. It does
not replace the Angular screens with a second implementation. Static hosting
for the UI is part of the API container, so Streamlit Cloud does not need a
root-level static-serving configuration file.

## What this package contains

- streamlit/app.py: Streamlit entry point.
- streamlit/build_frontend.py: stages and builds unchanged Angular source into
  the API container's static directory.
- api/prepare_snapshot.py: stages the current backend and built Angular
  bundle inside the isolated deployment folder.
- api/: Docker startup, CORS, storage initialization, requirements, and
  Compose configuration for an API host with durable volumes.
- Generated streamlit/static/frontend/ and api/source/ are deployment
  artifacts. Rebuild them after accepted source changes before publishing.

The API snapshot intentionally excludes local authentication databases,
uploaded originals, extracted user documents, document metadata databases,
and local Chroma indexes. A deployment starts with a fresh admin database and
fresh uploads/indexes. It includes the historical GDELT SQLite snapshot,
synthetic operational sample, recovery policy, and project sample supplier
documents.

## Roadmap

### Step 1 — Build the isolated package

Build the Angular static bundle and API source snapshot from the current
workspace. Confirm the Angular build succeeds and inspect the generated
deployment diff. This step does not modify the application source.

### Step 2 — Choose the persistent API runtime

Provide an existing Docker-capable host with a durable disk and a public HTTPS
API address. The host must be able to reach an Ollama service running the
configured embedding model for document indexing and retrieval. An
institute-provided VM or an existing always-on server is the best no-new-budget
fit.

### Step 3 — Configure the API securely

Set a newly generated AUTH_JWT_SECRET, CORS_ORIGINS to the exact Streamlit
app origin, and OLLAMA_BASE_URL. Keep auth enforcement enabled and debug
disabled. Put the API behind HTTPS. Create the first ADMIN account on the API
host using the bundled account script; do not use a default demo password.

### Step 4 — Deploy the Streamlit wrapper

Deploy streamlit/app.py from the selected repository and branch on Streamlit
Community Cloud. Set the API_BASE_URL Streamlit secret to the public HTTPS API
URL ending in /api. The FastAPI host serves the Angular bundle at its
/frontend/ path, so Community Cloud does not need Node.js or static-file
serving enabled.

### Step 5 — Verify the deployed demo

Use DEPLOYMENT-CHECKLIST.md to validate sign-in, role boundaries, the
existing page navigation, API loading, document upload/chunk/index/inspect,
recovery planning, agent review, and persistence after an API restart. Indexing
is complete only when the API can reach Ollama and the configured model.

## Inputs needed before a live deployment

1. The existing persistent API host or IIT Roorkee machine to use, and whether
   it can run Docker and keep Ollama reachable.
2. Access to the Streamlit Community Cloud workspace and the GitHub repository
   with permission to deploy the selected branch.
3. The intended public audience for the demo and the public API hostname, so
   the API and any reverse proxy can be configured for that exact origin.

Do not paste passwords, API tokens, or JWT secrets into chat. Sign in through
the browser when prompted, and enter secrets in the provider's protected
settings.

## Current deployment status

- Deployment files and the Angular static bundle are prepared in this folder.
- No source frontend/backend files have been changed by this deployment work.
- The deployment-only branch has been pushed; no cloud service has been
  created or deployed.
- A durable API host and provider access are still required for the full
  application.
