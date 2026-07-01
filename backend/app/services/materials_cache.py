"""Redis caching for the materials catalogue (SPEC §7.1).

Read paths try the cache first and fall back to the DB. Any Redis error
degrades gracefully to a direct DB read — the catalogue must stay available
even if Redis is down. Mutations invalidate the whole materials keyspace.
"""

import hashlib
import json
import logging

from redis.exceptions import RedisError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import redis as redis_module
from app.core.config import settings
from app.schemas.material import MaterialRead
from app.services import materials as svc

logger = logging.getLogger(__name__)

_KEY_PREFIX = "materials"
_LIST_PREFIX = f"{_KEY_PREFIX}:list:"
_ITEM_PREFIX = f"{_KEY_PREFIX}:item:"


def _list_key(category: str | None, q: str | None, limit: int, offset: int) -> str:
    raw = json.dumps([category, q, limit, offset], sort_keys=True)
    digest = hashlib.sha1(raw.encode()).hexdigest()  # noqa: S324 - not security-sensitive
    return f"{_LIST_PREFIX}{digest}"


async def list_materials(
    db: AsyncSession,
    *,
    category: str | None = None,
    q: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> list[MaterialRead]:
    key = _list_key(category, q, limit, offset)
    redis = redis_module.get_async_redis()
    try:
        cached = await redis.get(key)
        if cached is not None:
            return [MaterialRead(**m) for m in json.loads(cached)]
    except RedisError as exc:
        logger.warning("materials cache read failed: %s", exc)

    items = await svc.list_(db, category=category, q=q, limit=limit, offset=offset)
    result = [MaterialRead.model_validate(m) for m in items]

    try:
        payload = json.dumps([m.model_dump(mode="json") for m in result])
        await redis.set(key, payload, ex=settings.materials_cache_ttl)
    except RedisError as exc:
        logger.warning("materials cache write failed: %s", exc)
    return result


async def get_material(db: AsyncSession, material_id: int) -> MaterialRead:
    key = f"{_ITEM_PREFIX}{material_id}"
    redis = redis_module.get_async_redis()
    try:
        cached = await redis.get(key)
        if cached is not None:
            return MaterialRead(**json.loads(cached))
    except RedisError as exc:
        logger.warning("materials cache read failed: %s", exc)

    material = await svc.get(db, material_id)
    result = MaterialRead.model_validate(material)
    try:
        await redis.set(key, result.model_dump_json(), ex=settings.materials_cache_ttl)
    except RedisError as exc:
        logger.warning("materials cache write failed: %s", exc)
    return result


async def invalidate() -> None:
    """Drop all materials cache keys. Called after any mutation."""
    redis = redis_module.get_async_redis()
    try:
        keys = [k async for k in redis.scan_iter(match=f"{_KEY_PREFIX}:*")]
        if keys:
            await redis.delete(*keys)
    except RedisError as exc:
        logger.warning("materials cache invalidation failed: %s", exc)
