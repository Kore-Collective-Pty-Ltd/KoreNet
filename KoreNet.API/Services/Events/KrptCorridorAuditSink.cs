using KoreNet.Common.Krpt;

namespace KoreNet.API.Messaging;

/// <summary>
/// The audit carries a pseudonymous `corridorReference` plus its shape, never the raw corridor or
/// participant identifier, and no figure at all - a number here would read as a corridor limit or
/// liquidity buffer KoreNet had measured. The verified flags are emitted false because nothing in
/// this path read a route table, a participant registry or a balance.
/// </summary>
public sealed class KrptCorridorAuditSink(IEventPublisher publisher) : IKrptCorridorAuditSink
{
    public async Task PublishAsync(KrptCorridorAudit audit, CancellationToken ct)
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
                source = "krpt-corridor",
                triggerId = audit.TriggerId,
                organizationId = audit.OrganizationId,
                corridorReference = audit.CorridorReference,
                referenceShape = audit.ReferenceShape,
                severity = refused ? "HIGH" : "INFO",
                status = audit.Status,
                auditClassification = "FINANCIAL",
                dataClassification = "RESTRICTED",
                corridorOpenedByHandler = false,
                corridorSuspendedByHandler = false,
                participantAdmittedByHandler = false,
                participantVerified = false,
                routeVerified = false,
                liquidityVerified = false,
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
