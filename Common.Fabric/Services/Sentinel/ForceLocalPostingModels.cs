using System;
using System.Collections.Generic;
using System.ComponentModel.DataAnnotations;

namespace Common.Fabric.Services.Sentinel
{
    /// <summary>
    /// FORCE_LOCAL_POSTING_EXECUTION Sentinel Action Models
    /// Version: 7.7.7
    /// 
    /// This action is invoked manually or automatically when funds are globally released
    /// but not locally posted to the beneficiary account.
    /// </summary>

    #region Enums

    /// <summary>
    /// Certificate status for posting validation.
    /// </summary>
    public enum CertificateStatus
    {
        PENDING,
        GLOBAL_RELEASE_INITIATED,
        GLOBAL_FINAL_RELEASE,
        LOCAL_POSTING_PENDING,
        LOCAL_POSTING_COMPLETE,
        RECONCILED,
        FAILED,
        CANCELLED
    }

    /// <summary>
    /// LICK authentication status.
    /// </summary>
    public enum LickAuthenticationStatus
    {
        PENDING,
        AUTHENTICATED,
        FAILED,
        EXPIRED,
        REVOKED
    }

    /// <summary>
    /// Universal Verification status.
    /// </summary>
    public enum UVStatus
    {
        PENDING,
        VERIFIED,
        FAILED,
        REQUIRES_REVIEW
    }

    /// <summary>
    /// Reconciliation status.
    /// </summary>
    public enum ReconciliationStatus
    {
        PENDING,
        IN_PROGRESS,
        COMPLETE,
        FAILED,
        PARTIAL
    }

    /// <summary>
    /// Execution state for force posting.
    /// </summary>
    public enum ForcePostingExecutionState
    {
        INITIATED,
        PRE_CHECKS_RUNNING,
        PRE_CHECKS_PASSED,
        PRE_CHECKS_FAILED,
        POSTING_INSTRUCTION_GENERATED,
        FORCE_POSTING_REQUESTED,
        DISPATCHED_TO_TREASURY,
        DISPATCHED_TO_SENTINEL,
        DISPATCHED_TO_BANK,
        AWAITING_ACK,
        ACK_RECEIVED,
        POSTED,
        ESCALATED,
        FAILED,
        COMPLETED
    }

    /// <summary>
    /// Sentinel user roles for authorization.
    /// </summary>
    public enum SentinelUserRole
    {
        SentinelOperator = 1,
        SentinelAnalyst = 2,
        TreasuryOperator = 3,
        TreasurySupervisor = 4,
        TreasuryManager = 5,
        ComplianceOfficer = 6,
        SystemAdministrator = 7,
        SovereignAuthority = 8,
        SuperAdmin = 9
    }

    /// <summary>
    /// Dispatch channel for posting instructions.
    /// </summary>
    public enum DispatchChannel
    {
        TREASURY_OPS_QUEUE,
        SENTINEL_PRIORITY_CONSOLE,
        BANK_API,
        SECURE_EMAIL,
        MT199,
        SWIFT_GPI
    }

    #endregion

    #region Request/Response Models

    /// <summary>
    /// Trigger input for FORCE_LOCAL_POSTING_EXECUTION action.
    /// </summary>
    public class ForceLocalPostingRequest
    {
        [Required]
        public string CertificateId { get; set; } = string.Empty;

        [Required]
        public bool Force { get; set; } = true;

        [Required]
        public string Reason { get; set; } = "Post-certificate funds not visible to beneficiary";

        public int SlaMinutes { get; set; } = 15;

        public string? RequestedBy { get; set; }

        public string? CorrelationId { get; set; }

        public Dictionary<string, object> Metadata { get; set; } = new();
    }

