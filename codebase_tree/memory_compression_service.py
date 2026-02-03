"""
Memory Compression Service for AI Agent Framework
Converts narrative conversation history into token-efficient structured format.
"""

from typing import List, Optional, Dict, Any, Tuple
from datetime import datetime, timedelta, timezone
from pydantic import BaseModel, Field, field_validator
import json
import hashlib
from enum import Enum
import asyncio
from abc import ABC, abstractmethod


class MockLLMClient:
    """Mock LLM client for testing without API keys."""

    async def extract_triples(self, text: str) -> List:
        # Simple mock implementation
        from memory_compression_service import MemoryTriple

        triples = []

        if "prefers" in text.lower() or "like" in text.lower():
            triples.append(
                MemoryTriple(
                    subject="User",
                    predicate="prefers",
                    obj="dark mode interface",
                    importance_score=8.0,
                    source_text=text[:100],
                )
            )

        if "decided" in text.lower() or "choose" in text.lower():
            triples.append(
                MemoryTriple(
                    subject="Team",
                    predicate="decided",
                    obj="PostgreSQL over MongoDB",
                    importance_score=9.0,
                    source_text=text[:100],
                )
            )

        return triples

    async def score_importance(self, triple, context: str) -> float:
        return triple.importance_score

    async def summarize_triples(self, triples, period: str):
        from memory_compression_service import TimeSummary

        facts = [t.to_string() for t in triples[:5]]
        summary_text = f"Recorded {len(triples)} key facts"

        return TimeSummary(
            period=period,
            start_date=datetime.now(timezone.utc) - timedelta(days=1),
            end_date=datetime.now(timezone.utc),
            summary_text=summary_text,
            key_facts=facts[:3],
            token_count=30,
        )


class MemoryTriple(BaseModel):
    """Represents a single fact extracted from conversation as (S, P, O) triple."""

    subject: str = Field(
        ..., description="Entity or actor (e.g., 'User', 'Agent', 'Project')"
    )
    predicate: str = Field(
        ...,
        description="Relationship or action (e.g., 'prefers', 'decided', 'completed')",
    )
    obj: str = Field(
        ..., description="Target entity or value (e.g., 'dark mode', 'API v2')"
    )
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    importance_score: float = Field(
        ge=1, le=10, description="Importance 1-10, where 10 is critical"
    )
    source_text: Optional[str] = Field(None, description="Original text snippet")

    @field_validator("importance_score")
    @classmethod
    def validate_importance(cls, v):
        if not 1 <= v <= 10:
            raise ValueError("Importance score must be between 1 and 10")
        return v

    def to_string(self) -> str:
        """Convert triple to human-readable string for summarization."""
        return f"{self.subject} {self.predicate} {self.obj}"

    def token_estimate(self) -> int:
        """Rough token estimate for this triple."""
        return len(self.to_string().split()) + 5  # Base + metadata overhead


class TimeSummary(BaseModel):
    """Summary for a specific time period."""

    period: str = Field(..., description="e.g., 'daily', 'weekly', 'monthly'")
    start_date: datetime
    end_date: datetime
    summary_text: str
    key_facts: List[str] = Field(default_factory=list)
    token_count: int = 0


class MemoryState(BaseModel):
    """Complete state of an agent's memory with hierarchical structure."""

    agent_id: str
    session_id: str

    # Raw triples - recent/high-importance only
    raw_triples: List[MemoryTriple] = Field(default_factory=list)

    # Hierarchical summaries
    daily_summaries: List[TimeSummary] = Field(default_factory=list)
    weekly_summaries: List[TimeSummary] = Field(default_factory=list)

    # Metadata
    total_tokens: int = 0
    last_compaction: Optional[datetime] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)

    def get_all_facts(self) -> List[str]:
        """Get all facts as strings for context building."""
        facts = [t.to_string() for t in self.raw_triples]
        for summary in self.daily_summaries + self.weekly_summaries:
            facts.extend(summary.key_facts)
        return facts

    def estimate_total_tokens(self) -> int:
        """Estimate total token count."""
        raw_tokens = sum(t.token_estimate() for t in self.raw_triples)
        summary_tokens = sum(
            s.token_count for s in self.daily_summaries + self.weekly_summaries
        )
        return raw_tokens + summary_tokens + 50  # Base overhead


