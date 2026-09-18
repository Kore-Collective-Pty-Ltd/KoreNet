using KoreNet.Common.Krpt;

namespace KoreNet.API.Messaging;

/// <summary>
/// Routes DQS data-quality observations to the bus. Refusals go to the infrastructure error topic:
/// the domain is auditClassification OPERATIONAL, so a pipeline record that cannot say which
/// system produced it is a plumbing fault rather than a compliance signal.
///
/// The payload restates dataSealedByHandler=false and correctionAppliedByHandler=false. SEAL is an
/// immutability claim and CORRECT runs under MAKER_CHECKER, so a consumer must not read
/// krpt.dqs.data.seal.completed as the data having been sealed.
/// </summary>
public sealed class KrptDqsAuditSink(IEventPublisher publisher) : IKrptDqsAuditSink
{
    public async Task PublishAsync(KrptDqsAudit audit, CancellationToken ct)
    {
        ArgumentNullException.ThrowIfNull(audit);
        ct.ThrowIfCancellationRequested();
        var refused = audit.EventType.EndsWith(".refused", StringComparison.Ordinal);
        try
        {
            // WaitAsync bounds a transport that ignores the token; awaiting it alone would hang.
            await publisher.PublishAsync(
                refused ? "korenet-infrastructure-errors" : "sentinel-events", new
                {
                    eventType = audit.EventType,
                    correlationId = audit.CorrelationId,
                    causationId = audit.CausationId,
                    timestampUtc = audit.TimestampUtc,
                    source = "krpt-dqs",
                    triggerId = audit.TriggerId,
                    organizationId = audit.OrganizationId,
                    subjectReference = audit.SubjectReference,
                    referenceShape = audit.ReferenceShape,
                    severity = refused ? "HIGH" : "INFO",
                    status = audit.Status,
                    auditClassification = "OPERATIONAL",
                    dataSealedByHandler = false,
                    correctionAppliedByHandler = false,
                    duplicatesRemovedByHandler = false,
                }, ct).WaitAsync(ct);
        }
        catch (OperationCanceledException) when (ct.IsCancellationRequested)
        {
            throw new OperationCanceledException(ct);
        }
        ct.ThrowIfCancellationRequested();
    }
}
