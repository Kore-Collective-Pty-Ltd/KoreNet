using KoreNet.Common.Krpt;

namespace KoreNet.API.Messaging;

/// <summary>
/// Routes MEDICAL observations to the bus. Refusals go to the compliance error topic without
/// exception: every trigger in this domain is auditClassification REGULATED over SENSITIVE_HEALTH,
/// so an unattributable entry in a member's coverage or claim history is a compliance signal rather
/// than a plumbing fault - there is no tier of this domain where it is merely operational.
///
/// PAYMENT is CRITICAL; the rest are HIGH. The payload carries only the pseudonymised reference and
/// restates paymentExecutedByHandler=false and authorizationGrantedByHandler=false, so no consumer
/// can read krpt.medical.payment.completed as a provider having been paid, or
/// krpt.medical.authorization.completed as treatment having been authorized.
/// </summary>
public sealed class KrptMedicalAuditSink(IEventPublisher publisher) : IKrptMedicalAuditSink
{
    public async Task PublishAsync(KrptMedicalAudit audit, CancellationToken ct)
    {
        ArgumentNullException.ThrowIfNull(audit);
        ct.ThrowIfCancellationRequested();
        var refused = audit.EventType.EndsWith(".refused", StringComparison.Ordinal);
        var critical = audit.TriggerId == KrptMedicalPaymentHandler.Id;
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
                    source = "krpt-medical",
                    triggerId = audit.TriggerId,
                    organizationId = audit.OrganizationId,
                    subjectReference = audit.SubjectReference,
                    referenceShape = audit.ReferenceShape,
                    severity = refused ? critical ? "CRITICAL" : "HIGH" : "INFO",
                    status = audit.Status,
                    auditClassification = "REGULATED",
                    dataClassification = "SENSITIVE_HEALTH",
                    paymentExecutedByHandler = false,
                    authorizationGrantedByHandler = false,
                    claimAdjudicatedByHandler = false,
                    clinicalDetailRecordedByHandler = false,
                }, ct).WaitAsync(ct);
        }
        catch (OperationCanceledException) when (ct.IsCancellationRequested)
        {
            throw new OperationCanceledException(ct);
        }
        ct.ThrowIfCancellationRequested();
    }
}
