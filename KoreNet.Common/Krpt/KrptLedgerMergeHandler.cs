using System.Text.Json;

namespace KoreNet.Common.Krpt;

public sealed record KrptLedgerMergeAudit(
    string EventType, string CorrelationId, string? CausationId, string TriggerId,
    string OrganizationId, string MergeReference, string SourceSystem,
    DateTimeOffset TimestampUtc, string Status);

public interface IKrptLedgerMergeAuditSink
{
    Task PublishAsync(KrptLedgerMergeAudit audit, CancellationToken ct);
}

/// <summary>
/// Guards LEDGER_MERGE observations against presenting a reported merge as an applied one.
///
/// A handler here cannot merge anything: KoreNet.Common is a leaf project with no ledger
/// access. So the rule enforced is naming and non-assertion. A payload that says a merge
/// completed, that balances reconciled, or that conflicts were resolved is refused, because
/// nothing in this process observed any of that.
/// </summary>
public static class KrptLedgerMergeEvidence
{
    /// <summary>Field names that assert the merge actually happened. Refused in a payload.</summary>
    private static readonly string[] MergeClaimingNames =
    [
        "merged", "mergecompleted", "merge_completed", "mergeapplied", "merge_applied",
        "ledgerupdated", "ledger_updated", "ledgermutated", "ledger_mutated",
        "reconciled", "balancesreconciled", "balances_reconciled", "balancesmatch", "balances_match",
        "conflictsresolved", "conflicts_resolved", "sourcerecordsdeleted", "source_records_deleted",
    ];

    /// <summary>
    /// Fail-closed: throws when a payload names a field asserting a merge outcome this handler
    /// has not observed. Recording that a merge was reported is the only claim available here.
    /// </summary>
    public static void AssertMakesNoMergeClaim(string? payload, string triggerId)
    {
        if (string.IsNullOrEmpty(payload))
        {
            return;
        }

        foreach (var name in MergeClaimingNames)
        {
            if (payload.Contains($"\"{name}\"", StringComparison.OrdinalIgnoreCase))
            {
                throw new InvalidOperationException(
                    $"Refusing to emit a ledger merge observation for '{triggerId}': the payload names " +
                    $"'{name}', which asserts a merge outcome this handler has not performed or verified. " +
                    "Publish 'mergeReference' with ledgerMutatedByHandler=false instead.");
            }
        }
    }
}

