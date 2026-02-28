"""Shared FastAPI dependencies."""

from typing import Optional
import redis.asyncio as redis
from app.config import settings

# Global Redis client
redis_client: Optional[redis.Redis] = None


async def init_redis():
    """Initialize Redis connection."""
    global redis_client
    try:
        redis_client = redis.from_url(
            settings.REDIS_URL,
            encoding="utf-8",
            decode_responses=True,
        )
        await redis_client.ping()
        print("✅ Redis connected")
    except Exception as e:
        print(f"⚠️  Redis connection failed: {e}. Running without cache.")
        redis_client = None


async def get_redis() -> Optional[redis.Redis]:
    """FastAPI dependency for Redis client."""
    return redis_client
