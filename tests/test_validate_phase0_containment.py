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
    env = [
        {"name": "KORENET_CHANGE_FREEZE", "value": freeze},
        {
            "name": "KORENET_TRUSTED_AUTHORITY_REGISTRY_JSON",
            "valueFrom": {
                "secretKeyRef": {
                    "name": "korenet-trusted-authorities",
                    "key": "registry-json",
                    "optional": registry_optional,
                }
            },
        },
        {
            "name": "KORENET_APPROVAL_NONCE_TABLE_ENDPOINT",
            "value": "https://koreconfigsa.table.core.windows.net",
        },
        {
            "name": "KORENET_APPROVAL_NONCE_TABLE_NAME",
            "value": "RunbookApprovalNonces",
        },
        {
            "name": "KORE_LICK_HMAC_KEY",
            "valueFrom": {
                "secretKeyRef": {
                    "name": "korenet-secrets",
                    "key": "UNIVERSAL_LICK_HMAC_KEY",
                }
            },
        },
    ]
    if sensitive_literal:
        env.append({"name": "KORE_LICK_HMAC_KEY", "value": "unsafe-literal"})
    container = {
        "name": "mcp-runbook-executor",
        "volumeMounts": [
            {
                "name": "runbook-executor-kv",
                "mountPath": "/mnt/runbook-executor-kv",
                "readOnly": True,
            }
        ],
        "env": env,
    }
    volume = {
        "name": "runbook-executor-kv",
        "csi": {
            "driver": "secrets-store.csi.k8s.io",
            "readOnly": True,
            "volumeAttributes": {
                "secretProviderClass": "runbook-executor-governance",
            },
        },
    }
    pod_spec = {"containers": [container], "volumes": [volume]}
    deployment_path.write_text(
        yaml.safe_dump({"spec": {"template": {"spec": pod_spec}}}), encoding="utf-8"
    )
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
    assert any(
        item.control == "phase0.authority-registry-required" and item.status == "FAIL"
        for item in findings
    )


def test_rejects_sensitive_literal_environment_values(tmp_path: Path) -> None:
    deployment, hpa = _write_contract(tmp_path, sensitive_literal=True)
    findings = validate_phase0(deployment, hpa)
    assert any(
        item.control == "phase0.no-sensitive-env-literals" and item.status == "FAIL"
        for item in findings
    )


def _write_contract_with_extra_env(
    tmp_path: Path, name: str, value: str
) -> tuple[Path, Path]:
    deployment, hpa = _write_contract(tmp_path)
    doc = yaml.safe_load(deployment.read_text(encoding="utf-8"))
    doc["spec"]["template"]["spec"]["containers"][0]["env"].append(
        {"name": name, "value": value}
    )
    deployment.write_text(yaml.safe_dump(doc), encoding="utf-8")
    return deployment, hpa


def test_accepts_runbook_kill_switch_whose_id_embeds_a_sensitive_marker(
    tmp_path: Path,
) -> None:
    # RUNBOOK_DISABLE_<runbookId> embeds the runbook ID verbatim; a runbook that
    # provisions secrets (e.g. RB-INVESTEC-PB-SECRET-PROVISION-001) yields a
    # boolean kill-switch name containing "SECRET" without being a secret itself.
    deployment, hpa = _write_contract_with_extra_env(
        tmp_path, "RUNBOOK_DISABLE_INVESTEC_PB_SECRET_PROVISION", "false"
    )
    findings = validate_phase0(deployment, hpa)
    assert all(item.status == "PASS" for item in findings)


def test_rejects_non_boolean_literal_even_under_runbook_disable_prefix(
    tmp_path: Path,
) -> None:
    # The exemption must not become a smuggling channel: a non-boolean value
    # under the same prefix still fails the check.
    deployment, hpa = _write_contract_with_extra_env(
        tmp_path,
        "RUNBOOK_DISABLE_INVESTEC_PB_SECRET_PROVISION",
        "sk_live_not_a_boolean",
    )
    findings = validate_phase0(deployment, hpa)
    assert any(
        item.control == "phase0.no-sensitive-env-literals" and item.status == "FAIL"
        for item in findings
    )


def _lick_control(deployment: Path, hpa: Path):
    return next(
        finding
        for finding in validate_phase0(deployment, hpa)
        if finding.control == "phase0.lick-key-required"
    )


def test_lick_binding_requires_current_canonical_secret(tmp_path: Path) -> None:
    deployment, hpa = _write_contract(tmp_path)
    assert _lick_control(deployment, hpa).status == "PASS"
    doc = yaml.safe_load(deployment.read_text(encoding="utf-8"))
    entries = doc["spec"]["template"]["spec"]["containers"][0]["env"]
    lick = next(item for item in entries if item["name"] == "KORE_LICK_HMAC_KEY")
    ref = lick["valueFrom"]["secretKeyRef"]
    for incorrect_ref in (
        {"name": "kore-lick-hmac", "key": "KORE_LICK_HMAC_KEY"},
        {"name": "korenet-secrets", "key": "OTHER_KEY"},
        {"name": "other-secret", "key": "UNIVERSAL_LICK_HMAC_KEY"},
        {"name": "korenet-secrets", "key": "UNIVERSAL_LICK_HMAC_KEY", "optional": True},
    ):
        lick["valueFrom"]["secretKeyRef"] = incorrect_ref
        deployment.write_text(yaml.safe_dump(doc), encoding="utf-8")
        assert _lick_control(deployment, hpa).status == "FAIL"
    lick["valueFrom"]["secretKeyRef"] = ref
    entries.append(dict(lick))
    deployment.write_text(yaml.safe_dump(doc), encoding="utf-8")
    assert _lick_control(deployment, hpa).status == "FAIL"
    entries.remove(lick)
    entries.remove(lick)
    deployment.write_text(yaml.safe_dump(doc), encoding="utf-8")
    assert _lick_control(deployment, hpa).status == "FAIL"
