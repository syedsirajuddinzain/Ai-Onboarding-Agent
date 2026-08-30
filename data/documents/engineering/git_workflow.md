# Git Workflow

Nexora uses trunk-based development with short-lived feature branches.

## Branch Naming

`feature/<ticket-id>-short-description`, e.g. `feature/PAY-231-retry-webhooks`

## Workflow

1. Branch off `main`.
2. Commit in small, logical chunks with clear messages.
3. Open a pull request early (draft PRs are encouraged).
4. Rebase on `main` before requesting final review.
5. Squash-merge once approved and CI is green.

Direct pushes to `main` are disabled for all repositories.
