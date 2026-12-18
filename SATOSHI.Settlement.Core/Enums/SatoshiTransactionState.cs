namespace SATOSHI.Settlement.Core.Enums;

// ══════════════════════════════════════════════════════════════════════════════
// S.A.T.O.S.H.I. TRANSACTION STATE MACHINE
//
// State lifecycle:
//   CREATED → AUTHORIZED → PENDING_CLEARING → CLEARING → CLEARED
//           → PENDING_SETTLEMENT → SETTLING → SETTLED → FINAL
//
// Terminal states:
//   FINAL    — Irreversible. Cannot be modified, reversed, or voided.
//   REJECTED — Terminal rejection before settlement (compliance/validation failure).
//   VOIDED   — Voided before clearing (idempotent cancellation — permitted only from CREATED/AUTHORIZED).
//
// Failure states:
//   CLEARING_FAILED   — Transient clearing failure; may be retried or escalated to REJECTED.
//   SETTLEMENT_FAILED — Transient settlement failure; may be retried or escalated to REJECTED.
//
// Invariants:
//   - No state may advance backward (FINAL is terminal; REJECTED is terminal).
//   - Amounts are never auto-corrected; any amount discrepancy fails the transition.
//   - Every state change emits a structured audit event with CorrelationId.
//   - S.A.T.O.S.H.I. = Settlement And Transaction Of Sovereign Holdings In-real-time
// ══════════════════════════════════════════════════════════════════════════════

/// <summary>The state of a S.A.T.O.S.H.I. settlement transaction.</summary>
public enum SatoshiTransactionState
{
    /// <summary>Transaction record created; not yet authorized.</summary>
    CREATED = 0,

    /// <summary>Transaction authorized by the required signatories.</summary>
    AUTHORIZED = 1,

    /// <summary>Submitted to clearing network; awaiting confirmation.</summary>
    PENDING_CLEARING = 2,

    /// <summary>Clearing is in progress (leg 1 of delivery vs. payment).</summary>
    CLEARING = 3,

    /// <summary>Cleared; both legs of DVP confirmed. Awaiting settlement instructions.</summary>
    CLEARED = 4,

    /// <summary>Settlement instructions submitted; awaiting finalization.</summary>
    PENDING_SETTLEMENT = 5,

    /// <summary>Settlement is actively finalizing.</summary>
    SETTLING = 6,

    /// <summary>Both parties' books have been updated. Awaiting FINAL seal.</summary>
    SETTLED = 7,

    /// <summary>FINAL: immutable. KoreChain-anchored. Cannot be reversed, modified, or voided.</summary>
    FINAL = 8,

    /// <summary>Rejected: terminal failure before or during clearing/settlement (compliance, insufficient funds, etc.).</summary>
    REJECTED = 9,

    /// <summary>Voided: cancellation permitted only from CREATED or AUTHORIZED state.</summary>
    VOIDED = 10,

    /// <summary>Clearing failed transiently; pending retry or escalation.</summary>
    CLEARING_FAILED = 11,

    /// <summary>Settlement failed transiently; pending retry or escalation.</summary>
    SETTLEMENT_FAILED = 12
}

/// <summary>The category of a S.A.T.O.S.H.I. settlement transaction.</summary>
public enum SatoshiTransactionType
{
    /// <summary>Sovereign-to-sovereign cross-border settlement.</summary>
    SOVEREIGN_SETTLEMENT = 0,

    /// <summary>Institutional payment (SWIFT/ISO 20022 MX).</summary>
    INSTITUTIONAL_PAYMENT = 1,

    /// <summary>Internal KoreNation corridor settlement.</summary>
    CORRIDOR_SETTLEMENT = 2,

    /// <summary>KORS (KoreNet Obligation Resolution System) settlement.</summary>
    KORS_SETTLEMENT = 3,

    /// <summary>Genesis bootstrap: initial value transfer at KoreNation launch.</summary>
    GENESIS_BOOTSTRAP = 4,

    /// <summary>Governance payout (DAO-authorized disbursement).</summary>
    GOVERNANCE_PAYOUT = 5,

    /// <summary>Emergency repatriation of funds under emergency suspension.</summary>
    EMERGENCY_REPATRIATION = 6
}

/// <summary>Reason for a state transition in the settlement engine.</summary>
public enum SatoshiTransitionReason
{
    SYSTEM_CREATED = 0,
    PRINCIPAL_AUTHORIZED = 1,
    CLEARING_SUBMITTED = 2,
    CLEARING_CONFIRMED = 3,
    CLEARING_ACKNOWLEDGED = 4,
    SETTLEMENT_SUBMITTED = 5,
    SETTLEMENT_ACKNOWLEDGED = 6,
    BOOKS_UPDATED = 7,
    KORECHAIN_SEALED = 8,
    COMPLIANCE_REJECTION = 9,
    INSUFFICIENT_FUNDS = 10,
    TIMEOUT = 11,
    MANUAL_VOID = 12,
    CLEARING_TRANSIENT_FAILURE = 13,
    SETTLEMENT_TRANSIENT_FAILURE = 14,
    RETRY_CLEARING = 15,
    RETRY_SETTLEMENT = 16
}
