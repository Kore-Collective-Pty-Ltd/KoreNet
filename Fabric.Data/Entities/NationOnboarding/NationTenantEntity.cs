using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace Fabric.Data.Entities.NationOnboarding
{
    [Table("nation_tenants")]
    public class NationTenantEntity
    {
        [Key]
        [Column("tenant_id")]
        public string TenantId { get; set; } = string.Empty;

        [Column("application_id")]
        public string ApplicationId { get; set; } = string.Empty;

        [Column("entity_type")]
        public string EntityType { get; set; } = string.Empty;

        [Column("legal_name")]
        public string LegalName { get; set; } = string.Empty;

        [Column("short_name")]
        public string ShortName { get; set; } = string.Empty;

        [Column("portal_domain")]
        public string PortalDomain { get; set; } = string.Empty;

        [Column("admin_portal_domain")]
        public string AdminPortalDomain { get; set; } = string.Empty;

        [Column("onboarding_site_url")]
        public string OnboardingSiteUrl { get; set; } = string.Empty;

        [Column("user_onboarding_site_url")]
        public string UserOnboardingSiteUrl { get; set; } = string.Empty;

        [Column("rbac_template")]
        public string RbacTemplate { get; set; } = "{}";

        [Column("enabled_modules")]
        public string EnabledModules { get; set; } = "[]";

        [Column("ip_allowlist")]
        public string IpAllowlist { get; set; } = "[]";

        [Column("jwt_validity_days")]
        public int JwtValidityDays { get; set; } = 7;

        [Column("mtls_enabled")]
        public bool MtlsEnabled { get; set; } = true;

        [Column("dual_trust_roots")]
        public bool DualTrustRoots { get; set; }

        [Column("dual_control_enabled")]
        public bool DualControlEnabled { get; set; }

        [Column("status")]
        public string Status { get; set; } = "provisioning";

        [Column("created_at")]
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

        [Column("updated_at")]
        public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;

        [Column("activated_at")]
        public DateTime? ActivatedAt { get; set; }

        [Column("deactivated_at")]
        public DateTime? DeactivatedAt { get; set; }
    }

    [Table("nation_tenant_credentials")]
    public class NationTenantCredentialEntity
    {
        [Key]
        [Column("credential_id")]
        public string CredentialId { get; set; } = string.Empty;

        [Column("tenant_id")]
        public string TenantId { get; set; } = string.Empty;

        [Column("credential_type")]
        public string CredentialType { get; set; } = string.Empty;

        [Column("credential_purpose")]
        public string CredentialPurpose { get; set; } = string.Empty;

        [Column("trust_root")]
        public string TrustRoot { get; set; } = "government";

        [Column("issued_at")]
        public DateTime IssuedAt { get; set; } = DateTime.UtcNow;

        [Column("expires_at")]
        public DateTime ExpiresAt { get; set; }

        [Column("revoked_at")]
        public DateTime? RevokedAt { get; set; }

        [Column("is_active")]
        public bool IsActive { get; set; } = true;

        [Column("metadata")]
        public string Metadata { get; set; } = "{}";
    }

    [Table("nation_tenant_roles")]
    public class NationTenantRoleEntity
    {
        [Key]
        [Column("role_id")]
        public string RoleId { get; set; } = string.Empty;

        [Column("tenant_id")]
        public string TenantId { get; set; } = string.Empty;

        [Column("role_name")]
        public string RoleName { get; set; } = string.Empty;

        [Column("role_category")]
        public string RoleCategory { get; set; } = string.Empty;

        [Column("permissions")]
        public string Permissions { get; set; } = "[]";

        [Column("requires_dual_control")]
        public bool RequiresDualControl { get; set; }

        [Column("approval_chain")]
        public string ApprovalChain { get; set; } = "government";

        [Column("is_active")]
        public bool IsActive { get; set; } = true;

        [Column("created_at")]
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
    }

    [Table("nation_tenant_modules")]
    public class NationTenantModuleEntity
    {
        [Key]
        [Column("module_id")]
        public string ModuleId { get; set; } = string.Empty;

        [Column("tenant_id")]
        public string TenantId { get; set; } = string.Empty;

        [Column("module_name")]
        public string ModuleName { get; set; } = string.Empty;

        [Column("module_version")]
        public string ModuleVersion { get; set; } = "77777.7.7";

        [Column("status")]
        public string Status { get; set; } = "disabled";

        [Column("kill_switch_active")]
        public bool KillSwitchActive { get; set; }

        [Column("metrics_endpoint")]
        public string MetricsEndpoint { get; set; } = string.Empty;

        [Column("config_json")]
        public string ConfigJson { get; set; } = "{}";

        [Column("enabled_at")]
        public DateTime? EnabledAt { get; set; }

        [Column("disabled_at")]
        public DateTime? DisabledAt { get; set; }

        [Column("created_at")]
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
    }

    [Table("nation_report_subscriptions")]
    public class NationReportSubscriptionEntity
    {
        [Key]
        [Column("subscription_id")]
        public string SubscriptionId { get; set; } = string.Empty;

        [Column("tenant_id")]
        public string TenantId { get; set; } = string.Empty;

        [Column("report_type")]
        public string ReportType { get; set; } = string.Empty;

        [Column("delivery_method")]
        public string DeliveryMethod { get; set; } = "email";

        [Column("schedule_cron")]
        public string ScheduleCron { get; set; } = string.Empty;

        [Column("recipients")]
        public string Recipients { get; set; } = "[]";

        [Column("threshold_config")]
        public string ThresholdConfig { get; set; } = "{}";

        [Column("is_active")]
        public bool IsActive { get; set; } = true;

        [Column("created_at")]
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

        [Column("updated_at")]
        public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;
    }

    [Table("nation_sovereign_audit_log")]
    public class NationSovereignAuditLogEntity
    {
        [Key]
        [DatabaseGenerated(DatabaseGeneratedOption.Identity)]
        [Column("id")]
        public long Id { get; set; }

        [Column("tenant_id")]
        public string TenantId { get; set; } = string.Empty;

        [Column("entity_type")]
        public string EntityType { get; set; } = string.Empty;

        [Column("action")]
        public string Action { get; set; } = string.Empty;

        [Column("actor")]
        public string Actor { get; set; } = string.Empty;

        [Column("actor_chain")]
        public string ActorChain { get; set; } = "government";

        [Column("resource")]
        public string Resource { get; set; } = string.Empty;

        [Column("detail")]
        public string Detail { get; set; } = "{}";

        [Column("ip_address")]
        public string IpAddress { get; set; } = string.Empty;

        [Column("device_posture")]
        public string DevicePosture { get; set; } = "{}";

        [Column("geo_location")]
        public string GeoLocation { get; set; } = string.Empty;

        [Column("risk_level")]
        public string RiskLevel { get; set; } = "low";

        [Column("policy_check_result")]
        public string PolicyCheckResult { get; set; } = "pass";

        [Column("evidence_hash")]
        public string EvidenceHash { get; set; } = string.Empty;

        [Column("is_reversible")]
        public bool IsReversible { get; set; }

        [Column("reversed_at")]
        public DateTime? ReversedAt { get; set; }

        [Column("retention_expires_at")]
        public DateTime RetentionExpiresAt { get; set; }

        [Column("occurred_at")]
        public DateTime OccurredAt { get; set; } = DateTime.UtcNow;
    }

    [Table("nation_compliance_evidence")]
    public class NationComplianceEvidenceEntity
    {
        [Key]
        [Column("evidence_id")]
        public string EvidenceId { get; set; } = string.Empty;

        [Column("tenant_id")]
        public string TenantId { get; set; } = string.Empty;

        [Column("policy_pack")]
        public string PolicyPack { get; set; } = string.Empty;

        [Column("evidence_type")]
        public string EvidenceType { get; set; } = string.Empty;

        [Column("who")]
        public string Who { get; set; } = string.Empty;

        [Column("what")]
        public string What { get; set; } = string.Empty;

        [Column("why")]
        public string Why { get; set; } = string.Empty;

        [Column("approval_chain")]
        public string ApprovalChain { get; set; } = "[]";

        [Column("evidence_data")]
        public string EvidenceData { get; set; } = "{}";

        [Column("is_compliant")]
        public bool IsCompliant { get; set; }

        [Column("generated_at")]
        public DateTime GeneratedAt { get; set; } = DateTime.UtcNow;
    }
}
