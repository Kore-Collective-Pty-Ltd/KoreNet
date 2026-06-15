namespace KoreNet.Ledger.Core.Enums;

/// <summary>
/// Legal status of a ledger entry - determines its admissibility as court evidence.
/// LOCKED - DO NOT MODIFY VALUES. These values are used in legal proceedings.
/// </summary>
public enum LegalStatus
{
    /// <summary>Entry created but not yet legally recognized</summary>
    DRAFT = 0,
    
    /// <summary>Entry has been validated but awaiting legal recognition</summary>
    PENDING_RECOGNITION = 1,
    
    /// <summary>Entry is legally recognized and binding</summary>
    RECOGNIZED = 2,
    
    /// <summary>Entry is under legal dispute</summary>
    DISPUTED = 3,
    
    /// <summary>Entry has been legally voided</summary>
    VOIDED = 4,
    
    /// <summary>Entry is sealed and immutable - court admissible</summary>
    SEALED = 5,
    
    /// <summary>Entry is archived with full legal protection</summary>
    ARCHIVED = 6,
    
    /// <summary>Entry is under regulatory investigation</summary>
    UNDER_INVESTIGATION = 7,
    
    /// <summary>Entry has been legally superseded by another entry</summary>
    SUPERSEDED = 8
}

/// <summary>
/// Promotion state in the financial state machine.
/// Enforces: Event -> Recognized -> Legally Pending -> Promoted -> Settled -> Immutable
/// LOCKED - DO NOT MODIFY VALUES. No bypass paths allowed.
/// </summary>
public enum PromotionState
{
    /// <summary>Initial event captured - not yet processed</summary>
    EVENT = 0,
    
    /// <summary>Event has been recognized by the system</summary>
    RECOGNIZED = 1,
    
    /// <summary>Entry is pending legal validation</summary>
    LEGALLY_PENDING = 2,
    
    /// <summary>Entry has been promoted to settlement layer</summary>
    PROMOTED = 3,
    
    /// <summary>Entry has been settled and confirmed</summary>
    SETTLED = 4,
    
    /// <summary>Entry is immutable - cannot be modified</summary>
    IMMUTABLE = 5,
    
    /// <summary>Entry promotion was rejected</summary>
    REJECTED = 6,
    
    /// <summary>Entry is suspended pending review</summary>
    SUSPENDED = 7,
    
    /// <summary>Entry requires manual intervention</summary>
    MANUAL_REVIEW = 8
}

/// <summary>
/// Recognition state for the Recognition Ledger.
/// LOCKED - DO NOT MODIFY VALUES.
/// </summary>
public enum RecognitionState
{
    /// <summary>Entry not yet recognized</summary>
    UNRECOGNIZED = 0,
    
    /// <summary>Entry is pending recognition</summary>
    PENDING = 1,
    
    /// <summary>Entry has been partially recognized</summary>
    PARTIAL = 2,
    
    /// <summary>Entry is fully recognized</summary>
    FULL = 3,
    
    /// <summary>Recognition was deferred</summary>
    DEFERRED = 4,
    
    /// <summary>Recognition was rejected</summary>
    REJECTED = 5,
    
    /// <summary>Recognition requires additional evidence</summary>
    EVIDENCE_REQUIRED = 6,
    
    /// <summary>Recognition is under compliance review</summary>
    COMPLIANCE_REVIEW = 7
}

/// <summary>
/// Ledger layer type in the Three-Layer Model.
/// LOCKED - DO NOT MODIFY VALUES.
/// </summary>
public enum LedgerLayer
{
    /// <summary>Operational Ledger - event sourced, real-time</summary>
    OPERATIONAL = 0,
    
    /// <summary>Recognition Ledger - validated entries</summary>
    RECOGNITION = 1,
    
    /// <summary>Settlement Ledger - append-only, immutable</summary>
    SETTLEMENT = 2
}

/// <summary>
/// Capital impact classification for RWA calculations.
/// LOCKED - DO NOT MODIFY VALUES.
/// </summary>
public enum CapitalImpactClass
{
    /// <summary>No capital impact</summary>
    NONE = 0,
    
    /// <summary>Low risk weight (0-20%)</summary>
    LOW = 1,
    
