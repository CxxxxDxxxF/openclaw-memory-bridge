# Codebase Organization Plan (Sanitized Onboarding Repository)

Purpose
- Provide clear, non-destructive guidelines for organizing the codebase in a future, production-safe manner.
- Serve as a reference for contributors and reviewers to understand intended structure and migration path.

Current state (non-blocking to production)
- The live codebase is operational; we are not applying invasive restructures that could impact runtime.
- This onboarding repo hosts sanitized snapshots and governance documents; it does not reflect live production changes.

Proposed organization (non-invasive, future goals)
- Structural intent (for future migration, when safe):
  - src/            -> Python modules (main, workers, services)
  - config/         -> JSON/YAML config fragments, OpenRouter keys, deployment configs (non-secret)
  - docs/           -> Architecture, runbooks, runbooks-lite
  - scripts/        -> utility scripts (health checks, backups, validations)
  - tests/          -> basic smoke tests and test scaffolding (non-invasive)
  - on-call/        -> runbooks for operators
- Guiding principle: Never move or modify production runtime code in-place without a formal change plan and approvals.

Migration plan (non-destructive)
- Step 1: Introduce new folders and gradually relocate non-critical docs into docs/.
- Step 2: Do not alter import paths; avoid moving core modules until there is a clear, tested migration path.
- Step 3: Add a changelog entry summarizing any reorganization.
- Step 4: Validate internal references remain valid with a dry-run or local smoke tests.

Non-destructive validation and safeguards
- Run health checks and smoke tests after any organization-related changes.
- Maintain a robust backup of code before any large moves (this repo is the safe testing ground).

Governance and ownership
- This document should be reviewed during onboarding and updated with any structural decisions.
- Owners: OpenClaw Onboarding Team / DevOps

End of plan
