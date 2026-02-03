# Health Checks (Sanitized Onboarding)

Overview: Lightweight checks to validate the health and readiness of the live environment without affecting production.

Endpoints & checks:
- API health: curl -sS http://localhost:8000/health
- Redis: redis-cli ping (expect PONG)
- OpenRouter: verify OPENROUTER_API_KEY is set; ensure the OpenRouter client initialization path is sane
- Logs: tail -n 200 heartbeat_worker.log and archival_errors.log

Runbook (non-destructive):
- Do not perform destructive operations; use GET health and read-only probes.
- If health indicates degraded state, review the logs and status of dependent services.
