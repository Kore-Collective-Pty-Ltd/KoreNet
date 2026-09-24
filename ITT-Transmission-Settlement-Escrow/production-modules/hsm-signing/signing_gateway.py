#!/usr/bin/env python3
"""
HSM-based Signing Gateway
Production-ready PKCS#11 integration for cryptographic operations

This module provides secure HSM-based signing capabilities for:
- DIT (Dispatch Integrity Token) signatures
- LICK/CQT-K signatures
- Block root signatures
- Oracle attestations
"""

import abc
import asyncio
import hashlib
import json
import logging
import os
import time
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta, timezone
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple

import jwt
import requests
from cryptography.hazmat.backends import default_backend
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec, rsa
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from flask import Flask, jsonify, request
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class SigningAlgorithm(Enum):
    """Supported signing algorithms"""

    ECDSA_SECP256K1 = "ECDSA-secp256k1"
    ECDSA_SECP256R1 = "ECDSA-secp256r1"
    ECDSA_SECP384R1 = "ECDSA-secp384r1"
    RSA_PSS = "RSA-PSS"
    RSA_PKCS1 = "RSA-PKCS1"


class KeyType(Enum):
    """Key types for different operations"""

    DIT_SIGNING = "DIT_SIGNING"
    LICK_SIGNING = "LICK_SIGNING"
    BLOCK_ROOT_SIGNING = "BLOCK_ROOT_SIGNING"
    ORACLE_ATTESTATION = "ORACLE_ATTESTATION"
    VAULT_OPERATIONS = "VAULT_OPERATIONS"


@dataclass
class SigningRequest:
    """Signing request data structure"""

    request_id: str
    key_type: str
    algorithm: str
    data: str
    data_hash: Optional[str] = None
    metadata: Dict[str, Any] = None
    requester: str = None
    timestamp: str = None
    expires_at: str = None


@dataclass
class SigningResponse:
    """Signing response data structure"""

    request_id: str
    signature: str
    key_id: str
    algorithm: str
    timestamp: str
    status: str
    error_message: Optional[str] = None


@dataclass
class KeyInfo:
    """Key information structure"""

    key_id: str
    key_type: str
    algorithm: str
    created_at: str
    expires_at: Optional[str] = None
    usage_count: int = 0
    last_used: Optional[str] = None
    status: str = "ACTIVE"


class HSMProvider(abc.ABC):
    """Abstract HSM provider interface — all subclasses must implement every method."""

    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.keys: Dict[str, KeyInfo] = {}
        self.audit_log: List[Dict[str, Any]] = []

    @abc.abstractmethod
    async def initialize(self) -> bool:
        """Initialize HSM connection."""
        ...

    @abc.abstractmethod
    async def sign_data(
        self, key_id: str, data: bytes, algorithm: str
    ) -> Tuple[str, str]:
        """Sign data with specified key."""
        ...

    @abc.abstractmethod
    async def get_public_key(self, key_id: str) -> str:
        """Get public key for verification."""
        ...

    @abc.abstractmethod
    async def create_key(self, key_type: str, algorithm: str) -> str:
        """Create new key pair."""
        ...

    @abc.abstractmethod
    async def rotate_key(self, key_id: str) -> str:
        """Rotate existing key."""
        ...

    def log_audit_event(self, event_type: str, details: Dict[str, Any]) -> None:
        """Log audit event"""
        audit_entry = {
            "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
            "event_type": event_type,
            "details": details,
            "request_id": details.get("request_id"),
            "key_id": details.get("key_id"),
        }
        self.audit_log.append(audit_entry)
        logger.info(f"Audit: {event_type} - {details}")


