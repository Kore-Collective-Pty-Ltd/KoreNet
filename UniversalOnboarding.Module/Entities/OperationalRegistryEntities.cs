using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Metadata.Builders;

namespace UniversalOnboarding.Module.Entities;

/// <summary>
/// Notification registry (§2) — the MSSQL system of record for outbound
/// notifications. Delivery state machine: QUEUED → SENT | FAILED (attempts++)
/// with SUPPRESSED terminal; a FAILED row may be re-queued for retry.
/// </summary>
[Table("notifications", Schema = "registry")]
public class NotificationEntity
{
    [Key]
    [Column("notification_id")]
    public Guid NotificationId { get; set; } = Guid.NewGuid();

    /// <summary>Recipient reference — KoreID, e-mail address, Teams channel, webhook URI …</summary>
    [Required]
    [Column("recipient_ref")]
    [MaxLength(256)]
    public string RecipientRef { get; set; } = string.Empty;

    /// <summary>email | teams | sms | webhook.</summary>
    [Required]
    [Column("channel")]
    [MaxLength(16)]
    public string Channel { get; set; } = string.Empty;

    [Column("template_key")]
    [MaxLength(128)]
    public string TemplateKey { get; set; } = string.Empty;

    /// <summary>Rendered template payload (non-secret data only).</summary>
    [Column("payload_json")]
    public string PayloadJson { get; set; } = "{}";

    /// <summary>QUEUED | SENT | FAILED | SUPPRESSED.</summary>
    [Required]
    [Column("state")]
    [MaxLength(16)]
    public string State { get; set; } = NotificationState.Queued;

    /// <summary>Delivery attempts — incremented on each failed send.</summary>
    [Column("attempts")]
    public int Attempts { get; set; }

    /// <summary>Caller-supplied correlation id (COR-… / onboarding chain).</summary>
    [Column("correlation_id")]
    [MaxLength(64)]
    public string CorrelationId { get; set; } = string.Empty;

    [Column("sent_at")]
    public DateTime? SentAt { get; set; }

    [Column("created_at")]
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

    [Timestamp]
    [Column("row_version")]
    public byte[] RowVersion { get; set; } = Array.Empty<byte>();
}

/// <summary>Notification states (§2). QUEUED → SENT | FAILED, SUPPRESSED terminal.</summary>
public static class NotificationState
{
    public const string Queued = "QUEUED";
    public const string Sent = "SENT";
    public const string Failed = "FAILED";
    public const string Suppressed = "SUPPRESSED";

    public static readonly string[] All = { Queued, Sent, Failed, Suppressed };
}

/// <summary>Notification channels (§2): email | teams | sms | webhook.</summary>
public static class NotificationChannel
{
    public const string Email = "email";
    public const string Teams = "teams";
    public const string Sms = "sms";
    public const string Webhook = "webhook";

    public static readonly string[] All = { Email, Teams, Sms, Webhook };
}

/// <summary>
/// SLA definition registry (§2) — per-tenant service-level objectives as data:
/// metric, target and evaluation window consumed by monitoring/drift checks.
/// </summary>
[Table("sla_definitions", Schema = "registry")]
public class SlaDefinitionEntity
{
    [Key]
    [Column("sla_id")]
    public Guid SlaId { get; set; } = Guid.NewGuid();

    [Column("tenant_id")]
    [MaxLength(64)]
    public string TenantId { get; set; } = string.Empty;

    [Required]
    [Column("name")]
    [MaxLength(256)]
    public string Name { get; set; } = string.Empty;

    /// <summary>Measured metric key, e.g. latency_p95 | error_rate | availability.</summary>
    [Required]
    [Column("metric")]
    [MaxLength(128)]
    public string Metric { get; set; } = string.Empty;

    /// <summary>Threshold the metric must satisfy inside the window.</summary>
    [Column("target_value")]
    public double TargetValue { get; set; }

    /// <summary>Unit of target_value: ms | percent | count …</summary>
    [Column("unit")]
    [MaxLength(32)]
    public string Unit { get; set; } = string.Empty;

    /// <summary>Evaluation window in minutes.</summary>
    [Column("window_minutes")]
    public int WindowMinutes { get; set; }

