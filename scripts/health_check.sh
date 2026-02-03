#!/usr/bin/env bash
set -euo pipefail

echo "Running sanitized health checks (read-only)"

echo -n "Health endpoint: "
cURL -sS http://localhost:8000/health || echo "UNREACHABLE"

echo -n "Redis ping: "
redis-cli ping 2>/dev/null || echo "redis-cli not available"
echo "done"

if [ -n "${OPENROUTER_API_KEY:-}" ]; then
  echo "OpenRouter key present"
else
  echo "OpenRouter key missing"
fi

echo "Health checks complete."
