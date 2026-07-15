"""Sovereign Crypto & Settlement Core — Phase-1 (P0) foundational primitives.

This package provides the shared, fail-closed foundation that the broader
Top-50 blockchain/monetary roadmap depends on:

  * envelope        (#46) canonical operation envelope / idempotency / proof
                          references / status enum / signature envelope
  * crypto_agility  (#34) crypto-agile signing-provider abstraction (real HMAC
                          provider; HSM/PQC slots fail closed until wired)
  * hybrid_signature(#35) dual classical + post-quantum verification
  * finality        (#39) finality thresholds per rail/asset/corridor
  * custody_policy  (#16) machine-readable, fail-closed custody policy engine

All modules are pure-stdlib and offline-testable, matching the treasury_clearing
convention (integer minor units, UETR via the single choke-point, no floats for
money, no mocks in production paths).
"""

from __future__ import annotations

from .address_registry import (
    AddressRecord,
    AddressRegistryError,
    CrossDomainAddressRegistry,
    TrustLevel,
)
from .amm_adapter import (
    AmmAdapter,
    AmmAdapterError,
    AmmPool,
    AmmQuote,
    CommandLogEntry,
    SwapReceipt,
)
from .bridge_framework import (
    BridgeError,
    BridgeLane,
    LaneStatus,
    TrustMinimizedBridge,
)
from .btc_utxo import (
    CoinSelectionResult,
    SpendIntent,
    SpendTracker,
    Utxo,
    UtxoError,
    UtxoSelector,
)
from .chain_abstraction import (
    ChainAbstractionError,
    ChainResolver,
    ChainRoute,
)
from .compensating_settlement import CompensatingEntry as ForwardCompensatingEntry
from .compensating_settlement import (
    CompensatingSettlementError,
    CompensationEngine,
    CompensationResult,
    Direction,
    SettlementEntry,
)
from .compliance_proof import (
    BundleVerdict,
    ComplianceProof,
    ComplianceProofBundle,
    ComplianceProofError,
    ProofKind,
)
from .covenant_policy import (
    CovenantDecision,
    CovenantError,
    CovenantPolicy,
    CovenantTemplate,
    SpendProposal,
)
from .cross_chain_message import (
    CrossChainError,
    CrossChainMessage,
    CrossChainMessageBus,
    MessageStatus,
)
from .crypto_agility import (
    AlgorithmClass,
    CryptoAgilityRegistry,
    DelegatedSigningProvider,
    Ed25519Provider,
    HmacSha256Provider,
    SigningProvider,
    UnwiredProvider,
)
from .hsm_backend import (
    AzureKeyVaultSigningBackend,
    wire_azure_kv_signing,
)
from .custody_policy import (
    AssetClass,
    CustodyDecision,
    CustodyDecisionType,
    CustodyPolicyEngine,
    CustodyPolicyRule,
    MovementKind,
)
from .da_adapter import (
    DaCommitment,
    DaError,
    DaStatus,
    DataAvailabilityAdapter,
    FinalizationResult,
    RollupBatch,
    RollupKind,
)
from .drift import (
    CompensatingEntry,
    DriftBand,
    DriftGate,
    DriftGateVerdict,
    DriftProofEngine,
    DriftProofError,
    DriftReport,
    DriftThresholds,
    LayerPairDiff,
    LayerSnapshot,
)
from .drift_response import DriftBand as DriftResponseBand
from .drift_response import (
    DriftDecision,
    DriftPolicy,
    DriftResponseEngine,
    DriftResponseError,
    ResponseAction,
    default_drift_policy,
)
from .dvp_pvp import (
    AtomicSettlement,
    AtomicSettlementEngine,
    AtomicSettlementError,
    SettlementLeg,
    SettlementType,
)
from .envelope import (
    OperationEnvelope,
    OperationStatus,
    ProofReference,
    ProofType,
    SignatureEnvelope,
)
from .errors import (
    CustodyPolicyError,
    EnvelopeValidationError,
    FinalityError,
    ProviderNotWiredError,
    SignatureVerificationError,
    SovereignCoreError,
)
from .escrow_dsl import (
    ApprovalQuorum,
    DeadlineBefore,
    EscrowContract,
    EscrowError,
    HashLock,
    ReleaseContext,
    ReleaseVerdict,
)
from .event_sourcing import (
    GENESIS_PREV_HASH,
    DomainEvent,
    EventLog,
    EventSourcingError,
)
from .finality import (
    FinalityRegistry,
    FinalityRule,
    RailFamily,
    default_registry,
)
from .gas_sponsorship import (
    GasSponsor,
    GasSponsorError,
    SponsorPolicy,
    SponsorshipResult,
)
from .golden_path import (
    GatewayVerdict,
    GoldenPathError,
    GuardedInferenceGateway,
)
from .hybrid_signature import HybridPolicy, HybridSigner
from .intent_orchestration import (
    Intent,
    IntentError,
    IntentPlan,
    IntentPlanner,
    IntentStatus,
    PlanStep,
)
from .intraday_optimizer import (
    CashflowBucket,
    DiscretionaryOutflow,
    IntradayLiquidityOptimizer,
    IntradayOptimizerError,
    IntradaySchedule,
)
from .lightning_channel import (
    ChannelFactory,
    ChannelParams,
    ChannelState,
    LightningError,
    PaymentChannel,
)
from .liquidity_router import (
    LiquidityRouter,
    LiquidityRouterError,
    RouteDecision,
    RouteVenue,
)
from .model_checker import (
    Invariant,
    ModelCheckerError,
    ModelCheckResult,
    TransitionSystem,
    assert_invariants,
    check_invariants,
)
from .monetary_policy import (
    ActionType,
    MonetaryPolicyEngine,
    MonetaryPolicyError,
    PolicyBounds,
    PolicyProposal,
)
from .movement_guard import (
    ApprovalSignature,
    MovementGuard,
    MovementGuardError,
    MovementRequest,
    PolicyReceipt,
)
from .mpc_custody import (
    KeyShareHolder,
    MpcCustodyError,
    MpcQuorum,
    QuorumRecord,
    SignatureShare,
    ThresholdPolicy,
)
from .observability import (
    MetricKind,
    MetricSnapshot,
    MetricsRegistry,
    ObservabilityError,
)
from .outbox_inbox import (
    Inbox,
    InboxEntry,
    Outbox,
    OutboxInboxError,
    OutboxRecord,
    OutboxStatus,
)
from .passkey_auth import (
    AssertionResult,
    PasskeyCredential,
    PasskeyError,
    PasskeyRegistry,
)
from .planner import (
    ParallelSettlementPlanner,
    SettlementPlanError,
    SettlementSegment,
)
from .property_harness import (
    Gen,
    PropertyHarnessError,
    PropertyResult,
    assert_property,
    booleans,
    check_property,
    integers,
    lists,
    sampled_from,
)
from .reorg_monitor import (
    BlockRef,
    ReorgError,
    ReorgEvent,
    ReorgMonitor,
)
from .replay_journal import (
    ReplayError,
    ReplayJournal,
    ReplayMarker,
)
from .reserve_attestation import (
    AttestationReport,
    LiabilityLeaf,
    MerkleReserveAttestor,
    ProofNode,
    ReserveAttestationError,
)
from .risk_oracle import (
    AggregateRisk,
    RiskOracleError,
    RiskOracleMesh,
    RiskSignal,
    RiskVerdict,
)
from .sdk import (
    DEFAULT_ALGORITHM,
    SovereignClient,
    SovereignClientError,
    SubmissionResult,
    new_hmac_client,
)
from .selective_disclosure import (
    Claim,
    DisclosureBundle,
)
from .selective_disclosure import ProofNode as DisclosureProofNode
from .selective_disclosure import (
    SelectiveDisclosureCommitment,
    SelectiveDisclosureError,
)
from .sequencer_fallback import (
    Sequencer,
    SequencerFailover,
    SequencerFailoverError,
)
from .session_key import (
    SessionAuthResult,
    SessionKeyError,
    SessionKeyGrant,
    SessionKeyRegistry,
)
from .settlement_event_consumer import (
    DIAGNOSTIC_TOPIC,
    ConsumerOutcome,
    ConsumerResult,
    SettlementConsumerError,
    SettlementEventConsumer,
    run_azure_consumer,
)
from .singleness_of_money import (
    MoneyClass,
    ParVerdict,
    RedemptionRule,
    SinglenessError,
    SinglenessRegistry,
)
from .smart_account import (
    AccountPolicy,
    AuthResult,
    SmartAccount,
    SmartAccountError,
    SpendingLimit,
    UserOperation,
)
from .stablecoin_issuance import (
    IssuanceReceipt,
    ReservePolicy,
    StablecoinError,
    StablecoinIssuer,
)
from .tokenized_deposit import (
    SettlementLegSpec,
    TokenizedDepositError,
    TokenizedDepositLedger,
)
from .travel_rule import (
    Party,
    TravelRuleError,
    TravelRuleMessage,
    TravelRulePolicy,
    TravelRuleRegistry,
    TravelRuleVerdict,
    VaspInfo,
)
from .validator_resiliency import (
    QuorumStatus,
    Validator,
    ValidatorResiliencyError,
    ValidatorSet,
)
from .zk_gateway import (
    ProofSystem,
    UnwiredZkVerifier,
    ZkGatewayError,
    ZkProof,
    ZkVerdict,
    ZkVerificationGateway,
)

