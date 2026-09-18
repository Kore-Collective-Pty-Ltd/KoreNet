using KoreNet.Common.Krpt;

namespace KoreNet.API.Messaging;

/// <summary>
/// Routes PARTNER onboarding observations to the bus. Refusals go to the compliance error topic:
/// the domain is auditClassification REGULATED over RESTRICTED data, so a partner record that
/// cannot say which system produced it is a compliance signal rather than a plumbing fault.
///
/// The payload restates the checks this path did not perform. KYC, KYB, LEGAL and CERTIFICATION
/// each name a check a counterparty is entitled to rely on, and ACTIVATE declares LIVE_EXECUTION
/// at CRITICAL risk. A consumer reading a recorded observation must not be able to mistake it for
/// the check having been done or the partner having been activated.
/// </summary>
public sealed class KrptPartnerAuditSink(IEventPublisher publisher) : IKrptPartnerAuditSink
{
    public async Task PublishAsync(KrptPartnerAudit audit, CancellationToken ct)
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
                    source = "krpt-partner",
                    triggerId = audit.TriggerId,
                    organizationId = audit.OrganizationId,
                    partnerReference = audit.PartnerReference,
                    referenceShape = audit.ReferenceShape,
                    severity = refused ? "HIGH" : "INFO",
                    status = audit.Status,
                    auditClassification = "REGULATED",
                    kycCompletedByHandler = false,
                    kybCompletedByHandler = false,
                    legalAuthorityVerified = false,
                    certificationIssuedByHandler = false,
                    partnerActivatedByHandler = false,
                    partnerSuspendedByHandler = false,
                }, ct).WaitAsync(ct);
        }
        catch (OperationCanceledException) when (ct.IsCancellationRequested)
        {
            throw new OperationCanceledException(ct);
        }
        ct.ThrowIfCancellationRequested();
    }
}
