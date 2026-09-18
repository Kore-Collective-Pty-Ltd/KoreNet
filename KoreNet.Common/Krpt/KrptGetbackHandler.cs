using System.Text.Json;

namespace KoreNet.Common.Krpt;

public sealed record KrptGetbackAudit(
    string EventType, string CorrelationId, string? CausationId, string TriggerId,
    string OrganizationId, string SubjectReference, string ReferenceShape,
    DateTimeOffset TimestampUtc, string Status);

public interface IKrptGetbackAuditSink
{
    Task PublishAsync(KrptGetbackAudit audit, CancellationToken ct);
}

/// <summary>
/// Shared behaviour for the GETBACK restitution domain - "controlled recovery / restitution
/// workflow". Abstract so it declares no canonical identity; each trigger gets a concrete handler
/// in KrptGetbackTriggerHandlers.
///
/// This is the most consequential domain in the catalog to record carelessly. Six of the eight
/// triggers are CRITICAL, every one is auditClassification REGULATED over RESTRICTED data, and
/// RECOVER is a COMMAND under CONTROLLED_EXECUTION with MAKER_CHECKER authorization - it is the
/// step where money goes back. KoreNet.Common is a leaf project with no ledger, no payment rail
/// and no case store, so nothing here verifies a claim, approves a recovery, moves funds or
/// closes a case.
///
/// A record saying "recovered" is therefore an assertion that a sum was returned. Nine flags say
/// it was not, and AssertRecoversNothing refuses any payload naming a recovery outcome. It also
/// refuses every numeric value: in a restitution record an amount is the whole substance of the
/// claim, and republishing one this process never measured would put a figure on a return that
/// did not happen.
///
/// Seven triggers accept VALIDATE. RECONCILE accepts RECONCILE, its own read-only mode, following
/// KrptRecoveryReconcileHandler. The rest refuse the modes they declare - CONTROLLED_EXECUTION,
/// APPROVAL_REQUIRED and PROPOSE alike - because a handler that ran on any of them would be the
/// recovery, the approval or the proposal rather than a record of one.
/// </summary>
public abstract class KrptGetbackHandlerBase(
    KrptTriggerRegistry registry, IKrptGetbackAuditSink auditSink) : IKrptTriggerHandler
{
    public const string Domain = "GETBACK";

    public abstract string TriggerId { get; }

    /// <summary>Read-only by construction; RECONCILE overrides it for its own read-only mode.</summary>
    protected virtual KrptExecutionMode AcceptedMode => KrptExecutionMode.Validate;

    public async Task<KrptDispatchResult> HandleAsync(KrptEnvelope envelope, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(envelope);
        ct.ThrowIfCancellationRequested();
        var triggerId = TriggerId;

        if (!registry.TryGet(triggerId, out var spec) || spec.Domain != Domain)
            return KrptDispatchResult.Refuse(triggerId, string.Empty, KrptRefusalReason.UnknownTrigger,
                "NOT_A_GETBACK_TRIGGER");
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
            // Which case system reported the step is the whole weight of the record. Unsourced, a
            // RECOVER entry cannot be told apart from one this process invented - and that entry
            // is what a claimant would later present as proof their money came back.
            : string.IsNullOrEmpty(envelope.SourceSystem) ? "SOURCE_SYSTEM_MISSING"
            : "RESTITUTION_EVENT_RECORDED";
        var accepted = status == "RESTITUTION_EVENT_RECORDED";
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
            caseReferenceShapes = envelope.ExternalSystemReferences
                .Select(KrptChainEvidence.DescribeShape).ToArray(),
            claimVerifiedByHandler = false,
            evidenceValidatedByHandler = false,
            reviewPerformedByHandler = false,
            recoveryApprovedByHandler = false,
            fundsRecoveredByHandler = false,
            reconciliationPerformedByHandler = false,
            caseClosedByHandler = false,
            humanApprovalVerified = false,
            makerCheckerVerified = false,
        });
        AssertNoRawSubject(detail, envelope);
        AssertRecoversNothing(detail, triggerId);
        KrptPii.AssertNoRawSubject(detail, envelope);
        KrptChainEvidence.AssertMakesNoAnchorClaim(detail, triggerId);
        return KrptDispatchResult.Ran(triggerId, envelope.CorrelationId) with { Detail = detail };
    }

    private async Task PublishAsync(KrptEnvelope envelope, bool accepted, string status,
        string shape, CancellationToken ct)
    {
        var audit = new KrptGetbackAudit(
            EventName(accepted ? "completed" : "refused"), envelope.CorrelationId, envelope.CausationId,
            TriggerId, envelope.OrganizationId ?? string.Empty,
            KrptPii.Reference(envelope.EntityId), shape, DateTimeOffset.UtcNow, status);
        var serialized = JsonSerializer.Serialize(audit);
        AssertNoRawSubject(serialized, envelope);
        AssertRecoversNothing(serialized, TriggerId);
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
            throw new OperationCanceledException("Restitution observation cancelled.", ct);
        }
        catch (OperationCanceledException) when (KrptAuditDelivery.IsBoundExpiry(deadline.Token, ct))
        {
            throw KrptAuditDelivery.Timeout("Restitution audit delivery");
        }
        catch (Exception)
        {
            throw new InvalidOperationException("Restitution audit delivery unconfirmed.");
        }
    }

    /// <summary>
    /// Fail-closed: throws when a raw claimant or case identifier survives into a payload. Only
    /// the <see cref="KrptPii.Reference"/> pseudonym may be emitted.
    ///
    /// This domain is dataClassification RESTRICTED rather than PII, so
    /// <see cref="KrptPii.AssertNoRawSubject"/> still does not engage - and naming the party a
    /// restitution claim belongs to is exactly the detail a RESTRICTED record must not carry.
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
                    $"Refusing to emit a restitution audit for '{envelope.TriggerId}': the payload " +
                    $"contains the raw value of '{field}'. Publish KrptPii.Reference({field}) instead.");
            }
        }
    }

    /// <summary>
    /// Fail-closed: throws when a payload asserts a recovery outcome this process did not decide,
    /// or any figure at all. The numeric rule matters more here than anywhere else in the catalog:
    /// in a restitution record an amount IS the claim, and republishing one this handler never
    /// measured would put a figure on a return that did not happen.
    /// </summary>
    public static void AssertRecoversNothing(string? payload, string triggerId)
    {
        if (string.IsNullOrEmpty(payload))
        {
            return;
        }

        using var document = JsonDocument.Parse(payload);
        Inspect(document.RootElement, triggerId);
    }

    private static readonly HashSet<string> GetbackMeasurementNames = new(StringComparer.OrdinalIgnoreCase)
    {
        "recoveredamount", "claimamount", "amount", "balance", "recoveredcount",
        "claimcount", "daysopen", "feeamount", "interestamount", "shortfall",
    };

    private static readonly HashSet<string> GetbackOutcomeNames = new(StringComparer.OrdinalIgnoreCase)
    {
        "recovered", "restituted", "returned", "refunded", "approved", "rejected",
        "verified", "validated", "closed", "settled", "reconciled", "matched",
        "credited", "debited", "released", "paid",
    };

    private static void Inspect(JsonElement element, string triggerId)
    {
        switch (element.ValueKind)
        {
            case JsonValueKind.Number:
                throw new InvalidOperationException(
                    $"Refusing to emit a restitution record for '{triggerId}': the payload carries a " +
                    "numeric value. In a restitution record an amount is the substance of the claim, " +
                    "and nothing in the envelope substantiates a recovered sum, a shortfall or a fee.");
            case JsonValueKind.Object:
                foreach (var property in element.EnumerateObject())
                {
                    if (GetbackOutcomeNames.Contains(property.Name))
                    {
                        throw new InvalidOperationException(
                            $"Refusing to emit a restitution record for '{triggerId}': the payload " +
                            $"names '{property.Name}', which asserts a recovery outcome nothing in " +
                            "this path decided. KRPT.GETBACK.RECOVER is a CONTROLLED_EXECUTION " +
                            "command under MAKER_CHECKER, and a recorded recovery would later be " +
                            "presented as proof the money came back.");
                    }

                    if (GetbackMeasurementNames.Contains(property.Name))
                    {
                        throw new InvalidOperationException(
                            $"Refusing to emit a restitution record for '{triggerId}': the payload " +
                            $"names '{property.Name}', which asserts a figure this handler has not " +
                            "measured. Record that a figure was reported, and by which source system.");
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

    /// <summary>`KRPT.GETBACK.RECOVER` -> `krpt.getback.recover.completed`.</summary>
    private string EventName(string outcome) =>
        string.Concat("krpt.getback.", TriggerId.AsSpan("KRPT.GETBACK.".Length), ".", outcome)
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
