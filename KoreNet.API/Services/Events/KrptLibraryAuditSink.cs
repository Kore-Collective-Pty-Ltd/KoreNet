using KoreNet.Common.Krpt;

namespace KoreNet.API.Messaging;

/// <summary>
/// Library-factory governance audit: records that a catalogue assertion was reported, never that
/// an item was deprecated, archived or overridden by the handler.
/// </summary>
public sealed class KrptLibraryAuditSink(IEventPublisher publisher) : IKrptLibraryAuditSink
{
    public async Task PublishAsync(KrptLibraryAudit audit, CancellationToken ct)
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
                source = "krpt-library",
                triggerId = audit.TriggerId,
                organizationId = audit.OrganizationId,
                itemReference = audit.SubjectReference,
                reportedBy = audit.SourceSystem,
                severity = refused ? "MEDIUM" : "INFO",
                status = audit.Status,
                auditClassification = "OPERATIONAL",
                dataClassification = "INTERNAL",
                actionedByHandler = false,
                catalogueStateChanged = false,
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
