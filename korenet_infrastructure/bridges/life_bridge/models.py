# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""L.I.F.E. Bridge domain models - directions, lanes, requests, receipts, errors.

All monetary amounts are :class:`decimal.Decimal` to preserve exactness across
the five-layer ledger. No floats are used for value-bearing fields.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from decimal import Decimal
from enum import Enum
from typing import Any, Dict, List, Optional


class BridgeDirection(str, Enum):
    """Canonical bridge directions."""

    KORECHAIN_TO_ETHEREUM = "KORECHAIN_TO_ETHEREUM"
    ETHEREUM_TO_KORECHAIN = "ETHEREUM_TO_KORECHAIN"


class BridgeLane(str, Enum):
    """Execution lanes wired through one orchestration surface."""

    HTLC_ATOMIC_SWAP = "HTLC_ATOMIC_SWAP"
    LOCK_AND_MINT = "LOCK_AND_MINT"
    BURN_AND_MINT = "BURN_AND_MINT"
    VALE_EXCHANGE = "VALE_EXCHANGE"


class BridgeErrorCode(str, Enum):
    """Fail-closed reason codes. Every rejection carries one of these."""

    FAILGATED_PAYLOAD = "FAILGATED_PAYLOAD"
    PNR_NOT_ARMED = "PNR_NOT_ARMED"
    GOVERNANCE_DENIED = "GOVERNANCE_DENIED"
    CORRIDOR_DISABLED = "CORRIDOR_DISABLED"
    CORRIDOR_PAUSED = "CORRIDOR_PAUSED"
    AMOUNT_OVER_LIMIT = "AMOUNT_OVER_LIMIT"
    UNKNOWN_ASSET = "UNKNOWN_ASSET"
    ASSET_DISABLED = "ASSET_DISABLED"
    LANE_NOT_ALLOWED = "LANE_NOT_ALLOWED"
    LANE_UNRESOLVABLE = "LANE_UNRESOLVABLE"
    BURN_MINT_FORBIDDEN = "BURN_MINT_FORBIDDEN"
    ACCOUNT_VALIDATION_FAILED = "ACCOUNT_VALIDATION_FAILED"
    LEDGER_COMMIT_FAILED = "LEDGER_COMMIT_FAILED"
    LEDGER_IMBALANCE = "LEDGER_IMBALANCE"
    RECONCILE_DRIFT = "RECONCILE_DRIFT"
    ORACLE_QUORUM_SHORTFALL = "ORACLE_QUORUM_SHORTFALL"
    ORACLE_DISAGREEMENT = "ORACLE_DISAGREEMENT"
    ORACLE_BAD_SIGNATURE = "ORACLE_BAD_SIGNATURE"
    FINALITY_NOT_REACHED = "FINALITY_NOT_REACHED"
    CHAIN_REORG = "CHAIN_REORG"
    ESCROW_LOCK_FAILED = "ESCROW_LOCK_FAILED"
    CHAIN_EXECUTION_FAILED = "CHAIN_EXECUTION_FAILED"
    CHAIN_UNCONFIGURED = "CHAIN_UNCONFIGURED"
    ANCHOR_FAILED = "ANCHOR_FAILED"
    EVENT_PUBLISH_FAILED = "EVENT_PUBLISH_FAILED"
    LAYER_GATE_VIOLATION = "LAYER_GATE_VIOLATION"
    INVALID_REQUEST = "INVALID_REQUEST"
    EXCHANGE_ROUTE_FAILED = "EXCHANGE_ROUTE_FAILED"
    EXCHANGE_ORDER_REJECTED = "EXCHANGE_ORDER_REJECTED"
    EXCHANGE_INSUFFICIENT_LIQUIDITY = "EXCHANGE_INSUFFICIENT_LIQUIDITY"
    EXCHANGE_WITHDRAWAL_FAILED = "EXCHANGE_WITHDRAWAL_FAILED"
    EXCHANGE_WITHDRAWAL_TIMEOUT = "EXCHANGE_WITHDRAWAL_TIMEOUT"
    EXCHANGE_WITHDRAWAL_METHOD_UNAVAILABLE = "EXCHANGE_WITHDRAWAL_METHOD_UNAVAILABLE"
    ROLLBACK_AMBIGUOUS = "ROLLBACK_AMBIGUOUS"
    HALTED = "HALTED"


