using KoreNet.Ksscp.Domain;
using KoreNet.Ksscp.Events;

namespace KoreNet.Ksscp.Finality;

/// <summary>The consensus verdict for a KoreId — never stronger than the evidence.</summary>
public sealed record FinalityVerdict
{
    public required string KoreId { get; init; }
    /// <summary>The highest state the evidence objectively supports.</summary>
    public required OmegaFinalityState EligibleState { get; init; }
    /// <summary>Dimensions with no confirming evidence.</summary>
    public required IReadOnlyList<TruthDimension> MissingDimensions { get; init; }
    /// <summary>Contradictions blocking finality.</summary>
    public required IReadOnlyList<EvidenceContradiction> Contradictions { get; init; }
    /// <summary>True when delivery/transport evidence exists but no ledger posting (§25: delivery never equals posting).</summary>
    public required bool DeliveryWithoutPosting { get; init; }
    public DateTimeOffset EvaluatedAt { get; init; } = DateTimeOffset.UtcNow;
}

/// <summary>
/// Spec §45 — multi-source finality consensus. Evidence classes A–F are external and
/// can establish financial truth; G (payment hub) corroborates transport; H (KoreNet
/// internal) corroborates but can never alone establish finality. Contradictions
/// block. Absence of evidence yields a lower state — never a fabricated claim.
/// </summary>
public interface IFinalityConsensusEngine
{
    Task<FinalityVerdict> EvaluateAsync(string koreId, CancellationToken ct = default);
}

public sealed class FinalityConsensusEngine : IFinalityConsensusEngine
{
    /// <summary>Dimensions required before a payment may be IRREVOCABLY_FINAL.</summary>
    private static readonly TruthDimension[] RequiredForFinality =
    [
        TruthDimension.SourceFunds,
        TruthDimension.Debit,
        TruthDimension.RailTransport,
        TruthDimension.DestinationReception,
        TruthDimension.BankAcceptance,
        TruthDimension.DestinationLedger,
        TruthDimension.CorePosting,
        TruthDimension.BeneficiaryCredit,
        TruthDimension.SettlementAssetMovement,
        TruthDimension.Nostro,
        TruthDimension.SuspenseClear,
        TruthDimension.Reconciliation
    ];

    private readonly IFinalityEvidenceGraph _graph;
    private readonly IEvidenceContradictionDetector _contradictions;
    private readonly IKsscpEventSink _events;

    public FinalityConsensusEngine(
        IFinalityEvidenceGraph graph,
        IEvidenceContradictionDetector contradictions,
        IKsscpEventSink events)
    {
        _graph = graph;
        _contradictions = contradictions;
        _events = events;
    }

    public async Task<FinalityVerdict> EvaluateAsync(string koreId, CancellationToken ct = default)
    {
        var chain = await _graph.GetChainAsync(koreId, ct);
        var contradictions = await _contradictions.DetectAsync(koreId, ct);
        var contradictedDims = contradictions.Select(c => c.Dimension).ToHashSet();

        // A dimension is established only by a Confirmed observation free of contradiction.
        // Internal-only (G/H) confirmation establishes a dimension provisionally —
        // it counts toward progress states but not toward finality.
        bool ConfirmedExternal(TruthDimension d) => chain.Any(e =>
            e.Dimension == d && e.ObservedState == EvidenceObservation.Confirmed &&
            e.IsExternal && !contradictedDims.Contains(d));
        bool ConfirmedAny(TruthDimension d) => chain.Any(e =>
            e.Dimension == d && e.ObservedState == EvidenceObservation.Confirmed &&
            !contradictedDims.Contains(d));

        var missingExternal = RequiredForFinality.Where(d => !ConfirmedExternal(d)).ToArray();
        var deliveryWithoutPosting =
            ConfirmedAny(TruthDimension.RailTransport) &&
            !ConfirmedExternal(TruthDimension.CorePosting);

        var eligible = ComputeEligibleState(chain, ConfirmedExternal, contradictions.Count > 0);

        var verdict = new FinalityVerdict
        {
            KoreId = koreId,
            EligibleState = eligible,
            MissingDimensions = missingExternal,
            Contradictions = contradictions,
            DeliveryWithoutPosting = deliveryWithoutPosting
        };

        await _events.EmitAsync(new KsscpEvent
        {
            EventType = eligible switch
            {
                OmegaFinalityState.IrrevocablyFinal => KrptEvents.PaymentFinal,
                OmegaFinalityState.FinalityCandidate => KrptEvents.PaymentFinalityCandidate,
                OmegaFinalityState.Reconciled => KrptEvents.PaymentReconciled,
                _ => KrptEvents.TruthEvidenceAppended
            },
            CorrelationId = koreId,
            TimestampUtc = DateTimeOffset.UtcNow,
            Attributes = new Dictionary<string, string>
            {
                ["koreId"] = koreId,
                ["eligibleState"] = eligible.ToString(),
                ["missingDimensions"] = string.Join(",", missingExternal),
                ["contradictions"] = contradictions.Count.ToString(),
                ["deliveryWithoutPosting"] = deliveryWithoutPosting.ToString()
            }
        }, ct);

        return verdict;
    }

