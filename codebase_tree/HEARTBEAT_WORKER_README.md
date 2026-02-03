# Heartbeat Worker: Deep Reflection & Archival System

## Overview

The `heartbeat_worker.py` is a standalone background worker that performs "Deep Reflection" on agent memory, evolving short-term Redis-backed memories into long-term agent identity files.

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                    HEARTBEAT WORKER                             │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  ┌──────────────┐     ┌──────────────────┐                     │
│  │ APScheduler  │────▶│ Reflection Cycle │ (Every 24h @ 2am)   │
│  └──────────────┘     └────────┬─────────┘                     │
│                                │                               │
│  ┌─────────────────────────────▼─────────────────────────────┐ │
│  │                    REFLECTION PIPELINE                     │ │
│  ├────────────────────────────────────────────────────────────┤ │
│  │                                                            │ │
│  │  1. SCAN: Find all agent sessions in Redis                 │ │
│  │                                                            │ │
│  │  2. CONSOLIDATE: 7 DailySummaries → 1 WeeklySummary        │ │
│  │     └─ DeepSeek-R1 (DEEP tier) for synthesis              │ │
│  │     └─ Extract: Preferences, Architecture, Lessons        │ │
│  │                                                            │ │
│  │  3. ARCHIVE: WeeklySummaries (7+ days) → long_term_memory │ │
│  │     └─ Markdown format with Knowledge Graph               │ │
│  │                                                            │ │
│  │  4. UPDATE: identity.json when core preferences evolve    │ │
│  │     └─ Self-correction: React → Svelte detection          │ │
│  │                                                            │ │
│  └────────────────────────────────────────────────────────────┘ │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
```

## 3-Tier Memory Hierarchy

```
SHORT-TERM          MEDIUM-TERM           LONG-TERM
(Redis)             (Redis)               (File System)
┌─────────┐        ┌───────────┐         ┌────────────────┐
│ Raw     │───────▶│  Daily    │────────▶│   Weekly       │
│ Triples │        │ Summaries │  24h    │   Summaries    │
│         │        │           │         │                │
└─────────┘        └───────────┘         └───────┬────────┘
                                                 │
                                                 ▼ 7 days
                                        ┌────────────────┐
                                        │ long_term_     │
                                        │ memory.md      │
                                        └────────────────┘
                                                 │
                                                 ▼
                                        ┌────────────────┐
                                        │ identity.json  │
                                        │ (Self-         │
                                        │  Correction)   │
                                        └────────────────┘
```

## Features

### 🧠 Deep Reflection Cycle (Daily @ 2:00 AM)

**Consolidation Process:**
1. Scans Redis for all `memory:{agent_id}:{session_id}` keys
2. Identifies DailySummaries older than 24 hours
3. Groups 7+ dailies into a batch
4. Calls **DeepSeek-R1** (via OpenRouter DEEP tier) to synthesize:
   - Overview of the week's themes
   - Persistent user preferences (React vs Svelte, PostgreSQL vs MongoDB)
   - Architectural evolution (deployment changes, stack updates)
   - Lessons learned (failed attempts, corrections)
   - Knowledge graph (people, projects, technologies)

### 📦 Long-Term Archival

**Weekly → Markdown Archive:**
- WeeklySummaries older than 7 days are moved to `long_term_memory.md`
- Format includes:
  - Date range and metadata
  - Comprehensive summary
  - Key learnings (up to 10)
  - Knowledge graph with entities organized by type
  - Clear markdown headers for readability

### 🔄 Identity Self-Correction

**Dynamic Identity Updates:**
- Monitors `identity.json` for each agent
- Compares new WeeklySummary against existing identity
- Detects preference changes: `"React" → "Svelte"`
- Updates identity file with:
  - New core preferences
  - Tech stack changes
  - Communication style evolution
  - Change log with timestamps

### 💰 Token Usage Tracking

All OpenRouter calls (DeepSeek-R1) are tracked:
- Token count per reflection cycle
- Cost estimates (at $0.002/1K tokens for free tier)
- Aggregated reporting per session

## Configuration

### Environment Variables

```bash
# Required
export OPENROUTER_API_KEY="your-openrouter-key"
export REDIS_URL="redis://localhost:6379/0"

# Optional (defaults shown)
export REFLECTION_HOUR="2"           # 2:00 AM UTC
export REFLECTION_MINUTE="0"
export APP_URL="http://localhost:8000"
export APP_NAME="OpenClaw Memory Bridge"
```

### Files Generated

| File | Purpose | Format |
|------|---------|--------|
| `long_term_memory.md` | Archived weekly summaries | Markdown |
| `identity.json` | Agent identity profiles | JSON |
| `heartbeat_worker.log` | Execution logs | Text |

## Running the Worker

### As Standalone Process

```bash
# Install dependencies
pip install -r requirements.txt

