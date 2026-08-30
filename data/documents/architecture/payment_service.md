# Architecture: Payment Service

**Repository:** nexora-backend, path `payments/`
**Owned by:** Payments squad
**Language:** Python (FastAPI) with a Go-based settlement worker

## Overview

Processes payment intents, handles webhook retries from payment
processors, and reconciles settlements. This is one of the highest-risk
services in the codebase — all changes require 2 reviewer approvals per
the Pull Request Guidelines.

## Key Components

- `payments/routes.py` — payment intent creation and status endpoints
- `payments/webhooks.py` — inbound webhook handling with retry logic
- `payments/settlement/` — Go worker for nightly settlement batches

## Dependencies

PostgreSQL, Kafka (payment events), external payment processor APIs.
