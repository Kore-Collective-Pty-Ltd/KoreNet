using KoreNet.Common.Krpt;

namespace KoreNet.API.Messaging;

/// <summary>
/// Routes CERT certification observations to the bus. Refusals go to the compliance error topic:
/// the domain is auditClassification REGULATED throughout, and a certification record that cannot
/// say which engine produced it is a compliance signal rather than a plumbing fault.
///
/// auditClassification here describes how the RECORD must be retained. It is not a statement about
/// the certificate, which is why certificateLabelledRegulatory travels alongside it as false - the
/// catalog is explicit that an internal certificate is never labelled regulatory.
/// </summary>
public sealed class KrptCertAuditSink(IEventPublisher publisher) : IKrptCertAuditSink
{
    public async Task PublishAsync(KrptCertAudit audit, CancellationToken ct)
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
                    source = "krpt-cert",
                    triggerId = audit.TriggerId,
                    organizationId = audit.OrganizationId,
                    subjectReference = audit.SubjectReference,
                    referenceShape = audit.ReferenceShape,
                    severity = refused ? "HIGH" : "INFO",
                    status = audit.Status,
                    auditClassification = "REGULATED",
                    certificateIssuedByHandler = false,
                    certificateApprovedByHandler = false,
                    certificateLabelledRegulatory = false,
                }, ct).WaitAsync(ct);
        }
        catch (OperationCanceledException) when (ct.IsCancellationRequested)
        {
            throw new OperationCanceledException(ct);
        }
        ct.ThrowIfCancellationRequested();
    }
}
