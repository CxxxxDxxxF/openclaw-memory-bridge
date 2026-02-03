#!/usr/bin/env venv/bin/python
"""
Execute Mission Optimization - OpenRouter Free Tier Configuration
Budget: $0 - Maximum efficiency on free tier
"""

import asyncio
import sys
import os
import json
from datetime import datetime, timezone

print("=" * 75)
print("⚡ MISSION OPTIMIZATION - OPENROUTER FREE TIER")
print("💰 BUDGET: $0 | CONSTRAINT: 20 Requests Per Minute (RPM)")
print("=" * 75)

# Mission details
MISSION = {
    "mission_id": "phoenix-002",
    "title": "Mission Optimization - Free Tier Configuration",
    "parent_mission": "phoenix-001",
    "status": "ACTIVE",
    "broadcast_time": datetime.now(timezone.utc).isoformat(),
    "from_agent": "mission-control",
    "importance": "critical",
    "budget": "$0",
    "constraint": "OpenRouter Free Tier - 20 RPM limit per model",
    "goal": "Build a functional, free-tier encrypted service that survives rate limits",
    "tactical_model_map": {
        "architect": {
            "model_ids": [
                "google/gemini-2.5-pro-exp-03-25:free",
                "meta-llama/llama-3.3-70b-instruct:free",
            ],
            "context_window": "1M tokens (Gemini)",
            "rpm_limit": 20,
            "use_case": "Architectural planning and general logic",
        },
        "developer": {
            "model_ids": [
                "mistralai/devstral-2512:free",
                "qwen/qwen3-coder-480b-instruct:free",
            ],
            "specialization": "Agentic coding and multi-file projects",
            "rpm_limit": 20,
            "use_case": "Core Python service implementation",
        },
        "security": {
            "model_ids": ["meta-llama/llama-3.3-70b-instruct:free"],
            "capability": "GPT-4 level reasoning",
            "rpm_limit": 20,
            "use_case": "Spot logical flaws in encryption",
        },
    },
    "assignments": {
        "agent-arch-001": {
            "role": "System Architect",
            "name": "ArchiTech",
            "task": "Design routing logic and rate limit handling",
            "model_assignment": {
                "primary": "google/gemini-2.5-pro-exp-03-25:free",
                "fallback": "meta-llama/llama-3.3-70b-instruct:free",
            },
            "specifications": {
                "context_advantage": "1M token window holds entire project blueprint",
                "routing_strategy": [
                    "Implement intelligent tier switching: FAST (Gemini) vs DEEP (Llama)",
                    "Design request queuing system for 20 RPM constraint",
                    "Create circuit breaker pattern for 429 errors",
                    "Implement cross-model fallback chain",
                ],
                "rate_limit_handling": [
                    "Token bucket algorithm for request smoothing",
                    "Request coalescing for batch operations",
                    "Priority queue: Critical > High > Normal > Low",
                    "Exponential backoff starting at 1s, max 60s",
                ],
            },
            "deliverables": [
                "Router configuration with model fallbacks",
                "Rate limit manager class",
                "Request queue with priority levels",
                "Circuit breaker implementation",
                "Documentation: 20 RPM survival guide",
            ],
        },
        "agent-dev-001": {
            "role": "Lead Developer",
            "name": "CodeSmith",
            "task": "Implement core service with robust error handling",
            "model_assignment": {
                "primary": "mistralai/devstral-2512:free",
                "fallback": "qwen/qwen3-coder-480b-instruct:free",
            },
            "specifications": {
                "coding_specialization": "Agentic coding tuned for multi-file projects",
                "implementation_requirements": [
                    "Exponential backoff wrapper for ALL API calls",
                    "Jitter addition to prevent thundering herd",
                    "Retry strategy: 3 attempts with 1s, 2s, 4s delays",
                    "429 error detection and graceful degradation",
                ],
                "code_structure": {
                    "api_client.py": "Wrapped OpenRouter client with backoff",
                    "rate_limiter.py": "Token bucket + request queue",
                    "circuit_breaker.py": "Fail-fast for cascading failures",
                    "retry_decorator.py": "Reusable @retry_with_backoff decorator",
                },
            },
            "deliverables": [
                "Exponential backoff implementation (exponential_backoff.py)",
                "API client with automatic retry (openrouter_client_v2.py)",
                "Rate limit handling middleware",
                "429 error recovery system",
                "Unit tests for rate limiting scenarios",
            ],
        },
        "agent-sec-001": {
            "role": "Security Auditor",
            "name": "Sentinel",
            "task": "CRITICAL SECURITY CHECK - Data privacy protection",
            "model_assignment": {
                "primary": "meta-llama/llama-3.3-70b-instruct:free",
                "capability": "GPT-4 level reasoning for flaw detection",
            },
            "specifications": {
                "critical_constraint": "🚨 FREE MODELS LOG DATA FOR TRAINING",
                "security_protocol": "Black Box Pattern - Encrypted payload isolation",
                "rules": [
                    "🚫 NEVER send encrypted_payload to LLM in plain text",
                    "✅ ONLY send non-sensitive metadata (expiry, size, status, checksum)",
                    "🔒 Payload must remain opaque 'black box' to OpenRouter",
                    "📋 All LLM-bound data must be metadata-only",
                ],
                "implementation": {
                    "metadata_schema": {
                        "message_id": "uuid (safe)",
                        "expires_at": "timestamp (safe)",
                        "size_bytes": "integer (safe)",
                        "status": "enum (safe)",
                        "checksum": "hash (safe)",
                        "encryption_algorithm": "string (safe) - e.g., 'AES-256-GCM'",
                        "encrypted_payload": "🚫 NEVER INCLUDE - Must be NULL or absent",
                    },
                    "validation_layer": "Pre-send sanitization filter",
                    "audit_log": "Track what data enters LLM context",
                },
            },
            "deliverables": [
                "Black Box Protocol specification",
                "Data sanitization filter (sanitize_for_llm.py)",
                "Pre-send validation layer",
                "Security audit checklist for free tier",
                "Privacy impact assessment report",
                "Example: Safe vs Unsafe context windows",
            ],
        },
    },
    "technical_requirements": {
        "rate_limiting": {
            "max_rpm": 20,
            "strategy": "Token bucket + exponential backoff",
            "graceful_degradation": "Queue requests, notify user of delay",
            "emergency_mode": "Switch to local mock LLM if all limits hit",
        },
        "error_handling": {
            "429_too_many_requests": "Exponential backoff with jitter",
            "401_unauthorized": "Fail fast, alert immediately",
            "402_payment_required": "Switch to fallback model",
            "503_service_unavailable": "Circuit breaker + retry queue",
        },
        "security_hardening": {
            "plain_text_prohibition": "Strict - encrypted_payload NEVER in LLM context",
            "metadata_only": "All LLM context limited to schema fields",
            "audit_trail": "Log all LLM API calls with data classification",
        },
    },
    "success_criteria": [
        "Service operates within 20 RPM constraint without crashes",
        "429 errors handled gracefully with automatic retry",
        "No encrypted_payload ever sent to OpenRouter",
        "Fallback models activate seamlessly on primary failure",
        "Unit tests pass for all rate limiting scenarios",
    ],
    "deadline": "48 hours for complete free-tier optimization",
    "priority": "CRITICAL - Blocking requirement for zero-budget operation",
}

