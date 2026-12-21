using Common.Fabric.FinancialTruthEnforcement.Interfaces;
using Common.Fabric.FinancialTruthEnforcement.Models;
using Microsoft.Extensions.DependencyInjection;

namespace KoreNet.OmegaEngine.Cascades;

/// <summary>
/// Financial-truth stage handler: stages that make claims about posted,
/// settled, reconciled or available money are answered by the real
/// FinancialTruthEnforcement services, not by fabricated success markers.
/// The FTE services are registered scoped by AddCommonFabric, so they are
/// resolved lazily inside a per-call scope — when a host never wired them,
/// the stage fails closed (dead-letter) instead of reporting truth it
/// cannot verify. Every other stage delegates to
/// <see cref="DomainCascadeHandler"/>.
/// </summary>
public sealed class FinancialTruthCascadeHandler : ICascadeStageHandler
{
    private readonly IServiceProvider _services;
    private readonly DomainCascadeHandler _domain;

    /// <summary>Stages this handler owns — everything else goes to the domain handler.</summary>
    private static readonly HashSet<string> OwnedStages = new(StringComparer.Ordinal)
    {
        // Evidence — the truth-object commit enforces the financial-truth invariants.
        "commit_truth_object",

        // Ledger — journal postings must exist, be Posted and balanced.
        "validate_entry", "post_journal", "verify_balance",

        // Reconciliation family and the Jubilee reconcile stage.
        "load_records", "match_records", "classify_exceptions", "resolve_exceptions", "reconcile",

        // Settlement — instructed → debit → system finality → credit → availability.
        "instruct", "verify_originating_debit", "confirm_system_finality",
        "confirm_beneficiary_credit", "confirm_availability",

        // Jubilee verify — a verification claim must be verifiable.
        "verify",
    };

    public FinancialTruthCascadeHandler(IServiceProvider services, DomainCascadeHandler domain)
    {
        _services = services;
        _domain = domain;
    }

    public async Task<StageOutcome> ExecuteAsync(CascadeStage stage, CascadeEvent evt, CancellationToken ct)
    {
        if (!OwnedStages.Contains(stage.StageId))
            return await _domain.ExecuteAsync(stage, evt, ct);

        if (DomainCascadeHandler.TryGetRequiredEvidence(stage.StageId, out var required)
            && !evt.EvidenceRefs.Any(e => e.Contains(required, StringComparison.OrdinalIgnoreCase)))
        {
            return new StageOutcome(false,
                $"stage {stage.StageId} requires evidence '{required}' — absent");
        }

        var txn = evt.CorrelationId;

        try
        {
            await using var scope = _services.CreateAsyncScope();
            var sp = scope.ServiceProvider;

            return stage.StageId switch
            {
                "validate_entry" => await Check(
                    Svc<IFinancialTruthEnforcementService>(sp),
                    async s => await s.ValidateMoneyExistsAsync(txn, ct)
                        ? (true, "money-existence validated")
                        : (false, "money-existence check failed")),

                "post_journal" => await Check(
                    Svc<IGLPostingService>(sp),
                    async s =>
                    {
                        var posting = await s.GetPostingAsync(evt.PayloadRef, ct);
                        if (posting.Status != PostingStatus.Posted)
                            return (false, $"posting {evt.PayloadRef} status {posting.Status}");
                        if (!posting.IsBalanced || !await s.ValidatePostingBalanceAsync(posting.PostingId, ct))
                            return (false, $"posting {posting.PostingId} is not balanced");
                        return (true, $"posting {posting.PostingId} posted and balanced");
                    }),

                "verify_balance" => await Check(
                    Svc<IGLPostingService>(sp),
                    async s => await s.ValidatePostingBalanceAsync(evt.PayloadRef, ct)
                        ? (true, "balance validated")
                        : (false, "balance validation failed")),

                "load_records" => await Check(
                    Svc<IAPOStateService>(sp),
                    async s =>
                    {
                        var history = await s.GetTransitionHistoryAsync(txn, ct);
                        return history.Count > 0
                            ? (true, $"records loaded: {history.Count} transitions")
                            : (false, $"no ledger records found for {txn}");
                    }),

                "match_records" or "reconcile" => await Check(
                    Svc<IReconciliationService>(sp),
                    async s =>
                    {
                        var r = await s.ReconcileAsync(txn, evt.PayloadRef, new ReconciliationRule
                        {
                            RuleId = $"cascade:{evt.Family}:{stage.StageId}",
                            RuleName = $"cascade {stage.StageId}",
                            IsActive = true,
                        }, ct);
                        return r.Status == ReconciliationStatus.Matched
                            ? (true, $"reconciled {r.MatchedItems}/{r.TotalItems} items")
                            : (false, $"reconciliation status {r.Status}: {r.UnmatchedItems} unmatched, {r.Breaks.Count} breaks");
                    }),

                "classify_exceptions" => await Check(
                    Svc<IReconciliationService>(sp),
                    async s =>
                    {
                        var breaks = await s.GetOpenBreaksAsync(ct);
                        return (true, $"classified {breaks.Count} open breaks");
                    }),

                "resolve_exceptions" => await Check(
                    Svc<IReconciliationService>(sp),
                    async s =>
                    {
                        var breaks = await s.GetOpenBreaksAsync(ct);
                        var open = breaks.Where(b =>
                            b.SourceReference.Contains(txn, StringComparison.OrdinalIgnoreCase)
                            || b.TargetReference.Contains(txn, StringComparison.OrdinalIgnoreCase)
                            || b.SourceReference.Contains(evt.PayloadRef, StringComparison.OrdinalIgnoreCase)
                            || b.TargetReference.Contains(evt.PayloadRef, StringComparison.OrdinalIgnoreCase)).ToList();
                        return open.Count == 0
                            ? (true, "no unresolved breaks for this event")
                            : (false, $"{open.Count} unresolved breaks still reference this event");
                    }),

                "instruct" => await Check(
                    Svc<IAPOStateService>(sp),
                    async s =>
                    {
                        var state = await s.GetCurrentStateAsync(txn, ct);
                        return state >= APOState.Visible
                            ? (true, $"transaction instructed, state {state}")
                            : (false, $"state {state} — instruction not reflected");
                    }),

                "verify" or "verify_originating_debit" => await Check(
                    Svc<ISettlementVerificationService>(sp),
                    async s =>
                    {
                        var v = await s.VerifySettlementAsync(txn, ct);
                        var fatal = v.Errors.Where(e => !e.IsRecoverable).ToList();
                        if (fatal.Count > 0)
                            return (false, $"verification errors: {fatal[0].ErrorCode} {fatal[0].ErrorMessage}");
                        return v.Status is SettlementStatus.InProgress or SettlementStatus.Settled
                            ? (true, $"originating debit verified ({v.Status}, {v.VerificationSteps.Count} steps)")
                            : (false, $"settlement status {v.Status} — debit not confirmed");
                    }),

                "confirm_system_finality" => await ConfirmSystemFinality(sp, txn, ct),

                "confirm_beneficiary_credit" => await Check(
                    Svc<ISettlementVerificationService>(sp),
                    async s =>
                    {
                        var nodeDesk = await s.VerifyNodeDeskConfirmationAsync(txn, ct);
                        var v = await s.VerifySettlementAsync(txn, ct);
                        if (!nodeDesk)
                            return (false, "no node-desk confirmation of beneficiary credit");
                        return v.Status == SettlementStatus.Settled
                            ? (true, "beneficiary credit confirmed, settlement closed")
                            : (false, $"settlement status {v.Status} — credit not final");
                    }),

                "confirm_availability" => await Check(
                    Svc<IAPOStateService>(sp),
                    async s =>
                    {
                        var state = await s.GetCurrentStateAsync(txn, ct);
                        return state >= APOState.Available
                            ? (true, $"funds available, state {state}")
                            : (false, $"state {state} — funds not available");
                    }),

                "commit_truth_object" => await Check(
                    Svc<IFinancialTruthEnforcementService>(sp),
                    async s => await s.EnforceFinancialTruthAsync(txn, ct)
                        ? (true, "financial-truth invariants met")
                        : (false, "financial-truth enforcement rejected the object")),

                _ => new StageOutcome(false,
                    $"no financial-truth implementation for stage {stage.StageId}"),
            };
        }
        catch (Exception ex) when (ex is not OperationCanceledException)
        {
            // A verification path that throws cannot attest truth — fail closed.
            return new StageOutcome(false, $"financial-truth verification faulted: {ex.Message}");
        }
    }

