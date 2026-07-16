"""Tests for Redis connection-string normalization.

Ensures the Azure Cache for Redis StackExchange connection-string format is
converted to a redis-py URL so the app actually connects to the managed cache
instead of silently falling back to its in-memory backend.
"""

from __future__ import annotations

from korenet_infrastructure.services.redis_url import normalize_redis_url


def test_azure_stackexchange_ssl_becomes_rediss_url():
    raw = (
        "korenet-redis.redis.cache.windows.net:6380,"
        "password=AbC123==,ssl=True,abortConnect=False"
    )
    assert normalize_redis_url(raw) == (
        "rediss://:AbC123%3D%3D@korenet-redis.redis.cache.windows.net:6380/0"
    )


def test_non_ssl_becomes_redis_url():
    assert normalize_redis_url("h:6379,password=p,ssl=False") == "redis://:p@h:6379/0"


def test_host_without_port_defaults_to_6380_when_ssl():
    assert normalize_redis_url("h,password=p,ssl=True") == "rediss://:p@h:6380/0"


def test_existing_url_is_returned_unchanged():
    for url in (
        "rediss://:key@host:6380/0",
        "redis://host:6379/0",
        "unix:///tmp/redis.sock",
    ):
        assert normalize_redis_url(url) == url


def test_empty_and_none_return_empty_string():
    assert normalize_redis_url("") == ""
    assert normalize_redis_url(None) == ""


def test_bare_hostname_without_options_is_left_unchanged():
    # Not a recognizable StackExchange string -> returned as-is so it fails
    # loudly rather than being mis-parsed.
    assert normalize_redis_url("justahostname") == "justahostname"


def test_password_special_characters_are_url_encoded():
    out = normalize_redis_url("host:6380,password=a/b+c=,ssl=True")
    assert out == "rediss://:a%2Fb%2Bc%3D@host:6380/0"
