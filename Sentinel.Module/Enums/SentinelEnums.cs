namespace Sentinel.Module.Enums;

/// <summary>
/// Canonical transaction states for the Sentinel system.
/// LOCKED - DO NOT MODIFY VALUES.
/// </summary>
public enum TransactionState
{
    /// <summary>Transaction created but not yet submitted</summary>
    CREATED = 0,
    
    /// <summary>Transaction submitted to provider/bank</summary>
    SUBMITTED = 1,
    
    /// <summary>Bank/provider acknowledged receipt</summary>
    BANK_ACCEPTED = 2,
    
    /// <summary>Transaction is in clearing process</summary>
    IN_CLEARING = 3,
    
    /// <summary>Beneficiary account credited</summary>
    CREDITED = 4,
    
    /// <summary>Transaction fully settled and confirmed on statement</summary>
    FINAL = 5,
    
    /// <summary>Transaction rejected by bank/provider</summary>
    REJECTED = 6,
    
    /// <summary>Transaction returned after initial acceptance</summary>
    RETURNED = 7,
    
    /// <summary>Transaction failed due to error</summary>
    FAILED = 8,
    
    /// <summary>Transaction cancelled before completion</summary>
    CANCELLED = 9,
    
    /// <summary>Transaction pending manual review</summary>
    PENDING_REVIEW = 10,
    
    /// <summary>Transaction escalated for investigation</summary>
    ESCALATED = 11,
    
    /// <summary>Transaction frozen by compliance</summary>
    FROZEN = 12
}

/// <summary>
/// Types of evidence that can be observed for a transaction.
/// LOCKED - DO NOT MODIFY VALUES.
/// </summary>
public enum EvidenceType
{
    /// <summary>Bank acknowledgment of receipt</summary>
    BANK_ACK = 0,
    
    /// <summary>Provider acknowledgment (Wise, Stripe, etc.)</summary>
    PROVIDER_ACK = 1,
    
    /// <summary>SWIFT GPI acknowledgment</summary>
    SWIFT_GPI_ACK = 2,
    
    /// <summary>MT910 credit advice</summary>
    MT910 = 3,
    
    /// <summary>MT950 statement</summary>
    MT950 = 4,
    
    /// <summary>CAMT.053 bank-to-customer statement</summary>
    CAMT053 = 5,
    
    /// <summary>CAMT.054 bank-to-customer debit/credit notification</summary>
    CAMT054 = 6,
    
    /// <summary>Provider credit acknowledgment</summary>
    PROVIDER_CREDIT_ACK = 7,
    
    /// <summary>Provider settlement acknowledgment</summary>
    PROVIDER_SETTLED_ACK = 8,
    
    /// <summary>Fedwire confirmation</summary>
    FEDWIRE_CONFIRM = 9,
    
    /// <summary>SEPA credit transfer confirmation</summary>
    SEPA_SCT_CONFIRM = 10,
    
    /// <summary>RTGS confirmation</summary>
    RTGS_CONFIRM = 11,
    
    /// <summary>Manual credit confirmation by ops</summary>
    MANUAL_CREDIT_CONFIRM = 12,
    
    /// <summary>Timeout breach evidence (system-generated)</summary>
    TIMEOUT_BREACH = 13,
    
    /// <summary>Rejection notice</summary>
    REJECTION_NOTICE = 14,
    
    /// <summary>Return notice</summary>
    RETURN_NOTICE = 15,
    
    /// <summary>Compliance hold notice</summary>
    COMPLIANCE_HOLD = 16,
    
    /// <summary>Bank statement line item</summary>
    STATEMENT_LINE = 17,
    
    /// <summary>Trace response from bank</summary>
    TRACE_RESPONSE = 18,
    
    /// <summary>UMA payment confirmation</summary>
    UMA_CONFIRM = 19,
    
    /// <summary>Paystack confirmation</summary>
    PAYSTACK_CONFIRM = 20,
    