    /// <summary>Medium risk weight (20-50%)</summary>
    MEDIUM = 2,
    
    /// <summary>High risk weight (50-100%)</summary>
    HIGH = 3,
    
    /// <summary>Very high risk weight (100-150%)</summary>
    VERY_HIGH = 4,
    
    /// <summary>Maximum risk weight (150%+)</summary>
    MAXIMUM = 5
}

/// <summary>
/// Liquidity facility type.
/// LOCKED - DO NOT MODIFY VALUES.
/// </summary>
public enum LiquidityFacilityType
{
    /// <summary>Infinity facility - unlimited theoretical capacity</summary>
    INFINITY = 0,
    
    /// <summary>Omega facility - sovereign-backed</summary>
    OMEGA = 1,
    
    /// <summary>Standard facility - normal limits</summary>
    STANDARD = 2,
    
    /// <summary>Emergency facility - crisis use only</summary>
    EMERGENCY = 3,
    
    /// <summary>Intraday facility - same-day settlement</summary>
    INTRADAY = 4,
    
    /// <summary>Overnight facility - overnight borrowing</summary>
    OVERNIGHT = 5
}

/// <summary>
/// Stress scenario type for capital impact calculations.
/// LOCKED - DO NOT MODIFY VALUES.
/// </summary>
public enum StressScenarioType
{
    /// <summary>Baseline scenario - normal conditions</summary>
    BASELINE = 0,
    
    /// <summary>Adverse scenario - moderate stress</summary>
    ADVERSE = 1,
    
    /// <summary>Severely adverse scenario - extreme stress</summary>
    SEVERELY_ADVERSE = 2,
    
    /// <summary>Idiosyncratic scenario - institution-specific</summary>
    IDIOSYNCRATIC = 3,
    
    /// <summary>Systemic scenario - market-wide stress</summary>
    SYSTEMIC = 4,
    
    /// <summary>Combined scenario - multiple stress factors</summary>
    COMBINED = 5,
    
    /// <summary>Liquidity crisis scenario</summary>
    LIQUIDITY_CRISIS = 6,
    
    /// <summary>Market shock scenario</summary>
    MARKET_SHOCK = 7
}

/// <summary>
/// Credit rating for counterparty risk assessment.
/// LOCKED - DO NOT MODIFY VALUES.
/// </summary>
public enum CreditRating
{
    /// <summary>AAA - Highest quality</summary>
    AAA = 0,
    
    /// <summary>AA - Very high quality</summary>
    AA = 1,
    
    /// <summary>A - High quality</summary>
    A = 2,
    
    /// <summary>BBB - Good quality</summary>
    BBB = 3,
    
    /// <summary>BB - Speculative</summary>
    BB = 4,
    
    /// <summary>B - Highly speculative</summary>
    B = 5,
    
    /// <summary>CCC - Substantial risk</summary>
    CCC = 6,
    
    /// <summary>CC - Very high risk</summary>
    CC = 7,
    
    /// <summary>C - Near default</summary>
    C = 8,
    
    /// <summary>D - Default</summary>
    D = 9,
    
    /// <summary>NR - Not rated</summary>
    NR = 10
}

/// <summary>
/// Mandate type for signing requirements.
/// LOCKED - DO NOT MODIFY VALUES.
/// </summary>
public enum MandateType
{
    /// <summary>Standard mandate - normal signing requirements</summary>
    STANDARD = 0,
    
    /// <summary>High value mandate - enhanced signing requirements</summary>
    HIGH_VALUE = 1,
    
    /// <summary>Emergency mandate - expedited signing</summary>
    EMERGENCY = 2,
    
    /// <summary>Regulatory mandate - compliance-driven signing</summary>
    REGULATORY = 3,
    
    /// <summary>Single signature mandate</summary>
    SINGLE_SIGNATURE = 4,
    
    /// <summary>Dual control mandate - requires two signatories</summary>
    DUAL_CONTROL = 5,
    
    /// <summary>Multi-signature mandate - requires multiple signatories</summary>
    MULTI_SIGNATURE = 6,
    
    /// <summary>Board approval mandate - requires board-level approval</summary>
    BOARD_APPROVAL = 7
}

