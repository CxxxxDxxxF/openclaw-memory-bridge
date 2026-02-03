#!/usr/bin/env venv/bin/python
"""
Execute Project Phoenix mission broadcast to the swarm
Alternative: Direct Redis injection for mission start
"""

import asyncio
import sys
import os
import json
from datetime import datetime, timezone

print("=" * 70)
print("🚀 PROJECT PHOENIX - MISSION BROADCAST SYSTEM")
print("=" * 70)

# Mission details
MISSION = {
    "mission_id": "phoenix-001",
    "title": "Project Phoenix",
    "status": "ACTIVE",
    "broadcast_time": datetime.now(timezone.utc).isoformat(),
    "from_agent": "mission-control",
    "importance": "high",
    "goal": "Build a self-destructing encrypted message service",
    "assignments": {
        "agent-arch-001": {
            "role": "System Architect",
            "name": "ArchiTech",
            "tasks": [
                "Define the Note data structure",
                "Design the message lifecycle",
                "Create API specifications",
                "Define encryption key management flow",
            ],
            "deliverables": [
                "Note Schema (subject, content, encrypted_payload, expires_at)",
                "Message State Machine (draft → encrypted → sent → read → destroyed)",
                "API Contract (POST /notes, GET /notes/:id, DELETE /notes/:id)",
            ],
        },
        "agent-dev-001": {
            "role": "Lead Developer",
            "name": "CodeSmith",
            "tasks": [
                "Draft encryption/decryption logic",
                "Implement self-destruct timer",
                "Build message storage layer",
                "Create read-once enforcement",
            ],
            "deliverables": [
                "AES-256-GCM encryption implementation",
                "Self-destruct background worker",
                "Redis storage for encrypted payloads",
                "Burn-after-reading mechanism",
            ],
        },
        "agent-sec-001": {
            "role": "Security Auditor",
            "name": "Sentinel",
            "tasks": [
                "Audit encryption algorithms",
                "Review security architecture",
                "Identify vulnerabilities",
                "Penetration testing plan",
            ],
            "deliverables": [
                "Encryption algorithm assessment",
                "Key rotation strategy",
                "Vulnerability report",
                "Security compliance checklist",
            ],
        },
    },
    "constraints": {
        "encryption": "Must use AES-256-GCM with unique IV per message",
        "key_management": "Keys must never be stored with encrypted data",
        "destruction": "Messages auto-delete after read or after 24h",
        "audit_trail": "Log all access attempts without exposing content",
    },
    "deadline": "Initial design phase: 24 hours",
    "priority": "HIGH",
}

print("\n📋 MISSION MANIFEST:")
print("-" * 70)
print(f"Mission: {MISSION['title']}")
print(f"Goal: {MISSION['goal']}")
print(f"Status: 🔥 {MISSION['status']}")
print(f"Broadcast: {MISSION['broadcast_time']}")
print(f"Priority: {MISSION['priority']}")
print(f"Deadline: {MISSION['deadline']}")

print("\n👥 AGENT ASSIGNMENTS:")
print("-" * 70)

for agent_id, assignment in MISSION["assignments"].items():
    print(f"\n🔹 {agent_id} ({assignment['name']}) - {assignment['role']}")
    print(f"   Tasks:")
    for i, task in enumerate(assignment["tasks"], 1):
        print(f"   {i}. {task}")
    print(f"   Deliverables:")
    for i, deliverable in enumerate(assignment["deliverables"], 1):
        print(f"   • {deliverable}")

print("\n🔒 SECURITY CONSTRAINTS:")
print("-" * 70)
for key, value in MISSION["constraints"].items():
    print(f"• {key.replace('_', ' ').title()}: {value}")

# Try to connect to Redis and broadcast
print("\n📡 BROADCASTING TO SWARM...")
print("-" * 70)

try:
    import redis.asyncio as redis

    async def broadcast_mission():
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
                msg_data = {
                    "from": MISSION["from_agent"],
                    "mission_id": MISSION["mission_id"],
                    "message": f"MISSION START: {MISSION['title']}. Goal: {MISSION['goal']}. "
                    f"Your assignment: {', '.join(MISSION['assignments'][agent_id]['tasks'][:2])}...",
                    "full_mission": MISSION,
                    "importance": MISSION["importance"],
                    "timestamp": MISSION["broadcast_time"],
                    "read": False,
                }

                await redis_client.setex(msg_key, 3600, json.dumps(msg_data))
                count += 1
                print(f"📨 Broadcast to {agent_id}: ✓")

            # Also store mission in a persistent key
            await redis_client.setex(
                f"mission:{MISSION['mission_id']}",
                86400 * 7,  # 7 days
                json.dumps(MISSION),
            )
            print(f"💾 Mission archived in Redis")

            await redis_client.close()
            return count

        except Exception as e:
            print(f"⚠️  Redis connection failed: {e}")
            print(f"⚠️  Mission stored locally only")
            return 0

    result = asyncio.run(broadcast_mission())

    if result > 0:
        print(f"\n✅ SUCCESS! Mission broadcast to {result} agents")
    else:
        print(f"\n⚠️  Warning: Could not broadcast to Redis")
        print(f"   Mission saved to: mission_phoenix_broadcast.json")

        # Save to file as fallback
        with open("mission_phoenix_broadcast.json", "w") as f:
            json.dump(MISSION, f, indent=2)

except ImportError:
    print("⚠️  Redis module not available")
    print(f"   Mission saved to: mission_phoenix_broadcast.json")
    with open("mission_phoenix_broadcast.json", "w") as f:
        json.dump(MISSION, f, indent=2)

print("\n" + "=" * 70)
print("🎯 PROJECT PHOENIX IS NOW LIVE!")
print("=" * 70)
print("\n📊 Next Steps:")
print("   1. Start services: docker-compose up -d")
print("   2. Check dashboard: http://localhost:8501")
print("   3. Monitor War Room tab for agent responses")
print("   4. Review broadcast messages in Redis")
print("\n🕐 Agents have 24 hours to complete initial design phase")
print("🔔 Priority: HIGH - All agents should begin immediately")
print("\n✨ May your encryption be strong and your messages self-destruct!")
print("=" * 70)
