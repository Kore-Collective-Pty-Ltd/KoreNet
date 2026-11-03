using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Metadata.Builders;

namespace UniversalOnboarding.Module.Entities;

/// <summary>
/// KoreNet Universal Library object (§3) — the library-of-libraries. Every
/// business capability (product, module, feature, add-on, template, role,
/// course, specialty, certification, connector, workflow, runbook, control …)
/// is a row here with a stable KORE:// canonical identity. Type-specific
/// payload lives in detail_json; cross-type mappings live in mappings_json.
/// Technical bindings (capability keys, deployable module keys) live in
/// technical_mappings_json so the business layer reconciles to the existing
/// registry.* catalogues instead of duplicating them.
/// </summary>
[Table("objects", Schema = "library")]
public class LibraryObjectEntity
{
    [Key]
    [Column("library_object_id")]
    public Guid LibraryObjectId { get; set; } = Guid.NewGuid();

    /// <summary>Canonical URI, e.g. KORE://PRODUCT/CRM, KORE://MODULE/NPS/RTGS.</summary>
    [Required]
    [Column("canonical_id")]
    [MaxLength(256)]
    public string CanonicalId { get; set; } = string.Empty;

    /// <summary>PRODUCT | MODULE | FEATURE | ADDON | PARTY_TYPE | TEMPLATE | ROLE |
    /// COURSE | SPECIALTY | CERTIFICATION | EXAM | CONNECTOR | WORKFLOW | RUNBOOK |
    /// PLAYBOOK | POLICY | CONTROL | DASHBOARD | DATA_OBJECT | SUPPORT_DOC |
    /// COUNTRY_PACK | REGULATORY_PACK | QUESTION | TECHNICAL_COMPONENT.</summary>
    [Required]
    [Column("object_type")]
    [MaxLength(32)]
    public string ObjectType { get; set; } = string.Empty;

    [Required]
    [Column("name")]
    [MaxLength(256)]
    public string Name { get; set; } = string.Empty;

    /// <summary>Human code — the last canonical segment, e.g. RTGS, LSM.</summary>
    [Required]
    [Column("code")]
    [MaxLength(128)]
    public string Code { get; set; } = string.Empty;

    [Column("description")]
    [MaxLength(2048)]
    public string Description { get; set; } = string.Empty;

    [Column("category")]
    [MaxLength(64)]
    public string Category { get; set; } = string.Empty;

    [Column("subcategory")]
    [MaxLength(64)]
    public string Subcategory { get; set; } = string.Empty;

    [Column("version")]
    [MaxLength(32)]
    public string Version { get; set; } = "1.0.0";

    /// <summary>DRAFT | ACTIVE | DEPRECATED | RETIRED.</summary>
    [Required]
    [Column("lifecycle_status")]
    [MaxLength(16)]
    public string LifecycleStatus { get; set; } = "ACTIVE";

    /// <summary>Library-level availability: AVAILABLE | PREVIEW | IN_DEVELOPMENT | RETIRED.
    /// Tenant truth states (SELECTED/DEPLOYED/…) live on tenant_capabilities — never here.</summary>
    [Required]
    [Column("availability_status")]
    [MaxLength(24)]
    public string AvailabilityStatus { get; set; } = "AVAILABLE";

    [Column("owner")]
    [MaxLength(128)]
    public string Owner { get; set; } = "korenet-platform";

    /// <summary>Canonical id of the containing object (module→product, feature→module, addon→parent).</summary>
    [Column("parent_canonical_id")]
    [MaxLength(256)]
    public string? ParentCanonicalId { get; set; }

    /// <summary>Type-specific payload: addon_type, features_added, configuration_schema,
    /// default_enabled, deployment_mode, blueprint, questions, inheritance, etc.</summary>
    [Column("detail_json")]
    public string DetailJson { get; set; } = "{}";

    /// <summary>Canonical ids this object hard-depends on.</summary>
    [Column("dependencies_json")]
    public string DependenciesJson { get; set; } = "[]";

