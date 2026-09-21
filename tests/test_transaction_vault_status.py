import asyncio

import pytest
from fastapi import HTTPException, status

from api.fastapi.transaction_endpoints import get_vault_status


def test_vault_status_fails_closed_without_authoritative_source():
    vault_id = "KORE-VLT-INFINITY-F41C8DB1"

    with pytest.raises(HTTPException) as exc_info:
        asyncio.run(get_vault_status(vault_id))

    assert exc_info.value.status_code == status.HTTP_503_SERVICE_UNAVAILABLE
    assert exc_info.value.detail == {
        "code": "VAULT_STATUS_SOURCE_UNAVAILABLE",
        "vaultId": vault_id,
        "message": (
            "Vault status cannot be determined from this transaction API. "
            "Use an authenticated vault-manager or vault-balance endpoint."
        ),
    }
    assert "balance" not in exc_info.value.detail
    assert "currency" not in exc_info.value.detail
