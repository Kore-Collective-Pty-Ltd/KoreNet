using System;
using System.Collections.Generic;
using System.ComponentModel.DataAnnotations;

namespace Common.Fabric.Services.TreasuryTransfer
{
    /// <summary>
    /// Execution profile for treasury transfers.
    /// STANDARD: Normal validation and audit
    /// OMEGA_ULTRA: Strict validations, dual-control approval, maximum audit verbosity, mandatory pre/post snapshots
    /// CELESTIAL_QUANTUM: Same as OMEGA_ULTRA plus enhanced anomaly detection and global audit broadcast
    /// </summary>
    public enum ExecutionProfile
    {
        STANDARD,
        OMEGA_ULTRA,
        CELESTIAL_QUANTUM
    }

    /// <summary>
    /// Rail preference for treasury transfers.
    /// INTRABANK: Internal book transfer within same bank
    /// DOMESTIC: Local clearing (RTGS, ACH, etc.)
    /// SWIFT: International wire via SWIFT MT103
    /// </summary>
    public enum RailPreference
    {
        AUTO,
        INTRABANK,
        DOMESTIC,
        SWIFT
    }

    /// <summary>
    /// Status of a treasury transfer through the orchestration pipeline.
    /// </summary>
    public enum TreasuryTransferStatus
    {
        PENDING,
        VALIDATING,
        BENEFICIARY_CONFIRMATION,
        COMPLIANCE_CHECK,
        LICK_SIGNING,
        UV_PRECHECK,
        EXECUTING,
        AWAITING_ACK,
        LEDGER_WRITE,
        UV_POSTCHECK,
        LEDGER_SYNC,
        AUDIT_GENERATION,
        COMPLETED,
        FAILED,
        CANCELLED,
        MANUAL_INTERVENTION_REQUIRED
    }

    /// <summary>
    /// Beneficiary details for treasury transfer.
    /// </summary>
    public class TreasuryBeneficiary
    {
        [Required]
        public string Name { get; set; } = string.Empty;

        [Required]
        public string BankName { get; set; } = string.Empty;

        [Required]
        public string AccountType { get; set; } = "Current"; // Cheque/Current/Savings/etc

        [Required]
        public string AccountNumberOrIban { get; set; } = string.Empty;

        public string? BranchCodeOrSortCodeOrRouting { get; set; }

        public string? BranchName { get; set; }

        public string? BankBicSwift { get; set; }

        public string? BeneficiaryCountry { get; set; }

        public string? BeneficiaryAddress { get; set; }
    }

    /// <summary>
    /// Suspensive conditions for treasury transfer execution.
    /// </summary>
    public class SuspensiveConditions
    {
        public bool RequireAccountConfirmation { get; set; } = true;

        public bool RequireNameMatch { get; set; } = true;

        public bool AllowPartial { get; set; } = false;

        public int MaxRetries { get; set; } = 3;
    }

    /// <summary>
    /// Approval requirements for treasury transfer.
    /// </summary>
    public class ApprovalRequirements
    {
        public int RequiredApprovers { get; set; } = 2;

        public List<string> ApproverIds { get; set; } = new();

        /// <summary>
        /// When true, the transfer has been pre-approved and multi-signature validation is bypassed.
        /// Used for internal operations with UV LICK authentication.
        /// </summary>
        public bool PreApproved { get; set; } = false;

        /// <summary>
        /// When true, the transfer has been signed with UV LICK authentication.
        /// Enables auto-approval for internal operations.
        /// </summary>
        public bool UvLickSigned { get; set; } = false;
    }

    /// <summary>
    /// Orchestration options for treasury transfer execution.
    /// </summary>
    public class OrchestrationOptions
    {
        public bool EnableUV { get; set; } = true;
        public bool EnableLICK { get; set; } = true;
        public bool EnableOmniVision { get; set; } = true;
        public bool EnableGlobalAudit { get; set; } = false;
        public bool EnableKoreRouter { get; set; } = false;
        public bool EnableEscrowSmartContract { get; set; } = false;
        public List<string> GlobalBroadcastTargets { get; set; } = new();
        public bool AnomalyDetectionEnabled { get; set; } = false;
        public bool BlockchainAnchoringEnabled { get; set; } = false;
        public bool MultiSignatureRequired { get; set; } = false;
        public int MultiSignatureThreshold { get; set; } = 2;
        public bool ForcedLedgerMerge { get; set; } = false;
        public bool PreSnapshotMandatory { get; set; } = false;
        public bool PostSnapshotMandatory { get; set; } = false;
        
