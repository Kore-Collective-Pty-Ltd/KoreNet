"""Tests for the v2 MCP hub catalog loader (fail-closed required surfaces).

Verifies that ``load_hub_catalog``:
  * reports ``status: "ok"`` and includes ``korenet-tools`` when the hub file
    contains a deployed korenet-tools entry;
  * reports ``status: "degraded"`` with ``korenet-tools`` in ``requiredMissing``
    (and a CRITICAL alert) when the hub file is absent entirely — the code-floor
    required surface must never be silently dropped;
  * reports ``degraded`` when korenet-tools is present but ``deployed: false``;
  * carries probe metadata (probeUrl) used by the reconnect endpoint and honours
    the ``baseUrlEnvVar`` override.
"""
from __future__ import annotations

import asyncio
import json
import logging
import socket
import sys
import types
from pathlib import Path

import pytest

# Make the chat-gateway app importable (services/chat-gateway on sys.path).
_APP_ROOT = Path(__file__).resolve().parents[1]
if str(_APP_ROOT) not in sys.path:
    sys.path.insert(0, str(_APP_ROOT))

from app.tools import HUB_VERSION, REQUIRED_SURFACE_KEYS, load_hub_catalog  # noqa: E402


@pytest.fixture(autouse=True)
def no_network(monkeypatch: pytest.MonkeyPatch):
    def blocked(*args, **kwargs):
        pytest.fail("Network access is forbidden in hub tests")

    monkeypatch.setattr(socket.socket, "connect", blocked)
    monkeypatch.setattr(socket.socket, "connect_ex", blocked)
    monkeypatch.setattr(socket, "create_connection", blocked)
    monkeypatch.setattr(socket, "getaddrinfo", blocked)


def _settings(root: Path):
    return types.SimpleNamespace(repo_root=root)


def _write_hub(root: Path, servers: list[dict]) -> None:
    (root / "config" / "fleet").mkdir(parents=True, exist_ok=True)
    (root / "config" / "fleet" / "mcp-hub.json").write_text(
        json.dumps({"version": "2.0.0", "servers": servers}), encoding="utf-8"
    )


def test_ok_when_required_surface_present_and_deployed(tmp_path: Path):
    _write_hub(tmp_path, [
        {"key": "korenet-tools", "kind": "Plugin", "tier": "WriteGated", "deployed": True,
         "required": True, "surfaces": ["copilot", "teams", "windows", "web"],
         "baseUrlEnvVar": "KORENET_TOOLS_PLUGIN_URL", "defaultBaseUrl": "https://api.korenet.cloud",
         "statusPath": "/api/v1/fleet/agents"},
        {"key": "korenet", "kind": "Mcp", "tier": "Read", "deployed": True},
    ])
    cat = load_hub_catalog(_settings(tmp_path))
    assert cat["hubVersion"] == HUB_VERSION
    assert cat["status"] == "ok"
    assert cat["requiredMissing"] == []
    assert cat["alerts"] == []
    kt = next(s for s in cat["servers"] if s["key"] == "korenet-tools")
    assert kt["required"] is True
    # probeUrl = baseUrl + statusPath
    assert kt["probeUrl"] == "https://api.korenet.cloud/api/v1/fleet/agents"


def test_missing_optional_vscode_overlay_does_not_warn(tmp_path: Path, caplog):
    _write_hub(tmp_path, [
        {"key": "korenet-tools", "kind": "Plugin", "tier": "WriteGated", "deployed": True,
         "required": True, "defaultBaseUrl": "https://api.korenet.cloud"},
    ])
    with caplog.at_level(logging.WARNING, logger="korenet.chat-gateway.tools"):
        cat = load_hub_catalog(_settings(tmp_path))
    assert cat["status"] == "ok"
    assert not any(record.message == "hub file unreadable" for record in caplog.records)


def test_malformed_optional_vscode_overlay_still_warns(tmp_path: Path, caplog):
    _write_hub(tmp_path, [
        {"key": "korenet-tools", "kind": "Plugin", "tier": "WriteGated", "deployed": True,
         "required": True, "defaultBaseUrl": "https://api.korenet.cloud"},
    ])
    (tmp_path / ".vscode").mkdir()
    (tmp_path / ".vscode" / "mcp.json").write_text("{not-json", encoding="utf-8")
    with caplog.at_level(logging.WARNING, logger="korenet.chat-gateway.tools"):
        cat = load_hub_catalog(_settings(tmp_path))
    assert cat["status"] == "ok"
    assert any(record.message == "hub file unreadable" for record in caplog.records)


