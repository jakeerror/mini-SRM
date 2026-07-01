"""Rate limiting via slowapi, backed by Redis (SPEC §7.3).

Disabled in tests (settings.rate_limit_enabled=false) so the shared in-process
counters don't bleed across cases.
"""

from fastapi import Request
from slowapi import Limiter
from slowapi.util import get_remote_address

from app.core.config import settings
from app.core.security import JWTError, decode_access_token


def user_or_ip_key(request: Request) -> str:
    """Key reports limit per authenticated user; fall back to client IP."""
    auth = request.headers.get("Authorization", "")
    if auth.startswith("Bearer "):
        try:
            sub = decode_access_token(auth[7:]).get("sub")
            if sub:
                return f"user:{sub}"
        except JWTError:
            pass
    return get_remote_address(request)


limiter = Limiter(
    key_func=get_remote_address,
    storage_uri=settings.redis_url,
    enabled=settings.rate_limit_enabled,
)
