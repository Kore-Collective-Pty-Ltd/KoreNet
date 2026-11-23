using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;
using Microsoft.EntityFrameworkCore;

namespace UniversalOnboarding.Module.Entities;

/// <summary>
/// Template certification run (§38) — immutable record of one execution of the
/// certification pipeline against a template. checks_json carries the check
/// matrix: [{check: dependencies|mssql|integration|security|policy|compliance|
/// deployment|rollback, result: pass|fail|warn, detail}].
/// </summary>
[Table("template_certification_runs", Schema = "registry")]
public class TemplateCertificationRunEntity
{
    [Key]
    [Column("run_id")]
    public Guid RunId { get; set; } = Guid.NewGuid();

    [Required]
    [Column("template_key")]
    [MaxLength(128)]
    public string TemplateKey { get; set; } = string.Empty;

    [Column("run_at")]
    public DateTime RunAt { get; set; } = DateTime.UtcNow;

    /// <summary>Serialised check matrix produced by TemplateCertificationEngine.</summary>
    [Column("checks_json")]
    public string ChecksJson { get; set; } = "[]";

    /// <summary>True when no check returned "fail" (warn is non-blocking).</summary>
    [Column("passed")]
    public bool Passed { get; set; }

    /// <summary>PASSED | FAILED</summary>
    [Required]
    [Column("status")]
    [MaxLength(32)]
    public string Status { get; set; } = "FAILED";

    [Required]
    [Column("run_by")]
    [MaxLength(256)]
    public string RunBy { get; set; } = string.Empty;

    [Timestamp]
    [Column("row_version")]
    public byte[] RowVersion { get; set; } = Array.Empty<byte>();
}

public class TemplateCertificationRunConfiguration : IEntityTypeConfiguration<TemplateCertificationRunEntity>
{
    public void Configure(Microsoft.EntityFrameworkCore.Metadata.Builders.EntityTypeBuilder<TemplateCertificationRunEntity> e)
    {
        e.HasIndex(r => new { r.TemplateKey, r.RunAt });
        e.Property(r => r.RunAt).HasColumnType("datetime2");
    }
}
