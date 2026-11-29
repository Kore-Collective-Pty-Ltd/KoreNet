using System.Text.Json;

namespace KoreNet.Common.Krpt;

public sealed record KrptSagaAudit(
    string EventType, string CorrelationId, string? CausationId, string TriggerId,
    string OrganizationId, string SubjectReference, string ReferenceShape,
    DateTimeOffset TimestampUtc, string Status);

public interface IKrptSagaAuditSink
{
    Task PublishAsync(KrptSagaAudit audit, CancellationToken ct);
}

/// <summary>
/// Shared behaviour for the SAGA domain - the "saga / compensation control plane for multi-system
/// operations". Abstract so it declares no canonical identity; each trigger gets a concrete handler
/// in KrptSagaTriggerHandlers.
///
/// All five triggers are CRITICAL and auditClassification FINANCIAL - the domain exists to steer
/// operations that have already begun changing state in more than one system. Two consequences run
/// through this file.
///
/// First, COMPENSATE is a COMPENSATION-kind command under CONTROLLED_EXECUTION. Compensation is the
/// step that reverses financial effects that already landed; a record saying a saga was compensated
/// asserts that money went back across every system the saga touched. KoreNet.Common is a leaf
/// project with no orchestrator, no step log and no rails, so nothing here compensates, pauses,
/// resumes, fails or reconciles anything.
///
/// Second, the same asymmetry UBI has, with different stakes: PAUSE is EMERGENCY_STOP under
/// OPERATOR - one person can halt an in-flight multi-system operation - while RESUME needs
/// MAKER_CHECKER to restart it. A saga paused midway leaves systems in a half-applied state, so the
/// entry recording it is the one that most needs to say which system reported it.
///
/// <see cref="AssertCompensatesNothing"/> refuses any payload naming a saga outcome and every
/// numeric value; a figure here is either a reversed amount or a count of steps already applied,
/// and nothing in this path measured one. RECONCILE accepts its own read-only mode; the rest accept
/// VALIDATE and refuse what they declare, EMERGENCY_STOP included.
/// </summary>
public abstract class KrptSagaHandlerBase(
    KrptTriggerRegistry registry, IKrptSagaAuditSink auditSink) : IKrptTriggerHandler
{
    public const string Domain = "SAGA";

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
                "NOT_A_SAGA_TRIGGER");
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
            // A saga spans systems, so the orchestrator that reported the step is the only thing
            // locating the entry in the sequence. Unsourced, a PAUSE cannot be told apart from one
            // this process invented - and a pause is what leaves the other systems half-applied.
            : string.IsNullOrEmpty(envelope.SourceSystem) ? "SOURCE_SYSTEM_MISSING"
            : "SAGA_EVENT_RECORDED";
        var accepted = status == "SAGA_EVENT_RECORDED";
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
            participantReferenceShapes = envelope.ExternalSystemReferences
                .Select(KrptChainEvidence.DescribeShape).ToArray(),
            compensationExecutedByHandler = false,
            financialEffectReversedByHandler = false,
            sagaPausedByHandler = false,
            sagaResumedByHandler = false,
            failureConfirmedByHandler = false,
            reconciliationPerformedByHandler = false,
            operatorAuthorityVerified = false,
            makerCheckerVerified = false,
        });
        AssertNoRawSubject(detail, envelope);
        AssertCompensatesNothing(detail, triggerId);
        KrptPii.AssertNoRawSubject(detail, envelope);
        KrptChainEvidence.AssertMakesNoAnchorClaim(detail, triggerId);
        return KrptDispatchResult.Ran(triggerId, envelope.CorrelationId) with { Detail = detail };
    }

    private async Task PublishAsync(KrptEnvelope envelope, bool accepted, string status,
        string shape, CancellationToken ct)
    {
        var audit = new KrptSagaAudit(
            EventName(accepted ? "completed" : "refused"), envelope.CorrelationId, envelope.CausationId,
            TriggerId, envelope.OrganizationId ?? string.Empty,
            KrptPii.Reference(envelope.EntityId), shape, DateTimeOffset.UtcNow, status);
        var serialized = JsonSerializer.Serialize(audit);
        AssertNoRawSubject(serialized, envelope);
        AssertCompensatesNothing(serialized, TriggerId);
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
            throw new OperationCanceledException("Saga observation cancelled.", ct);
        }
        catch (OperationCanceledException) when (KrptAuditDelivery.IsBoundExpiry(deadline.Token, ct))
        {
            throw KrptAuditDelivery.Timeout("Saga audit delivery");
        }
        catch (Exception)
        {
            throw new InvalidOperationException("Saga audit delivery unconfirmed.");
        }
    }

    /// <summary>
    /// Fail-closed: throws when a raw saga or participant identifier survives into a payload. Only
    /// the <see cref="KrptPii.Reference"/> pseudonym may be emitted.
    ///
    /// The domain is dataClassification RESTRICTED rather than PII, so
    /// <see cref="KrptPii.AssertNoRawSubject"/> does not engage and this guard is what carries the
    /// rule. A saga identifier is the key that joins one half-applied operation across every system
    /// it touched, which is exactly what a RESTRICTED record should not hand out.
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
                    $"Refusing to emit a saga audit for '{envelope.TriggerId}': the payload " +
                    $"contains the raw value of '{field}'. Publish KrptPii.Reference({field}) instead.");
            }
        }
    }

    /// <summary>
    /// Fail-closed: throws when a payload asserts a saga outcome this process did not decide, or
    /// carries any figure at all.
    ///
    /// A number in a saga record is either an amount that was reversed or a count of steps already
    /// applied. Both describe how far a multi-system operation got before something intervened, and
    /// nothing in this path observed that.
    /// </summary>
    public static void AssertCompensatesNothing(string? payload, string triggerId)
    {
        if (string.IsNullOrEmpty(payload))
        {
            return;
        }

        using var document = JsonDocument.Parse(payload);
        Inspect(document.RootElement, triggerId);
    }

    private static readonly HashSet<string> SagaMeasurementNames = new(StringComparer.OrdinalIgnoreCase)
    {
        "compensatedamount", "reversedamount", "amount", "balance", "stepcount",
        "retrycount", "attemptcount", "pendingsteps", "appliedsteps", "durationms", "elapsed",
    };

    private static readonly HashSet<string> SagaOutcomeNames = new(StringComparer.OrdinalIgnoreCase)
    {
        "compensated", "reversed", "rolledback", "paused", "resumed", "halted",
        "failed", "aborted", "cancelled", "canceled", "retried", "reconciled",
        "matched", "settled", "completed", "unwound",
    };

    private static void Inspect(JsonElement element, string triggerId)
    {
        switch (element.ValueKind)
        {
            case JsonValueKind.Number:
                throw new InvalidOperationException(
                    $"Refusing to emit a saga record for '{triggerId}': the payload carries a " +
                    "numeric value. A figure here is either an amount reversed or a count of steps " +
                    "already applied, and nothing in the envelope substantiates how far the " +
                    "operation got.");
            case JsonValueKind.Object:
                foreach (var property in element.EnumerateObject())
                {
                    if (SagaOutcomeNames.Contains(property.Name))
                    {
                        throw new InvalidOperationException(
                            $"Refusing to emit a saga record for '{triggerId}': the payload names " +
                            $"'{property.Name}', which asserts an outcome nothing in this path " +
                            "decided. KRPT.SAGA.COMPENSATE is a CONTROLLED_EXECUTION command over " +
                            "FINANCIAL audit data - a recorded compensation claims money went back " +
                            "across every system the saga touched.");
                    }

                    if (SagaMeasurementNames.Contains(property.Name))
                    {
                        throw new InvalidOperationException(
                            $"Refusing to emit a saga record for '{triggerId}': the payload names " +
                            $"'{property.Name}', which asserts a figure this handler has not " +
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

    /// <summary>`KRPT.SAGA.PAUSE` -> `krpt.saga.pause.completed`.</summary>
    private string EventName(string outcome) =>
        string.Concat("krpt.saga.", TriggerId.AsSpan("KRPT.SAGA.".Length), ".", outcome)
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
