using System;
using System.ComponentModel.DataAnnotations;
using System.Text.Json.Serialization;

namespace KoreNet.API.Models.CorePlatform
{
    public class TenantProvisionRequest
    {
        [Required]
        [MaxLength(64)]
        public string ApplicationId { get; set; } = string.Empty;

        [Required]
        [MaxLength(256)]
        public string InstitutionName { get; set; } = string.Empty;

        [Required]
        [MaxLength(128)]
        [RegularExpression("^[a-z0-9]+(?:-[a-z0-9]+)*$")]
        public string BankSlug { get; set; } = string.Empty;

        [Required]
        [EmailAddress]
        [MaxLength(64)]
        public string OperatorEmail { get; set; } = string.Empty;

        [MaxLength(256)]
        public string CustomDomain { get; set; } = string.Empty;
    }

    public class TenantProvisionResponse
    {
        public bool Success { get; set; }
        public string TenantId { get; set; } = string.Empty;
        public string PrimaryDomain { get; set; } = string.Empty;
        public string AdminDomain { get; set; } = string.Empty;
        public string OperatorEmail { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
    }

    public class TenantDetailResponse
    {
        public string TenantId { get; set; } = string.Empty;
        public string ApplicationId { get; set; } = string.Empty;
        public string InstitutionName { get; set; } = string.Empty;
        public string BankSlug { get; set; } = string.Empty;
        public string PrimaryDomain { get; set; } = string.Empty;
        public string AdminDomain { get; set; } = string.Empty;
        public string OperatorEmail { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string DirectoryListing { get; set; } = string.Empty;
        public string OnboardingPortals { get; set; } = string.Empty;
        public DateTime CreatedAt { get; set; }
        public DateTime? ActivatedAt { get; set; }
    }

    public class TenantListResponse
    {
        public TenantDetailResponse[] Tenants { get; set; } = Array.Empty<TenantDetailResponse>();
        public int TotalCount { get; set; }
    }

    public class CredentialIssueRequest
    {
        [Required]
        [MaxLength(64)]
        public string TenantId { get; set; } = string.Empty;

        [Required]
        [EmailAddress]
        [MaxLength(256)]
        public string AdminEmail { get; set; } = string.Empty;

        [Required]
        [MaxLength(256)]
        public string AdminName { get; set; } = string.Empty;

        [MaxLength(32)]
        public string TokenDuration { get; set; } = "1_week";

        public bool EnableMfa { get; set; } = true;
        public bool EnableDeviceTrust { get; set; } = true;
        public string[] IpAllowlist { get; set; } = Array.Empty<string>();
    }

    public class CredentialIssueResponse
    {
        public bool Success { get; set; }
        public string CredentialId { get; set; } = string.Empty;
        public string JwtToken { get; set; } = string.Empty;
        public string MtlsCertificateThumbprint { get; set; } = string.Empty;
        public string LickVariant { get; set; } = string.Empty;
        public bool MfaEnabled { get; set; }
        public bool DeviceTrustEnabled { get; set; }
        public DateTime ExpiresAt { get; set; }
        public string Message { get; set; } = string.Empty;
    }

    public class BankAgentNodeRowDto
    {
        [Required]
        [MaxLength(450)]
        [JsonPropertyName("node_id")]
        public string NodeId { get; set; } = string.Empty;

        [Required]
        [JsonPropertyName("bank_id")]
        public string BankId { get; set; } = string.Empty;

        [Required]
        [JsonPropertyName("bank_name")]
        public string BankName { get; set; } = string.Empty;

        [JsonPropertyName("bank_swift")]
        public string? BankSwift { get; set; }

        [Required]
        [JsonPropertyName("node_side")]
        public string NodeSide { get; set; } = string.Empty;

        [Required]
        [JsonPropertyName("environment")]
        public string Environment { get; set; } = string.Empty;

        [Required]
        [JsonPropertyName("region")]
        public string Region { get; set; } = string.Empty;

        [Required]
        [JsonPropertyName("tenant_id")]
        public Guid TenantId { get; set; }

        [JsonPropertyName("cluster")]
        public string? Cluster { get; set; }

        [JsonPropertyName("namespace")]
        public string? Namespace { get; set; }

