using KoreNet.VisibilityEngine.SA.Core.Entities;
using KoreNet.VisibilityEngine.SA.Core.Enums;
using KoreNet.VisibilityEngine.SA.Core.Interfaces;
using Microsoft.Extensions.Logging;

namespace KoreNet.VisibilityEngine.SA.Application.Services;

/// <summary>
/// Orchestrates the APO pipeline (VISIBLE → DEPENDABLE → AVAILABLE → SPENDABLE)
/// and enforces the PASA node-desk crossing invariant.
/// All state-changing methods are fail-closed: if the ledger or the PASA rail
/// is unreachable, no visibility promotion happens.
/// </summary>
public sealed class ApoPipelineService : IApoPipeline
{
    private readonly IApoVisibilityRepository _visibility;
    private readonly IPasaNodeDeskCrossingRepository _crossings;
    private readonly IPasaNodeDeskClient _nodeDesk;
    private readonly IVisibilityTransitionErrorRepository _errors;
    private readonly ILogger<ApoPipelineService> _log;

    public ApoPipelineService(
        IApoVisibilityRepository visibility,
        IPasaNodeDeskCrossingRepository crossings,
        IPasaNodeDeskClient nodeDesk,
        IVisibilityTransitionErrorRepository errors,
        ILogger<ApoPipelineService> log)
    {
        _visibility = visibility;
        _crossings = crossings;
        _nodeDesk = nodeDesk;
        _errors = errors;
        _log = log;
    }

    public async Task<ApoSnapshot> RecordVisibilityAsync(RecordVisibilityRequest req, CancellationToken ct = default)
    {
        var existing = await _visibility.GetByUetrAsync(req.Uetr, ct);
        if (existing is not null) return ToSnapshot(existing);

        var entity = ApoVisibility.Create(
            req.TenantId, req.TransactionId, req.Uetr, req.Rail,
            req.Amount, req.Currency, req.NodeDeskId, req.Actor);
        await _visibility.AddAsync(entity, ct);
        await _visibility.SaveChangesAsync(ct);

        _log.LogInformation("APO: recorded VISIBLE for UETR {uetr} rail={rail} amount={amt} {ccy}",
            req.Uetr, req.Rail, req.Amount, req.Currency);
        return ToSnapshot(entity);
    }

    public async Task<ApoSnapshot> AdvanceAsync(AdvanceVisibilityRequest req, CancellationToken ct = default)
    {
        var entity = await _visibility.GetByUetrAsync(req.Uetr, ct)
            ?? throw new InvalidOperationException($"UETR {req.Uetr} not found (fail-closed).");

        // SPENDABLE promotion MUST go through the dedicated verify+promote path
        if (req.TargetState == ApoState.SPENDABLE)
            throw new InvalidOperationException(
                "Direct SPENDABLE transitions are forbidden. Use VerifyAndPromoteToSpendableAsync (fail-closed).");

        var ok = entity.TryTransition(req.TargetState, req.RailReference, nodeDeskCrossed: false, req.EvidenceJson);
        if (!ok)
        {
            await RecordErrorAsync(entity.TenantId, entity.TransactionId,
                TransitionErrorCode.InvalidStateTransition,
                $"{{\"from\":\"{entity.State}\",\"to\":\"{req.TargetState}\",\"uetr\":\"{entity.Uetr}\"}}", ct);
            throw new InvalidOperationException(
                $"Illegal transition {entity.State} → {req.TargetState} for UETR {req.Uetr} (fail-closed).");
        }

        await _visibility.UpdateAsync(entity, ct);
        await _visibility.SaveChangesAsync(ct);
        _log.LogInformation("APO: advanced UETR {uetr} to {state}", req.Uetr, req.TargetState);
        return ToSnapshot(entity);
    }

