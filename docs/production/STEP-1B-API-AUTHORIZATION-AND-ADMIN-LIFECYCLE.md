# Step 1B — API Authorization and Administrator Lifecycle

Date: 2026-11-27  
Status: VERIFIED — automated verification passed; user manual security test reported complete

## Requirement

The browser login must not be the only security boundary. Direct access to
business APIs must require an active authenticated user. Role-sensitive actions
must return `403` for an authenticated user without the required role. Local
administrator changes must leave an auditable record.

## Changes made

- Enabled business API authentication by default through the existing JWT and
  active-user lookup contract.
- Kept `/api/health`, `/api/health/ready`, `/api/auth/login`, and
  `/api/auth/me` available according to their intended public/protected roles.
- Protected dashboard, risk, recovery, document, GDELT, incident-risk, and
  Agentic API routers with bearer authentication.
- Restricted Agentic approval to `ADMIN` and `DOMAIN_EXPERT`.
- Added admin-only local user endpoints:
  - `GET /api/auth/users`
  - `POST /api/auth/users`
  - `PATCH /api/auth/users/{user_id}/role`
  - `PATCH /api/auth/users/{user_id}/active`
  - `GET /api/auth/audit`
- Prevented an administrator from deactivating their own account.
- Added a SQLite-backed authentication audit table for user creation, role
  changes, and activation changes.
- Added a test-only explicit opt-out for legacy isolated route tests; runtime
  defaults remain enforcement enabled.

## Automated evidence

- Focused authorization/authentication suite: 25 passed.
- Complete backend regression at this step: 494 passed, 2 dependency
  deprecation warnings. The later Step 2 regression remains green at 500
  passed.
- The first full run had one working-directory `PYTHONPATH` failure in the
  existing lazy-initialization subprocess test; rerunning with absolute
  repository and backend paths passed all 494 tests.

## Manual security verification

The user reported this checklist as tested. Use Swagger at
`http://127.0.0.1:8001/docs` for the current local setup, or the actual backend
port if the local process is configured differently.

1. Call `GET /api/health`; expect `200` without a token.
2. Call `GET /api/gdelt/events?limit=1` without a token; expect `401`.
3. Log in as an `ADMIN`; call `GET /api/auth/users`; expect `200`.
4. Log in as an `ANALYST`; call `GET /api/auth/users`; expect `403`.
5. As `ADMIN`, create a user, change its role, deactivate it, and call
   `GET /api/auth/audit`; expect the three corresponding audit actions.
6. Attempt to deactivate the current admin account; expect `400`.
7. As `ANALYST`, submit an Agentic approval; expect `403`.
8. Deactivate a test user, then attempt login with that user; expect `401`.

## Local login configuration follow-up — 2026-11-28

The user later created an ADMIN account in the configured local auth database,
but the browser's `POST /api/auth/login` returned `500`. The request format
shown in DevTools was correct. The leading configuration cause is that
`AUTH_JWT_SECRET` was set for the separate user-creation process, while the
already-running Uvicorn process did not inherit that environment change.
Account creation itself does not sign a token.

Token-signing configuration failures are now returned as a safe `503` with an
actionable message. The project root now has a persistent, ignored `.env` with
a newly generated signing key; backend settings load it from the root
independent of the current directory. Stop the old API and run
`D:\SupplyShieldAI\run_local_api.ps1`; the launcher supplies the key to
Uvicorn and regenerates it only if the stored value is missing or too short.
Then retry login and call `GET /api/auth/me`. The local browser login has not
yet been retested after that restart. See the full [API Reference and Workflow
Guide](API-REFERENCE-AND-WORKFLOW-GUIDE.md) for commands and the complete route
catalogue. The password in the supplied DevTools screenshot and the old
signing value in the terminal screenshot were exposed; change the password
and keep using the newly generated local key. Rotating the key again
invalidates current tokens.

## Security boundary still remaining

This step does not add rate limiting, refresh-token rotation, password reset,
external identity providers, or deployment-specific secret management. Those
remain separate production-closure requirements and must not be inferred from
the presence of these local endpoints.
