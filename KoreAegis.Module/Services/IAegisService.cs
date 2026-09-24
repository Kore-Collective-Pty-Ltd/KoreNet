using KoreAegis.Module.Models;

namespace KoreAegis.Module.Services;

public interface IAegisService
{
    /// <summary>
    /// Receive a liquidity stress event and compute a deterministic triage plan.
    /// Same inputs always produce the same PLC ordering and caps.
    /// </summary>
    Task<TriagePlan> ReceiveStressEventAsync(StressEvent stressEvent, CancellationToken ct = default);

    /// <summary>
    /// Emit the triage plan to the control plane and Sentinel for review.
    /// The plan hash is included so LICK can sign it without re-computing.
    /// </summary>
    Task<TriagePlan> EmitTriagePlanAsync(string correlationId, CancellationToken ct = default);

    /// <summary>
    /// Approve a triage plan (LICK-signable hash match required).
    /// Emits AEGIS_PLAN_APPROVED to control plane.
    /// </summary>
    Task ApproveAsync(AegisApproveRequest request, CancellationToken ct = default);
}
