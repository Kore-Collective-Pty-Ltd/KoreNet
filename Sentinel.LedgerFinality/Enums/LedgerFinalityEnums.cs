namespace Sentinel.LedgerFinality.Enums;

/// <summary>
/// Canonical Ledger State Machine states for the Ledger Finality Enforcement System.
/// Implements the mandatory state progression: INITIATED → ACKNOWLEDGED → SETTLED → POSTED → AVAILABLE → SPENDABLE
/// LOCKED - DO NOT MODIFY VALUES.
/// </summary>
public enum LedgerState
{
    /// <summary>Transaction initiated but not yet acknowledged by any party</summary>
    INITIATED = 0,
    
    /// <summary>Transaction acknowledged by receiving institution</summary>
    ACKNOWLEDGED = 1,
    
    /// <summary>Transaction settled through clearing system</summary>
    SETTLED = 2,
    
    /// <summary>Funds posted to beneficiary account ledger</summary>
    POSTED = 3,
    
    /// <summary>Funds available in beneficiary account</summary>
    AVAILABLE = 4,
    
    /// <summary>Funds spendable by beneficiary (final state)</summary>
    SPENDABLE = 5,
    
    /// <summary>Transaction failed - terminal state</summary>
    FAILED = 6,
    
    /// <summary>Transaction rejected - terminal state</summary>
    REJECTED = 7,
    
    /// <summary>Transaction returned after settlement - terminal state</summary>
    RETURNED = 8,
    
    /// <summary>Transaction frozen by compliance/regulatory action</summary>
    FROZEN = 9,
    
    /// <summary>Transaction in violation state - requires escalation</summary>
    VIOLATION = 10
}

/// <summary>
/// Posting attestation status from banks/institutions.
/// LOCKED - DO NOT MODIFY VALUES.
/// </summary>
public enum PostingAttestationStatus
{
    /// <summary>Attestation pending - no response received</summary>
    PENDING = 0,
    
    /// <summary>Bank confirmed funds posted and available</summary>
    CONFIRMED = 1,
    
    /// <summary>Bank explicitly refused to post</summary>
    REFUSED = 2,
    
    /// <summary>Bank silent beyond SLA - treated as refusal</summary>
    SILENT = 3,
    
    /// <summary>Attestation expired without response</summary>
    EXPIRED = 4
}

/// <summary>
/// Types of ledger state violations.
/// LOCKED - DO NOT MODIFY VALUES.
/// </summary>
public enum LedgerViolationType
{
    /// <summary>SETTLED → POSTED transition exceeded SLA</summary>
    SETTLED_TO_POSTED_SLA_BREACH = 0,
    
    /// <summary>POSTED → AVAILABLE transition failed</summary>
    POSTED_TO_AVAILABLE_FAILURE = 1,
    
    /// <summary>AVAILABLE → SPENDABLE transition failed</summary>
    AVAILABLE_TO_SPENDABLE_FAILURE = 2,
    
    /// <summary>Posting attestation missing after SLA</summary>
    ATTESTATION_MISSING = 3,
    
    /// <summary>Posting attestation explicitly refused</summary>
    ATTESTATION_REFUSED = 4,
    
    /// <summary>Spendability test failed</summary>
    SPENDABILITY_WITHHELD = 5,
    
    /// <summary>Bank narrative drift detected</summary>
    NARRATIVE_DRIFT = 6,
    
    /// <summary>Pattern exposure detected across multiple transactions</summary>
    PATTERN_EXPOSURE = 7,
    
    /// <summary>Invariant rule violation</summary>
    INVARIANT_VIOLATION = 8,

    /// <summary>POSTED but not spendable with no legal hold (enforcement switch 1)</summary>
    POSTED_NOT_SPENDABLE_NO_HOLD = 9,

    /// <summary>Destination not credited within SLA (enforcement switch 2)</summary>
    DESTINATION_NOT_CREDITED = 10
}

/// <summary>
/// Spendability test types for Phase 7.
/// LOCKED - DO NOT MODIFY VALUES.
/// </summary>
public enum SpendabilityTestType
{
    /// <summary>Micro-debit test (small amount withdrawal)</summary>
    MICRO_DEBIT = 0,
    
    /// <summary>Internal transfer test</summary>
    INTERNAL_TRANSFER = 1,
    
    
    CARD_AUTH_SIMULATION = 2,
    
    
    WITHDRAWAL_SIMULATION = 3,
    
    /// <summary>Balance inquiry verification</summary>
    BALANCE_INQUIRY = 4
}

/// <summary>
/// Spendability test result status.
/// LOCKED - DO NOT MODIFY VALUES.
/// </summary>
public enum SpendabilityTestResult
{
    /// <summary>Test pending execution</summary>
    PENDING = 0,
    
    /// <summary>Test passed - funds are spendable</summary>
    PASSED = 1,
    
    /// <summary>Test failed - funds not spendable</summary>
    FAILED = 2,
    
    /// <summary>Test timed out</summary>
    TIMEOUT = 3,
    
