from __future__ import annotations

import copy
import importlib.util
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "Scripts" / "rb_emirates_tenant_ingress_rollout_001.py"
SPEC = importlib.util.spec_from_file_location(
    "rb_emirates_tenant_ingress_rollout_001", SCRIPT
)
assert SPEC and SPEC.loader
runbook = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(runbook)


def _manifest():
    return yaml.safe_load(runbook.MANIFEST.read_text(encoding="utf-8"))


def _parameters(execute=False):
    return {
        "ingressManifestSha256": runbook.manifest_sha256(),
        "executionIntentObject": {
            "runbookId": runbook.RUNBOOK_ID,
            "requestedAction": runbook.REQUESTED_ACTION,
            "movesMoney": False,
            "financialExecution": False,
            "enablesPaymentRails": False,
            "linksVaults": False,
        },
        "execute": execute,
    }


def _previous():
    value = _manifest()
    value["metadata"]["resourceVersion"] = "10"
    return value


def _preflight(monkeypatch, previous=None):
    previous = previous or _previous()
    monkeypatch.setattr(runbook, "get_ingress", lambda: copy.deepcopy(previous))
    monkeypatch.setattr(
        runbook,
        "explicit_host_owners",
        lambda: {f"{runbook.NAMESPACE}/{runbook.INGRESS_NAME}"},
    )
    monkeypatch.setattr(
        runbook,
        "verify_ready_endpoints",
        lambda: {
            "service": runbook.SERVICE_NAME,
            "servicePort": runbook.SERVICE_PORT,
            "endpointPort": runbook.ENDPOINT_PORT,
            "readyAddressCount": 1,
        },
    )
    monkeypatch.setattr(runbook, "server_side_dry_run", lambda *_args: None)
    return previous


def test_parameters_reject_unknown_and_require_exact_intent():
    runbook.validate_parameters(_parameters())
    unknown = _parameters()
    unknown["namespace"] = "korenet"
    with pytest.raises(runbook.RunbookError, match="Unknown parameters"):
        runbook.validate_parameters(unknown)
    invalid = _parameters()
    invalid["executionIntentObject"]["requestedAction"] = "OTHER"
    with pytest.raises(runbook.RunbookError, match="requestedAction"):
        runbook.validate_parameters(invalid)


def test_manifest_contract_requires_only_fixed_emirates_routes():
    manifest = _manifest()
    runbook.validate_manifest_contract(manifest)
    broken = copy.deepcopy(manifest)
    rule = next(
        item for item in broken["spec"]["rules"] if item["host"] == runbook.HOSTS[0]
    )
    rule["http"]["paths"][0]["backend"]["service"]["name"] = "other"
    with pytest.raises(runbook.RunbookError, match="fixed contract"):
        runbook.validate_manifest_contract(broken)


def test_additive_desired_preserves_unrelated_live_ingress_state():
    reviewed = _manifest()
    previous = copy.deepcopy(reviewed)
    previous["metadata"]["annotations"]["example.test/live-only"] = "preserved"
    previous["spec"]["rules"] = [
        rule for rule in previous["spec"]["rules"] if rule["host"] not in runbook.HOSTS
    ]
    for tls in previous["spec"]["tls"]:
        tls["hosts"] = [host for host in tls["hosts"] if host not in runbook.HOSTS]

    desired = runbook.build_additive_desired(previous, reviewed)

    assert desired["metadata"]["annotations"]["example.test/live-only"] == "preserved"
    assert len(desired["spec"]["rules"]) == len(previous["spec"]["rules"]) + 2
    assert {rule["host"] for rule in desired["spec"]["rules"]} >= set(runbook.HOSTS)
    assert set(desired["spec"]["tls"][0]["hosts"]) >= set(runbook.HOSTS)


def test_additive_desired_rejects_conflicting_existing_emirates_rule():
    reviewed = _manifest()
    previous = copy.deepcopy(reviewed)
    rule = next(
        rule for rule in previous["spec"]["rules"] if rule["host"] == runbook.HOSTS[0]
    )
    rule["http"]["paths"][0]["backend"]["service"]["name"] = "wrong-service"

    with pytest.raises(
        runbook.RunbookError, match="conflicts with the reviewed manifest"
    ):
        runbook.build_additive_desired(previous, reviewed)


