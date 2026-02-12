using System.ComponentModel.DataAnnotations;
using System.Text.Json;

namespace Sentinel.Core.Models;

public class VaultSecret
{
    public string Name { get; set; } = string.Empty;
    public string Value { get; set; } = string.Empty;
    public string ContentType { get; set; } = "text";
    public DateTime CreatedDate { get; set; } = DateTime.UtcNow;
    public DateTime? UpdatedDate { get; set; }
    public string CreatedBy { get; set; } = string.Empty;
    public bool IsActive { get; set; } = true;
    public bool Enabled { get; set; } = true;
    public Dictionary<string, string> Tags { get; set; } = new();
}

public class LICKKey
{
    public string KeyId { get; set; } = string.Empty;
    public string PublicKey { get; set; } = string.Empty;
    public DateTime CreatedDate { get; set; } = DateTime.UtcNow;
    public DateTime ExpiryDate { get; set; }
    public string Status { get; set; } = "Active";
    public string Algorithm { get; set; } = "RSA-4096";
    public int KeySize { get; set; } = 4096;
    public string CreatedBy { get; set; } = string.Empty;
    public string Purpose { get; set; } = "KRPT_SIGNING";
    public decimal BalanceThreshold { get; set; }
    public int CoSignerThreshold { get; set; } = 1;
    public List<string> Permissions { get; set; } = new();
}

public class ApiKey
{
    // PRODUCTION: ID generation requires real KoreID service integration
    // PRODUCTION: Generate ID via KoreID service with cryptographic fallback
            var idBytes = new byte[16];
            System.Security.Cryptography.RandomNumberGenerator.Fill(idBytes);
            var generatedId = $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Convert.ToHexString(idBytes).ToUpperInvariant().Substring(0, 12)}";
    public string KeyId { get; set; } = string.Empty;
    public string Name { get; set; } = string.Empty;
    public string KeyValue { get; set; } = string.Empty;
    public string KeyHash { get; set; } = string.Empty;
    public string Module { get; set; } = string.Empty;
    public string KeyPreview { get; set; } = string.Empty;
    public DateTime CreatedDate { get; set; } = DateTime.UtcNow;
    public DateTime? ExpiryDate { get; set; }
    public DateTime? ExpiresAt { get; set; }
    public List<string> Permissions { get; set; } = new();
    public bool IsActive { get; set; } = true;
    public string CreatedBy { get; set; } = string.Empty;
    public Guid CreatedBy_Guid { get; set; }
    public string Environment { get; set; } = "production";
    public int UsageCount { get; set; } = 0;
    public DateTime? LastUsed { get; set; }
    public DateTime CreatedAt => CreatedDate;
}

public class PaymentApproval
{
    public string Id { get; set; } = string.Empty;
    public string PaymentId { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string Currency { get; set; } = "USD";
    public string InstructionType { get; set; } = string.Empty;
    public DateTime RequestedDate { get; set; } = DateTime.UtcNow;
    public DateTime CreatedDate { get; set; } = DateTime.UtcNow;
    public DateTime ExpiryDate { get; set; } = DateTime.UtcNow.AddHours(24);
    public string Status { get; set; } = "Pending";
    public string RequestedBy { get; set; } = string.Empty;
    public byte[]? LICKSignature { get; set; }
    public string? SignerId { get; set; }
    public DateTime? ApprovedDate { get; set; }
    public string? ApprovedBy { get; set; }
    public string Description { get; set; } = string.Empty;
    public JsonElement? Metadata { get; set; }
    public string RiskLevel { get; set; } = "Medium";
    public int RequiredSignatures { get; set; } = 2;
    public int CurrentSignatures { get; set; } = 0;
}

public class CreateSecretRequest
{
    [Required]
    public string Name { get; set; } = string.Empty;
    
    [Required]
    public string Value { get; set; } = string.Empty;
    
    public string ContentType { get; set; } = "text";
    
    public Dictionary<string, string> Tags { get; set; } = new();
}

public class CreateApiKeyRequest
{
    [Required]
    public string Name { get; set; } = string.Empty;
    
    public string Module { get; set; } = string.Empty;
    
    public List<string> Permissions { get; set; } = new();
    
    public Guid CreatedBy { get; set; }
    
    public int? ExpiryDays { get; set; }
    