        [Required]
        [JsonPropertyName("protocol")]
        public string Protocol { get; set; } = string.Empty;

        [Required]
        [JsonPropertyName("api_version")]
        public string ApiVersion { get; set; } = string.Empty;

        [JsonPropertyName("capabilities")]
        public string[] Capabilities { get; set; } = Array.Empty<string>();

        [JsonPropertyName("schema_versions")]
        public string[] SchemaVersions { get; set; } = Array.Empty<string>();

        [JsonPropertyName("endpoint_host")]
        public string? EndpointHost { get; set; }

        [JsonPropertyName("credential_reference")]
        public string? CredentialReference { get; set; }

        [JsonPropertyName("certificate_reference")]
        public string? CertificateReference { get; set; }

        [JsonPropertyName("enabled")]
        public bool Enabled { get; set; }

        [JsonPropertyName("production_enabled")]
        public bool ProductionEnabled { get; set; }
    }

    public class BankAgentNodesProvisionRequest
    {
        [Required]
        [MaxLength(64)]
        [JsonPropertyName("runbookId")]
        public string RunbookId { get; set; } = string.Empty;

        [MaxLength(64)]
        [JsonPropertyName("correlationId")]
        public string CorrelationId { get; set; } = string.Empty;

        [Required]
        [MaxLength(128)]
        [JsonPropertyName("table")]
        public string Table { get; set; } = string.Empty;

        [Required]
        [MinLength(1)]
        [JsonPropertyName("rows")]
        public BankAgentNodeRowDto[] Rows { get; set; } = Array.Empty<BankAgentNodeRowDto>();
    }

    public class BankAgentNodesProvisionResponse
    {
        public bool Success { get; set; }
        public int RowsUpserted { get; set; }
        public string[] NodeIds { get; set; } = Array.Empty<string>();
        public string CorrelationId { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
    }

    public class RailProvisionRequest
    {
        [Required]
        [MaxLength(64)]
        public string TenantId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string RailType { get; set; } = string.Empty;

        [MaxLength(128)]
        public string RailName { get; set; } = string.Empty;

        public RailCapabilitiesConfig? Capabilities { get; set; }
    }

    public class RailCapabilitiesConfig
    {
        public bool UipPropagation { get; set; } = true;
        public bool UetrPropagation { get; set; } = true;
        public bool UniversalLedgerMapping { get; set; } = true;
        public bool RealTimeSync { get; set; } = true;
        public bool BackfillSync { get; set; } = true;
        public bool Reconciliation { get; set; } = true;
        public bool DriftDetection { get; set; } = true;
        public bool Replay { get; set; } = true;
        public bool Idempotency { get; set; } = true;
    }

    public class RailProvisionResponse
    {
        public bool Success { get; set; }
        public string RailId { get; set; } = string.Empty;
        public string RailType { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
    }

    public class RailListResponse
    {
        public RailDetailDto[] Rails { get; set; } = Array.Empty<RailDetailDto>();
        public int TotalCount { get; set; }
    }

    public class RailDetailDto
    {
        public string RailId { get; set; } = string.Empty;
        public string TenantId { get; set; } = string.Empty;
        public string RailType { get; set; } = string.Empty;
        public string RailName { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string Capabilities { get; set; } = string.Empty;
        public string LastSyncStatus { get; set; } = string.Empty;
        public DateTime? LastSyncAt { get; set; }
        public DateTime CreatedAt { get; set; }
    }

    public class RailSyncRequest
    {
        [Required]
        [MaxLength(64)]
        public string RailId { get; set; } = string.Empty;

        [MaxLength(32)]
        public string SyncType { get; set; } = "real_time";

        public bool Force { get; set; }
    }

    public class RailSyncResponse
    {
        public bool Success { get; set; }
        public string RailId { get; set; } = string.Empty;
        public string SyncStatus { get; set; } = string.Empty;
        public int RecordsProcessed { get; set; }
        public int DriftsDetected { get; set; }
        public string Message { get; set; } = string.Empty;
    }

    public class SettlementConfigRequest
    {
        [Required]
        [MaxLength(64)]
        public string TenantId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string RailId { get; set; } = string.Empty;

