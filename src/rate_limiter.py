#!/usr/bin/env python3
"""
Rate Limiter Middleware - Token Bucket Algorithm with Redis
ArchiTech Deliverable: Phase 2 Integration

Provides rate limiting for OpenRouter API calls with 20 RPM constraint.
Implements token bucket algorithm with Redis backend for distributed tracking.
"""

import time
import redis
from typing import Optional, Dict, Any, Tuple
from functools import wraps
from fastapi import Request, HTTPException
from fastapi.responses import JSONResponse
import logging

logger = logging.getLogger(__name__)


class TokenBucketRateLimiter:
    """
    Token Bucket rate limiter using Redis.

    Each model has its own bucket with:
    - Capacity: 20 tokens (max burst)
    - Refill rate: 1 token every 3 seconds (20 per minute)
    - Redis key: rate_limit:{model_id}:{client_id}
    """

    def __init__(
        self,
        redis_client: redis.Redis,
        default_capacity: int = 20,
        refill_rate: float = 1 / 3,  # 1 token per 3 seconds = 20/minute
        default_window: int = 60,
    ):
        self.redis = redis_client
        self.default_capacity = default_capacity
        self.refill_rate = refill_rate  # tokens per second
        self.default_window = default_window

        # Model-specific configurations
        self.model_configs = {
            "google/gemini-2.5-pro-exp-03-25:free": {
                "capacity": 20,
                "refill_rate": 1 / 3,
                "rpm": 20,
            },
            "meta-llama/llama-3.3-70b-instruct:free": {
                "capacity": 20,
                "refill_rate": 1 / 3,
                "rpm": 20,
            },
            "mistralai/devstral-2512:free": {
                "capacity": 20,
                "refill_rate": 1 / 3,
                "rpm": 20,
            },
            "qwen/qwen3-coder-480b-instruct:free": {
                "capacity": 20,
                "refill_rate": 1 / 3,
                "rpm": 20,
            },
        }

    def get_model_config(self, model_id: str) -> Dict[str, Any]:
        """Get rate limit config for specific model."""
        return self.model_configs.get(
            model_id,
            {
                "capacity": self.default_capacity,
                "refill_rate": self.refill_rate,
                "rpm": 20,
            },
        )

    def is_allowed(
        self, client_id: str, model_id: str, cost: int = 1
    ) -> Tuple[bool, Dict[str, Any]]:
        """
        Check if request is allowed under rate limit.

        Args:
            client_id: Unique client identifier (e.g., agent_id)
            model_id: Model being requested
            cost: Number of tokens to consume (default 1)

        Returns:
            (allowed: bool, metadata: dict)
        """
        config = self.get_model_config(model_id)
        capacity = config["capacity"]
        refill_rate = config["refill_rate"]

        bucket_key = f"rate_limit:{model_id}:{client_id}"

        pipe = self.redis.pipeline()
        current_time = time.time()

        # Get current bucket state
        pipe.hmget(bucket_key, ["tokens", "last_update"])
        result = pipe.execute()

        tokens_str, last_update_str = result[0]

        if tokens_str is None:
            # New bucket, initialize full
            tokens = capacity
            last_update = current_time
        else:
            tokens = float(tokens_str)
            last_update = float(last_update_str)

        # Calculate tokens to add based on time elapsed
        time_elapsed = current_time - last_update
        tokens_to_add = time_elapsed * refill_rate
        tokens = min(capacity, tokens + tokens_to_add)

        # Check if request can be satisfied
        if tokens >= cost:
            tokens -= cost
            allowed = True
            retry_after = 0
        else:
            allowed = False
            # Calculate time until enough tokens available
            tokens_needed = cost - tokens
            retry_after = int(tokens_needed / refill_rate)

        # Update bucket state
        self.redis.hmset(bucket_key, {"tokens": tokens, "last_update": current_time})
        self.redis.expire(bucket_key, 3600)  # 1 hour TTL

        metadata = {
            "allowed": allowed,
            "tokens_remaining": int(tokens),
            "capacity": capacity,
            "retry_after": retry_after,
            "model_id": model_id,
            "rpm_limit": config["rpm"],
            "window": "60s",
        }

        return allowed, metadata

    def get_rate_limit_status(self, client_id: str, model_id: str) -> Dict[str, Any]:
        """Get current rate limit status for client."""
        bucket_key = f"rate_limit:{model_id}:{client_id}"

        data = self.redis.hmget(bucket_key, ["tokens", "last_update"])
        config = self.get_model_config(model_id)

        if data[0] is None:
            return {
                "client_id": client_id,
                "model_id": model_id,
                "tokens_remaining": config["capacity"],
                "capacity": config["capacity"],
                "rpm_limit": config["rpm"],
                "status": "ready",
            }

        tokens = float(data[0])
        return {
            "client_id": client_id,
            "model_id": model_id,
            "tokens_remaining": int(tokens),
            "capacity": config["capacity"],
            "rpm_limit": config["rpm"],
            "status": "active" if tokens > 0 else "limited",
        }


