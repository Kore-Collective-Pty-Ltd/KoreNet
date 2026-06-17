using System.Text.Json.Serialization;

namespace GBCC.TransactionFlow.Enums;

/// <summary>
/// L2 - Transaction lifecycle states through the GBCC pipeline.
/// INIT -> RECEIVED -> DOCUMENTED -> RECOGNITION_CANDIDATE -> RECOGNIZED -> PROMOTED -> SETTLED
/// </summary>
[JsonConverter(typeof(JsonStringEnumConverter))]
public enum TransactionState
{
    INIT,
    RECEIVED,
    DOCUMENTED,
    RECOGNITION_CANDIDATE,
    RECOGNIZED,
    BANK_PENDING,
    BANK_CONFIRMED,
    PROMOTED,
    SETTLED,
    HOLD,
    FLAGGED,
    REJECTED,
    FAILED
}

/// <summary>
/// L3 - SniffSniff AI intelligence check outcomes.
/// </summary>
[JsonConverter(typeof(JsonStringEnumConverter))]
public enum IntelligenceOutcome
{
    OK,
    FLAGGED_DUPLICATE_IBAN,
    FLAGGED_AMOUNT_ANOMALY,
    FLAGGED_VELOCITY_BREACH,
    FLAGGED_SANCTIONS_HIT,
    FLAGGED_PATTERN_ANOMALY,
    FLAGGED_BENEFICIARY_MISMATCH,
    REVIEW_REQUIRED,
    BLOCKED
}

/// <summary>
/// L4 - Bank reconciliation status.
/// </summary>
[JsonConverter(typeof(JsonStringEnumConverter))]
public enum BankConfirmationStatus
{
    NOT_CHECKED,
    BANK_PENDING,
    BANK_CONFIRMED,
    BANK_REJECTED,
    BANK_TIMEOUT,
    RECONCILIATION_MISMATCH
}

/// <summary>
/// L5 - Ledger type designation.
/// Recognition Ledger holds candidates; Settlement Ledger holds promoted/final entries.
/// </summary>
[JsonConverter(typeof(JsonStringEnumConverter))]
public enum LedgerType
{
    RECOGNITION,
    SETTLEMENT
}

/// <summary>
/// L5 - Promotion decision for moving from Recognition to Settlement ledger.
/// </summary>
[JsonConverter(typeof(JsonStringEnumConverter))]
public enum PromotionDecision
{
    PENDING,
    PROMOTED,
    HOLD,
    REJECTED,
    DEFERRED
}

/// <summary>
/// L6 - Audit event severity.
/// </summary>
[JsonConverter(typeof(JsonStringEnumConverter))]
public enum AuditSeverity
{
    INFO,
    WARNING,
    CRITICAL,
    FORENSIC
}

/// <summary>
/// L7 - Regulatory compliance framework.
/// </summary>
[JsonConverter(typeof(JsonStringEnumConverter))]
public enum RegulatoryFramework
{
    GAAP,
    IFRS,
    SARB,
    FSCA,
    OCC,
    FED,
    BaFin,
    FCA,
    MAS
}

/// <summary>
/// GBCC per-bank risk classification for SLA enforcement.
/// </summary>
[JsonConverter(typeof(JsonStringEnumConverter))]
public enum GbccRiskClass
{
    LOW,
    MEDIUM_LOW,
    MEDIUM,
    HIGH,
    VERY_HIGH
}

/// <summary>
/// GBCC escalation actions.
/// </summary>
[JsonConverter(typeof(JsonStringEnumConverter))]
public enum GbccEscalationAction
{
    MONITOR,
    OPS_ESCALATION,
    TREASURY_ESCALATION,
    FORCE_WITHDRAWAL_PREP,
    EXECUTE_WITHDRAWAL,
    ROUTE_DOWNGRADE,
    ROUTE_EXIT,
    GENERATE_REGULATOR_PACK,
    LEGAL_PREP,
    COMPLIANCE_ESCALATION,
    NOTICE_ONLY
}
