from __future__ import annotations

import json
import sys
import uuid
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml

SENSITIVE_ENV_MARKERS = ("SECRET", "PASSWORD", "TOKEN", "KEY", "CONNECTION_STRING")


def _is_runbook_kill_switch_literal(name: str, value: str) -> bool:
    """RUNBOOK_DISABLE_<runbookId> names embed the runbook ID verbatim, which may
    contain a sensitive marker (e.g. ..._SECRET_PROVISION) without being a secret.
    Exempt them only when the value is strictly boolean, so no real secret literal
    can hide behind the exemption.
    """
    return name.startswith("RUNBOOK_DISABLE_") and value in ("true", "false")


def _is_non_secret_config_literal(name: str, value: str) -> bool:
    """Boolean flags are configuration, never secret material. File-reference
    variables (``*_FILE``/``*_PATH``/``*_DIR``) whose value is an absolute path
    point at mounted secret material rather than embedding it - the mounted-file
    pattern is the correct secretless posture this control exists to enforce.
    """
    if value in ("true", "false"):
        return True
    return name.upper().endswith(("_FILE", "_PATH", "_DIR")) and value.startswith("/")


@dataclass(frozen=True)
class Finding:
    control: str
    status: str
    detail: str


def _load_yaml(path: Path) -> dict[str, Any]:
    docs = [
        doc
        for doc in yaml.safe_load_all(path.read_text(encoding="utf-8"))
        if isinstance(doc, dict)
    ]
    loaded = next(
        (doc for doc in docs if doc.get("kind") == "Deployment"),
        docs[0] if docs else None,
    )
    if not isinstance(loaded, dict):
        raise ValueError(f"{path} must contain a YAML object")
    return loaded


def _environment(deployment: dict[str, Any]) -> dict[str, dict[str, Any]]:
    containers = deployment["spec"]["template"]["spec"]["containers"]
    executor = next(
        item for item in containers if item.get("name") == "mcp-runbook-executor"
    )
    return {
        item["name"]: item
        for item in executor.get("env", [])
        if isinstance(item, dict) and "name" in item
    }


def _executor_container(deployment: dict[str, Any]) -> dict[str, Any]:
    containers = deployment["spec"]["template"]["spec"]["containers"]
    return next(
        item for item in containers if item.get("name") == "mcp-runbook-executor"
    )


