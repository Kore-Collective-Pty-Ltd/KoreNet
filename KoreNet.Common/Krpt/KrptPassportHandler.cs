using System.Text.Json;

namespace KoreNet.Common.Krpt;

public sealed record KrptPassportAudit(
    string EventType, string CorrelationId, string? CausationId, string TriggerId,
    string OrganizationId, string SubjectReference, string ReferenceShape,
    DateTimeOffset TimestampUtc, string Status);

public interface IKrptPassportAuditSink
{
    Task PublishAsync(KrptPassportAudit audit, CancellationToken ct);
}

/// <summary>
/// Shared behaviour for the PASSPORT domain. The catalog's description is the whole specification:
/// "Implemented ONLY where supported by actual legal authority." Abstract so it declares no
/// canonical identity; each trigger gets a concrete handler in KrptPassportTriggerHandlers.
///
/// Four of the six triggers are CRITICAL under LEGAL_AUTHORITY authorization, and two of those -
/// ISSUE and REVOKE - are COMMANDs. Issuing or revoking a travel document is an act of a state.
/// KoreNet is not one, KoreNet.Common is a leaf project with no register and no issuing authority,
/// and nothing here approves an application, issues a document, revokes one or renews one. The
/// handlers refuse the mode those triggers declare, so the code cannot become the act.
///
/// <see cref="AssertClaimsNoLegalAuthority"/> carries the description into the payload: it refuses
/// any field naming an issuance or revocation outcome, and any field carrying document identity -
/// a passport number, an MRZ, a nationality, a date or place of birth. A KRPT event exists to prove
/// a workflow step was reported; carrying the document's own contents would make the event stream
/// a parallel identity register, which is precisely what no legal authority has sanctioned.
///
/// Unlike MEDICAL, this domain is dataClassification PII, so the shared
/// <see cref="KrptPii.AssertNoRawSubject"/> engages and already covers every subject field the
/// envelope carries - KoreId, ActorId and EntityId. This family therefore adds no subject guard of
/// its own, following KrptIdentityHandler and KrptComplianceHandler; duplicating the shared
/// detector would only create a second place to keep in step with it.
/// </summary>
public abstract class KrptPassportHandlerBase(
    KrptTriggerRegistry registry, IKrptPassportAuditSink auditSink) : IKrptTriggerHandler
{
    public const string Domain = "PASSPORT";

    public abstract string TriggerId { get; }

    public async Task<KrptDispatchResult> HandleAsync(KrptEnvelope envelope, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(envelope);
        ct.ThrowIfCancellationRequested();
        var triggerId = TriggerId;

        if (!registry.TryGet(triggerId, out var spec) || spec.Domain != Domain)
            return KrptDispatchResult.Refuse(triggerId, string.Empty, KrptRefusalReason.UnknownTrigger,
                "NOT_A_PASSPORT_TRIGGER");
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
            // Which authority's system reported the step is the whole weight of the record. An
            // unsourced ISSUE entry cannot be told apart from one this process invented, and a
            // travel document's provenance is the only thing that makes it a document at all.
            : string.IsNullOrEmpty(envelope.SourceSystem) ? "SOURCE_SYSTEM_MISSING"
            : "PASSPORT_EVENT_RECORDED";
        var accepted = status == "PASSPORT_EVENT_RECORDED";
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
            caseReferenceShapes = envelope.ExternalSystemReferences
                .Select(KrptChainEvidence.DescribeShape).ToArray(),
            identityVerifiedByHandler = false,
            applicationAssessedByHandler = false,
            approvalGrantedByHandler = false,
            documentIssuedByHandler = false,
            documentRevokedByHandler = false,
            documentRenewedByHandler = false,
            legalAuthorityHeldByHandler = false,
            legalAuthorityVerified = false,
        });
        AssertClaimsNoLegalAuthority(detail, triggerId);
        KrptPii.AssertNoRawSubject(detail, envelope);
        KrptChainEvidence.AssertMakesNoAnchorClaim(detail, triggerId);
        return KrptDispatchResult.Ran(triggerId, envelope.CorrelationId) with { Detail = detail };
    }

    private async Task PublishAsync(KrptEnvelope envelope, bool accepted, string status,
        string shape, CancellationToken ct)
    {
        var audit = new KrptPassportAudit(
            EventName(accepted ? "completed" : "refused"), envelope.CorrelationId, envelope.CausationId,
            TriggerId, envelope.OrganizationId ?? string.Empty,
            KrptPii.Reference(envelope.EntityId), shape, DateTimeOffset.UtcNow, status);
        var serialized = JsonSerializer.Serialize(audit);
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
            throw new OperationCanceledException("Passport observation cancelled.", ct);
        }
        catch (OperationCanceledException) when (KrptAuditDelivery.IsBoundExpiry(deadline.Token, ct))
        {
            throw KrptAuditDelivery.Timeout("Passport audit delivery");
        }
        catch (Exception)
        {
            throw new InvalidOperationException("Passport audit delivery unconfirmed.");
        }
    }

    /// <summary>
    /// Fail-closed: throws when a payload asserts an issuance or revocation outcome this process
    /// did not decide, carries the contents of the document itself, or carries any figure.
    ///
    /// The document-identity rule is what keeps the catalog's "only where supported by actual legal
    /// authority" true in practice. A passport number, an MRZ line or a place of birth in an event
    /// stream would make that stream a parallel identity register maintained by a party with no
    /// authority to maintain one - regardless of whether any handler ever "issued" anything.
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

    private static readonly HashSet<string> DocumentIdentityNames = new(StringComparer.OrdinalIgnoreCase)
    {
        "passportnumber", "documentnumber", "mrz", "machinereadablezone", "nationality",
        "dateofbirth", "placeofbirth", "surname", "givennames", "fullname", "biometric",
        "photograph", "fingerprint", "issuingauthority", "expirydate", "birthcertificate",
    };

    private static readonly HashSet<string> PassportOutcomeNames = new(StringComparer.OrdinalIgnoreCase)
    {
        "issued", "revoked", "renewed", "approved", "rejected", "denied",
        "granted", "verified", "validated", "authorized", "authorised", "cancelled",
        "canceled", "surrendered", "confiscated",
    };

    private static void Inspect(JsonElement element, string triggerId)
    {
        switch (element.ValueKind)
        {
            case JsonValueKind.Number:
                throw new InvalidOperationException(
                    $"Refusing to emit a passport record for '{triggerId}': the payload carries a " +
                    "numeric value. Every figure in this domain belongs to the document - a number, " +
                    "a validity period, a date of birth - and nothing here holds the register that " +
                    "would substantiate one.");
            case JsonValueKind.Object:
                foreach (var property in element.EnumerateObject())
                {
                    if (PassportOutcomeNames.Contains(property.Name))
                    {
                        throw new InvalidOperationException(
                            $"Refusing to emit a passport record for '{triggerId}': the payload " +
                            $"names '{property.Name}', which asserts an outcome nothing in this " +
                            "path decided. KRPT.PASSPORT.ISSUE and .REVOKE are COMMANDs under " +
                            "LEGAL_AUTHORITY - issuing or revoking a travel document is an act of " +
                            "a state, and this domain is implemented only where actual legal " +
                            "authority supports it.");
                    }

                    if (DocumentIdentityNames.Contains(property.Name))
                    {
                        throw new InvalidOperationException(
                            $"Refusing to emit a passport record for '{triggerId}': the payload " +
                            $"names '{property.Name}', which is the content of the document itself. " +
                            "These events prove a workflow step was reported; carrying the " +
                            "document's own identifiers would make the event stream a parallel " +
                            "identity register.");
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

    /// <summary>`KRPT.PASSPORT.ISSUE` -> `krpt.passport.issue.completed`.</summary>
    private string EventName(string outcome) =>
        string.Concat("krpt.passport.", TriggerId.AsSpan("KRPT.PASSPORT.".Length), ".", outcome)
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
