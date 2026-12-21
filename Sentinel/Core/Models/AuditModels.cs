using System.ComponentModel.DataAnnotations;

namespace Sentinel.Core.Models
{
    public class AuditEntry
    {
        public string AuditId { get; set; } = string.Empty;
        public string EventType { get; set; } = string.Empty;
        public string EntityType { get; set; } = string.Empty;
        public string EntityId { get; set; } = string.Empty;
        public string UserId { get; set; } = string.Empty;
        public string UserName { get; set; } = string.Empty;
        public string Action { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; } = DateTime.UtcNow;
        public string IpAddress { get; set; } = string.Empty;
        public string UserAgent { get; set; } = string.Empty;
        public Dictionary<string, object> OldValues { get; set; } = new();
        public Dictionary<string, object> NewValues { get; set; } = new();
        public string Result { get; set; } = string.Empty; // success, failure, partial
        public string ErrorMessage { get; set; } = string.Empty;
        public Dictionary<string, string> Metadata { get; set; } = new();
        public string ComplianceLevel { get; set; } = string.Empty; // standard, high, critical
    }

    public class LedgerEntry
    {
        public string EntryId { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public string AccountId { get; set; } = string.Empty;
        public string AccountName { get; set; } = string.Empty;
        public string EntryType { get; set; } = string.Empty; // debit, credit
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "USD";
        public decimal Balance { get; set; }
        public DateTime EntryDate { get; set; } = DateTime.UtcNow;
        public string Description { get; set; } = string.Empty;
        public string Reference { get; set; } = string.Empty;
        public string Category { get; set; } = string.Empty;
        public string Status { get; set; } = "posted"; // pending, posted, reversed
        public string PostedBy { get; set; } = string.Empty;
        public string ApprovedBy { get; set; } = string.Empty;
    }

    public class AuditSearchFilter
    {
        public DateTime? StartDate { get; set; }
        public DateTime? EndDate { get; set; }
        public string? EventType { get; set; }
        public string? EntityType { get; set; }
        public string? UserId { get; set; }
        public string? Action { get; set; }
        public string? Result { get; set; }
        public string? ComplianceLevel { get; set; }
    }

    public class LedgerExportRequest
    {
        [Required]
        public DateTime StartDate { get; set; }
        
        [Required]
        public DateTime EndDate { get; set; }
        
        [Required]
        public string Format { get; set; } = "pdf"; // csv, json, pdf, excel
        
        public string? AccountId { get; set; }
        
        public string? Currency { get; set; }
        
        public bool IncludeBalance { get; set; } = true;
        
        public bool IncludeMetadata { get; set; } = true;
        
        public string? TransactionType { get; set; }
    }

    public class AuditComplianceReport
    {
        public string ReportId { get; set; } = string.Empty;
        public string ReportType { get; set; } = string.Empty;
        public DateTime GeneratedAt { get; set; } = DateTime.UtcNow;
        public DateTime PeriodStart { get; set; }
        public DateTime PeriodEnd { get; set; }
        public int TotalTransactions { get; set; }
        public decimal TotalVolume { get; set; }
        public int AmlAlerts { get; set; }
        public int SanctionsHits { get; set; }
        public int PepScreenings { get; set; }
        public List<string> ComplianceDocuments { get; set; } = new();
        public string Status { get; set; } = "draft";
        public string GeneratedBy { get; set; } = string.Empty;
    }

    public class MT103Trace
    {
        public string TraceId { get; set; } = string.Empty;
        public string UETR { get; set; } = string.Empty;
        public string TRN { get; set; } = string.Empty;
        public string SenderBic { get; set; } = string.Empty;
        public string ReceiverBic { get; set; } = string.Empty;
        public List<SwiftHop> Hops { get; set; } = new();
        public DateTime SentAt { get; set; }
        public DateTime? ReceivedAt { get; set; }
        public string Status { get; set; } = string.Empty;
        public List<string> IntermediaryBanks { get; set; } = new();
    }

    public class SwiftHop
    {
        public int HopNumber { get; set; }
        public string BankBic { get; set; } = string.Empty;
        public string BankName { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
        public string Status { get; set; } = string.Empty;
        public string Location { get; set; } = string.Empty;
    }

    public class PACS008Message
    {
        public string MessageId { get; set; } = string.Empty;
        public string EndToEndId { get; set; } = string.Empty;
        public string TxId { get; set; } = string.Empty;
        public DateTime CreationDateTime { get; set; }
        public decimal IntrBkSttlmAmt { get; set; }
        public string Currency { get; set; } = "USD";
        public string DebtorName { get; set; } = string.Empty;
        public string DebtorAccount { get; set; } = string.Empty;
        public string CreditorName { get; set; } = string.Empty;
        public string CreditorAccount { get; set; } = string.Empty;
        public string RemittanceInfo { get; set; } = string.Empty;
    }
}
