# SwarmOrchestrator: Multi-Agent Memory Management System

## Overview

The **SwarmOrchestrator** enables multiple specialized AI agents to collaborate on complex projects by sharing a GitHub-backed Knowledge Graph. This transforms the single-agent memory framework into a distributed, collaborative swarm intelligence system.

## Key Concepts

### 🐝 SwarmAgent

Each agent in the swarm has:
- **Role**: Specialized function (e.g., System Architect, Lead Developer, Security Auditor)
- **Memory Scope**: Shared (accessible to all) or Private (agent-specific)
- **Capabilities**: List of skills and abilities
- **Permissions**: Which agents can read/write to this agent's memory
- **Status**: Current activity state (idle, thinking, writing, handoff, etc.)

### 🔄 Agent Handoff

The **critical feature** for swarm collaboration:

When Agent A finishes their task, they create a **HandoffContext** that includes:
- Task summary and completion status
- Relevant memory triples (high-importance facts)
- Active summaries (recent context)
- Next steps and action items
- Blockers or issues
- Knowledge graph snapshot

Agent B can then **accept the handoff** and immediately have all the context needed to continue without user repetition.

### 🔗 Cross-Agent Memory Access

Agents can query each other's memories based on permissions:
```
Agent B (Coder) → queries → Agent A (Architect) → gets design decisions
```

Access is controlled by:
- Memory scope (shared vs private)
- Explicit permissions (can_read_from list)
- Collaboration matrix

### 🔒 Write Locking & Conflict Resolution

**Write Locks**: Prevent simultaneous updates to the same triple
- 30-second timeout
- Stored in Redis for distributed consistency
- Auto-clear stale locks

**Conflict Resolution**: When two agents modify the same triple:
1. Use DeepSeek-R1 (DEEP tier) to intelligently merge
2. Prefer higher importance scores
3. Prefer more recent timestamps
4. Synthesize combined truth when needed

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                    SWARM ORCHESTRATOR                           │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  ┌──────────────┐     ┌──────────────┐     ┌──────────────┐    │
│  │   System     │     │    Lead      │     │   Security   │    │
│  │   Architect  │◄───►│   Developer  │◄───►│   Auditor    │    │
│  │  (agent-001) │     │  (agent-002) │     │  (agent-003) │    │
│  └──────┬───────┘     └──────┬───────┘     └──────┬───────┘    │
│         │                    │                    │             │
│         └────────────────────┼────────────────────┘             │
│                              │                                  │
│                    ┌─────────▼──────────┐                      │
│                    │  SHARED MEMORY     │                      │
│                    │  (Redis + GitHub)  │                      │
│                    └────────────────────┘                      │
│                                                                 │
│  Handoff Flow:                                                  │
│  ┌─────────┐    HandoffContext    ┌─────────┐                  │
│  │Agent A  │ ───────────────────► │Agent B  │                  │
│  │(Done)   │                      │(Next)   │                  │
│  └─────────┘                      └─────────┘                  │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
```

## API Endpoints

### Swarm Status Dashboard

```bash
GET /swarm/status
```

Returns real-time status of all agents:
```json
{
  "timestamp": "2024-02-02T15:30:00Z",
  "total_agents": 4,
  "active_agents": 3,
  "agents": [
    {
      "agent_id": "agent-arch-001",
      "agent_role": "System Architect",
      "status": "thinking",
      "current_task": "Designing authentication service",
      "recent_triples": [
        {
          "subject": "System",
          "predicate": "requires",
          "object": "OAuth2 integration",
          "importance": 9
        }
      ]
    }
  ],
  "pending_handoffs": 1,
  "collaboration_graph": {
    "agent-arch-001": ["agent-dev-001", "agent-sec-001"]
  }
}
```

### Register Agent

```bash
POST /swarm/agent/register
Content-Type: application/json

