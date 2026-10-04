using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace UniversalOnboarding.Module.Entities;

/// <summary>
/// Template Registry — certified onboarding templates (§10–§12, §37–§39).
/// Inheritance: GLOBAL BASE → INDUSTRY → JURISDICTION → ENTITY-TYPE → TENANT → CUSTOM.
/// </summary>
[Table("templates", Schema = "registry")]
public class TemplateEntity
{
    [Key]
    [Column("template_id")]
    public Guid TemplateId { get; set; } = Guid.NewGuid();

    [Required]
    [Column("template_key")]
    [MaxLength(128)]
    public string TemplateKey { get; set; } = string.Empty;

    [Required]
    [Column("name")]
    [MaxLength(256)]
    public string Name { get; set; } = string.Empty;

    [Required]
    [Column("category")]
    [MaxLength(64)]
    public string Category { get; set; } = string.Empty;

    /// <summary>inheritance tier: global_base | industry | jurisdiction | entity_type | tenant | custom</summary>
    [Required]
    [Column("layer")]
    [MaxLength(32)]
    public string Layer { get; set; } = "entity_type";

    /// <summary>Parent template_key in the inheritance chain.</summary>
    [Column("parent_template_key")]
    [MaxLength(128)]
    public string? ParentTemplateKey { get; set; }

    [Column("entity_kinds_json")]
    public string EntityKindsJson { get; set; } = "[]";

    /// <summary>Capability keys this template selects (§12 — capabilities first).</summary>
    [Column("capabilities_json")]
    public string CapabilitiesJson { get; set; } = "[]";

    /// <summary>Explicit module pins/overrides on top of capability resolution.</summary>
    [Column("module_overrides_json")]
    public string ModuleOverridesJson { get; set; } = "{}";

    /// <summary>MSSQL topology preference: shared | tenant_schema | database_per_tenant | dedicated.</summary>
    [Column("database_topology")]
    [MaxLength(64)]
    public string DatabaseTopology { get; set; } = "shared";

    [Column("jurisdiction_key")]
    [MaxLength(32)]
    public string? JurisdictionKey { get; set; }

    [Column("security_tier")]
    [MaxLength(32)]
    public string SecurityTier { get; set; } = "standard";

    /// <summary>Approval chain key, e.g. bank: compliance+risk+security+architecture+treasury+ops.</summary>
    [Column("approval_chain_json")]
    public string ApprovalChainJson { get; set; } = "[]";

    /// <summary>Academy training assignments keyed by role.</summary>
    [Column("training_json")]
    public string TrainingJson { get; set; } = "{}";

    [Column("definition_json")]
    public string DefinitionJson { get; set; } = "{}";

    /// <summary>Certification status: DRAFT | VALIDATING | CERTIFIED | PUBLISHED | DEPRECATED | RETIRED (§38).</summary>
    [Required]
    [Column("status")]
    [MaxLength(32)]
    public string Status { get; set; } = "DRAFT";

    [Column("is_golden")]
    public bool IsGolden { get; set; }

    [Column("version")]
    [MaxLength(32)]
    public string Version { get; set; } = "1.0.0";

    [Column("content_hash")]
    [MaxLength(64)]
    public string ContentHash { get; set; } = string.Empty;

    [Column("signature")]
    [MaxLength(512)]
    public string Signature { get; set; } = string.Empty;

    [Column("created_at")]
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

    [Column("updated_at")]
    public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;

    [Timestamp]
    [Column("row_version")]
    public byte[] RowVersion { get; set; } = Array.Empty<byte>();
}

/// <summary>
/// Capability Registry — WHAT KoreNet can do (§12). Sits ABOVE the Module
/// Registry; templates select capabilities, capabilities resolve to modules.
/// </summary>
[Table("capabilities", Schema = "registry")]
public class CapabilityEntity
{
    [Key]
    [Column("capability_id")]
    public Guid CapabilityId { get; set; } = Guid.NewGuid();

    [Required]
    [Column("capability_key")]
    [MaxLength(128)]
    public string CapabilityKey { get; set; } = string.Empty;

    [Required]
    [Column("name")]
    [MaxLength(256)]
    public string Name { get; set; } = string.Empty;

    [Column("domain")]
    [MaxLength(64)]
    public string Domain { get; set; } = string.Empty;

    [Column("description")]
    [MaxLength(1024)]
    public string Description { get; set; } = string.Empty;

    /// <summary>Module keys that implement this capability.</summary>
    [Column("module_keys_json")]
    public string ModuleKeysJson { get; set; } = "[]";

    [Column("maturity")]
    [MaxLength(32)]
    public string Maturity { get; set; } = "stable";

    [Column("created_at")]
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

    [Timestamp]
    [Column("row_version")]
    public byte[] RowVersion { get; set; } = Array.Empty<byte>();
}

/// <summary>
/// Module Registry — metadata for every deployable module (§13).
/// </summary>
[Table("modules", Schema = "registry")]
public class ModuleCatalogEntity
{
    [Key]
    [Column("module_id")]
    public Guid ModuleId { get; set; } = Guid.NewGuid();

    [Required]
    [Column("module_key")]
    [MaxLength(128)]
    public string ModuleKey { get; set; } = string.Empty;

    [Required]
    [Column("name")]
    [MaxLength(256)]
    public string Name { get; set; } = string.Empty;

    [Column("version")]
    [MaxLength(32)]
    public string Version { get; set; } = "1.0.0";

    [Column("category")]
    [MaxLength(64)]
    public string Category { get; set; } = string.Empty;

    [Column("owner")]
    [MaxLength(128)]
    public string Owner { get; set; } = string.Empty;

