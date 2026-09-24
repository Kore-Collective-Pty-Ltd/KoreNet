using KoreNet.Common.Krpt;

namespace KoreNet.API.Messaging;

/// <summary>
/// The audit carries a pseudonymous `subjectReference` plus its shape, never the raw driver, rider
/// or vehicle identifier, and neither a fare figure nor a location - publishing either would put a
/// named person's earnings or movements onto the bus. The execution flags are emitted false
/// because nothing in this path verified a driver, paid a fare or settled anything.
/// </summary>
public sealed class KrptTaxiAuditSink(IEventPublisher publisher) : IKrptTaxiAuditSink
{
    public async Task PublishAsync(KrptTaxiAudit audit, CancellationToken ct)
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
                source = "krpt-taxi",
                triggerId = audit.TriggerId,
                organizationId = audit.OrganizationId,
                subjectReference = audit.SubjectReference,
                referenceShape = audit.ReferenceShape,
                severity = refused ? "HIGH" : "INFO",
                status = audit.Status,
                auditClassification = "FINANCIAL",
                dataClassification = "RESTRICTED",
                driverVerified = false,
                rideStateChangedByHandler = false,
                farePaidByHandler = false,
                settlementPerformedByHandler = false,
                locationRecorded = false,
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
