using System.Text.Json;

namespace KoreNet.Common.Krpt;

public sealed record KrptMonetaryLegacyAudit(
    string EventType, string CorrelationId, string? CausationId, string TriggerId,
    string OrganizationId, string InstrumentReference, string ReferenceShape, string SourceSystem,
    DateTimeOffset TimestampUtc, string Status);

public interface IKrptMonetaryLegacyAuditSink
{
    Task PublishAsync(KrptMonetaryLegacyAudit audit, CancellationToken ct);
}

/// <summary>
/// Shared behaviour for the MONETARY_LEGACY domain. Abstract so it declares no canonical
/// identity; each trigger gets a concrete handler below.
///
/// These RECORD that some system reported a legacy-instrument event. No handler here moves
/// money: KoreNet.Common is a leaf project with no ledger, no rail and no legal-authority
/// client, so none may mint, burn, issue, redeem, transfer, settle or extinguish anything.
/// The domain's own invariant is that a real-world monetary claim is never extinguished
/// because an event occurred, so every accepted result carries
/// monetaryStateChangedByHandler=false, financialStateChanged=false and
/// externalAuthorityVerified=false, and
/// <see cref="KrptChainEvidence.AssertMakesNoAnchorClaim"/> refuses a payload that names the
/// reference in anchor-claiming vocabulary - BURN_RECORD in particular reports a burn someone
/// else observed on a chain this handler cannot query.
/// </summary>
public abstract class KrptMonetaryLegacyHandlerBase(
    KrptTriggerRegistry registry, IKrptMonetaryLegacyAuditSink auditSink) : IKrptTriggerHandler
{
    public const string Domain = "MONETARY_LEGACY";

    private const string IdPrefix = "KRPT.MONETARY.LEGACY.";

    public abstract string TriggerId { get; }

    public async Task<KrptDispatchResult> HandleAsync(KrptEnvelope envelope, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(envelope);
        ct.ThrowIfCancellationRequested();
        var triggerId = TriggerId;

        if (!registry.TryGet(triggerId, out var spec) || spec.Domain != Domain)
            return KrptDispatchResult.Refuse(triggerId, string.Empty, KrptRefusalReason.UnknownTrigger,
                "NOT_A_MONETARY_LEGACY_TRIGGER");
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

        var instrumentReference = envelope.EntityId;
        var status =
            string.IsNullOrEmpty(instrumentReference) ? "INSTRUMENT_REFERENCE_MISSING"
            : string.IsNullOrEmpty(envelope.OrganizationId) ? "TENANT_MISSING"
            // An unsourced monetary claim is indistinguishable from one this process invented,
            // which is exactly the shape that fabricates evidence about someone's money.
            : string.IsNullOrEmpty(envelope.SourceSystem) ? "SOURCE_SYSTEM_MISSING"
            : "MONETARY_LEGACY_EVENT_RECORDED";
        var accepted = status == "MONETARY_LEGACY_EVENT_RECORDED";
        var shape = KrptChainEvidence.DescribeShape(instrumentReference);

        await PublishAsync(envelope, accepted, status, instrumentReference, shape, ct);

        if (!accepted)
            return KrptDispatchResult.Refuse(triggerId, envelope.CorrelationId,
                KrptRefusalReason.EvidenceMismatch, status);

        var detail = JsonSerializer.Serialize(new
        {
            status,
            domain = Domain,
            instrumentReference,
            referenceShape = shape,
            // The only fact established here is who said it, not that what they said is true.
            reportedBy = envelope.SourceSystem,
            monetaryStateChangedByHandler = false,
            financialStateChanged = false,
            externalAuthorityVerified = false,
            legalAuthorityVerified = false,
            claimExtinguishedByHandler = false,
            amountVerifiedByHandler = false,
            supplyVerifiedByHandler = false,
            backingVerifiedByHandler = false,
            onChainVerified = false,
        });
        KrptChainEvidence.AssertMakesNoAnchorClaim(detail, triggerId);
        return KrptDispatchResult.Ran(triggerId, envelope.CorrelationId) with { Detail = detail };
    }

    private async Task PublishAsync(KrptEnvelope envelope, bool accepted, string status,
        string? instrumentReference, string shape, CancellationToken ct)
    {
        var audit = new KrptMonetaryLegacyAudit(
            EventName(accepted ? "completed" : "refused"), envelope.CorrelationId, envelope.CausationId,
            TriggerId, envelope.OrganizationId ?? string.Empty, instrumentReference ?? string.Empty, shape,
            envelope.SourceSystem ?? string.Empty, DateTimeOffset.UtcNow, status);
        KrptChainEvidence.AssertMakesNoAnchorClaim(JsonSerializer.Serialize(audit), TriggerId);

        using var deadline = CancellationTokenSource.CreateLinkedTokenSource(ct);
        deadline.CancelAfter(KrptAuditDelivery.Bound);
        try
        {
            await auditSink.PublishAsync(audit, deadline.Token).WaitAsync(deadline.Token);
            deadline.Token.ThrowIfCancellationRequested();
        }
        catch (OperationCanceledException) when (ct.IsCancellationRequested)
        {
            throw new OperationCanceledException("Legacy monetary observation cancelled.", ct);
        }
        catch (OperationCanceledException) when (KrptAuditDelivery.IsBoundExpiry(deadline.Token, ct))
        {
            throw KrptAuditDelivery.Timeout("Monetary legacy audit delivery");
        }
        catch (Exception)
        {
            throw new InvalidOperationException("Monetary legacy audit delivery unconfirmed.");
        }
    }

    /// <summary>`KRPT.MONETARY.LEGACY.FREEZE` -> `krpt.monetary.legacy.freeze.completed`.</summary>
    private string EventName(string outcome) =>
        string.Concat("krpt.monetary.legacy.", TriggerId.AsSpan(IdPrefix.Length), ".", outcome).ToLowerInvariant();

    private static bool MatchesSpec(KrptEnvelope envelope, KrptTriggerSpec spec) =>
        envelope.Domain == spec.Domain &&
        envelope.Kind == spec.Kind &&
        envelope.Risk == spec.Risk &&
        envelope.Authorization == spec.Authorization &&
        envelope.Boundary == spec.Boundary &&
        envelope.AuditClassification == spec.AuditClassification &&
        envelope.DataClassification == spec.DataClassification;
}