    public async Task<ApoSnapshot> VerifyAndPromoteToSpendableAsync(string uetr, CancellationToken ct = default)
    {
        var entity = await _visibility.GetByUetrAsync(uetr, ct)
            ?? throw new InvalidOperationException($"UETR {uetr} not found (fail-closed).");

        if (string.IsNullOrWhiteSpace(entity.NodeDeskId))
        {
            await RecordErrorAsync(entity.TenantId, entity.TransactionId,
                TransitionErrorCode.MissingPrerequisite,
                $"{{\"reason\":\"no node desk configured\",\"uetr\":\"{uetr}\"}}", ct);
            throw new InvalidOperationException(
                $"Cannot verify PASA crossing: no NodeDeskId on UETR {uetr} (fail-closed).");
        }

        if (entity.State < ApoState.DEPENDABLE)
            throw new InvalidOperationException(
                $"UETR {uetr} is in state {entity.State}; PASA crossing can only be verified once DEPENDABLE (fail-closed).");

        (bool crossed, string raw, string? pasaRef) result;
        try
        {
            result = await _nodeDesk.CheckCrossingAsync(uetr, entity.NodeDeskId, ct);
        }
        catch (Exception ex)
        {
            await RecordErrorAsync(entity.TenantId, entity.TransactionId,
                TransitionErrorCode.PasaRailUnavailable,
                $"{{\"error\":\"{ex.Message.Replace("\"", "'")}\",\"uetr\":\"{uetr}\"}}", ct);
            throw new InvalidOperationException(
                $"PASA node-desk unavailable for UETR {uetr} (fail-closed): {ex.Message}", ex);
        }

        var crossing = PasaNodeDeskCrossing.Create(
            entity.TenantId, uetr, entity.NodeDeskId, result.crossed,
            result.raw ?? "{}", result.pasaRef, "apo-pipeline");
        await _crossings.AddAsync(crossing, ct);

        if (!result.crossed)
        {
            // promote at most to AVAILABLE; never SPENDABLE until crossed
            if (entity.State < ApoState.AVAILABLE)
                entity.TryTransition(ApoState.AVAILABLE, result.pasaRef, false, result.raw ?? "{}");
            else
                entity.RecordNodeDeskCrossing(false, result.raw ?? "{}");

            await _visibility.UpdateAsync(entity, ct);
            await _crossings.SaveChangesAsync(ct);
            await _visibility.SaveChangesAsync(ct);

            _log.LogWarning("APO: PASA node desk not yet crossed for UETR {uetr}; state={state}", uetr, entity.State);
            return ToSnapshot(entity);
        }

        // node desk crossed — safe to promote to SPENDABLE
        var promoted = entity.TryTransition(ApoState.SPENDABLE, result.pasaRef, true, result.raw ?? "{}");
        if (!promoted)
        {
            // can only fail here if already SPENDABLE/FAILED (terminal) — re-emit snapshot idempotently
            entity.RecordNodeDeskCrossing(true, result.raw ?? "{}");
        }

        await _visibility.UpdateAsync(entity, ct);
        await _crossings.SaveChangesAsync(ct);
        await _visibility.SaveChangesAsync(ct);

        _log.LogInformation("APO: PASA node desk CROSSED for UETR {uetr}; promoted to SPENDABLE", uetr);
        return ToSnapshot(entity);
    }

    public async Task<ApoSnapshot?> GetAsync(string uetr, CancellationToken ct = default)
    {
        var e = await _visibility.GetByUetrAsync(uetr, ct);
        return e is null ? null : ToSnapshot(e);
    }

    public async Task<IReadOnlyList<ApoSnapshot>> ListByStateAsync(ApoState state, int limit = 200, CancellationToken ct = default)
    {
        var list = await _visibility.GetByStateAsync(state, limit, ct);
        return list.Select(ToSnapshot).ToList();
    }

    public async Task<ApoSnapshot> BlockAsync(string uetr, BlockerClassification reason, string evidenceJson, string actor, CancellationToken ct = default)
    {
        var entity = await _visibility.GetByUetrAsync(uetr, ct)
            ?? throw new InvalidOperationException($"UETR {uetr} not found (fail-closed).");
        var ok = entity.TryTransition(ApoState.BLOCKED, entity.RailReference, false,
            $"{{\"reason\":\"{reason}\",\"actor\":\"{actor}\",\"evidence\":{evidenceJson}}}");
        if (!ok)
            throw new InvalidOperationException(
                $"Cannot block UETR {uetr} in terminal state {entity.State} (fail-closed).");
        await _visibility.UpdateAsync(entity, ct);
        await _visibility.SaveChangesAsync(ct);
        _log.LogWarning("APO: UETR {uetr} BLOCKED reason={reason} actor={actor}", uetr, reason, actor);
        return ToSnapshot(entity);
    }

    private async Task RecordErrorAsync(Guid tenantId, Guid transactionId, TransitionErrorCode code, string evidence, CancellationToken ct)
    {
        var err = VisibilityTransitionError.Create(tenantId, transactionId, code, evidence, "apo-pipeline");
        await _errors.AddAsync(err, ct);
        await _errors.SaveChangesAsync(ct);
    }

    private static ApoSnapshot ToSnapshot(ApoVisibility e) => new(
        e.TenantId, e.TransactionId, e.Uetr, e.Rail, e.State, e.NodeDeskCrossed,
        e.NodeDeskId, e.RailReference, e.Amount, e.Currency,
        e.VisibleAt, e.DependableAt, e.AvailableAt, e.SpendableAt, e.BlockedAt, e.FailedAt);
}
