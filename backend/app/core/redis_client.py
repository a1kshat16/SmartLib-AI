from functools import lru_cache

from redis import Redis
from redis.exceptions import RedisError

from backend.app.core.config import settings


@lru_cache
def get_redis_client() -> Redis:
    return Redis.from_url(
        settings.REDIS_URL,
        decode_responses=True,
        socket_connect_timeout=5,
        socket_timeout=5,
    )


def check_redis_connection() -> bool:
    try:
        return bool(get_redis_client().ping())

    except RedisError:
        return False
