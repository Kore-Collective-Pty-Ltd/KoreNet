using KoreNet.Ksscp.Domain;

namespace KoreNet.Ksscp.Finality;

/// <summary>Spec §44 — one reconciliation path's evidence status.</summary>
public sealed record ReconciliationPathReport
{
    public required string Path { get; init; }
    public required bool Evidenced { get; init; }
    public required IReadOnlyList<string> EvidenceIds { get; init; }
}

/// <summary>
/// Spec §44 — evaluates each reconciliation path against the evidence graph.
/// A path is evidenced only when both its endpoints have confirming evidence;
/// "Everything → Finality" delegates to the consensus engine.
/// </summary>
public interface IMultiPathReconciliationEngine
{
    Task<IReadOnlyList<ReconciliationPathReport>> EvaluateAsync(string koreId, CancellationToken ct = default);
}

public sealed class MultiPathReconciliationEngine : IMultiPathReconciliationEngine
{
    /// <summary>The nine canonical paths, each expressed as the dimensions that must both be evidenced.</summary>
    private static readonly (string Name, TruthDimension From, TruthDimension To)[] Paths =
    [
        ("Instruction → Debit",                    TruthDimension.SourceFunds,            TruthDimension.Debit),
        ("Instruction → Rail",                     TruthDimension.Debit,                  TruthDimension.RailTransport),
        ("Rail → Destination",                     TruthDimension.RailTransport,          TruthDimension.DestinationReception),
        ("Destination → Core Posting",             TruthDimension.DestinationReception,   TruthDimension.CorePosting),
        ("Core Posting → Beneficiary Credit",      TruthDimension.CorePosting,            TruthDimension.BeneficiaryCredit),
        ("Debit → Settlement",                     TruthDimension.Debit,                  TruthDimension.SettlementAssetMovement),
        ("Settlement → Nostro",                    TruthDimension.SettlementAssetMovement, TruthDimension.Nostro),
        ("Nostro → Statement",                     TruthDimension.Nostro,                 TruthDimension.Reconciliation),
    ];

    private readonly IFinalityEvidenceGraph _graph;
    private readonly IFinalityConsensusEngine _consensus;

    public MultiPathReconciliationEngine(
        IFinalityEvidenceGraph graph, IFinalityConsensusEngine consensus)
    {
        _graph = graph;
        _consensus = consensus;
    }

    public async Task<IReadOnlyList<ReconciliationPathReport>> EvaluateAsync(
        string koreId, CancellationToken ct = default)
    {
        var chain = await _graph.GetChainAsync(koreId, ct);
        var reports = new List<ReconciliationPathReport>();

        string[] Ids(TruthDimension d) => chain
            .Where(e => e.Dimension == d && e.ObservedState == EvidenceObservation.Confirmed)
            .Select(e => e.EvidenceId ?? "?").ToArray();

        foreach (var (name, from, to) in Paths)
        {
            var ids = Ids(from).Concat(Ids(to)).ToArray();
            var a = Ids(from); var b = Ids(to);
            reports.Add(new ReconciliationPathReport
            {
                Path = name,
                Evidenced = a.Length > 0 && b.Length > 0,
                EvidenceIds = ids
            });
        }

        var verdict = await _consensus.EvaluateAsync(koreId, ct);
        reports.Add(new ReconciliationPathReport
        {
            Path = "Everything → Finality",
            Evidenced = verdict.EligibleState is OmegaFinalityState.IrrevocablyFinal
                        or OmegaFinalityState.PostFinalityMonitoring,
            EvidenceIds = chain.Select(e => e.EvidenceId ?? "?").ToArray()
        });

        return reports;
    }
}
