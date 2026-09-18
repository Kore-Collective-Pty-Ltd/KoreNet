using KoreNet.Common.Krpt;

namespace KoreNet.API.Messaging;

/// <summary>
/// Routes Universal Verification observations to the bus. Refusals go to the compliance error
/// topic rather than the infrastructure one: the domain carries auditClassification FINANCIAL, and
/// a verification record that cannot say which system produced the evidence is a compliance
/// signal, not a plumbing fault.
///
/// The payload restates `sourceVerifiedByHandler = false` and `authorityGrantedByHandler = false`
/// so a consumer cannot read a recorded SOURCE_VERIFIED or QUORUM observation as the verification
/// itself - the exact failure the catalog names when it says UV is never an authority generator.
/// </summary>
public sealed class KrptUvAuditSink(IEventPublisher publisher) : IKrptUvAuditSink
{
    public async Task PublishAsync(KrptUvAudit audit, CancellationToken ct)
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
                    source = "krpt-uv",
                    triggerId = audit.TriggerId,
                    organizationId = audit.OrganizationId,
                    subjectReference = audit.SubjectReference,
                    referenceShape = audit.ReferenceShape,
                    severity = refused ? "HIGH" : "INFO",
                    status = audit.Status,
                    auditClassification = "FINANCIAL",
                    sourceVerifiedByHandler = false,
                    authorityGrantedByHandler = false,
                    evidenceAuthenticatedByHandler = false,
                }, ct).WaitAsync(ct);
        }
        catch (OperationCanceledException) when (ct.IsCancellationRequested)
        {
            throw new OperationCanceledException(ct);
        }
        ct.ThrowIfCancellationRequested();
    }
}
