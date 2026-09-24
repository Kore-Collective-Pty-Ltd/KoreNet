using KoreNet.Common.Krpt;

namespace KoreNet.API.Messaging;

/// <summary>
/// Routes DATA policy observations to the bus. Refusals go to the compliance error topic because
/// this domain is REGULATED - a refused legal-hold or redaction observation is a compliance
/// signal, not an infrastructure one. The payload carries `immutableEvidencePreserved = true`
/// and `redactionPerformedByHandler = false` so a consumer cannot read a recorded request as a
/// disposal that happened.
/// </summary>
public sealed class KrptDataGovernanceAuditSink(IEventPublisher publisher)
    : IKrptDataGovernanceAuditSink
{
    public async Task PublishAsync(KrptDataGovernanceAudit audit, CancellationToken ct)
    {
        ArgumentNullException.ThrowIfNull(audit);
        ct.ThrowIfCancellationRequested();
        var refused = audit.EventType.EndsWith(".refused", StringComparison.Ordinal);
        try
        {
            // WaitAsync bounds a transport that ignores the token; awaiting it alone would hang.
            await publisher.PublishAsync(
                refused ? "korenet-compliance-errors" : "sentinel-events", new
                {
                    eventType = audit.EventType,
                    correlationId = audit.CorrelationId,
                    causationId = audit.CausationId,
                    timestampUtc = audit.TimestampUtc,
                    source = "krpt-data",
                    triggerId = audit.TriggerId,
                    organizationId = audit.OrganizationId,
                    subjectReference = audit.SubjectReference,
                    referenceShape = audit.ReferenceShape,
                    severity = refused ? "HIGH" : "INFO",
                    status = audit.Status,
                    auditClassification = "REGULATED",
                    redactionPerformedByHandler = false,
                    immutableEvidencePreserved = true,
                    legalAuthorityVerified = false,
                }, ct).WaitAsync(ct);
        }
        catch (OperationCanceledException) when (ct.IsCancellationRequested)
        {
            throw new OperationCanceledException(ct);
        }
        ct.ThrowIfCancellationRequested();
    }
}
