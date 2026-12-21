using Common.Fabric.Messaging;
using Microsoft.Extensions.Logging;

namespace Common.Fabric.Finality.NostroFfc;

public enum InstructionQueryOutcome { Unavailable, InFlight, RejectedOrReturned }

public sealed record InstructionStatusQueryResult(InstructionQueryOutcome Outcome, string Source, string? Detail);

/// <summary>Read-only query of an existing instruction by its immutable reference.</summary>
public interface IPaymentInstructionStatusQuery
{
    Task<InstructionStatusQueryResult> QueryAsync(FinalityTraceKey trace, CancellationToken ct = default);
}

/// <summary>PCF-backed query. Only a PCF-refuted (rejected/returned) instruction is reported terminal.</summary>
public sealed class PcfInstructionStatusQuery(IPaymentFinalityVectorClient pcf) : IPaymentInstructionStatusQuery
{
    public async Task<InstructionStatusQueryResult> QueryAsync(FinalityTraceKey trace, CancellationToken ct = default)
    {
        var lookup = await pcf.GetAsync(trace.Uetr ?? trace.PaymentId, ct);
        if (lookup.Vector is null)
            return new(InstructionQueryOutcome.Unavailable, "pcf", lookup.Unavailable);
        return lookup.Vector is { FinalityState: "REFUTED", ConvergenceState: "DIVERGED" }
            ? new(InstructionQueryOutcome.RejectedOrReturned, "pcf", lookup.Vector.VectorId)
            : new(InstructionQueryOutcome.InFlight, "pcf", lookup.Vector.FinalityState);
    }
}

public sealed record RetryDecision(bool RetryConsiderable, string Reason, InstructionStatusQueryResult Query);

/// <summary>
/// Query-before-retry (§5). The existing instruction is always queried first. A new
/// instruction may only be <em>considered</em> (never issued here) when the existing one is
/// authoritatively rejected/returned and no booking exists. Missing beneficiary evidence is
/// never a retry trigger; an unavailable query denies.
/// </summary>
public sealed class QueryBeforeRetryGuard(IPaymentInstructionStatusQuery query, ILogger<QueryBeforeRetryGuard> logger)
{
    public async Task<RetryDecision> EvaluateAsync(LedgerFinalityDecision decision, CancellationToken ct = default)
    {
        InstructionStatusQueryResult result;
        try
        {
            result = await query.QueryAsync(decision.Trace, ct);
        }
        catch (Exception ex) when (ex is not OperationCanceledException)
        {
            result = new(InstructionQueryOutcome.Unavailable, "query", ex.Message);
        }

        RetryDecision Deny(string reason)
        {
            logger.LogWarning("Retry refused for {PaymentId}: {Reason}", decision.Trace.PaymentId, reason);
            return new(false, reason, result);
        }

        if (result.Outcome == InstructionQueryOutcome.Unavailable)
            return Deny("existing instruction could not be queried; retry is a duplicate-payment risk");
        if (result.Outcome == InstructionQueryOutcome.InFlight)
            return Deny("existing instruction is still in flight; query/repair it instead of retrying");
        if (decision.Status is >= OperatorFinalityStatus.NostroFundedFfcPending
            || decision.EvidenceReferences.Any(r => r.StartsWith("booking-", StringComparison.Ordinal)))
            return Deny("a booking exists for this payment; a rejection after booking is a Ledger Truth conflict, not a retry trigger");
        if (decision.Status != OperatorFinalityStatus.RejectedOrReturned)
            return Deny("no authenticated institutional rejection/return is recorded in the evidence chain");
        return new(true, "existing instruction authoritatively rejected/returned; a new instruction may be considered under the normal approval gate", result);
    }
}

public interface ISentinelFinalityCaseSink
{
    Task<bool> OpenAsync(SentinelFinalityCase finalityCase, CancellationToken ct = default);
}

