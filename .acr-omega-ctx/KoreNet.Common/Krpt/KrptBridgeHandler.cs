using System.Text.Json;

namespace KoreNet.Common.Krpt;

public sealed record KrptBridgeAudit(
    string EventType, string CorrelationId, string? CausationId, string TriggerId,
    string OrganizationId, string BridgeReference, string ReferenceShape,
    DateTimeOffset TimestampUtc, string Status);

public interface IKrptBridgeAuditSink
{
    Task PublishAsync(KrptBridgeAudit audit, CancellationToken ct);
}

/// <summary>
/// Shared behaviour for the BRIDGE domain. Abstract so it declares no canonical identity; each
/// trigger gets a concrete handler in KrptBridgeTriggerHandlers.
///
/// A bridge event asserts that value moved between two chains. Confirming that requires reading
/// BOTH chains, and KoreNet.Common is a leaf project with no RPC, so no handler here can confirm
/// either side - let alone the conservation invariant the catalog declares
/// (SOURCE_LOCKED = DESTINATION_MINTED + EXCEPTION_AMOUNT). These handlers therefore RECORD that
/// a bridge event was reported by something else, and nothing more: every result carries
/// sourceChainVerified=false and destinationChainVerified=false.
///
/// None of them actuate. The catalog declares LOCK/MINT/BURN/RELEASE as CONTROLLED_EXECUTION
/// commands; a handler here accepts only <see cref="KrptExecutionMode.Validate"/>, so a
/// TRANSFER.LOCK handler records that a lock was reported and never locks, releases, mints,
/// burns or moves custody.
/// </summary>
public abstract class KrptBridgeHandlerBase(
    KrptTriggerRegistry registry, IKrptBridgeAuditSink auditSink) : IKrptTriggerHandler
{
    public const string Domain = "BRIDGE";

    public abstract string TriggerId { get; }

    public async Task<KrptDispatchResult> HandleAsync(KrptEnvelope envelope, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(envelope);
        ct.ThrowIfCancellationRequested();
        var triggerId = TriggerId;

        if (!registry.TryGet(triggerId, out var spec) || spec.Domain != Domain)
            return KrptDispatchResult.Refuse(triggerId, string.Empty, KrptRefusalReason.UnknownTrigger,
                "NOT_A_BRIDGE_TRIGGER");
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

        var bridgeReference = envelope.EntityId;
        var status =
            string.IsNullOrEmpty(bridgeReference) ? "BRIDGE_REFERENCE_MISSING"
            : string.IsNullOrEmpty(envelope.OrganizationId) ? "TENANT_MISSING"
            // An unsourced bridge claim is indistinguishable from one this process invented,
            // and a bridge claim is a claim about somebody else's money on two chains.
            : string.IsNullOrEmpty(envelope.SourceSystem) ? "SOURCE_SYSTEM_MISSING"
            : "BRIDGE_EVENT_RECORDED";
        var accepted = status == "BRIDGE_EVENT_RECORDED";
        var shape = KrptChainEvidence.DescribeShape(bridgeReference);

        await PublishAsync(envelope, accepted, status, bridgeReference, shape, ct);

        if (!accepted)
            return KrptDispatchResult.Refuse(triggerId, envelope.CorrelationId,
                KrptRefusalReason.EvidenceMismatch, status);

        var detail = JsonSerializer.Serialize(new
        {
            status,
            domain = Domain,
            bridgeReference,
            referenceShape = shape,
            sourceSystem = envelope.SourceSystem,
            // Shapes only. Echoing the raw references would put hash-shaped strings in an
            // accepted payload, which is the presentation that makes an unverified value read
            // as a confirmed anchor.
            externalReferenceShapes = envelope.ExternalSystemReferences
                .Select(KrptChainEvidence.DescribeShape).ToArray(),
            valueMovedByHandler = false,
            sourceChainVerified = false,
            destinationChainVerified = false,
            custodyChangedByHandler = false,
            financialStateChanged = false,
            externalAuthorityVerified = false,
        });
        KrptChainEvidence.AssertMakesNoAnchorClaim(detail, triggerId);
        return KrptDispatchResult.Ran(triggerId, envelope.CorrelationId) with { Detail = detail };
    }

    private async Task PublishAsync(KrptEnvelope envelope, bool accepted, string status,
        string? bridgeReference, string shape, CancellationToken ct)
    {
        var audit = new KrptBridgeAudit(
            EventName(accepted ? "completed" : "refused"), envelope.CorrelationId, envelope.CausationId,
            TriggerId, envelope.OrganizationId ?? string.Empty, bridgeReference ?? string.Empty, shape,
            DateTimeOffset.UtcNow, status);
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
            throw new OperationCanceledException("Bridge observation cancelled.", ct);
        }
        catch (OperationCanceledException) when (KrptAuditDelivery.IsBoundExpiry(deadline.Token, ct))
        {
            throw KrptAuditDelivery.Timeout("Bridge audit delivery");
        }
        catch (Exception)
        {
            throw new InvalidOperationException("Bridge audit delivery unconfirmed.");
        }
    }

    /// <summary>`KRPT.BRIDGE.TRANSFER.LOCK` -> `krpt.bridge.transfer.lock.completed`.</summary>
    private string EventName(string outcome) =>
        string.Concat("krpt.bridge.", TriggerId.AsSpan("KRPT.BRIDGE.".Length), ".", outcome).ToLowerInvariant();

    private static bool MatchesSpec(KrptEnvelope envelope, KrptTriggerSpec spec) =>
        envelope.Domain == spec.Domain &&
        envelope.Kind == spec.Kind &&
        envelope.Risk == spec.Risk &&
        envelope.Authorization == spec.Authorization &&
        envelope.Boundary == spec.Boundary &&
        envelope.AuditClassification == spec.AuditClassification &&
        envelope.DataClassification == spec.DataClassification;
}
