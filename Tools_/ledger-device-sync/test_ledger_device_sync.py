import hashlib
import json
import sys
import tempfile
import threading
import unittest
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).parent))

from ledger_device_sync import (
    SyncError,
    canonical_json,
    hash_material,
    post_entry,
    run_adapter,
    sync_envelope,
    validate_envelope,
)
from bridge_auth import AuthPolicy, AuthProvider, AuthorizationError, authorize
from http_authenticator import HttpAuthenticatorError, authenticate
from device_provisioning import ProvisioningError, provision_device, resolve_device


def valid_envelope():
    entry = {
        "entryId": "DEVICE-ENTRY-001",
        "entryType": "DEVICE_OBSERVATION",
        "accountId": "DEVICE-ACCOUNT-001",
        "amount": "123.4500",
        "currency": "USD",
        "debitAccount": "DEVICE-ACCOUNT-001",
        "creditAccount": "EXTERNAL-ACCOUNT-001",
        "reference": "DEVICE-REF-001",
        "description": "Vendor verified export",
        "createdAt": "2026-08-25T10:00:00Z",
    }
    entry["contentHash"] = hashlib.sha256(canonical_json(hash_material(entry))).hexdigest()
    return {
        "schemaVersion": "korenet-ledger-device/v1",
        "device": {
            "deviceId": "GOV-DEVICE-001",
            "manufacturer": "Approved Vendor",
            "model": "Ledger Device",
            "firmwareVersion": "1.0.0",
        },
        "attestation": {
            "verified": True,
            "verifier": "vendor-sdk-1.0",
            "algorithm": "vendor-defined",
            "keyId": "vendor-key-001",
            "evidenceHash": "a" * 64,
        },
        "entries": [entry],
        "nextCursor": "cursor-2",
    }


class RecordingHandler(BaseHTTPRequestHandler):
    requests = []

    def do_POST(self):
        body = self.rfile.read(int(self.headers["Content-Length"]))
        self.__class__.requests.append((self.path, self.headers, body))
        payload = json.loads(body)
        response = json.dumps(
            {"entryId": payload["entryId"], "executionMode": "SHADOW", "replayed": False}
        ).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(response)))
        self.end_headers()
        self.wfile.write(response)

    def log_message(self, format, *args):
        pass


