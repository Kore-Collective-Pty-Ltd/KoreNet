using System.Text.Json;
using System.Text.RegularExpressions;

namespace KoreNet.Common.Krpt;

public sealed record KrptAcbAudit(
    string EventType, string CorrelationId, string? CausationId, string TriggerId,
    string OrganizationId, string ParticipantReference, string ReferenceShape, string SourceSystem,
    DateTimeOffset TimestampUtc, string Status);

public interface IKrptAcbAuditSink
{
    Task PublishAsync(KrptAcbAudit audit, CancellationToken ct);
}

/// <summary>
/// Guards ACB records against presenting an unsubstantiated claim as a clearing fact.
///
/// The catalog describes ACB as a "configurable institutional/clearing domain" and states that
/// "any claimed regulatory authority must be backed by actual jurisdictional authorization", with
/// the domain invariant "ACB must not represent itself as a licensed clearing house absent
/// verified jurisdictional authorization". A KRPT handler cannot establish any of that:
/// KoreNet.Common is a leaf project with no regulator registry client, no clearing connector and
/// no settlement rail, so it can confirm neither that a licence exists nor that anything cleared,
/// netted or settled.
///
/// Three rules are enforced:
/// 1. No payload may name a field asserting a licence, a regulatory authorization, or a completed
///    clearing/netting/settlement outcome.
/// 2. No payload may carry a numeric value - a number in a clearing record reads as a netted or
///    settled figure, and nothing in the envelope substantiates one.
/// 3. No raw participant identifier may be emitted: ACB is RESTRICTED-classified.
///
/// Rule 1 matches PROPERTY NAMES in the parsed document, not substrings of the serialized text.
/// A substring test would hit the record's own `"domain":"ACB"` and its status values (which
/// contain CLEARING), and would reject correct payloads while proving nothing.
/// </summary>
public static partial class KrptAcbEvidence
{
    /// <summary>
    /// Property names that assert a licence, a regulatory authorization or a completed clearing
    /// outcome. Compared as whole names, so the handler's own negative attestations
    /// (`clearedByHandler`, `clearingHouseLicenceVerifiedByHandler`) are not false hits.
    /// </summary>
    private static readonly HashSet<string> ClearingClaimingNames = new(StringComparer.OrdinalIgnoreCase)
    {
        // Licensure and jurisdictional standing.
        "licensed", "licenced", "license", "licence", "licensenumber", "license_number",
        "licencenumber", "licence_number", "clearinghouselicense", "clearing_house_license",
        "clearinghouselicence", "clearing_house_licence", "clearinghouse", "clearing_house",
        "regulated", "regulatorylicense", "regulatory_license", "regulatorylicence",
        "regulatory_licence", "regulatorstatus", "regulator_status", "supervisorystatus",
        "supervisory_status", "authorized", "authorised", "authorization", "authorisation",
        "regulatoryauthorization", "regulatory_authorization", "regulatoryauthorisation",
        "regulatory_authorisation", "jurisdictionalauthorization", "jurisdictional_authorization",
        "jurisdictionalauthorisation", "jurisdictional_authorisation", "accredited",
        "accreditation", "designatedsystem", "designated_system",
        // Clearing, netting and settlement outcomes.
        "cleared", "clearingcomplete", "clearing_complete", "clearingcompleted",
        "clearing_completed", "netted", "nettingcomplete", "netting_complete", "nettingcompleted",
        "netting_completed", "nettingresult", "netting_result", "settled", "settlementcomplete",
        "settlement_complete", "settlementcompleted", "settlement_completed", "settlementfinal",
        "settlement_final", "finality", "final", "irrevocable", "discharged", "novated",
        "novation", "admitted", "membershipconfirmed", "membership_confirmed",
        // Figures. Named as well as banned by value, so an emitted string "1000" is still refused.
        "amount", "netamount", "net_amount", "nettedamount", "netted_amount", "settlementamount",
        "settlement_amount", "grossamount", "gross_amount", "obligation", "obligations",
        "exposure", "netexposure", "net_exposure", "position", "netposition", "net_position",
        "balance", "collateral", "margin", "shortfall",
        // Participant account identifiers. Shape-described instead; see DescribeShape.
        "accountnumber", "account_number", "iban", "bban", "sortcode", "sort_code",
        "routingnumber", "routing_number",
    };

