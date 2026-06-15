using System;
using System.Collections.Generic;

namespace KoreNet.API.Models.EntityIntegration
{
    public class EntityApplicationRequest
    {
        public string EntityName { get; set; } = string.Empty;
        public string EntityClass { get; set; } = string.Empty;
        public string RegulatoryStatus { get; set; } = string.Empty;
        public List<string> Licenses { get; set; } = new();
        public List<string> ServicesProvided { get; set; } = new();
        public List<string> IntegrationsRequired { get; set; } = new();
        public List<string> IpRanges { get; set; } = new();
        public Dictionary<string, object> Contacts { get; set; } = new();
        public Dictionary<string, object> TechnicalCapabilities { get; set; } = new();
        public Dictionary<string, object> SecurityModel { get; set; } = new();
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

    public class EntityApplicationResponse
    {
        public bool Success { get; set; }
        public string ApplicationId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string TrackingUrl { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
        public DateTime CreatedAt { get; set; }
    }

    public class EntityStatusResponse
    {
        public bool Success { get; set; }
        public string ApplicationId { get; set; } = string.Empty;
        public string EntityName { get; set; } = string.Empty;
        public string EntityClass { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string ValidationState { get; set; } = string.Empty;
        public decimal RiskScore { get; set; }
        public DateTime CreatedAt { get; set; }
        public DateTime? SubmittedAt { get; set; }
        public DateTime? ReviewedAt { get; set; }
        public DateTime? ActivatedAt { get; set; }
        public List<EntityVerificationCheckResult> VerificationResults { get; set; } = new();
    }

    public class EntityVerificationCheckResult
    {
        public string CheckType { get; set; } = string.Empty;
        public string Result { get; set; } = string.Empty;
        public decimal ConfidenceScore { get; set; }
        public DateTime ExecutedAt { get; set; }
    }

    public class EntityVerifyRequest
    {
        public string ApplicationId { get; set; } = string.Empty;
        public string DomainName { get; set; } = string.Empty;
        public string VerificationToken { get; set; } = string.Empty;
    }

    public class EntityVerifyResponse
    {
        public bool Success { get; set; }
        public string ApplicationId { get; set; } = string.Empty;
        public string OverallResult { get; set; } = string.Empty;
        public List<EntityVerificationCheckResult> Checks { get; set; } = new();
        public string Message { get; set; } = string.Empty;
    }

    public class EntityDocumentUploadResponse
    {
        public bool Success { get; set; }
        public string DocumentId { get; set; } = string.Empty;
        public string FileName { get; set; } = string.Empty;
        public string ScanStatus { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
    }

    public class EntityOnboardRequest
    {
        public string ApplicationId { get; set; } = string.Empty;
        public string Signature { get; set; } = string.Empty;
        public string IdempotencyKey { get; set; } = string.Empty;
        public long Timestamp { get; set; }
        public string Nonce { get; set; } = string.Empty;
        public Dictionary<string, object> Payload { get; set; } = new();
    }

    public class EntityOnboardResponse
    {
        public bool Success { get; set; }
        public string EntityId { get; set; } = string.Empty;
        public string PrimaryDomain { get; set; } = string.Empty;
        public string AdminDomain { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
    }

    public class EntityReviewRequest
    {
        public string ApplicationId { get; set; } = string.Empty;
        public string Action { get; set; } = string.Empty;
        public string Notes { get; set; } = string.Empty;
        public List<string> RequestedInfo { get; set; } = new();
    }

    public class EntityReviewResponse
    {
        public bool Success { get; set; }
        public string ApplicationId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
    }

    public class EntityListResponse
    {
        public bool Success { get; set; }
        public List<EntityApplicationSummary> Applications { get; set; } = new();
        public int TotalCount { get; set; }
        public int Page { get; set; }
        public int PageSize { get; set; }
    }

    public class EntityApplicationSummary
    {
        public string ApplicationId { get; set; } = string.Empty;
        public string EntityName { get; set; } = string.Empty;
        public string EntityClass { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public decimal RiskScore { get; set; }
        public DateTime CreatedAt { get; set; }
        public DateTime? SubmittedAt { get; set; }
    }

    public class EntityDetailResponse
    {
        public bool Success { get; set; }
        public string EntityId { get; set; } = string.Empty;
        public string EntityName { get; set; } = string.Empty;
        public string EntityClass { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string PrimaryDomain { get; set; } = string.Empty;
        public string AdminDomain { get; set; } = string.Empty;
        public decimal MaturityScore { get; set; }
        public decimal RiskScore { get; set; }
        public bool DirectoryListed { get; set; }
        public int ConfigVersion { get; set; }
        public DateTime CreatedAt { get; set; }
        public DateTime? ActivatedAt { get; set; }
    }

    public class EntityDirectoryResponse
    {
        public bool Success { get; set; }
        public List<EntityDirectoryEntry> Entities { get; set; } = new();
        public int TotalCount { get; set; }
    }

    public class EntityDirectoryEntry
    {
        public string EntityId { get; set; } = string.Empty;
        public string EntityName { get; set; } = string.Empty;
        public string EntityClass { get; set; } = string.Empty;
        public string PrimaryDomain { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public List<string> ServicesProvided { get; set; } = new();
    }

    public class EntityIntegrationSetupRequest
    {
        public string EntityId { get; set; } = string.Empty;
        public string IntegrationType { get; set; } = string.Empty;
        public string Protocol { get; set; } = string.Empty;
        public string Endpoint { get; set; } = string.Empty;
        public Dictionary<string, object> SchemaMapping { get; set; } = new();
        public List<Dictionary<string, object>> TransformationRules { get; set; } = new();
    }

