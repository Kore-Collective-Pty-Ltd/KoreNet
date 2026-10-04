using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;
using Microsoft.EntityFrameworkCore;

namespace UniversalOnboarding.Module.Entities;

/// <summary>
/// Authoritative Relationship Graph edge (§20) — one row per typed
/// relationship between two onboarded parties: OWNS, CONTROLS, MANAGES,
/// REGULATES, BANKS, FUNDS, OPERATES, SERVICES, GUARANTEES, REPORTS_TO,
/// MEMBER_OF. Temporal: edges are closed via valid_to, never hard-deleted,
/// so the graph remains fully auditable (§57). Endpoint identity is
/// denormalized (name/kind) so historical edges survive renames.
/// </summary>
[Table("relationship_edges", Schema = "registry")]
public class RelationshipEdgeEntity
{
    [Key]
    [Column("edge_id")]
    public Guid EdgeId { get; set; } = Guid.NewGuid();

    /// <summary>OnboardingId (OB-…) of the source party.</summary>
    [Required]
    [Column("from_onboarding_id")]
    [MaxLength(64)]
    public string FromOnboardingId { get; set; } = string.Empty;

    [Required]
    [Column("from_name")]
    [MaxLength(256)]
    public string FromName { get; set; } = string.Empty;

    /// <summary>Source party kind — KORENATION_ENTITY | KINGDOM | COUNTRY | BANK | ENTITY | USER …</summary>
    [Required]
    [Column("from_kind")]
    [MaxLength(32)]
    public string FromKind { get; set; } = string.Empty;

    /// <summary>OnboardingId (OB-…) of the target party.</summary>
    [Required]
    [Column("to_onboarding_id")]
    [MaxLength(64)]
    public string ToOnboardingId { get; set; } = string.Empty;

    [Required]
    [Column("to_name")]
    [MaxLength(256)]
    public string ToName { get; set; } = string.Empty;

    [Required]
    [Column("to_kind")]
    [MaxLength(32)]
    public string ToKind { get; set; } = string.Empty;

    /// <summary>§20 edge type — CHECK-listed in MSSQL, validated by RelationshipGraphEngine.</summary>
    [Required]
    [Column("edge_type")]
    [MaxLength(32)]
    public string EdgeType { get; set; } = string.Empty;

    /// <summary>Edge-scoped attributes (ownership %, mandate refs, contract keys…).</summary>
    [Column("attributes_json")]
    public string AttributesJson { get; set; } = "{}";

    [Column("valid_from")]
    public DateTime ValidFrom { get; set; } = DateTime.UtcNow;

    /// <summary>Null = active. Set on soft-delete; never hard delete.</summary>
    [Column("valid_to")]
    public DateTime? ValidTo { get; set; }

    [Column("created_by")]
    [MaxLength(256)]
    public string CreatedBy { get; set; } = string.Empty;

    [Column("correlation_id")]
    [MaxLength(64)]
    public string CorrelationId { get; set; } = string.Empty;

    [Column("created_at")]
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

    [Timestamp]
    [Column("row_version")]
    public byte[] RowVersion { get; set; } = Array.Empty<byte>();
}

/// <summary>
/// Fluent configuration — picked up by ApplyConfigurationsFromAssembly in
/// OnboardingDbContext.OnModelCreating (no DbSet edit required).
/// </summary>
public class RelationshipEdgeEntityConfiguration : IEntityTypeConfiguration<RelationshipEdgeEntity>
{
    public void Configure(Microsoft.EntityFrameworkCore.Metadata.Builders.EntityTypeBuilder<RelationshipEdgeEntity> e)
    {
        e.HasIndex(x => x.FromOnboardingId);
        e.HasIndex(x => x.ToOnboardingId);
        e.HasIndex(x => x.EdgeType);
        e.HasIndex(x => new { x.FromOnboardingId, x.ToOnboardingId, x.EdgeType });
        e.Property(x => x.ValidFrom).HasColumnType("datetime2");
        e.Property(x => x.ValidTo).HasColumnType("datetime2");
        e.Property(x => x.CreatedAt).HasColumnType("datetime2");
        e.ToTable("relationship_edges", "registry", t => t.HasCheckConstraint(
            "CK_relationship_edges_type",
            "[edge_type] IN ('OWNS','CONTROLS','MANAGES','REGULATES','BANKS','FUNDS'," +
            "'OPERATES','SERVICES','GUARANTEES','REPORTS_TO','MEMBER_OF')"));
    }
}
