using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace Fabric.Data.Entities.EntityIntegration
{
    [Table("entities")]
    public class EntityEntity
    {
        [Key]
        [MaxLength(64)]
        public string EntityId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string ApplicationId { get; set; } = string.Empty;

        [Required]
        [MaxLength(256)]
        public string EntityName { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string EntityClass { get; set; } = string.Empty;

        [MaxLength(32)]
        public string Status { get; set; } = "provisioning";

        [MaxLength(32)]
        public string Tier { get; set; } = "standard";

        [MaxLength(256)]
        public string PrimaryDomain { get; set; } = string.Empty;

        [MaxLength(256)]
        public string AdminDomain { get; set; } = string.Empty;

        [Column(TypeName = "jsonb")]
        public string ApiCredentials { get; set; } = "{}";

        [Column(TypeName = "jsonb")]
        public string SigningKeys { get; set; } = "{}";

        [Column(TypeName = "jsonb")]
        public string AllowedScopes { get; set; } = "[]";

        [Column(TypeName = "jsonb")]
        public string RateLimits { get; set; } = "{}";

        [Column(TypeName = "jsonb")]
        public string IpAllowlist { get; set; } = "[]";

        [Column(TypeName = "jsonb")]
        public string PermissionTemplate { get; set; } = "{}";

        [Column(TypeName = "jsonb")]
        public string Contacts { get; set; } = "{}";

        [Column(TypeName = "jsonb")]
        public string EnabledModules { get; set; } = "[]";

        [Column(TypeName = "jsonb")]
        public string IntegrationConfig { get; set; } = "{}";

        [Column(TypeName = "jsonb")]
        public string CompliancePosture { get; set; } = "{}";

        [Column(TypeName = "jsonb")]
        public string SlaRules { get; set; } = "{}";

        [Column(TypeName = "jsonb")]
        public string RoutingLogic { get; set; } = "{}";

        [Column(TypeName = "jsonb")]
        public string AutomationTriggers { get; set; } = "[]";

        [Column(TypeName = "jsonb")]
        public string MonitoringThresholds { get; set; } = "{}";

        [Column(TypeName = "jsonb")]
        public string ApprovalRequirements { get; set; } = "{}";

        [Column(TypeName = "jsonb")]
        public string RiskModel { get; set; } = "{}";

        [Column(TypeName = "decimal(5,2)")]
        public decimal MaturityScore { get; set; }

        [Column(TypeName = "decimal(5,2)")]
        public decimal RiskScore { get; set; }

        public bool DirectoryListed { get; set; } = true;

        public int ConfigVersion { get; set; } = 1;

        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
        public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;
        public DateTime? ActivatedAt { get; set; }
        public DateTime? SuspendedAt { get; set; }
        public DateTime? DeactivatedAt { get; set; }

        [MaxLength(64)]
        public string AuditHash { get; set; } = string.Empty;
    }

    [Table("entity_credentials")]
    public class EntityCredentialEntity
    {
        [Key]
        [MaxLength(64)]
        public string CredentialId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string EntityId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string CredentialType { get; set; } = string.Empty;

        [MaxLength(512)]
        public string CredentialValue { get; set; } = string.Empty;

        [Column(TypeName = "jsonb")]
        public string Metadata { get; set; } = "{}";

        [MaxLength(32)]
        public string Status { get; set; } = "active";

        public DateTime IssuedAt { get; set; } = DateTime.UtcNow;
        public DateTime? ExpiresAt { get; set; }
        public DateTime? RevokedAt { get; set; }
        public DateTime? LastUsedAt { get; set; }
        public DateTime? LastRotatedAt { get; set; }

        public int UsageCount { get; set; }

        [MaxLength(64)]
        public string AuditHash { get; set; } = string.Empty;

        [ForeignKey("EntityId")]
        public EntityEntity? Entity { get; set; }
    }

    [Table("entity_integrations")]
    public class EntityIntegrationEntity
    {
        [Key]
        [MaxLength(64)]
        public string IntegrationId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string EntityId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string IntegrationType { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string Protocol { get; set; } = string.Empty;

        [MaxLength(256)]
        public string Endpoint { get; set; } = string.Empty;

        [MaxLength(32)]
        public string Status { get; set; } = "configuring";

        [Column(TypeName = "jsonb")]
        public string SchemaMapping { get; set; } = "{}";

        [Column(TypeName = "jsonb")]
        public string TransformationRules { get; set; } = "[]";

        [Column(TypeName = "jsonb")]
        public string ReconciliationConfig { get; set; } = "{}";

        [Column(TypeName = "jsonb")]
        public string ReplayConfig { get; set; } = "{}";

        [Column(TypeName = "jsonb")]
        public string IdempotencyConfig { get; set; } = "{}";

        [Column(TypeName = "jsonb")]
        public string HealthStatus { get; set; } = "{}";

        [Column(TypeName = "jsonb")]
        public string Metrics { get; set; } = "{}";

        public int ConfigVersion { get; set; } = 1;

        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
        public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;
        public DateTime? LastSyncAt { get; set; }

        [MaxLength(64)]
        public string AuditHash { get; set; } = string.Empty;

        [ForeignKey("EntityId")]
        public EntityEntity? Entity { get; set; }
    }

    [Table("entity_risk_assessments")]
    public class EntityRiskAssessmentEntity
    {
        [Key]
        [MaxLength(64)]
        public string AssessmentId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string EntityId { get; set; } = string.Empty;

        [Column(TypeName = "decimal(5,2)")]
        public decimal OverallRiskScore { get; set; }

        [Column(TypeName = "decimal(5,2)")]
        public decimal BehaviorScore { get; set; }

        [Column(TypeName = "decimal(5,2)")]
        public decimal UptimeScore { get; set; }

        [Column(TypeName = "decimal(5,2)")]
        public decimal ComplianceScore { get; set; }

        [Column(TypeName = "decimal(5,2)")]
        public decimal AnomalyScore { get; set; }

        [Column(TypeName = "decimal(5,2)")]
        public decimal IncidentScore { get; set; }

        [Column(TypeName = "jsonb")]
        public string RiskFactors { get; set; } = "[]";

        [Column(TypeName = "jsonb")]
        public string Mitigations { get; set; } = "[]";

        [MaxLength(32)]
        public string RiskLevel { get; set; } = "low";

        public DateTime AssessedAt { get; set; } = DateTime.UtcNow;

        public DateTime? NextAssessmentAt { get; set; }

        [MaxLength(64)]
        public string AuditHash { get; set; } = string.Empty;

        [ForeignKey("EntityId")]
        public EntityEntity? Entity { get; set; }
    }

    [Table("entity_audit_trail")]
    public class EntityAuditTrailEntity
    {
        [Key]
        [DatabaseGenerated(DatabaseGeneratedOption.Identity)]
        public long Id { get; set; }

        [Required]
        [MaxLength(64)]
        public string EntityId { get; set; } = string.Empty;

        [Required]
        [MaxLength(128)]
        public string EventType { get; set; } = string.Empty;

        [Required]
        [MaxLength(256)]
        public string Actor { get; set; } = string.Empty;

        [Column(TypeName = "jsonb")]
        public string EventData { get; set; } = "{}";

        [MaxLength(64)]
        public string IpAddress { get; set; } = string.Empty;

        [MaxLength(256)]
        public string UserAgent { get; set; } = string.Empty;

        [MaxLength(64)]
        public string CorrelationId { get; set; } = string.Empty;

        [MaxLength(64)]
        public string AuditHash { get; set; } = string.Empty;

        public bool IsImmutable { get; set; } = true;

        public DateTime OccurredAt { get; set; } = DateTime.UtcNow;

        public DateTime RetentionExpiresAt { get; set; } = DateTime.UtcNow.AddDays(2555);
    }

    [Table("entity_metrics_snapshots")]
    public class EntityMetricsSnapshotEntity
    {
        [Key]
        [DatabaseGenerated(DatabaseGeneratedOption.Identity)]
        public long Id { get; set; }

        [Required]
        [MaxLength(64)]
        public string EntityId { get; set; } = string.Empty;

        [MaxLength(64)]
        public string IntegrationId { get; set; } = string.Empty;

        [Column(TypeName = "decimal(10,2)")]
        public decimal LatencyMs { get; set; }

        [Column(TypeName = "decimal(5,4)")]
        public decimal ErrorRate { get; set; }

        public long ThroughputRpm { get; set; }

        public long RetryCount { get; set; }

        [MaxLength(32)]
        public string HealthStatus { get; set; } = "healthy";

        [Column(TypeName = "jsonb")]
        public string DetailedMetrics { get; set; } = "{}";

        [Column(TypeName = "jsonb")]
        public string AnomalyDetection { get; set; } = "{}";

        public DateTime RecordedAt { get; set; } = DateTime.UtcNow;
    }

    [Table("entity_compliance_mappings")]
    public class EntityComplianceMappingEntity
    {
        [Key]
        [MaxLength(64)]
        public string MappingId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string EntityId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string Framework { get; set; } = string.Empty;

        [Required]
        [MaxLength(128)]
        public string ControlId { get; set; } = string.Empty;

        [MaxLength(256)]
        public string ControlDescription { get; set; } = string.Empty;

        [MaxLength(32)]
        public string ComplianceStatus { get; set; } = "pending";

        [Column(TypeName = "jsonb")]
        public string Evidence { get; set; } = "[]";

        [Column(TypeName = "jsonb")]
        public string GapAnalysis { get; set; } = "{}";

        public DateTime? LastAssessedAt { get; set; }
        public DateTime? NextReviewAt { get; set; }
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

        [MaxLength(64)]
        public string AuditHash { get; set; } = string.Empty;

        [ForeignKey("EntityId")]
        public EntityEntity? Entity { get; set; }
    }

    [Table("entity_config_versions")]
    public class EntityConfigVersionEntity
    {
        [Key]
        [DatabaseGenerated(DatabaseGeneratedOption.Identity)]
        public long Id { get; set; }

        [Required]
        [MaxLength(64)]
        public string EntityId { get; set; } = string.Empty;

        public int Version { get; set; }

        [Required]
        [MaxLength(64)]
        public string ConfigType { get; set; } = string.Empty;

        [Column(TypeName = "jsonb")]
        public string ConfigData { get; set; } = "{}";

        [MaxLength(256)]
        public string ChangedBy { get; set; } = string.Empty;

        [MaxLength(1024)]
        public string ChangeReason { get; set; } = string.Empty;

        [MaxLength(64)]
        public string AuditHash { get; set; } = string.Empty;

        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

        [ForeignKey("EntityId")]
        public EntityEntity? Entity { get; set; }
    }

    [Table("entity_governance_policies")]
    public class EntityGovernancePolicyEntity
    {
        [Key]
        [MaxLength(64)]
        public string PolicyId { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string EntityId { get; set; } = string.Empty;

        [Required]
        [MaxLength(128)]
        public string PolicyType { get; set; } = string.Empty;

        [Required]
        [MaxLength(256)]
        public string PolicyName { get; set; } = string.Empty;

        [Column(TypeName = "jsonb")]
        public string PolicyRules { get; set; } = "{}";

        [MaxLength(32)]
        public string EnforcementLevel { get; set; } = "enforced";

        public bool IsActive { get; set; } = true;

        public int Version { get; set; } = 1;

        [MaxLength(256)]
        public string CreatedBy { get; set; } = string.Empty;

        [MaxLength(64)]
        public string AuditHash { get; set; } = string.Empty;

        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
        public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;

        [ForeignKey("EntityId")]
        public EntityEntity? Entity { get; set; }
    }

    [Table("entity_security_events")]
    public class EntitySecurityEventEntity
    {
        [Key]
        [DatabaseGenerated(DatabaseGeneratedOption.Identity)]
        public long Id { get; set; }

        [Required]
        [MaxLength(64)]
        public string EntityId { get; set; } = string.Empty;

        [Required]
        [MaxLength(128)]
        public string EventType { get; set; } = string.Empty;

        [Required]
        [MaxLength(32)]
        public string Severity { get; set; } = "info";

        [Column(TypeName = "jsonb")]
        public string EventData { get; set; } = "{}";

        [MaxLength(64)]
        public string SourceIp { get; set; } = string.Empty;

        [MaxLength(256)]
        public string UserAgent { get; set; } = string.Empty;

        [MaxLength(32)]
        public string ActionTaken { get; set; } = "logged";

        [MaxLength(64)]
        public string CorrelationId { get; set; } = string.Empty;

        [MaxLength(64)]
        public string AuditHash { get; set; } = string.Empty;

        public bool IsImmutable { get; set; } = true;

        public DateTime OccurredAt { get; set; } = DateTime.UtcNow;

        public DateTime RetentionExpiresAt { get; set; } = DateTime.UtcNow.AddDays(2555);
    }
}