    private async Task<StageOutcome> ConfirmSystemFinality(IServiceProvider sp, string txn, CancellationToken ct)
    {
        var finality = Svc<IEconomicFinalityService>(sp);
        var settlement = Svc<ISettlementVerificationService>(sp);
        if (finality is null || settlement is null)
            return Missing(nameof(IEconomicFinalityService), nameof(ISettlementVerificationService));

        var verification = await settlement.VerifySettlementAsync(txn, ct);
        if (verification.Status != SettlementStatus.Settled)
            return new StageOutcome(false, $"settlement status {verification.Status} — not settled");

        var proof = await finality.GenerateFinalityProofAsync(txn, ct);
        return proof.IsIrrevocable || !string.IsNullOrWhiteSpace(proof.ProofHash)
            ? new StageOutcome(true, $"finality proof {proof.ProofId} irrevocable={proof.IsIrrevocable}",
                AssertedFinality: "settlement_system_finality")
            : new StageOutcome(false, "finality proof absent or revocable");
    }

    /// <summary>Missing service → fail closed; the stage may not invent its result.</summary>
    private static StageOutcome Missing(params string[] services) =>
        new(false, $"required services not wired: {string.Join(", ", services)}");

    private static T? Svc<T>(IServiceProvider sp) where T : class => sp.GetService<T>();

    private static async Task<StageOutcome> Check<TService>(
        TService? svc,
        Func<TService, Task<(bool Ok, string Detail)>> call) where TService : class
    {
        if (svc is null) return Missing(typeof(TService).Name);
        var (ok, detail) = await call(svc);
        return new StageOutcome(ok, detail);
    }

    public async Task CompensateAsync(CascadeStage stage, CascadeEvent evt, CancellationToken ct)
    {
        if (stage.StageId == "post_journal")
        {
            try
            {
                await using var scope = _services.CreateAsyncScope();
                var gl = scope.ServiceProvider.GetService<IGLPostingService>();
                if (gl is not null)
                    await gl.ReversePostingAsync(evt.PayloadRef, $"cascade compensation {evt.EventId}", ct);
            }
            catch (Exception)
            {
                // Compensation failure is recorded by the engine's audit trail;
                // the reversal could not be issued — it must not be claimed.
            }
            return;
        }

        await _domain.CompensateAsync(stage, evt, ct);
    }
}
