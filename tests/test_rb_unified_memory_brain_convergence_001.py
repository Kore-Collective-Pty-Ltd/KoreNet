from __future__ import annotations

import json
from pathlib import Path

from Scripts import rb_unified_memory_brain_convergence_001 as runbook

ROOT = Path(__file__).resolve().parents[1]
CORRELATION_ID = "22222222-2222-4222-8222-222222222222"


def image_map() -> dict[str, str]:
    return {
        server: f"korenetsacr.azurecr.io/mcp/{server}@sha256:{index:064x}"
        for index, server in enumerate(runbook.SERVERS, start=1)
    }


def parameters(**overrides: object) -> dict[str, object]:
    result: dict[str, object] = {
        "sourceSha": "a" * 40,
        "manifestSha256": "b" * 64,
        "images": image_map(),
        "executionIntentObject": {
            "runbookId": runbook.RUNBOOK_ID,
            "requestedAction": "CONVERGE_UNIFIED_MEMORY_BRAIN_LAYER",
            "movesMoney": False,
        },
        "execute": False,
    }
    result.update(overrides)
    return result


def configure(monkeypatch, value: dict[str, object]) -> None:
    monkeypatch.setenv("KORENET_RUNBOOK_ID", runbook.RUNBOOK_ID)
    monkeypatch.setenv("KORENET_CONFIRMATION_PHRASE", runbook.EXPECTED_PHRASE)
    monkeypatch.setenv("KORENET_CORRELATION_ID", CORRELATION_ID)
    monkeypatch.setenv("KORENET_RUNBOOK_PARAMETERS", json.dumps(value))


def test_dry_run_accepts_exact_eleven_server_map(monkeypatch):
    configure(monkeypatch, parameters())
    assert runbook.main() == 0


def test_rejects_partial_image_map(monkeypatch):
    images = image_map()
    images.pop("vectormesh")
    configure(monkeypatch, parameters(images=images))
    assert runbook.main() == 5


def test_rejects_mutable_image(monkeypatch):
    images = image_map()
    images["memory"] = "korenetsacr.azurecr.io/mcp/memory:latest"
    configure(monkeypatch, parameters(images=images))
    assert runbook.main() == 5


def test_rejects_cross_server_digest_binding(monkeypatch):
    images = image_map()
    images["memory"] = images["genesis"]
    configure(monkeypatch, parameters(images=images))
    assert runbook.main() == 5


def test_workflow_has_shared_memory_preflight_and_reverse_rollback():
    workflow = (ROOT / ".github/workflows/unified-memory-brain-convergence.yml").read_text(encoding="utf-8")
    for required in [
        "mcp-brain-db", "mcp-vectormesh-db", "mcp-signing-ed25519",
        "tac /tmp/brain-rolled", "rollout status", "/proxy/readyz", "Verify PNR",
    ]:
        assert required in workflow
    assert "AZURE_CONFIG_DIR: ${{ github.workspace }}/.azure-${{ github.run_id }}-${{ github.run_attempt }}" in workflow