"""
SwarmOrchestrator: Multi-Agent Memory Management System

Manages a swarm of specialized agents sharing a GitHub-backed Knowledge Graph.
Implements cross-agent memory access, conflict resolution, and collaboration handoffs.
"""

import asyncio
import json
import os
import logging
from datetime import datetime, timezone
from typing import List, Dict, Any, Optional, Set, Tuple
from dataclasses import dataclass, field, asdict
from enum import Enum
from pydantic import BaseModel, Field
import redis.asyncio as redis
import hashlib
import time

from openrouter_client import OpenRouterClient, Tier, ChatRequest
from memory_compression_service import (
    MemoryCompressionService,
    MemoryTriple,
    MemoryState,
    TimeSummary,
)

logger = logging.getLogger(__name__)


class MemoryScope(str, Enum):
    """Memory visibility scope for agents."""

    SHARED = "shared"  # Accessible by all agents in swarm
    PRIVATE = "private"  # Agent-specific only
    HANDOFF = "handoff"  # Temporary during agent transitions


class AgentStatus(str, Enum):
    """Current status of an agent in the swarm."""

    IDLE = "idle"
    THINKING = "thinking"
    WRITING = "writing"
    WAITING = "waiting"
    HANDOFF = "handoff"
    OFFLINE = "offline"


class SwarmAgent(BaseModel):
    """
    Profile for a specialized agent in the swarm.

    Each agent has a specific role, capabilities, and memory access permissions.
    """

    agent_id: str = Field(..., description="Unique agent identifier")
    agent_role: str = Field(
        ..., description="Specialized role (e.g., 'Lead Developer')"
    )
    agent_name: str = Field(..., description="Human-readable name")

    # Capabilities and permissions
    capabilities: List[str] = Field(
        default_factory=list, description="List of skills/abilities"
    )
    memory_scope: MemoryScope = Field(
        default=MemoryScope.SHARED, description="Memory visibility level"
    )
    can_read_from: List[str] = Field(
        default_factory=list, description="Agent IDs this agent can read from"
    )
    can_write_to: List[str] = Field(
        default_factory=list, description="Agent IDs this agent can write to"
    )

    # Current state
    status: AgentStatus = Field(default=AgentStatus.IDLE)
    current_task: Optional[str] = None
    current_focus: Optional[str] = None

    # Statistics
    triples_created: int = 0
    last_active: Optional[str] = None
    session_count: int = 0

    class Config:
        json_schema_extra = {
            "example": {
                "agent_id": "agent-dev-001",
                "agent_role": "Lead Developer",
                "agent_name": "CodeMaster",
                "capabilities": ["coding", "debugging", "architecture"],
                "memory_scope": "shared",
                "can_read_from": ["agent-arch-001", "agent-sec-001"],
                "status": "thinking",
            }
        }


@dataclass
class HandoffContext:
    """
    Context passed between agents during handoff.

    Ensures continuity when one agent finishes and another takes over.
    """

    from_agent_id: str
    to_agent_id: str
    handoff_reason: str
    timestamp: str

    # Memory context to transfer
    relevant_triples: List[Dict[str, Any]]
    active_summaries: List[Dict[str, Any]]

    # Task context
    task_summary: str
    next_steps: List[str]
    blockers: List[str]

    # Shared knowledge graph snapshot
    knowledge_graph_snapshot: Dict[str, Any]

    # Priority/importance
    priority: str = "normal"  # low, normal, high, critical
    estimated_completion: Optional[str] = None


@dataclass
class WriteLock:
    """
    Lock for preventing concurrent writes to the same memory triple.
    """

    lock_id: str
    agent_id: str
    triple_key: str
    acquired_at: float
    expires_at: float

    def is_expired(self) -> bool:
        return time.time() > self.expires_at


@dataclass
class SwarmMetrics:
    """Real-time metrics for the swarm dashboard."""

    total_agents: int
    active_agents: int
    shared_triples: int
    handoffs_completed: int
    conflicts_resolved: int
    last_update: str


