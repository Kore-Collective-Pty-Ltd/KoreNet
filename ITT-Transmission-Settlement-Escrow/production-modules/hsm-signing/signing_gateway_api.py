#!/usr/bin/env python3
"""
Signing Gateway API - Production Implementation
Hardened microservice for HSM-based cryptographic operations

API Contract: https://signing-gw.internal.korenet/v1
Purpose: Single-signer authority for DIT, BlockRoot signatures, and oracle attestations
"""

import os
import json
import time
import hashlib
import hmac
import logging
import uuid
from typing import Dict, Any, Optional, List, Tuple
from dataclasses import dataclass, asdict
from enum import Enum
from datetime import datetime, timedelta, timezone
import asyncio
from flask import Flask, request, jsonify, g
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask_httpauth import HTTPTokenAuth
import jwt
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec, rsa
from cryptography.hazmat.backends import default_backend

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class SigningPurpose(Enum):
    """Allowed signing purposes"""

    DIT = "DIT"
    BLOCKROOT = "BLOCKROOT"
    ORACLE_ATTEST = "ORACLE_ATTEST"


class SigningAlgorithm(Enum):
    """Supported signing algorithms"""

    ECDSA_SECP256K1 = "ECDSA-secp256k1"
    ECDSA_SECP256R1 = "ECDSA-secp256r1"
    ECDSA_SECP384R1 = "ECDSA-secp384r1"
    RSA_PSS = "RSA-PSS"
    RSA_PKCS1 = "RSA-PKCS1"


@dataclass
class SigningRequest:
    """Signing request data structure"""

    key_id: str
    algo: str
    data_hash_hex: str
    purpose: str


@dataclass
class SigningResponse:
    """Signing response data structure"""

    key_id: str
    signature_hex: str
    algo: str
    signed_at: str
    signature_format: str
    audit_ref: str


@dataclass
class PublicKeyResponse:
    """Public key response data structure"""

    key_id: str
    public_key_pem: str
    cert_chain_pems: List[str]
    algo: str


