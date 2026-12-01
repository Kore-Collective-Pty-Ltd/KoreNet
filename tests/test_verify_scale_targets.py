from __future__ import annotations

import json
from pathlib import Path

import yaml

from Scripts.verify_scale_targets import (
    check_runbooks,
    check_scale_knobs,
    _extract_knobs,
    _load_instructions,
)

FLOOR = 2

DEPLOYMENT = """apiVersion: apps/v1
kind: Deployment
metadata:
  name: payments-api
  namespace: korenet-prod
spec:
  replicas: {replicas}
"""

HPA = """apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: payments-api
  namespace: korenet-prod
spec:
  minReplicas: {min_replicas}
  maxReplicas: 6
"""


def _knobs(text: str, rel: str = "deploy/k8s/fixture.yaml"):
    return {k.scope_key: k for k in _extract_knobs(rel, text)[0]}


def _sdi(tmp_path: Path, **overrides) -> Path:
    payload = {
        "instructionId": "sdi-20261116-test",
        "issuedBy": {
            "humanIdentity": "bryan.maiden@korenet.cloud",
            "authority": "owner",
        },
        "authenticatedBy": "KoreID session (MFA)",
        "scope": {
            "kind": "workload",
            "namespace": "korenet-prod",
            "selector": "payments-api",
        },
        "requestedReplicas": 1,
        "issuedAt": "2026-11-16T09:00:00Z",
        "reason": "fixture window",
        "expiresAt": None,
        "status": "issued",
    }
    payload.update(overrides)
    path = tmp_path / f"{payload['instructionId']}.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


def test_scale_to_zero_always_fails():
    new = _knobs(DEPLOYMENT.format(replicas=0))
    old = _knobs(DEPLOYMENT.format(replicas=3))
    findings = check_scale_knobs(new, old, [], FLOOR)
    assert any(f.control == "scale.scale-to-zero" for f in findings)


def test_scale_to_zero_new_manifest_fails():
    new = _knobs(DEPLOYMENT.format(replicas=0))
    findings = check_scale_knobs(new, {}, [], FLOOR)
    assert any(f.control == "scale.scale-to-zero" for f in findings)


def test_min_replicas_below_floor_fails():
    new = _knobs(HPA.format(min_replicas=1))
    findings = check_scale_knobs(new, {}, [], FLOOR)
    assert any(f.control == "scale.min-replicas-floor" for f in findings)


def test_min_replicas_at_floor_passes():
    new = _knobs(HPA.format(min_replicas=2))
    assert check_scale_knobs(new, {}, [], FLOOR) == []


def test_reduction_below_floor_without_instruction_fails():
    new = _knobs(DEPLOYMENT.format(replicas=1))
    old = _knobs(DEPLOYMENT.format(replicas=3))
    findings = check_scale_knobs(new, old, [], FLOOR)
    assert any(f.control == "scale.human-only-scale-down" for f in findings)


def test_reduction_above_floor_passes():
    new = _knobs(DEPLOYMENT.format(replicas=2))
    old = _knobs(DEPLOYMENT.format(replicas=5))
    assert check_scale_knobs(new, old, [], FLOOR) == []


def test_reduction_authorised_by_sdi_instruction(tmp_path):
    _sdi(tmp_path)
    instructions, findings = _load_instructions(tmp_path)
    assert findings == []
    assert len(instructions) == 1
    new = _knobs(DEPLOYMENT.format(replicas=1))
    old = _knobs(DEPLOYMENT.format(replicas=3))
    assert check_scale_knobs(new, old, instructions, FLOOR) == []


def test_expired_instruction_does_not_authorise(tmp_path):
    _sdi(tmp_path, expiresAt="2000-01-01T00:00:00Z")
    instructions, findings = _load_instructions(tmp_path)
    assert findings == []  # lapsed artifact is an audit record, not a defect
    assert instructions == []
    new = _knobs(DEPLOYMENT.format(replicas=1))
    old = _knobs(DEPLOYMENT.format(replicas=3))
    assert check_scale_knobs(new, old, instructions, FLOOR)


def test_terminal_status_does_not_authorise(tmp_path):
    _sdi(tmp_path, status="revoked")
    instructions, findings = _load_instructions(tmp_path)
    assert findings == []
    assert instructions == []


def test_agent_issued_instruction_flagged(tmp_path):
    _sdi(
        tmp_path,
        issuedBy={"humanIdentity": "agent:copilot-prime", "authority": "automation"},
    )
    instructions, findings = _load_instructions(tmp_path)
    assert instructions == []
    assert any("not a human identity" in f.detail for f in findings)


