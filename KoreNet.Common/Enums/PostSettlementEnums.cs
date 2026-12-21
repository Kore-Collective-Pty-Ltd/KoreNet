namespace KoreNet.Common.Enums;

/// <summary>
/// Payment state machine states for KoreNet settlement control.
/// Aligned with KoreNet rails (Fedwire, SWIFT MT, ISO 20022).
/// </summary>
public enum PaymentState
{
    /// <summary>Payment has been initiated but not yet submitted to any rail</summary>
    INITIATED = 0,
    
    /// <summary>Payment has been submitted to the payment rail</summary>
    SUBMITTED = 1,
    
    /// <summary>Payment executed but no acknowledgment received beyond SLA</summary>
    EXECUTED_NO_ACK = 2,
    
    /// <summary>Payment is pending clearing through the clearing system</summary>
    PENDING_CLEARING = 3,
    
    /// <summary>Settlement confirmed - FROZEN state, no rerun allowed</summary>
    SETTLED_CONFIRMED = 4,
    
    /// <summary>Settled but post-credit visibility pending - FROZEN state</summary>
    SETTLED_POST_CREDIT_PENDING = 5,
    
    /// <summary>Payment was rejected by the rail or beneficiary bank</summary>
    REJECTED = 6,
    
    /// <summary>Payment was returned after initial acceptance</summary>
    RETURNED = 7,
    
    /// <summary>Payment failed due to technical or business error</summary>
    FAILED = 8
}

/// <summary>
/// Visibility state for customer-facing payment status.
/// </summary>
public enum VisibilityState
{
    /// <summary>Visibility status is unknown</summary>
    UNKNOWN = 0,
    
    /// <summary>Payment is not visible to customer</summary>
    NOT_VISIBLE = 1,
    
    /// <summary>Payment is visible to customer</summary>
    VISIBLE = 2,
    
    /// <summary>Payment is held post-credit (visible but not available)</summary>
    HELD_POST_CREDIT = 3
}

/// <summary>
/// Payment rail types for KoreNet settlement.
/// </summary>
public enum PaymentRail
{
    /// <summary>Fedwire Funds Service (US)</summary>
    FEDWIRE = 0,
    
    /// <summary>SWIFT MT message format</summary>
    SWIFT = 1,
    
    /// <summary>ISO 20022 message format</summary>
    ISO20022 = 2,
    
    /// <summary>Universal Money Address</summary>
    UMA = 3,
    
    /// <summary>Internal KoreNet transfer</summary>
    INTERNAL = 4,
    
    /// <summary>Real-Time Gross Settlement</summary>
    RTGS = 5,
    
    /// <summary>Automated Clearing House</summary>
    ACH = 6,
    
    /// <summary>SEPA Credit Transfer</summary>
    SEPA = 7
}

/// <summary>
/// Clearing system identifiers for settlement confirmation.
/// </summary>
public enum ClearingSystem
{
    /// <summary>Fedwire Funds Service</summary>
    FDW = 0,
    
    /// <summary>SWIFT network</summary>
    SWIFT = 1,
    
    /// <summary>Real-Time Gross Settlement</summary>
    RTGS = 2,
    
    /// <summary>Automated Clearing House</summary>
    ACH = 3,
    
    /// <summary>SEPA Clearing</summary>
    SEPA = 4,
    
    /// <summary>Other clearing system</summary>
    OTHER = 5
}

/// <summary>
/// Settlement confirmation status.
/// </summary>
public enum SettlementStatus
{
    /// <summary>Settlement is being processed</summary>
    PROCESSED = 0,
    
    /// <summary>Settlement has been completed</summary>
    SETTLED = 1,
    
    /// <summary>Settlement is final and irrevocable</summary>
    FINAL = 2,
    
    /// <summary>Settlement was rejected</summary>
    REJECTED = 3,
    
    /// <summary>Settlement is pending</summary>
    PENDING = 4
}

/// <summary>
/// Bank role in the payment chain.
/// </summary>
public enum BankRole
{
    /// <summary>Originating/sending bank</summary>
    SENDER_BANK = 0,
    
    /// <summary>Clearing system or intermediary</summary>
    CLEARING_SYSTEM = 1,
    
    /// <summary>Receiving/beneficiary bank</summary>
    BENEFICIARY_BANK = 2,
    
