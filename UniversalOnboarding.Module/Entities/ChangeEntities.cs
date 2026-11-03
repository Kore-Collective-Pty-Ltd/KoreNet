using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Metadata.Builders;

namespace UniversalOnboarding.Module.Entities;

/// <summary>
/// Rollback plan (§41) — a persisted, auditable reversal prescription for an
/// applied provisioning plan. Generated before execution; immutable once
/// executed. The plan JSON carries the reverse-ordered item list, the target
/// (superseded) DSM reference, and the MSSQL backup/PITR references required
/// before destructive reversal.
/// </summary>
[Table("rollback_plans", Schema = "dsm")]
public class RollbackPlanEntity
{
    [Key]
    [Column("rollback_plan_id")]
    public Guid RollbackPlanId { get; set; } = Guid.NewGuid();

    /// <summary>The provisioning plan this rollback reverses.</summary>
    [Required]
    [Column("plan_id")]
    public Guid PlanId { get; set; }

    /// <summary>The DSM that was applied by the source plan.</summary>
    [Required]
    [Column("dsm_id")]
    public Guid DsmId { get; set; }

    /// <summary>The superseded DSM the estate should converge back to
    /// (reference only — it is never resurrected; SUPERSEDED→ARCHIVED only).</summary>
    [Column("target_dsm_id")]
    public Guid? TargetDsmId { get; set; }

    /// <summary>Rollback prescription JSON: targetDsmId, targetHash,
    /// reverseItems, mssqlBackupRefs, requiresApproval.</summary>
    [Required]
    [Column("plan_json")]
    public string PlanJson { get; set; } = "{}";

    /// <summary>PLANNED | EXECUTING | ROLLED_BACK | FAILED</summary>
    [Required]
    [Column("state")]
    [MaxLength(32)]
    public string State { get; set; } = "PLANNED";

    [Required]
    [Column("requested_by")]
    [MaxLength(256)]
    public string RequestedBy { get; set; } = string.Empty;

    [Column("created_at")]
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

    [Column("completed_at")]
    public DateTime? CompletedAt { get; set; }

    [Timestamp]
    [Column("row_version")]
    public byte[] RowVersion { get; set; } = Array.Empty<byte>();
}

/// <summary>EF mapping — picked up by ApplyConfigurationsFromAssembly; no DbContext edits.</summary>
public class RollbackPlanEntityConfiguration : IEntityTypeConfiguration<RollbackPlanEntity>
{
    public void Configure(EntityTypeBuilder<RollbackPlanEntity> e)
    {
        e.HasIndex(x => x.PlanId);
        e.HasIndex(x => x.DsmId);
        e.HasIndex(x => x.State);
        e.Property(x => x.CreatedAt).HasColumnType("datetime2");
        e.Property(x => x.CompletedAt).HasColumnType("datetime2");
    }
}
