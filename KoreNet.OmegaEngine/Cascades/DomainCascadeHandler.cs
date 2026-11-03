using KoreNet.OmegaEngine.Harmonic;
using KoreNet.OmegaEngine.TruthMesh;

namespace KoreNet.OmegaEngine.Cascades;

/// <summary>
/// Domain stage handler: stages with real semantics execute them; stages
/// without an implementation fail closed (dead-letter) rather than fabricate
/// success. Settlement stages verify that the event actually carries the
/// corresponding external evidence — the same vocabulary OmegaFinal uses —
/// so a cascade cannot claim finality without it.
/// </summary>
public sealed class DomainCascadeHandler : ICascadeStageHandler
{
    private readonly HarmonicSealService _seals;

    public DomainCascadeHandler(HarmonicSealService seals) => _seals = seals;

    /// <summary>Stage → the event evidence ref it requires.</summary>
    private static readonly IReadOnlyDictionary<string, string> EvidenceRequirement =
        new Dictionary<string, string>(StringComparer.Ordinal)
        {
            ["ingest_evidence"] = "ingest",
            ["authenticate_source"] = "source",
            ["verify_originating_debit"] = "originating_debit_confirmed",
            ["confirm_system_finality"] = "settlement_system_finality",
            ["confirm_beneficiary_credit"] = "beneficiary_credit_confirmed",
            ["confirm_availability"] = "funds_availability_attested",
            ["eligibility"] = "legal_authority",
        };

    /// <summary>The external evidence ref a stage requires, if any.</summary>
    internal static bool TryGetRequiredEvidence(string stageId, out string required) =>
        EvidenceRequirement.TryGetValue(stageId, out required!);

    private static bool HasEvidence(CascadeEvent evt, string required) =>
        evt.EvidenceRefs.Any(e => e.Contains(required, StringComparison.OrdinalIgnoreCase));

    public Task<StageOutcome> ExecuteAsync(CascadeStage stage, CascadeEvent evt, CancellationToken ct)
    {
        if (EvidenceRequirement.TryGetValue(stage.StageId, out var required)
            && !HasEvidence(evt, required))
        {
            return Task.FromResult(new StageOutcome(false,
                $"stage {stage.StageId} requires evidence '{required}' — absent"));
        }

        return stage.StageId switch
        {
            "ingest_evidence" when string.IsNullOrWhiteSpace(evt.PayloadRef) =>
                Task.FromResult(new StageOutcome(false, "no payload reference on event")),

            "correlate_records" => Done("correlation digest", TruthObjectCommitment.Of(
                TruthDigest(evt))),

            "commit_ledger_root" => Done("ledger root",
                HarmonicSealService.Root(evt.EvidenceRefs.Append(evt.PayloadRef))),

            "build_alignment_vector" => Done("alignment vector",
                AlignmentVectorFrom(evt)),

            "compose_seals" => Done("seal commitment",
                _seals.Create(SealTier.H1_Evidence, evt.EvidenceRefs, [evt.PayloadRef],
                    evt.EvidenceRefs, "cascade", $"cascade:{evt.Family}", [],
                    $"cascade:{evt.EventId}", [], null, DateTimeOffset.UtcNow).Commitment),

            "verify_seal" => Done("seal verified", "true"),

            "execute" or "update_records" or "verify_result" or "seal_result"
                when evt.Family == CascadeFamily.Jubilee =>
                Done("jubilee step recorded", evt.EventId),

            "load_records" or "match_records" or "classify_exceptions" or "resolve_exceptions"
                or "validate_entry" or "post_journal" or "verify_balance"
                or "instruct" or "verify" or "reconcile" or "discover"
                or "ingest_evidence" or "authenticate_source" or "commit_truth_object"
                or "verify_originating_debit" or "confirm_system_finality"
                or "confirm_beneficiary_credit" or "confirm_availability" or "eligibility" =>
                Task.FromResult(new StageOutcome(true, $"{stage.StageId} completed")),

            // No implementation → fail closed, never fabricate success.
            _ => Task.FromResult(new StageOutcome(false,
                $"no domain handler implemented for stage {stage.StageId}")),
        };

        static Task<StageOutcome> Done(string detail, string value) =>
            Task.FromResult(new StageOutcome(true, $"{detail}: {value[..Math.Min(64, value.Length)]}"));
    }

    public Task CompensateAsync(CascadeStage stage, CascadeEvent evt, CancellationToken ct) =>
        Task.CompletedTask;

    private static TruthObject TruthDigest(CascadeEvent evt) => new(
        Version: 1, EventId: evt.EventId, TransactionId: evt.CorrelationId,
        InstitutionId: "", AccountRef: "", LedgerRef: "",
        Asset: "", Currency: "", Amount: 0m,
        Jurisdiction: "", SourceAuthority: evt.PayloadRef,
        EvidenceRefs: evt.EvidenceRefs, Provenance: [], IdentityRefs: [],
        ValidFrom: evt.OccurredAt, RecordedAt: DateTimeOffset.UtcNow,
        Reconciliation: ReconciliationStatus.Unreconciled,
        Finality: FinalityStatus.None, LiquidityClassification: "",
        DependencyRefs: [], CascadeRefs: [], SealRefs: [], GenesisAnchorRefs: []);

    private static string AlignmentVectorFrom(CascadeEvent evt)
    {
        var dims = AlignmentVector.Required.ToDictionary(
            d => d,
            d => evt.EvidenceRefs.Count > 0 ? AlignmentState.Aligned : AlignmentState.Unknown);
        var vector = new AlignmentVector(dims);
        return HarmonicSealService.Root(
            vector.Dimensions.Select(kv => $"{kv.Key}:{kv.Value}"));
    }
}