def test_comparison_ignores_only_server_managed_last_applied_annotation():
    desired = _manifest()
    after = copy.deepcopy(desired)
    desired["metadata"].setdefault("annotations", {})[
        "kubectl.kubernetes.io/last-applied-configuration"
    ] = "before"
    after["metadata"].setdefault("annotations", {})[
        "kubectl.kubernetes.io/last-applied-configuration"
    ] = "server-normalized"

    assert runbook.comparable_resource(after) == runbook.comparable_resource(desired)

    after["metadata"]["annotations"]["nginx.ingress.kubernetes.io/limit-rps"] = "999"
    assert runbook.comparable_resource(after) != runbook.comparable_resource(desired)


def test_dry_run_never_mutates(monkeypatch):
    _preflight(monkeypatch)
    monkeypatch.setattr(
        runbook, "replace_ingress", lambda *_args: pytest.fail("must not mutate")
    )
    assert runbook.rollout(_parameters()) == 0


def test_success_replaces_existing_and_verifies_public(monkeypatch):
    previous = _preflight(monkeypatch)
    state = {"ingress": copy.deepcopy(previous)}
    monkeypatch.setattr(runbook, "get_ingress", lambda: copy.deepcopy(state["ingress"]))
    monkeypatch.setattr(
        runbook,
        "replace_ingress",
        lambda document, version: state.update({"ingress": copy.deepcopy(document)}),
    )
    monkeypatch.setattr(
        runbook,
        "verify_public_with_retry",
        lambda: {host: {} for host in runbook.HOSTS},
    )
    assert runbook.rollout(_parameters(execute=True)) == 0


def test_success_rechecks_endpoint_readiness_after_replace(monkeypatch):
    previous = _preflight(monkeypatch)
    state = {"ingress": copy.deepcopy(previous), "endpointChecks": 0}
    monkeypatch.setattr(runbook, "get_ingress", lambda: copy.deepcopy(state["ingress"]))
    monkeypatch.setattr(
        runbook,
        "replace_ingress",
        lambda document, _version: state.update({"ingress": copy.deepcopy(document)}),
    )

    def endpoints():
        state["endpointChecks"] += 1
        return {
            "service": runbook.SERVICE_NAME,
            "servicePort": runbook.SERVICE_PORT,
            "endpointPort": runbook.ENDPOINT_PORT,
            "readyAddressCount": 1,
        }

    monkeypatch.setattr(runbook, "verify_ready_endpoints", endpoints)
    monkeypatch.setattr(
        runbook,
        "verify_public_with_retry",
        lambda: {host: {} for host in runbook.HOSTS},
    )

    assert runbook.rollout(_parameters(execute=True)) == 0
    assert state["endpointChecks"] == 2


def test_ready_endpoints_accept_service_port_80_to_target_port_8080(monkeypatch):
    monkeypatch.setattr(
        runbook,
        "kubectl_json",
        lambda _args: {
            "items": [
                {
                    "endpoints": [
                        {
                            "conditions": {"ready": True},
                            "addresses": ["10.224.23.37"],
                        }
                    ],
                    "ports": [{"port": 8080}],
                }
            ]
        },
    )

    evidence = runbook.verify_ready_endpoints()

    assert evidence == {
        "service": "korenet-portal",
        "servicePort": 80,
        "endpointPort": 8080,
        "readyAddressCount": 1,
    }


def test_ready_endpoints_reject_service_port_in_endpoint_slice(monkeypatch):
    monkeypatch.setattr(
        runbook,
        "kubectl_json",
        lambda _args: {
            "items": [
                {
                    "endpoints": [
                        {"conditions": {"ready": True}, "addresses": ["10.0.0.1"]}
                    ],
                    "ports": [{"port": 80}],
                }
            ]
        },
    )

    with pytest.raises(runbook.RunbookError, match="target on port 8080"):
        runbook.verify_ready_endpoints()