    /// <summary>Correspondent bank</summary>
    CORRESPONDENT_BANK = 3
}

/// <summary>
/// Bank acknowledgment status.
/// </summary>
public enum AckStatus
{
    /// <summary>Payment accepted for processing</summary>
    ACCEPTED = 0,
    
    /// <summary>Payment is being processed</summary>
    PROCESSED = 1,
    
    /// <summary>Funds credited to beneficiary account</summary>
    CREDITED = 2,
    
    /// <summary>Payment rejected</summary>
    REJECTED = 3,
    
    /// <summary>Payment returned</summary>
    RETURNED = 4,
    
    /// <summary>Payment is pending</summary>
    PENDING = 5
}

/// <summary>
/// Source of settlement confirmation or bank acknowledgment.
/// </summary>
public enum ConfirmationSource
{
    /// <summary>Received via bank API integration</summary>
    BANK_API = 0,
    
    /// <summary>Received via ops email processing</summary>
    OPS_EMAIL = 1,
    
    /// <summary>Uploaded via file upload</summary>
    FILE_UPLOAD = 2,
    
    /// <summary>Received via webhook callback</summary>
    WEBHOOK = 3,
    
    /// <summary>Manual entry by operations</summary>
    MANUAL_ENTRY = 4,
    
    /// <summary>SWIFT gpi tracker</summary>
    SWIFT_GPI = 5
}

/// <summary>
/// Sentinel trigger types for monitoring.
/// </summary>
public enum SentinelTriggerType
{
    /// <summary>Monitor post-credit visibility</summary>
    POST_CREDIT_VISIBILITY_MONITOR = 0,
    
    /// <summary>No acknowledgment received within SLA</summary>
    NO_ACK_SLA = 1,
    
    /// <summary>Rejected payment eligible for controlled rerun</summary>
    REJECTED_RERUN_ALLOWED = 2,
    
    /// <summary>MT950 statement monitor</summary>
    MT950_MONITOR = 3,
    
    /// <summary>CAMT.053 statement monitor</summary>
    CAMT_MONITOR = 4,
    
    /// <summary>Settlement confirmation timeout</summary>
    SETTLEMENT_TIMEOUT = 5,
    
    /// <summary>Beneficiary credit confirmation pending</summary>
    BENEFICIARY_CREDIT_PENDING = 6,
    
    /// <summary>Visibility mismatch detected</summary>
    VISIBILITY_MISMATCH = 7,
    
    /// <summary>Hold release pending</summary>
    HOLD_RELEASE_PENDING = 8
}

/// <summary>
/// Sentinel trigger status.
/// </summary>
public enum SentinelTriggerStatus
{
    /// <summary>Trigger is armed and monitoring</summary>
    ARMED = 0,
    
    /// <summary>Trigger has fired</summary>
    FIRED = 1,
    
    /// <summary>Trigger has been resolved</summary>
    RESOLVED = 2,
    
    /// <summary>Trigger was cancelled</summary>
    CANCELLED = 3,
    
    /// <summary>Trigger expired without firing</summary>
    EXPIRED = 4
}

/// <summary>
/// Severity levels for triggers and escalations.
/// </summary>
public enum SeverityLevel
{
    /// <summary>Informational</summary>
    INFO = 0,
    
    /// <summary>Low severity</summary>
    LOW = 1,
    
    /// <summary>Medium severity</summary>
    MEDIUM = 2,
    
    /// <summary>High severity</summary>
    HIGH = 3,
    
    /// <summary>Critical severity</summary>
    CRITICAL = 4
}

/// <summary>
/// Ops escalation levels.
/// </summary>
public enum EscalationLevel
{
    /// <summary>Branch level operations</summary>
    BRANCH = 0,
    
    /// <summary>Regional operations center</summary>
    REGIONAL_OPS = 1,
    
    /// <summary>Central operations center</summary>
    CENTRAL_OPS = 2,
    
    /// <summary>Compliance team</summary>
    COMPLIANCE = 3,
    
    /// <summary>Executive escalation</summary>
    EXECUTIVE = 4
}

/// <summary>
/// Ops escalation status.
/// </summary>
public enum OpsEscalationStatus
{
    /// <summary>Escalation is open</summary>
    OPEN = 0,
    
    /// <summary>Escalation has been acknowledged</summary>
    ACKED = 1,
    
    /// <summary>Escalation is in progress</summary>
    IN_PROGRESS = 2,
    
