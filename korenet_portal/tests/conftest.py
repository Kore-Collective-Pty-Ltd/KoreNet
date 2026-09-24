"""Test fixtures for the Vector Zulu tenant onboarding feature.

Each test redirects ``KORENET_VECTOR_ZULU_DATA_DIR`` to a fresh temp
directory so test runs never touch the production PVC, and overrides the
bootstrap admin password so admin sign-in works without writing
real bcrypt hashes to disk."""

from __future__ import annotations

import importlib
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


@pytest.fixture
def vz_env(tmp_path, monkeypatch):
    """Isolate Vector Zulu data directory + cryptography keys per test."""
    data_dir = tmp_path / "vector-zulu"
    monkeypatch.setenv("KORENET_VECTOR_ZULU_DATA_DIR", str(data_dir))
    monkeypatch.setenv(
        "KORENET_VECTOR_ZULU_BOOTSTRAP_PASSWORD", "bootstrap-test-passw0rd-XX"
    )
    monkeypatch.setenv(
        "LICK_HMAC_SECRET",
        "test-lick-hmac-key-DO-NOT-USE-IN-PRODUCTION",
    )
    monkeypatch.delenv("KORENET_VECTOR_ZULU_CREDENTIAL_KEY", raising=False)
    # TestClient uses HTTP \u2014 the production session cookie has Secure +
    # SameSite=Strict which the client cannot store over HTTP. Flip the
    # cookie attributes back to lax for the test transport.
    monkeypatch.setenv("KORENET_PORTAL_SESSION_INSECURE_COOKIE", "1")
    # Re-import the module tree so the env vars above take effect.
    for name in [
        "app.vector_zulu",
        "app.vector_zulu.config",
        "app.vector_zulu.intake",
        "app.vector_zulu.auth",
        "app.vector_zulu.credentials",
        "app.vector_zulu.letter",
        "app.vector_zulu.routes",
    ]:
        if name in sys.modules:
            del sys.modules[name]
    yield data_dir


@pytest.fixture
def vz_modules(vz_env):
    """Import the Vector Zulu modules fresh, with isolated paths."""
    from app.vector_zulu import auth, config, credentials, intake, letter  # noqa

    config.ensure_directories()
    return {
        "config": config,
        "intake": intake,
        "auth": auth,
        "credentials": credentials,
        "letter": letter,
    }


@pytest.fixture
def app_client(vz_modules):
    """A TestClient bound to a freshly imported FastAPI app."""
    from fastapi.testclient import TestClient

    if "app.main" in sys.modules:
        del sys.modules["app.main"]
    main_mod = importlib.import_module("app.main")
    return TestClient(main_mod.app)
