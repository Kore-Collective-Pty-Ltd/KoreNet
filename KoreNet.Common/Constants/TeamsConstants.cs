namespace KoreNet.Common.Constants;

/// <summary>
/// Constants for Microsoft Teams integration with KoreNet.
/// </summary>
public static class TeamsConstants
{
    /// <summary>
    /// Teams event type string constants for serialization.
    /// </summary>
    public static class EventTypes
    {
        public const string PaymentLimboDetected = "PAYMENT.LIMBO_DETECTED";
        public const string PaymentStateChanged = "PAYMENT.STATE_CHANGED";
        public const string GbccDecisionRegistered = "GBCC.DECISION_REGISTERED";
        public const string GbccSentinelCommandIssued = "GBCC.SENTINEL_COMMAND_ISSUED";
        public const string GbccLiveWithdrawalExecuted = "GBCC.LIVE_WITHDRAWAL_EXECUTED";
        public const string GbccRegulatorPackDispatched = "GBCC.REGULATOR_PACK_DISPATCHED";
        public const string GbccEmergencyHoldActivated = "GBCC.EMERGENCY_HOLD_ACTIVATED";
        public const string PaymentMirrorMinted = "PAYMENT_MIRROR.MINTED";
        public const string PaymentMirrorMintAborted = "PAYMENT_MIRROR.MINT_ABORTED";
        public const string PaymentMirrorSettled = "PAYMENT_MIRROR.SETTLED";
        public const string PaymentMirrorRedeemed = "PAYMENT_MIRROR.REDEEMED";
        public const string PaymentMirrorProceedsCaptured = "PAYMENT_MIRROR.PROCEEDS_CAPTURED";
        public const string PaymentMirrorClosed = "PAYMENT_MIRROR.CLOSED";
        public const string PaymentMirrorPaused = "PAYMENT_MIRROR.PAUSED";
        public const string CaseCreated = "CASE.CREATED";
        public const string CaseUpdated = "CASE.UPDATED";
        public const string CaseResolved = "CASE.RESOLVED";
        public const string ApprovalRequested = "APPROVAL.REQUESTED";
        public const string ApprovalCompleted = "APPROVAL.COMPLETED";
        public const string ApprovalRejected = "APPROVAL.REJECTED";
        public const string EscalationInitiated = "ESCALATION.INITIATED";
        public const string EscalationPackGenerated = "ESCALATION.PACK_GENERATED";
        public const string TraceRequested = "TRACE.REQUESTED";
        public const string TraceCompleted = "TRACE.COMPLETED";
        public const string SentinelExecutionStarted = "SENTINEL.EXECUTION_STARTED";
        public const string SentinelExecutionCompleted = "SENTINEL.EXECUTION_COMPLETED";
        public const string SentinelExecutionFailed = "SENTINEL.EXECUTION_FAILED";
        public const string ComplianceHoldApplied = "COMPLIANCE.HOLD_APPLIED";
        public const string ComplianceHoldReleased = "COMPLIANCE.HOLD_RELEASED";
        public const string KrptTriggerActivated = "KRPT.TRIGGER_ACTIVATED";
        public const string BankAckReceived = "BANK.ACK_RECEIVED";
        public const string FundsVisible = "FUNDS.VISIBLE";
        public const string FundsSpendable = "FUNDS.SPENDABLE";
    }

    /// <summary>
    /// Severity level string constants.
    /// </summary>
    public static class Severity
    {
        public const string Info = "INFO";
        public const string Warn = "WARN";
        public const string Critical = "CRITICAL";
    }

    /// <summary>
    /// Case state string constants.
    /// </summary>
    public static class CaseStates
    {
        public const string Open = "OPEN";
        public const string AwaitingTrace = "AWAITING_TRACE";
        public const string AwaitingApproval = "AWAITING_APPROVAL";
        public const string Approved = "APPROVED";
        public const string Executing = "EXECUTING";
        public const string Resolved = "RESOLVED";
        public const string Rejected = "REJECTED";
        public const string Expired = "EXPIRED";
        public const string Cancelled = "CANCELLED";
    }

    /// <summary>
    /// Payment milestone string constants.
    /// </summary>
    public static class PaymentMilestones
    {
        public const string Executed = "EXECUTED";
        public const string Cleared = "CLEARED";
        public const string Received = "RECEIVED";
        public const string Posted = "POSTED";
        public const string Credited = "CREDITED";
        public const string Visible = "VISIBLE";
        public const string Spendable = "SPENDABLE";
    }

    /// <summary>
    /// RBAC role string constants mapped from Azure AD groups.
    /// </summary>
    public static class RbacRoles
    {
        public const string Operator = "OPERATOR";
        public const string ApproverTreasury = "APPROVER_TREASURY";
        public const string ApproverCompliance = "APPROVER_COMPLIANCE";
        public const string SentinelExecutor = "SENTINEL_EXECUTOR";
        public const string Admin = "ADMIN";
        public const string Viewer = "VIEWER";
    }

    /// <summary>
    /// Azure AD group names for RBAC mapping.
    /// </summary>
    public static class AadGroups
    {
        public const string TreasuryExecApprovers = "Treasury Exec Approvers";
        public const string ComplianceExecApprovers = "Compliance Exec Approvers";
        public const string KoreNetOpsOperators = "KoreNet Ops Operators";
        public const string SentinelUsers = "Sentinel Users";
        public const string KoreNetAdmins = "KoreNet Admins";
    }

