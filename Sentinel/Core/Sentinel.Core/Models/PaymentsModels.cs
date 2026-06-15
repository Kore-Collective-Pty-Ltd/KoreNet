using System.ComponentModel.DataAnnotations;

namespace Sentinel.Core.Models
{
    public class PaymentTransaction
    {
        public string TransactionId { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string UETR { get; set; } = string.Empty;
        public string TRN { get; set; } = string.Empty;
        public string FromVaultId { get; set; } = string.Empty;
        public string ToAccountNumber { get; set; } = string.Empty;
        public string ToAccountName { get; set; } = string.Empty;
        public string BeneficiaryName { get; set; } = string.Empty;
        public string BeneficiaryBank { get; set; } = string.Empty;
        public string BeneficiarySwiftCode { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "USD";
        public string PaymentType { get; set; } = "domestic"; // domestic, international, sepa, swift
        public string Status { get; set; } = "pending"; // pending, awaiting_approval, approved, processing, completed, failed
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
        public DateTime? CompletedAt { get; set; }
        public string Purpose { get; set; } = string.Empty;
        public string Reference { get; set; } = string.Empty;
        public List<string> RequiredApprovers { get; set; } = new();
        public List<Approval> Approvals { get; set; } = new();
        public int RequiredApprovalCount { get; set; } = 2;
        public string MT103Message { get; set; } = string.Empty;
        public string PACS008Message { get; set; } = string.Empty;
        public string ComprehensivePdfPath { get; set; } = string.Empty;
        public List<string> TraceDocuments { get; set; } = new();
        public ComplianceInfo Compliance { get; set; } = new();
    }

    public class Approval
    {
        public string ApprovalId { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public string ApproverName { get; set; } = string.Empty;
        public string ApproverEmail { get; set; } = string.Empty;
        public string Status { get; set; } = "pending"; // pending, approved, rejected
        public DateTime? ApprovedAt { get; set; }
        public string Comments { get; set; } = string.Empty;
        public string LickSignature { get; set; } = string.Empty;
        public string ApprovalLevel { get; set; } = "standard"; // standard, senior, executive
    }

    public class ComplianceInfo
    {
        public bool AmlScreeningPassed { get; set; }
        public bool SanctionsCheckPassed { get; set; }
        public bool PepScreeningPassed { get; set; }
        public string ComplianceCertificateNumber { get; set; } = string.Empty;
        public List<string> ComplianceDocuments { get; set; } = new();
        public DateTime? ScreenedAt { get; set; }
    }

    public class PaymentInitiationRequest
    {
        [Required]
        public string FromVaultId { get; set; } = string.Empty;
        
        [Required]
        public string ToAccountNumber { get; set; } = string.Empty;
        
        [Required]
        public string ToAccountName { get; set; } = string.Empty;
        
        [Required]
        public string BeneficiaryName { get; set; } = string.Empty;
        
        [Required]
        public string BeneficiaryBank { get; set; } = string.Empty;
        
        public string BeneficiarySwiftCode { get; set; } = string.Empty;
        
        [Required]
        [Range(0.01, double.MaxValue)]
        public decimal Amount { get; set; }
        
        [Required]
        public string Currency { get; set; } = "USD";
        
        [Required]
        public string Purpose { get; set; } = string.Empty;
        
        public string Reference { get; set; } = string.Empty;
        
        public string PaymentType { get; set; } = "domestic";
        
        public List<string> RequiredApprovers { get; set; } = new();
        
        public int RequiredApprovalCount { get; set; } = 2;
        
        public bool RequireComplianceCheck { get; set; } = true;
    }

    public class ApprovalRequest
    {
        [Required]
        public string TransactionId { get; set; } = string.Empty;
        
        [Required]
        public string ApproverName { get; set; } = string.Empty;
        
        [Required]
        public string ApproverEmail { get; set; } = string.Empty;
        
        [Required]
        public string Action { get; set; } = "approve"; // approve, reject
        
        public string Comments { get; set; } = string.Empty;
        
        public string LickSignature { get; set; } = string.Empty;
    }

    public class PendingTransaction
    {
        public string TransactionId { get; set; } = string.Empty;
        public string Type { get; set; } = string.Empty; // payment, card_load, bond_issuance, vault_transfer
        public string Status { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "USD";
        public DateTime CreatedAt { get; set; }
        public int ApprovalsReceived { get; set; }
        public int ApprovalsRequired { get; set; }
        public string InitiatedBy { get; set; } = string.Empty;
        public string Description { get; set; } = string.Empty;
    }

    public class PaymentSearchFilter
    {
        public DateTime? StartDate { get; set; }
        public DateTime? EndDate { get; set; }
        public string? Status { get; set; }
        public string? Currency { get; set; }
        public decimal? MinAmount { get; set; }
        public decimal? MaxAmount { get; set; }
        public string? PaymentType { get; set; }
        public string? BeneficiaryName { get; set; }
    }
}
