using KoreNet.Common.Krpt;

namespace KoreNet.API.Messaging;

/// <summary>
/// AI lifecycle audit: records that a learning/evaluation/model assertion was reported, never
/// that the handler changed a model, prompt or training set.
/// </summary>
public sealed class KrptAiAuditSink(IEventPublisher publisher) : IKrptAiAuditSink
{
    public async Task PublishAsync(KrptAiAudit audit, CancellationToken ct)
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
                source = "krpt-ai",
                triggerId = audit.TriggerId,
                organizationId = audit.OrganizationId,
                artifactReference = audit.ArtifactReference,
                reportedBy = audit.SourceSystem,
                severity = refused ? "MEDIUM" : "INFO",
                status = audit.Status,
                auditClassification = "OPERATIONAL",
                dataClassification = "INTERNAL",
                modelChangedByHandler = false,
                promptChangedByHandler = false,
                trainingAppliedByHandler = false,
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
