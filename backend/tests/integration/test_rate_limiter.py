import hashlib
from uuid import uuid4

import pytest
from fastapi import HTTPException
from redis.exceptions import RedisError

from backend.app.core.rate_limiter import enforce_rate_limit
from backend.app.core.redis_client import get_redis_client


@pytest.fixture
def rate_limit_key():
    identifier = f"integration-test:{uuid4().hex}"

    digest = hashlib.sha256(identifier.encode("utf-8")).hexdigest()

    key = f"smartlib:rate-limit:{digest}"

    redis = get_redis_client()

    try:
        yield identifier, key, redis
    finally:
        redis.delete(key)


def test_request_within_limit(rate_limit_key):
    identifier, _, _ = rate_limit_key

    enforce_rate_limit(
        identifier,
        limit=3,
        window_seconds=60,
    )


def test_rate_limit_exceeded(rate_limit_key):
    identifier, _, _ = rate_limit_key

    for _ in range(3):
        enforce_rate_limit(
            identifier,
            limit=3,
            window_seconds=60,
        )

    with pytest.raises(HTTPException) as error:
        enforce_rate_limit(
            identifier,
            limit=3,
            window_seconds=60,
        )

    assert error.value.status_code == 429


def test_rate_limit_expiration(rate_limit_key):
    identifier, key, redis = rate_limit_key

    enforce_rate_limit(
        identifier,
        limit=5,
        window_seconds=60,
    )

    ttl = redis.ttl(key)

    assert 0 < ttl <= 60


def test_rate_limit_retry_header(rate_limit_key):
    identifier, _, _ = rate_limit_key

    enforce_rate_limit(
        identifier,
        limit=1,
        window_seconds=60,
    )

    with pytest.raises(HTTPException) as error:
        enforce_rate_limit(
            identifier,
            limit=1,
            window_seconds=60,
        )

    assert "Retry-After" in error.value.headers

    assert int(error.value.headers["Retry-After"]) > 0


def test_rate_limit_counter(rate_limit_key):
    identifier, key, redis = rate_limit_key

    for _ in range(3):
        enforce_rate_limit(
            identifier,
            limit=5,
            window_seconds=60,
        )

    assert int(redis.get(key)) == 3


def test_redis_unavailable(monkeypatch):
    def unavailable():
        raise RedisError("Simulated connection failure")

    monkeypatch.setattr(
        "backend.app.core.rate_limiter.get_redis_client",
        unavailable,
    )

    with pytest.raises(HTTPException) as error:
        enforce_rate_limit("unavailable-test")

    assert error.value.status_code == 503
