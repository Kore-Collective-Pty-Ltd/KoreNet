using KoreNet.Common.Krpt;

namespace KoreNet.API.Messaging;

/// <summary>
/// Routes CRYPTO key-lifecycle observations to the bus. Refusals go to the vault error topic,
/// which is where the error-routing table sends key and token failures. The payload carries a
/// key reference only, plus `keyMaterialAccessed = false`, so a SECURITY-classified trail cannot
/// become a disclosure or be read as a signature that was produced.
/// </summary>
public sealed class KrptKeyLifecycleAuditSink(IEventPublisher publisher) : IKrptKeyLifecycleAuditSink
{
    public async Task PublishAsync(KrptKeyLifecycleAudit audit, CancellationToken ct)
    {
        ArgumentNullException.ThrowIfNull(audit);
        ct.ThrowIfCancellationRequested();
        var refused = audit.EventType.EndsWith(".refused", StringComparison.Ordinal);
        try
        {
            // WaitAsync bounds a transport that ignores the token; awaiting it alone would hang.
            await publisher.PublishAsync(refused ? "korenet-vault-errors" : "sentinel-events", new
            {
                eventType = audit.EventType,
                correlationId = audit.CorrelationId,
                causationId = audit.CausationId,
                timestampUtc = audit.TimestampUtc,
                source = "krpt-crypto",
                triggerId = audit.TriggerId,
                organizationId = audit.OrganizationId,
                keyReference = audit.SubjectReference,
                referenceShape = audit.ReferenceShape,
                severity = refused ? "HIGH" : "INFO",
                status = audit.Status,
                auditClassification = "SECURITY",
                keyMaterialAccessed = false,
                signatureProducedByHandler = false,
                hsmAttestationVerified = false,
            }, ct).WaitAsync(ct);
        }
        catch (OperationCanceledException) when (ct.IsCancellationRequested)
        {
            throw new OperationCanceledException(ct);
        }
        ct.ThrowIfCancellationRequested();
    }
}
