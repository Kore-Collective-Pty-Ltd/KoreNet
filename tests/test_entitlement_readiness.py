import copy
import importlib.util
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


MODULE = load(
    "entitlement_readiness", ROOT / "Scripts" / "verify_entitlement_readiness.py"
)
GATES = load("golive_gates", ROOT / "Scripts" / "verify_golive_gates_omega777.py")
REGISTRY = yaml.safe_load(MODULE.REGISTRY.read_text(encoding="utf-8"))


def snapshot(consent="", assigned=(), env=None):
    return {
        "application": {
            "scopes": [
                {"value": v, "enabled": True}
                for v in ("KoreNet.Read", "KoreNet.Write", "KoreNet.Execute")
            ],
            "appRoles": [
                {"id": "bob", "value": "KoreNet.Bob.Execute", "enabled": True}
            ],
        },
        "consentGrants": [{"scope": consent}] if consent else [],
        "appRoleAssignments": [
            {"appRoleId": a, "principalType": "User"} for a in assigned
        ],
        "liveEnv": env or {},
    }


def status(snap, capability):
    return next(
        c for c in MODULE.evaluate_capabilities(REGISTRY, snap) if c["id"] == capability
    )["status"]


def test_registry_rejects_grant_semantics_and_unknown_binding():
    MODULE.validate_registry(REGISTRY)
    for mutate in (
        lambda r: r["policy"].update(chatFinancialExecution="ALLOWED"),
        lambda r: r["capabilities"][0].update(binding="KoreNet.Invented"),
        lambda r: r["separationOfDuties"].append(
            ["KoreNet.Execute", "KoreNet.Missing"]
        ),
    ):
        changed = copy.deepcopy(REGISTRY)
        mutate(changed)
        with pytest.raises(ValueError):
            MODULE.validate_registry(changed)


def test_execute_is_not_verified_until_consented_and_bound():
    assert status(snapshot(), "KoreNet.Execute") == "IMPLEMENTED_NOT_DEPLOYED"
    assert (
        status(snapshot(consent="KoreNet.Execute"), "KoreNet.Execute")
        == "IMPLEMENTED_NOT_DEPLOYED"
    )
    bound = snapshot(
        consent="KoreNet.Execute", env={"KORENET_BOB_EXECUTE_ENABLED": "true"}
    )
    assert status(bound, "KoreNet.Execute") == "VERIFIED"
    assert status(snapshot(), "KoreNet.Payments.Initiate") == "BLOCKED"
    assert status(snapshot(), "KoreNet.Operator") == "NOT_VERIFIED"


def pod(env=(), volumes=(), image="img@sha256:a"):
    return {
        "containers": [{"image": image, "env": list(env)}],
        "volumes": list(volumes),
    }


def test_drift_blocks_rollout_when_required_secret_is_missing():
    volumes = [
        {"name": "members", "secret": {"secretName": "members", "optional": False}},
        {"name": "extra", "secret": {"secretName": "extra", "optional": True}},
    ]
    declared = pod([{"name": "A", "value": "1"}], volumes)
    drift = MODULE.evaluate_drift(declared, pod(), set())
    assert drift["status"] == "BLOCKED"
    assert drift["requiredObjectsMissing"] == ["secret/members"]
    drift = MODULE.evaluate_drift(declared, pod(), {("secret", "members")})
    assert drift["status"] == "IMPLEMENTED_NOT_DEPLOYED"
    assert drift["envMissingInLive"] == ["A"]


def test_manifest_created_objects_are_not_reported_missing():
    bundled = MODULE.manifest_objects()
    assert any(
        kind == "configmap" and name.startswith("korenet-native-routing-")
        for kind, name in bundled
    )
    assert ("secret", "usettl-ksscp-member-registry") not in bundled


def log_line(correlation, message, data=None):
    import json

    return json.dumps(
        {
            "source": "runbook-executor",
            "correlationId": correlation,
            "message": message,
            **({"data": data} if data else {}),
        }
    )


def test_g08_requires_authorization_digest_and_completion_for_same_run():
    cid, digest = "c" * 8, "a" * 64
    authorized = log_line(
        cid,
        "Runbook execution AUTHORIZED: RB-X",
        {"runbookId": "RB-X", "parametersSha256": digest},
    )
    completed = log_line(cid, "Runbook execution completed: RB-X")
    assert GATES.runbook_receipts([authorized, "noise", completed]) == [
        {"correlationId": cid, "runbookId": "RB-X", "parametersSha256": digest}
    ]
    assert GATES.runbook_receipts([authorized]) == []
    assert GATES.runbook_receipts([completed]) == []
    assert (
        GATES.runbook_receipts(
            [authorized, log_line("other", "Runbook execution completed: RB-X")]
        )
        == []
    )
    assert (
        GATES.runbook_receipts(
            [authorized, log_line(cid, "Runbook execution failed: RB-X")]
        )
        == []
    )
