using System.Text.Json;

namespace KoreNet.Common.Krpt;

public sealed record KrptDataGovernanceAudit(
    string EventType, string CorrelationId, string? CausationId, string TriggerId,
    string OrganizationId, string SubjectReference, string ReferenceShape,
    DateTimeOffset TimestampUtc, string Status);

public interface IKrptDataGovernanceAuditSink
{
    Task PublishAsync(KrptDataGovernanceAudit audit, CancellationToken ct);
}

/// <summary>
/// Shared behaviour for the five DATA policy triggers. Abstract so it declares no canonical
/// identity; each trigger gets a concrete handler in KrptDataGovernanceTriggerHandlers.
///
/// ARCHIVE declares CONTROLLED_EXECUTION; RESTORE, ACCESS_REQUEST, LEGAL_HOLD and REDACTION
/// declare APPROVAL_REQUIRED, the last two at CRITICAL under LEGAL_AUTHORITY. None declares
/// VALIDATE, so every one of them refuses the mode it declares. KRPT.DATA.RETENTION is handled
/// separately in KrptRetentionHandler and is the only DATA trigger that accepts its declared
/// mode, because it only evaluates a policy.
///
/// The domain-specific hazard is a disposal claim. The catalog attaches the invariant "Retention
/// expiry never deletes IMMUTABLE_EVIDENCE-classified records" to this domain, so a payload
/// asserting that data was deleted, purged, redacted or anonymised is refused outright. This
/// domain is REGULATED: a record stating evidence was destroyed is itself the thing a regulator
/// would read as proof of destruction, and nothing in this path destroys anything.
/// </summary>
public abstract class KrptDataGovernanceHandlerBase(
    KrptTriggerRegistry registry, IKrptDataGovernanceAuditSink auditSink) : IKrptTriggerHandler
{
    public const string Domain = "DATA";

    public abstract string TriggerId { get; }

    public async Task<KrptDispatchResult> HandleAsync(KrptEnvelope envelope, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(envelope);
        ct.ThrowIfCancellationRequested();
        var triggerId = TriggerId;

        if (!registry.TryGet(triggerId, out var spec) || spec.Domain != Domain)
            return KrptDispatchResult.Refuse(triggerId, string.Empty, KrptRefusalReason.UnknownTrigger,
                "NOT_A_DATA_TRIGGER");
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
            // A REGULATED record with no named source is indistinguishable from one this process
            // invented, and disposal is the claim least able to survive that ambiguity.
            : string.IsNullOrEmpty(envelope.SourceSystem) ? "SOURCE_SYSTEM_MISSING"
            : "DATA_POLICY_EVENT_RECORDED";
        var accepted = status == "DATA_POLICY_EVENT_RECORDED";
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
            archivePerformedByHandler = false,
            restorePerformedByHandler = false,
            legalHoldAppliedByHandler = false,
            accessGrantedByHandler = false,
            redactionPerformedByHandler = false,
            immutableEvidencePreserved = true,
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
        var audit = new KrptDataGovernanceAudit(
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
            throw new OperationCanceledException("Data-policy observation cancelled.", ct);
        }
        catch (OperationCanceledException) when (KrptAuditDelivery.IsBoundExpiry(deadline.Token, ct))
        {
            throw KrptAuditDelivery.Timeout("Data-policy audit delivery");
        }
        catch (Exception)
        {
            throw new InvalidOperationException("Data-policy audit delivery unconfirmed.");
        }
    }

    /// <summary>
    /// Fail-closed: throws when a raw data-subject or custodian identifier survives into a
    /// payload. Only the <see cref="KrptPii.Reference"/> pseudonym may be emitted.
    ///
    /// Separate from <see cref="KrptPii.AssertNoRawSubject"/>, which engages only for
    /// dataClassification PII; this domain is RESTRICTED, yet naming whose records are under
    /// legal hold or awaiting redaction is exactly the disclosure the request was meant to avoid.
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
                    $"Refusing to emit a data-policy audit for '{envelope.TriggerId}': the payload " +
                    $"contains the raw value of '{field}'. Publish KrptPii.Reference({field}) instead.");
            }
        }
    }

    /// <summary>
    /// Fail-closed: throws when a payload asserts a disposal this process did not perform, or a
    /// figure it did not measure. Rejecting <see cref="JsonValueKind.Number"/> outright matters
    /// because a digit-matching regex also matches the digits inside a timestamp - and a deleted
    /// row count is just a number.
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

    private static readonly HashSet<string> DataMeasurementNames = new(StringComparer.OrdinalIgnoreCase)
    {
        "recordcount", "rowsdeleted", "rowsredacted", "bytesarchived", "retentiondays",
        "objectcount", "holdcount", "archivesize", "restoredcount",
    };

    private static readonly HashSet<string> DisposalClaimNames = new(StringComparer.OrdinalIgnoreCase)
    {
        "deleted", "purged", "redacted", "erased", "anonymized", "anonymised", "destroyed",
        "evidencedestroyed", "holdapplied", "holdreleased", "accessgranted", "archived",
        "restored", "retentionexpired", "legalholdcleared",
    };

    private static void Inspect(JsonElement element, string triggerId)
    {
        switch (element.ValueKind)
        {
            case JsonValueKind.Number:
                throw new InvalidOperationException(
                    $"Refusing to emit a data-policy record for '{triggerId}': the payload carries a " +
                    "numeric value. Nothing in the envelope substantiates a record count, a retention " +
                    "window or a redacted-row tally, so none may be republished as KoreNet's own.");
            case JsonValueKind.Object:
                foreach (var property in element.EnumerateObject())
                {
                    if (DisposalClaimNames.Contains(property.Name))
                    {
                        throw new InvalidOperationException(
                            $"Refusing to emit a data-policy record for '{triggerId}': the payload names " +
                            $"'{property.Name}', which asserts a disposal nothing in this path performed. " +
                            "The catalog holds that retention expiry never deletes IMMUTABLE_EVIDENCE, " +
                            "and a REGULATED record of destruction would itself be read as the proof.");
                    }

                    if (DataMeasurementNames.Contains(property.Name))
                    {
                        throw new InvalidOperationException(
                            $"Refusing to emit a data-policy record for '{triggerId}': the payload names " +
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

    /// <summary>`KRPT.DATA.LEGAL_HOLD` -> `krpt.data.legal_hold.completed`.</summary>
    private string EventName(string outcome) =>
        string.Concat("krpt.data.", TriggerId.AsSpan("KRPT.DATA.".Length), ".", outcome).ToLowerInvariant();

    private static bool MatchesSpec(KrptEnvelope envelope, KrptTriggerSpec spec) =>
        envelope.Domain == spec.Domain &&
        envelope.Kind == spec.Kind &&
        envelope.Risk == spec.Risk &&
        envelope.Authorization == spec.Authorization &&
        envelope.Boundary == spec.Boundary &&
        envelope.AuditClassification == spec.AuditClassification &&
        envelope.DataClassification == spec.DataClassification;
}
