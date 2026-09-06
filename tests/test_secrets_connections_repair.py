"""Tests for secret alias sync, router bootstrap, and LICK env resolution."""

from __future__ import annotations

import importlib.util
import os
from pathlib import Path


def test_managed_secret_sync_script_exports_canonical_aliases():
    script = Path(__file__).resolve().parents[1] / "Scripts" / "sync_korenet_managed_service_secrets.sh"
    text = script.read_text(encoding="utf-8")
    for key in (
        "KORENET_PG_CONNECTION_STRING",
        "REDIS_CONNECTION_STRING",
        "KORENET_REDIS_URL",
        "SERVICE_BUS_CONNECTION_STRING",
        "KORE_LICK_HMAC_KEY",
        "JWT__SecretKey",
        "azure-servicebus-connection-string",
        "storage-connection-string",
        "jwt-secret-key",
        "encryption-key",
        "merge-korenet-secret.sh",
    ):
        assert key in text


def test_merge_korenet_secret_script_exists():
    path = Path(__file__).resolve().parents[1] / "Scripts" / "deploy" / "merge-korenet-secret.sh"
    assert path.is_file()
    text = path.read_text(encoding="utf-8")
    assert "Existing secret data is exported first" in text
    assert "preserved" in text.lower() or "preserving" in text.lower()


def test_escrow_endpoints_loads_without_import_time_lick_key(monkeypatch):
    monkeypatch.delenv("KORE_LICK_HMAC_KEY", raising=False)
    monkeypatch.delenv("LICK_HMAC_KEY", raising=False)
    monkeypatch.delenv("UNIVERSAL_LICK_HMAC_KEY", raising=False)
    monkeypatch.setenv("KORENET_DEV_VOLATILE", "1")

    path = Path(__file__).resolve().parents[1] / "api" / "fastapi" / "escrow_endpoints.py"
    spec = importlib.util.spec_from_file_location("escrow_endpoints_test", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert module.router is not None


def test_lick_env_reads_universal_alias(monkeypatch):
    monkeypatch.setenv("UNIVERSAL_LICK_HMAC_KEY", "test-lick-key")
    monkeypatch.delenv("KORE_LICK_HMAC_KEY", raising=False)
    monkeypatch.delenv("LICK_HMAC_KEY", raising=False)

    path = Path(__file__).resolve().parents[1] / "api" / "fastapi" / "lick_env.py"
    spec = importlib.util.spec_from_file_location("lick_env_test", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert module.lick_key_string() == "test-lick-key"


def test_router_bootstrap_registers_citidirect_first():
    bootstrap = Path(__file__).resolve().parents[1] / "api" / "fastapi" / "router_bootstrap.py"
    text = bootstrap.read_text(encoding="utf-8")
    citi_idx = text.index("citidirect_uetr_endpoints")
    sovereign_idx = text.index("sovereign_stack_live_proxy")
    assert citi_idx < sovereign_idx