/// <summary>
/// Shared behaviour for the LEDGER_MERGE domain. Abstract so it declares no canonical identity;
/// each trigger gets a concrete handler below, which is what keeps every identity visible to the
/// compiled-handler inventory.
///
/// These RECORD that a ledger merge step was reported by something else. No handler merges,
/// resolves a conflict, reconciles a balance or mutates a ledger - so none may assert that any
/// of that occurred. Every accepted result carries ledgerMutatedByHandler=false, and
/// <see cref="KrptLedgerMergeEvidence.AssertMakesNoMergeClaim"/> refuses a payload that uses
/// merge-claiming field names. The catalog's "no destructive merge" invariant is a property of
/// the system that performs the merge; this handler can neither enforce nor attest to it.
/// </summary>
public abstract class KrptLedgerMergeHandlerBase(
    KrptTriggerRegistry registry, IKrptLedgerMergeAuditSink auditSink) : IKrptTriggerHandler
{
    public const string Domain = "LEDGER_MERGE";

    private const string IdPrefix = "KRPT.LEDGER.MERGE.";

    public abstract string TriggerId { get; }

    public async Task<KrptDispatchResult> HandleAsync(KrptEnvelope envelope, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(envelope);
        ct.ThrowIfCancellationRequested();
        var triggerId = TriggerId;

        if (!registry.TryGet(triggerId, out var spec) || spec.Domain != Domain)
            return KrptDispatchResult.Refuse(triggerId, string.Empty, KrptRefusalReason.UnknownTrigger,
                "NOT_A_LEDGER_MERGE_TRIGGER");
        if (envelope.TriggerId != triggerId)
            return KrptDispatchResult.Refuse(triggerId, string.Empty, KrptRefusalReason.EvidenceMismatch,
                "TRIGGER_MISMATCH");
        if (!MatchesSpec(envelope, spec))
            return KrptDispatchResult.Refuse(triggerId, envelope.CorrelationId, KrptRefusalReason.EvidenceMismatch,
                "INVALID_METADATA");
        // Validate only. A merge step declared CONTROLLED_EXECUTION or RECONCILE in the catalog is
        // still only recorded here; no KRPT handler in this repository actuates.
        if (envelope.ExecutionMode != KrptExecutionMode.Validate)
            return KrptDispatchResult.Refuse(triggerId, envelope.CorrelationId,
                envelope.ExecutionMode == KrptExecutionMode.Observe
                    ? KrptRefusalReason.ObserveMode
                    : KrptRefusalReason.NotAuthorized,
                "UNSUPPORTED_MODE");

        var mergeReference = envelope.EntityId;
        var status =
            string.IsNullOrEmpty(mergeReference) ? "MERGE_REFERENCE_MISSING"
            : string.IsNullOrEmpty(envelope.OrganizationId) ? "TENANT_MISSING"
            // An unsourced merge claim is indistinguishable from one this process invented, and
            // provenance is the whole point of a non-destructive merge record.
            : string.IsNullOrEmpty(envelope.SourceSystem) ? "SOURCE_SYSTEM_MISSING"
            : "MERGE_OBSERVATION_RECORDED";
        var accepted = status == "MERGE_OBSERVATION_RECORDED";

        await PublishAsync(envelope, accepted, status, mergeReference, ct);

        if (!accepted)
            return KrptDispatchResult.Refuse(triggerId, envelope.CorrelationId,
                KrptRefusalReason.EvidenceMismatch, status);

        var detail = JsonSerializer.Serialize(new
        {
            status,
            domain = Domain,
            mergeReference,
            reportedStep = triggerId.AsSpan(IdPrefix.Length).ToString(),
            sourceSystem = envelope.SourceSystem,
            declaredMode = spec.Mode.ToString(),
            mergeAppliedByHandler = false,
            ledgerMutatedByHandler = false,
            conflictsResolvedByHandler = false,
            balancesVerifiedByHandler = false,
            financialStateChanged = false,
            externalAuthorityVerified = false,
        });
        KrptLedgerMergeEvidence.AssertMakesNoMergeClaim(detail, triggerId);
        return KrptDispatchResult.Ran(triggerId, envelope.CorrelationId) with { Detail = detail };
    }

    private async Task PublishAsync(KrptEnvelope envelope, bool accepted, string status,
        string? mergeReference, CancellationToken ct)
    {
        var audit = new KrptLedgerMergeAudit(
            EventName(accepted ? "completed" : "refused"), envelope.CorrelationId, envelope.CausationId,
            TriggerId, envelope.OrganizationId ?? string.Empty, mergeReference ?? string.Empty,
            envelope.SourceSystem ?? string.Empty, DateTimeOffset.UtcNow, status);
        KrptLedgerMergeEvidence.AssertMakesNoMergeClaim(JsonSerializer.Serialize(audit), TriggerId);

        using var deadline = CancellationTokenSource.CreateLinkedTokenSource(ct);
        deadline.CancelAfter(KrptAuditDelivery.Bound);
        try
        {
            await auditSink.PublishAsync(audit, deadline.Token).WaitAsync(deadline.Token);
            deadline.Token.ThrowIfCancellationRequested();
        }
        catch (OperationCanceledException) when (ct.IsCancellationRequested)
        {
            throw new OperationCanceledException("Ledger merge observation cancelled.", ct);
        }
        catch (OperationCanceledException) when (KrptAuditDelivery.IsBoundExpiry(deadline.Token, ct))
        {
            throw KrptAuditDelivery.Timeout("Ledger merge audit delivery");
        }
        catch (Exception)
        {
            throw new InvalidOperationException("Ledger merge audit delivery unconfirmed.");
        }
    }

    /// <summary>`KRPT.LEDGER.MERGE.CONFLICT` -> `krpt.ledger.merge.conflict.completed`.</summary>
    private string EventName(string outcome) =>
        string.Concat("krpt.ledger.merge.", TriggerId.AsSpan(IdPrefix.Length), ".", outcome).ToLowerInvariant();

    private static bool MatchesSpec(KrptEnvelope envelope, KrptTriggerSpec spec) =>
        envelope.Domain == spec.Domain &&
        envelope.Kind == spec.Kind &&
        envelope.Risk == spec.Risk &&
        envelope.Authorization == spec.Authorization &&
        envelope.Boundary == spec.Boundary &&
        envelope.AuditClassification == spec.AuditClassification &&
        envelope.DataClassification == spec.DataClassification;
}
