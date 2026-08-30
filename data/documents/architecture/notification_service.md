# Architecture: Notification Service

**Repository:** nexora-backend, path `notifications/`
**Owned by:** Notifications squad
**Language:** Python (FastAPI)

## Overview

Sends transactional email, SMS, and push notifications, consuming events
from Kafka (e.g. `payment.succeeded`, `user.onboarded`).

## Key Components

- `notifications/consumers.py` — Kafka consumer entrypoints
- `notifications/templates/` — Jinja2 email templates
- `notifications/providers/` — email/SMS provider adapters
