using System;
using System.Collections.Generic;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace Common.Fabric.GAPA
{
    /// <summary>
    /// Post-Certificate Execution Layer (PCEL) Models
    /// Implements automated local bank posting actions after Global Final Release Certificate issuance.
    /// Version: 7.7.7
    /// </summary>

    #region Enums

    /// <summary>
    /// Type of posting instruction to execute.
    /// </summary>
    public enum PostingInstructionType
    {
        RELEASE_SUSPENSE,
        POST_TO_CUSTOMER_ACCOUNT,
        CLOSE_MIRROR_ENTRY,
        MANUAL_CREDIT_IF_REQUIRED
    }

    /// <summary>
    /// Execution path for bank-side actions.
    /// </summary>
    public enum BankExecutionPath
    {
        TREASURY_TRANSFER,
        INTERNAL_JOURNAL,
        MANUAL_CREDIT,
        NOSTRO_VOSTRO_RELEASE
    }

    /// <summary>
    /// Execution flag indicating approval requirements.
    /// </summary>
    public enum ExecutionFlag
    {
        AUTO_EXECUTABLE,
        OPS_APPROVAL_REQUIRED
    }

    /// <summary>
    /// State of local posting execution.
    /// </summary>
    public enum LocalPostingExecutionState
    {
        PENDING,
        ACKNOWLEDGED,
        POSTED,
        FAILED,
        ESCALATED
    }

    /// <summary>
    /// Dispatch target for posting instructions.
    /// </summary>
    public enum DispatchTarget
    {
        TREASURY_OPS_QUEUE,
        SENTINEL_OPERATOR_CONSOLE,
        BANK_API,
        SECURE_EMAIL,
        SWIFT_MT199
    }

    /// <summary>
    /// Escalation level for SLA breaches.
    /// </summary>
    public enum EscalationLevel
    {
        NONE,
        SENIOR_OPS,
        SENTINEL_PRIORITY_QUEUE,
        COMPLIANCE_SUPERVISOR,
        TREASURY_SUPERVISOR
    }

    #endregion

    #region Entities

    /// <summary>
    /// Posting Instruction Entity
    /// Created automatically after Global Final Release Certificate issuance.
    /// Contains all information needed for local bank posting.
    /// </summary>
    [Table("posting_instructions")]
    public class PostingInstructionEntity
    {
        [Key]
        [Column("id")]
        public Guid Id { get; set; }

        [Required]
        [Column("instruction_id")]
        [MaxLength(100)]
        public string InstructionId { get; set; } = string.Empty;

        [Required]
        [Column("certificate_id")]
        [MaxLength(100)]
        public string CertificateId { get; set; } = string.Empty;

        [Required]
        [Column("global_confirmation_hash")]
        [MaxLength(128)]
        public string GlobalConfirmationHash { get; set; } = string.Empty;

        [Required]
        [Column("global_operation_id")]
        [MaxLength(100)]
        public string GlobalOperationId { get; set; } = string.Empty;

        [Column("uetr")]
        [MaxLength(36)]
        public string? Uetr { get; set; }

        [Column("kore_id")]
        [MaxLength(34)]
        public string? KoreId { get; set; }

        [Required]
        [Column("beneficiary_bank")]
        [MaxLength(200)]
        public string BeneficiaryBank { get; set; } = string.Empty;

        [Column("beneficiary_bank_bic")]
        [MaxLength(11)]
        public string? BeneficiaryBankBic { get; set; }

        [Required]
        [Column("beneficiary_account")]
        [MaxLength(100)]
        public string BeneficiaryAccount { get; set; } = string.Empty;

        [Required]
        [Column("beneficiary_name")]
        [MaxLength(200)]
        public string BeneficiaryName { get; set; } = string.Empty;

        [Required]
        [Column("amount")]
        public decimal Amount { get; set; }

        [Required]
        [Column("currency")]
        [MaxLength(10)]
        public string Currency { get; set; } = string.Empty;

        [Required]
        [Column("value_date")]
        public DateTime ValueDate { get; set; }

        [Required]
        [Column("instruction_type")]
        [MaxLength(50)]
        public string InstructionType { get; set; } = PostingInstructionType.POST_TO_CUSTOMER_ACCOUNT.ToString();

        [Required]
        [Column("execution_path")]
        [MaxLength(50)]
        public string ExecutionPath { get; set; } = BankExecutionPath.TREASURY_TRANSFER.ToString();

        [Required]
        [Column("execution_flag")]
        [MaxLength(50)]
        public string ExecutionFlag { get; set; } = GAPA.ExecutionFlag.AUTO_EXECUTABLE.ToString();

        [Column("ops_message")]
        [MaxLength(2000)]
        public string? OpsMessage { get; set; }

        [Column("reference_line")]
        [MaxLength(500)]
        public string? ReferenceLine { get; set; }

        [Column("issuing_bank")]
        [MaxLength(200)]
        public string? IssuingBank { get; set; }

        [Column("issuing_bank_bic")]
        [MaxLength(11)]
        public string? IssuingBankBic { get; set; }

        [Column("nostro_account")]
        [MaxLength(100)]
        public string? NostroAccount { get; set; }

        [Column("vostro_account")]
        [MaxLength(100)]
        public string? VostroAccount { get; set; }

        [Column("suspense_account")]
        [MaxLength(100)]
        public string? SuspenseAccount { get; set; }

        [Column("mirror_entry_ref")]
        [MaxLength(100)]
        public string? MirrorEntryRef { get; set; }

        [Column("idempotency_key")]
        [MaxLength(100)]
        public string? IdempotencyKey { get; set; }

        [Column("dispatch_targets")]
        public string? DispatchTargetsJson { get; set; }

        [Column("metadata")]
        public string? Metadata { get; set; }

        [Required]
        [Column("created_at")]
        public DateTime CreatedAt { get; set; }

        [Column("dispatched_at")]
        public DateTime? DispatchedAt { get; set; }

        [Column("row_version")]
        [Timestamp]
        public byte[]? RowVersion { get; set; }
    }

    /// <summary>
    /// Local Posting Execution Entity
    /// Tracks the execution state of a posting instruction.
    /// </summary>
    [Table("local_posting_executions")]
    public class LocalPostingExecutionEntity
    {
        [Key]
        [Column("id")]
        public Guid Id { get; set; }

        [Required]
        [Column("execution_id")]
        [MaxLength(100)]
        public string ExecutionId { get; set; } = string.Empty;

        [Required]
        [Column("instruction_id")]
        [MaxLength(100)]
        public string InstructionId { get; set; } = string.Empty;

        [Required]
        [Column("certificate_id")]
        [MaxLength(100)]
        public string CertificateId { get; set; } = string.Empty;

        [Required]
        [Column("global_operation_id")]
        [MaxLength(100)]
        public string GlobalOperationId { get; set; } = string.Empty;

        [Required]
        [Column("state")]
        [MaxLength(50)]
        public string State { get; set; } = LocalPostingExecutionState.PENDING.ToString();

        [Column("acknowledged_at")]
        public DateTime? AcknowledgedAt { get; set; }

        [Column("acknowledged_by")]
        [MaxLength(200)]
        public string? AcknowledgedBy { get; set; }

        [Column("posted_at")]
        public DateTime? PostedAt { get; set; }

        [Column("posted_by")]
        [MaxLength(200)]
        public string? PostedBy { get; set; }

        [Column("bank_reference")]
        [MaxLength(100)]
        public string? BankReference { get; set; }

        [Column("journal_id")]
        [MaxLength(100)]
        public string? JournalId { get; set; }

        [Column("posting_confirmation_hash")]
        [MaxLength(128)]
        public string? PostingConfirmationHash { get; set; }

        [Column("failed_at")]
        public DateTime? FailedAt { get; set; }

        [Column("failure_reason")]
        [MaxLength(1000)]
        public string? FailureReason { get; set; }

        [Column("retry_count")]
        public int RetryCount { get; set; } = 0;

        [Column("max_retries")]
        public int MaxRetries { get; set; } = 3;

        [Required]
        [Column("sla_minutes")]
        public int SlaMinutes { get; set; } = 30;

        [Column("sla_deadline")]
        public DateTime? SlaDeadline { get; set; }

        [Column("escalation_level")]
        [MaxLength(50)]
        public string EscalationLevel { get; set; } = GAPA.EscalationLevel.NONE.ToString();

        [Column("escalated_at")]
        public DateTime? EscalatedAt { get; set; }

        [Column("escalation_note")]
        [MaxLength(2000)]
        public string? EscalationNote { get; set; }

        [Column("customer_visibility_released")]
        public bool CustomerVisibilityReleased { get; set; } = false;

        [Column("customer_visibility_released_at")]
        public DateTime? CustomerVisibilityReleasedAt { get; set; }

        [Column("ledger_flags_updated")]
        public bool LedgerFlagsUpdated { get; set; } = false;

        [Column("ledger_flags_updated_at")]
        public DateTime? LedgerFlagsUpdatedAt { get; set; }

        [Column("trace_id")]
        [MaxLength(100)]
        public string? TraceId { get; set; }

        [Column("metadata")]
        public string? Metadata { get; set; }

        [Required]
        [Column("created_at")]
        public DateTime CreatedAt { get; set; }

        [Column("updated_at")]
        public DateTime? UpdatedAt { get; set; }

        [Column("row_version")]
        [Timestamp]
        public byte[]? RowVersion { get; set; }
    }

    #endregion

    #region Request/Response Models

    /// <summary>
    /// Request to trigger post-certificate execution.
    /// Can be called via Logic App or Sentinel.
    /// </summary>
    public class PostCertificateExecutionRequest
    {
        [Required]
        public string CertificateId { get; set; } = string.Empty;

        public bool ForcePosting { get; set; } = false;

        public bool NotifyBank { get; set; } = true;

        public int SlaMinutes { get; set; } = 30;

        public string? RequestedBy { get; set; }

        public string? CorrelationId { get; set; }

        public Dictionary<string, object> Metadata { get; set; } = new();
    }

    /// <summary>
    /// Result of post-certificate execution.
    /// </summary>
    public class PostCertificateExecutionResult
    {
        public bool Success { get; set; }

        public string CertificateId { get; set; } = string.Empty;

        public string? InstructionId { get; set; }

        public string? ExecutionId { get; set; }

        public LocalPostingExecutionState State { get; set; }

        public string? ErrorCode { get; set; }

        public string? ErrorMessage { get; set; }

        public DateTime ExecutedAt { get; set; }

        public string? TraceId { get; set; }

        public List<string> DispatchedTo { get; set; } = new();

        public Dictionary<string, object> Metadata { get; set; } = new();
    }

    /// <summary>
    /// Validation result for certificate before posting.
    /// </summary>
    public class CertificateValidationResult
    {
        public bool IsValid { get; set; }

        public string CertificateId { get; set; } = string.Empty;

        public bool LickAuthenticated { get; set; }

        public bool UvVerified { get; set; }

        public bool OmniVisionVerified { get; set; }

        public bool ReconciliationComplete { get; set; }

        public List<string> ValidationErrors { get; set; } = new();

        public DateTime ValidatedAt { get; set; }
    }

    /// <summary>
    /// Request to acknowledge a posting instruction.
    /// </summary>
    public class PostingAcknowledgementRequest
    {
        [Required]
        public string ExecutionId { get; set; } = string.Empty;

        [Required]
        public string AcknowledgedBy { get; set; } = string.Empty;

        public string? Notes { get; set; }
    }

    /// <summary>
    /// Request to confirm posting completion.
    /// </summary>
    public class PostingConfirmationRequest
    {
        [Required]
        public string ExecutionId { get; set; } = string.Empty;

        [Required]
        public string PostedBy { get; set; } = string.Empty;

        public string? BankReference { get; set; }

        public string? JournalId { get; set; }

        public string? Notes { get; set; }
    }

    /// <summary>
    /// Request to mark posting as failed.
    /// </summary>
    public class PostingFailureRequest
    {
        [Required]
        public string ExecutionId { get; set; } = string.Empty;

        [Required]
        public string FailureReason { get; set; } = string.Empty;

        public bool Retry { get; set; } = false;
    }

    /// <summary>
    /// Status response for a posting execution.
    /// </summary>
    public class PostingExecutionStatusResponse
    {
        public string ExecutionId { get; set; } = string.Empty;

        public string InstructionId { get; set; } = string.Empty;

        public string CertificateId { get; set; } = string.Empty;

        public LocalPostingExecutionState State { get; set; }

        public string StateDescription { get; set; } = string.Empty;

        public DateTime CreatedAt { get; set; }

        public DateTime? AcknowledgedAt { get; set; }

        public DateTime? PostedAt { get; set; }

        public DateTime? SlaDeadline { get; set; }

        public bool SlaBreached { get; set; }

        public EscalationLevel EscalationLevel { get; set; }

        public bool CustomerVisibilityReleased { get; set; }

        public PostingInstructionEntity? Instruction { get; set; }
    }

    #endregion

    #region Event Models

    /// <summary>
    /// Event raised when Global Final Release is completed.
    /// </summary>
    public class GlobalFinalReleaseCompletedEvent
    {
        // PRODUCTION: ID generation requires real KoreID service integration
        _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
        throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");

        public string EventType { get; set; } = "GlobalFinalReleaseCompleted";

        public DateTime Timestamp { get; set; } = DateTime.UtcNow;

        public string CertificateId { get; set; } = string.Empty;

        public string GlobalOperationId { get; set; } = string.Empty;

        public string FinalConfirmationHash { get; set; } = string.Empty;

        public SystemClearanceCertificateEntity? Certificate { get; set; }
    }

    /// <summary>
    /// Event raised when local posting is required.
    /// </summary>
    public class LocalPostingRequiredEvent
    {
        // PRODUCTION: ID generation requires real KoreID service integration
        _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
        throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");

        public string EventType { get; set; } = "LocalPostingRequired";

        public DateTime Timestamp { get; set; } = DateTime.UtcNow;

        public string InstructionId { get; set; } = string.Empty;

        public string CertificateId { get; set; } = string.Empty;

        public string GlobalOperationId { get; set; } = string.Empty;

        public PostingInstructionEntity? Instruction { get; set; }

        public List<DispatchTarget> DispatchTargets { get; set; } = new();
    }

    /// <summary>
    /// Event raised when local posting is confirmed.
    /// </summary>
    public class LocalPostingConfirmedEvent
    {
        // PRODUCTION: ID generation requires real KoreID service integration
        _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
        throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");

        public string EventType { get; set; } = "LocalPostingConfirmed";

        public DateTime Timestamp { get; set; } = DateTime.UtcNow;

        public string ExecutionId { get; set; } = string.Empty;

        public string InstructionId { get; set; } = string.Empty;

        public string CertificateId { get; set; } = string.Empty;

        public string GlobalOperationId { get; set; } = string.Empty;

        public string? BankReference { get; set; }

        public string? JournalId { get; set; }

        public string? PostingConfirmationHash { get; set; }

        public DateTime PostedAt { get; set; }

        public string PostedBy { get; set; } = string.Empty;
    }

    /// <summary>
    /// Event raised when SLA is breached and escalation is triggered.
    /// </summary>
    public class PostingEscalationEvent
    {
        // PRODUCTION: ID generation requires real KoreID service integration
        _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
        throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");

        public string EventType { get; set; } = "PostingEscalation";

        public DateTime Timestamp { get; set; } = DateTime.UtcNow;

        public string ExecutionId { get; set; } = string.Empty;

        public string InstructionId { get; set; } = string.Empty;

        public string CertificateId { get; set; } = string.Empty;

        public EscalationLevel EscalationLevel { get; set; }

        public string EscalationNote { get; set; } = string.Empty;

        public int SlaMinutes { get; set; }

        public DateTime SlaDeadline { get; set; }

        public TimeSpan OverdueBy { get; set; }
    }

    #endregion

    #region Ops Dispatch Models

    /// <summary>
    /// Ops dispatch message for treasury operations.
    /// </summary>
    public class TreasuryOpsDispatchMessage
    {
        // PRODUCTION: ID generation requires real KoreID service integration
        _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
        throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");

        public string InstructionId { get; set; } = string.Empty;

        public string CertificateId { get; set; } = string.Empty;

        public DateTime GeneratedAt { get; set; } = DateTime.UtcNow;

        public string Priority { get; set; } = "HIGH";

        public string Subject { get; set; } = string.Empty;

        public string Body { get; set; } = string.Empty;

        public PostingInstructionEntity? Instruction { get; set; }

        public List<string> RequiredActions { get; set; } = new();

        public string? CallbackUrl { get; set; }

        public int SlaMinutes { get; set; }

        public DateTime SlaDeadline { get; set; }
    }

    /// <summary>
    /// Sentinel action for executing local posting.
    /// </summary>
    public class SentinelExecuteLocalPostingAction
    {
        public string ActionType { get; set; } = "EXECUTE_LOCAL_POSTING";

        // PRODUCTION: ID generation requires real KoreID service integration
        _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
        throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");

        public DateTime Timestamp { get; set; } = DateTime.UtcNow;

        public string InstructionId { get; set; } = string.Empty;

        public string CertificateId { get; set; } = string.Empty;

        public string ExecutionId { get; set; } = string.Empty;

        public bool ForcePost { get; set; } = false;

        public string? AuthorizedBy { get; set; }

        public string? AuthorizationSignature { get; set; }

        public Dictionary<string, object> Parameters { get; set; } = new();
    }

    #endregion

    #region Bank Action Matrix

    /// <summary>
    /// Bank action matrix entry for determining execution path.
    /// </summary>
    public class BankActionMatrixEntry
    {
        public string BankCode { get; set; } = string.Empty;

        public string BankName { get; set; } = string.Empty;

        public string Country { get; set; } = string.Empty;

        public BankExecutionPath DefaultExecutionPath { get; set; }

        public ExecutionFlag DefaultExecutionFlag { get; set; }

        public bool SupportsAutoPosting { get; set; }

        public bool RequiresDualControl { get; set; }

        public List<string> SupportedRails { get; set; } = new();

        public string? ApiEndpoint { get; set; }

        public string? SwiftBic { get; set; }

        public Dictionary<string, object> Configuration { get; set; } = new();
    }

    #endregion
}