        public SettlementWindowConfig? SettlementWindows { get; set; }
        public CutoffTimeConfig? CutoffTimes { get; set; }
        public CurrencyMappingDto[]? CurrencyMappings { get; set; }
        public CounterpartyMappingDto[]? CounterpartyMappings { get; set; }
        public RoutingRuleDto[]? RoutingRules { get; set; }
        public string[]? CapabilityFlags { get; set; }
    }

    public class SettlementWindowConfig
    {
        public string StartTime { get; set; } = "00:00";
        public string EndTime { get; set; } = "23:59";
        public string Timezone { get; set; } = "UTC";
        public string[] BusinessDays { get; set; } = new[] { "Mon", "Tue", "Wed", "Thu", "Fri" };
    }

    public class CutoffTimeConfig
    {
        public string DomesticCutoff { get; set; } = "16:00";
        public string InternationalCutoff { get; set; } = "14:00";
        public string HighValueCutoff { get; set; } = "12:00";
        public string Timezone { get; set; } = "UTC";
    }

    public class CurrencyMappingDto
    {
        public string SourceCurrency { get; set; } = string.Empty;
        public string TargetCurrency { get; set; } = string.Empty;
        public string SettlementRail { get; set; } = string.Empty;
    }

    public class CounterpartyMappingDto
    {
        public string CounterpartyId { get; set; } = string.Empty;
        public string CounterpartyName { get; set; } = string.Empty;
        public string PreferredRail { get; set; } = string.Empty;
        public string SwiftBic { get; set; } = string.Empty;
    }

    public class RoutingRuleDto
    {
        public string RuleName { get; set; } = string.Empty;
        public string Condition { get; set; } = string.Empty;
        public string TargetRail { get; set; } = string.Empty;
        public int Priority { get; set; }
    }

    public class SettlementConfigResponse
    {
        public bool Success { get; set; }
        public string ConfigId { get; set; } = string.Empty;
        public int Version { get; set; }
        public string Message { get; set; } = string.Empty;
    }

    public class ConfigMapUpdateRequest
    {
        [Required]
        [MaxLength(64)]
        public string TenantId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string ConfigType { get; set; } = string.Empty;

        [Required]
        [MaxLength(256)]
        public string ConfigKey { get; set; } = string.Empty;

        [Required]
        public object ConfigValue { get; set; } = new { };

        [MaxLength(512)]
        public string ChangeReason { get; set; } = string.Empty;
    }

    public class ConfigMapResponse
    {
        public bool Success { get; set; }
        public string EntryId { get; set; } = string.Empty;
        public int Version { get; set; }
        public string Message { get; set; } = string.Empty;
    }

    public class ConfigMapListResponse
    {
        public ConfigMapEntryDto[] Entries { get; set; } = Array.Empty<ConfigMapEntryDto>();
        public int TotalCount { get; set; }
    }

    public class ConfigMapEntryDto
    {
        public string EntryId { get; set; } = string.Empty;
        public string ConfigType { get; set; } = string.Empty;
        public string ConfigKey { get; set; } = string.Empty;
        public string ConfigValue { get; set; } = string.Empty;
        public int Version { get; set; }
        public string Status { get; set; } = string.Empty;
        public string ModifiedBy { get; set; } = string.Empty;
        public DateTime UpdatedAt { get; set; }
    }

    public class ConfigMapRollbackRequest
    {
        [Required]
        [MaxLength(64)]
        public string EntryId { get; set; } = string.Empty;

        public int TargetVersion { get; set; }
    }

    public class ModuleRegisterRequest
    {
        [Required]
        [MaxLength(64)]
        public string TenantId { get; set; } = string.Empty;

        [Required]
        [MaxLength(128)]
        public string ModuleName { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string ModuleType { get; set; } = string.Empty;

        [MaxLength(256)]
        public string Endpoint { get; set; } = string.Empty;

        public object? Configuration { get; set; }
    }

    public class ModuleRegisterResponse
    {
        public bool Success { get; set; }
        public string ModuleId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
    }

    public class ModuleListResponse
    {
        public ModuleDetailDto[] Modules { get; set; } = Array.Empty<ModuleDetailDto>();
        public int TotalCount { get; set; }
    }