    [GeneratedRegex("^[A-Z]{6}[A-Z0-9]{2}([A-Z0-9]{3})?$")]
    private static partial Regex BicShape { get; }

    [GeneratedRegex("^[A-Z0-9]{18}[0-9]{2}$")]
    private static partial Regex LeiShape { get; }

    /// <summary>
    /// The SHAPE of a participant reference. Shape is not standing: a string that looks like an
    /// LEI or a BIC is still an unverified claim - neither the GLEIF register nor SWIFT was
    /// consulted - and a value that looks like nothing may still be a real participant. This
    /// exists so an audit can say what it received without restating it as an identified
    /// institution.
    /// </summary>
    public static string DescribeShape(string? value) =>
        string.IsNullOrEmpty(value) ? "absent"
        : LeiShape.IsMatch(value) ? "lei-shaped-unverified"
        : BicShape.IsMatch(value) ? "bic-shaped-unverified"
        : "other";

    /// <summary>
    /// Fail-closed: throws when a payload names a clearing-claiming property or carries a numeric
    /// value. Either would assert a clearing, netting, settlement or licensure fact this handler
    /// has not established.
    /// </summary>
    public static void AssertMakesNoClearingClaim(string? payload, string triggerId)
    {
        if (string.IsNullOrEmpty(payload))
        {
            return;
        }

        JsonDocument document;
        try
        {
            document = JsonDocument.Parse(payload);
        }
        catch (JsonException ex)
        {
            throw new InvalidOperationException(
                $"Refusing to emit an ACB clearing record for '{triggerId}': the payload is not valid " +
                $"JSON ({ex.Message}), so it cannot be checked for a clearing claim.");
        }

        using (document)
        {
            if (FindClaimingName(document.RootElement) is { } claimed)
            {
                throw new InvalidOperationException(
                    $"Refusing to emit an ACB clearing record for '{triggerId}': the payload names " +
                    $"'{claimed}', which asserts a licence, a regulatory authorization or a completed " +
                    "clearing outcome this handler has not verified. Record that a clearing event was " +
                    "reported and by which source system instead.");
            }

            if (ContainsNumber(document.RootElement))
            {
                throw new InvalidOperationException(
                    $"Refusing to emit an ACB clearing record for '{triggerId}': the payload carries a " +
                    "numeric value. Nothing in the envelope substantiates a netted, settled or exposure " +
                    "figure, so none may be republished as KoreNet's own.");
            }
        }
    }

    /// <summary>
    /// Fail-closed: throws when a raw participant identifier survives into a payload. ACB is
    /// RESTRICTED-classified and its subject is an institutional identifier, so only the
    /// <see cref="KrptPii.Reference"/> pseudonym may be emitted.
    ///
    /// Separate from <see cref="KrptPii.AssertNoRawSubject"/>, which only engages for
    /// dataClassification PII; relying on that alone would leave RESTRICTED subjects unguarded.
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
                    $"Refusing to emit a RESTRICTED ACB audit for '{envelope.TriggerId}': the payload " +
                    $"contains the raw value of '{field}'. Publish KrptPii.Reference({field}) instead.");
            }
        }
    }

    private static string? FindClaimingName(JsonElement element)
    {
        switch (element.ValueKind)
        {
            case JsonValueKind.Object:
                foreach (var property in element.EnumerateObject())
                {
                    if (ClearingClaimingNames.Contains(property.Name))
                    {
                        return property.Name;
                    }

                    if (FindClaimingName(property.Value) is { } nested)
                    {
                        return nested;
                    }
                }

                return null;
            case JsonValueKind.Array:
                foreach (var item in element.EnumerateArray())
                {
                    if (FindClaimingName(item) is { } nested)
                    {
                        return nested;
                    }
                }

                return null;
            default:
                return null;
        }
    }

    private static bool ContainsNumber(JsonElement element) => element.ValueKind switch
    {
        JsonValueKind.Number => true,
        JsonValueKind.Object => element.EnumerateObject().Any(p => ContainsNumber(p.Value)),
        JsonValueKind.Array => element.EnumerateArray().Any(ContainsNumber),
        _ => false,
    };

    private static IEnumerable<(string Field, string? Value)> Subjects(KrptEnvelope envelope)
    {
        yield return (nameof(envelope.EntityId), envelope.EntityId);
        yield return (nameof(envelope.KoreId), envelope.KoreId);
        yield return (nameof(envelope.ActorId), envelope.ActorId);
    }
}