# Error categories map to the AGENTS.md Service Bus error-routing table.
_CATEGORY_BY_CODE = {
    BridgeErrorCode.PNR_NOT_ARMED: "infrastructure",
    BridgeErrorCode.GOVERNANCE_DENIED: "compliance",
    BridgeErrorCode.CORRIDOR_DISABLED: "settlement",
    BridgeErrorCode.CORRIDOR_PAUSED: "settlement",
    BridgeErrorCode.AMOUNT_OVER_LIMIT: "settlement",
    BridgeErrorCode.UNKNOWN_ASSET: "settlement",
    BridgeErrorCode.ASSET_DISABLED: "settlement",
    BridgeErrorCode.LANE_NOT_ALLOWED: "settlement",
    BridgeErrorCode.LANE_UNRESOLVABLE: "settlement",
    BridgeErrorCode.BURN_MINT_FORBIDDEN: "compliance",
    BridgeErrorCode.ACCOUNT_VALIDATION_FAILED: "settlement",
    BridgeErrorCode.LEDGER_COMMIT_FAILED: "settlement",
    BridgeErrorCode.LEDGER_IMBALANCE: "settlement",
    BridgeErrorCode.RECONCILE_DRIFT: "settlement",
    BridgeErrorCode.ORACLE_QUORUM_SHORTFALL: "settlement",
    BridgeErrorCode.ORACLE_DISAGREEMENT: "settlement",
    BridgeErrorCode.ORACLE_BAD_SIGNATURE: "settlement",
    BridgeErrorCode.FINALITY_NOT_REACHED: "settlement",
    BridgeErrorCode.CHAIN_REORG: "settlement",
    BridgeErrorCode.ESCROW_LOCK_FAILED: "vault",
    BridgeErrorCode.CHAIN_EXECUTION_FAILED: "settlement",
    BridgeErrorCode.CHAIN_UNCONFIGURED: "infrastructure",
    BridgeErrorCode.ANCHOR_FAILED: "infrastructure",
    BridgeErrorCode.EVENT_PUBLISH_FAILED: "infrastructure",
    BridgeErrorCode.LAYER_GATE_VIOLATION: "settlement",
    BridgeErrorCode.FAILGATED_PAYLOAD: "compliance",
    BridgeErrorCode.INVALID_REQUEST: "settlement",
    BridgeErrorCode.EXCHANGE_ROUTE_FAILED: "settlement",
    BridgeErrorCode.EXCHANGE_ORDER_REJECTED: "settlement",
    BridgeErrorCode.EXCHANGE_INSUFFICIENT_LIQUIDITY: "settlement",
    BridgeErrorCode.EXCHANGE_WITHDRAWAL_FAILED: "settlement",
    BridgeErrorCode.EXCHANGE_WITHDRAWAL_TIMEOUT: "settlement",
    BridgeErrorCode.EXCHANGE_WITHDRAWAL_METHOD_UNAVAILABLE: "settlement",
    BridgeErrorCode.ROLLBACK_AMBIGUOUS: "settlement",
    BridgeErrorCode.HALTED: "infrastructure",
}


