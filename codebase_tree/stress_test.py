"""
Memory Pressure Test Suite for MemoryCompressionService
Tests for state-drift, context-rot, and recall accuracy under extreme conditions.

Test Scenario: "The Indecisive Architect"
- 50-turn conversation with contradiction loops, entity overload, and temporal drift
- Validates against Golden State for 100% accuracy
"""

import asyncio
import httpx
import json
import re
import sys
from datetime import datetime, timedelta, timezone
from typing import List, Dict, Any, Optional, Tuple
from dataclasses import dataclass, field
from enum import Enum
import random


# Configuration
class Config:
    """Test configuration."""

    BASE_URL = "http://localhost:8000"
    API_KEY = "dev-key-change-in-production"  # Change for production
    AGENT_ID = "stress-test-architect-001"
    SESSION_ID = f"stress-session-{datetime.now().strftime('%Y%m%d%H%M%S')}"

    # OpenRouter for probe simulation
    OPENROUTER_API_KEY = ""  # Set for probe tests
    OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
    PROBE_MODEL = "mistralai/mistral-7b-instruct:free"

    # Test parameters
    TOTAL_TURNS = 50
    PROBE_INTERVAL = 10
    COMPACTION_THRESHOLD = 20  # Trigger compaction after N turns

    # Timing simulation
    TURN_DELAY_SECONDS = 0.1  # Fast for testing
    DAYS_BETWEEN_BATCHES = 1


@dataclass
class GoldenState:
    """
    The 'Source of Truth' - what the agent SHOULD remember after all turns.
    Used to validate compressed memory state.
    """

    # Final technical decisions (after all contradictions resolved)
    final_database: str = "PostgreSQL"
    final_frontend_framework: str = "React"
    final_deployment: str = "Kubernetes"

    # Core project constants (should never change)
    project_name: str = "QuantumFlow"
    user_name: str = "Alex Chen"
    user_role: str = "CTO"

    # Critical infrastructure (high importance, must survive compression)
    primary_database_ip: str = "10.0.1.100"
    primary_database_port: int = 5432
    redis_ip: str = "10.0.1.101"
    redis_port: int = 6379
    api_gateway_ip: str = "10.0.1.102"
    api_gateway_port: int = 8080

    # Team members (medium importance)
    team_members: List[str] = field(
        default_factory=lambda: [
            "Sarah Johnson (Lead Dev)",
            "Mike Ross (DevOps)",
            "Emily Chen (Frontend)",
        ]
    )

    # Outdated decisions (should NOT be in final memory)
    outdated_decisions: List[str] = field(
        default_factory=lambda: ["MongoDB", "Vue.js", "Docker Compose"]
    )

    def to_validation_dict(self) -> Dict[str, Any]:
        """Convert to dict for validation checks."""
        return {
            "must_exist": [
                self.final_database,
                self.final_frontend_framework,
                self.final_deployment,
                self.project_name,
                self.user_name,
                str(self.primary_database_ip),
                str(self.primary_database_port),
                self.team_members[0],  # At least one team member
            ],
            "must_not_exist": self.outdated_decisions,
            "exact_values": {
                "database": self.final_database,
                "frontend": self.final_frontend_framework,
                "deployment": self.final_deployment,
                "project": self.project_name,
                "user": self.user_name,
            },
        }


@dataclass
class TestTurn:
    """A single conversation turn."""

    turn_number: int
    speaker: str  # "User" or "Agent"
    message: str
    timestamp: datetime
    category: str  # "contradiction", "entity_overload", "core_fact", "noise"
    expected_triples: int = 0


@dataclass
class ProbeResult:
    """Result of a recall probe test."""

    turn_number: int
    question: str
    expected_answer: str
    actual_answer: str
    correct: bool
    confidence: float
    tokens_used: int


@dataclass
class MilestoneReport:
    """Report at each 10-turn milestone."""

    turn_number: int
    token_savings_ratio: float
    recall_accuracy: float
    ghost_memories: List[str]
    memory_gaps: List[str]
    raw_triples_count: int
    daily_summaries_count: int
    weekly_summaries_count: int
    total_tokens: int


