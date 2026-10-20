using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;
using Microsoft.EntityFrameworkCore;

namespace UniversalOnboarding.Module.Entities;

/// <summary>
/// Schema Registry (§52) — versioned JSON Schema documents governing onboarding
/// payloads, DSM, OSM, APIs, lifecycle events, and module/capability/template/
/// policy metadata. Rows are immutable once PUBLISHED: evolution is expressed
/// as a new (schema_key, version) row gated by the declared compatibility mode.
/// domain: onboarding | dsm | osm | api | event | module | capability | template | policy
/// compatibility: backward | forward | full | none
/// status: DRAFT | PUBLISHED | DEPRECATED
/// </summary>
[Table("schema_definitions", Schema = "registry")]
public class SchemaDefinitionEntity
{
    [Key]
    [Column("schema_id")]
    public Guid SchemaId { get; set; } = Guid.NewGuid();

    /// <summary>Stable logical key, e.g. desired-state-manifest, event.drift-detected.</summary>
    [Required]
    [Column("schema_key")]
    [MaxLength(128)]
    public string SchemaKey { get; set; } = string.Empty;

    /// <summary>Monotonic per-key version; (schema_key, version) is unique.</summary>
    [Column("version")]
    public int Version { get; set; } = 1;

    /// <summary>onboarding | dsm | osm | api | event | module | capability | template | policy.</summary>
    [Required]
    [Column("domain")]
    [MaxLength(32)]
    public string Domain { get; set; } = "onboarding";

    /// <summary>The JSON Schema document (supported subset — see SchemaRegistryEngine).</summary>
    [Required]
    [Column("schema_json")]
    public string SchemaJson { get; set; } = "{}";

    /// <summary>Versioning contract: backward | forward | full | none (§52).</summary>
    [Required]
    [Column("compatibility")]
    [MaxLength(16)]
    public string Compatibility { get; set; } = "backward";

    /// <summary>DRAFT | PUBLISHED | DEPRECATED.</summary>
    [Required]
    [Column("status")]
    [MaxLength(16)]
    public string Status { get; set; } = "DRAFT";

    [Column("published_by")]
    [MaxLength(256)]
    public string PublishedBy { get; set; } = string.Empty;

    [Column("created_at")]
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

    [Timestamp]
    [Column("row_version")]
    public byte[] RowVersion { get; set; } = Array.Empty<byte>();
}

/// <summary>EF mapping for registry.schema_definitions (picked up by ApplyConfigurationsFromAssembly).</summary>
public class SchemaDefinitionEntityConfiguration : IEntityTypeConfiguration<SchemaDefinitionEntity>
{
    public void Configure(Microsoft.EntityFrameworkCore.Metadata.Builders.EntityTypeBuilder<SchemaDefinitionEntity> e)
    {
        e.HasIndex(s => new { s.SchemaKey, s.Version }).IsUnique();
        e.HasIndex(s => new { s.Domain, s.Status });
        e.Property(s => s.CreatedAt).HasColumnType("datetime2");
        e.ToTable(t =>
        {
            t.HasCheckConstraint("CK_schema_definitions_domain",
                "domain IN ('onboarding','dsm','osm','api','event','module','capability','template','policy')");
            t.HasCheckConstraint("CK_schema_definitions_compatibility",
                "compatibility IN ('backward','forward','full','none')");
            t.HasCheckConstraint("CK_schema_definitions_status",
                "status IN ('DRAFT','PUBLISHED','DEPRECATED')");
        });
    }
}
