import logging
from collections.abc import Callable

from fastapi import HTTPException, Request, status
from redis.exceptions import RedisError

logger = logging.getLogger(__name__)

_INCREMENT_WINDOW = "local count = redis.call('INCR', KEYS[1]); if count == 1 then redis.call('EXPIRE', KEYS[1], ARGV[1]); end; return count"


def auth_rate_limit(scope: str, limit: int, window_seconds: int = 60) -> Callable:
    async def check(request: Request) -> None:
        redis_client = getattr(request.app.state, "rate_limit_redis", None)
        if redis_client is None:
            return
        ip = request.client.host if request.client else "unknown"
        try:
            count = await redis_client.eval(
                _INCREMENT_WINDOW, 1, f"rate-limit:auth:{scope}:{ip}", window_seconds
            )
        except (RedisError, OSError, TimeoutError):
            logger.warning("Auth rate limit unavailable; allowing request", exc_info=True)
            return
        if int(count) > limit:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many requests",
                headers={"Retry-After": str(window_seconds)},
            )

    return check