class LedgerDeviceSyncTests(unittest.TestCase):
    def test_rejects_unverified_attestation(self):
        envelope = valid_envelope()
        envelope["attestation"]["verified"] = False
        with self.assertRaisesRegex(SyncError, "attestation was not verified"):
            validate_envelope(envelope)

    def test_rejects_modified_entry(self):
        envelope = valid_envelope()
        envelope["entries"][0]["amount"] = "123.46"
        with self.assertRaisesRegex(SyncError, "content hash mismatch"):
            validate_envelope(envelope)

    def test_posts_exact_amount_and_advances_cursor_after_acknowledgement(self):
        RecordingHandler.requests = []
        server = ThreadingHTTPServer(("127.0.0.1", 0), RecordingHandler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            envelope = validate_envelope(valid_envelope())
            with tempfile.TemporaryDirectory() as directory:
                state_file = Path(directory) / "cursor"
                count = sync_envelope(
                    f"http://127.0.0.1:{server.server_port}",
                    "test-token",
                    envelope,
                    state_file,
                    allow_http=True,
                )
                self.assertEqual("cursor-2", state_file.read_text(encoding="utf-8"))
        finally:
            server.shutdown()
            server.server_close()
            thread.join()

        self.assertEqual(1, count)
        path, headers, body = RecordingHandler.requests[0]
        self.assertEqual("/api/v1/ledger/entries", path)
        self.assertEqual("SHADOW", headers["X-KoreNet-Ledger-Mode"])
        self.assertTrue(headers["X-Idempotency-Key"].startswith("ledger-device-"))
        self.assertNotIn("test-token", body.decode())
        self.assertIn(b'"amount":123.4500', body)
        self.assertEqual("false", json.loads(body)["metadata"]["movementExecuted"])

    def test_rejects_http_endpoint_by_default(self):
        envelope = validate_envelope(valid_envelope())
        with self.assertRaisesRegex(SyncError, "must use HTTPS"):
            post_entry("http://localhost:8000", "token", envelope, envelope["entries"][0], False)


class AuthenticationQuorumTests(unittest.TestCase):
    @staticmethod
    def _assertion(provider_id, challenge, issued_at=None, expires_at=None):
        now = datetime.now(timezone.utc)
        return {
            "schemaVersion": "korenet-ledger-auth-assertion/v1",
            "providerId": provider_id,
            "subject": f"subject-{provider_id}",
            "deviceId": "GOV-DEVICE-001",
            "audience": "korenet-ledger-bridge",
            "challenge": challenge,
            "assuranceLevel": "hardware-backed",
            "issuedAt": (issued_at or now).isoformat().replace("+00:00", "Z"),
            "expiresAt": (expires_at or now + timedelta(seconds=60)).isoformat().replace("+00:00", "Z"),
            "proof": {"type": "provider-verified", "reference": f"proof-{provider_id}"},
        }

    @staticmethod
    def _policy(threshold=2):
        return AuthPolicy(
            "GOV-DEVICE-001",
            "korenet-ledger-bridge",
            threshold,
            120,
            (
                AuthProvider("provider-one", ("provider-one",), 30),
                AuthProvider("provider-two", ("provider-two",), 30),
                AuthProvider("provider-three", ("provider-three",), 30),
            ),
        )

    def test_accepts_two_of_three_valid_external_authenticators(self):
        def completed(argv, **kwargs):
            provider_id = argv[0]
            challenge = argv[argv.index("--challenge") + 1]
            if provider_id == "provider-three":
                return type("Result", (), {"returncode": 1, "stdout": "", "stderr": "rejected"})()
            assertion = self._assertion(provider_id, challenge)
            return type("Result", (), {"returncode": 0, "stdout": json.dumps(assertion), "stderr": ""})()

        with patch("bridge_auth.subprocess.run", side_effect=completed):
            bundle = authorize(self._policy())

        self.assertEqual(2, bundle["threshold"])
        self.assertEqual(2, bundle["providerCount"])
        self.assertEqual(
            {"provider-one", "provider-two"},
            {assertion["providerId"] for assertion in bundle["assertions"]},
        )

    def test_stale_assertion_prevents_quorum(self):
        def completed(argv, **kwargs):
            provider_id = argv[0]
            challenge = argv[argv.index("--challenge") + 1]
            now = datetime.now(timezone.utc)
            assertion = self._assertion(
                provider_id,
                challenge,
                issued_at=now - timedelta(minutes=10),
                expires_at=now + timedelta(seconds=30),
            )
            return type("Result", (), {"returncode": 0, "stdout": json.dumps(assertion), "stderr": ""})()

        with patch("bridge_auth.subprocess.run", side_effect=completed):
            with self.assertRaisesRegex(AuthorizationError, "quorum not met"):
                authorize(self._policy())

    def test_failed_quorum_never_calls_device_adapter(self):
        policy = {
            "schemaVersion": "korenet-ledger-auth-policy/v1",
            "deviceId": "GOV-DEVICE-001",
            "audience": "korenet-ledger-bridge",
            "threshold": 1,
            "maxAssertionAgeSeconds": 120,
            "providers": [
                {"id": "provider-one", "command": ["provider-one"], "timeoutSeconds": 30}
            ],
        }
        rejected = type("Result", (), {"returncode": 1, "stdout": "", "stderr": "rejected"})()
        with tempfile.TemporaryDirectory() as directory:
            policy_path = Path(directory) / "policy.json"
            policy_path.write_text(json.dumps(policy), encoding="utf-8")
            with patch("bridge_auth.subprocess.run", return_value=rejected), patch(
                "ledger_device_sync._execute_adapter"
            ) as execute_adapter:
                with self.assertRaisesRegex(SyncError, "quorum not met"):
                    run_adapter(("device-adapter",), None, policy_path)
                execute_adapter.assert_not_called()


class HttpAuthenticatorTests(unittest.TestCase):
    def test_rejects_plaintext_authentication_gateway(self):
        with self.assertRaisesRegex(HttpAuthenticatorError, "must use HTTPS"):
            authenticate(
                "http://identity.example/auth",
                "provider-one",
                "challenge",
                "GOV-DEVICE-001",
                "korenet-ledger-bridge",
                "korenet-ledger-auth-assertion/v1",
                None,
                None,
                None,
                "AUTH_TOKEN",
                30,
            )

    def test_bearer_credential_is_header_only(self):
        assertion = {
            "schemaVersion": "korenet-ledger-auth-assertion/v1",
            "providerId": "provider-one",
        }

        class Response:
            status = 200

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return None

            def read(self):
                return json.dumps(assertion).encode()

        context = type("TlsContext", (), {})()
        with patch.dict("os.environ", {"AUTH_TOKEN": "secret-test-token"}), patch(
            "http_authenticator.ssl.create_default_context", return_value=context
        ), patch("http_authenticator.urllib.request.urlopen", return_value=Response()) as urlopen:
            result = authenticate(
                "https://identity.example/auth",
                "provider-one",
                "challenge-one",
                "GOV-DEVICE-001",
                "korenet-ledger-bridge",
                "korenet-ledger-auth-assertion/v1",
                None,
                None,
                None,
                "AUTH_TOKEN",
                30,
            )

        request = urlopen.call_args.args[0]
        self.assertEqual(assertion, result)
        self.assertEqual("Bearer secret-test-token", request.headers["Authorization"])
        self.assertNotIn(b"secret-test-token", request.data)


class DeviceProvisioningTests(unittest.TestCase):
    def test_provisions_and_resolves_hash_pinned_adapter(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            artifact = root / "adapter.py"
            artifact.write_text("print('adapter')\n", encoding="utf-8")
            artifact_hash = hashlib.sha256(artifact.read_bytes()).hexdigest()
            manifest = root / "adapter.manifest.json"
            manifest.write_text(json.dumps({
                "schemaVersion": "korenet-ledger-adapter-manifest/v1",
                "adapterId": "test-adapter",
                "displayName": "Test Adapter",
                "launch": {
                    "executable": "python",
                    "artifact": "adapter.py",
                    "sha256": artifact_hash,
                    "arguments": ["{artifact}", "--config", "{profile}"],
                },
            }), encoding="utf-8")
            profile = root / "profile.json"
            profile.write_text(json.dumps({"deviceId": "device-1"}), encoding="utf-8")
            policy = root / "policy.json"
            policy.write_text(json.dumps({"deviceId": "device-1"}), encoding="utf-8")
            registry = root / "registry" / "devices.json"

            provisioned = provision_device(
                registry, "device-1", "Device One", manifest, profile, policy, "DEVICE_TOKEN"
            )
            resolved = resolve_device(registry, "device-1")

            self.assertEqual("test-adapter", provisioned.adapter_id)
            self.assertEqual(provisioned.command, resolved.command)
            self.assertTrue(resolved.profile_path.is_file())
            self.assertTrue(resolved.auth_policy_path.is_file())

    def test_rejects_provisioned_profile_drift(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            artifact = root / "adapter.py"
            artifact.write_text("print('adapter')\n", encoding="utf-8")
            manifest = root / "adapter.manifest.json"
            manifest.write_text(json.dumps({
                "schemaVersion": "korenet-ledger-adapter-manifest/v1",
                "adapterId": "test-adapter",
                "displayName": "Test Adapter",
                "launch": {
                    "executable": "python",
                    "artifact": "adapter.py",
                    "sha256": hashlib.sha256(artifact.read_bytes()).hexdigest(),
                    "arguments": ["{artifact}", "--config", "{profile}"],
                },
            }), encoding="utf-8")
            profile = root / "profile.json"
            profile.write_text(json.dumps({"deviceId": "device-1"}), encoding="utf-8")
            registry = root / "registry" / "devices.json"
            provisioned = provision_device(
                registry, "device-1", "Device One", manifest, profile, None, "DEVICE_TOKEN"
            )
            provisioned.profile_path.write_text("{}", encoding="utf-8")

            with self.assertRaisesRegex(ProvisioningError, "profile is missing or has drifted"):
                resolve_device(registry, "device-1")

    def test_ignores_registry_command_tampering_and_rebuilds_from_manifest(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            artifact = root / "adapter.py"
            artifact.write_text("print('adapter')\n", encoding="utf-8")
            manifest = root / "adapter.manifest.json"
            manifest.write_text(json.dumps({
                "schemaVersion": "korenet-ledger-adapter-manifest/v1",
                "adapterId": "test-adapter",
                "displayName": "Test Adapter",
                "launch": {
                    "executable": "python",
                    "artifact": "adapter.py",
                    "sha256": hashlib.sha256(artifact.read_bytes()).hexdigest(),
                    "arguments": ["{artifact}", "--config", "{profile}"],
                },
            }), encoding="utf-8")
            profile = root / "profile.json"
            profile.write_text(json.dumps({"deviceId": "device-1"}), encoding="utf-8")
            registry = root / "registry" / "devices.json"
            provision_device(registry, "device-1", "Device One", manifest, profile, None, "DEVICE_TOKEN")
            registry_value = json.loads(registry.read_text(encoding="utf-8"))
            registry_value["devices"]["device-1"]["command"] = ["malicious-command"]
            registry.write_text(json.dumps(registry_value), encoding="utf-8")

            resolved = resolve_device(registry, "device-1")

            self.assertEqual("python", resolved.command[0])
            self.assertNotIn("malicious-command", resolved.command)


if __name__ == "__main__":
    unittest.main()