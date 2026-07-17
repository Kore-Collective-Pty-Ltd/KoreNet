using System;
using System.Collections.Generic;
using System.Text.Json.Serialization;

namespace Common.Fabric.Genesis.Recognition
{
    /// <summary>
    /// Phase 3: Recognition Models
    /// Provides ledger mapping, posting instructions, and MT-equivalent narratives.
    /// </summary>

    /// <summary>
    /// Ledger mapping entry linking Vault to Bank Account.
    /// </summary>
    public class LedgerMappingEntry
    {
        public long Id { get; set; }
        public string MappingId { get; set; } = string.Empty;
        public string EpochId { get; set; } = string.Empty;
        public MappingType Type { get; set; }
        public string InternalId { get; set; } = string.Empty;
        public string InternalName { get; set; } = string.Empty;
        public string ExternalId { get; set; } = string.Empty;
        public string ExternalName { get; set; } = string.Empty;
        public string BankCode { get; set; } = string.Empty;
        public string BankName { get; set; } = string.Empty;
        public string Currency { get; set; } = "USD";
        public string AccountType { get; set; } = string.Empty;
        public bool IsActive { get; set; } = true;
        public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
        public DateTime? LastVerifiedAtUtc { get; set; }
        public string VerificationStatus { get; set; } = "PENDING";
        public Dictionary<string, string> Metadata { get; set; } = new();
    }

    /// <summary>
    /// Type of ledger mapping.
    /// </summary>
    public enum MappingType
    {
        VAULT_TO_BANK_ACCOUNT,
        INTERNAL_LEDGER_TO_BANK_GL,
        NOSTRO_ACCOUNT,
        VOSTRO_ACCOUNT,
        SUSPENSE_ACCOUNT
    }

    /// <summary>
    /// Posting instruction for bank operations.
    /// Uses ops-only language - no legal or crypto terminology.
    /// </summary>
    public class PostingInstruction
    {
        public string InstructionId { get; set; } = string.Empty;
        public string EpochId { get; set; } = string.Empty;
        public string GenesisHash { get; set; } = string.Empty;
        public int SequenceNumber { get; set; }
        public string SourceAccount { get; set; } = string.Empty;
        public string SourceAccountName { get; set; } = string.Empty;
        public string TargetAccount { get; set; } = string.Empty;
        public string TargetAccountName { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "USD";
        public DateTime ValueDate { get; set; }
        public string Narrative { get; set; } = string.Empty;
        public string InternalReference { get; set; } = string.Empty;
        public string? ExternalReference { get; set; }
        public PostingInstructionStatus Status { get; set; } = PostingInstructionStatus.PENDING;
        public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
        public DateTime? ExecutedAtUtc { get; set; }
        public string? ExecutedBy { get; set; }
        public string? BankReference { get; set; }
        public List<string> RequiredApprovals { get; set; } = new();
        public List<PostingApproval> Approvals { get; set; } = new();
    }

    /// <summary>
    /// Status of posting instruction.
    /// </summary>
    public enum PostingInstructionStatus
    {
        PENDING,
        APPROVED,
        SUBMITTED,
        EXECUTED,
        CONFIRMED,
        FAILED,
        CANCELLED
    }

    /// <summary>
    /// Approval record for posting instruction.
    /// </summary>
    public class PostingApproval
    {
        public string ApprovalId { get; set; } = string.Empty;
        public string ApproverId { get; set; } = string.Empty;
        public string ApproverName { get; set; } = string.Empty;
        public string ApproverRole { get; set; } = string.Empty;
        public DateTime ApprovedAtUtc { get; set; }
        public string? Comments { get; set; }
        public string LickSignature { get; set; } = string.Empty;
    }

