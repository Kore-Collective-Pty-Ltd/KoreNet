using System.Text.Json;

namespace KoreNet.Common.Krpt;

public sealed record KrptIfichAudit(
    string EventType, string CorrelationId, string? CausationId, string TriggerId,
    string OrganizationId, string SubjectReference, string ReferenceShape,
    DateTimeOffset TimestampUtc, string Status);

public interface IKrptIfichAuditSink
{
    Task PublishAsync(KrptIfichAudit audit, CancellationToken ct);
}

/// <summary>
/// Shared behaviour for the IFICH rule-evaluation domain. Abstract so it declares no canonical
/// identity; each trigger gets a concrete handler in KrptIfichTriggerHandlers.
///
/// The catalog calls this "a rule evaluation gate with block/release semantics", and that pairing
/// is the whole hazard. BLOCK is a COMMAND at CRITICAL under EMERGENCY_STOP; RELEASE is a COMMAND
/// at CRITICAL under HUMAN_APPROVAL. Between them they decide whether something proceeds.
/// KoreNet.Common is a leaf project with no rule engine, no gate and no queue, so nothing here
/// evaluates a rule, blocks an item or releases one.
///
/// A record stating PASS or RELEASE is therefore the dangerous artefact: it is indistinguishable,
/// to a later reader, from the decision that let a blocked item through. Every result carries the
/// corresponding flag false, and the guard below refuses any payload that states an outcome.
///
/// All seven accept VALIDATE and refuse everything else, including the modes they declare. That
/// EMERGENCY_STOP and APPROVAL_REQUIRED are refused here is not a gap: a handler that ran on
/// either would be the block or the release rather than a record of one.
/// </summary>
public abstract class KrptIfichHandlerBase(
    KrptTriggerRegistry registry, IKrptIfichAuditSink auditSink) : IKrptTriggerHandler
{
    public const string Domain = "IFICH";

    public abstract string TriggerId { get; }

    public async Task<KrptDispatchResult> HandleAsync(KrptEnvelope envelope, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(envelope);
        ct.ThrowIfCancellationRequested();
        var triggerId = TriggerId;

        if (!registry.TryGet(triggerId, out var spec) || spec.Domain != Domain)
            return KrptDispatchResult.Refuse(triggerId, string.Empty, KrptRefusalReason.UnknownTrigger,
                "NOT_AN_IFICH_TRIGGER");
        if (envelope.TriggerId != triggerId)
            return KrptDispatchResult.Refuse(triggerId, string.Empty, KrptRefusalReason.EvidenceMismatch,
                "TRIGGER_MISMATCH");
        if (!MatchesSpec(envelope, spec))
            return KrptDispatchResult.Refuse(triggerId, envelope.CorrelationId, KrptRefusalReason.EvidenceMismatch,
                "INVALID_METADATA");
        if (envelope.ExecutionMode != KrptExecutionMode.Validate)
            return KrptDispatchResult.Refuse(triggerId, envelope.CorrelationId,
                envelope.ExecutionMode == KrptExecutionMode.Observe
                    ? KrptRefusalReason.ObserveMode
                    : KrptRefusalReason.NotAuthorized,
                "UNSUPPORTED_MODE");

        var subject = envelope.EntityId;
        var status =
            string.IsNullOrEmpty(subject) ? "SUBJECT_REFERENCE_MISSING"
            : string.IsNullOrEmpty(envelope.OrganizationId) ? "TENANT_MISSING"
            // Which engine evaluated the rule is the whole weight of the record. Unsourced, a PASS
            // cannot be told apart from one this process invented - and a PASS is what lets a
            // blocked item through.
            : string.IsNullOrEmpty(envelope.SourceSystem) ? "SOURCE_SYSTEM_MISSING"
            : "RULE_EVALUATION_RECORDED";
        var accepted = status == "RULE_EVALUATION_RECORDED";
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
            ruleReferenceShapes = envelope.ExternalSystemReferences
                .Select(KrptChainEvidence.DescribeShape).ToArray(),
            ruleEvaluatedByHandler = false,
            checkPerformedByHandler = false,
            itemBlockedByHandler = false,
            itemReleasedByHandler = false,
            escalationRaisedByHandler = false,
            humanApprovalVerified = false,
        });
        AssertNoRawSubject(detail, envelope);
        AssertDecidesNothing(detail, triggerId);
        KrptPii.AssertNoRawSubject(detail, envelope);
        KrptChainEvidence.AssertMakesNoAnchorClaim(detail, triggerId);
        return KrptDispatchResult.Ran(triggerId, envelope.CorrelationId) with { Detail = detail };
    }

    private async Task PublishAsync(KrptEnvelope envelope, bool accepted, string status,
        string shape, CancellationToken ct)
    {
        var audit = new KrptIfichAudit(
            EventName(accepted ? "completed" : "refused"), envelope.CorrelationId, envelope.CausationId,
            TriggerId, envelope.OrganizationId ?? string.Empty,
            KrptPii.Reference(envelope.EntityId), shape, DateTimeOffset.UtcNow, status);
        var serialized = JsonSerializer.Serialize(audit);
        AssertNoRawSubject(serialized, envelope);
        AssertDecidesNothing(serialized, TriggerId);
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
            throw new OperationCanceledException("Rule-evaluation observation cancelled.", ct);
        }
        catch (OperationCanceledException) when (KrptAuditDelivery.IsBoundExpiry(deadline.Token, ct))
        {
            throw KrptAuditDelivery.Timeout("Rule-evaluation audit delivery");
        }
        catch (Exception)
        {
            throw new InvalidOperationException("Rule-evaluation audit delivery unconfirmed.");
        }
    }

    /// <summary>
    /// Fail-closed: throws when a raw subject identifier survives into a payload. Only the
    /// <see cref="KrptPii.Reference"/> pseudonym may be emitted.
    ///
    /// Separate from <see cref="KrptPii.AssertNoRawSubject"/>, which engages only for
    /// dataClassification PII; this domain is INTERNAL, yet naming the party a gate blocked is
    /// exactly what a REGULATED record should not disclose in passing.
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
                    $"Refusing to emit a rule-evaluation audit for '{envelope.TriggerId}': the payload " +
                    $"contains the raw value of '{field}'. Publish KrptPii.Reference({field}) instead.");
            }
        }
    }

    /// <summary>
    /// Fail-closed: throws when a payload states a gate outcome this process did not decide, or a
    /// figure it did not measure. Rejecting <see cref="JsonValueKind.Number"/> outright matters
    /// because a rule count and a threshold are both just numbers, and a name-based guard would
    /// also match the digits inside a timestamp.
    /// </summary>
    public static void AssertDecidesNothing(string? payload, string triggerId)
    {
        if (string.IsNullOrEmpty(payload))
        {
            return;
        }

        using var document = JsonDocument.Parse(payload);
        Inspect(document.RootElement, triggerId);
    }

    private static readonly HashSet<string> IfichMeasurementNames = new(StringComparer.OrdinalIgnoreCase)
    {
        "rulecount", "checkcount", "failcount", "scorevalue", "thresholdvalue",
        "evaluationms", "matchcount", "severityscore", "rulesevaluated",
    };

    private static readonly HashSet<string> IfichDecisionNames = new(StringComparer.OrdinalIgnoreCase)
    {
        "passed", "failed", "blocked", "released", "cleared", "allowed", "denied",
        "permitted", "ruleoutcome", "gatedecision", "checkresult", "verdict",
        "approved", "rejected", "escalated",
    };

    private static void Inspect(JsonElement element, string triggerId)
    {
        switch (element.ValueKind)
        {
            case JsonValueKind.Number:
                throw new InvalidOperationException(
                    $"Refusing to emit a rule-evaluation record for '{triggerId}': the payload carries " +
                    "a numeric value. Nothing in the envelope substantiates a rule count, a threshold " +
                    "or a severity score, so none may be republished as KoreNet's own.");
            case JsonValueKind.Object:
                foreach (var property in element.EnumerateObject())
                {
                    if (IfichDecisionNames.Contains(property.Name))
                    {
                        throw new InvalidOperationException(
                            $"Refusing to emit a rule-evaluation record for '{triggerId}': the payload " +
                            $"names '{property.Name}', which states a gate outcome nothing in this path " +
                            "decided. KRPT.IFICH.BLOCK is an EMERGENCY_STOP command and " +
                            "KRPT.IFICH.RELEASE runs under HUMAN_APPROVAL; a recorded release would " +
                            "later be read as the release itself.");
                    }

                    if (IfichMeasurementNames.Contains(property.Name))
                    {
                        throw new InvalidOperationException(
                            $"Refusing to emit a rule-evaluation record for '{triggerId}': the payload " +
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

    /// <summary>`KRPT.IFICH.RULE.LOAD` -> `krpt.ifich.rule.load.completed`.</summary>
    private string EventName(string outcome) =>
        string.Concat("krpt.ifich.", TriggerId.AsSpan("KRPT.IFICH.".Length), ".", outcome)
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