    /// <summary>Escalation has been closed</summary>
    CLOSED = 3,
    
    /// <summary>Escalation was cancelled</summary>
    CANCELLED = 4
}

/// <summary>
/// Communication channel for escalations.
/// </summary>
public enum EscalationChannel
{
    /// <summary>Email notification</summary>
    EMAIL = 0,
    
    /// <summary>Ticketing system</summary>
    TICKET = 1,
    
    /// <summary>Phone call</summary>
    PHONE = 2,
    
    /// <summary>API callback</summary>
    API = 3,
    
    /// <summary>SMS notification</summary>
    SMS = 4,
    
    /// <summary>Teams notification</summary>
    CHAT = 5
}

/// <summary>
/// Freeze reason codes for settled transactions.
/// </summary>
public enum FreezeReason
{
    /// <summary>Settlement confirmed - standard freeze</summary>
    SETTLEMENT_CONFIRMED = 0,
    
    /// <summary>Post-credit pending - visibility freeze</summary>
    POST_CREDIT_PENDING = 1,
    
    /// <summary>Compliance hold</summary>
    COMPLIANCE_HOLD = 2,
    
    /// <summary>Manual freeze by operations</summary>
    MANUAL_FREEZE = 3,
    
    /// <summary>Regulatory freeze</summary>
    REGULATORY_FREEZE = 4
}

/// <summary>
/// State transition trigger types.
/// </summary>
public static class TransitionTriggers
{
    public const string BANK_ACK_RECEIVED = "BANK_ACK_RECEIVED";
    public const string SETTLEMENT_CONFIRMED = "SETTLEMENT_CONFIRMED";
    public const string VISIBILITY_UPDATED = "VISIBILITY_UPDATED";
    public const string SLA_BREACH = "SLA_BREACH";
    public const string MANUAL_OVERRIDE = "MANUAL_OVERRIDE";
    public const string REJECTION_RECEIVED = "REJECTION_RECEIVED";
    public const string RETURN_RECEIVED = "RETURN_RECEIVED";
    public const string SYSTEM_TIMEOUT = "SYSTEM_TIMEOUT";
    public const string LICK_VERIFIED_ACTION = "LICK_VERIFIED_ACTION";
    public const string OPS_ESCALATION = "OPS_ESCALATION";
    public const string FREEZE_APPLIED = "FREEZE_APPLIED";
    public const string RERUN_REQUESTED = "RERUN_REQUESTED";
}

/// <summary>
/// Error codes for settlement control operations.
/// </summary>
public static class SettlementErrorCodes
{
    public const string SETTLED_FROZEN_NO_RERUN = "SETTLED_FROZEN_NO_RERUN";
    public const string INVALID_STATE_TRANSITION = "INVALID_STATE_TRANSITION";
    public const string LICK_VERIFICATION_REQUIRED = "LICK_VERIFICATION_REQUIRED";
    public const string LICK_VERIFICATION_FAILED = "LICK_VERIFICATION_FAILED";
    public const string DUPLICATE_INGESTION = "DUPLICATE_INGESTION";
    public const string INVALID_PAYLOAD_HASH = "INVALID_PAYLOAD_HASH";
    public const string PAYMENT_NOT_FOUND = "PAYMENT_NOT_FOUND";
    public const string TRIGGER_NOT_FOUND = "TRIGGER_NOT_FOUND";
    public const string UNAUTHORIZED_RERUN = "UNAUTHORIZED_RERUN";
    public const string SLA_CONFIGURATION_MISSING = "SLA_CONFIGURATION_MISSING";
    public const string INVALID_STATE_FOR_FREEZE = "INVALID_STATE_FOR_FREEZE";
    public const string FREEZE_OPERATION_FAILED = "FREEZE_OPERATION_FAILED";
    public const string INVALID_STATE_FOR_COMMAND = "INVALID_STATE_FOR_COMMAND";
    public const string VALIDATION_FAILED = "VALIDATION_FAILED";
    public const string SUPERVISOR_OVERRIDE_REQUIRED = "SUPERVISOR_OVERRIDE_REQUIRED";
    public const string UNFREEZE_OPERATION_FAILED = "UNFREEZE_OPERATION_FAILED";
    public const string ESCALATION_NOT_FOUND = "ESCALATION_NOT_FOUND";
}