def test_owner_conflict_is_rejected_before_mutation(monkeypatch):
    _preflight(monkeypatch)
    monkeypatch.setattr(
        runbook, "explicit_host_owners", lambda: {"default/korenet-cloud-wildcard"}
    )
    monkeypatch.setattr(
        runbook, "replace_ingress", lambda *_args: pytest.fail("must not mutate")
    )
    with pytest.raises(runbook.RunbookError, match="Unexpected explicit"):
        runbook.rollout(_parameters(execute=True))


@pytest.mark.parametrize(
    ("response", "message"),
    [
        ((302, "", "/signin"), "without redirect"),
        ((401, "vault credentials", ""), "protected payload"),
    ],
)
def test_public_verification_rejects_status_redirect_or_leak(
    monkeypatch, response, message
):
    monkeypatch.setattr(runbook, "http_get", lambda *_args: response)
    with pytest.raises(runbook.RunbookError, match=message):
        runbook.verify_public()


def test_public_verification_retry_budget_covers_measured_nginx_reload(monkeypatch):
    calls = 0
    sleeps = []

    def verify():
        nonlocal calls
        calls += 1
        if calls < runbook.PUBLIC_VERIFY_ATTEMPTS:
            raise runbook.RunbookError("ingress controller still converging")
        return {
            host: {path: 401 for path in runbook.PUBLIC_PATHS} for host in runbook.HOSTS
        }

    monkeypatch.setattr(runbook, "verify_public", verify)
    monkeypatch.setattr(runbook.time, "sleep", sleeps.append)

    evidence = runbook.verify_public_with_retry()

    assert evidence[runbook.HOSTS[0]][runbook.PUBLIC_PATHS[0]] == 401
    assert calls == 25
    assert sleeps == [5] * 24
    assert sum(sleeps) == 120


def test_public_verification_retry_remains_fail_closed_after_budget(monkeypatch):
    monkeypatch.setattr(
        runbook,
        "verify_public",
        lambda: (_ for _ in ()).throw(runbook.RunbookError("not converged")),
    )
    monkeypatch.setattr(runbook.time, "sleep", lambda _seconds: None)

    with pytest.raises(runbook.RunbookError, match="failed after 25 attempts"):
        runbook.verify_public_with_retry()


def test_post_mutation_failure_rolls_back_and_preserves_original(monkeypatch):
    previous = _preflight(monkeypatch)
    state = {"ingress": copy.deepcopy(previous)}
    monkeypatch.setattr(runbook, "get_ingress", lambda: copy.deepcopy(state["ingress"]))

    def replace(document, version):
        updated = copy.deepcopy(document)
        updated.setdefault("metadata", {})["resourceVersion"] = str(int(version) + 1)
        state["ingress"] = updated

    monkeypatch.setattr(runbook, "replace_ingress", replace)
    monkeypatch.setattr(
        runbook,
        "verify_public_with_retry",
        lambda: (_ for _ in ()).throw(runbook.RunbookError("public failed")),
    )
    with pytest.raises(runbook.RunbookError, match="public failed") as caught:
        runbook.rollout(_parameters(execute=True))
    assert '"verified": true' in str(caught.value)
    assert runbook.content_hash(state["ingress"]) == runbook.content_hash(previous)


def test_rollback_failure_is_evidence_not_replacement_error(monkeypatch):
    previous = _preflight(monkeypatch)
    monkeypatch.setattr(runbook, "get_ingress", lambda: copy.deepcopy(previous))
    calls = 0

    def replace(document, version):
        nonlocal calls
        calls += 1
        if calls > 1:
            raise runbook.RunbookError("restore failed")

    monkeypatch.setattr(runbook, "replace_ingress", replace)
    monkeypatch.setattr(
        runbook,
        "verify_public_with_retry",
        lambda: (_ for _ in ()).throw(runbook.RunbookError("original public failure")),
    )
    with pytest.raises(runbook.RunbookError, match="original public failure") as caught:
        runbook.rollout(_parameters(execute=True))
    assert "restore failed" in str(caught.value)
