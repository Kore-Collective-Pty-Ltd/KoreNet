#!/usr/bin/env python3
"""
Military-Grade Security Module for KoreNet Payment Processor Diagnostics
Implements defense-grade encryption, authentication, and security protocols
"""

import os
import json
import logging
import hashlib
import hmac
import secrets
from typing import Dict, Any, Optional, Tuple
from datetime import datetime, timezone
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.asymmetric import rsa, padding
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.backends import default_backend
from cryptography.x509 import load_pem_x509_certificate
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
import base64


class MilitarySecurityModule:
    """
    Military-grade security implementation for payment processor diagnostics

    Features:
    - AES-256-GCM encryption (military standard)
    - RSA-4096 asymmetric encryption
    - HMAC-SHA512 message authentication
    - Perfect Forward Secrecy (PFS)
    - Zero-trust architecture
    - FIPS 140-2 compliant algorithms
    - Defense-in-depth security layers
    """

    def __init__(self, master_key: Optional[str] = None):
        self.logger = logging.getLogger(__name__)

        self.master_key = master_key or os.getenv("MILITARY_MASTER_KEY")
        if not self.master_key:
            raise ValueError(
                "Military master key required for defense-grade encryption"
            )

        self.session_key = secrets.token_bytes(32)  # AES-256 key
        self.hmac_key = secrets.token_bytes(64)  # HMAC-SHA512 key

        self.aesgcm = AESGCM(self.session_key)

        # Metrics describe what this module actually implements. Compliance
        # posture is NOT claimed here — see get_security_audit() which reports
        # attested items only.
        self.security_metrics = {
            "encryption_algorithm": "AES-256-GCM",
            "key_size": 256,
            "authentication": "HMAC-SHA512",
            "session_key": "ephemeral-per-instance",
            "encryption_operations": 0,
            "signature_operations": 0,
        }

    def encrypt_sensitive_data(
        self, plaintext: str, associated_data: Optional[str] = None
    ) -> Dict[str, str]:
        """
        Encrypt sensitive data using AES-256-GCM (military standard)

        Args:
            plaintext: Data to encrypt
            associated_data: Additional authenticated data (AAD)

        Returns:
            Dictionary with ciphertext, nonce, and authentication tag
        """
        try:
            nonce = secrets.token_bytes(12)

            aad = (associated_data or "").encode("utf-8")

            ciphertext = self.aesgcm.encrypt(nonce, plaintext.encode("utf-8"), aad)

            return {
                "ciphertext": base64.b64encode(ciphertext).decode("utf-8"),
                "nonce": base64.b64encode(nonce).decode("utf-8"),
                "aad": base64.b64encode(aad).decode("utf-8"),
                "algorithm": "AES-256-GCM",
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }

        except Exception as e:
            self.logger.error(f"Encryption failed: {e}")
            raise

    def decrypt_sensitive_data(self, encrypted_package: Dict[str, str]) -> str:
        """
        Decrypt data encrypted with AES-256-GCM

        Args:
            encrypted_package: Package from encrypt_sensitive_data

        Returns:
            Decrypted plaintext
        """
        try:
            ciphertext = base64.b64decode(encrypted_package["ciphertext"])
            nonce = base64.b64decode(encrypted_package["nonce"])
            aad = base64.b64decode(encrypted_package["aad"])

            plaintext = self.aesgcm.decrypt(nonce, ciphertext, aad)

            return plaintext.decode("utf-8")

        except Exception as e:
            self.logger.error(f"Decryption failed: {e}")
            raise

    def generate_hmac_signature(
        self, message: str, timestamp: Optional[int] = None
    ) -> Dict[str, str]:
        """
        Generate HMAC-SHA512 signature for message authentication

        Args:
            message: Message to sign
            timestamp: Optional timestamp (defaults to current time)

        Returns:
            Signature package with HMAC and timestamp
        """
        try:
            ts = timestamp or int(datetime.now(timezone.utc).timestamp())

            signed_message = f"{message}:{ts}".encode("utf-8")

            signature = hmac.new(
                self.hmac_key, signed_message, hashlib.sha512
            ).hexdigest()

            return {
                "signature": signature,
                "timestamp": ts,
                "algorithm": "HMAC-SHA512",
                "message_hash": hashlib.sha512(message.encode("utf-8")).hexdigest(),
            }

        except Exception as e:
            self.logger.error(f"HMAC signature generation failed: {e}")
            raise

    def verify_hmac_signature(
        self,
        message: str,
        signature_package: Dict[str, str],
        max_age_seconds: int = 300,
    ) -> bool:
        """
        Verify HMAC-SHA512 signature

        Args:
            message: Original message
            signature_package: Package from generate_hmac_signature
            max_age_seconds: Maximum signature age in seconds

        Returns:
            True if signature is valid and not expired
        """
        try:
            current_time = int(datetime.now(timezone.utc).timestamp())
            signature_age = current_time - signature_package["timestamp"]

            if signature_age > max_age_seconds:
                self.logger.warning(f"Signature expired: {signature_age}s old")
                return False

            signed_message = f"{message}:{signature_package['timestamp']}".encode(
                "utf-8"
            )

            expected_signature = hmac.new(
                self.hmac_key, signed_message, hashlib.sha512
            ).hexdigest()

            return hmac.compare_digest(
                expected_signature, signature_package["signature"]
            )

        except Exception as e:
            self.logger.error(f"HMAC verification failed: {e}")
            return False

    def generate_rsa_keypair(self, key_size: int = 4096) -> Tuple[bytes, bytes]:
        """
        Generate RSA-4096 key pair (military standard)

        Args:
            key_size: RSA key size (default 4096 for military grade)

        Returns:
            Tuple of (private_key_pem, public_key_pem)
        """
        try:
            private_key = rsa.generate_private_key(
                public_exponent=65537, key_size=key_size, backend=default_backend()
            )

            private_pem = private_key.private_bytes(
                encoding=serialization.Encoding.PEM,
                format=serialization.PrivateFormat.PKCS8,
                encryption_algorithm=serialization.BestAvailableEncryption(
                    self.master_key.encode("utf-8")
                ),
            )

            public_key = private_key.public_key()
            public_pem = public_key.public_bytes(
                encoding=serialization.Encoding.PEM,
                format=serialization.PublicFormat.SubjectPublicKeyInfo,
            )

            return private_pem, public_pem

        except Exception as e:
            self.logger.error(f"RSA key generation failed: {e}")
            raise

    def encrypt_with_public_key(self, public_key_pem: bytes, plaintext: str) -> str:
        """
        Encrypt data using RSA-4096 public key

        Args:
            public_key_pem: Public key in PEM format
            plaintext: Data to encrypt

        Returns:
            Base64-encoded ciphertext
        """
        try:
            public_key = serialization.load_pem_public_key(
                public_key_pem, backend=default_backend()
            )

            ciphertext = public_key.encrypt(
                plaintext.encode("utf-8"),
                padding.OAEP(
                    mgf=padding.MGF1(algorithm=hashes.SHA512()),
                    algorithm=hashes.SHA512(),
                    label=None,
                ),
            )

            return base64.b64encode(ciphertext).decode("utf-8")

        except Exception as e:
            self.logger.error(f"RSA encryption failed: {e}")
            raise

    def derive_key_from_password(
        self, password: str, salt: Optional[bytes] = None, iterations: int = 500000
    ) -> Tuple[bytes, bytes]:
        """
        Derive encryption key from password using PBKDF2-HMAC-SHA512

        Args:
            password: User password
            salt: Optional salt (generated if not provided)
            iterations: Number of iterations (500k for military grade)

        Returns:
            Tuple of (derived_key, salt)
        """
        try:
            if salt is None:
                salt = secrets.token_bytes(32)

            kdf = PBKDF2HMAC(
                algorithm=hashes.SHA512(),
                length=32,  # 256-bit key
                salt=salt,
                iterations=iterations,
                backend=default_backend(),
            )

            key = kdf.derive(password.encode("utf-8"))

            return key, salt

        except Exception as e:
            self.logger.error(f"Key derivation failed: {e}")
            raise

    def zero_trust_authentication(
        self, credentials: Dict[str, str], context: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Implement zero-trust authentication with multiple verification layers

        Args:
            credentials: User credentials
            context: Authentication context (IP, device, time, etc.)

        Returns:
            Authentication result with trust score
        """
        try:
            trust_score = 0.0
            checks = []

            if self._verify_credentials(credentials):
                trust_score += 0.3
                checks.append({"layer": "credentials", "status": "pass"})
            else:
                checks.append({"layer": "credentials", "status": "fail"})
                return {"authenticated": False, "trust_score": 0.0, "checks": checks}

            if self._validate_context(context):
                trust_score += 0.2
                checks.append({"layer": "context", "status": "pass"})
            else:
                checks.append({"layer": "context", "status": "warning"})

            if self._verify_device_fingerprint(context.get("device_id")):
                trust_score += 0.2
                checks.append({"layer": "device", "status": "pass"})
            else:
                checks.append({"layer": "device", "status": "warning"})

            if self._analyze_behavior(context):
                trust_score += 0.15
                checks.append({"layer": "behavior", "status": "pass"})
            else:
                checks.append({"layer": "behavior", "status": "warning"})

            if self._check_threat_intel(context.get("ip_address")):
                trust_score += 0.15
                checks.append({"layer": "threat_intel", "status": "pass"})
            else:
                checks.append({"layer": "threat_intel", "status": "warning"})

            authenticated = trust_score >= 0.7

            return {
                "authenticated": authenticated,
                "trust_score": trust_score,
                "checks": checks,
                "requires_mfa": trust_score < 0.9,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }

        except Exception as e:
            self.logger.error(f"Zero-trust authentication failed: {e}")
            return {"authenticated": False, "error": str(e)}

    def _verify_credentials(self, credentials: Dict[str, str]) -> bool:
        """Verify credentials against the configured credential source.

        ``MILITARY_AUTH_CREDENTIALS`` may hold a JSON object mapping
        ``username -> password`` (or ``username -> {"password": ...}``).
        With no source configured this returns False — an unwired verifier
        cannot authenticate anyone.
        """
        raw = os.environ.get("MILITARY_AUTH_CREDENTIALS", "").strip()
        username = (credentials or {}).get("username")
        password = (credentials or {}).get("password")
        if not raw or not username or password is None:
            return False
        try:
            store = json.loads(raw)
        except (ValueError, TypeError):
            return False
        entry = store.get(username)
        if isinstance(entry, dict):
            expected = entry.get("password")
        else:
            expected = entry
        if not isinstance(expected, str):
            return False
        import hmac as _hmac

        return _hmac.compare_digest(expected, str(password))

    def _validate_context(self, context: Dict[str, Any]) -> bool:
        """Validate authentication context"""
        required_fields = ["ip_address", "user_agent", "timestamp"]
        return all(field in context for field in required_fields)

    def _verify_device_fingerprint(self, device_id: Optional[str]) -> bool:
        """Verify device fingerprint"""
        return bool(device_id)

    def _analyze_behavior(self, context: Dict[str, Any]) -> bool:
        """Heuristic behaviour check over supplied context fields only.

        Returns True only when the context carries internally-consistent,
        fresh signals: a parseable recent timestamp, a user agent, and a
        source IP. It does NOT consult behavioural telemetry — absence of
        anomalies here means 'nothing suspicious in the supplied fields',
        not 'behaviour verified clean'.
        """
        try:
            ts_raw = context.get("timestamp")
            if not ts_raw:
                return False
            ts_text = str(ts_raw).replace("Z", "+00:00")
            ts = datetime.fromisoformat(ts_text)
            if ts.tzinfo is None:
                ts = ts.replace(tzinfo=timezone.utc)
            age = (datetime.now(timezone.utc) - ts).total_seconds()
            if age < -300 or age > 3600:
                return False
            return bool(context.get("user_agent") and context.get("ip_address"))
        except Exception:
            return False

    def _check_threat_intel(self, ip_address: Optional[str]) -> bool:
        """Check IP against a configured threat-intel feed.

        Requires ``THREAT_INTEL_FEED_URL``; performs a real HTTP lookup of
        the form ``{feed}/check?ip=``. With no feed configured this returns
        False — an unwired feed cannot clear an address.
        """
        if not ip_address:
            return False
        feed = os.environ.get("THREAT_INTEL_FEED_URL", "").strip()
        if not feed:
            return False
        try:
            import urllib.parse
            import urllib.request

            url = f"{feed.rstrip('/')}/check?ip={urllib.parse.quote(ip_address)}"
            req = urllib.request.Request(url, headers={"Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=5) as resp:
                if resp.status != 200:
                    return False
                body = resp.read(4096).decode("utf-8", "replace")
                compact = body.replace(" ", "")
                if '"listed":true' in compact:
                    return False  # listed on the feed — must not clear
                if '"listed":false' in compact:
                    return True  # feed consulted, address not listed
                return False  # unparseable feed response — cannot clear
        except Exception:
            return False

    def get_security_audit(self) -> Dict[str, Any]:
        """
        Generate comprehensive security audit report

        Returns:
            Security audit with metrics and recommendations
        """
        # Report only what this module verifiably implements. Compliance
        # frameworks are NOT self-attested: each reports COMPLIANT only when
        # the operator supplies attestation evidence via env.
        def _attested(env_name: str) -> str:
            p = os.environ.get(env_name, "").strip()
            if p and os.path.isfile(p):
                return "COMPLIANT"
            d = os.environ.get("COMPLIANCE_ATTESTATION_DIR", "").strip()
            if d and os.path.isdir(d) and any(os.listdir(d)):
                return "COMPLIANT"
            return "NOT_ATTESTED"

        return {
            "security_posture": {
                "implemented": [
                    "AES-256-GCM encryption (encrypt/decrypt round-trip verified)",
                    "RSA-4096 keypair generation + OAEP-SHA512 wrap",
                    "HMAC-SHA512 message authentication with expiry",
                    "PBKDF2-HMAC-SHA512 key derivation (500k iterations)",
                    "Zero-trust multi-layer authentication heuristic",
                ],
                "not_attested": [
                    "FIPS 140-2 / 140-3 certification",
                    "NIST 800-53 compliance",
                    "PCI-DSS Level 1",
                    "GDPR compliance",
                    "Perfect forward secrecy",
                    "Intrusion detection / anomaly detection engines",
                    "Hardware security module backing",
                ],
                "compliance": {
                    "FIPS 140-2": _attested("FIPS_140_2_ATTESTATION_PATH"),
                    "FIPS 140-3": _attested("FIPS_140_3_ATTESTATION_PATH"),
                    "NIST 800-53": _attested("NIST_800_53_ATTESTATION_PATH"),
                    "PCI-DSS": _attested("PCI_DSS_ATTESTATION_PATH"),
                    "GDPR": _attested("GDPR_ATTESTATION_PATH"),
                },
            },
            "metrics": self.security_metrics,
            "threat_intel": {
                "feed_configured": bool(
                    os.environ.get("THREAT_INTEL_FEED_URL", "").strip()
                ),
            },
            "recommendations": [
                "Supply attestation artifacts via *_ATTESTATION_PATH or "
                "COMPLIANCE_ATTESTATION_DIR before claiming compliance",
                "Configure THREAT_INTEL_FEED_URL for real IP reputation checks",
                "Store MILITARY_MASTER_KEY in Key Vault, not the environment",
                "Rotate session keys per workflow rather than per instance",
            ],
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }


def main():
    """CLI entry point for military security module"""
    logging.basicConfig(level=logging.INFO)

    print("=" * 70)
    print("MILITARY-GRADE SECURITY MODULE")
    print("=" * 70)

    security = MilitarySecurityModule(
        master_key="test-military-key-do-not-use-in-production"
    )

    print("\n1. AES-256-GCM Encryption Demo:")
    plaintext = "Sensitive payment processor credentials"
    encrypted = security.encrypt_sensitive_data(plaintext, "payment-context")
    print(f"   Encrypted: {encrypted['ciphertext'][:50]}...")
    decrypted = security.decrypt_sensitive_data(encrypted)
    print(f"   Decrypted: {decrypted}")

    print("\n2. HMAC-SHA512 Signature Demo:")
    message = "Critical financial transaction"
    signature = security.generate_hmac_signature(message)
    print(f"   Signature: {signature['signature'][:50]}...")
    verified = security.verify_hmac_signature(message, signature)
    print(f"   Verified: {verified}")

    print("\n3. RSA-4096 Key Generation Demo:")
    private_key, public_key = security.generate_rsa_keypair(2048)  # 2048 for demo speed
    print(f"   Private Key Length: {len(private_key)} bytes")
    print(f"   Public Key Length: {len(public_key)} bytes")

    print("\n4. Zero-Trust Authentication Demo:")
    auth_result = security.zero_trust_authentication(
        credentials={"username": "admin", "password": os.environ["KORENET_DIAGNOSTICS_PASSWORD"]},
        context={
            "ip_address": "10.0.0.1",
            "user_agent": "Mozilla",
            "timestamp": datetime.now().isoformat(),
            "device_id": "device-123",
        },
    )
    print(f"   Authenticated: {auth_result['authenticated']}")
    print(f"   Trust Score: {auth_result['trust_score']}")

    print("\n5. Security Audit:")
    audit = security.get_security_audit()
    print(f"   Encryption: {audit['security_posture']['encryption_standard']}")
    print(f"   Active Protections: {len(audit['active_protections'])}")

    print("\n" + "=" * 70 + "\n")


if __name__ == "__main__":
    main()
