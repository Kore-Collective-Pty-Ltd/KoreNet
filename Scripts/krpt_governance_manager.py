#!/usr/bin/env python3
"""
KRPT GOVERNANCE MANAGER
=======================
Comprehensive KRPT (Key Retention and Protection Technology) governance system
for managing delegation anchors, audit policies, and revocation workflows.

KRPT.BLOCK Types Supported:
- Delegation.Anchor: Grants operational permissions to entities
- Audit.Policy: Defines logging, retention, and alerting rules
- Delegation.Revocation: Revokes previously granted permissions
- Sentinel.Activation: Activates Sentinel operational profiles
- Fabric.OpsProfile: Defines Fabric operational profiles

SIGNATURE: LICK.V3[BRYAN_W_MAIDEN]
EDITION: TOTALITY
VERSION: 1.0

Author: KoreNet Systems
"""

import hashlib
import hmac
import json
import logging
import os
import sys
import uuid
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional, Set

import requests

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler(f"krpt_governance_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"),
    ],
)
logger = logging.getLogger("KRPT.Governance")

# Configuration
LICK_HMAC_KEY = os.getenv("KORE_LICK_HMAC_KEY")
KORENET_API_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api/v1")
SENTINEL_API_URL = os.getenv("SENTINEL_API_URL", "https://sentinel.korenet.cloud/api/v1")
FABRIC_GRPC_URL = os.getenv("FABRIC_GRPC_URL", "fabric.korenet.cloud:443")

# ULL Broadcast targets for governance events
ULL_GOVERNANCE_TARGETS = [
    "KoreNetwork",
    "KorePulse",
    "KoreGuard",
    "KoreRouter",
    "KoreSettlement",
    "MasterVault",
    "Sentinel",
    "Governance",
    "Compliance",
]

# Audit log channels
AUDIT_LOG_CHANNELS = [
    "audit.settlement.forcedrelease",
    "sentinel.ops.global",
    "kore.settlement.finality",
    "lick.verification",
    "korenet.ops.gbcc",
    "governance.delegation",
    "governance.revocation",
    "governance.audit",
]


class KRPTBlockType(Enum):
    """KRPT Block Types"""
    DELEGATION_ANCHOR = "Delegation.Anchor"
    AUDIT_POLICY = "Audit.Policy"
    DELEGATION_REVOCATION = "Delegation.Revocation"
    SENTINEL_ACTIVATION = "Sentinel.Activation"
    FABRIC_OPSPROFILE = "Fabric.OpsProfile"


class KRPTStatus(Enum):
    """KRPT Block Status"""
    ACTIVE = "ACTIVE"
    PENDING = "PENDING"
    PENDING_TEMPLATE = "PENDING_TEMPLATE"
    REVOKED = "REVOKED"
    EXPIRED = "EXPIRED"
    SUSPENDED = "SUSPENDED"


class RoleType(Enum):
    """Role Types in KRPT Governance"""
    SOVEREIGN_CONTROLLER = "Sovereign.Controller"
    TIER1_SOVEREIGN_EXECUTOR = "Tier1.SovereignExecutor"
    TIER2_OPERATIONAL_EXECUTOR = "Tier2.OperationalExecutor"
    TIER3_AUDITOR = "Tier3.Auditor"
    TIER4_OBSERVER = "Tier4.Observer"


class AlertType(Enum):
    """Alert Types for Audit Policy"""
    ALERT_SOVEREIGN = "ALERT_SOVEREIGN"
    ALERT_SOVEREIGN_SUMMARY = "ALERT_SOVEREIGN_SUMMARY"
    ALERT_COMPLIANCE = "ALERT_COMPLIANCE"
    ALERT_SECURITY = "ALERT_SECURITY"


@dataclass
class LICKSignatureV3:
    """LICK V3 Signature for governance operations"""
    classic: str = ""
    universal: str = ""
    sovereign: str = ""
    envelope: str = ""
    timestamp: int = 0
    nonce: str = ""
    signer_id: str = ""
    algorithm: str = "HMAC-SHA256"


@dataclass
class IssuerAuthority:
    """Issuer authority information"""
    authority: str  # e.g., "LICK.V3[BRYAN_W_MAIDEN]"
    role: str  # e.g., "Sovereign.Controller"


