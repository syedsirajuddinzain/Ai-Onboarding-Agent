# Architecture: User Service

**Repository:** nexora-backend, path `users/`
**Owned by:** Auth & Identity squad
**Language:** Python (FastAPI)

## Overview

Owns the canonical user/account profile data (distinct from
authentication, which only owns credentials and sessions).

## Key Components

- `users/routes.py` — profile CRUD endpoints
- `users/models.py` — Account and Profile ORM models
