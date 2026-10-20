using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Metadata.Builders;

namespace UniversalOnboarding.Module.Entities;

/// <summary>
/// Integration call journal (§57): every outbound call to KoreID, KoreCRM or
/// Kore Academy — target, latency, status, outcome, correlation id. The
/// audit-grade record of external contact.
/// </summary>
[Table("integration_calls", Schema = "audit")]
public class IntegrationCallEntity
{
    [Key]
    [Column("call_id")]
    public Guid CallId { get; set; } = Guid.NewGuid();

    /// <summary>koreid | korecrm | academy.</summary>
    [Required]
    [Column("gateway")]
    [MaxLength(32)]
    public string Gateway { get; set; } = string.Empty;

    /// <summary>Operation name, e.g. verify | resolve | upsert-party | completion | assign.</summary>
    [Required]
    [Column("operation")]
    [MaxLength(64)]
    public string Operation { get; set; } = string.Empty;

    /// <summary>Request target — credentials/query secrets are never stored.</summary>
    [Required]
    [Column("target_url")]
    [MaxLength(512)]
    public string TargetUrl { get; set; } = string.Empty;

    [Required]
    [Column("correlation_id")]
    [MaxLength(64)]
    public string CorrelationId { get; set; } = string.Empty;

    [Column("onboarding_id")]
    [MaxLength(64)]
    public string? OnboardingId { get; set; }

    [Column("status_code")]
    public int? StatusCode { get; set; }

    [Column("latency_ms")]
    public int LatencyMs { get; set; }

    /// <summary>SUCCESS | ERROR | TIMEOUT | UNCONFIGURED.</summary>
    [Required]
    [Column("outcome")]
    [MaxLength(16)]
    public string Outcome { get; set; } = string.Empty;

    [Column("error")]
    [MaxLength(1000)]
    public string? Error { get; set; }

    [Column("occurred_at")]
    public DateTime OccurredAt { get; set; } = DateTime.UtcNow;

    [Timestamp]
    public byte[] RowVersion { get; set; } = Array.Empty<byte>();
}

public class IntegrationCallConfiguration : IEntityTypeConfiguration<IntegrationCallEntity>
{
    public void Configure(EntityTypeBuilder<IntegrationCallEntity> e)
    {
        e.HasIndex(c => new { c.Gateway, c.OccurredAt });
        e.HasIndex(c => c.CorrelationId);
        e.HasIndex(c => c.Outcome);
    }
}