/// <summary>
/// Sentinel SIEM alert type.
/// LOCKED - DO NOT MODIFY VALUES.
/// </summary>
public enum SentinelAlertType
{
    /// <summary>Illegal promotion attempt detected</summary>
    ILLEGAL_PROMOTION = 0,
    
    /// <summary>Recognition bypass attempt detected</summary>
    RECOGNITION_BYPASS = 1,
    
    /// <summary>Stuck backlog detected</summary>
    STUCK_BACKLOG = 2,
    
    /// <summary>Privileged override detected</summary>
    PRIVILEGED_OVERRIDE = 3,
    
    /// <summary>Capital shock detected</summary>
    CAPITAL_SHOCK = 4,
    
    /// <summary>Hash chain break detected</summary>
    HASH_BREAK = 5,
    
    /// <summary>Unauthorized access attempt</summary>
    UNAUTHORIZED_ACCESS = 6,
    
    /// <summary>Dual control violation</summary>
    DUAL_CONTROL_VIOLATION = 7,
    
    /// <summary>Signing threshold breach</summary>
    SIGNING_THRESHOLD_BREACH = 8,
    
    /// <summary>Audit trail tampering detected</summary>
    AUDIT_TAMPERING = 9,
    
    /// <summary>Liquidity limit breach</summary>
    LIQUIDITY_BREACH = 10,
    
    /// <summary>Exposure limit breach</summary>
    EXPOSURE_BREACH = 11
}

/// <summary>
/// Logic Apps SOAR action type.
/// LOCKED - DO NOT MODIFY VALUES.
/// </summary>
public enum SoarActionType
{
    /// <summary>Quarantine the transaction</summary>
    QUARANTINE_TX = 0,
    
    /// <summary>Freeze all promotions</summary>
    FREEZE_PROMOTIONS = 1,
    
    /// <summary>Generate evidence bundle</summary>
    EVIDENCE_BUNDLE = 2,
    
    /// <summary>Initiate approval workflow</summary>
    APPROVAL_WORKFLOW = 3,
    
    /// <summary>Send SOC notification</summary>
    SOC_NOTIFICATION = 4,
    
    /// <summary>Escalate to compliance</summary>
    ESCALATE_COMPLIANCE = 5,
    
    /// <summary>Escalate to legal</summary>
    ESCALATE_LEGAL = 6,
    
    /// <summary>Escalate to executive</summary>
    ESCALATE_EXECUTIVE = 7,
    
    /// <summary>Generate regulatory report</summary>
    REGULATORY_REPORT = 8,
    
    /// <summary>Initiate rollback</summary>
    INITIATE_ROLLBACK = 9,
    
    /// <summary>Lock account</summary>
    LOCK_ACCOUNT = 10,
    
    /// <summary>Suspend user</summary>
    SUSPEND_USER = 11
}

/// <summary>
/// Institutional role type for identity and mandates.
/// LOCKED - DO NOT MODIFY VALUES.
/// </summary>
public enum InstitutionalRole
{
    /// <summary>Treasury operator</summary>
    TREASURY_OPERATOR = 0,
    
    /// <summary>Treasury signer</summary>
    TREASURY_SIGNER = 1,
    
    /// <summary>Legal signer</summary>
    LEGAL_SIGNER = 2,
    
    /// <summary>Compliance officer</summary>
    COMPLIANCE_OFFICER = 3,
    
    /// <summary>Risk officer</summary>
    RISK_OFFICER = 4,
    
    /// <summary>Executive approver</summary>
    EXECUTIVE_APPROVER = 5,
    
    /// <summary>Auditor</summary>
    AUDITOR = 6,
    
    /// <summary>Regulator</summary>
    REGULATOR = 7,
    
    /// <summary>System administrator</summary>
    SYSTEM_ADMIN = 8,
    
    /// <summary>Read-only viewer</summary>
    VIEWER = 9
}

/// <summary>
/// Signing threshold type for dual control.
/// LOCKED - DO NOT MODIFY VALUES.
/// </summary>
public enum SigningThresholdType
{
    /// <summary>Single signature required</summary>
    SINGLE = 0,
    
    /// <summary>Dual signature required (2 of N)</summary>
    DUAL = 1,
    
    /// <summary>Multi-signature required (M of N)</summary>
    MULTI = 2,
    
