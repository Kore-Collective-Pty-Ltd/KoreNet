using System.Text.Json;

namespace KoreNet.Common.Krpt;

public sealed record KrptUvAudit(
    string EventType, string CorrelationId, string? CausationId, string TriggerId,
    string OrganizationId, string SubjectReference, string ReferenceShape,
    DateTimeOffset TimestampUtc, string Status);

public interface IKrptUvAuditSink
{
    Task PublishAsync(KrptUvAudit audit, CancellationToken ct);
}

/// <summary>
/// Shared behaviour for the Universal Verification domain. Abstract so it declares no canonical
/// identity; each trigger gets a concrete handler in KrptUvTriggerHandlers.
///
/// The catalog states the domain's invariant outright: "UV is evidence verification, never an
/// authority generator." That sentence is the whole design. A UV record saying a source was
/// verified, a crosscheck passed or quorum was reached does not describe an authority - it
/// becomes one, because the next reader has no way to tell a recorded verification from a
/// performed one. This handler therefore records that a verification event was reported, names
/// the system that reported it, and asserts nothing about the outcome.
///
/// All eight triggers accept VALIDATE. SOURCE_FOUND declares OBSERVE, but the dispatcher
/// short-circuits OBSERVE mode before any handler is reached, and the spec-level OBSERVE gate
/// applies only to COMMAND triggers - SOURCE_FOUND is a WORKFLOW - so it is still reachable
/// under VALIDATE. One rule, "accept VALIDATE", covers the whole domain.
///
/// The domain carries auditClassification FINANCIAL at HIGH risk throughout, which is why the
/// numeric guard below is absolute rather than name-based: a quorum size and a confidence score
/// are both just numbers.
/// </summary>
public abstract class KrptUvHandlerBase(
    KrptTriggerRegistry registry, IKrptUvAuditSink auditSink) : IKrptTriggerHandler
{
    public const string Domain = "UV";

    public abstract string TriggerId { get; }

    public async Task<KrptDispatchResult> HandleAsync(KrptEnvelope envelope, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(envelope);
        ct.ThrowIfCancellationRequested();
        var triggerId = TriggerId;

        if (!registry.TryGet(triggerId, out var spec) || spec.Domain != Domain)
            return KrptDispatchResult.Refuse(triggerId, string.Empty, KrptRefusalReason.UnknownTrigger,
                "NOT_A_UV_TRIGGER");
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
            // Which system found or checked the evidence is the entire weight of a verification
            // record. Unsourced, it cannot be told apart from an assertion this process invented,
            // which is exactly the authority the domain forbids generating.
            : string.IsNullOrEmpty(envelope.SourceSystem) ? "SOURCE_SYSTEM_MISSING"
            : "VERIFICATION_EVENT_RECORDED";
        var accepted = status == "VERIFICATION_EVENT_RECORDED";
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
            sourceVerifiedByHandler = false,
            crosscheckPerformedByHandler = false,
            quorumEvaluatedByHandler = false,
            evidenceAuthenticatedByHandler = false,
            authorityGrantedByHandler = false,
            externalSourceContacted = false,
        });
        AssertNoRawSubject(detail, envelope);
        AssertGeneratesNoAuthority(detail, triggerId);
        KrptPii.AssertNoRawSubject(detail, envelope);
        KrptChainEvidence.AssertMakesNoAnchorClaim(detail, triggerId);
        return KrptDispatchResult.Ran(triggerId, envelope.CorrelationId) with { Detail = detail };
    }

    private async Task PublishAsync(KrptEnvelope envelope, bool accepted, string status,
        string shape, CancellationToken ct)
    {
        var audit = new KrptUvAudit(
            EventName(accepted ? "completed" : "refused"), envelope.CorrelationId, envelope.CausationId,
            TriggerId, envelope.OrganizationId ?? string.Empty,
            KrptPii.Reference(envelope.EntityId), shape, DateTimeOffset.UtcNow, status);
        var serialized = JsonSerializer.Serialize(audit);
        AssertNoRawSubject(serialized, envelope);
        AssertGeneratesNoAuthority(serialized, TriggerId);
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
            throw new OperationCanceledException("Verification observation cancelled.", ct);
        }
        catch (OperationCanceledException) when (KrptAuditDelivery.IsBoundExpiry(deadline.Token, ct))
        {
            throw KrptAuditDelivery.Timeout("Verification audit delivery");
        }
        catch (Exception)
        {
            throw new InvalidOperationException("Verification audit delivery unconfirmed.");
        }
    }

    /// <summary>
    /// Fail-closed: throws when a raw subject or attesting-party identifier survives into a
    /// payload. Only the <see cref="KrptPii.Reference"/> pseudonym may be emitted.
    ///
    /// Separate from <see cref="KrptPii.AssertNoRawSubject"/>, which engages only for
    /// dataClassification PII; this domain is INTERNAL, yet naming the party whose evidence was
    /// checked is precisely what a verification record should not disclose in passing.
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
                    $"Refusing to emit a verification audit for '{envelope.TriggerId}': the payload " +
                    $"contains the raw value of '{field}'. Publish KrptPii.Reference({field}) instead.");
            }
        }
    }

    /// <summary>
    /// Fail-closed: throws when a payload asserts a verification outcome this process did not
    /// establish, or a figure it did not measure. This is the guard that keeps the domain to its
    /// stated invariant - evidence verification, never an authority generator.
    ///
    /// Rejecting <see cref="JsonValueKind.Number"/> outright matters because a quorum size, a
    /// source count and a confidence score are all just numbers, and a digit-matching regex would
    /// also match the digits inside a timestamp.
    /// </summary>
    public static void AssertGeneratesNoAuthority(string? payload, string triggerId)
    {
        if (string.IsNullOrEmpty(payload))
        {
            return;
        }

        using var document = JsonDocument.Parse(payload);
        Inspect(document.RootElement, triggerId);
    }

    private static readonly HashSet<string> UvMeasurementNames = new(StringComparer.OrdinalIgnoreCase)
    {
        "sourcecount", "quorumsize", "quorumthreshold", "matchcount", "confidencescore",
        "agreementratio", "ttlseconds", "expiryseconds", "attemptcount", "verifiedcount",
    };

    private static readonly HashSet<string> UvAuthorityNames = new(StringComparer.OrdinalIgnoreCase)
    {
        "sourceverified", "verified", "quorumreached", "quorummet", "crosscheckpassed",
        "evidenceaccepted", "authoritygranted", "attested", "trusted", "validated",
        "confirmed", "authentic", "proven", "certified",
    };

    private static void Inspect(JsonElement element, string triggerId)
    {
        switch (element.ValueKind)
        {
            case JsonValueKind.Number:
                throw new InvalidOperationException(
                    $"Refusing to emit a verification record for '{triggerId}': the payload carries a " +
                    "numeric value. Nothing in the envelope substantiates a source count, a quorum " +
                    "size or a confidence score, so none may be republished as KoreNet's own.");
            case JsonValueKind.Object:
                foreach (var property in element.EnumerateObject())
                {
                    if (UvAuthorityNames.Contains(property.Name))
                    {
                        throw new InvalidOperationException(
                            $"Refusing to emit a verification record for '{triggerId}': the payload " +
                            $"names '{property.Name}', which asserts a verification outcome nothing in " +
                            "this path established. The catalog is explicit that UV is evidence " +
                            "verification and never an authority generator, and a record of a " +
                            "verified source would later be read as the verification itself.");
                    }

                    if (UvMeasurementNames.Contains(property.Name))
                    {
                        throw new InvalidOperationException(
                            $"Refusing to emit a verification record for '{triggerId}': the payload " +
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

    /// <summary>`KRPT.UV.SOURCE_VERIFIED` -> `krpt.uv.source_verified.completed`.</summary>
    private string EventName(string outcome) =>
        string.Concat("krpt.uv.", TriggerId.AsSpan("KRPT.UV.".Length), ".", outcome)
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