    public class ModuleDetailDto
    {
        public string ModuleId { get; set; } = string.Empty;
        public string ModuleName { get; set; } = string.Empty;
        public string ModuleType { get; set; } = string.Empty;
        public string Version { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string Endpoint { get; set; } = string.Empty;
        public string Metrics { get; set; } = string.Empty;
        public string HealthStatus { get; set; } = string.Empty;
        public DateTime? LastHeartbeatAt { get; set; }
        public DateTime RegisteredAt { get; set; }
    }

    public class ModuleHeartbeatRequest
    {
        [Required]
        [MaxLength(64)]
        public string ModuleId { get; set; } = string.Empty;

        public object? Metrics { get; set; }
        public object? HealthStatus { get; set; }
    }

    public class ReportSubscribeRequest
    {
        [Required]
        [MaxLength(64)]
        public string TenantId { get; set; } = string.Empty;

        [Required]
        [MaxLength(128)]
        public string ReportName { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string ReportType { get; set; } = string.Empty;

        [MaxLength(64)]
        public string Schedule { get; set; } = "daily";

        public string[] Recipients { get; set; } = Array.Empty<string>();

        [MaxLength(32)]
        public string OutputFormat { get; set; } = "pdf";

        public object? Filters { get; set; }
        public object? Parameters { get; set; }
    }

    public class ReportSubscribeResponse
    {
        public bool Success { get; set; }
        public string SubscriptionId { get; set; } = string.Empty;
        public DateTime? NextScheduledAt { get; set; }
        public string Message { get; set; } = string.Empty;
    }

    public class ReportListResponse
    {
        public ReportSubscriptionDto[] Subscriptions { get; set; } = Array.Empty<ReportSubscriptionDto>();
        public int TotalCount { get; set; }
    }

    public class ReportSubscriptionDto
    {
        public string SubscriptionId { get; set; } = string.Empty;
        public string ReportName { get; set; } = string.Empty;
        public string ReportType { get; set; } = string.Empty;
        public string Schedule { get; set; } = string.Empty;
        public string OutputFormat { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public DateTime? LastGeneratedAt { get; set; }
        public DateTime? NextScheduledAt { get; set; }
    }

    public class ReportGenerateRequest
    {
        [Required]
        [MaxLength(64)]
        public string SubscriptionId { get; set; } = string.Empty;

        public bool ForceRegenerate { get; set; }
    }

    public class ReportGenerateResponse
    {
        public bool Success { get; set; }
        public string ArtifactId { get; set; } = string.Empty;
        public string DownloadUrl { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
    }

    public class ReportDashboardResponse
    {
        public int TotalSubscriptions { get; set; }
        public int ActiveSubscriptions { get; set; }
        public int ReportsGeneratedToday { get; set; }
        public int PendingAlerts { get; set; }
        public ReportSubscriptionDto[] RecentReports { get; set; } = Array.Empty<ReportSubscriptionDto>();
    }

    public class SentinelChatStartRequest
    {
        [Required]
        [MaxLength(64)]
        public string TenantId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string Persona { get; set; } = string.Empty;

        [MaxLength(512)]
        public string Subject { get; set; } = string.Empty;
    }

    public class SentinelChatStartResponse
    {
        public bool Success { get; set; }
        public string ConversationId { get; set; } = string.Empty;
        public string Persona { get; set; } = string.Empty;
        public string AssignedTo { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
    }

    public class SentinelChatSendRequest
    {
        [Required]
        [MaxLength(64)]
        public string ConversationId { get; set; } = string.Empty;

        [Required]
        public string Content { get; set; } = string.Empty;

        public string[]? Attachments { get; set; }
    }

    public class SentinelChatSendResponse
    {
        public bool Success { get; set; }
        public long MessageId { get; set; }
        public string Message { get; set; } = string.Empty;
    }

    public class SentinelChatEscalateRequest
    {
        [Required]
        [MaxLength(64)]
        public string ConversationId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string EscalateTo { get; set; } = string.Empty;

        [MaxLength(512)]
        public string Reason { get; set; } = string.Empty;
    }

    public class SentinelChatConversationDto
    {
        public string ConversationId { get; set; } = string.Empty;
        public string Persona { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string Subject { get; set; } = string.Empty;
        public string AssignedTo { get; set; } = string.Empty;
        public bool IsEscalated { get; set; }
        public DateTime CreatedAt { get; set; }
        public DateTime UpdatedAt { get; set; }
    }

