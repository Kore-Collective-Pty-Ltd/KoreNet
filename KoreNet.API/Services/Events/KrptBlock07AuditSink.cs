using KoreNet.Common.Krpt;

namespace KoreNet.API.Messaging;

/// <summary>
/// The audit carries `recordReference` + `referenceShape`, never a field named `txHash` or
/// `anchorHash`, so a bus consumer cannot mistake an observed BLOCK07 register reference for a
/// committed, sealed or anchored record. The register itself is written elsewhere.
/// </summary>
public sealed class KrptBlock07AuditSink(IEventPublisher publisher) : IKrptBlock07AuditSink
{
    public async Task PublishAsync(KrptBlock07Audit audit, CancellationToken ct)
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
                source = "krpt-block07",
                triggerId = audit.TriggerId,
                organizationId = audit.OrganizationId,
                recordReference = audit.RecordReference,
                referenceShape = audit.ReferenceShape,
                evidenceReferenceCount = audit.EvidenceReferenceCount,
                severity = refused ? "HIGH" : "INFO",
                status = audit.Status,
                auditClassification = "IMMUTABLE_EVIDENCE",
                dataClassification = "RESTRICTED",
                registerAppendedByHandler = false,
                recordSealedByHandler = false,
                onChainVerified = false,
                externalAuthorityVerified = false,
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
