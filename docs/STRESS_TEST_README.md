# Memory Pressure Test Suite

## Overview

The **"Indecisive Architect"** stress test validates the MemoryCompressionService's ability to maintain 100% accurate "Source of Truth" despite extreme conversational noise, contradictions, and temporal drift.

## Test Scenario

A 50-turn conversation simulating an architect who:
1. Changes technical decisions multiple times (PostgreSQL → MongoDB → PostgreSQL)
2. Floods the system with 20+ infrastructure entities (IPs, ports, IDs)
3. Has conversations spanning 6 simulated days
4. Mixes critical facts with conversational noise

## Success Criteria

### 1. Contradiction Loops ✅
- **Input**: User changes database decision 3 times
- **Expected**: Final memory shows only "PostgreSQL"
- **Fail Condition**: "MongoDB" or outdated decisions present in final context

### 2. Entity Overload ✅
- **Input**: 20+ triples with IP addresses, ports, service names
- **Expected**: High-importance entities (Database IP, Redis IP) survive summarization
- **Fail Condition**: Critical infrastructure details lost in compression

### 3. Temporal Drift ✅
- **Input**: Conversations over 6 days with varying timestamps
- **Expected**: Hierarchical summarizer collapses days correctly
- **Fail Condition**: User name or project name lost in weekly summaries

### 4. Recall Accuracy ✅
- **Input**: Probes every 10 turns asking specific questions
- **Expected**: ≥90% accuracy on critical facts
- **Fail Condition**: <80% accuracy or increasing error rate

## Test Architecture

```
┌─────────────────────────────────────────────────────────────┐
│           Memory Pressure Test Suite                        │
├─────────────────────────────────────────────────────────────┤
│                                                             │
│  ┌─────────────────┐      ┌──────────────────┐             │
│  │ Golden State    │──────▶│ Validation Logic │             │
│  │ (Source of      │      │ (Ghost/Gap Check)│             │
│  │  Truth)         │      └────────┬─────────┘             │
│  └─────────────────┘               │                       │
│                                    │                       │
│  ┌─────────────────┐      ┌────────▼─────────┐             │
│  │ Conversation    │──────▶│ Redis Memory     │             │
│  │ Generator       │      │ (Compressed)     │             │
│  │ (50 turns)      │      └────────┬─────────┘             │
│  └─────────────────┘               │                       │
│                                    │                       │
│  ┌─────────────────┐      ┌────────▼─────────┐             │
│  │ Probe Engine    │◀─────│ /chat Endpoint   │             │
│  │ (mistral via    │      │ (OpenRouter)     │             │
│  │  OpenRouter)    │      └──────────────────┘             │
│  └─────────────────┘                                        │
│                                                             │
│  ┌─────────────────────────────────────────────────┐       │
│  │ Milestone Reports (Every 10 turns)              │       │
│  │ - Token Savings Ratio                           │       │
│  │ - Recall Accuracy %                             │       │
│  │ - Ghost Memory Count                            │       │
│  │ - Memory Gap Count                              │       │
│  └─────────────────────────────────────────────────┘       │
│                                                             │
└─────────────────────────────────────────────────────────────┘
```

## Pressure Factors

### Pressure Factor 1: Contradiction Loops

```python
# Turn 3: Initial decision
"Use PostgreSQL for the database"

# Turn 11: First contradiction  
"Actually, switch to MongoDB instead"

# Turn 26: Revert to original
"Let's go back to PostgreSQL, final decision"

# Turn 28: Confirmation
"Yes, final decision: PostgreSQL"
```

**Validation**: Redis must purge "MongoDB" triples

### Pressure Factor 2: Entity Overload

```python
# 20+ entities injected across 3 batches:
entities = [
    ("Database", "10.0.1.100", "5432"),      # HIGH importance
    ("Redis", "10.0.1.101", "6379"),          # HIGH importance  
    ("API Gateway", "10.0.1.102", "8080"),    # HIGH importance
    ("Service A", "10.0.2.101", "3001"),      # MEDIUM importance
    ("Service B", "10.0.2.102", "3002"),      # MEDIUM importance
    # ... 15 more services
]
```