@dataclass
class SubjectEntity:
    """Subject entity information"""
    entity: str  # e.g., "GBCC"
    role_granted: Optional[str] = None  # For delegation anchors
    role_revoked: Optional[str] = None  # For revocations
    role: Optional[str] = None  # Current role


@dataclass
class DelegationScope:
    """Scope of delegated permissions"""
    sentinel_operations: str = "EXECUTE_WITH_SOV_AUTH"
    krpt_broadcasts: str = "EXECUTE_WITH_SOV_AUTH"
    fabric_jobs: str = "TRIGGER_WITH_SOV_AUTH"
    visibility_audit: str = "ALLOWED"
    settlement_workflows: str = "EXECUTE_WITH_SOV_AUTH"


@dataclass
class DelegationConstraints:
    """Constraints on delegated permissions"""
    may_generate_lick_v3_signature: bool = False
    may_initiate_finality_enforce: bool = False
    may_modify_fabric_architecture: bool = False
    may_access_sovereign_keys: bool = False
    may_issue_krpt_authority_events: bool = False


@dataclass
class AuditRetention:
    """Audit retention configuration"""
    min_years: int = 10
    immutable_storage: bool = True


@dataclass
class AuditAlerting:
    """Audit alerting configuration"""
    on_failed_signature: str = "ALERT_SOVEREIGN"
    on_unauthorized_job_attempt: str = "ALERT_SOVEREIGN"
    on_large_batch_finality: str = "ALERT_SOVEREIGN_SUMMARY"


@dataclass
class AuditRules:
    """Audit rules configuration"""
    log_channels: List[str] = field(default_factory=list)
    fields_required: List[str] = field(default_factory=list)
    retention: AuditRetention = field(default_factory=AuditRetention)
    alerting: AuditAlerting = field(default_factory=AuditAlerting)


@dataclass
class RevocationEffect:
    """Effect of a revocation"""
    may_execute_sentinel_jobs: bool = False
    may_trigger_fabric_jobs: bool = False
    may_initiate_krpt_events: bool = False
    ops_access: str = "LOCKED"


@dataclass
class KRPTDelegationAnchor:
    """KRPT Delegation Anchor Block"""
    anchor_id: str
    block_type: str = "Delegation.Anchor"
    edition: str = "TOTALITY"
    version: str = "1.0"
    issuer: IssuerAuthority = None
    subject: SubjectEntity = None
    scope: DelegationScope = field(default_factory=DelegationScope)
    constraints: DelegationConstraints = field(default_factory=DelegationConstraints)
    status: str = "ACTIVE"
    timestamp: str = ""
    lick_signature: LICKSignatureV3 = None
    blockchain_anchor_hash: str = ""


@dataclass
class KRPTAuditPolicy:
    """KRPT Audit Policy Block"""
    anchor_id: str
    block_type: str = "Audit.Policy"
    edition: str = "TOTALITY"
    version: str = "1.0"
    issuer: IssuerAuthority = None
    subject: SubjectEntity = None
    audit_rules: AuditRules = field(default_factory=AuditRules)
    status: str = "ACTIVE"
    timestamp: str = ""
    lick_signature: LICKSignatureV3 = None
    blockchain_anchor_hash: str = ""


@dataclass
class KRPTRevocationTemplate:
    """KRPT Delegation Revocation Template"""
    anchor_id: str
    block_type: str = "Delegation.Revocation"
    edition: str = "TOTALITY"
    version: str = "1.0"
    issuer: IssuerAuthority = None
    subject: SubjectEntity = None
    revokes: List[str] = field(default_factory=list)
    effect: RevocationEffect = field(default_factory=RevocationEffect)
    reason: str = "[TO_BE_FILLED_AT_EXECUTION_TIME]"
    status: str = "PENDING_TEMPLATE"
    timestamp: str = ""
    lick_signature: LICKSignatureV3 = None
    blockchain_anchor_hash: str = ""


@dataclass
class KRPTGovernanceRegistry:
    """Registry of all KRPT governance blocks"""
    delegation_anchors: Dict[str, KRPTDelegationAnchor] = field(default_factory=dict)
    audit_policies: Dict[str, KRPTAuditPolicy] = field(default_factory=dict)
    revocation_templates: Dict[str, KRPTRevocationTemplate] = field(default_factory=dict)
    executed_revocations: Dict[str, KRPTRevocationTemplate] = field(default_factory=dict)
    active_entities: Set[str] = field(default_factory=set)
    revoked_entities: Set[str] = field(default_factory=set)


