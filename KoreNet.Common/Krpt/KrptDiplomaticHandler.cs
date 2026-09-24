using System.Text.Json;

namespace KoreNet.Common.Krpt;

public sealed record KrptDiplomaticAudit(
    string EventType, string CorrelationId, string? CausationId, string TriggerId,
    string OrganizationId, string SubjectReference, string ReferenceShape,
    DateTimeOffset TimestampUtc, string Status);

public interface IKrptDiplomaticAuditSink
{
    Task PublishAsync(KrptDiplomaticAudit audit, CancellationToken ct);
}

/// <summary>
/// Shared behaviour for the DIPLOMATIC domain. It carries the same description as PASSPORT -
/// "Implemented ONLY where supported by actual legal authority" - and the same LEGAL_AUTHORITY
/// posture: accrediting or revoking a diplomatic credential is an act of a state, and KoreNet is
/// not one. Abstract so it declares no canonical identity; each trigger gets a concrete handler in
/// KrptDiplomaticTriggerHandlers.
///
/// Three of the four triggers are CRITICAL under LEGAL_AUTHORITY, and REVOKE is a COMMAND.
/// KoreNet.Common is a leaf project with no accreditation register, so nothing here verifies a
/// credential, grants accreditation or withdraws it. All four accept VALIDATE and refuse the modes
/// they declare.
///
/// The instructive difference from PASSPORT is the classification. PASSPORT is PII, so the shared
/// <see cref="KrptPii.AssertNoRawSubject"/> engages and that family needs no subject guard of its
/// own. DIPLOMATIC is RESTRICTED, which <see cref="KrptPii.IsPiiClassified"/> does not match, so
/// the shared detector is inert and <see cref="AssertNoRawSubject"/> below is load-bearing. Two
/// domains with identical legal posture need opposite guard arrangements, decided purely by the
/// classification the catalog assigns.
///
/// <see cref="AssertClaimsNoLegalAuthority"/> refuses any field naming an accreditation outcome and
/// any field carrying credential identity - an accreditation number, a mission, a rank, an immunity
/// class. As with PASSPORT, the point is not only that no handler accredits anyone: it is that the
/// event stream must not become a register of who holds diplomatic standing.
/// </summary>
public abstract class KrptDiplomaticHandlerBase(
    KrptTriggerRegistry registry, IKrptDiplomaticAuditSink auditSink) : IKrptTriggerHandler
{
    public const string Domain = "DIPLOMATIC";

    public abstract string TriggerId { get; }

    public async Task<KrptDispatchResult> HandleAsync(KrptEnvelope envelope, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(envelope);
        ct.ThrowIfCancellationRequested();
        var triggerId = TriggerId;

        if (!registry.TryGet(triggerId, out var spec) || spec.Domain != Domain)
            return KrptDispatchResult.Refuse(triggerId, string.Empty, KrptRefusalReason.UnknownTrigger,
                "NOT_A_DIPLOMATIC_TRIGGER");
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
            // Which authority's system reported the step is the whole weight of the record. A
            // revocation entry that cannot name its source is indistinguishable from one this
            // process invented, and diplomatic standing is exactly what such an entry would deny.
            : string.IsNullOrEmpty(envelope.SourceSystem) ? "SOURCE_SYSTEM_MISSING"
            : "DIPLOMATIC_EVENT_RECORDED";
        var accepted = status == "DIPLOMATIC_EVENT_RECORDED";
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
            missionReferenceShapes = envelope.ExternalSystemReferences
                .Select(KrptChainEvidence.DescribeShape).ToArray(),
            statusAssessedByHandler = false,
            credentialVerifiedByHandler = false,
            accreditationGrantedByHandler = false,
            accreditationRevokedByHandler = false,
            legalAuthorityHeldByHandler = false,
            legalAuthorityVerified = false,
        });
        AssertNoRawSubject(detail, envelope);
        AssertClaimsNoLegalAuthority(detail, triggerId);
        KrptPii.AssertNoRawSubject(detail, envelope);
        KrptChainEvidence.AssertMakesNoAnchorClaim(detail, triggerId);
        return KrptDispatchResult.Ran(triggerId, envelope.CorrelationId) with { Detail = detail };
    }

    private async Task PublishAsync(KrptEnvelope envelope, bool accepted, string status,
        string shape, CancellationToken ct)
    {
        var audit = new KrptDiplomaticAudit(
            EventName(accepted ? "completed" : "refused"), envelope.CorrelationId, envelope.CausationId,
            TriggerId, envelope.OrganizationId ?? string.Empty,
            KrptPii.Reference(envelope.EntityId), shape, DateTimeOffset.UtcNow, status);
        var serialized = JsonSerializer.Serialize(audit);
        AssertNoRawSubject(serialized, envelope);
        AssertClaimsNoLegalAuthority(serialized, TriggerId);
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
            throw new OperationCanceledException("Diplomatic observation cancelled.", ct);
        }
        catch (OperationCanceledException) when (KrptAuditDelivery.IsBoundExpiry(deadline.Token, ct))
        {
            throw KrptAuditDelivery.Timeout("Diplomatic audit delivery");
        }
        catch (Exception)
        {
            throw new InvalidOperationException("Diplomatic audit delivery unconfirmed.");
        }
    }

    /// <summary>
    /// Fail-closed: throws when a raw subject or mission identifier survives into a payload. Only
    /// the <see cref="KrptPii.Reference"/> pseudonym may be emitted.
    ///
    /// Load-bearing here, unlike in PASSPORT: this domain is dataClassification RESTRICTED, which
    /// <see cref="KrptPii.IsPiiClassified"/> does not match, so the shared detector returns without
    /// inspecting anything.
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
                    $"Refusing to emit a diplomatic audit for '{envelope.TriggerId}': the payload " +
                    $"contains the raw value of '{field}'. Publish KrptPii.Reference({field}) instead.");
            }
        }
    }

    /// <summary>
    /// Fail-closed: throws when a payload asserts an accreditation outcome this process did not
    /// decide, carries credential identity, or carries any figure.
    /// </summary>
    public static void AssertClaimsNoLegalAuthority(string? payload, string triggerId)
    {
        if (string.IsNullOrEmpty(payload))
        {
            return;
        }

        using var document = JsonDocument.Parse(payload);
        Inspect(document.RootElement, triggerId);
    }

    private static readonly HashSet<string> CredentialIdentityNames = new(StringComparer.OrdinalIgnoreCase)
    {
        "accreditationnumber", "credentialnumber", "missionname", "postingcountry",
        "sendingstate", "receivingstate", "rank", "immunityclass", "nationality",
        "dateofbirth", "fullname", "surname", "givennames", "diplomaticpassportnumber",
    };

    private static readonly HashSet<string> DiplomaticOutcomeNames = new(StringComparer.OrdinalIgnoreCase)
    {
        "accredited", "revoked", "withdrawn", "recognised", "recognized", "expelled",
        "approved", "rejected", "denied", "granted", "verified", "validated",
        "suspended", "reinstated",
    };

    private static void Inspect(JsonElement element, string triggerId)
    {
        switch (element.ValueKind)
        {
            case JsonValueKind.Number:
                throw new InvalidOperationException(
                    $"Refusing to emit a diplomatic record for '{triggerId}': the payload carries " +
                    "a numeric value. Every figure in this domain belongs to the credential - an " +
                    "accreditation number, a validity period, a date of birth - and nothing here " +
                    "holds the register that would substantiate one.");
            case JsonValueKind.Object:
                foreach (var property in element.EnumerateObject())
                {
                    if (DiplomaticOutcomeNames.Contains(property.Name))
                    {
                        throw new InvalidOperationException(
                            $"Refusing to emit a diplomatic record for '{triggerId}': the payload " +
                            $"names '{property.Name}', which asserts an outcome nothing in this " +
                            "path decided. KRPT.DIPLOMATIC.ACCREDIT and .REVOKE are CRITICAL under " +
                            "LEGAL_AUTHORITY - granting or withdrawing diplomatic standing is an " +
                            "act of a state, and this domain is implemented only where actual " +
                            "legal authority supports it.");
                    }

                    if (CredentialIdentityNames.Contains(property.Name))
                    {
                        throw new InvalidOperationException(
                            $"Refusing to emit a diplomatic record for '{triggerId}': the payload " +
                            $"names '{property.Name}', which is the content of the credential " +
                            "itself. These events prove a workflow step was reported; carrying the " +
                            "credential's identifiers would make the event stream a register of " +
                            "who holds diplomatic standing.");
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
        (nameof(envelope.KoreId), envelope.KoreId),
    ];

    /// <summary>`KRPT.DIPLOMATIC.ACCREDIT` -> `krpt.diplomatic.accredit.completed`.</summary>
    private string EventName(string outcome) =>
        string.Concat("krpt.diplomatic.", TriggerId.AsSpan("KRPT.DIPLOMATIC.".Length), ".", outcome)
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
