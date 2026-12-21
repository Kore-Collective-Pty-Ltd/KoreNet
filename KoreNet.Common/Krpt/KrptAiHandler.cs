using System.Text.Json;

namespace KoreNet.Common.Krpt;

public sealed record KrptAiAudit(
    string EventType, string CorrelationId, string? CausationId, string TriggerId,
    string OrganizationId, string ArtifactReference, string SourceSystem,
    DateTimeOffset TimestampUtc, string Status);

public interface IKrptAiAuditSink
{
    Task PublishAsync(KrptAiAudit audit, CancellationToken ct);
}

/// <summary>
/// Shared behaviour for the AI domain - learning signals, training gaps, evaluation outcomes,
/// model drift and model/prompt/knowledge change notices for the fleet's AI surfaces.
///
/// These record that an AI lifecycle assertion was reported. No handler here trains a model,
/// applies a learning signal or changes a prompt or model: MODEL_CHANGED and PROMPT_CHANGED are
/// gated workflows and this base refuses every mode but VALIDATE, so registration widens
/// observability rather than authority over the model estate.
/// </summary>
public abstract class KrptAiHandlerBase(
    KrptTriggerRegistry registry, IKrptAiAuditSink auditSink) : IKrptTriggerHandler
{
    public const string Domain = "AI";

    private const string IdPrefix = "KRPT.AI.";

    public abstract string TriggerId { get; }

    public async Task<KrptDispatchResult> HandleAsync(KrptEnvelope envelope, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(envelope);
        ct.ThrowIfCancellationRequested();
        var triggerId = TriggerId;

        if (!registry.TryGet(triggerId, out var spec) || spec.Domain != Domain)
            return KrptDispatchResult.Refuse(triggerId, string.Empty, KrptRefusalReason.UnknownTrigger,
                "NOT_AN_AI_TRIGGER");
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

        // An AI lifecycle event naming no model, signal or artifact asserts nothing.
        var artifact = envelope.EntityId ?? envelope.SourceEventId;
        var status =
            string.IsNullOrEmpty(artifact) ? "ARTIFACT_MISSING"
            : string.IsNullOrEmpty(envelope.SourceSystem) ? "SOURCE_SYSTEM_MISSING"
            : "AI_EVENT_RECORDED";
        var accepted = status == "AI_EVENT_RECORDED";

        await PublishAsync(envelope, accepted, status, artifact, ct);

        if (!accepted)
            return KrptDispatchResult.Refuse(triggerId, envelope.CorrelationId,
                KrptRefusalReason.EvidenceMismatch, status);

        var detail = JsonSerializer.Serialize(new
        {
            status,
            domain = Domain,
            artifactReference = artifact,
            reportedBy = envelope.SourceSystem,
            modelChangedByHandler = false,
            promptChangedByHandler = false,
            trainingAppliedByHandler = false,
            externalAuthorityVerified = false,
        });
        return KrptDispatchResult.Ran(triggerId, envelope.CorrelationId) with { Detail = detail };
    }

    private async Task PublishAsync(KrptEnvelope envelope, bool accepted, string status,
        string? artifact, CancellationToken ct)
    {
        var audit = new KrptAiAudit(
            EventName(accepted ? "completed" : "refused"), envelope.CorrelationId, envelope.CausationId,
            TriggerId, envelope.OrganizationId ?? string.Empty, artifact ?? string.Empty,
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
            throw new OperationCanceledException("AI event evaluation cancelled.", ct);
        }
        catch (OperationCanceledException) when (KrptAuditDelivery.IsBoundExpiry(deadline.Token, ct))
        {
            throw KrptAuditDelivery.Timeout("AI audit delivery");
        }
        catch (Exception)
        {
            throw new InvalidOperationException("AI audit delivery unconfirmed.");
        }
    }

    /// <summary>`KRPT.AI.MODEL_DRIFT` -> `krpt.ai.model_drift.completed`.</summary>
    private string EventName(string outcome) =>
        string.Concat("krpt.ai.", TriggerId.AsSpan(IdPrefix.Length), ".", outcome).ToLowerInvariant();

    private static bool MatchesSpec(KrptEnvelope envelope, KrptTriggerSpec spec) =>
        envelope.Domain == spec.Domain &&
        envelope.Kind == spec.Kind &&
        envelope.Risk == spec.Risk &&
        envelope.Authorization == spec.Authorization &&
        envelope.Boundary == spec.Boundary &&
        envelope.AuditClassification == spec.AuditClassification &&
        envelope.DataClassification == spec.DataClassification;
}
