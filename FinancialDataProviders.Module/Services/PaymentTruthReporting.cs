using Common.Fabric.SettlementTruth;

namespace FinancialDataProviders.Module.Services;

/// <summary>
/// W6 FACT-LEDGER read-side reporting helper. External UETR-search providers
/// (Bloomberg, Clearstream, Euroclear, Fitch, GPITracker, Moody's, S&amp;P)
/// report internal transaction-store status (<c>core_status</c> /
/// <c>kore_status</c>) and provider attestations. Neither is settlement truth:
/// internal POSTED/SETTLED ledger states and provider responses are
/// transport/internal facts at most — they are never beneficiary credit or
/// end-to-end completion.
///
/// This helper projects the canonical settlement-evidence store
/// (<see cref="PaymentTruthStores.ResolveEvidenceRegister"/> — durable JSONL
/// registers plus the shared cross-module
/// <see cref="SettlementFactJournal"/> under
/// KORENET_PAYMENT_TRUTH_STORE_DIR / PaymentTruth:StoreDirectory) for the
/// queried payment identities and emits truthful evidence-class labels into
/// the provider-data payload:
///
///   canonicalEvidenceClass      — highest recorded evidence class
///                                 (TRANSPORT_ACK &lt; RAIL_SETTLEMENT &lt;
///                                 DESTINATION_POSTING &lt; BENEFICIARY_CREDIT
///                                 &lt; END_TO_END), or PENDING_EVIDENCE /
///                                 UNVERIFIED when nothing is recorded.
///   transportAckVerified        — TransportAck fact recorded
///   railSettlementVerified      — RailSettlement fact recorded
///   destinationPostingVerified  — DestinationPosting fact recorded
///   beneficiaryCreditVerified   — BeneficiaryCredit fact recorded
///                                 (requires authenticated + authoritative +
///                                 amount/currency match at record time;
///                                 never minted by these read paths)
///   endToEndVerified            — EndToEndCompletion fact recorded
///   partialOutcome              — rail/destination facts present while
///                                 beneficiary credit is outstanding
///   settlementTruthNote         — human-readable honesty note
///   settlementTruthStoreAvailable — false when the durable store could not
///                                 be resolved (fail-closed: report
///                                 UNVERIFIED rather than asserting state)
/// </summary>
public static class PaymentTruthReporting
{
    /// <summary>Truth projection for one or more candidate payment identities.</summary>
    public sealed record TruthReport(
        bool StoreAvailable,
        string? PaymentId,
        bool TransportAcknowledged,
        bool RailSettled,
        bool DestinationPosted,
        bool BeneficiaryCredited,
        bool EndToEndComplete,
        bool PartialOutcome,
        string CanonicalEvidenceClass,
        IReadOnlyList<string> RecordedClasses);

    /// <summary>No-evidence projection — every surface fails closed to this.</summary>
    public static readonly TruthReport Unverified = new(
        StoreAvailable: true,
        PaymentId: null,
        TransportAcknowledged: false,
        RailSettled: false,
        DestinationPosted: false,
        BeneficiaryCredited: false,
        EndToEndComplete: false,
        PartialOutcome: false,
        CanonicalEvidenceClass: "PENDING_EVIDENCE",
        RecordedClasses: Array.Empty<string>());

    /// <summary>
    /// Project canonical settlement truth for the given payment identities
    /// (UETR, KoreId, transaction id — whichever the evidence register knows).
    /// Facts for ANY supplied identity are OR-ed into one projection; classes
    /// are unioned. Returns <see cref="Unverified"/> when no identity is
    /// supplied, and a store-unavailable report (still unverified) when the
    /// durable store cannot be resolved — read surfaces never assert state
    /// they cannot evidence.
    /// </summary>
    public static async Task<TruthReport> ForPaymentsAsync(
        IEnumerable<string?> paymentIds, CancellationToken cancellationToken = default)
    {
        var ids = paymentIds
            .Where(id => !string.IsNullOrWhiteSpace(id))
            .Select(id => id!.Trim())
            .Distinct(StringComparer.Ordinal)
            .ToArray();

        if (ids.Length == 0)
        {
            return Unverified;
        }

        PaymentOutcomeProjection merged;
        try
        {
            var register = PaymentTruthStores.ResolveEvidenceRegister();
            var projections = new List<PaymentOutcomeProjection>();
            foreach (var id in ids)
            {
                projections.Add(await register.ProjectAsync(id, cancellationToken).ConfigureAwait(false));
            }

            merged = Merge(projections);
        }
        catch (Exception)
        {
            // Fail closed: durable store unresolved (e.g. Production without
            // KORENET_PAYMENT_TRUTH_STORE_DIR). Report UNVERIFIED — never
            // promote internal status to settlement truth.
            return Unverified with { StoreAvailable = false, PaymentId = ids[0] };
        }

        var recorded = merged.RecordedClasses
            .Select(c => c.ToString().ToUpperInvariant())
            .Distinct(StringComparer.Ordinal)
            .OrderBy(c => c, StringComparer.Ordinal)
            .ToArray();

        return new TruthReport(
            StoreAvailable: true,
            PaymentId: ids[0],
            TransportAcknowledged: merged.TransportAcknowledged,
            RailSettled: merged.RailSettled,
            DestinationPosted: merged.DestinationPosted,
            BeneficiaryCredited: merged.BeneficiaryCredited,
            EndToEndComplete: merged.EndToEndComplete,
            PartialOutcome: merged.PartialOutcome,
            CanonicalEvidenceClass: HighestClass(merged),
            RecordedClasses: recorded);
    }