    public class SentinelChatMessageDto
    {
        public long Id { get; set; }
        public string SenderId { get; set; } = string.Empty;
        public string SenderType { get; set; } = string.Empty;
        public string Content { get; set; } = string.Empty;
        public DateTime SentAt { get; set; }
    }

    public class SentinelChatHistoryResponse
    {
        public SentinelChatConversationDto Conversation { get; set; } = new();
        public SentinelChatMessageDto[] Messages { get; set; } = Array.Empty<SentinelChatMessageDto>();
    }

    public class SloDefinitionRequest
    {
        [Required]
        [MaxLength(64)]
        public string TenantId { get; set; } = string.Empty;

        [Required]
        [MaxLength(128)]
        public string ServiceName { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string MetricName { get; set; } = string.Empty;

        public decimal TargetValue { get; set; }

        [MaxLength(16)]
        public string TargetUnit { get; set; } = "percent";

        public int WindowDays { get; set; } = 30;

        public object? AlertConfig { get; set; }
    }

    public class SloDefinitionResponse
    {
        public bool Success { get; set; }
        public string SloId { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
    }

    public class SreDashboardResponse
    {
        public SloSummaryDto[] Slos { get; set; } = Array.Empty<SloSummaryDto>();
        public RailHealthDto[] RailHealth { get; set; } = Array.Empty<RailHealthDto>();
        public LatencyMetricDto[] LatencyMetrics { get; set; } = Array.Empty<LatencyMetricDto>();
        public AnomalyDto[] Anomalies { get; set; } = Array.Empty<AnomalyDto>();
        public TracingDto[] RecentTraces { get; set; } = Array.Empty<TracingDto>();
    }

    public class SloSummaryDto
    {
        public string SloId { get; set; } = string.Empty;
        public string ServiceName { get; set; } = string.Empty;
        public string MetricName { get; set; } = string.Empty;
        public decimal TargetValue { get; set; }
        public decimal CurrentValue { get; set; }
        public string Status { get; set; } = string.Empty;
        public string ErrorBudget { get; set; } = string.Empty;
    }

    public class RailHealthDto
    {
        public string RailId { get; set; } = string.Empty;
        public string RailName { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public decimal Uptime { get; set; }
        public decimal Latency { get; set; }
        public int ErrorRate { get; set; }
        public DateTime LastChecked { get; set; }
    }

    public class LatencyMetricDto
    {
        public string ServiceName { get; set; } = string.Empty;
        public decimal P50 { get; set; }
        public decimal P95 { get; set; }
        public decimal P99 { get; set; }
        public DateTime RecordedAt { get; set; }
    }

    public class AnomalyDto
    {
        public string ServiceName { get; set; } = string.Empty;
        public string MetricName { get; set; } = string.Empty;
        public string Severity { get; set; } = string.Empty;
        public string Description { get; set; } = string.Empty;
        public DateTime DetectedAt { get; set; }
    }

    public class TracingDto
    {
        public string TraceId { get; set; } = string.Empty;
        public string ServiceName { get; set; } = string.Empty;
        public string Operation { get; set; } = string.Empty;
        public decimal DurationMs { get; set; }
        public string Status { get; set; } = string.Empty;
        public DateTime StartedAt { get; set; }
    }

    public class RailMaturityScoreRequest
    {
        [Required]
        [MaxLength(64)]
        public string TenantId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string RailId { get; set; } = string.Empty;
    }

    public class RailMaturityScoreResponse
    {
        public bool Success { get; set; }
        public string ScoreId { get; set; } = string.Empty;
        public decimal OverallScore { get; set; }
        public RailMaturityDimensionDto[] Dimensions { get; set; } = Array.Empty<RailMaturityDimensionDto>();
        public RoadmapItemDto[] QuickWins { get; set; } = Array.Empty<RoadmapItemDto>();
        public RoadmapItemDto[] MediumUpgrades { get; set; } = Array.Empty<RoadmapItemDto>();
        public RoadmapItemDto[] ArchitectureUpgrades { get; set; } = Array.Empty<RoadmapItemDto>();
        public string Message { get; set; } = string.Empty;
    }

