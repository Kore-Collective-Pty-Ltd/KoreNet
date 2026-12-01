using System.Text.Json;

namespace KoreNet.Common.Krpt;

public sealed record KrptRagAudit(
    string EventType, string CorrelationId, string? CausationId, string TriggerId,
    string OrganizationId, string IndexReference, string SourceSystem,
    DateTimeOffset TimestampUtc, string Status);

public interface IKrptRagAuditSink
{
    Task PublishAsync(KrptRagAudit audit, CancellationToken ct);
}

/// <summary>
/// Shared behaviour for the RAG domain - retrieval-quality degradation alerts and index update
/// notices for the fleet's retrieval surfaces. These record that a RAG lifecycle event was
/// reported; no handler here mutates an index or retrains retrieval.
/// </summary>
public abstract class KrptRagHandlerBase(
    KrptTriggerRegistry registry, IKrptRagAuditSink auditSink) : IKrptTriggerHandler
{
    public const string Domain = "RAG";

    private const string IdPrefix = "KRPT.RAG.";

    public abstract string TriggerId { get; }

    public async Task<KrptDispatchResult> HandleAsync(KrptEnvelope envelope, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(envelope);
        ct.ThrowIfCancellationRequested();
        var triggerId = TriggerId;

        if (!registry.TryGet(triggerId, out var spec) || spec.Domain != Domain)
            return KrptDispatchResult.Refuse(triggerId, string.Empty, KrptRefusalReason.UnknownTrigger,
                "NOT_A_RAG_TRIGGER");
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

        var index = envelope.EntityId ?? envelope.SourceEventId;
        var status =
            string.IsNullOrEmpty(index) ? "INDEX_MISSING"
            : string.IsNullOrEmpty(envelope.SourceSystem) ? "SOURCE_SYSTEM_MISSING"
            : "RAG_EVENT_RECORDED";
        var accepted = status == "RAG_EVENT_RECORDED";

        await PublishAsync(envelope, accepted, status, index, ct);

        if (!accepted)
            return KrptDispatchResult.Refuse(triggerId, envelope.CorrelationId,
                KrptRefusalReason.EvidenceMismatch, status);

        var detail = JsonSerializer.Serialize(new
        {
            status,
            domain = Domain,
            indexReference = index,
            reportedBy = envelope.SourceSystem,
            indexMutatedByHandler = false,
            externalAuthorityVerified = false,
        });
        return KrptDispatchResult.Ran(triggerId, envelope.CorrelationId) with { Detail = detail };
    }

    private async Task PublishAsync(KrptEnvelope envelope, bool accepted, string status,
        string? index, CancellationToken ct)
    {
        var audit = new KrptRagAudit(
            EventName(accepted ? "completed" : "refused"), envelope.CorrelationId, envelope.CausationId,
            TriggerId, envelope.OrganizationId ?? string.Empty, index ?? string.Empty,
            envelope.SourceSystem ?? string.Empty, DateTimeOffset.UtcNow, status);

        using var deadline = CancellationTokenSource.CreateLinkedTokenSource(ct);
        deadline.CancelAfter(KrptAuditDelivery.Bound);
        try
        {
            await auditSink.PublishAsync(audit, deadline.Token).WaitAsync(deadline.Token);
            deadline.Token.ThrowIfCancellationRequested();
        }
        catch (OperationCanceledException) when (ct.IsCancellationRequested)
        {
            throw new OperationCanceledException("RAG event evaluation cancelled.", ct);
        }
        catch (OperationCanceledException) when (KrptAuditDelivery.IsBoundExpiry(deadline.Token, ct))
        {
            throw KrptAuditDelivery.Timeout("RAG audit delivery");
        }
        catch (Exception)
        {
            throw new InvalidOperationException("RAG audit delivery unconfirmed.");
        }
    }

    /// <summary>`KRPT.RAG.QUALITY_DEGRADED` -> `krpt.rag.quality_degraded.completed`.</summary>
    private string EventName(string outcome) =>
        string.Concat("krpt.rag.", TriggerId.AsSpan(IdPrefix.Length), ".", outcome).ToLowerInvariant();

    private static bool MatchesSpec(KrptEnvelope envelope, KrptTriggerSpec spec) =>
        envelope.Domain == spec.Domain &&
        envelope.Kind == spec.Kind &&
        envelope.Risk == spec.Risk &&
        envelope.Authorization == spec.Authorization &&
        envelope.Boundary == spec.Boundary &&
        envelope.AuditClassification == spec.AuditClassification &&
        envelope.DataClassification == spec.DataClassification;
}

public sealed class KrptRagQualityDegradedHandler(KrptTriggerRegistry registry, IKrptRagAuditSink sink)
    : KrptRagHandlerBase(registry, sink)
{
    public const string Id = "KRPT.RAG.QUALITY_DEGRADED";
    public override string TriggerId => Id;
}

public sealed class KrptRagIndexUpdatedHandler(KrptTriggerRegistry registry, IKrptRagAuditSink sink)
    : KrptRagHandlerBase(registry, sink)
{
    public const string Id = "KRPT.RAG.INDEX_UPDATED";
    public override string TriggerId => Id;
}