    /// <summary>Project canonical settlement truth for a single payment identity.</summary>
    public static Task<TruthReport> ForPaymentAsync(string? paymentId, CancellationToken cancellationToken = default)
        => ForPaymentsAsync(new[] { paymentId }, cancellationToken);

    /// <summary>
    /// Batch snapshot of the shared settlement-fact journal: every recorded
    /// fact grouped by payment identity, projected once. Used by aggregate
    /// dashboards/reports that must label many payments without N+1 store
    /// reads. Facts were validated by the producing register at record time;
    /// the journal itself authenticates nothing — consumers apply the same
    /// evidence-class rules (a RailSettlement/DestinationPosting fact is
    /// internal settlement evidence only, never beneficiary credit).
    /// </summary>
    public static TruthSnapshot Snapshot()
    {
        try
        {
            var journal = PaymentTruthStores.ResolveEvidenceJournal();
            var byPayment = new Dictionary<string, List<SettlementEvidenceFact>>(StringComparer.Ordinal);
            foreach (var fact in journal.ReadAll())
            {
                if (string.IsNullOrWhiteSpace(fact.PaymentId))
                {
                    continue;
                }
                if (!byPayment.TryGetValue(fact.PaymentId, out var list))
                {
                    list = new List<SettlementEvidenceFact>();
                    byPayment[fact.PaymentId] = list;
                }
                list.Add(fact);
            }

            var reports = new Dictionary<string, TruthReport>(StringComparer.Ordinal);
            foreach (var (paymentId, facts) in byPayment)
            {
                var classes = facts.Select(f => f.Class).Distinct().ToArray();
                var projection = new PaymentOutcomeProjection(
                    paymentId,
                    classes.Contains(SettlementEvidenceClass.TransportAck),
                    classes.Contains(SettlementEvidenceClass.RailSettlement),
                    classes.Contains(SettlementEvidenceClass.DestinationPosting),
                    classes.Contains(SettlementEvidenceClass.BeneficiaryCredit),
                    classes.Contains(SettlementEvidenceClass.EndToEndCompletion),
                    (classes.Contains(SettlementEvidenceClass.RailSettlement) ||
                     classes.Contains(SettlementEvidenceClass.DestinationPosting)) &&
                    !classes.Contains(SettlementEvidenceClass.BeneficiaryCredit),
                    classes,
                    Array.Empty<string>());

                reports[paymentId] = new TruthReport(
                    StoreAvailable: true,
                    PaymentId: paymentId,
                    TransportAcknowledged: projection.TransportAcknowledged,
                    RailSettled: projection.RailSettled,
                    DestinationPosted: projection.DestinationPosted,
                    BeneficiaryCredited: projection.BeneficiaryCredited,
                    EndToEndComplete: projection.EndToEndComplete,
                    PartialOutcome: projection.PartialOutcome,
                    CanonicalEvidenceClass: HighestClass(projection),
                    RecordedClasses: classes.Select(c => c.ToString().ToUpperInvariant()).Distinct(StringComparer.Ordinal).OrderBy(c => c, StringComparer.Ordinal).ToArray());
            }

            return new TruthSnapshot(StoreAvailable: true, reports);
        }
        catch (Exception)
        {
            // Fail closed: store unresolved — aggregate surfaces report
            // UNAVAILABLE/UNVERIFIED rather than asserting settlement state.
            return new TruthSnapshot(StoreAvailable: false, new Dictionary<string, TruthReport>(StringComparer.Ordinal));
        }
    }

