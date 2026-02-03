OpenClaw Architecture (Sanitized Onboarding)

Overview
- A multi-component architecture enabling memory compression, LLM routing, and orchestration across a swarm of agents.
- Key components include: FastAPI Bridge, Redis storage, OpenRouter-based LLMs, Heartbeat/Reflection workers, Sandbox for code execution, GitHub archival, and a lightweight dashboard.

Core Components
- FastAPI Bridge: REST API exposing /ingest, /context, /chat, /health
- Redis: short-term memory store with TTL for memory triples and summaries
- OpenRouter: free-tier LLMs with tiered routing (FAST/DEEP/CODER/ARCHITECT) and fallback logic
- Heartbeat Worker: daily reflection, archival to long-term memory, identity updates
- MemoryCompressionService: extracts triples, compresses narratives, and generates summaries
- Sandbox: secure code execution environment with HITL approvals and quotas
- GitHub Archival: autonomous commits to private repos for long-term memory backups
- Dashboard: optional real-time monitoring and knowledge graph visualization

Data Flows (high-level)
- Ingest (API) -> MemoryCompressionService -> Redis (store) -> Context/Chat (API)
- Chat (LLM) -> OpenRouterClient (model routing, backoff, and safety layers)
- Heartbeat -> Archive -> Identity updates
- Sandbox interactions go through strict permissions and HITL checks

Observability & Safety
- Centralized health endpoints in FastAPI
- Sandboxed execution with quotas and monitoring
- Redaction via Black Box Protocol for sensitive data

Notes
- This is a sanitized, onboarding-oriented view. Do not rely on this as a production blueprint without review.
