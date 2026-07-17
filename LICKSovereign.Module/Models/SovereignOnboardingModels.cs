using System;
using System.Collections.Generic;
using System.ComponentModel.DataAnnotations;

namespace LICKSovereign.Module.Models
{
    public class SovereignRegistrationRequest
    {
        [Required]
        public string SovereignName { get; set; } = string.Empty;
        
        [Required]
        public string SovereignDomain { get; set; } = string.Empty;
        
        [Required]
        public string JwksUrl { get; set; } = string.Empty;
        
        [Required]
        public string Issuer { get; set; } = string.Empty;
        
        [Required]
        public string Audience { get; set; } = string.Empty;
        
        public Dictionary<string, string> RequiredDocuments { get; set; } = new();
        
        public CertificateConfiguration CertificateConfig { get; set; } = new();
        
        public SLAConfiguration SlaConfig { get; set; } = new();
    }

    public class CertificateConfiguration
    {
        public bool MtlsRequired { get; set; } = true;
        public string Algorithm { get; set; } = "RSA2048";
        public bool OcspMustStaple { get; set; } = true;
        public int AutoRenewDaysBeforeExpiry { get; set; } = 30;
        public bool PushNewCertsToNodes { get; set; } = true;
    }

    public class SLAConfiguration
    {
        public int CriticalResponseTimeMs { get; set; } = 3000;
        public int WarningResponseTimeMs { get; set; } = 5000;
        public int FailResponseTimeMs { get; set; } = 8000;
        public string UptimeTarget { get; set; } = "99.95%";
        public bool AutoTicket { get; set; } = true;
        public int ImmutableLoggingYears { get; set; } = 25;
    }

    public class SovereignRegistrationResponse
    {
        public string SovereignId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public DateTime RegisteredAt { get; set; }
        public string ApiKey { get; set; } = string.Empty;
        public CertificateInfo Certificate { get; set; } = new();
        public List<string> ValidationErrors { get; set; } = new();
    }

    public class CertificateInfo
    {
        public string CertificateId { get; set; } = string.Empty;
        public string Thumbprint { get; set; } = string.Empty;
        public DateTime IssuedAt { get; set; }
        public DateTime ExpiresAt { get; set; }
        public int DaysUntilExpiry { get; set; }
        public string Status { get; set; } = string.Empty;
        public bool OcspStapled { get; set; }
    }

    public class CertificateHealthResponse
    {
        public string CertificateId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public int ExpiryDaysLeft { get; set; }
        public DateTime LastChecked { get; set; }
        public bool OcspValid { get; set; }
        public bool AutoRenewalEnabled { get; set; }
        public DateTime? NextRenewalCheck { get; set; }
    }

    public class HeartbeatResponse
    {
        public string Status { get; set; } = "OK";
        public long ResponseTimeMs { get; set; }
        public DateTime Timestamp { get; set; }
        public string SlaStatus { get; set; } = string.Empty;
        public Dictionary<string, object> Metrics { get; set; } = new();
    }

    public class SettlementTestRequest
    {
        [Required]
        public decimal Amount { get; set; }
        
        [Required]
        public string Currency { get; set; } = string.Empty;
        
        public string? SovereignId { get; set; }
    }

    public class SettlementTestResponse
    {
        public string SettlementId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public DateTime ProcessedAt { get; set; }
        public long ProcessingTimeMs { get; set; }
    }

    public class SovereignDocument
    {
        public string DocumentType { get; set; } = string.Empty;
        public string DocumentId { get; set; } = string.Empty;
        public string DocumentHash { get; set; } = string.Empty;
        public DateTime UploadedAt { get; set; }
        public bool Verified { get; set; }
        public string VerificationStatus { get; set; } = string.Empty;
    }

    public class JwtRevocationCheckRequest
    {
        [Required]
        public string Token { get; set; } = string.Empty;
        
        public List<string> CheckMethods { get; set; } = new() { "CRL", "OCSP", "JWT-blacklist" };
    }

    public class JwtRevocationCheckResponse
    {
        public bool IsRevoked { get; set; }
        public string Status { get; set; } = string.Empty;
        public Dictionary<string, bool> CheckResults { get; set; } = new();
        public DateTime CheckedAt { get; set; }
    }

    public class SLAMetrics
    {
        public string SovereignId { get; set; } = string.Empty;
        public DateTime PeriodStart { get; set; }
        public DateTime PeriodEnd { get; set; }
        public double AverageResponseTimeMs { get; set; }
        public double UptimePercentage { get; set; }
        public int TotalRequests { get; set; }
        public int FailedRequests { get; set; }
        public int CriticalViolations { get; set; }
        public int WarningViolations { get; set; }
        public List<SLAViolation> Violations { get; set; } = new();
    }

    public class SLAViolation
    {
        public DateTime Timestamp { get; set; }
        public string ViolationType { get; set; } = string.Empty;
        public long ResponseTimeMs { get; set; }
        public string Endpoint { get; set; } = string.Empty;
        public bool TicketCreated { get; set; }
        public string? TicketId { get; set; }
    }

    public class PostmanEnvironment
    {
        public string Name { get; set; } = "LICK Sovereign Env";
        public List<PostmanVariable> Values { get; set; } = new();
    }

    public class PostmanVariable
    {
        public string Key { get; set; } = string.Empty;
        public string Value { get; set; } = string.Empty;
        public bool Enabled { get; set; } = true;
    }

    public class PostmanCollection
    {
        public PostmanInfo Info { get; set; } = new();
        public List<PostmanItem> Item { get; set; } = new();
    }

    public class PostmanInfo
    {
        public string Name { get; set; } = "LICK Sovereign API";
        public string PostmanId { get; set; } = "lick-sovereign-api-collection";
        public string Schema { get; set; } = "https://schema.getpostman.com/json/collection/v2.1.0/collection.json";
    }

    public class PostmanItem
    {
        public string Name { get; set; } = string.Empty;
        public PostmanRequest Request { get; set; } = new();
        public List<PostmanEvent>? Event { get; set; }
    }

    public class PostmanRequest
    {
        public string Method { get; set; } = string.Empty;
        public object Url { get; set; } = string.Empty;
        public List<PostmanHeader>? Header { get; set; }
        public PostmanBody? Body { get; set; }
    }

    public class PostmanHeader
    {
        public string Key { get; set; } = string.Empty;
        public string Value { get; set; } = string.Empty;
    }

    public class PostmanBody
    {
        public string Mode { get; set; } = "raw";
        public string Raw { get; set; } = string.Empty;
    }

    public class PostmanEvent
    {
        public string Listen { get; set; } = string.Empty;
        public PostmanScript Script { get; set; } = new();
    }

    public class PostmanScript
    {
        public List<string> Exec { get; set; } = new();
    }
}