class BridgeTransferStatus(str, Enum):
    """Explicit state machine for bridge transfers (durable, replay-safe)."""

    RECEIVED = "RECEIVED"
    AUTHENTICATED = "AUTHENTICATED"
    AUTHORIZED = "AUTHORIZED"
    QUOTED = "QUOTED"
    SOURCE_LOCK_PENDING = "SOURCE_LOCK_PENDING"
    SOURCE_LOCKED = "SOURCE_LOCKED"
    EXCHANGE_ROUTE_QUOTED = "EXCHANGE_ROUTE_QUOTED"
    EXCHANGE_EXECUTION_STARTED = "EXCHANGE_EXECUTION_STARTED"
    EXCHANGE_ORDER_SUBMITTED = "EXCHANGE_ORDER_SUBMITTED"
    EXCHANGE_ORDER_FILLED = "EXCHANGE_ORDER_FILLED"
    EXCHANGE_WITHDRAWAL_SUBMITTED = "EXCHANGE_WITHDRAWAL_SUBMITTED"
    EXCHANGE_WITHDRAWAL_CONFIRMED = "EXCHANGE_WITHDRAWAL_CONFIRMED"
    BRIDGE_EXECUTION_PENDING = "BRIDGE_EXECUTION_PENDING"
    DESTINATION_SUBMITTED = "DESTINATION_SUBMITTED"
    DESTINATION_CONFIRMED = "DESTINATION_CONFIRMED"
    DESTINATION_FINALITY_CONFIRMED = "DESTINATION_FINALITY_CONFIRMED"
    PROOF_PENDING = "PROOF_PENDING"
    PROOF_VERIFIED = "PROOF_VERIFIED"
    SETTLEMENT_PENDING = "SETTLEMENT_PENDING"
    LIFE_POSTED = "LIFE_POSTED"
    RECONCILED = "RECONCILED"
    ANCHORED = "ANCHORED"
    RELEASED = "RELEASED"
    COMPLETED = "COMPLETED"
    ROLLBACK_PENDING = "ROLLBACK_PENDING"
    ROLLED_BACK = "ROLLED_BACK"
    FAILED = "FAILED"
    HALTED = "HALTED"


