"""Domain model for the KoreNet Treasury Token Control Plane.

Implements handoff KORENET-DLT-VAULT-KCM-DEPLOYMENT-001:
  - Royal Vault USDT release workflow ROYAL-VAULT-USDT-RELEASE-V1 (fail-closed)
  - M1-M4 monetary classification rules (no value creation, ledger-authoritative)
  - EventBus/Teams error routing categories

Pure standard library. Every rule here fails closed: an unknown state, an
unrecognised transition, an unlisted token contract or network, or a missing
required field is a rejection, never a default-allow.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from enum import Enum
from typing import Any, Dict, List, Mapping, Optional, Sequence

__all__ = [
    "WorkflowState",
    "ReleaseRequest",
    "ValidationIssue",
    "ALLOWED_TRANSITIONS",
    "REQUIRED_REQUEST_FIELDS",
    "USDT_CONTRACTS",
    "SUPPORTED_NETWORKS",
    "ENCUMBRANCE_CONTROLS",
    "BENEFICIARY_CONTROLS",
    "COMPLIANCE_CONTROLS",
    "APPROVAL_TYPES",
    "ERROR_CATEGORIES",
    "ERROR_TOPIC_BY_CATEGORY",
    "TEAMS_CHANNEL_BY_CATEGORY",
    "MONEY_CLASSIFICATIONS",
    "PROCEDURE_ID",
    "parse_amount",
    "utcnow",
    "new_id",
]

PROCEDURE_ID = "ROYAL-VAULT-USDT-RELEASE-V1"
ASSET = "USDT"


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def new_id(prefix: str) -> str:
    import uuid

    return f"{prefix}_{uuid.uuid4().hex}"


# ---------------------------------------------------------------------------
# Workflow states (spec: workflow_states)
# ---------------------------------------------------------------------------


class WorkflowState(str, Enum):
    REQUESTED = "REQUESTED"
    VALIDATING = "VALIDATING"
    COMPLIANCE_REVIEW = "COMPLIANCE_REVIEW"
    AWAITING_APPROVAL = "AWAITING_APPROVAL"
    AUTHORIZED = "AUTHORIZED"
    RESERVED = "RESERVED"
    SIGNING = "SIGNING"
    BROADCAST = "BROADCAST"
    CONFIRMING = "CONFIRMING"
    RECONCILING = "RECONCILING"
    RELEASED = "RELEASED"
    REJECTED = "REJECTED"
    FAILED = "FAILED"
    FROZEN = "FROZEN"


TERMINAL_STATES = frozenset(
    {WorkflowState.RELEASED, WorkflowState.REJECTED, WorkflowState.FAILED}
)
# FROZEN is recoverable only via explicit operator action, never auto-advance.
RECOVERABLE_STATES = frozenset({WorkflowState.FROZEN})

ALLOWED_TRANSITIONS: Dict[WorkflowState, frozenset] = {
    WorkflowState.REQUESTED: frozenset(
        {WorkflowState.VALIDATING, WorkflowState.REJECTED, WorkflowState.FROZEN}
    ),
    WorkflowState.VALIDATING: frozenset(
        {
            WorkflowState.COMPLIANCE_REVIEW,
            WorkflowState.REJECTED,
            WorkflowState.FROZEN,
            WorkflowState.FAILED,
        }
    ),
    WorkflowState.COMPLIANCE_REVIEW: frozenset(
        {
            WorkflowState.AWAITING_APPROVAL,
            WorkflowState.REJECTED,
            WorkflowState.FROZEN,
            WorkflowState.FAILED,
        }
    ),
    WorkflowState.AWAITING_APPROVAL: frozenset(
        {WorkflowState.AUTHORIZED, WorkflowState.REJECTED, WorkflowState.FROZEN}
    ),
    WorkflowState.AUTHORIZED: frozenset(
        {
            WorkflowState.RESERVED,
            WorkflowState.REJECTED,
            WorkflowState.FROZEN,
            WorkflowState.FAILED,
        }
    ),
    WorkflowState.RESERVED: frozenset(
        {
            WorkflowState.SIGNING,
            WorkflowState.REJECTED,
            WorkflowState.FROZEN,
            WorkflowState.FAILED,
        }
    ),
    WorkflowState.SIGNING: frozenset(
        {
            WorkflowState.BROADCAST,
            WorkflowState.FAILED,
            WorkflowState.FROZEN,
            WorkflowState.RELEASED,
        }
    ),
    # SIGNING -> RELEASED covers the fail-closed path where the vault adapter
    # reports the transfer already settled on-chain (idempotent replay).
    WorkflowState.BROADCAST: frozenset(
        {WorkflowState.CONFIRMING, WorkflowState.FAILED, WorkflowState.FROZEN}
    ),
    WorkflowState.CONFIRMING: frozenset(
        {
            WorkflowState.RECONCILING,
            WorkflowState.FAILED,
            WorkflowState.FROZEN,
            WorkflowState.RELEASED,
        }
    ),
    WorkflowState.RECONCILING: frozenset(
        {WorkflowState.RELEASED, WorkflowState.FROZEN, WorkflowState.FAILED}
    ),
    WorkflowState.RELEASED: frozenset(),
    WorkflowState.REJECTED: frozenset(),
    WorkflowState.FAILED: frozenset({WorkflowState.FROZEN}),
    WorkflowState.FROZEN: frozenset({WorkflowState.REJECTED}),
}


# ---------------------------------------------------------------------------
# Release request contract (spec: required_request_fields)
# ---------------------------------------------------------------------------

REQUIRED_REQUEST_FIELDS: Sequence[str] = (
    "request_id",
    "correlation_id",
    "source_vault",
    "source_wallet",
    "asset",
    "token_contract",
    "blockchain_network",
    "transfer_amount",
    "destination_wallet",
    "beneficiary_id",
    "legal_entity_id",
    "transaction_purpose",
    "requested_by",
    "requested_at",
)


@dataclass
class ValidationIssue:
    code: str
    message: str
    field: Optional[str] = None

    def as_dict(self) -> Dict[str, Any]:
        return {"code": self.code, "message": self.message, "field": self.field}


@dataclass
class ReleaseRequest:
    request_id: str
    correlation_id: str
    source_vault: str
    source_wallet: str
    asset: str
    token_contract: str
    blockchain_network: str
    transfer_amount: Decimal
    destination_wallet: str
    beneficiary_id: str
    legal_entity_id: str
    transaction_purpose: str
    requested_by: str
    requested_at: str
    idempotency_key: str = ""
    estimated_network_fee: Decimal = Decimal("0")
    state: WorkflowState = WorkflowState.REQUESTED
    state_history: List[Dict[str, Any]] = field(default_factory=list)
    approvals: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    tx_hash: Optional[str] = None
    broadcast_record: Optional[Dict[str, Any]] = None
    reconciliation_result: Optional[Dict[str, Any]] = None
    failure_reason: Optional[str] = None
    created_at: str = ""
    updated_at: str = ""

    def as_dict(self) -> Dict[str, Any]:
        return {
            "request_id": self.request_id,
            "correlation_id": self.correlation_id,
            "source_vault": self.source_vault,
            "source_wallet": self.source_wallet,
            "asset": self.asset,
            "token_contract": self.token_contract,
            "blockchain_network": self.blockchain_network,
            "transfer_amount": str(self.transfer_amount),
            "destination_wallet": self.destination_wallet,
            "beneficiary_id": self.beneficiary_id,
            "legal_entity_id": self.legal_entity_id,
            "transaction_purpose": self.transaction_purpose,
            "requested_by": self.requested_by,
            "requested_at": self.requested_at,
            "idempotency_key": self.idempotency_key,
            "estimated_network_fee": str(self.estimated_network_fee),
            "state": self.state.value,
            "state_history": self.state_history,
            "approvals": self.approvals,
            "tx_hash": self.tx_hash,
            "broadcast_record": self.broadcast_record,
            "reconciliation_result": self.reconciliation_result,
            "failure_reason": self.failure_reason,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }


# ---------------------------------------------------------------------------
# Asset / network allowlists (spec: asset_verification)
# ---------------------------------------------------------------------------

# Official USDT token contracts per supported network. Anything else is a
# lookalike contract and must be rejected before signing.
_USDT_CONTRACT_ENV = os.getenv("USDT_TOKEN_CONTRACTS_JSON", "").strip()


def _default_usdt_contracts() -> Dict[str, str]:
    return {
        "ethereum": "0xdAC17F958D2ee523a2206206994597C13D831ec7",
        "tron": "TR7NHqjeKQxGTCi8q8ZY4pL8otSzgjLj6t",
        "bsc": "0x55d398326f99059fF775485246999027B3197955",
        "polygon": "0xc2132D05D31c914a87C6611C10748AEb04B58e8F",
        "arbitrum": "0xFd086bC7CD5C481DCC9C85ebE478A1C0b69FCbb9",
        "avalanche": "0x9702230A8Ea53601f5cD2dc00fDBc13d4dF4A8c7",
        "optimism": "0x94b008aA00579c1307B0EF2c499aD98a8ce58e58",
        "solana": "Es9vMFrzaCERmJfrF4H2FYD4KCoNkY11McCe8BenwNYB",
    }


def usdt_contracts() -> Dict[str, str]:
    """Network -> official USDT contract. Env override merges on top."""
    contracts = _default_usdt_contracts()
    if _USDT_CONTRACT_ENV:
        import json

        try:
            overrides = json.loads(_USDT_CONTRACT_ENV)
            if isinstance(overrides, dict):
                contracts.update({str(k).lower(): str(v) for k, v in overrides.items()})
        except Exception:
            # A malformed allowlist must not silently widen the contract set.
            # Keep defaults; the release path will reject unknown networks anyway.
            pass
    return contracts


USDT_CONTRACTS: Dict[str, str] = usdt_contracts()
SUPPORTED_NETWORKS: frozenset = frozenset(USDT_CONTRACTS.keys())

# Destination wallet format per network (fail-closed shape checks; the
# authoritative allowlist check happens against beneficiary records).
_WALLET_PATTERNS: Dict[str, re.Pattern] = {
    "ethereum": re.compile(r"^0x[0-9a-fA-F]{40}$"),
    "bsc": re.compile(r"^0x[0-9a-fA-F]{40}$"),
    "polygon": re.compile(r"^0x[0-9a-fA-F]{40}$"),
    "arbitrum": re.compile(r"^0x[0-9a-fA-F]{40}$"),
    "avalanche": re.compile(r"^0x[0-9a-fA-F]{40}$"),
    "optimism": re.compile(r"^0x[0-9a-fA-F]{40}$"),
    "tron": re.compile(r"^T[1-9A-HJ-NP-Za-km-z]{33}$"),
    "solana": re.compile(r"^[1-9A-HJ-NP-Za-km-z]{32,44}$"),
}


def wallet_format_valid(network: str, wallet: str) -> bool:
    pattern = _WALLET_PATTERNS.get(network.lower())
    return bool(pattern and wallet and pattern.match(wallet))


# ---------------------------------------------------------------------------
# Control vocabularies (spec: pre_release_controls)
# ---------------------------------------------------------------------------

ENCUMBRANCE_CONTROLS: Sequence[str] = (
    "NOT_PLEDGED",
    "NOT_COLLATERALIZED",
    "NOT_ESCROWED",
    "NOT_FROZEN",
    "NOT_RESERVED",
    "NO_LEGAL_HOLD",
)

BENEFICIARY_CONTROLS: Sequence[str] = (
    "BENEFICIARY_VERIFIED",
    "DESTINATION_WALLET_OWNERSHIP_VERIFIED",
    "DESTINATION_WALLET_ALLOWLISTED",
    "DESTINATION_NETWORK_COMPATIBLE",
    "TRANSACTION_PURPOSE_APPROVED",
)

COMPLIANCE_CONTROLS: Sequence[str] = (
    "KYC_OR_KYB_PASSED",
    "AML_SCREENING_PASSED",
    "SANCTIONS_SCREENING_PASSED",
    "TRANSACTION_MONITORING_PASSED",
    "SOURCE_OF_FUNDS_CONFIRMED",
    "NO_COMPLIANCE_HOLD",
)

APPROVAL_TYPES: Sequence[str] = (
    "TREASURY_APPROVED",
    "COMPLIANCE_APPROVED",
    "VAULT_SIGNING_APPROVED",
)

# ---------------------------------------------------------------------------
# Error routing (spec: eventbus_and_teams_routing)
# ---------------------------------------------------------------------------

ERROR_CATEGORIES: Sequence[str] = (
    "PAYMENT",
    "SETTLEMENT",
    "COMPLIANCE",
    "INFRASTRUCTURE",
    "VAULT",
)

ERROR_TOPIC_BY_CATEGORY: Dict[str, str] = {
    "PAYMENT": "korenet-payment-errors",
    "SETTLEMENT": "korenet-settlement-errors",
    "COMPLIANCE": "korenet-compliance-errors",
    "INFRASTRUCTURE": "korenet-infrastructure-errors",
    "VAULT": "korenet-vault-errors",
}

TEAMS_CHANNEL_BY_CATEGORY: Dict[str, str] = {
    "PAYMENT": "Payment Errors",
    "SETTLEMENT": "Settlement Errors",
    "COMPLIANCE": "Compliance Errors",
    "INFRASTRUCTURE": "Infrastructure Errors",
    "VAULT": "Vault Errors",
}

REQUIRED_EVENT_FIELDS: Sequence[str] = (
    "event_id",
    "event_type",
    "severity",
    "application",
    "environment",
    "request_id",
    "correlation_id",
    "occurred_at",
    "error_code",
    "error_message",
    "workflow_state",
    "asset",
    "network",
    "amount",
    "source_reference",
    "destination_reference",
    "retryable",
    "owner",
)

# Maps a workflow failure point to its error category.
FAILURE_CATEGORY: Dict[str, str] = {
    "balance": "VAULT",
    "asset": "VAULT",
    "encumbrance": "VAULT",
    "beneficiary": "COMPLIANCE",
    "compliance": "COMPLIANCE",
    "approval": "COMPLIANCE",
    "signing": "VAULT",
    "broadcast": "PAYMENT",
    "finality": "SETTLEMENT",
    "reconciliation": "SETTLEMENT",
    "ledger": "SETTLEMENT",
    "infrastructure": "INFRASTRUCTURE",
}

# ---------------------------------------------------------------------------
# M1-M4 monetary classifications (spec: m1_to_m4_alignment)
# ---------------------------------------------------------------------------

MONEY_CLASSIFICATIONS: Sequence[str] = ("M1", "M2", "M3", "M4")

CLASSIFICATION_POLICY: Dict[str, Dict[str, Any]] = {
    "M1": {
        "description": "Verified transactional cash and eligible demand-deposit balances",
        "source": "AUTHORITATIVE_TRANSACTIONAL_CASH_AND_DEPOSIT_LEDGER",
        "tokenizable": True,
        "tokenization_condition": "Only under an approved tokenized-deposit product",
        "mint_rule": "MINTED_M1_VALUE <= VERIFIED_ELIGIBLE_M1_BACKING",
    },
    "M2": {
        "description": "M1 plus eligible savings-type components under the adopted jurisdictional definition",
        "source": "AUTHORITATIVE_M1_AND_ELIGIBLE_SAVINGS_LEDGERS",
        "tokenizable": "POLICY_DEPENDENT",
        "mint_rule": "NO_MINT_UNTIL_PRODUCT_AND_LIQUIDITY_RULES_ARE_APPROVED",
    },
    "M3": {
        "description": "M2 plus defined broader-money components",
        "source": "AUTHORITATIVE_M2_AND_APPROVED_BROAD_MONEY_LEDGERS",
        "tokenizable": "POLICY_DEPENDENT",
        "mint_rule": "NO_MINT_UNTIL_COMPONENTS_AND_REDEMPTION_TERMS_ARE_APPROVED",
    },
    "M4": {
        "description": "Broader liquidity measure according to the selected jurisdiction and KoreNet policy",
        "source": "NOT_CONFIGURED",
        "tokenizable": False,
        "mint_rule": "PROHIBITED_UNTIL_DEFINITION_SOURCE_AND_GOVERNANCE_ARE_APPROVED",
    },
}

REQUIRED_DISPLAY_FIELDS: Sequence[str] = (
    "classification",
    "currency",
    "authoritative_underlying_balance",
    "eligible_backing",
    "encumbered_balance",
    "reserved_balance",
    "available_balance",
    "tokenized_amount",
    "redeemed_amount",
    "backing_ratio",
    "reconciliation_variance",
    "last_reconciled_at",
    "reconciliation_status",
)

CROSS_SYSTEM_RULES: Sequence[str] = (
    "KCM1_BALANCE_EQUALS_AUTHORITATIVE_LEDGER",
    "KCM2_BALANCE_EQUALS_AUTHORITATIVE_LEDGER",
    "KCM2_DOES_NOT_CREATE_OR_OVERRIDE_VALUE",
    "TOKEN_SUPPLY_DOES_NOT_EXCEED_ELIGIBLE_BACKING",
    "BURNED_TOKENS_ARE_NOT_SPENDABLE",
    "RELEASED_CASH_DOES_NOT_EXCEED_COMPLETED_REDEMPTION_VALUE",
)


def parse_amount(value: Any, field_name: str = "amount") -> Decimal:
    """Strict decimal parse — rejects bools, NaN, negatives handled by caller."""
    if isinstance(value, bool):
        raise ValueError(f"{field_name} must be a decimal string or number")
    try:
        amount = Decimal(str(value))
    except (InvalidOperation, ValueError) as exc:
        raise ValueError(f"{field_name} is not a valid decimal: {value!r}") from exc
    if amount.is_nan() or amount.is_infinite():
        raise ValueError(f"{field_name} must be finite")
    return amount
