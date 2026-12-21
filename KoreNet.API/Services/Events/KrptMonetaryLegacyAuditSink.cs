using KoreNet.Common.Krpt;

namespace KoreNet.API.Messaging;

/// <summary>
/// The audit carries `instrumentReference` + `referenceShape` and never an amount, a supply
/// figure or a field named `txHash`, so a bus consumer cannot mistake a reported legacy-monetary
/// event for a verified movement of value.
/// </summary>
public sealed class KrptMonetaryLegacyAuditSink(IEventPublisher publisher) : IKrptMonetaryLegacyAuditSink
{
    public async Task PublishAsync(KrptMonetaryLegacyAudit audit, CancellationToken ct)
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
                source = "krpt-monetary-legacy",
                triggerId = audit.TriggerId,
                organizationId = audit.OrganizationId,
                instrumentReference = audit.InstrumentReference,
                referenceShape = audit.ReferenceShape,
                reportedBy = audit.SourceSystem,
                severity = refused ? "HIGH" : "INFO",
                status = audit.Status,
                auditClassification = "IMMUTABLE_EVIDENCE",
                dataClassification = "RESTRICTED",
                monetaryStateChangedByHandler = false,
                financialStateChanged = false,
                externalAuthorityVerified = false,
                legalAuthorityVerified = false,
                claimExtinguishedByHandler = false,
            }, ct).WaitAsync(ct);
        }
        catch (OperationCanceledException) when (ct.IsCancellationRequested)
        {
            throw new OperationCanceledException(ct);
        }
        ct.ThrowIfCancellationRequested();
    }
}
