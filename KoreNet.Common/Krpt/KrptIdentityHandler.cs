using System.Text.Json;

namespace KoreNet.Common.Krpt;

public sealed record KrptIdentityAudit(
    string EventType, string CorrelationId, string? CausationId, string TriggerId,
    string OrganizationId, string SubjectReference, DateTimeOffset TimestampUtc, string Status);

public interface IKrptIdentityAuditSink
{
    Task PublishAsync(KrptIdentityAudit audit, CancellationToken ct);
}

/// <summary>
/// Shared behaviour for the IDENTITY domain. Abstract so it declares no canonical identity of
/// its own: each trigger gets a concrete handler below, which is what keeps every identity
/// visible to the compiled-handler inventory.
///
/// Policy metadata is validated against the registry spec rather than restated here, so a
/// catalog change cannot silently diverge from the handler. The domain is PII-classified:
/// the subject is published only as a <see cref="KrptPii.Reference"/>, and the payload is
/// checked for raw-subject leakage before it leaves the handler.
/// </summary>
public abstract class KrptIdentityHandlerBase(
    KrptTriggerRegistry registry, IKrptIdentityAuditSink auditSink) : IKrptTriggerHandler
{
    public const string Domain = "IDENTITY";

    public abstract string TriggerId { get; }

    public async Task<KrptDispatchResult> HandleAsync(KrptEnvelope envelope, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(envelope);
        ct.ThrowIfCancellationRequested();
        var triggerId = TriggerId;

        if (!registry.TryGet(triggerId, out var spec) || spec.Domain != Domain)
            return KrptDispatchResult.Refuse(triggerId, string.Empty, KrptRefusalReason.UnknownTrigger,
                "NOT_AN_IDENTITY_TRIGGER");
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

        var subject = Subject(envelope);
        var organizationId = envelope.OrganizationId;
        // An identity event naming no subject, or no tenant to scope it to, asserts nothing.
        var status = subject is null ? "SUBJECT_MISSING"
            : string.IsNullOrEmpty(organizationId) ? "TENANT_MISSING"
            : "IDENTITY_EVENT_VALIDATED";
        var accepted = status == "IDENTITY_EVENT_VALIDATED";

        await PublishAsync(envelope, accepted, status, subject, organizationId, ct);

        if (!accepted)
            return KrptDispatchResult.Refuse(triggerId, envelope.CorrelationId,
                KrptRefusalReason.EvidenceMismatch, status);

        var detail = JsonSerializer.Serialize(new
        {
            status,
            domain = Domain,
            subject = KrptPii.Reference(subject),
            risk = spec.Risk.ToString(),
            authorization = spec.Authorization.ToString(),
            externalAuthorityVerified = false,
        });
        KrptPii.AssertNoRawSubject(detail, envelope);
        return KrptDispatchResult.Ran(triggerId, envelope.CorrelationId) with { Detail = detail };
    }

    private async Task PublishAsync(KrptEnvelope envelope, bool accepted, string status,
        string? subject, string? organizationId, CancellationToken ct)
    {
        var audit = new KrptIdentityAudit(
            EventName(accepted ? "completed" : "refused"), envelope.CorrelationId, envelope.CausationId,
            TriggerId, organizationId ?? string.Empty, KrptPii.Reference(subject), DateTimeOffset.UtcNow, status);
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
            throw new OperationCanceledException("Identity event evaluation cancelled.", ct);
        }
        catch (OperationCanceledException) when (KrptAuditDelivery.IsBoundExpiry(deadline.Token, ct))
        {
            throw KrptAuditDelivery.Timeout("Identity audit delivery");
        }
        catch (Exception)
        {
            throw new InvalidOperationException("Identity audit delivery unconfirmed.");
        }
    }

    /// <summary>`KRPT.IDENTITY.KYC_COMPLETED` -> `krpt.identity.kyc_completed.completed`.</summary>
    private string EventName(string outcome) =>
        string.Concat("krpt.identity.", TriggerId.AsSpan("KRPT.IDENTITY.".Length), ".", outcome).ToLowerInvariant();

    private static string? Subject(KrptEnvelope envelope) =>
        !string.IsNullOrEmpty(envelope.EntityId) ? envelope.EntityId
        : !string.IsNullOrEmpty(envelope.KoreId) ? envelope.KoreId
        : null;

    private static bool MatchesSpec(KrptEnvelope envelope, KrptTriggerSpec spec) =>
        envelope.Domain == spec.Domain &&
        envelope.Kind == spec.Kind &&
        envelope.Risk == spec.Risk &&
        envelope.Authorization == spec.Authorization &&
        envelope.Boundary == spec.Boundary &&
        envelope.AuditClassification == spec.AuditClassification &&
        envelope.DataClassification == spec.DataClassification;
}
