"""Redis clients.

- Async client (redis.asyncio) for request/response paths: caching, health.
- Sync client + RQ queue for background jobs (RQ requires a sync connection).
"""

from functools import lru_cache

import redis
import redis.asyncio as aioredis
from rq import Queue

from app.core.config import settings

REPORTS_QUEUE = "reports"


@lru_cache
def get_async_redis() -> aioredis.Redis:
    return aioredis.from_url(settings.redis_url, decode_responses=True)


@lru_cache
def get_sync_redis() -> redis.Redis:
    return redis.from_url(settings.redis_url)


def get_reports_queue() -> Queue:
    return Queue(REPORTS_QUEUE, connection=get_sync_redis())
