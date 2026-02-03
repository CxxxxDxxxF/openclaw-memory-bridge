"""
Integration Test Suite for Multi-Agent Swarm System
Verifies all components work together correctly
"""

import asyncio
import pytest
import redis.asyncio as redis
from datetime import datetime
import os
import sys

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from memory_compression_service import (
    MemoryCompressionService,
    MemoryState,
    MemoryTriple,
    CompactionThresholds,
    MockLLMClient,
    InMemoryStorage,
)
from openrouter_client import OpenRouterClient, Tier, ChatRequest
from swarm_orchestrator import SwarmOrchestrator, Task
from sandbox_service import SandboxService, SandboxPermission


class TestMemoryCompression:
    """Test memory compression service."""

    @pytest.fixture
    async def memory_service(self):
        llm = MockLLMClient()
        storage = InMemoryStorage()
        thresholds = CompactionThresholds(
            raw_triple_max=10,
            daily_summary_max=3,
            importance_threshold=3.0,
            token_budget=1000,
        )
        service = MemoryCompressionService(llm, storage, thresholds)
        yield service

    @pytest.mark.asyncio
    async def test_memory_ingestion(self, memory_service):
        """Test basic memory ingestion."""
        content = "User prefers dark mode in all applications"
        state = await memory_service.ingest("agent-test-001", content)

        assert state.agent_id == "agent-test-001"
        assert len(state.raw_triples) > 0
        assert any("dark mode" in str(triple).lower() for triple in state.raw_triples)

    @pytest.mark.asyncio
    async def test_compaction(self, memory_service):
        """Test memory compaction triggers correctly."""
        # Add many memories to trigger compaction
        for i in range(15):
            await memory_service.ingest(
                "agent-test-002", f"Memory item number {i} for testing"
            )

        state = await memory_service.get_state("agent-test-002")
        # Should have compacted some triples into summaries
        assert len(state.daily_summaries) > 0 or len(state.raw_triples) < 15


class TestOpenRouterClient:
    """Test OpenRouter client (requires API key)."""

    @pytest.fixture
    def client(self):
        api_key = os.getenv("OPENROUTER_API_KEY")
        if not api_key:
            pytest.skip("OPENROUTER_API_KEY not set")
        return OpenRouterClient(api_key=api_key)

    @pytest.mark.asyncio
    async def test_fast_tier(self, client):
        """Test FAST tier routing."""
        request = ChatRequest(
            messages=[{"role": "user", "content": "Say 'test' and nothing else"}],
            tier=Tier.FAST,
        )

        response = await client.chat(request)
        assert response.success
        assert len(response.content) > 0

    @pytest.mark.asyncio
    async def test_deep_tier(self, client):
        """Test DEEP tier routing."""
        request = ChatRequest(
            messages=[{"role": "user", "content": "What is 2+2? Explain briefly."}],
            tier=Tier.DEEP,
        )

        response = await client.chat(request)
        assert response.success
        assert "4" in response.content


class TestSwarmOrchestrator:
    """Test swarm orchestration."""

    @pytest.fixture
    def orchestrator(self):
        return SwarmOrchestrator()

    @pytest.mark.asyncio
    async def test_agent_registration(self, orchestrator):
        """Test agent registration."""
        agent_id = await orchestrator.register_agent(
            agent_id="test-agent-001",
            role="developer",
            capabilities=["python", "testing"],
        )
        assert agent_id == "test-agent-001"

    @pytest.mark.asyncio
    async def test_task_assignment(self, orchestrator):
        """Test task assignment."""
        await orchestrator.register_agent(
            agent_id="test-agent-002",
            role="developer",
            capabilities=["python"],
        )

        task = Task(
            task_id="task-001",
            description="Write a test function",
            required_capabilities=["python"],
        )

        assigned = await orchestrator.assign_task(task)
        assert assigned is not None


class TestSandboxService:
    """Test sandbox service."""

    @pytest.fixture
    def sandbox(self):
        return SandboxService()

    @pytest.mark.asyncio
    async def test_safe_execution(self, sandbox):
        """Test safe code execution."""
        result = await sandbox.execute(
            code="print('Hello from sandbox')",
            permissions=[SandboxPermission.READ_FILE],
        )

        assert result.success
        assert "Hello from sandbox" in result.output

    @pytest.mark.asyncio
    async def test_forbidden_import(self, sandbox):
        """Test forbidden import blocking."""
        result = await sandbox.execute(
            code="import os; os.system('ls')",
            permissions=[],
        )

        assert not result.success
        assert "security" in result.error.lower() or "forbidden" in result.error.lower()


class TestSystemIntegration:
    """End-to-end system integration tests."""

    @pytest.mark.asyncio
    async def test_full_workflow(self):
        """Test complete agent workflow."""
        # 1. Initialize services
        llm = MockLLMClient()
        storage = InMemoryStorage()
        memory = MemoryCompressionService(llm, storage, CompactionThresholds())
        swarm = SwarmOrchestrator()
        sandbox = SandboxService()

        # 2. Register agent
        agent_id = "integration-test-agent"
        await swarm.register_agent(
            agent_id=agent_id,
            role="developer",
            capabilities=["python", "testing"],
        )

        # 3. Ingest some knowledge
        await memory.ingest(
            agent_id, "User wants a Python script to calculate fibonacci"
        )

        # 4. Create and execute task
        task = Task(
            task_id="fib-task",
            description="Create fibonacci calculator",
            required_capabilities=["python"],
        )

        assigned = await swarm.assign_task(task)
        assert assigned == agent_id

        # 5. Execute code in sandbox
        code = """
def fib(n):
    if n <= 1:
        return n
    return fib(n-1) + fib(n-2)

print(f"Fibonacci of 10 is: {fib(10)}")
"""
        result = await sandbox.execute(code, permissions=[SandboxPermission.READ_FILE])
        assert result.success
        assert "55" in result.output  # fib(10) = 55

        # 6. Store result in memory
        await memory.ingest(
            agent_id, f"Task completed successfully. Output: {result.output}"
        )

        # 7. Verify memory state
        state = await memory.get_state(agent_id)
        assert len(state.raw_triples) > 0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
