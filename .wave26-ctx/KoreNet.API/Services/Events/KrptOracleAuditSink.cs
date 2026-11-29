using KoreNet.Common.Krpt;

namespace KoreNet.API.Messaging;

/// <summary>
/// The audit carries `oracleReference` + `reportedBy`, never a price, rate, deviation, quorum
/// count or age, so a bus consumer cannot mistake a reported feed event for a measured one.
/// </summary>
public sealed class KrptOracleAuditSink(IEventPublisher publisher) : IKrptOracleAuditSink
{
    public async Task PublishAsync(KrptOracleAudit audit, CancellationToken ct)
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
                source = "krpt-oracle",
                triggerId = audit.TriggerId,
                organizationId = audit.OrganizationId,
                oracleReference = audit.OracleReference,
                referenceShape = audit.ReferenceShape,
                reportedBy = audit.ReportedBy,
                severity = refused ? "HIGH" : "INFO",
                status = audit.Status,
                auditClassification = "FINANCIAL",
                priceVerifiedByHandler = false,
                quorumVerifiedByHandler = false,
                freshnessVerifiedByHandler = false,
                oracleSuspendedByHandler = false,
                financialStateChanged = false,
            }, ct).WaitAsync(ct);
        }
        catch (OperationCanceledException) when (ct.IsCancellationRequested)
        {
            throw new OperationCanceledException(ct);
        }
        ct.ThrowIfCancellationRequested();
    }
}
