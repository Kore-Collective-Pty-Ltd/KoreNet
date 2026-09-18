using System.Text.Json;

namespace KoreNet.Common.Krpt;

public sealed record KrptRiskAudit(
    string EventType, string CorrelationId, string? CausationId, string TriggerId,
    string OrganizationId, string SubjectReference, string ReferenceShape,
    DateTimeOffset TimestampUtc, string Status);

public interface IKrptRiskAuditSink
{
    Task PublishAsync(KrptRiskAudit audit, CancellationToken ct);
}

/// <summary>
/// Shared behaviour for the RISK classification domain. Abstract so it declares no canonical
/// identity; each trigger gets a concrete handler in KrptRiskTriggerHandlers.
///
/// These four triggers are outcomes, not assessments. The catalog describes them as
/// "classification outcomes emitted by the risk engine after identity, jurisdiction, sanctions,
/// counterparty, transaction, liquidity, oracle, velocity, limit, anomaly and authorization
/// checks" - eleven checks, none of which happen here. KoreNet.Common is a leaf project with no
/// sanctions list, no counterparty graph and no velocity window, so this handler records that the
/// engine reported a classification and says explicitly that it did not compute one.
///
/// The hazard is specific to a domain whose triggers are named after severities. A record saying
/// KRPT.RISK.LOW is, to any later reader, indistinguishable from a decision that the subject is
/// low risk - and a low-risk classification is what lets a payment through. So the payload
/// carries riskAssessedByHandler=false alongside the trigger, and the guard below refuses any
/// payload that names a score, a band or a decision.
///
/// All four declare VALIDATE and accept it: validating is read-only, so accepting it asserts
/// nothing. CRITICAL is an ESCALATION rather than a POLICY, and escalating is likewise something
/// the engine does, not this handler.
/// </summary>
public abstract class KrptRiskHandlerBase(
    KrptTriggerRegistry registry, IKrptRiskAuditSink auditSink) : IKrptTriggerHandler
{
    public const string Domain = "RISK";

    public abstract string TriggerId { get; }

    public async Task<KrptDispatchResult> HandleAsync(KrptEnvelope envelope, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(envelope);
        ct.ThrowIfCancellationRequested();
        var triggerId = TriggerId;

        if (!registry.TryGet(triggerId, out var spec) || spec.Domain != Domain)
            return KrptDispatchResult.Refuse(triggerId, string.Empty, KrptRefusalReason.UnknownTrigger,
                "NOT_A_RISK_TRIGGER");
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
            // Which engine classified the subject is the whole weight of the record. Unsourced,
            // a LOW classification cannot be told apart from one this process invented - and a
            // LOW classification is what lets a payment through.
            : string.IsNullOrEmpty(envelope.SourceSystem) ? "SOURCE_SYSTEM_MISSING"
            : "RISK_CLASSIFICATION_RECORDED";
        var accepted = status == "RISK_CLASSIFICATION_RECORDED";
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
            evidenceReferenceShapes = envelope.ExternalSystemReferences
                .Select(KrptChainEvidence.DescribeShape).ToArray(),
            riskAssessedByHandler = false,
            sanctionsCheckedByHandler = false,
            counterpartyCheckedByHandler = false,
            velocityCheckedByHandler = false,
            escalationRaisedByHandler = false,
            classificationReliedUpon = false,
        });
        AssertNoRawSubject(detail, envelope);
        AssertClassifiesNothing(detail, triggerId);
        KrptPii.AssertNoRawSubject(detail, envelope);
        KrptChainEvidence.AssertMakesNoAnchorClaim(detail, triggerId);
        return KrptDispatchResult.Ran(triggerId, envelope.CorrelationId) with { Detail = detail };
    }

    private async Task PublishAsync(KrptEnvelope envelope, bool accepted, string status,
        string shape, CancellationToken ct)
    {
        var audit = new KrptRiskAudit(
            EventName(accepted ? "completed" : "refused"), envelope.CorrelationId, envelope.CausationId,
            TriggerId, envelope.OrganizationId ?? string.Empty,
            KrptPii.Reference(envelope.EntityId), shape, DateTimeOffset.UtcNow, status);
        var serialized = JsonSerializer.Serialize(audit);
        AssertNoRawSubject(serialized, envelope);
        AssertClassifiesNothing(serialized, TriggerId);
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
            throw new OperationCanceledException("Risk observation cancelled.", ct);
        }
        catch (OperationCanceledException) when (KrptAuditDelivery.IsBoundExpiry(deadline.Token, ct))
        {
            throw KrptAuditDelivery.Timeout("Risk audit delivery");
        }
        catch (Exception)
        {
            throw new InvalidOperationException("Risk audit delivery unconfirmed.");
        }
    }

    /// <summary>
    /// Fail-closed: throws when a raw subject or counterparty identifier survives into a payload.
    /// Only the <see cref="KrptPii.Reference"/> pseudonym may be emitted.
    ///
    /// Separate from <see cref="KrptPii.AssertNoRawSubject"/>, which engages only for
    /// dataClassification PII; this domain is INTERNAL, yet naming the party a risk engine
    /// classified is exactly what a REGULATED record should not disclose in passing.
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
                    $"Refusing to emit a risk audit for '{envelope.TriggerId}': the payload " +
                    $"contains the raw value of '{field}'. Publish KrptPii.Reference({field}) instead.");
            }
        }
    }

    /// <summary>
    /// Fail-closed: throws when a payload states a risk decision or a figure this process did not
    /// compute. Rejecting <see cref="JsonValueKind.Number"/> outright matters more here than
    /// anywhere: a risk score is a bare number, and a name-based guard would also match the digits
    /// inside a timestamp.
    /// </summary>
    public static void AssertClassifiesNothing(string? payload, string triggerId)
    {
        if (string.IsNullOrEmpty(payload))
        {
            return;
        }

        using var document = JsonDocument.Parse(payload);
        Inspect(document.RootElement, triggerId);
    }

    private static readonly HashSet<string> RiskMeasurementNames = new(StringComparer.OrdinalIgnoreCase)
    {
        "riskscore", "score", "confidence", "probability", "threshold", "velocitycount",
        "exposureamount", "limitremaining", "anomalyscore", "weighting",
    };

    private static readonly HashSet<string> RiskDecisionNames = new(StringComparer.OrdinalIgnoreCase)
    {
        "riskband", "risklevel", "classification", "decision", "approved", "blocked",
        "sanctionsclear", "sanctionshit", "cleared", "flagged", "escalated", "accepted",
        "rejected", "permitted", "denied",
    };

    private static void Inspect(JsonElement element, string triggerId)
    {
        switch (element.ValueKind)
        {
            case JsonValueKind.Number:
                throw new InvalidOperationException(
                    $"Refusing to emit a risk record for '{triggerId}': the payload carries a " +
                    "numeric value. Nothing in the envelope substantiates a risk score, a velocity " +
                    "count or an exposure amount, so none may be republished as KoreNet's own.");
            case JsonValueKind.Object:
                foreach (var property in element.EnumerateObject())
                {
                    if (RiskDecisionNames.Contains(property.Name))
                    {
                        throw new InvalidOperationException(
                            $"Refusing to emit a risk record for '{triggerId}': the payload names " +
                            $"'{property.Name}', which states a risk decision nothing in this path " +
                            "made. The eleven checks behind a classification happen in the risk " +
                            "engine, and a recorded LOW classification would later be read as a " +
                            "decision to let the subject through.");
                    }

                    if (RiskMeasurementNames.Contains(property.Name))
                    {
                        throw new InvalidOperationException(
                            $"Refusing to emit a risk record for '{triggerId}': the payload names " +
                            $"'{property.Name}', which asserts a figure this handler has not " +
                            "computed. Record that a figure was reported, and by which engine.");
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

    /// <summary>`KRPT.RISK.CRITICAL` -> `krpt.risk.critical.completed`.</summary>
    private string EventName(string outcome) =>
        string.Concat("krpt.risk.", TriggerId.AsSpan("KRPT.RISK.".Length), ".", outcome)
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
