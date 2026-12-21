using System.ComponentModel.DataAnnotations;

namespace KoreNet.API.Models
{
    public class BenjiiLedgerWebhookRequest
    {
        [Required]
        public string VaultName { get; set; } = string.Empty;

        [Required]
        public string NewStatus { get; set; } = string.Empty;

        public string? LedgerReference { get; set; }
        public DateTime Timestamp { get; set; } = DateTime.UtcNow;
        public string? ComplianceReference { get; set; }
        public Dictionary<string, object>? AdditionalData { get; set; }
    }

    public class BenjiiBankWebhookRequest
    {
        [Required]
        public string VaultName { get; set; } = string.Empty;

        [Required]
        public bool BankIdIssued { get; set; }

        public string? BankReference { get; set; }
        public string? SwiftCode { get; set; }
        public DateTime Timestamp { get; set; } = DateTime.UtcNow;
        public string? ComplianceReference { get; set; }
        public Dictionary<string, object>? AdditionalData { get; set; }
    }

    public class BenjiiSignatureWebhookRequest
    {
        [Required]
        public string VaultName { get; set; } = string.Empty;

        [Required]
        public bool SignatureConfirmed { get; set; }

        public string? SignatureReference { get; set; }
        public string[]? Signers { get; set; }
        public DateTime Timestamp { get; set; } = DateTime.UtcNow;
        public string? ComplianceReference { get; set; }
        public Dictionary<string, object>? AdditionalData { get; set; }
    }

    public class BenjiiWebhookResponse
    {
        public bool Received { get; set; } = true;
        public string VaultName { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public DateTime ProcessedAt { get; set; } = DateTime.UtcNow;
        public string? Message { get; set; }
    }

    public class BenjiiVaultOperationEvent
    {
        public string VaultName { get; set; } = string.Empty;
        public string Operation { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; } = DateTime.UtcNow;
        public object? Data { get; set; }
        public string? ComplianceReference { get; set; }
        public int RetryAttempt { get; set; } = 0;
    }

    public class BenjiiCollateralRequest
    {
        [Required]
        public string AssetId { get; set; } = string.Empty;

        [Required]
        public string CounterpartyId { get; set; } = string.Empty;

        [Required]
        [Range(0.01, double.MaxValue, ErrorMessage = "Amount must be positive")]
        public decimal Amount { get; set; }

        public string CollateralType { get; set; } = "DeedOfAssignment";
        public string? TitleDeedNumber { get; set; }
        public string? Jurisdiction { get; set; }
        public DateTime Timestamp { get; set; } = DateTime.UtcNow;
        public Dictionary<string, object>? AdditionalData { get; set; }
    }

    public class BenjiiCollateralResult
    {
        public bool Success { get; set; }
        public string PledgeReference { get; set; } = string.Empty;
        public decimal LiquidityReleased { get; set; }
        public DateTime PledgedAt { get; set; }
        public string? ErrorMessage { get; set; }
    }
}
