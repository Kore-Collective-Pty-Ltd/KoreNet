using KoreNet.Common.Krpt;

namespace KoreNet.API.Messaging;

/// <summary>
/// The audit carries a pseudonymous `subjectReference` plus its shape, never the raw holder or
/// operator identifier, and neither a valuation nor a title or licensing claim. These events are
/// published under `auditClassification: REGULATED` beneath a financial regulator's domain id, so
/// a figure or a certification emitted here is the artefact most likely to be read as the
/// determination itself. The execution flags are emitted false because nothing in this path
/// registered, valued, verified, certified or transferred anything.
/// </summary>
public sealed class KrptAfraAuditSink(IEventPublisher publisher) : IKrptAfraAuditSink
{
    public async Task PublishAsync(KrptAfraAudit audit, CancellationToken ct)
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
                source = "krpt-afra",
                triggerId = audit.TriggerId,
                organizationId = audit.OrganizationId,
                subjectReference = audit.SubjectReference,
                referenceShape = audit.ReferenceShape,
                severity = refused ? "HIGH" : "INFO",
                status = audit.Status,
                auditClassification = "REGULATED",
                dataClassification = "RESTRICTED",
                assetRegisteredByHandler = false,
                assetValuedByHandler = false,
                certificateIssuedByHandler = false,
                titleVerifiedByHandler = false,
                transferPerformedByHandler = false,
                legalAuthorityVerified = false,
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
