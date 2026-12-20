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
