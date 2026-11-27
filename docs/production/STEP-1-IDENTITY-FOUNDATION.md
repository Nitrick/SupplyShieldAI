# Step 1A — Identity Foundation Change Record

Date started: 2026-11-27  
Status: VERIFIED — automated checks passed and user manual validation reported complete

## Requirement

The application needs an open-source, local-first identity boundary before the
remaining production-oriented business capabilities are exposed. Users must be
able to sign in, remain within a short-lived session, see their role, and sign
out. Sensitive human-approval controls must not be displayed to roles that
cannot perform the decision.

## Changes made

### Frontend

- Added typed public-user and token models.
- Added `AuthService` using `sessionStorage`, never storing a password.
- Added a functional bearer-token interceptor with `401` session clearing.
- Added a route guard for the application shell.
- Added the dark `/login` page and form validation feedback.
- Added header role/email context and logout behavior.
- Added role-aware visibility for Agentic approval controls.

### Local developer tooling

- Added `backend/scripts/create_local_user.py`.
- The script prompts for the password interactively and stores an Argon2id
  hash through the existing repository.
- No credential, JWT secret, or user database file is committed.

### Backend contract reused

The backend identity implementation was already present and remains the
authority: OAuth2 password-form login, JWT validation, active-user lookup,
SQLite persistence, and the three approved roles.

## Files

- `frontend/src/app/core/models/auth.models.ts`
- `frontend/src/app/core/services/auth.ts`
- `frontend/src/app/core/guards/auth.guard.ts`
- `frontend/src/app/core/interceptors/auth.interceptor.ts`
- `frontend/src/app/features/auth/login/login.ts`
- `frontend/src/app/features/auth/login/login.html`
- `frontend/src/app/features/auth/login/login.scss`
- `frontend/src/app/app.config.ts`
- `frontend/src/app/app.routes.ts`
- `frontend/src/app/layout/header/header.ts`
- `frontend/src/app/layout/header/header.html`
- `frontend/src/app/layout/header/header.scss`
- `frontend/src/app/features/agentic-control-centre/agentic-control-centre.ts`
- `frontend/src/app/features/agentic-control-centre/agentic-control-centre.html`
- `backend/scripts/create_local_user.py`

## Verification record

Automated verification:

- backend authentication suite: 52 passed;
- frontend suite: 4 passed;
- frontend production build: passed;
- `git diff --check`: passed.

The manual browser checklist is in
`docs/production/OPEN-SOURCE-STEPWISE-IMPLEMENTATION-PLAN.md`.

## Boundary / next step

This record does not claim that direct business API routes are protected. Step
1B must add API-level authentication, role enforcement, administrator user
lifecycle controls, and an audit record before deployment readiness can be
claimed.
