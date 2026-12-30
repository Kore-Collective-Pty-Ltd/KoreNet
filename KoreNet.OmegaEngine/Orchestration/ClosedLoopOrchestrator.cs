using Common.Fabric.FinancialTruthEnforcement.Interfaces;
using KoreNet.OmegaEngine.Cascades;
using KoreNet.OmegaEngine.Harmonic;
using Microsoft.Extensions.DependencyInjection;

namespace KoreNet.OmegaEngine.Orchestration;

/// <summary>
/// §38 closed-loop assurance: cascade → seal → anchor → reverify.
/// Each phase is reported independently and a downstream phase never runs
/// unless its upstream phase produced real output — an unanchored seal is
/// reported UNANCHORED, not final; a failed cascade never reaches sealing.
/// </summary>
public sealed class ClosedLoopOrchestrator
{
    private readonly CascadeEngine _cascades;
    private readonly CascadeDefinitionRegistry _definitions;
    private readonly HarmonicSealService _seals;
    private readonly IChainAnchorSubmitter _anchor;

    private readonly IServiceProvider _services;

    public ClosedLoopOrchestrator(
        CascadeEngine cascades,
        CascadeDefinitionRegistry definitions,
        HarmonicSealService seals,
        IChainAnchorSubmitter anchor,
        IServiceProvider services)
    {
        _cascades = cascades;
        _definitions = definitions;
        _seals = seals;
        _anchor = anchor;
        _services = services;
    }

    public sealed record LoopReport(
        string EventId,
        RunStatus CascadeStatus,
        string? SealCommitment,
        string? AnchorTxHash,
        long? AnchorBlock,
        string Outcome); // COMPLETE_ANCHORED | UNANCHORED | CASCADE_FAILED | CANCELLED

    public async Task<LoopReport> RunAsync(
        CascadeFamily family, CascadeEvent evt, CancellationToken ct = default)
    {
        // Sparse client events may omit evidenceRefs — System.Text.Json leaves
        // positional record members null even when non-nullable. Normalize once
        // here so the engine, stage handlers and the seal step all see an honest
        // empty list instead of an unhandled NullReference/ArgumentNull 500.
        evt = evt with { EvidenceRefs = evt.EvidenceRefs ?? [] };

        // 1. Cascade — the propagation must actually complete.
        var run = await _cascades.ExecuteAsync(_definitions.For(family), evt, ct: ct);
        if (run.Status == RunStatus.AwaitingApproval)
            return new(evt.EventId, run.Status, null, null, null, "CANCELLED_AWAITING_APPROVAL");
        if (run.Status != RunStatus.Completed)
            return new(evt.EventId, run.Status, null, null, null, "CASCADE_FAILED");

        // 2. Seal — commit the run's evidence and stage outcomes.
        var seal = _seals.Create(
            SealTier.H3_SettlementFinality,
            evidence: evt.EvidenceRefs,
            ledgerEntries: run.Stages.Select(s => $"{s.StageId}:{s.State}"),
            dependencies: [evt.PayloadRef],
            policyCommitment: $"cascade:{family}",
            authorityCommitment: $"loop:{evt.CorrelationId}",
            signatures: [],
            scope: $"run:{run.RunId}",
            limitations: run.Stages.Where(s => s.State != StageState.Succeeded)
                .Select(s => $"{s.StageId}:{s.State}").ToList(),
            previousSealId: null,
            timestamp: DateTimeOffset.UtcNow);

        var sealStore = _services.GetService<KoreNet.OmegaEngine.Harmonic.SqlSealStore>();
        if (sealStore is not null)
            await sealStore.SaveAsync(seal);

        // 3. Anchor — a null receipt means the anchor did not land; report it.
        var anchor = await _anchor.SubmitAnchorAsync(seal.Commitment, evt.EventId, ct);

        // 4. Reverify — the seal must still verify against its own fields.
        var sealValid = _seals.Verify(seal);
        var outcome = anchor switch
        {
            null => "UNANCHORED",
            _ when !sealValid => "SEAL_INVALID",
            _ => "COMPLETE_ANCHORED",
        };

        return new(evt.EventId, run.Status, seal.Commitment,
            anchor?.TxHash, anchor?.BlockNumber, outcome);
    }
}