    public class RailMaturityDimensionDto
    {
        public string Dimension { get; set; } = string.Empty;
        public decimal Score { get; set; }
        public string Rating { get; set; } = string.Empty;
        public string Description { get; set; } = string.Empty;
    }

    public class RoadmapItemDto
    {
        public string Category { get; set; } = string.Empty;
        public string Title { get; set; } = string.Empty;
        public string Description { get; set; } = string.Empty;
        public string Impact { get; set; } = string.Empty;
        public string Effort { get; set; } = string.Empty;
        public int Priority { get; set; }
    }

    public class RailMaturityHistoryResponse
    {
        public string RailId { get; set; } = string.Empty;
        public RailMaturityScoreResponse[] History { get; set; } = Array.Empty<RailMaturityScoreResponse>();
    }

    public class CreateZeroTrustPolicyRequest
    {
        [Required] [MaxLength(64)] public string TenantId { get; set; } = string.Empty;
        [Required] [MaxLength(128)] public string PolicyName { get; set; } = string.Empty;
        [Required] [MaxLength(64)] public string PolicyType { get; set; } = string.Empty;
        public string Rules { get; set; } = "{}";
    }

    public class UpdatePolicyRequest
    {
        public string Rules { get; set; } = "{}";
    }

    public class RecordSecurityEventRequest
    {
        [Required] [MaxLength(64)] public string TenantId { get; set; } = string.Empty;
        [Required] [MaxLength(64)] public string EventType { get; set; } = string.Empty;
        [MaxLength(32)] public string Severity { get; set; } = "info";
        [MaxLength(256)] public string ActorId { get; set; } = string.Empty;
        [MaxLength(64)] public string SourceIp { get; set; } = string.Empty;
        [MaxLength(128)] public string DeviceFingerprint { get; set; } = string.Empty;
        [MaxLength(64)] public string GeoLocation { get; set; } = string.Empty;
        public string EventData { get; set; } = "{}";
    }

    public class ScheduleRotationRequest
    {
        [Required] [MaxLength(64)] public string CredentialId { get; set; } = string.Empty;
        [Required] [MaxLength(64)] public string TenantId { get; set; } = string.Empty;
        public DateTime RotationAt { get; set; } = DateTime.UtcNow.AddDays(90);
        [MaxLength(256)] public string InitiatedBy { get; set; } = "system";
    }

    public class RevokeCredentialRequest
    {
        [Required] [MaxLength(64)] public string CredentialId { get; set; } = string.Empty;
        [Required] [MaxLength(64)] public string TenantId { get; set; } = string.Empty;
        [MaxLength(256)] public string Reason { get; set; } = string.Empty;
        [MaxLength(256)] public string InitiatedBy { get; set; } = "system";
    }

    public class RiskAssessmentRequest
    {
        [Required] [MaxLength(64)] public string TenantId { get; set; } = string.Empty;
        [Required] [MaxLength(64)] public string SubjectType { get; set; } = string.Empty;
        [Required] [MaxLength(128)] public string SubjectId { get; set; } = string.Empty;
        public decimal JurisdictionScore { get; set; }
        public decimal BehaviorScore { get; set; }
        public decimal AnomalyScore { get; set; }
        public decimal DocumentScore { get; set; }
        public decimal IpReputationScore { get; set; }
    }

    public class RecordThreatRequest
    {
        [Required] [MaxLength(64)] public string TenantId { get; set; } = string.Empty;
        [Required] [MaxLength(64)] public string ThreatType { get; set; } = string.Empty;
        [MaxLength(32)] public string Severity { get; set; } = "medium";
        [MaxLength(64)] public string SourceIp { get; set; } = string.Empty;
        [MaxLength(256)] public string RequestPath { get; set; } = string.Empty;
        [MaxLength(128)] public string PayloadSignature { get; set; } = string.Empty;
        [MaxLength(128)] public string Nonce { get; set; } = string.Empty;
        public string Details { get; set; } = "{}";
        [MaxLength(32)] public string Action { get; set; } = "blocked";
    }

    public class ValidateSignatureRequest
    {
        public string Payload { get; set; } = string.Empty;
        public string Signature { get; set; } = string.Empty;
        public string Timestamp { get; set; } = string.Empty;
    }

    public class ValidateNonceRequest
    {
        public string Nonce { get; set; } = string.Empty;
    }

