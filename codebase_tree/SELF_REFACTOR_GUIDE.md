# Self-Refactor Guide: First Autonomous Optimization

## Overview

This guide walks you through handling the first self-generated optimization proposal from the R&D Agent (OptiMizer). The swarm can now analyze its own performance, identify inefficiencies, and propose code improvements autonomously.

## Prerequisites

- Multi-Agent Swarm running with all services (API + Dashboard)
- Redis connected and operational
- At least 50 API calls recorded for meaningful analysis
- R&D Agent configured in `swarm_config.json`

## The Self-Optimization Loop

```
┌─────────────────────────────────────────────────────────────┐
│  1. PERFORMANCE AUDITOR                                      │
│     • Tracks token usage per agent                          │
│     • Calculates cost-to-output ratios                      │
│     • Identifies tier misuse (DEEP for simple tasks)        │
└──────────────────┬──────────────────────────────────────────┘
                   │
                   ▼
┌─────────────────────────────────────────────────────────────┐
│  2. R&D AGENT (OptiMizer)                                   │
│     • Scans codebase for bottlenecks                        │
│     • Drafts optimizations in Sandbox                       │
│     • Generates unified diffs                               │
└──────────────────┬──────────────────────────────────────────┘
                   │
                   ▼
┌─────────────────────────────────────────────────────────────┐
│  3. HUMAN REVIEW (You)                                      │
│     • Review side-by-side diff                              │
│     • Click "Run Tests" to validate                         │
│     • Click "Apply" to merge changes                        │
└──────────────────┬──────────────────────────────────────────┘
                   │
                   ▼
┌─────────────────────────────────────────────────────────────┐
│  4. AUTO-COMMIT                                             │
│     • Changes applied to codebase                           │
│     • Git archival commits changes                          │
│     • Heartbeat worker logs optimization                    │
└─────────────────────────────────────────────────────────────┘
```

## Step-by-Step: Your First Self-Refactor

### Step 1: Generate Data for Analysis

Before the R&D agent can propose optimizations, you need usage data. Run some operations:

```bash
# Start the services
docker-compose up -d

# Run stress test to generate token usage data
python stress_test.py

# Or make some API calls manually
curl -X POST http://localhost:8000/chat \
  -H "Authorization: Bearer dev-key-change-in-production" \
  -H "Content-Type: application/json" \
  -d '{
    "agent_id": "agent-dev-001",
    "session_id": "test-session",
    "message": "What is the best database for a fintech app?",
    "tier": "DEEP"
  }'
```

**Tip:** Mix FAST and DEEP tier calls. The auditor will flag agents using DEEP tier for >70% of calls.

### Step 2: Trigger Self-Analysis

Open the dashboard at http://localhost:8501 and navigate to the **🔬 SELF-IMPROVEMENT** tab.

1. Click **"🧬 TRIGGER SELF-ANALYSIS"**
2. Wait for the R&D agent to complete analysis (30-60 seconds)
3. The agent will:
   - Analyze token usage patterns
   - Scan allowed code paths for bottlenecks
   - Search for redundant memory triples
   - Create optimization proposals

### Step 3: Review Performance Metrics

After analysis, you'll see **Performance Metrics** cards:

```
┌────────────────────────────────────────┐
│  agent-dev-001                         │
│  Success: 85%                         │
│  Tokens/exec: 1,247                   │
│  Avg time: 2,340ms                    │
│  ⚠️ Deep ratio: 85%                   │
└────────────────────────────────────────┘
```

**Color coding:**
- 🟢 Green (≥90%): Healthy
- 🟡 Yellow (70-89%): Needs attention
- 🔴 Red (<70%): Critical inefficiency

### Step 4: Examine Optimization Proposals

Proposals appear in the **Optimization Proposals** section:

```
🔬 Reduce nested loops in process_triples() [PROPOSED]
└─ Expander (click to view)
   ┌────────────────────────────────────────┐
   │ ID: ref_a7f3b2d8e4c1                  │
   │ Type: code_refactor                   │
   │ Status: 🟡 proposed                   │
   │ Target: memory_compression_service.py │
   │ Estimated Savings: 450 tokens/call    │
   │ Risk Level: low                       │
   └────────────────────────────────────────┘
   
   [🧪 TEST] [🔧 APPLY] [❌ REJECT]
   
   ☑️ Show Diff View
```

### Step 5: Review the Diff

