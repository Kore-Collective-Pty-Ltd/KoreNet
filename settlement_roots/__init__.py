"""KORENET_SETTLEMENT_ROOT_HANDOFF — auditable fiat settlement roots.

Implements the handoff spec for South African ZAR (EFT, RTGS) and United
States USD (ACH, FEDWIRE) settlement roots.

Critical invariant: no route may be marked VERIFIED, BANK_ACCEPTED, SETTLED
or RECONCILED without authenticated external bank evidence. Platform-reported
rail availability is never bank connectivity. Production activation is
blocked until the spec's productionGate approvals exist.
"""
from .spec import HandoffSpec, load_spec
from .model import (SettlementRoot, RailRoute, Party, PaymentInstruction,
                    Payment, PreparedSubmission, BankEvidence,
                    WORKFLOW_STATES, TERMINAL_STATES, REQUIRED_EVIDENCE)
from .registry import SettlementRootRegistry
from .verification import VerificationService, StaticEvidenceAuthenticator
from .engine import SettlementRootEngine, AuditTrail
from .vault import StaticVault, resolve_token
from .errors import SettlementBlocked, ErrorEvent
from .compliance import StaticComplianceGate
from .outbox import ServiceBusOutbox, TeamsErrorRouter, ErrorDispatcher

__all__ = [
    "HandoffSpec", "load_spec",
    "SettlementRoot", "RailRoute", "Party", "PaymentInstruction", "Payment",
    "PreparedSubmission", "BankEvidence",
    "WORKFLOW_STATES", "TERMINAL_STATES", "REQUIRED_EVIDENCE",
    "SettlementRootRegistry", "VerificationService",
    "StaticEvidenceAuthenticator", "SettlementRootEngine", "AuditTrail",
    "StaticVault", "resolve_token", "SettlementBlocked", "ErrorEvent",
    "StaticComplianceGate", "ServiceBusOutbox", "TeamsErrorRouter",
    "ErrorDispatcher",
]
