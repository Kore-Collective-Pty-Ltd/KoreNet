using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Metadata.Builders;

namespace UniversalOnboarding.Module.Entities;

/// <summary>
/// Governed execution plan (§42–§43): an ordered, checkpointed runbook
/// artifact derived from a DSM + resilience profile. The control plane
/// executes; this record sequences, gates and proves it. mode:
/// blue-green | disaster-recovery | rehearsal.
/// </summary>
[Table("execution_plans", Schema = "ops")]
public class ExecutionPlanEntity
{
    [Key]
    [Column("plan_id")]
    public Guid PlanId { get; set; } = Guid.NewGuid();

    [Required]
    [Column("onboarding_id")]
    [MaxLength(64)]
    public string OnboardingId { get; set; } = string.Empty;

    [Required]
    [Column("dsm_id")]
    public Guid DsmId { get; set; }

    /// <summary>blue-green | disaster-recovery | rehearsal.</summary>
    [Required]
    [Column("mode")]
    [MaxLength(32)]
    public string Mode { get; set; } = string.Empty;

    /// <summary>DRAFT | APPROVED | RUNNING | ROLLING_BACK | ROLLED_BACK | COMPLETED | FAILED.</summary>
    [Required]
    [Column("state")]
    [MaxLength(24)]
    public string State { get; set; } = "DRAFT";

    [Column("approved_by")]
    [MaxLength(128)]
    public string? ApprovedBy { get; set; }

    [Column("approved_at")]
    public DateTime? ApprovedAt { get; set; }

    [Required]
    [Column("correlation_id")]
    [MaxLength(64)]
    public string CorrelationId { get; set; } = string.Empty;

    [Required]
    [Column("created_by")]
    [MaxLength(128)]
    public string CreatedBy { get; set; } = string.Empty;

    [Column("created_at")]
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

    [Column("updated_at")]
    public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;

    [Timestamp]
    public byte[] RowVersion { get; set; } = Array.Empty<byte>();
}

/// <summary>
/// One ordered step in an execution plan. kind: deploy | switch | verify |
/// gate | rollback-point | rollback. Steps advance PENDING → RUNNING →
/// COMPLETED | FAILED strictly in seq order.
/// </summary>
[Table("execution_plan_steps", Schema = "ops")]
public class ExecutionPlanStepEntity
{
    [Key]
    [Column("step_id")]
    public Guid StepId { get; set; } = Guid.NewGuid();

    [Required]
    [Column("plan_id")]
    public Guid PlanId { get; set; }

    [Column("seq")]
    public int Seq { get; set; }

    /// <summary>deploy | switch | verify | gate | rollback-point | rollback.</summary>
    [Required]
    [Column("kind")]
    [MaxLength(24)]
    public string Kind { get; set; } = string.Empty;

    /// <summary>What the step acts on (module key, database, eventing, cutover, …).</summary>
    [Required]
    [Column("target")]
    [MaxLength(256)]
    public string Target { get; set; } = string.Empty;

    [Column("gate_condition")]
    [MaxLength(256)]
    public string? GateCondition { get; set; }

    [Column("timeout_seconds")]
    public int TimeoutSeconds { get; set; } = 900;

    /// <summary>Whether operator evidence is required to complete the step.</summary>
    [Column("evidence_required")]
    public bool EvidenceRequired { get; set; }

    /// <summary>PENDING | RUNNING | COMPLETED | FAILED | SKIPPED.</summary>
    [Required]
    [Column("state")]
    [MaxLength(16)]
    public string State { get; set; } = "PENDING";

    [Column("evidence_ref")]
    [MaxLength(256)]
    public string? EvidenceRef { get; set; }

    [Column("started_at")]
    public DateTime? StartedAt { get; set; }

    [Column("completed_at")]
    public DateTime? CompletedAt { get; set; }

    [Column("error")]
    [MaxLength(1000)]
    public string? Error { get; set; }
}

public class ExecutionPlanConfiguration : IEntityTypeConfiguration<ExecutionPlanEntity>
{
    public void Configure(EntityTypeBuilder<ExecutionPlanEntity> e)
    {
        e.HasIndex(p => p.OnboardingId);
        e.HasIndex(p => p.DsmId);
        e.HasIndex(p => p.State);
    }
}

public class ExecutionPlanStepConfiguration : IEntityTypeConfiguration<ExecutionPlanStepEntity>
{
    public void Configure(EntityTypeBuilder<ExecutionPlanStepEntity> e)
    {
        e.HasIndex(s => new { s.PlanId, s.Seq }).IsUnique();
        e.HasIndex(s => s.State);
    }
}
