OpenClaw Memory Bridge — GitHub Onboarding Plan (Non-Destructive)

Goal
- Publish a sanitized snapshot of the codebase and audit findings to GitHub for collaboration, versioning, and review.
- Exclude secrets, credentials, and sensitive data from the repository.

What I will publish (sanitized, read-only snapshot)
- Source code (excluding sensitive data via .gitignore)
- Project documentation and runbooks (read-only)
- System audit plan and progress notes (read-only)

What I will not publish
- Secrets, API keys, tokens, or any private credentials
- Full long_term_memory content or identity files

Repository setup options (choose one)
- Option A: I create a new GitHub repository under your account (private by default) and push the sanitized snapshot. Requires a GitHub token with repo scope or your explicit permission to run gh CLI commands.
- Option B: You provide an existing GitHub repo URL, and I push to that remote after verifying it does not contain secrets.

Recommended defaults
- Repository name: openclaw-memory-bridge
- Visibility: private (to minimize exposure of any inadvertently included data during migration)
- Branch: main (or master if you prefer)
- CI: lightweight checks (optional)

What I need from you to proceed
- Do you want me to create a new repo (Yes/No)?
- If Yes, provide: preferred repo name, visibility, and a GitHub token with repo scope or authorize via gh CLI if available.
- If No, provide the GitHub repo URL to push to.
- Confirm that identity.json and any other secrets will be kept out of commits via .gitignore (or provide a list of files to exclude).

What I will do after you confirm
- Initialize a local git repository in the project root (if not already initialized).
- Create a sanitized initial commit containing code and docs, excluding secrets.
- Add a remote to GitHub and push the initial commit.
- Open a draft PR or provide PR URL as soon as the remote is available.

Non-destructive commands (for reference)
- Initialize and commit locally (no remote):
  - git init
  - git add -A
  - git commit -m "docs: initial project snapshot for GitHub onboarding"
- Add remote (example):
  - git remote add origin https://github.com/your-org/openclaw-memory-bridge.git
- Push to remote: (after remote is configured and approved)
  - git push -u origin main

Notes
- I will ensure the following files are ignored in the snapshot:
- identity.json, .env, secrets files, and any large data files.
- If you want a more aggressive scrub, I can prune history or redact sensitive sections in a follow-up pass with review.

End of onboarding guide.