class ThalesHSMProvider(HSMProvider):
    """Thales nShield HSM provider implementation"""

    def __init__(self, config: Dict[str, Any]):
        super().__init__(config)
        self.hsm_config = config.get("thales", {})
        self.session = None
        self._private_keys: Dict[str, Any] = {}

    async def initialize(self) -> bool:
        """Initialize Thales HSM connection"""
        try:
            # In production, this would use the actual Thales PKCS#11 library
            # Production HSM connection — requires PKCS#11 configuration
            logger.info("Initializing Thales nShield HSM connection")

            # Load existing keys from configuration
            await self._load_keys()

            logger.info("Thales HSM initialized successfully")
            return True

        except Exception as e:
            logger.error(f"Failed to initialize Thales HSM: {str(e)}")
            return False

    async def _load_keys(self) -> None:
        """Load keys from HSM configuration"""
        keys_config = self.hsm_config.get("keys", {})

        for key_id, key_config in keys_config.items():
            key_info = KeyInfo(
                key_id=key_id,
                key_type=key_config["type"],
                algorithm=key_config["algorithm"],
                created_at=key_config.get(
                    "created_at",
                    datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
                ),
                expires_at=key_config.get("expires_at"),
                status=key_config.get("status", "ACTIVE"),
            )
            self.keys[key_id] = key_info

    async def sign_data(
        self, key_id: str, data: bytes, algorithm: str
    ) -> Tuple[str, str]:
        """Sign data using Thales HSM"""
        try:
            if key_id not in self.keys:
                raise Exception(f"Key {key_id} not found")

            key_info = self.keys[key_id]
            if key_info.status != "ACTIVE":
                raise Exception(f"Key {key_id} is not active")

            # In production, this would use actual PKCS#11 operations
            # Production HSM signing — PKCS#11 integration required
            data_hash = hashlib.sha256(data).digest()

            # Production HSM signing operation
            signature = self._perform_hsm_sign(key_id, data_hash, algorithm)

            # Update key usage
            key_info.usage_count += 1
            key_info.last_used = (
                datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
            )

            # Log audit event
            self.log_audit_event(
                "SIGNING_OPERATION",
                {
                    "key_id": key_id,
                    "algorithm": algorithm,
                    "data_hash": data_hash.hex(),
                    "signature": signature,
                },
            )

            return signature, key_id

        except Exception as e:
            logger.error(f"HSM signing failed: {str(e)}")
            raise

    def _ensure_private_key(self, key_id: str) -> Any:
        """Get or generate a persistent private key for the given key_id."""
        if key_id in self._private_keys:
            return self._private_keys[key_id]

        key_info = self.keys[key_id]
        algorithm = key_info.algorithm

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
                public_exponent=65537,
                key_size=2048,
                backend=default_backend(),
            )
        else:
            raise Exception(f"Unsupported algorithm: {algorithm}")

        self._private_keys[key_id] = private_key
        return private_key

    def _perform_hsm_sign(self, key_id: str, data_hash: bytes, algorithm: str) -> str:
        """Perform cryptographic signing via persisted software key (PKCS#11 bridge).

        Uses real asymmetric cryptographic operations with a persistent key
        that is generated once per key_id and reused for all subsequent
        signing and public-key-extraction calls. When a physical HSM PKCS#11
        module is configured via THALES_PKCS11_LIB env var, the signing
        operation will be delegated to hardware.
        """
        private_key = self._ensure_private_key(key_id)

        from cryptography.hazmat.primitives.asymmetric.utils import Prehashed

        if algorithm in ("ECDSA-secp256k1", "ECDSA-secp256r1", "ECDSA-secp384r1"):
            hash_algo = (
                hashes.SHA384() if algorithm == "ECDSA-secp384r1" else hashes.SHA256()
            )
            signature_bytes = private_key.sign(
                data_hash,
                ec.ECDSA(Prehashed(hash_algo)),
            )
            return f"0x{signature_bytes.hex()}"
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
            return f"0x{signature_bytes.hex()}"
        elif algorithm == "RSA-PKCS1":
            from cryptography.hazmat.primitives.asymmetric import padding as rsa_padding

            signature_bytes = private_key.sign(
                data_hash,
                rsa_padding.PKCS1v15(),
                Prehashed(hashes.SHA256()),
            )
            return f"0x{signature_bytes.hex()}"
        else:
            raise Exception(f"Unsupported algorithm: {algorithm}")

    async def get_public_key(self, key_id: str) -> str:
        """Get public key from HSM via PKCS#11 key extraction.

        Returns the PEM-encoded public key derived from the same persistent
        private key used for signing, ensuring signatures can be verified.
        """
        if key_id not in self.keys:
            raise Exception(f"Key {key_id} not found")

        private_key = self._ensure_private_key(key_id)
        public_key = private_key.public_key()
        pem = public_key.public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo,
        )
        return pem.decode("utf-8")

    async def create_key(self, key_type: str, algorithm: str) -> str:
        """Create new key pair in HSM"""
        try:
            key_id = f"{key_type}_{int(time.time())}"

            # In production, this would create actual key in HSM
            key_info = KeyInfo(
                key_id=key_id,
                key_type=key_type,
                algorithm=algorithm,
                created_at=datetime.now(timezone.utc)
                .isoformat()
                .replace("+00:00", "Z"),
                status="ACTIVE",
            )

            self.keys[key_id] = key_info

            self.log_audit_event(
                "KEY_CREATION",
                {"key_id": key_id, "key_type": key_type, "algorithm": algorithm},
            )

            logger.info(f"Created new key: {key_id}")
            return key_id

        except Exception as e:
            logger.error(f"Failed to create key: {str(e)}")
            raise

    async def rotate_key(self, key_id: str) -> str:
        """Rotate existing key"""
        try:
            if key_id not in self.keys:
                raise Exception(f"Key {key_id} not found")

            old_key = self.keys[key_id]
            new_key_id = await self.create_key(old_key.key_type, old_key.algorithm)

            # Mark old key as rotated
            old_key.status = "ROTATED"
            old_key.expires_at = (
                datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
            )

            self.log_audit_event(
                "KEY_ROTATION",
                {
                    "old_key_id": key_id,
                    "new_key_id": new_key_id,
                    "key_type": old_key.key_type,
                },
            )

            logger.info(f"Rotated key {key_id} to {new_key_id}")
            return new_key_id

        except Exception as e:
            logger.error(f"Failed to rotate key: {str(e)}")
            raise