class RateLimitMiddleware:
    """
    FastAPI middleware for rate limiting.

    Usage:
        app.add_middleware(RateLimitMiddleware, redis_client=redis_client)
    """

    def __init__(self, app, redis_client: redis.Redis):
        self.app = app
        self.limiter = TokenBucketRateLimiter(redis_client)

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        request = Request(scope, receive)

        # Skip rate limiting for health checks
        if request.url.path in ["/health", "/docs", "/openapi.json"]:
            await self.app(scope, receive, send)
            return

        # Get client identifier
        client_id = self._get_client_id(request)

        # Determine model from request (default to most restrictive)
        model_id = self._get_model_from_request(request)

        # Check rate limit
        allowed, metadata = self.limiter.is_allowed(client_id, model_id)

        if not allowed:
            # Return 429 Too Many Requests
            response = JSONResponse(
                status_code=429,
                content={
                    "error": "Rate limit exceeded",
                    "message": f"20 RPM limit reached for {model_id}. Please wait {metadata['retry_after']}s.",
                    "retry_after": metadata["retry_after"],
                    "rate_limit": metadata,
                },
                headers={"Retry-After": str(metadata["retry_after"])},
            )
            await response(scope, receive, send)
            return

        # Add rate limit headers to response
        async def send_with_headers(message):
            if message["type"] == "http.response.start":
                headers = message.get("headers", [])
                headers.append(
                    (
                        b"X-RateLimit-Remaining",
                        str(metadata["tokens_remaining"]).encode(),
                    )
                )
                headers.append(
                    (b"X-RateLimit-Limit", str(metadata["capacity"]).encode())
                )
                message["headers"] = headers
            await send(message)

        await self.app(scope, receive, send_with_headers)

    def _get_client_id(self, request: Request) -> str:
        """Extract client identifier from request."""
        # Try API key first
        auth = request.headers.get("Authorization", "")
        if auth.startswith("Bearer "):
            return auth[7:15]  # First 8 chars of token

        # Fall back to IP + User-Agent hash
        ip = request.client.host if request.client else "unknown"
        ua = request.headers.get("User-Agent", "unknown")
        return f"{ip}:{hash(ua) % 10000}"

    def _get_model_from_request(self, request: Request) -> str:
        """Determine target model from request path/body."""
        # Default to most common model
        default_model = "google/gemini-2.5-pro-exp-03-25:free"

        # Could parse body to get actual model, but for now use default
        # In production, inspect request body or headers
        return default_model


def rate_limit_decorator(
    redis_client: redis.Redis, model_id: Optional[str] = None, cost: int = 1
):
    """
    Decorator for rate limiting specific functions.

    Usage:
        @rate_limit_decorator(redis_client, model_id="mistralai/devstral-2512:free")
        async def my_function():
            pass
    """
    limiter = TokenBucketRateLimiter(redis_client)

    def decorator(func):
        @wraps(func)
        async def wrapper(*args, **kwargs):
            # Determine client_id and model
            client_id = kwargs.get("agent_id", "default")
            target_model = model_id or kwargs.get("model_id", "default")

            allowed, metadata = limiter.is_allowed(client_id, target_model, cost)

            if not allowed:
                raise HTTPException(
                    status_code=429,
                    detail={
                        "error": "Rate limit exceeded",
                        "retry_after": metadata["retry_after"],
                        "model": target_model,
                    },
                )

            # Add rate limit info to kwargs
            kwargs["rate_limit_metadata"] = metadata
            return await func(*args, **kwargs)

        return wrapper

    return decorator


# Standalone rate limit check for manual use
def check_rate_limit(
    redis_client: redis.Redis, client_id: str, model_id: str = "default"
) -> Dict[str, Any]:
    """
    Quick rate limit check.

    Returns status without consuming token.
    """
    limiter = TokenBucketRateLimiter(redis_client)
    return limiter.get_rate_limit_status(client_id, model_id)


if __name__ == "__main__":
    # Test the rate limiter
    import redis as redis_lib

    redis_client = redis_lib.Redis(host="localhost", port=6379, db=0)
    limiter = TokenBucketRateLimiter(redis_client)

    # Simulate 25 requests (should allow 20, reject 5)
    client_id = "test-client"
    model_id = "google/gemini-2.5-pro-exp-03-25:free"

    print("Testing Token Bucket Rate Limiter (20 RPM)...")
    print("=" * 60)

    for i in range(25):
        allowed, metadata = limiter.is_allowed(client_id, model_id)
        status = "✅ ALLOWED" if allowed else "❌ REJECTED"
        print(
            f"Request {i + 1:2d}: {status} | Tokens: {metadata['tokens_remaining']:2d} | "
            f"Retry: {metadata['retry_after']}s"
        )
        time.sleep(0.1)  # 100ms between requests

    print("=" * 60)
    print("Test complete!")
