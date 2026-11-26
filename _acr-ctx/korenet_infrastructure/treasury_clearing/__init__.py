"""
KoreNet Segregated Treasury Clearing Core
=========================================

A fully-implemented, fail-closed, clearing-based treasury operating model that
enforces the KoreNet target account topology:

    Treasury Core  →  liquidity concentration & funding engine (purity-guarded)
    Clearing       →  MANDATORY control account every flow traverses (zero-daily)
    Switch Inflow  →  card / EFT / wallet collection
    Settlement Out →  merchant / partner / external payouts
    Payroll        →  ring-fenced employee & payroll-tax flows
    Corporate Ops  →  vendor / internal expense flows

This package implements (in full, no stubs) the following backlog enhancements:

  #1  Clearing Control Orchestrator          -> clearing.ClearingControlOrchestrator
  #2  Segregated Payment Domain Model         -> domains.AccountDomain / DomainRegistry
  #3  End-of-Day Sweep / ZBA Engine           -> sweep.EndOfDaySweepEngine
  #4  Intraday Liquidity Position Service     -> liquidity.IntradayLiquidityPositionService
  #8  UETR Normalization & Traceability       -> uetr.UetrService
  #19 Treasury Policy Rules Engine            -> policy.TreasuryPolicyEngine
  #23 Treasury Purity Control                 -> policy.TreasuryPolicyEngine.assert_purity
  #24 Payroll Ring-Fence Enforcement          -> policy.TreasuryPolicyEngine.assert_payroll_ringfence
  #25 No-Bypass Transaction Gate              -> gate.NoBypassTransactionGate
  #26 Event-Driven Liquidity/Settlement Telemetry -> telemetry.TelemetryEmitter

All money is handled as integer minor units (never float) and the platform
doctrine — fail closed, settle-before-post, no-bypass, no silent errors — is
enforced structurally rather than by convention.
"""

from __future__ import annotations

from .adapters import (
    BankAdapterRegistry,
    BankConnectivityAdapter,
    LedgerReferenceAdapter,
    PaymentInitiationResult,
    PaymentInstruction,
)
from .beneficiary import (
    Beneficiary,
    BeneficiaryValidator,
    PostalAddress,
    ValidationReport,
    iban_is_valid,
)
from .calendar import OperatingCalendarService, RailWindow
from .clearing import (
    ClearingControlOrchestrator,
    ClearingInstruction,
    ClearingState,
)
from .deadletter import DeadLetterEntry, DeadLetterStatus, RetryReplayEngine
from .domains import (
    AccountDomain,
    DomainAccount,
    DomainRegistry,
    FlowType,
)
from .errors import (
    ClearingError,
    InstrumentEncumberedError,
    NoBypassViolation,
    PayrollRingFenceViolation,
    PurityViolation,
    SecuritiesError,
    SecuritiesValidationError,
    TreasuryClearingError,
    TreasuryPolicyViolation,
    UetrAnchorConflict,
    UetrFormatError,
    UetrWireFormatError,
)
from .exceptions import ExceptionItem, ExceptionWorkbench
from .exposure import ExposureEngine, ExposurePosition
from .fees import FeeAnalyticsEngine, FeeSchedule
from .forecasting import (
    CashFlowDirection,
    CashFlowEvent,
    ForecastResult,
    LiquidityForecastEngine,
)
from .gate import NoBypassTransactionGate
from .instant import InstantPaymentReadinessEngine, InstantReadiness
from .iso20022 import CanonicalEntry, CanonicalPayment, Iso20022Serializer
from .liquidity import IntradayLiquidityPositionService, LiquidityPosition
from .migration import MigrationController, RoutingMode
from .money import Money, parse_amount
from .multiparty import (
    Allocation,
    MultiPartySettlement,
    MultiPartyState,
    MultiPartyWorkflow,
)
from .payout import BatchPayoutPipeline, BatchResult, PayoutRequest, PayoutResult
from .policy import TreasuryPolicy, TreasuryPolicyEngine
from .queue import QueueEntry, QueueStatus, SettlementQueueEngine
from .reconciliation import (
    MultiLayerReconciliationEngine,
    ReconciliationReport,
    ReconLayerResult,
)
from .routing import Rail, RailDecision, RailDecisionEngine, Urgency
from .securities import (
    DEFAULT_HAIRCUT_BPS,
    CouponPayment,
    EncumbranceState,
    InstrumentPosition,
    InstrumentPositionService,
    InstrumentType,
    LiquidityClass,
    MaturityBucket,
    MaturityLadder,
    MaturityLadderService,
    SecuritiesForecastBridge,
    SecuritiesInstrument,
    SecuritiesInventoryRegistry,
)
from .service import TreasuryClearingService, build_default_service
from .store import LedgerStore, MovementRecord
from .stress import ScenarioType, StressResult, StressScenario, StressTestEngine
from .sweep import EndOfDaySweepEngine, SweepPlan
from .telemetry import TelemetryEmitter, TreasuryEvent
from .uetr import UetrService

