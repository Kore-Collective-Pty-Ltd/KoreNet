"""Static contract tests for the MCP-to-Treasury-OS authentication wiring."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]


def test_mcp_token_uses_tos_inbound_issuer_and_audience():
    source = (ROOT / "Tools" / "mcp-treasury-os-server" / "src" / "index.ts").read_text(
        encoding="utf-8"
    )

    assert "process.env['TOS_AUTH_ISSUER']" in source
    assert "process.env['TOS_AUTH_AUDIENCE']" in source
    assert "'https://auth.korenet.cloud'" in source
    assert "'korenet-fleet'" in source


def test_mcp_pod_consumes_tos_auth_config_and_key_vault_secret():
    manifest = (ROOT / "deploy" / "omega10" / "treasury-os" / "k8s.yaml").read_text(
        encoding="utf-8"
    )
    mcp_deployment = manifest.split("name: mcp-treasury-os", maxsplit=1)[1]

    assert "name: omega10-tos-config" in mcp_deployment
    assert "name: omega10-tos-secrets" in mcp_deployment
    assert "objectName: korenet-jwt-secret" in manifest
    assert "key: KORENET_JWT_SECRET" in manifest
