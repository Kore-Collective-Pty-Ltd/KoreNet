using System.Text.Json;

namespace KoreNet.Common.Krpt;

public sealed record KrptReconLifecycleAudit(
    string EventType, string CorrelationId, string? CausationId, string TriggerId,
    string OrganizationId, string SubjectReference, string ReferenceShape,
    DateTimeOffset TimestampUtc, string Status);

public interface IKrptReconLifecycleAuditSink
{
    Task PublishAsync(KrptReconLifecycleAudit audit, CancellationToken ct);
}

/// <summary>
/// Shared behaviour for the observational half of the RECON domain - "canonical reconciliation
/// across bank, rail, ledger, KoreChain, token supply, treasury, oracle, bridge, UETR, UV,
/// accounting and external evidence".
///
/// RECON is deliberately split across two models, and this base covers only one of them. MATCH and
/// MISMATCH are EVALUATIVE: KrptReconMatchHandler and KrptReconMismatchHandler in
/// KoreReconcile.Core.Validation take a SnapshotComparisonRequest and actually compare snapshots,
/// so they are request-scoped and cannot be DI-registered. The six triggers here - START, SCAN,
/// EXCEPTION, RESOLVE, APPROVE, COMPLETE - are lifecycle steps that record that a stage was
/// reported. They need no snapshot, so they follow the singleton family pattern used by every
/// other domain and register normally.
///
/// The types are named KrptReconLifecycle* rather than KrptRecon* because
/// KoreReconcile.Core.Validation already declares KrptReconAudit and IKrptReconAuditSink. Reusing
/// those names would compile - C# prefers the type in the enclosing namespace - but it would leave
/// two different records called KrptReconAudit, one silently shadowing the other.
///
/// KoreNet.Common is a leaf project with no ledger, no bank feed and no break register, so nothing
/// here starts a reconciliation, scans anything, raises an exception, proposes a resolution,
/// approves one or completes a run. START, EXCEPTION and COMPLETE accept RECONCILE - their own
/// declared read-only mode; SCAN, RESOLVE and APPROVE accept VALIDATE and refuse what they declare.
///
/// The domain is dataClassification RESTRICTED, so <see cref="KrptPii.AssertNoRawSubject"/> does
/// not engage and <see cref="AssertNoRawSubject"/> below carries the rule.
/// </summary>
public abstract class KrptReconLifecycleHandlerBase(
    KrptTriggerRegistry registry, IKrptReconLifecycleAuditSink auditSink) : IKrptTriggerHandler
{
    public const string Domain = "RECON";

    public abstract string TriggerId { get; }

    /// <summary>Read-only by construction; the RECONCILE-mode triggers override it.</summary>
    protected virtual KrptExecutionMode AcceptedMode => KrptExecutionMode.Validate;

    public async Task<KrptDispatchResult> HandleAsync(KrptEnvelope envelope, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(envelope);
        ct.ThrowIfCancellationRequested();
        var triggerId = TriggerId;

        if (!registry.TryGet(triggerId, out var spec) || spec.Domain != Domain)
            return KrptDispatchResult.Refuse(triggerId, string.Empty, KrptRefusalReason.UnknownTrigger,
                "NOT_A_RECON_TRIGGER");
        if (envelope.TriggerId != triggerId)
            return KrptDispatchResult.Refuse(triggerId, string.Empty, KrptRefusalReason.EvidenceMismatch,
                "TRIGGER_MISMATCH");
        if (!MatchesSpec(envelope, spec))
            return KrptDispatchResult.Refuse(triggerId, envelope.CorrelationId, KrptRefusalReason.EvidenceMismatch,
                "INVALID_METADATA");
        if (envelope.ExecutionMode != AcceptedMode)
            return KrptDispatchResult.Refuse(triggerId, envelope.CorrelationId,
                envelope.ExecutionMode == KrptExecutionMode.Observe
                    ? KrptRefusalReason.ObserveMode
                    : KrptRefusalReason.NotAuthorized,
                "UNSUPPORTED_MODE");

        var subject = envelope.EntityId;
        var status =
            string.IsNullOrEmpty(subject) ? "SUBJECT_REFERENCE_MISSING"
            : string.IsNullOrEmpty(envelope.OrganizationId) ? "TENANT_MISSING"
            // Which system reported the stage is the whole weight of the record. A reconciliation
            // run is the account of whether two ledgers agree; an unsourced COMPLETE entry cannot
            // be told apart from one this process invented.
            : string.IsNullOrEmpty(envelope.SourceSystem) ? "SOURCE_SYSTEM_MISSING"
            : "RECON_EVENT_RECORDED";
        var accepted = status == "RECON_EVENT_RECORDED";
        var shape = KrptChainEvidence.DescribeShape(subject);

        await PublishAsync(envelope, accepted, status, shape, ct);

        if (!accepted)
            return KrptDispatchResult.Refuse(triggerId, envelope.CorrelationId,
                KrptRefusalReason.EvidenceMismatch, status);

        var detail = JsonSerializer.Serialize(new
        {
            status,
            domain = Domain,
            subjectReference = KrptPii.Reference(subject),
            referenceShape = shape,
            sourceSystem = envelope.SourceSystem,
            runReferenceShapes = envelope.ExternalSystemReferences
                .Select(KrptChainEvidence.DescribeShape).ToArray(),
            reconciliationStartedByHandler = false,
            scanPerformedByHandler = false,
            exceptionRaisedByHandler = false,
            resolutionProposedByHandler = false,
            approvalGrantedByHandler = false,
            reconciliationCompletedByHandler = false,
            humanApprovalVerified = false,
            operatorAuthorityVerified = false,
        });
        AssertNoRawSubject(detail, envelope);
        AssertReconcilesNothing(detail, triggerId);
        KrptPii.AssertNoRawSubject(detail, envelope);
        KrptChainEvidence.AssertMakesNoAnchorClaim(detail, triggerId);
        return KrptDispatchResult.Ran(triggerId, envelope.CorrelationId) with { Detail = detail };
    }

    private async Task PublishAsync(KrptEnvelope envelope, bool accepted, string status,
        string shape, CancellationToken ct)
    {
        var audit = new KrptReconLifecycleAudit(
            EventName(accepted ? "completed" : "refused"), envelope.CorrelationId, envelope.CausationId,
            TriggerId, envelope.OrganizationId ?? string.Empty,
            KrptPii.Reference(envelope.EntityId), shape, DateTimeOffset.UtcNow, status);
        var serialized = JsonSerializer.Serialize(audit);
        AssertNoRawSubject(serialized, envelope);
        AssertReconcilesNothing(serialized, TriggerId);
        KrptPii.AssertNoRawSubject(serialized, envelope);
        KrptChainEvidence.AssertMakesNoAnchorClaim(serialized, TriggerId);

        using var deadline = CancellationTokenSource.CreateLinkedTokenSource(ct);
        deadline.CancelAfter(KrptAuditDelivery.Bound);
        try
        {
            await auditSink.PublishAsync(audit, deadline.Token).WaitAsync(deadline.Token);
            deadline.Token.ThrowIfCancellationRequested();
        }
        catch (OperationCanceledException) when (ct.IsCancellationRequested)
        {
            throw new OperationCanceledException("Reconciliation observation cancelled.", ct);
        }
        catch (OperationCanceledException) when (KrptAuditDelivery.IsBoundExpiry(deadline.Token, ct))
        {
            throw KrptAuditDelivery.Timeout("Reconciliation audit delivery");
        }
        catch (Exception)
        {
            throw new InvalidOperationException("Reconciliation audit delivery unconfirmed.");
        }
    }

    /// <summary>
    /// Fail-closed: throws when a raw run or account identifier survives into a payload. Only the
    /// <see cref="KrptPii.Reference"/> pseudonym may be emitted.
    ///
    /// The domain is dataClassification RESTRICTED rather than PII, so
    /// <see cref="KrptPii.AssertNoRawSubject"/> does not engage and this guard carries the rule.
    /// </summary>
    public static void AssertNoRawSubject(string? payload, KrptEnvelope envelope)
    {
        ArgumentNullException.ThrowIfNull(envelope);
        if (string.IsNullOrEmpty(payload))
        {
            return;
        }

        foreach (var (field, value) in Subjects(envelope))
        {
            if (value is { } subject && subject.Length >= KrptPii.MinimumSubjectLength &&
                payload.Contains(subject, StringComparison.Ordinal))
            {
                throw new InvalidOperationException(
                    $"Refusing to emit a reconciliation audit for '{envelope.TriggerId}': the " +
                    $"payload contains the raw value of '{field}'. Publish " +
                    $"KrptPii.Reference({field}) instead.");
            }
        }
    }

    /// <summary>
    /// Fail-closed: throws when a payload asserts a reconciliation outcome this process did not
    /// decide, or carries any figure at all.
    ///
    /// The numeric rule matters particularly here. In a reconciliation record a figure is a
    /// variance or a break amount - the number that decides whether two ledgers agree and how far
    /// apart they are. Publishing one this handler never computed would state a difference nothing
    /// measured.
    /// </summary>
    public static void AssertReconcilesNothing(string? payload, string triggerId)
    {
        if (string.IsNullOrEmpty(payload))
        {
            return;
        }

        using var document = JsonDocument.Parse(payload);
        Inspect(document.RootElement, triggerId);
    }

    private static readonly HashSet<string> ReconMeasurementNames = new(StringComparer.OrdinalIgnoreCase)
    {
        "variance", "difference", "breakamount", "amount", "balance", "delta",
        "unmatchedcount", "matchedcount", "exceptioncount", "recordcount", "tolerance", "drift",
    };

    private static readonly HashSet<string> ReconOutcomeNames = new(StringComparer.OrdinalIgnoreCase)
    {
        "reconciled", "matched", "unmatched", "balanced", "resolved", "cleared",
        "approved", "rejected", "escalated", "completed", "settled", "written off",
        "writtenoff", "adjusted", "corrected", "verified",
    };

    private static void Inspect(JsonElement element, string triggerId)
    {
        switch (element.ValueKind)
        {
            case JsonValueKind.Number:
                throw new InvalidOperationException(
                    $"Refusing to emit a reconciliation record for '{triggerId}': the payload " +
                    "carries a numeric value. In this domain a figure is a variance or a break " +
                    "amount - the number that says how far apart two ledgers are - and nothing in " +
                    "the envelope substantiates one.");
            case JsonValueKind.Object:
                foreach (var property in element.EnumerateObject())
                {
                    if (ReconOutcomeNames.Contains(property.Name))
                    {
                        throw new InvalidOperationException(
                            $"Refusing to emit a reconciliation record for '{triggerId}': the " +
                            $"payload names '{property.Name}', which asserts an outcome nothing in " +
                            "this path decided. Whether two ledgers agree is decided by the " +
                            "evaluative handlers in KoreReconcile.Core, not here.");
                    }

                    if (ReconMeasurementNames.Contains(property.Name))
                    {
                        throw new InvalidOperationException(
                            $"Refusing to emit a reconciliation record for '{triggerId}': the " +
                            $"payload names '{property.Name}', which asserts a figure this handler " +
                            "has not measured. Record that a figure was reported, and by which " +
                            "source system.");
                    }

                    Inspect(property.Value, triggerId);
                }

                break;
            case JsonValueKind.Array:
                foreach (var item in element.EnumerateArray())
                {
                    Inspect(item, triggerId);
                }

                break;
        }
    }

    private static IEnumerable<(string Field, string? Value)> Subjects(KrptEnvelope envelope) =>
    [
        (nameof(envelope.EntityId), envelope.EntityId),
        (nameof(envelope.ActorId), envelope.ActorId),
    ];

    /// <summary>`KRPT.RECON.START` -> `krpt.recon.start.completed`.</summary>
    private string EventName(string outcome) =>
        string.Concat("krpt.recon.", TriggerId.AsSpan("KRPT.RECON.".Length), ".", outcome)
            .ToLowerInvariant();

    private static bool MatchesSpec(KrptEnvelope envelope, KrptTriggerSpec spec) =>
        envelope.Domain == spec.Domain &&
        envelope.Kind == spec.Kind &&
        envelope.Risk == spec.Risk &&
        envelope.Authorization == spec.Authorization &&
        envelope.Boundary == spec.Boundary &&
        envelope.AuditClassification == spec.AuditClassification &&
        envelope.DataClassification == spec.DataClassification;
}