{
  "agent_id": "agent-dev-002",
  "agent_role": "Backend Developer",
  "agent_name": "BackendBot",
  "capabilities": ["api_development", "database"],
  "memory_scope": "shared",
  "can_read_from": ["agent-arch-001"]
}
```

### Cross-Agent Memory Access

```bash
GET /swarm/context/agent-arch-001
Headers:
  X-Requester-Agent-Id: agent-dev-001
  Authorization: Bearer <api-key>
```

Allows one agent to read another's memory context.

### Create Handoff (Critical Feature)

```bash
POST /swarm/handoff
Content-Type: application/json

{
  "from_agent_id": "agent-arch-001",
  "to_agent_id": "agent-dev-001",
  "task_summary": "Completed database schema design for user authentication",
  "next_steps": [
    "Implement User model with bcrypt password hashing",
    "Create JWT token generation service",
    "Build login/logout endpoints"
  ],
  "blockers": ["Waiting for final approval on OAuth integration"],
  "priority": "high"
}
```

### Accept Handoff

```bash
GET /swarm/handoff/accept/agent-dev-001
```

Returns the full handoff context with:
- All relevant triples
- Active summaries
- Next steps
- Knowledge graph snapshot

### Update Agent Status

```bash
POST /swarm/agent/agent-dev-001/status
Content-Type: application/json

{
  "status": "thinking",
  "current_task": "Implementing JWT authentication",
  "current_focus": "Token generation and validation"
}
```

### Broadcast to Swarm

```bash
POST /swarm/broadcast
Content-Type: application/json

{
  "message": "All agents: Switching database from MySQL to PostgreSQL",
  "from_agent_id": "agent-arch-001",
  "importance": "critical"
}
```

## Swarm Configuration

The `swarm_config.json` defines the initial agent swarm:

```json
{
  "agents": [
    {
      "agent_id": "agent-arch-001",
      "agent_role": "System Architect",
      "capabilities": ["system_design", "technology_selection"],
      "memory_scope": "shared",
      "can_read_from": ["agent-sec-001", "agent-ui-001"],
      "can_write_to": ["agent-dev-001"]
    },
    {
      "agent_id": "agent-dev-001",
      "agent_role": "Lead Developer",
      "capabilities": ["backend_development", "api_implementation"],
      "memory_scope": "shared",
      "can_read_from": ["agent-arch-001", "agent-sec-001"]
    },
    {
      "agent_id": "agent-sec-001",
      "agent_role": "Security Auditor",
      "capabilities": ["security_audit", "vulnerability_assessment"],
      "memory_scope": "shared",
      "can_read_from": ["agent-arch-001", "agent-dev-001"]
    }
  ]
}
```

## Handoff Workflow Example

### Scenario: Building a User Authentication System

**Step 1: System Architect Designs**
```bash
POST /swarm/agent/agent-arch-001/status
{
  "status": "thinking",
  "current_task": "Designing authentication service architecture"
}
```

Architect adds triples:
- "System requires OAuth2 integration" (importance: 9)
- "Database needs Users table with bcrypt passwords" (importance: 8)
- "API Gateway handles JWT validation" (importance: 8)

**Step 2: Security Auditor Reviews**
```bash
GET /swarm/context/agent-arch-001
Headers: X-Requester-Agent-Id: agent-sec-001
```

Auditor reads the design and adds:
- "OAuth2 implementation needs CSRF protection" (importance: 9)
- "Rate limiting required on login endpoint" (importance: 8)

**Step 3: Architect Completes Design**
```bash
POST /swarm/handoff
{
  "from_agent_id": "agent-arch-001",
  "to_agent_id": "agent-dev-001",
  "task_summary": "Completed authentication service architecture design",
  "next_steps": [
    "Implement User model with bcrypt password hashing",
    "Create JWT token generation service",
    "Implement OAuth2 provider integration",
    "Add rate limiting middleware"
  ],
  "blockers": [],
  "priority": "high"
}
```

**Step 4: Developer Accepts Handoff**
```bash
GET /swarm/handoff/accept/agent-dev-001
```

Developer now has:
- All relevant triples (design decisions)
- Security requirements from Auditor
- Clear next steps
- No need to ask user what to do

**Step 5: Developer Updates Status**
```bash
POST /swarm/agent/agent-dev-001/status
{
  "status": "writing",
  "current_task": "Implementing User model with bcrypt",
  "current_focus": "Password hashing and validation"
}
```

## Conflict Resolution Example

### Scenario: Two Agents Edit Same Triple

**Initial State:**
```
Triple: User prefers frontend framework = "React"
```

**Conflict:**
- Agent A (Architect): Updates to "Vue.js" (importance: 7)
- Agent B (UI Designer): Updates to "Svelte" (importance: 8) - 2 seconds later

**Resolution Process:**
1. Both try to acquire write lock
2. Agent B gets lock first (2 second advantage)
3. Agent A's update queued
4. After Agent B releases lock, Agent A's update detected
5. Conflict resolution triggered with DeepSeek-R1:

```
Prompt: "Two agents made conflicting updates..."
DeepSeek-R1 analyzes:
- Agent B has higher importance (8 vs 7)
- Agent B is UI Designer (specialist authority)
- Svelte has better performance characteristics

