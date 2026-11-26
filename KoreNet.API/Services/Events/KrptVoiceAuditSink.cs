using KoreNet.Common.Krpt;

namespace KoreNet.API.Messaging;

/// <summary>
/// Voice session audit: the session reference arrives already pseudonymised, so this sink has no
/// raw session identifier to leak onto the bus.
/// </summary>
public sealed class KrptVoiceAuditSink(IEventPublisher publisher) : IKrptVoiceAuditSink
{
    public async Task PublishAsync(KrptVoiceAudit audit, CancellationToken ct)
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
                source = "krpt-voice",
                triggerId = audit.TriggerId,
                organizationId = audit.OrganizationId,
                sessionReference = audit.SubjectReference,
                reportedBy = audit.SourceSystem,
                severity = refused ? "MEDIUM" : "INFO",
                status = audit.Status,
                auditClassification = "OPERATIONAL",
                dataClassification = "INTERNAL",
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
