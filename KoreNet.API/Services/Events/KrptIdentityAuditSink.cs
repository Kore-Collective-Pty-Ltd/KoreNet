using KoreNet.Common.Krpt;

namespace KoreNet.API.Messaging;

/// <summary>
/// The audit carries a <see cref="KrptPii.Reference"/> rather than the subject itself, so this
/// sink has no raw PII available to leak onto the bus.
/// </summary>
public sealed class KrptIdentityAuditSink(IEventPublisher publisher) : IKrptIdentityAuditSink
{
    public async Task PublishAsync(KrptIdentityAudit audit, CancellationToken ct)
    {
        ArgumentNullException.ThrowIfNull(audit);
        ct.ThrowIfCancellationRequested();
        var refused = audit.EventType.EndsWith(".refused", StringComparison.Ordinal);
        try
        {
            // WaitAsync bounds a transport that ignores the token; awaiting it alone would hang.
            await publisher.PublishAsync(refused ? "korenet-compliance-errors" : "sentinel-events", new
            {
                eventType = audit.EventType,
                correlationId = audit.CorrelationId,
                causationId = audit.CausationId,
                timestampUtc = audit.TimestampUtc,
                source = "krpt-identity",
                triggerId = audit.TriggerId,
                organizationId = audit.OrganizationId,
                subjectReference = audit.SubjectReference,
                severity = refused ? "MEDIUM" : "INFO",
                status = audit.Status,
                dataClassification = KrptPii.Classification,
                auditClassification = "REGULATED",
                externalAuthorityVerified = false,
            }, ct).WaitAsync(ct);
        }
        catch (OperationCanceledException) when (ct.IsCancellationRequested)
        {
            throw new OperationCanceledException(ct);
        }
        ct.ThrowIfCancellationRequested();
    }
}