Check the **"Show Diff View"** checkbox to see:

**Unified Diff:**
```diff
--- a/memory_compression_service.py
+++ b/memory_compression_service.py
@@ -145,8 +145,10 @@
     async def process_triples(self, triples: List[MemoryTriple]):
-        results = []
-        for triple in triples:
-            result = await self.process_one(triple)
-            results.append(result)
-        return results
+        # Optimized: Use asyncio.gather for parallel processing
+        tasks = [self.process_one(t) for t in triples]
+        return await asyncio.gather(*tasks)
```

**Side-by-Side:**
```
🔴 ORIGINAL:                    🟢 PROPOSED:
results = []                     tasks = [self.process_one(t) 
for triple in triples:              for t in triples]
    result = await self.          return await asyncio.
        process_one(triple)           gather(*tasks)
    results.append(result)
return results
```

### Step 6: Run Automated Tests

Before applying, click **"🧪 TEST"**:

1. The system will:
   - Execute proposed code in sandbox
   - Run `test_integration.py`
   - Check for regressions
   - Measure performance improvement

2. Test results display:
   ```
   ✅ All tests passed
   
   Execution time: 2.3s
   Memory usage: 45MB
   Tests: 15 passed, 0 failed
   
   Performance improvement: +23%
   ```

3. If tests pass, the status changes to **"tested"**

### Step 7: Apply the Optimization

Once tests pass, click **"🔧 APPLY"**:

⚠️ **Warning:** This will modify your codebase!

What happens:
1. ✅ Backup created: `memory_compression_service.py.backup.1704067200`
2. ✅ Changes applied to source file
3. ✅ Proposal status → "applied"
4. ✅ Heartbeat worker commits changes via Git archival
5. ✅ Memory triple created: "Applied optimization ref_a7f3b2d8e4c1"

### Step 8: Verify the Change

Check the logs:
```bash
# View heartbeat worker log
tail -f heartbeat_worker.log

# Should see:
# [2024-01-01 02:00:01] INFO: Applied optimization proposal ref_a7f3b2d8e4c1
# [2024-01-01 02:00:02] INFO: Changes committed to Git
# [2024-01-01 02:00:03] INFO: Token efficiency improved by 18%
```

Check the archive:
```bash
# View long-term memory
cat long_term_memory.md

# Should see new entry:
# ## Weekly Reflection: 2024-W01
# ### Optimizations Applied
# - ref_a7f3b2d8e4c1: Reduced nested loops in process_triples()
#   - Impact: -450 tokens/call, +23% speed
```

## Types of Optimizations

### 1. Code Refactoring 🔬

**What:** Algorithm improvements, better async patterns, reduced complexity

**Example findings:**
- Nested loops → Parallel processing
- String concatenation in loops → `.join()`
- Redundant I/O → Batching
- Synchronous calls in async context

**Risk levels:**
- Low: Simple pattern replacements (safe to auto-apply)
- Medium: Logic changes (requires review)
- High: Architectural changes (requires testing)

### 2. Memory De-duplication 🧠

**What:** Merge semantically similar memory triples

**Example:**
```
Before:                    After:
User prefers dark mode     User prefers [dark mode, 
User prefers blue theme        blue theme] interface
User prefers compact UI    
```

**Benefits:**
- 20-40% reduction in memory tokens
- Faster context retrieval
- More coherent summaries

### 3. Tier Optimization ⚡

**What:** Automatically route simple tasks to FAST tier

**Detection criteria:**
- DEEP tier usage >70%
- Low complexity queries
- Repetitive patterns

**Action:**
- Propose tier downgrade for specific query types
- Update agent prompts with tier guidance

## Best Practices

### For Operators

1. **Always test before applying** - Even "low risk" changes can have edge cases

2. **Review the diff** - Understand what changed and why

3. **Check backups** - Verify `.backup.{timestamp}` files exist before applying

4. **Monitor after application** - Watch error rates for 30 minutes post-apply

5. **Start conservative** - Only apply "low" risk proposals initially

### For Developers

1. **Write tests** - The system runs `test_integration.py` - make it comprehensive

2. **Document complexity** - Add complexity comments to help the R&D agent:
   ```python
   # Complexity: O(n²) - R&D: Consider optimization
   async def process_nested(items):
       for a in items:
           for b in items:
               await compare(a, b)
   ```

3. **Keep functions small** - Easier for the agent to analyze and optimize

## Troubleshooting