    /// <summary>Stripe confirmation</summary>
    STRIPE_CONFIRM = 21
}

/// <summary>
/// Sources from which evidence can originate.
/// LOCKED - DO NOT MODIFY VALUES.
/// </summary>
public enum EvidenceSource
{
    /// <summary>SWIFT network</summary>
    SWIFT = 0,
    
    /// <summary>Bank direct feed</summary>
    BANK_FEED = 1,
    
    /// <summary>Wise API</summary>
    WISE = 2,
    
    /// <summary>Stripe API</summary>
    STRIPE = 3,
    
    /// <summary>Paystack API</summary>
    PAYSTACK = 4,
    
    /// <summary>UMA protocol</summary>
    UMA = 5,
    
    /// <summary>Fedwire network</summary>
    FEDWIRE = 6,
    
    /// <summary>SEPA network</summary>
    SEPA = 7,
    
    /// <summary>RTGS network</summary>
    RTGS = 8,
    
    /// <summary>Manual entry by operator</summary>
    MANUAL = 9,
    
    /// <summary>System-generated (e.g., timeout)</summary>
    SYSTEM = 10,
    
    /// <summary>Webhook callback</summary>
    WEBHOOK = 11,
    
    /// <summary>Email parser</summary>
    EMAIL = 12,
    
    /// <summary>File upload</summary>
    FILE_UPLOAD = 13,
    
    /// <summary>API polling</summary>
    API_POLL = 14,
    
    /// <summary>gRPC stream</summary>
    GRPC_STREAM = 15
}

/// <summary>
/// Types of events emitted by the Sentinel system.
/// LOCKED - DO NOT MODIFY VALUES.
/// </summary>
public enum SentinelEventType
{
    /// <summary>Transaction created</summary>
    TRANSACTION_CREATED = 0,
    
    /// <summary>Transaction state changed</summary>
    STATE_CHANGED = 1,
    
    /// <summary>Evidence received</summary>
    EVIDENCE_RECEIVED = 2,
    
    /// <summary>Expected evidence missing</summary>
    EVIDENCE_MISSING = 3,
    
    /// <summary>SLA breach detected</summary>
    SLA_BREACH = 4,
    
    /// <summary>Escalation triggered</summary>
    ESCALATION_TRIGGERED = 5,
    
    /// <summary>Escalation tier changed</summary>
    ESCALATION_TIER_CHANGED = 6,
    
    /// <summary>Incident pack generated</summary>
    INCIDENT_PACK_GENERATED = 7,
    
    /// <summary>Trace request sent</summary>
    TRACE_REQUEST_SENT = 8,
    
    /// <summary>Bank escalation initiated</summary>
    BANK_ESCALATION = 9,
    
    /// <summary>Provider escalation initiated</summary>
    PROVIDER_ESCALATION = 10,
    
    /// <summary>Ops review requested</summary>
    OPS_REVIEW_REQUESTED = 11,
    
    /// <summary>Transaction frozen</summary>
    TRANSACTION_FROZEN = 12,
    
    /// <summary>Transaction unfrozen</summary>
    TRANSACTION_UNFROZEN = 13,
    
    /// <summary>Manual intervention recorded</summary>
    MANUAL_INTERVENTION = 14,
    
    /// <summary>Divergence detected (Transcendental)</summary>
    DIVERGENCE_DETECTED = 15,
    
    /// <summary>Pattern identified (Transcendental)</summary>
    PATTERN_IDENTIFIED = 16,
    
    /// <summary>Transaction finalized</summary>
    TRANSACTION_FINALIZED = 17,
    
    /// <summary>Timeout evidence created</summary>
    TIMEOUT_EVIDENCE_CREATED = 18
}

/// <summary>
/// Severity levels for Sentinel events and escalations.
/// LOCKED - DO NOT MODIFY VALUES.
/// </summary>
public enum Severity
{
    /// <summary>Informational only</summary>
    INFO = 0,
    
    /// <summary>Low severity - monitor</summary>
    LOW = 1,
    