    /// <summary>
    /// MT103-equivalent narrative for SWIFT-style messaging.
    /// </summary>
    public class MT103Narrative
    {
        public string NarrativeId { get; set; } = string.Empty;
        public string EpochId { get; set; } = string.Empty;
        public string GenesisHash { get; set; } = string.Empty;
        public string TransactionReference { get; set; } = string.Empty;
        public string UETR { get; set; } = string.Empty;
        
        // Field 20: Transaction Reference Number
        public string Field20_TRN { get; set; } = string.Empty;
        
        // Field 23B: Bank Operation Code
        public string Field23B_BankOpCode { get; set; } = "CRED";
        
        // Field 32A: Value Date/Currency/Amount
        public DateTime Field32A_ValueDate { get; set; }
        public string Field32A_Currency { get; set; } = "USD";
        public decimal Field32A_Amount { get; set; }
        
        // Field 33B: Currency/Instructed Amount
        public string? Field33B_Currency { get; set; }
        public decimal? Field33B_Amount { get; set; }
        
        // Field 50K: Ordering Customer
        public string Field50K_OrderingCustomer { get; set; } = string.Empty;
        public string Field50K_Address { get; set; } = string.Empty;
        
        // Field 52A: Ordering Institution
        public string? Field52A_OrderingInstitution { get; set; }
        public string? Field52A_BIC { get; set; }
        
        // Field 53A: Sender's Correspondent
        public string? Field53A_SendersCorrespondent { get; set; }
        
        // Field 54A: Receiver's Correspondent
        public string? Field54A_ReceiversCorrespondent { get; set; }
        
        // Field 56A: Intermediary Institution
        public string? Field56A_Intermediary { get; set; }
        
        // Field 57A: Account With Institution
        public string? Field57A_AccountWithInstitution { get; set; }
        public string? Field57A_BIC { get; set; }
        
        // Field 59: Beneficiary Customer
        public string Field59_BeneficiaryAccount { get; set; } = string.Empty;
        public string Field59_BeneficiaryName { get; set; } = string.Empty;
        public string Field59_BeneficiaryAddress { get; set; } = string.Empty;
        
        // Field 70: Remittance Information
        public string Field70_RemittanceInfo { get; set; } = string.Empty;
        
        // Field 71A: Details of Charges
        public string Field71A_DetailsOfCharges { get; set; } = "SHA";
        
        // Field 72: Sender to Receiver Information
        public string? Field72_SenderToReceiver { get; set; }
        
        public DateTime GeneratedAtUtc { get; set; } = DateTime.UtcNow;
        public string GeneratedBy { get; set; } = string.Empty;
    }

    /// <summary>
    /// MT910-equivalent narrative for credit confirmation.
    /// </summary>
    public class MT910Narrative
    {
        public string NarrativeId { get; set; } = string.Empty;
        public string EpochId { get; set; } = string.Empty;
        public string GenesisHash { get; set; } = string.Empty;
        public string RelatedMT103Reference { get; set; } = string.Empty;
        
        // Field 20: Transaction Reference Number
        public string Field20_TRN { get; set; } = string.Empty;
        
        // Field 21: Related Reference
        public string Field21_RelatedReference { get; set; } = string.Empty;
        
        // Field 25: Account Identification
        public string Field25_AccountId { get; set; } = string.Empty;
        
        // Field 32A: Value Date/Currency/Amount
        public DateTime Field32A_ValueDate { get; set; }
        public string Field32A_Currency { get; set; } = "USD";
        public decimal Field32A_Amount { get; set; }
        
        // Field 50: Ordering Customer
        public string Field50_OrderingCustomer { get; set; } = string.Empty;
        
        // Field 52A: Ordering Institution
        public string? Field52A_OrderingInstitution { get; set; }
        
        // Field 56A: Intermediary
        public string? Field56A_Intermediary { get; set; }
        
        // Field 72: Sender to Receiver Information
        public string? Field72_SenderToReceiver { get; set; }
        
        public DateTime GeneratedAtUtc { get; set; } = DateTime.UtcNow;
        public string GeneratedBy { get; set; } = string.Empty;
    }