class BridgeError(Exception):
    """Fail-closed bridge error. Maps to a structured HTTP/error-bus response."""

    def __init__(
        self,
        code: BridgeErrorCode,
        message: str,
        *,
        http_status: int = 422,
        context: Optional[Dict[str, Any]] = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.http_status = http_status
        self.context = context or {}

    @property
    def category(self) -> str:
        return _CATEGORY_BY_CODE.get(self.code, "infrastructure")

    def to_dict(self) -> Dict[str, Any]:
        return {
            "code": self.code.value,
            "message": self.message,
            "category": self.category,
            "context": self.context,
        }


def _new_transfer_id() -> str:
    from korenet_infrastructure.uetr import new_uetr

    return new_uetr()


@dataclass
class BridgeRequest:
    """A bridge transfer request as accepted at ingress."""

    direction: BridgeDirection
    asset_symbol: str
    amount: Decimal
    from_address: str
    to_address: str
    corridor: str
    kore_id: str = ""
    transfer_id: str = field(default_factory=_new_transfer_id)
    correlation_id: str = ""
    causation_id: str = ""
    requested_lane: Optional[BridgeLane] = None
    source_vault_id: str = ""
    execution_lane: Optional[BridgeLane] = None
    target_asset: str = "ETH"
    destination_network: str = "ethereum"
    requestor_id: str = ""
    policy_envelope_id: str = ""
    metadata: Dict[str, Any] = field(default_factory=dict)
    # ISO 20022 settlement parties — distinct endpoints from the on-chain
    # wallet addresses above. A DLT wallet is transport, not identity: it does
    # not replace the Creditor, Creditor Account, or Ultimate Creditor. These
    # fields are optional but, once supplied, travel with the durable transfer
    # record unchanged so reconciliation and ISO20022 reporting map parties
    # independently of chain addresses.
    creditor_name: str = ""
    creditor_account: str = ""
    creditor_bic: str = ""
    ultimate_creditor: str = ""

    def __post_init__(self) -> None:
        if not isinstance(self.amount, Decimal):
            self.amount = Decimal(str(self.amount))
        if not self.correlation_id:
            self.correlation_id = self.transfer_id
        if not self.causation_id:
            self.causation_id = self.correlation_id
        if not self.kore_id:
            self.kore_id = f"KORE-{uuid.uuid4().hex[:12].upper()}"

    @classmethod
    def from_payload(cls, payload: Dict[str, Any]) -> "BridgeRequest":
        try:
            direction = BridgeDirection(str(payload["direction"]).upper())
        except (KeyError, ValueError) as exc:
            raise BridgeError(
                BridgeErrorCode.INVALID_REQUEST,
                f"Invalid or missing 'direction': {payload.get('direction')!r}",
            ) from exc
        requested_lane = payload.get("lane")
        lane_enum: Optional[BridgeLane] = None
        if requested_lane:
            try:
                lane_enum = BridgeLane(str(requested_lane).upper())
            except ValueError as exc:
                raise BridgeError(
                    BridgeErrorCode.INVALID_REQUEST,
                    f"Invalid 'lane': {requested_lane!r}",
                ) from exc
        for required in ("asset", "amount", "fromAddress", "toAddress", "corridor"):
            if not payload.get(required):
                raise BridgeError(
                    BridgeErrorCode.INVALID_REQUEST,
                    f"Missing required field '{required}'.",
                )
        try:
            amount = Decimal(str(payload["amount"]))
        except Exception as exc:  # noqa: BLE001
            raise BridgeError(
                BridgeErrorCode.INVALID_REQUEST,
                f"Invalid 'amount': {payload.get('amount')!r}",
            ) from exc
        if amount <= 0:
            raise BridgeError(
                BridgeErrorCode.INVALID_REQUEST, "Amount must be positive."
            )
        return cls(
            direction=direction,
            asset_symbol=str(payload["asset"]).upper(),
            amount=amount,
            from_address=str(payload["fromAddress"]),
            to_address=str(payload["toAddress"]),
            corridor=str(payload["corridor"]),
            kore_id=str(payload.get("koreId", "")),
            transfer_id=str(payload.get("transferId") or _new_transfer_id()),
            correlation_id=str(payload.get("correlationId", "")),
            causation_id=str(payload.get("causationId", "")),
            requested_lane=lane_enum,
            source_vault_id=str(payload.get("sourceVaultId", "")),
            target_asset=str(payload.get("targetAsset", "ETH")).upper(),
            destination_network=str(payload.get("destinationNetwork", "ethereum")),
            requestor_id=str(payload.get("requestorId", "")),
            policy_envelope_id=str(payload.get("policyEnvelopeId", "")),
            metadata=dict(payload.get("metadata") or {}),
            creditor_name=str(payload.get("creditorName", "")),
            creditor_account=str(payload.get("creditorAccount", "")),
            creditor_bic=str(payload.get("creditorBic", "")),
            ultimate_creditor=str(payload.get("ultimateCreditor", "")),
        )


@dataclass
class BridgeTransferRecord:
    """Durable bridge transfer state for replay/recovery."""

    bridge_transfer_id: str
    correlation_id: str
    causation_id: str
    source_chain: str
    destination_chain: str
    asset_id: str
    asset_type: str
    execution_lane: str
    amount: Decimal
    sender: str
    recipient: str
    settlement_status: BridgeTransferStatus
    source_vault_id: str = ""
    source_lock_id: str = ""
    source_escrow_id: str = ""
    destination_contract_or_wallet: str = ""
    creditor_name: str = ""
    creditor_account: str = ""
    creditor_bic: str = ""
    ultimate_creditor: str = ""
    source_tx_hash: str = ""
    destination_tx_hash: str = ""
    bridge_proof_id: str = ""
    bridge_proof_hash: str = ""
    reconciliation_proof_hash: str = ""
    korechain_anchor_hash: str = ""
    ledger_block_ref: str = ""
    drift_score: int = 0
    oracle_status: str = ""
    finality_status: str = ""
    rollback_status: str = ""
    failure_code: str = ""
    failure_reason: str = ""
    exchange_venue: str = ""
    exchange_account_or_vault: str = ""
    exchange_order_id: str = ""
    exchange_order_status: str = ""
    exchange_withdrawal_ref: str = ""
    exchange_withdrawal_method: str = ""
    quoted_rate: Decimal = Decimal("0")
    executed_rate: Decimal = Decimal("0")
    exchange_fees: Decimal = Decimal("0")
    bridge_fees: Decimal = Decimal("0")
    timestamps: Dict[str, str] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "bridgeTransferId": self.bridge_transfer_id,
            "correlationId": self.correlation_id,
            "causationId": self.causation_id,
            "sourceChain": self.source_chain,
            "destinationChain": self.destination_chain,
            "assetId": self.asset_id,
            "assetType": self.asset_type,
            "executionLane": self.execution_lane,
            "amount": str(self.amount),
            "sender": self.sender,
            "recipient": self.recipient,
            "settlementStatus": self.settlement_status.value,
            "sourceVaultId": self.source_vault_id,
            "sourceLockId": self.source_lock_id,
            "sourceEscrowId": self.source_escrow_id,
            "destinationContractOrWallet": self.destination_contract_or_wallet,
            "creditor": {
                "name": self.creditor_name,
                "account": self.creditor_account,
                "bic": self.creditor_bic,
                "ultimateCreditor": self.ultimate_creditor,
            },
            "sourceTxHash": self.source_tx_hash,
            "destinationTxHash": self.destination_tx_hash,
            "bridgeProofId": self.bridge_proof_id,
            "bridgeProofHash": self.bridge_proof_hash,
            "reconciliationProofHash": self.reconciliation_proof_hash,
            "koreChainAnchorHash": self.korechain_anchor_hash,
            "ledgerBlockRef": self.ledger_block_ref,
            "driftScore": self.drift_score,
            "oracleStatus": self.oracle_status,
            "finalityStatus": self.finality_status,
            "rollbackStatus": self.rollback_status,
            "failureCode": self.failure_code,
            "failureReason": self.failure_reason,
            "exchangeVenue": self.exchange_venue,
            "exchangeAccountOrVault": self.exchange_account_or_vault,
            "exchangeOrderId": self.exchange_order_id,
            "exchangeOrderStatus": self.exchange_order_status,
            "exchangeWithdrawalRef": self.exchange_withdrawal_ref,
            "exchangeWithdrawalMethod": self.exchange_withdrawal_method,
            "quotedRate": str(self.quoted_rate),
            "executedRate": str(self.executed_rate),
            "exchangeFees": str(self.exchange_fees),
            "bridgeFees": str(self.bridge_fees),
            "timestamps": dict(self.timestamps),
        }


