using UniversalOnboarding.Module.Entities;

namespace UniversalOnboarding.Module.Services.Workflow;

/// <summary>
/// Durable workflow host contract (§34–§36). Implementations drive an
/// onboarding through its FSM as a durable run — every step is checkpointed
/// before execution so runs are reconstructible and resumable.
/// </summary>
public interface IWorkflowHost
{
    /// <summary>inprocess | durable-functions.</summary>
    string Host { get; }

    /// <summary>Start a run bound to an onboarding application.</summary>
    Task<WorkflowRunEntity> StartRunAsync(string onboardingId, string actor, CancellationToken ct);

    /// <summary>
    /// Deliver a signal to a run. Signal form: <c>transition:&lt;TARGET_STATE&gt;</c>
    /// — the host guards it against the onboarding FSM and checkpoints the step.
    /// </summary>
    Task<WorkflowRunEntity> SignalAsync(Guid runId, string signal, string actor, CancellationToken ct);

    Task<WorkflowRunEntity> StatusAsync(Guid runId, CancellationToken ct);

    Task<List<WorkflowRunEntity>> ListRunsAsync(string onboardingId, CancellationToken ct);
}
