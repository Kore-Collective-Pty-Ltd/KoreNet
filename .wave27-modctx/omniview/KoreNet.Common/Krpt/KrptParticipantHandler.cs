using System.Text.Json;

namespace KoreNet.Common.Krpt;

public sealed record KrptParticipantAudit(
    string EventType, string CorrelationId, string? CausationId, string TriggerId,
    string OrganizationId, string ParticipantReference, string ReferenceShape,
    DateTimeOffset TimestampUtc, string Status);

public interface IKrptParticipantAuditSink
{
    Task PublishAsync(KrptParticipantAudit audit, CancellationToken ct);
}

/// <summary>
/// Shared behaviour for the PARTICIPANT domain. Abstract so it declares no canonical identity; each
/// trigger gets a concrete handler in KrptParticipantTriggerHandlers.
///
/// This domain is an onboarding ladder for institutions that will move money: DUE_DILIGENCE is
/// MAKER_CHECKER, PILOT is CONTROLLED_EXECUTION, LIVE is LIVE_EXECUTION and SUSPENDED is an
/// EMERGENCY_STOP command. KoreNet.Common is a leaf project with no participant registry, no KYC
/// provider and no RPC, so a handler here can neither admit a participant nor suspend one. Each
/// accepts only <see cref="KrptExecutionMode.Validate"/> and records that an onboarding event was
/// reported by something else.
///
/// The review triggers are the ones that mislead. DUE_DILIGENCE, LEGAL_REVIEW and TECHNICAL_REVIEW
/// read as findings; nothing here performed a review, so every result carries the corresponding
/// completed flag false. A participant identifier is an institution and frequently a named person,
/// so it is emitted only as a <see cref="KrptPii.Reference"/> pseudonym.
/// </summary>
public abstract class KrptParticipantHandlerBase(
    KrptTriggerRegistry registry, IKrptParticipantAuditSink auditSink) : IKrptTriggerHandler
{
    public const string Domain = "PARTICIPANT";

    public abstract string TriggerId { get; }

    public async Task<KrptDispatchResult> HandleAsync(KrptEnvelope envelope, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(envelope);
        ct.ThrowIfCancellationRequested();
        var triggerId = TriggerId;

        if (!registry.TryGet(triggerId, out var spec) || spec.Domain != Domain)
            return KrptDispatchResult.Refuse(triggerId, string.Empty, KrptRefusalReason.UnknownTrigger,
                "NOT_A_PARTICIPANT_TRIGGER");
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

        var participant = envelope.EntityId;
        var status =
            string.IsNullOrEmpty(participant) ? "PARTICIPANT_REFERENCE_MISSING"
            : string.IsNullOrEmpty(envelope.OrganizationId) ? "TENANT_MISSING"
            // Admitting a participant is a decision about who may move money through the platform;
            // an unsourced claim cannot be told apart from one this process invented.
            : string.IsNullOrEmpty(envelope.SourceSystem) ? "SOURCE_SYSTEM_MISSING"
            : "PARTICIPANT_EVENT_RECORDED";
        var accepted = status == "PARTICIPANT_EVENT_RECORDED";
        var shape = KrptChainEvidence.DescribeShape(participant);

        await PublishAsync(envelope, accepted, status, shape, ct);

        if (!accepted)
            return KrptDispatchResult.Refuse(triggerId, envelope.CorrelationId,
                KrptRefusalReason.EvidenceMismatch, status);

        var detail = JsonSerializer.Serialize(new
        {
            status,
            domain = Domain,
            participantReference = KrptPii.Reference(participant),
            referenceShape = shape,
            sourceSystem = envelope.SourceSystem,
            externalReferenceShapes = envelope.ExternalSystemReferences
                .Select(KrptChainEvidence.DescribeShape).ToArray(),
            participantOnboardedByHandler = false,
            participantSuspendedByHandler = false,
            participantOffboardedByHandler = false,
            dueDiligenceCompleted = false,
            legalReviewCompleted = false,
            technicalReviewCompleted = false,
            sanctionsScreened = false,
            financialStateChanged = false,
            externalAuthorityVerified = false,
        });
        AssertNoRawSubject(detail, envelope);
        AssertReportsNoMeasuredFigure(detail, triggerId);
        KrptPii.AssertNoRawSubject(detail, envelope);
        KrptChainEvidence.AssertMakesNoAnchorClaim(detail, triggerId);
        return KrptDispatchResult.Ran(triggerId, envelope.CorrelationId) with { Detail = detail };
    }

    private async Task PublishAsync(KrptEnvelope envelope, bool accepted, string status,
        string shape, CancellationToken ct)
    {
        var audit = new KrptParticipantAudit(
            EventName(accepted ? "completed" : "refused"), envelope.CorrelationId, envelope.CausationId,
            TriggerId, envelope.OrganizationId ?? string.Empty,
            KrptPii.Reference(envelope.EntityId), shape, DateTimeOffset.UtcNow, status);
        var serialized = JsonSerializer.Serialize(audit);
        AssertNoRawSubject(serialized, envelope);
        AssertReportsNoMeasuredFigure(serialized, TriggerId);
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
            throw new OperationCanceledException("Participant observation cancelled.", ct);
        }
        catch (OperationCanceledException) when (KrptAuditDelivery.IsBoundExpiry(deadline.Token, ct))
        {
            throw KrptAuditDelivery.Timeout("Participant audit delivery");
        }
        catch (Exception)
        {
            throw new InvalidOperationException("Participant audit delivery unconfirmed.");
        }
    }

    /// <summary>
    /// Fail-closed: throws when a raw participant identifier survives into a payload. A participant
    /// is an institution and often a named individual, so only the <see cref="KrptPii.Reference"/>
    /// pseudonym may be emitted.
    ///
    /// Separate from <see cref="KrptPii.AssertNoRawSubject"/>, which engages only for
    /// dataClassification PII; several triggers here are RESTRICTED rather than PII.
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
                    $"Refusing to emit a participant audit for '{envelope.TriggerId}': the payload " +
                    $"contains the raw value of '{field}'. Publish " +
                    $"KrptPii.Reference({field}) instead.");
            }
        }
    }

    /// <summary>
    /// Fail-closed: throws when a payload carries a figure this handler did not measure. Rejecting
    /// <see cref="JsonValueKind.Number"/> outright matters because a digit-matching regex also
    /// matches the digits inside a timestamp.
    /// </summary>
    public static void AssertReportsNoMeasuredFigure(string? payload, string triggerId)
    {
        if (string.IsNullOrEmpty(payload))
        {
            return;
        }

        using var document = JsonDocument.Parse(payload);
        Inspect(document.RootElement, triggerId);
    }

    private static readonly HashSet<string> AssessedFactNames = new(StringComparer.OrdinalIgnoreCase)
    {
        "riskscore", "riskrating", "creditlimit", "exposurelimit", "sanctionsmatch",
        "duediligencescore", "pepmatch", "adversemedia",
    };

    private static void Inspect(JsonElement element, string triggerId)
    {
        switch (element.ValueKind)
        {
            case JsonValueKind.Number:
                throw new InvalidOperationException(
                    $"Refusing to emit a participant record for '{triggerId}': the payload carries a " +
                    "numeric value. Nothing in the envelope substantiates a score, rating or limit, " +
                    "so none may be republished as KoreNet's own assessment.");
            case JsonValueKind.Object:
                foreach (var property in element.EnumerateObject())
                {
                    if (AssessedFactNames.Contains(property.Name))
                    {
                        throw new InvalidOperationException(
                            $"Refusing to emit a participant record for '{triggerId}': the payload names " +
                            $"'{property.Name}', which asserts a screening or credit finding this handler " +
                            "has not made. Record that a finding was reported, and by which source system.");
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

    /// <summary>`KRPT.PARTICIPANT.DUE_DILIGENCE` -> `krpt.participant.due_diligence.completed`.</summary>
    private string EventName(string outcome) =>
        string.Concat("krpt.participant.", TriggerId.AsSpan("KRPT.PARTICIPANT.".Length), ".", outcome)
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