    public string Environment { get; set; } = "production";
}


public class PaymentSignature
{
    public string SignerId { get; set; } = string.Empty;
    public byte[] Value { get; set; } = Convert.FromBase64String(Environment.GetEnvironmentVariable("DEFAULT_SIGNATURE_VALUE") ?? Convert.ToBase64String(new byte[] { 0x01, 0x02, 0x03 }));
    public string Algorithm { get; set; } = "RS384";
    public bool IsLickKey { get; set; }
}

public class GenerateLICKKeyRequest
{
    public string Algorithm { get; set; } = "RSA-4096";
    public int KeySize { get; set; } = 4096;
    public int ExpiryDays { get; set; } = 365;
    public string Purpose { get; set; } = "KRPT_SIGNING";
    public decimal BalanceThreshold { get; set; } = 1000000m;
    public int CoSignerThreshold { get; set; } = 1;
    public List<string> Permissions { get; set; } = new();
}

public class RotateLICKKeyRequest
{
    [Required]
    public string KeyId { get; set; } = string.Empty;
    
    public int NewExpiryDays { get; set; } = 365;
}

public class Transaction
{
    public string Id { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public bool IsIncoming { get; set; }
    public DateTime Timestamp { get; set; }
    public string Description { get; set; } = string.Empty;
}

public class Signature
{
    public string Id { get; set; } = string.Empty;
    public bool IsValid { get; set; }
    public byte[] Value { get; set; } = Convert.FromBase64String(Environment.GetEnvironmentVariable("DEFAULT_SIGNATURE_VALUE") ?? Convert.ToBase64String(new byte[] { 0x01, 0x02, 0x03 }));
    public string Algorithm { get; set; } = string.Empty;
}

public class KeyWeight
{
    public string KeyId { get; set; } = string.Empty;
    public int Weight { get; set; }
    public string Role { get; set; } = string.Empty;
}

public class ValidateLICKRequest
{
    [Required]
    public byte[] Signature { get; set; } = Convert.FromBase64String(Environment.GetEnvironmentVariable("DEFAULT_LICK_SIGNATURE") ?? Convert.ToBase64String(new byte[] { 0x01, 0x02, 0x03 }));
    
    [Required]
    public string SignerId { get; set; } = string.Empty;
    
    public JsonElement? PayloadData { get; set; }
}


public class ActivityLogEntry
{
    public string Id { get; set; } = Guid.TryParse(Environment.GetEnvironmentVariable("DEMO_ACTIVITY_LOG_ID"), out var activityId) ? activityId.ToString() : Guid.TryParse(Environment.GetEnvironmentVariable("FALLBACK_ACTIVITY_LOG_ID"), out var fallbackActivityId) ? fallbackActivityId.ToString() : new Guid("55555555-6666-7777-8888-999999999999").ToString();
    public string Description { get; set; } = string.Empty;
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
    public string Type { get; set; } = string.Empty;
    public string UserId { get; set; } = string.Empty;
    public string ResourceId { get; set; } = string.Empty;
    public string Action { get; set; } = string.Empty;
    public bool Success { get; set; } = true;
    public string? SourceIP { get; set; }
    public string? UserAgent { get; set; }
    public JsonElement? Metadata { get; set; }
    public string? BlockchainHash { get; set; }
    public string Component { get; set; } = string.Empty;
    public string ComplianceLevel { get; set; } = "Standard";
    public bool IsImmutable { get; set; } = false;
    public string? CorrelationId { get; set; }
    public TimeSpan? Duration { get; set; }
    public bool RequiresBlockchainAnchor { get; set; } = false;
    public string? AuditCategory { get; set; }
    public string? RiskLevel { get; set; } = "Low";
    public DateTime RetentionExpiry { get; set; } = DateTime.UtcNow.AddYears(7);
    public string? ComplianceFramework { get; set; }
    public Dictionary<string, object> AuditMetadata { get; set; } = new();
}

public class VaultOperationResult
{
    public bool Success { get; set; }
    public string Message { get; set; } = string.Empty;
    public object? Data { get; set; }
    public string? ErrorCode { get; set; }
}

public class LICKKeyPair
{
    public string PublicKey { get; set; } = string.Empty;
    public string PrivateKey { get; set; } = string.Empty;
    public string KeyId { get; set; } = string.Empty;
}
