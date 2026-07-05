using System.ComponentModel.DataAnnotations;

namespace KoreNet.API.Models
{
    public class ProcessTransactionBatchRequest
    {
        [Required]
        public List<TransactionItem> Transactions { get; set; } = new();

        public Dictionary<string, string>? BankAccounts { get; set; }

        public int MaxAttempts { get; set; } = 3;

        public bool DryRun { get; set; } = false;

        public double? DelaySeconds { get; set; }

        public string? ProcessingId { get; set; }
    }

    public class ProcessFromDocumentsRequest
    {
        [Required]
        public List<string> DocumentPaths { get; set; } = new();

        public Dictionary<string, string>? BankAccounts { get; set; }

        public int MaxAttempts { get; set; } = 3;

        public bool DryRun { get; set; } = false;

        public double? DelaySeconds { get; set; }

        public string? ProcessingId { get; set; }
    }

    public class TransactionItem
    {
        [Required]
        public string Id { get; set; } = string.Empty;

        [Required]
        public string Currency { get; set; } = string.Empty;

        [Required]
        public decimal Amount { get; set; }

        public string Status { get; set; } = "pending";

        public string? BankAccount { get; set; }

        public bool? BankAck { get; set; }

        public string? BankReference { get; set; }

        public Dictionary<string, object>? Metadata { get; set; }
    }

    public class TransactionEventWebhookRequest
    {
        [Required]
        public string EventType { get; set; } = string.Empty;

        [Required]
        public string TransactionId { get; set; } = string.Empty;

        public string? Status { get; set; }

        public Dictionary<string, object>? EventData { get; set; }
    }

    public class ProcessingResult
    {
        public bool Success { get; set; }
        public int ProcessedCount { get; set; }
        public int FailedCount { get; set; }
        public int ExtractedCount { get; set; }
        public Dictionary<string, decimal> SettlementReport { get; set; } = new();
        public List<string> Errors { get; set; } = new();
        public string ProcessingId { get; set; } = string.Empty;
    }

    public class ProcessingStatus
    {
        public string ProcessingId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public DateTime StartedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
        public int TotalTransactions { get; set; }
        public int ProcessedTransactions { get; set; }
        public int FailedTransactions { get; set; }
        public List<string> Errors { get; set; } = new();
        public Dictionary<string, object>? Metadata { get; set; }
    }
}