class CompactionThresholds(BaseModel):
    """Configuration for when to trigger compaction/summarization."""

    raw_triple_max: int = 100  # Max raw triples before summarization
    daily_summary_max: int = 7  # Max daily summaries before weekly
    importance_threshold: float = 4.0  # Purge below this score
    token_budget: int = 2000  # Target token count for compacted memory


class StorageInterface(ABC):
    """Abstract interface for storage backends."""

    @abstractmethod
    async def get_memory_state(
        self, agent_id: str, session_id: str
    ) -> Optional[MemoryState]:
        pass

    @abstractmethod
    async def save_memory_state(self, state: MemoryState) -> bool:
        pass

    @abstractmethod
    async def delete_memory_state(self, agent_id: str, session_id: str) -> bool:
        pass


class RedisStorage(StorageInterface):
    """Redis implementation of storage interface."""

    def __init__(self, redis_client):
        self.redis = redis_client
        self.ttl_seconds = 7 * 24 * 3600  # 7 days default TTL

    def _make_key(self, agent_id: str, session_id: str) -> str:
        return f"memory:{agent_id}:{session_id}"

    async def get_memory_state(
        self, agent_id: str, session_id: str
    ) -> Optional[MemoryState]:
        key = self._make_key(agent_id, session_id)
        data = await self.redis.get(key)
        if data:
            return MemoryState.model_validate_json(data)
        return None

    async def save_memory_state(self, state: MemoryState) -> bool:
        key = self._make_key(state.agent_id, state.session_id)
        data = state.model_dump_json()
        await self.redis.setex(key, self.ttl_seconds, data)
        return True

    async def delete_memory_state(self, agent_id: str, session_id: str) -> bool:
        key = self._make_key(agent_id, session_id)
        await self.redis.delete(key)
        return True


class LLMClient(ABC):
    """Abstract interface for LLM operations."""

    @abstractmethod
    async def extract_triples(self, text: str) -> List[MemoryTriple]:
        """Extract MemoryTriple objects from narrative text."""
        pass

    @abstractmethod
    async def score_importance(self, triple: MemoryTriple, context: str) -> float:
        """Score the importance of a triple (1-10)."""
        pass

    @abstractmethod
    async def summarize_triples(
        self, triples: List[MemoryTriple], period: str
    ) -> TimeSummary:
        """Create a summary from a list of triples."""
        pass


