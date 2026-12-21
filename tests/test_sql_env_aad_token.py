import sys
import types

import pytest

sys.path.insert(0, "Scripts")
import _sql_env  # noqa: E402


class _Token:
    token = "wi-token"


class _Credential:
    def __init__(self, **kwargs):
        pass

    def get_token(self, scope):
        assert scope == "https://database.windows.net/.default"
        return _Token()


@pytest.fixture
def no_az(monkeypatch):
    monkeypatch.delenv("KORENET_SQL_ACCESS_TOKEN", raising=False)
    for name in ("AZURE_FEDERATED_TOKEN_FILE", "IDENTITY_ENDPOINT", "MSI_ENDPOINT"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(_sql_env.shutil, "which", lambda _: None)
    monkeypatch.setitem(
        sys.modules,
        "azure.identity",
        types.SimpleNamespace(DefaultAzureCredential=_Credential),
    )


def test_env_token_wins(no_az, monkeypatch):
    monkeypatch.setenv("KORENET_SQL_ACCESS_TOKEN", "env-token")
    assert _sql_env._aad_access_token() == "env-token"


def test_workload_identity_used_without_az_cli(no_az, monkeypatch):
    monkeypatch.setenv("AZURE_FEDERATED_TOKEN_FILE", "/var/run/secrets/token")
    assert _sql_env._aad_access_token() == "wi-token"


def test_no_managed_identity_returns_empty(no_az):
    assert _sql_env._aad_access_token() == ""


def test_credential_failure_returns_empty(no_az, monkeypatch):
    class _Failing(_Credential):
        def get_token(self, scope):
            raise RuntimeError("no identity")

    monkeypatch.setenv("AZURE_FEDERATED_TOKEN_FILE", "/var/run/secrets/token")
    monkeypatch.setitem(
        sys.modules,
        "azure.identity",
        types.SimpleNamespace(DefaultAzureCredential=_Failing),
    )
    assert _sql_env._aad_access_token() == ""