__all__ = [
    "AlgorithmClass",
    "AggregateRisk",
    "AssetClass",
    "ActionType",
    "AccountPolicy",
    "AddressRecord",
    "AddressRegistryError",
    "AuthResult",
    "BlockRef",
    "ChainAbstractionError",
    "ChainResolver",
    "ChainRoute",
    "ChannelFactory",
    "ChannelParams",
    "ChannelState",
    "CoinSelectionResult",
    "CovenantDecision",
    "CovenantError",
    "CovenantPolicy",
    "CovenantTemplate",
    "CrossDomainAddressRegistry",
    "AttestationReport",
    "BundleVerdict",
    "ComplianceProof",
    "ComplianceProofBundle",
    "ComplianceProofError",
    "LiabilityLeaf",
    "MerkleReserveAttestor",
    "Party",
    "ProofKind",
    "ProofNode",
    "ReserveAttestationError",
    "TravelRuleError",
    "TravelRuleMessage",
    "TravelRulePolicy",
    "TravelRuleRegistry",
    "TravelRuleVerdict",
    "VaspInfo",
    "DaCommitment",
    "DaError",
    "DataAvailabilityAdapter",
    "DaStatus",
    "FinalizationResult",
    "GasSponsor",
    "GasSponsorError",
    "IssuanceReceipt",
    "Intent",
    "IntentError",
    "IntentPlan",
    "IntentPlanner",
    "IntentStatus",
    "LightningError",
    "MonetaryPolicyEngine",
    "MonetaryPolicyError",
    "MoneyClass",
    "ParVerdict",
    "PaymentChannel",
    "PolicyBounds",
    "PolicyProposal",
    "PlanStep",
    "RedemptionRule",
    "ReservePolicy",
    "SessionAuthResult",
    "SessionKeyError",
    "SessionKeyGrant",
    "SessionKeyRegistry",
    "SettlementLegSpec",
    "SinglenessError",
    "SinglenessRegistry",
    "SmartAccount",
    "SmartAccountError",
    "SpendingLimit",
    "SpendProposal",
    "SponsorPolicy",
    "SponsorshipResult",
    "StablecoinError",
    "StablecoinIssuer",
    "TokenizedDepositError",
    "TokenizedDepositLedger",
    "TrustLevel",
    "UserOperation",
    "ProofSystem",
    "RollupBatch",
    "RollupKind",
    "SpendIntent",
    "SpendTracker",
    "UnwiredZkVerifier",
    "Utxo",
    "UtxoError",
    "UtxoSelector",
    "ZkGatewayError",
    "ZkProof",
    "ZkVerdict",
    "ZkVerificationGateway",
    "CompensatingEntry",
    "CryptoAgilityRegistry",
    "AzureKeyVaultSigningBackend",
    "wire_azure_kv_signing",
    "KeyShareHolder",
    "MpcCustodyError",
    "MpcQuorum",
    "QuorumRecord",
    "ReorgError",
    "ReorgEvent",
    "ReorgMonitor",
    "RiskOracleError",
    "RiskOracleMesh",
    "RiskSignal",
    "RiskVerdict",
    "SignatureShare",
    "ThresholdPolicy",
    "ApprovalSignature",
    "AtomicSettlement",
    "AtomicSettlementEngine",
    "AtomicSettlementError",
    "BridgeError",
    "BridgeLane",
    "CrossChainError",
    "CrossChainMessage",
    "CrossChainMessageBus",
    "CustodyDecision",
    "CustodyDecisionType",
    "CustodyPolicyEngine",
    "CustodyPolicyError",
    "CustodyPolicyRule",
    "DelegatedSigningProvider",
    "DomainEvent",
    "DriftBand",
    "DriftGate",
    "DriftGateVerdict",
    "DriftProofEngine",
    "DriftProofError",
    "DriftReport",
    "DriftThresholds",
    "Ed25519Provider",
    "EnvelopeValidationError",
    "EventLog",
    "EventSourcingError",
    "FinalityError",
    "FinalityRegistry",
    "FinalityRule",
    "GENESIS_PREV_HASH",
    "HmacSha256Provider",
    "HybridPolicy",
    "HybridSigner",
    "LaneStatus",
    "LayerPairDiff",
    "LayerSnapshot",
    "MessageStatus",
    "MovementGuard",
    "MovementGuardError",
    "MovementKind",
    "MovementRequest",
    "Inbox",
    "InboxEntry",
    "OperationEnvelope",
    "OperationStatus",
    "Outbox",
    "OutboxInboxError",
    "OutboxRecord",
    "OutboxStatus",
    "ParallelSettlementPlanner",
    "PolicyReceipt",
    "ProofReference",
    "ProofType",
    "ProviderNotWiredError",
    "RailFamily",
    "ReplayError",
    "ReplayJournal",
    "ReplayMarker",
    "ConsumerOutcome",
    "ConsumerResult",
    "SettlementConsumerError",
    "SettlementEventConsumer",
    "DIAGNOSTIC_TOPIC",
    "run_azure_consumer",
    "SettlementLeg",
    "SettlementPlanError",
    "SettlementSegment",
    "SettlementType",
    "SignatureEnvelope",
    "SignatureVerificationError",
    "SigningProvider",
    "SovereignCoreError",
    "TrustMinimizedBridge",
    "UnwiredProvider",
    "CashflowBucket",
    "DiscretionaryOutflow",
    "IntradayLiquidityOptimizer",
    "IntradayOptimizerError",
    "IntradaySchedule",
    "LiquidityRouter",
    "LiquidityRouterError",
    "RouteDecision",
    "RouteVenue",
    "Sequencer",
    "SequencerFailover",
    "SequencerFailoverError",
    "ApprovalQuorum",
    "AssertionResult",
    "Claim",
    "DeadlineBefore",
    "DisclosureBundle",
    "DisclosureProofNode",
    "EscrowContract",
    "EscrowError",
    "HashLock",
    "PasskeyCredential",
    "PasskeyError",
    "PasskeyRegistry",
    "ReleaseContext",
    "ReleaseVerdict",
    "SelectiveDisclosureCommitment",
    "SelectiveDisclosureError",
    "AmmAdapter",
    "AmmAdapterError",
    "AmmPool",
    "AmmQuote",
    "CommandLogEntry",
    "CompensatingSettlementError",
    "CompensationEngine",
    "CompensationResult",
    "Direction",
    "ForwardCompensatingEntry",
    "QuorumStatus",
    "SettlementEntry",
    "SwapReceipt",
    "Validator",
    "ValidatorResiliencyError",
    "ValidatorSet",
    "Invariant",
    "ModelCheckResult",
    "ModelCheckerError",
    "TransitionSystem",
    "assert_invariants",
    "check_invariants",
    "MetricKind",
    "MetricSnapshot",
    "MetricsRegistry",
    "ObservabilityError",
    "Gen",
    "PropertyHarnessError",
    "PropertyResult",
    "assert_property",
    "booleans",
    "check_property",
    "integers",
    "lists",
    "sampled_from",
    "DriftDecision",
    "DriftPolicy",
    "DriftResponseBand",
    "DriftResponseEngine",
    "DriftResponseError",
    "ResponseAction",
    "default_drift_policy",
    "GatewayVerdict",
    "GoldenPathError",
    "GuardedInferenceGateway",
    "DEFAULT_ALGORITHM",
    "SovereignClient",
    "SovereignClientError",
    "SubmissionResult",
    "new_hmac_client",
    "default_registry",
]
