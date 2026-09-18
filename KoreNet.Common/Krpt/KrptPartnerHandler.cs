using System.Text.Json;

namespace KoreNet.Common.Krpt;

public sealed record KrptPartnerAudit(
    string EventType, string CorrelationId, string? CausationId, string TriggerId,
    string OrganizationId, string PartnerReference, string ReferenceShape,
    DateTimeOffset TimestampUtc, string Status);

public interface IKrptPartnerAuditSink
{
    Task PublishAsync(KrptPartnerAudit audit, CancellationToken ct);
}

/// <summary>
/// Shared behaviour for the PARTNER domain. Abstract so it declares no canonical identity; each
/// trigger gets a concrete handler in KrptPartnerTriggerHandlers.
///
/// This is the commercial onboarding ladder: LEGAL carries LEGAL_AUTHORITY at CRITICAL risk,
/// PILOT is CONTROLLED_EXECUTION, ACTIVATE is LIVE_EXECUTION at CRITICAL risk, and SUSPEND is an
/// EMERGENCY_STOP command. KoreNet.Common is a leaf project with no partner registry, no KYC or KYB
/// provider, no certification authority and no RPC, so a handler here can neither activate a
/// partner nor suspend one. Each accepts only <see cref="KrptExecutionMode.Validate"/> and records
/// that a partner event was reported by something else.
///
/// KYC, KYB, LEGAL and CERTIFICATION are the dangerous ones to read casually: each names a check
/// somebody is entitled to rely on. This process performed none of them, so every result carries
/// the corresponding completed flag false, and LEGAL additionally carries
/// legalAuthorityVerified=false - an authorization tier in the envelope is a claim about the
/// caller, not evidence that a legal authority reviewed anything.
/// </summary>
public abstract class KrptPartnerHandlerBase(
    KrptTriggerRegistry registry, IKrptPartnerAuditSink auditSink) : IKrptTriggerHandler
{
    public const string Domain = "PARTNER";

    public abstract string TriggerId { get; }

    public async Task<KrptDispatchResult> HandleAsync(KrptEnvelope envelope, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(envelope);
        ct.ThrowIfCancellationRequested();
        var triggerId = TriggerId;

        if (!registry.TryGet(triggerId, out var spec) || spec.Domain != Domain)
            return KrptDispatchResult.Refuse(triggerId, string.Empty, KrptRefusalReason.UnknownTrigger,
                "NOT_A_PARTNER_TRIGGER");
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

        var partner = envelope.EntityId;
        var status =
            string.IsNullOrEmpty(partner) ? "PARTNER_REFERENCE_MISSING"
            : string.IsNullOrEmpty(envelope.OrganizationId) ? "TENANT_MISSING"
            // Activating a partner decides who may transact through the platform; an unsourced
            // claim cannot be told apart from one this process invented.
            : string.IsNullOrEmpty(envelope.SourceSystem) ? "SOURCE_SYSTEM_MISSING"
            : "PARTNER_EVENT_RECORDED";
        var accepted = status == "PARTNER_EVENT_RECORDED";
        var shape = KrptChainEvidence.DescribeShape(partner);

        await PublishAsync(envelope, accepted, status, shape, ct);

        if (!accepted)
            return KrptDispatchResult.Refuse(triggerId, envelope.CorrelationId,
                KrptRefusalReason.EvidenceMismatch, status);

        var detail = JsonSerializer.Serialize(new
        {
            status,
            domain = Domain,
            partnerReference = KrptPii.Reference(partner),
            referenceShape = shape,
            sourceSystem = envelope.SourceSystem,
            externalReferenceShapes = envelope.ExternalSystemReferences
                .Select(KrptChainEvidence.DescribeShape).ToArray(),
            kycCompleted = false,
            kybCompleted = false,
            legalReviewCompleted = false,
            legalAuthorityVerified = false,
            technicalReviewCompleted = false,
            certificationIssuedByHandler = false,
            partnerActivatedByHandler = false,
            partnerSuspendedByHandler = false,
            partnerOffboardedByHandler = false,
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
        var audit = new KrptPartnerAudit(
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
            throw new OperationCanceledException("Partner observation cancelled.", ct);
        }
        catch (OperationCanceledException) when (KrptAuditDelivery.IsBoundExpiry(deadline.Token, ct))
        {
            throw KrptAuditDelivery.Timeout("Partner audit delivery");
        }
        catch (Exception)
        {
            throw new InvalidOperationException("Partner audit delivery unconfirmed.");
        }
    }

    /// <summary>
    /// Fail-closed: throws when a raw partner identifier survives into a payload. A partner is a
    /// company and its KYC subject is a named person, so only the <see cref="KrptPii.Reference"/>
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
                    $"Refusing to emit a partner audit for '{envelope.TriggerId}': the payload " +
                    $"contains the raw value of '{field}'. Publish KrptPii.Reference({field}) instead.");
            }
        }
    }

    /// <summary>
    /// Fail-closed: throws when a payload carries a finding this handler did not make. Rejecting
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
        "riskscore", "riskrating", "kycscore", "kybscore", "sanctionsmatch", "pepmatch",
        "adversemedia", "certificationlevel", "creditlimit", "beneficialownershippercentage",
    };

    private static void Inspect(JsonElement element, string triggerId)
    {
        switch (element.ValueKind)
        {
            case JsonValueKind.Number:
                throw new InvalidOperationException(
                    $"Refusing to emit a partner record for '{triggerId}': the payload carries a " +
                    "numeric value. Nothing in the envelope substantiates a score, rating or ownership " +
                    "percentage, so none may be republished as KoreNet's own assessment.");
            case JsonValueKind.Object:
                foreach (var property in element.EnumerateObject())
                {
                    if (AssessedFactNames.Contains(property.Name))
                    {
                        throw new InvalidOperationException(
                            $"Refusing to emit a partner record for '{triggerId}': the payload names " +
                            $"'{property.Name}', which asserts a screening or certification finding this " +
                            "handler has not made. Record that a finding was reported, and by which " +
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

    /// <summary>`KRPT.PARTNER.ACTIVATE` -> `krpt.partner.activate.completed`.</summary>
    private string EventName(string outcome) =>
        string.Concat("krpt.partner.", TriggerId.AsSpan("KRPT.PARTNER.".Length), ".", outcome)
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
