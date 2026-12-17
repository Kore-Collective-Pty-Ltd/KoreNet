using System.Text.Json;

namespace KoreNet.Common.Krpt;

public sealed record KrptChainAudit(
    string EventType, string CorrelationId, string? CausationId, string TriggerId,
    string OrganizationId, string ChainReference, string ReferenceShape,
    DateTimeOffset TimestampUtc, string Status);

public interface IKrptChainAuditSink
{
    Task PublishAsync(KrptChainAudit audit, CancellationToken ct);
}

/// <summary>
/// Shared behaviour for the CHAIN domain. Abstract so it declares no canonical identity; each
/// trigger gets a concrete handler below.
///
/// These RECORD a chain observation reported by something else. No handler verifies chain
/// state - KoreNet.Common is a leaf project with no RPC - so none may assert that a reference
/// is anchored, finalized or proven. Every result carries onChainVerified=false, and
/// <see cref="KrptChainEvidence.AssertMakesNoAnchorClaim"/> refuses a payload that uses
/// anchor-claiming field names.
/// </summary>
public abstract class KrptChainHandlerBase(
    KrptTriggerRegistry registry, IKrptChainAuditSink auditSink) : IKrptTriggerHandler
{
    public const string Domain = "CHAIN";

    public abstract string TriggerId { get; }

    public async Task<KrptDispatchResult> HandleAsync(KrptEnvelope envelope, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(envelope);
        ct.ThrowIfCancellationRequested();
        var triggerId = TriggerId;

        if (!registry.TryGet(triggerId, out var spec) || spec.Domain != Domain)
            return KrptDispatchResult.Refuse(triggerId, string.Empty, KrptRefusalReason.UnknownTrigger,
                "NOT_A_CHAIN_TRIGGER");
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

        var chainReference = envelope.EntityId;
        var status =
            string.IsNullOrEmpty(chainReference) ? "CHAIN_REFERENCE_MISSING"
            : string.IsNullOrEmpty(envelope.OrganizationId) ? "TENANT_MISSING"
            // The observation must name where it came from; an unsourced chain claim is
            // indistinguishable from one this process invented.
            : string.IsNullOrEmpty(envelope.SourceSystem) ? "SOURCE_SYSTEM_MISSING"
            : "CHAIN_OBSERVATION_RECORDED";
        var accepted = status == "CHAIN_OBSERVATION_RECORDED";
        var shape = KrptChainEvidence.DescribeShape(chainReference);

        await PublishAsync(envelope, accepted, status, chainReference, shape, ct);

        if (!accepted)
            return KrptDispatchResult.Refuse(triggerId, envelope.CorrelationId,
                KrptRefusalReason.EvidenceMismatch, status);

        var detail = JsonSerializer.Serialize(new
        {
            status,
            domain = Domain,
            chainReference,
            referenceShape = shape,
            sourceSystem = envelope.SourceSystem,
            onChainVerified = false,
            finalityVerifiedByHandler = false,
            financialStateChanged = false,
            externalAuthorityVerified = false,
        });
        KrptChainEvidence.AssertMakesNoAnchorClaim(detail, triggerId);
        return KrptDispatchResult.Ran(triggerId, envelope.CorrelationId) with { Detail = detail };
    }

    private async Task PublishAsync(KrptEnvelope envelope, bool accepted, string status,
        string? chainReference, string shape, CancellationToken ct)
    {
        var audit = new KrptChainAudit(
            EventName(accepted ? "completed" : "refused"), envelope.CorrelationId, envelope.CausationId,
            TriggerId, envelope.OrganizationId ?? string.Empty, chainReference ?? string.Empty, shape,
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
            throw new OperationCanceledException("Chain observation cancelled.", ct);
        }
        catch (OperationCanceledException) when (KrptAuditDelivery.IsBoundExpiry(deadline.Token, ct))
        {
            throw KrptAuditDelivery.Timeout("Chain audit delivery");
        }
        catch (Exception)
        {
            throw new InvalidOperationException("Chain audit delivery unconfirmed.");
        }
    }

    /// <summary>`KRPT.CHAIN.BLOCK_FINALIZED` -> `krpt.chain.block_finalized.completed`.</summary>
    private string EventName(string outcome) =>
        string.Concat("krpt.chain.", TriggerId.AsSpan("KRPT.CHAIN.".Length), ".", outcome).ToLowerInvariant();

    private static bool MatchesSpec(KrptEnvelope envelope, KrptTriggerSpec spec) =>
        envelope.Domain == spec.Domain &&
        envelope.Kind == spec.Kind &&
        envelope.Risk == spec.Risk &&
        envelope.Authorization == spec.Authorization &&
        envelope.Boundary == spec.Boundary &&
        envelope.AuditClassification == spec.AuditClassification &&
        envelope.DataClassification == spec.DataClassification;
}