@dataclass
class BridgeQuote:
    transfer_id: str
    direction: BridgeDirection
    lane: BridgeLane
    asset_symbol: str
    amount: Decimal
    fee: Decimal
    net_amount: Decimal
    source_chain_id: int
    dest_chain_id: int
    min_finality_confirmations: int
    signer_quorum: int
    signer_set_size: int
    drift_threshold_bps: int

    def to_dict(self) -> Dict[str, Any]:
        return {
            "transferId": self.transfer_id,
            "direction": self.direction.value,
            "lane": self.lane.value,
            "asset": self.asset_symbol,
            "amount": str(self.amount),
            "fee": str(self.fee),
            "netAmount": str(self.net_amount),
            "sourceChainId": self.source_chain_id,
            "destChainId": self.dest_chain_id,
            "minFinalityConfirmations": self.min_finality_confirmations,
            "signerQuorum": self.signer_quorum,
            "signerSetSize": self.signer_set_size,
            "driftThresholdBps": self.drift_threshold_bps,
        }


@dataclass
class LedgerEntry:
    """A single append-only L.I.F.E. ledger entry (one side of a pair)."""

    layer: str
    entry_id: str
    transfer_id: str
    account: str
    direction: str  # "DEBIT" | "CREDIT"
    amount: Decimal
    currency: str
    sequence: int
    previous_hash: Optional[str]
    entry_hash: str
    timestamp: str
    compensating: bool = False

    def to_dict(self) -> Dict[str, Any]:
        return {
            "layer": self.layer,
            "entryId": self.entry_id,
            "transferId": self.transfer_id,
            "account": self.account,
            "direction": self.direction,
            "amount": str(self.amount),
            "currency": self.currency,
            "sequence": self.sequence,
            "previousHash": self.previous_hash,
            "entryHash": self.entry_hash,
            "timestamp": self.timestamp,
            "compensating": self.compensating,
        }