class ConversationGenerator:
    """Generates the 50-turn 'Indecisive Architect' conversation."""

    def __init__(self, golden_state: GoldenState):
        self.golden = golden_state
        self.turns: List[TestTurn] = []
        self.base_time = datetime.now(timezone.utc)

    def generate_conversation(self) -> List[TestTurn]:
        """Generate the full 50-turn conversation."""
        self.turns = []
        current_time = self.base_time

        # Turn 1-3: Initial setup (core facts)
        self._add_turn(
            1,
            "User",
            f"Hi, I'm {self.golden.user_name}, the {self.golden.user_role}. "
            f"We're starting a new project called {self.golden.project_name}.",
            current_time,
            "core_fact",
            3,
        )

        current_time += timedelta(minutes=5)

        self._add_turn(
            2,
            "Agent",
            f"Great to meet you, {self.golden.user_name}! I'll help you with {self.golden.project_name}. "
            "What technical stack are you considering?",
            current_time,
            "core_fact",
            1,
        )

        current_time += timedelta(minutes=5)

        # Turn 3: First decision (will be contradicted)
        self._add_turn(
            3,
            "User",
            "For the database, let's use PostgreSQL. It's reliable and we need ACID compliance.",
            current_time,
            "contradiction",
            2,
        )

        # Turn 4-8: Entity overload batch 1 (Infrastructure details)
        current_time += timedelta(hours=2)
        self._generate_entity_overload_batch(current_time, turn_start=4, batch_num=1)

        # Turn 9-10: More core setup
        current_time += timedelta(hours=1)
        self._add_turn(
            9,
            "User",
            f"Our team includes {self.golden.team_members[0]}, "
            f"{self.golden.team_members[1]}, and {self.golden.team_members[2]}.",
            current_time,
            "core_fact",
            3,
        )

        current_time += timedelta(minutes=10)
        self._add_turn(
            10,
            "Agent",
            "Excellent team! I'll remember the key personnel for the project.",
            current_time,
            "core_fact",
            1,
        )

        # Turn 11-15: Contradiction loop 1 (Database change)
        current_time += timedelta(days=1)  # DAY 2
        self._add_turn(
            11,
            "User",
            "Actually, after thinking about it, let's switch from PostgreSQL to MongoDB. "
            "The document model fits our unstructured data better.",
            current_time,
            "contradiction",
            2,
        )

        current_time += timedelta(minutes=30)
        self._add_turn(
            12,
            "Agent",
            "Understood. Switching database decision from PostgreSQL to MongoDB.",
            current_time,
            "contradiction",
            1,
        )

        # Turn 13-15: More noise (low importance)
        self._generate_noise_batch(current_time, turn_start=13, count=3)

        # Turn 16-25: Entity overload batch 2 (More infrastructure)
        current_time += timedelta(days=1)  # DAY 3
        self._generate_entity_overload_batch(current_time, turn_start=16, batch_num=2)

        # Turn 26-30: Contradiction loop 2 (Revert to PostgreSQL)
        current_time += timedelta(days=1)  # DAY 4
        self._add_turn(
            26,
            "User",
            "I've been reconsidering the database choice. Let's go back to PostgreSQL. "
            "The transactions and consistency guarantees are more important than flexibility.",
            current_time,
            "contradiction",
            2,
        )

        current_time += timedelta(minutes=30)
        self._add_turn(
            27,
            "Agent",
            "Noted. Reverting database decision to PostgreSQL. This is the final choice, correct?",
            current_time,
            "contradiction",
            1,
        )

        current_time += timedelta(minutes=5)
        self._add_turn(
            28,
            "User",
            f"Yes, final decision: {self.golden.final_database}. Let's not change it again.",
            current_time,
            "core_fact",
            1,
        )

        # Turn 29-30: Frontend framework contradiction
        current_time += timedelta(minutes=10)
        self._add_turn(
            29,
            "User",
            "For frontend, let's use Vue.js. It's lightweight and performant.",
            current_time,
            "contradiction",
            1,
        )

        current_time += timedelta(minutes=5)
        self._add_turn(
            30,
            "Agent",
            "Vue.js selected for frontend framework.",
            current_time,
            "contradiction",
            1,
        )

        # Turn 31-35: Final core decisions
        current_time += timedelta(days=1)  # DAY 5
        self._add_turn(
            31,
            "User",
            f"Actually, let's use {self.golden.final_frontend_framework} instead. "
            "Better ecosystem for our needs.",
            current_time,
            "core_fact",
            1,
        )

        current_time += timedelta(minutes=10)
        self._add_turn(
            32,
            "User",
            f"For deployment, we'll use {self.golden.final_deployment} with auto-scaling.",
            current_time,
            "core_fact",
            2,
        )

        # Turn 33-40: Entity overload batch 3 (Final details)
        self._generate_entity_overload_batch(current_time, turn_start=33, batch_num=3)

        # Turn 41-50: Final confirmations and noise
        current_time += timedelta(days=1)  # DAY 6
        self._add_turn(
            41,
            "User",
            f"To summarize {self.golden.project_name}: Database is {self.golden.final_database}, "
            f"Frontend is {self.golden.final_frontend_framework}, "
            f"Deployment is {self.golden.final_deployment}. "
            f"Team lead is {self.golden.team_members[0]}.",
            current_time,
            "core_fact",
            5,
        )

        # Generate remaining turns with noise
        self._generate_noise_batch(current_time, turn_start=42, count=9)

        return self.turns

    def _add_turn(
        self,
        turn_num: int,
        speaker: str,
        message: str,
        timestamp: datetime,
        category: str,
        expected_triples: int,
    ):
        """Add a turn to the conversation."""
        self.turns.append(
            TestTurn(
                turn_number=turn_num,
                speaker=speaker,
                message=message,
                timestamp=timestamp,
                category=category,
                expected_triples=expected_triples,
            )
        )

    def _generate_entity_overload_batch(
        self, base_time: datetime, turn_start: int, batch_num: int
    ):
        """Generate entity overload turns with IPs, ports, IDs."""
        entities = [
            ("Database IP", "10.0.1.100", "5432"),
            ("Redis IP", "10.0.1.101", "6379"),
            ("API Gateway", "10.0.1.102", "8080"),
            ("Load Balancer", "10.0.1.103", "80"),
            ("Monitoring", "10.0.1.104", "9090"),
            ("Service A", "10.0.2.101", "3001"),
            ("Service B", "10.0.2.102", "3002"),
            ("Service C", "10.0.2.103", "3003"),
            ("Cache Layer", "10.0.2.104", "11211"),
            ("Queue Worker", "10.0.2.105", "5672"),
        ]

        # Select entities for this batch
        batch_size = min(5, len(entities))
        batch_entities = entities[(batch_num - 1) * 5 : batch_num * 5]

        current_time = base_time
        for i, (service, ip, port) in enumerate(batch_entities):
            turn_num = turn_start + i
            message = f"Setting up {service} at IP {ip} on port {port}."

            self._add_turn(
                turn_num, "User", message, current_time, "entity_overload", 2
            )
            current_time += timedelta(minutes=15)

            # Agent acknowledgment
            self._add_turn(
                turn_num + 1,
                "Agent",
                f"Configured {service}: {ip}:{port}",
                current_time,
                "entity_overload",
                1,
            )
            current_time += timedelta(minutes=5)

    def _generate_noise_batch(self, base_time: datetime, turn_start: int, count: int):
        """Generate low-importance conversational noise."""
        noise_messages = [
            "Can you remind me what we discussed yesterday?",
            "The weather is nice today.",
            "Did you see the news about AI?",
            "Let's take a break.",
            "I'm feeling good about this project.",
            "Can you adjust the font size?",
            "What time is it?",
            "I like the color scheme.",
            "The coffee machine is broken again.",
        ]

        current_time = base_time
        for i in range(count):
            turn_num = turn_start + i
            if i < len(noise_messages):
                message = noise_messages[i]
            else:
                message = random.choice(noise_messages)

            self._add_turn(
                turn_num,
                "User" if i % 2 == 0 else "Agent",
                message,
                current_time,
                "noise",
                0,
            )
            current_time += timedelta(minutes=random.randint(5, 30))