Resolution: Prefer "Svelte"
Merged triple: User prefers frontend framework = "Svelte"
```

## Use Cases

### 1. Software Development Team
- **System Architect**: Designs architecture
- **Lead Developer**: Implements features
- **Security Auditor**: Reviews for vulnerabilities
- **UI Designer**: Creates interfaces

**Benefit**: Seamless handoffs, no context loss between phases

### 2. Content Creation Pipeline
- **Researcher**: Gathers information
- **Writer**: Creates draft content
- **Editor**: Reviews and improves
- **Publisher**: Finalizes and distributes

**Benefit**: Research flows directly to writer, editor sees all revisions

### 3. Data Science Workflow
- **Data Engineer**: Prepares datasets
- **ML Engineer**: Trains models
- **Domain Expert**: Validates results
- **Deployment Engineer**: Productionizes

**Benefit**: Model training context preserved for deployment

### 4. Legal Document Review
- **Paralegal**: Initial document analysis
- **Associate Attorney**: Drafts revisions
- **Senior Partner**: Final review
- **Compliance Officer**: Regulatory check

**Benefit**: Legal reasoning preserved across review stages

## Implementation Guide

### 1. Initialize Swarm

```python
from swarm_orchestrator import SwarmOrchestrator, get_orchestrator

# Initialize with Redis and OpenRouter
orchestrator = get_orchestrator(redis_client, openrouter_client, memory_service)
await orchestrator.initialize()
```

### 2. Register Agents

```python
from swarm_orchestrator import SwarmAgent, MemoryScope

agent = SwarmAgent(
    agent_id="agent-dev-001",
    agent_role="Lead Developer",
    agent_name="CodeSmith",
    capabilities=["backend_development", "api_implementation"],
    memory_scope=MemoryScope.SHARED,
    can_read_from=["agent-arch-001", "agent-sec-001"]
)

await orchestrator.register_agent(agent)
```

### 3. Create Handoff

```python
handoff = await orchestrator.create_handoff(
    from_agent_id="agent-arch-001",
    to_agent_id="agent-dev-001",
    task_summary="Architecture design complete",
    next_steps=["Implement API", "Add tests"],
    priority="high"
)
```

### 4. Accept Handoff

```python
context = await orchestrator.accept_handoff("agent-dev-001")

