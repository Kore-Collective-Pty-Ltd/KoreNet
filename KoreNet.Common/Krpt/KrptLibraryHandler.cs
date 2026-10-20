using System.Text.Json;

namespace KoreNet.Common.Krpt;

public sealed record KrptLibraryAudit(
    string EventType, string CorrelationId, string? CausationId, string TriggerId,
    string OrganizationId, string ItemReference, string SourceSystem,
    DateTimeOffset TimestampUtc, string Status);

public interface IKrptLibraryAuditSink
{
    Task PublishAsync(KrptLibraryAudit audit, CancellationToken ct);
}

/// <summary>
/// Shared behaviour for the LIBRARY domain - the OMEGAFINAL library factory's governance
/// triggers, covering catalogued items (LIBRARY.*), training readiness (TRAINING.*), agent
/// permission drift (AGENT.*), orphaned triggers/functions (TRIGGER.*/FUNCTION.*), unmonitored
/// Logic Apps (LOGICAPP.*) and contract change notices (CONTRACT.*). They share one domain so
/// one audit shape serves them all.
///
/// These record that a catalogue assertion was reported: an item changed, an agent's declared
/// permissions drifted, a contract requires audit. No handler here deprecates, archives,
/// reconciles or overrides anything - RECONCILE, DEPRECATE, ARCHIVE and EMERGENCY_OVERRIDE are
/// catalogued as commands and this base refuses every mode but VALIDATE, so registration
/// widens observability rather than authority.
/// </summary>
public abstract class KrptLibraryHandlerBase(
    KrptTriggerRegistry registry, IKrptLibraryAuditSink auditSink) : IKrptTriggerHandler
{
    public const string Domain = "LIBRARY";

    private const string IdPrefix = "KRPT.";

    public abstract string TriggerId { get; }

    public async Task<KrptDispatchResult> HandleAsync(KrptEnvelope envelope, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(envelope);
        ct.ThrowIfCancellationRequested();
        var triggerId = TriggerId;

        if (!registry.TryGet(triggerId, out var spec) || spec.Domain != Domain)
            return KrptDispatchResult.Refuse(triggerId, string.Empty, KrptRefusalReason.UnknownTrigger,
                "NOT_A_LIBRARY_TRIGGER");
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

        // A library assertion naming no catalogue item asserts nothing.
        var item = envelope.EntityId ?? envelope.SourceEventId;
        var status =
            string.IsNullOrEmpty(item) ? "ITEM_MISSING"
            : string.IsNullOrEmpty(envelope.SourceSystem) ? "SOURCE_SYSTEM_MISSING"
            : "LIBRARY_EVENT_RECORDED";
        var accepted = status == "LIBRARY_EVENT_RECORDED";

        await PublishAsync(envelope, accepted, status, item, ct);

        if (!accepted)
            return KrptDispatchResult.Refuse(triggerId, envelope.CorrelationId,
                KrptRefusalReason.EvidenceMismatch, status);

        var detail = JsonSerializer.Serialize(new
        {
            status,
            domain = Domain,
            itemReference = item,
            reportedBy = envelope.SourceSystem,
            actionedByHandler = false,
            catalogueStateChanged = false,
            externalAuthorityVerified = false,
        });
        return KrptDispatchResult.Ran(triggerId, envelope.CorrelationId) with { Detail = detail };
    }

    private async Task PublishAsync(KrptEnvelope envelope, bool accepted, string status,
        string? item, CancellationToken ct)
    {
        var audit = new KrptLibraryAudit(
            EventName(accepted ? "completed" : "refused"), envelope.CorrelationId, envelope.CausationId,
            TriggerId, envelope.OrganizationId ?? string.Empty, item ?? string.Empty,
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
            throw new OperationCanceledException("Library event evaluation cancelled.", ct);
        }
        catch (OperationCanceledException) when (KrptAuditDelivery.IsBoundExpiry(deadline.Token, ct))
        {
            throw KrptAuditDelivery.Timeout("Library audit delivery");
        }
        catch (Exception)
        {
            throw new InvalidOperationException("Library audit delivery unconfirmed.");
        }
    }

    /// <summary>`KRPT.TRAINING.GAP_DETECTED` -> `krpt.training.gap_detected.completed`.</summary>
    private string EventName(string outcome) =>
        string.Concat("krpt.", TriggerId.AsSpan(IdPrefix.Length), ".", outcome).ToLowerInvariant();

    private static bool MatchesSpec(KrptEnvelope envelope, KrptTriggerSpec spec) =>
        envelope.Domain == spec.Domain &&
        envelope.Kind == spec.Kind &&
        envelope.Risk == spec.Risk &&
        envelope.Authorization == spec.Authorization &&
        envelope.Boundary == spec.Boundary &&
        envelope.AuditClassification == spec.AuditClassification &&
        envelope.DataClassification == spec.DataClassification;
}