        /// <summary>
        /// When true, enables auto-approval for internal operations with UV LICK authentication.
        /// </summary>
        public bool AutoApprovalEnabled { get; set; } = false;
    }

    /// <summary>
    /// Compliance tags for treasury transfer.
    /// </summary>
    public class ComplianceTags
    {
        [Required]
        public string PurposeOfPayment { get; set; } = string.Empty;

        public string? InvoiceOrCaseId { get; set; }

        public string? KycReference { get; set; }

        public bool AmlScreeningRequired { get; set; } = true;
    }

    /// <summary>
    /// Main request model for initiating a treasury transfer.
    /// </summary>
    public class TreasuryTransferRequest
    {
        [Required]
        public string IssuingBankName { get; set; } = string.Empty;

        [Required]
        public string IssuingBankCountry { get; set; } = string.Empty;

        [Required]
        public string IssuingBankTreasuryAccountRef { get; set; } = string.Empty;

        public RailPreference RailPreference { get; set; } = RailPreference.AUTO;

        [Required]
        [Range(0.01, double.MaxValue, ErrorMessage = "Amount must be greater than 0")]
        public decimal Amount { get; set; }

        [Required]
        [StringLength(3, MinimumLength = 3)]
        public string Currency { get; set; } = string.Empty;

        public DateTime ValueDate { get; set; } = DateTime.UtcNow.Date; // T+0 default

        [Required]
        public TreasuryBeneficiary Beneficiary { get; set; } = new();

        [Required]
        public string ReferenceLine { get; set; } = string.Empty;

        public SuspensiveConditions SuspensiveConditions { get; set; } = new();

        public ApprovalRequirements Approvals { get; set; } = new();

        public ComplianceTags ComplianceTags { get; set; } = new();

        public ExecutionProfile ExecutionProfile { get; set; } = ExecutionProfile.STANDARD;

        public string? CorrelationId { get; set; }

        public string? RequestedBy { get; set; }

        public Dictionary<string, object> Metadata { get; set; } = new();
    }

    /// <summary>
    /// Canonical treasury transfer instruction built from the request.
    /// </summary>
    public class TreasuryTransferInstruction
    {
        public string TransferId { get; set; } = string.Empty;
        public string CorrelationId { get; set; } = string.Empty;
        public string IdempotencyKey { get; set; } = string.Empty;

        public string IssuingBankName { get; set; } = string.Empty;
        public string IssuingBankCountry { get; set; } = string.Empty;
        public string IssuingBankTreasuryAccountRef { get; set; } = string.Empty;
        public string IssuingBankBic { get; set; } = string.Empty;

        public RailPreference DeterminedRail { get; set; }
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public DateTime ValueDate { get; set; }

        public TreasuryBeneficiary Beneficiary { get; set; } = new();
        public string ReferenceLine { get; set; } = string.Empty;

        public SuspensiveConditions SuspensiveConditions { get; set; } = new();
        public ApprovalRequirements Approvals { get; set; } = new();
        public ComplianceTags ComplianceTags { get; set; } = new();
        public OrchestrationOptions? OrchestrationOptions { get; set; }

        public ExecutionProfile ExecutionProfile { get; set; }
        public string RequestedBy { get; set; } = string.Empty;

        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
        public TreasuryTransferStatus Status { get; set; } = TreasuryTransferStatus.PENDING;

        public string? UETR { get; set; }
        public string? KoreId { get; set; }
        public string? BankReference { get; set; }
        public string? JournalId { get; set; }

        public Dictionary<string, object> Metadata { get; set; } = new();
    }

    /// <summary>
    /// Event in the treasury transfer timeline.
    /// </summary>
    public class TreasuryTransferEvent
    {
        public string EventId { get; set; } = string.Empty;
        public string TransferId { get; set; } = string.Empty;
        public string EventType { get; set; } = string.Empty;
        public string Step { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; } = DateTime.UtcNow;
        public bool Success { get; set; }
        public string? Message { get; set; }
        public string? ErrorCode { get; set; }
        public Dictionary<string, object> Details { get; set; } = new();
        public string? PayloadHash { get; set; }
    }

    /// <summary>
    /// Pre/post visibility snapshot from OmniVision/UV.
    /// </summary>
    public class VisibilitySnapshot
    {
        public string SnapshotId { get; set; } = string.Empty;
        public string TransferId { get; set; } = string.Empty;
        public string SnapshotType { get; set; } = string.Empty; // PRE or POST
        public DateTime CapturedAt { get; set; } = DateTime.UtcNow;

