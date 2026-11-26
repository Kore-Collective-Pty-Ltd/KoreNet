from __future__ import annotations

import importlib.util
import json
import subprocess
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


def _execute(monkeypatch, module, verify):
    """Drive main() in execute mode with the cluster and Graph stubbed out."""
    commands: list[list[str]] = []
    snapshotted: list[str] = []

    def fake_run(command, timeout=600):
        commands.append(list(command))
        return subprocess.CompletedProcess(list(command), 0, "{}", "")

    monkeypatch.setattr(module, "run", fake_run)
    monkeypatch.setattr(module, "read_entra_state", lambda: ([], {}))
    monkeypatch.setattr(module, "ensure_entra_role", lambda roles, a: (False, []))
    monkeypatch.setattr(module, "rollback_entra", lambda roles, added, a: [])
    monkeypatch.setattr(module, "verify_mcp", verify)

    def fake_snapshot(resource, name, namespace, target):
        snapshotted.append(name)
        target.write_text("{}", encoding="utf-8")

    monkeypatch.setattr(module, "snapshot_resource", fake_snapshot)

    parameters = {
        "backendImage": "korenetsacr.azurecr.io/koreoracle@sha256:" + "a" * 64,
        "mcpImage": "korenetsacr.azurecr.io/mcp/koreoracle@sha256:" + "b" * 64,
        "manifestSha256": module.manifest_sha256(ROOT),
        "execute": True,
        "executionIntentObject": {"runbookId": module.RUNBOOK_ID, "movesMoney": False},
    }
    monkeypatch.setenv("KORENET_RUNBOOK_ID", module.RUNBOOK_ID)
    monkeypatch.setenv("KORENET_CONFIRMATION_PHRASE", module.EXPECTED_PHRASE)
    monkeypatch.setenv("KORENET_RUNBOOK_PARAMETERS", json.dumps(parameters))
    monkeypatch.setenv("REPO_ROOT", str(ROOT))
    exit_code = module.main()
    return exit_code, commands, snapshotted


def test_repair_rolls_both_koreoracle_backends(monkeypatch) -> None:
    module = load_module()
    assert module.BACKEND_DEPLOYMENTS == (
        "korenet-akskoreneet-koreoracle",
        "koreoracle",
    )
    exit_code, commands, snapshotted = _execute(monkeypatch, module, lambda: {})
    assert exit_code == 0

    image = "korenetsacr.azurecr.io/koreoracle@sha256:" + "a" * 64
    for backend in module.BACKEND_DEPLOYMENTS:
        assert [
            "kubectl",
            "set",
            "image",
            f"deployment/{backend}",
            f"koreoracle={image}",
            "-n",
            "korenet",
        ] in commands
        assert any(
            c[:2] == ["kubectl", "rollout"] and f"deployment/{backend}" in c
            for c in commands
        ), f"{backend} was never waited on"
        assert backend in snapshotted, f"{backend} would not be rolled back"


def test_repair_rolls_back_every_mutated_backend(monkeypatch) -> None:
    module = load_module()

    def failing_verify():
        raise module.RunbookError("MCP price-feed tool returned an error result")

    exit_code, commands, _ = _execute(monkeypatch, module, failing_verify)
    assert exit_code != 0

    restored = [c[-1] for c in commands if c[:3] == ["kubectl", "apply", "-f"]]
    for backend in module.BACKEND_DEPLOYMENTS:
        assert any(
            Path(path).name == f"backend-{backend}.yaml" for path in restored
        ), f"{backend} was mutated but never restored"