print("\n📋 MISSION OPTIMIZATION BRIEF:")
print("-" * 75)
print(f"Mission: {MISSION['title']}")
print(f"Parent Mission: {MISSION['parent_mission']}")
print(f"Budget: {MISSION['budget']}")
print(f"Constraint: {MISSION['constraint']}")
print(f"Status: 🔥 {MISSION['status']}")
print(f"Priority: {MISSION['priority']}")
print(f"Deadline: {MISSION['deadline']}")

print("\n🎯 TACTICAL MODEL MAP (Free Tier 2026):")
print("-" * 75)

print("\n🏗️  ARCHITECT (ArchiTech):")
print("   Primary: google/gemini-2.5-pro-exp-03-25:free")
print("   Fallback: meta-llama/llama-3.3-70b-instruct:free")
print("   Context: 1M tokens - holds entire project blueprint")
print("   Task: Design routing logic + 20 RPM rate limit handling")

print("\n💻 DEVELOPER (CodeSmith):")
print("   Primary: mistralai/devstral-2512:free")
print("   Fallback: qwen/qwen3-coder-480b-instruct:free")
print("   Specialization: Agentic coding for multi-file projects")
print("   Task: Implement exponential backoff wrapper for all API calls")

print("\n🛡️  SECURITY (Sentinel):")
print("   Model: meta-llama/llama-3.3-70b-instruct:free")
print("   Capability: GPT-4 level reasoning")
print("   ⚠️  CRITICAL: Free models log data for training!")
print("   🚨 CONSTRAINT: Encrypted_payload NEVER sent to LLM in plain text")
print("   Task: Black Box Protocol - only metadata to OpenRouter")

