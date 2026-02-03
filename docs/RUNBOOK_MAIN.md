# Runbook: Organize Codebase (Main Repo, Sanitized)

Purpose
- Define a safe, non-destructive workflow to organize codebase documentation in the main repository.

Scope
- Changes are documentation-only; no production code, secrets, or runtime configurations touched.

Workflow Overview
- Create a dedicated branch (feature/organize-docs-main).
- Add docs: ARCHITECTURE.md, OPERATIONS.md, ONBOARDING.md, CONTRIBUTING.md, HEALTH.md, HEALTH_CHECKS.md.
- Add a small health_check.sh script for local health probing (non-destructive).
- Open a PR with a clear justification and reviewer notes.

Quality & Safeguards
- Ensure no secrets are included in commits (scrub if necessary).
- Validate that the commit touches only docs and scripts, not code.
- After merge, add a short changelog entry describing the organization update.

End of runbook.
