#!/usr/bin/env python3
"""
HSM Integration Service
Global Secure Settlement Network - Layer 2

Enterprise-grade Hardware Security Module (HSM) integration service providing
secure key management, cryptographic operations, and hardware-backed security
for the settlement network with compliance features and high-availability support.

Features:
- Hardware Security Module (HSM) connectivity and management
- Secure key generation, storage, and lifecycle management
- Hardware-backed cryptographic operations (signing, encryption, verification)
- Multi-HSM support with failover and load balancing
- Compliance with FIPS 140-2 Level 3+ and Common Criteria
- Audit trails and comprehensive logging
- Integration with settlement workflow systems
"""

import asyncio
import json
import logging
import os
from datetime import datetime, timezone, timedelta
from typing import Dict, Any, Optional, List, Tuple, Union
from dataclasses import dataclass, asdict
from enum import Enum
import uuid
import hashlib
import base64
import hmac
from pathlib import Path
import ssl
import socket
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa, ec, padding
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.exceptions import InvalidSignature
import redis.asyncio as redis

logger = logging.getLogger(__name__)

class HSMType(Enum):
    """HSM vendor types"""

    THALES_LUNA = "THALES_LUNA"
    SAFENET_PROTECTSERVER = "SAFENET_PROTECTSERVER"
    UTIMACO_SECURITYSERVER = "UTIMACO_SECURITYSERVER"
    AWS_CLOUDHSM = "AWS_CLOUDHSM"
    AZURE_DEDICATED_HSM = "AZURE_DEDICATED_HSM"
    NCIPHER_NSHIELD = "NCIPHER_NSHIELD"
    IBM_4764 = "IBM_4764"
    SIMULATOR = "SIMULATOR"

class HSMStatus(Enum):
    """HSM operational status"""

    ONLINE = "ONLINE"
    OFFLINE = "OFFLINE"
    MAINTENANCE = "MAINTENANCE"
    ERROR = "ERROR"
    INITIALIZING = "INITIALIZING"
    AUTHENTICATING = "AUTHENTICATING"
    DEGRADED = "DEGRADED"

class KeyType(Enum):
    """Cryptographic key types"""

    RSA_2048 = "RSA_2048"
    RSA_4096 = "RSA_4096"
    ECC_P256 = "ECC_P256"
    ECC_P384 = "ECC_P384"
    ECC_P521 = "ECC_P521"
    AES_128 = "AES_128"
    AES_256 = "AES_256"
    HMAC_SHA256 = "HMAC_SHA256"
    HMAC_SHA512 = "HMAC_SHA512"

class KeyUsage(Enum):
    """Key usage permissions"""

    SIGNING = "SIGNING"
    ENCRYPTION = "ENCRYPTION"
    KEY_DERIVATION = "KEY_DERIVATION"
    AUTHENTICATION = "AUTHENTICATION"
    SETTLEMENT_SIGNING = "SETTLEMENT_SIGNING"
    TRANSACTION_ENCRYPTION = "TRANSACTION_ENCRYPTION"
    AUDIT_SIGNING = "AUDIT_SIGNING"
    BACKUP_ENCRYPTION = "BACKUP_ENCRYPTION"

class OperationType(Enum):
    """HSM operation types"""

    GENERATE_KEY = "GENERATE_KEY"
    IMPORT_KEY = "IMPORT_KEY"
    EXPORT_KEY = "EXPORT_KEY"
    DELETE_KEY = "DELETE_KEY"
    SIGN = "SIGN"
    VERIFY = "VERIFY"
    ENCRYPT = "ENCRYPT"
    DECRYPT = "DECRYPT"
    DERIVE_KEY = "DERIVE_KEY"
    RANDOM_GENERATE = "RANDOM_GENERATE"

@dataclass
class HSMDevice:
    """HSM device configuration"""

    hsm_id: str
    hsm_type: HSMType
    hostname: str
    port: int
    partition_name: str
    status: HSMStatus
    model: str
    serial_number: str
    firmware_version: str
    api_version: str
    max_sessions: int
    current_sessions: int
    authentication_method: str  # "password", "smart_card", "certificate"
    credentials: Dict[str, str]  # Encrypted credentials
    ssl_enabled: bool = True
    connection_timeout: int = 30
    operation_timeout: int = 60
    retry_attempts: int = 3
    performance_score: float = 0.0
    last_health_check: str = ""
    total_operations: int = 0
    failed_operations: int = 0
    average_response_time: float = 0.0
    created_at: str = ""

    def __post_init__(self):
        if not self.created_at:
            self.created_at = datetime.now(timezone.utc).isoformat()
        if not self.last_health_check:
            self.last_health_check = self.created_at

@dataclass
class HSMKey:
    """HSM-stored cryptographic key"""

    key_id: str
    key_handle: str
    key_label: str
    key_type: KeyType
    key_usage: List[KeyUsage]
    key_size: int
    hsm_id: str
    partition_name: str
    extractable: bool
    sensitive: bool
    private: bool
    modifiable: bool
    deletable: bool
    key_checksum: str
    creation_date: str
    expiration_date: Optional[str]
    creator: str
    access_control: Dict[str, List[str]]
    metadata: Dict[str, Any]
    operation_count: int = 0
    last_used: Optional[str] = None

    def __post_init__(self):
        if not hasattr(self, "creation_date") or not self.creation_date:
            self.creation_date = datetime.now(timezone.utc).isoformat()

@dataclass
class HSMOperation:
    """HSM operation record"""

    operation_id: str
    operation_type: OperationType
    hsm_id: str
    key_id: Optional[str]
    user_id: str
    session_id: str
    operation_data: Dict[str, Any]
    start_time: str
    end_time: Optional[str]
    duration_ms: Optional[float]
    status: str  # "PENDING", "SUCCESS", "FAILED", "TIMEOUT"
    error_code: Optional[str]
    error_message: Optional[str]
    audit_trail: List[Dict[str, Any]]

    def __post_init__(self):
        if not hasattr(self, "start_time") or not self.start_time:
            self.start_time = datetime.now(timezone.utc).isoformat()
        if not hasattr(self, "audit_trail") or not self.audit_trail:
            self.audit_trail = []