    /// <summary>Breach severity: low | medium | high | critical.</summary>
    [Column("severity")]
    [MaxLength(16)]
    public string Severity { get; set; } = "medium";

    [Column("active")]
    public bool Active { get; set; } = true;

    [Timestamp]
    [Column("row_version")]
    public byte[] RowVersion { get; set; } = Array.Empty<byte>();
}

/// <summary>
/// Support case registry (§2) — tenant-facing support cases raised during or
/// after onboarding. OPEN → TRIAGED → IN_PROGRESS → RESOLVED → CLOSED.
/// </summary>
[Table("support_cases", Schema = "registry")]
public class SupportCaseEntity
{
    [Key]
    [Column("case_id")]
    public Guid CaseId { get; set; } = Guid.NewGuid();

    [Column("tenant_id")]
    [MaxLength(64)]
    public string TenantId { get; set; } = string.Empty;

    [Required]
    [Column("subject")]
    [MaxLength(512)]
    public string Subject { get; set; } = string.Empty;

    /// <summary>billing | technical | access | incident | enquiry …</summary>
    [Column("category")]
    [MaxLength(64)]
    public string Category { get; set; } = string.Empty;

    /// <summary>low | medium | high | critical.</summary>
    [Column("severity")]
    [MaxLength(16)]
    public string Severity { get; set; } = "medium";

    /// <summary>OPEN | TRIAGED | IN_PROGRESS | RESOLVED | CLOSED.</summary>
    [Required]
    [Column("state")]
    [MaxLength(16)]
    public string State { get; set; } = SupportCaseState.Open;

    /// <summary>Agent/operator the case is assigned to.</summary>
    [Column("assignee")]
    [MaxLength(256)]
    public string Assignee { get; set; } = string.Empty;

    [Required]
    [Column("opened_by")]
    [MaxLength(256)]
    public string OpenedBy { get; set; } = string.Empty;

    /// <summary>Correlation id linking the case to its originating flow.</summary>
    [Column("correlation_id")]
    [MaxLength(64)]
    public string CorrelationId { get; set; } = string.Empty;

    [Column("opened_at")]
    public DateTime OpenedAt { get; set; } = DateTime.UtcNow;

    [Column("resolved_at")]
    public DateTime? ResolvedAt { get; set; }

    [Timestamp]
    [Column("row_version")]
    public byte[] RowVersion { get; set; } = Array.Empty<byte>();
}

/// <summary>Support case states (§2): OPEN → TRIAGED → IN_PROGRESS → RESOLVED → CLOSED.</summary>
public static class SupportCaseState
{
    public const string Open = "OPEN";
    public const string Triaged = "TRIAGED";
    public const string InProgress = "IN_PROGRESS";
    public const string Resolved = "RESOLVED";
    public const string Closed = "CLOSED";

    public static readonly string[] All = { Open, Triaged, InProgress, Resolved, Closed };
}

/// <summary>
/// Integration registry (§2) — catalogue of external integrations a tenant or
/// the platform depends on: APIs, connectors, adapters, eventing and databases,
/// with health tracking for drift/monitoring (§29).
/// </summary>
[Table("integrations", Schema = "registry")]
public class IntegrationRegistryEntity
{
    [Key]
    [Column("integration_id")]
    public Guid IntegrationId { get; set; } = Guid.NewGuid();

    /// <summary>Owning tenant; NULL/empty for platform-level integrations.</summary>
    [Column("tenant_id")]
    [MaxLength(64)]
    public string? TenantId { get; set; }

    [Required]
    [Column("integration_key")]
    [MaxLength(128)]
    public string IntegrationKey { get; set; } = string.Empty;

    /// <summary>api | connector | adapter | eventing | database.</summary>
    [Required]
    [Column("type")]
    [MaxLength(16)]
    public string Type { get; set; } = string.Empty;

    [Column("endpoint")]
    [MaxLength(512)]
    public string Endpoint { get; set; } = string.Empty;

    /// <summary>managed_identity | workload_identity | client_cert | api_key | oauth2 | none.</summary>
    [Column("auth_method")]
    [MaxLength(64)]
    public string AuthMethod { get; set; } = string.Empty;

