using System;
using System.Collections.Generic;

namespace KoreNet.API.Models.PartnerIntegration
{
    public class PartnerApplicationRequest
    {
        public string OrganizationName { get; set; } = string.Empty;
        public string IntegrationType { get; set; } = string.Empty;
        public List<string> TargetPlatforms { get; set; } = new(); // KoreNet, KoreNation
        public Dictionary<string, object> PlatformCapabilities { get; set; } = new();
        public Dictionary<string, object> PlatformPermissions { get; set; } = new();
        public Dictionary<string, object> PlatformIntegrations { get; set; } = new();
        public Dictionary<string, object> TechnicalCapabilities { get; set; } = new();
        public List<string> ApisOffered { get; set; } = new();
        public List<string> SupportedProtocols { get; set; } = new();
        public Dictionary<string, object> SecurityModel { get; set; } = new();
        public List<string> IpRanges { get; set; } = new();
        public Dictionary<string, object> ContactMatrix { get; set; } = new();
        public Dictionary<string, object> CompliancePosture { get; set; } = new();
        public List<string> RequestedPermissions { get; set; } = new();
        public string Website { get; set; } = string.Empty;
        public string DomainName { get; set; } = string.Empty;
        public string HeadquartersAddress { get; set; } = string.Empty;
        public string JurisdictionCountry { get; set; } = string.Empty;
        public string RegistrationNumber { get; set; } = string.Empty;
        public string SubmittedByEmail { get; set; } = string.Empty;
        public string SubmittedByName { get; set; } = string.Empty;
        public string IdempotencyKey { get; set; } = string.Empty;
    }

    public class PartnerApplicationResponse
    {
        public bool Success { get; set; }
        public string ApplicationId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string TrackingUrl { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
        public DateTime CreatedAt { get; set; }
    }

    public class PartnerStatusResponse
    {
        public bool Success { get; set; }
        public string ApplicationId { get; set; } = string.Empty;
        public string OrganizationName { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string ValidationState { get; set; } = string.Empty;
        public decimal RiskScore { get; set; }
        public DateTime CreatedAt { get; set; }
        public DateTime? SubmittedAt { get; set; }
        public DateTime? ReviewedAt { get; set; }
        public DateTime? ActivatedAt { get; set; }
        public List<VerificationCheckResult> VerificationResults { get; set; } = new();
    }

    public class VerificationCheckResult
    {
        public string CheckType { get; set; } = string.Empty;
        public string Result { get; set; } = string.Empty;
        public decimal ConfidenceScore { get; set; }
        public DateTime ExecutedAt { get; set; }
    }

    public class PartnerVerifyRequest
    {
        public string ApplicationId { get; set; } = string.Empty;
        public string DomainName { get; set; } = string.Empty;
        public string VerificationToken { get; set; } = string.Empty;
    }

    public class PartnerVerifyResponse
    {
        public bool Success { get; set; }
        public string ApplicationId { get; set; } = string.Empty;
        public string OverallResult { get; set; } = string.Empty;
        public List<VerificationCheckResult> Checks { get; set; } = new();
        public string Message { get; set; } = string.Empty;
    }

    public class PartnerDocumentUploadResponse
    {
        public bool Success { get; set; }
        public string DocumentId { get; set; } = string.Empty;
        public string FileName { get; set; } = string.Empty;
        public string ScanStatus { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
    }

    public class PartnerOnboardRequest
    {
        public string ApplicationId { get; set; } = string.Empty;
        public string Signature { get; set; } = string.Empty;
        public string IdempotencyKey { get; set; } = string.Empty;
        public long Timestamp { get; set; }
        public string Nonce { get; set; } = string.Empty;
        public Dictionary<string, object> Payload { get; set; } = new();
    }

    public class PartnerOnboardResponse
    {
        public bool Success { get; set; }
        public string PartnerId { get; set; } = string.Empty;
        public List<string> TargetPlatforms { get; set; } = new();
        public Dictionary<string, PlatformCredentials> PlatformCredentials { get; set; } = new();
        public string ApiKeyId { get; set; } = string.Empty;
        public string ApiKey { get; set; } = string.Empty;
        public string WebhookSecret { get; set; } = string.Empty;
        public string SigningKeyPublic { get; set; } = string.Empty;
        public string SandboxEndpoint { get; set; } = string.Empty;
        public Dictionary<string, string> PlatformEndpoints { get; set; } = new();
        public string Status { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
    }

    public class PlatformCredentials
    {
        public string ApiKeyId { get; set; } = string.Empty;
        public string ApiKey { get; set; } = string.Empty;
        public string SigningKeyPublic { get; set; } = string.Empty;
        public List<string> Scopes { get; set; } = new();
        public string Endpoint { get; set; } = string.Empty;
        public DateTime ExpiresAt { get; set; }
    }

    public class PartnerReviewRequest
    {
        public string ApplicationId { get; set; } = string.Empty;
        public string Action { get; set; } = string.Empty;
        public string Notes { get; set; } = string.Empty;
        public List<string> RequestedInfo { get; set; } = new();
    }

    public class PartnerReviewResponse
    {
        public bool Success { get; set; }
        public string ApplicationId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
    }

    public class PartnerListResponse
    {
        public bool Success { get; set; }
        public List<PartnerApplicationSummary> Applications { get; set; } = new();
        public int TotalCount { get; set; }
        public int Page { get; set; }
        public int PageSize { get; set; }
    }

    public class PartnerApplicationSummary
    {
        public string ApplicationId { get; set; } = string.Empty;
        public string OrganizationName { get; set; } = string.Empty;
        public string IntegrationType { get; set; } = string.Empty;
        public List<string> TargetPlatforms { get; set; } = new();
        public string Status { get; set; } = string.Empty;
        public decimal RiskScore { get; set; }
        public DateTime CreatedAt { get; set; }
        public DateTime? SubmittedAt { get; set; }
    }

