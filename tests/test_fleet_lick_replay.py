"""Fleet LICK replay protection regression tests.

The fleet x-lick-sig HMAC scheme signs only canonical_json(body) + timestamp;
the x-lick-nonce header is unsigned, so the signature value itself is the
single-use replay key. These tests pin AuthService.consume_fleet_lick_signature
semantics: first presentation consumes, re-presentation is rejected.
"""

from __future__ import annotations

import importlib.util
import sys
import time
from pathlib import Path

import pytest

_AUTH = (
    Path(__file__).resolve().parents[1]
    / "korenet_infrastructure"
    / "services"
    / "auth.py"
)


def _load_auth_module():
    spec = importlib.util.spec_from_file_location("korenet_auth_service", _AUTH)
    mod = importlib.util.module_from_spec(spec)
    sys.modules.pop("korenet_auth_service", None)
    sys.modules["korenet_auth_service"] = mod
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture()
def auth_service(monkeypatch):
    # Keep any ambient deployment env from steering secret resolution.
    for name in ("KORENET_JWT_SECRET", "JWT_SECRET", "KORENET_JWT_SECRET_FILE"):
        monkeypatch.delenv(name, raising=False)
    mod = _load_auth_module()
    return mod.KoreNetAuth(secret_key="test-fleet-lick-replay-secret-key-0123456789")


def test_fresh_signature_consumed_once(auth_service):
    sig = "ab12" * 16
    assert auth_service.consume_fleet_lick_signature(sig) is True


def test_replayed_signature_rejected(auth_service):
    sig = "cd34" * 16
    assert auth_service.consume_fleet_lick_signature(sig) is True
    assert auth_service.consume_fleet_lick_signature(sig) is False
    assert auth_service.consume_fleet_lick_signature(sig) is False


def test_distinct_signatures_independent(auth_service):
    assert auth_service.consume_fleet_lick_signature("aa" * 32) is True
    assert auth_service.consume_fleet_lick_signature("bb" * 32) is True


def test_empty_signature_never_consumed(auth_service):
    assert auth_service.consume_fleet_lick_signature("") is False


def test_window_expiry_allows_after_ttl(auth_service):
    mod = _load_auth_module()
    svc = auth_service
    sig = "ef56" * 16
    assert svc.consume_fleet_lick_signature(sig) is True
    # Age the in-memory entry beyond the TTL and confirm pruning allows a
    # signature whose timestamp could no longer validate anyway.
    sig_hash = mod.hashlib.sha256(sig.encode("utf-8")).hexdigest()
    svc._fleet_lick_seen[sig_hash] = (
        time.time() - svc._FLEET_LICK_REPLAY_TTL_SECONDS - 1
    )
    assert svc.consume_fleet_lick_signature(sig) is True


def test_shared_store_backend_used_when_present():
    mod = _load_auth_module()

    class FakeDb:
        def __init__(self):
            self.seen = set()
            self.calls = 0

        def consume_fleet_lick_sig(self, sig_hash, ttl_seconds=600):
            self.calls += 1
            if sig_hash in self.seen:
                return False
            self.seen.add(sig_hash)
            return True

    db = FakeDb()
    svc = mod.KoreNetAuth(
        secret_key="test-fleet-lick-replay-secret-key-0123456789", database=db
    )
    sig = "99ab" * 16
    assert svc.consume_fleet_lick_signature(sig) is True
    assert svc.consume_fleet_lick_signature(sig) is False
    assert db.calls == 2
    # Nothing should leak into the per-process fallback when the shared
    # store is in use.
    assert not getattr(svc, "_fleet_lick_seen", {})


def test_store_outage_fails_open_but_hmac_floor_remains():
    mod = _load_auth_module()

    class BrokenDb:
        def consume_fleet_lick_sig(self, sig_hash, ttl_seconds=600):
            raise RuntimeError("store down")

    svc = mod.KoreNetAuth(
        secret_key="test-fleet-lick-replay-secret-key-0123456789",
        database=BrokenDb(),
    )
    # Transient store failure must not take the fleet down; timestamp+HMAC
    # validation still applies upstream of this check.
    assert svc.consume_fleet_lick_signature("77cd" * 16) is True


def test_sql_store_duplicate_key_integrity_error_is_replay(monkeypatch):
    """A losing concurrent insert is a replay, not a store outage.

    SQL Server raises SQLSTATE 23000 when the primary key closes the
    check-then-insert race. The auth service intentionally fails open on
    store outages, so consume_fleet_lick_sig must translate that integrity
    violation to False rather than letting it escape as an exception.
    """
    from contextlib import contextmanager

    from korenet_infrastructure.persistence.sql_database import KoreNetSqlDatabase

    db = object.__new__(KoreNetSqlDatabase)
    db._sql_available = True

    class FakeIntegrityError(Exception):
        pass

    class DuplicateCursor:
        rowcount = 0

        def execute(self, sql, params=None):
            if "INSERT INTO fleet_lick_replay" in sql:
                raise FakeIntegrityError("23000", "duplicate key")
            return self

    class DuplicateConnection:
        def cursor(self):
            return DuplicateCursor()

        def commit(self):
            pass

        def rollback(self):
            pass

        def close(self):
            pass

    @contextmanager
    def fake_connect():
        yield DuplicateConnection()

    monkeypatch.setattr(db, "_connect", fake_connect)
    monkeypatch.setattr(
        db, "_exec", lambda cur, sql, params=(): cur.execute(sql, params)
    )

    assert db.consume_fleet_lick_sig("ab12" * 16, ttl_seconds=600) is False