class AnthropicLLMClient(LLMClient):
    """Anthropic Claude implementation of LLM client."""

    def __init__(self, client, model: str = "claude-3-haiku-20240307"):
        self.client = client
        self.model = model

    async def extract_triples(self, text: str) -> List[MemoryTriple]:
        """Extract structured triples from narrative text."""

        prompt = f"""Analyze this conversation text and extract key facts as structured triples.

Text: ```{text}```

Extract high-signal information like:
- User preferences and settings
- Technical decisions and architecture choices  
- Task statuses and completions
- Important relationships and commitments
- Critical errors or issues

IGNORE conversational filler, greetings, small talk, and redundant information.

Return a JSON array of triples with this structure:
[{{
    "subject": "Entity name (User, Agent, Project, etc.)",
    "predicate": "Action or relationship (prefers, decided, completed, etc.)",
    "object": "Target or value",
    "importance_score": 1-10 (10 = mission critical, 1 = trivial),
    "source_text": "Original text snippet"
}}]

Be concise. Only include facts that would be relevant in future conversations."""

        try:
            response = await self.client.messages.create(
                model=self.model,
                max_tokens=1024,
                messages=[{"role": "user", "content": prompt}],
            )

            content = response.content[0].text
            # Extract JSON from response
            json_start = content.find("[")
            json_end = content.rfind("]") + 1

            if json_start >= 0 and json_end > json_start:
                triples_data = json.loads(content[json_start:json_end])
                triples = []
                for data in triples_data:
                    triple = MemoryTriple(
                        subject=data["subject"],
                        predicate=data["predicate"],
                        obj=data["object"],
                        importance_score=float(data["importance_score"]),
                        source_text=data.get("source_text", ""),
                    )
                    triples.append(triple)
                return triples

            return []

        except Exception as e:
            print(f"Error extracting triples: {e}")
            return []

    async def score_importance(self, triple: MemoryTriple, context: str) -> float:
        """Score importance using LLM."""
        # For efficiency, we can use the score from extraction
        # or re-score in specific contexts
        return triple.importance_score

    async def summarize_triples(
        self, triples: List[MemoryTriple], period: str
    ) -> TimeSummary:
        """Create time-based summary from triples."""

        if not triples:
            return TimeSummary(
                period=period,
                start_date=datetime.now(timezone.utc),
                end_date=datetime.now(timezone.utc),
                summary_text="No significant activity",
                key_facts=[],
                token_count=10,
            )

        facts_text = "\n".join(
            [f"- {t.to_string()} (importance: {t.importance_score})" for t in triples]
        )

        prompt = f"""Summarize these facts from the {period} into 1-2 sentences.
Capture the most important developments and decisions.

Facts:
{facts_text}

Provide:
1. A concise 1-2 sentence summary
2. A list of the 3-5 most critical individual facts

Format as JSON:
{{
    "summary": "Your summary here",
    "key_facts": ["fact 1", "fact 2", "fact 3"]
}}"""

        try:
            response = await self.client.messages.create(
                model=self.model,
                max_tokens=512,
                messages=[{"role": "user", "content": prompt}],
            )

            content = response.content[0].text
            json_start = content.find("{")
            json_end = content.rfind("}") + 1

            if json_start >= 0 and json_end > json_start:
                summary_data = json.loads(content[json_start:json_end])

                return TimeSummary(
                    period=period,
                    start_date=triples[0].timestamp
                    if triples
                    else datetime.now(timezone.utc),
                    end_date=triples[-1].timestamp
                    if triples
                    else datetime.now(timezone.utc),
                    summary_text=summary_data["summary"],
                    key_facts=summary_data["key_facts"],
                    token_count=len(summary_data["summary"].split())
                    + len(summary_data["key_facts"]) * 5,
                )

        except Exception as e:
            print(f"Error summarizing: {e}")

        # Fallback
        return TimeSummary(
            period=period,
            start_date=triples[0].timestamp if triples else datetime.now(timezone.utc),
            end_date=triples[-1].timestamp if triples else datetime.now(timezone.utc),
            summary_text=f"{len(triples)} facts recorded",
            key_facts=[t.to_string() for t in triples[:3]],
            token_count=30,
        )


