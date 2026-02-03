OpenClaw Operations Handbook (Sanitized)

Overview
- Non-destructive, read-oriented guide to operating and validating the system in a production-like environment.

Startup & Shutdown (Safe)
- Do not modify live runtimes here. Use documented, non-invasive steps for verification only.
- Health probe: curl -sS http://localhost:8000/health
- Redis health: redis-cli ping
- Optional: run a smoke test against /health, /ingest with test payloads that do not include secrets

Observability & Logging
- Tail heartbeat_worker.log and archival_errors.log for operational signals
- Review health endpoint payload for anomalies
- Look for redactions in logs per Black Box Protocol

Change Management
- All changes to code should go through PRs and be reviewed; avoid modifying runtime behavior in onboarding runs
- Document any non-destructive doc changes in Onboarding repo and main repo as appropriate

Runbooks
- Quick-start runbook: see CODE_ORGANIZATION.md and GITHUB_ONBOARDING.md in onboarding repo for the governance model

End of Operations Handbook
