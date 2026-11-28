using System.Text.Json;

namespace KoreNet.Common.Krpt;

public sealed record KrptSystemEmergencyStopAudit(
    string EventType, string CorrelationId, string? CausationId, string TriggerId,
    string OrganizationId, string StopReference, DateTimeOffset TimestampUtc, string Status);

public interface IKrptSystemEmergencyStopAuditSink
{
    Task PublishAsync(KrptSystemEmergencyStopAudit audit, CancellationToken ct);
}

/// <summary>
/// Observes that an emergency stop was arrived at. It does NOT arm one.
///
/// The kill-switch path already exists and is mature:
/// KoreOps.PNR.Module KrptSystemEmergencyStopAdapter validates a sentinel.admin principal against
/// the control plane and MAPS a PnrKillSwitchResult rather than calling the switch itself. This
/// handler deliberately does not reach across to it — arming is a state change that belongs
/// behind the runbook gate, and no KRPT handler in this repo actuates.
///
/// The catalog declares CRITICAL + HUMAN_APPROVAL, so KrptDispatcher will not route here at all
/// without a signed approval envelope bound to this correlation. The Validate-only rule below is
/// a second, independent refusal rather than a restatement of that gate.
/// </summary>
public sealed class KrptSystemEmergencyStopHandler(
    KrptTriggerRegistry registry, IKrptSystemEmergencyStopAuditSink auditSink) : IKrptTriggerHandler
{
    public const string Id = "KRPT.SYSTEM.EMERGENCY_STOP";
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

        // The declared mode is EMERGENCY_STOP; honouring it would make this an actuator.
        if (envelope.ExecutionMode != KrptExecutionMode.Validate)
            return KrptDispatchResult.Refuse(Id, envelope.CorrelationId,
                envelope.ExecutionMode == KrptExecutionMode.Observe
                    ? KrptRefusalReason.ObserveMode
                    : KrptRefusalReason.NotAuthorized,
                "EXECUTION_NOT_PERFORMED_BY_HANDLER");

        var stopReference = envelope.EntityId;
        var status =
            string.IsNullOrEmpty(stopReference) ? "STOP_REFERENCE_MISSING"
            : string.IsNullOrEmpty(envelope.OrganizationId) ? "TENANT_MISSING"
            // A CRITICAL stop with no named author is not attributable after the fact.
            : string.IsNullOrEmpty(envelope.ActorId) ? "ACTOR_MISSING"
            : string.IsNullOrEmpty(envelope.CurrentState) ? "CURRENT_STATE_MISSING"
            : "EMERGENCY_STOP_OBSERVED";
        var accepted = status == "EMERGENCY_STOP_OBSERVED";

        await PublishAsync(envelope, accepted, status, stopReference, ct);

        if (!accepted)
            return KrptDispatchResult.Refuse(Id, envelope.CorrelationId,
                KrptRefusalReason.EvidenceMismatch, status);

        return KrptDispatchResult.Ran(Id, envelope.CorrelationId) with
        {
            Detail = JsonSerializer.Serialize(new
            {
                status,
                domain = Domain,
                stopReference,
                observedFrom = envelope.CurrentState,
                killSwitchArmedByHandler = false,
                financialStateChanged = false,
                externalAuthorityVerified = false,
            }),
        };
    }

    private async Task PublishAsync(KrptEnvelope envelope, bool accepted, string status,
        string? stopReference, CancellationToken ct)
    {
        var audit = new KrptSystemEmergencyStopAudit(
            accepted ? "krpt.system.emergency_stop.completed" : "krpt.system.emergency_stop.refused",
            envelope.CorrelationId, envelope.CausationId, Id, envelope.OrganizationId ?? string.Empty,
            stopReference ?? string.Empty, DateTimeOffset.UtcNow, status);

        using var deadline = CancellationTokenSource.CreateLinkedTokenSource(ct);
        deadline.CancelAfter(KrptAuditDelivery.Bound);
        try
        {
            await auditSink.PublishAsync(audit, deadline.Token).WaitAsync(deadline.Token);
            deadline.Token.ThrowIfCancellationRequested();
        }
        catch (OperationCanceledException) when (ct.IsCancellationRequested)
        {
            throw new OperationCanceledException("Emergency stop observation cancelled.", ct);
        }
        catch (OperationCanceledException) when (KrptAuditDelivery.IsBoundExpiry(deadline.Token, ct))
        {
            throw KrptAuditDelivery.Timeout("Emergency stop audit delivery");
        }
        catch (Exception)
        {
            throw new InvalidOperationException("Emergency stop audit delivery unconfirmed.");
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