    /// <summary>Test skipped (not applicable)</summary>
    SKIPPED = 4
}

/// <summary>
/// Regulator bundle status for Phase 4.
/// LOCKED - DO NOT MODIFY VALUES.
/// </summary>
public enum RegulatorBundleStatus
{
    /// <summary>Bundle being compiled</summary>
    COMPILING = 0,
    
    /// <summary>Bundle ready for submission</summary>
    READY = 1,
    
    /// <summary>Bundle submitted to regulator</summary>
    SUBMITTED = 2,
    
    /// <summary>Bundle acknowledged by regulator</summary>
    ACKNOWLEDGED = 3,
    
    /// <summary>Bundle under review</summary>
    UNDER_REVIEW = 4,
    
    /// <summary>Bundle action taken</summary>
    ACTION_TAKEN = 5
}

/// <summary>
/// Sentinel auto-execution action types for Phase 9.
/// LOCKED - DO NOT MODIFY VALUES.
/// </summary>
public enum SentinelAutoAction
{
    /// <summary>Generate regulator evidence bundle</summary>
    GENERATE_REGULATOR_BUNDLE = 0,
    
    /// <summary>Dispatch bank notice</summary>
    DISPATCH_BANK_NOTICE = 1,
    
    /// <summary>Trigger treasury offset/recall</summary>
    TRIGGER_TREASURY_OFFSET = 2,
    
    /// <summary>Elevate counterparty risk score</summary>
    ELEVATE_COUNTERPARTY_RISK = 3,
    
    /// <summary>Notify designated Sentinel operator</summary>
    NOTIFY_SENTINEL_OPERATOR = 4,
    
    /// <summary>Log immutable audit trail</summary>
    LOG_AUDIT_TRAIL = 5,
    
    /// <summary>Freeze replay actions</summary>
    FREEZE_REPLAY_ACTIONS = 6,
    
    /// <summary>Assemble regulatory pack</summary>
    ASSEMBLE_REGULATORY_PACK = 7,

    /// <summary>Generate evidence pack for enforcement switch violation</summary>
    GENERATE_EVIDENCE_PACK = 8,

    /// <summary>Publish structured event to Service Bus</summary>
    PUBLISH_SERVICE_BUS_EVENT = 9
}

/// <summary>
/// Pattern types for cross-bank correlation (Phase 8).
/// LOCKED - DO NOT MODIFY VALUES.
/// </summary>
public enum PatternType
{
    /// <summary>Systematic delay pattern</summary>
    SYSTEMATIC_DELAY = 0,
    
    /// <summary>Selective posting pattern</summary>
    SELECTIVE_POSTING = 1,
    
    /// <summary>Corridor-specific delays</summary>
    CORRIDOR_DELAY = 2,
    
    /// <summary>Account type discrimination</summary>
    ACCOUNT_TYPE_DISCRIMINATION = 3,
    
    /// <summary>Amount threshold delays</summary>
    AMOUNT_THRESHOLD_DELAY = 4,
    
    /// <summary>Time-of-day delays</summary>
    TIME_OF_DAY_DELAY = 5,
    
    /// <summary>Narrative manipulation</summary>
    NARRATIVE_MANIPULATION = 6
}

/// <summary>
/// Replay settlement mode for Phase 6.
/// LOCKED - DO NOT MODIFY VALUES.
/// </summary>
public enum ReplayMode
{
    /// <summary>Full replay with fund movement</summary>
    FULL = 0,
    
    /// <summary>Reconciliation only - no fund movement</summary>
    RECONCILIATION_ONLY = 1,
    
    /// <summary>Ledger sync only</summary>
    LEDGER_SYNC = 2,
    
    /// <summary>Evidence collection only</summary>
    EVIDENCE_COLLECTION = 3
}

/// <summary>
/// Hard SLA action types for Phase 3.
/// LOCKED - DO NOT MODIFY VALUES.
/// </summary>
public enum HardSlaAction
{
    /// <summary>Pre-notice to bank and internal</summary>
    PRE_NOTICE = 0,
    
    /// <summary>Regulator event bundle auto-generated</summary>
    REGULATOR_BUNDLE = 1,
    
    /// <summary>Treasury recall/offset instruction prepared</summary>
    TREASURY_RECALL = 2,
    
    /// <summary>Escalation to next tier</summary>
    ESCALATE = 3,
    
    /// <summary>Freeze transaction</summary>
    FREEZE = 4
}

/// <summary>
/// Narrative lock status for Phase 5.
/// LOCKED - DO NOT MODIFY VALUES.
/// </summary>
public enum NarrativeLockStatus
{
    /// <summary>No narrative received yet</summary>
    AWAITING = 0,
    
    /// <summary>First narrative captured and locked</summary>
    LOCKED = 1,
    
    /// <summary>Narrative drift detected</summary>
    DRIFT_DETECTED = 2,
    
    /// <summary>Credibility breach event triggered</summary>
    CREDIBILITY_BREACH = 3
}
