using System.Text.Json;

namespace KoreNet.Common.Krpt;

public sealed record KrptGenesisAudit(
    string EventType, string CorrelationId, string? CausationId, string TriggerId,
    string OrganizationId, string GenesisReference, string ReferenceShape,
    DateTimeOffset TimestampUtc, string Status);

public interface IKrptGenesisAuditSink
{
    Task PublishAsync(KrptGenesisAudit audit, CancellationToken ct);
}

/// <summary>
/// Shared behaviour for the GENESIS domain. Abstract so it declares no canonical identity; each
/// trigger gets a concrete handler below.
///
/// The catalog's invariant is "exactly one committed genesis per chain identity". Nothing here
/// enforces that, because nothing here commits anything: KoreNet.Common is a leaf project with
/// no chain RPC and no store, so a handler cannot know whether a genesis already exists. These
/// RECORD a genesis-lifecycle observation reported by something else. Every result carries
/// genesisCommittedByHandler=false and externalAuthorityVerified=false, and
/// <see cref="KrptChainEvidence.AssertMakesNoAnchorClaim"/> refuses a payload that names a
/// field asserting an on-chain anchor - a genesis hash is hex-shaped exactly like a local
/// digest, and shape is never proof.
/// </summary>
public abstract class KrptGenesisHandlerBase(
    KrptTriggerRegistry registry, IKrptGenesisAuditSink auditSink) : IKrptTriggerHandler
{
    public const string Domain = "GENESIS";

    public abstract string TriggerId { get; }

    public async Task<KrptDispatchResult> HandleAsync(KrptEnvelope envelope, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(envelope);
        ct.ThrowIfCancellationRequested();
        var triggerId = TriggerId;

        if (!registry.TryGet(triggerId, out var spec) || spec.Domain != Domain)
            return KrptDispatchResult.Refuse(triggerId, string.Empty, KrptRefusalReason.UnknownTrigger,
                "NOT_A_GENESIS_TRIGGER");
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

        var genesisReference = envelope.EntityId;
        var status =
            // "Exactly one genesis per chain identity" is only checkable against a named identity;
            // an unnamed genesis observation cannot be attributed to one.
            string.IsNullOrEmpty(genesisReference) ? "GENESIS_REFERENCE_MISSING"
            : string.IsNullOrEmpty(envelope.OrganizationId) ? "TENANT_MISSING"
            : "GENESIS_OBSERVATION_RECORDED";
        var accepted = status == "GENESIS_OBSERVATION_RECORDED";
        var shape = KrptChainEvidence.DescribeShape(genesisReference);

        await PublishAsync(envelope, accepted, status, genesisReference, shape, ct);

        if (!accepted)
            return KrptDispatchResult.Refuse(triggerId, envelope.CorrelationId,
                KrptRefusalReason.EvidenceMismatch, status);

        var detail = JsonSerializer.Serialize(new
        {
            status,
            domain = Domain,
            genesisReference,
            referenceShape = shape,
            sourceSystem = envelope.SourceSystem,
            risk = spec.Risk.ToString(),
            authorization = spec.Authorization.ToString(),
            genesisCommittedByHandler = false,
            uniquenessVerifiedByHandler = false,
            financialStateChanged = false,
            externalAuthorityVerified = false,
        });
        KrptChainEvidence.AssertMakesNoAnchorClaim(detail, triggerId);
        return KrptDispatchResult.Ran(triggerId, envelope.CorrelationId) with { Detail = detail };
    }

    private async Task PublishAsync(KrptEnvelope envelope, bool accepted, string status,
        string? genesisReference, string shape, CancellationToken ct)
    {
        var audit = new KrptGenesisAudit(
            EventName(accepted ? "completed" : "refused"), envelope.CorrelationId, envelope.CausationId,
            TriggerId, envelope.OrganizationId ?? string.Empty, genesisReference ?? string.Empty, shape,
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
            throw new OperationCanceledException("Genesis lifecycle observation cancelled.", ct);
        }
        catch (OperationCanceledException) when (KrptAuditDelivery.IsBoundExpiry(deadline.Token, ct))
        {
            throw KrptAuditDelivery.Timeout("Genesis audit delivery");
        }
        catch (Exception)
        {
            throw new InvalidOperationException("Genesis audit delivery unconfirmed.");
        }
    }

    /// <summary>`KRPT.GENESIS.COMMIT` -> `krpt.genesis.commit.completed`.</summary>
    private string EventName(string outcome) =>
        string.Concat("krpt.genesis.", TriggerId.AsSpan("KRPT.GENESIS.".Length), ".", outcome).ToLowerInvariant();

    private static bool MatchesSpec(KrptEnvelope envelope, KrptTriggerSpec spec) =>
        envelope.Domain == spec.Domain &&
        envelope.Kind == spec.Kind &&
        envelope.Risk == spec.Risk &&
        envelope.Authorization == spec.Authorization &&
        envelope.Boundary == spec.Boundary &&
        envelope.AuditClassification == spec.AuditClassification &&
        envelope.DataClassification == spec.DataClassification;
}
