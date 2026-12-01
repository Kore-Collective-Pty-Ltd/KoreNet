import hashlib
import hmac
import io
import json
import os
import sys
import tempfile
import unittest
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

import eib_console as console


class ConsoleTests(unittest.TestCase):
    def test_requested_rail_stack_is_not_booked(self):
        state = console.initial_state()
        self.assertEqual(state["tenant"], "emirates-islamic")
        self.assertEqual(state["bankSlug"], "eib")
        self.assertIn("realkore", state["requestedStack"]["rails"])
        self.assertIn("AED", state["requestedStack"]["currencies"])
        self.assertIsNone(state["requestedStack"]["fundedBalance"])
        self.assertEqual(state["usettle"]["membership"], "FOUNDING_MEMBER")
        self.assertEqual(len(console.validate_state(state)), 15)

    def test_all_references_do_not_grant_authority(self):
        state = console.initial_state()
        state["evidence"] = {name: "EVID-REVIEW-001" for name, _ in console.STEPS}
        self.assertEqual(console.validate_state(state), [])
        self.assertFalse(state["productionAuthorized"])
        state["execute"] = True
        with self.assertRaises(ValueError):
            console.validate_state(state)

    def test_rejects_secret_values(self):
        state = console.initial_state()
        state["evidence"]["identity"] = "Bearer not-a-real-token"
        with self.assertRaises(ValueError):
            console.validate_state(state)

    def test_signing_base_matches_repository_contract(self):
        payload = {
            "tenant": "emirates-islamic",
            "environment": "sandbox",
            "eventType": "onboarding.evidence",
            "documentSha256": hashlib.sha256(b"public-test-evidence").hexdigest(),
        }
        key = bytes(range(32))
        timestamp = "2026-11-11T12:00:00.000Z"
        nonce = "ab" * 16
        base = (
            timestamp
            + "."
            + nonce
            + "."
            + json.dumps(payload, sort_keys=True, separators=(",", ":"))
        )
        expected = hmac.new(key, base.encode(), hashlib.sha256).hexdigest()
        self.assertEqual(
            console.lick_signature(payload, key, timestamp, nonce), expected
        )
        payload["environment"] = "production"
        with self.assertRaises(ValueError):
            console.lick_signature(payload, key, timestamp, nonce)

    def test_financial_payload_rejected(self):
        with self.assertRaises(ValueError):
            console.canonical({"execute": True, "amount": "500000000"})

    def test_archive_detects_modified_or_unlisted_members(self):
        with tempfile.TemporaryDirectory() as directory:
            archive_path = Path(directory) / "pack.zip"
            data = b"public evidence"
            manifest = {
                "files": [
                    {
                        "path": "evidence.txt",
                        "bytes": len(data),
                        "sha256": hashlib.sha256(data).hexdigest(),
                    }
                ]
            }
            for changed, extra in ((False, False), (True, False), (False, True)):
                with zipfile.ZipFile(archive_path, "w") as archive:
                    archive.writestr("manifest.json", json.dumps(manifest))
                    archive.writestr("evidence.txt", b"tampered" if changed else data)
                    if extra:
                        archive.writestr("unlisted.txt", b"extra")
                if changed or extra:
                    with self.assertRaises(ValueError):
                        console.verify_archive(archive_path)
                else:
                    self.assertEqual(
                        console.verify_archive(archive_path)["integrity"], "PASS"
                    )

    def test_wizard_resume_and_export_remain_local_and_unapproved(self):
        with tempfile.TemporaryDirectory() as directory:
            state_path = Path(directory) / "onboarding.json"
            with (
                patch.object(
                    sys, "argv", ["console", "wizard", "--state", str(state_path)]
                ),
                patch("builtins.input", side_effect=["EVID-ID-001"] + [""] * 14),
                patch("sys.stdout", new_callable=io.StringIO) as output,
            ):
                console.main()
            self.assertEqual(json.loads(output.getvalue())["readiness"], "INCOMPLETE")
            with (
                patch.object(
                    sys,
                    "argv",
                    ["console", "export-request", "--state", str(state_path)],
                ),
                patch("sys.stdout", new_callable=io.StringIO) as output,
            ):
                console.main()
            result = json.loads(output.getvalue())
            self.assertEqual(result["evidenceReferences"]["identity"], "EVID-ID-001")
            self.assertFalse(result["execute"])
            self.assertFalse(result["productionAuthorized"])

    def test_signer_never_outputs_key(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "public.txt"
            path.write_text("Sandbox evidence", encoding="utf-8")
            key = os.urandom(32).hex()
            with (
                patch.dict(os.environ, {"EIB_SANDBOX_LICK_KEY_HEX": key}),
                patch.object(
                    sys, "argv", ["console", "lick-sign", "--document", str(path)]
                ),
                patch("sys.stdout", new_callable=io.StringIO) as output,
            ):
                console.main()
            result = json.loads(output.getvalue())
            self.assertNotIn(key, output.getvalue())
            self.assertEqual(result["authority"], "LOCAL_SANDBOX_ONLY")
            self.assertEqual(
                result["payload"]["documentSha256"],
                hashlib.sha256(path.read_bytes()).hexdigest(),
            )

    def test_certificate_inspection_is_not_trust_validation(self):
        from cryptography import x509
        from cryptography.hazmat.primitives import hashes, serialization
        from cryptography.hazmat.primitives.asymmetric import rsa
        from cryptography.x509.oid import NameOID

        key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        name = x509.Name(
            [x509.NameAttribute(NameOID.COMMON_NAME, "nonproduction-test.invalid")]
        )
        now = datetime.now(timezone.utc)
        certificate = (
            x509.CertificateBuilder()
            .subject_name(name)
            .issuer_name(name)
            .public_key(key.public_key())
            .serial_number(x509.random_serial_number())
            .not_valid_before(now)
            .not_valid_after(now + timedelta(days=1))
            .sign(key, hashes.SHA256())
        )
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "public.pem"
            path.write_bytes(certificate.public_bytes(serialization.Encoding.PEM))
            with (
                patch.object(
                    sys, "argv", ["console", "inspect-cert", "--certificate", str(path)]
                ),
                patch("sys.stdout", new_callable=io.StringIO) as output,
            ):
                console.main()
            result = json.loads(output.getvalue())
            self.assertEqual(result["trust"], "NOT_VERIFIED")
            self.assertEqual(
                result["sha256"], certificate.fingerprint(hashes.SHA256()).hex()
            )

    def test_mint_jwt_sandbox_scope_only(self):
        import jwt as pyjwt
        from cryptography.hazmat.primitives import serialization
        from cryptography.hazmat.primitives.asymmetric import rsa

        with tempfile.TemporaryDirectory() as directory:
            key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
            key_path = Path(directory) / "sandbox.key"
            key_path.write_bytes(
                key.private_bytes(
                    serialization.Encoding.PEM,
                    serialization.PrivateFormat.PKCS8,
                    serialization.NoEncryption(),
                )
            )
            result = console.mint_jwt(key_path, "EIB@korenet.cloud", 600)
            decoded = pyjwt.decode(
                result["token"],
                key.public_key(),
                algorithms=["RS256"],
                audience="korenet-fleet",
                issuer="https://auth.korenet.cloud",
            )
            self.assertEqual(decoded["sub"], "EIB@korenet.cloud")
            self.assertEqual(decoded["tenant"], "eib")
            self.assertEqual(decoded["env"], "sandbox")
            self.assertEqual(result["authority"], "LOCAL_SANDBOX_ONLY")
            with self.assertRaises(ValueError):
                console.mint_jwt(key_path, "someone.else@korenet.cloud", 600)


if __name__ == "__main__":
    unittest.main()
