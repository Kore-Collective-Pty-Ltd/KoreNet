from __future__ import annotations

import copy
import importlib.util
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "Scripts" / "rb_abnamro_route_repair_001.py"
SPEC = importlib.util.spec_from_file_location("rb_abnamro_route_repair_001", SCRIPT)
assert SPEC and SPEC.loader
runbook = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(runbook)


def _manifest():
    return yaml.safe_load(runbook.MANIFEST.read_text(encoding="utf-8"))


def _parameters(execute=False):
    return {
        "ingressManifestSha256": runbook.manifest_sha256(),
        "executionIntentObject": {"action": "repair-abnamro-routes"},
        "execute": execute,
    }


def test_manifest_contract_is_exact():
    runbook.validate_manifest_contract(_manifest())


@pytest.mark.parametrize("host_index", [0, 1])
def test_account_information_route_is_required_on_each_host(host_index):
    manifest = _manifest()
    rule = manifest["spec"]["rules"][host_index]
    rule["http"]["paths"] = [
        route
        for route in rule["http"]["paths"]
        if route["path"] != "/api/v1/abnamro/account-information"
    ]

    with pytest.raises(runbook.RunbookError, match="fixed contract"):
        runbook.validate_manifest_contract(manifest)


def test_parameters_require_bound_manifest_and_intent():
    runbook.validate_parameters(_parameters())
    with pytest.raises(runbook.RunbookError, match="executionIntentObject"):
        runbook.validate_parameters(
            {"ingressManifestSha256": runbook.manifest_sha256()}
        )
    with pytest.raises(runbook.RunbookError, match="hash mismatch"):
        runbook.validate_parameters(
            {
                "ingressManifestSha256": "0" * 64,
                "executionIntentObject": {"action": "repair"},
            }
        )


def test_dry_run_never_applies_ingress(monkeypatch):
    calls = []
    monkeypatch.setattr(runbook, "server_side_dry_run", lambda: calls.append("dry-run"))
    monkeypatch.setattr(runbook, "explicit_host_owners", lambda: set())
    monkeypatch.setattr(
        runbook,
        "verify_ready_endpoints",
        lambda service, port: {
            "service": service,
            "port": port,
            "readyAddressCount": 1,
        },
    )
    monkeypatch.setattr(runbook, "get_ingress", lambda: None)
    monkeypatch.setattr(
        runbook,
        "apply_ingress",
        lambda *_args: (_ for _ in ()).throw(AssertionError("must not apply")),
    )

    assert runbook.repair(_parameters()) == 0
    assert calls == ["dry-run"]


def test_public_failure_restores_exact_previous_ingress(monkeypatch):
    previous = _manifest()
    previous["metadata"]["resourceVersion"] = "10"
    state = {"ingress": copy.deepcopy(previous)}
    monkeypatch.setattr(runbook, "server_side_dry_run", lambda: None)
    monkeypatch.setattr(
        runbook,
        "explicit_host_owners",
        lambda: {f"{runbook.NAMESPACE}/{runbook.INGRESS_NAME}"},
    )
    monkeypatch.setattr(
        runbook,
        "verify_ready_endpoints",
        lambda service, port: {
            "service": service,
            "port": port,
            "readyAddressCount": 1,
        },
    )
    monkeypatch.setattr(runbook, "get_ingress", lambda: copy.deepcopy(state["ingress"]))
    monkeypatch.setattr(
        runbook,
        "apply_ingress",
        lambda desired, _previous: state.update({"ingress": copy.deepcopy(desired)}),
    )
    rollback_calls = []

    def restore(snapshot):
        rollback_calls.append(copy.deepcopy(snapshot))
        state["ingress"] = copy.deepcopy(snapshot)

    monkeypatch.setattr(runbook, "rollback", restore)
    monkeypatch.setattr(
        runbook,
        "verify_public_with_retry",
        lambda: (_ for _ in ()).throw(runbook.RunbookError("public failed")),
    )

    with pytest.raises(runbook.RunbookError, match=r"rollback errors=\[\]"):
        runbook.repair(_parameters(execute=True))
    assert rollback_calls == [previous]
    assert state["ingress"] == previous


def test_public_verification_retries_then_succeeds(monkeypatch):
    calls = []
    attempts = 0

    def verify():
        nonlocal attempts
        attempts += 1
        calls.append("verify")
        if attempts < 3:
            raise runbook.RunbookError("nginx not ready")
        return {"abnamro.korenet.cloud": {"healthStatus": 200}}

    monkeypatch.setattr(runbook, "verify_public", verify)
    monkeypatch.setattr(runbook.time, "sleep", lambda seconds: calls.append(seconds))

    result = runbook.verify_public_with_retry(attempts=3, delay_seconds=0)

    assert result["abnamro.korenet.cloud"]["healthStatus"] == 200
    assert calls == ["verify", 0, "verify", 0, "verify"]


def test_direct_invocation_requires_executor_gate(monkeypatch):
    monkeypatch.delenv("KORENET_RUNBOOK_ID", raising=False)
    monkeypatch.delenv("KORENET_CONFIRMATION_PHRASE", raising=False)
    with pytest.raises(runbook.RunbookError, match="KORENET_RUNBOOK_ID"):
        runbook.main()
