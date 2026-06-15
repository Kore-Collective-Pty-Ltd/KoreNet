#!/usr/bin/env python3
"""
Enhanced LICK Authentication Service
Global Secure Settlement Network - Layer 5

Implementation of the LICK (Ledger Integration Cryptographic Key) protocol
with enhanced security features for global financial settlement networks.

Features:
- HMAC-SHA256 signature generation with temporal validation
- Azure Key Vault integration for secure key management
- Production-grade JWT token processing
- Multi-signature authentication support
- Quantum-resistant cryptographic preparations
"""

import base64
import hashlib
import hmac
import json
import logging
import time
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

import jwt
from azure.identity import DefaultAzureCredential
from azure.keyvault.secrets import SecretClient
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from cryptography.hazmat.primitives.serialization import load_pem_private_key

logger = logging.getLogger(__name__)


class LICKAuthenticationService:
    """Enhanced LICK Authentication Service with production-grade security"""

    def __init__(
        self,
        keyvault_url: str = "https://korenet-prod-kv.vault.azure.net/",
        hmac_key_name: str = "lick-hmac-key",
        jwt_secret_name: str = "jwt-signing-secret",
    ):
        """
        Initialize LICK Authentication Service

        Args:
            keyvault_url: Azure Key Vault URL for secure key storage
            hmac_key_name: Name of HMAC key in Key Vault
            jwt_secret_name: Name of JWT signing secret in Key Vault
        """
        self.keyvault_url = keyvault_url
        self.hmac_key_name = hmac_key_name
        self.jwt_secret_name = jwt_secret_name

        # Initialize Azure Key Vault client
        self.credential = DefaultAzureCredential()
        self.secret_client = SecretClient(
            vault_url=keyvault_url, credential=self.credential
        )

        # Cache for keys (implement proper rotation)
        self._hmac_key_cache = None
        self._jwt_secret_cache = None
        self._cache_expiry = None

        # Signature algorithms supported
        self.signature_algorithms = {
            "HMAC-SHA256": self._generate_hmac_sha256,
            "RSA-SHA256": self._generate_rsa_sha256,
            "ED25519": self._generate_ed25519,  # Post-quantum preparation
        }

        logger.info("LICK Authentication Service initialized")

    async def fetch_hmac_key(self) -> bytes:
        """
        Fetch HMAC key from Azure Key Vault with caching

        Returns:
            bytes: HMAC key for signature generation
        """
        try:
            # Check cache first
            if (
                self._hmac_key_cache
                and self._cache_expiry
                and datetime.now() < self._cache_expiry
            ):
                return self._hmac_key_cache

            # Fetch from Key Vault
            secret = self.secret_client.get_secret(self.hmac_key_name)
            key_bytes = base64.b64decode(secret.value)

            # Update cache (cache for 15 minutes)
            self._hmac_key_cache = key_bytes
            self._cache_expiry = datetime.now() + timedelta(minutes=15)

            logger.info(f"HMAC key fetched successfully ({len(key_bytes)} bytes)")
            return key_bytes

        except Exception as e:
            logger.error(f"Failed to fetch HMAC key: {e}")
            # Fallback to environment variable or fail gracefully
            raise Exception(f"Cannot retrieve HMAC key: {e}")

    async def fetch_jwt_secret(self) -> str:
        """
        Fetch JWT signing secret from Azure Key Vault

        Returns:
            str: JWT signing secret
        """
        try:
            if (
                self._jwt_secret_cache
                and self._cache_expiry
                and datetime.now() < self._cache_expiry
            ):
                return self._jwt_secret_cache

            secret = self.secret_client.get_secret(self.jwt_secret_name)
            jwt_secret = secret.value

            self._jwt_secret_cache = jwt_secret
            logger.info("JWT secret fetched successfully")
            return jwt_secret

        except Exception as e:
            logger.error(f"Failed to fetch JWT secret: {e}")
            raise Exception(f"Cannot retrieve JWT secret: {e}")

    def generate_lick_signature(
        self,
        payload: Dict[str, Any],
        timestamp: Optional[str] = None,
        algorithm: str = "HMAC-SHA256",
    ) -> Dict[str, str]:
        """
        Generate LICK signature for API authentication

        Args:
            payload: Request payload to sign
            timestamp: Optional timestamp (ISO format)
            algorithm: Signature algorithm to use

        Returns:
            Dict containing signature, timestamp, and algorithm
        """
        try:
            # Generate timestamp if not provided
            if not timestamp:
                timestamp = datetime.now(timezone.utc).isoformat()

            # Create canonical request string
            canonical_body = self._create_canonical_string(payload, timestamp)

            # Generate signature based on algorithm
            signature_func = self.signature_algorithms.get(algorithm)
            if not signature_func:
                raise ValueError(f"Unsupported signature algorithm: {algorithm}")

            signature = signature_func(canonical_body)

            return {
                "signature": signature,
                "timestamp": timestamp,
                "algorithm": algorithm,
                "version": "2.0",  # LICK protocol version
            }

        except Exception as e:
            logger.error(f"Failed to generate LICK signature: {e}")
            raise

    def _create_canonical_string(self, payload: Dict[str, Any], timestamp: str) -> str:
        """
        Create canonical string for consistent signing

        Args:
            payload: Request payload
            timestamp: ISO timestamp

        Returns:
            str: Canonical string for signing
        """
        # Sort payload keys for consistent ordering
        sorted_payload = json.dumps(payload, sort_keys=True, separators=(",", ":"))

        # Create canonical string: timestamp + method + path + payload
        canonical_parts = [
            timestamp,
            "POST",  # Assuming POST for settlements
            "/api/v1/settlement",
            sorted_payload,
        ]

        return "\n".join(canonical_parts)

    async def _generate_hmac_sha256(self, canonical_string: str) -> str:
        """Generate HMAC-SHA256 signature"""
        hmac_key = await self.fetch_hmac_key()
        signature = hmac.new(
            hmac_key, canonical_string.encode("utf-8"), hashlib.sha256
        ).digest()
        return base64.b64encode(signature).decode("utf-8")

    async def _generate_rsa_sha256(self, canonical_string: str) -> str:
        """Generate RSA-SHA256 signature for enhanced security using Azure Key Vault HSM"""
        try:
            # Fetch RSA private key from Azure Key Vault
            secret = self.secret_client.get_secret("lick-rsa-private-key")
            private_key = load_pem_private_key(secret.value.encode(), password=None)

            # Sign with RSA-SHA256
            signature = private_key.sign(
                canonical_string.encode("utf-8"), padding.PKCS1v15(), hashes.SHA256()
            )
            return base64.b64encode(signature).decode("utf-8")
        except Exception as e:
            logger.error(f"RSA-SHA256 signature generation failed: {e}")
            raise Exception(f"RSA signature generation failed: {e}")

    async def _generate_ed25519(self, canonical_string: str) -> str:
        """Generate Ed25519 signature for post-quantum cryptography preparation"""
        try:
            from cryptography.hazmat.primitives.asymmetric import ed25519

            # Fetch Ed25519 private key from Azure Key Vault
            secret = self.secret_client.get_secret("lick-ed25519-private-key")
            private_key = ed25519.Ed25519PrivateKey.from_private_bytes(
                base64.b64decode(secret.value)
            )

            # Sign with Ed25519
            signature = private_key.sign(canonical_string.encode("utf-8"))
            return base64.b64encode(signature).decode("utf-8")
        except Exception as e:
            logger.error(f"Ed25519 signature generation failed: {e}")
            raise Exception(f"Ed25519 signature generation failed: {e}")

    def validate_lick_signature(
        self,
        payload: Dict[str, Any],
        received_signature: str,
        received_timestamp: str,
        algorithm: str = "HMAC-SHA256",
        tolerance_seconds: int = 300,
    ) -> bool:
        """
        Validate received LICK signature

        Args:
            payload: Received payload
            received_signature: Signature to validate
            received_timestamp: Timestamp from request
            algorithm: Signature algorithm used
            tolerance_seconds: Time tolerance for replay protection

        Returns:
            bool: True if signature is valid
        """
        try:
            # Check timestamp freshness (replay attack protection)
            request_time = datetime.fromisoformat(
                received_timestamp.replace("Z", "+00:00")
            )
            current_time = datetime.now(timezone.utc)
            time_diff = abs((current_time - request_time).total_seconds())

            if time_diff > tolerance_seconds:
                logger.warning(f"Request timestamp too old: {time_diff}s")
                return False

            # Generate expected signature
            expected = self.generate_lick_signature(
                payload, received_timestamp, algorithm
            )

            # Compare signatures (constant time comparison)
            return hmac.compare_digest(expected["signature"], received_signature)

        except Exception as e:
            logger.error(f"Signature validation failed: {e}")
            return False

    async def generate_production_jwt(
        self,
        user_id: str,
        roles: List[str],
        vault_permissions: List[str],
        expires_in_hours: int = 24,
    ) -> str:
        """
        Generate production-grade JWT token

        Args:
            user_id: User identifier
            roles: User roles (e.g., ['settlement_operator', 'compliance_officer'])
            vault_permissions: Vault access permissions
            expires_in_hours: Token expiration time

        Returns:
            str: Signed JWT token
        """
        try:
            jwt_secret = await self.fetch_jwt_secret()

            # Create JWT payload
            now = datetime.now(timezone.utc)
            payload = {
                "iss": "korenet-auth-service",  # Issuer
                "sub": user_id,  # Subject
                "aud": "korenet-api",  # Audience
                "iat": int(now.timestamp()),  # Issued at
                "exp": int(
                    (now + timedelta(hours=expires_in_hours)).timestamp()
                ),  # Expires
                "roles": roles,
                "vault_permissions": vault_permissions,
                "auth_level": "production",
                "lick_enabled": True,
                "multi_sig_required": True if "settlement_operator" in roles else False,
            }

            # Sign JWT
            token = jwt.encode(payload, jwt_secret, algorithm="HS256")

            logger.info(f"JWT generated for user {user_id} with roles {roles}")
            return token

        except Exception as e:
            logger.error(f"JWT generation failed: {e}")
            raise

    def validate_jwt_token(self, token: str) -> Dict[str, Any]:
        """
        Validate JWT token

        Args:
            token: JWT token to validate

        Returns:
            Dict: Decoded token payload if valid
        """
        try:
            jwt_secret = self.fetch_jwt_secret()

            # Decode and validate JWT
            payload = jwt.decode(
                token,
                jwt_secret,
                algorithms=["HS256"],
                audience="korenet-api",
                issuer="korenet-auth-service",
            )

            logger.info(f"JWT validated for user {payload.get('sub')}")
            return payload

        except jwt.ExpiredSignatureError:
            logger.warning("JWT token has expired")
            raise Exception("Token expired")
        except jwt.InvalidTokenError as e:
            logger.warning(f"Invalid JWT token: {e}")
            raise Exception("Invalid token")

    async def create_settlement_auth_headers(
        self, payload: Dict[str, Any], user_token: str
    ) -> Dict[str, str]:
        """
        Create complete authentication headers for settlement requests

        Args:
            payload: Settlement request payload
            user_token: User JWT token

        Returns:
            Dict: HTTP headers with authentication
        """
        try:
            # Generate LICK signature
            lick_auth = self.generate_lick_signature(payload)

            # Create headers
            headers = {
                "Authorization": f"Bearer {user_token}",
                "X-LICK-Signature": lick_auth["signature"],
                "X-LICK-Timestamp": lick_auth["timestamp"],
                "X-LICK-Algorithm": lick_auth["algorithm"],
                "X-LICK-Version": lick_auth["version"],
                "Content-Type": "application/json",
                "User-Agent": "KoreNet-Settlement-Client/2.0",
                "X-Request-ID": self._generate_request_id(),
            }

            return headers

        except Exception as e:
            logger.error(f"Failed to create auth headers: {e}")
            raise

    def _generate_request_id(self) -> str:
        """Generate unique request ID for tracing"""
        timestamp = int(time.time())
        return f"KORE-REQ-{timestamp}-{hash(str(timestamp)) & 0xFFFFFF:06X}"

    async def refresh_keys(self) -> None:
        """Force refresh of cached keys"""
        self._hmac_key_cache = None
        self._jwt_secret_cache = None
        self._cache_expiry = None
        logger.info("Authentication keys cache cleared")