    public class CreateCompliancePolicyRequest
    {
        [Required] [MaxLength(64)] public string TenantId { get; set; } = string.Empty;
        [Required] [MaxLength(64)] public string Framework { get; set; } = string.Empty;
        [Required] [MaxLength(128)] public string ControlId { get; set; } = string.Empty;
        [Required] [MaxLength(256)] public string ControlName { get; set; } = string.Empty;
        [MaxLength(512)] public string Description { get; set; } = string.Empty;
    }

    public class AssessCompliancePolicyRequest
    {
        [Required] [MaxLength(32)] public string Status { get; set; } = string.Empty;
        public string Evidence { get; set; } = "[]";
        [MaxLength(256)] public string Assessor { get; set; } = string.Empty;
    }

    public class StartWorkflowRequest
    {
        [Required] [MaxLength(64)] public string TenantId { get; set; } = string.Empty;
        [Required] [MaxLength(64)] public string WorkflowType { get; set; } = string.Empty;
        [Required] [MaxLength(64)] public string StepName { get; set; } = string.Empty;
        public string Input { get; set; } = "{}";
    }

    public class CompleteStepRequest
    {
        public string Output { get; set; } = "{}";
    }

    public class FailStepRequest
    {
        [MaxLength(512)] public string ErrorMessage { get; set; } = string.Empty;
    }

    public class GovernanceLogRequest
    {
        [Required] [MaxLength(64)] public string TenantId { get; set; } = string.Empty;
        [Required] [MaxLength(64)] public string Category { get; set; } = string.Empty;
        [Required] [MaxLength(128)] public string EventType { get; set; } = string.Empty;
        [Required] [MaxLength(256)] public string Actor { get; set; } = string.Empty;
        [Required] [MaxLength(128)] public string ResourceType { get; set; } = string.Empty;
        [Required] [MaxLength(128)] public string ResourceId { get; set; } = string.Empty;
        public string EventData { get; set; } = "{}";
        public string PreviousState { get; set; } = "{}";
        public string NewState { get; set; } = "{}";
        [MaxLength(64)] public string IpAddress { get; set; } = string.Empty;
        [MaxLength(256)] public string UserAgent { get; set; } = string.Empty;
    }

    public class VerifyIntegrityRequest
    {
        [Required] [MaxLength(64)] public string TenantId { get; set; } = string.Empty;
        public long FromId { get; set; }
        public long ToId { get; set; }
        /// <summary>
        /// The artifact ID that must exist before integrity verification runs.
        /// Must be a non-empty, non-zero 32-hex-char string written by the artifact-writer service.
        /// </summary>
        [MaxLength(64)] public string? ArtifactId { get; set; }
    }

    public class RecordReliabilityEventRequest
    {
        [Required] [MaxLength(64)] public string TenantId { get; set; } = string.Empty;
        [Required] [MaxLength(64)] public string EventType { get; set; } = string.Empty;
        [Required] [MaxLength(128)] public string ServiceName { get; set; } = string.Empty;
        public string ReplayData { get; set; } = "{}";
        [MaxLength(128)] public string CorrelationId { get; set; } = string.Empty;
        [MaxLength(128)] public string IdempotencyKey { get; set; } = string.Empty;
    }

    public class CreateRecommendationRequest
    {
        [Required] [MaxLength(64)] public string TenantId { get; set; } = string.Empty;
        [Required] [MaxLength(64)] public string Category { get; set; } = string.Empty;
        [Required] [MaxLength(256)] public string Title { get; set; } = string.Empty;
        public string Description { get; set; } = string.Empty;
        [MaxLength(32)] public string Impact { get; set; } = "medium";
        [MaxLength(32)] public string Effort { get; set; } = "medium";
        public int Priority { get; set; } = 1;
    }

    public class RunAnalysisRequest
    {
        [Required] [MaxLength(64)] public string TenantId { get; set; } = string.Empty;
    }

    public class RunValidationGateRequest
    {
        [Required] [MaxLength(64)] public string TenantId { get; set; } = string.Empty;
        [Required] [MaxLength(64)] public string GateName { get; set; } = string.Empty;
        [MaxLength(256)] public string ValidatedBy { get; set; } = "system";
    }
}
