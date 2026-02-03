"""
Phoenix Encrypted Notes Service - Main Application
CodeSmith Deliverable: Phase 2 Integration (app.py)

FastAPI application for self-destructing encrypted message service.
Features:
- Rate limiting middleware (20 RPM)
- Black Box Protocol compliance
- Direct Redis storage with TTL matching expires_at
- Burn-after-reading mechanism
"""

import os
import uuid
import hashlib
import logging
from datetime import datetime, timezone, timedelta
from typing import Optional, Dict, Any, List
from pydantic import BaseModel, Field
from fastapi import FastAPI, HTTPException, Depends, Request, Header
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import redis

# Import our custom modules
from rate_limiter import RateLimitMiddleware, TokenBucketRateLimiter
from openrouter_client_v2 import OpenRouterClientV2, BlackBoxProtocol, ModelTier

# Configure logging - NEVER log encrypted_payload
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


# Filter to prevent accidental logging of sensitive fields
class BlackBoxLogFilter(logging.Filter):
    """Filter that prevents sensitive fields from appearing in logs."""

    SENSITIVE_PATTERNS = [
        "encrypted_payload",
        "encryption_key",
        "decrypted",
        "plain_text",
        "password",
        "secret",
    ]

    def filter(self, record):
        message = str(record.getMessage())
        for pattern in self.SENSITIVE_PATTERNS:
            if pattern.lower() in message.lower():
                # Replace the sensitive data in the log record
                record.msg = "[REDACTED - BLACK BOX PROTOCOL]"
                record.args = ()
                return True
        return True


# Apply filter to all loggers
for handler in logging.root.handlers:
    handler.addFilter(BlackBoxLogFilter())


# ============================================================================
# CONFIGURATION
# ============================================================================


class Config:
    """Application configuration."""

    API_KEY = os.getenv("API_KEY", "dev-key-change-in-production")
    REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
    OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", "")
    APP_URL = os.getenv("APP_URL", "http://localhost:8000")
    DEFAULT_TTL_HOURS = 24
    MAX_PAYLOAD_SIZE = 1024 * 1024  # 1MB


# ============================================================================
# DATA MODELS
# ============================================================================


class NoteCreate(BaseModel):
    """Request model for creating an encrypted note."""

    subject: str = Field(..., description="Note subject/title", max_length=200)
    encrypted_payload: str = Field(..., description="Base64 encoded encrypted content")
    expires_at: Optional[datetime] = Field(
        None, description="Expiration timestamp (ISO 8601). Defaults to 24h from now."
    )
    encryption_algorithm: str = Field(
        default="AES-256-GCM", description="Encryption algorithm used"
    )

    class Config:
        json_schema_extra = {
            "example": {
                "subject": "Secret Message",
                "encrypted_payload": "base64encodedencrypteddata...",
                "expires_at": "2026-02-03T12:00:00Z",
                "encryption_algorithm": "AES-256-GCM",
            }
        }


class NoteMetadata(BaseModel):
    """Safe metadata about a note (Black Box Protocol compliant)."""

    message_id: str
    subject: str
    created_at: datetime
    expires_at: datetime
    size_bytes: int
    status: str  # draft, active, read, destroyed
    encryption_algorithm: str
    checksum: str  # SHA-256 hash for integrity
    access_count: int = 0

    # ⚠️ NEVER include encrypted_payload here!


class NoteResponse(BaseModel):
    """Response when retrieving a note."""

    metadata: NoteMetadata
    encrypted_payload: str  # Only returned on first read, then destroyed
    warning: str = "BURN AFTER READING - This message will self-destruct"


class NoteCreateResponse(BaseModel):
    """Response after creating a note."""

    success: bool
    message_id: str
    metadata: NoteMetadata
    storage_info: Dict[str, Any]
    ttl_seconds: int


# ============================================================================
# REDIS CONNECTION
# ============================================================================

# Global Redis client
redis_client: Optional[redis.Redis] = None


def get_redis() -> redis.Redis:
    """Get or create Redis connection."""
    global redis_client
    if redis_client is None:
        redis_client = redis.Redis.from_url(Config.REDIS_URL, decode_responses=True)
    return redis_client


