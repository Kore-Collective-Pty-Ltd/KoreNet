using KoreNet.Common.Krpt;

namespace KoreNet.API.Messaging;

/// <summary>
/// The audit carries `unitReference` + `referenceShape` and never a rate, a peg value or a
/// reserve figure, so a bus consumer cannot mistake a reported valuation for a verified one.
/// </summary>
public sealed class KrptGruAuditSink(IEventPublisher publisher) : IKrptGruAuditSink
{
    public async Task PublishAsync(KrptGruAudit audit, CancellationToken ct)
    {
        ArgumentNullException.ThrowIfNull(audit);
        ct.ThrowIfCancellationRequested();
        var refused = audit.EventType.EndsWith(".refused", StringComparison.Ordinal);
        try
        {
            // WaitAsync bounds a transport that ignores the token; awaiting it alone would hang.
            await publisher.PublishAsync(refused ? "korenet-settlement-errors" : "sentinel-events", new
            {
                eventType = audit.EventType,
                correlationId = audit.CorrelationId,
                causationId = audit.CausationId,
                timestampUtc = audit.TimestampUtc,
                source = "krpt-gru",
                triggerId = audit.TriggerId,
                organizationId = audit.OrganizationId,
                unitReference = audit.UnitReference,
                referenceShape = audit.ReferenceShape,
                reportedBy = audit.SourceSystem,
                severity = refused ? "HIGH" : "INFO",
                status = audit.Status,
                auditClassification = "FINANCIAL",
                dataClassification = "RESTRICTED",
                revaluedByHandler = false,
                pegSetByHandler = false,
                valuationVerifiedByHandler = false,
                reserveVerifiedByHandler = false,
                arbitrageExecutedByHandler = false,
                independentDataVerifiedByHandler = false,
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
