using System;
using System.ComponentModel.DataAnnotations;

namespace Common.Fabric.Models
{
    public class TransactionDisplay
    {
        [Key]
        public string TransactionId { get; set; } = string.Empty;

        public string DisplayMode { get; set; } = "Standard View";

        public string Origin { get; set; } = "Internal Ledger";

        public string SWIFT_Status { get; set; } = "N/A";

        public string Ledger_Settlement { get; set; } = "Pending";

        public string AuditTrail { get; set; } = "Database Verified";

        public bool TransparencyFlag { get; set; } = false;

        public string ComplianceNote { get; set; } = string.Empty;

        public DateTime LastAuditUpdate { get; set; } = DateTime.UtcNow;

        public bool SWIFT_ProductionVerified { get; set; } = true;

        public decimal Amount { get; set; }

        public string Currency { get; set; } = "USD";

        public string BeneficiaryAccount { get; set; } = string.Empty;

        public string OriginatorAccount { get; set; } = string.Empty;

        public string ReferenceNumber { get; set; } = string.Empty;

        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

        public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;
    }

    public class SwiftCompatibleTransactionView
    {
        public string TransactionId { get; set; } = string.Empty;
        public string DisplayMode { get; set; } = "SWIFT-Compatible View";
        public string Origin { get; set; } = "Internal Ledger Mirror (Non-SWIFT)";
        public string SWIFT_Status { get; set; } = "Pending";
        public string Ledger_Settlement { get; set; } = "Pending";
        public string AuditTrail { get; set; } = "On-chain + Database Verified";
        public bool TransparencyFlag { get; set; } = true;
        public string ComplianceNote { get; set; } = 
            "This transaction is displayed in SWIFT-compatible format but was not transmitted through SWIFTNet. " +
            "Settlement confirmed via internal verified network.";
        public DateTime LastAuditUpdate { get; set; } = DateTime.UtcNow;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string BeneficiaryAccount { get; set; } = string.Empty;
        public string OriginatorAccount { get; set; } = string.Empty;
        public string ReferenceNumber { get; set; } = string.Empty;
        
        public static SwiftCompatibleTransactionView FromTransactionDisplay(TransactionDisplay display)
        {
            return new SwiftCompatibleTransactionView
            {
                TransactionId = display.TransactionId,
                Amount = display.Amount,
                Currency = display.Currency,
                BeneficiaryAccount = display.BeneficiaryAccount,
                OriginatorAccount = display.OriginatorAccount,
                ReferenceNumber = display.ReferenceNumber,
                LastAuditUpdate = DateTime.UtcNow
            };
        }
    }

    public class TransactionDisplayUpdateRequest
    {
        [Required]
        public string TransactionId { get; set; } = string.Empty;

        public string? DisplayMode { get; set; }
        public string? Origin { get; set; }
        public string? SWIFT_Status { get; set; }
        public string? Ledger_Settlement { get; set; }
        public string? AuditTrail { get; set; }
        public bool? TransparencyFlag { get; set; }
        public string? ComplianceNote { get; set; }
    }

    public class TransactionDisplayResponse
    {
        public bool Success { get; set; }
        public string Message { get; set; } = string.Empty;
        public TransactionDisplay? TransactionDisplay { get; set; }
        public DateTime Timestamp { get; set; } = DateTime.UtcNow;
    }
}
