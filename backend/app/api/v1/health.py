from fastapi import APIRouter, Depends
from redis.exceptions import RedisError
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.redis import get_async_redis
from app.db.session import get_db

router = APIRouter(tags=["service"])


@router.get("/health")
async def health(db: AsyncSession = Depends(get_db)) -> dict[str, str]:
    """Liveness probe covering DB and Redis (SPEC §8)."""
    await db.execute(text("SELECT 1"))
    try:
        await get_async_redis().ping()
        redis_status = "ok"
    except RedisError:
        redis_status = "down"
    overall = "ok" if redis_status == "ok" else "degraded"
    return {"status": overall, "db": "ok", "redis": redis_status}