    /// <summary>Medium severity - attention needed</summary>
    MEDIUM = 2,
    
    /// <summary>High severity - action required</summary>
    HIGH = 3,
    
    /// <summary>Critical severity - immediate action required</summary>
    CRITICAL = 4
}

/// <summary>
/// Payment rail types supported by the Sentinel system.
/// LOCKED - DO NOT MODIFY VALUES.
/// </summary>
public enum RailType
{
    /// <summary>SWIFT network</summary>
    SWIFT = 0,
    
    /// <summary>Fedwire (US)</summary>
    FEDWIRE = 1,
    
    /// <summary>SEPA (EU)</summary>
    SEPA = 2,
    
    /// <summary>Wise transfer</summary>
    WISE = 3,
    
    /// <summary>UMA protocol</summary>
    UMA = 4,
    
    /// <summary>Stripe payment</summary>
    STRIPE = 5,
    
    /// <summary>Paystack payment</summary>
    PAYSTACK = 6,
    
    /// <summary>RTGS (Real-Time Gross Settlement)</summary>
    RTGS = 7,
    
    /// <summary>ACH (US)</summary>
    ACH = 8,
    
    /// <summary>BACS (UK)</summary>
    BACS = 9,
    
    /// <summary>CHAPS (UK)</summary>
    CHAPS = 10,
    
    /// <summary>Internal transfer</summary>
    INTERNAL = 11
}

/// <summary>
/// Direction of a transaction.
/// LOCKED - DO NOT MODIFY VALUES.
/// </summary>
public enum TransactionDirection
{
    /// <summary>Incoming payment</summary>
    IN = 0,
    
    /// <summary>Outgoing payment</summary>
    OUT = 1
}

/// <summary>
/// Status of expected evidence.
/// LOCKED - DO NOT MODIFY VALUES.
/// </summary>
public enum ExpectedEvidenceStatus
{
    /// <summary>Evidence expected but not yet due</summary>
    PENDING = 0,
    
    /// <summary>Evidence received</summary>
    OBSERVED = 1,
    
    /// <summary>Evidence not received by deadline</summary>
    MISSED = 2,
    
    /// <summary>Evidence no longer expected (e.g., transaction cancelled)</summary>
    CANCELLED = 3
}

/// <summary>
/// Types of escalation tasks.
/// LOCKED - DO NOT MODIFY VALUES.
/// </summary>
public enum EscalationTaskType
{
    /// <summary>Request trace from bank/provider</summary>
    TRACE_REQUEST = 0,
    
    /// <summary>Escalate to bank</summary>
    BANK_ESCALATION = 1,
    
    /// <summary>Escalate to provider</summary>
    PROVIDER_ESCALATION = 2,
    
    /// <summary>Request ops review</summary>
    OPS_REVIEW = 3,
    
    /// <summary>Generate incident pack</summary>
    GENERATE_INCIDENT_PACK = 4,
    
    /// <summary>Send notification</summary>
    SEND_NOTIFICATION = 5,
    
    /// <summary>Compliance review</summary>
    COMPLIANCE_REVIEW = 6,
    
    /// <summary>Executive escalation</summary>
    EXECUTIVE_ESCALATION = 7,
    
    /// <summary>Regulatory notification preparation</summary>
    REGULATORY_PREP = 8
}

/// <summary>
/// Status of an escalation task.
/// LOCKED - DO NOT MODIFY VALUES.
/// </summary>
public enum EscalationTaskStatus
{
    /// <summary>Task created but not started</summary>
    PENDING = 0,
    
    /// <summary>Task in progress</summary>
    IN_PROGRESS = 1,
    
    /// <summary>Task completed successfully</summary>
    COMPLETED = 2,
    
    /// <summary>Task failed</summary>
    FAILED = 3,
    
    /// <summary>Task cancelled</summary>
    CANCELLED = 4,
    
    /// <summary>Task awaiting human approval</summary>
    AWAITING_APPROVAL = 5
}