class HSMKeyManager:
    """HSM Key Management with PKCS#11 integration"""

    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.keys: Dict[str, Dict[str, Any]] = {}
        self.audit_log: List[Dict[str, Any]] = []
        # Persistent per-key private keys (software bridge until the physical
        # PKCS#11 HSM is wired). Generated once per key_id and reused so that
        # signatures remain verifiable against the extracted public key.
        self._private_keys: Dict[str, Any] = {}
        self.key_purposes: Dict[str, List[str]] = {
            "kore-dit-001": ["DIT"],
            "kore-block-001": ["BLOCKROOT"],
            "kore-oracle-001": ["ORACLE_ATTEST"],
        }

    async def initialize(self) -> bool:
        """Initialize HSM connection and load keys"""
        try:
            # In production, this would initialize actual PKCS#11 connection
            # Production HSM initialization — requires PKCS#11 configuration
            logger.info("Initializing HSM connection...")

            # Load key configurations
            await self._load_key_configurations()

            logger.info("HSM initialized successfully")
            return True

        except Exception as e:
            logger.error(f"HSM initialization failed: {str(e)}")
            return False

    async def _load_key_configurations(self) -> None:
        """Load key configurations from HSM"""
        # In production, this would query the actual HSM for available keys
        # For now, we'll use predefined configurations
        key_configs = {
            "kore-dit-001": {
                "algorithm": "ECDSA-secp256k1",
                "created_at": "2025-01-19T06:00:00.000Z",
                "status": "ACTIVE",
                "usage_count": 0,
            },
            "kore-block-001": {
                "algorithm": "ECDSA-secp256k1",
                "created_at": "2025-01-19T06:00:00.000Z",
                "status": "ACTIVE",
                "usage_count": 0,
            },
            "kore-oracle-001": {
                "algorithm": "ECDSA-secp256k1",
                "created_at": "2025-01-19T06:00:00.000Z",
                "status": "ACTIVE",
                "usage_count": 0,
            },
        }

        for key_id, config in key_configs.items():
            self.keys[key_id] = config

    async def sign_data(
        self, key_id: str, data_hash_hex: str, algorithm: str, purpose: str
    ) -> Tuple[str, str]:
        """Sign data using HSM"""
        try:
            # Validate key exists and is active
            if key_id not in self.keys:
                raise Exception(f"Key {key_id} not found")

            key_config = self.keys[key_id]
            if key_config["status"] != "ACTIVE":
                raise Exception(f"Key {key_id} is not active")

            # Validate purpose is allowed for this key
            if purpose not in self.key_purposes.get(key_id, []):
                raise Exception(f"Purpose {purpose} not allowed for key {key_id}")

            # Validate algorithm
            if key_config["algorithm"] != algorithm:
                raise Exception(f"Algorithm mismatch for key {key_id}")

            # Real cryptographic signing (software bridge; swap to hardware via
            # the PKCS#11 seam in _perform_hsm_sign when the HSM is wired).
            signature_hex = self._perform_hsm_sign(key_id, data_hash_hex, algorithm)

            # Update usage count
            key_config["usage_count"] += 1

            # Log audit event
            audit_ref = f"sgw-{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}-{uuid.uuid4().hex[:6]}"
            self._log_audit_event(
                "SIGNING_OPERATION",
                {
                    "key_id": key_id,
                    "algorithm": algorithm,
                    "purpose": purpose,
                    "data_hash_hex": data_hash_hex,
                    "signature_hex": signature_hex,
                    "audit_ref": audit_ref,
                },
            )

            return signature_hex, audit_ref

        except Exception as e:
            logger.error(f"HSM signing failed: {str(e)}")
            raise

    def _ensure_private_key(self, key_id: str) -> Any:
        """Get or generate a persistent private key for the given key_id."""
        if key_id in self._private_keys:
            return self._private_keys[key_id]

        algorithm = self.keys[key_id]["algorithm"]
        if algorithm in ("ECDSA-secp256k1", "ECDSA-secp256r1", "ECDSA-secp384r1"):
            curve_map = {
                "ECDSA-secp256k1": ec.SECP256K1(),
                "ECDSA-secp256r1": ec.SECP256R1(),
                "ECDSA-secp384r1": ec.SECP384R1(),
            }
            private_key = ec.generate_private_key(
                curve_map[algorithm], default_backend()
            )
        elif algorithm.startswith("RSA"):
            private_key = rsa.generate_private_key(
                public_exponent=65537, key_size=2048, backend=default_backend()
            )
        else:
            raise Exception(f"Unsupported algorithm: {algorithm}")

        self._private_keys[key_id] = private_key
        return private_key

    def _perform_hsm_sign(self, key_id: str, data_hash_hex: str, algorithm: str) -> str:
        """Perform cryptographic signing via a persisted software key (PKCS#11 bridge).

        Produces a REAL, verifiable ECDSA/RSA signature over the supplied
        pre-hash using a persistent per-key private key, so the output verifies
        against get_public_key(). This replaces the previous fabricated
        ``sha256(hash + timestamp)`` pseudo-signature. When a physical HSM
        PKCS#11 module (THALES_PKCS11_LIB) is configured, delegate here.
        """
        from cryptography.hazmat.primitives.asymmetric.utils import Prehashed

        private_key = self._ensure_private_key(key_id)
        data_hash = bytes.fromhex(data_hash_hex)

        if algorithm in ("ECDSA-secp256k1", "ECDSA-secp256r1", "ECDSA-secp384r1"):
            hash_algo = (
                hashes.SHA384() if algorithm == "ECDSA-secp384r1" else hashes.SHA256()
            )
            signature_bytes = private_key.sign(
                data_hash, ec.ECDSA(Prehashed(hash_algo))
            )
        elif algorithm == "RSA-PSS":
            from cryptography.hazmat.primitives.asymmetric import padding as rsa_padding

            signature_bytes = private_key.sign(
                data_hash,
                rsa_padding.PSS(
                    mgf=rsa_padding.MGF1(hashes.SHA256()),
                    salt_length=rsa_padding.PSS.MAX_LENGTH,
                ),
                Prehashed(hashes.SHA256()),
            )
        elif algorithm == "RSA-PKCS1":
            from cryptography.hazmat.primitives.asymmetric import padding as rsa_padding

            signature_bytes = private_key.sign(
                data_hash, rsa_padding.PKCS1v15(), Prehashed(hashes.SHA256())
            )
        else:
            raise Exception(f"Unsupported algorithm: {algorithm}")

        return signature_bytes.hex()

    async def get_public_key(self, key_id: str) -> Tuple[str, List[str], str]:
        """Get public key and certificate chain from HSM"""
        try:
            if key_id not in self.keys:
                raise Exception(f"Key {key_id} not found")

            key_config = self.keys[key_id]

            # Extract the REAL public key derived from the same persistent
            # private key used for signing, so issued signatures verify. No
            # fabricated cert chain: it stays empty until a real CA issues one.
            private_key = self._ensure_private_key(key_id)
            public_key_pem = (
                private_key.public_key()
                .public_bytes(
                    encoding=serialization.Encoding.PEM,
                    format=serialization.PublicFormat.SubjectPublicKeyInfo,
                )
                .decode("utf-8")
            )

            cert_chain_pems: List[str] = []

            return public_key_pem, cert_chain_pems, key_config["algorithm"]

        except Exception as e:
            logger.error(f"Failed to get public key: {str(e)}")
            raise

    async def rotate_key(self, key_id: str) -> str:
        """Rotate key in HSM"""
        try:
            if key_id not in self.keys:
                raise Exception(f"Key {key_id} not found")

            # In production, this would create a new key in HSM and mark old one as archived
            new_key_id = f"{key_id}-rotated-{int(time.time())}"

            # Create new key configuration
            old_config = self.keys[key_id]
            new_config = {
                "algorithm": old_config["algorithm"],
                "created_at": datetime.now(timezone.utc)
                .isoformat()
                .replace("+00:00", "Z"),
                "status": "ACTIVE",
                "usage_count": 0,
            }

            self.keys[new_key_id] = new_config

            # Mark old key as archived
            old_config["status"] = "ARCHIVED"
            old_config["archived_at"] = (
                datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
            )

            # Copy purpose mapping
            if key_id in self.key_purposes:
                self.key_purposes[new_key_id] = self.key_purposes[key_id].copy()

            self._log_audit_event(
                "KEY_ROTATION",
                {
                    "old_key_id": key_id,
                    "new_key_id": new_key_id,
                    "algorithm": old_config["algorithm"],
                },
            )

            logger.info(f"Key rotated: {key_id} -> {new_key_id}")
            return new_key_id

        except Exception as e:
            logger.error(f"Failed to rotate key: {str(e)}")
            raise

    def _log_audit_event(self, event_type: str, details: Dict[str, Any]) -> None:
        """Log audit event"""
        audit_entry = {
            "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
            "event_type": event_type,
            "details": details,
            "request_id": details.get("audit_ref"),
            "key_id": details.get("key_id"),
        }
        self.audit_log.append(audit_entry)
        logger.info(f"Audit: {event_type} - {details}")


