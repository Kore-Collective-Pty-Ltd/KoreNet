using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Metadata.Builders;

namespace UniversalOnboarding.Module.Entities;

/// <summary>
/// Durable workflow run (§34–§36): a host-agnostic handle driving an
/// onboarding through its FSM. host: inprocess | durable-functions. Checkpoints
/// make runs reconstructible — the run row plus its checkpoint log IS the
/// durable state.
/// </summary>
[Table("workflow_runs", Schema = "onboarding")]
public class WorkflowRunEntity
{
    [Key]
    [Column("run_id")]
    public Guid RunId { get; set; } = Guid.NewGuid();

    [Required]
    [Column("onboarding_id")]
    [MaxLength(64)]
    public string OnboardingId { get; set; } = string.Empty;

    /// <summary>inprocess | durable-functions.</summary>
    [Required]
    [Column("host")]
    [MaxLength(32)]
    public string Host { get; set; } = "inprocess";

    /// <summary>RUNNING | WAITING_SIGNAL | COMPLETED | FAULTED | TERMINATED.</summary>
    [Required]
    [Column("state")]
    [MaxLength(24)]
    public string State { get; set; } = "RUNNING";

    /// <summary>Current FSM step name (the last onboarding state reached).</summary>
    [Column("current_step")]
    [MaxLength(64)]
    public string CurrentStep { get; set; } = string.Empty;

    /// <summary>External orchestrator instance id (Durable Functions) when host=azure.</summary>
    [Column("external_instance_id")]
    [MaxLength(128)]
    public string? ExternalInstanceId { get; set; }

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

    [Column("fault_reason")]
    [MaxLength(1000)]
    public string? FaultReason { get; set; }

    [Timestamp]
    public byte[] RowVersion { get; set; } = Array.Empty<byte>();
}

/// <summary>
/// Durable checkpoint: one row per executed step, written BEFORE the step
/// executes. Replay rebuilds the run from this log — the durability contract.
/// </summary>
[Table("workflow_checkpoints", Schema = "onboarding")]
public class WorkflowCheckpointEntity
{
    [Key]
    [Column("checkpoint_id")]
    public long CheckpointId { get; set; }

    [Required]
    [Column("run_id")]
    public Guid RunId { get; set; }

    [Column("seq")]
    public int Seq { get; set; }

    /// <summary>Signal name that drove the step (e.g. transition:DSM_GENERATED).</summary>
    [Required]
    [Column("signal")]
    [MaxLength(128)]
    public string Signal { get; set; } = string.Empty;

    /// <summary>Resulting onboarding state after the step.</summary>
    [Required]
    [Column("result_state")]
    [MaxLength(64)]
    public string ResultState { get; set; } = string.Empty;

    /// <summary>OK | FAILED.</summary>
    [Required]
    [Column("outcome")]
    [MaxLength(16)]
    public string Outcome { get; set; } = "OK";

    [Column("error")]
    [MaxLength(1000)]
    public string? Error { get; set; }

    [Column("occurred_at")]
    public DateTime OccurredAt { get; set; } = DateTime.UtcNow;
}

public class WorkflowRunConfiguration : IEntityTypeConfiguration<WorkflowRunEntity>
{
    public void Configure(EntityTypeBuilder<WorkflowRunEntity> e)
    {
        e.HasIndex(r => r.OnboardingId);
        e.HasIndex(r => r.State);
    }
}

public class WorkflowCheckpointConfiguration : IEntityTypeConfiguration<WorkflowCheckpointEntity>
{
    public void Configure(EntityTypeBuilder<WorkflowCheckpointEntity> e)
    {
        e.HasIndex(c => new { c.RunId, c.Seq }).IsUnique();
        e.Property(c => c.CheckpointId).ValueGeneratedOnAdd();
    }
}
