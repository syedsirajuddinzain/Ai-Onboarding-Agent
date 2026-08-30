# Testing Guidelines

- Unit tests are required for all new business logic.
- Integration tests are required for new API endpoints.
- Payment and auth code requires both unit and integration test coverage
  above 85%.
- Use `pytest` fixtures for database setup; never test against production
  data.
- Flaky tests must be fixed or quarantined within 1 sprint — they are not
  allowed to be silently ignored.