    /// <summary>production | staging | test | development.</summary>
    [Column("environment")]
    [MaxLength(32)]
    public string Environment { get; set; } = "production";

    [Column("owner")]
    [MaxLength(128)]
    public string Owner { get; set; } = string.Empty;

    /// <summary>DRAFT | ACTIVE | DISABLED | RETIRED.</summary>
    [Required]
    [Column("status")]
    [MaxLength(16)]
    public string Status { get; set; } = IntegrationStatus.Draft;

    /// <summary>healthy | degraded | down | unknown — refreshed by health probes.</summary>
    [Column("health_status")]
    [MaxLength(32)]
    public string HealthStatus { get; set; } = "unknown";

    [Column("last_health_at")]
    public DateTime? LastHealthAt { get; set; }

    [Column("created_at")]
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

    [Timestamp]
    [Column("row_version")]
    public byte[] RowVersion { get; set; } = Array.Empty<byte>();
}

/// <summary>Integration types (§2): api | connector | adapter | eventing | database.</summary>
public static class IntegrationType
{
    public const string Api = "api";
    public const string Connector = "connector";
    public const string Adapter = "adapter";
    public const string Eventing = "eventing";
    public const string Database = "database";

    public static readonly string[] All = { Api, Connector, Adapter, Eventing, Database };
}

/// <summary>Integration lifecycle states (§2): DRAFT → ACTIVE → DISABLED → RETIRED.</summary>
public static class IntegrationStatus
{
    public const string Draft = "DRAFT";
    public const string Active = "ACTIVE";
    public const string Disabled = "DISABLED";
    public const string Retired = "RETIRED";

    public static readonly string[] All = { Draft, Active, Disabled, Retired };
}

/// <summary>
/// Configuration item registry (§2 / §54 configuration-as-data) — append-only
/// versioned configuration. An upsert for an existing (scope, scope_ref,
/// config_key) always creates version = max + 1; history is never overwritten.
/// </summary>
[Table("configuration_items", Schema = "registry")]
public class ConfigurationItemEntity
{
    [Key]
    [Column("config_id")]
    public Guid ConfigId { get; set; } = Guid.NewGuid();

    /// <summary>global | tenant | module.</summary>
    [Required]
    [Column("scope")]
    [MaxLength(16)]
    public string Scope { get; set; } = ConfigurationScope.Global;

    /// <summary>Scope reference — tenant id / module key; empty for global scope.</summary>
    [Column("scope_ref")]
    [MaxLength(128)]
    public string ScopeRef { get; set; } = string.Empty;

    [Required]
    [Column("config_key")]
    [MaxLength(256)]
    public string ConfigKey { get; set; } = string.Empty;

    /// <summary>The configuration document for this version.</summary>
    [Column("config_json")]
    public string ConfigJson { get; set; } = "{}";

    /// <summary>Monotonic per (scope, scope_ref, config_key); assigned by the service.</summary>
    [Column("version")]
    public int Version { get; set; } = 1;

    [Column("updated_by")]
    [MaxLength(256)]
    public string UpdatedBy { get; set; } = string.Empty;

    [Column("updated_at")]
    public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;

    [Timestamp]
    [Column("row_version")]
    public byte[] RowVersion { get; set; } = Array.Empty<byte>();
}

/// <summary>Configuration scopes (§2): global | tenant | module.</summary>
public static class ConfigurationScope
{
    public const string Global = "global";
    public const string Tenant = "tenant";
    public const string Module = "module";

    public static readonly string[] All = { Global, Tenant, Module };
}

/// <summary>
/// Document metadata registry (§2) — metadata side of every document artefact
/// (KYC packs, contracts, generated evidence). The binary lives in blob storage;
/// this row is the searchable record: type, title, storage reference, hash,
/// classification and retention horizon.
/// </summary>
[Table("document_metadata", Schema = "registry")]
public class DocumentMetadataEntity
{
    [Key]
    [Column("doc_meta_id")]
    public Guid DocMetaId { get; set; } = Guid.NewGuid();

    [Column("tenant_id")]
    [MaxLength(64)]
    public string TenantId { get; set; } = string.Empty;