/// <summary>
/// Shared behaviour for the ACB domain. Abstract so it declares no canonical identity; each
/// trigger gets a concrete handler in KrptAcbTriggerHandlers.
///
/// These RECORD that some system reported an institutional clearing event, and nothing more.
/// No handler here registers a participant, clears, nets, settles, resolves a dispute or
/// suspends anybody: KoreNet.Common is a leaf project with no clearing connector and no
/// regulator registry client, so it can establish neither that the reporter is an authorized
/// participant nor that ACB is itself licensed to clear.
///
/// None of them actuate. The catalog declares NETTING and SETTLEMENT as CONTROLLED_EXECUTION and
/// SUSPEND as EMERGENCY_STOP; a handler here accepts only <see cref="KrptExecutionMode.Validate"/>,
/// so KRPT.ACB.SETTLEMENT records that a settlement was <em>reported</em> and never settles, and
/// KRPT.ACB.SUSPEND records that a suspension was reported and never suspends.
/// </summary>
public abstract class KrptAcbHandlerBase(
    KrptTriggerRegistry registry, IKrptAcbAuditSink auditSink) : IKrptTriggerHandler
{
    public const string Domain = "ACB";

    private const string IdPrefix = "KRPT.ACB.";

    public abstract string TriggerId { get; }

    public async Task<KrptDispatchResult> HandleAsync(KrptEnvelope envelope, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(envelope);
        ct.ThrowIfCancellationRequested();
        var triggerId = TriggerId;

        if (!registry.TryGet(triggerId, out var spec) || spec.Domain != Domain)
            return KrptDispatchResult.Refuse(triggerId, string.Empty, KrptRefusalReason.UnknownTrigger,
                "NOT_AN_ACB_TRIGGER");
        if (envelope.TriggerId != triggerId)
            return KrptDispatchResult.Refuse(triggerId, string.Empty, KrptRefusalReason.EvidenceMismatch,
                "TRIGGER_MISMATCH");
        if (!MatchesSpec(envelope, spec))
            return KrptDispatchResult.Refuse(triggerId, envelope.CorrelationId, KrptRefusalReason.EvidenceMismatch,
                "INVALID_METADATA");
        // The catalog declares OBSERVE, VALIDATE, PROPOSE, RECONCILE, APPROVAL_REQUIRED,
        // CONTROLLED_EXECUTION and EMERGENCY_STOP across this domain. No KRPT handler in this
        // repository actuates, so the trigger's own declared mode is refused too: honouring it
        // would let a caller believe a netting cycle or a participant suspension had been carried
        // out by a process that is not a clearing house.
        if (envelope.ExecutionMode != KrptExecutionMode.Validate)
            return KrptDispatchResult.Refuse(triggerId, envelope.CorrelationId,
                envelope.ExecutionMode == KrptExecutionMode.Observe
                    ? KrptRefusalReason.ObserveMode
                    : KrptRefusalReason.NotAuthorized,
                "UNSUPPORTED_MODE");

        var participant = envelope.EntityId;
        var status =
            string.IsNullOrEmpty(participant) ? "ACB_PARTICIPANT_MISSING"
            : string.IsNullOrEmpty(envelope.OrganizationId) ? "TENANT_MISSING"
            // An unsourced clearing claim is indistinguishable from one this process invented,
            // and an invented clearing record is the shape that makes an unlicensed system read
            // as a clearing house.
            : string.IsNullOrEmpty(envelope.SourceSystem) ? "SOURCE_SYSTEM_MISSING"
            : "ACB_CLEARING_EVENT_RECORDED";
        var accepted = status == "ACB_CLEARING_EVENT_RECORDED";
        var shape = KrptAcbEvidence.DescribeShape(participant);

        await PublishAsync(envelope, accepted, status, participant, shape, ct);

        if (!accepted)
            return KrptDispatchResult.Refuse(triggerId, envelope.CorrelationId,
                KrptRefusalReason.EvidenceMismatch, status);

        var detail = JsonSerializer.Serialize(new
        {
            status,
            domain = Domain,
            participantReference = KrptPii.Reference(participant),
            referenceShape = shape,
            // The only fact established here is who said it, not that what they said is true.
            reportedBy = envelope.SourceSystem,
            // The domain invariant, stated as a negative so it cannot be read the other way.
            clearingHouseLicenceVerifiedByHandler = false,
            regulatoryAuthorizationVerifiedByHandler = false,
            jurisdictionalAuthorizationVerifiedByHandler = false,
            participantStandingVerifiedByHandler = false,
            participantAdmittedByHandler = false,
            participantSuspendedByHandler = false,
            clearedByHandler = false,
            nettedByHandler = false,
            settledByHandler = false,
            disputeResolvedByHandler = false,
            liquidityVerifiedByHandler = false,
            financialStateChanged = false,
            externalAuthorityVerified = false,
        });
        Guard(detail, envelope);
        return KrptDispatchResult.Ran(triggerId, envelope.CorrelationId) with { Detail = detail };
    }

    private async Task PublishAsync(KrptEnvelope envelope, bool accepted, string status,
        string? participant, string shape, CancellationToken ct)
    {
        var audit = new KrptAcbAudit(
            EventName(accepted ? "completed" : "refused"), envelope.CorrelationId, envelope.CausationId,
            TriggerId, envelope.OrganizationId ?? string.Empty, KrptPii.Reference(participant), shape,
            envelope.SourceSystem ?? string.Empty, DateTimeOffset.UtcNow, status);
        Guard(JsonSerializer.Serialize(audit), envelope);

        using var deadline = CancellationTokenSource.CreateLinkedTokenSource(ct);
        deadline.CancelAfter(KrptAuditDelivery.Bound);
        try
        {
            await auditSink.PublishAsync(audit, deadline.Token).WaitAsync(deadline.Token);
            deadline.Token.ThrowIfCancellationRequested();
        }
        catch (OperationCanceledException) when (ct.IsCancellationRequested)
        {
            throw new OperationCanceledException("ACB clearing record cancelled.", ct);
        }
        catch (OperationCanceledException) when (KrptAuditDelivery.IsBoundExpiry(deadline.Token, ct))
        {
            throw KrptAuditDelivery.Timeout("ACB audit delivery");
        }
        catch (Exception)
        {
            throw new InvalidOperationException("ACB audit delivery unconfirmed.");
        }
    }

    /// <summary>Applied to both payloads, so neither the result nor the bus can carry a claim.</summary>
    private void Guard(string payload, KrptEnvelope envelope)
    {
        KrptAcbEvidence.AssertMakesNoClearingClaim(payload, TriggerId);
        KrptAcbEvidence.AssertNoRawSubject(payload, envelope);
        KrptPii.AssertNoRawSubject(payload, envelope);
        KrptChainEvidence.AssertMakesNoAnchorClaim(payload, TriggerId);
    }

    /// <summary>`KRPT.ACB.CLEARING.ACCEPT` -> `krpt.acb.clearing.accept.completed`.</summary>
    private string EventName(string outcome) =>
        string.Concat("krpt.acb.", TriggerId.AsSpan(IdPrefix.Length), ".", outcome).ToLowerInvariant();

    private static bool MatchesSpec(KrptEnvelope envelope, KrptTriggerSpec spec) =>
        envelope.Domain == spec.Domain &&
        envelope.Kind == spec.Kind &&
        envelope.Risk == spec.Risk &&
        envelope.Authorization == spec.Authorization &&
        envelope.Boundary == spec.Boundary &&
        envelope.AuditClassification == spec.AuditClassification &&
        envelope.DataClassification == spec.DataClassification;
}
