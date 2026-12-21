using System.Text.Json;

namespace KoreNet.Common.Krpt;

public sealed record KrptAfraAudit(
    string EventType, string CorrelationId, string? CausationId, string TriggerId,
    string OrganizationId, string SubjectReference, string ReferenceShape,
    DateTimeOffset TimestampUtc, string Status);

public interface IKrptAfraAuditSink
{
    Task PublishAsync(KrptAfraAudit audit, CancellationToken ct);
}

/// <summary>
/// Shared behaviour for the AFRA domain. Abstract so it declares no canonical identity; each
/// trigger gets a concrete handler in KrptAfraTriggerHandlers.
///
/// An asset registry over commodity, energy, mineral, agriculture, infrastructure, land and
/// strategic-reserve holdings, audited as REGULATED. TRANSFER is CONTROLLED_EXECUTION at CRITICAL
/// under HUMAN_APPROVAL, ASSET.VALUE is CRITICAL under QUORUM, and VERIFY and CERTIFICATE require
/// a LEGAL_AUTHORITY. KoreNet.Common has no registry, no custodian, no assayer and no valuer, so a
/// handler here registers, values and transfers nothing. ASSET.VERIFY is the one trigger already
/// declared VALIDATE; the other seven refuse the mode they declare.
///
/// Note on the name, because it changes what these records imply. AFRA is the African Financial
/// Regulatory Authority (AFRA-CHARTER-001) - a financial regulator whose mandate is supervision,
/// institution licensing, prudential oversight and compliance enforcement. The asset-registry
/// mandate described above belongs to the Afri-Commodity Nexus, a separate commodity exchange
/// service. The two were conflated in the catalog, most likely because AFRA was renamed from
/// "African Resource Authority" on 7 July 2026. The canonical trigger ids are implemented as they
/// stand and the description mismatch is raised separately - but it is why the guard below refuses
/// licensing and accreditation vocabulary as well as title: a REGULATED record emitted under a
/// regulator's domain id is the artefact most likely to be read as the determination itself.
///
/// This domain carries two hazards rather than one, and both are the point of an asset registry:
/// a valuation nobody performed, and a title nobody checked. A payload naming either is refused
/// outright - stating that a mineral holding is worth some figure, or that its ownership is
/// confirmed and unencumbered, is exactly the claim a REGULATED record would later be read as
/// evidence for.
/// </summary>
public abstract class KrptAfraHandlerBase(
    KrptTriggerRegistry registry, IKrptAfraAuditSink auditSink) : IKrptTriggerHandler
{
    public const string Domain = "AFRA";

    public abstract string TriggerId { get; }

    public async Task<KrptDispatchResult> HandleAsync(KrptEnvelope envelope, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(envelope);
        ct.ThrowIfCancellationRequested();
        var triggerId = TriggerId;

        if (!registry.TryGet(triggerId, out var spec) || spec.Domain != Domain)
            return KrptDispatchResult.Refuse(triggerId, string.Empty, KrptRefusalReason.UnknownTrigger,
                "NOT_AN_AFRA_TRIGGER");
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
            // Reporting an asset registered, valued or transferred is a claim about property and
            // who holds it; unsourced, it cannot be told apart from one this process invented.
            : string.IsNullOrEmpty(envelope.SourceSystem) ? "SOURCE_SYSTEM_MISSING"
            : "ASSET_EVENT_RECORDED";
        var accepted = status == "ASSET_EVENT_RECORDED";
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
            assetRegisteredByHandler = false,
            assetValuedByHandler = false,
            reserveConfirmedByHandler = false,
            certificateIssuedByHandler = false,
            titleVerifiedByHandler = false,
            transferPerformedByHandler = false,
            reconciliationPerformedByHandler = false,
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
        var audit = new KrptAfraAudit(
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
            throw new OperationCanceledException("Asset observation cancelled.", ct);
        }
        catch (OperationCanceledException) when (KrptAuditDelivery.IsBoundExpiry(deadline.Token, ct))
        {
            throw KrptAuditDelivery.Timeout("Asset registry audit delivery");
        }
        catch (Exception)
        {
            throw new InvalidOperationException("Asset registry audit delivery unconfirmed.");
        }
    }

    /// <summary>
    /// Fail-closed: throws when a raw holder or counterparty identifier survives into a payload.
    /// Only the <see cref="KrptPii.Reference"/> pseudonym may be emitted. TRANSFER and DISPUTE name
    /// the people on either side of a property claim.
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
                    $"Refusing to emit an asset audit for '{envelope.TriggerId}': the payload contains " +
                    $"the raw value of '{field}'. Publish KrptPii.Reference({field}) instead.");
            }
        }
    }

    /// <summary>
    /// Fail-closed: throws when a payload carries a valuation or quantity this handler did not
    /// measure, or a title claim it did not check. Rejecting <see cref="JsonValueKind.Number"/>
    /// outright matters because a digit-matching regex also matches the digits inside a timestamp -
    /// and a tonnage is just a number.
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

    private static readonly HashSet<string> ValuationNames = new(StringComparer.OrdinalIgnoreCase)
    {
        "value", "valuation", "appraisal", "marketvalue", "bookvalue", "reservequantity",
        "tonnage", "grade", "quantity", "weight", "carats", "barrels", "hectares", "acreage",
    };

    // Licensing and accreditation terms sit here because AFRA is a financial regulator, not only
    // a registry: its recorded mandate includes institution licensing and compliance enforcement.
    private static readonly HashSet<string> TitleClaimNames = new(StringComparer.OrdinalIgnoreCase)
    {
        "titleverified", "ownershipconfirmed", "certified", "legaltitle", "encumbrance",
        "lienfree", "provenanceverified", "custodyconfirmed", "assaycertified",
        "licensed", "licence", "license", "regulatorapproved", "accredited",
        "compliancestatus", "registrystatus", "supervisoryfinding",
    };

    private static void Inspect(JsonElement element, string triggerId)
    {
        switch (element.ValueKind)
        {
            case JsonValueKind.Number:
                throw new InvalidOperationException(
                    $"Refusing to emit an asset record for '{triggerId}': the payload carries a numeric " +
                    "value. Nothing in the envelope substantiates a valuation, a tonnage or a reserve " +
                    "quantity, so none may be republished as KoreNet's own.");
            case JsonValueKind.Object:
                foreach (var property in element.EnumerateObject())
                {
                    if (TitleClaimNames.Contains(property.Name))
                    {
                        throw new InvalidOperationException(
                            $"Refusing to emit an asset record for '{triggerId}': the payload names " +
                            $"'{property.Name}', which asserts title, certification or a regulatory " +
                            "determination nothing in this path checked. VERIFY and CERTIFICATE require " +
                            "a LEGAL_AUTHORITY, AFRA is a financial regulator, and a REGULATED record " +
                            "would later be read as evidence of that check.");
                    }

                    if (ValuationNames.Contains(property.Name))
                    {
                        throw new InvalidOperationException(
                            $"Refusing to emit an asset record for '{triggerId}': the payload names " +
                            $"'{property.Name}', which asserts a valuation or quantity this handler has " +
                            "not measured. Record that a figure was reported, and by which source system.");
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

    /// <summary>`KRPT.AFRA.ASSET.VALUE` -> `krpt.afra.asset.value.completed`.</summary>
    private string EventName(string outcome) =>
        string.Concat("krpt.afra.", TriggerId.AsSpan("KRPT.AFRA.".Length), ".", outcome).ToLowerInvariant();

    private static bool MatchesSpec(KrptEnvelope envelope, KrptTriggerSpec spec) =>
        envelope.Domain == spec.Domain &&
        envelope.Kind == spec.Kind &&
        envelope.Risk == spec.Risk &&
        envelope.Authorization == spec.Authorization &&
        envelope.Boundary == spec.Boundary &&
        envelope.AuditClassification == spec.AuditClassification &&
        envelope.DataClassification == spec.DataClassification;
}
