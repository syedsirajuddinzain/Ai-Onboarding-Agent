# Deployment Guide

Services deploy to Kubernetes via Helm charts stored in `nexora-infra`.

1. Merge to `main` — this triggers a staging deploy automatically.
2. Verify the change in staging using the smoke-test suite.
3. Open a deployment request in the #devops channel tagging the on-call
   engineer.
4. Once approved, trigger the production deploy from the CI dashboard.
5. Monitor error rates and latency dashboards for 15 minutes post-deploy.