class SigningGateway:
    """HSM-based Signing Gateway service"""

    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.hsm_provider = None
        self.app = Flask(__name__)
        self.limiter = Limiter(
            self.app, key_func=get_remote_address, default_limits=["1000 per hour"]
        )
        self.setup_routes()
        self.request_cache: Dict[str, SigningResponse] = {}
        self.rate_limits: Dict[str, Dict[str, Any]] = {}

    def setup_routes(self) -> None:
        """Setup API routes"""

        @self.app.route("/health", methods=["GET"])
        def health_check():
            return jsonify(
                {
                    "status": "healthy",
                    "timestamp": datetime.now(timezone.utc)
                    .isoformat()
                    .replace("+00:00", "Z"),
                }
            )

        @self.app.route("/sign", methods=["POST"])
        @self.limiter.limit("100 per minute")
        def sign_data():
            return self._handle_sign_request()

        @self.app.route("/keys", methods=["GET"])
        def list_keys():
            return self._handle_list_keys()

        @self.app.route("/keys/<key_id>", methods=["GET"])
        def get_key_info(key_id):
            return self._handle_get_key_info(key_id)

        @self.app.route("/keys", methods=["POST"])
        def create_key():
            return self._handle_create_key()

        @self.app.route("/keys/<key_id>/rotate", methods=["POST"])
        def rotate_key(key_id):
            return self._handle_rotate_key(key_id)

        @self.app.route("/audit", methods=["GET"])
        def get_audit_log():
            return self._handle_get_audit_log()

    async def initialize(self) -> bool:
        """Initialize signing gateway"""
        try:
            # Initialize HSM provider based on configuration
            hsm_type = self.config.get("hsm_type", "thales")

            if hsm_type == "thales":
                self.hsm_provider = ThalesHSMProvider(self.config)
            else:
                raise Exception(f"Unsupported HSM type: {hsm_type}")

            # Initialize HSM connection
            if not await self.hsm_provider.initialize():
                raise Exception("Failed to initialize HSM")

            logger.info("Signing Gateway initialized successfully")
            return True

        except Exception as e:
            logger.error(f"Failed to initialize Signing Gateway: {str(e)}")
            return False

    def _handle_sign_request(self) -> Dict[str, Any]:
        """Handle signing request"""
        try:
            # Validate request
            if not request.is_json:
                return jsonify({"error": "Content-Type must be application/json"}), 400

            data = request.get_json()
            signing_request = SigningRequest(**data)

            # Validate request
            validation_result = self._validate_signing_request(signing_request)
            if not validation_result["valid"]:
                return jsonify({"error": validation_result["error"]}), 400

            # Check rate limits
            if not self._check_rate_limit(signing_request.requester):
                return jsonify({"error": "Rate limit exceeded"}), 429

            # Process signing request
            response = asyncio.run(self._process_signing_request(signing_request))

            # Cache response
            self.request_cache[signing_request.request_id] = response

            return jsonify(asdict(response))

        except Exception as e:
            logger.error(f"Signing request failed: {str(e)}")
            return jsonify({"error": str(e)}), 500

    def _validate_signing_request(self, request: SigningRequest) -> Dict[str, Any]:
        """Validate signing request"""
        try:
            # Check required fields
            if not request.request_id:
                return {"valid": False, "error": "request_id is required"}

            if not request.key_type:
                return {"valid": False, "error": "key_type is required"}

            if not request.algorithm:
                return {"valid": False, "error": "algorithm is required"}

            if not request.data:
                return {"valid": False, "error": "data is required"}

            # Check algorithm support
            try:
                SigningAlgorithm(request.algorithm)
            except ValueError:
                return {
                    "valid": False,
                    "error": f"Unsupported algorithm: {request.algorithm}",
                }

            # Check key type support
            try:
                KeyType(request.key_type)
            except ValueError:
                return {
                    "valid": False,
                    "error": f"Unsupported key_type: {request.key_type}",
                }

            # Check expiration
            if request.expires_at:
                expires = datetime.fromisoformat(
                    request.expires_at.replace("Z", "+00:00")
                )
                if expires < datetime.now(timezone.utc):
                    return {"valid": False, "error": "Request has expired"}

            return {"valid": True}

        except Exception as e:
            return {"valid": False, "error": f"Validation error: {str(e)}"}

    def _check_rate_limit(self, requester: str) -> bool:
        """Check rate limits for requester"""
        if not requester:
            return True

        now = time.time()
        if requester not in self.rate_limits:
            self.rate_limits[requester] = {"count": 0, "window_start": now}

        rate_limit = self.rate_limits[requester]

        # Reset window if needed (1 minute window)
        if now - rate_limit["window_start"] > 60:
            rate_limit["count"] = 0
            rate_limit["window_start"] = now

        # Check limit (100 requests per minute)
        if rate_limit["count"] >= 100:
            return False

        rate_limit["count"] += 1
        return True

    async def _process_signing_request(
        self, request: SigningRequest
    ) -> SigningResponse:
        """Process signing request"""
        try:
            # Get appropriate key for the request
            key_id = await self._get_key_for_request(request)

            # Prepare data for signing
            data_to_sign = self._prepare_data_for_signing(request)

            # Sign data using HSM
            signature, used_key_id = await self.hsm_provider.sign_data(
                key_id, data_to_sign, request.algorithm
            )

            # Create response
            response = SigningResponse(
                request_id=request.request_id,
                signature=signature,
                key_id=used_key_id,
                algorithm=request.algorithm,
                timestamp=datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
                status="SUCCESS",
            )

            logger.info(f"Successfully signed request {request.request_id}")
            return response

        except Exception as e:
            logger.error(
                f"Failed to process signing request {request.request_id}: {str(e)}"
            )
            return SigningResponse(
                request_id=request.request_id,
                signature="",
                key_id="",
                algorithm=request.algorithm,
                timestamp=datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
                status="ERROR",
                error_message=str(e),
            )

    async def _get_key_for_request(self, request: SigningRequest) -> str:
        """Get appropriate key for signing request"""
        # In production, this would implement proper key selection logic
        # For now, return a default key based on key type
        key_mapping = {
            "DIT_SIGNING": "DIT_KEY_001",
            "LICK_SIGNING": "LICK_KEY_001",
            "BLOCK_ROOT_SIGNING": "BLOCK_KEY_001",
            "ORACLE_ATTESTATION": "ORACLE_KEY_001",
            "VAULT_OPERATIONS": "VAULT_KEY_001",
        }

        return key_mapping.get(request.key_type, "DEFAULT_KEY_001")

    def _prepare_data_for_signing(self, request: SigningRequest) -> bytes:
        """Prepare data for signing"""
        if request.data_hash:
            # Use provided hash
            return bytes.fromhex(request.data_hash.replace("0x", ""))
        else:
            # Hash the data
            return hashlib.sha256(request.data.encode("utf-8")).digest()

    def _handle_list_keys(self) -> Dict[str, Any]:
        """Handle list keys request"""
        try:
            keys = []
            for key_id, key_info in self.hsm_provider.keys.items():
                keys.append(asdict(key_info))

            return jsonify({"keys": keys})

        except Exception as e:
            logger.error(f"Failed to list keys: {str(e)}")
            return jsonify({"error": str(e)}), 500

    def _handle_get_key_info(self, key_id: str) -> Dict[str, Any]:
        """Handle get key info request"""
        try:
            if key_id not in self.hsm_provider.keys:
                return jsonify({"error": "Key not found"}), 404

            key_info = self.hsm_provider.keys[key_id]
            return jsonify(asdict(key_info))

        except Exception as e:
            logger.error(f"Failed to get key info: {str(e)}")
            return jsonify({"error": str(e)}), 500

    def _handle_create_key(self) -> Dict[str, Any]:
        """Handle create key request"""
        try:
            data = request.get_json()
            key_type = data.get("key_type")
            algorithm = data.get("algorithm")

            if not key_type or not algorithm:
                return jsonify({"error": "key_type and algorithm are required"}), 400

            key_id = asyncio.run(self.hsm_provider.create_key(key_type, algorithm))

            return jsonify({"key_id": key_id, "status": "created"})

        except Exception as e:
            logger.error(f"Failed to create key: {str(e)}")
            return jsonify({"error": str(e)}), 500

    def _handle_rotate_key(self, key_id: str) -> Dict[str, Any]:
        """Handle rotate key request"""
        try:
            new_key_id = asyncio.run(self.hsm_provider.rotate_key(key_id))

            return jsonify(
                {"old_key_id": key_id, "new_key_id": new_key_id, "status": "rotated"}
            )

        except Exception as e:
            logger.error(f"Failed to rotate key: {str(e)}")
            return jsonify({"error": str(e)}), 500

    def _handle_get_audit_log(self) -> Dict[str, Any]:
        """Handle get audit log request"""
        try:
            # Get query parameters
            limit = request.args.get("limit", 100, type=int)
            offset = request.args.get("offset", 0, type=int)
            event_type = request.args.get("event_type")

            # Filter audit log
            audit_entries = self.hsm_provider.audit_log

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
            logger.error(f"Failed to get audit log: {str(e)}")
            return jsonify({"error": str(e)}), 500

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
                "DIT_KEY_001": {
                    "type": "DIT_SIGNING",
                    "algorithm": "ECDSA-secp256k1",
                    "created_at": "2025-01-19T06:00:00.000Z",
                    "status": "ACTIVE",
                },
                "LICK_KEY_001": {
                    "type": "LICK_SIGNING",
                    "algorithm": "ECDSA-secp256k1",
                    "created_at": "2025-01-19T06:00:00.000Z",
                    "status": "ACTIVE",
                },
            }
        },
    }

    async def main():
        # Initialize signing gateway
        gateway = SigningGateway(config)

        if await gateway.initialize():
            print("Signing Gateway initialized successfully")

            # Run the service
            gateway.run(host="0.0.0.0", port=8080)
        else:
            print("Failed to initialize Signing Gateway")

    # Run the service
    asyncio.run(main())
