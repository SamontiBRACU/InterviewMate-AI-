import pytest
from redis import RedisError

from app.core import rate_limit
from app.core.errors import AppError


class FakeRedis:
    def __init__(self):
        self.counts, self.key = {}, None

    def pipeline(self):
        return self

    def set(self, key, *_, **__):
        self.key = key

    def incr(self, key):
        self.counts[key] = self.counts.get(key, 0) + 1

    def ttl(self, _):
        pass

    def execute(self):
        return True, self.counts[self.key], 60


def test_blocks_after_limit(monkeypatch):
    fake = FakeRedis()
    monkeypatch.setattr(rate_limit, "get_redis", lambda: fake)
    for _ in range(2):
        rate_limit.hit("s", "a", 2, 60)
    with pytest.raises(AppError) as error:
        rate_limit.hit("s", "a", 2, 60)
    assert error.value.status == 429 and error.value.headers == {"Retry-After": "60"}


def test_refuses_when_redis_is_down(monkeypatch):
    def down():
        raise RedisError("down")

    monkeypatch.setattr(rate_limit, "get_redis", down)
    with pytest.raises(AppError) as error:
        rate_limit.hit("s", "a", 2, 60)
    assert error.value.status == 503