### "No proposals generated"

**Causes:**
- Insufficient usage data (< 50 calls)
- All agents already optimized
- R&D agent not configured

**Fix:**
```bash
# Generate more usage data
python stress_test.py --turns 100

# Verify R&D config
grep -A 20 'agent-rnd-001' swarm_config.json
```

### "Tests failed"

**Common issues:**
1. **Import errors** - Proposed code missing imports
2. **API changes** - Refactor changed function signatures
3. **Edge cases** - Optimization breaks rare scenarios

**Resolution:**
- Reject the proposal
- The R&D agent will learn from the failure
- Check `archival_errors.log` for details

### "Cannot apply proposal"

**Check:**
1. File permissions on target file
2. Disk space for backup
3. Git repository status (must be clean)

### "R&D Agent offline"

**Verify service health:**
```bash
curl http://localhost:8000/swarm/self-improvement/metrics \
  -H "Authorization: Bearer dev-key-change-in-production"
```

**Should return:**
```json
{
  "success": true,
  "metrics": {...}
}
```

## Metrics Reference

### Performance Metrics

| Metric | Target | Warning | Critical |
|--------|--------|---------|----------|
| Success Rate | ≥90% | 70-89% | <70% |
| Deep Ratio | <50% | 50-70% | >70% |
| Cost-to-Output | <1.5 | 1.5-2.0 | >2.0 |
| Tokens/Call | <2000 | 2000-5000 | >5000 |

### Optimization Impact

The R&D agent estimates savings based on:

```python
estimated_savings = (
    current_tokens_per_call * call_frequency * efficiency_gain
) - optimization_overhead
```

**Example:**
- Current: 2000 tokens/call, 100 calls/day
- Optimization: 30% efficiency gain
- Daily savings: 60,000 tokens

## Advanced: Manual Proposal Creation

You can manually trigger the R&D agent to analyze specific code:

```python
# From Python console
import asyncio
from self_improvement_service import get_self_improvement_service

async def analyze_specific_file():
    service = get_self_improvement_service()
    
    # Force analysis of specific file
    bottlenecks = await service.rnd_agent.scan_codebase(
        target_files=["memory_compression_service.py"],
        optimization_focus="memory"  # or "performance", "readability"
    )
    
    # Create proposals for each bottleneck
    for issue in bottlenecks:
        proposal = await service.create_refactor_proposal(
            file_path=issue["file"],
            function_name=None,
            issue=issue
        )
        print(f"Created: {proposal.proposal_id}")

asyncio.run(analyze_specific_file())
```

## API Endpoints

All dashboard actions are available via API:

```bash
# Trigger analysis
curl -X POST http://localhost:8000/swarm/self-improvement/analyze \
  -H "Authorization: Bearer dev-key-change-in-production"

# List proposals
curl http://localhost:8000/swarm/self-improvement/proposals \
  -H "Authorization: Bearer dev-key-change-in-production"

# Get proposal details
curl http://localhost:8000/swarm/self-improvement/proposals/ref_a7f3b2d8e4c1 \
  -H "Authorization: Bearer dev-key-change-in-production"

# Test proposal
curl -X POST http://localhost:8000/swarm/self-improvement/proposals/ref_a7f3b2d8e4c1/test \
  -H "Authorization: Bearer dev-key-change-in-production"

# Apply proposal
curl -X POST http://localhost:8000/swarm/self-improvement/proposals/ref_a7f3b2d8e4c1/apply \
  -H "Authorization: Bearer dev-key-change-in-production"
```

## Summary

Your Multi-Agent Swarm now has a **Self-Optimization Loop**:

1. **Monitors** its own performance continuously
2. **Identifies** inefficiencies automatically
3. **Proposes** optimizations with full diffs
4. **Tests** changes before applying
5. **Archives** changes via Git

**Key Benefits:**
- 🎯 20-40% reduction in token usage
- ⚡ 15-30% faster response times
- 🧠 Leaner, more efficient memory
- 🔧 Continuous automatic improvement

**Next Steps:**
- Let the swarm run for a week to accumulate data
- Review weekly reflection archives
- Tune optimization targets in `swarm_config.json`
- Consider auto-applying "low" risk proposals

---

**Status:** ✅ SELF-OPTIMIZATION ACTIVE
**Last Analysis:** Check dashboard for timestamp
**Pending Proposals:** Check "🔬 SELF-IMPROVEMENT" tab