    [Column("description")]
    [MaxLength(1024)]
    public string Description { get; set; } = string.Empty;

    /// <summary>Does this module require its own MSSQL database/schema?</summary>
    [Column("requires_mssql")]
    public bool RequiresMssql { get; set; }

    [Column("dependencies_json")]
    public string DependenciesJson { get; set; } = "[]";

    [Column("optional_dependencies_json")]
    public string OptionalDependenciesJson { get; set; } = "[]";

    [Column("incompatible_modules_json")]
    public string IncompatibleModulesJson { get; set; } = "[]";

    [Column("apis_json")]
    public string ApisJson { get; set; } = "[]";

    [Column("events_json")]
    public string EventsJson { get; set; } = "[]";

    [Column("roles_json")]
    public string RolesJson { get; set; } = "[]";

    [Column("infrastructure_json")]
    public string InfrastructureJson { get; set; } = "[]";

    [Column("entity_kinds_json")]
    public string EntityKindsJson { get; set; } = "[]";

    [Column("jurisdictions_json")]
    public string JurisdictionsJson { get; set; } = "[]";

    [Column("security_level")]
    [MaxLength(32)]
    public string SecurityLevel { get; set; } = "standard";

    [Column("compliance_json")]
    public string ComplianceJson { get; set; } = "[]";

    [Column("training_json")]
    public string TrainingJson { get; set; } = "[]";

    /// <summary>maturity: alpha | beta | stable | certified</summary>
    [Column("maturity")]
    [MaxLength(32)]
    public string Maturity { get; set; } = "beta";

    /// <summary>production status: enrichment_queue | validated | production | deprecated (§13).</summary>
    [Column("production_status")]
    [MaxLength(32)]
    public string ProductionStatus { get; set; } = "enrichment_queue";

    [Column("created_at")]
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

    [Column("updated_at")]
    public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;

    [Timestamp]
    [Column("row_version")]
    public byte[] RowVersion { get; set; } = Array.Empty<byte>();
}

/// <summary>
/// Jurisdiction packs — KYC/KYB/AML/privacy/residency/retention rules as data (§32).
/// </summary>
[Table("jurisdiction_packs", Schema = "registry")]
public class JurisdictionPackEntity
{
    [Key]
    [Column("pack_id")]
    public Guid PackId { get; set; } = Guid.NewGuid();

    [Required]
    [Column("jurisdiction_key")]
    [MaxLength(32)]
    public string JurisdictionKey { get; set; } = string.Empty;

    [Required]
    [Column("name")]
    [MaxLength(256)]
    public string Name { get; set; } = string.Empty;

    [Column("kyc_json")]
    public string KycJson { get; set; } = "{}";

    [Column("kyb_json")]
    public string KybJson { get; set; } = "{}";

    [Column("aml_json")]
    public string AmlJson { get; set; } = "{}";

    [Column("privacy_json")]
    public string PrivacyJson { get; set; } = "{}";

    [Column("data_residency_json")]
    public string DataResidencyJson { get; set; } = "{}";

    [Column("retention_json")]
    public string RetentionJson { get; set; } = "{}";

    [Column("sanctions_json")]
    public string SanctionsJson { get; set; } = "{}";

    [Column("identifiers_json")]
    public string IdentifiersJson { get; set; } = "{}";

    [Column("reporting_json")]
    public string ReportingJson { get; set; } = "{}";

    [Column("document_requirements_json")]
    public string DocumentRequirementsJson { get; set; } = "[]";

    [Column("version")]
    [MaxLength(32)]
    public string Version { get; set; } = "1.0.0";

    [Column("created_at")]
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

    [Timestamp]
    [Column("row_version")]
    public byte[] RowVersion { get; set; } = Array.Empty<byte>();
}

/// <summary>
/// Policy Registry — versioned policy-as-code rules (§31).
/// Decisions: ALLOW | DENY | REQUIRE_APPROVAL | REQUIRE_REMEDIATION.
/// </summary>
[Table("policies", Schema = "policy")]
public class PolicyEntity
{
    [Key]
    [Column("policy_id")]
    public Guid PolicyId { get; set; } = Guid.NewGuid();

    [Required]
    [Column("policy_key")]
    [MaxLength(128)]
    public string PolicyKey { get; set; } = string.Empty;

    [Required]
    [Column("name")]
    [MaxLength(256)]
    public string Name { get; set; } = string.Empty;

    /// <summary>Phase the policy guards: template | dsm | plan | apply | activate | change.</summary>
    [Column("phase")]
    [MaxLength(32)]
    public string Phase { get; set; } = "dsm";

    /// <summary>Rule DSL: { all: [{path, op, value}] } evaluated against the evaluation context.</summary>
    [Column("rule_json")]
    public string RuleJson { get; set; } = "{}";

    /// <summary>ALLOW | DENY | REQUIRE_APPROVAL | REQUIRE_REMEDIATION when the rule matches.</summary>
    [Column("decision")]
    [MaxLength(32)]
    public string Decision { get; set; } = "DENY";

    [Column("reason")]
    [MaxLength(1024)]
    public string Reason { get; set; } = string.Empty;

    [Column("severity")]
    [MaxLength(16)]
    public string Severity { get; set; } = "high";

    [Column("enabled")]
    public bool Enabled { get; set; } = true;

    [Column("version")]
    [MaxLength(32)]
    public string Version { get; set; } = "1.0.0";

    [Column("created_at")]
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

    [Timestamp]
    [Column("row_version")]
    public byte[] RowVersion { get; set; } = Array.Empty<byte>();
}
