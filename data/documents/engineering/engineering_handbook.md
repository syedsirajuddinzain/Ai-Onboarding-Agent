# Nexora Engineering Handbook

## Team Structure

Engineering is organized into four squads: Payments, Auth & Identity,
Notifications, and Platform/API Gateway. Each squad owns its services
end-to-end, including on-call.

## Tech Stack

- Backend: Python (FastAPI), Go for high-throughput payment services
- Frontend: React + TypeScript
- Data: PostgreSQL (primary), Redis (caching/queues), Kafka (events)
- Infra: Kubernetes on AWS, Terraform for provisioning

## Engineering Principles

1. Ship small, reviewable changes.
2. Every service must have health checks and structured logging.
3. Breaking API changes require a deprecation window of at least 30 days.
4. Write tests for anything handling money or auth.
