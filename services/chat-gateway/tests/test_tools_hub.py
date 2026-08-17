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

import json
import logging
import sys
import types
from pathlib import Path

import pytest

# Make the chat-gateway app importable (services/chat-gateway on sys.path).
_APP_ROOT = Path(__file__).resolve().parents[1]
if str(_APP_ROOT) not in sys.path:
    sys.path.insert(0, str(_APP_ROOT))

from app.tools import HUB_VERSION, REQUIRED_SURFACE_KEYS, load_hub_catalog  # noqa: E402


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