    /// <summary>
    /// Approval status string constants.
    /// </summary>
    public static class ApprovalStatuses
    {
        public const string Pending = "PENDING";
        public const string Approved = "APPROVED";
        public const string Rejected = "REJECTED";
        public const string Expired = "EXPIRED";
    }

    /// <summary>
    /// Action type string constants.
    /// </summary>
    public static class ActionTypes
    {
        public const string Trace = "trace";
        public const string Escalate = "escalate";
        public const string Approve = "approve";
        public const string Reject = "reject";
        public const string Execute = "execute";
        public const string Release = "release";
        public const string Case = "case";
    }

    /// <summary>
    /// Default channel names.
    /// </summary>
    public static class DefaultChannels
    {
        public const string KoreNetOps = "#korenet-ops";
        public const string KoreNetGbcc = "#korenet-gbcc";
        public const string KoreNetErrors = "#korenet-errors";
        public const string KoreNetPaymentMirror = "#korenet-paymentmirror";
        public const string KoreNetTreasury = "#korenet-treasury";
        public const string KoreNetCompliance = "#korenet-compliance";
        public const string BankEscalations = "#bank-escalations";
        public const string BankEscalationsFnb = "#bank-escalations-fnb";
        public const string BankEscalationsCapitec = "#bank-escalations-capitec";
        public const string BankEscalationsAbsa = "#bank-escalations-absa";
        public const string BankEscalationsStandardBank = "#bank-escalations-standardbank";
        public const string BankEscalationsNedbank = "#bank-escalations-nedbank";
    }

    /// <summary>
    /// Bank identifier string constants.
    /// </summary>
    public static class Banks
    {
        public const string FNB = "FNB";
        public const string Capitec = "CAPITEC";
        public const string ABSA = "ABSA";
        public const string StandardBank = "STANDARDBANK";
        public const string Nedbank = "NEDBANK";
        public const string Investec = "INVESTEC";
        public const string TymeBank = "TYMEBANK";
        public const string DiscoveryBank = "DISCOVERYBANK";
        public const string AfricanBank = "AFRICANBANK";
        public const string BidvestBank = "BIDVESTBANK";
        public const string Other = "OTHER";
    }

    /// <summary>
    /// Card token configuration constants.
    /// </summary>
    public static class CardToken
    {
        public const int DefaultTtlSeconds = 3600;
        public const int MaxTtlSeconds = 86400;
        public const int MinTtlSeconds = 300;
        public const int NonceLength = 32;
        public const int CurrentVersion = 1;
    }

    /// <summary>
    /// Approval policy constants.
    /// </summary>
    public static class ApprovalPolicy
    {
        public const int DefaultRequiredApprovers = 2;
        public const int MinRequiredApprovers = 1;
        public const int MaxRequiredApprovers = 5;
        public const int DefaultExpirationHours = 24;
    }

    /// <summary>
    /// Service Bus topic/queue names.
    /// </summary>
    public static class ServiceBusTopics
    {
        public const string TeamsEvents = "korenet-teams-events";
        public const string TeamsCases = "korenet-teams-cases";
        public const string TeamsApprovals = "korenet-teams-approvals";
        public const string TeamsEscalations = "korenet-teams-escalations";
    }

    /// <summary>
    /// Blob storage container names.
    /// </summary>
    public static class StorageContainers
    {
        public const string EscalationPacks = "escalation-packs";
        public const string TraceBundles = "trace-bundles";
        public const string AuditLogs = "teams-audit-logs";
    }

    /// <summary>
    /// LICK signature configuration constants.
    /// </summary>
    public static class LickConfig
    {
        public const string BaseUrl = "https://lick.korenet.cloud";
        public const int DefaultTimeoutSeconds = 30;
        public const int TimestampWindowSeconds = 300;
    }

    /// <summary>
    /// Message formatting constants.
    /// </summary>
    public static class MessageFormat
    {
        public const int MaxMessageLines = 25;
        public const int MaxSummaryLength = 500;
        public const int AccountNumberVisibleDigits = 4;
    }

    /// <summary>
    /// Channel category constants.
    /// </summary>
    public static class ChannelCategories
    {
        public const string Operations = "OPERATIONS";
        public const string Gbcc = "GBCC";
        public const string Errors = "ERRORS";
        public const string PaymentMirror = "PAYMENT_MIRROR";
        public const string Treasury = "TREASURY";
        public const string Compliance = "COMPLIANCE";
        public const string BankEscalations = "BANK_ESCALATIONS";
        public const string BankSpecific = "BANK_SPECIFIC";
        public const string General = "GENERAL";
    }

    /// <summary>
    /// Audit action categories.
    /// </summary>
    public static class AuditCategories
    {
        public const string Case = "CASE";
        public const string Approval = "APPROVAL";
        public const string Execution = "EXECUTION";
        public const string Trace = "TRACE";
        public const string Escalation = "ESCALATION";
        public const string Message = "MESSAGE";
        public const string Card = "CARD";
        public const string Rbac = "RBAC";
        public const string System = "SYSTEM";
    }
}