    /// <summary>kyc | kyb | contract | evidence | generated | policy …</summary>
    [Required]
    [Column("doc_type")]
    [MaxLength(64)]
    public string DocType { get; set; } = string.Empty;

    [Required]
    [Column("title")]
    [MaxLength(256)]
    public string Title { get; set; } = string.Empty;

    /// <summary>Storage pointer — e.g. blob:// container/path. Never the document itself.</summary>
    [Required]
    [Column("storage_ref")]
    [MaxLength(512)]
    public string StorageRef { get; set; } = string.Empty;

    /// <summary>SHA-256 of the stored artefact — integrity + dedupe.</summary>
    [Column("hash")]
    [MaxLength(64)]
    public string Hash { get; set; } = string.Empty;

    /// <summary>public | internal | confidential | restricted.</summary>
    [Column("classification")]
    [MaxLength(32)]
    public string Classification { get; set; } = "internal";

    /// <summary>Retention horizon — after this the artefact is eligible for purge (§44 retention checks).</summary>
    [Column("retention_until")]
    public DateTime? RetentionUntil { get; set; }

    [Column("uploaded_by")]
    [MaxLength(256)]
    public string UploadedBy { get; set; } = string.Empty;

    [Column("created_at")]
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

    [Timestamp]
    [Column("row_version")]
    public byte[] RowVersion { get; set; } = Array.Empty<byte>();
}

/// <summary>
/// Credential metadata registry (§2, §48) — the metadata side of issued
/// credentials: type, subject, Key Vault reference, expiry and rotation state.
/// NEVER-STORE-SECRETS INVARIANT: keyvault_ref is mandatory and must be a
/// kv:// reference — secret material is never persisted (also enforced by
/// CK_credmeta_ref_shape).
/// </summary>
[Table("credential_metadata", Schema = "registry")]
public class CredentialMetadataEntity
{
    [Key]
    [Column("cred_meta_id")]
    public Guid CredMetaId { get; set; } = Guid.NewGuid();

    [Column("tenant_id")]
    [MaxLength(64)]
    public string TenantId { get; set; } = string.Empty;

    /// <summary>managed_identity | workload_identity | service_principal | client_cert | mtls | signing | encryption.</summary>
    [Required]
    [Column("cred_type")]
    [MaxLength(32)]
    public string CredType { get; set; } = string.Empty;

    /// <summary>REQUIRED kv:// reference — the only artefact this registry may hold.</summary>
    [Required]
    [Column("keyvault_ref")]
    [MaxLength(512)]
    public string KeyVaultRef { get; set; } = string.Empty;

    /// <summary>What the credential binds to — module key, endpoint, entity name.</summary>
    [Column("subject")]
    [MaxLength(256)]
    public string Subject { get; set; } = string.Empty;

    [Column("expires_at")]
    public DateTime? ExpiresAt { get; set; }

    /// <summary>When rotation becomes due — consumed by rotation sweeps.</summary>
    [Column("rotation_due")]
    public DateTime? RotationDue { get; set; }

    /// <summary>ACTIVE | ROTATING | EXPIRED | REVOKED — ACTIVE→ROTATING→ACTIVE|EXPIRED|REVOKED.</summary>
    [Required]
    [Column("state")]
    [MaxLength(16)]
    public string State { get; set; } = CredentialMetadataState.Active;

    [Column("created_at")]
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

    [Timestamp]
    [Column("row_version")]
    public byte[] RowVersion { get; set; } = Array.Empty<byte>();
}

/// <summary>Credential types (§48): identity, principal and certificate classes.</summary>
public static class CredentialMetadataType
{
    public const string ManagedIdentity = "managed_identity";
    public const string WorkloadIdentity = "workload_identity";
    public const string ServicePrincipal = "service_principal";
    public const string ClientCert = "client_cert";
    public const string Mtls = "mtls";
    public const string Signing = "signing";
    public const string Encryption = "encryption";

    public static readonly string[] All =
    {
        ManagedIdentity, WorkloadIdentity, ServicePrincipal,
        ClientCert, Mtls, Signing, Encryption
    };
}