class MemoryCompressionService:
    """
    Main service for compressing agent conversation history into token-efficient format.

    Implements:
    - Entity extraction from narrative text
    - Hierarchical summarization (raw → daily → weekly)
    - Importance-based filtering and purging
    - Redis storage integration
    """

    def __init__(
        self,
        llm_client: LLMClient,
        storage: StorageInterface,
        thresholds: Optional[CompactionThresholds] = None,
    ):
        self.llm = llm_client
        self.storage = storage
        self.thresholds = thresholds or CompactionThresholds()

    async def process_conversation(
        self, agent_id: str, session_id: str, conversation_text: str
    ) -> MemoryState:
        """
        Process new conversation text and update memory state.

        Args:
            agent_id: Unique identifier for the agent
            session_id: Session identifier
            conversation_text: New conversation narrative to process

        Returns:
            Updated MemoryState
        """
        # Load existing state or create new
        state = await self.storage.get_memory_state(agent_id, session_id)
        if not state:
            state = MemoryState(agent_id=agent_id, session_id=session_id)

        # Extract triples from new text
        new_triples = await self.llm.extract_triples(conversation_text)

        # Add to raw triples
        state.raw_triples.extend(new_triples)

        # Check if compaction needed
        await self._maybe_compact(state)

        # Update metadata
        state.total_tokens = state.estimate_total_tokens()

        # Save state
        await self.storage.save_memory_state(state)

        return state

    async def _maybe_compact(self, state: MemoryState) -> None:
        """Check thresholds and trigger compaction if needed."""

        # Filter low-importance triples first
        state.raw_triples = [
            t
            for t in state.raw_triples
            if t.importance_score >= self.thresholds.importance_threshold
        ]

        # Check raw triple threshold
        if len(state.raw_triples) >= self.thresholds.raw_triple_max:
            await self._compact_to_daily(state)

        # Check daily summary threshold
        if len(state.daily_summaries) >= self.thresholds.daily_summary_max:
            await self._compact_to_weekly(state)

        state.last_compaction = datetime.now(timezone.utc)

    async def _compact_to_daily(self, state: MemoryState) -> None:
        """Compact raw triples into daily summary."""

        # Group triples by day
        today = datetime.now(timezone.utc).date()
        today_triples = [t for t in state.raw_triples if t.timestamp.date() == today]

        if len(today_triples) < 5:
            return  # Not enough to summarize

        # Create daily summary
        daily = await self.llm.summarize_triples(today_triples, "daily")
        daily.start_date = min(t.timestamp for t in today_triples)
        daily.end_date = max(t.timestamp for t in today_triples)

        state.daily_summaries.append(daily)

        # Remove summarized triples from raw, keep only recent/high-importance
        summarized_set = set(id(t) for t in today_triples)
        state.raw_triples = [
            t
            for t in state.raw_triples
            if id(t) not in summarized_set and t.importance_score >= 7
        ]

        print(
            f"📦 Compacted {len(today_triples)} triples into daily summary ({daily.token_count} tokens)"
        )

    async def _compact_to_weekly(self, state: MemoryState) -> None:
        """Compact daily summaries into weekly summary."""

        if len(state.daily_summaries) < 3:
            return

        # Get oldest daily summaries
        to_compact = state.daily_summaries[:4]

        # Create pseudo-triples from daily summaries for the LLM
        pseudo_triples = [
            MemoryTriple(
                subject="Summary",
                predicate="contains",
                obj=d.summary_text,
                timestamp=d.start_date,
                importance_score=8.0,
            )
            for d in to_compact
        ]

        weekly = await self.llm.summarize_triples(pseudo_triples, "weekly")
        weekly.start_date = min(d.start_date for d in to_compact)
        weekly.end_date = max(d.end_date for d in to_compact)

        state.weekly_summaries.append(weekly)

        # Remove compacted dailies
        state.daily_summaries = state.daily_summaries[4:]

        print(
            f"📦📦 Compacted {len(to_compact)} daily summaries into weekly ({weekly.token_count} tokens)"
        )

    async def get_memory_context(
        self, agent_id: str, session_id: str, max_tokens: int = 1000
    ) -> str:
        """
        Get compressed memory as text for LLM context.

        Returns formatted string with hierarchical memory:
        - Recent raw triples (high detail)
        - Daily summaries (medium detail)
        - Weekly summaries (high-level overview)
        """
        state = await self.storage.get_memory_state(agent_id, session_id)
        if not state:
            return "No prior memory."

        context_parts = []
        current_tokens = 0

        # Add recent raw triples (most important, most recent)
        if state.raw_triples:
            context_parts.append("## Recent Facts:")
            for triple in sorted(
                state.raw_triples, key=lambda t: t.importance_score, reverse=True
            )[:20]:
                line = f"- {triple.to_string()}"
                line_tokens = len(line.split())
                if (
                    current_tokens + line_tokens > max_tokens * 0.5
                ):  # Reserve 50% for raw
                    break
                context_parts.append(line)
                current_tokens += line_tokens

        # Add daily summaries
        if state.daily_summaries and current_tokens < max_tokens * 0.8:
            context_parts.append("\n## This Week:")
            for daily in state.daily_summaries[-3:]:  # Last 3 days
                line = f"- {daily.summary_text}"
                line_tokens = len(line.split())
                if current_tokens + line_tokens > max_tokens * 0.8:
                    break
                context_parts.append(line)
                current_tokens += line_tokens

        # Add weekly summaries if space permits
        if state.weekly_summaries and current_tokens < max_tokens:
            context_parts.append("\n## Prior Weeks:")
            for weekly in state.weekly_summaries[-2:]:  # Last 2 weeks
                line = f"- {weekly.summary_text}"
                line_tokens = len(line.split())
                if current_tokens + line_tokens > max_tokens:
                    break
                context_parts.append(line)
                current_tokens += line_tokens

        return "\n".join(context_parts)

    async def purge_session(self, agent_id: str, session_id: str) -> bool:
        """Clear all memory for a session (Slack /session-dump command)."""
        return await self.storage.delete_memory_state(agent_id, session_id)

    async def force_compaction(self, agent_id: str, session_id: str) -> MemoryState:
        """Force immediate compaction regardless of thresholds."""
        state = await self.storage.get_memory_state(agent_id, session_id)
        if not state:
            raise ValueError(f"No memory state found for {agent_id}:{session_id}")

        # Force all compaction levels
        if state.raw_triples:
            await self._compact_to_daily(state)

        while len(state.daily_summaries) >= 3:
            await self._compact_to_weekly(state)

        state.last_compaction = datetime.now(timezone.utc)
        state.total_tokens = state.estimate_total_tokens()

        await self.storage.save_memory_state(state)
        return state


