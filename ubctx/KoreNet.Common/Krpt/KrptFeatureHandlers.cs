using System.Text.Json;

namespace KoreNet.Common.Krpt;

public sealed record KrptFeatureAudit(
    string EventType, string CorrelationId, string? CausationId, string TriggerId,
    string OrganizationId, string FeatureKey, DateTimeOffset TimestampUtc, string Status);

public interface IKrptFeatureAuditSink
{
    Task PublishAsync(KrptFeatureAudit audit, CancellationToken ct);
}

/// <summary>
/// Shared behaviour for the SYSTEM feature-flag lifecycle events. Abstract so it declares no
/// canonical identity of its own; each trigger gets a concrete handler below.
///
/// These observe a flag transition that has already happened elsewhere. The handler does not
/// toggle anything: the catalog declares them EVENT, and treating an observation as a control
/// surface would turn a report into an actuator.
/// </summary>
public abstract class KrptFeatureHandlerBase(
    KrptTriggerRegistry registry, IKrptFeatureAuditSink auditSink) : IKrptTriggerHandler
{
    public const string Domain = "SYSTEM";

    public abstract string TriggerId { get; }

    /// <summary>The flag state this trigger reports having been reached.</summary>
    protected abstract string ObservedState { get; }

    public async Task<KrptDispatchResult> HandleAsync(KrptEnvelope envelope, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(envelope);
        ct.ThrowIfCancellationRequested();
        var triggerId = TriggerId;

        if (!registry.TryGet(triggerId, out var spec) || spec.Domain != Domain)
            return KrptDispatchResult.Refuse(triggerId, string.Empty, KrptRefusalReason.UnknownTrigger,
                "NOT_A_SYSTEM_TRIGGER");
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

        var featureKey = envelope.EntityId;
        var status =
            string.IsNullOrEmpty(featureKey) ? "FEATURE_MISSING"
            : string.IsNullOrEmpty(envelope.OrganizationId) ? "TENANT_MISSING"
            // A DISABLED event carrying a RequestedState of enabled contradicts itself.
            : envelope.RequestedState is { Length: > 0 } requested &&
              !string.Equals(requested, ObservedState, StringComparison.OrdinalIgnoreCase) ? "STATE_CONTRADICTION"
            : "FEATURE_STATE_OBSERVED";
        var accepted = status == "FEATURE_STATE_OBSERVED";

        await PublishAsync(envelope, accepted, status, featureKey, ct);

        if (!accepted)
            return KrptDispatchResult.Refuse(triggerId, envelope.CorrelationId,
                KrptRefusalReason.EvidenceMismatch, status);

        return KrptDispatchResult.Ran(triggerId, envelope.CorrelationId) with
        {
            Detail = JsonSerializer.Serialize(new
            {
                status,
                domain = Domain,
                featureKey,
                observedState = ObservedState,
                flagMutatedByHandler = false,
                externalAuthorityVerified = false,
            }),
        };
    }

    private async Task PublishAsync(KrptEnvelope envelope, bool accepted, string status,
        string? featureKey, CancellationToken ct)
    {
        var audit = new KrptFeatureAudit(
            EventName(accepted ? "completed" : "refused"), envelope.CorrelationId, envelope.CausationId,
            TriggerId, envelope.OrganizationId ?? string.Empty, featureKey ?? string.Empty,
            DateTimeOffset.UtcNow, status);

        using var deadline = CancellationTokenSource.CreateLinkedTokenSource(ct);
        deadline.CancelAfter(KrptAuditDelivery.Bound);
        try
        {
            await auditSink.PublishAsync(audit, deadline.Token).WaitAsync(deadline.Token);
            deadline.Token.ThrowIfCancellationRequested();
        }
        catch (OperationCanceledException) when (ct.IsCancellationRequested)
        {
            throw new OperationCanceledException("Feature flag observation cancelled.", ct);
        }
        catch (OperationCanceledException) when (KrptAuditDelivery.IsBoundExpiry(deadline.Token, ct))
        {
            throw KrptAuditDelivery.Timeout("Feature flag audit delivery");
        }
        catch (Exception)
        {
            throw new InvalidOperationException("Feature flag audit delivery unconfirmed.");
        }
    }

    /// <summary>`KRPT.FEATURE.DISABLED` -> `krpt.feature.disabled.completed`.</summary>
    private string EventName(string outcome) =>
        string.Concat("krpt.feature.", TriggerId.AsSpan("KRPT.FEATURE.".Length), ".", outcome).ToLowerInvariant();

    private static bool MatchesSpec(KrptEnvelope envelope, KrptTriggerSpec spec) =>
        envelope.Domain == spec.Domain &&
        envelope.Kind == spec.Kind &&
        envelope.Risk == spec.Risk &&
        envelope.Authorization == spec.Authorization &&
        envelope.Boundary == spec.Boundary &&
        envelope.AuditClassification == spec.AuditClassification &&
        envelope.DataClassification == spec.DataClassification;
}

public sealed class KrptFeatureEnabledHandler(KrptTriggerRegistry registry, IKrptFeatureAuditSink sink)
    : KrptFeatureHandlerBase(registry, sink)
{
    public const string Id = "KRPT.FEATURE.ENABLED";
    public override string TriggerId => Id;
    protected override string ObservedState => "ENABLED";
}

public sealed class KrptFeatureDisabledHandler(KrptTriggerRegistry registry, IKrptFeatureAuditSink sink)
    : KrptFeatureHandlerBase(registry, sink)
{
    public const string Id = "KRPT.FEATURE.DISABLED";
    public override string TriggerId => Id;
    protected override string ObservedState => "DISABLED";
}