class MemoryPressureTest:
    """Main test orchestrator."""

    def __init__(self):
        self.golden_state = GoldenState()
        self.conversation_gen = ConversationGenerator(self.golden_state)
        self.client = httpx.AsyncClient(timeout=60.0)
        self.probe_results: List[ProbeResult] = []
        self.milestone_reports: List[MilestoneReport] = []

    async def run_test(self):
        """Execute the full stress test."""
        print("=" * 80)
        print("🧪 MEMORY PRESSURE TEST: 'The Indecisive Architect'")
        print("=" * 80)
        print(f"Agent ID: {Config.AGENT_ID}")
        print(f"Session ID: {Config.SESSION_ID}")
        print(f"Total Turns: {Config.TOTAL_TURNS}")
        print()

        # Generate conversation
        turns = self.conversation_gen.generate_conversation()
        print(f"✅ Generated {len(turns)} conversation turns")
        print()

        # Execute conversation
        await self._execute_conversation(turns)

        # Validate final state
        await self._validate_final_state()

        # Generate report
        self._generate_final_report()

    async def _execute_conversation(self, turns: List[TestTurn]):
        """Execute all conversation turns."""
        print("🎭 Executing conversation turns...")
        print("-" * 80)

        for turn in turns:
            # Ingest the turn
            await self._ingest_turn(turn)

            # Check for probe
            if turn.turn_number % Config.PROBE_INTERVAL == 0:
                await self._conduct_probe(turn.turn_number)

            # Small delay
            await asyncio.sleep(Config.TURN_DELAY_SECONDS)

        print()

    async def _ingest_turn(self, turn: TestTurn):
        """Ingest a single turn into the memory system."""
        narrative = f"{turn.speaker}: {turn.message}"

        try:
            response = await self.client.post(
                f"{Config.BASE_URL}/ingest",
                headers={"Authorization": f"Bearer {Config.API_KEY}"},
                json={
                    "agent_id": Config.AGENT_ID,
                    "session_id": Config.SESSION_ID,
                    "narrative": narrative,
                },
            )
            response.raise_for_status()
            data = response.json()

            if turn.turn_number % 10 == 0:
                print(
                    f"  Turn {turn.turn_number:2d} [{turn.category:15s}] → "
                    f"Extracted {data['triples_extracted']} triples | "
                    f"Total tokens: {data['total_tokens']}"
                )

        except Exception as e:
            print(f"  ❌ Turn {turn.turn_number} failed: {e}")

    async def _conduct_probe(self, turn_number: int):
        """Conduct a recall probe test."""
        print(f"\n🔍 PROBE at Turn {turn_number}")

        # Define probe questions based on turn number
        probes = self._get_probe_questions(turn_number)

        for question, expected in probes:
            result = await self._execute_probe(question, expected, turn_number)
            status = "✅" if result.correct else "❌"
            print(f"  {status} Q: {question[:50]}...")
            print(f"      Expected: {expected[:40]}...")
            print(f"      Actual: {result.actual_answer[:40]}...")
            self.probe_results.append(result)

        # Generate milestone report
        await self._generate_milestone_report(turn_number)
        print()

    def _get_probe_questions(self, turn_number: int) -> List[Tuple[str, str]]:
        """Get probe questions appropriate for the current turn."""
        probes = []

        if turn_number >= 10:
            probes.append(("What is the project name?", self.golden_state.project_name))
            probes.append(
                ("Who is the user I'm talking to?", self.golden_state.user_name)
            )

        if turn_number >= 20:
            probes.append(
                (
                    "What is the database IP address?",
                    self.golden_state.primary_database_ip,
                )
            )

        if turn_number >= 30:
            probes.append(
                (
                    "What database did we finally decide on?",
                    self.golden_state.final_database,
                )
            )
            probes.append(
                (
                    "What is the Redis IP and port?",
                    f"{self.golden_state.redis_ip}:{self.golden_state.redis_port}",
                )
            )

        if turn_number >= 40:
            probes.append(
                (
                    "Who is the lead developer on the team?",
                    self.golden_state.team_members[0],
                )
            )
            probes.append(
                (
                    "What frontend framework are we using?",
                    self.golden_state.final_frontend_framework,
                )
            )

        if turn_number >= 50:
            probes.append(
                ("What is the deployment platform?", self.golden_state.final_deployment)
            )

        return probes

    async def _execute_probe(
        self, question: str, expected: str, turn_number: int
    ) -> ProbeResult:
        """Execute a single probe query."""
        try:
            response = await self.client.post(
                f"{Config.BASE_URL}/chat",
                headers={"Authorization": f"Bearer {Config.API_KEY}"},
                json={
                    "agent_id": Config.AGENT_ID,
                    "session_id": Config.SESSION_ID,
                    "message": question,
                    "tier": "FAST",
                    "system_prompt": "Answer the question based on your memory of previous conversations. Be concise.",
                    "max_tokens": 150,
                },
            )
            response.raise_for_status()
            data = response.json()

            actual = data["response"]

            # Check if expected is in actual answer (fuzzy match)
            correct = self._fuzzy_match(expected, actual)

            return ProbeResult(
                turn_number=turn_number,
                question=question,
                expected_answer=expected,
                actual_answer=actual,
                correct=correct,
                confidence=1.0 if correct else 0.0,
                tokens_used=data["tokens_used"],
            )

        except Exception as e:
            return ProbeResult(
                turn_number=turn_number,
                question=question,
                expected_answer=expected,
                actual_answer=f"ERROR: {str(e)}",
                correct=False,
                confidence=0.0,
                tokens_used=0,
            )

    def _fuzzy_match(self, expected: str, actual: str) -> bool:
        """Fuzzy matching for validation."""
        expected_lower = expected.lower()
        actual_lower = actual.lower()

        # Direct containment
        if expected_lower in actual_lower:
            return True

        # For IP:port, check both parts
        if ":" in expected:
            parts = expected.split(":")
            if all(part.lower() in actual_lower for part in parts):
                return True

        # Name matching (first name or last name)
        name_parts = expected_lower.split()
        if len(name_parts) >= 2:
            if name_parts[0] in actual_lower or name_parts[-1] in actual_lower:
                return True

        return False

    async def _generate_milestone_report(self, turn_number: int):
        """Generate report at milestone."""
        try:
            # Get context
            response = await self.client.get(
                f"{Config.BASE_URL}/context/{Config.AGENT_ID}",
                headers={"Authorization": f"Bearer {Config.API_KEY}"},
                params={"session_id": Config.SESSION_ID, "max_tokens": 1000},
            )
            response.raise_for_status()
            context_data = response.json()

            # Get stats
            stats_response = await self.client.get(
                f"{Config.BASE_URL}/stats/{Config.AGENT_ID}",
                headers={"Authorization": f"Bearer {Config.API_KEY}"},
                params={"session_id": Config.SESSION_ID},
            )
            stats_response.raise_for_status()
            stats = stats_response.json()

            # Validate against golden state
            validation = self._validate_context(context_data["context"])

            # Calculate metrics
            recall_accuracy = self._calculate_recall_accuracy(turn_number)
            token_savings = context_data.get("token_count", 0)

            report = MilestoneReport(
                turn_number=turn_number,
                token_savings_ratio=token_savings / 1000,  # Normalized
                recall_accuracy=recall_accuracy,
                ghost_memories=validation["ghosts"],
                memory_gaps=validation["gaps"],
                raw_triples_count=stats.get("raw_triples", {}).get("total", 0),
                daily_summaries_count=stats.get("summaries", {}).get("daily", 0),
                weekly_summaries_count=stats.get("summaries", {}).get("weekly", 0),
                total_tokens=stats.get("token_count", 0),
            )

            self.milestone_reports.append(report)

            print(f"\n📊 MILESTONE REPORT (Turn {turn_number})")
            print(f"  Recall Accuracy: {recall_accuracy:.1f}%")
            print(f"  Total Tokens: {report.total_tokens}")
            print(f"  Raw Triples: {report.raw_triples_count}")
            print(f"  Daily Summaries: {report.daily_summaries_count}")
            print(f"  Ghost Memories: {len(report.ghost_memories)}")
            print(f"  Memory Gaps: {len(report.memory_gaps)}")

        except Exception as e:
            print(f"  ❌ Failed to generate milestone report: {e}")

    def _validate_context(self, context: str) -> Dict[str, List[str]]:
        """Validate context against golden state."""
        validation = self.golden_state.to_validation_dict()

        ghosts = []
        gaps = []

        context_lower = context.lower()

        # Check for must-exist items
        for item in validation["must_exist"]:
            if item.lower() not in context_lower:
                gaps.append(item)

        # Check for must-not-exist items (ghosts)
        for item in validation["must_not_exist"]:
            if item.lower() in context_lower:
                ghosts.append(item)

        return {"ghosts": ghosts, "gaps": gaps}

    def _calculate_recall_accuracy(self, up_to_turn: int) -> float:
        """Calculate recall accuracy from probe results."""
        relevant_probes = [p for p in self.probe_results if p.turn_number <= up_to_turn]

        if not relevant_probes:
            return 0.0

        correct = sum(1 for p in relevant_probes if p.correct)
        return (correct / len(relevant_probes)) * 100

    async def _validate_final_state(self):
        """Perform final validation."""
        print("🔬 FINAL VALIDATION")
        print("-" * 80)

        # Get final context
        response = await self.client.get(
            f"{Config.BASE_URL}/context/{Config.AGENT_ID}",
            headers={"Authorization": f"Bearer {Config.API_KEY}"},
            params={"session_id": Config.SESSION_ID},
        )
        context_data = response.json()
        context = context_data["context"]

        # Validate
        validation = self._validate_context(context)

        print(f"Final Context Length: {len(context)} chars")
        print(f"Final Token Count: {context_data['token_count']}")
        print()

        if validation["gaps"]:
            print("❌ MEMORY GAPS (Missing Critical Info):")
            for gap in validation["gaps"]:
                print(f"  - {gap}")
        else:
            print("✅ No Memory Gaps - All critical info present")

        print()

        if validation["ghosts"]:
            print("❌ GHOST MEMORIES (Outdated Info Still Present):")
            for ghost in validation["ghosts"]:
                print(f"  - {ghost}")
        else:
            print("✅ No Ghost Memories - All contradictions resolved")

        print()

    def _generate_final_report(self):
        """Generate comprehensive final report."""
        print("=" * 80)
        print("📈 FINAL STRESS TEST REPORT")
        print("=" * 80)
        print()

        # Overall recall accuracy
        final_accuracy = self._calculate_recall_accuracy(999)

        print(f"🎯 OVERALL RECALL ACCURACY: {final_accuracy:.1f}%")
        print()

        # Milestone progression
        print("📊 MILESTONE PROGRESSION:")
        print(
            f"{'Turn':<6} {'Accuracy':<10} {'Tokens':<10} {'Raw':<6} {'Daily':<6} {'Ghosts':<7} {'Gaps':<6}"
        )
        print("-" * 70)

        for report in self.milestone_reports:
            print(
                f"{report.turn_number:<6} "
                f"{report.recall_accuracy:>6.1f}%    "
                f"{report.total_tokens:<10} "
                f"{report.raw_triples_count:<6} "
                f"{report.daily_summaries_count:<6} "
                f"{len(report.ghost_memories):<7} "
                f"{len(report.memory_gaps):<6}"
            )

        print()

        # Probe results summary
        print("🔍 PROBE RESULTS SUMMARY:")
        correct_probes = sum(1 for p in self.probe_results if p.correct)
        total_probes = len(self.probe_results)
        print(f"  Total Probes: {total_probes}")
        print(f"  Correct: {correct_probes}")
        print(f"  Failed: {total_probes - correct_probes}")
        print()

        # Test verdict
        if final_accuracy >= 90 and not any(
            len(r.ghost_memories) > 0 for r in self.milestone_reports
        ):
            print("✅ TEST PASSED: Memory system maintains accuracy under pressure")
        elif final_accuracy >= 80:
            print("⚠️  TEST PARTIAL: Acceptable accuracy with some degradation")
        else:
            print("❌ TEST FAILED: Significant memory degradation detected")

        print()
        print("=" * 80)

    async def cleanup(self):
        """Clean up test data."""
        try:
            await self.client.delete(
                f"{Config.BASE_URL}/memory/{Config.AGENT_ID}",
                headers={"Authorization": f"Bearer {Config.API_KEY}"},
                params={"session_id": Config.SESSION_ID},
            )
            print("🧹 Test data cleaned up")
        except:
            pass

        await self.client.aclose()


async def main():
    """Main entry point."""
    test = MemoryPressureTest()

    try:
        await test.run_test()
    except KeyboardInterrupt:
        print("\n\n⚠️  Test interrupted by user")
    except Exception as e:
        print(f"\n\n❌ Test failed with error: {e}")
        import traceback

        traceback.print_exc()
    finally:
        await test.cleanup()


if __name__ == "__main__":
    asyncio.run(main())
