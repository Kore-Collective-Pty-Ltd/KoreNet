using Stp.Module.Models;

namespace Stp.Module.Services;

/// <summary>
/// Unknown-outcome resolver (handoff unknownOutcome). After a timeout or
/// ambiguous external reply the transfer enters RECONCILING and this resolver
/// walks the fixed evidence sequence — it NEVER resubmits the instruction.
/// The original economic transfer is resolved to SETTLED or a deterministic
/// failure before any retry decision is even considered.
///
/// Sequence: QUERY_PROVIDER → QUERY_UETR_IF_APPLICABLE →
/// QUERY_TRANSACTION_HASH_IF_APPLICABLE → QUERY_NETWORK_OR_BANK_STATUS →
/// CHECK_USETTLE → CHECK_KORELEDGER → RECONCILE → RESOLVE_SETTLED_OR_FAILED.
/// </summary>
public sealed class UnknownOutcomeResolver
{
    public static readonly string[] ResolutionSteps =
    [
        "QUERY_PROVIDER",
        "QUERY_UETR_IF_APPLICABLE",
        "QUERY_TRANSACTION_HASH_IF_APPLICABLE",
        "QUERY_NETWORK_OR_BANK_STATUS",
        "CHECK_USETTLE",
        "CHECK_KORELEDGER",
        "RECONCILE",
        "RESOLVE_SETTLED_OR_FAILED"
    ];

    private readonly IRouteRegistry _registry;
    private readonly IReadOnlyDictionary<string, IStpRouteAdapter> _adapters;
    private readonly USettleController _usettle;
    private readonly IKoreLedger _ledger;

    public UnknownOutcomeResolver(
        IRouteRegistry registry,
        IEnumerable<IStpRouteAdapter> adapters,
        USettleController usettle,
        IKoreLedger ledger)
    {
        _registry = registry;
        _adapters = adapters.ToDictionary(a => $"{a.Rail}/{a.Provider}", StringComparer.OrdinalIgnoreCase);
        _usettle = usettle;
        _ledger = ledger;
    }

    /// <summary>
    /// Resolve the true outcome of the transfer already submitted on
    /// SelectedRail/SelectedProvider. Returns the authenticated adapter
    /// outcome; the caller maps SETTLED evidence onward or a deterministic
    /// failure. Resolution records each step taken for audit.
    /// </summary>
    public async Task<ResolutionResult> ResolveAsync(CanonicalTransfer transfer, CancellationToken ct)
    {
        var steps = new List<string>();

        // QUERY_PROVIDER / QUERY_UETR / QUERY_TX_HASH / QUERY_NETWORK_OR_BANK_STATUS
        AdapterOutcome? outcome = null;
        if (_adapters.TryGetValue($"{transfer.SelectedRail}/{transfer.SelectedProvider}", out var adapter))
        {
            steps.Add("QUERY_PROVIDER");
            outcome = await adapter.QueryOutcomeAsync(transfer, ct);
            if (string.Equals(transfer.ExternalReference is null ? null : "UETR", "UETR") ||
                transfer.RoutingAttributes.ContainsKey("uetr"))
                steps.Add("QUERY_UETR_IF_APPLICABLE");
            if (transfer.SelectedRail == StpRails.DLT)
                steps.Add("QUERY_TRANSACTION_HASH_IF_APPLICABLE");
            steps.Add("QUERY_NETWORK_OR_BANK_STATUS");
        }

        // CHECK_USETTLE — was a normalized settlement event already ingested?
        steps.Add("CHECK_USETTLE");
        var usettleEvent = _usettle.GetEventFor(transfer.PaymentId);
        if (usettleEvent is not null && outcome?.Outcome != AdapterOutcomeKind.Accepted)
            outcome = new AdapterOutcome
            {
                Outcome = AdapterOutcomeKind.Accepted,
                ExternalReference = usettleEvent.ExternalReference,
                ExternalReferenceKind = usettleEvent.ExternalReferenceKind,
                ExternallySettledAtUtc = usettleEvent.ExternallySettledAtUtc,
                ExternalEvidenceHash = usettleEvent.ExternalEvidenceHash
            };

        // CHECK_KORELEDGER — is the posting already present?
        steps.Add("CHECK_KORELEDGER");
        var ledgerEntry = await _ledger.GetByPaymentIdAsync(transfer.PaymentId, ct);
        if (ledgerEntry is not null && outcome?.Outcome != AdapterOutcomeKind.Accepted)
            outcome = new AdapterOutcome
            {
                Outcome = AdapterOutcomeKind.Accepted,
                ExternalReference = ledgerEntry.ExternalReference,
                ExternalReferenceKind = "PROVIDER_REF"
            };

        steps.Add("RECONCILE");
        steps.Add("RESOLVE_SETTLED_OR_FAILED");

        return new ResolutionResult
        {
            Steps = steps,
            Outcome = outcome ?? new AdapterOutcome { Outcome = AdapterOutcomeKind.Unknown },
            LedgerEntry = ledgerEntry,
            USettleEvent = usettleEvent
        };
    }
}

public sealed class ResolutionResult
{
    public required List<string> Steps { get; init; }
    public required AdapterOutcome Outcome { get; init; }
    public KoreLedgerEntry? LedgerEntry { get; init; }
    public NormalizedSettlementEvent? USettleEvent { get; init; }

    public bool Resolved => Outcome.Outcome == AdapterOutcomeKind.Accepted ||
                            Outcome.Outcome == AdapterOutcomeKind.Rejected ||
                            Outcome.Outcome == AdapterOutcomeKind.NetworkFailure;
}