    public class EntityIntegrationResponse
    {
        public bool Success { get; set; }
        public string IntegrationId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
    }

    public class EntityIntegrationTestRequest
    {
        public string EntityId { get; set; } = string.Empty;
        public string IntegrationId { get; set; } = string.Empty;
        public Dictionary<string, object> TestPayload { get; set; } = new();
    }

    public class EntityIntegrationTestResponse
    {
        public bool Success { get; set; }
        public string TestId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public int ResponseTimeMs { get; set; }
        public bool SchemaValid { get; set; }
        public bool SignatureValid { get; set; }
        public string Message { get; set; } = string.Empty;
    }

    public class EntityMetricsResponse
    {
        public bool Success { get; set; }
        public string EntityId { get; set; } = string.Empty;
        public decimal LatencyMs { get; set; }
        public decimal ErrorRate { get; set; }
        public long ThroughputRpm { get; set; }
        public string HealthStatus { get; set; } = string.Empty;
        public List<EntityIntegrationHealthItem> Integrations { get; set; } = new();
        public EntityAnomalyReport Anomalies { get; set; } = new();
    }

    public class EntityIntegrationHealthItem
    {
        public string IntegrationId { get; set; } = string.Empty;
        public string IntegrationType { get; set; } = string.Empty;
        public string Protocol { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public DateTime? LastSyncAt { get; set; }
    }

    public class EntityAnomalyReport
    {
        public int TotalAnomalies { get; set; }
        public List<string> ActiveAlerts { get; set; } = new();
        public DateTime? LastAnomalyAt { get; set; }
    }

    public class EntityConfigUpdateRequest
    {
        public string EntityId { get; set; } = string.Empty;
        public string ConfigType { get; set; } = string.Empty;
        public Dictionary<string, object> ConfigData { get; set; } = new();
        public string ChangeReason { get; set; } = string.Empty;
    }

    public class EntityConfigUpdateResponse
    {
        public bool Success { get; set; }
        public int NewVersion { get; set; }
        public string Message { get; set; } = string.Empty;
    }

    public class EntityConfigRollbackRequest
    {
        public string EntityId { get; set; } = string.Empty;
        public string ConfigType { get; set; } = string.Empty;
        public int TargetVersion { get; set; }
        public string Reason { get; set; } = string.Empty;
    }

    public class EntityReportRequest
    {
        public string EntityId { get; set; } = string.Empty;
        public string ReportType { get; set; } = string.Empty;
        public DateTime? FromDate { get; set; }
        public DateTime? ToDate { get; set; }
    }

    public class EntityReportResponse
    {
        public bool Success { get; set; }
        public string ReportId { get; set; } = string.Empty;
        public string ReportType { get; set; } = string.Empty;
        public string EntityId { get; set; } = string.Empty;
        public Dictionary<string, object> ReportData { get; set; } = new();
        public DateTime GeneratedAt { get; set; }
    }

    public class EntityGovernancePolicyRequest
    {
        public string EntityId { get; set; } = string.Empty;
        public string PolicyType { get; set; } = string.Empty;
        public string PolicyName { get; set; } = string.Empty;
        public Dictionary<string, object> PolicyRules { get; set; } = new();
        public string EnforcementLevel { get; set; } = "enforced";
    }

    public class EntityGovernancePolicyResponse
    {
        public bool Success { get; set; }
        public string PolicyId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
    }

    public class EntityCredentialRotateRequest
    {
        public string EntityId { get; set; } = string.Empty;
        public string CredentialType { get; set; } = string.Empty;
    }

    public class EntityCredentialRotateResponse
    {
        public bool Success { get; set; }
        public string CredentialId { get; set; } = string.Empty;
        public string CredentialType { get; set; } = string.Empty;
        public string NewCredentialValue { get; set; } = string.Empty;
        public DateTime ExpiresAt { get; set; }
        public string Message { get; set; } = string.Empty;
    }

    public class EntityComplianceReportResponse
    {
        public bool Success { get; set; }
        public string EntityId { get; set; } = string.Empty;
        public List<EntityComplianceFrameworkStatus> Frameworks { get; set; } = new();
        public decimal OverallComplianceScore { get; set; }
        public DateTime GeneratedAt { get; set; }
    }

    public class EntityComplianceFrameworkStatus
    {
        public string Framework { get; set; } = string.Empty;
        public int TotalControls { get; set; }
        public int CompliantControls { get; set; }
        public int PendingControls { get; set; }
        public int NonCompliantControls { get; set; }
        public decimal CompliancePercentage { get; set; }
    }

    public static class EntityClassConstants
    {
        public const string CoreEntity = "core_entity";
        public const string FinancialEntity = "financial_entity";
        public const string InfrastructureEntity = "infrastructure_entity";
        public const string RegulatedEntity = "regulated_entity";
        public const string ConsortiumEntity = "consortium_entity";
        public const string ServiceEntity = "service_entity";

        public static readonly string[] AllClasses = new[]
        {
            CoreEntity, FinancialEntity, InfrastructureEntity,
            RegulatedEntity, ConsortiumEntity, ServiceEntity
        };

        public static bool IsValid(string entityClass)
        {
            return Array.Exists(AllClasses, c => c == entityClass);
        }
    }
}