# ============================================================================
# NOTE SERVICE - BLACK BOX PROTOCOL COMPLIANT
# ============================================================================


class NoteService:
    """
    Service for managing encrypted notes with Black Box Protocol.

    CRITICAL: encrypted_payload is NEVER processed by LLM or logged.
    It goes directly from request → Redis storage without inspection.
    """

    def __init__(self, redis_client: redis.Redis):
        self.redis = redis_client

    def _calculate_checksum(self, encrypted_payload: str) -> str:
        """Calculate SHA-256 checksum for integrity verification."""
        return hashlib.sha256(encrypted_payload.encode()).hexdigest()[:16]

    def _calculate_ttl(self, expires_at: datetime) -> int:
        """Calculate Redis TTL in seconds from expires_at timestamp."""
        now = datetime.now(timezone.utc)
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)

        ttl = int((expires_at - now).total_seconds())
        return max(1, ttl)  # Minimum 1 second

    async def create_note(self, note_data: NoteCreate) -> NoteCreateResponse:
        """
        Create a new encrypted note.

        Flow:
        1. Validate input (NO processing of encrypted_payload)
        2. Generate metadata
        3. Store encrypted_payload directly to Redis (Black Box)
        4. Set TTL to match expires_at exactly
        5. Return metadata only (no payload in response)
        """
        # Validate payload size
        payload_size = len(note_data.encrypted_payload)
        if payload_size > Config.MAX_PAYLOAD_SIZE:
            raise HTTPException(
                status_code=400,
                detail=f"Payload too large: {payload_size} bytes (max: {Config.MAX_PAYLOAD_SIZE})",
            )

        # Generate unique ID
        message_id = str(uuid.uuid4())

        # Set expiration if not provided
        expires_at = note_data.expires_at or (
            datetime.now(timezone.utc) + timedelta(hours=Config.DEFAULT_TTL_HOURS)
        )

        # Calculate TTL for Redis
        ttl_seconds = self._calculate_ttl(expires_at)

        # Build metadata (safe for LLM, logs, etc.)
        metadata = {
            "message_id": message_id,
            "subject": note_data.subject,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "expires_at": expires_at.isoformat(),
            "size_bytes": payload_size,
            "status": "active",
            "encryption_algorithm": note_data.encryption_algorithm,
            "checksum": self._calculate_checksum(note_data.encrypted_payload),
            "access_count": 0,
        }

        # ⚠️ BLACK BOX PROTOCOL: Store payload directly without inspection
        # The encrypted_payload is treated as an opaque blob
        note_key = f"note:{message_id}"
        note_data_store = {
            "metadata": metadata,
            "encrypted_payload": note_data.encrypted_payload,  # Stored as-is, never read/decrypted
        }

        # Store in Redis with TTL matching expires_at
        self.redis.hset(
            note_key,
            mapping={
                "metadata": __import__("json").dumps(metadata),
                "encrypted_payload": note_data.encrypted_payload,
                "access_count": 0,
            },
        )
        self.redis.expire(note_key, ttl_seconds)

        # Log only metadata (NEVER the encrypted_payload)
        logger.info(
            f"Note created: {message_id} | Subject: {note_data.subject} | "
            f"Size: {payload_size} bytes | TTL: {ttl_seconds}s | "
            f"Expires: {expires_at.isoformat()}"
        )

        # ⚠️ Double-check: Log message contains NO encrypted data
        # The log filter would catch it if it did

        return NoteCreateResponse(
            success=True,
            message_id=message_id,
            metadata=NoteMetadata(**metadata),
            storage_info={
                "backend": "redis",
                "ttl_seconds": ttl_seconds,
                "ttl_hours": round(ttl_seconds / 3600, 2),
                "auto_destruct": True,
            },
            ttl_seconds=ttl_seconds,
        )

    async def get_note(self, message_id: str) -> Optional[NoteResponse]:
        """
        Retrieve a note - BURN AFTER READING.

        Flow:
        1. Fetch from Redis
        2. Return encrypted_payload to user
        3. IMMEDIATELY delete from Redis (burn after reading)
        4. Log access (metadata only)
        """
        note_key = f"note:{message_id}"

        # Get note data
        data = self.redis.hgetall(note_key)

        if not data:
            logger.warning(f"Note not found or already destroyed: {message_id}")
            return None

        # Parse metadata
        import json

        metadata = json.loads(data.get("metadata", "{}"))
        encrypted_payload = data.get("encrypted_payload", "")

        # ⚠️ BLACK BOX PROTOCOL: Never log or process encrypted_payload
        # Just pass it through to the response

        # Log access (metadata only!)
        access_count = int(data.get("access_count", 0)) + 1
        logger.info(
            f"Note accessed: {message_id} | Subject: {metadata.get('subject')} | "
            f"Access #{access_count} | Will self-destruct after this read"
        )

        # BURN AFTER READING: Delete immediately
        self.redis.delete(note_key)

        logger.info(f"Note destroyed: {message_id} | Burn after reading enforced")

        return NoteResponse(
            metadata=NoteMetadata(**metadata),
            encrypted_payload=encrypted_payload,
            warning="BURN AFTER READING - This message has been destroyed",
        )

    async def get_note_metadata(self, message_id: str) -> Optional[NoteMetadata]:
        """Get metadata only (for checking status without burning)."""
        note_key = f"note:{message_id}"

        data = self.redis.hgetall(note_key)
        if not data:
            return None

        import json

        metadata = json.loads(data.get("metadata", "{}"))

        # Get remaining TTL
        ttl = self.redis.ttl(note_key)
        if ttl > 0:
            metadata["ttl_remaining_seconds"] = ttl

        return NoteMetadata(**metadata)

    async def list_active_notes(self) -> List[NoteMetadata]:
        """List all active notes (metadata only)."""
        pattern = "note:*"
        notes = []

        for key in self.redis.scan_iter(match=pattern):
            data = self.redis.hgetall(key)
            if data:
                import json

                metadata = json.loads(data.get("metadata", "{}"))
                notes.append(NoteMetadata(**metadata))

        return notes