    private static OmegaFinalityState ComputeEligibleState(
        IReadOnlyList<FinalityEvidence> chain,
        Func<TruthDimension, bool> confirmedExternal,
        bool hasContradictions)
    {
        if (chain.Count == 0)
            return OmegaFinalityState.Created;

        // Contradictions block finality — the highest claimable state is wherever
        // uncontradicted external evidence ends.
        if (hasContradictions)
            return HighestConfirmed(chain, confirmedExternal);

        var allFinal = true;
        foreach (var d in RequiredForFinality)
            allFinal &= confirmedExternal(d);

        if (allFinal)
        {
            // §45: IRREVOCABLY_FINAL requires at least one class-A (legally authoritative)
            // evidence item, or destination core ledger (B) + independent statement (C).
            var hasA = chain.Any(e => e.AuthorityClass == EvidenceClass.A && e.ObservedState == EvidenceObservation.Confirmed);
            var hasB = chain.Any(e => e.AuthorityClass == EvidenceClass.B && e.ObservedState == EvidenceObservation.Confirmed);
            var hasC = chain.Any(e => e.AuthorityClass == EvidenceClass.C && e.ObservedState == EvidenceObservation.Confirmed);
            return (hasA || (hasB && hasC))
                ? OmegaFinalityState.IrrevocablyFinal
                : OmegaFinalityState.FinalityCandidate;
        }

        // Partial: beneficiary credit + core posting + settlement observed → candidate.
        if (confirmedExternal(TruthDimension.CorePosting) &&
            confirmedExternal(TruthDimension.BeneficiaryCredit) &&
            confirmedExternal(TruthDimension.SettlementAssetMovement))
            return OmegaFinalityState.FinalityCandidate;

        return HighestConfirmed(chain, confirmedExternal);
    }

    private static OmegaFinalityState HighestConfirmed(
        IReadOnlyList<FinalityEvidence> chain, Func<TruthDimension, bool> confirmedExternal)
    {
        // Later-stage evidence cannot hide missing account posting/credit.
        var accountDelivery = confirmedExternal(TruthDimension.CorePosting) &&
            confirmedExternal(TruthDimension.BeneficiaryCredit);
        if (accountDelivery && confirmedExternal(TruthDimension.Reconciliation)) return OmegaFinalityState.Reconciled;
        if (accountDelivery && confirmedExternal(TruthDimension.SuspenseClear)) return OmegaFinalityState.SuspenseAndExceptionChecked;
        if (accountDelivery && confirmedExternal(TruthDimension.Nostro)) return OmegaFinalityState.NostroTruthConfirmed;
        if (accountDelivery && confirmedExternal(TruthDimension.SettlementAssetMovement)) return OmegaFinalityState.SettlementAssetMovementObserved;
        if (accountDelivery) return OmegaFinalityState.BeneficiaryCreditObserved;
        if (confirmedExternal(TruthDimension.CorePosting)) return OmegaFinalityState.CorePostingObserved;
        if (confirmedExternal(TruthDimension.DestinationLedger)) return OmegaFinalityState.DestinationLedgerObserved;
        if (confirmedExternal(TruthDimension.BankAcceptance)) return OmegaFinalityState.BankAccepted;
        if (confirmedExternal(TruthDimension.DestinationReception)) return OmegaFinalityState.DestinationNodeReceived;
        if (confirmedExternal(TruthDimension.RailTransport)) return OmegaFinalityState.TransportAcknowledged;
        if (confirmedExternal(TruthDimension.Debit)) return OmegaFinalityState.DebitCommitted;
        if (confirmedExternal(TruthDimension.SourceFunds)) return OmegaFinalityState.SourceFundsProven;
        return chain.Count > 0 ? OmegaFinalityState.Authorised : OmegaFinalityState.Created;
    }
}
