using KoreNet.Common.Krpt;

namespace KoreNet.API.Messaging;

/// <summary>
/// The audit carries a pseudonymous `subjectReference` plus its shape, never the raw adapter or
/// operator identifier, and neither a rail figure nor any connection material - publishing an
/// endpoint or credential would tell the bus how to reach a live payment rail. The execution flags
/// are emitted false because nothing in this path registered an adapter, opened a connection or
/// reconciled anything.
/// </summary>
public sealed class KrptRailsAuditSink(IEventPublisher publisher) : IKrptRailsAuditSink
{
    public async Task PublishAsync(KrptRailsAudit audit, CancellationToken ct)
    {
        ArgumentNullException.ThrowIfNull(audit);
        ct.ThrowIfCancellationRequested();
        var refused = audit.EventType.EndsWith(".refused", StringComparison.Ordinal);
        try
        {
            // WaitAsync bounds a transport that ignores the token; awaiting it alone would hang.
            await publisher.PublishAsync(refused ? "korenet-payment-errors" : "sentinel-events", new
            {
                eventType = audit.EventType,
                correlationId = audit.CorrelationId,
                causationId = audit.CausationId,
                timestampUtc = audit.TimestampUtc,
                source = "krpt-rails",
                triggerId = audit.TriggerId,
                organizationId = audit.OrganizationId,
                subjectReference = audit.SubjectReference,
                referenceShape = audit.ReferenceShape,
                severity = refused ? "HIGH" : "INFO",
                status = audit.Status,
                auditClassification = "FINANCIAL",
                dataClassification = "RESTRICTED",
                adapterRegisteredByHandler = false,
                railConnectedByHandler = false,
                railDisconnectedByHandler = false,
                messageTransmittedByHandler = false,
                reconciliationPerformedByHandler = false,
                adapterAuthorizationVerified = false,
                financialStateChanged = false,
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