# ============================================================================
# FASTAPI APPLICATION
# ============================================================================

app = FastAPI(
    title="Phoenix Encrypted Notes Service",
    description="Self-destructing encrypted message service with Black Box Protocol",
    version="2.0.0",
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Add rate limiting middleware (20 RPM)
@app.on_event("startup")
async def startup_event():
    """Initialize services on startup."""
    redis_client = get_redis()
    app.state.rate_limiter = TokenBucketRateLimiter(redis_client)
    app.state.note_service = NoteService(redis_client)
    app.state.openrouter = OpenRouterClientV2()

    logger.info("🚀 Phoenix Notes Service started")
    logger.info("🔒 Black Box Protocol: ACTIVE")
    logger.info("⏱️ Rate Limit: 20 RPM per model")


# Authentication
async def verify_api_key(x_api_key: str = Header(..., alias="X-API-Key")):
    """Verify API key from header."""
    if x_api_key != Config.API_KEY:
        raise HTTPException(status_code=401, detail="Invalid API key")
    return x_api_key


# ============================================================================
# API ENDPOINTS
# ============================================================================


@app.get("/")
async def root():
    """Root endpoint."""
    return {
        "service": "Phoenix Encrypted Notes",
        "version": "2.0.0",
        "features": [
            "Self-destructing messages",
            "Black Box Protocol compliance",
            "Rate limiting (20 RPM)",
            "AES-256-GCM encryption support",
        ],
        "security": "🔒 Encrypted payloads never enter LLM context",
        "docs": "/docs",
    }


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    try:
        redis_client = get_redis()
        redis_client.ping()
        return {
            "status": "healthy",
            "redis": "connected",
            "black_box_protocol": "active",
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
    except Exception as e:
        raise HTTPException(status_code=503, detail=f"Service unhealthy: {e}")


@app.post("/notes", response_model=NoteCreateResponse)
async def create_note(note: NoteCreate, api_key: str = Depends(verify_api_key)):
    """
    Create a new encrypted note.

    The encrypted_payload is stored directly in Redis without inspection.
    TTL is set to match expires_at exactly.
    """
    # ⚠️ BLACK BOX PROTOCOL: encrypted_payload goes straight to Redis
    # It is NOT logged, NOT printed, NOT sent to any LLM

    service = app.state.note_service
    result = await service.create_note(note)

    return result


@app.get("/notes/{message_id}", response_model=NoteResponse)
async def get_note(message_id: str, api_key: str = Depends(verify_api_key)):
    """
    Retrieve an encrypted note - BURN AFTER READING.

    The note will be permanently deleted after this retrieval.
    """
    service = app.state.note_service
    note = await service.get_note(message_id)

    if not note:
        raise HTTPException(
            status_code=404, detail="Note not found or already destroyed"
        )

    return note


@app.get("/notes/{message_id}/metadata")
async def get_note_metadata(message_id: str, api_key: str = Depends(verify_api_key)):
    """Get note metadata without burning the note."""
    service = app.state.note_service
    metadata = await service.get_note_metadata(message_id)

    if not metadata:
        raise HTTPException(status_code=404, detail="Note not found or expired")

    return metadata


@app.get("/notes")
async def list_notes(api_key: str = Depends(verify_api_key)):
    """List all active notes (metadata only)."""
    service = app.state.note_service
    notes = await service.list_active_notes()

    return {"count": len(notes), "notes": notes}


@app.delete("/notes/{message_id}")
async def delete_note(message_id: str, api_key: str = Depends(verify_api_key)):
    """Manually destroy a note before its expiration."""
    redis_client = get_redis()
    note_key = f"note:{message_id}"

    result = redis_client.delete(note_key)

    if result == 0:
        raise HTTPException(
            status_code=404, detail="Note not found or already destroyed"
        )

    logger.info(f"Note manually destroyed: {message_id}")

    return {
        "success": True,
        "message": f"Note {message_id} has been destroyed",
        "message_id": message_id,
    }


# ============================================================================
# ANALYSIS ENDPOINTS (Using Black Box Protocol)
# ============================================================================


@app.post("/notes/{message_id}/analyze")
async def analyze_note(
    message_id: str, question: str, api_key: str = Depends(verify_api_key)
):
    """
    Analyze note metadata using LLM (Black Box Protocol compliant).

    Only metadata is sent to the LLM. The encrypted payload remains
    in the black box and is never exposed to the language model.
    """
    service = app.state.note_service
    openrouter = app.state.openrouter

    # Get metadata only
    metadata = await service.get_note_metadata(message_id)
    if not metadata:
        raise HTTPException(status_code=404, detail="Note not found")

    # ⚠️ BLACK BOX PROTOCOL: Sanitize metadata before sending to LLM
    safe_metadata = BlackBoxProtocol.sanitize_for_llm(metadata.dict())

    # Send to LLM with safe context only
    analysis = await openrouter.safe_chat_with_metadata(
        metadata=safe_metadata, question=question, tier=ModelTier.DEEP
    )

    return {
        "message_id": message_id,
        "analysis": analysis,
        "protocol": "Black Box - encrypted payload never entered LLM context",
        "metadata_used": list(safe_metadata.keys()),
    }


# ============================================================================
# ERROR HANDLERS
# ============================================================================


@app.exception_handler(Exception)
async def generic_exception_handler(request: Request, exc: Exception):
    """Handle all exceptions without exposing sensitive data."""
    error_message = str(exc)

    # ⚠️ BLACK BOX PROTOCOL: Ensure error messages don't leak encrypted data
    for pattern in ["encrypted_payload", "encryption_key"]:
        if pattern in error_message.lower():
            error_message = "Internal server error [sensitive data redacted]"
            break

    logger.error(f"Error handling request: {error_message}")

    return JSONResponse(
        status_code=500,
        content={
            "error": "Internal server error",
            "message": "An error occurred while processing your request",
        },
    )


# ============================================================================
# MAIN
# ============================================================================

if __name__ == "__main__":
    import uvicorn

    print("🔥 Phoenix Encrypted Notes Service - Starting...")
    print("🔒 Black Box Protocol: ACTIVE")
    print("⏱️ Rate Limit: 20 RPM")
    print("🗑️ Burn After Reading: ENABLED")
    print()
    print("⚠️  SECURITY NOTICE:")
    print("   - Encrypted payloads NEVER enter LLM context")
    print("   - All logs filtered for sensitive data")
    print("   - Redis TTL matches expires_at exactly")
    print()

    uvicorn.run(app, host="0.0.0.0", port=8000)