    /// <summary>
    /// Technician pack containing all ops documentation.
    /// </summary>
    public class TechnicianPack
    {
        public string PackId { get; set; } = string.Empty;
        public string EpochId { get; set; } = string.Empty;
        public string GenesisHash { get; set; } = string.Empty;
        public DateTime GeneratedAtUtc { get; set; } = DateTime.UtcNow;
        public string GeneratedBy { get; set; } = string.Empty;
        
        // Posting Instructions PDF
        public byte[] PostingInstructionsPdf { get; set; } = Array.Empty<byte>();
        public string PostingInstructionsPdfPath { get; set; } = string.Empty;
        
        // Ledger Map CSV
        public byte[] LedgerMapCsv { get; set; } = Array.Empty<byte>();
        public string LedgerMapCsvPath { get; set; } = string.Empty;
        
        // Ops Runbook MD
        public byte[] OpsRunbookMd { get; set; } = Array.Empty<byte>();
        public string OpsRunbookMdPath { get; set; } = string.Empty;
        
        // MT Narratives
        public List<MT103Narrative> MT103Narratives { get; set; } = new();
        public List<MT910Narrative> MT910Narratives { get; set; } = new();
        
        // Verification
        public string PackHash { get; set; } = string.Empty;
        public string LickSignature { get; set; } = string.Empty;
    }

    /// <summary>
    /// Request to generate posting instructions.
    /// </summary>
    public class GeneratePostingInstructionsRequest
    {
        public string EpochId { get; set; } = string.Empty;
        public List<PostingInstructionInput> Instructions { get; set; } = new();
        public string GeneratedBy { get; set; } = string.Empty;
        public DateTime ValueDate { get; set; }
        public string? CorrelationId { get; set; }
    }

    /// <summary>
    /// Input for a single posting instruction.
    /// </summary>
    public class PostingInstructionInput
    {
        public string SourceVaultId { get; set; } = string.Empty;
        public string TargetVaultId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "USD";
        public string Narrative { get; set; } = string.Empty;
        public string? ExternalReference { get; set; }
    }

    /// <summary>
    /// Result of posting instruction generation.
    /// </summary>
    public class GeneratePostingInstructionsResult
    {
        public bool Success { get; set; }
        public List<PostingInstruction> Instructions { get; set; } = new();
        public string? ErrorCode { get; set; }
        public string? ErrorMessage { get; set; }
    }

    /// <summary>
    /// Request to generate technician pack.
    /// </summary>
    public class GenerateTechnicianPackRequest
    {
        public string EpochId { get; set; } = string.Empty;
        public List<string> PostingInstructionIds { get; set; } = new();
        public string GeneratedBy { get; set; } = string.Empty;
        public bool IncludeMT103 { get; set; } = true;
        public bool IncludeMT910 { get; set; } = true;
        public string? CorrelationId { get; set; }
    }

    /// <summary>
    /// Result of technician pack generation.
    /// </summary>
    public class GenerateTechnicianPackResult
    {
        public bool Success { get; set; }
        public TechnicianPack? Pack { get; set; }
        public string? ErrorCode { get; set; }
        public string? ErrorMessage { get; set; }
    }

    /// <summary>
    /// Ledger mapping audit log.
    /// </summary>
    public class LedgerMappingAuditLog
    {
        public long Id { get; set; }
        public string AuditId { get; set; } = string.Empty;
        public string MappingId { get; set; } = string.Empty;
        public string EpochId { get; set; } = string.Empty;
        public string OperationType { get; set; } = string.Empty;
        public string OperatorId { get; set; } = string.Empty;
        public DateTime TimestampUtc { get; set; } = DateTime.UtcNow;
        public string Details { get; set; } = string.Empty;
        public string Hash { get; set; } = string.Empty;
        public string? PreviousAuditHash { get; set; }
    }
}
