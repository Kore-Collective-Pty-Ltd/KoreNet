import importlib.util
import json
import pathlib
import subprocess
import uuid

_SPEC = importlib.util.spec_from_file_location(
    "execute_runbook_gated",
    pathlib.Path(__file__).resolve().parents[1]
    / "Scripts"
    / "execute_runbook_gated.py",
)
gated = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(gated)


def _fake_mint_result(correlation_id):
    return json.dumps(
        {
            "correlationId": correlation_id,
            "parameters": {"execute": False},
            "approvalEnvelope": {
                "parametersSha256": "0" * 64,
                "nonce": "n" * 16,
                "expiresAt": "x",
            },
        }
    )


def test_mint_passes_reason_and_correlation_id(monkeypatch):
    captured = {}

    def fake_run(cmd, **kwargs):
        captured["cmd"] = cmd
        cid = cmd[cmd.index("--correlation-id") + 1]
        return subprocess.CompletedProcess(
            cmd, 0, stdout=_fake_mint_result(cid), stderr=""
        )

    monkeypatch.setattr(gated.subprocess, "run", fake_run)
    minted = gated.mint("RB-X-001", {"execute": False}, "why", "cid-1")

    cmd = captured["cmd"]
    assert cmd[cmd.index("--reason") + 1] == "why"
    assert cmd[cmd.index("--correlation-id") + 1] == "cid-1"
    assert minted["correlationId"] == "cid-1"


def test_main_uses_fresh_correlation_id_per_invocation(monkeypatch):
    seen = []

    def fake_mint(runbook_id, parameters, reason, correlation_id):
        seen.append(correlation_id)
        return json.loads(_fake_mint_result(correlation_id))

    monkeypatch.setattr(gated, "mint", fake_mint)
    monkeypatch.setattr(gated, "call_execute", lambda *a, **k: {"ok": True})
    argv = [
        "x",
        "--runbook-id",
        "RB-X-001",
        "--parameters",
        "{}",
        "--confirmation-phrase",
        "CONFIRM RUNBOOK EXECUTION: RB-X-001",
        "--reason",
        "r",
    ]
    for _ in range(2):
        monkeypatch.setattr(gated.sys, "argv", argv)
        assert gated.main() == 0

    assert len(seen) == 2 and seen[0] != seen[1]
    for cid in seen:
        uuid.UUID(cid)