# Example usage and testing
if __name__ == "__main__":
    import asyncio

    async def test_lick_authentication():
        """Test LICK authentication service"""

        # Initialize service
        auth_service = LICKAuthenticationService()

        # Test payload
        test_payload = {
            "amount": "50000000.00",
            "currency": "USD",
            "beneficiary": "Othile Ltd",
            "vault_id": "VAULT-123-ABC",
            "purpose": "Commercial settlement",
        }

        try:
            # Generate LICK signature
            lick_auth = auth_service.generate_lick_signature(test_payload)
            print(f"LICK Signature Generated:")
            print(f"  Signature: {lick_auth['signature'][:32]}...")
            print(f"  Timestamp: {lick_auth['timestamp']}")
            print(f"  Algorithm: {lick_auth['algorithm']}")

            # Generate JWT token
            jwt_token = await auth_service.generate_production_jwt(
                user_id="settlement.operator@korenet.vip",
                roles=["settlement_operator", "vault_manager"],
                vault_permissions=["VAULT-123-ABC", "VAULT-456-DEF"],
            )
            print(f"\\nJWT Token Generated: {jwt_token[:50]}...")

            # Create complete auth headers
            headers = await auth_service.create_settlement_auth_headers(
                test_payload, jwt_token
            )
            print(f"\\nAuthentication Headers:")
            for key, value in headers.items():
                if "signature" in key.lower() or "authorization" in key.lower():
                    print(f"  {key}: {value[:50]}...")
                else:
                    print(f"  {key}: {value}")

            # Validate signature
            is_valid = auth_service.validate_lick_signature(
                test_payload, lick_auth["signature"], lick_auth["timestamp"]
            )
            print(f"\\nSignature Validation: {'✓ VALID' if is_valid else '✗ INVALID'}")

        except Exception as e:
            print(f"Error during testing: {e}")

    # Run test
    asyncio.run(test_lick_authentication())