        public decimal SourceBalance { get; set; }
        public decimal SourceAvailable { get; set; }
        public decimal SourcePending { get; set; }

        public string SourceApoState { get; set; } = string.Empty;
        public string LickStatus { get; set; } = string.Empty;

        public Dictionary<string, object> OmniVisionData { get; set; } = new();
        public Dictionary<string, object> UVData { get; set; } = new();

        public string SnapshotHash { get; set; } = string.Empty;
    }

    /// <summary>
    /// Audit artifact for treasury transfer.
    /// </summary>
    public class TreasuryTransferAuditArtifact
    {
        public string ArtifactId { get; set; } = string.Empty;
        public string TransferId { get; set; } = string.Empty;
        public string ArtifactType { get; set; } = string.Empty;
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

        public string ContentHash { get; set; } = string.Empty;
        public string PreviousHash { get; set; } = string.Empty;
        public string ChainHash { get; set; } = string.Empty;

        public string Content { get; set; } = string.Empty;
        public string SignedBy { get; set; } = string.Empty;
        public string Signature { get; set; } = string.Empty;
    }

    /// <summary>
    /// Execution receipt returned after treasury transfer completion.
    /// </summary>
    public class TreasuryTransferExecutionReceipt
    {
        public bool Success { get; set; }
        public string TransferId { get; set; } = string.Empty;
        public string CorrelationId { get; set; } = string.Empty;
        public TreasuryTransferStatus Status { get; set; }

        public string? UETR { get; set; }
        public string? KoreId { get; set; }
        public string? BankReference { get; set; }
        public string? JournalId { get; set; }

        public RailPreference ExecutedRail { get; set; }
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public DateTime ValueDate { get; set; }

        public DateTime InitiatedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
        public TimeSpan? Duration { get; set; }

        public List<TreasuryTransferEvent> EventTimeline { get; set; } = new();
        public VisibilitySnapshot? PreSnapshot { get; set; }
        public VisibilitySnapshot? PostSnapshot { get; set; }

        public string? SignedPayloadHash { get; set; }
        public string? AuditPackHash { get; set; }

        public string? ErrorMessage { get; set; }
        public string? ErrorCode { get; set; }

        public Dictionary<string, object> Metadata { get; set; } = new();
    }

    /// <summary>
    /// Validation result for treasury transfer request.
    /// </summary>
    public class TreasuryTransferValidationResult
    {
        public bool IsValid { get; set; }
        public string TransferId { get; set; } = string.Empty;
        public List<string> Errors { get; set; } = new();
        public List<string> Warnings { get; set; } = new();
        public RailPreference DeterminedRail { get; set; }
        public string IdempotencyKey { get; set; } = string.Empty;
        public bool IsDuplicate { get; set; }
        public DateTime ValidatedAt { get; set; } = DateTime.UtcNow;
    }

    /// <summary>
    /// Status response for treasury transfer query.
    /// </summary>
    public class TreasuryTransferStatusResponse
    {
        public string TransferId { get; set; } = string.Empty;
        public string CorrelationId { get; set; } = string.Empty;
        public TreasuryTransferStatus Status { get; set; }
        public string StatusDescription { get; set; } = string.Empty;

        public string? UETR { get; set; }
        public string? BankReference { get; set; }

        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;

        public DateTime CreatedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
        public DateTime LastUpdatedAt { get; set; }

        public List<TreasuryTransferEvent> RecentEvents { get; set; } = new();

        public string? ErrorMessage { get; set; }
        public bool RequiresManualIntervention { get; set; }
    }

    /// <summary>
    /// Bank Ops Note for manual execution fallback.
    /// </summary>
    public class BankOpsNote
    {
        public string NoteId { get; set; } = string.Empty;
        public string TransferId { get; set; } = string.Empty;
        public DateTime GeneratedAt { get; set; } = DateTime.UtcNow;

        public string IssuingBank { get; set; } = string.Empty;
        public string TreasuryAccountRef { get; set; } = string.Empty;

        public string BeneficiaryName { get; set; } = string.Empty;
        public string BeneficiaryBank { get; set; } = string.Empty;
        public string BeneficiaryAccount { get; set; } = string.Empty;
        public string? BeneficiaryBic { get; set; }

        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public DateTime ValueDate { get; set; }

        public string ReferenceLine { get; set; } = string.Empty;
        public string PurposeOfPayment { get; set; } = string.Empty;

        public RailPreference RecommendedRail { get; set; }
        public string Instructions { get; set; } = string.Empty;

        public List<string> RequiredApprovals { get; set; } = new();
        public List<string> ComplianceChecks { get; set; } = new();