    /// <summary>Canonical ids that are recommended but not required.</summary>
    [Column("recommended_dependencies_json")]
    public string RecommendedDependenciesJson { get; set; } = "[]";

    /// <summary>Canonical ids this object conflicts with.</summary>
    [Column("conflicts_json")]
    public string ConflictsJson { get; set; } = "[]";

    /// <summary>{ templateMappings, roleMappings, academyMappings, certificationMappings,
    /// controlMappings, integrationMappings } — arrays of canonical ids per §3.</summary>
    [Column("mappings_json")]
    public string MappingsJson { get; set; } = "{}";

    /// <summary>{ capabilities: [registry capability keys], modules: [registry module keys],
    /// onboardingTemplateKey, entityKinds } — reconciliation bridge to the technical layer.</summary>
    [Column("technical_mappings_json")]
    public string TechnicalMappingsJson { get; set; } = "{}";

    [Column("tags_json")]
    public string TagsJson { get; set; } = "[]";

    [Column("industries_json")]
    public string IndustriesJson { get; set; } = "[]";

    [Column("party_types_json")]
    public string PartyTypesJson { get; set; } = "[]";

    [Column("jurisdictions_json")]
    public string JurisdictionsJson { get; set; } = "[]";

    /// <summary>OmegaFull registration state — REGISTERED once catalogued (OmegaFull indexes the estate; it does not imply deployment).</summary>
    [Required]
    [Column("omega_full_state")]
    [MaxLength(16)]
    public string OmegaFullState { get; set; } = "REGISTERED";

    /// <summary>OmegaFinal orchestration class (§47): RUNTIME_ORCHESTRATED | EVENT_DRIVEN |
    /// HUMAN_WORKFLOW | REFERENCE_ONLY | ANALYTICS | POLICY | CONFIGURATION | EXTERNAL_INTEGRATION.</summary>
    [Required]
    [Column("omega_final_class")]
    [MaxLength(32)]
    public string OmegaFinalClass { get; set; } = "REFERENCE_ONLY";

    /// <summary>MQSGA catalogue audit state: CATALOGUED | VERIFIED.</summary>
    [Required]
    [Column("audit_state")]
    [MaxLength(16)]
    public string AuditState { get; set; } = "CATALOGUED";

    [Column("created_at")]
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

    [Column("updated_at")]
    public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;

    [Column("verified_at")]
    public DateTime? VerifiedAt { get; set; }

    [Timestamp]
    [Column("row_version")]
    public byte[] RowVersion { get; set; } = Array.Empty<byte>();
}

/// <summary>
/// Capability graph edge (§51) — typed, directed, bidirectionally traversable.
/// Containment is implied by parent_canonical_id on the object; this table
/// carries every other relationship (dependency, mapping, governance, training,
/// certification, integration, conflict, template inheritance …).
/// </summary>
[Table("relationships", Schema = "library")]
public class LibraryRelationshipEntity
{
    [Key]
    [Column("relationship_id")]
    public Guid RelationshipId { get; set; } = Guid.NewGuid();

    [Required]
    [Column("from_canonical_id")]
    [MaxLength(256)]
    public string FromCanonicalId { get; set; } = string.Empty;

    [Required]
    [Column("to_canonical_id")]
    [MaxLength(256)]
    public string ToCanonicalId { get; set; } = string.Empty;

    /// <summary>DEPENDS_ON | RECOMMENDS | CONFLICTS_WITH | MAPS_TO | REQUIRES |
    /// GOVERNS | TRAINS | CERTIFIES | INTEGRATES | OVERLAYS | EXTENDS | ASSIGNS | SUPPORTS.</summary>
    [Required]
    [Column("relationship_type")]
    [MaxLength(32)]
    public string RelationshipType { get; set; } = string.Empty;

    [Column("metadata_json")]
    public string MetadataJson { get; set; } = "{}";