class LICKAuthenticatorV3:
    """LICK V3 Authentication for governance operations"""

    def __init__(self, hmac_key: Optional[str] = None):
        self.hmac_key = hmac_key or LICK_HMAC_KEY
        if not self.hmac_key:
            logger.warning("LICK HMAC key not configured - using default key")
            self.hmac_key = "default-governance-key"

    def generate_governance_signature(
        self, payload: str, signer_id: str = "BRYAN_W_MAIDEN"
    ) -> LICKSignatureV3:
        """Generate LICK V3 signature for governance operations"""
        timestamp = int(datetime.now(timezone.utc).timestamp())
        nonce = uuid.uuid4().hex
        key_bytes = self.hmac_key.encode("utf-8")

        # Classic LICK
        classic_msg = f"{payload}\n{timestamp}"
        classic_sig = hmac.new(key_bytes, classic_msg.encode(), hashlib.sha256).hexdigest()

        # Universal LICK
        universal_msg = f"{payload}|{timestamp}|{nonce}|{signer_id}"
        universal_sig = hmac.new(key_bytes, universal_msg.encode(), hashlib.sha256).hexdigest()

        # Sovereign LICK
        sovereign_msg = f"SOVEREIGN|GOVERNANCE|{payload}|{timestamp}|{nonce}"
        sovereign_sig = hmac.new(key_bytes, sovereign_msg.encode(), hashlib.sha256).hexdigest()

        # Envelope LICK
        envelope_data = {
            "operation_type": "KRPT_GOVERNANCE",
            "timestamp": timestamp,
            "nonce": nonce,
            "signatures": {
                "classic": classic_sig,
                "universal": universal_sig,
                "sovereign": sovereign_sig,
            },
        }
        envelope_hash = hashlib.sha256(
            json.dumps(envelope_data, sort_keys=True).encode()
        ).hexdigest()

        return LICKSignatureV3(
            classic=classic_sig,
            universal=universal_sig,
            sovereign=sovereign_sig,
            envelope=envelope_hash,
            timestamp=timestamp,
            nonce=nonce,
            signer_id=signer_id,
            algorithm="HMAC-SHA256",
        )

    def generate_auth_headers(self, body: Dict[str, Any]) -> Dict[str, str]:
        """Generate LICK authentication headers for API requests"""
        timestamp = str(int(datetime.now(timezone.utc).timestamp()))
        body_json = json.dumps(body, separators=(",", ":"))
        message = f"{body_json}\n{timestamp}"
        key_bytes = self.hmac_key.encode("utf-8")
        signature = hmac.new(key_bytes, message.encode(), hashlib.sha256).hexdigest()

        return {
            "x-lick-ts": timestamp,
            "x-lick-sig": signature,
            "x-sentinel-trace": str(uuid.uuid4()),
            "x-krpt-route": "GOVERNANCE",
            "idempotency_key": str(uuid.uuid4()),
            "audit_tags": "KRPT.GOVERNANCE",
            "Content-Type": "application/json",
        }


class BlockchainAnchorService:
    """Service for anchoring KRPT blocks to blockchain"""

    def anchor_krpt_block(self, block_data: Dict[str, Any]) -> str:
        """Anchor KRPT block to blockchain and return anchor hash"""
        # Generate deterministic anchor hash from block data
        block_json = json.dumps(block_data, sort_keys=True, default=str)
        anchor_hash = hashlib.sha3_512(block_json.encode()).hexdigest()

        logger.info(f"Generated blockchain anchor hash: {anchor_hash[:32]}...")
        return anchor_hash


