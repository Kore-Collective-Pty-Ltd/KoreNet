using System.Text.Json;

namespace KoreNet.Common.Krpt;

public sealed record KrptCertAudit(
    string EventType, string CorrelationId, string? CausationId, string TriggerId,
    string OrganizationId, string SubjectReference, string ReferenceShape,
    DateTimeOffset TimestampUtc, string Status);

public interface IKrptCertAuditSink
{
    Task PublishAsync(KrptCertAudit audit, CancellationToken ct);
}

/// <summary>
/// Shared behaviour for the CERT certification domain. Abstract so it declares no canonical
/// identity; each trigger gets a concrete handler in KrptCertTriggerHandlers.
///
/// The catalog states the domain's invariant outright: "an internal certificate is never labelled
/// regulatory". A certificate this engine issues is KoreNet's own attestation; describing it as
/// regulatory would borrow an authority no part of this system holds. Every result therefore
/// publishes certificateLabelledRegulatory=false, and the guard below refuses any payload that
/// tries to attach that label.
///
/// The distinction is easy to blur because the audit records themselves ARE auditClassification
/// REGULATED - that is a statement about how the record must be retained, not about the standing
/// of the certificate it describes. The two are deliberately kept apart.
///
/// KoreNet.Common is a leaf project with no certificate store, no scoring engine and no issuing
/// authority, so nothing here issues, approves, rejects or renews anything. All seven triggers
/// accept VALIDATE and refuse the modes they declare, including PROPOSE: a proposal is a record
/// somebody else must act on, and creating one is not this handler's to do.
/// </summary>
public abstract class KrptCertHandlerBase(
    KrptTriggerRegistry registry, IKrptCertAuditSink auditSink) : IKrptTriggerHandler
{
    public const string Domain = "CERT";

    public abstract string TriggerId { get; }

    public async Task<KrptDispatchResult> HandleAsync(KrptEnvelope envelope, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(envelope);
        ct.ThrowIfCancellationRequested();
        var triggerId = TriggerId;

        if (!registry.TryGet(triggerId, out var spec) || spec.Domain != Domain)
            return KrptDispatchResult.Refuse(triggerId, string.Empty, KrptRefusalReason.UnknownTrigger,
                "NOT_A_CERT_TRIGGER");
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
            // Which engine reported the certification step is the whole weight of the record.
            // Unsourced, an APPROVE entry cannot be told apart from one this process invented -
            // and that entry is what a holder would later present as their certification.
            : string.IsNullOrEmpty(envelope.SourceSystem) ? "SOURCE_SYSTEM_MISSING"
            : "CERTIFICATION_EVENT_RECORDED";
        var accepted = status == "CERTIFICATION_EVENT_RECORDED";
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
            certificateIssuedByHandler = false,
            certificateApprovedByHandler = false,
            certificateRejectedByHandler = false,
            certificateRenewedByHandler = false,
            scoreComputedByHandler = false,
            humanApprovalVerified = false,
            certificateLabelledRegulatory = false,
        });
        AssertNoRawSubject(detail, envelope);
        AssertCertifiesNothing(detail, triggerId);
        KrptPii.AssertNoRawSubject(detail, envelope);
        KrptChainEvidence.AssertMakesNoAnchorClaim(detail, triggerId);
        return KrptDispatchResult.Ran(triggerId, envelope.CorrelationId) with { Detail = detail };
    }

    private async Task PublishAsync(KrptEnvelope envelope, bool accepted, string status,
        string shape, CancellationToken ct)
    {
        var audit = new KrptCertAudit(
            EventName(accepted ? "completed" : "refused"), envelope.CorrelationId, envelope.CausationId,
            TriggerId, envelope.OrganizationId ?? string.Empty,
            KrptPii.Reference(envelope.EntityId), shape, DateTimeOffset.UtcNow, status);
        var serialized = JsonSerializer.Serialize(audit);
        AssertNoRawSubject(serialized, envelope);
        AssertCertifiesNothing(serialized, TriggerId);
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
            throw new OperationCanceledException("Certification observation cancelled.", ct);
        }
        catch (OperationCanceledException) when (KrptAuditDelivery.IsBoundExpiry(deadline.Token, ct))
        {
            throw KrptAuditDelivery.Timeout("Certification audit delivery");
        }
        catch (Exception)
        {
            throw new InvalidOperationException("Certification audit delivery unconfirmed.");
        }
    }

    /// <summary>
    /// Fail-closed: throws when a raw applicant or certificate identifier survives into a payload.
    /// Only the <see cref="KrptPii.Reference"/> pseudonym may be emitted.
    ///
    /// Separate from <see cref="KrptPii.AssertNoRawSubject"/>, which engages only for
    /// dataClassification PII; this domain is INTERNAL, yet naming the party a certification was
    /// refused to is exactly what a REGULATED record should not disclose in passing.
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
                    $"Refusing to emit a certification audit for '{envelope.TriggerId}': the payload " +
                    $"contains the raw value of '{field}'. Publish KrptPii.Reference({field}) instead.");
            }
        }
    }

    /// <summary>
    /// Fail-closed: throws when a payload states a certification outcome this process did not
    /// decide, labels the certificate regulatory, or reports a figure it did not compute.
    /// Rejecting <see cref="JsonValueKind.Number"/> outright matters because a certification score
    /// is a bare number, and a name-based guard would also match the digits inside a timestamp.
    /// </summary>
    public static void AssertCertifiesNothing(string? payload, string triggerId)
    {
        if (string.IsNullOrEmpty(payload))
        {
            return;
        }

        using var document = JsonDocument.Parse(payload);
        Inspect(document.RootElement, triggerId);
    }

    private static readonly HashSet<string> CertMeasurementNames = new(StringComparer.OrdinalIgnoreCase)
    {
        "score", "scorevalue", "certcount", "validitydays", "expirydays",
        "renewalcount", "thresholdvalue", "rating", "weighting",
    };

    /// <summary>The domain's own invariant: an internal certificate is never labelled regulatory.</summary>
    private static readonly HashSet<string> CertAuthorityNames = new(StringComparer.OrdinalIgnoreCase)
    {
        "regulatory", "regulatorycertificate", "officialcertificate", "accredited",
        "recognised", "recognized", "statutory", "licensed",
    };

    private static readonly HashSet<string> CertOutcomeNames = new(StringComparer.OrdinalIgnoreCase)
    {
        "certified", "approved", "rejected", "renewed", "expired", "issued", "valid",
        "scored", "passed", "failed", "certificatestatus", "decision",
    };

    private static void Inspect(JsonElement element, string triggerId)
    {
        switch (element.ValueKind)
        {
            case JsonValueKind.Number:
                throw new InvalidOperationException(
                    $"Refusing to emit a certification record for '{triggerId}': the payload carries a " +
                    "numeric value. Nothing in the envelope substantiates a certification score, a " +
                    "validity period or a rating, so none may be republished as KoreNet's own.");
            case JsonValueKind.Object:
                foreach (var property in element.EnumerateObject())
                {
                    if (CertAuthorityNames.Contains(property.Name))
                    {
                        throw new InvalidOperationException(
                            $"Refusing to emit a certification record for '{triggerId}': the payload " +
                            $"names '{property.Name}', which labels the certificate with an authority " +
                            "KoreNet does not hold. The catalog is explicit that an internal " +
                            "certificate is never labelled regulatory; the audit record being " +
                            "REGULATED describes how it is retained, not the standing of the " +
                            "certificate it describes.");
                    }

                    if (CertOutcomeNames.Contains(property.Name))
                    {
                        throw new InvalidOperationException(
                            $"Refusing to emit a certification record for '{triggerId}': the payload " +
                            $"names '{property.Name}', which states a certification outcome nothing in " +
                            "this path decided. KRPT.CERT.APPROVE runs under HUMAN_APPROVAL, and a " +
                            "recorded approval would later be presented as the certification itself.");
                    }

                    if (CertMeasurementNames.Contains(property.Name))
                    {
                        throw new InvalidOperationException(
                            $"Refusing to emit a certification record for '{triggerId}': the payload " +
                            $"names '{property.Name}', which asserts a figure this handler has not " +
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

    /// <summary>`KRPT.CERT.APPROVE` -> `krpt.cert.approve.completed`.</summary>
    private string EventName(string outcome) =>
        string.Concat("krpt.cert.", TriggerId.AsSpan("KRPT.CERT.".Length), ".", outcome)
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
