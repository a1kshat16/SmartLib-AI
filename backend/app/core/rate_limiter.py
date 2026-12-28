import hashlib

from fastapi import HTTPException
from redis.exceptions import RedisError

from backend.app.core.exceptions import RateLimitError
from backend.app.core.redis_client import get_redis_client

RATE_LIMIT_SCRIPT = """
local count = redis.call('INCR', KEYS[1])

if count == 1 then
    redis.call('EXPIRE', KEYS[1], ARGV[1])
end

return {count, redis.call('TTL', KEYS[1])}
"""


def enforce_rate_limit(
    identifier: str,
    limit: int = 10,
    window_seconds: int = 60,
) -> None:
    digest = hashlib.sha256(identifier.encode("utf-8")).hexdigest()

    key = f"smartlib:rate-limit:{digest}"

    try:
        redis = get_redis_client()

        count, ttl = redis.eval(
            RATE_LIMIT_SCRIPT,
            1,
            key,
            window_seconds,
        )

    except RedisError as exc:
        raise HTTPException(
            status_code=503,
            detail="Authentication temporarily unavailable",
        ) from exc

    if count > limit:
        raise RateLimitError(retry_after=max(ttl, 1))
