using System.Text.Json;

namespace KoreNet.Common.Krpt;

public sealed record KrptTreatyAudit(
    string EventType, string CorrelationId, string? CausationId, string TriggerId,
    string OrganizationId, string SubjectReference, string ReferenceShape,
    DateTimeOffset TimestampUtc, string Status);

public interface IKrptTreatyAuditSink
{
    Task PublishAsync(KrptTreatyAudit audit, CancellationToken ct);
}

/// <summary>
/// Shared behaviour for the TREATY domain. Abstract so it declares no canonical identity; each
/// trigger gets a concrete handler in KrptTreatyTriggerHandlers.
///
/// A legal instrument registry at CRITICAL risk under LEGAL_AUTHORITY, and the only domain so far
/// that sets <c>requiresExternalAuthority</c>: an instrument is signed, ratified or brought into
/// force by an outside legal authority, never by this process. Not one of the eight triggers
/// declares VALIDATE, so every one of them refuses the mode it declares - this handler records
/// that a treaty event was reported and nothing else.
///
/// The domain-specific hazard is a fabricated legal fact. The catalog says instruments carry
/// jurisdiction, governing law, signature evidence and effective dates, so a payload asserting an
/// instrument is signed, enforceable or in force under some law is refused outright: KoreNet has
/// no legal authority, and an IMMUTABLE_EVIDENCE audit record is the worst possible place for a
/// legal claim nobody made.
/// </summary>
public abstract class KrptTreatyHandlerBase(
    KrptTriggerRegistry registry, IKrptTreatyAuditSink auditSink) : IKrptTriggerHandler
{
    public const string Domain = "TREATY";

    public abstract string TriggerId { get; }

    public async Task<KrptDispatchResult> HandleAsync(KrptEnvelope envelope, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(envelope);
        ct.ThrowIfCancellationRequested();
        var triggerId = TriggerId;

        if (!registry.TryGet(triggerId, out var spec) || spec.Domain != Domain)
            return KrptDispatchResult.Refuse(triggerId, string.Empty, KrptRefusalReason.UnknownTrigger,
                "NOT_A_TREATY_TRIGGER");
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
            // Reporting an instrument signed or ratified is a claim about a legal act by a named
            // authority; unsourced, it cannot be told apart from one this process invented, and the
            // catalog requires an external authority for exactly that reason.
            : string.IsNullOrEmpty(envelope.SourceSystem) ? "SOURCE_SYSTEM_MISSING"
            : "TREATY_EVENT_RECORDED";
        var accepted = status == "TREATY_EVENT_RECORDED";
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
            draftedByHandler = false,
            reviewedByHandler = false,
            approvalGrantedByHandler = false,
            signedByHandler = false,
            ratifiedByHandler = false,
            broughtIntoForceByHandler = false,
            suspendedByHandler = false,
            terminatedByHandler = false,
            legalAuthorityVerified = false,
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
        var audit = new KrptTreatyAudit(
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
            throw new OperationCanceledException("Treaty observation cancelled.", ct);
        }
        catch (OperationCanceledException) when (KrptAuditDelivery.IsBoundExpiry(deadline.Token, ct))
        {
            throw KrptAuditDelivery.Timeout("Treaty audit delivery");
        }
        catch (Exception)
        {
            throw new InvalidOperationException("Treaty audit delivery unconfirmed.");
        }
    }

    /// <summary>
    /// Fail-closed: throws when a raw party or signatory identifier survives into a payload. Only
    /// the <see cref="KrptPii.Reference"/> pseudonym may be emitted. APPROVAL is HUMAN_APPROVAL and
    /// DRAFT and REVIEW are OPERATOR triggers, so the actor is a named person.
    ///
    /// Separate from <see cref="KrptPii.AssertNoRawSubject"/>, which engages only for
    /// dataClassification PII; every trigger here is RESTRICTED.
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
                    $"Refusing to emit a treaty audit for '{envelope.TriggerId}': the payload contains " +
                    $"the raw value of '{field}'. Publish KrptPii.Reference({field}) instead.");
            }
        }
    }

    /// <summary>
    /// Fail-closed: throws when a payload asserts a legal fact nobody here established, or carries a
    /// figure this handler did not compute. Rejecting <see cref="JsonValueKind.Number"/> outright
    /// matters because a digit-matching regex also matches the digits inside a timestamp - and an
    /// effective date expressed as a number is still an assertion about when an instrument binds.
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

    private static readonly HashSet<string> LegalFactNames = new(StringComparer.OrdinalIgnoreCase)
    {
        "governinglaw", "jurisdiction", "signaturevalid", "signatureevidence", "signatorycapacity",
        "effectivedate", "ratificationdate", "legalopinion", "enforceable", "bindingstatus",
        "inforce", "treatystatus", "amendmenthistory", "authority",
    };

    private static readonly HashSet<string> TreatyMeasurementNames = new(StringComparer.OrdinalIgnoreCase)
    {
        "version", "partycount", "amendmentcount", "termmonths", "noticeperiod",
    };

    private static void Inspect(JsonElement element, string triggerId)
    {
        switch (element.ValueKind)
        {
            case JsonValueKind.Number:
                throw new InvalidOperationException(
                    $"Refusing to emit a treaty record for '{triggerId}': the payload carries a numeric " +
                    "value. Nothing in the envelope substantiates a version, a term or an effective " +
                    "date, so none may be republished as KoreNet's own.");
            case JsonValueKind.Object:
                foreach (var property in element.EnumerateObject())
                {
                    if (LegalFactNames.Contains(property.Name))
                    {
                        throw new InvalidOperationException(
                            $"Refusing to emit a treaty record for '{triggerId}': the payload names " +
                            $"'{property.Name}', which asserts a legal fact about an instrument that no " +
                            "part of this path established. The catalog requires an external legal " +
                            "authority; record that the event was reported, and by which source system.");
                    }

                    if (TreatyMeasurementNames.Contains(property.Name))
                    {
                        throw new InvalidOperationException(
                            $"Refusing to emit a treaty record for '{triggerId}': the payload names " +
                            $"'{property.Name}', which asserts a registry figure this handler has not " +
                            "computed. Record that a figure was reported, and by which source system.");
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

    /// <summary>`KRPT.TREATY.RATIFY` -> `krpt.treaty.ratify.completed`.</summary>
    private string EventName(string outcome) =>
        string.Concat("krpt.treaty.", TriggerId.AsSpan("KRPT.TREATY.".Length), ".", outcome).ToLowerInvariant();

    private static bool MatchesSpec(KrptEnvelope envelope, KrptTriggerSpec spec) =>
        envelope.Domain == spec.Domain &&
        envelope.Kind == spec.Kind &&
        envelope.Risk == spec.Risk &&
        envelope.Authorization == spec.Authorization &&
        envelope.Boundary == spec.Boundary &&
        envelope.AuditClassification == spec.AuditClassification &&
        envelope.DataClassification == spec.DataClassification;
}