    /// <summary>Quorum required (majority)</summary>
    QUORUM = 3,
    
    /// <summary>Unanimous approval required</summary>
    UNANIMOUS = 4
}

/// <summary>
/// Audit event type for the audit hash chain.
/// LOCKED - DO NOT MODIFY VALUES.
/// </summary>
public enum AuditEventType
{
    /// <summary>Entry created</summary>
    ENTRY_CREATED = 0,
    
    /// <summary>Entry modified</summary>
    ENTRY_MODIFIED = 1,
    
    /// <summary>Entry promoted</summary>
    ENTRY_PROMOTED = 2,
    
    /// <summary>Entry settled</summary>
    ENTRY_SETTLED = 3,
    
    /// <summary>Entry sealed</summary>
    ENTRY_SEALED = 4,
    
    /// <summary>Entry voided</summary>
    ENTRY_VOIDED = 5,
    
    /// <summary>Access granted</summary>
    ACCESS_GRANTED = 6,
    
    /// <summary>Access revoked</summary>
    ACCESS_REVOKED = 7,
    
    /// <summary>Signature added</summary>
    SIGNATURE_ADDED = 8,
    
    /// <summary>Approval granted</summary>
    APPROVAL_GRANTED = 9,
    
    /// <summary>Approval denied</summary>
    APPROVAL_DENIED = 10,
    
    /// <summary>Alert triggered</summary>
    ALERT_TRIGGERED = 11,
    
    /// <summary>SOAR action executed</summary>
    SOAR_ACTION_EXECUTED = 12,
    
    /// <summary>Hash chain verified</summary>
    HASH_CHAIN_VERIFIED = 13,
    
    /// <summary>Legal replay executed</summary>
    LEGAL_REPLAY_EXECUTED = 14,
    
    /// <summary>Facility created</summary>
    FACILITY_CREATED = 15,
    
    /// <summary>Facility frozen</summary>
    FACILITY_FROZEN = 16,
    
    /// <summary>Facility unfrozen</summary>
    FACILITY_UNFROZEN = 17,
    
    /// <summary>Deposit recognized</summary>
    DEPOSIT_RECOGNIZED = 18,
    
    /// <summary>Drawdown executed</summary>
    DRAWDOWN_EXECUTED = 19,
    
    /// <summary>Repayment received</summary>
    REPAYMENT_RECEIVED = 20,
    
    /// <summary>Identity created</summary>
    IDENTITY_CREATED = 21,
    
    /// <summary>Identity updated</summary>
    IDENTITY_UPDATED = 22,
    
    /// <summary>Identity suspended</summary>
    IDENTITY_SUSPENDED = 23,
    
    /// <summary>Identity reactivated</summary>
    IDENTITY_REACTIVATED = 24,
    
    /// <summary>Signatory added</summary>
    SIGNATORY_ADDED = 25,
    
    /// <summary>Signatory updated</summary>
    SIGNATORY_UPDATED = 26,
    
    /// <summary>Signatory suspended</summary>
    SIGNATORY_SUSPENDED = 27,
    
    /// <summary>Signatory reactivated</summary>
    SIGNATORY_REACTIVATED = 28,
    
    /// <summary>Mandate created</summary>
    MANDATE_CREATED = 29,
    
    /// <summary>Mandate updated</summary>
    MANDATE_UPDATED = 30,
    
    /// <summary>Signing session initiated</summary>
    SIGNING_SESSION_INITIATED = 31,
    
    /// <summary>Signing session completed</summary>
    SIGNING_SESSION_COMPLETED = 32,
    
    /// <summary>Signing session cancelled</summary>
    SIGNING_SESSION_CANCELLED = 33,
    
    /// <summary>Role assigned</summary>
    ROLE_ASSIGNED = 34,
    
    /// <summary>Role revoked</summary>
    ROLE_REVOKED = 35,
    
    /// <summary>Alert raised</summary>
    ALERT_RAISED = 36,
    
    /// <summary>Alert acknowledged</summary>
    ALERT_ACKNOWLEDGED = 37,
    
    /// <summary>Alert resolved</summary>
    ALERT_RESOLVED = 38,
    
    /// <summary>Alert dismissed</summary>
    ALERT_DISMISSED = 39
}