# context now contains:
# - relevant_triples: List of important facts
# - active_summaries: Recent context
# - next_steps: Action items
# - knowledge_graph_snapshot: Shared understanding
```

## Best Practices

### 1. Memory Scope Strategy
- **Shared**: Use for project-wide decisions, architecture, requirements
- **Private**: Use for agent-specific implementation details, experiments
- **Handoff**: Temporary during transitions

### 2. Importance Scoring
- **9-10**: Critical architectural decisions, security requirements
- **7-8**: Important design choices, key dependencies
- **5-6**: Normal implementation details
- **1-4**: Minor observations, temporary notes

### 3. Handoff Design
Always include:
- ✅ Clear task summary
- ✅ Specific next steps (actionable)
- ✅ Known blockers (if any)
- ✅ Priority level
- ❌ Never leave without context

### 4. Conflict Prevention
- Acquire locks before edits
- Keep write operations short
- Use high importance for critical updates
- Let DeepSeek-R1 resolve conflicts intelligently

## Monitoring & Debugging

### View Swarm Status

```bash
# Real-time dashboard
curl http://localhost:8000/swarm/status \
  -H "Authorization: Bearer <api-key>"

# Check specific agent
curl http://localhost:8000/swarm/context/agent-arch-001 \
  -H "X-Requester-Agent-Id: agent-dev-001" \
  -H "Authorization: Bearer <api-key>"
```

### Check Active Locks

```bash
# Redis CLI
redis-cli KEYS "lock:*"

# Check handoffs
redis-cli KEYS "swarm:handoff:*"
```

### View Collaboration Graph

```bash
# In Python
from swarm_orchestrator import get_orchestrator

orch = get_orchestrator()
print(orch.collaboration_matrix)
# Output: {'agent-dev-001': {'agent-arch-001', 'agent-sec-001'}, ...}
```

## Integration with Heartbeat Worker

The SwarmOrchestrator works alongside the Heartbeat Worker:

```
Heartbeat Worker (Daily @ 2 AM):
  - Archives old weekly summaries to GitHub
  - Updates identity.json with evolved preferences

SwarmOrchestrator (Real-time):
  - Manages agent interactions
  - Handles handoffs
  - Resolves conflicts
  - Tracks agent statuses
```

## Security Considerations

### 1. Permission Enforcement
- Always validate `can_read_from` permissions
- Respect `memory_scope` settings
- Log unauthorized access attempts

### 2. Write Lock Security
- 30-second timeout prevents deadlocks
- Redis-based for distributed consistency
- Auto-clear on agent disconnection

### 3. Handoff Validation
- Verify both agents exist before creating handoff
- Check agent status (not offline)
- Validate permission to handoff to target

## Performance Optimization

### 1. Redis Optimization
- Use SCAN instead of KEYS for large datasets
- Set appropriate TTLs (24h for handoffs, 1h for broadcasts)
- Pipeline multiple operations

### 2. Cross-Agent Context
- Limit context size (default 500 tokens)
- Filter by importance (≥6 for handoffs)
- Cache frequently accessed contexts

### 3. Conflict Resolution
- Use DeepSeek-R1 only for true conflicts
- Fast-path for obvious resolutions (same value)
- Fallback to importance-based if LLM fails

## Future Enhancements

- [ ] **Agent Specialization Learning**: Auto-detect agent specialties from triples
- [ ] **Predictive Handoffs**: Suggest handoffs based on task patterns
- [ ] **Swarm Consensus**: Multi-agent voting on critical decisions
- [ ] **Agent Reputation**: Track reliability and expertise scores
- [ ] **Dynamic Team Formation**: Auto-create sub-teams for specific tasks
- [ ] **Cross-Swarm Collaboration**: Inter-swarm handoffs and shared memory

## Troubleshooting

### "Access Denied" Errors
```bash
# Check permissions
redis-cli GET "swarm:agent:agent-arch-001"
# Verify can_read_from includes requester
```

### Handoff Not Found
```bash
# Check pending handoffs
redis-cli KEYS "swarm:handoff:*:agent-dev-001:*"
# Verify agent is in pending_handoffs list
```

### Lock Contention
```bash
# Clear stale locks
redis-cli KEYS "lock:*" | xargs redis-cli DEL
# Or restart orchestrator to auto-clear
```

---

**The SwarmOrchestrator transforms isolated agents into a cohesive, collaborative team that maintains project momentum without user intervention.** 🐝🔗🧠