/// <summary>Credential states (§2): ACTIVE→ROTATING→ACTIVE|EXPIRED|REVOKED; EXPIRED/REVOKED terminal.</summary>
public static class CredentialMetadataState
{
    public const string Active = "ACTIVE";
    public const string Rotating = "ROTATING";
    public const string Expired = "EXPIRED";
    public const string Revoked = "REVOKED";

    public static readonly string[] All = { Active, Rotating, Expired, Revoked };
}

/// <summary>
/// Certificate registry (§2, §29/§48) — every certificate the platform holds or
/// issues, tracked by thumbprint with validity window and state. The
/// MarkExpiredSweepAsync job drives VALID → EXPIRING (&lt;30d) → EXPIRED.
/// </summary>
[Table("certificates", Schema = "registry")]
public class CertificateRegistryEntity
{
    [Key]
    [Column("cert_id")]
    public Guid CertId { get; set; } = Guid.NewGuid();

    [Column("tenant_id")]
    [MaxLength(64)]
    public string TenantId { get; set; } = string.Empty;

    /// <summary>Certificate thumbprint — unique per tenant (dedupe key).</summary>
    [Required]
    [Column("thumbprint")]
    [MaxLength(128)]
    public string Thumbprint { get; set; } = string.Empty;

    [Required]
    [Column("subject")]
    [MaxLength(256)]
    public string Subject { get; set; } = string.Empty;

    [Column("issuer")]
    [MaxLength(256)]
    public string Issuer { get; set; } = string.Empty;

    /// <summary>tls | mtls | signing | encryption | code_signing …</summary>
    [Column("purpose")]
    [MaxLength(64)]
    public string Purpose { get; set; } = string.Empty;

    [Column("not_before")]
    public DateTime NotBefore { get; set; }

    [Column("not_after")]
    public DateTime NotAfter { get; set; }

    /// <summary>Optional kv:// reference when the cert material lives in Key Vault.</summary>
    [Column("keyvault_ref")]
    [MaxLength(512)]
    public string? KeyVaultRef { get; set; }

    /// <summary>VALID | EXPIRING | EXPIRED | REVOKED.</summary>
    [Required]
    [Column("state")]
    [MaxLength(16)]
    public string State { get; set; } = CertificateState.Valid;

    [Column("created_at")]
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

    [Timestamp]
    [Column("row_version")]
    public byte[] RowVersion { get; set; } = Array.Empty<byte>();
}

/// <summary>Certificate states (§2): VALID → EXPIRING → EXPIRED | REVOKED (REVOKED terminal).</summary>
public static class CertificateState
{
    public const string Valid = "VALID";
    public const string Expiring = "EXPIRING";
    public const string Expired = "EXPIRED";
    public const string Revoked = "REVOKED";

    public static readonly string[] All = { Valid, Expiring, Expired, Revoked };
}

/// <summary>
/// Role definition registry (§2) — platform RBAC roles as data. role_key is the
/// stable reference used by modules and approval chains; permissions_json lists
/// granted permission keys.
/// </summary>
[Table("roles", Schema = "registry")]
public class RoleDefinitionEntity
{
    [Key]
    [Column("role_id")]
    public Guid RoleId { get; set; } = Guid.NewGuid();

    [Required]
    [Column("role_key")]
    [MaxLength(128)]
    public string RoleKey { get; set; } = string.Empty;

    [Required]
    [Column("name")]
    [MaxLength(256)]
    public string Name { get; set; } = string.Empty;

    /// <summary>platform | tenant | module — where the role applies.</summary>
    [Column("scope")]
    [MaxLength(32)]
    public string Scope { get; set; } = "tenant";

    /// <summary>Permission keys granted by this role.</summary>
    [Column("permissions_json")]
    public string PermissionsJson { get; set; } = "[]";

    /// <summary>Platform-shipped role — not tenant-editable.</summary>
    [Column("built_in")]
    public bool BuiltIn { get; set; }

    [Timestamp]
    [Column("row_version")]
    public byte[] RowVersion { get; set; } = Array.Empty<byte>();
}