    [Column("created_at")]
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Tenant capability truth state (§47–§49). AVAILABLE lives on the library
/// object; a tenant row starts at SELECTED and may only advance through
/// evidence-backed transitions — DEPLOYED/CONNECTED/ACTIVE each require an
/// evidence reference so no state can be faked. Distinct truth states are
/// never conflated: selected ≠ deployed ≠ connected ≠ operationally verified.
/// </summary>
[Table("tenant_capabilities", Schema = "library")]
public class TenantCapabilityEntity
{
    [Key]
    [Column("tenant_capability_id")]
    public Guid TenantCapabilityId { get; set; } = Guid.NewGuid();

    [Required]
    [Column("onboarding_id")]
    [MaxLength(64)]
    public string OnboardingId { get; set; } = string.Empty;

    [Column("tenant_id")]
    [MaxLength(64)]
    public string TenantId { get; set; } = string.Empty;

    [Required]
    [Column("canonical_id")]
    [MaxLength(256)]
    public string CanonicalId { get; set; } = string.Empty;

    /// <summary>SELECTED | CONFIGURED | DEPLOYING | DEPLOYED | CONNECTED |
    /// ACTIVE | DEGRADED | BLOCKED | RETIRED.</summary>
    [Required]
    [Column("state")]
    [MaxLength(16)]
    public string State { get; set; } = "SELECTED";

    /// <summary>Evidence backing the current state (URIs/refs + verified flag).
    /// Mandatory for DEPLOYED, CONNECTED and ACTIVE transitions.</summary>
    [Column("evidence_json")]
    public string EvidenceJson { get; set; } = "{}";

    [Column("selected_by")]
    [MaxLength(256)]
    public string SelectedBy { get; set; } = string.Empty;

    [Column("selected_at")]
    public DateTime SelectedAt { get; set; } = DateTime.UtcNow;

    [Column("state_changed_at")]
    public DateTime StateChangedAt { get; set; } = DateTime.UtcNow;

    [Column("verified_at")]
    public DateTime? VerifiedAt { get; set; }

    [Timestamp]
    [Column("row_version")]
    public byte[] RowVersion { get; set; } = Array.Empty<byte>();
}

public class LibraryObjectConfiguration : IEntityTypeConfiguration<LibraryObjectEntity>
{
    public void Configure(EntityTypeBuilder<LibraryObjectEntity> e)
    {
        e.HasIndex(o => o.CanonicalId).IsUnique();
        e.HasIndex(o => new { o.ObjectType, o.Category });
        e.HasIndex(o => o.ParentCanonicalId);
        e.HasIndex(o => new { o.LifecycleStatus, o.AvailabilityStatus });
        e.HasIndex(o => o.Name);
        e.Property(o => o.CreatedAt).HasColumnType("datetime2");
        e.Property(o => o.UpdatedAt).HasColumnType("datetime2");
        e.Property(o => o.VerifiedAt).HasColumnType("datetime2");
    }
}

public class LibraryRelationshipConfiguration : IEntityTypeConfiguration<LibraryRelationshipEntity>
{
    public void Configure(EntityTypeBuilder<LibraryRelationshipEntity> e)
    {
        e.HasIndex(r => new { r.FromCanonicalId, r.ToCanonicalId, r.RelationshipType }).IsUnique();
        e.HasIndex(r => new { r.ToCanonicalId, r.RelationshipType });
        e.HasIndex(r => r.RelationshipType);
        e.Property(r => r.CreatedAt).HasColumnType("datetime2");
    }
}

public class TenantCapabilityConfiguration : IEntityTypeConfiguration<TenantCapabilityEntity>
{
    public void Configure(EntityTypeBuilder<TenantCapabilityEntity> e)
    {
        e.HasIndex(t => new { t.OnboardingId, t.CanonicalId }).IsUnique();
        e.HasIndex(t => new { t.TenantId, t.State });
        e.HasIndex(t => t.CanonicalId);
        e.Property(t => t.SelectedAt).HasColumnType("datetime2");
        e.Property(t => t.StateChangedAt).HasColumnType("datetime2");
        e.Property(t => t.VerifiedAt).HasColumnType("datetime2");
    }
}
