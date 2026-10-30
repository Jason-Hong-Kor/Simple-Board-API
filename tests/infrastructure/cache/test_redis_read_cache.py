import pytest

pytestmark = pytest.mark.integration


def test_read_cache_stores_json_with_ttl_and_increments_versions(app, clean_storage) -> None:
    cache = app.state.read_cache

    cache.set_json("sample", {"ok": True}, 30)
    assert cache.get_json("sample") == {"ok": True}
    assert 0 < app.state.redis.ttl("sample") <= 30
    assert cache.increment("sample-version") == 1
    assert cache.increment("sample-version") == 2
    cache.delete("sample")
    assert cache.get_json("sample") is None
