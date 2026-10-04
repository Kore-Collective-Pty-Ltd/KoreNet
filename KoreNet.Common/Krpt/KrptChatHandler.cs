using System.Text.Json;

namespace KoreNet.Common.Krpt;

public sealed record KrptChatAudit(
    string EventType, string CorrelationId, string? CausationId, string TriggerId,
    string OrganizationId, string SessionReference, string SourceSystem,
    DateTimeOffset TimestampUtc, string Status);

public interface IKrptChatAuditSink
{
    Task PublishAsync(KrptChatAudit audit, CancellationToken ct);
}

/// <summary>
/// Shared behaviour for the CHAT domain - login success and session error signals from the
/// fleet's chat surfaces. These record that a chat lifecycle event was reported; a session id
/// is pseudonymised before it leaves the handler so conversation metadata is not disclosed.
/// </summary>
public abstract class KrptChatHandlerBase(
    KrptTriggerRegistry registry, IKrptChatAuditSink auditSink) : IKrptTriggerHandler
{
    public const string Domain = "CHAT";

    private const string IdPrefix = "KRPT.CHAT.";

    public abstract string TriggerId { get; }

    public async Task<KrptDispatchResult> HandleAsync(KrptEnvelope envelope, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(envelope);
        ct.ThrowIfCancellationRequested();
        var triggerId = TriggerId;

        if (!registry.TryGet(triggerId, out var spec) || spec.Domain != Domain)
            return KrptDispatchResult.Refuse(triggerId, string.Empty, KrptRefusalReason.UnknownTrigger,
                "NOT_A_CHAT_TRIGGER");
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

        var session = envelope.EntityId ?? envelope.SourceEventId;
        var status =
            string.IsNullOrEmpty(session) ? "SESSION_MISSING"
            : string.IsNullOrEmpty(envelope.SourceSystem) ? "SOURCE_SYSTEM_MISSING"
            : "CHAT_EVENT_RECORDED";
        var accepted = status == "CHAT_EVENT_RECORDED";

        await PublishAsync(envelope, accepted, status, session, ct);

        if (!accepted)
            return KrptDispatchResult.Refuse(triggerId, envelope.CorrelationId,
                KrptRefusalReason.EvidenceMismatch, status);

        var detail = JsonSerializer.Serialize(new
        {
            status,
            domain = Domain,
            sessionReference = KrptPii.Reference(session),
            reportedBy = envelope.SourceSystem,
            externalAuthorityVerified = false,
        });
        KrptPii.AssertNoRawSubject(detail, envelope);
        return KrptDispatchResult.Ran(triggerId, envelope.CorrelationId) with { Detail = detail };
    }

    private async Task PublishAsync(KrptEnvelope envelope, bool accepted, string status,
        string? session, CancellationToken ct)
    {
        var audit = new KrptChatAudit(
            EventName(accepted ? "completed" : "refused"), envelope.CorrelationId, envelope.CausationId,
            TriggerId, envelope.OrganizationId ?? string.Empty, KrptPii.Reference(session),
            envelope.SourceSystem ?? string.Empty, DateTimeOffset.UtcNow, status);
        KrptPii.AssertNoRawSubject(JsonSerializer.Serialize(audit), envelope);

        using var deadline = CancellationTokenSource.CreateLinkedTokenSource(ct);
        deadline.CancelAfter(KrptAuditDelivery.Bound);
        try
        {
            await auditSink.PublishAsync(audit, deadline.Token).WaitAsync(deadline.Token);
            deadline.Token.ThrowIfCancellationRequested();
        }
        catch (OperationCanceledException) when (ct.IsCancellationRequested)
        {
            throw new OperationCanceledException("Chat event evaluation cancelled.", ct);
        }
        catch (OperationCanceledException) when (KrptAuditDelivery.IsBoundExpiry(deadline.Token, ct))
        {
            throw KrptAuditDelivery.Timeout("Chat audit delivery");
        }
        catch (Exception)
        {
            throw new InvalidOperationException("Chat audit delivery unconfirmed.");
        }
    }

    /// <summary>`KRPT.CHAT.SESSION_ERROR` -> `krpt.chat.session_error.completed`.</summary>
    private string EventName(string outcome) =>
        string.Concat("krpt.chat.", TriggerId.AsSpan(IdPrefix.Length), ".", outcome).ToLowerInvariant();

    private static bool MatchesSpec(KrptEnvelope envelope, KrptTriggerSpec spec) =>
        envelope.Domain == spec.Domain &&
        envelope.Kind == spec.Kind &&
        envelope.Risk == spec.Risk &&
        envelope.Authorization == spec.Authorization &&
        envelope.Boundary == spec.Boundary &&
        envelope.AuditClassification == spec.AuditClassification &&
        envelope.DataClassification == spec.DataClassification;
}

public sealed class KrptChatLoginSuccessHandler(KrptTriggerRegistry registry, IKrptChatAuditSink sink)
    : KrptChatHandlerBase(registry, sink)
{
    public const string Id = "KRPT.CHAT.LOGIN_SUCCESS";
    public override string TriggerId => Id;
}

public sealed class KrptChatSessionErrorHandler(KrptTriggerRegistry registry, IKrptChatAuditSink sink)
    : KrptChatHandlerBase(registry, sink)
{
    public const string Id = "KRPT.CHAT.SESSION_ERROR";
    public override string TriggerId => Id;
}