        public string? MT103Template { get; set; }
        public string? PACS008Template { get; set; }

        public string GeneratedBy { get; set; } = "KoreCollective.TreasuryTransfer.Orchestrator";
    }

    /// <summary>
    /// KRPT trigger payload for Sentinel integration.
    /// </summary>
    public class KRPTTreasuryTransferTrigger
    {
        public string TriggerType { get; set; } = "KRPT.TreasuryTransfer.Execute.v1";
        public string TriggerId { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; } = DateTime.UtcNow;

        public TreasuryTransferRequest Request { get; set; } = new();

        public string LickSignature { get; set; } = string.Empty;
        public string LickTimestamp { get; set; } = string.Empty;
        public string SignerId { get; set; } = string.Empty;

        public string? CallbackUrl { get; set; }
        public int Priority { get; set; } = 1;
    }

    /// <summary>
    /// Result from beneficiary confirmation workflow.
    /// </summary>
    public class BeneficiaryConfirmationResult
    {
        public bool Success { get; set; }
        public bool AccountConfirmed { get; set; }
        public bool NameMatched { get; set; }
        public string? ConfirmationReference { get; set; }
        public string? MatchedName { get; set; }
        public decimal? MatchScore { get; set; }
        public DateTime ConfirmedAt { get; set; }
        public string? ErrorMessage { get; set; }
    }

    /// <summary>
    /// Result from compliance check workflow.
    /// </summary>
    public class ComplianceCheckResult
    {
        public bool Success { get; set; }
        public bool KycValid { get; set; }
        public bool AmlCleared { get; set; }
        public bool SanctionsCleared { get; set; }
        public string? ComplianceReference { get; set; }
        public string? RiskRating { get; set; }
        public List<string> Flags { get; set; } = new();
        public DateTime CheckedAt { get; set; }
        public string? ErrorMessage { get; set; }
    }

    /// <summary>
    /// Result from LICK signing workflow.
    /// </summary>
    public class LickSigningResult
    {
        public bool Success { get; set; }
        public string Signature { get; set; } = string.Empty;
        public string Timestamp { get; set; } = string.Empty;
        public string Nonce { get; set; } = string.Empty;
        public string SignerId { get; set; } = string.Empty;
        public string PayloadHash { get; set; } = string.Empty;
        public string SignatureAlgorithm { get; set; } = "HMAC-SHA256";
        public DateTime SignedAt { get; set; }
        public string? ErrorMessage { get; set; }
    }

    /// <summary>
    /// Result from bank connector execution.
    /// </summary>
    public class BankConnectorResult
    {
        public bool Success { get; set; }
        public string? BankReference { get; set; }
        public string? UETR { get; set; }
        public string? JournalId { get; set; }
        public string? MT103Message { get; set; }
        public string? PACS008Message { get; set; }
        public string? AcknowledgementMessage { get; set; }
        public DateTime ExecutedAt { get; set; }
        public string? ErrorMessage { get; set; }
        public string? ErrorCode { get; set; }
        public bool RequiresManualIntervention { get; set; }
        public BankOpsNote? OpsNote { get; set; }
    }

    /// <summary>
    /// Result from ledger write operation.
    /// </summary>
    public class LedgerWriteResult
    {
        public bool Success { get; set; }
        public string? DebitRecordId { get; set; }
        public string? CreditRecordId { get; set; }
        public string? RemittanceNoteId { get; set; }
        public string? LedgerName { get; set; }
        public DateTime WrittenAt { get; set; }
        public string? ErrorMessage { get; set; }
    }

    /// <summary>
    /// Result from ledger merge and sync operation.
    /// </summary>
    public class LedgerMergeSyncResult
    {
        public bool Success { get; set; }
        public string? SyncId { get; set; }
        public List<string> SyncedLedgers { get; set; } = new();
        public string? CosmosEventId { get; set; }
        public string? KoreDataEntityId { get; set; }
        public DateTime SyncedAt { get; set; }
        public string? ErrorMessage { get; set; }
    }

    /// <summary>
    /// Result from audit pack generation.
    /// </summary>
    public class AuditPackResult
    {
        public bool Success { get; set; }
        public string AuditPackId { get; set; } = string.Empty;
        public string TransferId { get; set; } = string.Empty;
        public List<TreasuryTransferAuditArtifact> Artifacts { get; set; } = new();
        public string FinalChainHash { get; set; } = string.Empty;
        public DateTime GeneratedAt { get; set; }
        public string? ErrorMessage { get; set; }
    }
}
