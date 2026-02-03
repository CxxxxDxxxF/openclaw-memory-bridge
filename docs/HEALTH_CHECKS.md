# Live System Health Checks (Sanitized Onboarding)

Goal
- Provide a concise, repeatable set of checks to validate the health and readiness of the live OpenClaw environment without impacting production.

What to verify (commands can be run from the VM, in a non-destructive manner):
- System health endpoint: curl -sS http://localhost:8000/health
- Redis: redis-cli ping should return PONG
- OpenRouter: ensure OPENROUTER_API_KEY is set and client can be constructed (read-only)
- Heartbeat: check the heartbeat log for recent activity (tail -n 200 heartbeat_worker.log)
- Memory service: quick sanity call to memory endpoints (ingest/context/chat) with test values, no production data

Safe test plan (dry-run, non-destructive):
- Do not send real narrative data; use test payloads that do not contain secrets.
- Validate API key presence using a non-user-facing test call (health should reflect API availability).
- Confirm that logs show no sensitive data leakage (Black Box Protocol in place).

Suggested cadence
- Daily health checks via a small wrapper script.
- Weekly review of health dashboards and logs.

End of health checks
