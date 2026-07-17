using System.ComponentModel.DataAnnotations;

namespace Sentinel.Core.Models
{
    public class ManagedKey
    {
        public string KeyId { get; set; } = string.Empty;
        public string KeyName { get; set; } = string.Empty;
        public string KeyType { get; set; } = string.Empty; // lick, jwt, sentinel_bearer
        public string KeyValue { get; set; } = string.Empty;
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
        public DateTime ExpiresAt { get; set; }
        public bool IsActive { get; set; } = true;
        public string CreatedBy { get; set; } = string.Empty;
        public string Environment { get; set; } = "production"; // production, staging, development
        public string AzureKeyVaultName { get; set; } = string.Empty;
        public string AzureSecretName { get; set; } = string.Empty;
        public DateTime? LastRotatedAt { get; set; }
        public int RotationIntervalDays { get; set; } = 90;
    }

    public class LickKey
    {
        public string KeyId { get; set; } = string.Empty;
        public string HmacKey { get; set; } = string.Empty;
        public string Algorithm { get; set; } = "HMAC-SHA256";
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
        public DateTime ExpiresAt { get; set; }
        public bool IsActive { get; set; } = true;
        public List<string> AllowedServices { get; set; } = new();
    }

    public class JwtSecret
    {
        public string SecretId { get; set; } = string.Empty;
        public string SecretValue { get; set; } = string.Empty;
        public string Issuer { get; set; } = "korenet.cloud";
        public string Audience { get; set; } = "api.korenet.cloud";
        public int ExpirationMinutes { get; set; } = 60;
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
        public DateTime ExpiresAt { get; set; }
        public bool IsActive { get; set; } = true;
    }

    public class SentinelBearerToken
    {
        public string TokenId { get; set; } = string.Empty;
        public string Token { get; set; } = string.Empty;
        public string UserId { get; set; } = string.Empty;
        public List<string> Scopes { get; set; } = new();
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
        public DateTime ExpiresAt { get; set; }
        public bool IsActive { get; set; } = true;
        public string DeviceId { get; set; } = string.Empty;
    }

    public class KeyGenerationRequest
    {
        [Required]
        public string KeyType { get; set; } = string.Empty; // lick, jwt, sentinel_bearer
        
        [Required]
        public string KeyName { get; set; } = string.Empty;
        
        public string Environment { get; set; } = "production";
        
        public int ExpirationDays { get; set; } = 365;
        
        public bool StoreInAzureKeyVault { get; set; } = true;
        
        public string AzureKeyVaultName { get; set; } = "koreconfigsa";
        
        public List<string> AllowedServices { get; set; } = new();
        
        public Dictionary<string, string> AdditionalMetadata { get; set; } = new();
    }

    public class KeyRotationRequest
    {
        [Required]
        public string KeyId { get; set; } = string.Empty;
        
        public bool PreserveOldKey { get; set; } = true;
        
        public int GracePeriodDays { get; set; } = 7;
    }

    public class KeyExportRequest
    {
        [Required]
        public string KeyId { get; set; } = string.Empty;
        
        [Required]
        public string Format { get; set; } = "json"; // json, pem, base64
        
        public bool IncludeMetadata { get; set; } = true;
    }

    public class KeyValidationResult
    {
        public bool IsValid { get; set; }
        public bool IsExpired { get; set; }
        public bool IsRevoked { get; set; }
        public DateTime? ExpiresAt { get; set; }
        public List<string> ValidationErrors { get; set; } = new();
        public string Message { get; set; } = string.Empty;
    }

    public class KeyUsageAudit
    {
        public string AuditId { get; set; } = string.Empty;
        public string KeyId { get; set; } = string.Empty;
        public string Operation { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; } = DateTime.UtcNow;
        public string UserId { get; set; } = string.Empty;
        public string IpAddress { get; set; } = string.Empty;
        public bool Success { get; set; }
        public string Details { get; set; } = string.Empty;
    }
}