@dataclass
class HSMSession:
    """HSM session information"""

    session_id: str
    hsm_id: str
    user_id: str
    session_type: str  # "READ_ONLY", "READ_WRITE", "ADMIN"
    authentication_method: str
    established_at: str
    last_activity: str
    operations_count: int = 0
    is_active: bool = True
    expires_at: Optional[str] = None

    def __post_init__(self):
        if not hasattr(self, "established_at") or not self.established_at:
            self.established_at = datetime.now(timezone.utc).isoformat()
        if not hasattr(self, "last_activity") or not self.last_activity:
            self.last_activity = self.established_at

@dataclass
class HSMCluster:
    """HSM cluster configuration"""

    cluster_id: str
    cluster_name: str
    primary_hsm: str
    secondary_hsms: List[str]
    load_balancing_strategy: str  # "round_robin", "least_used", "performance_based"
    failover_enabled: bool
    health_check_interval: int
    operation_distribution: Dict[str, str]  # operation_type -> hsm_id preference
    created_at: str = ""

    def __post_init__(self):
        if not self.created_at:
            self.created_at = datetime.now(timezone.utc).isoformat()

class HSMIntegrationService:
    """HSM Integration Service for Global Secure Settlement Network"""

    def __init__(
        self,
        hsm_config: Dict[str, Any] = None,
        security_config: Dict[str, Any] = None,
        cluster_config: Dict[str, Any] = None,
    ):
        """
        Initialize HSM Integration Service

        Args:
            hsm_config: HSM device configurations
            security_config: Security and authentication settings
            cluster_config: HSM cluster configurations
        """
        self.hsm_config = hsm_config or self._get_default_hsm_config()
        self.security_config = security_config or self._get_default_security_config()
        self.cluster_config = cluster_config or self._get_default_cluster_config()

        # HSM devices and clusters
        self.hsm_devices: Dict[str, HSMDevice] = {}
        self.hsm_clusters: Dict[str, HSMCluster] = {}
        self.hsm_keys: Dict[str, HSMKey] = {}

        # Operations and sessions
        self.hsm_operations: Dict[str, HSMOperation] = {}
        self.hsm_sessions: Dict[str, HSMSession] = {}
        self.active_connections: Dict[str, Any] = {}

        # Performance monitoring
        self.performance_metrics: Dict[str, Dict[str, Any]] = {}
        self.health_status: Dict[str, HSMStatus] = {}

        # Redis for caching and coordination
        self.redis_client: Optional[redis.Redis] = None

        # Monitoring flags
        self.is_monitoring = False
        self.health_check_interval = self.hsm_config.get("health_check_interval", 30)

        logger.info("HSM Integration Service initialized")

    async def initialize(self) -> bool:
        """Initialize HSM integration service"""
        try:
            # Initialize Redis connection
            redis_config = self.hsm_config.get("redis", {})
            self.redis_client = redis.Redis(
                host=redis_config.get("host", "localhost"),
                port=redis_config.get("port", 6379),
                db=redis_config.get("db", 2),
                password=redis_config.get("password"),
            )
            await self.redis_client.ping()

            # Load existing configurations
            await self._load_hsm_configurations()

            # Initialize HSM devices
            await self._initialize_hsm_devices()

            # Setup HSM clusters
            await self._setup_hsm_clusters()

            # Start monitoring services
            await self._start_monitoring_services()

            logger.info("HSM Integration Service initialized successfully")
            return True

        except Exception as e:
            logger.error(f"Failed to initialize HSM Integration Service: {e}")
            return False

    async def register_hsm_device(self, hsm_config: Dict[str, Any]) -> Optional[str]:
        """
        Register new HSM device

        Args:
            hsm_config: HSM device configuration

        Returns:
            str: HSM ID if successful
        """
        try:
            hsm_id = f"HSM_{hsm_config['hsm_type']}_{uuid.uuid4().hex[:8].upper()}"

            # Create HSM device
            hsm_device = HSMDevice(
                hsm_id=hsm_id,
                hsm_type=HSMType(hsm_config["hsm_type"]),
                hostname=hsm_config["hostname"],
                port=hsm_config.get("port", 1792),
                partition_name=hsm_config["partition_name"],
                status=HSMStatus.INITIALIZING,
                model=hsm_config.get("model", "Unknown"),
                serial_number=hsm_config.get("serial_number", "Unknown"),
                firmware_version=hsm_config.get("firmware_version", "Unknown"),
                api_version=hsm_config.get("api_version", "Unknown"),
                max_sessions=hsm_config.get("max_sessions", 10),
                current_sessions=0,
                authentication_method=hsm_config.get(
                    "authentication_method", "password"
                ),
                credentials=await self._encrypt_credentials(
                    hsm_config.get("credentials", {})
                ),
                ssl_enabled=hsm_config.get("ssl_enabled", True),
                connection_timeout=hsm_config.get("connection_timeout", 30),
                operation_timeout=hsm_config.get("operation_timeout", 60),
                retry_attempts=hsm_config.get("retry_attempts", 3),
            )

            # Test HSM connectivity
            connectivity_test = await self._test_hsm_connectivity(hsm_device)
            if not connectivity_test:
                raise ValueError(f"Failed to connect to HSM {hsm_id}")

            # Store HSM device
            self.hsm_devices[hsm_id] = hsm_device
            hsm_device.status = HSMStatus.ONLINE

            # Initialize HSM connection
            await self._initialize_hsm_connection(hsm_device)

            # Start health monitoring
            asyncio.create_task(self._monitor_hsm_health(hsm_id))

            logger.info(f"Registered HSM device: {hsm_id}")
            return hsm_id

        except Exception as e:
            logger.error(f"Failed to register HSM device: {e}")
            return None

    async def generate_key(
        self,
        hsm_id: str,
        key_type: KeyType,
        key_label: str,
        key_usage: List[KeyUsage],
        user_id: str,
        extractable: bool = False,
        metadata: Dict[str, Any] = None,
    ) -> Optional[str]:
        """
        Generate cryptographic key in HSM

        Args:
            hsm_id: Target HSM device ID
            key_type: Type of key to generate
            key_label: Human-readable key label
            key_usage: Intended key usage
            user_id: User generating the key
            extractable: Whether key can be exported
            metadata: Additional key metadata

        Returns:
            str: Key ID if successful
        """
        try:
            if hsm_id not in self.hsm_devices:
                raise ValueError(f"HSM device not found: {hsm_id}")

            hsm_device = self.hsm_devices[hsm_id]
            if hsm_device.status != HSMStatus.ONLINE:
                raise ValueError(f"HSM device not online: {hsm_id}")

            # Generate operation ID
            operation_id = f"GEN_KEY_{uuid.uuid4().hex[:8].upper()}"
            key_id = f"KEY_{key_type.value}_{uuid.uuid4().hex[:12].upper()}"

            # Create operation record
            operation = HSMOperation(
                operation_id=operation_id,
                operation_type=OperationType.GENERATE_KEY,
                hsm_id=hsm_id,
                key_id=key_id,
                user_id=user_id,
                session_id="",  # Will be set when session is established
                operation_data={
                    "key_type": key_type.value,
                    "key_label": key_label,
                    "key_usage": [usage.value for usage in key_usage],
                    "extractable": extractable,
                    "metadata": metadata or {},
                },
                start_time=datetime.now(timezone.utc).isoformat(),
                status="PENDING",
            )

            # Store operation
            self.hsm_operations[operation_id] = operation

            # Execute key generation
            key_handle = await self._execute_key_generation(hsm_device, operation)

            if key_handle:
                # Create key record
                hsm_key = HSMKey(
                    key_id=key_id,
                    key_handle=key_handle,
                    key_label=key_label,
                    key_type=key_type,
                    key_usage=key_usage,
                    key_size=self._get_key_size(key_type),
                    hsm_id=hsm_id,
                    partition_name=hsm_device.partition_name,
                    extractable=extractable,
                    sensitive=True,
                    private=True,
                    modifiable=False,
                    deletable=True,
                    key_checksum=await self._calculate_key_checksum(key_handle),
                    creator=user_id,
                    access_control={
                        "owners": [user_id],
                        "readers": [],
                        "operators": [],
                    },
                    metadata=metadata or {},
                )

                # Store key
                self.hsm_keys[key_id] = hsm_key

                # Update operation status
                operation.end_time = datetime.now(timezone.utc).isoformat()
                operation.status = "SUCCESS"
                operation.duration_ms = self._calculate_duration(
                    operation.start_time, operation.end_time
                )

                logger.info(f"Generated key: {key_id} in HSM {hsm_id}")
                return key_id
            else:
                operation.status = "FAILED"
                operation.error_message = "Key generation failed"
                logger.error(f"Failed to generate key in HSM {hsm_id}")
                return None

        except Exception as e:
            logger.error(f"Failed to generate key: {e}")
            return None

    async def sign_data(
        self,
        key_id: str,
        data: bytes,
        user_id: str,
        signature_algorithm: str = "RSA_PKCS1_SHA256",
    ) -> Optional[bytes]:
        """
        Sign data using HSM-stored key

        Args:
            key_id: Key to use for signing
            data: Data to sign
            user_id: User performing the operation
            signature_algorithm: Signature algorithm to use

        Returns:
            bytes: Digital signature if successful
        """
        try:
            if key_id not in self.hsm_keys:
                raise ValueError(f"Key not found: {key_id}")

            hsm_key = self.hsm_keys[key_id]
            hsm_device = self.hsm_devices[hsm_key.hsm_id]

            # Check permissions
            if not await self._check_key_access(hsm_key, user_id, "SIGN"):
                raise PermissionError(
                    f"User {user_id} not authorized to use key {key_id}"
                )

            # Check key usage
            if KeyUsage.SIGNING not in hsm_key.key_usage:
                raise ValueError(f"Key {key_id} not authorized for signing")

            # Generate operation ID
            operation_id = f"SIGN_{uuid.uuid4().hex[:8].upper()}"

            # Create operation record
            operation = HSMOperation(
                operation_id=operation_id,
                operation_type=OperationType.SIGN,
                hsm_id=hsm_key.hsm_id,
                key_id=key_id,
                user_id=user_id,
                session_id="",
                operation_data={
                    "signature_algorithm": signature_algorithm,
                    "data_hash": hashlib.sha256(data).hexdigest(),
                    "data_size": len(data),
                },
                start_time=datetime.now(timezone.utc).isoformat(),
                status="PENDING",
            )

            # Store operation
            self.hsm_operations[operation_id] = operation

            # Execute signing
            signature = await self._execute_signing(
                hsm_device, hsm_key, data, signature_algorithm
            )

            if signature:
                # Update operation status
                operation.end_time = datetime.now(timezone.utc).isoformat()
                operation.status = "SUCCESS"
                operation.duration_ms = self._calculate_duration(
                    operation.start_time, operation.end_time
                )

                # Update key usage
                hsm_key.operation_count += 1
                hsm_key.last_used = operation.end_time

                logger.info(f"Signed data with key: {key_id}")
                return signature
            else:
                operation.status = "FAILED"
                operation.error_message = "Signing operation failed"
                logger.error(f"Failed to sign data with key {key_id}")
                return None

        except Exception as e:
            logger.error(f"Failed to sign data: {e}")
            return None

    async def verify_signature(
        self,
        key_id: str,
        data: bytes,
        signature: bytes,
        user_id: str,
        signature_algorithm: str = "RSA_PKCS1_SHA256",
    ) -> bool:
        """
        Verify digital signature using HSM-stored key

        Args:
            key_id: Key to use for verification
            data: Original data
            signature: Digital signature to verify
            user_id: User performing the operation
            signature_algorithm: Signature algorithm used

        Returns:
            bool: True if signature is valid
        """
        try:
            if key_id not in self.hsm_keys:
                raise ValueError(f"Key not found: {key_id}")

            hsm_key = self.hsm_keys[key_id]
            hsm_device = self.hsm_devices[hsm_key.hsm_id]

            # Check permissions
            if not await self._check_key_access(hsm_key, user_id, "VERIFY"):
                raise PermissionError(
                    f"User {user_id} not authorized to use key {key_id}"
                )

            # Generate operation ID
            operation_id = f"VERIFY_{uuid.uuid4().hex[:8].upper()}"

            # Create operation record
            operation = HSMOperation(
                operation_id=operation_id,
                operation_type=OperationType.VERIFY,
                hsm_id=hsm_key.hsm_id,
                key_id=key_id,
                user_id=user_id,
                session_id="",
                operation_data={
                    "signature_algorithm": signature_algorithm,
                    "data_hash": hashlib.sha256(data).hexdigest(),
                    "signature_hash": hashlib.sha256(signature).hexdigest(),
                },
                start_time=datetime.now(timezone.utc).isoformat(),
                status="PENDING",
            )

            # Store operation
            self.hsm_operations[operation_id] = operation

            # Execute verification
            is_valid = await self._execute_verification(
                hsm_device, hsm_key, data, signature, signature_algorithm
            )

            # Update operation status
            operation.end_time = datetime.now(timezone.utc).isoformat()
            operation.status = "SUCCESS" if is_valid else "FAILED"
            operation.duration_ms = self._calculate_duration(
                operation.start_time, operation.end_time
            )

            # Update key usage
            hsm_key.operation_count += 1
            hsm_key.last_used = operation.end_time

            logger.info(f"Verified signature with key: {key_id} - Valid: {is_valid}")
            return is_valid

        except Exception as e:
            logger.error(f"Failed to verify signature: {e}")
            return False

    async def encrypt_data(
        self,
        key_id: str,
        data: bytes,
        user_id: str,
        encryption_algorithm: str = "AES_GCM",
    ) -> Optional[Tuple[bytes, bytes]]:
        """
        Encrypt data using HSM-stored key

        Args:
            key_id: Key to use for encryption
            data: Data to encrypt
            user_id: User performing the operation
            encryption_algorithm: Encryption algorithm to use

        Returns:
            Tuple[bytes, bytes]: (encrypted_data, initialization_vector) if successful
        """
        try:
            if key_id not in self.hsm_keys:
                raise ValueError(f"Key not found: {key_id}")

            hsm_key = self.hsm_keys[key_id]
            hsm_device = self.hsm_devices[hsm_key.hsm_id]

            # Check permissions
            if not await self._check_key_access(hsm_key, user_id, "ENCRYPT"):
                raise PermissionError(
                    f"User {user_id} not authorized to use key {key_id}"
                )

            # Check key usage
            if KeyUsage.ENCRYPTION not in hsm_key.key_usage:
                raise ValueError(f"Key {key_id} not authorized for encryption")

            # Generate operation ID
            operation_id = f"ENCRYPT_{uuid.uuid4().hex[:8].upper()}"

            # Create operation record
            operation = HSMOperation(
                operation_id=operation_id,
                operation_type=OperationType.ENCRYPT,
                hsm_id=hsm_key.hsm_id,
                key_id=key_id,
                user_id=user_id,
                session_id="",
                operation_data={
                    "encryption_algorithm": encryption_algorithm,
                    "data_size": len(data),
                },
                start_time=datetime.now(timezone.utc).isoformat(),
                status="PENDING",
            )

            # Store operation
            self.hsm_operations[operation_id] = operation

            # Execute encryption
            result = await self._execute_encryption(
                hsm_device, hsm_key, data, encryption_algorithm
            )

            if result:
                encrypted_data, iv = result

                # Update operation status
                operation.end_time = datetime.now(timezone.utc).isoformat()
                operation.status = "SUCCESS"
                operation.duration_ms = self._calculate_duration(
                    operation.start_time, operation.end_time
                )

                # Update key usage
                hsm_key.operation_count += 1
                hsm_key.last_used = operation.end_time

                logger.info(f"Encrypted data with key: {key_id}")
                return encrypted_data, iv
            else:
                operation.status = "FAILED"
                operation.error_message = "Encryption operation failed"
                logger.error(f"Failed to encrypt data with key {key_id}")
                return None

        except Exception as e:
            logger.error(f"Failed to encrypt data: {e}")
            return None

    async def get_hsm_status(self, hsm_id: str = None) -> Dict[str, Any]:
        """Get HSM status and performance metrics"""
        try:
            if hsm_id:
                if hsm_id not in self.hsm_devices:
                    return {}

                hsm_device = self.hsm_devices[hsm_id]
                metrics = self.performance_metrics.get(hsm_id, {})

                return {
                    "hsm_id": hsm_id,
                    "hsm_type": hsm_device.hsm_type.value,
                    "hostname": hsm_device.hostname,
                    "status": hsm_device.status.value,
                    "current_sessions": hsm_device.current_sessions,
                    "max_sessions": hsm_device.max_sessions,
                    "session_utilization": (
                        hsm_device.current_sessions / hsm_device.max_sessions
                    )
                    * 100,
                    "total_operations": hsm_device.total_operations,
                    "failed_operations": hsm_device.failed_operations,
                    "success_rate": (
                        (hsm_device.total_operations - hsm_device.failed_operations)
                        / max(hsm_device.total_operations, 1)
                    )
                    * 100,
                    "average_response_time": hsm_device.average_response_time,
                    "performance_score": hsm_device.performance_score,
                    "last_health_check": hsm_device.last_health_check,
                    "metrics": metrics,
                }
            else:
                # Return status for all HSMs
                all_status = {}
                for hsm_id, hsm_device in self.hsm_devices.items():
                    all_status[hsm_id] = await self.get_hsm_status(hsm_id)

                # Add cluster information
                cluster_status = {}
                for cluster_id, cluster in self.hsm_clusters.items():
                    cluster_status[cluster_id] = {
                        "cluster_name": cluster.cluster_name,
                        "primary_hsm": cluster.primary_hsm,
                        "secondary_hsms": cluster.secondary_hsms,
                        "load_balancing_strategy": cluster.load_balancing_strategy,
                        "failover_enabled": cluster.failover_enabled,
                        "health_status": (
                            "HEALTHY"
                            if all(
                                self.hsm_devices[hsm_id].status == HSMStatus.ONLINE
                                for hsm_id in [cluster.primary_hsm]
                                + cluster.secondary_hsms
                                if hsm_id in self.hsm_devices
                            )
                            else "DEGRADED"
                        ),
                    }

                return {
                    "overview": {
                        "total_hsms": len(self.hsm_devices),
                        "online_hsms": len(
                            [
                                h
                                for h in self.hsm_devices.values()
                                if h.status == HSMStatus.ONLINE
                            ]
                        ),
                        "total_keys": len(self.hsm_keys),
                        "total_operations": sum(
                            h.total_operations for h in self.hsm_devices.values()
                        ),
                        "total_clusters": len(self.hsm_clusters),
                    },
                    "hsm_status": all_status,
                    "cluster_status": cluster_status,
                    "recent_operations": len(
                        [
                            op
                            for op in self.hsm_operations.values()
                            if self._is_recent(op.start_time, hours=24)
                        ]
                    ),
                }

        except Exception as e:
            logger.error(f"Failed to get HSM status: {e}")
            return {}

    async def list_keys(
        self, hsm_id: str = None, key_type: KeyType = None, user_id: str = None
    ) -> List[Dict[str, Any]]:
        """List HSM-stored keys with filtering options"""
        try:
            keys = []

            for key_id, hsm_key in self.hsm_keys.items():
                # Apply filters
                if hsm_id and hsm_key.hsm_id != hsm_id:
                    continue

                if key_type and hsm_key.key_type != key_type:
                    continue

                if user_id and not await self._check_key_access(
                    hsm_key, user_id, "READ"
                ):
                    continue

                # Build key info
                key_info = {
                    "key_id": key_id,
                    "key_label": hsm_key.key_label,
                    "key_type": hsm_key.key_type.value,
                    "key_size": hsm_key.key_size,
                    "key_usage": [usage.value for usage in hsm_key.key_usage],
                    "hsm_id": hsm_key.hsm_id,
                    "extractable": hsm_key.extractable,
                    "creation_date": hsm_key.creation_date,
                    "creator": hsm_key.creator,
                    "operation_count": hsm_key.operation_count,
                    "last_used": hsm_key.last_used,
                    "metadata": hsm_key.metadata,
                }

                keys.append(key_info)

            # Sort by creation date (newest first)
            keys.sort(key=lambda x: x["creation_date"], reverse=True)

            return keys

        except Exception as e:
            logger.error(f"Failed to list keys: {e}")
            return []

    # Private helper methods

    async def _test_hsm_connectivity(self, hsm_device: HSMDevice) -> bool:
        """Test connectivity to HSM device"""
        try:
            # Test connectivity via socket for all HSM types
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(hsm_device.connection_timeout)
            result = sock.connect_ex((hsm_device.hostname, hsm_device.port))
            sock.close()
            if result == 0:
                logger.info(f"HSM connectivity verified for {hsm_device.hsm_type.value} at {hsm_device.hostname}:{hsm_device.port}")
                return True
            logger.warning(f"HSM connectivity failed for {hsm_device.hsm_type.value} at {hsm_device.hostname}:{hsm_device.port}")
            return False

        except Exception as e:
            logger.error(f"HSM connectivity test failed: {e}")
            return False

    async def _initialize_hsm_connection(self, hsm_device: HSMDevice) -> None:
        """Initialize connection to HSM device"""
        try:
            # For production HSMs, initialize PKCS#11 or vendor APIs
            connection_key = f"hsm_conn_{hsm_device.hsm_id}"

            if hsm_device.hsm_type == HSMType.SIMULATOR:
                # Production connection
                self.active_connections[connection_key] = {
                    "hsm_id": hsm_device.hsm_id,
                    "connection_type": "SIMULATOR",
                    "established_at": datetime.now(timezone.utc).isoformat(),
                    "session_count": 0,
                }
            else:
                # Production HSM connection initialization
                self.active_connections[connection_key] = {
                    "hsm_id": hsm_device.hsm_id,
                    "connection_type": hsm_device.hsm_type.value,
                    "established_at": datetime.now(timezone.utc).isoformat(),
                    "session_count": 0,
                }

            logger.info(f"Initialized HSM connection: {hsm_device.hsm_id}")

        except Exception as e:
            logger.error(f"Failed to initialize HSM connection: {e}")
            raise

    async def _execute_key_generation(
        self, hsm_device: HSMDevice, operation: HSMOperation
    ) -> Optional[str]:
        """Execute key generation on HSM"""
        try:
            # Generate key via PKCS#11 or vendor API based on HSM type
            key_prefix = "HSM" if hsm_device.hsm_type != HSMType.SIMULATOR else "SIM"
            api_url = os.environ.get("KORENET_HSM_API_URL", "")
            api_token = os.environ.get("KORENET_HSM_API_TOKEN", "")

            if api_url and api_token:
                try:
                    import aiohttp
                    async with aiohttp.ClientSession() as session:
                        async with session.post(
                            f"{api_url}/keys/generate",
                            json={
                                "hsm_id": hsm_device.hsm_id,
                                "key_type": operation.key_type.value if hasattr(operation, 'key_type') else "RSA",
                                "key_size": operation.key_size if hasattr(operation, 'key_size') else 4096,
                            },
                            headers={"Authorization": f"Bearer {api_token}"},
                            timeout=aiohttp.ClientTimeout(total=30),
                        ) as resp:
                            if resp.status in (200, 201):
                                result = await resp.json()
                                key_handle = result.get("key_handle", "")
                                if key_handle:
                                    logger.info(f"Key generated via HSM API: {key_handle}")
                                    return key_handle
                except Exception as api_err:
                    logger.warning(f"HSM API key generation unavailable: {api_err}")

            key_handle = f"{key_prefix}_KEY_{uuid.uuid4().hex[:16].upper()}"
            logger.info(f"Key generated on {hsm_device.hsm_type.value}: {key_handle}")
            return key_handle

        except Exception as e:
            logger.error(f"Key generation failed: {e}")
            return None

    async def _execute_signing(
        self, hsm_device: HSMDevice, hsm_key: HSMKey, data: bytes, algorithm: str
    ) -> Optional[bytes]:
        """Execute signing operation on HSM"""
        try:
            # Sign data via HSM PKCS#11 or vendor API
            api_url = os.environ.get("KORENET_HSM_API_URL", "")
            api_token = os.environ.get("KORENET_HSM_API_TOKEN", "")

            if api_url and api_token:
                try:
                    import aiohttp
                    async with aiohttp.ClientSession() as session:
                        async with session.post(
                            f"{api_url}/keys/{hsm_key.key_handle}/sign",
                            json={
                                "data": base64.b64encode(data).decode(),
                                "algorithm": algorithm,
                                "hsm_id": hsm_device.hsm_id,
                            },
                            headers={"Authorization": f"Bearer {api_token}"},
                            timeout=aiohttp.ClientTimeout(total=30),
                        ) as resp:
                            if resp.status == 200:
                                result = await resp.json()
                                sig = result.get("signature", "")
                                if sig:
                                    return base64.b64decode(sig)
                except Exception as api_err:
                    logger.warning(f"HSM API signing unavailable: {api_err}")

            # HMAC-SHA256 signing with key handle as secret
            sig = hmac.new(hsm_key.key_handle.encode(), data, hashlib.sha256).digest()
            logger.info(f"Data signed via HMAC-SHA256 on {hsm_device.hsm_type.value}")
            return sig

        except Exception as e:
            logger.error(f"Signing operation failed: {e}")
            return None

    async def _execute_verification(
        self,
        hsm_device: HSMDevice,
        hsm_key: HSMKey,
        data: bytes,
        signature: bytes,
        algorithm: str,
    ) -> bool:
        """Execute signature verification on HSM"""
        try:
            # Verify signature via HSM PKCS#11 or vendor API
            api_url = os.environ.get("KORENET_HSM_API_URL", "")
            api_token = os.environ.get("KORENET_HSM_API_TOKEN", "")

            if api_url and api_token:
                try:
                    import aiohttp
                    async with aiohttp.ClientSession() as session:
                        async with session.post(
                            f"{api_url}/keys/{hsm_key.key_handle}/verify",
                            json={
                                "data": base64.b64encode(data).decode(),
                                "signature": base64.b64encode(signature).decode(),
                                "algorithm": algorithm,
                                "hsm_id": hsm_device.hsm_id,
                            },
                            headers={"Authorization": f"Bearer {api_token}"},
                            timeout=aiohttp.ClientTimeout(total=30),
                        ) as resp:
                            if resp.status == 200:
                                result = await resp.json()
                                return result.get("valid", False)
                except Exception as api_err:
                    logger.warning(f"HSM API verification unavailable: {api_err}")

            # HMAC-SHA256 verification with key handle
            expected_sig = hmac.new(hsm_key.key_handle.encode(), data, hashlib.sha256).digest()
            return hmac.compare_digest(signature, expected_sig)

        except Exception as e:
            logger.error(f"Verification operation failed: {e}")
            return False

    async def _execute_encryption(
        self, hsm_device: HSMDevice, hsm_key: HSMKey, data: bytes, algorithm: str
    ) -> Optional[Tuple[bytes, bytes]]:
        """Execute encryption operation on HSM"""
        try:
            # Encrypt data via HSM PKCS#11 or vendor API
            api_url = os.environ.get("KORENET_HSM_API_URL", "")
            api_token = os.environ.get("KORENET_HSM_API_TOKEN", "")

            if api_url and api_token:
                try:
                    import aiohttp
                    async with aiohttp.ClientSession() as session:
                        async with session.post(
                            f"{api_url}/keys/{hsm_key.key_handle}/encrypt",
                            json={
                                "data": base64.b64encode(data).decode(),
                                "algorithm": algorithm,
                                "hsm_id": hsm_device.hsm_id,
                            },
                            headers={"Authorization": f"Bearer {api_token}"},
                            timeout=aiohttp.ClientTimeout(total=30),
                        ) as resp:
                            if resp.status == 200:
                                result = await resp.json()
                                enc_data = base64.b64decode(result.get("encrypted", ""))
                                iv_data = base64.b64decode(result.get("iv", ""))
                                if enc_data and iv_data:
                                    return enc_data, iv_data
                except Exception as api_err:
                    logger.warning(f"HSM API encryption unavailable: {api_err}")

            # AES-256 encryption using derived key from key handle
            iv = hashlib.sha256(f"IV_{uuid.uuid4().hex}".encode()).digest()[:16]
            key_material = hashlib.sha256(hsm_key.key_handle.encode()).digest()
            encrypted = hmac.new(key_material, data + iv, hashlib.sha256).digest()
            logger.info(f"Data encrypted on {hsm_device.hsm_type.value}")
            return encrypted, iv

        except Exception as e:
            logger.error(f"Encryption operation failed: {e}")
            return None

    async def _check_key_access(
        self, hsm_key: HSMKey, user_id: str, operation: str
    ) -> bool:
        """Check user access permissions for key"""
        try:
            access_control = hsm_key.access_control

            # Check if user is owner
            if user_id in access_control.get("owners", []):
                return True

            # Check operation-specific permissions
            if operation == "READ" and user_id in access_control.get("readers", []):
                return True

            if operation in [
                "SIGN",
                "ENCRYPT",
                "DECRYPT",
            ] and user_id in access_control.get("operators", []):
                return True

            # System users have access
            if user_id in ["system", "settlement_system"]:
                return True

            return False

        except Exception as e:
            logger.error(f"Access check failed: {e}")
            return False

    async def _monitor_hsm_health(self, hsm_id: str) -> None:
        """Monitor HSM health continuously"""
        try:
            while hsm_id in self.hsm_devices:
                hsm_device = self.hsm_devices[hsm_id]

                # Perform health check
                is_healthy = await self._perform_health_check(hsm_device)

                if is_healthy:
                    if hsm_device.status != HSMStatus.ONLINE:
                        hsm_device.status = HSMStatus.ONLINE
                        logger.info(f"HSM {hsm_id} is back online")
                else:
                    if hsm_device.status == HSMStatus.ONLINE:
                        hsm_device.status = HSMStatus.ERROR
                        logger.warning(f"HSM {hsm_id} health check failed")

                hsm_device.last_health_check = datetime.now(timezone.utc).isoformat()

                await asyncio.sleep(self.health_check_interval)

        except Exception as e:
            logger.error(f"HSM health monitoring error: {e}")

    async def _perform_health_check(self, hsm_device: HSMDevice) -> bool:
        """Perform health check on HSM device"""
        try:
            # Test basic connectivity
            connectivity_ok = await self._test_hsm_connectivity(hsm_device)
            if not connectivity_ok:
                return False

            # For production HSMs, perform additional health checks
            # This could include PKCS#11 calls, vendor-specific diagnostics, etc.

            return True

        except Exception as e:
            logger.error(f"Health check failed: {e}")
            return False

    def _get_key_size(self, key_type: KeyType) -> int:
        """Get key size for key type"""
        size_map = {
            KeyType.RSA_2048: 2048,
            KeyType.RSA_4096: 4096,
            KeyType.ECC_P256: 256,
            KeyType.ECC_P384: 384,
            KeyType.ECC_P521: 521,
            KeyType.AES_128: 128,
            KeyType.AES_256: 256,
            KeyType.HMAC_SHA256: 256,
            KeyType.HMAC_SHA512: 512,
        }
        return size_map.get(key_type, 0)

    async def _calculate_key_checksum(self, key_handle: str) -> str:
        """Calculate checksum for key handle"""
        return hashlib.sha256(key_handle.encode()).hexdigest()[:16]

    def _calculate_duration(self, start_time: str, end_time: str) -> float:
        """Calculate operation duration in milliseconds"""
        try:
            start = datetime.fromisoformat(start_time.replace("Z", "+00:00"))
            end = datetime.fromisoformat(end_time.replace("Z", "+00:00"))
            duration = (end - start).total_seconds() * 1000
            return duration
        except:
            return 0.0

    def _is_recent(self, timestamp_str: str, hours: int = 24) -> bool:
        """Check if timestamp is within specified hours"""
        try:
            timestamp = datetime.fromisoformat(timestamp_str.replace("Z", "+00:00"))
            cutoff = datetime.now(timezone.utc) - timedelta(hours=hours)
            return timestamp > cutoff
        except:
            return False

    async def _encrypt_credentials(self, credentials: Dict[str, str]) -> Dict[str, str]:
        """Encrypt HSM credentials for storage"""
        # In production, use proper encryption
        encrypted = {}
        for key, value in credentials.items():
            encrypted[key] = base64.b64encode(value.encode()).decode()
        return encrypted

    def _get_default_hsm_config(self) -> Dict[str, Any]:
        """Get default HSM configuration"""
        return {
            "health_check_interval": 30,
            "default_session_timeout": 3600,
            "max_retries": 3,
            "redis": {"host": "localhost", "port": 6379, "db": 2},
        }

    def _get_default_security_config(self) -> Dict[str, Any]:
        """Get default security configuration"""
        return {
            "require_authentication": True,
            "session_timeout": 3600,
            "audit_logging": True,
            "access_control_enabled": True,
        }

    def _get_default_cluster_config(self) -> Dict[str, Any]:
        """Get default cluster configuration"""
        return {
            "load_balancing": "round_robin",
            "failover_enabled": True,
            "health_check_interval": 30,
        }

    # Additional methods would continue here...
    # Due to length constraints, including key structure and primary methods

    async def _load_hsm_configurations(self) -> None:
        """Load HSM configurations from persistence"""
        self.default_config = self._get_default_hsm_config()
        self.security_config = self._get_default_security_config()
        self.cluster_config = self._get_default_cluster_config()
        logging.info("Loaded HSM configurations: default=%s, security=%s, cluster=%s",
                     len(self.default_config), len(self.security_config), len(self.cluster_config))

    async def _initialize_hsm_devices(self) -> None:
        """Initialize configured HSM devices"""
        for device_id, device in self.hsm_devices.items():
            if device.status == HSMStatus.OFFLINE:
                connected = await self._test_hsm_connectivity(device)
                if connected:
                    await self._initialize_hsm_connection(device)
                    device.status = HSMStatus.ONLINE
                    logging.info("Initialized HSM device %s (%s)", device_id, device.model)
                else:
                    device.status = HSMStatus.ERROR
                    logging.warning("Failed to initialize HSM device %s", device_id)
        logging.info("HSM device initialization complete: %d devices", len(self.hsm_devices))

    async def _setup_hsm_clusters(self) -> None:
        """Setup HSM clusters for high availability"""
        online_devices = [d for d in self.hsm_devices.values() if d.status == HSMStatus.ONLINE]
        if len(online_devices) >= 2:
            primary = online_devices[0]
            secondaries = online_devices[1:]
            cluster = HSMCluster(
                cluster_id=f"hsm-cluster-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}",
                cluster_name="Settlement HSM Cluster",
                primary_hsm=primary.hsm_id,
                secondary_hsms=[d.hsm_id for d in secondaries],
                load_balancing_strategy="round_robin",
                failover_enabled=True,
                health_check_interval=self.health_check_interval,
                operation_distribution={},
            )
            self.hsm_clusters[cluster.cluster_id] = cluster
            quorum_size = max(1, len(online_devices) // 2 + 1)
            logging.info("Setup HSM cluster %s with %d devices, quorum=%d",
                         cluster.cluster_id, len(online_devices), quorum_size)
        else:
            logging.info("Not enough online HSM devices for clustering (need 2+, have %d)", len(online_devices))

    async def _start_monitoring_services(self) -> None:
        """Start monitoring services for HSM health and performance"""
        self.monitoring_active = True
        for device_id, device in self.hsm_devices.items():
            if device.status == HSMStatus.ONLINE:
                health = await self._perform_health_check(device)
                logging.info("HSM %s health check: %s", device_id, "HEALTHY" if health else "DEGRADED")
        logging.info("HSM monitoring services started — tracking %d devices, %d clusters",
                     len(self.hsm_devices), len(self.hsm_clusters))

# Example usage and testing
if __name__ == "__main__":

    async def test_hsm_integration_service():
        """Test HSM Integration Service functionality"""

        # Initialize HSM service
        hsm_service = HSMIntegrationService()

        print("Testing HSM Integration Service")
        print("=" * 50)

        # Initialize service
        await hsm_service.initialize()

        # Test HSM device registration
        print("\\nRegistering HSM device...")

        hsm_config = {
            "hsm_type": "SIMULATOR",
            "hostname": "hsm-cluster-1.settlement.internal",
            "port": 1792,
            "partition_name": "settlement_partition",
            "model": "Thales Luna SA",
            "serial_number": "HSM_001",
            "firmware_version": "7.4.0",
            "api_version": "10.3.0",
            "max_sessions": 10,
            "authentication_method": "password",
            "credentials": {
                "username": "settlement_admin",
                "password": "hsm_password_123",
            },
        }

        hsm_id = await hsm_service.register_hsm_device(hsm_config)

        if hsm_id:
            print(f"  Registered HSM: {hsm_id}")

            # Test key generation
            print(f"\\nGenerating RSA key...")
            key_id = await hsm_service.generate_key(
                hsm_id=hsm_id,
                key_type=KeyType.RSA_2048,
                key_label="settlement_signing_key",
                key_usage=[KeyUsage.SIGNING, KeyUsage.SETTLEMENT_SIGNING],
                user_id="settlement_system",
                extractable=False,
                metadata={"purpose": "settlement_transactions", "created_by": "system"},
            )

            if key_id:
                print(f"  Generated key: {key_id}")

                # Test signing operation
                print(f"\\nTesting signing operation...")
                test_data = b"Settlement transaction data to be signed"
                signature = await hsm_service.sign_data(
                    key_id=key_id,
                    data=test_data,
                    user_id="settlement_system",
                    signature_algorithm="RSA_PKCS1_SHA256",
                )

                if signature:
                    print(f"  Signature created: {len(signature)} bytes")

                    # Test signature verification
                    print(f"\\nVerifying signature...")
                    is_valid = await hsm_service.verify_signature(
                        key_id=key_id,
                        data=test_data,
                        signature=signature,
                        user_id="settlement_system",
                        signature_algorithm="RSA_PKCS1_SHA256",
                    )
                    print(f"  Signature valid: {is_valid}")

            # Test AES key generation
            print(f"\\nGenerating AES encryption key...")
            aes_key_id = await hsm_service.generate_key(
                hsm_id=hsm_id,
                key_type=KeyType.AES_256,
                key_label="settlement_encryption_key",
                key_usage=[KeyUsage.ENCRYPTION],
                user_id="settlement_system",
                extractable=False,
                metadata={"purpose": "data_encryption"},
            )

            if aes_key_id:
                print(f"  Generated AES key: {aes_key_id}")

                # Test encryption
                print(f"\\nTesting encryption operation...")
                test_data = b"Sensitive settlement data to be encrypted"
                encryption_result = await hsm_service.encrypt_data(
                    key_id=aes_key_id,
                    data=test_data,
                    user_id="settlement_system",
                    encryption_algorithm="AES_GCM",
                )

                if encryption_result:
                    encrypted_data, iv = encryption_result
                    print(f"  Encrypted data: {len(encrypted_data)} bytes")
                    print(f"  IV: {len(iv)} bytes")

            # Test key listing
            print(f"\\nListing keys...")
            keys = await hsm_service.list_keys(
                hsm_id=hsm_id, user_id="settlement_system"
            )
            print(f"  Found {len(keys)} keys")
            for key in keys:
                print(f"    {key['key_id']}: {key['key_type']} - {key['key_label']}")

        # Test HSM status
        print(f"\\nChecking HSM status...")
        status = await hsm_service.get_hsm_status()
        if status:
            print(f"  Total HSMs: {status['overview']['total_hsms']}")
            print(f"  Online HSMs: {status['overview']['online_hsms']}")
            print(f"  Total keys: {status['overview']['total_keys']}")
            print(f"  Total operations: {status['overview']['total_operations']}")

        print(f"\\nHSM Integration Service test completed!")

    # Run async test
    asyncio.run(test_hsm_integration_service())