def test_degraded_when_hub_file_absent(tmp_path: Path):
    # No hub file at all — the code-floor required surface must still be enforced.
    cat = load_hub_catalog(_settings(tmp_path))
    assert cat["status"] == "degraded"
    assert "korenet-tools" in cat["requiredMissing"]
    assert any(a["code"] == "REQUIRED_HUB_SURFACE_MISSING" and a["severity"] == "CRITICAL"
               for a in cat["alerts"])
    assert set(REQUIRED_SURFACE_KEYS).issubset(set(cat["requiredSurfaces"]))


def test_degraded_when_required_surface_undeployed(tmp_path: Path):
    _write_hub(tmp_path, [
        {"key": "korenet-tools", "kind": "Plugin", "tier": "WriteGated", "deployed": False,
         "required": True, "defaultBaseUrl": "https://api.korenet.cloud"},
    ])
    cat = load_hub_catalog(_settings(tmp_path))
    assert cat["status"] == "degraded"
    assert "korenet-tools" in cat["requiredMissing"]


def test_base_url_env_override(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("KORENET_TOOLS_PLUGIN_URL", "https://api-canary.korenet.cloud")
    _write_hub(tmp_path, [
        {"key": "korenet-tools", "kind": "Plugin", "tier": "WriteGated", "deployed": True,
         "required": True, "baseUrlEnvVar": "KORENET_TOOLS_PLUGIN_URL",
         "defaultBaseUrl": "https://api.korenet.cloud", "statusPath": "/api/v1/fleet/agents"},
    ])
    cat = load_hub_catalog(_settings(tmp_path))
    kt = next(s for s in cat["servers"] if s["key"] == "korenet-tools")
    assert kt["baseUrl"] == "https://api-canary.korenet.cloud"
    assert kt["probeUrl"] == "https://api-canary.korenet.cloud/api/v1/fleet/agents"


@pytest.mark.parametrize("requested", [None, "korenet-tools", "optional"])
@pytest.mark.parametrize("probe_status", [200, 503, "timeout"])
def test_reconnect_required_probe_status_and_alert(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, requested, probe_status,
):
    from app import main
    from app.logging_utils import get_correlation_id, set_correlation_id

    _write_hub(tmp_path, [
        {"key": "korenet-tools", "deployed": True,
         "defaultBaseUrl": "https://required.invalid"},
        {"key": "optional", "deployed": True,
         "defaultBaseUrl": "https://optional.invalid"},
    ])
    monkeypatch.setattr(main, "settings", _settings(tmp_path))
    alerts = []
    probes = []

    async def fake_get(url, *, timeout):
        probes.append((url, timeout, get_correlation_id()))
        if probe_status == "timeout":
            raise TimeoutError("probe timed out")
        return types.SimpleNamespace(status_code=probe_status)

    async def publish_error(category, error, context, *, severity):
        alerts.append((category, error, context, severity, get_correlation_id()))

    monkeypatch.setattr(main, "http", lambda: types.SimpleNamespace(get=fake_get))
    monkeypatch.setattr(main, "eventbus", types.SimpleNamespace(publish_error=publish_error))
    correlation_id = "896aa5ef-b423-45ac-98d0-cba44dd6465f"

    async def reconnect():
        set_correlation_id(correlation_id)
        result = await main.tools_reconnect({"key": requested} if requested else {})
        assert get_correlation_id() == correlation_id
        return result

    result = asyncio.run(reconnect())
    failed_required = probe_status != 200 and requested != "optional"
    assert result["status"] == ("degraded" if failed_required else "ok")
    assert result["requested"] == (requested or "all")
    assert result["requiredMissing"] == []
    assert result["unreachableRequired"] == (["korenet-tools"] if failed_required else [])
    expected_keys = [requested] if requested else ["korenet-tools", "optional"]
    assert [item["key"] for item in result["results"]] == expected_keys
    assert result["reconnected"] == (expected_keys if probe_status == 200 else [])
    assert result["reconnectedCount"] == len(result["reconnected"])
    assert len(probes) == len(expected_keys)
    assert all(timeout == 8.0 and cid == correlation_id for _, timeout, cid in probes)
    if failed_required:
        assert len(alerts) == 1
        category, error, context, severity, cid = alerts[0]
        assert category == "infrastructure"
        assert error["code"] == "REQUIRED_HUB_SURFACE_UNREACHABLE"
        assert context["unreachable"] == ["korenet-tools"]
        assert severity == "CRITICAL"
        assert cid == correlation_id
    else:
        assert alerts == []


def test_reconnect_required_surface_recovers_with_optional_available(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
):
    from app import main

    _write_hub(tmp_path, [
        {"key": "korenet-tools", "deployed": True,
         "defaultBaseUrl": "https://required.invalid"},
        {"key": "optional", "deployed": True,
         "defaultBaseUrl": "https://optional.invalid"},
    ])
    monkeypatch.setattr(main, "settings", _settings(tmp_path))
    required_statuses = iter([503, 200])
    alerts = []

    async def fake_get(url, *, timeout):
        status = next(required_statuses) if url == "https://required.invalid" else 200
        return types.SimpleNamespace(status_code=status)

    async def publish_error(category, error, context, *, severity):
        alerts.append((category, error, context, severity))

    monkeypatch.setattr(main, "http", lambda: types.SimpleNamespace(get=fake_get))
    monkeypatch.setattr(main, "eventbus", types.SimpleNamespace(publish_error=publish_error))

    async def reconnect_twice():
        failed = await main.tools_reconnect({})
        recovered = await main.tools_reconnect({})
        return failed, recovered

    failed, recovered = asyncio.run(reconnect_twice())
    assert failed["status"] == "degraded"
    assert failed["unreachableRequired"] == ["korenet-tools"]
    assert failed["reconnected"] == ["optional"]
    assert failed["reconnectedCount"] == 1
    assert recovered["status"] == "ok"
    assert recovered["unreachableRequired"] == []
    assert recovered["reconnected"] == ["korenet-tools", "optional"]
    assert recovered["reconnectedCount"] == 2
    assert failed["requiredMissing"] == recovered["requiredMissing"] == []
    assert len(alerts) == 1
    assert alerts[0][1]["code"] == "REQUIRED_HUB_SURFACE_UNREACHABLE"
    assert alerts[0][3] == "CRITICAL"


def test_reconnect_missing_required_in_existing_catalog(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
):
    from app import main
    from app.logging_utils import get_correlation_id, set_correlation_id

    _write_hub(tmp_path, [{"key": "optional", "deployed": True}])
    monkeypatch.setattr(main, "settings", _settings(tmp_path))
    monkeypatch.setattr(main, "_hub_alert_state", {"key": "", "at": 0.0})
    alerts = []

    async def publish_error(category, error, context, *, severity):
        alerts.append((category, error, context, severity, get_correlation_id()))

    monkeypatch.setattr(main, "eventbus", types.SimpleNamespace(publish_error=publish_error))
    correlation_id = "df368780-8b2f-4b7d-b092-2cdf7f0b3b15"

    async def reconnect():
        set_correlation_id(correlation_id)
        return await main.tools_reconnect({})

    catalog = load_hub_catalog(_settings(tmp_path))
    assert catalog["status"] == "degraded"
    assert catalog["requiredMissing"] == ["korenet-tools"]
    assert catalog["alerts"][0]["code"] == "REQUIRED_HUB_SURFACE_MISSING"
    assert catalog["alerts"][0]["severity"] == "CRITICAL"
    result = asyncio.run(reconnect())
    assert result["status"] == "degraded"
    assert result["requiredMissing"] == ["korenet-tools"]
    assert result["unreachableRequired"] == []
    assert result["reconnected"] == []
    assert [item["key"] for item in result["results"]] == ["optional"]
    assert len(alerts) == 1
    category, error, context, severity, cid = alerts[0]
    assert category == "infrastructure"
    assert error["code"] == "REQUIRED_HUB_SURFACE_MISSING"
    assert context["requiredMissing"] == ["korenet-tools"]
    assert severity == "CRITICAL"
    assert cid == correlation_id