/// <summary>
/// Permission registry (§2) — atomic RBAC permissions: resource + action.
/// permission_key is the stable reference embedded in role permissions_json.
/// </summary>
[Table("permissions", Schema = "registry")]
public class PermissionEntity
{
    [Key]
    [Column("permission_id")]
    public Guid PermissionId { get; set; } = Guid.NewGuid();

    /// <summary>Stable key, conventionally "{resource}:{action}".</summary>
    [Required]
    [Column("permission_key")]
    [MaxLength(128)]
    public string PermissionKey { get; set; } = string.Empty;

    [Required]
    [Column("name")]
    [MaxLength(256)]
    public string Name { get; set; } = string.Empty;

    /// <summary>Protected resource, e.g. registries.credentials, dsm, onboarding.</summary>
    [Required]
    [Column("resource")]
    [MaxLength(128)]
    public string Resource { get; set; } = string.Empty;

    /// <summary>read | write | execute | approve | administer …</summary>
    [Required]
    [Column("action")]
    [MaxLength(64)]
    public string Action { get; set; } = string.Empty;

    [Timestamp]
    [Column("row_version")]
    public byte[] RowVersion { get; set; } = Array.Empty<byte>();
}

// =====================================================================
// EF configurations — picked up by ApplyConfigurationsFromAssembly.
// =====================================================================

public class NotificationEntityConfiguration : IEntityTypeConfiguration<NotificationEntity>
{
    public void Configure(EntityTypeBuilder<NotificationEntity> e)
    {
        e.HasIndex(x => new { x.State, x.CreatedAt });
        e.HasIndex(x => x.CorrelationId);
        e.Property(x => x.SentAt).HasColumnType("datetime2");
        e.Property(x => x.CreatedAt).HasColumnType("datetime2");
        e.ToTable(t =>
        {
            t.HasCheckConstraint("CK_notifications_channel",
                "channel IN ('email','teams','sms','webhook')");
            t.HasCheckConstraint("CK_notifications_state",
                "state IN ('QUEUED','SENT','FAILED','SUPPRESSED')");
        });
    }
}

public class SlaDefinitionEntityConfiguration : IEntityTypeConfiguration<SlaDefinitionEntity>
{
    public void Configure(EntityTypeBuilder<SlaDefinitionEntity> e)
    {
        e.HasIndex(x => new { x.TenantId, x.Active });
        e.ToTable(t =>
        {
            t.HasCheckConstraint("CK_sla_target", "target_value >= 0");
            t.HasCheckConstraint("CK_sla_window", "window_minutes > 0");
        });
    }
}

public class SupportCaseEntityConfiguration : IEntityTypeConfiguration<SupportCaseEntity>
{
    public void Configure(EntityTypeBuilder<SupportCaseEntity> e)
    {
        e.HasIndex(x => new { x.TenantId, x.State });
        e.HasIndex(x => x.CorrelationId);
        e.HasIndex(x => x.Assignee);
        e.Property(x => x.OpenedAt).HasColumnType("datetime2");
        e.Property(x => x.ResolvedAt).HasColumnType("datetime2");
        e.ToTable(t => t.HasCheckConstraint("CK_support_state",
            "state IN ('OPEN','TRIAGED','IN_PROGRESS','RESOLVED','CLOSED')"));
    }
}

public class IntegrationRegistryEntityConfiguration : IEntityTypeConfiguration<IntegrationRegistryEntity>
{
    public void Configure(EntityTypeBuilder<IntegrationRegistryEntity> e)
    {
        // One registration per (tenant, key, environment); NULL tenant = platform-level.
        e.HasIndex(x => new { x.TenantId, x.IntegrationKey, x.Environment }).IsUnique();
        e.HasIndex(x => new { x.Status, x.HealthStatus });
        e.Property(x => x.LastHealthAt).HasColumnType("datetime2");
        e.Property(x => x.CreatedAt).HasColumnType("datetime2");
        e.ToTable(t =>
        {
            t.HasCheckConstraint("CK_integrations_type",
                "type IN ('api','connector','adapter','eventing','database')");
            t.HasCheckConstraint("CK_integrations_status",
                "status IN ('DRAFT','ACTIVE','DISABLED','RETIRED')");
        });
    }
}

