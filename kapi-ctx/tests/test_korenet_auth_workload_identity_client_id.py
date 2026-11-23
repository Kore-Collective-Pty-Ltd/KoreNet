"""Workload Identity must not supply the interactive M365 sign-in client ID."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

_SHARED_AUTH = (
    Path(__file__).resolve().parents[1] / "services" / "shared" / "korenet_auth.py"
)

# Observed on default/tier-one-trading, which reproduced AADSTS650051.
MANAGED_IDENTITY = "5d840fb2-3819-45ca-b8ca-4448f49942b1"
APP_REGISTRATION = "806affba-91cf-427b-b5bd-2442e24b4961"
TOKEN_FILE = "/var/run/secrets/azure/tokens/azure-identity-token"

_CLIENT_ID_SOURCES = (
    "AZURE_CLIENT_ID",
    "AzureAd__ClientId",
    "MicrosoftGraph__ClientId",
    "GRAPH_CLIENT_ID",
    "M365_CLIENT_ID",
)


def _load_shared_auth():
    spec = importlib.util.spec_from_file_location("korenet_auth_shared", _SHARED_AUTH)
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture()
def auth_module(monkeypatch):
    for name in ("AZURE_FEDERATED_TOKEN_FILE",) + _CLIENT_ID_SOURCES:
        monkeypatch.delenv(name, raising=False)
    return _load_shared_auth()


def _resolve(mod) -> str:
    """Mirror the client_id resolution performed by configure_auth."""
    return mod._signin_client_id()


def test_workload_identity_client_id_is_ignored_for_signin(auth_module, monkeypatch):
    monkeypatch.setenv("AZURE_FEDERATED_TOKEN_FILE", TOKEN_FILE)
    monkeypatch.setenv("AZURE_CLIENT_ID", MANAGED_IDENTITY)
    monkeypatch.setenv("M365_CLIENT_ID", APP_REGISTRATION)
    assert _resolve(auth_module) == APP_REGISTRATION


def test_azure_client_id_still_wins_without_workload_identity(auth_module, monkeypatch):
    monkeypatch.setenv("AZURE_CLIENT_ID", APP_REGISTRATION)
    monkeypatch.setenv("M365_CLIENT_ID", "should-not-be-used")
    assert _resolve(auth_module) == APP_REGISTRATION


def test_managed_identity_is_the_last_resort_not_the_first_choice(
    auth_module, monkeypatch
):
    monkeypatch.setenv("AZURE_FEDERATED_TOKEN_FILE", TOKEN_FILE)
    monkeypatch.setenv("AZURE_CLIENT_ID", MANAGED_IDENTITY)
    # Nothing else is configured, so this still resolves to the injected value
    # and fails at Entra exactly as it does today. The point of the fix is that
    # any explicit sign-in config now outranks it.
    assert _resolve(auth_module) == MANAGED_IDENTITY


@pytest.mark.parametrize(
    "fallback", ["AzureAd__ClientId", "MicrosoftGraph__ClientId", "GRAPH_CLIENT_ID"]
)
def test_every_fallback_source_outranks_the_managed_identity(
    auth_module, monkeypatch, fallback
):
    monkeypatch.setenv("AZURE_FEDERATED_TOKEN_FILE", TOKEN_FILE)
    monkeypatch.setenv("AZURE_CLIENT_ID", MANAGED_IDENTITY)
    monkeypatch.setenv(fallback, APP_REGISTRATION)
    assert _resolve(auth_module) == APP_REGISTRATION


def test_helper_reports_no_workload_identity_without_a_federated_token_file(
    auth_module, monkeypatch
):
    monkeypatch.setenv("AZURE_CLIENT_ID", APP_REGISTRATION)
    assert auth_module._workload_identity_active() is False


def test_helper_detects_workload_identity(auth_module, monkeypatch):
    monkeypatch.setenv("AZURE_FEDERATED_TOKEN_FILE", TOKEN_FILE)
    assert auth_module._workload_identity_active() is True


def test_an_app_registration_in_azure_client_id_survives_workload_identity(
    auth_module, monkeypatch
):
    # The webhook only injects AZURE_CLIENT_ID when the pod does not already
    # set it, so an explicitly configured app registration must still win.
    monkeypatch.setenv("AZURE_FEDERATED_TOKEN_FILE", TOKEN_FILE)
    monkeypatch.setenv("AZURE_CLIENT_ID", APP_REGISTRATION)
    assert _resolve(auth_module) == APP_REGISTRATION
