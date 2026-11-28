# FastAPI demo service package

The API container serves the Angular static bundle at /frontend/ and the
existing FastAPI endpoints at /api/. Both are served from the same HTTPS host,
so the browser uses one origin for login storage and API calls. The Streamlit
wrapper embeds the Angular page from this host.

The API container is built from a snapshot under deployment/api/source. The
snapshot is generated from the current workspace and does not edit backend/
or pipelines/. It contains the backend application, deterministic pipeline
modules, the project's historical GDELT database, approved synthetic demo
data, and the generated Angular bundle. It excludes local accounts, uploaded
documents, extracted user files, document/chunk databases, and Chroma indexes.

## Persistent paths

Attach durable storage at these exact paths:

- /app/data/application: authentication accounts and agent run history.
- /app/data/rag: uploaded files, extracted text, document/chunk SQLite data,
  and Chroma vectors.
- /app/data/external/gdelt: the GDELT snapshot and any later database updates.

The startup process copies the packaged sample documents and GDELT snapshot
into empty mounts, creates the document metadata database and Chroma
collection, then starts FastAPI. Keep these mounts when recreating or updating
the container.

## Required environment

The Compose example reads deployment/api/.env. Set:

- AUTH_JWT_SECRET to a newly generated random secret.
- AUTH_ENFORCEMENT_ENABLED to true.
- DEBUG to false.
- CORS_ORIGINS to the API HTTPS origin, without a wildcard.
- OLLAMA_BASE_URL to an Ollama endpoint reachable from this API container.
- EMBEDDING_MODEL to a model installed on that Ollama service, currently
  nomic-embed-text.

The Streamlit app receives the public API address ending in /api as the
API_BASE_URL secret. The wrapper derives the frontend URL from it. Put the API
behind a TLS reverse proxy or a provider's HTTPS endpoint. The example binds
container port 8000 to loopback on the Docker host for a host-level reverse
proxy.

For a Docker host running Ollama on the same machine, host.docker.internal may
work as the OLLAMA_BASE_URL hostname. On an institute or cloud host, configure
the actual reachable Ollama service address. The user's laptop localhost is
not visible from a remote API container.

## Build and launch

From the repository root, build the Angular bundle and then prepare the
deployment snapshot:

    python deployment/streamlit/build_frontend.py
    python deployment/api/prepare_snapshot.py

From deployment/api, create a private .env based on .env.example and start
the service:

    docker compose up --build -d

The account creator is available inside the running container:

    docker compose exec api python /app/backend/scripts/create_local_user.py --email admin@example.org --role ADMIN

It prompts for a password without placing it in shell history. Use an
organization-approved address and a unique password.

## Updating the demo

After frontend, backend, or pipeline changes are accepted in the project
source, rebuild the deployment bundle and snapshot before publishing. This
keeps the demo isolated and repeatable while leaving original source files
untouched.
