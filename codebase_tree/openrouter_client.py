"""
OpenRouter Client for FastAPI Bridge Service
Handles LLM calls with FAST (Mistral) and DEEP (DeepSeek) models
"""

import os
from typing import Optional, Dict, Any, Literal
from pydantic import BaseModel, Field
from enum import Enum
import httpx
import logging

logger = logging.getLogger(__name__)


class Tier(str, Enum):
    """Model tier selection."""

    FAST = "FAST"  # Quick responses, high throughput
    DEEP = "DEEP"  # Complex reasoning and analysis
    CODER = "CODER"  # Code generation and review
    ARCHITECT = "ARCHITECT"  # System design and planning (1M context)


# OpenRouter Free Tier Models (2026) - Best Available
OPENROUTER_MODELS = {
    Tier.FAST: "google/gemini-2.0-flash-exp:free",  # 1M context, fast responses
    Tier.DEEP: "meta-llama/llama-3.3-70b-instruct:free",  # GPT-4 level reasoning
    Tier.CODER: "mistralai/devstral-2512:free",  # Specialized for coding
    Tier.ARCHITECT: "google/gemini-2.5-pro-exp-03-25:free",  # 1M context for planning
}

# Fallback models if free tier unavailable
FALLBACK_MODELS = {
    Tier.FAST: "google/gemini-2.0-flash-exp:free",
    Tier.DEEP: "meta-llama/llama-3.3-70b-instruct:free",
    Tier.CODER: "qwen/qwen3-coder-480b-instruct:free",
    Tier.ARCHITECT: "meta-llama/llama-3.3-70b-instruct:free",
}


class ChatRequest(BaseModel):
    """Request model for chat completion."""

    message: str = Field(..., description="User message content")
    tier: Tier = Field(default=Tier.FAST, description="Model tier (FAST or DEEP)")
    system_prompt: Optional[str] = Field(None, description="System prompt/instructions")
    max_tokens: Optional[int] = Field(1024, ge=1, le=8192)
    temperature: Optional[float] = Field(0.7, ge=0, le=2)
    top_p: Optional[float] = Field(1.0, ge=0, le=1)

    class Config:
        json_schema_extra = {
            "example": {
                "message": "What is the capital of France?",
                "tier": "FAST",
                "system_prompt": "You are a helpful assistant.",
                "max_tokens": 512,
                "temperature": 0.7,
                "top_p": 1.0,
            }
        }


class ChatResponse(BaseModel):
    """Response model for chat completion."""

    content: str
    model: str
    tier: Tier
    tokens_used: int
    prompt_tokens: int
    completion_tokens: int
    usage_stats: Dict[str, Any]
    finish_reason: Optional[str] = None


class UsageTracker:
    """Tracks token usage and savings across sessions."""

    def __init__(self, redis_client=None):
        self.redis = redis_client
        self.session_stats: Dict[str, Dict[str, Any]] = {}

    def record_usage(
        self, session_id: str, tokens_used: int, tokens_saved: int, tier: Tier
    ):
        """Record usage for a session."""
        if session_id not in self.session_stats:
            self.session_stats[session_id] = {
                "total_tokens_used": 0,
                "total_tokens_saved": 0,
                "calls": 0,
                "fast_calls": 0,
                "deep_calls": 0,
                "coder_calls": 0,
                "architect_calls": 0,
            }

        stats = self.session_stats[session_id]
        stats["total_tokens_used"] += tokens_used
        stats["total_tokens_saved"] += tokens_saved
        stats["calls"] += 1

        if tier == Tier.FAST:
            stats["fast_calls"] += 1
        elif tier == Tier.DEEP:
            stats["deep_calls"] += 1
        elif tier == Tier.CODER:
            stats["coder_calls"] += 1
        elif tier == Tier.ARCHITECT:
            stats["architect_calls"] += 1

        logger.info(
            f"📊 Session {session_id}: "
            f"Used={tokens_used}, Saved={tokens_saved}, "
            f"Tier={tier.value}"
        )

    def get_session_stats(self, session_id: str) -> Optional[Dict[str, Any]]:
        """Get stats for a specific session."""
        return self.session_stats.get(session_id)

    def get_all_stats(self) -> Dict[str, Dict[str, Any]]:
        """Get all session stats."""
        return self.session_stats.copy()


