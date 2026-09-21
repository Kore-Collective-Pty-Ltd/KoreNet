using System.Text.Json;

namespace KoreNet.Common.Krpt;

public sealed record KrptComplianceAudit(
    string EventType, string CorrelationId, string? CausationId, string TriggerId,
    string OrganizationId, string SubjectReference, DateTimeOffset TimestampUtc, string Status);

public interface IKrptComplianceAuditSink
{
    Task PublishAsync(KrptComplianceAudit audit, CancellationToken ct);
}

/// <summary>
/// Guards COMPLIANCE payloads against presenting a recorded signal as a screening outcome.
///
/// A KYC/AML/sanctions/PEP result is an assertion about a real person or entity. KoreNet.Common
/// is a leaf project: it holds no watchlist, reaches no screening bureau and has no RPC, so no
/// handler here can produce one. The failure mode being prevented is the one that has already
/// happened elsewhere in this repository - an internally generated value stored under a field
/// name that reads like external evidence, after which everyone downstream believes screening
/// ran. So two things are refused outright: the vocabulary of a screening outcome, and any
/// NUMBER at all, because a risk score or a match count is exactly the shape a fabricated
/// compliance conclusion takes.
/// </summary>
public static class KrptComplianceEvidence
{
    /// <summary>Field names that assert a screening outcome this handler cannot have produced.</summary>
    private static readonly string[] ScreeningClaimingNames =
    [
        "riskscore", "risk_score", "matchcount", "match_count",
        "sanctionsmatch", "sanctions_match", "sanctionscleared", "sanctions_cleared",
        "pepmatch", "pep_match", "watchlisthit", "watchlist_hit",
        "screeningresult", "screening_result", "screeningperformed", "screening_performed",
        "kycverified", "kyc_verified", "kybverified", "kyb_verified",
        "amlcleared", "aml_cleared", "cftcleared", "cft_cleared",
    ];

    /// <summary>
    /// Negations every accepted COMPLIANCE detail must carry. Required rather than conventional:
    /// a consumer reading a detail that omits them cannot tell whether screening was skipped or
    /// merely unreported, and that ambiguity is what lets an unscreened subject look cleared.
    /// </summary>
    public static readonly string[] RequiredNegations =
    [
        "screeningPerformedByHandler",
        "sanctionsClearedByHandler",
        "kycVerifiedByHandler",
        "riskScoredByHandler",
        "externalAuthorityVerified",
        "financialStateChanged",
        "actuationPerformedByHandler",
        "subjectBlockedByHandler",
        "subjectReleasedByHandler",
    ];

    /// <summary>
    /// Fail-closed: throws when a payload names a screening outcome, or carries any numeric
    /// value. Applied to the detail and to the audit, because either one reaching a consumer is
    /// enough to make an unverified signal look like a compliance decision.
    /// </summary>
    public static void AssertMakesNoScreeningClaim(string? payload, string triggerId)
    {
        if (string.IsNullOrEmpty(payload))
        {
            return;
        }

        foreach (var name in ScreeningClaimingNames)
        {
            if (payload.Contains($"\"{name}\"", StringComparison.OrdinalIgnoreCase))
            {
                throw new InvalidOperationException(
                    $"Refusing to emit a compliance signal for '{triggerId}': the payload names " +
                    $"'{name}', which asserts a screening outcome this handler has not performed. " +
                    "Record the signal with screeningPerformedByHandler=false instead.");
            }
        }

        AssertNoNumericValue(Parse(payload, triggerId).RootElement, triggerId, "$");
    }

    /// <summary>
    /// Fail-closed: throws when an accepted detail omits a required negation or states one as
    /// anything other than false.
    /// </summary>
    public static void AssertDeclaresNoHandlerVerification(string? detail, string triggerId)
    {
        var root = Parse(detail ?? string.Empty, triggerId).RootElement;
        foreach (var negation in RequiredNegations)
        {
            if (!root.TryGetProperty(negation, out var value) || value.ValueKind != JsonValueKind.False)
            {
                throw new InvalidOperationException(
                    $"Refusing to emit a compliance signal for '{triggerId}': the detail must " +
                    $"state '{negation}' as false. This handler performs no screening, no " +
                    "clearance and no actuation, and may not leave that unsaid.");
            }
        }
    }