# Run the worker
python heartbeat_worker.py
```

### As Sidecar to FastAPI (Docker Compose)

```yaml
# docker-compose.yml
version: '3.8'

services:
  api:
    build: .
    ports:
      - "8000:8000"
    environment:
      - REDIS_URL=redis://redis:6379/0
      - OPENROUTER_API_KEY=${OPENROUTER_API_KEY}
    depends_on:
      - redis

  heartbeat:
    build: .
    command: python heartbeat_worker.py
    environment:
      - REDIS_URL=redis://redis:6379/0
      - OPENROUTER_API_KEY=${OPENROUTER_API_KEY}
      - REFLECTION_HOUR=2
      - REFLECTION_MINUTE=0
    depends_on:
      - redis
      - api
    volumes:
      - ./long_term_memory.md:/app/long_term_memory.md
      - ./identity.json:/app/identity.json
      - ./heartbeat_worker.log:/app/heartbeat_worker.log

  redis:
    image: redis:7-alpine
```

### Run Now (Manual Trigger)

```python
# In Python REPL
import asyncio
from heartbeat_worker import HeartbeatWorker

async def run_now():
    worker = HeartbeatWorker()
    await worker.initialize()
    await worker.run_reflection_cycle()

asyncio.run(run_now())
```

## Example Output

### Console Log

```
================================================================================
🧠 STARTING DEEP REFLECTION CYCLE
================================================================================
📊 Found 3 active sessions to process
🔍 Processing session: openclaw-agent-001:session-abc
  📝 Consolidating 7 daily summaries...
  ✅ Created weekly summary: This week focused on finalizing the QuantumFlow...
  📦 Archiving 1 weekly summaries...
  ✅ Archived 1 weekly summaries to long_term_memory.md
  🔄 Identity updated: frontend_framework changed from 'React' to 'Svelte'
  💾 Identity saved to identity.json

🔍 Processing session: openclaw-agent-002:session-xyz
  ⏭️  Only 2 old dailies, skipping consolidation
  ...

================================================================================
📊 REFLECTION CYCLE COMPLETE
================================================================================
Duration: 12.5s
Sessions processed: 3
Daily summaries processed: 14
Weekly summaries created: 2
Weekly summaries archived: 1
Identity updates: 1
Total tokens used: 2847
Cost estimate: $0.0057

🔄 Identity Evolution:
  - openclaw-agent-001: frontend_framework: 'React' → 'Svelte'
================================================================================
```

### Generated long_term_memory.md

```markdown
## Weekly Reflection: 2024-01-15 to 2024-01-21

**Agent:** openclaw-agent-001  
**Session:** session-abc  
**Archived:** 2024-01-28 02:00:15 UTC

### Summary
This week focused on finalizing the QuantumFlow project architecture. Major decision to switch from React to Svelte for better performance. Database remained PostgreSQL despite initial MongoDB exploration.

### Key Learnings
- React bundle size was too large for target mobile users
- Svelte's compile-time optimization solved performance issues
- MongoDB's eventual consistency unacceptable for financial data
- Team prefers technical documentation over verbal explanations

### Knowledge Graph
```
Entities:

People:
  - Alex Chen (CTO)
  - Sarah Johnson (Lead Dev)
  - Mike Ross (DevOps)

Projects:
  - QuantumFlow
  - Legacy Migration

Technologies:
  - Svelte
  - PostgreSQL
  - Kubernetes
  - Redis

Concepts:
  - ACID Compliance
  - Bundle Optimization
  - Microservices
```

---
```

### Updated identity.json

```json
{
  "agents": [
    {
      "agent_id": "openclaw-agent-001",
      "created_at": "2024-01-15T10:00:00Z",
      "last_updated": "2024-01-28T02:00:15Z",
      "version": "1.0.0",
      "core_preferences": {
        "database": "PostgreSQL",
        "frontend_framework": "Svelte",
        "deployment": "Kubernetes",
        "documentation_preference": "technical"
      },
      "tech_stack": {
        "database": "PostgreSQL",
        "frontend": "Svelte",
        "deployment": "Kubernetes",
        "cache": "Redis"
      },
      "change_log": [
        {
          "timestamp": "2024-01-28T02:00:15Z",
          "field": "frontend_framework",
          "old_value": "React",
          "new_value": "Svelte",
          "source": "weekly_reflection"
        }
      ]
    }
  ]
}
```

## Implementation Details

### Reflection Prompt (DeepSeek-R1)

```text
You are an AI assistant performing "Deep Reflection" on a week's worth of agent conversations.