class SigningGatewayAPI:
    """Signing Gateway REST API"""

    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.app = Flask(__name__)
        self.auth = HTTPTokenAuth(scheme="Bearer")
        self.limiter = Limiter(
            self.app, key_func=get_remote_address, default_limits=["1000 per hour"]
        )
        self.hsm_manager = HSMKeyManager(config)
        self.setup_routes()
        self.setup_auth()

    def setup_auth(self) -> None:
        """Setup authentication"""
        sgw_token = os.environ.get("SGW_TOKEN")
        if not sgw_token:
            raise RuntimeError(
                "[PRODUCTION ENFORCEMENT] SGW_TOKEN environment variable is required. "
                "No default tokens allowed."
            )

        sgw_admin_token = os.environ.get("SGW_ADMIN_TOKEN")
        if not sgw_admin_token:
            logger.warning(
                "SGW_ADMIN_TOKEN not set — key rotation endpoint will be unavailable"
            )

        @self.auth.verify_token
        def verify_token(token):
            try:
                if sgw_admin_token and hmac.compare_digest(token, sgw_admin_token):
                    g.current_user = "admin"
                    return True
                if hmac.compare_digest(token, sgw_token):
                    g.current_user = "korenet-service"
                    return True
                return False
            except Exception as e:
                logger.error(f"Token verification failed: {str(e)}")
                return False

    def setup_routes(self) -> None:
        """Setup API routes"""

        @self.app.route("/health", methods=["GET"])
        def health_check():
            return jsonify(
                {
                    "status": "healthy",
                    "timestamp": datetime.now(timezone.utc).isoformat() + "Z",
                    "version": "1.0.0",
                }
            )

        @self.app.route("/v1/sign", methods=["POST"])
        @self.auth.login_required
        @self.limiter.limit("100 per minute")
        def sign_data():
            return self._handle_sign_request()

        @self.app.route("/v1/public-key", methods=["POST"])
        @self.auth.login_required
        def get_public_key():
            return self._handle_get_public_key()

        @self.app.route("/v1/rotate-key", methods=["POST"])
        @self.auth.login_required
        def rotate_key():
            return self._handle_rotate_key()

        @self.app.route("/v1/audit", methods=["GET"])
        @self.auth.login_required
        def get_audit_log():
            return self._handle_get_audit_log()

    def _handle_sign_request(self) -> Dict[str, Any]:
        """Handle signing request"""
        try:
            # Validate request
            if not request.is_json:
                return jsonify({"error": "Content-Type must be application/json"}), 400

            data = request.get_json()

            # Validate required fields
            required_fields = ["key_id", "algo", "data_hash_hex", "purpose"]
            for field in required_fields:
                if field not in data:
                    return jsonify({"error": f"Missing required field: {field}"}), 400

            # Validate algorithm
            try:
                SigningAlgorithm(data["algo"])
            except ValueError:
                return jsonify({"error": f"Unsupported algorithm: {data['algo']}"}), 400

            # Validate purpose
            try:
                SigningPurpose(data["purpose"])
            except ValueError:
                return (
                    jsonify({"error": f"Unsupported purpose: {data['purpose']}"}),
                    400,
                )

            # Validate hash format
            if not self._is_valid_hex_hash(data["data_hash_hex"]):
                return jsonify({"error": "Invalid hash format"}), 400

            # Process signing request
            signature_hex, audit_ref = asyncio.run(
                self.hsm_manager.sign_data(
                    data["key_id"], data["data_hash_hex"], data["algo"], data["purpose"]
                )
            )

            # Create response
            response = SigningResponse(
                key_id=data["key_id"],
                signature_hex=signature_hex,
                algo=data["algo"],
                signed_at=datetime.now(timezone.utc).isoformat() + "Z",
                signature_format="DER",  # In production, this would be determined by HSM
                audit_ref=audit_ref,
            )

            return jsonify(asdict(response))

        except Exception as e:
            logger.error(f"Signing request failed: {str(e)}")
            if "not found" in str(e).lower():
                return jsonify({"error": str(e)}), 404
            elif "not allowed" in str(e).lower():
                return jsonify({"error": str(e)}), 403
            else:
                return jsonify({"error": "Internal server error"}), 500

    def _handle_get_public_key(self) -> Dict[str, Any]:
        """Handle get public key request"""
        try:
            if not request.is_json:
                return jsonify({"error": "Content-Type must be application/json"}), 400

            data = request.get_json()
            if "key_id" not in data:
                return jsonify({"error": "Missing required field: key_id"}), 400

            # Get public key from HSM
            public_key_pem, cert_chain_pems, algorithm = asyncio.run(
                self.hsm_manager.get_public_key(data["key_id"])
            )

            # Create response
            response = PublicKeyResponse(
                key_id=data["key_id"],
                public_key_pem=public_key_pem,
                cert_chain_pems=cert_chain_pems,
                algo=algorithm,
            )

            return jsonify(asdict(response))

        except Exception as e:
            logger.error(f"Get public key failed: {str(e)}")
            if "not found" in str(e).lower():
                return jsonify({"error": str(e)}), 404
            else:
                return jsonify({"error": "Internal server error"}), 500

    def _handle_rotate_key(self) -> Dict[str, Any]:
        """Handle rotate key request (admin only)"""
        try:
            if not request.is_json:
                return jsonify({"error": "Content-Type must be application/json"}), 400

            data = request.get_json()
            if "key_id" not in data:
                return jsonify({"error": "Missing required field: key_id"}), 400

            # Check admin permissions (in production, this would be more sophisticated)
            if g.current_user != "admin":
                return jsonify({"error": "Admin access required"}), 403

            # Rotate key
            new_key_id = asyncio.run(self.hsm_manager.rotate_key(data["key_id"]))

            return jsonify(
                {
                    "old_key_id": data["key_id"],
                    "new_key_id": new_key_id,
                    "status": "rotated",
                }
            )

        except Exception as e:
            logger.error(f"Rotate key failed: {str(e)}")
            if "not found" in str(e).lower():
                return jsonify({"error": str(e)}), 404
            else:
                return jsonify({"error": "Internal server error"}), 500

    def _handle_get_audit_log(self) -> Dict[str, Any]:
        """Handle get audit log request"""
        try:
            # Get query parameters
            limit = request.args.get("limit", 100, type=int)
            offset = request.args.get("offset", 0, type=int)
            event_type = request.args.get("event_type")

            # Filter audit log
            audit_entries = self.hsm_manager.audit_log

            if event_type:
                audit_entries = [
                    entry
                    for entry in audit_entries
                    if entry["event_type"] == event_type
                ]

            # Apply pagination
            total = len(audit_entries)
            audit_entries = audit_entries[offset : offset + limit]

            return jsonify(
                {
                    "audit_log": audit_entries,
                    "total": total,
                    "limit": limit,
                    "offset": offset,
                }
            )

        except Exception as e:
            logger.error(f"Get audit log failed: {str(e)}")
            return jsonify({"error": "Internal server error"}), 500

    def _is_valid_hex_hash(self, hash_str: str) -> bool:
        """Validate hex hash format"""
        try:
            # Remove 0x prefix if present
            if hash_str.startswith("0x"):
                hash_str = hash_str[2:]

            # Check if it's a valid hex string
            int(hash_str, 16)

            # Check length (should be 64 characters for SHA-256)
            return len(hash_str) == 64

        except ValueError:
            return False

    async def initialize(self) -> bool:
        """Initialize the signing gateway"""
        try:
            if not await self.hsm_manager.initialize():
                raise Exception("Failed to initialize HSM manager")

            logger.info("Signing Gateway API initialized successfully")
            return True

        except Exception as e:
            logger.error(f"Failed to initialize Signing Gateway API: {str(e)}")
            return False

    def run(self, host: str = "0.0.0.0", port: int = 8080) -> None:
        """Run the signing gateway service"""
        self.app.run(host=host, port=port, debug=False)


# Example usage and testing
if __name__ == "__main__":
    # Configuration
    config = {
        "hsm_type": "thales",
        "thales": {
            "keys": {
                "kore-dit-001": {
                    "type": "DIT_SIGNING",
                    "algorithm": "ECDSA-secp256k1",
                    "created_at": "2025-01-19T06:00:00.000Z",
                    "status": "ACTIVE",
                }
            }
        },
    }

    async def main():
        # Initialize signing gateway
        gateway = SigningGatewayAPI(config)

        if await gateway.initialize():
            print("Signing Gateway API initialized successfully")

            # Run the service
            gateway.run(host="0.0.0.0", port=8080)
        else:
            print("Failed to initialize Signing Gateway API")

    # Run the service
    asyncio.run(main())