# Example usage and demonstration
async def example():
    """Demonstrate the MemoryCompressionService with example data."""

    print("=" * 80)
    print("Memory Compression Service - Example")
    print("=" * 80)

    # Mock implementations for demonstration
    class MockLLMClient(LLMClient):
        async def extract_triples(self, text: str) -> List[MemoryTriple]:
            # Simulate extraction with some intelligent parsing
            triples = []

            if "prefers" in text.lower() or "like" in text.lower():
                triples.append(
                    MemoryTriple(
                        subject="User",
                        predicate="prefers",
                        obj="dark mode interface",
                        importance_score=8.0,
                        source_text=text[:100],
                    )
                )

            if (
                "decided" in text.lower()
                or "choose" in text.lower()
                or "going with" in text.lower()
            ):
                triples.append(
                    MemoryTriple(
                        subject="Team",
                        predicate="decided",
                        obj="PostgreSQL over MongoDB",
                        importance_score=9.0,
                        source_text=text[:100],
                    )
                )

            if (
                "completed" in text.lower()
                or "done" in text.lower()
                or "finished" in text.lower()
            ):
                triples.append(
                    MemoryTriple(
                        subject="Agent",
                        predicate="completed",
                        obj="authentication module",
                        importance_score=7.0,
                        source_text=text[:100],
                    )
                )

            if "api" in text.lower():
                triples.append(
                    MemoryTriple(
                        subject="Project",
                        predicate="uses",
                        obj="REST API architecture",
                        importance_score=6.0,
                        source_text=text[:100],
                    )
                )

            if (
                "error" in text.lower()
                or "issue" in text.lower()
                or "bug" in text.lower()
            ):
                triples.append(
                    MemoryTriple(
                        subject="System",
                        predicate="has_issue",
                        obj="memory leak in worker process",
                        importance_score=10.0,
                        source_text=text[:100],
                    )
                )

            # Add some low-importance filler
            triples.append(
                MemoryTriple(
                    subject="User",
                    predicate="said",
                    obj="hello",
                    importance_score=2.0,
                    source_text="Hello!",
                )
            )

            return triples

        async def score_importance(self, triple: MemoryTriple, context: str) -> float:
            return triple.importance_score

        async def summarize_triples(
            self, triples: List[MemoryTriple], period: str
        ) -> TimeSummary:
            facts = [t.to_string() for t in triples[:5]]
            summary_text = f"Recorded {len(triples)} key facts including: " + ", ".join(
                facts[:2]
            )

            return TimeSummary(
                period=period,
                start_date=datetime.now(timezone.utc) - timedelta(days=1),
                end_date=datetime.now(timezone.utc),
                summary_text=summary_text,
                key_facts=facts[:3],
                token_count=len(summary_text.split()) + 15,
            )

    class MockStorage(StorageInterface):
        def __init__(self):
            self.data = {}

        async def get_memory_state(
            self, agent_id: str, session_id: str
        ) -> Optional[MemoryState]:
            return self.data.get(f"{agent_id}:{session_id}")

        async def save_memory_state(self, state: MemoryState) -> bool:
            self.data[f"{state.agent_id}:{state.session_id}"] = state
            return True

        async def delete_memory_state(self, agent_id: str, session_id: str) -> bool:
            self.data.pop(f"{agent_id}:{session_id}", None)
            return True

    # Initialize service
    llm = MockLLMClient()
    storage = MockStorage()
    service = MemoryCompressionService(llm, storage)

    # Example conversation narratives
    conversations = [
        """User: Hey there! I've been thinking about the UI. I really prefer dark mode 
        for all my interfaces. It's easier on the eyes during long coding sessions.
        
        Agent: Got it! I'll note that you prefer dark mode interfaces.
        
        User: Also, we decided to go with PostgreSQL for the database. The team 
        discussed it and we need the relational features for our use case.
        
        Agent: PostgreSQL it is. That's an important architectural decision.""",
        """User: Good morning! Just wanted to let you know I completed the authentication 
        module last night. JWT tokens are working perfectly.
        
        Agent: Excellent! The authentication module is complete.
        
        User: There's one issue though - there's a memory leak in the worker process. 
        We need to fix that ASAP before production.
        
        Agent: Critical issue noted. Memory leak in worker process flagged for immediate attention.""",
        """User: Hi! Just checking in. The API is looking good. We're going with REST 
        architecture as planned. How's your side?
        
        Agent: REST API architecture confirmed. Everything is progressing well on my end.""",
    ]

    # Process conversations
    print("\n📝 Processing conversations...\n")
    for i, convo in enumerate(conversations, 1):
        print(f"--- Conversation {i} ---")
        state = await service.process_conversation("agent-001", "session-abc", convo)
        print(f"Raw triples: {len(state.raw_triples)}")
        print(f"Daily summaries: {len(state.daily_summaries)}")
        print(f"Total tokens: {state.total_tokens}\n")

    # Add more conversations to trigger compaction
    print("🔄 Adding more data to trigger compaction...\n")
    for i in range(5):
        state = await service.process_conversation(
            "agent-001",
            "session-abc",
            f"Update {i + 1}: Working on feature X. User prefers method Y over Z. Decided to use async patterns.",
        )

    # Get final state
    final_state = await storage.get_memory_state("agent-001", "session-abc")
    if not final_state:
        print("\n❌ Error: Could not retrieve final state")
        return

    print(f"\nFinal State:")
    print(f"- Raw triples: {len(final_state.raw_triples)}")
    print(f"- Daily summaries: {len(final_state.daily_summaries)}")
    print(f"- Weekly summaries: {len(final_state.weekly_summaries)}")
    print(f"- Total tokens: {final_state.total_tokens}")

    # Get compressed context
    print("\n📦 Compressed Memory Context:")
    print("-" * 80)
    context = await service.get_memory_context(
        "agent-001", "session-abc", max_tokens=500
    )
    print(context)
    print("-" * 80)

    # Show token savings
    original_tokens = sum(len(c.split()) for c in conversations)
    compressed_tokens = final_state.total_tokens
    savings = ((original_tokens - compressed_tokens) / original_tokens) * 100

    print(f"\n💰 Token Efficiency:")
    print(f"Original conversation size: ~{original_tokens} tokens")
    print(f"Compressed memory size: ~{compressed_tokens} tokens")
    print(f"Savings: {savings:.1f}%")

    # Demonstrate session dump
    print("\n🗑️  Session Dump (clearing memory)...")
    await service.purge_session("agent-001", "session-abc")
    cleared_state = await storage.get_memory_state("agent-001", "session-abc")
    print(f"Memory cleared: {cleared_state is None}")

    print("\n✅ Example complete!")


if __name__ == "__main__":
    asyncio.run(example())