print("\n📊 RATE LIMIT STRATEGY:")
print("-" * 75)
print("• Max: 20 requests per minute per model")
print("• Algorithm: Token bucket + exponential backoff")
print("• Backoff: 1s → 2s → 4s (max 60s with jitter)")
print("• Fallback: Automatic model switching on 429/402 errors")
print("• Emergency: Local mock LLM if all limits exceeded")

print("\n🔒 SECURITY PROTOCOL (Black Box Pattern):")
print("-" * 75)
print("✅ ALLOWED in LLM context:")
print("   • message_id (UUID)")
print("   • expires_at (timestamp)")
print("   • size_bytes (integer)")
print("   • status (enum: draft|encrypted|sent|read|destroyed)")
print("   • checksum (hash)")
print("   • encryption_algorithm (string: 'AES-256-GCM')")
print("")
print("🚫 FORBIDDEN in LLM context:")
print("   • encrypted_payload (MUST be NULL or absent)")
print("   • encryption_key (obviously)")
print("   • Any decrypted content")
print("")
print("📝 Rule: Payload remains opaque 'black box' to OpenRouter")

# Try to connect to Redis and broadcast
print("\n📡 BROADCASTING OPTIMIZATION MISSION TO SWARM...")
print("-" * 75)

try:
    import redis.asyncio as redis

    async def broadcast_optimization():
        try:
            redis_client = redis.from_url("redis://localhost:6379/0")
            await redis_client.ping()
            print("✅ Connected to Redis")

            # Broadcast to each agent
            count = 0
            for agent_id in MISSION["assignments"].keys():
                msg_key = (
                    f"swarm:broadcast:{agent_id}:{int(datetime.now().timestamp())}"
                )

                assignment = MISSION["assignments"][agent_id]
                model_info = assignment["model_assignment"]

                msg_data = {
                    "from": MISSION["from_agent"],
                    "mission_id": MISSION["mission_id"],
                    "parent_mission": MISSION["parent_mission"],
                    "message": f"⚡ FREE TIER OPTIMIZATION REQUIRED. "
                    f"Budget: {MISSION['budget']}. "
                    f"Constraint: {MISSION['constraint']}. "
                    f"Your models: {', '.join(model_info.get('primary', '').split(':')[:1])}... "
                    f"Task: {assignment['task']}",
                    "full_mission": MISSION,
                    "importance": MISSION["importance"],
                    "timestamp": MISSION["broadcast_time"],
                    "read": False,
                    "budget_alert": "ZERO_BUDGET_OPERATION",
                    "critical_constraints": [
                        "20 RPM limit",
                        "Exponential backoff required",
                        "Black Box security protocol",
                    ],
                }

                await redis_client.setex(msg_key, 3600, json.dumps(msg_data))
                count += 1

                # Also store in agent's personal queue
                agent_queue_key = f"agent:{agent_id}:missions"
                await redis_client.lpush(
                    agent_queue_key,
                    json.dumps(
                        {
                            "mission_id": MISSION["mission_id"],
                            "timestamp": MISSION["broadcast_time"],
                            "priority": MISSION["priority"],
                        }
                    ),
                )
                await redis_client.ltrim(agent_queue_key, 0, 99)  # Keep last 100

                print(f"📨 Optimization mission to {agent_id}: ✓")
                print(f"   └─ Models: {model_info.get('primary', 'N/A')}")
                print(f"   └─ Task: {assignment['task'][:60]}...")

            # Store mission in persistent key
            await redis_client.setex(
                f"mission:{MISSION['mission_id']}",
                86400 * 7,  # 7 days
                json.dumps(MISSION),
            )
            print(f"💾 Optimization mission archived in Redis")

            # Create rate limit tracker
            await redis_client.setex(
                "swarm:rate_limits:config",
                86400 * 30,  # 30 days
                json.dumps(
                    {
                        "max_rpm": 20,
                        "models": MISSION["tactical_model_map"],
                        "active": True,
                        "created": MISSION["broadcast_time"],
                    }
                ),
            )
            print(f"📊 Rate limit configuration stored")

            await redis_client.close()
            return count

        except Exception as e:
            print(f"⚠️  Redis connection failed: {e}")
            print(f"⚠️  Mission stored locally only")
            return 0

    result = asyncio.run(broadcast_optimization())

    if result > 0:
        print(f"\n✅ SUCCESS! Optimization mission broadcast to {result} agents")
    else:
        print(f"\n⚠️  Warning: Could not broadcast to Redis")
        print(f"   Mission saved to: mission_phoenix_optimization.json")

        # Save to file as fallback
        with open("mission_phoenix_optimization.json", "w") as f:
            json.dump(MISSION, f, indent=2)