public class ConfigurationItemEntityConfiguration : IEntityTypeConfiguration<ConfigurationItemEntity>
{
    public void Configure(EntityTypeBuilder<ConfigurationItemEntity> e)
    {
        // Append-only versioning: one row per (scope, scope_ref, key, version).
        e.HasIndex(x => new { x.Scope, x.ScopeRef, x.ConfigKey, x.Version }).IsUnique();
        e.Property(x => x.UpdatedAt).HasColumnType("datetime2");
        e.ToTable(t => t.HasCheckConstraint("CK_config_scope",
            "scope IN ('global','tenant','module')"));
    }
}

public class DocumentMetadataEntityConfiguration : IEntityTypeConfiguration<DocumentMetadataEntity>
{
    public void Configure(EntityTypeBuilder<DocumentMetadataEntity> e)
    {
        e.HasIndex(x => new { x.TenantId, x.DocType });
        e.HasIndex(x => x.Hash);
        e.HasIndex(x => x.RetentionUntil);
        e.Property(x => x.RetentionUntil).HasColumnType("datetime2");
        e.Property(x => x.CreatedAt).HasColumnType("datetime2");
    }
}

public class CredentialMetadataEntityConfiguration : IEntityTypeConfiguration<CredentialMetadataEntity>
{
    public void Configure(EntityTypeBuilder<CredentialMetadataEntity> e)
    {
        e.HasIndex(x => new { x.TenantId, x.State });
        e.HasIndex(x => x.ExpiresAt);
        e.HasIndex(x => x.RotationDue);
        e.Property(x => x.ExpiresAt).HasColumnType("datetime2");
        e.Property(x => x.RotationDue).HasColumnType("datetime2");
        e.Property(x => x.CreatedAt).HasColumnType("datetime2");
        e.ToTable(t =>
        {
            t.HasCheckConstraint("CK_credmeta_type", "cred_type IN (" +
                "'managed_identity','workload_identity','service_principal'," +
                "'client_cert','mtls','signing','encryption')");
            t.HasCheckConstraint("CK_credmeta_state",
                "state IN ('ACTIVE','ROTATING','EXPIRED','REVOKED')");
            // Fail closed at the boundary: a reference is mandatory and must
            // be kv:// — secret material may never be persisted here.
            t.HasCheckConstraint("CK_credmeta_ref_shape",
                "keyvault_ref LIKE 'kv://%'");
        });
    }
}

public class CertificateRegistryEntityConfiguration : IEntityTypeConfiguration<CertificateRegistryEntity>
{
    public void Configure(EntityTypeBuilder<CertificateRegistryEntity> e)
    {
        // Thumbprint is the dedupe key within a tenant; shared platform certs
        // may legitimately appear under multiple tenants.
        e.HasIndex(x => new { x.TenantId, x.Thumbprint }).IsUnique();
        e.HasIndex(x => new { x.State, x.NotAfter });
        e.Property(x => x.NotBefore).HasColumnType("datetime2");
        e.Property(x => x.NotAfter).HasColumnType("datetime2");
        e.Property(x => x.CreatedAt).HasColumnType("datetime2");
        e.ToTable(t =>
        {
            t.HasCheckConstraint("CK_certificates_state",
                "state IN ('VALID','EXPIRING','EXPIRED','REVOKED')");
            t.HasCheckConstraint("CK_certificates_validity", "not_after > not_before");
        });
    }
}

public class RoleDefinitionEntityConfiguration : IEntityTypeConfiguration<RoleDefinitionEntity>
{
    public void Configure(EntityTypeBuilder<RoleDefinitionEntity> e)
    {
        e.HasIndex(x => x.RoleKey).IsUnique();
        e.HasIndex(x => x.Scope);
    }
}

public class PermissionEntityConfiguration : IEntityTypeConfiguration<PermissionEntity>
{
    public void Configure(EntityTypeBuilder<PermissionEntity> e)
    {
        e.HasIndex(x => x.PermissionKey).IsUnique();
        // resource+action is the natural key — a second key for the same pair
        // would be an ambiguous grant.
        e.HasIndex(x => new { x.Resource, x.Action }).IsUnique();
    }
}
