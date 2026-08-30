# Development Environment Setup

1. Install Docker Desktop and Python 3.11+.
2. Clone `nexora-backend` and `nexora-frontend` from GitHub.
3. Run `docker compose up -d` in `nexora-backend` to start local
   PostgreSQL, Redis, and Kafka.
4. Copy `.env.example` to `.env` and fill in local values (ask your
   onboarding buddy for shared dev credentials if needed).
5. Run `make migrate && make seed` to set up and seed your local database.
6. Run `make dev` to start the backend on `localhost:8000`.
7. For frontend: `npm install && npm run dev` inside `nexora-frontend`.
