"""KoreNet L.I.F.E. Bridge - KoreChain ? Ethereum sovereign value corridor.

This package implements the production KoreChain?Ethereum bridge ("L.I.F.E.
Bridge") on top of the existing KoreNet canon:

* Source-side locking via the Solidity ``EscrowVault`` corridor and the real
  ``korenet_infrastructure.bridges.lockmint_relayer.LockMintRelayer``.
* Destination mint/release via ``LockMintBridge`` (federation-signed).
* Five-layer L.I.F.E. append-only ledger (Rail / Core / GL / Nostro / Vault
  Mirror) with atomic debit+credit and compensating entries.
* Six-layer settlement pipeline (Account Validation ? Product Integration)
  with per-layer ``confirmCompletion`` gating and KoreChain anchoring.
* Bridge Oracle M-of-N proof model (LICK-HMAC internal attestation) with
  finality, drift and disagreement fail-closed checks.
* Hyperledger Fabric channel lifecycle events (settlement / oracle /
  notification / krpt).
* PNR preflight + LICK + JWT ingress gating.

Every path is real. Where live chain finality, federation keys, or RPC
endpoints are not configured, the bridge **fails closed** (rejects) - it never
simulates success.
"""

from .channels import set_fabric_channel_manager
from .models import (
    BridgeDirection,
    BridgeError,
    BridgeErrorCode,
    BridgeLane,
    BridgeQuote,
    BridgeReceipt,
    BridgeRequest,
    BridgeTransferRecord,
    BridgeTransferStatus,
    ChainTx,
    LedgerEntry,
    OracleAttestation,
    OracleProof,
    SettlementLayerResult,
)
from .orchestrator import LifeBridgeOrchestrator, get_orchestrator

__all__ = [
    "BridgeDirection",
    "BridgeLane",
    "BridgeRequest",
    "BridgeQuote",
    "BridgeReceipt",
    "BridgeError",
    "BridgeErrorCode",
    "LedgerEntry",
    "SettlementLayerResult",
    "OracleAttestation",
    "OracleProof",
    "ChainTx",
    "LifeBridgeOrchestrator",
    "get_orchestrator",
    "set_fabric_channel_manager",
]
