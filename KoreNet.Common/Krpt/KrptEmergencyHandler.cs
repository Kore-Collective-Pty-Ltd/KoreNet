using System.Text.Json;

namespace KoreNet.Common.Krpt;

public sealed record KrptEmergencyAudit(
    string EventType, string CorrelationId, string? CausationId, string TriggerId,
    string OrganizationId, string ActorId, string PauseReference,
    DateTimeOffset TimestampUtc, string Status);

public interface IKrptEmergencyAuditSink
{
    Task PublishAsync(KrptEmergencyAudit audit, CancellationToken ct);
}

/// <summary>
/// Shared behaviour for the EMERGENCY domain. Abstract so it declares no canonical identity; each
/// trigger gets a concrete handler in KrptEmergencyTriggerHandlers.
///
/// These RECORD that a pause was reported elsewhere. No handler here pauses anything.
///
/// The catalog declares mode EMERGENCY_STOP for every trigger in this domain. Honouring that mode
/// would turn nine observers into a platform-wide kill switch reachable by any caller that can
/// shape an envelope - and the domain is OPERATOR-authorized, so KrptDispatcher does not gate it.
/// The Validate-only rule below is therefore the control, not a restatement of one: every other
/// mode, EMERGENCY_STOP included, is refused as NotAuthorized.
///
/// The actuation path already exists and is mature (KoreOps.PNR.Module kill-switch, behind the
/// runbook gate). This domain deliberately holds no reference to it: adding a cross-module
/// dependency whose only purpose is actuation is how an observer becomes an actuator by accident.
/// </summary>
public abstract class KrptEmergencyHandlerBase(
    KrptTriggerRegistry registry, IKrptEmergencyAuditSink auditSink) : IKrptTriggerHandler
{
    public const string Domain = "EMERGENCY";

    public abstract string TriggerId { get; }

    public async Task<KrptDispatchResult> HandleAsync(KrptEnvelope envelope, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(envelope);
        ct.ThrowIfCancellationRequested();
        var triggerId = TriggerId;

        if (!registry.TryGet(triggerId, out var spec) || spec.Domain != Domain)
            return KrptDispatchResult.Refuse(triggerId, string.Empty, KrptRefusalReason.UnknownTrigger,
                "NOT_AN_EMERGENCY_TRIGGER");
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

        var pauseReference = envelope.EntityId;
        var status =
            string.IsNullOrEmpty(pauseReference) ? "PAUSE_REFERENCE_MISSING"
            : string.IsNullOrEmpty(envelope.OrganizationId) ? "TENANT_MISSING"
            // An emergency action with no named author is not attributable after the fact.
            : string.IsNullOrEmpty(envelope.ActorId) ? "ACTOR_MISSING"
            // An unsourced pause claim is indistinguishable from one this process invented.
            : string.IsNullOrEmpty(envelope.SourceSystem) ? "SOURCE_SYSTEM_MISSING"
            : "EMERGENCY_PAUSE_OBSERVED";
        var accepted = status == "EMERGENCY_PAUSE_OBSERVED";

        await PublishAsync(envelope, accepted, status, pauseReference, ct);

        if (!accepted)
            return KrptDispatchResult.Refuse(triggerId, envelope.CorrelationId,
                KrptRefusalReason.EvidenceMismatch, status);

        return KrptDispatchResult.Ran(triggerId, envelope.CorrelationId) with
        {
            Detail = JsonSerializer.Serialize(new
            {
                status,
                domain = Domain,
                pauseReference,
                actorId = envelope.ActorId,
                sourceSystem = envelope.SourceSystem,
                pauseAppliedByHandler = false,
                killSwitchArmedByHandler = false,
                financialStateChanged = false,
                externalAuthorityVerified = false,
            }),
        };
    }

    private async Task PublishAsync(KrptEnvelope envelope, bool accepted, string status,
        string? pauseReference, CancellationToken ct)
    {
        var audit = new KrptEmergencyAudit(
            EventName(accepted ? "completed" : "refused"), envelope.CorrelationId, envelope.CausationId,
            TriggerId, envelope.OrganizationId ?? string.Empty, envelope.ActorId ?? string.Empty,
            pauseReference ?? string.Empty, DateTimeOffset.UtcNow, status);

        using var deadline = CancellationTokenSource.CreateLinkedTokenSource(ct);
        deadline.CancelAfter(KrptAuditDelivery.Bound);
        try
        {
            await auditSink.PublishAsync(audit, deadline.Token).WaitAsync(deadline.Token);
            deadline.Token.ThrowIfCancellationRequested();
        }
        catch (OperationCanceledException) when (ct.IsCancellationRequested)
        {
            throw new OperationCanceledException("Emergency pause observation cancelled.", ct);
        }
        catch (OperationCanceledException) when (KrptAuditDelivery.IsBoundExpiry(deadline.Token, ct))
        {
            throw KrptAuditDelivery.Timeout("Emergency audit delivery");
        }
        catch (Exception)
        {
            throw new InvalidOperationException("Emergency audit delivery unconfirmed.");
        }
    }

    /// <summary>`KRPT.EMERGENCY.GLOBAL_PAUSE` -> `krpt.emergency.global_pause.completed`.</summary>
    private string EventName(string outcome) =>
        string.Concat("krpt.emergency.", TriggerId.AsSpan("KRPT.EMERGENCY.".Length), ".", outcome)
            .ToLowerInvariant();

    private static bool MatchesSpec(KrptEnvelope envelope, KrptTriggerSpec spec) =>
        envelope.Domain == spec.Domain &&
        envelope.Kind == spec.Kind &&
        envelope.Risk == spec.Risk &&
        envelope.Authorization == spec.Authorization &&
        envelope.Boundary == spec.Boundary &&
        envelope.AuditClassification == spec.AuditClassification &&
        envelope.DataClassification == spec.DataClassification;
}