    private static JsonDocument Parse(string payload, string triggerId)
    {
        try
        {
            return JsonDocument.Parse(payload);
        }
        catch (JsonException ex)
        {
            throw new InvalidOperationException(
                $"Refusing to emit an unparseable compliance payload for '{triggerId}': {ex.Message}");
        }
    }

    private static void AssertNoNumericValue(JsonElement element, string triggerId, string path)
    {
        switch (element.ValueKind)
        {
            case JsonValueKind.Number:
                throw new InvalidOperationException(
                    $"Refusing to emit a compliance signal for '{triggerId}': '{path}' carries a " +
                    "numeric value. A score, count or match total is a screening conclusion this " +
                    "handler cannot compute.");
            case JsonValueKind.Object:
                foreach (var property in element.EnumerateObject())
                {
                    AssertNoNumericValue(property.Value, triggerId, $"{path}.{property.Name}");
                }

                break;
            case JsonValueKind.Array:
                var index = 0;
                foreach (var item in element.EnumerateArray())
                {
                    AssertNoNumericValue(item, triggerId, $"{path}[{index++}]");
                }

                break;
        }
    }
}

/// <summary>
/// Shared behaviour for the COMPLIANCE domain. Abstract so it declares no canonical identity of
/// its own: each trigger gets a concrete handler below, which is what keeps every identity
/// visible to the compiled-handler inventory.
///
/// These RECORD that a compliance signal was reported by something else. No handler screens,
/// clears, scores or verifies anyone, and none actuates: KRPT.COMPLIANCE.BLOCK blocks nothing
/// and KRPT.COMPLIANCE.RELEASE releases nothing here. Policy metadata is validated against the
/// registry spec rather than restated, so a catalog change cannot silently diverge from the
/// handler. The domain is PII-classified, so the subject is published only as a
/// <see cref="KrptPii.Reference"/> and every payload is checked for raw-subject leakage.
/// </summary>
public abstract class KrptComplianceHandlerBase(
    KrptTriggerRegistry registry, IKrptComplianceAuditSink auditSink) : IKrptTriggerHandler
{
    public const string Domain = "COMPLIANCE";

    public abstract string TriggerId { get; }

    public async Task<KrptDispatchResult> HandleAsync(KrptEnvelope envelope, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(envelope);
        ct.ThrowIfCancellationRequested();
        var triggerId = TriggerId;

        if (!registry.TryGet(triggerId, out var spec) || spec.Domain != Domain)
            return KrptDispatchResult.Refuse(triggerId, string.Empty, KrptRefusalReason.UnknownTrigger,
                "NOT_A_COMPLIANCE_TRIGGER");
        if (envelope.TriggerId != triggerId)
            return KrptDispatchResult.Refuse(triggerId, string.Empty, KrptRefusalReason.EvidenceMismatch,
                "TRIGGER_MISMATCH");
        if (!MatchesSpec(envelope, spec))
            return KrptDispatchResult.Refuse(triggerId, envelope.CorrelationId, KrptRefusalReason.EvidenceMismatch,
                "INVALID_METADATA");
        // Validate is the only mode this handler implements. The catalog's declared mode for a
        // trigger - EMERGENCY_STOP for BLOCK, APPROVAL_REQUIRED for RELEASE - is refused too:
        // running it would be actuation, and nothing here actuates.
        if (envelope.ExecutionMode != KrptExecutionMode.Validate)
            return KrptDispatchResult.Refuse(triggerId, envelope.CorrelationId,
                envelope.ExecutionMode == KrptExecutionMode.Observe
                    ? KrptRefusalReason.ObserveMode
                    : KrptRefusalReason.NotAuthorized,
                "UNSUPPORTED_MODE");

        var subject = Subject(envelope);
        var status =
            subject is null ? "SUBJECT_MISSING"
            : string.IsNullOrEmpty(envelope.OrganizationId) ? "TENANT_MISSING"
            // An unsourced compliance signal is indistinguishable from one this process invented.
            : string.IsNullOrEmpty(envelope.SourceSystem) ? "SOURCE_SYSTEM_MISSING"
            : "COMPLIANCE_SIGNAL_RECORDED";
        var accepted = status == "COMPLIANCE_SIGNAL_RECORDED";

        await PublishAsync(envelope, accepted, status, subject, ct);

        if (!accepted)
            return KrptDispatchResult.Refuse(triggerId, envelope.CorrelationId,
                KrptRefusalReason.EvidenceMismatch, status);

        var detail = JsonSerializer.Serialize(new
        {
            status,
            domain = Domain,
            subject = KrptPii.Reference(subject),
            sourceSystem = envelope.SourceSystem,
            risk = spec.Risk.ToString(),
            authorization = spec.Authorization.ToString(),
            catalogDeclaredMode = spec.Mode.ToString(),
            screeningPerformedByHandler = false,
            sanctionsClearedByHandler = false,
            kycVerifiedByHandler = false,
            riskScoredByHandler = false,
            externalAuthorityVerified = false,
            financialStateChanged = false,
            actuationPerformedByHandler = false,
            subjectBlockedByHandler = false,
            subjectReleasedByHandler = false,
        });
        KrptComplianceEvidence.AssertMakesNoScreeningClaim(detail, triggerId);
        KrptComplianceEvidence.AssertDeclaresNoHandlerVerification(detail, triggerId);
        KrptPii.AssertNoRawSubject(detail, envelope);
        return KrptDispatchResult.Ran(triggerId, envelope.CorrelationId) with { Detail = detail };
    }

    private async Task PublishAsync(KrptEnvelope envelope, bool accepted, string status,
        string? subject, CancellationToken ct)
    {
        var audit = new KrptComplianceAudit(
            EventName(accepted ? "completed" : "refused"), envelope.CorrelationId, envelope.CausationId,
            TriggerId, envelope.OrganizationId ?? string.Empty, KrptPii.Reference(subject),
            DateTimeOffset.UtcNow, status);
        var serialized = JsonSerializer.Serialize(audit);
        KrptComplianceEvidence.AssertMakesNoScreeningClaim(serialized, TriggerId);
        KrptPii.AssertNoRawSubject(serialized, envelope);

        using var deadline = CancellationTokenSource.CreateLinkedTokenSource(ct);
        deadline.CancelAfter(KrptAuditDelivery.Bound);
        try
        {
            await auditSink.PublishAsync(audit, deadline.Token).WaitAsync(deadline.Token);
            deadline.Token.ThrowIfCancellationRequested();
        }
        catch (OperationCanceledException) when (ct.IsCancellationRequested)
        {
            throw new OperationCanceledException("Compliance signal evaluation cancelled.", ct);
        }
        catch (OperationCanceledException) when (KrptAuditDelivery.IsBoundExpiry(deadline.Token, ct))
        {
            throw KrptAuditDelivery.Timeout("Compliance audit delivery");
        }
        catch (Exception)
        {
            throw new InvalidOperationException("Compliance audit delivery unconfirmed.");
        }
    }

    /// <summary>`KRPT.COMPLIANCE.SANCTIONS` -> `krpt.compliance.sanctions.completed`.</summary>
    private string EventName(string outcome) =>
        string.Concat("krpt.compliance.", TriggerId.AsSpan("KRPT.COMPLIANCE.".Length), ".", outcome)
            .ToLowerInvariant();

    private static string? Subject(KrptEnvelope envelope) =>
        !string.IsNullOrEmpty(envelope.EntityId) ? envelope.EntityId
        : !string.IsNullOrEmpty(envelope.KoreId) ? envelope.KoreId
        : null;

    private static bool MatchesSpec(KrptEnvelope envelope, KrptTriggerSpec spec) =>
        envelope.Domain == spec.Domain &&
        envelope.Kind == spec.Kind &&
        envelope.Risk == spec.Risk &&
        envelope.Authorization == spec.Authorization &&
        envelope.Boundary == spec.Boundary &&
        envelope.AuditClassification == spec.AuditClassification &&
        envelope.DataClassification == spec.DataClassification;
}