class SwarmOrchestrator:
    """
    Central orchestrator for managing a swarm of specialized agents.

    Key Responsibilities:
    1. Agent lifecycle management (registration, status tracking)
    2. Cross-agent memory access control
    3. Conflict resolution with write locking
    4. Handoff coordination between agents
    5. Swarm-wide metrics and monitoring
    """

    # Lock timeout in seconds
    LOCK_TIMEOUT = 30

    def __init__(
        self,
        redis_client: redis.Redis,
        openrouter_client: Optional[OpenRouterClient] = None,
        memory_service: Optional[MemoryCompressionService] = None,
    ):
        self.redis = redis_client
        self.openrouter = openrouter_client
        self.memory_service = memory_service

        # Agent registry
        self.agents: Dict[str, SwarmAgent] = {}

        # Active write locks
        self.active_locks: Dict[str, WriteLock] = {}

        # Handoff queue
        self.pending_handoffs: List[HandoffContext] = []

        # Collaboration graph
        self.collaboration_matrix: Dict[str, Set[str]] = {}

        # Configuration
        self.config_path = os.getenv("SWARM_CONFIG_PATH", "swarm_config.json")

    async def initialize(self):
        """Initialize the orchestrator and load agent configurations."""
        logger.info("🐝 Initializing SwarmOrchestrator...")

        # Load swarm configuration
        await self._load_swarm_config()

        # Clear stale locks
        await self._clear_stale_locks()

        logger.info(f"✅ SwarmOrchestrator ready with {len(self.agents)} agents")

    async def _load_swarm_config(self):
        """Load agent configurations from JSON file."""
        if os.path.exists(self.config_path):
            try:
                with open(self.config_path, "r") as f:
                    config = json.load(f)

                for agent_data in config.get("agents", []):
                    agent = SwarmAgent(**agent_data)
                    self.agents[agent.agent_id] = agent

                    # Initialize collaboration matrix
                    if agent.can_read_from:
                        self.collaboration_matrix[agent.agent_id] = set(
                            agent.can_read_from
                        )
                    else:
                        # By default, can read from all shared-memory agents
                        self.collaboration_matrix[agent.agent_id] = set()

                logger.info(f"📋 Loaded {len(self.agents)} agents from config")

            except Exception as e:
                logger.error(f"Failed to load swarm config: {e}")
        else:
            logger.warning(f"⚠️  No swarm config found at {self.config_path}")

    async def register_agent(self, agent: SwarmAgent) -> bool:
        """
        Register a new agent to the swarm.

        Args:
            agent: SwarmAgent profile to register

        Returns:
            True if registration successful
        """
        if agent.agent_id in self.agents:
            logger.warning(
                f"Agent {agent.agent_id} already registered, updating profile"
            )

        self.agents[agent.agent_id] = agent
        agent.last_active = datetime.now(timezone.utc).isoformat()

        # Update collaboration matrix
        if agent.can_read_from:
            self.collaboration_matrix[agent.agent_id] = set(agent.can_read_from)
        else:
            self.collaboration_matrix[agent.agent_id] = set()

        # Persist to Redis
        await self._persist_agent_state(agent)

        logger.info(f"✅ Agent registered: {agent.agent_id} ({agent.agent_role})")
        return True

    async def unregister_agent(self, agent_id: str) -> bool:
        """Remove an agent from the swarm."""
        if agent_id in self.agents:
            del self.agents[agent_id]
            if agent_id in self.collaboration_matrix:
                del self.collaboration_matrix[agent_id]

            # Remove from Redis
            await self.redis.delete(f"swarm:agent:{agent_id}")

            logger.info(f"👋 Agent unregistered: {agent_id}")
            return True
        return False

    async def update_agent_status(
        self,
        agent_id: str,
        status: AgentStatus,
        current_task: Optional[str] = None,
        current_focus: Optional[str] = None,
    ):
        """Update the status of an agent in the swarm."""
        if agent_id not in self.agents:
            logger.warning(f"Cannot update unknown agent: {agent_id}")
            return False

        agent = self.agents[agent_id]
        agent.status = status
        agent.last_active = datetime.now(timezone.utc).isoformat()

        if current_task:
            agent.current_task = current_task
        if current_focus:
            agent.current_focus = current_focus

        await self._persist_agent_state(agent)
        return True

    async def _persist_agent_state(self, agent: SwarmAgent):
        """Persist agent state to Redis."""
        key = f"swarm:agent:{agent.agent_id}"
        await self.redis.setex(key, 86400, agent.model_dump_json())  # 24h TTL

    async def get_cross_agent_context(
        self, requester_id: str, target_id: str, max_tokens: int = 500
    ) -> Optional[str]:
        """
        Allow one agent to access another agent's memory context.

        Args:
            requester_id: Agent requesting access
            target_id: Agent whose memory is being accessed
            max_tokens: Maximum context size

        Returns:
            Formatted context string or None if access denied
        """
        # Check if requester can access target's memory
        if not await self._can_access_memory(requester_id, target_id):
            logger.warning(f"🚫 Access denied: {requester_id} → {target_id}")
            return None

        # Get target's latest session
        sessions = await self._get_agent_sessions(target_id)
        if not sessions:
            return None

        # Get context from the most recent session
        latest_session = sessions[0]

        if not self.memory_service:
            return None

        try:
            context = await self.memory_service.get_memory_context(
                target_id, latest_session, max_tokens
            )

            logger.info(f"🔗 Cross-agent access: {requester_id} read from {target_id}")
            return context

        except Exception as e:
            logger.error(f"Failed to get cross-agent context: {e}")
            return None

    async def _can_access_memory(self, requester_id: str, target_id: str) -> bool:
        """
        Check if requester has permission to access target's memory.

        Access rules:
        1. Same agent: Always allowed
        2. Target has shared memory: Allowed
        3. Requester in target's can_read_from list: Allowed
        4. Requester is in collaboration matrix for target: Allowed
        """
        if requester_id == target_id:
            return True

        target_agent = self.agents.get(target_id)
        if not target_agent:
            return False

        # Check memory scope
        if target_agent.memory_scope == MemoryScope.SHARED:
            return True

        # Check explicit permissions
        if requester_id in target_agent.can_read_from:
            return True

        # Check collaboration matrix
        if target_id in self.collaboration_matrix:
            if requester_id in self.collaboration_matrix[target_id]:
                return True

        return False

    async def _get_agent_sessions(self, agent_id: str) -> List[str]:
        """Get all active sessions for an agent."""
        pattern = f"memory:{agent_id}:*"
        sessions = []

        cursor = 0
        while True:
            cursor, keys = await self.redis.scan(
                cursor=cursor, match=pattern, count=100
            )
            for key in keys:
                key_str = key.decode() if isinstance(key, bytes) else key
                parts = key_str.split(":")
                if len(parts) >= 3:
                    sessions.append(parts[2])
            if cursor == 0:
                break

        return sessions

    async def acquire_write_lock(self, agent_id: str, triple_key: str) -> Optional[str]:
        """
        Acquire a write lock on a memory triple.

        Args:
            agent_id: Agent requesting the lock
            triple_key: Unique identifier for the triple

        Returns:
            Lock ID if successful, None if already locked
        """
        lock_key = f"lock:{triple_key}"

        # Check if already locked
        existing_lock = await self.redis.get(lock_key)
        if existing_lock:
            lock_data = json.loads(existing_lock)
            if lock_data["expires_at"] > time.time():
                logger.info(
                    f"🔒 Lock denied: {triple_key} already locked by {lock_data['agent_id']}"
                )
                return None

        # Create new lock
        lock_id = f"{agent_id}:{triple_key}:{int(time.time())}"
        lock_data = {
            "lock_id": lock_id,
            "agent_id": agent_id,
            "triple_key": triple_key,
            "acquired_at": time.time(),
            "expires_at": time.time() + self.LOCK_TIMEOUT,
        }

        # Store in Redis with expiration
        await self.redis.setex(lock_key, self.LOCK_TIMEOUT, json.dumps(lock_data))

        # Track locally
        self.active_locks[lock_key] = WriteLock(
            lock_id=lock_id,
            agent_id=agent_id,
            triple_key=triple_key,
            acquired_at=lock_data["acquired_at"],
            expires_at=lock_data["expires_at"],
        )

        logger.info(f"🔒 Lock acquired: {agent_id} → {triple_key}")
        return lock_id

    async def release_write_lock(self, lock_id: str) -> bool:
        """Release a write lock."""
        # Find and remove the lock
        for key, lock in list(self.active_locks.items()):
            if lock.lock_id == lock_id:
                await self.redis.delete(key)
                del self.active_locks[key]
                logger.info(f"🔓 Lock released: {lock_id}")
                return True
        return False

    async def _clear_stale_locks(self):
        """Clear expired locks from Redis."""
        pattern = "lock:*"
        cursor = 0
        cleared = 0

        while True:
            cursor, keys = await self.redis.scan(
                cursor=cursor, match=pattern, count=100
            )
            for key in keys:
                lock_data = await self.redis.get(key)
                if lock_data:
                    lock = json.loads(lock_data)
                    if lock["expires_at"] < time.time():
                        await self.redis.delete(key)
                        cleared += 1
            if cursor == 0:
                break

        if cleared > 0:
            logger.info(f"🧹 Cleared {cleared} stale locks")

    async def merge_conflicting_updates(
        self,
        agent_a_id: str,
        agent_b_id: str,
        triple_a: Dict[str, Any],
        triple_b: Dict[str, Any],
    ) -> Optional[MemoryTriple]:
        """
        Resolve conflicting updates using DeepSeek-R1.

        When two agents modify the same triple simultaneously,
        use the DEEP tier to intelligently merge the changes.

        Args:
            agent_a_id: First agent
            agent_b_id: Second agent
            triple_a: First agent's version
            triple_b: Second agent's version

        Returns:
            Merged MemoryTriple or None if merge failed
        """
        if not self.openrouter:
            logger.error("OpenRouter not available for conflict resolution")
            return None

        prompt = f"""You are a conflict resolution system for a multi-agent swarm.

Two agents have made conflicting updates to the same memory triple:

AGENT A ({agent_a_id}) UPDATE:
- Subject: {triple_a.get("subject")}
- Predicate: {triple_a.get("predicate")}
- Object: {triple_a.get("obj")}
- Importance: {triple_a.get("importance_score")}

AGENT B ({agent_b_id}) UPDATE:
- Subject: {triple_b.get("subject")}
- Predicate: {triple_b.get("predicate")}
- Object: {triple_b.get("obj")}
- Importance: {triple_b.get("importance_score")}

Your task: Resolve this conflict by creating a single merged triple that preserves the most accurate and important information.

Resolution rules:
1. If the values are identical, keep one
2. If they differ, prefer the higher importance score
3. If importance is equal, prefer the more recent timestamp
4. If still conflicting, synthesize a combined truth

Return ONLY a JSON object:
{{
    "subject": "merged subject",
    "predicate": "merged predicate",
    "object": "merged object",
    "importance_score": 1-10,
    "resolution_strategy": "explanation of how you resolved the conflict"
}}

Be decisive. The merged triple should represent the ground truth."""

        try:
            response = await self.openrouter.chat(
                ChatRequest(
                    message=prompt, tier=Tier.DEEP, max_tokens=512, temperature=0.2
                )
            )

            # Parse the merged result
            import re

            json_match = re.search(r"\{.*\}", response.content, re.DOTALL)
            if json_match:
                merged_data = json.loads(json_match.group())

                merged_triple = MemoryTriple(
                    subject=merged_data.get("subject", triple_a.get("subject")),
                    predicate=merged_data.get("predicate", triple_a.get("predicate")),
                    obj=merged_data.get("object", triple_a.get("obj")),
                    importance_score=float(merged_data.get("importance_score", 5)),
                    timestamp=datetime.now(timezone.utc),
                )

                logger.info(
                    f"⚖️  Conflict resolved between {agent_a_id} and {agent_b_id}"
                )
                logger.info(
                    f"   Strategy: {merged_data.get('resolution_strategy', 'auto')}"
                )

                return merged_triple

        except Exception as e:
            logger.error(f"Conflict resolution failed: {e}")

        # Fallback: return the higher importance version
        if triple_a.get("importance_score", 0) >= triple_b.get("importance_score", 0):
            return MemoryTriple(**triple_a)
        else:
            return MemoryTriple(**triple_b)

    async def create_handoff(
        self,
        from_agent_id: str,
        to_agent_id: str,
        task_summary: str,
        next_steps: List[str],
        blockers: Optional[List[str]] = None,
        priority: str = "normal",
    ) -> Optional[HandoffContext]:
        """
        Create a handoff context from one agent to another.

        This is the critical "continuity" feature that ensures project progress
        without the user repeating instructions.

        Args:
            from_agent_id: Agent completing the task
            to_agent_id: Agent taking over
            task_summary: Summary of completed work
            next_steps: List of remaining tasks
            blockers: Any blockers or issues
            priority: Task priority level

        Returns:
            HandoffContext or None if creation failed
        """
        if from_agent_id not in self.agents or to_agent_id not in self.agents:
            logger.error(f"Invalid agents for handoff: {from_agent_id} → {to_agent_id}")
            return None

        from_agent = self.agents[from_agent_id]
        to_agent = self.agents[to_agent_id]

        # Update status
        from_agent.status = AgentStatus.HANDOFF
        to_agent.status = AgentStatus.WAITING

        # Get relevant triples from the handing-off agent
        relevant_triples = await self._get_relevant_triples(from_agent_id, task_summary)

        # Get active summaries
        active_summaries = await self._get_active_summaries(from_agent_id)

        # Build knowledge graph snapshot
        kg_snapshot = await self._build_knowledge_graph_snapshot(
            from_agent_id, to_agent_id
        )

        handoff = HandoffContext(
            from_agent_id=from_agent_id,
            to_agent_id=to_agent_id,
            handoff_reason=f"Task handoff: {from_agent.agent_role} → {to_agent.agent_role}",
            timestamp=datetime.now(timezone.utc).isoformat(),
            relevant_triples=relevant_triples,
            active_summaries=active_summaries,
            task_summary=task_summary,
            next_steps=next_steps,
            blockers=blockers or [],
            knowledge_graph_snapshot=kg_snapshot,
            priority=priority,
            estimated_completion=None,  # Could be estimated by LLM
        )

        # Store handoff in Redis
        handoff_key = f"swarm:handoff:{from_agent_id}:{to_agent_id}:{int(time.time())}"
        await self.redis.setex(
            handoff_key, 86400, json.dumps(asdict(handoff))
        )  # 24h TTL

        # Add to pending queue
        self.pending_handoffs.append(handoff)

        logger.info(f"🤝 Handoff created: {from_agent_id} → {to_agent_id}")
        logger.info(f"   Task: {task_summary[:60]}...")
        logger.info(f"   Next steps: {len(next_steps)} items")

        return handoff

    async def _get_relevant_triples(
        self, agent_id: str, task_summary: str
    ) -> List[Dict[str, Any]]:
        """Extract relevant triples for a handoff based on task context."""
        sessions = await self._get_agent_sessions(agent_id)
        if not sessions or not self.memory_service:
            return []

        # Get the most recent session
        state = await self.memory_service.storage.get_memory_state(
            agent_id, sessions[0]
        )
        if not state:
            return []

        # Filter for high-importance recent triples
        relevant = []
        for triple in state.raw_triples[-20:]:  # Last 20 triples
            if triple.importance_score >= 6:
                relevant.append(
                    {
                        "subject": triple.subject,
                        "predicate": triple.predicate,
                        "object": triple.obj,
                        "importance_score": triple.importance_score,
                        "timestamp": triple.timestamp.isoformat()
                        if triple.timestamp
                        else None,
                    }
                )

        return relevant[:10]  # Top 10 most relevant

    async def _get_active_summaries(self, agent_id: str) -> List[Dict[str, Any]]:
        """Get active (non-archived) summaries for an agent."""
        sessions = await self._get_agent_sessions(agent_id)
        if not sessions or not self.memory_service:
            return []

        state = await self.memory_service.storage.get_memory_state(
            agent_id, sessions[0]
        )
        if not state:
            return []

        summaries = []

        # Recent daily summaries
        for daily in state.daily_summaries[-3:]:
            summaries.append(
                {
                    "type": "daily",
                    "period": daily.period,
                    "summary": daily.summary_text,
                    "date_range": f"{daily.start_date.date()} to {daily.end_date.date()}",
                }
            )

        # Recent weekly summaries
        for weekly in state.weekly_summaries[-2:]:
            summaries.append(
                {
                    "type": "weekly",
                    "period": weekly.period,
                    "summary": weekly.summary_text,
                    "date_range": f"{weekly.start_date.date()} to {weekly.end_date.date()}",
                }
            )

        return summaries

    async def _build_knowledge_graph_snapshot(
        self, from_id: str, to_id: str
    ) -> Dict[str, Any]:
        """Build a shared knowledge graph snapshot for handoff."""
        # Get both agents' known entities
        from_agent = self.agents.get(from_id)
        to_agent = self.agents.get(to_id)

        snapshot = {
            "shared_entities": [],
            "from_agent_role": from_agent.agent_role if from_agent else None,
            "to_agent_role": to_agent.agent_role if to_agent else None,
            "handoff_type": "task_transition",
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

        # Find shared sessions (collaboration points)
        from_sessions = set(await self._get_agent_sessions(from_id))
        to_sessions = set(await self._get_agent_sessions(to_id))
        shared_sessions = from_sessions & to_sessions

        if shared_sessions:
            snapshot["shared_sessions"] = list(shared_sessions)

        return snapshot

    async def accept_handoff(
        self, to_agent_id: str, handoff_id: Optional[str] = None
    ) -> Optional[HandoffContext]:
        """
        Accept a pending handoff for an agent.

        Args:
            to_agent_id: Agent accepting the handoff
            handoff_id: Specific handoff ID (or None for most recent)

        Returns:
            HandoffContext or None if no pending handoffs
        """
        # Find pending handoff for this agent
        for i, handoff in enumerate(self.pending_handoffs):
            if handoff.to_agent_id == to_agent_id:
                # Update agent status
                if to_agent_id in self.agents:
                    self.agents[to_agent_id].status = AgentStatus.THINKING
                    self.agents[to_agent_id].current_task = handoff.task_summary

                # Remove from pending
                self.pending_handoffs.pop(i)

                logger.info(f"✅ Handoff accepted by {to_agent_id}")
                return handoff

        # Check Redis for stored handoffs
        pattern = f"swarm:handoff:*:{to_agent_id}:*"
        cursor = 0

        while True:
            cursor, keys = await self.redis.scan(cursor=cursor, match=pattern, count=10)
            if keys:
                # Get the most recent
                latest_key = sorted(keys)[-1]
                handoff_data = await self.redis.get(latest_key)
                if handoff_data:
                    handoff_dict = json.loads(handoff_data)
                    return HandoffContext(**handoff_dict)

            if cursor == 0:
                break

        logger.warning(f"No pending handoffs found for {to_agent_id}")
        return None

    async def get_swarm_status(self) -> Dict[str, Any]:
        """
        Get comprehensive status of the entire swarm.

        Returns dashboard data showing:
        - All agents and their current status
        - Recent triples added by each agent
        - Pending handoffs
        - Shared knowledge graph stats
        """
        status = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "total_agents": len(self.agents),
            "active_agents": 0,
            "agents": [],
            "pending_handoffs": len(self.pending_handoffs),
            "shared_memory_stats": {
                "total_shared_triples": 0,
                "total_shared_sessions": 0,
            },
            "collaboration_graph": {},
        }

        # Agent statuses
        for agent_id, agent in self.agents.items():
            agent_status = {
                "agent_id": agent_id,
                "agent_name": agent.agent_name,
                "agent_role": agent.agent_role,
                "status": agent.status.value,
                "current_task": agent.current_task,
                "current_focus": agent.current_focus,
                "last_active": agent.last_active,
                "triples_created": agent.triples_created,
                "memory_scope": agent.memory_scope.value,
                "recent_triples": [],
            }

            # Count active agents
            if agent.status not in [AgentStatus.IDLE, AgentStatus.OFFLINE]:
                status["active_agents"] += 1

            # Get recent triples for this agent
            recent = await self._get_agent_recent_triples(agent_id, limit=3)
            agent_status["recent_triples"] = recent

            status["agents"].append(agent_status)

        # Collaboration matrix
        status["collaboration_graph"] = {
            agent_id: list(can_read)
            for agent_id, can_read in self.collaboration_matrix.items()
        }

        # Calculate shared memory stats
        shared_sessions = set()
        for agent_id in self.agents:
            sessions = await self._get_agent_sessions(agent_id)
            shared_sessions.update(sessions)
        status["shared_memory_stats"]["total_shared_sessions"] = len(shared_sessions)

        return status

    async def _get_agent_recent_triples(
        self, agent_id: str, limit: int = 3
    ) -> List[Dict[str, Any]]:
        """Get the most recent triples added by an agent."""
        sessions = await self._get_agent_sessions(agent_id)
        if not sessions or not self.memory_service:
            return []

        state = await self.memory_service.storage.get_memory_state(
            agent_id, sessions[0]
        )
        if not state or not state.raw_triples:
            return []

        # Get the most recent triples
        recent = state.raw_triples[-limit:]

        return [
            {
                "subject": t.subject,
                "predicate": t.predicate,
                "object": t.obj,
                "importance": t.importance_score,
                "timestamp": t.timestamp.isoformat() if t.timestamp else None,
            }
            for t in reversed(recent)  # Most recent first
        ]

    async def broadcast_to_swarm(
        self, message: str, from_agent_id: str, importance: str = "normal"
    ) -> int:
        """
        Broadcast a message to all agents in the swarm.

        Useful for swarm-wide announcements or alerts.

        Returns:
            Number of agents that received the message
        """
        count = 0
        for agent_id in self.agents:
            if agent_id != from_agent_id:
                # Store in Redis for each agent
                msg_key = f"swarm:broadcast:{agent_id}:{int(time.time())}"
                msg_data = {
                    "from": from_agent_id,
                    "message": message,
                    "importance": importance,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "read": False,
                }
                await self.redis.setex(msg_key, 3600, json.dumps(msg_data))  # 1h TTL
                count += 1

        logger.info(f"📢 Broadcast from {from_agent_id} to {count} agents")
        return count


# Singleton instance for global access
_orchestrator: Optional[SwarmOrchestrator] = None


def get_orchestrator(
    redis_client: Optional[redis.Redis] = None,
    openrouter: Optional[OpenRouterClient] = None,
    memory_service: Optional[MemoryCompressionService] = None,
) -> SwarmOrchestrator:
    """Get or create the global orchestrator instance."""
    global _orchestrator
    if _orchestrator is None:
        if redis_client is None:
            raise ValueError("Redis client required for first initialization")
        _orchestrator = SwarmOrchestrator(redis_client, openrouter, memory_service)
    return _orchestrator
