using KoreNet.Common.Krpt;

namespace KoreNet.API.Messaging;

/// <summary>
/// The audit carries a <see cref="KrptPii.Reference"/> rather than the subject itself, and no
/// score, count or other number, so this sink has neither raw PII nor a screening conclusion
/// available to put on the bus. The negations travel with the event because a consumer reading
/// only the topic and status would otherwise have no way to tell a recorded signal apart from a
/// completed screening.
/// </summary>
public sealed class KrptComplianceAuditSink(IEventPublisher publisher) : IKrptComplianceAuditSink
{
    public async Task PublishAsync(KrptComplianceAudit audit, CancellationToken ct)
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
                source = "krpt-compliance",
                triggerId = audit.TriggerId,
                organizationId = audit.OrganizationId,
                subjectReference = audit.SubjectReference,
                severity = refused ? "HIGH" : "INFO",
                status = audit.Status,
                dataClassification = KrptPii.Classification,
                auditClassification = "REGULATED",
                screeningPerformedByHandler = false,
                sanctionsClearedByHandler = false,
                kycVerifiedByHandler = false,
                riskScoredByHandler = false,
                externalAuthorityVerified = false,
                financialStateChanged = false,
                actuationPerformedByHandler = false,
            }, ct).WaitAsync(ct);
        }
        catch (OperationCanceledException) when (ct.IsCancellationRequested)
        {
            throw new OperationCanceledException(ct);
        }
        ct.ThrowIfCancellationRequested();
    }
}