Your task: Synthesize 7 daily summaries into ONE cohesive weekly summary.

Create a comprehensive weekly summary that includes:
1. OVERVIEW: The major themes and developments this week
2. PERSISTENT PREFERENCES: Any user preferences that were established or reinforced
3. ARCHITECTURAL EVOLUTION: Changes in technical decisions or system architecture
4. LESSONS LEARNED: Insights from failed attempts, contradictions, or corrections
5. KNOWLEDGE GRAPH: Key entities (people, projects, technologies) and their relationships

Focus on extracting long-term insights that should persist in the agent's identity.
```

### Identity Change Detection

```python
def detect_identity_changes(old_identity, new_weekly_summary):
    changes = []
    
    # Extract preferences from summary
    new_prefs = extract_preferences(new_weekly_summary)
    
    # Compare each preference
    for key, new_value in new_prefs.items():
        old_value = old_identity.get(key)
        
        if old_value and old_value != new_value:
            changes.append({
                "field": key,
                "old": old_value,
                "new": new_value
            })
    
    return changes
```

## Monitoring & Debugging

### View Logs

```bash
# Real-time log monitoring
tail -f heartbeat_worker.log

# Last reflection cycle
grep "REFLECTION CYCLE" heartbeat_worker.log | tail -5

# Identity updates
grep "Identity updated" heartbeat_worker.log
```

### Redis Inspection

```bash
# List all memory keys
redis-cli KEYS "memory:*"

# Check specific agent
redis-cli GET "memory:openclaw-agent-001:session-abc" | jq '.daily_summaries | length'
redis-cli GET "memory:openclaw-agent-001:session-abc" | jq '.weekly_summaries | length'
```

### Manual Reflection Test

```python
# Force immediate reflection (for testing)
python -c "
import asyncio
from heartbeat_worker import HeartbeatWorker

async def test():
    w = HeartbeatWorker()
    await w.initialize()
    await w.run_reflection_cycle()

asyncio.run(test())
"
```

## Performance Considerations

- **Scheduling**: APScheduler uses minimal resources between cycles
- **Redis Scan**: Uses SCAN (not KEYS) for production safety
- **Batch Processing**: Consolidates 7 dailies at a time to minimize API calls
- **Token Budget**: DeepSeek-R1 calls use ~400-800 tokens per weekly summary
- **File I/O**: Appends to markdown (O(1)) rather than rewriting

## Troubleshooting

### Worker Won't Start

```bash
# Check Redis connection
redis-cli ping

# Check OpenRouter API key
curl -H "Authorization: Bearer $OPENROUTER_API_KEY" \
  https://openrouter.ai/api/v1/auth/key

# Check environment variables
echo $REDIS_URL $OPENROUTER_API_KEY
```

### No Reflections Generated

```bash
# Verify daily summaries exist
redis-cli KEYS "memory:*" | xargs -I {} redis-cli GET {} | jq '.daily_summaries'

# Check if summaries are old enough (24+ hours)
# Adjust REFLECTION_HOUR for testing
export REFLECTION_HOUR=$(date +%H)
```

### Identity Not Updating

```bash
# Check identity.json permissions
ls -la identity.json

# Verify identity structure
python -c "import json; print(json.load(open('identity.json'))['agents'][0]['core_preferences'])"
```

## Integration with Main System

The worker runs independently but shares:
- **Redis**: Same database as FastAPI service
- **Files**: `identity.json` and `long_term_memory.md` are read by the API
- **Logging**: Separate log file for background operations

### API Endpoint to Trigger Reflection

Add to `main.py`:

```python
@app.post("/admin/trigger-reflection")
async def trigger_reflection(api_key: str = Depends(verify_api_key)):
    """Manually trigger reflection cycle (admin only)."""
    import subprocess
    result = subprocess.run(
        ["python", "heartbeat_worker.py", "--once"],
        capture_output=True,
        text=True
    )
    return {"status": "completed", "output": result.stdout}
```

## Future Enhancements

- [ ] Multi-week summary consolidation (Monthly summaries)
- [ ] Vector embedding of archived memories for semantic search
- [ ] Conflict resolution when multiple sessions have contradictory identities
- [ ] Automatic soul file updates based on long-term patterns
- [ ] Integration with external knowledge bases (Notion, Confluence)

---

**The Heartbeat Worker ensures your agents evolve, learn, and maintain a coherent long-term identity.** 💓🧠
