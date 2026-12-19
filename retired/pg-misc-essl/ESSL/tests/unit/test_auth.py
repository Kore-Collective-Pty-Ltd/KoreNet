<<<<<<< origin/main
"""Unit tests for JWT authentication."""

from __future__ import annotations

import pytest
from essl_common.auth import create_token, decode_token


class TestAuth:
    def test_create_and_decode_token(self) -> None:
        token = create_token(
            user_id="test-user-id",
            tenant_id="test-tenant-id",
            username="testuser",
        )
        assert token is not None
        assert len(token) > 0

        data = decode_token(token)
        assert data.user_id == "test-user-id"
        assert data.tenant_id == "test-tenant-id"
        assert data.username == "testuser"

    def test_invalid_token(self) -> None:
        with pytest.raises(Exception):
            decode_token("invalid.token.here")

    def test_empty_token(self) -> None:
        with pytest.raises(Exception):
            decode_token("")
=======
"""Unit tests for JWT authentication."""

from __future__ import annotations

import secrets

import pytest
from essl_common.auth import TokenData, create_access_token, decode_token
from essl_common.config import get_settings


@pytest.fixture(autouse=True)
def _jwt_secret(monkeypatch: pytest.MonkeyPatch):
    # Ephemeral per-test signing key; the shipped default is empty and must be supplied.
    monkeypatch.setenv("JWT_SECRET", secrets.token_hex(32))
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


class TestAuth:
    def test_create_and_decode_token(self) -> None:
        token = create_access_token(
            subject="test-user-id",
            tenant_id="test-tenant-id",
            extra={"username": "testuser"},
        )
        assert token is not None
        assert len(token) > 0

        payload = decode_token(token)
        data = TokenData(payload)
        assert data.sub == "test-user-id"
        assert data.tenant_id == "test-tenant-id"
        assert payload["username"] == "testuser"

    def test_invalid_token(self) -> None:
        with pytest.raises(Exception):
            decode_token("invalid.token.here")

    def test_empty_token(self) -> None:
        with pytest.raises(Exception):
            decode_token("")
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
