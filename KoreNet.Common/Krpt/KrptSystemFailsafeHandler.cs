using System.Text.Json;

namespace KoreNet.Common.Krpt;

public sealed record KrptSystemFailsafeAudit(
    string EventType, string CorrelationId, string? CausationId, string TriggerId,
    string OrganizationId, string FailsafeReference, DateTimeOffset TimestampUtc, string Status);

public interface IKrptSystemFailsafeAuditSink
{
    Task PublishAsync(KrptSystemFailsafeAudit audit, CancellationToken ct);
}

/// <summary>
/// Observes that a failsafe was engaged by the host. It does NOT engage one.
///
/// The catalog declares this COMMAND at CONTROLLED_EXECUTION, but no KRPT handler in this repo
/// actuates: KrptSystemStopHandler reports `shutdownInitiatedByHandler = false`, and the
/// schema-migration and config-rollback adapters validate or propose and refuse anything above
/// Validate. Engaging a failsafe is a state change and belongs behind the runbook gate, so this
/// handler refuses every mode except Validate rather than honouring its declared execution mode.
/// </summary>
public sealed class KrptSystemFailsafeHandler(
    KrptTriggerRegistry registry, IKrptSystemFailsafeAuditSink auditSink) : IKrptTriggerHandler
{
    public const string Id = "KRPT.SYSTEM.FAILSAFE";
    public const string Domain = "SYSTEM";

    public string TriggerId => Id;

    public async Task<KrptDispatchResult> HandleAsync(KrptEnvelope envelope, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(envelope);
        ct.ThrowIfCancellationRequested();

        if (!registry.TryGet(Id, out var spec) || spec.Domain != Domain)
            return KrptDispatchResult.Refuse(Id, string.Empty, KrptRefusalReason.UnknownTrigger,
                "NOT_A_SYSTEM_TRIGGER");
        if (envelope.TriggerId != Id)
            return KrptDispatchResult.Refuse(Id, string.Empty, KrptRefusalReason.EvidenceMismatch,
                "TRIGGER_MISMATCH");
        if (!MatchesSpec(envelope, spec))
            return KrptDispatchResult.Refuse(Id, envelope.CorrelationId, KrptRefusalReason.EvidenceMismatch,
                "INVALID_METADATA");

        // The declared mode is CONTROLLED_EXECUTION; honouring it would make this an actuator.
        if (envelope.ExecutionMode != KrptExecutionMode.Validate)
            return KrptDispatchResult.Refuse(Id, envelope.CorrelationId,
                envelope.ExecutionMode == KrptExecutionMode.Observe
                    ? KrptRefusalReason.ObserveMode
                    : KrptRefusalReason.NotAuthorized,
                "EXECUTION_NOT_PERFORMED_BY_HANDLER");

        var failsafeReference = envelope.EntityId;
        var status =
            string.IsNullOrEmpty(failsafeReference) ? "FAILSAFE_REFERENCE_MISSING"
            : string.IsNullOrEmpty(envelope.OrganizationId) ? "TENANT_MISSING"
            // Observing an engagement requires a prior state to have moved away from.
            : string.IsNullOrEmpty(envelope.CurrentState) ? "CURRENT_STATE_MISSING"
            : "FAILSAFE_ENGAGEMENT_OBSERVED";
        var accepted = status == "FAILSAFE_ENGAGEMENT_OBSERVED";

        await PublishAsync(envelope, accepted, status, failsafeReference, ct);

        if (!accepted)
            return KrptDispatchResult.Refuse(Id, envelope.CorrelationId,
                KrptRefusalReason.EvidenceMismatch, status);

        return KrptDispatchResult.Ran(Id, envelope.CorrelationId) with
        {
            Detail = JsonSerializer.Serialize(new
            {
                status,
                domain = Domain,
                failsafeReference,
                observedFrom = envelope.CurrentState,
                failsafeEngagedByHandler = false,
                financialStateChanged = false,
                externalAuthorityVerified = false,
            }),
        };
    }

    private async Task PublishAsync(KrptEnvelope envelope, bool accepted, string status,
        string? failsafeReference, CancellationToken ct)
    {
        var audit = new KrptSystemFailsafeAudit(
            accepted ? "krpt.system.failsafe.completed" : "krpt.system.failsafe.refused",
            envelope.CorrelationId, envelope.CausationId, Id, envelope.OrganizationId ?? string.Empty,
            failsafeReference ?? string.Empty, DateTimeOffset.UtcNow, status);

        using var deadline = CancellationTokenSource.CreateLinkedTokenSource(ct);
        deadline.CancelAfter(KrptAuditDelivery.Bound);
        try
        {
            await auditSink.PublishAsync(audit, deadline.Token).WaitAsync(deadline.Token);
            deadline.Token.ThrowIfCancellationRequested();
        }
        catch (OperationCanceledException) when (ct.IsCancellationRequested)
        {
            throw new OperationCanceledException("Failsafe observation cancelled.", ct);
        }
        catch (OperationCanceledException) when (KrptAuditDelivery.IsBoundExpiry(deadline.Token, ct))
        {
            throw KrptAuditDelivery.Timeout("Failsafe audit delivery");
        }
        catch (Exception)
        {
            throw new InvalidOperationException("Failsafe audit delivery unconfirmed.");
        }
    }

    private static bool MatchesSpec(KrptEnvelope envelope, KrptTriggerSpec spec) =>
        envelope.Domain == spec.Domain &&
        envelope.Kind == spec.Kind &&
        envelope.Risk == spec.Risk &&
        envelope.Authorization == spec.Authorization &&
        envelope.Boundary == spec.Boundary &&
        envelope.AuditClassification == spec.AuditClassification &&
        envelope.DataClassification == spec.DataClassification;
}
