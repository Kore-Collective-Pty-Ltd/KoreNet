using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Metadata.Builders;

namespace UniversalOnboarding.Module.Entities;

/// <summary>
/// Module Enrichment Queue item (§13). One row per enrichment work-item raised
/// when a catalogue module is incomplete (missing §13 registry metadata) or
/// when a capability→module resolution surfaces a module still flagged
/// production_status = 'enrichment_queue'. Open items (QUEUED | ENRICHING)
/// are the fail-closed signal: a module must not silently ship into a
/// production resolution while enrichment is outstanding.
/// </summary>
[Table("module_enrichment_queue", Schema = "registry")]
public class ModuleEnrichmentItemEntity
{
    [Key]
    [Column("item_id")]
    public Guid ItemId { get; set; } = Guid.NewGuid();

    /// <summary>Module key in registry.modules being enriched.</summary>
    [Required]
    [Column("module_key")]
    [MaxLength(128)]
    public string ModuleKey { get; set; } = string.Empty;

    /// <summary>Capability whose resolution surfaced this module, when known.</summary>
    [Column("capability_key")]
    [MaxLength(128)]
    public string? CapabilityKey { get; set; }

    /// <summary>§13 field names still empty/incomplete at detection time.</summary>
    [Column("missing_fields_json")]
    public string MissingFieldsJson { get; set; } = "[]";

    [Column("reason")]
    [MaxLength(512)]
    public string Reason { get; set; } = string.Empty;

    /// <summary>Detection source: an onboardingId (OB-…) when raised by a resolution, or "scan".</summary>
    [Required]
    [Column("detected_by")]
    [MaxLength(64)]
    public string DetectedBy { get; set; } = "scan";

    /// <summary>QUEUED | ENRICHING | RESOLVED | WAIVED.</summary>
    [Required]
    [Column("state")]
    [MaxLength(16)]
    public string State { get; set; } = EnrichmentItemState.Queued;

    /// <summary>Actor that raised/requested the item.</summary>
    [Column("requested_by")]
    [MaxLength(128)]
    public string RequestedBy { get; set; } = string.Empty;

    [Column("created_at")]
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

    [Column("resolved_at")]
    public DateTime? ResolvedAt { get; set; }

    [Column("resolution_notes")]
    [MaxLength(1024)]
    public string? ResolutionNotes { get; set; }

    [Timestamp]
    [Column("row_version")]
    public byte[] RowVersion { get; set; } = Array.Empty<byte>();
}

/// <summary>Enrichment queue item states (§13). QUEUED → ENRICHING → RESOLVED | WAIVED.</summary>
public static class EnrichmentItemState
{
    public const string Queued = "QUEUED";
    public const string Enriching = "ENRICHING";
    public const string Resolved = "RESOLVED";
    public const string Waived = "WAIVED";

    /// <summary>Open items block the module's path to production resolution.</summary>
    public static bool IsOpen(string state)
        => state is Queued or Enriching;
}

/// <summary>EF mapping for registry.module_enrichment_queue (picked up by ApplyConfigurationsFromAssembly).</summary>
public class ModuleEnrichmentItemEntityConfiguration : IEntityTypeConfiguration<ModuleEnrichmentItemEntity>
{
    public void Configure(EntityTypeBuilder<ModuleEnrichmentItemEntity> e)
    {
        // §13 spec index: module_key + state for per-module queue lookups.
        e.HasIndex(x => new { x.ModuleKey, x.State });
        // At most one open item per module — MSSQL filtered unique index.
        e.HasIndex(x => x.ModuleKey).IsUnique()
            .HasFilter($"[state] IN ('{EnrichmentItemState.Queued}','{EnrichmentItemState.Enriching}')");
        e.HasIndex(x => x.DetectedBy);
        e.Property(x => x.CreatedAt).HasColumnType("datetime2");
        e.Property(x => x.ResolvedAt).HasColumnType("datetime2");
        e.ToTable(t => t.HasCheckConstraint("CK_enrichment_state",
            "state IN ('QUEUED','ENRICHING','RESOLVED','WAIVED')"));
    }
}