class OpenRouterClient:
    """
    OpenRouter API client with support for FAST and DEEP tiers.

    Implements OpenAI-compatible API with OpenRouter-specific headers.
    """

    def __init__(
        self,
        api_key: Optional[str] = None,
        http_referer: Optional[str] = None,
        x_title: Optional[str] = None,
        base_url: str = "https://openrouter.ai/api/v1",
        timeout: float = 60.0,
    ):
        self.api_key = api_key or os.getenv("OPENROUTER_API_KEY")
        self.base_url = base_url
        self.timeout = timeout

        # OpenRouter required headers
        self.headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

        # Optional but recommended headers
        if http_referer:
            self.headers["HTTP-Referer"] = http_referer
        if x_title:
            self.headers["X-Title"] = x_title

        self.usage_tracker = UsageTracker()

        # Model configuration
        self.models = OPENROUTER_MODELS.copy()

    def set_model(self, tier: Tier, model_id: str):
        """Override default model for a tier."""
        self.models[tier] = model_id
        logger.info(f"🔄 Set {tier.value} model to {model_id}")

    async def chat(self, request: ChatRequest) -> ChatResponse:
        """
        Send chat completion request to OpenRouter.

        Args:
            request: ChatRequest with message, tier, and parameters

        Returns:
            ChatResponse with content and usage stats

        Raises:
            Exception: If API call fails
        """
        model = self.models[request.tier]

        # Build messages
        messages = []
        if request.system_prompt:
            messages.append({"role": "system", "content": request.system_prompt})

        messages.append({"role": "user", "content": request.message})

        payload = {
            "model": model,
            "messages": messages,
            "max_tokens": request.max_tokens,
            "temperature": request.temperature,
            "top_p": request.top_p,
        }

        logger.info(f"🚀 Calling OpenRouter: {model} [{request.tier.value}]")

        async with httpx.AsyncClient(timeout=self.timeout) as client:
            try:
                response = await client.post(
                    f"{self.base_url}/chat/completions",
                    headers=self.headers,
                    json=payload,
                )

                response.raise_for_status()
                data = response.json()

                # Extract response content
                if "choices" not in data or len(data["choices"]) == 0:
                    raise ValueError("No completion choices in response")

                choice = data["choices"][0]
                content = choice["message"]["content"]
                finish_reason = choice.get("finish_reason")

                # Extract usage stats
                usage = data.get("usage", {})
                prompt_tokens = usage.get("prompt_tokens", 0)
                completion_tokens = usage.get("completion_tokens", 0)
                total_tokens = usage.get(
                    "total_tokens", prompt_tokens + completion_tokens
                )

                # Log usage
                logger.info(
                    f"✅ OpenRouter response: "
                    f"Tokens={total_tokens}, "
                    f"Finish={finish_reason}"
                )

                return ChatResponse(
                    content=content,
                    model=model,
                    tier=request.tier,
                    tokens_used=total_tokens,
                    prompt_tokens=prompt_tokens,
                    completion_tokens=completion_tokens,
                    usage_stats=usage,
                    finish_reason=finish_reason,
                )

            except httpx.HTTPStatusError as e:
                logger.error(
                    f"❌ OpenRouter HTTP error: {e.response.status_code} - {e.response.text}"
                )

                # Handle specific error cases
                if e.response.status_code == 401:
                    raise Exception("Invalid OpenRouter API key")
                elif e.response.status_code == 402:
                    raise Exception(
                        "OpenRouter quota exceeded or free tier limit reached"
                    )
                elif e.response.status_code == 429:
                    raise Exception("Rate limit exceeded")
                else:
                    raise Exception(f"OpenRouter API error: {e.response.status_code}")

            except httpx.RequestError as e:
                logger.error(f"❌ OpenRouter request error: {e}")
                raise Exception(f"Failed to connect to OpenRouter: {str(e)}")

            except Exception as e:
                logger.error(f"❌ Unexpected error: {e}")
                raise

    async def check_model_availability(self, tier: Tier) -> bool:
        """Check if a model is available on OpenRouter."""
        model = self.models[tier]

        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.get(
                    f"{self.base_url}/models",
                    headers={"Authorization": f"Bearer {self.api_key}"},
                )
                response.raise_for_status()
                data = response.json()

                available_models = [m["id"] for m in data.get("data", [])]
                return model in available_models

        except Exception as e:
            logger.warning(f"⚠️  Could not check model availability: {e}")
            return True  # Assume available if check fails

    def get_available_models(self) -> Dict[Tier, str]:
        """Get currently configured models for each tier."""
        return self.models.copy()

    def estimate_cost(
        self, prompt_tokens: int, completion_tokens: int, tier: Tier
    ) -> float:
        """
        Estimate cost for a request (for non-free tiers).

        Note: Free tier models return 0 cost.
        """
        # These are placeholder rates - update with actual OpenRouter pricing
        rates = {
            Tier.FAST: 0.0,  # Free tier
            Tier.DEEP: 0.0,  # Free tier
        }

        # If using paid models, calculate cost
        if ":free" not in self.models[tier]:
            # Example rates (check openrouter.ai for actual pricing)
            if "mistral" in self.models[tier]:
                rates[tier] = (prompt_tokens * 0.000001) + (
                    completion_tokens * 0.000003
                )
            elif "deepseek" in self.models[tier]:
                rates[tier] = (prompt_tokens * 0.000001) + (
                    completion_tokens * 0.000002
                )

        return rates[tier]


# Simple test function
async def test_openrouter():
    """Test OpenRouter client."""
    import asyncio

    client = OpenRouterClient(
        api_key=os.getenv("OPENROUTER_API_KEY"),
        http_referer="http://localhost:8000",
        x_title="OpenClaw Memory Bridge Test",
    )

    # Test FAST tier
    request = ChatRequest(
        message="Say 'OpenRouter is working' and nothing else.",
        tier=Tier.FAST,
        max_tokens=50,
        system_prompt=None,
        temperature=0.7,
        top_p=1.0,
    )

    try:
        response = await client.chat(request)
        print(f"✅ FAST tier: {response.content}")
        print(f"   Model: {response.model}")
        print(f"   Tokens: {response.tokens_used}")
    except Exception as e:
        print(f"❌ FAST tier failed: {e}")

    # Test DEEP tier
    request.tier = Tier.DEEP
    try:
        response = await client.chat(request)
        print(f"✅ DEEP tier: {response.content}")
        print(f"   Model: {response.model}")
        print(f"   Tokens: {response.tokens_used}")
    except Exception as e:
        print(f"❌ DEEP tier failed: {e}")


if __name__ == "__main__":
    import asyncio

    asyncio.run(test_openrouter())