    /// <summary>
    /// Result from FORCE_LOCAL_POSTING_EXECUTION action.
    /// </summary>
    public class ForceLocalPostingResult
    {
        public bool Success { get; set; }
        public string ExecutionId { get; set; } = string.Empty;
        public string CertificateId { get; set; } = string.Empty;
        public ForcePostingExecutionState State { get; set; }
        public string PostingInstructionId { get; set; } = string.Empty;
        public DateTime InitiatedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
        public TimeSpan? Duration { get; set; }
        public DateTime SlaDeadline { get; set; }
        public bool SlaBreached { get; set; }
        public string? ErrorCode { get; set; }
        public string? ErrorMessage { get; set; }
        public List<string> DispatchedChannels { get; set; } = new();
        public List<ForcePostingEvent> EventTimeline { get; set; } = new();
        public PostingAcknowledgment? Acknowledgment { get; set; }
        public EscalationRecord? Escalation { get; set; }
        public ForcePostingAuditRecord AuditRecord { get; set; } = new();
        public Dictionary<string, object> Metadata { get; set; } = new();
    }

    #endregion

    #region Certificate Models

    /// <summary>
    /// Certificate record for posting validation.
    /// </summary>
    public class PostingCertificate
    {
        public string CertificateId { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public string UETR { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public CertificateStatus Status { get; set; }
        public LickAuthenticationStatus LickStatus { get; set; }
        public UVStatus UvStatus { get; set; }
        public ReconciliationStatus ReconciliationStatus { get; set; }
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string BeneficiaryName { get; set; } = string.Empty;
        public string BeneficiaryAccount { get; set; } = string.Empty;
        public string BeneficiaryBank { get; set; } = string.Empty;
        public string BeneficiaryBic { get; set; } = string.Empty;
        public DateTime GlobalReleaseAt { get; set; }
        public DateTime? LocalPostingAt { get; set; }
        public string? PostingReference { get; set; }
        public string IssuingBank { get; set; } = string.Empty;
        public string IssuingBankBic { get; set; } = string.Empty;
        public string SourceAccount { get; set; } = string.Empty;
        public string VaultId { get; set; } = string.Empty;
        public string? EscrowContractAddress { get; set; }
        public string? LickSignature { get; set; }
        public string? UvSignature { get; set; }
        public DateTime CreatedAt { get; set; }
        public DateTime UpdatedAt { get; set; }
        public Dictionary<string, object> Metadata { get; set; } = new();
    }

    /// <summary>
    /// Pre-check validation result.
    /// </summary>
    public class PreCheckResult
    {
        public bool IsValid { get; set; }
        public bool CertificateStatusValid { get; set; }
        public bool LickAuthenticated { get; set; }
        public bool UvVerified { get; set; }
        public bool ReconciliationComplete { get; set; }
        public bool UserAuthorized { get; set; }
        public string? UserRole { get; set; }
        public List<string> FailedChecks { get; set; } = new();
        public List<string> Warnings { get; set; } = new();
        public DateTime CheckedAt { get; set; } = DateTime.UtcNow;
    }

    #endregion

    #region Posting Instruction Models

    /// <summary>
    /// Posting instruction for force execution.
    /// </summary>
    public class PostingInstruction
    {
        public string InstructionId { get; set; } = string.Empty;
        public string CertificateId { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public string UETR { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public bool ForcedExecution { get; set; } = true;
        public string ForceReason { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public DateTime ValueDate { get; set; }
        public PostingBeneficiary Beneficiary { get; set; } = new();
        public PostingOriginator Originator { get; set; } = new();
        public string ReferenceLine { get; set; } = string.Empty;
        public string PurposeOfPayment { get; set; } = string.Empty;
        public int SlaMinutes { get; set; }
        public DateTime SlaDeadline { get; set; }
        public int Priority { get; set; } = 1;
        public List<DispatchChannel> DispatchChannels { get; set; } = new();
        public string? MT103Message { get; set; }
        public string? MT199Message { get; set; }
        public string? PACS008Message { get; set; }
        public string LickSignature { get; set; } = string.Empty;
        public string LickTimestamp { get; set; } = string.Empty;
        public string SignerId { get; set; } = string.Empty;
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
        public string CreatedBy { get; set; } = string.Empty;
        public Dictionary<string, object> Metadata { get; set; } = new();
    }

    /// <summary>
    /// Beneficiary details for posting instruction.
    /// </summary>
    public class PostingBeneficiary
    {
        public string Name { get; set; } = string.Empty;
        public string AccountNumber { get; set; } = string.Empty;
        public string BankName { get; set; } = string.Empty;
        public string BankBic { get; set; } = string.Empty;
        public string? BranchCode { get; set; }
        public string? Country { get; set; }
        public string? Address { get; set; }
    }

    /// <summary>
    /// Originator details for posting instruction.
    /// </summary>
    public class PostingOriginator
    {
        public string Name { get; set; } = string.Empty;
        public string AccountNumber { get; set; } = string.Empty;
        public string BankName { get; set; } = string.Empty;
        public string BankBic { get; set; } = string.Empty;
        public string? Country { get; set; }
        public string? Address { get; set; }
    }

    #endregion

    #region Dispatch Models

    /// <summary>
    /// Dispatch result for a specific channel.
    /// </summary>
    public class DispatchResult
    {
        public DispatchChannel Channel { get; set; }
        public bool Success { get; set; }
        public string? DispatchReference { get; set; }
        public DateTime DispatchedAt { get; set; }
        public string? ErrorMessage { get; set; }
        public Dictionary<string, object> Response { get; set; } = new();
    }

    /// <summary>
    /// Treasury ops queue dispatch payload.
    /// </summary>
    public class TreasuryOpsQueuePayload
    {
        public string QueueId { get; set; } = string.Empty;
        public string InstructionId { get; set; } = string.Empty;
        public int Priority { get; set; }
        public bool ForcedExecution { get; set; }
        public string ForceReason { get; set; } = string.Empty;
        public PostingInstruction Instruction { get; set; } = new();
        public DateTime EnqueuedAt { get; set; } = DateTime.UtcNow;
        public DateTime SlaDeadline { get; set; }
        public List<string> RequiredApprovers { get; set; } = new();
    }

    /// <summary>
    /// Sentinel priority console dispatch payload.
    /// </summary>
    public class SentinelConsolePayload
    {
        public string AlertId { get; set; } = string.Empty;
        public string InstructionId { get; set; } = string.Empty;
        public string AlertType { get; set; } = "FORCE_LOCAL_POSTING";
        public int Severity { get; set; } = 1;
        public bool ForcedExecution { get; set; }
        public string ForceReason { get; set; } = string.Empty;
        public PostingInstruction Instruction { get; set; } = new();
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
        public DateTime SlaDeadline { get; set; }
        public string AssignedTo { get; set; } = string.Empty;
    }

    /// <summary>
    /// Bank notification payload (API/secure email/MT199).
    /// </summary>
    public class BankNotificationPayload
    {
        public string NotificationId { get; set; } = string.Empty;
        public string InstructionId { get; set; } = string.Empty;
        public DispatchChannel Channel { get; set; }
        public string RecipientBank { get; set; } = string.Empty;
        public string RecipientBic { get; set; } = string.Empty;
        public string Subject { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
        public string? MT199Content { get; set; }
        public PostingInstruction Instruction { get; set; } = new();
        public DateTime SentAt { get; set; } = DateTime.UtcNow;
        public DateTime SlaDeadline { get; set; }
    }

    #endregion

    #region Acknowledgment Models

    /// <summary>
    /// Posting acknowledgment from bank/system.
    /// </summary>
    public class PostingAcknowledgment
    {
        public string AckId { get; set; } = string.Empty;
        public string InstructionId { get; set; } = string.Empty;
        public string CertificateId { get; set; } = string.Empty;
        public bool Success { get; set; }
        public string AckType { get; set; } = string.Empty;
        public string AckSource { get; set; } = string.Empty;
        public string? BankReference { get; set; }
        public string? PostingReference { get; set; }
        public DateTime ReceivedAt { get; set; }
        public string? ErrorCode { get; set; }
        public string? ErrorMessage { get; set; }
        public Dictionary<string, object> AckData { get; set; } = new();
    }

    #endregion

    #region Escalation Models

    /// <summary>
    /// Escalation record when ACK not received within SLA.
    /// </summary>
    public class EscalationRecord
    {
        public string EscalationId { get; set; } = string.Empty;
        public string InstructionId { get; set; } = string.Empty;
        public string CertificateId { get; set; } = string.Empty;
        public string EscalationReason { get; set; } = string.Empty;
        public int EscalationLevel { get; set; } = 1;
        public DateTime EscalatedAt { get; set; }
        public DateTime OriginalSlaDeadline { get; set; }
        public int SlaBreachMinutes { get; set; }
        public List<string> NotifiedParties { get; set; } = new();
        public List<EscalationAction> Actions { get; set; } = new();
        public string? Resolution { get; set; }
        public DateTime? ResolvedAt { get; set; }
        public string? ResolvedBy { get; set; }
    }

    /// <summary>
    /// Action taken during escalation.
    /// </summary>
    public class EscalationAction
    {
        public string ActionId { get; set; } = string.Empty;
        public string ActionType { get; set; } = string.Empty;
        public string Description { get; set; } = string.Empty;
        public DateTime PerformedAt { get; set; }
        public string PerformedBy { get; set; } = string.Empty;
        public bool Success { get; set; }
        public string? Result { get; set; }
    }

    #endregion

    #region Event Models

    /// <summary>
    /// Event in the force posting execution timeline.
    /// </summary>
    public class ForcePostingEvent
    {
        // PRODUCTION: ID generation requires real KoreID service integration
        _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
        throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
        public string ExecutionId { get; set; } = string.Empty;
        public string EventType { get; set; } = string.Empty;
        public ForcePostingExecutionState State { get; set; }
        public DateTime Timestamp { get; set; } = DateTime.UtcNow;
        public bool Success { get; set; }
        public string? Message { get; set; }
        public string? ErrorCode { get; set; }
        public Dictionary<string, object> Details { get; set; } = new();
    }

    #endregion

    #region Audit Models

    /// <summary>
    /// Immutable audit record for force posting execution.
    /// </summary>
    public class ForcePostingAuditRecord
    {
        public string AuditId { get; set; } = string.Empty;
        public string ExecutionId { get; set; } = string.Empty;
        public string CertificateId { get; set; } = string.Empty;
        public string InstructionId { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public string UETR { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string RequestedBy { get; set; } = string.Empty;
        public string RequestedByRole { get; set; } = string.Empty;
        public string ForceReason { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string BeneficiaryName { get; set; } = string.Empty;
        public string BeneficiaryAccount { get; set; } = string.Empty;
        public string BeneficiaryBank { get; set; } = string.Empty;
        public PreCheckResult PreCheckResult { get; set; } = new();
        public List<DispatchResult> DispatchResults { get; set; } = new();
        public PostingAcknowledgment? Acknowledgment { get; set; }
        public EscalationRecord? Escalation { get; set; }
        public ForcePostingExecutionState FinalState { get; set; }
        public bool Success { get; set; }
        public DateTime InitiatedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
        public TimeSpan? Duration { get; set; }
        public int SlaMinutes { get; set; }
        public DateTime SlaDeadline { get; set; }
        public bool SlaBreached { get; set; }
        public string IdempotencyKey { get; set; } = string.Empty;
        public string ContentHash { get; set; } = string.Empty;
        public string PreviousHash { get; set; } = string.Empty;
        public string ChainHash { get; set; } = string.Empty;
        public string LickSignature { get; set; } = string.Empty;
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
        public Dictionary<string, object> Metadata { get; set; } = new();
    }

    #endregion

    #region Sentinel User Models

    /// <summary>
    /// Sentinel user for authorization validation.
    /// </summary>
    public class SentinelUser
    {
        public string UserId { get; set; } = string.Empty;
        public string Username { get; set; } = string.Empty;
        public string DisplayName { get; set; } = string.Empty;
        public string Email { get; set; } = string.Empty;
        public SentinelUserRole Role { get; set; }
        public bool IsActive { get; set; }
        public bool IsAuthorized { get; set; }
        public List<string> Permissions { get; set; } = new();
        public DateTime? LastActivityAt { get; set; }
    }

    /// <summary>
    /// User authorization result.
    /// </summary>
    public class UserAuthorizationResult
    {
        public bool IsAuthorized { get; set; }
        public string UserId { get; set; } = string.Empty;
        public SentinelUserRole Role { get; set; }
        public SentinelUserRole RequiredMinimumRole { get; set; }
        public string? ErrorMessage { get; set; }
    }

    #endregion
}
