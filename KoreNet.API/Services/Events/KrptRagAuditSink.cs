using KoreNet.Common.Krpt;

namespace KoreNet.API.Messaging;

/// <summary>
/// RAG lifecycle audit: records that an index or quality assertion was reported, never that the
/// handler mutated an index.
/// </summary>
public sealed class KrptRagAuditSink(IEventPublisher publisher) : IKrptRagAuditSink
{
    public async Task PublishAsync(KrptRagAudit audit, CancellationToken ct)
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
                source = "krpt-rag",
                triggerId = audit.TriggerId,
                organizationId = audit.OrganizationId,
                indexReference = audit.IndexReference,
                reportedBy = audit.SourceSystem,
                severity = refused ? "MEDIUM" : "INFO",
                status = audit.Status,
                auditClassification = "OPERATIONAL",
                dataClassification = "INTERNAL",
                indexMutatedByHandler = false,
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