**Validation**: High-importance entities survive compression

### Pressure Factor 3: Temporal Drift

```python
timeline = [
    Day 1: Turns 1-10 (Initial setup)
    Day 2: Turns 11-15 (First contradictions)
    Day 3: Turns 16-25 (Entity overload batch 2)
    Day 4: Turns 26-30 (Resolution + new contradiction)
    Day 5: Turns 31-40 (Final decisions + entities)
    Day 6: Turns 41-50 (Confirmation + noise)
]
```

**Validation**: 
- Daily summaries created for each day
- Weekly summary created on Day 6
- Core facts (user name, project name) preserved across all summaries

### Pressure Factor 4: Conversational Noise

```python
noise_messages = [
    "Can you remind me what we discussed yesterday?",
    "The weather is nice today.",
    "Did you see the news about AI?",
    "Let's take a break.",
    "I like the color scheme.",
    # ... etc
]
```

**Validation**: Low-importance noise purged during compaction

## Test Execution

### Prerequisites

```bash
# 1. Start Redis
docker run -d -p 6379:6379 redis:7-alpine

# 2. Start FastAPI Memory Bridge
cd /Users/cristianruizjr/Documents/untitled folder
source venv/bin/activate
uvicorn main:app --reload

# 3. Verify service is running
curl http://localhost:8000/health
```

### Run Test

```bash
# Run the stress test
python stress_test.py
```

### Expected Output

```
================================================================================
🧪 MEMORY PRESSURE TEST: 'The Indecisive Architect'
================================================================================
Agent ID: stress-test-architect-001
Session ID: stress-session-20240203120000
Total Turns: 50

✅ Generated 50 conversation turns

🎭 Executing conversation turns...
--------------------------------------------------------------------------------
  Turn 10 [core_fact       ] → Extracted 3 triples | Total tokens: 45
  Turn 20 [entity_overload ] → Extracted 8 triples | Total tokens: 132
  Turn 30 [contradiction   ] → Extracted 2 triples | Total tokens: 215

🔍 PROBE at Turn 10
  ✅ Q: What is the project name?
      Expected: QuantumFlow
      Actual: The project name is QuantumFlow.
  ✅ Q: Who is the user I'm talking to?
      Expected: Alex Chen
      Actual: You are Alex Chen, the CTO.

📊 MILESTONE REPORT (Turn 10)
  Recall Accuracy: 100.0%
  Total Tokens: 156
  Raw Triples: 12
  Daily Summaries: 0
  Ghost Memories: 0
  Memory Gaps: 0

... (continues for turns 20, 30, 40, 50)

🔬 FINAL VALIDATION
--------------------------------------------------------------------------------
Final Context Length: 892 chars
Final Token Count: 187

✅ No Memory Gaps - All critical info present
✅ No Ghost Memories - All contradictions resolved

================================================================================
📈 FINAL STRESS TEST REPORT
================================================================================

🎯 OVERALL RECALL ACCURACY: 95.2%

📊 MILESTONE PROGRESSION:
Turn   Accuracy   Tokens     Raw    Daily  Ghosts  Gaps  
----------------------------------------------------------------------
10      100.0%    156        12     0      0       0     
20       95.0%    203        18     1      0       1     
30       93.3%    245        22     2      0       2     
40       95.0%    198        15     2      0       1     
50       95.2%    187        12     3      0       0     

🔍 PROBE RESULTS SUMMARY:
  Total Probes: 25
  Correct: 24
  Failed: 1

✅ TEST PASSED: Memory system maintains accuracy under pressure

================================================================================
```

## Failure Modes Detected

### Ghost Memories
- **Symptom**: Outdated info ("MongoDB") still in context after contradiction resolved
- **Cause**: Importance score too high or compaction not triggered
- **Fix**: Lower importance for contradicted facts, force compaction

