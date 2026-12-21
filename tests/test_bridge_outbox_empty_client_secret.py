"""BridgeOutbox must initialise Service Bus transport when AZURE_CLIENT_SECRET is set but empty."""

from __future__ import annotations

import pytest

pytest.importorskip("azure.identity")
pytest.importorskip("azure.servicebus")

from korenet_infrastructure.bridges.continental_bridge.events import BridgeOutbox


def _clear(monkeypatch):
    for name in (
        "SERVICE_BUS_FQDN",
        "SERVICE_BUS_CONNECTION_STRING",
        "AZURE_CLIENT_ID",
        "AZURE_TENANT_ID",
        "AZURE_CLIENT_SECRET",
        "AZURE_FEDERATED_TOKEN_FILE",
    ):
        monkeypatch.delenv(name, raising=False)


@pytest.mark.parametrize("federated", [True, False])
def test_empty_client_secret_does_not_disable_transport(monkeypatch, tmp_path, federated):
    _clear(monkeypatch)
    monkeypatch.setenv("SERVICE_BUS_FQDN", "example.servicebus.windows.net")
    monkeypatch.setenv("AZURE_CLIENT_ID", "11111111-1111-1111-1111-111111111111")
    monkeypatch.setenv("AZURE_TENANT_ID", "22222222-2222-2222-2222-222222222222")
    monkeypatch.setenv("AZURE_CLIENT_SECRET", "")
    if federated:
        token = tmp_path / "token"
        token.write_text("x")
        monkeypatch.setenv("AZURE_FEDERATED_TOKEN_FILE", str(token))

    assert BridgeOutbox().transport == "SERVICE_BUS"


def test_without_transport_settings_stays_fail_closed(monkeypatch):
    _clear(monkeypatch)

    assert BridgeOutbox().transport == "DISABLED_FAIL_CLOSED"
