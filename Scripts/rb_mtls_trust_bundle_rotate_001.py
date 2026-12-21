#!/usr/bin/env python3
"""Append the recoverable G3 CA to fixed KoreNet ingress trust bundles."""

from __future__ import annotations

import base64
import hashlib
import json
import os
import re
import subprocess
import sys
from dataclasses import dataclass

RUNBOOK_ID = "RB-MTLS-TRUST-BUNDLE-ROTATE-001"
EXPECTED_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
SOURCE = ("cert-manager", "korenet-mtls-ca-g3")
TARGETS = (
    ("korenet", "korenet-client-mtls"),
    ("korenet-copilot", "korenet-client-mtls"),
)
EXPECTED_ACTION = "APPEND_G3_TO_INGRESS_MTLS_TRUST_BUNDLES"
CERT_PATTERN = re.compile(
    rb"-----BEGIN CERTIFICATE-----\s+([A-Za-z0-9+/=\s]+?)"
    rb"-----END CERTIFICATE-----"
)


@dataclass(frozen=True)
class SecretSnapshot:
    namespace: str
    name: str
    secret_type: str
    data: dict[str, str]


def emit(status: str, correlation_id: str, reason: str, **extra: object) -> None:
    print(
        json.dumps(
            {
                "runbookId": RUNBOOK_ID,
                "correlationId": correlation_id,
                "status": status,
                "reason": reason,
                **extra,
            },
            separators=(",", ":"),
        )
    )


def run_kubectl(
    args: list[str], input_text: str | None = None
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["kubectl", *args],
        input=input_text,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )


def certificate_fingerprints(pem_bundle: bytes) -> tuple[str, ...]:
    fingerprints: list[str] = []
    for match in CERT_PATTERN.finditer(pem_bundle):
        der = base64.b64decode(re.sub(rb"\s", b"", match.group(1)), validate=True)
        fingerprints.append(hashlib.sha256(der).hexdigest())
    if not fingerprints:
        raise ValueError("certificate bundle contains no PEM certificates")
    return tuple(fingerprints)


def normalized_certificate(pem_bundle: bytes, fingerprint: str) -> bytes:
    for match in CERT_PATTERN.finditer(pem_bundle):
        block = match.group(0)
        if certificate_fingerprints(block) == (fingerprint,):
            return block.rstrip() + b"\n"
    raise ValueError("expected certificate fingerprint not found")


def get_secret(namespace: str, name: str) -> dict[str, object]:
    result = run_kubectl(["-n", namespace, "get", "secret", name, "-o", "json"])
    if result.returncode != 0:
        raise RuntimeError(f"cannot read Secret {namespace}/{name}: {result.stderr[-300:]}")
    value = json.loads(result.stdout)
    if not isinstance(value.get("data"), dict):
        raise RuntimeError(f"Secret {namespace}/{name} has no data map")
    return value


def snapshot_secret(namespace: str, name: str) -> SecretSnapshot:
    secret = get_secret(namespace, name)
    return SecretSnapshot(
        namespace=namespace,
        name=name,
        secret_type=str(secret.get("type") or "Opaque"),
        data=dict(secret["data"]),
    )


def replace_secret(snapshot: SecretSnapshot, data: dict[str, str]) -> None:
    current = get_secret(snapshot.namespace, snapshot.name)
    metadata = current.get("metadata") or {}
    resource_version = metadata.get("resourceVersion")
    if not resource_version:
        raise RuntimeError(
            f"Secret {snapshot.namespace}/{snapshot.name} has no resourceVersion"
        )
    manifest = {
        "apiVersion": "v1",
        "kind": "Secret",
        "metadata": {
            "name": snapshot.name,
            "namespace": snapshot.namespace,
            "resourceVersion": resource_version,
        },
        "type": snapshot.secret_type,
        "data": data,
    }
    result = run_kubectl(["replace", "-f", "-"], json.dumps(manifest))
    if result.returncode != 0:
        raise RuntimeError(
            f"cannot replace Secret {snapshot.namespace}/{snapshot.name}: "
            f"{result.stderr[-300:]}"
        )


def source_ca(expected_fingerprint: str) -> bytes:
    secret = get_secret(*SOURCE)
    data = secret["data"]
    encoded = data.get("ca.crt") or data.get("tls.crt")
    if not encoded:
        raise RuntimeError(f"source Secret {SOURCE[0]}/{SOURCE[1]} has no CA certificate")
    pem = base64.b64decode(encoded, validate=True)
    return normalized_certificate(pem, expected_fingerprint)


def target_bundle(snapshot: SecretSnapshot) -> bytes:
    encoded = snapshot.data.get("ca.crt")
    if not encoded:
        raise RuntimeError(
            f"target Secret {snapshot.namespace}/{snapshot.name} has no ca.crt"
        )
    return base64.b64decode(encoded, validate=True)