@dataclass
class SettlementLayerResult:
    layer_no: int
    name: str
    status: str  # "CONFIRMED" | "FAILED"
    confirm_completion: bool
    anchor_ref: Optional[str]
    detail: Dict[str, Any] = field(default_factory=dict)
    timestamp: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "layer": self.layer_no,
            "name": self.name,
            "status": self.status,
            "confirmCompletion": self.confirm_completion,
            "anchorRef": self.anchor_ref,
            "detail": self.detail,
            "timestamp": self.timestamp,
        }


@dataclass
class OracleAttestation:
    signer_id: str
    value_hash: str
    timestamp: str
    signature: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "signerId": self.signer_id,
            "valueHash": self.value_hash,
            "timestamp": self.timestamp,
            "signature": self.signature,
        }


@dataclass
class OracleProof:
    quorum_met: bool
    quorum_required: int
    quorum_size: int
    agreed_value_hash: str
    attestations: List[OracleAttestation]
    dissent: List[str] = field(default_factory=list)
    finality_confirmations: int = 0
    drift_bps: int = 0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "quorumMet": self.quorum_met,
            "quorumRequired": self.quorum_required,
            "quorumSize": self.quorum_size,
            "agreedValueHash": self.agreed_value_hash,
            "attestations": [a.to_dict() for a in self.attestations],
            "dissent": self.dissent,
            "finalityConfirmations": self.finality_confirmations,
            "driftBps": self.drift_bps,
        }


@dataclass
class ChainTx:
    """A real on-chain transaction reference produced by a ChainExecutor."""

    action: str  # "lock" | "mint" | "release" | "burn"
    chain_id: int
    tx_hash: str
    block_number: int
    confirmations: int
    evidence: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "action": self.action,
            "chainId": self.chain_id,
            "txHash": self.tx_hash,
            "blockNumber": self.block_number,
            "confirmations": self.confirmations,
            "evidence": self.evidence,
        }


@dataclass
class BridgeReceipt:
    transfer_id: str
    correlation_id: str
    kore_id: str
    status: str  # "SETTLED" | "REJECTED"
    direction: BridgeDirection
    lane: BridgeLane
    asset_symbol: str
    amount: Decimal
    ledger_root: str
    layer_results: List[SettlementLayerResult]
    oracle_proof: Optional[OracleProof]
    chain_txs: List[ChainTx]
    anchor_refs: List[str]
    event_ids: List[str]
    created_at: str
    fail_closed_reason: Optional[Dict[str, Any]] = None
    transfer_record: Optional[BridgeTransferRecord] = None
    exchange_evidence: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "transferId": self.transfer_id,
            "correlationId": self.correlation_id,
            "koreId": self.kore_id,
            "status": self.status,
            "direction": self.direction.value,
            "lane": self.lane.value,
            "asset": self.asset_symbol,
            "amount": str(self.amount),
            "ledgerRoot": self.ledger_root,
            "layers": [r.to_dict() for r in self.layer_results],
            "oracleProof": self.oracle_proof.to_dict() if self.oracle_proof else None,
            "chainTxs": [t.to_dict() for t in self.chain_txs],
            "anchorRefs": self.anchor_refs,
            "eventIds": self.event_ids,
            "createdAt": self.created_at,
            "failClosedReason": self.fail_closed_reason,
            "transferRecord": (
                self.transfer_record.to_dict() if self.transfer_record else None
            ),
            "exchangeEvidence": self.exchange_evidence,
        }
