from __future__ import annotations

import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "Scripts" / "rb_koreoracle_repair_001.py"
SPEC = ROOT / "config" / "runbooks" / "RB-KOREORACLE-REPAIR-001.yaml"


def load_module():
    spec = importlib.util.spec_from_file_location("koreoracle_repair", SCRIPT)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_runbook_uses_verified_entra_identifiers_and_read_role() -> None:
    module = load_module()
    assert module.API_APP_ID == "40509499-c09d-481f-ba4b-8e514efcad0f"
    assert module.MCP_CLIENT_ID == "c5141087-5b19-4952-8e40-02171d4403d1"
    assert module.ROLE_VALUE == "KoreOracle.Read"
    assert module.ROLE_ID == "97251627-e0ca-58c9-a846-69a6900aca53"


def test_runbook_requires_immutable_images_and_manifest_hash(monkeypatch) -> None:
    module = load_module()
    manifest_hash = module.manifest_sha256(ROOT)
    parameters = {
        "backendImage": "korenetsacr.azurecr.io/koreoracle@sha256:" + "a" * 64,
        "mcpImage": "korenetsacr.azurecr.io/mcp/koreoracle@sha256:" + "b" * 64,
        "manifestSha256": manifest_hash,
        "execute": False,
        "executionIntentObject": {"runbookId": module.RUNBOOK_ID, "movesMoney": False},
    }
    monkeypatch.setenv("KORENET_RUNBOOK_PARAMETERS", json.dumps(parameters))
    assert module.load_parameters(ROOT)["execute"] is False


def test_spec_keeps_execution_gated_and_non_financial() -> None:
    text = SPEC.read_text(encoding="utf-8")
    assert "CONFIRM RUNBOOK EXECUTION: RB-KOREORACLE-REPAIR-001" in text
    assert "approvalEnvelopeRequired: true" in text
    assert "pnrPreflightRequired: true" in text
    assert "movesMoney: false" in text


def test_runbook_verifies_mcp_tool_and_uses_non_destructive_rollback() -> None:
    text = SCRIPT.read_text(encoding="utf-8")
    assert '"koreoracle_getPriceFeed"' in text
    assert '"stalenessSeconds"' in text
    assert '["kubectl", "apply", "-f", str(path)]' in text
    assert '"replace", "--force"' not in text


def test_runbook_waits_for_entra_role_propagation() -> None:
    text = SCRIPT.read_text(encoding="utf-8")
    assert "KoreOracle.Read did not propagate to the API service principal" in text
    assert 'role.get("allowedMemberTypes") == ["Application"]' in text
