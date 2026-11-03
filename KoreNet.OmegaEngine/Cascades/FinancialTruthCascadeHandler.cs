using Common.Fabric.FinancialTruthEnforcement.Interfaces;
using Microsoft.Extensions.DependencyInjection;
using KoreNet.OmegaEngine.TruthMesh;
using FteReconStatus = Common.Fabric.FinancialTruthEnforcement.Models.ReconciliationStatus;
using FteSettlementStatus = Common.Fabric.FinancialTruthEnforcement.Models.SettlementStatus;
using FteApoState = Common.Fabric.FinancialTruthEnforcement.Models.APOState;

namespace KoreNet.OmegaEngine.Cascades;

/// <summary>
/// Wires the Evidence, Ledger, Reconciliation and Settlement cascade families
/// to real FinancialTruthEnforcement services. Every stage verifies state —
/// none create it: posting money is an owner-gated action, not a cascade
/// side effect. Anything the services cannot support fails closed (dead
/// letter), never fabricates a success marker.
/// </summary>
public sealed class FinancialTruthCascadeHandler : ICascadeStageHandler
{
    private readonly DomainCascadeHandler _fallback;
    private readonly IServiceProvider _sp;
    private readonly TruthGraph? _graph;

    /// <param name="fallback">Handler for stages this one does not own (fail-closed).</param>
    /// <param name="sp">
    /// Resolves the scoped FinancialTruthEnforcement services per call — they
    /// are registered scoped by AddCommonFabric and must never be captured by
    /// this singleton.
    /// </param>
    public FinancialTruthCascadeHandler(DomainCascadeHandler fallback, IServiceProvider sp, TruthGraph? graph = null)
    {
        _fallback = fallback;
        _sp = sp;
        _graph = graph;
    }

    private T? Svc<T>() where T : class => _sp.GetService<T>();

    public async Task<StageOutcome> ExecuteAsync(CascadeStage stage, CascadeEvent evt, CancellationToken ct)
    {
        // Evidence gate first — a stage may not succeed on service truth alone
        // when the event does not carry the required external evidence ref.
        if (DomainCascadeHandler.TryGetRequiredEvidence(stage.StageId, out var required)
            && !evt.EvidenceRefs.Any(e => e.Contains(required, StringComparison.OrdinalIgnoreCase)))
        {
            return new StageOutcome(false, $"stage {stage.StageId} requires evidence '{required}' — absent");
        }

        var txn = evt.CorrelationId;
        return (evt.Family, stage.StageId) switch
        {
            (CascadeFamily.Evidence, "commit_truth_object") => CommitTruthObject(evt),
            (CascadeFamily.Ledger, "validate_entry") => await VerifyAsync(Svc<IFinancialTruthEnforcementService>(), "truth-enforcement",
                t => t.ValidateMoneyExistsAsync(txn, ct)),
            (CascadeFamily.Ledger, "post_journal") => await VerifyPostingAsync(evt, ct),
            (CascadeFamily.Ledger, "verify_balance") => await VerifyAsync(Svc<IGLPostingService>(), "gl-posting",
                g => g.ValidatePostingBalanceAsync(evt.PayloadRef, ct)),
            (CascadeFamily.Ledger, "commit_ledger_root") => await VerifyAsync(Svc<IEconomicFinalityService>(), "chain-anchor",
                f => f.AnchorToBlockchainAsync(txn, ct)),
            (CascadeFamily.Reconciliation, "load_records") => await LoadBreaksAsync(ct),
            (CascadeFamily.Reconciliation, "match_records") => await MatchAsync(ct),
            (CascadeFamily.Reconciliation, "classify_exceptions") => await LoadBreaksAsync(ct),
            (CascadeFamily.Reconciliation, "resolve_exceptions") => await ResolveGateAsync(ct),
            (CascadeFamily.Settlement, "instruct") => await InstructAsync(txn, ct),
            (CascadeFamily.Settlement, "verify_originating_debit") => await OriginatingDebitAsync(txn, ct),
            (CascadeFamily.Settlement, "confirm_system_finality") => await SystemFinalityAsync(txn, ct),
            (CascadeFamily.Settlement, "confirm_beneficiary_credit") => await VerifyAsync(Svc<ISettlementVerificationService>(), "node-desk",
                s => s.VerifyNodeDeskConfirmationAsync(txn, ct), "beneficiary_credit_confirmed"),
            (CascadeFamily.Settlement, "confirm_availability") => await AvailabilityAsync(txn, ct),
            _ => await _fallback.ExecuteAsync(stage, evt, ct),
        };
    }

    public Task CompensateAsync(CascadeStage stage, CascadeEvent evt, CancellationToken ct) =>
        _fallback.CompensateAsync(stage, evt, ct);

    private static async Task<StageOutcome> VerifyAsync<T>(
        T? service, string name, Func<T, Task<bool>> check, string? assertFinality = null) where T : class =>
        service is null
            ? new StageOutcome(false, $"dependency {name} not configured — fail closed")
            : await check(service)
                ? new StageOutcome(true, $"{name} verified", assertFinality)
                : new StageOutcome(false, $"{name} verification failed");