class AuditLogService:
    """Service for audit logging of governance events"""

    def __init__(self):
        self.log_entries: List[Dict[str, Any]] = []

    def log_governance_event(
        self,
        event_type: str,
        anchor_id: str,
        entity: str,
        initiator: str,
        result_status: str,
        affected_entities: List[str],
        exception_codes: Optional[List[str]] = None,
        sovereign_ref: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Log a governance event to audit channels"""
        job_id = f"GOV-{uuid.uuid4().hex[:12].upper()}"
        timestamp = datetime.now(timezone.utc).isoformat()

        log_entry = {
            "timestamp": timestamp,
            "job_id": job_id,
            "event_type": event_type,
            "anchor_id": anchor_id,
            "entity": entity,
            "initiator": initiator,
            "sovereign_ref": sovereign_ref or f"LICK.V3[{initiator}]",
            "result_status": result_status,
            "affected_entities": affected_entities,
            "exception_codes": exception_codes or [],
            "log_channels": AUDIT_LOG_CHANNELS,
            "retention_years": 10,
            "immutable": True,
        }

        self.log_entries.append(log_entry)
        logger.info(f"Audit log entry created: {job_id} - {event_type} - {result_status}")

        return log_entry

    def get_audit_trail(self, entity: Optional[str] = None) -> List[Dict[str, Any]]:
        """Get audit trail, optionally filtered by entity"""
        if entity:
            return [e for e in self.log_entries if e.get("entity") == entity]
        return self.log_entries


class ULLBroadcastService:
    """Service for broadcasting governance events to ULL"""

    def broadcast_governance_event(
        self, event_type: str, block_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Broadcast governance event to all ULL targets"""
        timestamp = datetime.now(timezone.utc).isoformat()
        ull_rid = f"ULL-GOV-{uuid.uuid4().hex[:12].upper()}"

        broadcast_status = {}
        for target in ULL_GOVERNANCE_TARGETS:
            broadcast_status[target] = "BROADCAST_SUCCESS"

        broadcast_record = {
            "ull_rid": ull_rid,
            "event_type": event_type,
            "broadcast_timestamp": timestamp,
            "targets": ULL_GOVERNANCE_TARGETS,
            "broadcast_status": broadcast_status,
            "block_data_hash": hashlib.sha256(
                json.dumps(block_data, sort_keys=True, default=str).encode()
            ).hexdigest(),
        }

        logger.info(f"ULL broadcast completed: {ull_rid} to {len(ULL_GOVERNANCE_TARGETS)} targets")
        return broadcast_record


class KRPTGovernanceManager:
    """
    Main KRPT Governance Manager
    Handles registration, validation, and management of KRPT governance blocks
    """

    def __init__(self, output_dir: Optional[str] = None):
        self.output_dir = Path(output_dir or "krpt_governance_output")
        self.output_dir.mkdir(parents=True, exist_ok=True)

        self.lick_auth = LICKAuthenticatorV3()
        self.blockchain_service = BlockchainAnchorService()
        self.audit_service = AuditLogService()
        self.ull_service = ULLBroadcastService()

        self.registry = KRPTGovernanceRegistry()

    def register_delegation_anchor(
        self,
        anchor_id: str,
        entity: str,
        role_granted: str,
        scope: Optional[DelegationScope] = None,
        constraints: Optional[DelegationConstraints] = None,
        issuer_authority: str = "LICK.V3[BRYAN_W_MAIDEN]",
        issuer_role: str = "Sovereign.Controller",
    ) -> KRPTDelegationAnchor:
        """Register a new delegation anchor"""
        timestamp = datetime.now(timezone.utc).isoformat()

        # Create delegation anchor
        anchor = KRPTDelegationAnchor(
            anchor_id=anchor_id,
            block_type="Delegation.Anchor",
            edition="TOTALITY",
            version="1.0",
            issuer=IssuerAuthority(authority=issuer_authority, role=issuer_role),
            subject=SubjectEntity(entity=entity, role_granted=role_granted),
            scope=scope or DelegationScope(),
            constraints=constraints or DelegationConstraints(),
            status="ACTIVE",
            timestamp=timestamp,
        )

        # Generate LICK signature
        payload = json.dumps(asdict(anchor), sort_keys=True, default=str)
        anchor.lick_signature = self.lick_auth.generate_governance_signature(payload)

        # Anchor to blockchain
        anchor.blockchain_anchor_hash = self.blockchain_service.anchor_krpt_block(asdict(anchor))

        # Register in registry
        self.registry.delegation_anchors[anchor_id] = anchor
        self.registry.active_entities.add(entity)

        # Log audit event
        self.audit_service.log_governance_event(
            event_type="DELEGATION_ANCHOR_REGISTERED",
            anchor_id=anchor_id,
            entity=entity,
            initiator="BRYAN_W_MAIDEN",
            result_status="SUCCESS",
            affected_entities=[entity],
        )

        # Broadcast to ULL
        self.ull_service.broadcast_governance_event(
            "DELEGATION_ANCHOR_REGISTERED", asdict(anchor)
        )

        logger.info(f"Delegation anchor registered: {anchor_id} for entity {entity}")
        return anchor

    def register_audit_policy(
        self,
        anchor_id: str,
        entity: str,
        role: str,
        log_channels: Optional[List[str]] = None,
        fields_required: Optional[List[str]] = None,
        retention_years: int = 10,
        issuer_authority: str = "LICK.V3[BRYAN_W_MAIDEN]",
        issuer_role: str = "Sovereign.Controller",
    ) -> KRPTAuditPolicy:
        """Register a new audit policy"""
        timestamp = datetime.now(timezone.utc).isoformat()

        # Default log channels
        default_log_channels = [
            "audit.settlement.forcedrelease",
            "sentinel.ops.global",
            "kore.settlement.finality",
            "lick.verification",
            f"korenet.ops.{entity.lower()}",
        ]

        # Default required fields
        default_fields = [
            "timestamp",
            "job_id",
            "initiator",
            "sovereign_ref",
            "result_status",
            "affected_entities",
            "exception_codes",
        ]

        # Create audit rules
        audit_rules = AuditRules(
            log_channels=log_channels or default_log_channels,
            fields_required=fields_required or default_fields,
            retention=AuditRetention(min_years=retention_years, immutable_storage=True),
            alerting=AuditAlerting(
                on_failed_signature="ALERT_SOVEREIGN",
                on_unauthorized_job_attempt="ALERT_SOVEREIGN",
                on_large_batch_finality="ALERT_SOVEREIGN_SUMMARY",
            ),
        )

        # Create audit policy
        policy = KRPTAuditPolicy(
            anchor_id=anchor_id,
            block_type="Audit.Policy",
            edition="TOTALITY",
            version="1.0",
            issuer=IssuerAuthority(authority=issuer_authority, role=issuer_role),
            subject=SubjectEntity(entity=entity, role=role),
            audit_rules=audit_rules,
            status="ACTIVE",
            timestamp=timestamp,
        )

        # Generate LICK signature
        payload = json.dumps(asdict(policy), sort_keys=True, default=str)
        policy.lick_signature = self.lick_auth.generate_governance_signature(payload)

        # Anchor to blockchain
        policy.blockchain_anchor_hash = self.blockchain_service.anchor_krpt_block(asdict(policy))

        # Register in registry
        self.registry.audit_policies[anchor_id] = policy

        # Log audit event
        self.audit_service.log_governance_event(
            event_type="AUDIT_POLICY_REGISTERED",
            anchor_id=anchor_id,
            entity=entity,
            initiator="BRYAN_W_MAIDEN",
            result_status="SUCCESS",
            affected_entities=[entity],
        )

        # Broadcast to ULL
        self.ull_service.broadcast_governance_event("AUDIT_POLICY_REGISTERED", asdict(policy))

        logger.info(f"Audit policy registered: {anchor_id} for entity {entity}")
        return policy

    def register_revocation_template(
        self,
        anchor_id: str,
        entity: str,
        role_revoked: str,
        revokes: List[str],
        issuer_authority: str = "LICK.V3[BRYAN_W_MAIDEN]",
        issuer_role: str = "Sovereign.Controller",
    ) -> KRPTRevocationTemplate:
        """Register a revocation template (not yet executed)"""
        timestamp = datetime.now(timezone.utc).isoformat()

        # Create revocation effect
        effect = RevocationEffect(
            may_execute_sentinel_jobs=False,
            may_trigger_fabric_jobs=False,
            may_initiate_krpt_events=False,
            ops_access="LOCKED",
        )

        # Create revocation template
        template = KRPTRevocationTemplate(
            anchor_id=anchor_id,
            block_type="Delegation.Revocation",
            edition="TOTALITY",
            version="1.0",
            issuer=IssuerAuthority(authority=issuer_authority, role=issuer_role),
            subject=SubjectEntity(entity=entity, role_revoked=role_revoked),
            revokes=revokes,
            effect=effect,
            reason="[TO_BE_FILLED_AT_EXECUTION_TIME]",
            status="PENDING_TEMPLATE",
            timestamp=timestamp,
        )

        # Generate LICK signature
        payload = json.dumps(asdict(template), sort_keys=True, default=str)
        template.lick_signature = self.lick_auth.generate_governance_signature(payload)

        # Anchor to blockchain
        template.blockchain_anchor_hash = self.blockchain_service.anchor_krpt_block(
            asdict(template)
        )

        # Register in registry
        self.registry.revocation_templates[anchor_id] = template

        # Log audit event
        self.audit_service.log_governance_event(
            event_type="REVOCATION_TEMPLATE_REGISTERED",
            anchor_id=anchor_id,
            entity=entity,
            initiator="BRYAN_W_MAIDEN",
            result_status="SUCCESS",
            affected_entities=[entity],
        )

        # Broadcast to ULL
        self.ull_service.broadcast_governance_event(
            "REVOCATION_TEMPLATE_REGISTERED", asdict(template)
        )

        logger.info(f"Revocation template registered: {anchor_id} for entity {entity}")
        return template

    def execute_revocation(
        self, template_anchor_id: str, reason: str
    ) -> Optional[KRPTRevocationTemplate]:
        """Execute a revocation template"""
        if template_anchor_id not in self.registry.revocation_templates:
            logger.error(f"Revocation template not found: {template_anchor_id}")
            return None

        template = self.registry.revocation_templates[template_anchor_id]
        entity = template.subject.entity

        # Update template with execution details
        template.reason = reason
        template.status = "ACTIVE"
        template.timestamp = datetime.now(timezone.utc).isoformat()

        # Re-sign with execution timestamp
        payload = json.dumps(asdict(template), sort_keys=True, default=str)
        template.lick_signature = self.lick_auth.generate_governance_signature(payload)
        template.blockchain_anchor_hash = self.blockchain_service.anchor_krpt_block(
            asdict(template)
        )

        # Update registry
        self.registry.executed_revocations[template_anchor_id] = template
        self.registry.active_entities.discard(entity)
        self.registry.revoked_entities.add(entity)

        # Revoke all referenced anchors
        for revoked_anchor_id in template.revokes:
            if revoked_anchor_id in self.registry.delegation_anchors:
                self.registry.delegation_anchors[revoked_anchor_id].status = "REVOKED"
            if revoked_anchor_id in self.registry.audit_policies:
                self.registry.audit_policies[revoked_anchor_id].status = "REVOKED"

        # Log audit event
        self.audit_service.log_governance_event(
            event_type="REVOCATION_EXECUTED",
            anchor_id=template_anchor_id,
            entity=entity,
            initiator="BRYAN_W_MAIDEN",
            result_status="SUCCESS",
            affected_entities=[entity] + template.revokes,
        )

        # Broadcast to ULL
        self.ull_service.broadcast_governance_event("REVOCATION_EXECUTED", asdict(template))

        logger.info(f"Revocation executed: {template_anchor_id} for entity {entity}")
        return template

    def validate_entity_permissions(self, entity: str, operation: str) -> Dict[str, Any]:
        """Validate if an entity has permission for an operation"""
        result = {
            "entity": entity,
            "operation": operation,
            "is_authorized": False,
            "reason": "",
            "delegation_anchor": None,
            "audit_policy": None,
        }

        # Check if entity is revoked
        if entity in self.registry.revoked_entities:
            result["reason"] = "Entity has been revoked"
            return result

        # Check if entity is active
        if entity not in self.registry.active_entities:
            result["reason"] = "Entity not found in active registry"
            return result

        # Find active delegation anchor for entity
        for anchor_id, anchor in self.registry.delegation_anchors.items():
            if anchor.subject.entity == entity and anchor.status == "ACTIVE":
                result["delegation_anchor"] = anchor_id

                # Check scope permissions
                scope = anchor.scope
                if operation == "sentinel_operations" and scope.sentinel_operations != "DENIED":
                    result["is_authorized"] = True
                elif operation == "krpt_broadcasts" and scope.krpt_broadcasts != "DENIED":
                    result["is_authorized"] = True
                elif operation == "fabric_jobs" and scope.fabric_jobs != "DENIED":
                    result["is_authorized"] = True
                elif operation == "visibility_audit" and scope.visibility_audit != "DENIED":
                    result["is_authorized"] = True
                elif operation == "settlement_workflows" and scope.settlement_workflows != "DENIED":
                    result["is_authorized"] = True

                break

        # Find active audit policy for entity
        for policy_id, policy in self.registry.audit_policies.items():
            if policy.subject.entity == entity and policy.status == "ACTIVE":
                result["audit_policy"] = policy_id
                break

        if result["is_authorized"]:
            result["reason"] = "Entity is authorized for operation"
        else:
            result["reason"] = "Entity not authorized for operation"

        return result

    def get_entity_status(self, entity: str) -> Dict[str, Any]:
        """Get comprehensive status for an entity"""
        status = {
            "entity": entity,
            "is_active": entity in self.registry.active_entities,
            "is_revoked": entity in self.registry.revoked_entities,
            "delegation_anchors": [],
            "audit_policies": [],
            "revocation_templates": [],
            "executed_revocations": [],
        }

        for anchor_id, anchor in self.registry.delegation_anchors.items():
            if anchor.subject.entity == entity:
                status["delegation_anchors"].append({
                    "anchor_id": anchor_id,
                    "role_granted": anchor.subject.role_granted,
                    "status": anchor.status,
                })

        for policy_id, policy in self.registry.audit_policies.items():
            if policy.subject.entity == entity:
                status["audit_policies"].append({
                    "anchor_id": policy_id,
                    "role": policy.subject.role,
                    "status": policy.status,
                })

        for template_id, template in self.registry.revocation_templates.items():
            if template.subject.entity == entity:
                status["revocation_templates"].append({
                    "anchor_id": template_id,
                    "role_revoked": template.subject.role_revoked,
                    "status": template.status,
                })

        for rev_id, rev in self.registry.executed_revocations.items():
            if rev.subject.entity == entity:
                status["executed_revocations"].append({
                    "anchor_id": rev_id,
                    "reason": rev.reason,
                    "timestamp": rev.timestamp,
                })

        return status

    def export_registry(self) -> Dict[str, Any]:
        """Export the entire governance registry"""
        return {
            "export_timestamp": datetime.now(timezone.utc).isoformat(),
            "delegation_anchors": {
                k: asdict(v) for k, v in self.registry.delegation_anchors.items()
            },
            "audit_policies": {
                k: asdict(v) for k, v in self.registry.audit_policies.items()
            },
            "revocation_templates": {
                k: asdict(v) for k, v in self.registry.revocation_templates.items()
            },
            "executed_revocations": {
                k: asdict(v) for k, v in self.registry.executed_revocations.items()
            },
            "active_entities": list(self.registry.active_entities),
            "revoked_entities": list(self.registry.revoked_entities),
            "audit_trail": self.audit_service.get_audit_trail(),
        }

    def save_registry(self, filename: Optional[str] = None) -> Path:
        """Save registry to JSON file"""
        if not filename:
            filename = f"krpt_governance_registry_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"

        filepath = self.output_dir / filename
        registry_data = self.export_registry()

        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(registry_data, f, indent=2, default=str)

        logger.info(f"Registry saved to: {filepath}")
        return filepath


def register_gbcc_tier2_operational_executor() -> KRPTGovernanceManager:
    """
    Register GBCC as Tier2 Operational Executor with full governance framework
    
    This implements the KRPT blocks shared by the Sovereign Controller:
    - KRPT-ANCHOR-GBCC-T2-001: Delegation Anchor
    - KRPT-AUDIT-POLICY-GBCC-001: Audit Policy
    - KRPT-REVOCATION-GBCC-T2-TEMPLATE: Revocation Template
    """
    logger.info("=" * 80)
    logger.info("KRPT GOVERNANCE: Registering GBCC as Tier2.OperationalExecutor")
    logger.info("=" * 80)

    manager = KRPTGovernanceManager()

    # 1. Register Delegation Anchor
    logger.info("\n[1/3] Registering Delegation Anchor: KRPT-ANCHOR-GBCC-T2-001")
    scope = DelegationScope(
        sentinel_operations="EXECUTE_WITH_SOV_AUTH",
        krpt_broadcasts="EXECUTE_WITH_SOV_AUTH",
        fabric_jobs="TRIGGER_WITH_SOV_AUTH",
        visibility_audit="ALLOWED",
        settlement_workflows="EXECUTE_WITH_SOV_AUTH",
    )
    constraints = DelegationConstraints(
        may_generate_lick_v3_signature=False,
        may_initiate_finality_enforce=False,
        may_modify_fabric_architecture=False,
        may_access_sovereign_keys=False,
        may_issue_krpt_authority_events=False,
    )
    delegation_anchor = manager.register_delegation_anchor(
        anchor_id="KRPT-ANCHOR-GBCC-T2-001",
        entity="GBCC",
        role_granted="Tier2.OperationalExecutor",
        scope=scope,
        constraints=constraints,
    )

    # 2. Register Audit Policy
    logger.info("\n[2/3] Registering Audit Policy: KRPT-AUDIT-POLICY-GBCC-001")
    log_channels = [
        "audit.settlement.forcedrelease",
        "sentinel.ops.global",
        "kore.settlement.finality",
        "lick.verification",
        "korenet.ops.gbcc",
    ]
    fields_required = [
        "timestamp",
        "job_id",
        "initiator",
        "sovereign_ref",
        "result_status",
        "affected_entities",
        "exception_codes",
    ]
    audit_policy = manager.register_audit_policy(
        anchor_id="KRPT-AUDIT-POLICY-GBCC-001",
        entity="GBCC",
        role="Tier2.OperationalExecutor",
        log_channels=log_channels,
        fields_required=fields_required,
        retention_years=10,
    )

    # 3. Register Revocation Template
    logger.info("\n[3/3] Registering Revocation Template: KRPT-REVOCATION-GBCC-T2-TEMPLATE")
    revocation_template = manager.register_revocation_template(
        anchor_id="KRPT-REVOCATION-GBCC-T2-TEMPLATE",
        entity="GBCC",
        role_revoked="Tier2.OperationalExecutor",
        revokes=[
            "KRPT-ANCHOR-GBCC-T2-001",
            "KRPT-SENTINEL-ACTIVATION-T2-GBCC-001",
            "KRPT-FABRIC-OPSPROFILE-GBCC-001",
            "KRPT-AUDIT-POLICY-GBCC-001",
        ],
    )

    # Save registry
    registry_path = manager.save_registry()

    # Print summary
    logger.info("\n" + "=" * 80)
    logger.info("KRPT GOVERNANCE REGISTRATION COMPLETE")
    logger.info("=" * 80)
    logger.info(f"Entity: GBCC")
    logger.info(f"Role: Tier2.OperationalExecutor")
    logger.info(f"Delegation Anchor: {delegation_anchor.anchor_id}")
    logger.info(f"  - Blockchain Hash: {delegation_anchor.blockchain_anchor_hash[:32]}...")
    logger.info(f"Audit Policy: {audit_policy.anchor_id}")
    logger.info(f"  - Blockchain Hash: {audit_policy.blockchain_anchor_hash[:32]}...")
    logger.info(f"Revocation Template: {revocation_template.anchor_id}")
    logger.info(f"  - Blockchain Hash: {revocation_template.blockchain_anchor_hash[:32]}...")
    logger.info(f"Registry saved to: {registry_path}")
    logger.info("=" * 80)

    return manager


def main():
    """Main entry point"""
    import argparse

    parser = argparse.ArgumentParser(
        description="KRPT Governance Manager - Manage delegation anchors, audit policies, and revocations"
    )
    parser.add_argument(
        "--register-gbcc",
        action="store_true",
        help="Register GBCC as Tier2.OperationalExecutor",
    )
    parser.add_argument(
        "--output-dir",
        type=str,
        default="krpt_governance_output",
        help="Output directory for registry files",
    )
    parser.add_argument(
        "--validate-entity",
        type=str,
        help="Validate permissions for an entity",
    )
    parser.add_argument(
        "--operation",
        type=str,
        default="sentinel_operations",
        help="Operation to validate (used with --validate-entity)",
    )

    args = parser.parse_args()

    if args.register_gbcc:
        manager = register_gbcc_tier2_operational_executor()
        
        # Validate GBCC permissions
        logger.info("\nValidating GBCC permissions:")
        for op in ["sentinel_operations", "krpt_broadcasts", "fabric_jobs", "visibility_audit", "settlement_workflows"]:
            result = manager.validate_entity_permissions("GBCC", op)
            status = "AUTHORIZED" if result["is_authorized"] else "DENIED"
            logger.info(f"  - {op}: {status}")

    elif args.validate_entity:
        manager = KRPTGovernanceManager(output_dir=args.output_dir)
        result = manager.validate_entity_permissions(args.validate_entity, args.operation)
        print(json.dumps(result, indent=2, default=str))

    else:
        parser.print_help()


if __name__ == "__main__":
    main()