    public class PartnerEndpointUpdateRequest
    {
        public string PartnerId { get; set; } = string.Empty;
        public List<WebhookEndpointConfig> WebhookEndpoints { get; set; } = new();
        public List<string> IpAllowlist { get; set; } = new();
    }

    public class WebhookEndpointConfig
    {
        public string Url { get; set; } = string.Empty;
        public List<string> Events { get; set; } = new();
        public bool IsActive { get; set; } = true;
    }

    public class PartnerCredentialRotateRequest
    {
        public string PartnerId { get; set; } = string.Empty;
        public string CredentialType { get; set; } = string.Empty;
    }

    public class PartnerCredentialRotateResponse
    {
        public bool Success { get; set; }
        public string CredentialId { get; set; } = string.Empty;
        public string CredentialType { get; set; } = string.Empty;
        public string NewCredentialValue { get; set; } = string.Empty;
        public DateTime ExpiresAt { get; set; }
        public string Message { get; set; } = string.Empty;
    }

    public class PartnerMaturityResponse
    {
        public bool Success { get; set; }
        public string PartnerId { get; set; } = string.Empty;
        public decimal OverallScore { get; set; }
        public decimal SecurityPostureScore { get; set; }
        public decimal UptimeScore { get; set; }
        public decimal LatencyScore { get; set; }
        public decimal SchemaComplianceScore { get; set; }
        public decimal ReliabilityScore { get; set; }
        public decimal AutomationScore { get; set; }
        public List<string> Recommendations { get; set; } = new();
        public List<UpgradeRoadmapItem> UpgradeRoadmap { get; set; } = new();
    }

    public class UpgradeRoadmapItem
    {
        public string Phase { get; set; } = string.Empty;
        public string Description { get; set; } = string.Empty;
        public string Priority { get; set; } = string.Empty;
        public string EstimatedImpact { get; set; } = string.Empty;
    }

    public class PartnerMetricsResponse
    {
        public bool Success { get; set; }
        public string PartnerId { get; set; } = string.Empty;
        public decimal ApiLatencyMs { get; set; }
        public decimal ErrorRate { get; set; }
        public long ThroughputRpm { get; set; }
        public string HealthStatus { get; set; } = string.Empty;
        public long RetryCount { get; set; }
        public List<IntegrationHealthItem> Integrations { get; set; } = new();
    }

    public class IntegrationHealthItem
    {
        public string IntegrationId { get; set; } = string.Empty;
        public string IntegrationType { get; set; } = string.Empty;
        public string Protocol { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public DateTime? LastSyncAt { get; set; }
    }

    public class ComplianceReportResponse
    {
        public bool Success { get; set; }
        public string PartnerId { get; set; } = string.Empty;
        public List<ComplianceFrameworkStatus> Frameworks { get; set; } = new();
        public decimal OverallComplianceScore { get; set; }
        public DateTime GeneratedAt { get; set; }
    }

    public class ComplianceFrameworkStatus
    {
        public string Framework { get; set; } = string.Empty;
        public int TotalControls { get; set; }
        public int CompliantControls { get; set; }
        public int PendingControls { get; set; }
        public int NonCompliantControls { get; set; }
        public decimal CompliancePercentage { get; set; }
    }

    public class PartnerIntegrationTestRequest
    {
        public string PartnerId { get; set; } = string.Empty;
        public string IntegrationId { get; set; } = string.Empty;
        public Dictionary<string, object> TestPayload { get; set; } = new();
    }

    public class PartnerIntegrationTestResponse
    {
        public bool Success { get; set; }
        public string TestId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public int ResponseTimeMs { get; set; }
        public bool SchemaValid { get; set; }
        public bool SignatureValid { get; set; }
        public string Message { get; set; } = string.Empty;
    }

    public class PlatformCompatibilityResult
    {
        public bool IsCompatible { get; set; }
        public string PartnerType { get; set; } = string.Empty;
        public List<string> RequestedPlatforms { get; set; } = new();
        public List<string> AllowedPlatforms { get; set; } = new();
        public List<string> BlockedPlatforms { get; set; } = new();
        public string Message { get; set; } = string.Empty;
    }

    public class PlatformReportResponse
    {
        public bool Success { get; set; }
        public int TotalPartners { get; set; }
        public int KoreNetPartners { get; set; }
        public int KoreNationPartners { get; set; }
        public int DualPlatformPartners { get; set; }
        public Dictionary<string, PlatformMetricsSummary> PlatformMetrics { get; set; } = new();
        public DateTime GeneratedAt { get; set; }
    }

    public class PlatformMetricsSummary
    {
        public string Platform { get; set; } = string.Empty;
        public int ActivePartners { get; set; }
        public int ActiveIntegrations { get; set; }
        public decimal AverageLatencyMs { get; set; }
        public decimal AverageErrorRate { get; set; }
        public long TotalApiCalls { get; set; }
        public int Incidents { get; set; }
        public decimal AverageRiskScore { get; set; }
    }

    public class PartnerRiskResponse
    {
        public bool Success { get; set; }
        public string PartnerId { get; set; } = string.Empty;
        public decimal OverallRiskScore { get; set; }
        public decimal RiskScoreKoreNet { get; set; }
        public decimal RiskScoreKoreNation { get; set; }
        public string RiskLevel { get; set; } = string.Empty;
        public List<string> RiskFactors { get; set; } = new();
        public List<string> Mitigations { get; set; } = new();
        public DateTime AssessedAt { get; set; }
    }
}
