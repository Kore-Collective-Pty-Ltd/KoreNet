using System.Text.Json;

namespace KoreNet.Common.Krpt;

public sealed record KrptBryanAudit(
    string EventType, string CorrelationId, string? CausationId, string TriggerId,
    string OrganizationId, string SubjectReference, string ReferenceShape,
    DateTimeOffset TimestampUtc, string Status);

public interface IKrptBryanAuditSink
{
    Task PublishAsync(KrptBryanAudit audit, CancellationToken ct);
}

/// <summary>
/// Shared behaviour for the BRYAN domain - the "intelligence/advisory/orchestration layer" that,
/// in the catalog's own words, "cannot silently bypass policy controls". Abstract so it declares no
/// canonical identity; each trigger gets a concrete handler in KrptBryanTriggerHandlers.
///
/// This domain sits directly alongside the controls rather than inside them, which is what makes it
/// worth guarding. Five of the eight triggers are PROPOSE, and a proposal is not a decision: the
/// whole value of an advisory layer is that something else still has to agree. KoreNet.Common is a
/// leaf project with no policy engine, no approval store and no execution path, so nothing here
/// assesses a risk, raises an escalation, blocks an execution or grants an approval.
///
/// Two failure modes are specific to advice. First, naming: EXECUTION_PROPOSAL and
/// EXECUTION_BLOCKED are both CRITICAL and both PROPOSE, so a record of either must not read as an
/// execution having been attempted or stopped - eight flags say it was not, and
/// <see cref="AssertBypassesNoControl"/> refuses any payload naming a policy outcome. Second,
/// figures: a risk score or a confidence IS the advice, so the same guard refuses every numeric
/// value rather than let this process publish an assessment it never computed.
///
/// All eight accept VALIDATE and refuse the mode they declare, including OBSERVE and
/// APPROVAL_REQUIRED. The last one carries the domain's sentence literally - see
/// KrptBryanHumanApprovalRequiredHandler.
/// </summary>
public abstract class KrptBryanHandlerBase(
    KrptTriggerRegistry registry, IKrptBryanAuditSink auditSink) : IKrptTriggerHandler
{
    public const string Domain = "BRYAN";

    public abstract string TriggerId { get; }

    public async Task<KrptDispatchResult> HandleAsync(KrptEnvelope envelope, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(envelope);
        ct.ThrowIfCancellationRequested();
        var triggerId = TriggerId;

        if (!registry.TryGet(triggerId, out var spec) || spec.Domain != Domain)
            return KrptDispatchResult.Refuse(triggerId, string.Empty, KrptRefusalReason.UnknownTrigger,
                "NOT_A_BRYAN_TRIGGER");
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
            // Which analyser produced the advice is the whole weight of an advisory record.
            // Unsourced, a RISK_ASSESS entry cannot be told apart from one this process invented -
            // and a risk assessment is precisely what a downstream policy control would act on.
            : string.IsNullOrEmpty(envelope.SourceSystem) ? "SOURCE_SYSTEM_MISSING"
            : "ADVISORY_EVENT_RECORDED";
        var accepted = status == "ADVISORY_EVENT_RECORDED";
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
            adviceReferenceShapes = envelope.ExternalSystemReferences
                .Select(KrptChainEvidence.DescribeShape).ToArray(),
            riskAssessedByHandler = false,
            anomalyConfirmedByHandler = false,
            recommendationMadeByHandler = false,
            escalationRaisedByHandler = false,
            executionProposedByHandler = false,
            executionBlockedByHandler = false,
            approvalGrantedByHandler = false,
            policyControlEvaluatedByHandler = false,
            humanApprovalVerified = false,
        });
        AssertNoRawSubject(detail, envelope);
        AssertBypassesNoControl(detail, triggerId);
        KrptPii.AssertNoRawSubject(detail, envelope);
        KrptChainEvidence.AssertMakesNoAnchorClaim(detail, triggerId);
        return KrptDispatchResult.Ran(triggerId, envelope.CorrelationId) with { Detail = detail };
    }

    private async Task PublishAsync(KrptEnvelope envelope, bool accepted, string status,
        string shape, CancellationToken ct)
    {
        var audit = new KrptBryanAudit(
            EventName(accepted ? "completed" : "refused"), envelope.CorrelationId, envelope.CausationId,
            TriggerId, envelope.OrganizationId ?? string.Empty,
            KrptPii.Reference(envelope.EntityId), shape, DateTimeOffset.UtcNow, status);
        var serialized = JsonSerializer.Serialize(audit);
        AssertNoRawSubject(serialized, envelope);
        AssertBypassesNoControl(serialized, TriggerId);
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
            throw new OperationCanceledException("Advisory observation cancelled.", ct);
        }
        catch (OperationCanceledException) when (KrptAuditDelivery.IsBoundExpiry(deadline.Token, ct))
        {
            throw KrptAuditDelivery.Timeout("Advisory audit delivery");
        }
        catch (Exception)
        {
            throw new InvalidOperationException("Advisory audit delivery unconfirmed.");
        }
    }

    /// <summary>
    /// Fail-closed: throws when a raw subject identifier survives into a payload. Only the
    /// <see cref="KrptPii.Reference"/> pseudonym may be emitted.
    ///
    /// Every BRYAN trigger is dataClassification INTERNAL, so <see cref="KrptPii.AssertNoRawSubject"/>
    /// does not engage and this guard is what actually carries the rule. That matters more here than
    /// the classification suggests: the subject of a BRYAN record is whatever the layer is advising
    /// about, so leaving it raw would bind a named party or payment to a risk assessment.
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
                    $"Refusing to emit an advisory audit for '{envelope.TriggerId}': the payload " +
                    $"contains the raw value of '{field}'. Publish KrptPii.Reference({field}) instead.");
            }
        }
    }

    /// <summary>
    /// Fail-closed: throws when a payload asserts a policy outcome this layer did not decide, or
    /// carries any figure at all.
    ///
    /// The numeric rule is the sharper half. In an advisory record a score, a confidence or a
    /// likelihood is not decoration - it IS the advice, and it is the value a policy control would
    /// read. Publishing one this handler never computed would turn a record that advice was offered
    /// into KoreNet's own assessment.
    /// </summary>
    public static void AssertBypassesNoControl(string? payload, string triggerId)
    {
        if (string.IsNullOrEmpty(payload))
        {
            return;
        }

        using var document = JsonDocument.Parse(payload);
        Inspect(document.RootElement, triggerId);
    }

    private static readonly HashSet<string> BryanMeasurementNames = new(StringComparer.OrdinalIgnoreCase)
    {
        "riskscore", "score", "confidence", "probability", "likelihood", "severityscore",
        "anomalyscore", "threshold", "ranking", "priority", "weight", "impact",
    };

    private static readonly HashSet<string> BryanOutcomeNames = new(StringComparer.OrdinalIgnoreCase)
    {
        "approved", "rejected", "denied", "authorized", "authorised", "permitted",
        "allowed", "blocked", "overridden", "bypassed", "waived", "exempted",
        "granted", "escalated", "recommended", "proposed", "assessed", "executed",
        "analyzed", "analysed", "cleared",
    };

    private static void Inspect(JsonElement element, string triggerId)
    {
        switch (element.ValueKind)
        {
            case JsonValueKind.Number:
                throw new InvalidOperationException(
                    $"Refusing to emit an advisory record for '{triggerId}': the payload carries a " +
                    "numeric value. In an advisory record a score is the advice itself, and nothing " +
                    "in the envelope substantiates a risk score, a confidence or a likelihood.");
            case JsonValueKind.Object:
                foreach (var property in element.EnumerateObject())
                {
                    if (BryanOutcomeNames.Contains(property.Name))
                    {
                        throw new InvalidOperationException(
                            $"Refusing to emit an advisory record for '{triggerId}': the payload " +
                            $"names '{property.Name}', which asserts a policy outcome nothing in " +
                            "this path decided. BRYAN is the advisory layer and cannot silently " +
                            "bypass policy controls, so a recorded approval, block or override " +
                            "would be the decision rather than advice about one.");
                    }

                    if (BryanMeasurementNames.Contains(property.Name))
                    {
                        throw new InvalidOperationException(
                            $"Refusing to emit an advisory record for '{triggerId}': the payload " +
                            $"names '{property.Name}', which asserts a figure this handler has not " +
                            "computed. Record that advice was reported, and by which source system.");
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

    /// <summary>`KRPT.BRYAN.ANALYZE` -> `krpt.bryan.analyze.completed`.</summary>
    private string EventName(string outcome) =>
        string.Concat("krpt.bryan.", TriggerId.AsSpan("KRPT.BRYAN.".Length), ".", outcome)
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
