using System.ComponentModel.DataAnnotations;
using System.Text.Json;
using System.Security.Cryptography;

namespace SentinelMobileApp.Models;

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
    public Guid Id { get; set; }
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

public class ActivityLogEntry
{
    public string Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString();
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

public class KrptTrigger
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    
    [Required] 
    public string Type { get; set; } = string.Empty;
    
    [Required] 
    public string ActionRequired { get; set; } = string.Empty;
    
    [Required] 
    public byte[] Signature { get; set; } = new byte[] { 0x01, 0x02, 0x03 };
    
    public Guid SignerId { get; set; }
    
    public JsonElement Payload { get; set; }
    
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
}

public class VaultOperationResult
{
    public bool Success { get; set; }
    public string Message { get; set; } = string.Empty;
    public object? Data { get; set; }
    public string? ErrorCode { get; set; }
}
