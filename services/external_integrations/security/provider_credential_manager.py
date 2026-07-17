#!/usr/bin/env python3
"""
Provider Credential Management System for KoreNet
Secure storage and management of external provider credentials
"""

import os
import json
import logging
from typing import Dict, Any, Optional
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
import base64
import hashlib
from datetime import datetime, timezone
import asyncio
import aiofiles
import redis.asyncio as redis
from pathlib import Path


class ProviderCredentialManager:
    """
    Secure credential management for external providers
    Supports encryption, rotation, and secure storage
    """

    def __init__(
        self,
        master_key: Optional[str] = None,
        redis_url: Optional[str] = None,
        storage_path: str = "/app/credentials",
    ):
        self.logger = logging.getLogger(__name__)

        # Initialize encryption
        self.master_key = master_key or os.getenv("CREDENTIAL_MASTER_KEY")
        if not self.master_key:
            raise ValueError("Master key required for credential encryption")

        self.fernet = self._setup_encryption()

        # Storage configuration
        self.storage_path = Path(storage_path)
        self.storage_path.mkdir(parents=True, exist_ok=True)

        # Redis for caching (optional)
        self.redis_url = redis_url or os.getenv("REDIS_URL")
        self.redis_client = None

        # Credential store
        self.credentials = {}

        # Provider categories
        self.provider_categories = {
            "crypto_exchanges": [
                "ovex",
                "okx",
                "coinbase",
                "kraken",
                "binance",
                "nowpayments",
                "spectracoin",
            ],
            "payment_processors": ["stripe", "paystack", "flutterwave", "vertofx"],
            "card_networks": [
                "visa",
                "mastercard",
                "unionpay",
                "eagleflycard",
                "ultracard",
            ],
            "financial_services": ["wise", "revolut", "payoneer"],
            "vale_bridge": ["vale"],
        }

    def _setup_encryption(self) -> Fernet:
        """Setup encryption using master key"""
        # Derive key from master key
        kdf = PBKDF2HMAC(
            algorithm=hashes.SHA256(),
            length=32,
            salt=b"korenet_credentials",
            iterations=100000,
        )
        key = base64.urlsafe_b64encode(kdf.derive(self.master_key.encode()))
        return Fernet(key)

    async def initialize(self):
        """Initialize credential manager"""
        self.logger.info("Initializing Provider Credential Manager...")

        # Initialize Redis connection if available
        if self.redis_url:
            try:
                self.redis_client = redis.from_url(self.redis_url)
                await self.redis_client.ping()
                self.logger.info("Redis connection established for credential caching")
            except Exception as e:
                self.logger.warning(f"Redis connection failed: {e}")
                self.redis_client = None

        # Load existing credentials
        await self.load_credentials()

        self.logger.info("Provider Credential Manager initialized")

    async def load_credentials(self):
        """Load credentials from storage"""
        try:
            credential_file = self.storage_path / "credentials.enc"
            if credential_file.exists():
                async with aiofiles.open(credential_file, "rb") as f:
                    encrypted_data = await f.read()

                decrypted_data = self.fernet.decrypt(encrypted_data)
                self.credentials = json.loads(decrypted_data.decode())

                self.logger.info(
                    f"Loaded credentials for {len(self.credentials)} providers"
                )
            else:
                self.logger.info("No existing credentials found, starting fresh")

        except Exception as e:
            self.logger.error(f"Failed to load credentials: {e}")
            self.credentials = {}

    async def save_credentials(self):
        """Save credentials to storage"""
        try:
            credential_data = json.dumps(self.credentials).encode()
            encrypted_data = self.fernet.encrypt(credential_data)

            credential_file = self.storage_path / "credentials.enc"
            async with aiofiles.open(credential_file, "wb") as f:
                await f.write(encrypted_data)

            # Create backup
            backup_file = (
                self.storage_path
                / f"credentials_backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}.enc"
            )
            async with aiofiles.open(backup_file, "wb") as f:
                await f.write(encrypted_data)

            self.logger.info("Credentials saved and backed up")

        except Exception as e:
            self.logger.error(f"Failed to save credentials: {e}")
            raise

    async def store_credential(
        self,
        provider_id: str,
        credential_data: Dict[str, Any],
        category: Optional[str] = None,
    ) -> bool:
        """Store credentials for a provider"""
        try:
            # Validate provider category
            if category:
                if category not in self.provider_categories:
                    raise ValueError(f"Invalid category: {category}")
                if provider_id not in self.provider_categories[category]:
                    self.logger.warning(
                        f"Provider {provider_id} not in category {category}"
                    )

            # Prepare credential entry
            credential_entry = {
                "provider_id": provider_id,
                "category": category,
                "credentials": credential_data,
                "created_at": datetime.now(timezone.utc).isoformat(),
                "last_updated": datetime.now(timezone.utc).isoformat(),
                "version": 1,
                "active": True,
            }

            # Store in memory
            if provider_id not in self.credentials:
                self.credentials[provider_id] = {}

            self.credentials[provider_id] = credential_entry

            # Save to disk
            await self.save_credentials()

            # Cache in Redis if available
            if self.redis_client:
                try:
                    await self.redis_client.hset(
                        "korenet:credentials", provider_id, json.dumps(credential_entry)
                    )
                    await self.redis_client.expire(
                        "korenet:credentials", 3600
                    )  # 1 hour TTL
                except Exception as e:
                    self.logger.warning(f"Failed to cache credential in Redis: {e}")

            self.logger.info(f"Stored credentials for provider: {provider_id}")
            return True

        except Exception as e:
            self.logger.error(f"Failed to store credential for {provider_id}: {e}")
            return False

    async def get_credential(self, provider_id: str) -> Optional[Dict[str, Any]]:
        """Get credentials for a provider"""
        try:
            # Try Redis cache first
            if self.redis_client:
                try:
                    cached_data = await self.redis_client.hget(
                        "korenet:credentials", provider_id
                    )
                    if cached_data:
                        return json.loads(cached_data)
                except Exception as e:
                    self.logger.warning(
                        f"Failed to get credential from Redis cache: {e}"
                    )

            # Get from memory
            if provider_id in self.credentials:
                credential_data = self.credentials[provider_id]

                # Check if credential is active
                if not credential_data.get("active", False):
                    self.logger.warning(f"Credential for {provider_id} is inactive")
                    return None

                return credential_data

            self.logger.warning(f"No credentials found for provider: {provider_id}")
            return None

        except Exception as e:
            self.logger.error(f"Failed to get credential for {provider_id}: {e}")
            return None

    async def update_credential(
        self, provider_id: str, credential_data: Dict[str, Any]
    ) -> bool:
        """Update credentials for a provider"""
        try:
            if provider_id not in self.credentials:
                self.logger.error(
                    f"No existing credentials for provider: {provider_id}"
                )
                return False

            # Update existing credential
            existing_credential = self.credentials[provider_id]
            existing_credential["credentials"].update(credential_data)
            existing_credential["last_updated"] = datetime.now(timezone.utc).isoformat()
            existing_credential["version"] += 1

            # Save to disk
            await self.save_credentials()

            # Update Redis cache
            if self.redis_client:
                try:
                    await self.redis_client.hset(
                        "korenet:credentials",
                        provider_id,
                        json.dumps(existing_credential),
                    )
                except Exception as e:
                    self.logger.warning(f"Failed to update credential in Redis: {e}")

            self.logger.info(f"Updated credentials for provider: {provider_id}")
            return True

        except Exception as e:
            self.logger.error(f"Failed to update credential for {provider_id}: {e}")
            return False

    async def rotate_credential(
        self, provider_id: str, new_credential_data: Dict[str, Any]
    ) -> bool:
        """Rotate credentials for a provider"""
        try:
            if provider_id not in self.credentials:
                self.logger.error(
                    f"No existing credentials for provider: {provider_id}"
                )
                return False

            # Archive old credential
            old_credential = self.credentials[provider_id].copy()
            old_credential["active"] = False
            old_credential["archived_at"] = datetime.now(timezone.utc).isoformat()

            # Create archive
            archive_key = f"{provider_id}_v{old_credential['version']}"
            if "archived" not in self.credentials:
                self.credentials["archived"] = {}
            self.credentials["archived"][archive_key] = old_credential

            # Update with new credentials
            self.credentials[provider_id]["credentials"] = new_credential_data
            self.credentials[provider_id]["last_updated"] = datetime.now(
                timezone.utc
            ).isoformat()
            self.credentials[provider_id]["version"] += 1
            self.credentials[provider_id]["rotated_at"] = datetime.now(
                timezone.utc
            ).isoformat()

            # Save to disk
            await self.save_credentials()

            # Update Redis cache
            if self.redis_client:
                try:
                    await self.redis_client.hset(
                        "korenet:credentials",
                        provider_id,
                        json.dumps(self.credentials[provider_id]),
                    )
                    # Remove old cache
                    await self.redis_client.hdel("korenet:credentials", archive_key)
                except Exception as e:
                    self.logger.warning(f"Failed to update credential in Redis: {e}")

            self.logger.info(f"Rotated credentials for provider: {provider_id}")
            return True

        except Exception as e:
            self.logger.error(f"Failed to rotate credential for {provider_id}: {e}")
            return False

    async def deactivate_credential(self, provider_id: str) -> bool:
        """Deactivate credentials for a provider"""
        try:
            if provider_id not in self.credentials:
                self.logger.error(
                    f"No existing credentials for provider: {provider_id}"
                )
                return False

            # Deactivate credential
            self.credentials[provider_id]["active"] = False
            self.credentials[provider_id]["deactivated_at"] = datetime.now(
                timezone.utc
            ).isoformat()

            # Save to disk
            await self.save_credentials()

            # Remove from Redis cache
            if self.redis_client:
                try:
                    await self.redis_client.hdel("korenet:credentials", provider_id)
                except Exception as e:
                    self.logger.warning(f"Failed to remove credential from Redis: {e}")

            self.logger.info(f"Deactivated credentials for provider: {provider_id}")
            return True

        except Exception as e:
            self.logger.error(f"Failed to deactivate credential for {provider_id}: {e}")
            return False

    async def list_providers(self, category: Optional[str] = None) -> Dict[str, Any]:
        """List all providers with credentials"""
        try:
            result = {
                "providers": [],
                "categories": {},
                "total": 0,
                "active": 0,
                "inactive": 0,
            }

            for provider_id, credential_data in self.credentials.items():
                if provider_id == "archived":
                    continue

                provider_category = credential_data.get("category")
                if category and provider_category != category:
                    continue

                provider_info = {
                    "provider_id": provider_id,
                    "category": provider_category,
                    "active": credential_data.get("active", False),
                    "version": credential_data.get("version", 1),
                    "last_updated": credential_data.get("last_updated"),
                    "created_at": credential_data.get("created_at"),
                }

                result["providers"].append(provider_info)

                # Count by category
                if provider_category:
                    if provider_category not in result["categories"]:
                        result["categories"][provider_category] = 0
                    result["categories"][provider_category] += 1

                # Count active/inactive
                if credential_data.get("active", False):
                    result["active"] += 1
                else:
                    result["inactive"] += 1

            result["total"] = len(result["providers"])

            return result

        except Exception as e:
            self.logger.error(f"Failed to list providers: {e}")
            return {"error": str(e)}

    async def validate_credentials(self, provider_id: str) -> Dict[str, Any]:
        """Validate credentials for a provider"""
        try:
            credential_data = await self.get_credential(provider_id)
            if not credential_data:
                return {"valid": False, "error": "No credentials found"}

            credentials = credential_data.get("credentials", {})

            # Basic validation
            validation_result = {
                "valid": True,
                "provider_id": provider_id,
                "checks": [],
                "warnings": [],
                "errors": [],
            }

            # Check required fields based on provider type
            required_fields = self._get_required_fields(provider_id)

            for field in required_fields:
                if field not in credentials or not credentials[field]:
                    validation_result["valid"] = False
                    validation_result["errors"].append(
                        f"Missing required field: {field}"
                    )
                else:
                    validation_result["checks"].append(
                        f"Required field present: {field}"
                    )

            # Check credential age
            last_updated = credential_data.get("last_updated")
            if last_updated:
                from dateutil import parser

                updated_date = parser.parse(last_updated)
                days_old = (datetime.now(timezone.utc) - updated_date).days

                if days_old > 90:
                    validation_result["warnings"].append(
                        f"Credentials are {days_old} days old"
                    )
                elif days_old > 30:
                    validation_result["warnings"].append(
                        f"Consider rotating credentials (age: {days_old} days)"
                    )

            return validation_result

        except Exception as e:
            self.logger.error(f"Failed to validate credentials for {provider_id}: {e}")
            return {"valid": False, "error": str(e)}

    def _get_required_fields(self, provider_id: str) -> list:
        """Get required fields for a provider"""
        field_mapping = {
            "vale": ["api_url", "api_key", "webhook_secret"],
            "ovex": ["api_key", "secret_key"],
            "okx": ["api_key", "secret_key", "passphrase"],
            "coinbase": ["api_key", "api_secret"],
            "kraken": ["api_key", "private_key"],
            "binance": ["api_key", "secret_key"],
            "nowpayments": ["api_key"],
            "spectracoin": ["merchant_id", "private_key"],
            "stripe": ["api_key", "webhook_secret"],
            "paystack": ["secret_key", "public_key"],
            "flutterwave": ["secret_key", "public_key"],
            "vertofx": ["api_key", "merchant_id"],
            "visa": ["api_key", "shared_secret"],
            "mastercard": ["consumer_key", "private_key"],
            "unionpay": ["merchant_id", "certificate"],
            "eagleflycard": ["api_key", "client_id", "client_secret"],
            "ultracard": ["api_key", "secret_key"],
            "wise": ["api_token"],
            "revolut": ["api_key"],
            "payoneer": ["partner_id", "partner_key"],
        }

        return field_mapping.get(provider_id, ["api_key"])

    async def get_health_status(self) -> Dict[str, Any]:
        """Get credential manager health status"""
        try:
            provider_list = await self.list_providers()

            health_status = {
                "service": "Provider Credential Manager",
                "status": "healthy",
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "statistics": {
                    "total_providers": provider_list["total"],
                    "active_providers": provider_list["active"],
                    "inactive_providers": provider_list["inactive"],
                    "categories": provider_list["categories"],
                },
                "storage": {
                    "encryption": "active",
                    "backup": "enabled",
                    "redis_cache": self.redis_client is not None,
                },
            }

            return health_status

        except Exception as e:
            return {
                "service": "Provider Credential Manager",
                "status": "unhealthy",
                "error": str(e),
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }


# CLI interface for credential management
async def main():
    """Main function for CLI credential management"""
    import argparse

    parser = argparse.ArgumentParser(description="KoreNet Provider Credential Manager")
    parser.add_argument(
        "action",
        choices=["store", "get", "update", "rotate", "list", "validate", "health"],
    )
    parser.add_argument("--provider", help="Provider ID")
    parser.add_argument("--category", help="Provider category")
    parser.add_argument("--config", help="Credential configuration file")

    args = parser.parse_args()

    # Initialize manager
    manager = ProviderCredentialManager()
    await manager.initialize()

    if args.action == "store":
        if not args.provider or not args.config:
            print("Error: --provider and --config required for store action")
            return

        # Load credential config
        with open(args.config, "r") as f:
            credential_data = json.load(f)

        success = await manager.store_credential(
            args.provider, credential_data, args.category
        )
        if success:
            print(f"Successfully stored credentials for {args.provider}")
        else:
            print(f"Failed to store credentials for {args.provider}")

    elif args.action == "get":
        if not args.provider:
            print("Error: --provider required for get action")
            return

        credential = await manager.get_credential(args.provider)
        if credential:
            # Don't print actual credentials, just metadata
            print(f"Provider: {credential['provider_id']}")
            print(f"Category: {credential.get('category')}")
            print(f"Active: {credential.get('active')}")
            print(f"Version: {credential.get('version')}")
            print(f"Last Updated: {credential.get('last_updated')}")
        else:
            print(f"No credentials found for {args.provider}")

    elif args.action == "list":
        provider_list = await manager.list_providers(args.category)
        print(f"Total providers: {provider_list['total']}")
        print(f"Active: {provider_list['active']}")
        print(f"Inactive: {provider_list['inactive']}")
        print("\nProviders:")
        for provider in provider_list["providers"]:
            status = "ACTIVE" if provider["active"] else "INACTIVE"
            print(f"  {provider['provider_id']} ({provider['category']}) - {status}")

    elif args.action == "validate":
        if not args.provider:
            print("Error: --provider required for validate action")
            return

        validation = await manager.validate_credentials(args.provider)
        print(
            f"Validation for {args.provider}: {'VALID' if validation['valid'] else 'INVALID'}"
        )

        if validation["checks"]:
            print("Checks passed:")
            for check in validation["checks"]:
                print(f"  ✓ {check}")

        if validation["warnings"]:
            print("Warnings:")
            for warning in validation["warnings"]:
                print(f"  ⚠ {warning}")

        if validation["errors"]:
            print("Errors:")
            for error in validation["errors"]:
                print(f"  ✗ {error}")

    elif args.action == "health":
        health = await manager.get_health_status()
        print(f"Service: {health['service']}")
        print(f"Status: {health['status']}")
        if "statistics" in health:
            stats = health["statistics"]
            print(f"Total Providers: {stats['total_providers']}")
            print(f"Active Providers: {stats['active_providers']}")
            print(f"Categories: {list(stats['categories'].keys())}")


if __name__ == "__main__":
    asyncio.run(main())
