using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Metadata.Builders;

namespace UniversalOnboarding.Module.Entities;

/// <summary>
/// Binary document artifact (§58): a rendered output (PDF) of a
/// GeneratedDocumentEntity, stored with its SHA-256 hash for integrity
/// verification. Deterministic render → hash-stable bytes.
/// </summary>
[Table("document_artifacts", Schema = "onboarding")]
public class DocumentArtifactEntity
{
    [Key]
    [Column("artifact_id")]
    public Guid ArtifactId { get; set; } = Guid.NewGuid();

    [Required]
    [Column("document_id")]
    public Guid DocumentId { get; set; }

    [Column("version")]
    public int Version { get; set; }

    [Required]
    [Column("content_type")]
    [MaxLength(64)]
    public string ContentType { get; set; } = "application/pdf";

    /// <summary>Binary payload — varbinary(max) in MSSQL.</summary>
    [Required]
    [Column("content")]
    public byte[] Content { get; set; } = Array.Empty<byte>();

    /// <summary>SHA-256 of <see cref="Content"/>, lowercase hex.</summary>
    [Required]
    [Column("hash")]
    [MaxLength(64)]
    public string Hash { get; set; } = string.Empty;

    [Column("page_count")]
    public int PageCount { get; set; }

    [Required]
    [Column("generated_by")]
    [MaxLength(128)]
    public string GeneratedBy { get; set; } = string.Empty;

    [Column("generated_at")]
    public DateTime GeneratedAt { get; set; } = DateTime.UtcNow;

    [Timestamp]
    public byte[] RowVersion { get; set; } = Array.Empty<byte>();
}

public class DocumentArtifactConfiguration : IEntityTypeConfiguration<DocumentArtifactEntity>
{
    public void Configure(EntityTypeBuilder<DocumentArtifactEntity> e)
    {
        e.HasIndex(a => new { a.DocumentId, a.Version });
        e.HasIndex(a => a.Hash);
    }
}
