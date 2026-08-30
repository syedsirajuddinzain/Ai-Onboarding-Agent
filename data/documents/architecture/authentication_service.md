# Architecture: Authentication Service

**Repository:** nexora-backend, path `auth/`
**Owned by:** Auth & Identity squad
**Language:** Python (FastAPI)

## Overview

Handles user login, JWT issuance/validation, and session management for
all Nexora products. Downstream services validate JWTs locally using the
shared public key rather than calling back to this service on every
request (to avoid a single point of failure).

## Key Components

- `auth/routes.py` — login, refresh, logout endpoints
- `auth/middleware/jwt.py` — JWT validation middleware, including the
  `validate_token()` function used by all other services
- `auth/models.py` — User and Session ORM models

## Dependencies

PostgreSQL (user store), Redis (refresh token blocklist).
