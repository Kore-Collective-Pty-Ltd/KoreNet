"""No live credentials, bank data or Kubernetes connection required."""

import base64
import hashlib
import json
import subprocess
import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "Scripts"))
import verify_ksscp_registry as check  # noqa: E402


def sample():
    now = datetime.now(timezone.utc)
    return dict(
        schemaVersion="1.0.0",
        source="KSSCP_TRUST_REGISTRY_EXPORT",
        issuedAt=(now - timedelta(minutes=1)).isoformat(),
        expiresAt=(now + timedelta(minutes=20)).isoformat(),
        members=[
            dict(
                institutionId="fixture",
                name="Private fixture",
                pairingId="test-only",
                status="ACTIVE",
            )
        ],
    )


def encoded(raw):
    return (
        {"data": {check.KEY: base64.b64encode(raw).decode()}},
        hashlib.sha256(raw).hexdigest(),
    )


def deployment():
    path = ROOT / "deploy/k8s/mcp-sovereign-gateway/deployment.yaml"
    return next(
        d
        for d in yaml.safe_load_all(path.read_bytes())
        if d and d["kind"] == "Deployment"
    )


class RegistryPreflightTests(unittest.TestCase):
    def test_match_has_no_payload_and_does_not_assert_live(self):
        fixture = sample()
        fixture["members"].append(
            dict(fixture["members"][0], pairingId="other", status="REVOKED")
        )
        obj, digest = encoded(json.dumps(fixture).encode())
        with patch.object(check, "fetch", side_effect=[obj, obj, deployment()]) as get:
            report = check.verify("example", digest, True)
        self.assertEqual(report["status"], "MATCH")
        self.assertFalse(report["bankRuntimeVerified"])
        self.assertEqual(report["checks"]["korenet-copilot"], {"rows": 2, "active": 1})
        self.assertNotIn("Private fixture", json.dumps(report))
        self.assertEqual(
            [c.args[1] for c in get.call_args_list],
            ["korenet", "korenet-copilot", "korenet-copilot"],
        )

    def test_secret_mismatch_or_unavailable(self):
        obj, digest = encoded(json.dumps(sample()).encode())
        for bad in [
            check.Blocked("READ_FAILED"),
            {},
            {"data": {check.KEY: "*"}},
            encoded(b"{}")[0],
        ]:
            with patch.object(check, "fetch", side_effect=[obj, bad]):
                report = check.verify("example", digest, False)
            self.assertEqual(report["status"], "BLOCKED")
            self.assertIn("blocked", report["checks"]["korenet-copilot"])

    def test_fail_before_read_without_reference_digest(self):
        with patch.object(check, "fetch") as get, self.assertRaises(check.Blocked):
            check.verify("example", "", False)
        get.assert_not_called()

    def test_expired_future_duplicate_protected_and_directory(self):
        original = sample()
        protected = json.loads(
            (
                ROOT
                / "config/onboarding/usettl-five-institution-prepared-pairings.v1.json"
            ).read_bytes()
        )
        row = original["members"][0]
        for change in [
            dict(expiresAt=original["issuedAt"]),
            dict(issuedAt=original["expiresAt"]),
            dict(source="BANK_DIRECTORY"),
            dict(members=[row, dict(row, status="REVOKED")]),
            dict(
                members=[dict(row, pairingId=protected["institutions"][0]["pairingId"])]
            ),
            dict(members=[dict(row, name=" ")]),
        ]:
            with self.assertRaises(check.Blocked):
                check.validate_secret(
                    *encoded(json.dumps(dict(original, **change)).encode())
                )
        for raw in [b'{"a":1,"a":2}', b'{"a":NaN}', b"not json"]:
            with self.assertRaises(check.Blocked):
                check.validate_secret(*encoded(raw))

    def test_deployment_required_and_rotatable(self):
        doc = deployment()
        self.assertEqual(doc["metadata"]["namespace"], "korenet-copilot")
        check.validate_binding(doc)
        spec = doc["spec"]["template"]["spec"]
        mount = check.one(
            check.one(spec["containers"], check.GATEWAY)["volumeMounts"],
            "ksscp-members",
        )
        secret = check.one(spec["volumes"], "ksscp-members")["secret"]
        for target, change in [
            (secret, {"optional": True}),
            (mount, {"subPath": check.KEY}),
            (mount, {"readOnly": False}),
            (secret, {"items": []}),
        ]:
            with patch.dict(target, change), self.assertRaises(check.Blocked):
                check.validate_binding(doc)

    def test_kubectl_get_only_and_redaction(self):
        with patch.object(
            subprocess,
            "run",
            side_effect=subprocess.CalledProcessError(
                1, ["kubectl"], stderr=b"private output"
            ),
        ) as run:
            report = check.verify("example", "a" * 64, True)
        self.assertNotIn("private output", json.dumps(report))
        self.assertEqual(report["status"], "BLOCKED")
        for call in run.call_args_list:
            command = call.args[0]
            self.assertEqual(command[0:3], ["kubectl", "--context", "example"])
            self.assertEqual(command[6], "get")
            self.assertTrue(call.kwargs["capture_output"])
