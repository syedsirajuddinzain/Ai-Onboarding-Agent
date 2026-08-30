# CI/CD Process

Every PR triggers: lint, unit tests, integration tests, and a security
scan (via GitHub Actions). Merges to `main` automatically deploy to the
staging environment. Production deploys require a manual approval step
from an on-call engineer or team lead.

Rollbacks are one-click via the deployment dashboard and typically
complete within 3 minutes.
