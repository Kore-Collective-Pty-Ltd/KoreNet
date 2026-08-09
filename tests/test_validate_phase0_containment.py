from __future__ import annotations

from pathlib import Path

import yaml

from Scripts.validate_phase0_containment import validate_phase0


def _write_contract(
    tmp_path: Path,
    *,
    freeze: str = "false",
    registry_optional: bool = False,
    sensitive_literal: bool = False,
) -> tuple[Path, Path]:
    deployment_path = tmp_path / "deployment.yaml"
    deployment_path.write_text(yaml.safe_dump({
        "spec": {"template": {"spec": {"containers": [{
            "name": "mcp-runbook-executor",
            "volumeMounts": [{"name": "runbook-executor-kv", "mountPath": "/mnt/runbook-executor-kv", "readOnly": True}],
            "env": [
                {"name": "KORENET_CHANGE_FREEZE", "value": freeze},
                {"name": "KORENET_TRUSTED_AUTHORITY_REGISTRY_JSON", "valueFrom": {"secretKeyRef": {
                    "name": "korenet-trusted-authorities", "key": "registry-json", "optional": registry_optional,
                }}},
                {"name": "KORENET_APPROVAL_NONCE_TABLE_ENDPOINT", "value": "https://koreconfigsa.table.core.windows.net"},
                {"name": "KORENET_APPROVAL_NONCE_TABLE_NAME", "value": "RunbookApprovalNonces"},
                {"name": "KORE_LICK_HMAC_KEY", "valueFrom": {"secretKeyRef": {
                    "name": "kore-lick-hmac", "key": "KORE_LICK_HMAC_KEY",
                }}},
                *([{"name": "KORE_LICK_HMAC_KEY", "value": "unsafe-literal"}] if sensitive_literal else []),
            ],
        }], "volumes": [{"name": "runbook-executor-kv", "csi": {
            "driver": "secrets-store.csi.k8s.io",
            "readOnly": True,
            "volumeAttributes": {"secretProviderClass": "runbook-executor-governance"},
        }}]}}},
    }), encoding="utf-8")
    hpa_path = tmp_path / "hpa.yaml"
    hpa_path.write_text(yaml.safe_dump({"spec": {"minReplicas": 2}}), encoding="utf-8")
    return deployment_path, hpa_path


def test_accepts_complete_phase0_contract(tmp_path: Path) -> None:
    deployment, hpa = _write_contract(tmp_path)
    assert all(item.status == "PASS" for item in validate_phase0(deployment, hpa))


def test_rejects_reactivated_freeze(tmp_path: Path) -> None:
    deployment, hpa = _write_contract(tmp_path, freeze="true")
    findings = validate_phase0(deployment, hpa)
    assert any(
        item.control == "phase0.change-freeze-disabled" and item.status == "FAIL"
        for item in findings
    )


def test_rejects_optional_authority_registry(tmp_path: Path) -> None:
    deployment, hpa = _write_contract(tmp_path, registry_optional=True)
    findings = validate_phase0(deployment, hpa)
    assert any(item.control == "phase0.authority-registry-required" and item.status == "FAIL" for item in findings)


def test_rejects_sensitive_literal_environment_values(tmp_path: Path) -> None:
    deployment, hpa = _write_contract(tmp_path, sensitive_literal=True)
    findings = validate_phase0(deployment, hpa)
    assert any(item.control == "phase0.no-sensitive-env-literals" and item.status == "FAIL" for item in findings)