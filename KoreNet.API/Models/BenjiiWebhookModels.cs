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
}