/// <summary>ULL: records the reconciled outcome and its evidence references (no balance movement).</summary>
public interface IUllFinalityOutcomeWriter
{
    Task<bool> RecordAsync(LedgerFinalityDecision decision, CancellationToken ct = default);
}

public sealed class MessageBusSentinelFinalityCaseSink(IMessageBus bus) : ISentinelFinalityCaseSink
{
    public const string Topic = "sentinel-finality-cases";
    public Task<bool> OpenAsync(SentinelFinalityCase finalityCase, CancellationToken ct = default) =>
        bus.TryPublishAsync(Topic, finalityCase, finalityCase.CaseKey);
}

public sealed class MessageBusUllFinalityOutcomeWriter(IMessageBus bus) : IUllFinalityOutcomeWriter
{
    public const string Topic = "ull-finality-outcomes";
    public Task<bool> RecordAsync(LedgerFinalityDecision decision, CancellationToken ct = default) =>
        bus.TryPublishAsync(Topic, new
        {
            schema = "ull-finality-outcome.v1",
            decision.Trace.PaymentId,
            decision.Trace.CorrelationId,
            decision.Trace.Uetr,
            status = decision.Status.ToString(),
            decision.OperatorLabel,
            decision = decision.Decision.ToString(),
            decision.EvidenceReferences,
            decision.Missing,
            decision.Contradictions,
            decision.RuleId,
            decision.RuleVersion,
            decision.Decider,
            decision.DecidedAtUtc,
            decision.DecisionHash,
        }, decision.DecisionHash);
}

public sealed record LedgerFinalityPublication(
    LedgerFinalityDecision Decision, SentinelFinalityCase? SentinelCase, bool SentinelCaseOpened, bool UllRecorded);

/// <summary>Evaluates, opens a Sentinel case when evidence is missing or conflicting, and records the outcome in ULL.</summary>
public sealed class LedgerFinalityMesh(
    ISentinelFinalityCaseSink sentinel,
    IUllFinalityOutcomeWriter ull,
    ILogger<LedgerFinalityMesh> logger,
    TimeProvider? clock = null)
{
    public const string QueryBeforeRetryAction = "QUERY_EXISTING_INSTRUCTION_BY_IMMUTABLE_REFERENCE_BEFORE_ANY_RETRY";
    private readonly TimeProvider _clock = clock ?? TimeProvider.System;

    public async Task<LedgerFinalityPublication> DecideAndRecordAsync(
        NostroFfcEvidenceBundle bundle, FinalityRouteRules rules, CancellationToken ct = default)
    {
        var now = _clock.GetUtcNow();
        var decision = LedgerFinalityRules.Evaluate(bundle, rules, now);

        SentinelFinalityCase? sentinelCase = null;
        var opened = false;
        if (decision.SentinelCaseReason is not null)
        {
            sentinelCase = new SentinelFinalityCase(
                $"{decision.Trace.PaymentId}:{decision.SentinelCaseReason}",
                decision.Trace, decision.SentinelCaseReason, decision.OperatorLabel,
                decision.Missing, decision.Contradictions, decision.EvidenceReferences,
                QueryBeforeRetryAction, now);
            opened = await SafeAsync(() => sentinel.OpenAsync(sentinelCase, ct), "Sentinel case", decision);
        }

        var recorded = await SafeAsync(() => ull.RecordAsync(decision, ct), "ULL outcome", decision);
        return new LedgerFinalityPublication(decision, sentinelCase, opened, recorded);
    }

    private async Task<bool> SafeAsync(Func<Task<bool>> op, string what, LedgerFinalityDecision d)
    {
        try
        {
            if (await op()) return true;
            logger.LogError("FAIL-CLOSED {What} for {PaymentId} was not accepted by the broker", what, d.Trace.PaymentId);
        }
        catch (Exception ex) when (ex is not OperationCanceledException)
        {
            logger.LogError(ex, "FAIL-CLOSED {What} for {PaymentId} could not be published", what, d.Trace.PaymentId);
        }
        return false;
    }
}