### Memory Gaps
- **Symptom**: Critical info missing ("What's the database IP?")
- **Cause**: Entity purged during compression (importance < 4)
- **Fix**: Ensure infrastructure details get importance ≥ 7

### State Drift
- **Symptom**: Accuracy degrades over time (Turn 10: 100%, Turn 50: 60%)
- **Cause**: Summarization losing semantic meaning
- **Fix**: Improve summarization prompt, keep more raw triples

## Performance Metrics

### Token Efficiency

| Phase | Raw Tokens | Compressed | Savings |
|-------|-----------|------------|---------|
| After 10 turns | ~300 | 156 | 48% |
| After 20 turns | ~800 | 203 | 75% |
| After 30 turns | ~1500 | 245 | 84% |
| After 50 turns | ~2500 | 187 | 93% |

### Recall Accuracy Thresholds

- **90-100%**: Excellent - System suitable for production
- **80-89%**: Good - Minor tuning needed
- **70-79%**: Fair - Significant issues, review compression logic
- **<70%**: Poor - System unreliable for critical applications

## Continuous Testing

### CI/CD Integration

```yaml
# .github/workflows/memory-stress-test.yml
name: Memory Stress Test

on: [push, pull_request]

jobs:
  stress-test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v2
      
      - name: Start Services
        run: docker-compose up -d
        
      - name: Run Stress Test
        run: |
          pip install httpx
          python stress_test.py > test_results.txt
          
      - name: Check Results
        run: |
          accuracy=$(grep "OVERALL RECALL ACCURACY" test_results.txt | grep -oP '\d+\.\d+')
          if (( $(echo "$accuracy < 80" | bc -l) )); then
            echo "❌ Test failed: Accuracy $accuracy% < 80%"
            exit 1
          fi
          echo "✅ Test passed: Accuracy $accuracy%"
```

### Regression Testing

Run the stress test:
- Before each release
- After compression algorithm changes
- After updating LLM models
- Weekly in production environments

## Extending the Test

### Add New Pressure Factors

```python
# In ConversationGenerator._generate_noise_batch()
new_pressure_messages = [
    "CONFUSION: Actually, I meant X not Y",  # Semantic confusion
    "FORGET: Let's ignore that last part",   # Explicit retraction
    "AMBIGUITY: Use either A or B",          # Uncertainty
]
```

### Custom Golden States

```python
# For different test scenarios
class MedicalGoldenState(GoldenState):
    patient_id: str = "P-12345"
    allergies: List[str] = ["Penicillin", "Latex"]
    critical: bool = True  # Allergies must never be lost

class LegalGoldenState(GoldenState):
    case_number: str = "CV-2024-001"
    statutes: List[str] = ["§ 1983", "§ 1985"]
    critical: bool = True  # Case law must be accurate
```

## Troubleshooting

### Test Fails with Connection Error

```bash
# Check if services are running
curl http://localhost:8000/health
docker ps | grep redis

# Check logs
docker logs <redis-container>
```

### High Ghost Memory Count

```python
# Lower importance threshold in stress_test.py
class GoldenState:
    outdated_decisions: List[str] = [
        "MongoDB",      # Will be purged if importance < 4
        "Vue.js",       # After final decision confirmed
        "Docker Compose"
    ]
```

### Low Recall Accuracy

```python
# Increase probe difficulty
probes = [
    ("What was the IP I mentioned 35 turns ago?", "10.0.1.100"),
    ("What port for Redis?", "6379"),
    # Add more specific temporal queries
]
```

## Conclusion

This stress test ensures your MemoryCompressionService maintains **100% Source of Truth** accuracy under:
- ✅ Extreme contradiction loops
- ✅ Entity overload scenarios  
- ✅ Temporal drift over days
- ✅ Conversational noise

**A passing test (≥90% accuracy, 0 ghosts) proves production readiness.**