    /// <summary>Look up the truth report for any of the candidate identities.</summary>
    public static TruthReport? Find(TruthSnapshot snapshot, params string?[] paymentIds)
    {
        ArgumentNullException.ThrowIfNull(snapshot);
        if (!snapshot.StoreAvailable)
        {
            return null;
        }
        foreach (var id in paymentIds)
        {
            if (!string.IsNullOrWhiteSpace(id) &&
                snapshot.ByPaymentId.TryGetValue(id.Trim(), out var report))
            {
                return report;
            }
        }
        return null;
    }

    /// <summary>Journal-wide truth snapshot for aggregate reporting surfaces.</summary>
    public sealed record TruthSnapshot(
        bool StoreAvailable,
        IReadOnlyDictionary<string, TruthReport> ByPaymentId);

    /// <summary>
    /// Annotate a provider/result data dictionary with the canonical truth
    /// projection. Keys are additive — existing internal status fields
    /// (coreStatus, koreStatus, provider_*) are preserved but now sit beside
    /// explicit evidence-class labels.
    /// </summary>
    public static void Annotate(IDictionary<string, object> data, TruthReport report)
    {
        ArgumentNullException.ThrowIfNull(data);
        ArgumentNullException.ThrowIfNull(report);

        data["canonicalEvidenceClass"] = report.CanonicalEvidenceClass;
        data["recordedEvidenceClasses"] = report.RecordedClasses;
        data["transportAckVerified"] = report.TransportAcknowledged;
        data["railSettlementVerified"] = report.RailSettled;
        data["destinationPostingVerified"] = report.DestinationPosted;
        data["beneficiaryCreditVerified"] = report.BeneficiaryCredited;
        data["endToEndVerified"] = report.EndToEndComplete;
        data["partialOutcome"] = report.PartialOutcome;
        data["settlementTruthStoreAvailable"] = report.StoreAvailable;

        if (report.PartialOutcome)
        {
            data["settlementTruthNote"] =
                "Rail-settlement or destination-posting evidence recorded while beneficiary " +
                "credit is outstanding — internal/rail state is NOT end-to-end completion and " +
                "is never beneficiary credit.";
        }
        else if (!report.BeneficiaryCredited && !report.EndToEndComplete)
        {
            data["settlementTruthNote"] =
                "No authenticated beneficiary-credit or end-to-end evidence recorded " +
                $"(canonicalEvidenceClass={report.CanonicalEvidenceClass}). Internal ledger " +
                "status and provider attestations are transport/internal facts only.";
        }
        else
        {
            data["settlementTruthNote"] =
                $"Canonical evidence class {report.CanonicalEvidenceClass} recorded for this payment.";
        }
    }

    /// <summary>Highest recorded evidence class, mapped onto the canonical ladder.</summary>
    public static string HighestClass(PaymentOutcomeProjection projection)
    {
        ArgumentNullException.ThrowIfNull(projection);
        if (projection.EndToEndComplete) return "END_TO_END";
        if (projection.BeneficiaryCredited) return "BENEFICIARY_CREDIT";
        if (projection.DestinationPosted) return "DESTINATION_POSTING";
        if (projection.RailSettled) return "RAIL_SETTLEMENT";
        if (projection.TransportAcknowledged) return "TRANSPORT_ACK";
        return "PENDING_EVIDENCE";
    }

    private static PaymentOutcomeProjection Merge(IReadOnlyList<PaymentOutcomeProjection> projections)
    {
        if (projections.Count == 0)
        {
            return new PaymentOutcomeProjection(
                string.Empty, false, false, false, false, false, false,
                Array.Empty<SettlementEvidenceClass>(), Array.Empty<string>());
        }

        var classes = projections
            .SelectMany(p => p.RecordedClasses)
            .Distinct()
            .ToArray();

        var notes = projections
            .SelectMany(p => p.Notes)
            .Distinct(StringComparer.Ordinal)
            .ToArray();

        return new PaymentOutcomeProjection(
            projections[0].PaymentId,
            projections.Any(p => p.TransportAcknowledged),
            projections.Any(p => p.RailSettled),
            projections.Any(p => p.DestinationPosted),
            projections.Any(p => p.BeneficiaryCredited),
            projections.Any(p => p.EndToEndComplete),
            projections.Any(p => p.PartialOutcome) ||
                ((projections.Any(p => p.RailSettled) || projections.Any(p => p.DestinationPosted)) &&
                 !projections.Any(p => p.BeneficiaryCredited)),
            classes,
            notes);
    }
}