except ImportError:
    print("⚠️  Redis module not available")
    print(f"   Mission saved to: mission_phoenix_optimization.json")
    with open("mission_phoenix_optimization.json", "w") as f:
        json.dump(MISSION, f, indent=2)

print("\n" + "=" * 75)
print("⚡ FREE TIER OPTIMIZATION MISSION ACTIVE")
print("=" * 75)

print("\n📋 Implementation Plan Required:")
print("-" * 75)

print("\n🏗️  ArchiTech - Routing Logic:")
print("   1. Implement tier switching: Gemini (FAST) vs Llama (DEEP)")
print("   2. Design token bucket for 20 RPM smoothing")
print("   3. Create priority queue (Critical > High > Normal > Low)")
print("   4. Build circuit breaker for cascade failure prevention")

print("\n💻 CodeSmith - Exponential Backoff:")
print("   1. Wrap ALL OpenRouter calls with retry decorator")
print("   2. Implement: delay = min(60, 2^attempt + random_jitter)")
print("   3. Handle 429 errors gracefully with automatic retry")
print("   4. Create fallback chain: Primary → Fallback → Local Mock")

print("\n🛡️  Sentinel - Black Box Protocol:")
print("   ⚠️  CRITICAL SECURITY REQUIREMENT")
print("   1. Implement sanitize_for_llm() filter")
print("   2. Schema validation: metadata only, no payload")
print("   3. Pre-send audit: log all data entering LLM context")
print("   4. Create 'black box' wrapper class for encrypted data")

print("\n📊 Success Metrics:")
print("-" * 75)
for criterion in MISSION["success_criteria"]:
    print(f"   • {criterion}")

print("\n🕐 Timeline:")
print("-" * 75)
print(f"   • Deadline: {MISSION['deadline']}")
print(f"   • Priority: {MISSION['priority']}")
print(f"   • Budget: {MISSION['budget']}")

print("\n📊 Next Steps:")
print("   1. Start services: docker-compose up -d")
print("   2. Check dashboard: http://localhost:8501")
print("   3. Review 'mission_phoenix_optimization.json' for full specs")
print("   4. Monitor War Room for agent implementation plans")

print("\n⚠️  REMEMBER:")
print("   • 20 RPM = 1 request every 3 seconds average")
print("   • Free models log data - NEVER send encrypted_payload")
print("   • Exponential backoff is MANDATORY for all API calls")
print("   • Circuit breaker prevents cascade failures")

print("\n✨ Goal: A functional encrypted service that survives on $0 budget!")
print("=" * 75)