    private async Task<StageOutcome> VerifyPostingAsync(CascadeEvent evt, CancellationToken ct)
    {
        if (Svc<IGLPostingService>() is null)
            return new StageOutcome(false, "dependency gl-posting not configured — fail closed");
        var posting = await Svc<IGLPostingService>().GetPostingAsync(evt.PayloadRef, ct);
        if (posting.Status != global::Common.Fabric.FinancialTruthEnforcement.Models.PostingStatus.Posted)
            return new StageOutcome(false, $"posting {evt.PayloadRef} status {posting.Status}");
        if (!string.IsNullOrEmpty(posting.TransactionId)
            && !string.Equals(posting.TransactionId, evt.CorrelationId, StringComparison.Ordinal))
            return new StageOutcome(false, $"posting {evt.PayloadRef} belongs to transaction {posting.TransactionId}, not {evt.CorrelationId}");
        return new StageOutcome(true, $"posting {posting.PostingId} posted, balanced={posting.IsBalanced}");
    }

    private async Task<StageOutcome> LoadBreaksAsync(CancellationToken ct)
    {
        if (Svc<IReconciliationService>() is null)
            return new StageOutcome(false, "dependency reconciliation not configured — fail closed");
        var breaks = await Svc<IReconciliationService>().GetOpenBreaksAsync(ct);
        return new StageOutcome(true, $"{breaks.Count} open reconciliation breaks");
    }

    private async Task<StageOutcome> MatchAsync(CancellationToken ct)
    {
        if (Svc<IReconciliationService>() is null)
            return new StageOutcome(false, "dependency reconciliation not configured — fail closed");
        var result = await Svc<IReconciliationService>().RunFullReconciliationAsync(ct);
        var ok = result.Status is FteReconStatus.Matched or FteReconStatus.Resolved;
        return new StageOutcome(ok,
            $"reconciliation {result.Status}: {result.MatchedItems}/{result.TotalItems} matched, {result.Breaks.Count} breaks");
    }

    private async Task<StageOutcome> ResolveGateAsync(CancellationToken ct)
    {
        if (Svc<IReconciliationService>() is null)
            return new StageOutcome(false, "dependency reconciliation not configured — fail closed");
        var breaks = await Svc<IReconciliationService>().GetOpenBreaksAsync(ct);
        return breaks.Count == 0
            ? new StageOutcome(true, "no open reconciliation breaks")
            : new StageOutcome(false, $"{breaks.Count} open breaks — resolution is a human action, not auto-closed");
    }

    private async Task<StageOutcome> InstructAsync(string txn, CancellationToken ct)
    {
        if (Svc<IAPOStateService>() is null)
            return new StageOutcome(false, "dependency apo-state not configured — fail closed");
        var state = await Svc<IAPOStateService>().GetCurrentStateAsync(txn, ct);
        return state > FteApoState.Invisible
            ? new StageOutcome(true, $"apo state {state}")
            : new StageOutcome(false, $"apo state {state} — transaction never instructed");
    }

    private async Task<StageOutcome> OriginatingDebitAsync(string txn, CancellationToken ct)
    {
        if (Svc<ISettlementVerificationService>() is null)
            return new StageOutcome(false, "dependency settlement-verification not configured — fail closed");
        var v = await Svc<ISettlementVerificationService>().VerifySettlementAsync(txn, ct);
        var ok = v.PASARailCrossed || v.Status == FteSettlementStatus.Settled;
        return ok
            ? new StageOutcome(true, $"originating debit verified ({v.Status})", "originating_debit_confirmed")
            : new StageOutcome(false, $"originating debit unverified ({v.Status})");
    }

    private async Task<StageOutcome> SystemFinalityAsync(string txn, CancellationToken ct)
    {
        if (Svc<IEconomicFinalityService>() is null)
            return new StageOutcome(false, "dependency economic-finality not configured — fail closed");
        var proof = await Svc<IEconomicFinalityService>().GenerateFinalityProofAsync(txn, ct);
        return proof.IsIrrevocable
            ? new StageOutcome(true, $"finality proof {proof.ProofId} irrevocable", "settlement_system_finality")
            : new StageOutcome(false, "finality proof not irrevocable");
    }

    private async Task<StageOutcome> AvailabilityAsync(string txn, CancellationToken ct)
    {
        if (Svc<IAPOStateService>() is null)
            return new StageOutcome(false, "dependency apo-state not configured — fail closed");
        var state = await Svc<IAPOStateService>().GetCurrentStateAsync(txn, ct);
        return state is FteApoState.Available or FteApoState.Spendable
            ? new StageOutcome(true, $"funds availability attested ({state})", "funds_availability_attested")
            : new StageOutcome(false, $"funds not available ({state})");
    }

    private StageOutcome CommitTruthObject(CascadeEvent evt)
    {
        if (_graph is null)
            return new StageOutcome(false, "dependency truth-graph not configured — fail closed");

        var obj = new TruthObject(
            Version: 1, EventId: evt.EventId, TransactionId: evt.CorrelationId,
            InstitutionId: "", AccountRef: "", LedgerRef: "",
            Asset: "", Currency: "", Amount: 0m,
            Jurisdiction: "", SourceAuthority: evt.PayloadRef,
            EvidenceRefs: evt.EvidenceRefs, Provenance: [], IdentityRefs: [],
            ValidFrom: evt.OccurredAt, RecordedAt: DateTimeOffset.UtcNow,
            Reconciliation: ReconciliationStatus.Unreconciled,
            Finality: FinalityStatus.None, LiquidityClassification: "",
            DependencyRefs: [], CascadeRefs: [$"cascade:{evt.Family}"], SealRefs: [], GenesisAnchorRefs: []);

        var committed = evt.EvidenceRefs.Count > 0
            ? obj.Promote(TruthClass.Observed, evt.EvidenceRefs[0])
            : obj;
        _graph.Add(committed);
        return new StageOutcome(true, $"truth object {TruthObjectCommitment.Of(committed)[..16]} committed ({committed.Classification})");
    }
}
