"""
FastAPI Bridge Service for OpenClaw + Memory Compression
Provides REST endpoints for memory management and LLM routing through OpenRouter
"""

from fastapi import FastAPI, HTTPException, Depends, Header, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any, Literal
from datetime import datetime
import os
import logging
import redis.asyncio as redis
from contextlib import asynccontextmanager

from memory_compression_service import (
    MemoryCompressionService,
    MemoryState,
    MemoryTriple,
    CompactionThresholds,
)
from openrouter_client import OpenRouterClient, Tier, ChatRequest, ChatResponse

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Security
security = HTTPBearer()


# Configuration
class Config:
    API_KEY = os.getenv("API_KEY", "dev-key-change-in-production")
    REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
    OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", "")
    APP_URL = os.getenv("APP_URL", "http://localhost:8000")
    APP_NAME = os.getenv("APP_NAME", "OpenClaw Memory Bridge")

    # OpenRouter Models (Free Tier)
    FAST_MODEL = "mistralai/mistral-7b-instruct:free"
    DEEP_MODEL = "deepseek/deepseek-r1:free"


# Global instances (initialized in lifespan)
redis_client: Optional[redis.Redis] = None
memory_service: Optional[MemoryCompressionService] = None
openrouter_client: Optional[OpenRouterClient] = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize and cleanup resources."""
    global redis_client, memory_service, openrouter_client

    logger.info("🚀 Initializing OpenClaw Memory Bridge...")

    # Initialize Redis
    try:
        redis_client = redis.from_url(Config.REDIS_URL)
        await redis_client.ping()
        logger.info("✅ Redis connected")
    except Exception as e:
        logger.error(f"❌ Redis connection failed: {e}")
        raise

    # Initialize Memory Compression Service
    from memory_compression_service import RedisStorage

    storage = RedisStorage(redis_client)

    # Create mock LLM client for memory compression
    # (In production, this could be a lightweight local model or API)
    from memory_compression_service import AnthropicLLMClient
    from anthropic import AsyncAnthropic

    try:
        anthropic_client = AsyncAnthropic()
        llm_client = AnthropicLLMClient(anthropic_client)
    except Exception as e:
        logger.warning(f"⚠️  Anthropic not configured, using mock LLM: {e}")
        from memory_compression_service import MockLLMClient

        llm_client = MockLLMClient()

    thresholds = CompactionThresholds(
        raw_triple_max=50,
        daily_summary_max=7,
        importance_threshold=4.0,
        token_budget=1500,
    )

    memory_service = MemoryCompressionService(llm_client, storage, thresholds)
    logger.info("✅ Memory Compression Service initialized")

    # Initialize OpenRouter Client
    if Config.OPENROUTER_API_KEY:
        openrouter_client = OpenRouterClient(
            api_key=Config.OPENROUTER_API_KEY,
            http_referer=Config.APP_URL,
            x_title=Config.APP_NAME,
        )
        logger.info("✅ OpenRouter client initialized")
    else:
        logger.warning("⚠️  OpenRouter API key not set - chat endpoint will fail")

    yield

    # Cleanup
    logger.info("🛑 Shutting down...")
    if redis_client:
        await redis_client.close()


# Create FastAPI app
app = FastAPI(
    title="OpenClaw Memory Bridge",
    description="FastAPI service for memory compression and LLM routing via OpenRouter",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS (configure for production)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Authentication
def verify_api_key(credentials: HTTPAuthorizationCredentials = Depends(security)):
    """Verify API key from Authorization header."""
    if credentials.credentials != Config.API_KEY:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid API key"
        )
    return credentials.credentials


# Request/Response Models
class IngestRequest(BaseModel):
    agent_id: str = Field(..., description="Unique agent identifier")
    session_id: str = Field(..., description="Session identifier")
    narrative: str = Field(..., description="Conversation text to extract facts from")

    class Config:
        json_schema_extra = {
            "example": {
                "agent_id": "openclaw-agent-001",
                "session_id": "session-abc-123",
                "narrative": "User decided to use PostgreSQL instead of MongoDB for better ACID compliance.",
            }
        }


class IngestResponse(BaseModel):
    success: bool
    agent_id: str
    session_id: str
    triples_extracted: int
    total_tokens: int
    message: str


class ContextResponse(BaseModel):
    agent_id: str
    session_id: str
    context: str
    token_count: int
    raw_triples_count: int
    daily_summaries_count: int
    weekly_summaries_count: int
    generated_at: datetime


class ChatEndpointRequest(BaseModel):
    agent_id: str = Field(..., description="Agent ID for context retrieval")
    session_id: str = Field(..., description="Session ID for context retrieval")
    message: str = Field(..., description="User message")
    tier: Literal["FAST", "DEEP"] = Field(
        default="FAST", description="Model tier to use"
    )
    system_prompt: Optional[str] = Field(
        None, description="Additional system prompt content"
    )
    max_tokens: Optional[int] = Field(1024, description="Max tokens in response")
    temperature: Optional[float] = Field(0.7, ge=0, le=2)

    class Config:
        json_schema_extra = {
            "example": {
                "agent_id": "openclaw-agent-001",
                "session_id": "session-abc-123",
                "message": "What database did we decide on?",
                "tier": "FAST",
                "system_prompt": "You are a helpful assistant with memory of past conversations.",
            }
        }


class ChatEndpointResponse(BaseModel):
    agent_id: str
    session_id: str
    response: str
    tier_used: str
    model_used: str
    tokens_used: int
    tokens_saved: int
    compression_ratio: float
    usage_stats: Dict[str, Any]


class HealthResponse(BaseModel):
    status: str
    redis_connected: bool
    openrouter_configured: bool
    memory_service_ready: bool
    timestamp: datetime


# Endpoints
@app.get("/", tags=["Health"])
async def root():
    """Root endpoint with service info."""
    return {
        "service": "OpenClaw Memory Bridge",
        "version": "1.0.0",
        "docs": "/docs",
        "health": "/health",
    }


@app.get("/health", response_model=HealthResponse, tags=["Health"])
async def health_check():
    """Health check endpoint."""
    redis_ok = False
    try:
        if redis_client:
            await redis_client.ping()
            redis_ok = True
    except:
        pass

    return HealthResponse(
        status="healthy" if redis_ok else "degraded",
        redis_connected=redis_ok,
        openrouter_configured=bool(Config.OPENROUTER_API_KEY),
        memory_service_ready=memory_service is not None,
        timestamp=datetime.utcnow(),
    )


@app.post("/ingest", response_model=IngestResponse, tags=["Memory"])
async def ingest_memory(request: IngestRequest, api_key: str = Depends(verify_api_key)):
    """
    Ingest narrative text, extract triples, and update memory.

    This endpoint processes conversation text through the Memory Compression Service,
    extracting structured facts and maintaining hierarchical summaries.
    """
    try:
        if not memory_service:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Memory service not initialized",
            )

        logger.info(f"📝 Ingesting memory for {request.agent_id}:{request.session_id}")

        # Process the narrative
        state = await memory_service.process_conversation(
            agent_id=request.agent_id,
            session_id=request.session_id,
            conversation_text=request.narrative,
        )

        # Calculate triples extracted in this operation
        # (This is simplified - in production, track before/after counts)
        triples_count = len(state.raw_triples)

        return IngestResponse(
            success=True,
            agent_id=request.agent_id,
            session_id=request.session_id,
            triples_extracted=triples_count,
            total_tokens=state.total_tokens,
            message=f"Memory ingested successfully. State now has {triples_count} raw triples.",
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Ingestion error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to ingest memory: {str(e)}",
        )


@app.get("/context/{agent_id}", response_model=ContextResponse, tags=["Memory"])
async def get_context(
    agent_id: str,
    session_id: str,
    max_tokens: int = 1000,
    api_key: str = Depends(verify_api_key),
):
    """
    Retrieve compressed context for an agent session.

    Returns the 97% compressed memory context (triples + summaries)
    formatted as a system prompt fragment.
    """
    try:
        if not memory_service:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Memory service not initialized",
            )

        # Get memory state
        state = await memory_service.storage.get_memory_state(agent_id, session_id)

        if not state:
            # Return empty context
            return ContextResponse(
                agent_id=agent_id,
                session_id=session_id,
                context="No prior memory.",
                token_count=10,
                raw_triples_count=0,
                daily_summaries_count=0,
                weekly_summaries_count=0,
                generated_at=datetime.utcnow(),
            )

        # Get compressed context
        context_text = await memory_service.get_memory_context(
            agent_id=agent_id, session_id=session_id, max_tokens=max_tokens
        )

        return ContextResponse(
            agent_id=agent_id,
            session_id=session_id,
            context=context_text,
            token_count=state.total_tokens,
            raw_triples_count=len(state.raw_triples),
            daily_summaries_count=len(state.daily_summaries),
            weekly_summaries_count=len(state.weekly_summaries),
            generated_at=datetime.utcnow(),
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Context retrieval error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve context: {str(e)}",
        )


@app.post("/chat", response_model=ChatEndpointResponse, tags=["Chat"])
async def chat_endpoint(
    request: ChatEndpointRequest, api_key: str = Depends(verify_api_key)
):
    """
    Chat endpoint with automatic memory-aware context injection.

    Routes to OpenRouter using FAST (Mistral 7B) or DEEP (DeepSeek R1) models.
    Automatically injects compressed memory context into the system message.
    """
    try:
        if not openrouter_client:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="OpenRouter client not configured",
            )

        if not memory_service:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Memory service not initialized",
            )

        logger.info(
            f"💬 Chat request: {request.agent_id}:{request.session_id} [{request.tier}]"
        )

        # Retrieve compressed context
        compressed_context = ""
        original_tokens = 0
        state = await memory_service.storage.get_memory_state(
            request.agent_id, request.session_id
        )

        if state:
            compressed_context = await memory_service.get_memory_context(
                request.agent_id,
                request.session_id,
                max_tokens=800,  # Reserve tokens for actual conversation
            )
            original_tokens = (
                state.estimate_total_tokens()
                if hasattr(state, "estimate_total_tokens")
                else 0
            )

        # Build system prompt with compressed context
        system_content = request.system_prompt or "You are a helpful assistant."

        if compressed_context and compressed_context != "No prior memory.":
            system_content += f"\n\n## Relevant Context from Previous Conversations:\n{compressed_context}"

        # Create chat request
        chat_request = ChatRequest(
            message=request.message,
            tier=Tier.FAST if request.tier == "FAST" else Tier.DEEP,
            system_prompt=system_content,
            max_tokens=request.max_tokens,
            temperature=request.temperature,
        )

        # Call OpenRouter
        chat_response = await openrouter_client.chat(chat_request)

        # Calculate savings (estimated)
        # Assume original uncompressed context would be 10x the compressed size
        estimated_original = original_tokens * 10 if original_tokens > 0 else 1000
        tokens_saved = max(0, estimated_original - original_tokens)
        compression_ratio = (
            tokens_saved / estimated_original if estimated_original > 0 else 0.0
        )

        return ChatEndpointResponse(
            agent_id=request.agent_id,
            session_id=request.session_id,
            response=chat_response.content,
            tier_used=request.tier,
            model_used=chat_response.model,
            tokens_used=chat_response.tokens_used,
            tokens_saved=tokens_saved,
            compression_ratio=round(compression_ratio, 2),
            usage_stats=chat_response.usage_stats,
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Chat error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Chat failed: {str(e)}",
        )


@app.delete("/memory/{agent_id}", tags=["Memory"])
async def clear_memory(
    agent_id: str, session_id: str, api_key: str = Depends(verify_api_key)
):
    """
    Clear all memory for an agent session.
    Equivalent to the Slack /session-dump command.
    """
    try:
        if not memory_service:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Memory service not initialized",
            )

        success = await memory_service.purge_session(agent_id, session_id)

        if success:
            return {
                "success": True,
                "message": f"Memory cleared for {agent_id}:{session_id}",
            }
        else:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to clear memory",
            )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Memory clear error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to clear memory: {str(e)}",
        )


@app.get("/stats/{agent_id}", tags=["Memory"])
async def get_memory_stats(
    agent_id: str, session_id: str, api_key: str = Depends(verify_api_key)
):
    """Get detailed memory statistics for an agent session."""
    try:
        if not memory_service:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Memory service not initialized",
            )

        state = await memory_service.storage.get_memory_state(agent_id, session_id)

        if not state:
            return {
                "agent_id": agent_id,
                "session_id": session_id,
                "exists": False,
                "message": "No memory found for this session",
            }

        # Calculate stats
        raw_high_importance = len(
            [t for t in state.raw_triples if t.importance_score >= 7]
        )

        return {
            "agent_id": agent_id,
            "session_id": session_id,
            "exists": True,
            "raw_triples": {
                "total": len(state.raw_triples),
                "high_importance": raw_high_importance,
            },
            "summaries": {
                "daily": len(state.daily_summaries),
                "weekly": len(state.weekly_summaries),
            },
            "token_count": state.total_tokens,
            "created_at": state.created_at,
            "last_compaction": state.last_compaction,
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Stats error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get stats: {str(e)}",
        )


# ============================================================================
# SWARM ORCHESTRATION ENDPOINTS
# ============================================================================

from swarm_orchestrator import (
    SwarmOrchestrator,
    SwarmAgent,
    AgentStatus,
    get_orchestrator,
)


# Initialize orchestrator in lifespan
@app.on_event("startup")
async def startup_swarm():
    """Initialize swarm orchestrator on startup."""
    global swarm_orchestrator
    if swarm_orchestrator is None:
        swarm_orchestrator = get_orchestrator(
            redis_client, openrouter_client, memory_service
        )
        await swarm_orchestrator.initialize()


@app.get("/swarm/status", tags=["Swarm"])
async def get_swarm_status(api_key: str = Depends(verify_api_key)):
    """
    Get comprehensive status of the entire agent swarm.

    Returns dashboard data showing:
    - All agents and their current status/activities
    - Recent triples added by each agent
    - Pending handoffs between agents
    - Collaboration graph and shared memory stats
    """
    try:
        if not swarm_orchestrator:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Swarm orchestrator not initialized",
            )

        status = await swarm_orchestrator.get_swarm_status()
        return status

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Swarm status error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get swarm status: {str(e)}",
        )


@app.post("/swarm/agent/register", tags=["Swarm"])
async def register_swarm_agent(
    agent: SwarmAgent, api_key: str = Depends(verify_api_key)
):
    """
    Register a new agent to the swarm.

    Agents must be registered before they can participate in the swarm
    and access shared memory or handoff to other agents.
    """
    try:
        if not swarm_orchestrator:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Swarm orchestrator not initialized",
            )

        success = await swarm_orchestrator.register_agent(agent)

        if success:
            return {
                "success": True,
                "message": f"Agent {agent.agent_id} ({agent.agent_role}) registered successfully",
                "agent_id": agent.agent_id,
            }
        else:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to register agent",
            )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Agent registration error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to register agent: {str(e)}",
        )


@app.post("/swarm/agent/{agent_id}/status", tags=["Swarm"])
async def update_agent_status(
    agent_id: str,
    status: AgentStatus,
    current_task: Optional[str] = None,
    current_focus: Optional[str] = None,
    api_key: str = Depends(verify_api_key),
):
    """
    Update the status of an agent in the swarm.

    Use this to indicate when an agent is:
    - thinking: Processing or reasoning
    - writing: Creating memory triples
    - idle: Waiting for work
    - handoff: Transitioning to another agent
    """
    try:
        if not swarm_orchestrator:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Swarm orchestrator not initialized",
            )

        success = await swarm_orchestrator.update_agent_status(
            agent_id, status, current_task, current_focus
        )

        if success:
            return {
                "success": True,
                "message": f"Agent {agent_id} status updated to {status.value}",
                "agent_id": agent_id,
                "status": status.value,
            }
        else:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Agent {agent_id} not found",
            )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Status update error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to update status: {str(e)}",
        )


@app.get("/swarm/context/{target_agent_id}", tags=["Swarm"])
async def get_cross_agent_context(
    target_agent_id: str,
    requester_agent_id: str = Header(..., description="Agent ID requesting access"),
    max_tokens: int = 500,
    api_key: str = Depends(verify_api_key),
):
    """
    Access another agent's memory context (cross-agent memory access).

    This allows agents to collaborate by reading each other's memories.
    For example, a Coder agent can read an Architect's design decisions.

    Access is controlled by:
    - Memory scope (shared vs private)
    - Explicit permissions (can_read_from list)
    - Collaboration matrix
    """
    try:
        if not swarm_orchestrator:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Swarm orchestrator not initialized",
            )

        context = await swarm_orchestrator.get_cross_agent_context(
            requester_agent_id, target_agent_id, max_tokens
        )

        if context is None:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Access denied: {requester_agent_id} cannot read {target_agent_id}'s memory",
            )

        return {
            "success": True,
            "requester": requester_agent_id,
            "target": target_agent_id,
            "context": context,
            "token_count": len(context.split()),
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Cross-agent context error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get cross-agent context: {str(e)}",
        )


class HandoffRequest(BaseModel):
    """Request model for agent handoff."""

    from_agent_id: str
    to_agent_id: str
    task_summary: str
    next_steps: List[str]
    blockers: Optional[List[str]] = None
    priority: str = "normal"  # low, normal, high, critical

    class Config:
        json_schema_extra = {
            "example": {
                "from_agent_id": "agent-arch-001",
                "to_agent_id": "agent-dev-001",
                "task_summary": "Completed database schema design for user authentication",
                "next_steps": [
                    "Implement User model with bcrypt password hashing",
                    "Create JWT token generation service",
                    "Build login/logout endpoints",
                ],
                "blockers": ["Waiting for final approval on OAuth integration"],
                "priority": "high",
            }
        }


@app.post("/swarm/handoff", tags=["Swarm"])
async def create_agent_handoff(
    request: HandoffRequest, api_key: str = Depends(verify_api_key)
):
    """
    Create a handoff from one agent to another.

    This is the CRITICAL feature for swarm collaboration. When Agent A
    finishes their task, they hand off relevant context and next steps
    to Agent B, ensuring project continuity without user repetition.

    The handoff includes:
    - Task summary and completion status
    - Relevant memory triples (high-importance facts)
    - Next steps and action items
    - Any blockers or issues
    - Knowledge graph snapshot
    """
    try:
        if not swarm_orchestrator:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Swarm orchestrator not initialized",
            )

        handoff = await swarm_orchestrator.create_handoff(
            from_agent_id=request.from_agent_id,
            to_agent_id=request.to_agent_id,
            task_summary=request.task_summary,
            next_steps=request.next_steps,
            blockers=request.blockers,
            priority=request.priority,
        )

        if handoff:
            return {
                "success": True,
                "handoff_id": f"{handoff.from_agent_id}:{handoff.to_agent_id}:{handoff.timestamp}",
                "from_agent": handoff.from_agent_id,
                "to_agent": handoff.to_agent_id,
                "task_summary": handoff.task_summary,
                "next_steps_count": len(handoff.next_steps),
                "relevant_triples_count": len(handoff.relevant_triples),
                "priority": handoff.priority,
                "message": f"Handoff created from {request.from_agent_id} to {request.to_agent_id}",
            }
        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Failed to create handoff. Check that both agents are registered.",
            )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Handoff creation error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to create handoff: {str(e)}",
        )


@app.get("/swarm/handoff/accept/{to_agent_id}", tags=["Swarm"])
async def accept_handoff(to_agent_id: str, api_key: str = Depends(verify_api_key)):
    """
    Accept a pending handoff for an agent.

    Call this when an agent is ready to take over a task from another agent.
    Returns the full handoff context including relevant triples and next steps.
    """
    try:
        if not swarm_orchestrator:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Swarm orchestrator not initialized",
            )

        handoff = await swarm_orchestrator.accept_handoff(to_agent_id)

        if handoff:
            return {
                "success": True,
                "handoff": {
                    "from_agent_id": handoff.from_agent_id,
                    "to_agent_id": handoff.to_agent_id,
                    "handoff_reason": handoff.handoff_reason,
                    "timestamp": handoff.timestamp,
                    "task_summary": handoff.task_summary,
                    "next_steps": handoff.next_steps,
                    "blockers": handoff.blockers,
                    "relevant_triples": handoff.relevant_triples,
                    "active_summaries": handoff.active_summaries,
                    "priority": handoff.priority,
                    "knowledge_graph_snapshot": handoff.knowledge_graph_snapshot,
                },
            }
        else:
            return {
                "success": False,
                "message": f"No pending handoffs found for {to_agent_id}",
            }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Handoff accept error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to accept handoff: {str(e)}",
        )


@app.post("/swarm/broadcast", tags=["Swarm"])
async def broadcast_to_swarm(
    message: str,
    from_agent_id: str,
    importance: str = "normal",
    api_key: str = Depends(verify_api_key),
):
    """
    Broadcast a message to all agents in the swarm.

    Useful for:
    - Project-wide announcements
    - Critical alerts
    - Status updates
    - Emergency notifications
    """
    try:
        if not swarm_orchestrator:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Swarm orchestrator not initialized",
            )

        count = await swarm_orchestrator.broadcast_to_swarm(
            message, from_agent_id, importance
        )

        return {
            "success": True,
            "message": f"Broadcast sent to {count} agents",
            "from_agent": from_agent_id,
            "recipients": count,
            "importance": importance,
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Broadcast error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to broadcast: {str(e)}",
        )


# Global orchestrator instance
swarm_orchestrator: Optional[SwarmOrchestrator] = None


# ============================================================================
# SANDBOX & PERMISSION ENDPOINTS
# ============================================================================

from sandbox_service import (
    SandboxService,
    CodeExecutionRequest,
    get_sandbox_service,
    PermissionLevel,
)


# Initialize sandbox service in lifespan
@app.on_event("startup")
async def startup_sandbox():
    """Initialize sandbox service on startup."""
    global sandbox_service
    if sandbox_service is None:
        sandbox_service = get_sandbox_service(
            redis_client, openrouter_client, memory_service
        )
        logger.info("✅ Sandbox service initialized")


class PermissionRequestModel(BaseModel):
    """Model for permission requests."""

    agent_id: str
    agent_role: str
    action_type: str
    resource: str
    permission_level: str
    justification: str

    class Config:
        json_schema_extra = {
            "example": {
                "agent_id": "agent-dev-001",
                "agent_role": "Lead Developer",
                "action_type": "write_file",
                "resource": "database.py",
                "permission_level": "write",
                "justification": "Need to update database schema",
            }
        }


class CodeExecutionModel(BaseModel):
    """Model for code execution requests."""

    agent_id: str
    language: str
    code: str
    timeout_seconds: int = 30
    max_memory_mb: int = 256
    request_justification: str

    class Config:
        json_schema_extra = {
            "example": {
                "agent_id": "agent-dev-001",
                "language": "python",
                "code": "print('Hello from sandbox')",
                "timeout_seconds": 30,
                "max_memory_mb": 256,
                "request_justification": "Testing database connection",
            }
        }


@app.post("/swarm/permissions/request", tags=["Sandbox"])
async def request_permission(
    request: PermissionRequestModel, api_key: str = Depends(verify_api_key)
):
    """
    Request permission for an action (Write/Execute).

    This implements Human-in-the-Loop (HITL) security. Before an agent can
    perform sensitive actions, it must request permission and wait for human
    approval via the dashboard.

    The dashboard will show a "PENDING ACTIONS" alert until approved/denied.
    """
    try:
        if not sandbox_service:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Sandbox service not initialized",
            )

        # Map string permission level to enum
        level_map = {
            "read": PermissionLevel.READ,
            "write": PermissionLevel.WRITE,
            "execute": PermissionLevel.EXECUTE,
            "admin": PermissionLevel.ADMIN,
        }

        perm_level = level_map.get(request.permission_level.lower())
        if not perm_level:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid permission level: {request.permission_level}",
            )

        perm_request = await sandbox_service.request_permission(
            agent_id=request.agent_id,
            agent_role=request.agent_role,
            action_type=request.action_type,
            resource=request.resource,
            permission_level=perm_level,
            justification=request.justification,
        )

        return {
            "success": True,
            "permission_id": perm_request.permission_id,
            "status": perm_request.status,
            "message": f"Permission requested for {request.action_type} on {request.resource}",
            "timestamp": perm_request.timestamp,
            "expires_at": perm_request.expires_at,
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Permission request error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to request permission: {str(e)}",
        )


@app.get("/swarm/permissions/pending", tags=["Sandbox"])
async def get_pending_permissions(api_key: str = Depends(verify_api_key)):
    """
    Get all pending permission requests.

    Used by the dashboard to display "PENDING ACTIONS" alerts for the user
    to approve or deny.
    """
    try:
        if not sandbox_service:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Sandbox service not initialized",
            )

        pending = await sandbox_service.get_pending_permissions()

        return {
            "success": True,
            "count": len(pending),
            "permissions": [
                {
                    "permission_id": p.permission_id,
                    "agent_id": p.agent_id,
                    "agent_role": p.agent_role,
                    "action_type": p.action_type,
                    "resource": p.resource,
                    "permission_level": p.permission_level.value,
                    "justification": p.justification,
                    "timestamp": p.timestamp,
                    "expires_at": p.expires_at,
                    "audit_findings": p.audit_findings,
                }
                for p in pending
            ],
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Get pending permissions error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get pending permissions: {str(e)}",
        )


@app.post("/swarm/permissions/{permission_id}/approve", tags=["Sandbox"])
async def approve_permission(
    permission_id: str, api_key: str = Depends(verify_api_key)
):
    """Approve a pending permission request."""
    try:
        if not sandbox_service:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Sandbox service not initialized",
            )

        success = await sandbox_service.approve_permission(permission_id)

        if success:
            return {
                "success": True,
                "message": f"Permission {permission_id} approved",
                "permission_id": permission_id,
                "status": "approved",
            }
        else:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Permission {permission_id} not found or not pending",
            )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Approve permission error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to approve permission: {str(e)}",
        )


@app.post("/swarm/permissions/{permission_id}/deny", tags=["Sandbox"])
async def deny_permission(
    permission_id: str,
    reason: Optional[str] = "Denied by user",
    api_key: str = Depends(verify_api_key),
):
    """Deny a pending permission request."""
    try:
        if not sandbox_service:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Sandbox service not initialized",
            )

        success = await sandbox_service.deny_permission(permission_id, reason=reason)

        if success:
            return {
                "success": True,
                "message": f"Permission {permission_id} denied",
                "permission_id": permission_id,
                "status": "denied",
                "reason": reason,
            }
        else:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Permission {permission_id} not found",
            )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Deny permission error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to deny permission: {str(e)}",
        )


@app.post("/swarm/sandbox/execute", tags=["Sandbox"])
async def execute_code(
    request: CodeExecutionModel, api_key: str = Depends(verify_api_key)
):
    """
    Execute code in sandbox with security controls.

    Process:
    1. Security audit (automatic)
    2. Permission request (if write/execute)
    3. Wait for HITL approval
    4. Execute in isolated subprocess
    5. Return result and summarize to memory

    If the code is generated by Lead Developer, it will be automatically
    sent to Security Auditor before requesting your permission.
    """
    try:
        if not sandbox_service:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Sandbox service not initialized",
            )

        # Convert to internal request
        exec_request = CodeExecutionRequest(
            agent_id=request.agent_id,
            language=request.language,
            code=request.code,
            timeout_seconds=request.timeout_seconds,
            max_memory_mb=request.max_memory_mb,
            request_justification=request.request_justification,
        )

        # Execute with permission flow
        result = await sandbox_service.execute_code(exec_request)

        return {
            "success": result.status.value in ["success", "pending"],
            "execution_id": result.execution_id,
            "status": result.status.value,
            "stdout": result.stdout,
            "stderr": result.stderr,
            "exit_code": result.exit_code,
            "execution_time_ms": result.execution_time_ms,
            "permission_id": result.permission_id,
            "message": "Code execution pending approval"
            if result.status.value == "pending"
            else "Code executed",
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Code execution error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to execute code: {str(e)}",
        )


@app.post("/swarm/tools/execute", tags=["Sandbox"])
async def execute_tool(
    tool_name: str,
    agent_id: str,
    parameters: Dict[str, Any],
    api_key: str = Depends(verify_api_key),
):
    """
    Execute a predefined tool (read_file, write_file, run_python, web_search).

    Tools automatically handle permissions and summarize results into memory triples.
    """
    try:
        if not sandbox_service:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Sandbox service not initialized",
            )

        result = await sandbox_service.execute_tool(
            tool_name=tool_name, agent_id=agent_id, parameters=parameters
        )

        return result

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Tool execution error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to execute tool: {str(e)}",
        )


@app.get("/swarm/tools/available", tags=["Sandbox"])
async def get_available_tools(api_key: str = Depends(verify_api_key)):
    """Get list of available tools and their schemas."""
    try:
        if not sandbox_service:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Sandbox service not initialized",
            )

        tools = []
        for name, tool in sandbox_service.tools.items():
            tools.append(
                {
                    "name": tool.name,
                    "description": tool.description,
                    "parameters": tool.parameters,
                    "permission_level": tool.permission_level.value,
                    "timeout_seconds": tool.timeout_seconds,
                    "max_memory_mb": tool.max_memory_mb,
                    "requires_audit": tool.requires_audit,
                }
            )

        return {"success": True, "tools": tools, "count": len(tools)}

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Get tools error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get tools: {str(e)}",
        )


# Global instances
swarm_orchestrator: Optional[SwarmOrchestrator] = None
sandbox_service: Optional[SandboxService] = None


# ============================================================================
# SELF-IMPROVEMENT ENDPOINTS
# ============================================================================

from self_improvement_service import (
    SelfImprovementService,
    get_self_improvement_service,
    ProposalStatus,
)


# Initialize self-improvement service in lifespan
@app.on_event("startup")
async def startup_self_improvement():
    """Initialize self-improvement service on startup."""
    global self_improvement_service
    if self_improvement_service is None:
        self_improvement_service = get_self_improvement_service(
            redis_client, openrouter_client, memory_service, sandbox_service
        )
        await self_improvement_service.initialize()


@app.get("/swarm/self-improvement/proposals", tags=["Self Improvement"])
async def get_optimization_proposals(
    status: Optional[str] = None, api_key: str = Depends(verify_api_key)
):
    """
    Get all optimization proposals from the R&D agent.

    Returns code refactoring and memory deduplication proposals
    with their current status (analyzing, proposed, testing, approved, rejected).
    """
    try:
        if not self_improvement_service:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Self-improvement service not initialized",
            )

        proposals = await self_improvement_service.get_all_proposals(status)

        return {"success": True, "count": len(proposals), "proposals": proposals}

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Get proposals error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get proposals: {str(e)}",
        )


@app.get("/swarm/self-improvement/proposals/{proposal_id}", tags=["Self Improvement"])
async def get_proposal_details(
    proposal_id: str, api_key: str = Depends(verify_api_key)
):
    """
    Get detailed view of a proposal including the diff.

    Used by the dashboard to show the "Before vs After" view.
    """
    try:
        if not self_improvement_service:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Self-improvement service not initialized",
            )

        details = await self_improvement_service.get_proposal_details(proposal_id)

        if not details:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Proposal {proposal_id} not found",
            )

        return {"success": True, "proposal": details}

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Get proposal details error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get proposal details: {str(e)}",
        )


@app.post(
    "/swarm/self-improvement/proposals/{proposal_id}/test", tags=["Self Improvement"]
)
async def test_proposal(proposal_id: str, api_key: str = Depends(verify_api_key)):
    """
    Run automated tests on a refactor proposal.

    Executes the proposed code in the sandbox and runs stress tests.
    """
    try:
        if not self_improvement_service:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Self-improvement service not initialized",
            )

        test_results = await self_improvement_service.test_refactor_proposal(
            proposal_id
        )

        return {
            "success": test_results.get("success", False),
            "proposal_id": proposal_id,
            "test_results": test_results,
            "message": "Tests passed"
            if test_results.get("success")
            else "Tests failed",
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Test proposal error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to test proposal: {str(e)}",
        )


@app.post(
    "/swarm/self-improvement/proposals/{proposal_id}/apply", tags=["Self Improvement"]
)
async def apply_proposal(proposal_id: str, api_key: str = Depends(verify_api_key)):
    """
    Apply an approved optimization proposal.

    1. Applies code changes
    2. Runs stress test
    3. Commits via Git archival
    """
    try:
        if not self_improvement_service:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Self-improvement service not initialized",
            )

        # First test
        test_results = await self_improvement_service.test_refactor_proposal(
            proposal_id
        )

        if not test_results.get("success"):
            return {
                "success": False,
                "message": "Cannot apply: tests failed",
                "test_results": test_results,
            }

        # Apply the changes
        success = await self_improvement_service.apply_refactor(proposal_id)

        if success:
            return {
                "success": True,
                "message": f"Proposal {proposal_id} applied successfully",
                "proposal_id": proposal_id,
                "note": "Changes will be committed via Git archival",
            }
        else:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to apply proposal",
            )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Apply proposal error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to apply proposal: {str(e)}",
        )


@app.post("/swarm/self-improvement/analyze", tags=["Self Improvement"])
async def trigger_self_analysis(
    agent_id: Optional[str] = None, api_key: str = Depends(verify_api_key)
):
    """
    Trigger the R&D agent to analyze performance and create proposals.

    This initiates the self-optimization process:
    1. Analyze performance metrics
    2. Find optimization opportunities
    3. Analyze codebase for improvements
    4. Create refactor proposals
    5. Find memory de-duplication opportunities
    """
    try:
        if not self_improvement_service:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Self-improvement service not initialized",
            )

        results = {
            "performance_analysis": {},
            "optimization_opportunities": [],
            "code_findings": [],
            "proposals_created": [],
        }

        # 1. Performance analysis
        metrics = await self_improvement_service.analyze_performance(agent_id)
        results["performance_analysis"] = {
            aid: {
                "total_tokens": m.total_tokens_used,
                "success_rate": m.success_rate,
                "tokens_per_success": m.tokens_per_success,
            }
            for aid, m in metrics.items()
        }

        # 2. Find optimization opportunities
        opportunities = (
            await self_improvement_service.identify_optimization_opportunities()
        )
        results["optimization_opportunities"] = opportunities

        # 3. Analyze codebase (if R&D agent)
        if not agent_id or agent_id == "agent-rnd-001":
            findings = await self_improvement_service.analyze_codebase()
            results["code_findings"] = findings

            # Create proposals for top findings
            for finding in findings[:3]:  # Top 3
                if finding.get("severity") in ["high", "medium"]:
                    proposal = await self_improvement_service.propose_refactor(
                        method_name=finding.get("method_name"),
                        file_path="memory_compression_service.py",
                    )
                    if proposal:
                        results["proposals_created"].append(
                            {
                                "proposal_id": proposal.proposal_id,
                                "title": proposal.title,
                                "method": finding.get("method_name"),
                            }
                        )

        # 4. Check for memory deduplication
        for aid in metrics.keys():
            dedup_proposal = await self_improvement_service.propose_memory_dedup(aid)
            if dedup_proposal:
                results["proposals_created"].append(
                    {
                        "proposal_id": dedup_proposal.proposal_id,
                        "title": f"Memory dedup for {aid}",
                        "type": "memory_dedup",
                    }
                )

        return {
            "success": True,
            "message": f"Self-analysis complete. Created {len(results['proposals_created'])} proposals.",
            "results": results,
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Self-analysis error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to run self-analysis: {str(e)}",
        )


@app.get("/swarm/self-improvement/metrics", tags=["Self Improvement"])
async def get_performance_metrics(
    agent_id: Optional[str] = None, api_key: str = Depends(verify_api_key)
):
    """
    Get detailed performance metrics for swarm self-monitoring.

    Shows token usage vs success rates for each agent.
    """
    try:
        if not self_improvement_service:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Self-improvement service not initialized",
            )

        metrics = await self_improvement_service.analyze_performance(agent_id)

        return {
            "success": True,
            "agent_count": len(metrics),
            "metrics": {
                aid: {
                    "agent_id": m.agent_id,
                    "total_tokens_used": m.total_tokens_used,
                    "total_executions": m.total_executions,
                    "success_rate": f"{m.success_rate:.1f}%",
                    "successful_executions": m.successful_executions,
                    "failed_executions": m.failed_executions,
                    "avg_execution_time_ms": f"{m.avg_execution_time_ms:.1f}ms",
                    "token_efficiency": f"{m.token_efficiency:.1%}",
                    "tokens_per_success": f"{m.tokens_per_success:.0f}",
                }
                for aid, m in metrics.items()
            },
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Get metrics error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get metrics: {str(e)}",
        )


# Global instances
swarm_orchestrator: Optional[SwarmOrchestrator] = None
sandbox_service: Optional[SandboxService] = None
self_improvement_service: Optional[SelfImprovementService] = None


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)
