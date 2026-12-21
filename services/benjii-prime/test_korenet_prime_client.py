"""Tests for the Benjii Prime -> KoreNet Prime Agent OS client (fail-open)."""

from __future__ import annotations

import io
import json
from contextlib import contextmanager

import korenet_prime_client as knp


class _FakeResp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.close()
        return False


@contextmanager
def _patch_urlopen(monkeypatch, payload=None, raise_exc=None):
    def fake(req, timeout=None):
        if raise_exc is not None:
            raise raise_exc
        return _FakeResp(json.dumps(payload).encode("utf-8"))

    monkeypatch.setattr(knp.urllib.request, "urlopen", fake)
    yield


def test_from_env_none_when_unset(monkeypatch):
    monkeypatch.delenv("KORENET_PRIME_URL", raising=False)
    assert knp.client_from_env() is None


def test_from_env_builds_client(monkeypatch):
    monkeypatch.setenv("KORENET_PRIME_URL", "http://korenet-prime")
    c = knp.client_from_env()
    assert c is not None
    assert c.base_url == "http://korenet-prime"


def test_register_success(monkeypatch):
    c = knp.KorenetPrimeClient("http://korenet-prime")
    with _patch_urlopen(monkeypatch, payload={"registered": True, "agentId": "benjii-prime"}):
        assert c.register("benjii-prime", "Benjii Prime", ["orchestration"], 2) is True


def test_register_failopen_on_error(monkeypatch):
    c = knp.KorenetPrimeClient("http://korenet-prime", timeout=0.1)
    with _patch_urlopen(monkeypatch, raise_exc=OSError("connection refused")):
        # Never raises; returns False so the caller degrades gracefully.
        assert c.register("benjii-prime", "Benjii Prime", [], 2) is False


def test_overview_success(monkeypatch):
    c = knp.KorenetPrimeClient("http://korenet-prime")
    with _patch_urlopen(monkeypatch, payload={"posture": "GREEN"}):
        ov = c.get_overview()
        assert ov == {"posture": "GREEN"}


def test_overview_failopen_on_error(monkeypatch):
    c = knp.KorenetPrimeClient("http://korenet-prime", timeout=0.1)
    with _patch_urlopen(monkeypatch, raise_exc=TimeoutError()):
        assert c.get_overview() is None
