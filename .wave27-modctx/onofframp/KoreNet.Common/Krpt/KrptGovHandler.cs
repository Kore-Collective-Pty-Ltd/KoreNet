using System.Text.Json;

namespace KoreNet.Common.Krpt;

public sealed record KrptGovAudit(
    string EventType, string CorrelationId, string? CausationId, string TriggerId,
    string OrganizationId, string SubjectReference, string ReferenceShape,
    DateTimeOffset TimestampUtc, string Status);

public interface IKrptGovAuditSink
{
    Task PublishAsync(KrptGovAudit audit, CancellationToken ct);
}

/// <summary>
/// Shared behaviour for the GOV domain. Abstract so it declares no canonical identity; each
/// trigger gets a concrete handler in KrptGovTriggerHandlers.
///
/// Governance decides who may do what, which is why nothing here decides anything. The domain runs
/// at QUORUM under APPROVAL_REQUIRED, DELEGATE and REVOKE are CRITICAL, and EMERGENCY_ACTION is a
/// COMMAND declared at <see cref="KrptExecutionMode.EmergencyStop"/> - a handler that accepted its
/// declared mode would be claiming to have halted the platform. Not one of the eight triggers
/// declares VALIDATE, so every one of them refuses the mode it declares.
///
/// The domain-specific hazard is an authority claim. The catalog attaches "No automatic authority
/// escalation. Rule 0.16." to DELEGATE, so a payload asserting authority was granted, delegated or
/// escalated is refused outright: an IMMUTABLE_EVIDENCE record saying someone gained authority is
/// the one artefact that could later be read as the grant itself.
/// </summary>
public abstract class KrptGovHandlerBase(
    KrptTriggerRegistry registry, IKrptGovAuditSink auditSink) : IKrptTriggerHandler
{
    public const string Domain = "GOV";

    public abstract string TriggerId { get; }

    public async Task<KrptDispatchResult> HandleAsync(KrptEnvelope envelope, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(envelope);
        ct.ThrowIfCancellationRequested();
        var triggerId = TriggerId;

        if (!registry.TryGet(triggerId, out var spec) || spec.Domain != Domain)
            return KrptDispatchResult.Refuse(triggerId, string.Empty, KrptRefusalReason.UnknownTrigger,
                "NOT_A_GOV_TRIGGER");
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
            // Reporting a vote cast or an authority delegated is a claim about who now holds power;
            // unsourced, it cannot be told apart from one this process invented.
            : string.IsNullOrEmpty(envelope.SourceSystem) ? "SOURCE_SYSTEM_MISSING"
            : "GOVERNANCE_EVENT_RECORDED";
        var accepted = status == "GOVERNANCE_EVENT_RECORDED";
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
            externalReferenceShapes = envelope.ExternalSystemReferences
                .Select(KrptChainEvidence.DescribeShape).ToArray(),
            proposalRaisedByHandler = false,
            voteCastByHandler = false,
            decisionReachedByHandler = false,
            authorityDelegatedByHandler = false,
            authorityRevokedByHandler = false,
            emergencyActionTakenByHandler = false,
            quorumEvaluatedByHandler = false,
            authorityEscalated = false,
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
        var audit = new KrptGovAudit(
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
            throw new OperationCanceledException("Governance observation cancelled.", ct);
        }
        catch (OperationCanceledException) when (KrptAuditDelivery.IsBoundExpiry(deadline.Token, ct))
        {
            throw KrptAuditDelivery.Timeout("Governance audit delivery");
        }
        catch (Exception)
        {
            throw new InvalidOperationException("Governance audit delivery unconfirmed.");
        }
    }

    /// <summary>
    /// Fail-closed: throws when a raw voter, delegate or proposer identifier survives into a
    /// payload. Only the <see cref="KrptPii.Reference"/> pseudonym may be emitted.
    ///
    /// Separate from <see cref="KrptPii.AssertNoRawSubject"/>, which engages only for
    /// dataClassification PII; this domain is INTERNAL, yet who voted which way is exactly the
    /// thing a governance record should not casually disclose.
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
                    $"Refusing to emit a governance audit for '{envelope.TriggerId}': the payload " +
                    $"contains the raw value of '{field}'. Publish KrptPii.Reference({field}) instead.");
            }
        }
    }

    /// <summary>
    /// Fail-closed: throws when a payload asserts an authority this process did not grant, or a
    /// tally it did not count. Rejecting <see cref="JsonValueKind.Number"/> outright matters
    /// because a digit-matching regex also matches the digits inside a timestamp - and a vote count
    /// is just a number.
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

    private static readonly HashSet<string> GovernanceMeasurementNames = new(StringComparer.OrdinalIgnoreCase)
    {
        "votecount", "tally", "quorum", "threshold", "weight", "votingpower", "turnout", "majority",
    };

    private static readonly HashSet<string> AuthorityClaimNames = new(StringComparer.OrdinalIgnoreCase)
    {
        "authoritygranted", "delegatedauthority", "escalatedto", "grantedrole", "grantedscope",
        "privilegegranted", "quorumreached", "voteresult", "newauthority",
    };

    private static void Inspect(JsonElement element, string triggerId)
    {
        switch (element.ValueKind)
        {
            case JsonValueKind.Number:
                throw new InvalidOperationException(
                    $"Refusing to emit a governance record for '{triggerId}': the payload carries a " +
                    "numeric value. Nothing in the envelope substantiates a tally, a quorum or a " +
                    "voting weight, so none may be republished as KoreNet's own.");
            case JsonValueKind.Object:
                foreach (var property in element.EnumerateObject())
                {
                    if (AuthorityClaimNames.Contains(property.Name))
                    {
                        throw new InvalidOperationException(
                            $"Refusing to emit a governance record for '{triggerId}': the payload names " +
                            $"'{property.Name}', which asserts an authority nothing in this path granted. " +
                            "The catalog attaches 'No automatic authority escalation. Rule 0.16.' to " +
                            "DELEGATE, and an immutable record of a grant could later be read as the " +
                            "grant itself.");
                    }

                    if (GovernanceMeasurementNames.Contains(property.Name))
                    {
                        throw new InvalidOperationException(
                            $"Refusing to emit a governance record for '{triggerId}': the payload names " +
                            $"'{property.Name}', which asserts a count this handler has not performed. " +
                            "Record that a figure was reported, and by which source system.");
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

    /// <summary>`KRPT.GOV.EMERGENCY_ACTION` -> `krpt.gov.emergency_action.completed`.</summary>
    private string EventName(string outcome) =>
        string.Concat("krpt.gov.", TriggerId.AsSpan("KRPT.GOV.".Length), ".", outcome).ToLowerInvariant();

    private static bool MatchesSpec(KrptEnvelope envelope, KrptTriggerSpec spec) =>
        envelope.Domain == spec.Domain &&
        envelope.Kind == spec.Kind &&
        envelope.Risk == spec.Risk &&
        envelope.Authorization == spec.Authorization &&
        envelope.Boundary == spec.Boundary &&
        envelope.AuditClassification == spec.AuditClassification &&
        envelope.DataClassification == spec.DataClassification;
}
