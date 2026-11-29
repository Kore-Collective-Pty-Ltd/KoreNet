using System.Text.Json;

namespace KoreNet.Common.Krpt;

public sealed record KrptTokenAudit(
    string EventType, string CorrelationId, string? CausationId, string TriggerId,
    string OrganizationId, string TokenReference, string ReferenceShape, string SourceSystem,
    DateTimeOffset TimestampUtc, string Status);

public interface IKrptTokenAuditSink
{
    Task PublishAsync(KrptTokenAudit audit, CancellationToken ct);
}

/// <summary>
/// Shared behaviour for the TOKEN domain. Abstract so it declares no canonical identity; each
/// trigger gets a concrete handler below.
///
/// These RECORD that some system reported a token-registry lifecycle event. No handler here
/// changes supply: KoreNet.Common is a leaf project with no token contract, no supply ledger and
/// no backing register, so none may mint, burn, redeem, pause, freeze or reconcile anything. The
/// domain's declared invariants - TOTAL_MINTED - TOTAL_BURNED = CURRENT_SUPPLY, and for backed
/// instruments CURRENT_SUPPLY &lt;= VERIFIED_BACKING * AUTHORIZED_RATIO - are arithmetic over
/// bound mint/burn history and independently verified backing, none of which is reachable from
/// here. So every accepted result carries tokenSupplyChangedByHandler=false,
/// mintedByHandler=false, burnedByHandler=false, supplyVerifiedByHandler=false,
/// backingVerifiedByHandler=false, financialStateChanged=false and
/// externalAuthorityVerified=false, and emits no amount, supply or backing figure at all.
///
/// MINT_EXECUTED and BURN_EXECUTED record that a mint or burn was REPORTED. They do not mint or
/// burn, and their declared CONTROLLED_EXECUTION mode is refused here rather than honoured.
/// <see cref="KrptChainEvidence.AssertMakesNoAnchorClaim"/> refuses a payload that names a
/// chain-shaped token reference in anchor-claiming vocabulary.
/// </summary>
public abstract class KrptTokenHandlerBase(
    KrptTriggerRegistry registry, IKrptTokenAuditSink auditSink) : IKrptTriggerHandler
{
    public const string Domain = "TOKEN";

    private const string IdPrefix = "KRPT.TOKEN.";

    public abstract string TriggerId { get; }

    public async Task<KrptDispatchResult> HandleAsync(KrptEnvelope envelope, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(envelope);
        ct.ThrowIfCancellationRequested();
        var triggerId = TriggerId;

        if (!registry.TryGet(triggerId, out var spec) || spec.Domain != Domain)
            return KrptDispatchResult.Refuse(triggerId, string.Empty, KrptRefusalReason.UnknownTrigger,
                "NOT_A_TOKEN_TRIGGER");
        if (envelope.TriggerId != triggerId)
            return KrptDispatchResult.Refuse(triggerId, string.Empty, KrptRefusalReason.EvidenceMismatch,
                "TRIGGER_MISMATCH");
        if (!MatchesSpec(envelope, spec))
            return KrptDispatchResult.Refuse(triggerId, envelope.CorrelationId, KrptRefusalReason.EvidenceMismatch,
                "INVALID_METADATA");
        // Validate only. The catalog declares PROPOSE, APPROVAL_REQUIRED, CONTROLLED_EXECUTION and
        // RECONCILE across this domain; honouring any of them here would mean acting on supply.
        if (envelope.ExecutionMode != KrptExecutionMode.Validate)
            return KrptDispatchResult.Refuse(triggerId, envelope.CorrelationId,
                envelope.ExecutionMode == KrptExecutionMode.Observe
                    ? KrptRefusalReason.ObserveMode
                    : KrptRefusalReason.NotAuthorized,
                "UNSUPPORTED_MODE");

        var tokenReference = envelope.EntityId;
        var status =
            string.IsNullOrEmpty(tokenReference) ? "TOKEN_REFERENCE_MISSING"
            : string.IsNullOrEmpty(envelope.OrganizationId) ? "TENANT_MISSING"
            // An unsourced supply claim is indistinguishable from one this process invented, which
            // is exactly the shape that fabricates evidence about how much of an instrument exists.
            : string.IsNullOrEmpty(envelope.SourceSystem) ? "SOURCE_SYSTEM_MISSING"
            : "TOKEN_EVENT_RECORDED";
        var accepted = status == "TOKEN_EVENT_RECORDED";
        var shape = KrptChainEvidence.DescribeShape(tokenReference);

        await PublishAsync(envelope, accepted, status, tokenReference, shape, ct);

        if (!accepted)
            return KrptDispatchResult.Refuse(triggerId, envelope.CorrelationId,
                KrptRefusalReason.EvidenceMismatch, status);

        var detail = JsonSerializer.Serialize(new
        {
            status,
            domain = Domain,
            tokenReference,
            referenceShape = shape,
            // The only fact established here is who said it, not that what they said is true.
            reportedBy = envelope.SourceSystem,
            tokenSupplyChangedByHandler = false,
            mintedByHandler = false,
            burnedByHandler = false,
            supplyVerifiedByHandler = false,
            backingVerifiedByHandler = false,
            financialStateChanged = false,
            externalAuthorityVerified = false,
            onChainVerified = false,
        });
        KrptChainEvidence.AssertMakesNoAnchorClaim(detail, triggerId);
        return KrptDispatchResult.Ran(triggerId, envelope.CorrelationId) with { Detail = detail };
    }

    private async Task PublishAsync(KrptEnvelope envelope, bool accepted, string status,
        string? tokenReference, string shape, CancellationToken ct)
    {
        var audit = new KrptTokenAudit(
            EventName(accepted ? "completed" : "refused"), envelope.CorrelationId, envelope.CausationId,
            TriggerId, envelope.OrganizationId ?? string.Empty, tokenReference ?? string.Empty, shape,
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
            throw new OperationCanceledException("Token observation cancelled.", ct);
        }
        catch (OperationCanceledException) when (KrptAuditDelivery.IsBoundExpiry(deadline.Token, ct))
        {
            throw KrptAuditDelivery.Timeout("Token audit delivery");
        }
        catch (Exception)
        {
            throw new InvalidOperationException("Token audit delivery unconfirmed.");
        }
    }

    /// <summary>`KRPT.TOKEN.MINT_EXECUTED` -> `krpt.token.mint_executed.completed`.</summary>
    private string EventName(string outcome) =>
        string.Concat("krpt.token.", TriggerId.AsSpan(IdPrefix.Length), ".", outcome).ToLowerInvariant();

    private static bool MatchesSpec(KrptEnvelope envelope, KrptTriggerSpec spec) =>
        envelope.Domain == spec.Domain &&
        envelope.Kind == spec.Kind &&
        envelope.Risk == spec.Risk &&
        envelope.Authorization == spec.Authorization &&
        envelope.Boundary == spec.Boundary &&
        envelope.AuditClassification == spec.AuditClassification &&
        envelope.DataClassification == spec.DataClassification;
}