def validate_phase0(deployment_path: Path, hpa_path: Path) -> list[Finding]:
    deployment = _load_yaml(deployment_path)
    hpa = _load_yaml(hpa_path)
    environment = _environment(deployment)
    findings: list[Finding] = []

    freeze = environment.get("KORENET_CHANGE_FREEZE", {}).get("value")
    findings.append(
        Finding(
            "phase0.change-freeze-disabled",
            "PASS" if freeze != "true" else "FAIL",
            f"value={freeze!r}",
        )
    )

    registry_ref = (
        environment.get("KORENET_TRUSTED_AUTHORITY_REGISTRY_JSON", {})
        .get("valueFrom", {})
        .get("secretKeyRef", {})
    )
    registry_valid = (
        registry_ref.get("name") == "korenet-trusted-authorities"
        and registry_ref.get("key") == "registry-json"
        and registry_ref.get("optional") is not True
    )
    findings.append(
        Finding(
            "phase0.authority-registry-required",
            "PASS" if registry_valid else "FAIL",
            str(registry_ref),
        )
    )

    nonce_endpoint = environment.get("KORENET_APPROVAL_NONCE_TABLE_ENDPOINT", {}).get(
        "value"
    )
    nonce_table = environment.get("KORENET_APPROVAL_NONCE_TABLE_NAME", {}).get("value")
    nonce_valid = (
        isinstance(nonce_endpoint, str)
        and nonce_endpoint.startswith("https://")
        and nonce_endpoint.endswith(".table.core.windows.net")
        and nonce_table == "RunbookApprovalNonces"
    )
    findings.append(
        Finding(
            "phase0.durable-replay-store",
            "PASS" if nonce_valid else "FAIL",
            f"endpoint={nonce_endpoint!r}; table={nonce_table!r}",
        )
    )

    pnr_disabled = environment.get("PNR_PREFLIGHT_DISABLED", {}).get("value")
    findings.append(
        Finding(
            "phase0.pnr-fail-closed",
            "PASS" if pnr_disabled != "true" else "FAIL",
            f"PNR_PREFLIGHT_DISABLED={pnr_disabled!r}",
        )
    )

    sensitive_literals = sorted(
        name
        for name, item in environment.items()
        if any(marker in name.upper() for marker in SENSITIVE_ENV_MARKERS)
        and isinstance(item.get("value"), str)
        and item.get("value")
        and not _is_runbook_kill_switch_literal(name, item["value"])
        and not _is_non_secret_config_literal(name, item["value"])
    )
    findings.append(
        Finding(
            "phase0.no-sensitive-env-literals",
            "FAIL" if sensitive_literals else "PASS",
            "sensitive literal env names=" + repr(sensitive_literals),
        )
    )

    # The canonical API verifier resolves LICK__HmacKey from the
    # korenet-secrets/UNIVERSAL_LICK_HMAC_KEY binding. The executor must bind
    # that same logical key, not the stale standalone kore-lick-hmac secret.
    # This is a manifest check only; live key provenance/equality is a separate
    # deployment readiness check. No secret material is read here.
    lick_entries = [
        item
        for item in _executor_container(deployment).get("env", [])
        if isinstance(item, dict) and item.get("name") == "KORE_LICK_HMAC_KEY"
    ]
    lick_env = lick_entries[0] if len(lick_entries) == 1 else {}
    lick_ref = lick_env.get("valueFrom", {}).get("secretKeyRef", {})
    lick_ref_valid = (
        len(lick_entries) == 1
        and lick_env.get("value") in (None, "")
        and lick_ref.get("name") == "korenet-secrets"
        and lick_ref.get("key") == "UNIVERSAL_LICK_HMAC_KEY"
        and ("optional" not in lick_ref or lick_ref["optional"] is False)
    )
    findings.append(
        Finding(
            "phase0.lick-key-required",
            "PASS" if lick_ref_valid else "FAIL",
            str(lick_ref),
        )
    )

    pod_spec = deployment["spec"]["template"]["spec"]
    volume = next(
        (
            item
            for item in pod_spec.get("volumes", [])
            if item.get("name") == "runbook-executor-kv"
        ),
        None,
    )
    mount = next(
        (
            item
            for item in _executor_container(deployment).get("volumeMounts", [])
            if item.get("name") == "runbook-executor-kv"
        ),
        None,
    )
    csi_valid = (
        isinstance(volume, dict)
        and volume.get("csi", {}).get("driver") == "secrets-store.csi.k8s.io"
        and volume.get("csi", {}).get("volumeAttributes", {}).get("secretProviderClass")
        == "runbook-executor-governance"
        and isinstance(mount, dict)
        and mount.get("readOnly") is True
    )
    findings.append(
        Finding(
            "phase0.key-vault-csi-required",
            "PASS" if csi_valid else "FAIL",
            f"volume={volume is not None}; mount={mount is not None}",
        )
    )

    min_replicas = hpa.get("spec", {}).get("minReplicas")
    findings.append(
        Finding(
            "phase0.multi-replica-posture",
            "PASS" if isinstance(min_replicas, int) and min_replicas >= 2 else "FAIL",
            f"minReplicas={min_replicas!r}",
        )
    )
    return findings


def main() -> int:
    correlation_id = str(uuid.uuid4())
    try:
        findings = validate_phase0(
            Path("deploy/k8s/mcp-runbook-executor/deployment.yaml"),
            Path("deploy/k8s/mcp-runbook-executor/hpa.yaml"),
        )
    except (
        OSError,
        KeyError,
        StopIteration,
        TypeError,
        ValueError,
        yaml.YAMLError,
    ) as error:
        findings = [Finding("phase0.contract-readable", "FAIL", str(error))]
    failed = [finding for finding in findings if finding.status == "FAIL"]
    print(
        json.dumps(
            {
                "correlationId": correlation_id,
                "causationId": correlation_id,
                "timestampUtc": datetime.now(timezone.utc).isoformat(),
                "eventType": "phase0.containment.validated",
                "severity": "CRITICAL" if failed else "INFO",
                "source": "Scripts/validate_phase0_containment.py",
                "status": "FAIL" if failed else "PASS",
                "findings": [asdict(finding) for finding in findings],
            },
            indent=2,
        )
    )
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