def test_scale_gate_format_instruction_authorises(tmp_path):
    payload = {
        "schemaVersion": 1,
        "instructionId": "SCALE-TEST-001",
        "issuedBy": {"upn": "owner@korenet.cloud"},
        "issuedAtUtc": "2026-11-16T09:00:00Z",
        "expiresAtUtc": "2099-01-01T00:00:00Z",
        "action": "scale-down",
        "targets": [
            {"kind": "deployment", "namespace": "korenet-prod", "name": "payments-api"}
        ],
        "approval": {"method": "owner-typed-confirmation", "reference": "CHG-1"},
    }
    (tmp_path / "SCALE-TEST-001.json").write_text(
        json.dumps(payload), encoding="utf-8"
    )
    instructions, findings = _load_instructions(tmp_path)
    assert findings == []
    assert len(instructions) == 1
    new = _knobs(DEPLOYMENT.format(replicas=1))
    old = _knobs(DEPLOYMENT.format(replicas=3))
    assert check_scale_knobs(new, old, instructions, FLOOR) == []


def _write_runbook(tmp_path: Path, name: str, contract: dict, extra: dict | None = None):
    doc = {"runbookId": name, "contract": contract}
    if extra:
        doc.update(extra)
    path = tmp_path / f"{name}.yaml"
    path.write_text(yaml.safe_dump(doc), encoding="utf-8")


MONEY_CONTRACT = {
    "movesMoney": True,
    "observeOnly": False,
    "dryRunByDefault": False,
    "pnrPreflightRequired": True,
    "approvalEnvelopeRequired": True,
    "executionIntentRequired": True,
}


def test_runbook_money_contract_passes(tmp_path):
    _write_runbook(tmp_path, "RB-OK-001", dict(MONEY_CONTRACT))
    findings, scanned = check_runbooks(tmp_path)
    assert scanned == 1
    assert findings == []


def test_runbook_observe_only_flagged(tmp_path):
    contract = dict(MONEY_CONTRACT, observeOnly=True)
    _write_runbook(tmp_path, "RB-BAD-001", contract)
    findings, _ = check_runbooks(tmp_path)
    assert any(f.control == "runbook.shadow-default" for f in findings)


def test_runbook_dry_run_flagged(tmp_path):
    contract = dict(MONEY_CONTRACT, dryRunByDefault=True)
    _write_runbook(tmp_path, "RB-BAD-002", contract)
    findings, _ = check_runbooks(tmp_path)
    assert any(f.control == "runbook.shadow-default" for f in findings)


def test_runbook_legacy_dry_run_alias_flagged(tmp_path):
    contract = dict(MONEY_CONTRACT, dryRunDefault=True)
    _write_runbook(tmp_path, "RB-BAD-003", contract)
    findings, _ = check_runbooks(tmp_path)
    assert any(f.control == "runbook.shadow-default" for f in findings)


def test_runbook_shadow_mode_flagged(tmp_path):
    _write_runbook(
        tmp_path, "RB-BAD-004", dict(MONEY_CONTRACT), extra={"defaultMode": "shadow"}
    )
    findings, _ = check_runbooks(tmp_path)
    assert any(f.control == "runbook.shadow-default" for f in findings)


def test_runbook_missing_gate_flagged(tmp_path):
    contract = dict(MONEY_CONTRACT)
    del contract["executionIntentRequired"]
    _write_runbook(tmp_path, "RB-BAD-005", contract)
    findings, _ = check_runbooks(tmp_path)
    assert any(f.control == "runbook.missing-field" for f in findings)


def test_runbook_disarmed_gate_flagged(tmp_path):
    contract = dict(MONEY_CONTRACT, pnrPreflightRequired=False)
    _write_runbook(tmp_path, "RB-BAD-006", contract)
    findings, _ = check_runbooks(tmp_path)
    assert any(f.control == "runbook.gate-disarmed" for f in findings)


def test_non_money_runbook_untouched(tmp_path):
    _write_runbook(
        tmp_path, "RB-OBSERVE-001", {"movesMoney": False, "observeOnly": True}
    )
    findings, _ = check_runbooks(tmp_path)
    assert findings == []


def test_helm_template_literal_scan():
    template = "spec:\n  replicas: {{ .Values.replicaCount }}\n  minReplicas: 0\n"
    knobs, notes = _extract_knobs("charts/x/templates/dep.yaml", template)
    assert len(knobs) == 1
    assert knobs[0].kind == "min"
    findings = check_scale_knobs({k.scope_key: k for k in knobs}, {}, [], FLOOR)
    assert any(f.control == "scale.min-replicas-floor" for f in findings)
