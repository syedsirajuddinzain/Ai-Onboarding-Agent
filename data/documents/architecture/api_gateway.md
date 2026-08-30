# Architecture: API Gateway

**Repository:** nexora-backend, path `api/`
**Owned by:** Platform squad

## Overview

Single entry point for external API traffic. Handles rate limiting,
request routing to internal services, and API key validation for
third-party integrators.

## Key Components

- `api/gateway.py` — routing and rate-limit middleware
- `api/middleware/` — shared middleware (logging, auth passthrough)