def rotated_data(snapshot: SecretSnapshot, g3_ca: bytes, g3_fingerprint: str) -> dict[str, str]:
    existing = target_bundle(snapshot)
    fingerprints = certificate_fingerprints(existing)
    if g3_fingerprint in fingerprints:
        return snapshot.data
    data = dict(snapshot.data)
    data["ca.crt"] = base64.b64encode(existing.rstrip() + b"\n" + g3_ca).decode("ascii")
    return data


def verify_target(
    snapshot: SecretSnapshot,
    original_fingerprints: tuple[str, ...],
    g3_fingerprint: str,
) -> tuple[str, ...]:
    current = snapshot_secret(snapshot.namespace, snapshot.name)
    fingerprints = certificate_fingerprints(target_bundle(current))
    if not set(original_fingerprints).issubset(fingerprints):
        raise RuntimeError(
            f"legacy trust anchor removed from {snapshot.namespace}/{snapshot.name}"
        )
    if fingerprints.count(g3_fingerprint) != 1:
        raise RuntimeError(
            f"G3 trust anchor count is not one in {snapshot.namespace}/{snapshot.name}"
        )
    return fingerprints


def validate_parameters(parameters: dict[str, object]) -> tuple[bool, str]:
    intent = parameters.get("executionIntentObject")
    if intent != {
        "runbookId": RUNBOOK_ID,
        "requestedAction": EXPECTED_ACTION,
        "movesMoney": False,
    }:
        raise ValueError("executionIntentObject does not match the fixed trust rotation")
    fingerprint = str(parameters.get("g3CertificateSha256") or "").lower()
    if not re.fullmatch(r"[a-f0-9]{64}", fingerprint):
        raise ValueError("g3CertificateSha256 must be a lowercase SHA-256 fingerprint")
    allowed = {"execute", "g3CertificateSha256", "executionIntentObject"}
    unexpected = set(parameters) - allowed
    if unexpected:
        raise ValueError(f"unsupported parameters: {sorted(unexpected)}")
    return parameters.get("execute") is True, fingerprint


def main() -> int:
    correlation_id = os.environ.get("KORENET_CORRELATION_ID", "")
    if os.environ.get("KORENET_RUNBOOK_ID") != RUNBOOK_ID:
        emit("REJECTED", correlation_id, "RUNBOOK_ID_MISMATCH")
        return 2
    if os.environ.get("KORENET_CONFIRMATION_PHRASE") != EXPECTED_PHRASE:
        emit("REJECTED", correlation_id, "CONFIRMATION_PHRASE_MISMATCH")
        return 3
    try:
        parameters = json.loads(os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}"))
        execute, expected_g3 = validate_parameters(parameters)
        g3_ca = source_ca(expected_g3)
        if certificate_fingerprints(g3_ca) != (expected_g3,):
            raise RuntimeError("G3 source fingerprint verification failed")
        snapshots = [snapshot_secret(*target) for target in TARGETS]
        originals = {
            (item.namespace, item.name): certificate_fingerprints(target_bundle(item))
            for item in snapshots
        }
        plan = [
            {
                "target": f"{item.namespace}/{item.name}",
                "existingCertificateCount": len(originals[(item.namespace, item.name)]),
                "g3AlreadyPresent": expected_g3 in originals[(item.namespace, item.name)],
            }
            for item in snapshots
        ]
        if not execute:
            emit("COMPLETED", correlation_id, "DRY_RUN_VALIDATED", mode="DRY_RUN", plan=plan)
            return 0

        changed: list[SecretSnapshot] = []
        try:
            for item in snapshots:
                data = rotated_data(item, g3_ca, expected_g3)
                if data != item.data:
                    replace_secret(item, data)
                    changed.append(item)
                verify_target(item, originals[(item.namespace, item.name)], expected_g3)
        except Exception:
            rollback_failures: list[str] = []
            for item in reversed(changed):
                try:
                    replace_secret(item, item.data)
                    restored = certificate_fingerprints(target_bundle(snapshot_secret(item.namespace, item.name)))
                    if restored != originals[(item.namespace, item.name)]:
                        raise RuntimeError("restored fingerprint sequence differs")
                except Exception as rollback_error:
                    rollback_failures.append(
                        f"{item.namespace}/{item.name}: {type(rollback_error).__name__}"
                    )
            if rollback_failures:
                raise RuntimeError(f"rotation failed and rollback failed: {rollback_failures}")
            raise

        verified = [
            {
                "target": f"{item.namespace}/{item.name}",
                "certificateCount": len(
                    verify_target(item, originals[(item.namespace, item.name)], expected_g3)
                ),
            }
            for item in snapshots
        ]
        emit(
            "COMPLETED",
            correlation_id,
            "G3_TRUST_APPENDED",
            mode="EXECUTE",
            g3CertificateSha256=expected_g3,
            changedTargets=len(changed),
            verified=verified,
        )
        return 0
    except Exception as error:
        emit("FAILED", correlation_id, str(error), errorType=type(error).__name__)
        return 4


if __name__ == "__main__":
    sys.exit(main())