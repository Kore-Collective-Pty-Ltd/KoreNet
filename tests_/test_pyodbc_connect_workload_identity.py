"""pyodbc_connect must prefer the projected workload identity over embedded SPN credentials.

Regression: a shared secret embedded an app registration's UID/PWD with
``Authentication=Active Directory Service Principal``. On an AAD-only server that
login is rejected, crash-looping every pod that read the secret.
"""

from __future__ import annotations

import sys
import types

import pytest

from korenet_infrastructure.persistence import sync_ledger_schema as sls

EMBEDDED_SPN = (
    "Server=tcp:example-sql.database.windows.net,1433;Database=ExampleDb;"
    "User Id=00000000-0000-0000-0000-000000000001;Password=not-a-real-secret;"
    "Authentication=Active Directory Service Principal;Encrypt=yes"
)


class _FakeConnection:
    timeout = 0


@pytest.fixture()
def captured(monkeypatch):
    calls: list[dict] = []
    fake = types.ModuleType("pyodbc")

    def connect(connstr, **kwargs):
        calls.append({"connstr": connstr, **kwargs})
        return _FakeConnection()

    fake.connect = connect
    monkeypatch.setitem(sys.modules, "pyodbc", fake)

    class _Provider:
        def token_struct(self) -> bytes:
            return b"fake-token-struct"

    monkeypatch.setattr(sls, "_token_provider", lambda: _Provider())
    monkeypatch.delenv("AZURE_FEDERATED_TOKEN_FILE", raising=False)
    return calls


def test_workload_identity_drops_embedded_credentials_and_uses_token(captured, monkeypatch):
    monkeypatch.setenv("AZURE_FEDERATED_TOKEN_FILE", "/var/run/secrets/azure/tokens/azure-identity-token")

    sls.pyodbc_connect(EMBEDDED_SPN)

    (call,) = captured
    assert "UID=" not in call["connstr"]
    assert "PWD=" not in call["connstr"]
    assert "Authentication=" not in call["connstr"]
    assert "not-a-real-secret" not in call["connstr"]
    assert call["attrs_before"] == {sls._SQL_COPT_SS_ACCESS_TOKEN: b"fake-token-struct"}


def test_without_workload_identity_embedded_credentials_are_kept(captured):
    sls.pyodbc_connect(EMBEDDED_SPN)

    (call,) = captured
    assert "UID=00000000-0000-0000-0000-000000000001" in call["connstr"]
    assert "Authentication=ActiveDirectoryServicePrincipal" in call["connstr"]
    assert call["attrs_before"] is None
