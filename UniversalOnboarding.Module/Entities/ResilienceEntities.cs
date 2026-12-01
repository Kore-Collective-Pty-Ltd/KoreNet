using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Metadata.Builders;

namespace UniversalOnboarding.Module.Entities;

/// <summary>
/// DR reconstruction test record (§42) — append-only evidence log proving the
/// tenant/institution can be rebuilt from the reconstruction bundle + MSSQL
/// PITR backups. One row per executed DR test.
/// </summary>
[Table("dr_test_records", Schema = "dsm")]
public class DrTestRecordEntity
{
    [Key]
    [Column("record_id")]
    public Guid RecordId { get; set; } = Guid.NewGuid();

    [Required]
    [Column("onboarding_id")]
    [MaxLength(64)]
    public string OnboardingId { get; set; } = string.Empty;

    /// <summary>DSM version under test, if resolvable at record time.</summary>
    [Column("dsm_id")]
    public Guid? DsmId { get; set; }

    /// <summary>pass | fail</summary>
    [Required]
    [Column("result")]
    [MaxLength(8)]
    public string Result { get; set; } = string.Empty;

    /// <summary>External evidence reference (report URI, run id, artefact path).</summary>
    [Column("evidence_ref")]
    [MaxLength(1024)]
    public string EvidenceRef { get; set; } = string.Empty;

    [Required]
    [Column("tested_by")]
    [MaxLength(256)]
    public string TestedBy { get; set; } = string.Empty;

    [Column("tested_at")]
    public DateTime TestedAt { get; set; } = DateTime.UtcNow;

    [Timestamp]
    [Column("row_version")]
    public byte[] RowVersion { get; set; } = Array.Empty<byte>();
}

/// <summary>Picked up by ApplyConfigurationsFromAssembly — no DbContext edits.</summary>
public class DrTestRecordConfiguration : IEntityTypeConfiguration<DrTestRecordEntity>
{
    public void Configure(EntityTypeBuilder<DrTestRecordEntity> e)
    {
        e.HasIndex(x => new { x.OnboardingId, x.TestedAt });
        e.HasIndex(x => x.DsmId);
        e.Property(x => x.TestedAt).HasColumnType("datetime2");
    }
}
