using KoreNet.Common.Krpt;

namespace KoreNet.API.Messaging;

/// <summary>
/// The audit carries `hydrationSubject` plus an explicit `verificationStatus` of
/// EXTERNAL_UNVERIFIED_CLAIM, never a balance or an amount, so a bus consumer cannot mistake an
/// imported historical claim for reconciled settlement.
/// </summary>
public sealed class KrptLedgerHydrationAuditSink(IEventPublisher publisher) : IKrptLedgerHydrationAuditSink
{
    public async Task PublishAsync(KrptLedgerHydrationAudit audit, CancellationToken ct)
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
                source = "krpt-ledger-hydration",
                triggerId = audit.TriggerId,
                organizationId = audit.OrganizationId,
                hydrationSubject = audit.HydrationSubject,
                sourceSystem = audit.SourceSystem,
                verificationStatus = audit.VerificationStatus,
                severity = refused ? "HIGH" : "INFO",
                status = audit.Status,
                auditClassification = "FINANCIAL",
                dataClassification = "RESTRICTED",
                ledgerMutatedByHandler = false,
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
