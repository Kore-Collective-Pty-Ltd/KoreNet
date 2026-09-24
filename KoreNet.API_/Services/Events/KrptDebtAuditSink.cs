using KoreNet.Common.Krpt;

namespace KoreNet.API.Messaging;

/// <summary>
/// The audit carries a pseudonymous `debtReference` plus its shape, never the raw debtor or
/// creditor identifier, and no figure at all - a number here would read as a balance or settlement
/// amount KoreNet had computed. The settlement and discharge flags are emitted false because
/// nothing in this path touched a ledger or extinguished an obligation.
/// </summary>
public sealed class KrptDebtAuditSink(IEventPublisher publisher) : IKrptDebtAuditSink
{
    public async Task PublishAsync(KrptDebtAudit audit, CancellationToken ct)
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
                source = "krpt-debt",
                triggerId = audit.TriggerId,
                organizationId = audit.OrganizationId,
                debtReference = audit.DebtReference,
                referenceShape = audit.ReferenceShape,
                severity = refused ? "HIGH" : "INFO",
                status = audit.Status,
                auditClassification = "FINANCIAL",
                dataClassification = "RESTRICTED",
                debtVerified = false,
                settlementExecutedByHandler = false,
                debtDischargedByHandler = false,
                obligationExtinguished = false,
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
