"""Tests for the GlobalPipelines PostgreSQL database override.

The Key Vault connection secret is shared with the .NET services, so its
Database= cannot be repointed for this service alone. GLOBALPIPELINES_PG_DATABASE
overrides only the database component; host, credentials and TLS stay as issued.
"""

from __future__ import annotations

from urllib.parse import urlparse

import pytest

from korenet_infrastructure.orchestration.globalpipelines_state_store import (
    AzureManagedPipelineStateStore as Store,
)

ADO = (
    "Server=korenetprog.postgres.database.azure.com;"
    "Database=postgres;"
    "Port=5432;"
    "User Id=koreadmin;"
    "Password=p@ssw0rd;"
    "Ssl Mode=Require;"
)


def _parsed(monkeypatch: pytest.MonkeyPatch, override: str | None):
    if override is None:
        monkeypatch.delenv("GLOBALPIPELINES_PG_DATABASE", raising=False)
    else:
        monkeypatch.setenv("GLOBALPIPELINES_PG_DATABASE", override)
    return urlparse(Store._validate_postgres(ADO))


def test_database_preserved_when_override_unset(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Without the override the secret's own Database= is honoured."""
    assert _parsed(monkeypatch, None).path.lstrip("/") == "postgres"


def test_override_replaces_database(monkeypatch: pytest.MonkeyPatch) -> None:
    assert _parsed(monkeypatch, "korenet_fabric").path.lstrip("/") == "korenet_fabric"


def test_override_leaves_host_credentials_and_tls_intact(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Only the database component may change."""
    base = _parsed(monkeypatch, None)
    overridden = _parsed(monkeypatch, "korenet_fabric")
    assert overridden.hostname == base.hostname
    assert overridden.port == base.port
    assert overridden.username == base.username
    assert overridden.password == base.password
    assert overridden.query == base.query == "sslmode=require"


@pytest.mark.parametrize("value", ["", "   "])
def test_blank_override_is_treated_as_unset(
    value: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert _parsed(monkeypatch, value).path.lstrip("/") == "postgres"


@pytest.mark.parametrize(
    "value",
    [
        "korenet fabric",
        "korenet/fabric",
        "korenet?fabric",
        "korenet;fabric",
        "korenet@fabric",
        "-korenet",
        "x" * 64,
    ],
)
def test_invalid_database_name_is_rejected(
    value: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A name that could alter the rest of the DSN must fail closed."""
    monkeypatch.setenv("GLOBALPIPELINES_PG_DATABASE", value)
    with pytest.raises(ValueError, match="GLOBALPIPELINES_PG_DATABASE"):
        Store._validate_postgres(ADO)


def test_azure_host_gate_still_applies_after_override(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The override must not become a way past the managed-Postgres gate.

    localhost and private ranges are deliberately rewritten to the managed host by
    normalize_pg_host, so an arbitrary external host is the case that must fail.
    """
    monkeypatch.setenv("GLOBALPIPELINES_PG_DATABASE", "korenet_fabric")
    with pytest.raises(ValueError, match="Azure Database for PostgreSQL"):
        Store._validate_postgres(
            "Server=db.example.com;Database=postgres;User Id=u;Password=p;Ssl Mode=Require;"
        )


def test_tls_gate_still_applies_after_override(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("GLOBALPIPELINES_PG_DATABASE", "korenet_fabric")
    with pytest.raises(ValueError, match="TLS cannot be disabled"):
        Store._validate_postgres(ADO.replace("Ssl Mode=Require", "Ssl Mode=Disable"))
