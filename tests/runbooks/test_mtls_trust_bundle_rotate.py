from __future__ import annotations

import base64
import importlib.util
import sys
from pathlib import Path

import pytest


def load_runbook():
    path = Path(__file__).resolve().parents[2] / "Scripts/rb_mtls_trust_bundle_rotate_001.py"
    spec = importlib.util.spec_from_file_location("mtls_trust_rotate", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def pem(payload: bytes) -> bytes:
    encoded = base64.b64encode(payload)
    return b"-----BEGIN CERTIFICATE-----\n" + encoded + b"\n-----END CERTIFICATE-----\n"


def snapshot(runbook, bundle: bytes):
    return runbook.SecretSnapshot(
        namespace="korenet",
        name="korenet-client-mtls",
        secret_type="Opaque",
        data={"ca.crt": base64.b64encode(bundle).decode("ascii")},
    )


def test_rotation_preserves_legacy_certificates_and_appends_g3_once() -> None:
    runbook = load_runbook()
    legacy = pem(b"legacy-g2") + pem(b"legacy-superadmin")
    g3 = pem(b"recoverable-g3")
    g3_fingerprint = runbook.certificate_fingerprints(g3)[0]

    first = runbook.rotated_data(snapshot(runbook, legacy), g3, g3_fingerprint)
    first_bundle = base64.b64decode(first["ca.crt"])
    second = runbook.rotated_data(snapshot(runbook, first_bundle), g3, g3_fingerprint)

    assert runbook.certificate_fingerprints(first_bundle) == (
        *runbook.certificate_fingerprints(legacy),
        g3_fingerprint,
    )
    assert second == snapshot(runbook, first_bundle).data


def test_parameters_reject_target_overrides() -> None:
    runbook = load_runbook()
    parameters = {
        "g3CertificateSha256": "a" * 64,
        "executionIntentObject": {
            "runbookId": runbook.RUNBOOK_ID,
            "requestedAction": runbook.EXPECTED_ACTION,
            "movesMoney": False,
        },
        "targetNamespace": "default",
    }

    with pytest.raises(ValueError, match="unsupported parameters"):
        runbook.validate_parameters(parameters)


def test_verification_rejects_removed_legacy_anchor(monkeypatch) -> None:
    runbook = load_runbook()
    g3 = pem(b"recoverable-g3")
    g3_fingerprint = runbook.certificate_fingerprints(g3)[0]
    current = snapshot(runbook, g3)
    monkeypatch.setattr(runbook, "snapshot_secret", lambda *_args: current)

    with pytest.raises(RuntimeError, match="legacy trust anchor removed"):
        runbook.verify_target(current, ("0" * 64,), g3_fingerprint)


def test_rbac_is_fixed_to_expected_secret_names() -> None:
    root = Path(__file__).resolve().parents[2]
    body = (
        root / "deploy/k8s/mcp-runbook-executor/rbac-mtls-trust-bundle-rotate.yaml"
    ).read_text(encoding="utf-8")

    assert 'resources: ["secrets"]' in body
    assert 'resourceNames: ["korenet-client-mtls"]' in body
    assert 'resourceNames: ["korenet-mtls-ca-g3"]' in body
    assert 'verbs: ["get"]' in body
    assert 'verbs: ["get", "update"]' in body
    assert "mcp-korevaults-client-mtls" not in body
    assert "patch" not in body
    assert "delete" not in body
    assert "create" not in body