__all__ = [
    "AccountDomain",
    "DomainAccount",
    "DomainRegistry",
    "FlowType",
    "Money",
    "parse_amount",
    "UetrService",
    "TelemetryEmitter",
    "TreasuryEvent",
    "TreasuryPolicyEngine",
    "TreasuryPolicy",
    "NoBypassTransactionGate",
    "LedgerStore",
    "MovementRecord",
    "IntradayLiquidityPositionService",
    "LiquidityPosition",
    "ClearingControlOrchestrator",
    "ClearingState",
    "ClearingInstruction",
    "EndOfDaySweepEngine",
    "SweepPlan",
    "OperatingCalendarService",
    "RailWindow",
    "Rail",
    "RailDecision",
    "RailDecisionEngine",
    "Urgency",
    "QueueEntry",
    "QueueStatus",
    "SettlementQueueEngine",
    "CanonicalEntry",
    "CanonicalPayment",
    "Iso20022Serializer",
    "MultiLayerReconciliationEngine",
    "ReconciliationReport",
    "ReconLayerResult",
    "ExceptionItem",
    "ExceptionWorkbench",
    "CashFlowDirection",
    "CashFlowEvent",
    "ForecastResult",
    "LiquidityForecastEngine",
    "ScenarioType",
    "StressScenario",
    "StressResult",
    "StressTestEngine",
    "DeadLetterEntry",
    "DeadLetterStatus",
    "RetryReplayEngine",
    "ExposureEngine",
    "ExposurePosition",
    "FeeAnalyticsEngine",
    "FeeSchedule",
    "MigrationController",
    "RoutingMode",
    "Beneficiary",
    "BeneficiaryValidator",
    "PostalAddress",
    "ValidationReport",
    "iban_is_valid",
    "BatchPayoutPipeline",
    "BatchResult",
    "PayoutRequest",
    "PayoutResult",
    "Allocation",
    "MultiPartySettlement",
    "MultiPartyState",
    "MultiPartyWorkflow",
    "InstantPaymentReadinessEngine",
    "InstantReadiness",
    "BankAdapterRegistry",
    "BankConnectivityAdapter",
    "LedgerReferenceAdapter",
    "PaymentInitiationResult",
    "PaymentInstruction",
    "TreasuryClearingService",
    "build_default_service",
    "ClearingError",
    "NoBypassViolation",
    "PayrollRingFenceViolation",
    "PurityViolation",
    "TreasuryClearingError",
    "TreasuryPolicyViolation",
    "UetrAnchorConflict",
    "UetrFormatError",
    "UetrWireFormatError",
    "SecuritiesError",
    "SecuritiesValidationError",
    "InstrumentEncumberedError",
    "InstrumentType",
    "LiquidityClass",
    "EncumbranceState",
    "CouponPayment",
    "SecuritiesInstrument",
    "SecuritiesInventoryRegistry",
    "InstrumentPosition",
    "InstrumentPositionService",
    "MaturityBucket",
    "MaturityLadder",
    "MaturityLadderService",
    "SecuritiesForecastBridge",
    "DEFAULT_HAIRCUT_BPS",
]
